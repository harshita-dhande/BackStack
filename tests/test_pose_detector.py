"""
tests/test_pose_detector.py — test scoring logic without camera
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from vision.pose_detector import PostureDetector, PostureAngles


@pytest.fixture
def detector():
    d = PostureDetector(camera_index=99)  # invalid — won't open camera
    return d


class TestScoring:
    def test_perfect_posture_scores_high(self, detector):
        angles = PostureAngles(neck_tilt_deg=3.0, shoulder_tilt_deg=2.0, spine_lean_deg=2.0)
        score  = detector._compute_score(angles)
        assert score >= 0.85

    def test_bad_neck_scores_low(self, detector):
        angles = PostureAngles(neck_tilt_deg=28.0, shoulder_tilt_deg=2.0, spine_lean_deg=28.0)
        score  = detector._compute_score(angles)
        assert score < 0.5

    def test_score_clamped_to_unit_interval(self, detector):
        angles = PostureAngles(neck_tilt_deg=100.0, shoulder_tilt_deg=100.0, spine_lean_deg=100.0)
        score  = detector._compute_score(angles)
        assert 0.0 <= score <= 1.0

    def test_classification_good(self, detector):
        assert detector._classify(0.9) == "good"

    def test_classification_warning(self, detector):
        assert detector._classify(0.55) == "warning"

    def test_classification_critical(self, detector):
        assert detector._classify(0.25) == "critical"

    def test_calibration_updates_baseline(self, detector):
        detector.start_calibration()
        angles = PostureAngles(neck_tilt_deg=6.0, shoulder_tilt_deg=4.0, spine_lean_deg=5.0)
        # Simulate enough frames
        for _ in range(detector._calibration_frames):
            detector._maybe_finish_calibration(angles)
        assert detector._baseline is not None
        assert abs(detector._baseline.neck_tilt_deg - 6.0) < 0.5