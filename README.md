<div align="center">

<br />

```
██████╗  ██████╗ ███████╗████████╗██╗   ██╗██████╗ ███████╗
██╔══██╗██╔═══██╗██╔════╝╚══██╔══╝██║   ██║██╔══██╗██╔════╝
██████╔╝██║   ██║███████╗   ██║   ██║   ██║██████╔╝█████╗  
██╔═══╝ ██║   ██║╚════██║   ██║   ██║   ██║██╔══██╗██╔══╝  
██║     ╚██████╔╝███████║   ██║   ╚██████╔╝██║  ██║███████╗
╚═╝      ╚═════╝ ╚══════╝   ╚═╝    ╚═════╝ ╚═╝  ╚═╝╚══════╝
                        GUARDIAN
```

### An open-source, **privacy-absolute** desktop AI that watches your posture so your spine doesn't have to.

<br />

[![License: MIT](https://img.shields.io/badge/License-MIT-00e87a.svg?style=flat-square)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776ab.svg?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![React 18](https://img.shields.io/badge/React-18-61dafb.svg?style=flat-square&logo=react&logoColor=black)](https://react.dev)
[![MediaPipe BlazePose](https://img.shields.io/badge/MediaPipe-BlazePose_Full-ff6f00.svg?style=flat-square&logo=google&logoColor=white)](https://mediapipe.dev)
[![Docker](https://img.shields.io/badge/Docker-one_command-2496ed.svg?style=flat-square&logo=docker&logoColor=white)](docker-compose.yml)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg?style=flat-square)](CONTRIBUTING.md)

<br />

> **No cloud. No subscriptions. No generic "sit up straight" popups.**
> Posture Guardian runs entirely on your machine, learns your habits, and speaks your language.

<br />

</div>

---

## Why This Exists

Developer back pain is an epidemic. The existing solutions are either:

- **Dumb timers** — fire every N minutes, you dismiss them on autopilot
- **Cloud-dependent** — your body data leaves your machine
- **One-size-fits-all** — interrupt you mid-debug with "Time for a stretch! 🧘"

Posture Guardian is none of those things.

It uses **Google MediaPipe BlazePose** (33-point full-body skeleton) to track your alignment in real time. A **Proximal Policy Optimisation (PPO) reinforcement learning agent** — trained locally on your own dismissal patterns — decides *when* to intervene. A **local LLM via Ollama** crafts a nudge that fits your current context:

> *"You've been leaning 18° forward for 3 minutes. Good time to commit that function and roll your shoulders back."*

---

## Features

| | Feature | How |
|---|---|---|
| 👁️ | **33-point skeletal tracking** | Google MediaPipe BlazePose Full model |
| 🧠 | **Learns your dismissal patterns** | PPO agent with local weight persistence |
| 🗣️ | **Context-aware nudges** | Ollama LLM (Llama 3, Phi-3, Mistral) |
| 🪟 | **Active window detection** | Cross-platform (Win/macOS/Linux) |
| 🔒 | **100% local** | No telemetry, no API keys, no cloud |
| 📊 | **Session analytics** | Score history, trend charts, nudge log |
| 🐳 | **One-command setup** | Docker Compose |
| ⚡ | **Calibration** | Personalized baseline in 2 seconds |
| 🌙 | **Deep-work mode** | Silences during coding/terminal |
| 🔄 | **Cross-platform** | Windows, macOS, Linux |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      POSTURE GUARDIAN                           │
│                                                                 │
│  ┌──────────────┐    ┌───────────────┐    ┌─────────────────┐  │
│  │  PERCEPTION  │    │   RL BRAIN    │    │  AGENTIC LAYER  │  │
│  │              │───▶│               │───▶│                 │  │
│  │ BlazePose    │    │  PPO Agent    │    │  Ollama LLM     │  │
│  │ Full Model   │    │  (PyTorch)    │    │  + Window       │  │
│  │              │    │               │    │  Tracker        │  │
│  │ posture_score│    │ action:       │    │                 │  │
│  │ 33 landmarks │    │ do_nothing /  │    │ "You've been    │  │
│  │ joint angles │    │ gentle_nudge /│    │  leaning 18°…"  │  │
│  └──────────────┘    │ firm_nudge /  │    └─────────────────┘  │
│         │            │ break_remind  │             │            │
│         │            └───────────────┘             │            │
│         ▼                                          ▼            │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │              FastAPI + WebSocket Backend                 │   │
│  │         MongoDB · Session storage · RL weights           │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│                              ▼                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │              React Dashboard (Vite)                      │   │
│  │  Live skeleton feed · Score ring · Angle bars · Chart   │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

### Stack

| Layer | Technology | Why |
|---|---|---|
| Perception | **MediaPipe BlazePose Full** | Best-in-class on-device pose estimation, 33-point full body, runs at 30fps on CPU |
| RL Brain | **PyTorch PPO** | Learns individual dismissal patterns; weights persist locally across sessions |
| Agentic Voice | **Ollama** (Llama 3 / Phi-3 / Mistral) | Local LLM, zero data leaves the machine, context-aware generation |
| Backend | **FastAPI + WebSocket** | Async, low-latency streaming of posture frames to the UI |
| Database | **MongoDB** | Time-series session storage, analytics aggregation |
| Frontend | **React 18 + Vite** | Real-time UI with live skeleton feed, charts, nudge log |
| Deployment | **Docker Compose** | Single command, zero configuration |

---

## Quick Start

### Prerequisites

```bash
# Docker (required)
docker --version  # >= 24.0

# Ollama for LLM nudges (optional but recommended)
# Install from https://ollama.ai then:
ollama pull llama3
ollama serve
```

### 🐳 One-command setup

```bash
git clone https://github.com/YOUR_USERNAME/posture-guardian.git
cd posture-guardian

cp .env.example .env   # optional tweaks

docker compose up --build
```

Then open **http://localhost:3000** in your browser.

> **Linux users:** if you hit a camera permission error, run `sudo chmod 666 /dev/video0` before starting.

---

### Manual setup (no Docker)

<details>
<summary>Click to expand</summary>

**Backend**

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Start MongoDB (separate terminal)
mongod --dbpath ./data

# Start backend
uvicorn api.main:app --host 0.0.0.0 --port 8000
```

**Frontend**

```bash
cd frontend
npm install
npm run dev       # → http://localhost:3000
```

</details>

---

## Usage Guide

### 1. First launch — calibrate your baseline

Click **⊕ Calibrate Baseline** in the dashboard.
Sit in your best upright posture for 2 seconds.
All subsequent scoring is relative to your personal baseline — not a generic model.

### 2. Let the RL agent learn

For the first few sessions, some nudges may feel poorly timed. **Dismiss them freely**.
Every dismissal is a negative reward signal. The PPO agent updates its weights every 64 transitions
and will adapt to your workflow within 2–3 sessions.

### 3. Deep-work mode

When you're in VS Code, Neovim, or a terminal, the agent automatically reduces interruptions.
Configure the sensitivity under **Settings → Silence During Deep Work**.

### 4. Review your history

The **History** page shows per-session average scores and trends.
The **Nudge Log** shows every intervention, its context, and which LLM model generated it.

---

## Configuration

All settings are available in the UI (`Settings` page) or via `.env`:

| Variable | Default | Description |
|---|---|---|
| `OLLAMA_MODEL` | `llama3` | Any model available in your Ollama instance |
| `CAMERA_INDEX` | `0` | Webcam index (0 = default) |
| `POSTURE_THRESHOLD` | `0.65` | Score below which alerts are considered |
| `ALERT_COOLDOWN_SECS` | `180` | Minimum gap between nudges |
| `DEEP_WORK_SILENT` | `true` | Suppress nudges during IDE/terminal use |

---

## RL Reward Function

The PPO agent's decision policy is shaped by a transparent reward function:

```
do_nothing  during good posture   → +1.0   (stay quiet correctly)
do_nothing  during bad posture    → -0.3   (missed intervention)
alert       → posture improved    → +0.3 to +1.6 (proportional)
alert       → dismissed quickly   → -0.5   (annoyance penalty)
alert       → deep work context   → -0.2   (interrupt penalty)
```

Weights are saved to `backend/rl_brain/weights/ppo_posture.pt` after every training update.
You can share your trained weights with teammates for a pre-warmed agent.

---

## Development

### Project structure

```
posture-guardian/
├── backend/
│   ├── vision/          # BlazePose pose detector
│   ├── rl_brain/        # PPO agent + weight storage
│   ├── agentic/         # Ollama nudge engine + window tracker
│   ├── db/              # MongoDB models + session store
│   └── api/             # FastAPI app + WebSocket endpoints
├── frontend/
│   └── src/
│       ├── components/  # ScoreRing, AngleBars, CameraFeed, etc.
│       ├── pages/       # Dashboard, History, NudgeLog, Settings
│       └── store/       # Zustand global state
└── docker-compose.yml
```

### Team split (3-person model)

| Node | Owner | Scope |
|---|---|---|
| Node 1 · Vision | Dev A | `backend/vision/` — BlazePose integration, WebSocket streaming, frame pipeline |
| Node 2 · RL | Dev B | `backend/rl_brain/` — PPO model, state/action spaces, reward tuning |
| Node 3 · Agentic + UI | Dev C | `backend/agentic/`, `frontend/` — LLM prompting, window tracking, React dashboard |

### Running tests

```bash
cd backend
pytest tests/ -v

cd frontend
npm run test
```

---

## Roadmap

- [ ] **v1.1** — macOS native menu bar app (tray icon)
- [ ] **v1.2** — Eye distance / screen fatigue tracking (20-20-20 rule)
- [ ] **v1.3** — Stretch GIF overlays (animated break guides)
- [ ] **v1.4** — Team mode (shared leaderboard for posture streaks)
- [ ] **v2.0** — WASM port of BlazePose for zero-install browser version

---

## Privacy

**Posture Guardian is privacy-absolute.**

- Video frames are processed **in-process** by MediaPipe — raw video is **never written to disk**
- Only derived metrics (posture score, joint angles) are stored in your local MongoDB
- The LLM runs locally via Ollama — prompts never leave your machine
- RL weights are stored locally — your behavioral patterns stay with you
- Zero analytics, zero telemetry, zero accounts

---

## Contributing

Contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a PR.

Areas we especially want help with:
- **Windows** webcam + window tracker testing
- **macOS** menu bar native app
- **Additional LLM prompt templates** (more languages, tones)
- **BlazePose alternatives** (MediaPipe v2, OpenPose benchmarks)
- **UI themes** — dark high-contrast, light mode

---

## License

MIT © 2024 — see [LICENSE](LICENSE)

---

<div align="center">

Built with MediaPipe · PyTorch · FastAPI · React · Ollama

**If this saves your spine, consider giving it a ⭐**

</div>