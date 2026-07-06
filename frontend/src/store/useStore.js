// src/store/useStore.js
import { create } from "zustand";

export const useStore = create((set, get) => ({
  // ── Connection ──────────────────────────────────────────────
  wsPosture: null,
  wsNudge:   null,
  connected: false,

  // ── Posture frame ───────────────────────────────────────────
  postureScore:   1.0,
  alertLevel:     "good",
  angles: { neck_tilt: 0, shoulder_tilt: 0, spine_lean: 0 },
  frameB64:       null,
  activeApp:      "—",
  consecutiveBad: 0,

  // ── Score history (last 120 points @ 1/s) ───────────────────
  scoreHistory: [],

  // ── Nudges ──────────────────────────────────────────────────
  nudges: [],           // active toasts
  nudgeLog: [],         // full history

  // ── Session ─────────────────────────────────────────────────
  sessionStart: null,
  analytics:    null,
  health:       null,

  // ── UI ──────────────────────────────────────────────────────
  page:          "dashboard",
  calibrating:   false,
  calibProgress: 0,
  monitoringEnabled: true,

  // ── Actions ─────────────────────────────────────────────────

  setPage: (page) => set({ page }),
  toggleMonitoring: () => set((s) => ({ monitoringEnabled: !s.monitoringEnabled })),

  onFrame: (data) => {
    const prev = get();
    const bad = data.alert_level !== "good"
      ? prev.consecutiveBad + 1
      : 0;

    const now = Date.now() / 1000;
    const history = [
      ...prev.scoreHistory,
      { t: now, score: data.posture_score }
    ].slice(-120);

    set({
      postureScore:   data.posture_score,
      alertLevel:     data.alert_level,
      angles:         data.angles,
      frameB64:       data.frame_b64,
      activeApp:      data.active_app,
      consecutiveBad: bad,
      scoreHistory:   history,
    });
  },

  addNudge: (nudge) => {
    const id = Date.now();
    set((s) => ({
      nudges:   [...s.nudges, { ...nudge, id }],
      nudgeLog: [{ ...nudge, id }, ...s.nudgeLog].slice(0, 100),
    }));
    // Auto-dismiss after 12 s
    setTimeout(() => get().dismissNudge(id), 12_000);
  },

  dismissNudge: (id) => {
    const nudge = get().nudges.find((n) => n.id === id);
    const severity = nudge?.severity || "gentle_nudge";
    set((s) => ({ nudges: s.nudges.filter((n) => n.id !== id) }));
    // Send feedback to backend
    fetch("/api/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        action:        severity,
        dismissed:     true,
        score_before:  get().postureScore,
        score_after:   get().postureScore,
        was_deep_work: false,
      }),
    }).catch(() => {});
  },

  startCalibration: async () => {
    set({ calibrating: true, calibProgress: 0 });
    await fetch("/api/calibrate", { method: "POST" });

    let progress = 0;
    const iv = setInterval(() => {
      progress += 100 / 60;   // 60 ticks = 2 s
      set({ calibProgress: Math.min(progress, 100) });
      if (progress >= 100) {
        clearInterval(iv);
        setTimeout(() => set({ calibrating: false, calibProgress: 0 }), 400);
      }
    }, 33);
  },

  fetchAnalytics: async () => {
    try {
      const r = await fetch("/api/analytics");
      const data = await r.json();
      set({ analytics: data });
    } catch (_) {}
  },

  fetchHealth: async () => {
    try {
      const r = await fetch("/api/health");
      const data = await r.json();
      set({ health: data });
    } catch (_) {}
  },

  connectWebSockets: () => {
    const base = `ws://${window.location.host}`;

    // Posture stream
    const wsP = new WebSocket(`${base}/ws/posture`);
    wsP.onopen    = () => set({ connected: true, sessionStart: Date.now() });
    wsP.onclose   = () => set({ connected: false });
    wsP.onmessage = (e) => {
      const data = JSON.parse(e.data);
      if (data.type === "frame") get().onFrame(data);
    };

    // Nudge channel
    const wsN = new WebSocket(`${base}/ws/nudges`);
    wsN.onmessage = (e) => {
      const data = JSON.parse(e.data);
      if (data.type === "nudge") get().addNudge(data);
    };

    set({ wsPosture: wsP, wsNudge: wsN });
  },
}));