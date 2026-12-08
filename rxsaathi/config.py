"""All settings come from environment variables (or a .env file).

Copy `.env.example` to `.env` and fill in at least GEMINI_API_KEY.
Nothing in this file is secret — keys are only read from the environment.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:  # python-dotenv is optional; the app still runs without it
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except Exception:  # pragma: no cover
    pass

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SAMPLES_DIR = ROOT / "samples"
ASSETS_DIR = ROOT / "assets"

MEDICINE_DB_PATH = DATA_DIR / "medicines.parquet"
DRUG_KB_PATH = DATA_DIR / "drug_kb.json"
DEMO_CACHE_PATH = DATA_DIR / "demo_cache.json"


def _env_list(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name)
    if not raw:
        return list(default)
    return [x.strip() for x in raw.split(",") if x.strip()]


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    # Which AI to use: auto | gemini | groq | ollama | offline
    #   auto    -> Gemini if GEMINI_API_KEY is set, else Groq if GROQ_API_KEY is set, else offline
    #   ollama  -> a model running on your own laptop (most private; nothing leaves the machine)
    #   offline -> no AI at all; identification + dose decoding + saved demo answers still work
    llm_provider: str = "auto"
    gemini_api_key: str | None = None
    gemini_models: list[str] = field(default_factory=list)
    gemini_thinking: str = "low"  # low = fast; medium/high = slower but more careful
    groq_api_key: str | None = None
    groq_vision_model: str = "meta-llama/llama-4-scout-17b-16e-instruct"
    groq_text_model: str = "llama-3.3-70b-versatile"
    ollama_base_url: str = "http://localhost:11434/v1"
    ollama_model: str = "gemma3:4b"
    tts_provider: str = "gtts"  # gtts | gemini | off
    gemini_tts_model: str = "gemini-2.5-flash-preview-tts"
    enable_openfda: bool = True
    use_demo_cache: bool = True
    max_image_side: int = 1600
    request_timeout: float = 60.0

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            llm_provider=os.getenv("LLM_PROVIDER", "auto").strip().lower(),
            gemini_api_key=os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or None,
            gemini_models=_env_list(
                "GEMINI_MODELS",
                ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash"],
            ),
            gemini_thinking=os.getenv("GEMINI_THINKING", "low").strip().lower(),
            groq_api_key=os.getenv("GROQ_API_KEY") or None,
            groq_vision_model=os.getenv("GROQ_VISION_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct"),
            groq_text_model=os.getenv("GROQ_TEXT_MODEL", "llama-3.3-70b-versatile"),
            ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
            ollama_model=os.getenv("OLLAMA_MODEL", "gemma3:4b"),
            tts_provider=os.getenv("TTS_PROVIDER", "gtts").strip().lower(),
            gemini_tts_model=os.getenv("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts"),
            enable_openfda=_env_bool("ENABLE_OPENFDA", True),
            use_demo_cache=_env_bool("USE_DEMO_CACHE", True),
            max_image_side=int(os.getenv("MAX_IMAGE_SIDE", "1600")),
            request_timeout=float(os.getenv("REQUEST_TIMEOUT", "60")),
        )
