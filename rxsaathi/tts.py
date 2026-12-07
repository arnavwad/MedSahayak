"""Read the explanation aloud in English, Hindi or Marathi.

Default: gTTS (free, no key). Optional: Gemini TTS (TTS_PROVIDER=gemini). Audio files go
to a temporary folder and are deleted automatically by the app's cache cleaner.
"""
from __future__ import annotations

import tempfile
import uuid
import wave
from pathlib import Path

from .config import Settings

_TMP = Path(tempfile.gettempdir()) / "rxsaathi_audio"
_GTTS_LANG = {"en": "en", "hi": "hi", "mr": "mr"}


def _out(ext: str) -> Path:
    _TMP.mkdir(parents=True, exist_ok=True)
    return _TMP / f"{uuid.uuid4().hex}.{ext}"


def speak(text: str, lang: str, settings: Settings) -> tuple[str | None, str | None]:
    """Return (audio_path, error)."""
    text = (text or "").strip()
    if not text:
        return None, "Nothing to read."
    if settings.tts_provider == "off":
        return None, "Voice is turned off (TTS_PROVIDER=off)."
    if settings.tts_provider == "gemini" and settings.gemini_api_key:
        try:
            return _gemini_tts(text, settings), None
        except Exception as e:  # fall back to gTTS
            err = f"Gemini TTS failed ({type(e).__name__}); trying gTTS."
            print("[MedSahayak]", err)
    try:
        from gtts import gTTS

        path = _out("mp3")
        gTTS(text=text[:3000], lang=_GTTS_LANG.get(lang, "en"), tld="co.in" if lang == "en" else "com").save(str(path))
        return str(path), None
    except Exception as e:
        return None, f"Voice unavailable right now ({type(e).__name__}). Check your internet connection."


def _gemini_tts(text: str, settings: Settings) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=settings.gemini_api_key)
    resp = client.models.generate_content(
        model=settings.gemini_tts_model,
        contents=f"Read this slowly and kindly for an elderly patient:\n{text[:3000]}",
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Kore"))
            ),
        ),
    )
    pcm = resp.candidates[0].content.parts[0].inline_data.data
    path = _out("wav")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(24000)
        wf.writeframes(pcm)
    return str(path)
