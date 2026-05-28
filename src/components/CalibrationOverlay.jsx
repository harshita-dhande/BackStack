// src/components/CalibrationOverlay.jsx
import { useStore } from "../store/useStore";

export default function CalibrationOverlay() {
  const { calibrating, calibProgress } = useStore();

  if (!calibrating) return null;

  return (
    <div className="calib-overlay">
      <div className="calib-box">
        <div className="calib-title">Calibrating Baseline</div>
        <p style={{ color: "var(--text-1)", fontSize: 13, lineHeight: 1.7 }}>
          Sit in your best upright posture and hold still.<br />
          BlazePose is capturing your personal alignment baseline.
        </p>

        <div className="calib-bar-track">
          <div className="calib-bar-fill" style={{ width: `${calibProgress}%` }} />
        </div>

        <div style={{ fontSize: 11, color: "var(--text-2)" }}>
          {calibProgress < 100
            ? `Sampling… ${Math.round(calibProgress)}%`
            : "✓ Baseline locked"}
        </div>

        <div style={{
          marginTop: 20,
          padding: "10px 14px",
          background: "var(--bg-0)",
          border: "1px solid var(--border)",
          borderRadius: "var(--r-sm)",
          fontSize: 11,
          color: "var(--text-2)",
          textAlign: "left",
        }}>
          <strong style={{ color: "var(--accent)" }}>Tip:</strong> Your calibrated angles become
          the personal zero-point. All subsequent posture scoring is relative to this baseline.
        </div>
      </div>
    </div>
  );
}