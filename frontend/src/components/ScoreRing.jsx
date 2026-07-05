// src/components/ScoreRing.jsx
import { useEffect, useState } from "react";

const RADIUS = 54;
const CIRC   = 2 * Math.PI * RADIUS;

function getColor(score, alpha = 1) {
  if (score >= 0.65) return `rgba(0, 232, 122, ${alpha})`;
  if (score >= 0.40) return `rgba(240, 165, 0, ${alpha})`;
  return `rgba(255, 59, 78, ${alpha})`;
}

function getLabel(score) {
  if (score >= 0.85) return "OPTIMAL";
  if (score >= 0.65) return "GOOD";
  if (score >= 0.40) return "WARNING";
  return "CRITICAL";
}

export default function ScoreRing({ score = 1.0 }) {
  const [displayed, setDisplayed] = useState(score);

  useEffect(() => {
    const diff = score - displayed;
    if (Math.abs(diff) < 0.001) return;
    const step = diff * 0.15;
    const raf = requestAnimationFrame(() => setDisplayed((d) => d + step));
    return () => cancelAnimationFrame(raf);
  }, [score, displayed]);

  const offset    = CIRC * (1 - displayed);
  const color     = getColor(displayed);
  const dimColor  = getColor(displayed, 0.15);
  const label     = getLabel(displayed);
  const pct       = Math.round(displayed * 100);

  const statusBg = displayed >= 0.65
    ? "rgba(0,232,122,0.12)"
    : displayed >= 0.40
    ? "rgba(240,165,0,0.12)"
    : "rgba(255,59,78,0.12)";

  return (
    <div className="score-ring-wrap">
      <svg
        className="score-ring-svg"
        width="160" height="160"
        viewBox="0 0 160 160"
        style={{ "--ring-color": color }}
      >
        {/* Background ring */}
        <circle
          cx="80" cy="80" r={RADIUS}
          fill="none"
          stroke={dimColor}
          strokeWidth="8"
        />
        {/* Score arc */}
        <circle
          cx="80" cy="80" r={RADIUS}
          fill="none"
          stroke={color}
          strokeWidth="8"
          strokeLinecap="round"
          strokeDasharray={CIRC}
          strokeDashoffset={offset}
          transform="rotate(-90 80 80)"
          style={{ transition: "stroke-dashoffset 0.4s ease, stroke 0.5s" }}
        />
        {/* Centre value */}
        <text
          x="80" y="74"
          textAnchor="middle"
          dominantBaseline="middle"
          fill={color}
          fontSize="26"
          fontFamily="Syne, sans-serif"
          fontWeight="800"
          style={{ transition: "fill 0.5s" }}
        >
          {pct}
        </text>
        <text
          x="80" y="96"
          textAnchor="middle"
          dominantBaseline="middle"
          fill="var(--text-2)"
          fontSize="9"
          fontFamily="JetBrains Mono, monospace"
          letterSpacing="2"
        >
          SCORE
        </text>
      </svg>

      <div className="score-ring-info">
        <div
          className="score-number"
          style={{ color, "--ring-color": color, transition: "color 0.5s" }}
        >
          {pct}<span style={{ fontSize: 22, fontWeight: 400, opacity: 0.5 }}>%</span>
        </div>
        <div className="score-label">POSTURE QUALITY</div>
        <div
          className="score-status"
          style={{
            "--status-bg": statusBg,
            "--status-fg": color,
            background: statusBg,
            color,
          }}
        >
          {label}
        </div>
      </div>
    </div>
  );
}