// src/utils/api.js
// ─────────────────────────────────────────────────────────────
// Typed wrappers around the FastAPI REST endpoints.
// All functions return parsed JSON or throw on network error.

const BASE = "/api";

async function req(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText} — ${path}`);
  return res.json();
}

// ── Health ────────────────────────────────────────────────────
export const fetchHealth = () => req("/health");

// ── Sessions ──────────────────────────────────────────────────
export const fetchSessions  = (limit = 30) => req(`/sessions?limit=${limit}`);
export const fetchSession   = (id)          => req(`/sessions/${id}`);

// ── Analytics ─────────────────────────────────────────────────
export const fetchAnalytics = () => req("/analytics");

// ── Settings ──────────────────────────────────────────────────
export const fetchSettings  = ()      => req("/settings");
export const saveSettings   = (body)  => req("/settings", {
  method: "PUT",
  body: JSON.stringify(body),
});

// ── Calibration ───────────────────────────────────────────────
export const startCalibration = () => req("/calibrate", { method: "POST" });

// ── RL feedback ───────────────────────────────────────────────
export const sendFeedback = (payload) => req("/feedback", {
  method: "POST",
  body: JSON.stringify(payload),
});