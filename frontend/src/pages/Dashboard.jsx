// src/pages/Dashboard.jsx
import { useEffect } from "react";
import { useStore } from "../store/useStore";
import ScoreRing  from "../components/ScoreRing";
import AngleBars  from "../components/AngleBars";
import CameraFeed from "../components/CameraFeed";
import ScoreChart from "../components/ScoreChart";

function StatTile({ value, label, cls = "" }) {
  return (
    <div className="stat-tile card">
      <div className={`stat-val ${cls}`}>{value}</div>
      <div className="stat-key">{label}</div>
    </div>
  );
}

function fmtDuration(ms) {
  if (!ms) return "—";
  const s = Math.floor(ms / 1000);
  const m = Math.floor(s / 60);
  const h = Math.floor(m / 60);
  if (h > 0) return `${h}h ${m % 60}m`;
  return `${m}m ${s % 60}s`;
}

export default function Dashboard() {
  const {
    postureScore, alertLevel, angles,
    scoreHistory, consecutiveBad,
    sessionStart, activeApp,
    analytics, fetchAnalytics, startCalibration,
  } = useStore();

  useEffect(() => {
    fetchAnalytics();
    const iv = setInterval(fetchAnalytics, 30_000);
    return () => clearInterval(iv);
  }, []);

  const sessionDur = sessionStart ? Date.now() - sessionStart : 0;
  const avgScore   = analytics?.current?.avg_score_now ?? postureScore;
  const allTime    = analytics?.all_time ?? {};

  const badPct = scoreHistory.length
    ? Math.round(scoreHistory.filter(s => s.score < 0.65).length / scoreHistory.length * 100)
    : 0;

  return (
    <div className="main-content fade-in">

      {/* ── Row 1: score + camera ─────────────────────────────── */}
      <div className="dash-grid">
        <div className="card dash-grid-2" style={{ gridColumn: "span 2" }}>
          <div className="card-title">POSTURE ANALYSIS · LIVE</div>
          <ScoreRing score={postureScore} />
          <div style={{ marginTop: 20 }}>
            <div className="card-title" style={{ marginBottom: 10 }}>JOINT DEVIATION</div>
            <AngleBars angles={angles} />
          </div>
          <div style={{ marginTop: 16, display: "flex", gap: 10 }}>
            <button className="btn btn-accent" onClick={startCalibration}>
              ⊕ Calibrate Baseline
            </button>
            <span style={{ fontSize: 11, color: "var(--text-2)", alignSelf: "center" }}>
              Active app: <strong style={{ color: "var(--text-1)" }}>{activeApp}</strong>
            </span>
          </div>
        </div>

        <div className="card">
          <div className="card-title">SKELETON FEED</div>
          <CameraFeed />
          <div style={{ marginTop: 10, fontSize: 10, color: "var(--text-2)" }}>
            BlazePose Full · 33-point skeleton · 30fps
          </div>
        </div>
      </div>

      {/* ── Row 2: stat tiles ─────────────────────────────────── */}
      <div className="dash-grid">
        <StatTile
          value={`${Math.round(avgScore * 100)}%`}
          label="AVG SCORE (5 MIN)"
          cls={avgScore >= 0.65 ? "accent" : avgScore >= 0.40 ? "warn" : "crit"}
        />
        <StatTile
          value={consecutiveBad}
          label="CONSEC. BAD FRAMES"
          cls={consecutiveBad > 60 ? "crit" : consecutiveBad > 20 ? "warn" : ""}
        />
        <StatTile
          value={`${badPct}%`}
          label="POOR POSTURE TIME"
          cls={badPct > 40 ? "crit" : badPct > 20 ? "warn" : "accent"}
        />
        <StatTile
          value={fmtDuration(sessionDur)}
          label="SESSION DURATION"
        />
        <StatTile
          value={allTime.total_sessions ?? "—"}
          label="ALL-TIME SESSIONS"
        />
        <StatTile
          value={allTime.total_nudges ?? "—"}
          label="TOTAL NUDGES SENT"
        />
      </div>

      {/* ── Row 3: score chart ────────────────────────────────── */}
      <div className="card">
        <div className="card-title">POSTURE SCORE · LAST 2 MINUTES</div>
        <ScoreChart data={scoreHistory} />
        <div style={{
          display: "flex", gap: 20, marginTop: 12,
          fontSize: 10, color: "var(--text-2)"
        }}>
          <span style={{ color: "var(--good)" }}>▬ Good (≥65%)</span>
          <span style={{ color: "var(--warn)" }}>▬ Warning (≥40%)</span>
          <span style={{ color: "var(--crit)" }}>▬ Critical (&lt;40%)</span>
        </div>
      </div>

    </div>
  );
}