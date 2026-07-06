// src/hooks/usePostureSocket.js
// ─────────────────────────────────────────────────────────────
// Manages the two WebSocket connections (posture stream + nudge channel).
// Auto-reconnects with exponential backoff on disconnect.
// Kept separate from the Zustand store so the store stays pure state.

import { useEffect, useRef, useCallback } from "react";
import { useStore } from "../store/useStore";
import { isPermissionGranted, requestPermission, sendNotification } from "@tauri-apps/api/notification";

const RECONNECT_BASE_MS = 1_000;
const RECONNECT_MAX_MS  = 16_000;
const WS_BASE = () =>
  `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}`;

export function usePostureSocket() {
  const { onFrame, addNudge, fetchHealth } = useStore();

  const postureWsRef = useRef(null);
  const nudgeWsRef   = useRef(null);
  const postureTimeoutRef = useRef(null);
  const nudgeTimeoutRef   = useRef(null);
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
      if (ws !== postureWsRef.current) return;
      if (unmounted.current) return;
      const delay = Math.min(RECONNECT_BASE_MS * 2 ** pRetry.current, RECONNECT_MAX_MS);
      pRetry.current += 1;
      postureTimeoutRef.current = setTimeout(connectPosture, delay);
    };
  }, [onFrame, fetchHealth]);

  // ── Nudge channel ───────────────────────────────────────────
  const connectNudge = useCallback(() => {
    if (unmounted.current) return;

    const ws = new WebSocket(`${WS_BASE()}/ws/nudges`);
    nudgeWsRef.current = ws;

    ws.onmessage = async (e) => {
      try {
        const data = JSON.parse(e.data);
        if (data.type === "nudge") {
          addNudge(data);

          // Native OS notification
          const isTauri = typeof window !== "undefined" && window.__TAURI_METADATA__ !== undefined;
          if (isTauri) {
            try {
              const hasPermission = await isPermissionGranted();
              if (hasPermission) {
                sendNotification({ title: "BackStack", body: data.message });
              }
            } catch (err) {
              console.error("Error sending Tauri native notification:", err);
            }
          }
        }
      } catch (_) {}
    };

    ws.onclose = () => {
      if (ws !== nudgeWsRef.current) return;
      if (unmounted.current) return;
      const delay = Math.min(RECONNECT_BASE_MS * 2 ** nRetry.current, RECONNECT_MAX_MS);
      nRetry.current += 1;
      nudgeTimeoutRef.current = setTimeout(connectNudge, delay);
    };
  }, [addNudge]);

  const monitoringEnabled = useStore(state => state.monitoringEnabled);

  useEffect(() => {
    const isTauri = typeof window !== "undefined" && window.__TAURI_METADATA__ !== undefined;
    if (isTauri) {
      isPermissionGranted().then((granted) => {
        if (!granted) {
          requestPermission();
        }
      }).catch((err) => {
        console.error("Error checking/requesting Tauri notification permission:", err);
      });
    }
  }, []);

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
      if (postureTimeoutRef.current) clearTimeout(postureTimeoutRef.current);
      if (nudgeTimeoutRef.current) clearTimeout(nudgeTimeoutRef.current);
    };
  }, [connectPosture, connectNudge, monitoringEnabled]);
}