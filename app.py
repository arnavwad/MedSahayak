"""MedSahayak AI — the web app.

Start it:   python app.py        (or press the green ▶ Run button in PyCharm)
It opens http://127.0.0.1:7860 in your browser by itself.

This file is a small, fast web server (FastAPI). The page itself lives in web/ (plain HTML, CSS
and JavaScript — no heavy framework), and all the medicine logic lives in the rxsaathi/ package.
Nothing a user uploads is written to disk: photos are processed in memory and then dropped.
"""
from __future__ import annotations

import base64
import inspect
import io
import json
import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

if sys.version_info < (3, 10):
    sys.exit("MedSahayak needs Python 3.11 or newer, but PyCharm started it with Python "
             f"{sys.version_info.major}.{sys.version_info.minor}.\nFix: run  bash run.command  once in PyCharm's Terminal, "
             "or choose the interpreter .venv312/bin/python inside the project folder.")
try:
    import fastapi  # noqa: F401
    import uvicorn  # noqa: F401
except ImportError:
    sys.exit("Some packages are missing for this Python.\nFix: run  bash run.command  once in PyCharm's Terminal "
             "(it installs everything), then press Run again.")

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field

from rxsaathi import diag
from rxsaathi import history as hist
from rxsaathi import jan_aushadhi
from rxsaathi.agent import Agent, Sessions
from rxsaathi.config import SAMPLES_DIR, Settings
from rxsaathi.i18n import LANGS
from rxsaathi.pipeline import Engine
from rxsaathi.privacy import load_clean_image, redact_image, tesseract_available
from rxsaathi.reader import image_fingerprint
from rxsaathi.safety import detect_red_flags, emergency_messages
from rxsaathi.tts import speak

WEB_DIR = Path(__file__).resolve().parent / "web"
SETTINGS = Settings.from_env()
ENGINE = Engine(SETTINGS)
OCR_OK = tesseract_available()
AGENT = Agent(ENGINE)        # the chat brain: an AI that decides which tools to use
SESSIONS = Sessions()        # conversations, in memory only (erased after 30 minutes)
MAX_UPLOAD_BYTES = 15 * 1024 * 1024
SAMPLES = {
    "prescription": ["rx_fever_gp.png", "rx_ortho.png", "rx_diabetes.png", "rx_unclear.png", "rx_fever_gp_photo.png"],
    "strip": ["strip_dolo.png"],
}

_no_telemetry = {}
if "telemetry" in inspect.signature(FastAPI.__init__).parameters:  # newer FastAPI: record nothing about requests
    _no_telemetry["telemetry"] = {"tracing": False, "metrics": False, "logs": False}
app = FastAPI(title="MedSahayak AI", docs_url=None, redoc_url=None, openapi_url=None, **_no_telemetry)
app.add_middleware(GZipMiddleware, minimum_size=1200)
app.mount("/web", StaticFiles(directory=WEB_DIR), name="web")


# One tiny AI request at start-up: proves the key works (shown in PyCharm's Run panel and on the page)
# and opens the connection early, so the first real photo is read faster.
AI_CHECK = {"state": "checking" if ENGINE.ai_ready else "off", "detail": ""}
AGENT_CHECK = {"state": "checking" if AGENT.ai_ready else "off"}
JA_STATUS = {"state": "loading"}


def _check_ai() -> None:
    from rxsaathi.llm import LLMUnavailable, run_with_fallback
    from rxsaathi.schemas import QAResult

    t0 = time.perf_counter()
    try:
        _, used = run_with_fallback(ENGINE.providers, "Reply in JSON only.",
                                    'Set answer to "ok" and answer_found_in_facts to true.', QAResult)
        AI_CHECK.update(state="ok", detail=f"{used} answered in {time.perf_counter() - t0:.1f} s")
    except LLMUnavailable as e:
        AI_CHECK.update(state="error", detail=diag.scrub(str(e)))
    from rxsaathi.llm import HEALTH

    diag.check("photo_reader", **AI_CHECK, models=HEALTH.report())
    print(f"  Photo reader check: {AI_CHECK['state'].upper()} — {AI_CHECK['detail']}", flush=True)


