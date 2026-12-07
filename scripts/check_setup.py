"""Run this first:  python scripts/check_setup.py
It checks everything a beginner usually trips over and tells you how to fix it.
"""
from __future__ import annotations

import importlib
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OK, WARN, BAD = "✅", "⚠️ ", "❌"
problems = 0


def say(sym, msg, fix=None):
    global problems
    print(f"{sym} {msg}")
    if fix:
        print(f"     ↳ {fix}")
    if sym == BAD:
        problems += 1


# 1. Python version
v = sys.version_info
if v >= (3, 11):
    say(OK, f"Python {v.major}.{v.minor}")
else:
    say(BAD, f"Python {v.major}.{v.minor} is too old (need 3.11+)",
        "Mac: brew install python@3.12, then create the venv with python3.12 -m venv .venv")

# 2. Packages
for mod, pipname in [("fastapi", "fastapi"), ("uvicorn", "uvicorn"), ("multipart", "python-multipart"), ("google.genai", "google-genai"), ("rapidfuzz", "rapidfuzz"), ("pandas", "pandas"),
                     ("pyarrow", "pyarrow"), ("PIL", "pillow"), ("pytesseract", "pytesseract"), ("gtts", "gTTS"),
                     ("dotenv", "python-dotenv"), ("openai", "openai")]:
    try:
        importlib.import_module(mod)
        say(OK, f"package {pipname}")
    except Exception:
        say(BAD, f"package {pipname} missing", "pip install -r requirements.txt   (inside your activated .venv)")

# 3. Tesseract (privacy shield)
from rxsaathi.privacy import tesseract_available  # noqa: E402

if tesseract_available():
    import pytesseract

    langs = set(pytesseract.get_languages(config=""))
    say(OK, f"Tesseract OCR {pytesseract.get_tesseract_version()} (languages: {', '.join(sorted(langs & {'eng', 'hin', 'mar'}))})")
    if not {"hin", "mar"} <= langs:
        say(WARN, "Hindi/Marathi OCR packs not installed (optional)", "Mac: brew install tesseract-lang")
else:
    say(WARN, "Tesseract not found — automatic hiding of personal details is OFF (manual painting still works)",
        "Mac: brew install tesseract tesseract-lang   |  Ubuntu: sudo apt install tesseract-ocr")

# 4. Data files
for f, how in [("data/medicines.parquet", "python scripts/prepare_medicine_db.py"),
               ("data/drug_kb.json", "python scripts/_kb_source.py"),
               ("data/demo_cache.json", "python scripts/make_samples.py")]:
    p = ROOT / f
    say(OK if p.exists() else BAD, f"{f} {'(%.1f MB)' % (p.stat().st_size / 1e6) if p.exists() else 'missing'}", None if p.exists() else how)

# 5. .env and keys
from rxsaathi.config import Settings  # noqa: E402

if not (ROOT / ".env").exists():
    say(WARN, ".env not found", "cp .env.example .env   then paste your GEMINI_API_KEY")
s = Settings.from_env()
if s.llm_provider == "offline":
    say(WARN, "LLM_PROVIDER=offline — only sample images and typed names will work")
elif not (s.gemini_api_key or s.groq_api_key or s.llm_provider == "ollama"):
    say(WARN, "No AI key set — app runs in offline/demo mode", "Get a free key at https://aistudio.google.com/apikey and put it in .env")

# 6. Live AI check (tiny text-only request)
from rxsaathi.llm import LLMUnavailable, build_providers, run_with_fallback  # noqa: E402
from rxsaathi.schemas import QAResult  # noqa: E402

providers = build_providers(s)
if providers:
    try:
        res, used = run_with_fallback(providers, "Reply in JSON only.",
                                      'Set answer to "pong" and answer_found_in_facts to true.', QAResult)
        say(OK, f"AI reachable: {used} → {res.answer!r}")
    except LLMUnavailable as e:
        say(BAD, f"AI not reachable: {str(e)[:220]}",
            "Check the key, your internet, or wait a minute if you hit the free-tier rate limit (429). "
            "If a model name is not found, edit GEMINI_MODELS in .env.")

# 7. Medicine database smoke test
try:
    from rxsaathi.identify import get_db

    r = get_db().identify("Dolo 650", form="tablet")
    say(OK if r.found else BAD, f"Database lookup: Dolo 650 → {r.composition_label() or 'not found'}")
except Exception as e:
    say(BAD, f"Database not loading: {e}", "python scripts/prepare_medicine_db.py")

print("\nAll good — run:  python app.py" if problems == 0 else f"\n{problems} problem(s) to fix above.")
if shutil.which("ollama") and s.llm_provider != "ollama":
    print("Tip: Ollama is installed — LLM_PROVIDER=ollama keeps everything on this laptop (needs a vision model).")
_ = os
