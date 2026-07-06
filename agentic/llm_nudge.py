"""
agentic/llm_nudge.py
────────────────────────────────────────────────────────────────
The "Voice" layer — generates hyper-contextual posture nudges
via a locally-running Ollama model (Llama 3, Phi-3, Mistral, etc.)

Rather than "Sit up straight!", the agent crafts messages like:
  "You've been leaning forward for 4 minutes — perfect time to
   commit that function and roll your shoulders back."
"""

import httpx
import logging
import time
import asyncio
from dataclasses import dataclass
from typing import Optional
from backend.config import cfg

logger = logging.getLogger(__name__)

# ── Message severity templates ────────────────────────────────────────────────

SEVERITY_CONTEXT = {
    "gentle_nudge": (
        "The user has MILD posture deviation. Write a very short (1 sentence, max 15 words), "
        "non-intrusive reminder. Keep it casual and encouraging. No emojis."
    ),
    "firm_nudge": (
        "The user has MODERATE posture deviation and has been slouching for a while. "
        "Write a direct but friendly 2-sentence nudge. Suggest one micro-action "
        "(e.g., roll shoulders, adjust chair). No emojis."
    ),
    "break_reminder": (
        "The user has been working for a long time with poor posture. "
        "Write a 2-3 sentence break suggestion. Suggest a specific 5-minute stretch or "
        "movement. Keep it practical. No emojis."
    ),
}

SYSTEM_PROMPT = """\
You are a health-focused productivity companion embedded in a developer's desktop.
You deliver posture and wellness nudges that are:
- BRIEF: never more than 3 sentences total
- CONTEXTUAL: tailored to what the user is currently doing
- NON-PREACHY: no lectures, just helpful observations
- SPECIFIC: give one concrete micro-action, not vague advice
- VARIED: never repeat the same phrasing twice in a session

Tone: Like a sharp, caring colleague who respects your time.
You NEVER use emojis, bullet points, or markdown formatting.
Output ONLY the nudge text, nothing else.
"""


@dataclass
class NudgeRequest:
    severity:       str             # gentle_nudge | firm_nudge | break_reminder
    active_app:     str             # e.g. "VS Code", "Terminal", "Browser"
    active_window:  str             # window title
    posture_score:  float
    bad_seconds:    int             # how long the user has had bad posture
    session_minutes: int


@dataclass
class NudgeResponse:
    message:        str
    severity:       str
    timestamp:      float
    model:          str
    fallback_used:  bool = False


# ── Fallback messages (when Ollama is offline) ────────────────────────────────

FALLBACKS = {
    "gentle_nudge": [
        "Quick posture check — chin up, shoulders back.",
        "Notice your neck position — a small adjustment now prevents pain later.",
        "Micro-reset: take a breath, lengthen your spine.",
    ],
    "firm_nudge": [
        "You've been leaning forward for a few minutes. Roll your shoulders back and sit tall.",
        "Posture alert: plant both feet, relax your shoulders, lift your gaze.",
        "Your spine needs a moment — adjust your seat and check your screen height.",
    ],
    "break_reminder": [
        "Time for a 5-minute break. Stand up, look at something 20 feet away, and stretch your chest.",
        "You've earned a break. Step away, shake out your hands, and walk for 5 minutes.",
        "Long session detected. Get up, do 10 shoulder rolls, and refill your water.",
    ],
}

_fallback_counters = {"gentle_nudge": 0, "firm_nudge": 0, "break_reminder": 0}


def _get_fallback(severity: str) -> str:
    messages = FALLBACKS.get(severity, FALLBACKS["gentle_nudge"])
    idx = _fallback_counters[severity] % len(messages)
    _fallback_counters[severity] += 1
    return messages[idx]


# ── Prompt builder ────────────────────────────────────────────────────────────

def _build_prompt(req: NudgeRequest) -> str:
    severity_instruction = SEVERITY_CONTEXT.get(req.severity, SEVERITY_CONTEXT["gentle_nudge"])

    app_context = ""
    title_lower = req.active_window.lower()

    if "code" in req.active_app.lower() or "vscode" in req.active_app.lower():
        app_context = f"The user is coding in {req.active_app}."
        if any(kw in title_lower for kw in ["debug", "test", "error", "exception"]):
            app_context += " They appear to be debugging."
        elif any(kw in title_lower for kw in ["git", "merge", "branch"]):
            app_context += " They are doing version control work."

    elif "terminal" in req.active_app.lower() or "iterm" in req.active_app.lower():
        app_context = "The user is working in a terminal."

    elif any(b in req.active_app.lower() for b in ["chrome", "firefox", "safari", "edge"]):
        app_context = f"The user is browsing in {req.active_app}."
        if any(kw in title_lower for kw in ["stackoverflow", "github", "docs", "mdn"]):
            app_context += " They appear to be reading technical documentation."

    elif "figma" in req.active_app.lower() or "sketch" in req.active_app.lower():
        app_context = "The user is doing design work."

    else:
        app_context = f"The user is working in {req.active_app}."

    return (
        f"{severity_instruction}\n\n"
        f"Context: {app_context}\n"
        f"Posture score: {req.posture_score:.0%}. "
        f"They have had poor posture for {req.bad_seconds} seconds. "
        f"They have been in this session for {req.session_minutes} minutes.\n\n"
        f"Write the nudge now:"
    )