def _check_agent() -> None:
    AGENT_CHECK.clear()
    AGENT_CHECK.update(AGENT.ping())
    extra = f"{AGENT_CHECK.get('model')} in {AGENT_CHECK.get('seconds')} s" if AGENT_CHECK["state"] == "ok" else AGENT_CHECK.get("detail", "")
    print(f"  Chat AI check: {AGENT_CHECK['state'].upper()} — {extra}", flush=True)
    for model, err in (AGENT_CHECK.get("models") or {}).get("errors", {}).items():
        print(f"    skipping {model} for now: {err[:140]}", flush=True)


def _startup_checks() -> None:
    """Find the fastest working model once (chat first), so no user message waits on a slow or missing one."""
    if AGENT.ai_ready:
        _check_agent()
    else:
        diag.check("agent", state="off", detail="No GEMINI_API_KEY in .env")
    if ENGINE.ai_ready:
        _check_ai()


def _price_list() -> None:
    """Load the Jan Aushadhi list, and refresh the full list from the internet once a week (never blocks the app)."""
    AGENT.alts.warm()
    res = jan_aushadhi.refresh()
    if res.get("state") == "updated":
        AGENT.alts.reload()
    JA_STATUS.clear()
    JA_STATUS.update(res, medicines=AGENT.alts.meta.get("matched"), as_of=AGENT.alts.ja_as_of)
    diag.check("jan_aushadhi", **JA_STATUS)
    if res.get("state") in ("updated", "failed"):
        print(f"  Jan Aushadhi price list: {res['state']} ({res.get('rows') or res.get('detail')})", flush=True)


# ------------------------------------------------------------------ helpers
def _lang(x: str | None) -> str:
    return x if x in LANGS else "en"


def _image_from_upload(photo: UploadFile) -> Image.Image:
    data = photo.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "That photo is too large (over 15 MB). Please use a smaller one.")
    try:
        return load_clean_image(io.BytesIO(data), SETTINGS.max_image_side)
    except (UnidentifiedImageError, OSError):
        raise HTTPException(400, "That file is not a photo we can open. Please use a JPG or PNG picture.")


def _jpeg_data_url(img: Image.Image, quality: int = 88) -> str:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def _json_list(raw: str | None, limit: int) -> list:
    try:
        val = json.loads(raw or "[]")
    except json.JSONDecodeError:
        return []
    return val[:limit] if isinstance(val, list) else []


def _bundle(analysis: dict, session: list | None = None, history: list | None = None) -> dict:
    """Everything the page needs for one result, in English, Hindi and Marathi at once."""
    views = ENGINE.views(analysis, session_meds=session, history=history)
    entry = hist.make_entry({**analysis, "alerts": views["en"]["alerts"]}, views["en"]["cards"])
    return {"ok": True, "analysis": analysis, "views": views, "meta": analysis.get("meta") or {}, "history_entry": entry}


