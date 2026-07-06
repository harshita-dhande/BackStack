"""
vision/pose_detector.py
────────────────────────────────────────────────────────────────
Perception layer using Google MediaPipe BlazePose (Full model).
Produces a continuous PostureFrame every ~33ms (30 fps target).

Key outputs per frame:
  • posture_score  : float [0.0 – 1.0]  (1.0 = perfect)
  • landmarks      : 33-point skeleton dict
  • angles         : derived joint angles (neck, shoulder tilt, spine)
  • alert_level    : "good" | "warning" | "critical"
  • raw_frame      : base64 JPEG for UI skeleton overlay
"""

import cv2
import mediapipe as mp
import numpy as np
import base64
import math
import time
import logging
from dataclasses import dataclass, field, asdict
from typing import Optional, Dict, List

logger = logging.getLogger(__name__)

mp_pose = mp.solutions.pose
mp_drawing = mp.solutions.drawing_utils
mp_drawing_styles = mp.solutions.drawing_styles


# ── Landmark indices we care about ───────────────────────────────────────────
NOSE        = 0
LEFT_EAR    = 7;  RIGHT_EAR    = 8
LEFT_SHOULDER  = 11; RIGHT_SHOULDER  = 12
LEFT_HIP       = 23; RIGHT_HIP       = 24
LEFT_KNEE      = 25; RIGHT_KNEE      = 26
LEFT_EYE_INNER = 1;  RIGHT_EYE_INNER = 4


@dataclass
class PostureAngles:
    neck_tilt_deg: float = 0.0          # forward head posture
    shoulder_tilt_deg: float = 0.0      # left/right imbalance
    spine_lean_deg: float = 0.0         # forward lean of torso
    head_z: float = 0.0                 # average Z depth of nose/ears
    shoulder_z: float = 0.0             # average Z depth of shoulders


@dataclass
class PostureFrame:
    timestamp: float = field(default_factory=time.time)
    posture_score: float = 1.0
    alert_level: str = "good"           # good | warning | critical
    angles: PostureAngles = field(default_factory=PostureAngles)
    landmarks: Dict = field(default_factory=dict)
    frame_b64: Optional[str] = None     # annotated JPEG, base64-encoded
    camera_active: bool = True
    visibility_ok: bool = True

    def to_dict(self):
        d = asdict(self)
        d["angles"] = asdict(self.angles)
        return d


def _angle_between(a, b, c) -> float:
    """Return the angle ABC in degrees."""
    ba = np.array([a.x - b.x, a.y - b.y])
    bc = np.array([c.x - b.x, c.y - b.y])
    cos_val = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-9)
    return math.degrees(math.acos(np.clip(cos_val, -1.0, 1.0)))


def _lm(landmarks, idx):
    return landmarks[idx]


