"""
db/models.py
────────────────────────────────────────────────────────────────
SQLite backend via aiosqlite:
  - sessions      : per-work-session aggregate stats
  - posture_events: time-series posture frames
  - nudges        : history of interventions + outcomes
  - settings      : global settings (JSON blob)
"""

import time
import logging
import json
import os
import aiosqlite
from dataclasses import dataclass, asdict, field
from typing import Optional, List, Any

from backend.config import cfg 

logger = logging.getLogger(__name__)



# ── Document schemas (Unchanged) ──────────────────────────────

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


# ── Database Connection Manager ───────────────────────────────

class Database:

    def __init__(self, uri: str = None):
        # Default to the config path if no URI is passed by main.py
        self.db_path = uri or cfg.db_path
        self._conn = None
        
        # CRITICAL: Ensure the ~/.posture-guardian directory exists
        db_dir = os.path.dirname(self.db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)

    async def get_conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            self._conn = await aiosqlite.connect(self.db_path)
            self._conn.row_factory = aiosqlite.Row
        return self._conn

    async def init_indexes(self):
        """Creates SQLite tables (keeps the 'init_indexes' name for api/main.py compatibility)."""
        conn = await self.get_conn()
        
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                start_time REAL,
                end_time REAL,
                avg_posture_score REAL,
                min_posture_score REAL,
                total_frames INTEGER,
                bad_frames INTEGER,
                nudges_sent INTEGER,
                nudges_dismissed INTEGER,
                active_app_summary TEXT
            )
        ''')

        await conn.execute('''
            CREATE TABLE IF NOT EXISTS posture_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                timestamp REAL,
                score REAL,
                alert_level TEXT,
                neck_tilt REAL,
                shoulder_tilt REAL,
                spine_lean REAL
            )
        ''')
        await conn.execute('CREATE INDEX IF NOT EXISTS idx_pe_session ON posture_events(session_id)')
        await conn.execute('CREATE INDEX IF NOT EXISTS idx_pe_time ON posture_events(timestamp)')

        await conn.execute('''
            CREATE TABLE IF NOT EXISTS nudges (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                timestamp REAL,
                severity TEXT,
                message TEXT,
                model TEXT,
                active_app TEXT,
                score_at_nudge REAL,
                dismissed BOOLEAN,
                score_after REAL
            )
        ''')
        await conn.execute('CREATE INDEX IF NOT EXISTS idx_nudge_session ON nudges(session_id)')

        await conn.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                id TEXT PRIMARY KEY,
                data TEXT
            )
        ''')

        await conn.commit()
        logger.info("SQLite tables and indexes created")

    async def close(self):
        if self._conn:
            await self._conn.close()
            self._conn = None


# ── High-level data access ────────────────────────────────────

