// src/pages/History.jsx
import { useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, ResponsiveContainer, Tooltip } from "recharts";

function fmtDate(ts) {
  return new Date(ts * 1000).toLocaleDateString([], { month: "short", day: "numeric" });
}

function fmtDur(start, end) {
  if (!end) return "ongoing";
  const mins = Math.round((end - start) / 60);
  if (mins < 60) return `${mins}m`;
  return `${Math.floor(mins / 60)}h ${mins % 60}m`;
}

function ScorePill({ score }) {
  const color = score >= 0.65 ? "var(--good)" : score >= 0.40 ? "var(--warn)" : "var(--crit)";
  const bg    = score >= 0.65 ? "rgba(0,232,122,0.12)" : score >= 0.40 ? "rgba(240,165,0,0.12)" : "rgba(255,59,78,0.12)";
  return (
    <span className="session-score-pill" style={{ background: bg, color }}>
      {Math.round(score * 100)}%
    </span>
  );
}

export default function History() {
  const [sessions, setSessions] = useState([]);
  const [loading,  setLoading]  = useState(true);

  useEffect(() => {
    fetch("/api/sessions?limit=30")
      .then(r => r.json())
      .then(d => { setSessions(d.sessions ?? []); setLoading(false); })
      .catch(() => setLoading(false));
  }, []);

  const chartData = sessions
    .filter(s => s.end_time)
    .slice(0, 14)
    .reverse()
    .map(s => ({
      label: fmtDate(s.start_time),
      score: Math.round((s.avg_posture_score ?? 0) * 100),
    }));

  return (
    <div className="main-content fade-in">

      {chartData.length > 0 && (
        <div className="card">
          <div className="card-title">AVG SCORE · LAST 14 SESSIONS</div>
          <ResponsiveContainer width="100%" height={140}>
            <BarChart data={chartData} margin={{ top: 4, right: 0, bottom: 0, left: -20 }}>
              <XAxis dataKey="label" tick={{ fontSize: 10, fill: "var(--text-2)" }} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: "var(--text-2)" }} />
              <Tooltip
                formatter={(v) => [`${v}%`, "Avg Score"]}
                contentStyle={{
                  background: "var(--bg-2)",
                  border: "1px solid var(--border-hi)",
                  borderRadius: 4,
                  fontSize: 11,
                }}
              />
              <Bar
                dataKey="score"
                fill="var(--accent)"
                opacity={0.8}
                radius={[2, 2, 0, 0]}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      <div className="card">
        <div className="card-title">SESSION HISTORY</div>

        {loading && (
          <div style={{ color: "var(--text-2)", fontSize: 12, padding: "16px 0" }}>
            Loading…
          </div>
        )}

        {!loading && sessions.length === 0 && (
          <div style={{ color: "var(--text-2)", fontSize: 12, padding: "24px 0", textAlign: "center" }}>
            No completed sessions yet. Keep the guardian running and come back!
          </div>
        )}

        {sessions.map((s) => (
          <div className="session-row" key={s.session_id}>
            <ScorePill score={s.avg_posture_score ?? 0} />
            <span style={{ color: "var(--text-0)", flex: 1 }}>
              {fmtDate(s.start_time)}
            </span>
            <span style={{ color: "var(--text-2)" }}>
              {fmtDur(s.start_time, s.end_time)}
            </span>
            <span style={{ color: "var(--text-2)" }}>
              {s.nudges_sent ?? 0} nudges
            </span>
            <span style={{
              color: "var(--text-2)",
              fontSize: 10,
              maxWidth: 140,
              overflow: "hidden",
              textOverflow: "ellipsis",
              whiteSpace: "nowrap",
            }}>
              {s.session_id?.slice(0, 8)}…
            </span>
          </div>
        ))}
      </div>

    </div>
  );
}