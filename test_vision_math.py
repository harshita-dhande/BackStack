# test_vision_math.py
import math
import numpy as np

# Landmark indices
NOSE        = 0
LEFT_EAR    = 7;  RIGHT_EAR    = 8
LEFT_SHOULDER  = 11; RIGHT_SHOULDER  = 12
LEFT_HIP       = 23; RIGHT_HIP       = 24

class MockLandmark:
    def __init__(self, x, y, z):
        self.x = x
        self.y = y
        self.z = z
        self.visibility = 1.0

class PostureAngles:
    def __init__(self, neck_tilt_deg=0.0, shoulder_tilt_deg=0.0, spine_lean_deg=0.0, head_z=0.0, shoulder_z=0.0):
        self.neck_tilt_deg = neck_tilt_deg
        self.shoulder_tilt_deg = shoulder_tilt_deg
        self.spine_lean_deg = spine_lean_deg
        self.head_z = head_z
        self.shoulder_z = shoulder_z

WEIGHTS = {
    "neck_tilt":      0.45,
    "shoulder_tilt":  0.20,
    "spine_lean":     0.35,
}

def make_mock_skeleton(nose_x=0.0, nose_y=0.1, nose_z=0.0,
                       le_x=-0.2, le_y=0.1, le_z=0.0,
                       re_x=0.2, re_y=0.1, re_z=0.0,
                       ls_x=-0.4, ls_y=0.4, ls_z=-0.1,
                       rs_x=0.4, rs_y=0.4, rs_z=-0.1,
                       lh_x=-0.3, lh_y=0.9, lh_z=-0.1,
                       rh_x=0.3, rh_y=0.9, rh_z=-0.1):
    lm = [MockLandmark(0, 0, 0) for _ in range(33)]
    lm[NOSE] = MockLandmark(nose_x, nose_y, nose_z)
    lm[LEFT_EAR] = MockLandmark(le_x, le_y, le_z)
    lm[RIGHT_EAR] = MockLandmark(re_x, re_y, re_z)
    lm[LEFT_SHOULDER] = MockLandmark(ls_x, ls_y, ls_z)
    lm[RIGHT_SHOULDER] = MockLandmark(rs_x, rs_y, rs_z)
    lm[LEFT_HIP] = MockLandmark(lh_x, lh_y, lh_z)
    lm[RIGHT_HIP] = MockLandmark(rh_x, rh_y, rh_z)
    return lm

def compute_angles(lm, baseline=None) -> PostureAngles:
    head_z = (lm[NOSE].z + lm[LEFT_EAR].z + lm[RIGHT_EAR].z) / 3.0
    shoulder_z = (lm[LEFT_SHOULDER].z + lm[RIGHT_SHOULDER].z) / 2.0

    # Symmetric Neck (vector midpoint of ears to midpoint of shoulders)
    ear_mid_x = (lm[LEFT_EAR].x + lm[RIGHT_EAR].x) / 2.0
    ear_mid_y = (lm[LEFT_EAR].y + lm[RIGHT_EAR].y) / 2.0
    sh_mid_x = (lm[LEFT_SHOULDER].x + lm[RIGHT_SHOULDER].x) / 2.0
    sh_mid_y = (lm[LEFT_SHOULDER].y + lm[RIGHT_SHOULDER].y) / 2.0

    dx = ear_mid_x - sh_mid_x
    dy = sh_mid_y - ear_mid_y
    neck_tilt_deg = abs(math.degrees(math.atan2(dx, dy + 1e-9)))

    if baseline:
        z_dev = baseline.head_z - head_z
        if z_dev > 0.02:
            neck_tilt_deg += (z_dev - 0.02) * 200.0

    # Shoulder tilt (0 = level, higher is tilted)
    ls = lm[LEFT_SHOULDER]; rs = lm[RIGHT_SHOULDER]
    dx_sh = rs.x - ls.x
    dy_sh = rs.y - ls.y
    angle = math.degrees(math.atan2(dy_sh, dx_sh))
    shoulder_tilt_deg = abs(angle)

    # Spine lean (shoulder mid to hip mid)
    lh = lm[LEFT_HIP]; rh = lm[RIGHT_HIP]
    hip_mid_x = (lh.x + rh.x) / 2.0
    hip_mid_y = (lh.y + rh.y) / 2.0
    dx_sp = sh_mid_x - hip_mid_x
    dy_sp = hip_mid_y - sh_mid_y
    spine_lean_deg = abs(math.degrees(math.atan2(dx_sp, dy_sp + 1e-9)))

    if baseline:
        sh_dev = baseline.shoulder_z - shoulder_z
        if sh_dev > 0.02:
            spine_lean_deg += (sh_dev - 0.02) * 250.0

    return PostureAngles(
        neck_tilt_deg=round(neck_tilt_deg, 2),
        shoulder_tilt_deg=round(shoulder_tilt_deg, 2),
        spine_lean_deg=round(spine_lean_deg, 2),
        head_z=round(head_z, 4),
        shoulder_z=round(shoulder_z, 4),
    )

