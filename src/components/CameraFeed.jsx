// src/components/CameraFeed.jsx
import { useStore } from "../store/useStore";

export default function CameraFeed() {
  const { frameB64, alertLevel, activeApp, connected } = useStore();

  if (!connected || !frameB64) {
    return (
      <div className="camera-wrap">
        <div className="camera-placeholder">
          <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="var(--text-2)" strokeWidth="1.5">
            <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/>
            <circle cx="12" cy="13" r="4"/>
          </svg>
          <span>{connected ? "Waiting for camera…" : "Backend offline"}</span>
        </div>
      </div>
    );
  }

  const borderColor = alertLevel === "good"
    ? "var(--good)"
    : alertLevel === "warning"
    ? "var(--warn)"
    : "var(--crit)";

  return (
    <div
      className="camera-wrap"
      style={{ borderColor, transition: "border-color 0.5s" }}
    >
      <img
        className="camera-img"
        src={`data:image/jpeg;base64,${frameB64}`}
        alt="BlazePose skeleton overlay"
      />
      <div className="camera-overlay">
        BlazePose · {activeApp !== "Unknown" ? activeApp : "—"}
      </div>
    </div>
  );
}