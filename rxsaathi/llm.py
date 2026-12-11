"""One small interface over several AI services, with automatic fallback.

Order (LLM_PROVIDER=auto): Gemini (free tier) -> Groq (free tier) -> offline.
LLM_PROVIDER=ollama runs a model on your own laptop: nothing leaves the machine.

Every call asks for JSON matching a Pydantic schema, so answers are always structured.
"""
from __future__ import annotations

import base64
import json
import re
import threading
import time
from typing import Type

from pydantic import BaseModel

from .config import Settings


class LLMUnavailable(Exception):
    pass


# Per-request time limits. A model that is overloaded can make a request hang for a minute; it is faster to give up
# early and ask the next model, which usually answers in a few seconds.
TEXT_TIMEOUT_S = 20
PHOTO_TIMEOUT_S = 40
_KEYLIKE = re.compile(r"(AIza[0-9A-Za-z_\-]{20,}|AQ\.[0-9A-Za-z_\-.]{20,}|key=[^&\s]+)")

# Google sometimes answers "503 UNAVAILABLE: this model is experiencing high demand" (or "429" when the free quota is
# briefly used up). These busy spells usually pass within seconds. Each model is first tried once, so a healthy backup
# answers at once; only if EVERY model was busy do we wait a little and try the busy ones again.
BUSY_RETRY_WAITS = (2.0, 4.0)
_BUSY_MARKS = ("429", "RESOURCE_EXHAUSTED", "500", "502", "503", "504", "UNAVAILABLE", "INTERNAL", "OVERLOADED",
               "HIGH DEMAND")


def is_timeout(err: Exception | str) -> bool:
    text = (type(err).__name__ + " " + str(err)).lower() if isinstance(err, Exception) else str(err).lower()
    return "timeout" in text or "timed out" in text or "deadline" in text


def is_busy(err: Exception | str) -> bool:
    """Overloaded or rate-limited for a moment (worth trying again soon), as opposed to missing or hanging."""
    msg = str(err).upper()
    return any(m in msg for m in _BUSY_MARKS) and not is_timeout(err)


def busy_waits() -> list[float]:
    return list(BUSY_RETRY_WAITS)


# Total time one request may spend across ALL models. Without it, four slow models could keep someone waiting over a
# minute (4 x 20 s for a message, 4 x 40 s for a photo). After it, the chat answers from the built-in rules helper and a
# photo shows "AI is busy, try again".
CHAT_BUDGET_S = 30
TEXT_BUDGET_S = 30
PHOTO_BUDGET_S = 60
MIN_TRY_S = 5                 # never start asking a model with less time than this left


class Budget:
    def __init__(self, seconds: float):
        self.end = time.monotonic() + seconds

    def left(self) -> float:
        return self.end - time.monotonic()

    def allows(self, wait: float = 0.0) -> bool:
        """Is there still time to wait `wait` seconds and then ask a model?"""
        return self.left() - wait >= MIN_TRY_S


def chat_budget() -> Budget:
    return Budget(CHAT_BUDGET_S)


def out_of_time(last: Exception | None) -> str:
    """Error text when the time budget ran out. It counts as a timeout, so the app says "AI is busy, try again"."""
    return f"timed out: no model answered in time (last error: {type(last).__name__}: {str(last)[:160]})"