def compute_score(angles: PostureAngles, baseline: PostureAngles) -> float:
    def penalty(actual, base, max_dev, tolerance=2.0):
        dev = max(0.0, actual - base - tolerance)
        return min(1.0, dev / max_dev)

    neck_pen     = penalty(angles.neck_tilt_deg,     baseline.neck_tilt_deg,     12.0, tolerance=3.0)
    shoulder_pen = penalty(angles.shoulder_tilt_deg, baseline.shoulder_tilt_deg, 10.0, tolerance=2.0)
    spine_pen    = penalty(angles.spine_lean_deg,    baseline.spine_lean_deg,    12.0, tolerance=3.0)

    composite_penalty = (
        WEIGHTS["neck_tilt"]      * neck_pen +
        WEIGHTS["shoulder_tilt"]  * shoulder_pen +
        WEIGHTS["spine_lean"]     * spine_pen
    )
    return float(np.clip(1.0 - composite_penalty, 0.0, 1.0))

def main():
    print("=== POSTURE VISION MATH TEST ===")
    
    # 1. Calibrate (Perfect Posture)
    perfect_lm = make_mock_skeleton()
    baseline = compute_angles(perfect_lm)
    print(f"Calibrated Baseline -> Neck tilt: {baseline.neck_tilt_deg} deg, Shoulder tilt: {baseline.shoulder_tilt_deg} deg, Spine lean: {baseline.spine_lean_deg} deg")
    
    perfect_score = compute_score(baseline, baseline)
    print(f"Perfect Posture Score: {perfect_score:.2f}")
    assert perfect_score == 1.0, f"Expected perfect posture to score 1.0, got {perfect_score}"

    # 2. Extreme Right Neck Tilt
    # ears shifted far right, shoulders offset, spine leaning slightly to compensate
    neck_tilt_lm = make_mock_skeleton(
        nose_x=0.45, le_x=0.25, le_y=0.15, re_x=0.65, re_y=0.05,
        ls_x=-0.4, ls_y=0.45, rs_x=0.4, rs_y=0.32,
        lh_x=-0.25, lh_y=0.9, rh_x=0.35, rh_y=0.9
    )
    tilt_angles = compute_angles(neck_tilt_lm, baseline=baseline)
    tilt_score = compute_score(tilt_angles, baseline=baseline)
    print(f"Extreme Right Neck Tilt -> Score: {tilt_score:.2f} (Angles - Neck: {tilt_angles.neck_tilt_deg} deg, Shoulder: {tilt_angles.shoulder_tilt_deg} deg, Spine: {tilt_angles.spine_lean_deg} deg)")
    assert tilt_score < 0.40, f"Expected neck tilt score < 0.40, got {tilt_score}"

    # 3. Extreme Forward Spine Lean
    # shoulder_z shifts 12cm closer (depth shift is 0.12 normalized z units), head shifts forward as well
    spine_lean_lm = make_mock_skeleton(
        nose_z=-0.12, le_z=-0.12, re_z=-0.12,
        ls_z=-0.26, rs_z=-0.26,
        ls_x=-0.4, ls_y=0.42, rs_x=0.4, rs_y=0.42
    )
    lean_angles = compute_angles(spine_lean_lm, baseline=baseline)
    lean_score = compute_score(lean_angles, baseline=baseline)
    print(f"Extreme Forward Spine Lean -> Score: {lean_score:.2f} (Angles - Neck: {lean_angles.neck_tilt_deg} deg, Shoulder: {lean_angles.shoulder_tilt_deg} deg, Spine: {lean_angles.spine_lean_deg} deg)")
    assert lean_score < 0.40, f"Expected spine lean score < 0.40, got {lean_score}"

    print("ALL VISION MATH TESTS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    main()
