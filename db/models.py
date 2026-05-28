"""
db/models.py
────────────────────────────────────────────────────────────────
MongoDB collections via Motor (async driver):
  - sessions      : per-work-session aggregate stats
  - posture_events: time-series posture frames (downsampled)
  - nudges        : history of interventions + outcomes
  - rl_metadata   : RL training metadata
"""

import time
import logging
from dataclasses import dataclass, asdict, field
from typing import Optional, List, Any
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING

logger = logging.getLogger(__name__)

MONGO_URI = "mongodb://localhost:27017"
DB_NAME   = "posture_guardian"


class Database:
    def __init__(self, uri: str = MONGO_URI):
        self._client = AsyncIOMotorClient(uri)
        self._db     = self._client[DB_NAME]

        self.sessions       = self._db["sessions"]
        self.posture_events = self._db["posture_events"]
        self.nudges         = self._db["nudges"]
        self.rl_metadata    = self._db["rl_metadata"]
        self.settings       = self._db["settings"]

    async def init_indexes(self):
        """Create indexes on first run."""
        await self.posture_events.create_index([("timestamp", ASCENDING)])
        await self.posture_events.create_index([("session_id", ASCENDING)])
        await self.sessions.create_index([("start_time", DESCENDING)])
        await self.nudges.create_index([("session_id", ASCENDING)])
        logger.info("MongoDB indexes created")

    async def close(self):
        self._client.close()


# ── Document schemas ──────────────────────────────────────────

@dataclass
class SessionDoc:
    session_id:         str
    start_time:         float
    end_time:           Optional[float]  = None
    avg_posture_score:  float            = 0.0
    min_posture_score:  float            = 1.0
    total_frames:       int              = 0
    bad_frames:         int              = 0
    nudges_sent:        int              = 0
    nudges_dismissed:   int              = 0
    active_app_summary: dict             = field(default_factory=dict)

    def to_doc(self):
        return asdict(self)


@dataclass
class PostureEventDoc:
    session_id:    str
    timestamp:     float
    score:         float
    alert_level:   str
    neck_tilt:     float
    shoulder_tilt: float
    spine_lean:    float

    def to_doc(self):
        return asdict(self)


@dataclass
class NudgeDoc:
    session_id:     str
    timestamp:      float
    severity:       str
    message:        str
    model:          str
    active_app:     str
    score_at_nudge: float
    dismissed:      bool           = False
    score_after:    Optional[float] = None

    def to_doc(self):
        return asdict(self)


# ── High-level data access ────────────────────────────────────

class SessionStore:
    def __init__(self, db: Database):
        self._db = db

    async def create_session(self, session_id: str) -> SessionDoc:
        doc = SessionDoc(session_id=session_id, start_time=time.time())
        await self._db.sessions.insert_one(doc.to_doc())
        return doc

    async def end_session(self, session_id: str, stats: dict):
        await self._db.sessions.update_one(
            {"session_id": session_id},
            {"$set": {**stats, "end_time": time.time()}},
        )

    async def log_posture_event(self, event: PostureEventDoc):
        """Insert a downsampled posture event (e.g., every 5 seconds)."""
        await self._db.posture_events.insert_one(event.to_doc())

    async def log_nudge(self, nudge: NudgeDoc):
        await self._db.nudges.insert_one(nudge.to_doc())

    async def mark_nudge_dismissed(self, session_id: str, timestamp: float):
        await self._db.nudges.update_one(
            {"session_id": session_id, "timestamp": {"$gte": timestamp - 30}},
            {"$set": {"dismissed": True}},
            sort=[("timestamp", DESCENDING)],
        )

    async def get_recent_sessions(self, limit: int = 30) -> List[dict]:
        cursor = self._db.sessions.find(
            {"end_time": {"$ne": None}},
            sort=[("start_time", DESCENDING)],
            limit=limit,
        )
        return [doc async for doc in cursor]

    async def get_session_timeline(self, session_id: str) -> List[dict]:
        cursor = self._db.posture_events.find(
            {"session_id": session_id},
            sort=[("timestamp", ASCENDING)],
        )
        return [doc async for doc in cursor]

    async def get_analytics(self) -> dict:
        """Aggregate analytics across all sessions."""
        pipeline = [
            {"$match": {"end_time": {"$ne": None}}},
            {"$group": {
                "_id": None,
                "total_sessions": {"$sum": 1},
                "avg_score":      {"$avg": "$avg_posture_score"},
                "total_nudges":   {"$sum": "$nudges_sent"},
                "dismiss_rate":   {"$avg": {
                    "$cond": [
                        {"$gt": ["$nudges_sent", 0]},
                        {"$divide": ["$nudges_dismissed", "$nudges_sent"]},
                        0,
                    ]
                }},
            }},
        ]
        result = await self._db.sessions.aggregate(pipeline).to_list(1)
        return result[0] if result else {}

    async def get_or_create_settings(self) -> dict:
        doc = await self._db.settings.find_one({"_id": "global"})
        if not doc:
            defaults = {
                "_id":                 "global",
                "ollama_model":        "llama3",
                "camera_index":        0,
                "alert_cooldown_secs": 180,
                "posture_threshold":   0.65,
                "deep_work_silent":    True,
                "theme":               "dark",
                "calibration_done":    False,
            }
            await self._db.settings.insert_one(defaults)
            return defaults
        return doc

    async def update_settings(self, updates: dict):
        await self._db.settings.update_one(
            {"_id": "global"},
            {"$set": updates},
            upsert=True,
        )