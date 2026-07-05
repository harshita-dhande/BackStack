// src/hooks/usePostureSocket.js
// ─────────────────────────────────────────────────────────────
// Manages the two WebSocket connections (posture stream + nudge channel).
// Auto-reconnects with exponential backoff on disconnect.
// Kept separate from the Zustand store so the store stays pure state.

import { useEffect, useRef, useCallback } from "react";
import { useStore } from "../store/useStore";

const RECONNECT_BASE_MS = 1_000;
const RECONNECT_MAX_MS  = 16_000;
const WS_BASE = () =>
  `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}`;

export function usePostureSocket() {
  const { onFrame, addNudge, fetchHealth } = useStore();

  const postureWsRef = useRef(null);
  const nudgeWsRef   = useRef(null);
  const pRetry       = useRef(0);
  const nRetry       = useRef(0);
  const unmounted    = useRef(false);

  // ── Posture stream ──────────────────────────────────────────
  const connectPosture = useCallback(() => {
    if (unmounted.current) return;

    const ws = new WebSocket(`${WS_BASE()}/ws/posture`);
    postureWsRef.current = ws;

    ws.onopen = () => {
      pRetry.current = 0;
      useStore.setState({ connected: true, sessionStart: Date.now() });
      fetchHealth();
    };

    ws.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data);
        if (data.type === "frame") onFrame(data);
      } catch (_) {}
    };

    ws.onerror = () => {};   // onclose fires after onerror

    ws.onclose = () => {
      useStore.setState({ connected: false });
      if (unmounted.current) return;
      const delay = Math.min(RECONNECT_BASE_MS * 2 ** pRetry.current, RECONNECT_MAX_MS);
      pRetry.current += 1;
      setTimeout(connectPosture, delay);
    };
  }, [onFrame, fetchHealth]);

  // ── Nudge channel ───────────────────────────────────────────
  const connectNudge = useCallback(() => {
    if (unmounted.current) return;

    const ws = new WebSocket(`${WS_BASE()}/ws/nudges`);
    nudgeWsRef.current = ws;

    ws.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data);
        if (data.type === "nudge") addNudge(data);
      } catch (_) {}
    };

    ws.onclose = () => {
      if (unmounted.current) return;
      const delay = Math.min(RECONNECT_BASE_MS * 2 ** nRetry.current, RECONNECT_MAX_MS);
      nRetry.current += 1;
      setTimeout(connectNudge, delay);
    };
  }, [addNudge]);

  const monitoringEnabled = useStore(state => state.monitoringEnabled);

  useEffect(() => {
    if (!monitoringEnabled) {
      postureWsRef.current?.close();
      nudgeWsRef.current?.close();
      return;
    }

    unmounted.current = false;
    connectPosture();
    connectNudge();

    return () => {
      unmounted.current = true;
      postureWsRef.current?.close();
      nudgeWsRef.current?.close();
    };
  }, [connectPosture, connectNudge, monitoringEnabled]);
}