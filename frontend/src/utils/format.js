// src/utils/format.js
// Shared formatting helpers used across pages.

/**
 * Format a duration in milliseconds → "2h 14m" / "45m 3s"
 */
export function fmtDuration(ms) {
  if (!ms || ms < 0) return "—";
  const totalSec = Math.floor(ms / 1000);
  const h = Math.floor(totalSec / 3600);
  const m = Math.floor((totalSec % 3600) / 60);
  const s = totalSec % 60;
  if (h > 0)  return `${h}h ${m}m`;
  if (m > 0)  return `${m}m ${s}s`;
  return `${s}s`;
}

/**
 * Format a Unix timestamp (seconds) → "14:32:09"
 */
export function fmtTime(ts) {
  return new Date(ts * 1000).toLocaleTimeString([], {
    hour: "2-digit", minute: "2-digit", second: "2-digit",
  });
}

/**
 * Format a Unix timestamp → "Jun 12" / "Today"
 */
export function fmtDate(ts) {
  const d = new Date(ts * 1000);
  const today = new Date();
  if (
    d.getDate()     === today.getDate() &&
    d.getMonth()    === today.getMonth() &&
    d.getFullYear() === today.getFullYear()
  ) return "Today";
  return d.toLocaleDateString([], { month: "short", day: "numeric" });
}

/**
 * "2 minutes ago" / "just now"
 */
export function timeAgo(tsSecs) {
  const diff = Math.floor(Date.now() / 1000 - tsSecs);
  if (diff < 10)  return "just now";
  if (diff < 60)  return `${diff}s ago`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  return `${Math.floor(diff / 3600)}h ago`;
}

/**
 * Returns Tailwind-style colour token name for a posture score.
 */
export function scoreClass(score) {
  if (score >= 0.65) return "accent";
  if (score >= 0.40) return "warn";
  return "crit";
}

/**
 * Returns the CSS variable for a posture score.
 */
export function scoreColor(score) {
  if (score >= 0.65) return "var(--good)";
  if (score >= 0.40) return "var(--warn)";
  return "var(--crit)";
}

/**
 * Returns {bg, fg} style for a score pill.
 */
export function scorePillStyle(score) {
  const fg = scoreColor(score);
  const bg =
    score >= 0.65 ? "rgba(0,232,122,0.12)"
    : score >= 0.40 ? "rgba(240,165,0,0.12)"
    : "rgba(255,59,78,0.12)";
  return { color: fg, background: bg };
}

/**
 * Clamp a number between min and max.
 */
export function clamp(val, min, max) {
  return Math.min(Math.max(val, min), max);
}

/**
 * Moving average over the last `window` items of an array of numbers.
 */
export function movingAvg(arr, window = 5) {
  if (!arr.length) return [];
  return arr.map((_, i) => {
    const slice = arr.slice(Math.max(0, i - window + 1), i + 1);
    return slice.reduce((a, b) => a + b, 0) / slice.length;
  });
}