# ── Main engine ───────────────────────────────────────────────────────────────

class NudgeEngine:
    def __init__(
        self,
        ollama_base: str = cfg.ollama_base,
        model: str = cfg.ollama_model,
        timeout: float = cfg.llm_timeout,
    ):
        self.ollama_base = ollama_base
        self.model       = model
        self.timeout     = timeout
        self._client     = httpx.AsyncClient(base_url=ollama_base, timeout=timeout)
        self._available: Optional[bool] = None
        self._session_messages: list[str] = []   # dedup recent messages

    async def check_ollama(self) -> bool:
        """Ping Ollama — returns True if available."""
        try:
            r = await self._client.get("/api/tags")
            self._available = r.status_code == 200
            if not self._available:
                logger.warning("Ollama responded with status code %s during health check", r.status_code)
        except httpx.ConnectError as exc:
            logger.error("Ollama health check failed (Connection Refused): %s. Make sure Ollama is running at %s.", exc, self.ollama_base)
            self._available = False
        except httpx.TimeoutException as exc:
            logger.error("Ollama health check timed out (Timeout): %s.", exc)
            self._available = False
        except Exception as exc:
            logger.error("Unexpected error during Ollama health check: %s (%s)", type(exc).__name__, exc)
            self._available = False
        return self._available

    async def generate_nudge(self, req: NudgeRequest) -> NudgeResponse:
        """Generate a contextual nudge. Falls back gracefully if Ollama is offline."""
        if self._available is None:
            await self.check_ollama()

        if not self._available:
            return NudgeResponse(
                message=_get_fallback(req.severity),
                severity=req.severity,
                timestamp=time.time(),
                model="fallback",
                fallback_used=True,
            )

        prompt = _build_prompt(req)

        try:
            payload = {
                "model":  self.model,
                "system": SYSTEM_PROMPT,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.8,
                    "top_p": 0.9,
                    "num_predict": 80,
                },
            }
            r = await self._client.post("/api/generate", json=payload)
            r.raise_for_status()
            data = r.json()
            message = data.get("response", "").strip()

            if not message or len(message) < 5:
                raise ValueError("Empty response from Ollama")

            # Dedup — avoid repeating the same message within a session
            if message in self._session_messages[-5:]:
                message = _get_fallback(req.severity)
                return NudgeResponse(
                    message=message, severity=req.severity,
                    timestamp=time.time(), model=self.model, fallback_used=True,
                )

            self._session_messages.append(message)
            if len(self._session_messages) > 20:
                self._session_messages.pop(0)

            return NudgeResponse(
                message=message,
                severity=req.severity,
                timestamp=time.time(),
                model=self.model,
            )

        except httpx.ConnectError as exc:
            logger.error("OLLAMA ERROR: Connection Refused! Details: %s. Please verify that Ollama is running locally at %s", exc, self.ollama_base)
            self._available = False
            return NudgeResponse(
                message=_get_fallback(req.severity),
                severity=req.severity,
                timestamp=time.time(),
                model="fallback",
                fallback_used=True,
            )
        except httpx.TimeoutException as exc:
            logger.error("OLLAMA ERROR: Request Timed Out after %s seconds! Details: %s. Your model might be cold-booting.", self.timeout, exc)
            self._available = False
            return NudgeResponse(
                message=_get_fallback(req.severity),
                severity=req.severity,
                timestamp=time.time(),
                model="fallback",
                fallback_used=True,
            )
        except httpx.HTTPStatusError as exc:
            logger.error("OLLAMA ERROR: HTTP Failure! Status Code: %d | Response Text: %s", exc.response.status_code, exc.response.text)
            self._available = False
            return NudgeResponse(
                message=_get_fallback(req.severity),
                severity=req.severity,
                timestamp=time.time(),
                model="fallback",
                fallback_used=True,
            )
        except Exception as exc:
            logger.error("OLLAMA ERROR: Unexpected Exception! Type: %s | Message: %s", type(exc).__name__, exc)
            self._available = False
            return NudgeResponse(
                message=_get_fallback(req.severity),
                severity=req.severity,
                timestamp=time.time(),
                model="fallback",
                fallback_used=True,
            )

    FALLBACK_NUDGES = {
    "gentle_nudge": [
        "Heads up — you've been leaning forward for a few minutes.",
        "Quick check: shoulders back, chin in.",
    ],
    "firm_nudge": [
        "You've been slouching for a while. Roll your shoulders back and sit up.",
        "Your spine is taking a beating. Adjust your posture now.",
    ],
    "break_reminder": [
        "You've been at it for a long time. Stand up and stretch for 5 minutes.",
        "Time for a break. Walk around, your back will thank you.",
    ],
}
    async def close(self):
        await self._client.aclose()