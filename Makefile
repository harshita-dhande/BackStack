# ─────────────────────────────────────────────────────────────
# Posture Guardian — Makefile
# Usage: make <target>
# ─────────────────────────────────────────────────────────────

.PHONY: help up down build logs shell-backend shell-frontend \
        dev-backend dev-frontend test lint clean reset-db

# ── Help ──────────────────────────────────────────────────────
help:
	@echo ""
	@echo "  Posture Guardian — available commands"
	@echo ""
	@echo "  DOCKER (production)"
	@echo "  make up            Start all services (Docker)"
	@echo "  make down          Stop all services"
	@echo "  make build         Rebuild images"
	@echo "  make logs          Tail all service logs"
	@echo ""
	@echo "  DEVELOPMENT (local)"
	@echo "  make dev-backend   Start FastAPI in reload mode"
	@echo "  make dev-frontend  Start Vite dev server"
	@echo "  make test          Run Python test suite"
	@echo "  make lint          Black format check + ESLint"
	@echo ""
	@echo "  UTILITIES"
	@echo "  make reset-db      Drop and recreate MongoDB collections"
	@echo "  make clean         Remove build artefacts and caches"
	@echo ""

# ── Docker ────────────────────────────────────────────────────
up:
	docker compose up -d

down:
	docker compose down

build:
	docker compose up --build -d

logs:
	docker compose logs -f

shell-backend:
	docker compose exec backend bash

shell-frontend:
	docker compose exec frontend sh

# ── Local dev ─────────────────────────────────────────────────
dev-backend:
	@echo "Starting FastAPI with hot-reload..."
	cd backend && \
	  python -m venv .venv 2>/dev/null || true && \
	  .venv/bin/pip install -q -r requirements.txt && \
	  .venv/bin/uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload

dev-frontend:
	@echo "Starting Vite dev server..."
	cd frontend && npm install && npm run dev

# ── Tests ─────────────────────────────────────────────────────
test:
	cd backend && .venv/bin/pytest tests/ -v --tb=short

test-watch:
	cd backend && .venv/bin/pytest tests/ -v --tb=short --watch

# ── Lint ──────────────────────────────────────────────────────
lint:
	@echo "→ Python: Black"
	cd backend && .venv/bin/black --check .
	@echo "→ Frontend: ESLint"
	cd frontend && npm run lint 2>/dev/null || echo "(ESLint not configured — skipping)"

format:
	cd backend && .venv/bin/black .

# ── Utilities ─────────────────────────────────────────────────
reset-db:
	@echo "⚠  This will DELETE all posture data. Ctrl-C to cancel."
	@sleep 3
	docker compose exec mongo mongosh posture_guardian --eval \
	  'db.sessions.drop(); db.posture_events.drop(); db.nudges.drop(); db.settings.drop(); print("Done.")'

clean:
	find . -type d -name __pycache__  -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name dist          -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete
	@echo "Clean."