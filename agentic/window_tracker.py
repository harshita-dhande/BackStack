"""
agentic/window_tracker.py
────────────────────────────────────────────────────────────────
Cross-platform active-window tracker.
Returns app name + window title so the LLM can craft context-aware nudges.
"""

import sys
import logging
import subprocess

logger = logging.getLogger(__name__)


def get_active_window() -> dict:
    """
    Returns {"app": str, "title": str} for the currently focused window.
    Falls back gracefully on any platform error.
    """
    try:
        if sys.platform == "win32":
            return _get_windows()
        elif sys.platform == "darwin":
            return _get_macos()
        else:
            return _get_linux()
    except Exception as e:
        logger.debug("Window tracker error: %s", e)
        return {"app": "Unknown", "title": ""}


def _get_windows() -> dict:
    import ctypes
    import ctypes.wintypes

    hwnd = ctypes.windll.user32.GetForegroundWindow()
    length = ctypes.windll.user32.GetWindowTextLengthW(hwnd) + 1
    title = ctypes.create_unicode_buffer(length)
    ctypes.windll.user32.GetWindowTextW(hwnd, title, length)

    # Get process name
    pid = ctypes.wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))

    import psutil
    try:
        proc = psutil.Process(pid.value)
        app = proc.name().replace(".exe", "")
    except Exception:
        app = "Unknown"

    return {"app": app, "title": title.value}


def _get_macos() -> dict:
    script = '''
    tell application "System Events"
        set frontApp to name of first process whose frontmost is true
        set frontTitle to ""
        try
            set frontTitle to name of front window of (first process whose frontmost is true)
        end try
        return frontApp & "|" & frontTitle
    end tell
    '''
    result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=2)
    parts = result.stdout.strip().split("|")
    return {
        "app":   parts[0] if len(parts) > 0 else "Unknown",
        "title": parts[1] if len(parts) > 1 else "",
    }


def _get_linux() -> dict:
    # Try xdotool first (X11), then fallback
    try:
        win_id = subprocess.run(
            ["xdotool", "getactivewindow"], capture_output=True, text=True, timeout=1
        ).stdout.strip()
        name = subprocess.run(
            ["xdotool", "getwindowname", win_id], capture_output=True, text=True, timeout=1
        ).stdout.strip()
        pid = subprocess.run(
            ["xdotool", "getwindowpid", win_id], capture_output=True, text=True, timeout=1
        ).stdout.strip()

        import psutil
        try:
            proc = psutil.Process(int(pid))
            app = proc.name()
        except Exception:
            app = "Unknown"

        return {"app": app, "title": name}
    except FileNotFoundError:
        pass

    # Fallback: wmctrl
    try:
        result = subprocess.run(
            ["wmctrl", "-lp"], capture_output=True, text=True, timeout=1
        ).stdout
        for line in result.splitlines():
            if "*" in line or "active" in line.lower():
                parts = line.split(None, 4)
                return {"app": "Unknown", "title": parts[-1] if len(parts) >= 5 else ""}
    except Exception:
        pass

    return {"app": "Unknown", "title": ""}


def is_deep_work(app: str, title: str) -> bool:
    """
    Heuristic: is the user in a deep/focused coding context?
    """
    deep_work_apps = {
        "code", "vscodium", "cursor", "vim", "nvim", "neovim",
        "emacs", "jetbrains", "intellij", "pycharm", "webstorm",
        "goland", "clion", "terminal", "iterm", "iterm2",
        "alacritty", "kitty", "warp", "hyper", "gnome-terminal",
        "konsole", "xterm", "zsh", "bash", "fish",
    }
    app_lower = app.lower()
    for kw in deep_work_apps:
        if kw in app_lower:
            return True

    # Check window title too
    title_lower = title.lower()
    title_signals = ["debug", "compile", "running", "test", "docker", "ssh", "git"]
    return any(s in title_lower for s in title_signals)