class ModelHealth:
    """Remembers, for this key, which Gemini models are missing (never ask again) or slow/overloaded (skip them for a
    while). Shared by the photo reader and the chat agent, so one slow answer is paid once, not on every message.
    The model that answered last is asked first next time, so people don't keep waiting on an overloaded one."""

    BUSY_COOLDOWN_S = 60          # "busy" passes quickly: try the fast model again after a minute
    TIMEOUT_COOLDOWN_S = 10 * 60  # a model that hangs costs the user the most: leave it alone for longer

    def __init__(self):
        self._lock = threading.Lock()
        self.dead: set[str] = set()
        self.slow_until: dict[str, float] = {}
        self.errors: dict[str, str] = {}
        self.last_ok: dict[str, float] = {}   # model -> seconds the last good answer took
        self.best: str | None = None          # the model that answered most recently

    def order(self, models: list[str]) -> list[str]:
        now = time.time()
        with self._lock:
            live = [m for m in models if m not in self.dead]
            ready = [m for m in live if self.slow_until.get(m, 0) <= now]
            if self.best in ready:
                ready = [self.best] + [m for m in ready if m != self.best]
        return ready or live or list(models)

    def ok(self, model: str, seconds: float) -> None:
        with self._lock:
            self.slow_until.pop(model, None)
            self.last_ok[model] = round(seconds, 2)
            self.best = model

    def failed(self, model: str, err: Exception) -> str:
        """'dead' (missing for this key), 'slow' (timeout, overload, rate limit) or 'other'."""
        msg = str(err)
        kind, cooldown = "other", 0
        if any(c in msg for c in ("404", "NOT_FOUND", "PERMISSION_DENIED", "403")):
            kind = "dead"
        elif is_timeout(err):
            kind, cooldown = "slow", self.TIMEOUT_COOLDOWN_S
        elif is_busy(err):
            kind, cooldown = "slow", self.BUSY_COOLDOWN_S
        with self._lock:
            self.errors[model] = _KEYLIKE.sub("[hidden]", f"{type(err).__name__}: {msg}")[:240]
            if kind == "dead":
                self.dead.add(model)
            elif kind == "slow":
                self.slow_until[model] = time.time() + cooldown
        return kind

    def report(self) -> dict:
        now = time.time()
        with self._lock:
            return {"missing": sorted(self.dead), "skipped_for_now": sorted(m for m, t in self.slow_until.items() if t > now),
                    "answered_last": self.best, "last_ok_seconds": dict(self.last_ok), "errors": dict(self.errors)}


HEALTH = ModelHealth()


def timeout_options(types, seconds: float):
    """Per-request time limit (milliseconds) for google-genai."""
    return types.HttpOptions(timeout=int(seconds * 1000))


def extract_json(text: str) -> str:
    """Pull the first {...} block out of a reply (some models wrap JSON in ``` fences)."""
    if not text:
        raise ValueError("empty reply")
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if fence:
        return fence.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object in reply")
    return text[start : end + 1]


class Provider:
    name = "base"
    supports_images = True
    last_model: str | None = None

    def generate(self, system: str, prompt: str, schema: Type[BaseModel], images: list[bytes] | None = None,
                 temperature: float = 0.1) -> BaseModel:  # pragma: no cover - interface
        raise NotImplementedError


