// src/pages/NudgeLog.jsx
import { useStore } from "../store/useStore";

const SEVERITY_META = {
  gentle_nudge:   { label: "MICRO",  color: "var(--good)" },
  firm_nudge:     { label: "FIRM",   color: "var(--warn)" },
  break_reminder: { label: "BREAK",  color: "var(--crit)" },
};

function timeStr(ts) {
  return new Date(ts * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function ScorePill({ score }) {
  const color = score >= 0.65 ? "var(--good)" : score >= 0.40 ? "var(--warn)" : "var(--crit)";
  const bg    = score >= 0.65 ? "rgba(0,232,122,0.12)" : score >= 0.40 ? "rgba(240,165,0,0.12)" : "rgba(255,59,78,0.12)";
  return (
    <span style={{
      background: bg, color,
      padding: "2px 8px", borderRadius: 2,
      fontSize: 10, fontWeight: 700,
    }}>
      {Math.round(score * 100)}%
    </span>
  );
}

export default function NudgeLog() {
  const { nudgeLog } = useStore();

  return (
    <div className="main-content fade-in">
      <div className="card">
        <div className="card-title">NUDGE HISTORY · THIS SESSION</div>

        {nudgeLog.length === 0 ? (
          <div style={{ color: "var(--text-2)", fontSize: 12, padding: "24px 0", textAlign: "center" }}>
            No nudges fired yet.
            <br /><br />
            The RL agent will trigger interventions when your posture drops.
          </div>
        ) : (
          <table className="nudge-table">
            <thead>
              <tr>
                <th>TIME</th>
                <th>TYPE</th>
                <th>SCORE</th>
                <th>APP</th>
                <th>MESSAGE</th>
              </tr>
            </thead>
            <tbody>
              {nudgeLog.map((n) => {
                const meta = SEVERITY_META[n.severity] ?? SEVERITY_META.gentle_nudge;
                return (
                  <tr key={n.id}>
                    <td style={{ color: "var(--text-2)", whiteSpace: "nowrap" }}>
                      {timeStr(n.timestamp)}
                    </td>
                    <td>
                      <span style={{
                        color: meta.color,
                        fontSize: 9,
                        letterSpacing: 2,
                        fontWeight: 700,
                      }}>
                        {meta.label}
                      </span>
                    </td>
                    <td><ScorePill score={n.score ?? 1} /></td>
                    <td style={{ color: "var(--text-2)" }}>{n.app ?? "—"}</td>
                    <td style={{ maxWidth: 340, color: "var(--text-0)" }}>{n.message}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      <div className="card">
        <div className="card-title">RL AGENT · HOW IT LEARNS</div>
        <div style={{ fontSize: 12, color: "var(--text-1)", lineHeight: 1.8, maxWidth: 600 }}>
          Every nudge you dismiss sends a <strong style={{ color: "var(--crit)" }}>−0.5</strong> reward signal.
          Every nudge that results in a posture improvement earns up to <strong style={{ color: "var(--good)" }}>+1.3</strong>.
          Deep-work interruptions are penalised <strong style={{ color: "var(--warn)" }}>−0.2</strong>.
          <br /><br />
          The PPO agent updates its weights locally every 64 transitions — no data leaves your machine.
          Weights persist across sessions in <code style={{ color: "var(--accent)" }}>rl_brain/weights/ppo_posture.pt</code>.
        </div>
      </div>
    </div>
  );
}