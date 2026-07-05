// src/App.jsx
import { useEffect, useState } from "react";
import { useStore } from "./store/useStore";
import { usePostureSocket } from "./hooks/usePostureSocket";

import Dashboard           from "./pages/Dashboard";
import NudgeLog            from "./pages/NudgeLog";
import History             from "./pages/History";
import Settings            from "./pages/Settings";
import Analytics           from "./pages/Analytics";
import NudgeToasts         from "./components/NudgeToasts";
import CalibrationOverlay  from "./components/CalibrationOverlay";
import Setup               from "./pages/Setup";

import {
  IconDash, IconHistory, IconNudges, IconSettings, IconBrain, IconAnalytics,
} from "./components/Icons";

const PAGES = [
  { id: "dashboard", label: "Dashboard",    Icon: IconDash      },
  { id: "analytics", label: "Analytics",    Icon: IconAnalytics },
  { id: "history",   label: "History",      Icon: IconHistory   },
  { id: "nudges",    label: "Nudge Log",    Icon: IconNudges    },
  { id: "settings",  label: "Settings",     Icon: IconSettings  },
];

function Topbar() {
  const { connected, alertLevel, health, fetchHealth } = useStore();

  useEffect(() => {
    fetchHealth();
    const iv = setInterval(fetchHealth, 60_000);
    return () => clearInterval(iv);
  }, []);

  const dotClass = !connected ? "" : alertLevel;

  return (
    <header className="topbar">
      <div className="topbar-logo">
        Posture <span>Guardian</span>
      </div>

      <div style={{ marginLeft: "auto", display: "flex", alignItems: "center", gap: 20 }}>
        <span style={{ fontSize: 10, color: "var(--text-2)", letterSpacing: 1 }}>
          {health?.ollama
            ? "LLM · ONLINE"
            : <span style={{ color: "var(--warn)" }}>LLM · OFFLINE</span>}
        </span>

        <div className="topbar-status">
          <span className={`status-dot ${dotClass}`} />
          {connected
            ? alertLevel === "good" ? "Good posture" : alertLevel === "warning" ? "Warning" : "CRITICAL"
            : "Connecting…"}
        </div>
      </div>
    </header>
  );
}

function Sidebar() {
  const { page, setPage } = useStore();

  return (
    <nav className="sidebar">
      <div className="sidebar-section">
        <div className="sidebar-label">Navigation</div>
        {PAGES.map(({ id, label, Icon }) => (
          <button
            key={id}
            className={`sidebar-btn ${page === id ? "active" : ""}`}
            onClick={() => setPage(id)}
          >
            <Icon />
            {label}
          </button>
        ))}
      </div>

      <div className="sidebar-section" style={{ marginTop: "auto", paddingTop: 16 }}>
        <div style={{
          padding: "12px 10px",
          background: "var(--bg-0)",
          borderRadius: "var(--r-sm)",
          border: "1px solid var(--border)",
          fontSize: 10,
          color: "var(--text-2)",
          lineHeight: 1.7,
        }}>
          <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 6 }}>
            <IconBrain />
            <span style={{ color: "var(--accent)", fontWeight: 700 }}>RL AGENT</span>
          </div>
          PPO model · learns your habits<br />
          BlazePose Full · 33-point skeleton<br />
          100% local · no cloud
        </div>
      </div>
    </nav>
  );
}

export default function App() {
  const { page, toggleMonitoring } = useStore();
  usePostureSocket();   // handles connect + auto-reconnect

  useEffect(() => {
    const isTauri = typeof window !== "undefined" && window.__TAURI_METADATA__ !== undefined;
    if (isTauri) {
      let unlistenPromise = null;
      import("@tauri-apps/api/event").then(({ listen }) => {
        unlistenPromise = listen("pause-monitoring", () => {
          toggleMonitoring();
        });
      });
      return () => {
        if (unlistenPromise) {
          unlistenPromise.then((unlisten) => unlisten());
        }
      };
    }
  }, [toggleMonitoring]);

  const [setupCompleted, setSetupCompleted] = useState(() => {
    return localStorage.getItem("setup_completed") === "true";
  });

  const PageComponent = {
    dashboard: Dashboard,
    analytics: Analytics,
    history:   History,
    nudges:    NudgeLog,
    settings:  Settings,
  }[page] ?? Dashboard;

  if (!setupCompleted) {
    return <Setup onComplete={() => setSetupCompleted(true)} />;
  }

  return (
    <div className="app-shell">
      <Topbar />
      <Sidebar />
      <PageComponent />
      <NudgeToasts />
      <CalibrationOverlay />
    </div>
  );
}
