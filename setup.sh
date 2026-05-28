#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────
# setup.sh — Posture Guardian local dev setup (no Docker)
# Usage: bash setup.sh
# ─────────────────────────────────────────────────────────────

set -euo pipefail

CYAN='\033[0;36m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'

banner() { echo -e "\n${CYAN}━━━ $1 ━━━${NC}\n"; }
ok()     { echo -e "${GREEN}✓${NC} $1"; }
warn()   { echo -e "${YELLOW}⚠${NC}  $1"; }
err()    { echo -e "${RED}✗${NC}  $1"; exit 1; }

banner "Posture Guardian — Setup"

# ── Check Python ──────────────────────────────────────────────
banner "Python"
PYTHON=$(command -v python3.11 || command -v python3 || echo "")
[ -z "$PYTHON" ] && err "Python 3.11+ not found. Install from https://python.org"
PY_VER=$($PYTHON -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
echo "Python: $PY_VER (at $PYTHON)"
[[ "$PY_VER" < "3.11" ]] && warn "Python 3.11+ recommended; found $PY_VER"

# ── Backend virtualenv ────────────────────────────────────────
banner "Backend — Python environment"
cd backend
$PYTHON -m venv .venv
source .venv/bin/activate
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt
ok "Backend dependencies installed"
deactivate
cd ..

# ── Node / frontend ───────────────────────────────────────────
banner "Frontend — Node environment"
NODE=$(command -v node || echo "")
[ -z "$NODE" ] && err "Node.js not found. Install from https://nodejs.org (v20+)"
NODE_VER=$(node --version)
ok "Node: $NODE_VER"
cd frontend
npm install --silent
ok "Frontend dependencies installed"
cd ..

# ── .env ──────────────────────────────────────────────────────
banner "Environment config"
if [ ! -f .env ]; then
  cp .env.example .env
  ok ".env created from .env.example — edit as needed"
else
  ok ".env already exists"
fi

# ── Ollama check ──────────────────────────────────────────────
banner "Ollama (optional but recommended)"
if command -v ollama &>/dev/null; then
  ok "Ollama detected: $(ollama --version 2>&1 | head -1)"
  echo "  To download the default model: ollama pull llama3"
  echo "  To start:                       ollama serve"
else
  warn "Ollama not found. Nudges will use built-in fallback messages."
  echo "  Install from https://ollama.ai then run: ollama pull llama3"
fi

# ── MongoDB check ─────────────────────────────────────────────
banner "MongoDB"
if command -v mongod &>/dev/null; then
  ok "mongod detected"
  echo "  Start with: mongod --dbpath ./data/db"
elif command -v docker &>/dev/null; then
  ok "Docker detected — you can start MongoDB with:"
  echo "  docker run -d -p 27017:27017 --name pg_mongo mongo:7"
else
  warn "MongoDB not found. Install from https://mongodb.com/try/download/community"
  echo "  Or start the Docker Compose stack: docker compose up"
fi

# ── Done ──────────────────────────────────────────────────────
banner "Setup complete"
echo "Start the backend:   cd backend && source .venv/bin/activate && uvicorn api.main:app --reload"
echo "Start the frontend:  cd frontend && npm run dev"
echo ""
echo "Or use Docker:       make up"
echo ""
echo "Open:                http://localhost:3000"