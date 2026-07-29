"""
config.py
────────────────────────────────────────────────────────────────
Single source of truth for all runtime configuration.
Values are read from environment variables (or .env via python-dotenv).
Import this module instead of scattering os.getenv() calls.
"""

import os
import sys
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()

def get_resource_path(relative_path: str) -> str:
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.dirname(os.path.dirname(__file__)), relative_path)

@dataclass
class Config:

    db_path: str = field(
        default_factory=lambda: os.path.join(
            os.path.expanduser("~"), ".posture-guardian", "data.db"
        )
    )

    # ── Ollama / LLM ───────────────────────────────────────────
    ollama_base:    str = field(default_factory=lambda: os.getenv("OLLAMA_BASE", "http://127.0.0.1:11434"))
    ollama_model:   str = field(default_factory=lambda: os.getenv("OLLAMA_MODEL", "llama3"))
    llm_timeout:    float = 30.0

    # ── Camera / perception ────────────────────────────────────
    camera_index:   int   = field(default_factory=lambda: int(os.getenv("CAMERA_INDEX", "0")))
    frame_width:    int   = 640
    frame_height:   int   = 480
    target_fps:     int   = 30
    blazepose_complexity: int = 1   # 0=Lite, 1=Full, 2=Heavy

    # ── Alert logic ────────────────────────────────────────────
    posture_threshold:    float = field(default_factory=lambda: float(os.getenv("POSTURE_THRESHOLD", "0.65")))
    alert_cooldown_secs:  int   = field(default_factory=lambda: int(os.getenv("ALERT_COOLDOWN_SECS", "180")))
    deep_work_silent:     bool  = field(default_factory=lambda: os.getenv("DEEP_WORK_SILENT", "true").lower() == "true")

    # ── RL brain ───────────────────────────────────────────────
    rl_weights_path:   str = field(default_factory=lambda: get_resource_path("rl_brain/weights/ppo_posture.pt"))
    rl_buffer_size:    int = 64
    rl_learning_rate:  float = 3e-4

    # ── API ────────────────────────────────────────────────────
    api_host:   str = "0.0.0.0"
    api_port:   int = 8000
    cors_origins: list = field(default_factory=lambda: [
        "http://localhost:3000",
        "http://localhost:5173",
    ])

    # ── Persistence intervals ──────────────────────────────────
    db_event_interval_secs: float = 5.0   # how often to write posture events to Mongo
    score_window_size:      int   = 300   # samples kept in rolling window (≈5 min @ 1Hz)


# Singleton
cfg = Config()