class SessionStore:
    def __init__(self, db: Database):
        self._db = db

    async def create_session(self, session_id: str) -> SessionDoc:
        doc = SessionDoc(session_id=session_id, start_time=time.time())
        conn = await self._db.get_conn()
        
        await conn.execute(
            """INSERT INTO sessions 
               (session_id, start_time, avg_posture_score, min_posture_score, total_frames, 
                bad_frames, nudges_sent, nudges_dismissed, active_app_summary) 
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (doc.session_id, doc.start_time, doc.avg_posture_score, doc.min_posture_score,
             doc.total_frames, doc.bad_frames, doc.nudges_sent, doc.nudges_dismissed,
             json.dumps(doc.active_app_summary))
        )
        await conn.commit()
        return doc

    async def end_session(self, session_id: str, stats: dict):
        conn = await self._db.get_conn()
        stats["end_time"] = time.time()
        
        set_clauses = []
        values = []
        for k, v in stats.items():
            set_clauses.append(f"{k} = ?")
            values.append(json.dumps(v) if isinstance(v, dict) else v)
            
        values.append(session_id)
        query = f"UPDATE sessions SET {', '.join(set_clauses)} WHERE session_id = ?"
        
        await conn.execute(query, values)
        await conn.commit()

    async def log_posture_event(self, event: PostureEventDoc):
        conn = await self._db.get_conn()
        await conn.execute(
            """INSERT INTO posture_events 
               (session_id, timestamp, score, alert_level, neck_tilt, shoulder_tilt, spine_lean) 
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (event.session_id, event.timestamp, event.score, event.alert_level, 
             event.neck_tilt, event.shoulder_tilt, event.spine_lean)
        )
        await conn.commit()

    async def log_nudge(self, nudge: NudgeDoc):
        conn = await self._db.get_conn()
        await conn.execute(
            """INSERT INTO nudges 
               (session_id, timestamp, severity, message, model, active_app, score_at_nudge, dismissed, score_after) 
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (nudge.session_id, nudge.timestamp, nudge.severity, nudge.message,
             nudge.model, nudge.active_app, nudge.score_at_nudge, nudge.dismissed, nudge.score_after)
        )
        await conn.commit()

    async def mark_nudge_dismissed(self, session_id: str, timestamp: float):
        conn = await self._db.get_conn()
        # SQLite needs a subquery to LIMIT an UPDATE statement
        await conn.execute(
            """UPDATE nudges SET dismissed = 1 
               WHERE id = (
                   SELECT id FROM nudges 
                   WHERE session_id = ? AND timestamp >= ? 
                   ORDER BY timestamp DESC LIMIT 1
               )""",
            (session_id, timestamp - 30)
        )
        await conn.commit()

    async def get_recent_sessions(self, limit: int = 30) -> List[dict]:
        conn = await self._db.get_conn()
        async with conn.execute(
            "SELECT * FROM sessions WHERE end_time IS NOT NULL ORDER BY start_time DESC LIMIT ?", 
            (limit,)
        ) as cursor:
            rows = await cursor.fetchall()
            
        results = []
        for r in rows:
            d = dict(r)
            if "active_app_summary" in d and d["active_app_summary"]:
                d["active_app_summary"] = json.loads(d["active_app_summary"])
            results.append(d)
        return results

    async def get_session_timeline(self, session_id: str) -> List[dict]:
        conn = await self._db.get_conn()
        async with conn.execute(
            "SELECT * FROM posture_events WHERE session_id = ? ORDER BY timestamp ASC",
            (session_id,)
        ) as cursor:
            rows = await cursor.fetchall()
            
        return [{k: v for k, v in dict(r).items() if k != "id"} for r in rows]

    async def get_analytics(self) -> dict:
        conn = await self._db.get_conn()
        query = """
            SELECT 
                COUNT(*) as total_sessions,
                AVG(avg_posture_score) as avg_score,
                SUM(nudges_sent) as total_nudges,
                AVG(CASE WHEN nudges_sent > 0 THEN CAST(nudges_dismissed AS FLOAT) / nudges_sent ELSE 0 END) as dismiss_rate
            FROM sessions 
            WHERE end_time IS NOT NULL
        """
        async with conn.execute(query) as cursor:
            row = await cursor.fetchone()
            
        if not row or row["total_sessions"] == 0:
            return {}
            
        return {
            "total_sessions": row["total_sessions"],
            "avg_score": row["avg_score"] or 0.0,
            "total_nudges": row["total_nudges"] or 0,
            "dismiss_rate": row["dismiss_rate"] or 0.0
        }

    async def get_or_create_settings(self) -> dict:
        conn = await self._db.get_conn()
        async with conn.execute("SELECT data FROM settings WHERE id = 'global'") as cursor:
            row = await cursor.fetchone()
            
        if row:
            return json.loads(row["data"])
            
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
        await conn.execute(
            "INSERT INTO settings (id, data) VALUES (?, ?)", 
            ("global", json.dumps(defaults))
        )
        await conn.commit()
        return defaults

    async def update_settings(self, updates: dict):
        current_settings = await self.get_or_create_settings()
        
        # Merge new updates into existing settings (replicates Mongo's $set behavior)
        current_settings.update(updates)
        current_settings["_id"] = "global"  # Ensure this isn't lost
        
        conn = await self._db.get_conn()
        await conn.execute(
            "UPDATE settings SET data = ? WHERE id = 'global'", 
            (json.dumps(current_settings),)
        )
        await conn.commit()