// src/pages/Settings.jsx
import { useEffect, useState } from "react";
import { useStore } from "../store/useStore";

function Toggle({ value, onChange }) {
  return (
    <button
      className={`toggle ${value ? "on" : ""}`}
      onClick={() => onChange(!value)}
    />
  );
}

export default function Settings() {
  const { health, fetchHealth } = useStore();

  const [settings, setSettings] = useState(null);
  const [saved, setSaved]       = useState(false);

  useEffect(() => {
    fetch("/api/settings").then(r => r.json()).then(setSettings);
    fetchHealth();
  }, []);

  const update = (key, val) =>
    setSettings((s) => ({ ...s, [key]: val }));

  const save = async () => {
    await fetch("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(settings),
    });
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  if (!settings) {
    return (
      <div className="main-content fade-in">
        <div className="card" style={{ color: "var(--text-2)", fontSize: 12 }}>
          Loading settings…
        </div>
      </div>
    );
  }

  return (
    <div className="main-content fade-in">

      {/* System health */}
      <div className="card">
        <div className="card-title">SYSTEM STATUS</div>
        <div style={{ display: "flex", gap: 24, flexWrap: "wrap" }}>
          {[
            { label: "Backend API",  ok: true },
            { label: "Camera",       ok: health?.camera },
            { label: "Ollama LLM",   ok: health?.ollama },
            { label: "MongoDB",      ok: health?.db },
          ].map(({ label, ok }) => (
            <div key={label} style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 12 }}>
              <span
                className={`status-dot ${ok ? "good" : "crit"}`}
                style={{ display: "inline-block" }}
              />
              {label}
            </div>
          ))}
        </div>
        {health && (
          <div style={{ marginTop: 12, fontSize: 10, color: "var(--text-2)" }}>
            Session ID: <code style={{ color: "var(--accent)" }}>{health.session_id}</code>
            &ensp;·&ensp;Uptime: {health.uptime_secs}s
          </div>
        )}
      </div>

      {/* General settings */}
      <div className="card">
        <div className="card-title">DETECTION SETTINGS</div>

        <div className="settings-row">
          <div>
            <div className="settings-key">Camera Index</div>
            <div className="settings-desc">0 = default webcam. Use 1, 2… for external cameras.</div>
          </div>
          <input
            className="settings-input"
            type="number" min="0" max="5"
            value={settings.camera_index ?? 0}
            onChange={(e) => update("camera_index", parseInt(e.target.value))}
          />
        </div>

        <div className="settings-row">
          <div>
            <div className="settings-key">Posture Threshold</div>
            <div className="settings-desc">Score below this triggers a warning. Default: 0.65</div>
          </div>
          <input
            className="settings-input"
            type="number" step="0.05" min="0.3" max="0.9"
            value={settings.posture_threshold ?? 0.65}
            onChange={(e) => update("posture_threshold", parseFloat(e.target.value))}
          />
        </div>

        <div className="settings-row">
          <div>
            <div className="settings-key">Alert Cooldown (sec)</div>
            <div className="settings-desc">Minimum seconds between consecutive nudges.</div>
          </div>
          <input
            className="settings-input"
            type="number" step="30" min="30" max="600"
            value={settings.alert_cooldown_secs ?? 180}
            onChange={(e) => update("alert_cooldown_secs", parseInt(e.target.value))}
          />
        </div>

        <div className="settings-row">
          <div>
            <div className="settings-key">Silence During Deep Work</div>
            <div className="settings-desc">Reduce interruptions when coding or in terminal.</div>
          </div>
          <Toggle
            value={settings.deep_work_silent ?? true}
            onChange={(v) => update("deep_work_silent", v)}
          />
        </div>
      </div>

      {/* LLM settings */}
      <div className="card">
        <div className="card-title">LANGUAGE MODEL (OLLAMA)</div>

        <div className="settings-row">
          <div>
            <div className="settings-key">Model Name</div>
            <div className="settings-desc">
              Any Ollama model. Recommended: llama3, phi3, mistral.<br />
              Run <code style={{ color: "var(--accent)" }}>ollama pull llama3</code> to download.
            </div>
          </div>
          <input
            className="settings-input"
            type="text"
            value={settings.ollama_model ?? "llama3"}
            onChange={(e) => update("ollama_model", e.target.value)}
            style={{ textAlign: "left", minWidth: 160 }}
          />
        </div>

        {!health?.ollama && (
          <div style={{
            marginTop: 12, padding: "10px 14px",
            background: "rgba(255,59,78,0.08)",
            border: "1px solid var(--crit-dim)",
            borderRadius: "var(--r-sm)",
            fontSize: 11, color: "var(--warn)",
          }}>
            Ollama not detected. Nudges will use built-in fallback messages.<br />
            Start Ollama: <code style={{ color: "var(--accent)" }}>ollama serve</code>
          </div>
        )}
      </div>

      <div style={{ display: "flex", gap: 10 }}>
        <button className="btn btn-accent" onClick={save}>
          {saved ? "✓ Saved" : "Save Settings"}
        </button>
        <button className="btn" onClick={fetchHealth}>Refresh Status</button>
      </div>

    </div>
  );
}