class PostureDetector:
    """
    Wraps MediaPipe BlazePose (model_complexity=2 = Full).
    Call `.process_frame(bgr_frame)` to get a PostureFrame.
    """

    ALERT_THRESHOLDS = {
        "warning":  0.65,
        "critical": 0.40,
    }

    # Tuning weights for the composite posture score
    WEIGHTS = {
        "neck_tilt":      0.45,
        "shoulder_tilt":  0.20,
        "spine_lean":     0.35,
    }

    def __init__(
        self,
        camera_index: int = 0,
        model_complexity: int = 2,
        min_detection_confidence: float = 0.6,
        min_tracking_confidence: float = 0.6,
        draw_landmarks: bool = True,
        frame_width: int = 640,
        frame_height: int = 480,
    ):
        self.camera_index = camera_index
        self.draw_landmarks = draw_landmarks
        self.frame_width = frame_width
        self.frame_height = frame_height

        self._pose = mp_pose.Pose(
            model_complexity=model_complexity,
            smooth_landmarks=True,
            enable_segmentation=False,
            smooth_segmentation=False,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )

        self._cap: Optional[cv2.VideoCapture] = None
        self._baseline: Optional[PostureAngles] = None
        self._baseline_samples: List[PostureAngles] = []
        self._calibrating = False
        self._calibration_frames = 60   # 2 s @ 30fps

        logger.info("PostureDetector initialised (BlazePose Full, complexity=%d)", model_complexity)

    # ── Camera lifecycle ──────────────────────────────────────────────────────

    def open_camera(self) -> bool:
        self._cap = cv2.VideoCapture(self.camera_index)
        if not self._cap.isOpened():
            logger.error("Cannot open camera index %d", self.camera_index)
            return False
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.frame_width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.frame_height)
        self._cap.set(cv2.CAP_PROP_FPS, 30)
        return True

    def release(self):
        if self._cap:
            self._cap.release()
        self._pose.close()

    # ── Calibration ───────────────────────────────────────────────────────────

    def start_calibration(self):
        """Call to begin baseline capture (user must sit perfectly for ~2 s)."""
        self._calibrating = True
        self._baseline_samples = []
        logger.info("Calibration started — hold good posture for 2 seconds")

    def _maybe_finish_calibration(self, angles: PostureAngles):
        if not self._calibrating:
            return
        self._baseline_samples.append(angles)
        if len(self._baseline_samples) >= self._calibration_frames:
            self._baseline = PostureAngles(
                neck_tilt_deg=np.mean([s.neck_tilt_deg for s in self._baseline_samples]),
                shoulder_tilt_deg=np.mean([s.shoulder_tilt_deg for s in self._baseline_samples]),
                spine_lean_deg=np.mean([s.spine_lean_deg for s in self._baseline_samples]),
                head_z=np.mean([s.head_z for s in self._baseline_samples]),
                shoulder_z=np.mean([s.shoulder_z for s in self._baseline_samples]),
            )
            self._calibrating = False
            logger.info(
                "Calibration complete. Baseline → neck=%.1f° shoulder=%.1f° spine=%.1f° head_z=%.4f shoulder_z=%.4f",
                self._baseline.neck_tilt_deg,
                self._baseline.shoulder_tilt_deg,
                self._baseline.spine_lean_deg,
                self._baseline.head_z,
                self._baseline.shoulder_z,
            )

    # ── Core processing ───────────────────────────────────────────────────────

    def process_frame(self, bgr_frame: np.ndarray) -> PostureFrame:
        """Process a single BGR OpenCV frame and return a PostureFrame."""
        rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        results = self._pose.process(rgb)
        rgb.flags.writeable = True

        if not results.pose_landmarks:
            return PostureFrame(
                posture_score=1.0,
                alert_level="good",
                camera_active=True,
                visibility_ok=False,
                frame_b64=self._encode_frame(bgr_frame),
            )

        lm = results.pose_landmarks.landmark
        angles = self._compute_angles(lm)
        had_calibrating = self._calibrating
        self._maybe_finish_calibration(angles)

        score = self._compute_score(angles)
        if had_calibrating and not self._calibrating:
            logger.info("Score after calibration: %.4f", score)
        alert = self._classify(score)

        if self.draw_landmarks:
            annotated = bgr_frame.copy()
            mp_drawing.draw_landmarks(
                annotated,
                results.pose_landmarks,
                mp_pose.POSE_CONNECTIONS,
                landmark_drawing_spec=mp_drawing_styles.get_default_pose_landmarks_style(),
            )
            # Draw score HUD
            self._draw_hud(annotated, score, alert, angles)
            frame_b64 = self._encode_frame(annotated)
        else:
            frame_b64 = self._encode_frame(bgr_frame)

        return PostureFrame(
            posture_score=round(score, 4),
            alert_level=alert,
            angles=angles,
            landmarks=self._serialize_landmarks(lm),
            frame_b64=frame_b64,
            camera_active=True,
            visibility_ok=True,
        )

    def read_and_process(self) -> Optional[PostureFrame]:
        """Read from camera and process. Returns None on read failure."""
        if not self._cap or not self._cap.isOpened():
            return None
        ret, frame = self._cap.read()
        if not ret:
            return None
        return self.process_frame(frame)

    # ── Angle calculations ────────────────────────────────────────────────────

    def _compute_angles(self, lm) -> PostureAngles:
        # Depth of head (average of nose, left ear, right ear)
        head_z = (lm[NOSE].z + lm[LEFT_EAR].z + lm[RIGHT_EAR].z) / 3.0
        # Depth of shoulders (average of left/right shoulders)
        shoulder_z = (lm[LEFT_SHOULDER].z + lm[RIGHT_SHOULDER].z) / 2.0

        # ── Neck tilt (symmetric: ear midpoint to shoulder midpoint vector) ──
        ear_mid_x = (lm[LEFT_EAR].x + lm[RIGHT_EAR].x) / 2.0
        ear_mid_y = (lm[LEFT_EAR].y + lm[RIGHT_EAR].y) / 2.0
        sh_mid_x = (lm[LEFT_SHOULDER].x + lm[RIGHT_SHOULDER].x) / 2.0
        sh_mid_y = (lm[LEFT_SHOULDER].y + lm[RIGHT_SHOULDER].y) / 2.0

        dx = ear_mid_x - sh_mid_x
        dy = sh_mid_y - ear_mid_y
        neck_tilt_deg = abs(math.degrees(math.atan2(dx, dy + 1e-9)))

        # Apply Z-axis forward translation penalty if baseline exists
        if self._baseline:
            z_dev = self._baseline.head_z - head_z
            if z_dev > 0.02:
                neck_tilt_deg += (z_dev - 0.02) * 200.0  # heavily penalize forward depth translation

        # ── Shoulder tilt ─────────────────────────────────────────────────────
        ls = lm[LEFT_SHOULDER]; rs = lm[RIGHT_SHOULDER]
        dx_sh = rs.x - ls.x
        dy_sh = rs.y - ls.y
        angle = math.degrees(math.atan2(dy_sh, dx_sh))
        shoulder_tilt_deg = abs(angle)

        # ── Spine lean (shoulder midpoint vs hip midpoint) ────────────────────
        lh = lm[LEFT_HIP]; rh = lm[RIGHT_HIP]
        hip_mid_x      = (lh.x + rh.x) / 2
        hip_mid_y      = (lh.y + rh.y) / 2

        dx_sp = sh_mid_x - hip_mid_x
        dy_sp = hip_mid_y - sh_mid_y
        spine_lean_deg = abs(math.degrees(math.atan2(dx_sp, dy_sp + 1e-9)))

        # Apply Z-axis forward translation penalty for shoulders if baseline exists
        if self._baseline:
            sh_dev = self._baseline.shoulder_z - shoulder_z
            if sh_dev > 0.02:
                spine_lean_deg += (sh_dev - 0.02) * 250.0  # heavily penalize forward shoulder drift (slouching)

        return PostureAngles(
            neck_tilt_deg=round(neck_tilt_deg, 2),
            shoulder_tilt_deg=round(shoulder_tilt_deg, 2),
            spine_lean_deg=round(spine_lean_deg, 2),
            head_z=round(head_z, 4),
            shoulder_z=round(shoulder_z, 4),
        )

    # ── Scoring ───────────────────────────────────────────────────────────────

    def _compute_score(self, angles: PostureAngles) -> float:
        """
        Map deviation angles to a 0–1 score.
        Baseline-relative if calibration has completed.
        """
        baseline = self._baseline or PostureAngles(
            neck_tilt_deg=5.0,
            shoulder_tilt_deg=3.0,
            spine_lean_deg=4.0,
            head_z=0.0,
            shoulder_z=0.0,
        )

        def penalty(actual, base, max_dev, tolerance=2.0):
            dev = max(0.0, actual - base - tolerance)
            return min(1.0, dev / max_dev)

        neck_pen     = penalty(angles.neck_tilt_deg,     baseline.neck_tilt_deg,     12.0, tolerance=3.0)
        shoulder_pen = penalty(angles.shoulder_tilt_deg, baseline.shoulder_tilt_deg, 10.0, tolerance=2.0)
        spine_pen    = penalty(angles.spine_lean_deg,    baseline.spine_lean_deg,    12.0, tolerance=3.0)

        composite_penalty = (
            self.WEIGHTS["neck_tilt"]      * neck_pen +
            self.WEIGHTS["shoulder_tilt"]  * shoulder_pen +
            self.WEIGHTS["spine_lean"]     * spine_pen
        )

        return float(np.clip(1.0 - composite_penalty, 0.0, 1.0))

    def _classify(self, score: float) -> str:
        if score >= self.ALERT_THRESHOLDS["warning"]:
            return "good"
        if score >= self.ALERT_THRESHOLDS["critical"]:
            return "warning"
        return "critical"

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _serialize_landmarks(lm) -> Dict:
        return {
            i: {"x": lm[i].x, "y": lm[i].y, "z": lm[i].z, "vis": lm[i].visibility}
            for i in range(33)
        }

    @staticmethod
    def _encode_frame(frame: np.ndarray) -> str:
        _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
        return base64.b64encode(buf).decode("utf-8")

    @staticmethod
    def _draw_hud(frame, score: float, alert: str, angles: PostureAngles):
        colors = {"good": (0, 220, 100), "warning": (0, 165, 255), "critical": (0, 60, 255)}
        color = colors.get(alert, (255, 255, 255))

        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (260, 110), (10, 10, 10), -1)
        cv2.addWeighted(overlay, 0.6, frame, 0.4, 0, frame)

        cv2.putText(frame, f"Score: {score:.0%}", (10, 28),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
        cv2.putText(frame, f"Neck : {angles.neck_tilt_deg:.1f} deg", (10, 54),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)
        cv2.putText(frame, f"Shld : {angles.shoulder_tilt_deg:.1f} deg", (10, 74),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)
        cv2.putText(frame, f"Spine: {angles.spine_lean_deg:.1f} deg", (10, 94),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)