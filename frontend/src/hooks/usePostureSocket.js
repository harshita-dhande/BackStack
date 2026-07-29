// src/hooks/usePostureSocket.js
// ─────────────────────────────────────────────────────────────
// Manages the two WebSocket connections (posture stream + nudge channel).
// Auto-reconnects with exponential backoff on disconnect.
// Kept separate from the Zustand store so the store stays pure state.

import { useEffect, useRef, useCallback } from "react";
import { useStore } from "../store/useStore";
import { invoke } from "@tauri-apps/api/tauri";
import { isPermissionGranted, requestPermission, sendNotification } from "@tauri-apps/api/notification";

const RECONNECT_BASE_MS = 1_000;
const RECONNECT_MAX_MS  = 16_000;
const WS_BASE = () => {
  const host = window.location.hostname;
  const port = window.location.port === "3000" ? "8000" : window.location.port;
  return `${window.location.protocol === "https:" ? "wss" : "ws"}://${host}${port ? `:${port}` : ""}`;
};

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

          const nudgeText = data.message || "Time to adjust your posture!";

          // Trigger native OS notification via Rust Tauri command or JS notification API fallback
          try {
            invoke("send_native_notification", { title: "BackStack", body: nudgeText })
              .catch(async () => {
                let permissionGranted = await isPermissionGranted();
                if (!permissionGranted) {
                  const permission = await requestPermission();
                  permissionGranted = permission === "granted";
                }
                if (permissionGranted) {
                  sendNotification({ title: "BackStack", body: nudgeText });
                }
              });
          } catch (err) {
            console.error("Error sending Tauri native notification:", err);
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

  // Check & request notification permission on mount
  useEffect(() => {
    async function initNotificationPermission() {
      try {
        let permissionGranted = await isPermissionGranted();
        if (!permissionGranted) {
          const permission = await requestPermission();
          permissionGranted = permission === "granted";
        }
      } catch (err) {
        console.error("Failed to check/request notification permission:", err);
      }
    }
    initNotificationPermission();
  }, []);

  // ── Posture stream ──────────────────────────────────────────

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