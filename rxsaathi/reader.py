"""Read a prescription / medicine pack image with a vision AI (after privacy redaction).

If no AI is available (offline, no key, rate-limited), bundled SAMPLE images can still be
demoed from saved readings in data/demo_cache.json. Those are matched with a perceptual
fingerprint of the image, and the app clearly says "Demo mode: saved reading".
"""
from __future__ import annotations

import json
from functools import lru_cache

from PIL import Image

from .config import DEMO_CACHE_PATH
from .llm import LLMUnavailable, Provider, run_with_fallback
from .privacy import redact_text, to_jpeg_bytes
from .prompts import READ_PROMPT, READ_SYSTEM
from .schemas import ReadItem, ReadResult


# ------------------------------------------------------------ fingerprints
def image_fingerprint(img: Image.Image) -> str:
    """256-bit difference hash: survives re-encoding/resizing, different for different documents."""
    g = img.convert("L").resize((17, 16), Image.LANCZOS)
    px = list(g.tobytes())  # 8-bit grayscale values, works on all Pillow versions
    bits = 0
    for row in range(16):
        for col in range(16):
            left, right = px[row * 17 + col], px[row * 17 + col + 1]
            bits = (bits << 1) | (1 if left > right else 0)
    return f"{bits:064x}"


def fingerprint_distance(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


@lru_cache(maxsize=1)
def _demo_cache() -> dict:
    if DEMO_CACHE_PATH.exists():
        return json.loads(DEMO_CACHE_PATH.read_text(encoding="utf-8"))
    return {}


def cached_reading(fingerprint: str | None, max_distance: int = 14) -> tuple[ReadResult, str] | None:
    if not fingerprint:
        return None
    best = None
    for name, item in _demo_cache().items():
        d = fingerprint_distance(fingerprint, item["fingerprint"])
        if d <= max_distance and (best is None or d < best[0]):
            best = (d, name, item)
    if best:
        return ReadResult.model_validate(best[2]["read"]), best[1]
    return None


# ----------------------------------------------------------------- cleanup
def sanitize(res: ReadResult) -> ReadResult:
    """Defence in depth: clamp values, drop empty lines, mask any personal data the AI echoed."""
    meds: list[ReadItem] = []
    for m in res.medicines:
        if not (m.name_as_written or m.possible_reading or m.raw_text or m.composition_as_written):
            continue
        m.confidence = min(max(float(m.confidence or 0), 0.0), 1.0)
        if m.name_as_written is None and m.legibility == "clear":
            m.legibility = "partly_unclear"
            if "name_as_written" not in m.unclear_fields:
                m.unclear_fields.append("name_as_written")
        for f in ("raw_text", "instructions_as_written"):
            v = getattr(m, f)
            if v:
                setattr(m, f, redact_text(v)[0])
        meds.append(m)
    res.medicines = meds
    for f in ("notes", "advice_as_written", "diagnosis_as_written", "follow_up_as_written"):
        v = getattr(res, f)
        if v:
            setattr(res, f, redact_text(v)[0])
    return res


def read_image(img: Image.Image, providers: list[Provider], kind: str = "prescription",
               fingerprint: str | None = None, use_cache: bool = True) -> tuple[ReadResult | None, dict]:
    meta = {"provider": None, "from_cache": False, "cache_name": None, "error": None}
    if providers:
        try:
            res, used = run_with_fallback(providers, READ_SYSTEM, READ_PROMPT.get(kind, READ_PROMPT["prescription"]),
                                          ReadResult, images=[to_jpeg_bytes(img)])
            meta["provider"] = used
            return sanitize(res), meta
        except LLMUnavailable as e:
            meta["error"] = str(e)
    if use_cache:
        hit = cached_reading(fingerprint)
        if hit:
            meta["from_cache"], meta["cache_name"] = True, hit[1]
            return hit[0], meta
    if not providers and not meta["error"]:
        meta["error"] = "No AI service is set up (add GEMINI_API_KEY to .env)."
    return None, meta
