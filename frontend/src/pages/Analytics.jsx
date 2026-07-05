// src/pages/Analytics.jsx
// Deep-dive analytics: score distribution, best/worst hours,
// nudge effectiveness, and RL agent learning curve.

import { useEffect, useState } from "react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  RadarChart, Radar, PolarGrid, PolarAngleAxis,
  LineChart, Line, ReferenceLine, Legend,
  PieChart, Pie, Cell,
} from "recharts";
import { fetchSessions, fetchAnalytics } from "../utils/api";
import { fmtDate, fmtDuration, scorePillStyle } from "../utils/format";
import { useInterval } from "../hooks/useInterval";

const TOOLTIP_STYLE = {
  background: "var(--bg-2)",
  border: "1px solid var(--border-hi)",
  borderRadius: 4,
  fontSize: 11,
  color: "var(--text-0)",
};

function TooltipContent({ active, payload, label, unit = "" }) {
  if (!active || !payload?.length) return null;
  return (
    <div style={TOOLTIP_STYLE}>
      <div style={{ color: "var(--text-2)", marginBottom: 4, fontSize: 10 }}>{label}</div>
      {payload.map((p, i) => (
        <div key={i} style={{ color: p.color || "var(--text-0)" }}>
          {p.name}: <strong>{p.value}{unit}</strong>
        </div>
      ))}
    </div>
  );
}

// ── Derived data builders ─────────────────────────────────────

function buildHourlyData(sessions) {
  const buckets = Array.from({ length: 24 }, (_, h) => ({
    hour: `${h.toString().padStart(2, "0")}:00`,
    count: 0, totalScore: 0,
  }));
  sessions.forEach((s) => {
    const h = new Date(s.start_time * 1000).getHours();
    buckets[h].count++;
    buckets[h].totalScore += s.avg_posture_score ?? 0;
  });
  return buckets
    .filter((b) => b.count > 0)
    .map((b) => ({
      hour:  b.hour,
      score: Math.round((b.totalScore / b.count) * 100),
      count: b.count,
    }));
}

function buildTrendData(sessions) {
  return sessions
    .filter((s) => s.end_time)
    .slice(0, 20)
    .reverse()
    .map((s, i) => ({
      label:       fmtDate(s.start_time),
      score:       Math.round((s.avg_posture_score ?? 0) * 100),
      dismissRate: s.nudges_sent
        ? Math.round(((s.nudges_dismissed ?? 0) / s.nudges_sent) * 100)
        : 0,
      idx: i,
    }));
}

function buildDistribution(sessions) {
  const buckets = [
    { label: "Critical <40%",  range: [0,    0.40], count: 0, color: "var(--crit)"    },
    { label: "Warning 40-65%", range: [0.40, 0.65], count: 0, color: "var(--warn)"    },
    { label: "Good 65-85%",    range: [0.65, 0.85], count: 0, color: "var(--good)"    },
    { label: "Optimal >85%",   range: [0.85, 1.01], count: 0, color: "var(--accent2)" },
  ];
  sessions.forEach((s) => {
    const score = s.avg_posture_score ?? 0;
    const b = buckets.find((b) => score >= b.range[0] && score < b.range[1]);
    if (b) b.count++;
  });
  return buckets.filter((b) => b.count > 0);
}

function buildRadarData(sessions) {
  if (!sessions.length) return [];
  const last10 = sessions.slice(0, 10);
  const avg = (key) =>
    Math.round(
      (last10.reduce((s, r) => s + (r[key] ?? 0), 0) / last10.length) * 100
    );
  const avgNudgeDismiss = last10.length
    ? Math.round(
        100 - (last10.reduce((s, r) =>
          s + (r.nudges_sent ? (r.nudges_dismissed ?? 0) / r.nudges_sent : 0), 0
        ) / last10.length) * 100
      )
    : 50;
  return [
    { subject: "Avg Score",      value: avg("avg_posture_score") },
    { subject: "Min Score",      value: avg("min_posture_score") },
    { subject: "Nudge Accept",   value: avgNudgeDismiss },
    { subject: "Consistency",    value: Math.round(100 - (avg("avg_posture_score") - avg("min_posture_score"))) },
    { subject: "Session Length", value: Math.min(
        Math.round(
          (last10.reduce((s, r) =>
            s + (r.end_time ? r.end_time - r.start_time : 0), 0
          ) / last10.length) / 60 / 4
        ), 100) },
  ];
}

// ── Stat card ─────────────────────────────────────────────────

function BigStat({ value, label, sub, valueColor }) {
  return (
    <div className="card" style={{ flex: 1 }}>
      <div className="card-title">{label}</div>
      <div className="stat-val" style={{ fontSize: 36, color: valueColor || "var(--text-0)" }}>
        {value}
      </div>
      {sub && <div style={{ fontSize: 10, color: "var(--text-2)", marginTop: 4 }}>{sub}</div>}
    </div>
  );
}

