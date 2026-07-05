// src/components/AngleBars.jsx

const MAX_DEG = { neck_tilt: 30, shoulder_tilt: 25, spine_lean: 25 };
const LABELS  = {
  neck_tilt:     "Neck Tilt",
  shoulder_tilt: "Shoulder",
  spine_lean:    "Spine Lean",
};

function barColor(ratio) {
  if (ratio < 0.35) return "var(--good)";
  if (ratio < 0.70) return "var(--warn)";
  return "var(--crit)";
}

export default function AngleBars({ angles = {} }) {
  return (
    <div className="angle-grid">
      {Object.entries(LABELS).map(([key, label]) => {
        const deg   = angles[key] ?? 0;
        const max   = MAX_DEG[key];
        const ratio = Math.min(deg / max, 1);
        const color = barColor(ratio);
        const width = `${Math.round(ratio * 100)}%`;

        return (
          <div className="angle-row" key={key}>
            <span className="angle-name">{label}</span>
            <div className="angle-bar-track">
              <div
                className="angle-bar-fill"
                style={{ width, background: color, transition: "width 0.4s ease, background 0.4s" }}
              />
            </div>
            <span className="angle-val" style={{ color }}>
              {deg.toFixed(1)}°
            </span>
          </div>
        );
      })}
    </div>
  );
}