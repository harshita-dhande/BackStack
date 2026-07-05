// src/components/NudgeToasts.jsx
import { useStore } from "../store/useStore";

const SEVERITY_META = {
  gentle_nudge:   { label: "MICRO-NUDGE",   color: "var(--good)" },
  firm_nudge:     { label: "POSTURE ALERT", color: "var(--warn)" },
  break_reminder: { label: "BREAK TIME",    color: "var(--crit)" },
};

function timeAgo(ts) {
  const diff = Math.floor((Date.now() / 1000) - ts);
  if (diff < 60) return `${diff}s ago`;
  return `${Math.floor(diff / 60)}m ago`;
}

export default function NudgeToasts() {
  const { nudges, dismissNudge } = useStore();

  if (!nudges.length) return null;

  return (
    <div className="nudge-container">
      {nudges.map((n) => {
        const meta  = SEVERITY_META[n.severity] ?? SEVERITY_META.gentle_nudge;
        return (
          <div
            key={n.id}
            className="nudge-toast"
            style={{ "--toast-accent": meta.color }}
          >
            <div className="nudge-header">
              <span className="nudge-badge">{meta.label}</span>
              <button
                className="nudge-dismiss"
                onClick={() => dismissNudge(n.id)}
                title="Dismiss"
              >
                ×
              </button>
            </div>
            <p className="nudge-msg">{n.message}</p>
            {n.app && n.app !== "Unknown" && (
              <div className="nudge-app">
                via {n.app} · {timeAgo(n.timestamp)}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}