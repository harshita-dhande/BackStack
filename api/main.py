"""
api/main.py
────────────────────────────────────────────────────────────────
FastAPI application — the central nervous system.

Endpoints:
  WS  /ws/posture          — real-time posture stream (30fps frames)
  WS  /ws/nudges           — nudge delivery channel
  GET /api/sessions        — session history
  GET /api/sessions/{id}   — single session timeline
  GET /api/analytics       — aggregate stats
  GET /api/settings        — user settings
  PUT /api/settings        — update settings
  POST /api/calibrate      — start baseline calibration
  POST /api/feedback       — user dismissed / accepted nudge
  GET /api/health          — health check (Ollama, camera, DB)
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
import datetime
import sys
import os
from contextlib import asynccontextmanager
from typing import Optional

# Setup path before importing internal modules
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from backend.setup_check import check_environment
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from vision.pose_detector   import PostureDetector, PostureFrame
from rl_brain.ppo_agent     import PPOAgent, PostureObservation
from agentic.llm_nudge      import NudgeEngine, NudgeRequest
from agentic.window_tracker import get_active_window, is_deep_work
from db.models              import Database, SessionStore, PostureEventDoc, NudgeDoc

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

# ── Globals (initialised in lifespan) ────────────────────────────────────────

detector:   Optional[PostureDetector] = None
ppo:        Optional[PPOAgent]        = None
nudge_eng:  Optional[NudgeEngine]     = None
db:         Optional[Database]        = None
store:      Optional[SessionStore]    = None

# Active session state
_session_id:            str   = ""
_session_start:         float = 0.0
_consecutive_bad:       int   = 0
_score_window:          list  = []   # last 5 min of scores (@ 1Hz)
_last_frame:            Optional[PostureFrame] = None
_nudge_clients:         list  = []
_last_db_event_ts:      float = 0.0
DB_EVENT_INTERVAL       = 5.0        # write posture event every 5 s
_slouch_start_time:     Optional[float] = None
_last_rule_nudge_ts:    float = 0.0
RULE_NUDGE_COOLDOWN     = 60.0       # 60 seconds cooldown for forced nudges
_consecutive_good:      int   = 0

# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    global detector, ppo, nudge_eng, db, store, _session_id, _session_start

    logger.info("━━━ Posture Guardian starting up ━━━")

    # Database
    db    = Database()
    store = SessionStore(db)
    await db.init_indexes()

    # RL agent
    ppo = PPOAgent()

    # Nudge engine
    nudge_eng = NudgeEngine()
    ollama_ok = await nudge_eng.check_ollama()
    logger.info("Ollama available: %s", ollama_ok)

    # Camera / detector
    settings = await store.get_or_create_settings()
    detector = PostureDetector(camera_index=settings.get("camera_index", 0))
    cam_ok   = detector.open_camera()
    logger.info("Camera opened: %s", cam_ok)

    # New session
    _session_id    = str(uuid.uuid4())
    _session_start = time.time()
    await store.create_session(_session_id)

    yield

    # ── Shutdown ──────────────────────────────────────────────────────────────
    logger.info("━━━ Posture Guardian shutting down ━━━")
    if detector:
        detector.release()
    if nudge_eng:
        await nudge_eng.close()
    if store and _session_id:
        avg  = float(sum(_score_window) / max(len(_score_window), 1))
        mins = round((time.time() - _session_start) / 60, 1)
        await store.end_session(_session_id, {
            "avg_posture_score": round(avg, 4),
            "total_frames":      len(_score_window),
        })
    if db:
        await db.close()


# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(title="Posture Guardian API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/setup")
async def get_setup_status():
    """
    Returns the current environment status. 
    The frontend uses this to determine if the setup wizard should be shown.
    """
    status = await check_environment()
    return status

# ── WebSocket: posture stream ─────────────────────────────────────────────────

@app.websocket("/ws/posture")
async def ws_posture(websocket: WebSocket):
    global _consecutive_bad, _score_window, _last_frame, _last_db_event_ts
    global _slouch_start_time, _last_rule_nudge_ts, _consecutive_good

    await websocket.accept()
    logger.info("Posture WS client connected")

    try:
        while True:
            if not detector:
                await asyncio.sleep(0.1)
                continue

            frame = detector.read_and_process()
            if frame is None:
                await asyncio.sleep(0.1)
                continue

            _last_frame = frame

            # Maintain score window (last 300 samples ≈ 5 min @ 1Hz)
            _score_window.append(frame.posture_score)
            if len(_score_window) > 300:
                _score_window.pop(0)

            # Track consecutive bad frames
            if frame.alert_level != "good":
                _consecutive_bad += 1
            else:
                _consecutive_bad = 0

            # Persist to DB (every 5 s)
            now = time.time()
            if now - _last_db_event_ts >= DB_EVENT_INTERVAL and store:
                _last_db_event_ts = now
                evt = PostureEventDoc(
                    session_id    = _session_id,
                    timestamp     = now,
                    score         = frame.posture_score,
                    alert_level   = frame.alert_level,
                    neck_tilt     = frame.angles.neck_tilt_deg,
                    shoulder_tilt = frame.angles.shoulder_tilt_deg,
                    spine_lean    = frame.angles.spine_lean_deg,
                )
                asyncio.create_task(store.log_posture_event(evt))

            # RL decision ─────────────────────────────────────────────────────
            window_info = get_active_window()
            obs = PostureObservation(
                posture_score          = frame.posture_score,
                consecutive_bad_frames = _consecutive_bad,
                hour_of_day            = datetime.datetime.now().hour,
                is_deep_work           = is_deep_work(window_info["app"], window_info["title"]),
                session_minutes        = (time.time() - _session_start) / 60,
                avg_score_5min         = float(sum(_score_window) / max(len(_score_window), 1)),
                is_weekend             = datetime.datetime.now().weekday() >= 5,
            )

            # Rule-based Slouch Tracking with 1-second (30 frames) debounce
            if frame.posture_score < 0.65:
                if _slouch_start_time is None:
                    _slouch_start_time = now
                _consecutive_good = 0
            else:
                _consecutive_good += 1
                if _consecutive_good >= 30:
                    _slouch_start_time = None
                    _consecutive_good = 0

            # Log current slouch time if tracking
            if _slouch_start_time is not None:
                slouch_duration = now - _slouch_start_time
                print(f"[TRACKER] Slouching for {slouch_duration:.1f} seconds...")

            # Check 15-second rule trigger
            trigger_forced_nudge = False
            if _slouch_start_time is not None and (now - _slouch_start_time) >= 15.0:
                if (now - _last_rule_nudge_ts) >= RULE_NUDGE_COOLDOWN:
                    trigger_forced_nudge = True
                    _slouch_start_time = None
                    _consecutive_good = 0
                    _last_rule_nudge_ts = now

            if trigger_forced_nudge:
                action = "firm_nudge"
                logger.info("Deterministic 15-second rule triggered! Forcing alert.")
                # Feed back heavy penalty to PPO agent
                ppo.feedback(reward=-2.0, done=False)
                # Deliver nudge
                if nudge_eng and _nudge_clients:
                    ppo.record_alert(now)
                    asyncio.create_task(_deliver_nudge(action, frame, obs, window_info))
            else:
                # Normal PPO-governed loop
                # Throttle decisions: only allow nudge actions if posture is bad for at least 3 seconds (90 frames)
                if frame.alert_level != "good" and _consecutive_bad < 90:
                    action = "do_nothing"
                else:
                    action = ppo.decide(obs)

                if frame.alert_level != "good" and _consecutive_bad % 10 == 0:
                    logger.info("PPO decided action: %s (consec_bad=%d, score=%.2f)", action, _consecutive_bad, frame.posture_score)

                # Do not trigger a nudge if no nudge clients are connected (to avoid wasting the cooldown)
                if action != "do_nothing" and not _nudge_clients:
                    action = "do_nothing"

                # Strict global cooldown check
                GLOBAL_COOLDOWN_SECONDS = 300
                if action != "do_nothing" and (now - ppo._last_alert_ts) < GLOBAL_COOLDOWN_SECONDS:
                    ppo.feedback(reward=-2.0, done=False)
                    action = "do_nothing"

                if action != "do_nothing" and nudge_eng:
                    ppo.record_alert(now)
                    asyncio.create_task(_deliver_nudge(action, frame, obs, window_info))

            # Emit frame to WebSocket client
            await websocket.send_json({
                "type":          "frame",
                "posture_score": frame.posture_score,
                "alert_level":   frame.alert_level,
                "angles": {
                    "neck_tilt":     frame.angles.neck_tilt_deg,
                    "shoulder_tilt": frame.angles.shoulder_tilt_deg,
                    "spine_lean":    frame.angles.spine_lean_deg,
                },
                "frame_b64":     frame.frame_b64,
                "timestamp":     frame.timestamp,
                "active_app":    window_info["app"],
            })

            await asyncio.sleep(1 / 30)   # 30 fps target

    except WebSocketDisconnect:
        logger.info("Posture WS client disconnected")
    except Exception as e:
        logger.error("Posture WS error: %s", e)


# ── WebSocket: nudge channel ──────────────────────────────────────────────────

@app.websocket("/ws/nudges")
async def ws_nudges(websocket: WebSocket):
    await websocket.accept()
    _nudge_clients.append(websocket)
    logger.info("Nudge WS client connected (total=%d)", len(_nudge_clients))
    try:
        while True:
            await asyncio.sleep(60)   # keep alive
    except WebSocketDisconnect:
        _nudge_clients.remove(websocket)
        logger.info("Nudge WS client disconnected")


async def _broadcast_nudge(payload: dict):
    dead = []
    for ws in _nudge_clients:
        try:
            await ws.send_json(payload)
        except Exception:
            dead.append(ws)
    for ws in dead:
        _nudge_clients.remove(ws)


async def _deliver_nudge(
    action: str,
    frame: PostureFrame,
    obs: PostureObservation,
    window_info: dict,
):
    if not nudge_eng or not store:
        return

    req = NudgeRequest(
        severity        = action,
        active_app      = window_info["app"],
        active_window   = window_info["title"],
        posture_score   = frame.posture_score,
        bad_seconds     = _consecutive_bad,
        session_minutes = int(obs.session_minutes),
    )

    response = await nudge_eng.generate_nudge(req)

    nudge_doc = NudgeDoc(
        session_id    = _session_id,
        timestamp     = response.timestamp,
        severity      = response.severity,
        message       = response.message,
        model         = response.model,
        active_app    = window_info["app"],
        score_at_nudge = frame.posture_score,
    )
    await store.log_nudge(nudge_doc)

    await _broadcast_nudge({
        "type":      "nudge",
        "severity":  response.severity,
        "message":   response.message,
        "timestamp": response.timestamp,
        "app":       window_info["app"],
        "score":     frame.posture_score,
    })


# ── REST: analytics & history ─────────────────────────────────────────────────

@app.get("/api/health")
async def health():
    ollama = await nudge_eng.check_ollama() if nudge_eng else False
    return {
        "status":       "ok",
        "camera":       detector._cap.isOpened() if detector and detector._cap else False,
        "ollama":       ollama,
        "db":           True,
        "session_id":   _session_id,
        "uptime_secs":  round(time.time() - _session_start, 1),
    }


@app.get("/api/sessions")
async def get_sessions(limit: int = 30):
    if not store:
        raise HTTPException(503, "DB not ready")
    sessions = await store.get_recent_sessions(limit)
    for s in sessions:
        s.pop("_id", None)
    return {"sessions": sessions}


@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str):
    if not store:
        raise HTTPException(503, "DB not ready")
    timeline = await store.get_session_timeline(session_id)
    for t in timeline:
        t.pop("_id", None)
    return {"session_id": session_id, "timeline": timeline}


@app.get("/api/analytics")
async def analytics():
    if not store:
        raise HTTPException(503, "DB not ready")
    data = await store.get_analytics()
    data.pop("_id", None)
    current = {
        "session_id":      _session_id,
        "session_minutes": round((time.time() - _session_start) / 60, 1),
        "current_score":   _last_frame.posture_score if _last_frame else None,
        "avg_score_now":   round(sum(_score_window) / max(len(_score_window), 1), 4),
        "consecutive_bad": _consecutive_bad,
    }
    return {"all_time": data, "current": current}


@app.get("/api/settings")
async def get_settings():
    if not store:
        raise HTTPException(503, "DB not ready")
    s = await store.get_or_create_settings()
    s.pop("_id", None)
    return s


class SettingsUpdate(BaseModel):
    ollama_model:        Optional[str]   = None
    camera_index:        Optional[int]   = None
    alert_cooldown_secs: Optional[int]   = None
    posture_threshold:   Optional[float] = None
    deep_work_silent:    Optional[bool]  = None
    theme:               Optional[str]   = None


@app.put("/api/settings")
async def update_settings(body: SettingsUpdate):
    if not store:
        raise HTTPException(503, "DB not ready")
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    await store.update_settings(updates)
    return {"status": "updated", "fields": list(updates.keys())}


@app.post("/api/calibrate")
async def start_calibration():
    if not detector:
        raise HTTPException(503, "Detector not ready")
    detector.start_calibration()
    return {"status": "calibrating", "duration_seconds": 2}


class FeedbackPayload(BaseModel):
    action:       str    # nudge action name
    dismissed:    bool
    score_before: float
    score_after:  float
    was_deep_work: bool


@app.post("/api/feedback")
async def nudge_feedback(body: FeedbackPayload):
    if not ppo or not store:
        raise HTTPException(503, "Services not ready")

    reward = ppo.compute_reward(
        action_name     = body.action,
        score_before    = body.score_before,
        score_after     = body.score_after,
        was_dismissed   = body.dismissed,
        was_in_deep_work = body.was_deep_work,
    )
    ppo.feedback(reward=reward, done=False)

    if body.dismissed and store:
        await store.mark_nudge_dismissed(_session_id, time.time())

    return {"status": "ok", "reward": round(reward, 4)}


@app.post("/api/test-nudge")
async def test_nudge(msg: str = "BackStack: Sit up straight! Your posture needs adjustment."):
    payload = {
        "type": "nudge",
        "severity": "firm_nudge",
        "message": msg,
        "timestamp": time.time(),
        "app": "BackStack",
    }
    await _broadcast_nudge(payload)
    return {"status": "ok", "sent": payload}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=False, workers=1)