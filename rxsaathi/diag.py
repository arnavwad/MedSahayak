"""A small health report the app keeps in logs/status.json, so problems can be found without the Run window.

It records whether the AI key works, which model answered, and short error messages. It never stores what the user
typed, photos, medicine names or the API key (keys are scrubbed from error text).
"""
from __future__ import annotations

import json
import re
import threading
import time
from collections import deque

from .config import ROOT

STATUS_PATH = ROOT / "logs" / "status.json"
_KEY = re.compile(r"(AIza[0-9A-Za-z_\-]{20,}|AQ\.[0-9A-Za-z_\-.]{20,}|gsk_[0-9A-Za-z]{20,}|key=[^&\s]+)")
_lock = threading.Lock()
_state: dict = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": {}, "runs": deque(maxlen=25)}


def scrub(text: str | None, limit: int = 300) -> str:
    return _KEY.sub("[hidden]", str(text or ""))[:limit]


def _save() -> None:
    try:
        STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
        data = {**_state, "runs": list(_state["runs"]), "updated": time.strftime("%Y-%m-%d %H:%M:%S")}
        tmp = STATUS_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(STATUS_PATH)
    except OSError:
        pass  # a read-only folder must never break the app


def check(name: str, **info) -> None:
    """Record the result of a start-up check (ai, agent, jan_aushadhi...)."""
    with _lock:
        _state["checks"][name] = {k: scrub(v) if isinstance(v, str) else v for k, v in info.items()} | {
            "at": time.strftime("%H:%M:%S")}
        _save()


def run(**info) -> None:
    """Record one chat turn: which path answered, which model, which tools, any error. No user content."""
    with _lock:
        _state["runs"].append({k: scrub(v) if isinstance(v, str) else v for k, v in info.items()} | {
            "at": time.strftime("%H:%M:%S")})
        _save()


def snapshot() -> dict:
    with _lock:
        return {**_state, "runs": list(_state["runs"])[-5:]}