# ------------------------------------------------------------------- pages
@app.get("/", include_in_schema=False)
def index():
    return FileResponse(WEB_DIR / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/samples/{name}", include_in_schema=False)
def sample(name: str):
    if name not in SAMPLES["prescription"] + SAMPLES["strip"]:
        raise HTTPException(404)
    return FileResponse(SAMPLES_DIR / name, headers={"Cache-Control": "public, max-age=86400"})


# --------------------------------------------------------------------- API
@app.get("/api/status")
def status():
    return {"ai": ENGINE.ai_ready, "agent": AGENT.ai_ready, "ai_check": AI_CHECK, "agent_check": AGENT_CHECK,
            "jan_aushadhi": JA_STATUS, "providers": [p.name for p in ENGINE.providers], "ocr": OCR_OK, "samples": SAMPLES}


@app.get("/api/suggest")
def suggest(q: str = ""):
    return {"items": ENGINE.db.suggest(q[:60])}


class LookupIn(BaseModel):
    q: str = Field(max_length=200)
    history: list = Field(default_factory=list, max_length=60)


@app.post("/api/lookup")
def lookup(body: LookupIn):
    text = body.q.strip()
    if not text:
        raise HTTPException(400, "Type a medicine name.")
    flags = detect_red_flags(text)
    if flags:
        return {"ok": True, "emergency": {lang: emergency_messages(flags, lang) for lang in LANGS}}
    return _bundle(ENGINE.analyze_typed(text), [], body.history)


@app.post("/api/prepare")
def prepare(photo: UploadFile = File(...), hide_top: int = Form(0)):
    """Step 1 of reading a prescription: black out personal details on this computer, show what will be sent."""
    original = _image_from_upload(photo)
    top = hide_top if (OCR_OK or hide_top) else 22  # without OCR, cover the letterhead by default
    red, report = redact_image(original, hide_top_pct=max(0, min(int(top), 60)), auto=OCR_OK)
    return {
        "image": _jpeg_data_url(red),
        "fingerprint": image_fingerprint(original),
        "report": {"ocr": report.ocr_available, "counts": report.summary(), "top": report.hidden_top_pct},
    }


@app.post("/api/read")
def read(photo: UploadFile = File(...), fingerprint: str = Form(""), session: str = Form("[]"), history: str = Form("[]")):
    """Step 2: the (already blacked-out) photo goes to the AI, which copies each medicine line."""
    img = _image_from_upload(photo)
    session_meds = _json_list(session, 80)
    tag = f"Prescription {len({m.get('source_tag') for m in session_meds if isinstance(m, dict)}) + 1}"
    analysis = ENGINE.analyze_image(img, kind="prescription", source_tag=tag, fingerprint=fingerprint[:64] or None)
    if not analysis.get("ok"):
        return JSONResponse({"ok": False, "error": analysis.get("error") or "Could not read the photo."}, status_code=200)
    return _bundle(analysis, session_meds, _json_list(history, 60))


@app.post("/api/strip")
def strip(photo: UploadFile = File(...), history: str = Form("[]")):
    """Photo of a medicine strip or box: hide personal details, then read the printed name."""
    original = _image_from_upload(photo)
    red, _ = redact_image(original, auto=OCR_OK)
    analysis = ENGINE.analyze_image(red, original=original, kind="medicine_pack", source_tag="Pack")
    if not analysis.get("ok"):
        return JSONResponse({"ok": False, "error": analysis.get("error") or "Could not read the strip."}, status_code=200)
    return _bundle(analysis, [], _json_list(history, 60))


@app.post("/api/chat")
def chat(sid: str = Form(...), message: str = Form(""), lang: str = Form("en"), photo: UploadFile | None = File(None),
         photo_kind: str = Form("prescription"), fingerprint: str = Form(""), history: str = Form("[]"),
         intent: str = Form(""), first: str = Form("")):
    """One chat message. The answer streams back as events, so the page can show each step the agent takes."""
    if len(message) > 1000:
        raise HTTPException(400, "Please keep messages under 1000 characters.")
    img = _image_from_upload(photo) if photo is not None and photo.filename else None
    session = SESSIONS.get(sid)
    hist_items = _json_list(history, 60)

    def events():
        try:
            for ev in AGENT.run(session, message, _lang(lang), img, photo_kind, fingerprint[:64] or None, hist_items,
                                intent=intent[:20], first=first == "1"):
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
        except Exception as e:  # never leave the user without an answer
            yield f"data: {json.dumps({'type': 'error', 'text': f'{type(e).__name__}: {str(e)[:200]}'})}\n\n"
        yield 'data: {"type": "done"}\n\n'

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/chat/reset")
def chat_reset(sid: str = Form(...)):
    SESSIONS.drop(sid)
    return {"ok": True}


class MoreIn(BaseModel):
    analysis: dict
    med_id: str = Field(max_length=10)
    lang: str = "en"


@app.post("/api/more")
def more(body: MoreIn):
    """Extra detail for the "More info" page: plain-language AI wording + official label if needed."""
    return ENGINE.explain_one(body.analysis, body.med_id, _lang(body.lang))


@app.post("/api/side_effects")
def side_effects(body: MoreIn):
    """The side effects drop-down on a medicine card: checked side effects in the chosen language, plus a short AI
    list (marked as AI on screen) for ingredients we have no checked facts for."""
    return ENGINE.side_effects_for(body.analysis, body.med_id, _lang(body.lang))


class AskIn(BaseModel):
    question: str = Field(max_length=500)
    analysis: dict | None = None
    lang: str = "en"


@app.post("/api/ask")
def ask(body: AskIn):
    return ENGINE.answer(body.question, body.analysis, _lang(body.lang))


class TransItem(BaseModel):
    id: str = Field(max_length=80)
    text: str = Field(max_length=4000)


class TranslateIn(BaseModel):
    lang: str = "en"
    items: list[TransItem] = Field(default_factory=list, max_length=60)


@app.post("/api/translate")
def translate(body: TranslateIn):
    """Earlier AI replies in the newly chosen language (rule-written replies already come in all three)."""
    if not ENGINE.ai_ready:
        return JSONResponse({"error": "Translating needs the AI: add GEMINI_API_KEY to .env."}, status_code=503)
    try:
        return {"items": ENGINE.translate([(i.id, i.text) for i in body.items], _lang(body.lang))}
    except Exception as e:
        return JSONResponse({"error": f"Translation failed: {type(e).__name__}"}, status_code=503)


class SaltIn(BaseModel):
    key: str = Field(max_length=80)
    name: str = Field(max_length=120)


class FactsIn(BaseModel):
    salts: list[SaltIn] = Field(default_factory=list, max_length=12)


@app.post("/api/facts")
def facts(body: FactsIn):
    """Short AI summary for ingredients without checked facts (labelled as AI on screen)."""
    if not ENGINE.ai_ready:
        return JSONResponse({"error": "needs the AI"}, status_code=503)
    try:
        return {"facts": ENGINE.quick_facts([(x.key, x.name) for x in body.salts])}
    except Exception as e:
        return JSONResponse({"error": f"{type(e).__name__}"}, status_code=503)


class SpeakIn(BaseModel):
    text: str = Field(max_length=4000)
    lang: str = "en"


@app.post("/api/speak")
def speak_api(body: SpeakIn):
    path, err = speak(body.text, _lang(body.lang), SETTINGS)
    if err or not path:
        return JSONResponse({"error": err or "Voice unavailable."}, status_code=503)
    p = Path(path)
    audio = p.read_bytes()
    p.unlink(missing_ok=True)  # nothing is kept
    return Response(audio, media_type="audio/wav" if p.suffix == ".wav" else "audio/mpeg")


# --------------------------------------------------------------------- run
def _free_port(host: str, start: int) -> int:
    for port in range(start, start + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((host if host != "0.0.0.0" else "", port))
                return port
            except OSError:
                continue
    return start


def main() -> None:
    import uvicorn

    host = os.getenv("HOST") or ("0.0.0.0" if os.getenv("SPACE_ID") else "127.0.0.1")
    port = _free_port(host, int(os.getenv("PORT") or "7860"))
    url = f"http://127.0.0.1:{port}"
    ai = ", ".join(p.name for p in ENGINE.providers) or "OFF (add GEMINI_API_KEY to .env to read photos)"
    print(f"\n  MedSahayak AI is running:  {url}\n  AI: {ai}\n  To stop it: press the red square in PyCharm, or Ctrl+C.\n", flush=True)
    threading.Thread(target=_startup_checks, daemon=True).start()
    threading.Thread(target=_price_list, daemon=True).start()
    if host in ("127.0.0.1", "localhost") and not os.getenv("NO_BROWSER"):
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