class GeminiProvider(Provider):
    name = "gemini"

    def __init__(self, api_key: str, models: list[str], timeout: float = 60, thinking: str = "low"):
        from google import genai
        from google.genai import types

        self._types = types
        self.client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=int(timeout * 1000)))
        self.models = models
        self.thinking = (thinking or "").lower()

    def _config(self, model: str, system: str, schema, temperature: float, thinking: bool = True, photo: bool = False,
                timeout: float | None = None):
        """Fast settings per model family.

        Gemini 3.x: keep Google's default sampling (they advise not to change temperature) and set a LOW
        thinking level, which cuts waiting time a lot for copying text off a photo. Gemini 2.5 Flash: no thinking.
        """
        types = self._types
        kw = dict(system_instruction=system, response_mime_type="application/json", response_schema=schema)
        kw["http_options"] = timeout_options(types, timeout or (PHOTO_TIMEOUT_S if photo else TEXT_TIMEOUT_S))
        gen3 = model.startswith(("gemini-3", "gemini-4"))
        if not gen3:
            kw["temperature"] = temperature
        if thinking and self.thinking and self.thinking != "default":
            if gen3:
                kw["thinking_config"] = types.ThinkingConfig(thinking_level=self.thinking)
            elif model.startswith("gemini-2.5-flash"):
                kw["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
        return types.GenerateContentConfig(**kw)

    def generate(self, system, prompt, schema, images=None, temperature=0.1):
        types = self._types
        contents: list = [types.Part.from_bytes(data=b, mime_type="image/jpeg") for b in (images or [])]
        contents.append(prompt)
        last: Exception | None = None
        order, waits = HEALTH.order(self.models), busy_waits()
        budget = Budget(PHOTO_BUDGET_S if images else TEXT_BUDGET_S)
        per_try = PHOTO_TIMEOUT_S if images else TEXT_TIMEOUT_S
        while True:
            busy: list[str] = []
            for model in order:
                use_thinking = True
                for _attempt in range(2):
                    if not budget.allows():
                        break             # out of time: stop asking more models
                    t0 = time.perf_counter()
                    try:
                        cfg = self._config(model, system, schema, temperature, thinking=use_thinking, photo=bool(images),
                                           timeout=min(per_try, budget.left()))
                        resp = self.client.models.generate_content(model=model, contents=contents, config=cfg)
                        self.last_model = model
                        parsed = getattr(resp, "parsed", None)
                        out = parsed if isinstance(parsed, schema) else schema.model_validate_json(extract_json(resp.text or ""))
                        HEALTH.ok(model, time.perf_counter() - t0)
                        return out
                    except Exception as e:  # missing model / overload / timeout / bad JSON -> next model at once
                        last = e
                        msg = str(e)
                        if use_thinking and "thinking" in msg.lower() and ("400" in msg or "INVALID_ARGUMENT" in msg):
                            use_thinking = False  # this model does not accept that thinking setting: try without
                            continue
                        HEALTH.failed(model, e)
                        if is_busy(e):
                            busy.append(model)
                        break
            if not busy or not waits or not budget.allows(waits[0]):
                break
            time.sleep(waits.pop(0))  # every model was busy or missing: wait a moment, then ask the busy ones again
            order = busy
        if not budget.allows():
            raise LLMUnavailable(f"Gemini: {out_of_time(last)}")
        raise LLMUnavailable(f"Gemini: {type(last).__name__}: {str(last)[:200]}")


class OpenAICompatProvider(Provider):
    """Groq and Ollama both speak the OpenAI chat API."""

    def __init__(self, name: str, base_url: str, api_key: str | None, vision_model: str, text_model: str, timeout: float = 60):
        from openai import OpenAI

        self.name = name
        self.client = OpenAI(base_url=base_url, api_key=api_key or "not-needed", timeout=timeout, max_retries=1)
        self.vision_model = vision_model
        self.text_model = text_model

    def generate(self, system, prompt, schema, images=None, temperature=0.1):
        schema_hint = (
            "\n\nReply with ONE JSON object only, matching this JSON Schema:\n"
            + json.dumps(schema.model_json_schema(), ensure_ascii=False)
        )
        if images:
            content = [{"type": "text", "text": prompt + schema_hint}]
            for b in images:
                content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b).decode()}})
            model = self.vision_model
        else:
            content = prompt + schema_hint
            model = self.text_model
        kwargs = dict(model=model, temperature=temperature,
                      messages=[{"role": "system", "content": system}, {"role": "user", "content": content}])
        try:
            resp = self.client.chat.completions.create(response_format={"type": "json_object"}, **kwargs)
        except Exception as e:
            if "response_format" in str(e) or "json" in str(e).lower():
                resp = self.client.chat.completions.create(**kwargs)
            else:
                raise LLMUnavailable(f"{self.name}: {type(e).__name__}: {str(e)[:200]}") from e
        self.last_model = model
        text = resp.choices[0].message.content or ""
        try:
            return schema.model_validate_json(extract_json(text))
        except Exception as e:
            raise LLMUnavailable(f"{self.name}: could not parse JSON ({e})") from e


def build_providers(settings: Settings) -> list[Provider]:
    """Providers in the order they should be tried."""
    mode = settings.llm_provider
    out: list[Provider] = []
    try:
        if mode in ("auto", "gemini") and settings.gemini_api_key:
            out.append(GeminiProvider(settings.gemini_api_key, settings.gemini_models, settings.request_timeout,
                                      settings.gemini_thinking))
        if mode in ("auto", "groq") and settings.groq_api_key:
            out.append(OpenAICompatProvider("groq", "https://api.groq.com/openai/v1", settings.groq_api_key,
                                            settings.groq_vision_model, settings.groq_text_model, settings.request_timeout))
        if mode == "ollama":
            out.append(OpenAICompatProvider("ollama", settings.ollama_base_url, "ollama",
                                            settings.ollama_model, settings.ollama_model, max(settings.request_timeout, 180)))
    except ImportError as e:  # a missing optional package should not crash the app
        print(f"[MedSahayak] AI provider unavailable: {e}")
    return out


def run_with_fallback(providers: list[Provider], system: str, prompt: str, schema: Type[BaseModel],
                      images: list[bytes] | None = None, temperature: float = 0.1) -> tuple[BaseModel, str]:
    errors = []
    for p in providers:
        if images and not p.supports_images:
            continue
        try:
            return p.generate(system, prompt, schema, images=images, temperature=temperature), f"{p.name}:{p.last_model}"
        except Exception as e:
            errors.append(str(e))
    raise LLMUnavailable("; ".join(errors) if errors else "no AI provider configured (offline mode)")