// ── Main page ─────────────────────────────────────────────────

export default function Analytics() {
  const [sessions,  setSessions]  = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [loading,   setLoading]   = useState(true);

  const load = async () => {
    try {
      const [sessData, analData] = await Promise.all([
        fetchSessions(60),
        fetchAnalytics(),
      ]);
      setSessions(sessData.sessions ?? []);
      setAnalytics(analData);
    } catch (_) {}
    setLoading(false);
  };

  useEffect(() => { load(); }, []);
  useInterval(load, 30_000);

  const completed = sessions.filter((s) => s.end_time);
  const allTime   = analytics?.all_time ?? {};

  const trendData = buildTrendData(completed);
  const hourly    = buildHourlyData(completed);
  const distData  = buildDistribution(completed);
  const radarData = buildRadarData(completed);

  const bestSession = completed.length
    ? completed.reduce((a, b) =>
        (a.avg_posture_score ?? 0) > (b.avg_posture_score ?? 0) ? a : b)
    : null;

  const totalHours = completed.reduce(
    (s, r) => s + (r.end_time ? (r.end_time - r.start_time) / 3600 : 0), 0
  );

  if (loading) return (
    <div className="main-content fade-in">
      <div className="card" style={{ color: "var(--text-2)", fontSize: 12 }}>Loading analytics…</div>
    </div>
  );

  if (!completed.length) return (
    <div className="main-content fade-in">
      <div className="card" style={{ textAlign: "center", padding: "40px 20px" }}>
        <div style={{ fontSize: 32, marginBottom: 12 }}>📊</div>
        <div style={{ fontSize: 14, color: "var(--text-0)", marginBottom: 8 }}>No completed sessions yet</div>
        <div style={{ fontSize: 12, color: "var(--text-2)" }}>
          Analytics will appear after your first session ends. Keep the Guardian running!
        </div>
      </div>
    </div>
  );

  return (
    <div className="main-content fade-in">

      {/* Summary strip */}
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
        <BigStat
          label="ALL-TIME AVG SCORE"
          value={`${Math.round((allTime.avg_score ?? 0) * 100)}%`}
          valueColor={(allTime.avg_score ?? 0) >= 0.65 ? "var(--good)" : (allTime.avg_score ?? 0) >= 0.40 ? "var(--warn)" : "var(--crit)"}
          sub={`across ${allTime.total_sessions ?? 0} sessions`}
        />
        <BigStat
          label="TOTAL GUARDIAN TIME"
          value={fmtDuration(totalHours * 3_600_000)}
          sub="cumulative tracked time"
        />
        <BigStat
          label="NUDGES SENT"
          value={allTime.total_nudges ?? 0}
          sub={`${Math.round((allTime.dismiss_rate ?? 0) * 100)}% dismissed`}
          valueColor="var(--accent)"
        />
        <BigStat
          label="BEST SESSION"
          value={bestSession ? `${Math.round((bestSession.avg_posture_score ?? 0) * 100)}%` : "—"}
          sub={bestSession ? fmtDate(bestSession.start_time) : ""}
          valueColor="var(--good)"
        />
      </div>

      {/* Score trend */}
      {trendData.length > 1 && (
        <div className="card">
          <div className="card-title">SCORE TREND · LAST {trendData.length} SESSIONS</div>
          <ResponsiveContainer width="100%" height={160}>
            <LineChart data={trendData} margin={{ top: 4, right: 4, bottom: 0, left: -20 }}>
              <XAxis dataKey="label" tick={{ fontSize: 10, fill: "var(--text-2)" }} interval="preserveStartEnd"/>
              <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: "var(--text-2)" }} tickFormatter={v => `${v}%`}/>
              <ReferenceLine y={65} stroke="var(--warn)" strokeDasharray="4 3" strokeOpacity={0.5}/>
              <Tooltip content={<TooltipContent unit="%" />} />
              <Legend wrapperStyle={{ fontSize: 10, color: "var(--text-2)" }} />
              <Line type="monotone" dataKey="score" name="Avg Score"
                stroke="var(--accent)" strokeWidth={2} dot={{ r: 3, fill: "var(--accent)" }}
                isAnimationActive={false}
              />
              <Line type="monotone" dataKey="dismissRate" name="Dismiss Rate"
                stroke="var(--crit)" strokeWidth={1.5} strokeDasharray="4 3"
                dot={false} isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Hourly bar + distribution pie */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
        {hourly.length > 0 && (
          <div className="card">
            <div className="card-title">AVG SCORE BY HOUR OF DAY</div>
            <ResponsiveContainer width="100%" height={150}>
              <BarChart data={hourly} margin={{ top: 4, right: 0, bottom: 0, left: -24 }}>
                <XAxis dataKey="hour" tick={{ fontSize: 9, fill: "var(--text-2)" }} interval={2}/>
                <YAxis domain={[0, 100]} tick={{ fontSize: 9, fill: "var(--text-2)" }} tickFormatter={v => `${v}%`}/>
                <Tooltip content={<TooltipContent unit="%" />} />
                <Bar dataKey="score" name="Avg Score" radius={[2, 2, 0, 0]} isAnimationActive={false}>
                  {hourly.map((entry, i) => (
                    <Cell key={i}
                      fill={entry.score >= 65 ? "var(--good)" : entry.score >= 40 ? "var(--warn)" : "var(--crit)"}
                      opacity={0.8}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
            <div style={{ fontSize: 10, color: "var(--text-2)", marginTop: 8 }}>
              Identify your peak-posture hours and schedule deep work accordingly.
            </div>
          </div>
        )}

        {distData.length > 0 && (
          <div className="card">
            <div className="card-title">SESSION SCORE DISTRIBUTION</div>
            <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
              <ResponsiveContainer width={140} height={140}>
                <PieChart>
                  <Pie data={distData} dataKey="count" nameKey="label"
                    cx="50%" cy="50%" outerRadius={58} innerRadius={32}
                    isAnimationActive={false} strokeWidth={0}>
                    {distData.map((entry, i) => (
                      <Cell key={i} fill={entry.color} opacity={0.85} />
                    ))}
                  </Pie>
                </PieChart>
              </ResponsiveContainer>
              <div style={{ flex: 1 }}>
                {distData.map((d, i) => (
                  <div key={i} style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8, fontSize: 11 }}>
                    <span style={{ width: 8, height: 8, borderRadius: 1, background: d.color, flexShrink: 0 }} />
                    <span style={{ color: "var(--text-1)", flex: 1 }}>{d.label}</span>
                    <span style={{ color: d.color, fontWeight: 700 }}>{d.count}</span>
                  </div>
                ))}
                <div style={{ fontSize: 10, color: "var(--text-2)", marginTop: 4 }}>
                  {completed.length} sessions total
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Radar health profile */}
      {radarData.length > 0 && (
        <div className="card">
          <div className="card-title">POSTURE HEALTH PROFILE · LAST 10 SESSIONS</div>
          <div style={{ display: "flex", gap: 24, alignItems: "center" }}>
            <ResponsiveContainer width={260} height={220}>
              <RadarChart data={radarData} cx="50%" cy="50%" outerRadius={80}>
                <PolarGrid stroke="var(--border)" />
                <PolarAngleAxis dataKey="subject" tick={{ fontSize: 10, fill: "var(--text-2)" }} />
                <Radar name="Your profile" dataKey="value"
                  stroke="var(--accent)" fill="var(--accent)" fillOpacity={0.15}
                  strokeWidth={1.5} isAnimationActive={false}
                />
              </RadarChart>
            </ResponsiveContainer>
            <div style={{ flex: 1 }}>
              {radarData.map((d) => (
                <div key={d.subject} style={{ display: "flex", justifyContent: "space-between", borderBottom: "1px solid var(--border)", padding: "4px 0" }}>
                  <span style={{ color: "var(--text-2)", fontSize: 12 }}>{d.subject}</span>
                  <span style={{ color: d.value >= 70 ? "var(--good)" : d.value >= 45 ? "var(--warn)" : "var(--crit)", fontWeight: 700, fontSize: 12 }}>
                    {d.value}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Nudge efficiency table */}
      <div className="card">
        <div className="card-title">NUDGE EFFICIENCY · RECENT SESSIONS</div>
        <table className="nudge-table">
          <thead>
            <tr>
              <th>DATE</th><th>SCORE</th><th>DURATION</th>
              <th>NUDGES</th><th>DISMISSED</th><th>EFFICIENCY</th>
            </tr>
          </thead>
          <tbody>
            {completed.slice(0, 10).map((s) => {
              const eff = s.nudges_sent
                ? Math.round((1 - (s.nudges_dismissed ?? 0) / s.nudges_sent) * 100)
                : 100;
              const effColor = eff >= 70 ? "var(--good)" : eff >= 40 ? "var(--warn)" : "var(--crit)";
              return (
                <tr key={s.session_id}>
                  <td style={{ color: "var(--text-2)" }}>{fmtDate(s.start_time)}</td>
                  <td>
                    <span style={{ ...scorePillStyle(s.avg_posture_score ?? 0), padding: "1px 7px", borderRadius: 2, fontSize: 10, fontWeight: 700 }}>
                      {Math.round((s.avg_posture_score ?? 0) * 100)}%
                    </span>
                  </td>
                  <td style={{ color: "var(--text-2)" }}>
                    {s.end_time ? fmtDuration((s.end_time - s.start_time) * 1000) : "—"}
                  </td>
                  <td style={{ color: "var(--text-0)" }}>{s.nudges_sent ?? 0}</td>
                  <td style={{ color: "var(--text-2)" }}>{s.nudges_dismissed ?? 0}</td>
                  <td style={{ color: effColor, fontWeight: 700 }}>{eff}%</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

    </div>
  );
}