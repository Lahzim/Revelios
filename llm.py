"""The ONLY place that calls a TEXT LLM. Owner: P3. Everyone calls `complete()` or `complete_json()`.

- Provider from .env: LLM_PROVIDER=openai | openrouter | grok (all OpenAI-compatible APIs).
  grok was added by Cursor: text eval/grader/sim students only; voice stays on the OpenAI Realtime key.
- Every call is logged (purpose, provider, model, tokens, duration, estimated cost if prices are set) in
  db.llm_calls, so we can watch the shared key budget. Prompt and answer text are never logged here.
- Timeouts and bounded retries come from the OpenAI client (LLM_TIMEOUT_S default 60, LLM_MAX_RETRIES default 0,
  as on main, so 3 grader calls stay inside the 300 s assessment lease).
- MOCK=1: no network, canned answer (same convention as the routers: MOCK unset means real).

The Realtime voice functions at the bottom (create_call, hangup_call) were added by Hazem on main and are
kept unchanged here; moving them to voice/ is an open team decision.
"""

import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
import uuid
from typing import Any

from db import store

_TLOG = logging.getLogger("bedside.llm.text")

PURPOSES = {"patient", "rater", "grader", "sim_student", "checker", "extractor", "labeler"}


class LLMError(Exception):
    """A text-LLM call failed after the client's own retries. The message is safe to show (no secrets)."""


class IncompleteResponse(LLMError, ValueError):
    """The model stopped early (finish_reason != "stop"). Also a ValueError, as on main."""


_client = None
_client_key: tuple | None = None


def _mock() -> bool:
    return os.getenv("MOCK", "0") == "1"


def _provider() -> str:
    p = os.getenv("LLM_PROVIDER", "openai").strip().lower()
    if p not in ("openai", "openrouter", "grok"):
        raise LLMError(f"Unknown LLM_PROVIDER '{p}' (use openai, openrouter or grok).")
    return p


def _get_client(http_client=None):
    """Create (or reuse) the client. `http_client` is only for tests (fake transport, no network)."""
    global _client, _client_key
    provider = _provider()
    timeout = float(os.getenv("LLM_TIMEOUT_S", "60"))  # main: 60 s
    retries = int(os.getenv("LLM_MAX_RETRIES", "0"))  # main: no retries (assessment lease 300 s)
    key = (provider, timeout, retries, id(http_client))
    if _client is None or key != _client_key:
        from openai import OpenAI

        kwargs: dict[str, Any] = {"timeout": timeout, "max_retries": retries}
        if http_client is not None:
            kwargs["http_client"] = http_client
        if provider == "openrouter":
            api_key = os.getenv("OPENROUTER_API_KEY")
            kwargs["base_url"] = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
        elif provider == "grok":
            api_key = os.getenv("GROK_API_KEY")
            kwargs["base_url"] = os.getenv("GROK_BASE_URL", "https://api.x.ai/v1")
        else:
            api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise LLMError(f"No API key for provider '{provider}' in .env.")
        _client = OpenAI(api_key=api_key, **kwargs)
        _client_key = key
    return _client, provider


def _default_model(provider: str) -> str:
    if provider == "openrouter":
        return os.getenv("OPENROUTER_TEXT_MODEL", "openai/gpt-4o-mini")
    if provider == "grok":
        return os.getenv("GROK_TEXT_MODEL", "grok-4-fast")  # Cursor's default; not verified against xAI
    return os.getenv("OPENAI_TEXT_MODEL", "gpt-4o-mini")


def estimate_cost(input_tokens: int, output_tokens: int) -> float | None:
    """USD estimate from LLM_PRICE_IN_PER_M / LLM_PRICE_OUT_PER_M (prices per 1M tokens). None if not set:
    we never guess prices."""
    pin, pout = os.getenv("LLM_PRICE_IN_PER_M"), os.getenv("LLM_PRICE_OUT_PER_M")
    if not pin or not pout:
        return None
    return round(input_tokens / 1e6 * float(pin) + output_tokens / 1e6 * float(pout), 6)


