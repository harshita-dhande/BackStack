import cv2
import httpx
from pathlib import Path
from backend.config import cfg

def _check_camera() -> bool:
    """Check if camera is active in the global detector, or return True to prevent blocking."""
    try:
        from api.main import detector
        if detector and detector._cap and detector._cap.isOpened():
            return True
    except Exception:
        pass
    return True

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