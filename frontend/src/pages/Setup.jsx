// src/pages/Setup.jsx
import { useEffect, useState } from "react";
import { useStore } from "../store/useStore";
import CameraFeed from "../components/CameraFeed";

export default function Setup({ onComplete }) {
  const { 
    calibrating, calibProgress, startCalibration, connected, fetchHealth, frameB64
  } = useStore();

  const [step, setStep] = useState(1);
  const [setupStatus, setSetupStatus] = useState(null);
  const [loading, setLoading] = useState(true);

  // Fetch /api/setup endpoint
  const checkSetup = () => {
    setLoading(true);
    fetch("/api/setup")
      .then((r) => r.json())
      .then((data) => {
        setSetupStatus(data);
        setLoading(false);
      })
      .catch(() => {
        setLoading(false);
      });
  };

  useEffect(() => {
    checkSetup();
  }, []);

  const nextStep = () => setStep((s) => s + 1);
  const prevStep = () => setStep((s) => s - 1);

  const handleFinish = () => {
    localStorage.setItem("setup_completed", "true");
    if (onComplete) onComplete();
  };

  const cameraOk = connected && !!frameB64;

  return (
    <div className="main-content fade-in" style={{ 
      maxWidth: 600, 
      margin: "40px auto", 
      display: "flex", 
      flexDirection: "column",
      justifyContent: "center",
      minHeight: "calc(100vh - 160px)"
    }}>
      {/* Wizard Progress Header */}
      <div style={{ 
        display: "flex", 
        justifyContent: "space-between", 
        marginBottom: 24, 
        padding: "0 10px", 
        fontSize: 10,
        letterSpacing: 2,
        fontFamily: "JetBrains Mono, monospace",
        color: "var(--text-2)" 
      }}>
        <span>STEP {step} OF 5</span>
        <span>{step === 1 ? "WELCOME" : step === 2 ? "CAMERA" : step === 3 ? "OLLAMA LLM" : step === 4 ? "CALIBRATION" : "FINISHED"}</span>
      </div>

      <div className="card" style={{ padding: 32 }}>
        
        {/* STEP 1: Welcome Screen */}
        {step === 1 && (
          <div className="fade-in">
            <h1 style={{ fontFamily: "Syne, sans-serif", fontSize: 28, fontWeight: 800, color: "var(--text-1)", marginBottom: 16 }}>
              Welcome to <span style={{ color: "var(--accent)" }}>Posture Guardian</span>
            </h1>
            <p style={{ color: "var(--text-2)", fontSize: 13, lineHeight: 1.8, marginBottom: 24 }}>
              Posture Guardian runs entirely on your local machine, watching your alignment so your spine doesn't have to.
              We use lightweight AI models and custom reinforcement learning to make posture reminders smart, context-aware, and completely private.
            </p>
            <div style={{ padding: 16, background: "var(--bg-0)", borderRadius: "var(--r-sm)", border: "1px solid var(--border)", marginBottom: 24 }}>
              <ul style={{ listStyle: "none", padding: 0, margin: 0, fontSize: 12, color: "var(--text-1)", display: "flex", flexDirection: "column", gap: 8 }}>
                <li>👁️ <strong>No Cloud:</strong> MediaPipe processes frames in-memory locally.</li>
                <li>🧠 <strong>Learns Habits:</strong> Local Reinforcement Learning agent adapts to your workflow.</li>
                <li>🗣️ <strong>Context-Aware:</strong> Local LLM (Ollama) drafts tailored nudges.</li>
              </ul>
            </div>
            <button className="btn btn-accent" onClick={nextStep} style={{ width: "100%" }}>
              Get Started
            </button>
          </div>
        )}

        {/* STEP 2: Camera Check */}
        {step === 2 && (
          <div className="fade-in">
            <h2 style={{ fontFamily: "Syne, sans-serif", fontSize: 20, fontWeight: 700, color: "var(--text-1)", marginBottom: 12 }}>
              Camera Verification
            </h2>
            <p style={{ color: "var(--text-2)", fontSize: 12, lineHeight: 1.6, marginBottom: 16 }}>
              Let's make sure your camera is detected. If it works, you will see your webcam feed with a green 33-point skeletal overlay.
            </p>

            <div style={{ marginBottom: 20 }}>
              <CameraFeed />
            </div>

            <div style={{ 
              padding: 12, 
              background: cameraOk ? "rgba(0, 232, 122, 0.06)" : "rgba(255, 59, 78, 0.06)", 
              border: `1px solid ${cameraOk ? "var(--good)" : "var(--crit-dim)"}`, 
              borderRadius: "var(--r-sm)",
              fontSize: 11,
              color: cameraOk ? "var(--good)" : "var(--crit)",
              marginBottom: 20,
              display: "flex",
              alignItems: "center",
              gap: 8
            }}>
              <span className={`status-dot ${cameraOk ? "good" : "crit"}`} />
              {cameraOk 
                ? "Camera detected and feeding frames successfully."
                : "Camera not detected. Please ensure your webcam is plugged in and permissions are granted."}
            </div>

            <div style={{ display: "flex", gap: 10 }}>
              <button className="btn" onClick={prevStep} style={{ flex: 1 }}>Back</button>
              <button className="btn" onClick={checkSetup} style={{ flex: 1 }}>Retry Check</button>
              <button className="btn btn-accent" onClick={nextStep} style={{ flex: 1 }} disabled={!cameraOk}>
                Next
              </button>
            </div>
          </div>
        )}

        {/* STEP 3: Ollama Check */}
        {step === 3 && (
          <div className="fade-in">
            <h2 style={{ fontFamily: "Syne, sans-serif", fontSize: 20, fontWeight: 700, color: "var(--text-1)", marginBottom: 12 }}>
              Language Model Nudges (Ollama)
            </h2>
            <p style={{ color: "var(--text-2)", fontSize: 12, lineHeight: 1.6, marginBottom: 16 }}>
              Ollama compiles context-aware sentences like *"Roll your shoulders back while coding"*. 
              This is optional—if Ollama is offline, the app falls back to rule-based posture alerts.
            </p>

            {loading ? (
              <div style={{ padding: "20px 0", textAlign: "center", color: "var(--text-2)", fontSize: 12 }}>
                Pinging Ollama server...
              </div>
            ) : setupStatus?.ollama_available ? (
              <div style={{ 
                padding: 16, 
                background: "rgba(0, 232, 122, 0.08)", 
                border: "1px solid var(--good)", 
                borderRadius: "var(--r-sm)",
                fontSize: 12,
                color: "var(--good)",
                marginBottom: 24
              }}>
                <strong>✓ Ollama Online:</strong> Local LLM detected! The app will generate custom, voice-tailored posture nudges.
              </div>
            ) : (
              <div style={{ marginBottom: 24 }}>
                <div style={{ 
                  padding: 16, 
                  background: "rgba(240, 165, 0, 0.08)", 
                  border: "1px solid var(--warn)", 
                  borderRadius: "var(--r-sm)",
                  fontSize: 12,
                  color: "var(--warn)",
                  marginBottom: 16
                }}>
                  <strong>Ollama Offline:</strong> We couldn't connect to Ollama on `http://localhost:11434`. 
                  The app will fall back to using default text reminders.
                </div>
                <div style={{ fontSize: 11, color: "var(--text-2)", lineHeight: 1.6 }}>
                  To enable local LLM nudges later:
                  <ol style={{ paddingLeft: 16, marginTop: 4 }}>
                    <li>Download and install Ollama from <a href="https://ollama.ai" target="_blank" rel="noreferrer" style={{ color: "var(--accent)" }}>ollama.ai</a></li>
                    <li>Run <code style={{ color: "var(--text-1)" }}>ollama pull llama3</code> in your terminal</li>
                    <li>Run <code style={{ color: "var(--text-1)" }}>ollama serve</code> to start the API</li>
                  </ol>
                </div>
              </div>
            )}

            <div style={{ display: "flex", gap: 10 }}>
              <button className="btn" onClick={prevStep} style={{ flex: 1 }}>Back</button>
              <button className="btn" onClick={checkSetup} style={{ flex: 1 }} disabled={loading}>Re-check</button>
              <button className="btn btn-accent" onClick={nextStep} style={{ flex: 1 }}>
                {setupStatus?.ollama_available ? "Next" : "Skip / Next"}
              </button>
            </div>
          </div>
        )}

        {/* STEP 4: Calibration */}
        {step === 4 && (
          <div className="fade-in">
            <h2 style={{ fontFamily: "Syne, sans-serif", fontSize: 20, fontWeight: 700, color: "var(--text-1)", marginBottom: 12 }}>
              Calibrate Your Baseline Posture
            </h2>
            <p style={{ color: "var(--text-2)", fontSize: 12, lineHeight: 1.6, marginBottom: 16 }}>
              All scoring is relative to your personal baseline. Sit upright, relax your shoulders, adjust your chair, and look straight at your screen.
            </p>

            <div style={{ marginBottom: 20 }}>
              <CameraFeed />
            </div>

            {calibrating ? (
              <div style={{ marginBottom: 24 }}>
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, color: "var(--text-2)", marginBottom: 6 }}>
                  <span>Sampling Baseline...</span>
                  <span>{Math.round(calibProgress)}%</span>
                </div>
                <div className="calib-bar-track">
                  <div className="calib-bar-fill" style={{ width: `${calibProgress}%` }} />
                </div>
              </div>
            ) : calibProgress === 100 || setupStatus?.first_run === false ? (
              <div style={{ 
                padding: 12, 
                background: "rgba(0, 232, 122, 0.08)", 
                border: "1px solid var(--good)", 
                borderRadius: "var(--r-sm)",
                fontSize: 12,
                color: "var(--good)",
                textAlign: "center",
                marginBottom: 24
              }}>
                ✓ Posture baseline calibrated and locked.
              </div>
            ) : (
              <button className="btn btn-accent" onClick={startCalibration} style={{ width: "100%", marginBottom: 24 }}>
                Start 2s Calibration
              </button>
            )}

            <div style={{ display: "flex", gap: 10 }}>
              <button className="btn" onClick={prevStep} style={{ flex: 1 }} disabled={calibrating}>Back</button>
              <button 
                className="btn btn-accent" 
                onClick={nextStep} 
                style={{ flex: 2 }} 
                disabled={calibrating || (calibProgress < 100 && setupStatus?.first_run !== false)}
              >
                Proceed
              </button>
            </div>
          </div>
        )}

        {/* STEP 5: Done */}
        {step === 5 && (
          <div className="fade-in" style={{ textAlign: "center" }}>
            <div style={{ 
              width: 64, 
              height: 64, 
              borderRadius: "50%", 
              background: "rgba(0, 232, 122, 0.1)", 
              border: "2px solid var(--good)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              margin: "0 auto 20px"
            }}>
              <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="var(--good)" strokeWidth="2.5">
                <polyline points="20 6 9 17 4 12"/>
              </svg>
            </div>
            
            <h2 style={{ fontFamily: "Syne, sans-serif", fontSize: 24, fontWeight: 800, color: "var(--text-1)", marginBottom: 12 }}>
              Setup Complete!
            </h2>
            <p style={{ color: "var(--text-2)", fontSize: 13, lineHeight: 1.7, marginBottom: 24 }}>
              Posture Guardian is now calibrated for your body shape and screen height. 
              The reinforcement learning agent will start tracking your habits locally.
            </p>

            <button className="btn btn-accent" onClick={handleFinish} style={{ width: "100%" }}>
              Go to Dashboard
            </button>
          </div>
        )}

      </div>
    </div>
  );
}