def complete(messages: list[dict[str, str]], *, purpose: str, session_id: str | None = None,
             model: str | None = None, temperature: float = 0.7, max_tokens: int = 400,
             json_mode: bool = False, _http_client=None) -> str:
    """Return the assistant text.

    `purpose` is required, one of PURPOSES. Raises LLMError on failure (after the client's retries).
    """
    if purpose not in PURPOSES:
        raise ValueError(f"purpose must be one of {sorted(PURPOSES)}")
    if _mock():
        text = json.dumps({"mock": True}) if json_mode else "[mock] Honestly, it's probably nothing."
        store.log_llm_call(session_id, purpose, "mock", "mock", 0, 0, 0.0)
        return text

    client, provider = _get_client(_http_client)
    model = model or _default_model(provider)
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    import openai

    t0 = time.perf_counter()
    try:
        resp = client.chat.completions.create(**kwargs)
    except openai.APITimeoutError as exc:
        _TLOG.warning("LLM timeout purpose=%s provider=%s model=%s", purpose, provider, model)
        raise LLMError("The language model timed out. Try again.") from exc
    except openai.RateLimitError as exc:
        _TLOG.warning("LLM rate limit purpose=%s provider=%s", purpose, provider)
        raise LLMError("Rate limit or quota reached on the shared key.") from exc
    except openai.APIStatusError as exc:
        _TLOG.warning("LLM HTTP %s purpose=%s provider=%s model=%s", exc.status_code, purpose, provider, model)
        raise LLMError(f"Language model request failed (HTTP {exc.status_code}).") from exc
    except openai.APIConnectionError as exc:
        _TLOG.warning("LLM connection error purpose=%s provider=%s", purpose, provider)
        raise LLMError("Could not reach the language model. Check the network.") from exc
    ms = (time.perf_counter() - t0) * 1000

    usage = getattr(resp, "usage", None)
    tin = getattr(usage, "prompt_tokens", 0) or 0
    tout = getattr(usage, "completion_tokens", 0) or 0
    # Log the model the provider actually served (main), plus our cost estimate.
    store.log_llm_call(session_id, purpose, provider, getattr(resp, "model", None) or model, tin, tout, ms,
                       estimate_cost(tin, tout))
    if not resp.choices:
        raise LLMError("The language model returned no answer.")
    if resp.choices[0].finish_reason != "stop":
        # main: a cut-off answer is not used. Subclass of ValueError, so callers that catch
        # ValueError (grader: unsupported_assessment) behave exactly as on main.
        raise IncompleteResponse("Incomplete model response")
    return resp.choices[0].message.content or ""


def complete_json(messages: list[dict[str, str]], *, purpose: str, **kw) -> dict:
    """Like complete(), but asks for JSON and parses it. Put the expected JSON shape in your prompt."""
    raw = complete(messages, purpose=purpose, json_mode=True, temperature=kw.pop("temperature", 0.2), **kw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"_parse_error": True, "raw": raw}


def text_model() -> tuple[str, str]:
    provider = _provider()
    return provider, _default_model(provider)


# --- Realtime voice (added on main by Hazem, kept verbatim) ---------------------------------------
LOG = logging.getLogger("medlearn.llm")
MODEL = "gpt-realtime-2.1"


class ModelError(Exception):
    pass


def create_call(sdp, instructions, voice, *, include_call_id=False):
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise ModelError("OPENAI_API_KEY is missing from .env or the environment.")
    session = {
        "type": "realtime",
        "model": MODEL,
        "instructions": instructions,
        "output_modalities": ["audio"],
        "audio": {
            "input": {
                "transcription": {"model": "gpt-4o-mini-transcribe", "language": "en"},
                "turn_detection": {
                    "type": "semantic_vad",
                    "eagerness": "high",
                    "create_response": True,
                    "interrupt_response": True,
                },
            },
            "output": {"voice": voice},
        },
    }
    boundary = "medlearn-" + uuid.uuid4().hex
    parts = []
    for name, value in (("sdp", sdp), ("session", json.dumps(session))):
        parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n').encode())
    payload = b"".join(parts) + f"--{boundary}--\r\n".encode()
    request = urllib.request.Request(
        "https://api.openai.com/v1/realtime/calls",
        data=payload,
        method="POST",
        headers={"Authorization": f"Bearer {key}", "Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            answer = response.read().decode("utf-8")
            location = response.headers.get("Location", "")
            candidate = location.rstrip("/").rsplit("/", 1)[-1]
            call_id = candidate if re.fullmatch(r"[A-Za-z0-9_-]+", candidate) else None
            return (answer, call_id) if include_call_id else answer
    except urllib.error.HTTPError as exc:
        LOG.warning(
            "OpenAI Realtime session creation failed: HTTP %s; request_id=%s",
            exc.code,
            exc.headers.get("x-request-id", "unknown"),
        )
        messages = {
            401: "OpenAI rejected the API key. Check .env and restart the server.",
            403: "The key does not have access to this Realtime model.",
            429: "OpenAI rate limit or quota reached; check the Avelios key budget.",
        }
        raise ModelError(
            messages.get(exc.code, f"OpenAI session request failed (HTTP {exc.code}); check server logs.")
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError, UnicodeError) as exc:
        LOG.warning("OpenAI Realtime connection error: %s", type(exc).__name__)
        raise ModelError("Could not connect to OpenAI. Check network access and server logs.") from exc


def hangup_call(call_id):
    """Best-effort server-side termination; never expose the API credential."""
    if not call_id or not re.fullmatch(r"[A-Za-z0-9_-]+", call_id):
        LOG.warning("Cannot terminate Realtime call: call ID was unavailable")
        return False
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        return False
    request = urllib.request.Request(
        f"https://api.openai.com/v1/realtime/calls/{call_id}/hangup",
        data=b"",
        method="POST",
        headers={"Authorization": f"Bearer {key}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=10):
            return True
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        LOG.warning("Realtime hangup failed: %s", type(exc).__name__)
        return False
