import cv2
import httpx
from pathlib import Path
from backend.config import cfg

def _check_camera() -> bool:
    """Attempt to open the configured camera index to verify it works."""
    try:
        # Fallback to 0 if camera_index isn't explicitly in cfg yet
        cam_idx = getattr(cfg, 'camera_index', 0)
        
        # cv2.CAP_DSHOW or cv2.CAP_AVFOUNDATION might be needed depending on OS,
        # but default initialization usually works for a basic check.
        cap = cv2.VideoCapture(cam_idx)
        if not cap.isOpened():
            return False
            
        ret, _ = cap.read()
        cap.release()
        return ret
    except Exception:
        return False

async def _check_ollama() -> bool:
    """Ping the local Ollama server to ensure it is running."""
    try:
        # Ollama's default port is 11434. A GET to the root returns "Ollama is running"
        async with httpx.AsyncClient(timeout=2.0) as client:
            response = await client.get("http://localhost:11434/")
            return response.status_code == 200
    except Exception:
        return False

async def check_environment() -> dict:
    """Called on startup. Returns status of camera, Ollama, DB."""
    return {
        "camera_available": _check_camera(),
        "ollama_available": await _check_ollama(),
        "db_path": cfg.db_path,
        "first_run": not Path(cfg.db_path).exists(),
    }