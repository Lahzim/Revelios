"""The ONLY place that calls a text LLM. Owner: P3. Everyone calls `complete()` or `complete_json()`.

Provider is chosen in .env (LLM_PROVIDER=openai | openrouter). Every call is logged with tokens and
duration (db.llm_calls) so we can watch the shared key budget.
With MOCK=1 nothing goes over the network: a canned answer is returned.

The standalone prototype also uses create_call() for Realtime voice session setup.
"""

import json
import logging
import os
import re
import threading
import time
import urllib.error
import urllib.request
import uuid
from contextlib import closing
from pathlib import Path
from typing import Any

from db import store

_client = None
_provider = None
_client_lock = threading.RLock()


class IncompleteResponseError(ValueError):
    """A provider stopped generation; incomplete text must never become grading JSON."""

    def __init__(self, finish_reason: str | None, max_tokens: int, output_tokens: int | None, content: str = ""):
        super().__init__("Incomplete model response")
        self.finish_reason = finish_reason if finish_reason in {"length", "content_filter", "tool_calls", "function_call", "whitespace_loop"} else "other"
        self.max_tokens = max_tokens
        self.output_tokens = output_tokens
        self._audit = ({"output_characters": len(content), "partial_response_preview": {
            "prefix": content[:1000], "suffix": content[-500:] if len(content) > 1000 else "",
        }} if self.finish_reason in {"length", "whitespace_loop"} and content else {})

    def diagnostics(self) -> dict:
        # Only code-owned labels and numeric usage. Never retain partial output or provider error text.
        return {"finish_reason": self.finish_reason, "max_tokens": self.max_tokens, "output_tokens": self.output_tokens}

    def audit_details(self) -> dict:
        """Bounded, untrusted response excerpt for the restricted stage audit, never grading evidence."""
        return self._audit


def _get_client():
    global _client, _provider
    with _client_lock:
        provider = os.getenv("LLM_PROVIDER", "openai").lower()
        if _client is None or provider != _provider:
            from openai import OpenAI

            if provider == "openrouter":
                _client = OpenAI(
                    api_key=os.environ["OPENROUTER_API_KEY"],
                    base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
                )
            elif provider == "openai":
                _client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
            else:
                raise ValueError(f"Unknown LLM_PROVIDER '{provider}' (use openai or openrouter)")
            _provider = provider
        return _client, provider


def reload_text_configuration() -> None:
    """Explicit local setup action. Reload only provider settings from the project .env."""
    from dotenv import dotenv_values

    global _client, _provider
    values = dotenv_values(Path(__file__).resolve().parent / ".env")
    names = (
        "LLM_PROVIDER",
        "OPENAI_API_KEY",
        "OPENROUTER_API_KEY",
        "OPENROUTER_BASE_URL",
        "OPENAI_TEXT_MODEL",
        "OPENROUTER_TEXT_MODEL",
    )
    with _client_lock:
        for name in names:
            if name in values:
                os.environ[name] = values[name] or ""
        _client = None
        _provider = None


def _default_model(provider: str) -> str:
    if provider == "openrouter":
        return os.getenv("OPENROUTER_TEXT_MODEL", "openai/gpt-4o-mini")
    return os.getenv("OPENAI_TEXT_MODEL", "gpt-4o-mini")


def _mock() -> bool:
    return os.getenv("MOCK", "0") == "1"


def _guarded_stream(response, *, purpose, session_id, provider, model, max_tokens, request_timeout, started):
    """Consume one response and close it early if JSON generation stalls into whitespace."""
    parts = []
    usage = None
    finish = None
    whitespace = 0
    quoted = escaped = False
    try:
        with closing(response):
            for chunk in response:
                if time.perf_counter() - started >= request_timeout:
                    raise TimeoutError("Assessment stream exceeded its request deadline")
                model = getattr(chunk, "model", None) or model
                usage = getattr(chunk, "usage", None) or usage
                for choice in chunk.choices:
                    text = getattr(choice.delta, "content", None) or ""
                    parts.append(text)
                    for char in text:
                        if quoted:
                            if escaped:
                                escaped = False
                            elif char == "\\":
                                escaped = True
                            elif char == '"':
                                quoted = False
                            whitespace = 0
                        elif char == '"':
                            quoted = True
                            whitespace = 0
                        elif char in " \t\r\n":
                            whitespace += 1
                        else:
                            whitespace = 0
                        if whitespace >= 128:
                            raise IncompleteResponseError("whitespace_loop", max_tokens, None, "".join(parts))
                    finish = choice.finish_reason or finish
        content = "".join(parts)
        if finish != "stop":
            raise IncompleteResponseError(finish, max_tokens, getattr(usage, "completion_tokens", None), content)
        return content
    finally:
        # An interrupted stream may never supply its final usage chunk. NULL is
        # unknown usage, not a fabricated zero-token/billing claim.
        store.log_llm_call(
            session_id, purpose, provider, model,
            getattr(usage, "prompt_tokens", None), getattr(usage, "completion_tokens", None),
            (time.perf_counter() - started) * 1000,
        )


def complete(
    messages: list[dict[str, str]],
    *,
    purpose: str,
    session_id: str | None = None,
    model: str | None = None,
    temperature: float = 0.7,
    max_tokens: int = 400,
    json_mode: bool = False,
    response_schema: dict | None = None,
    request_timeout: float = 60.0,
    stream_guard: bool = False,
) -> str:
    """Return the assistant text.

    `purpose` is required: patient | rater | grader | sim_student | checker | extractor.
    """
    if _mock():
        text = json.dumps({"mock": True}) if json_mode else "[mock] Honestly, it's probably nothing."
        store.log_llm_call(session_id, purpose, "mock", "mock", 0, 0, 0.0)
        return text

    client, provider = _get_client()
    model = model or _default_model(provider)
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if response_schema is not None:
        kwargs["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "bedside_assessment", "strict": True, "schema": response_schema},
        }
    elif json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    t0 = time.perf_counter()
    if stream_guard:
        response = client.with_options(timeout=request_timeout, max_retries=0).chat.completions.create(
            **kwargs, stream=True, stream_options={"include_usage": True},
        )
        return _guarded_stream(
            response, purpose=purpose, session_id=session_id, provider=provider, model=model,
            max_tokens=max_tokens, request_timeout=request_timeout, started=t0,
        )
    resp = client.with_options(timeout=request_timeout, max_retries=0).chat.completions.create(**kwargs)
    ms = (time.perf_counter() - t0) * 1000
    usage = getattr(resp, "usage", None)
    store.log_llm_call(
        session_id,
        purpose,
        provider,
        getattr(resp, "model", model),
        getattr(usage, "prompt_tokens", 0) or 0,
        getattr(usage, "completion_tokens", 0) or 0,
        ms,
    )
    if resp.choices[0].finish_reason != "stop":
        raise IncompleteResponseError(
            resp.choices[0].finish_reason, max_tokens, getattr(usage, "completion_tokens", 0) or 0,
            resp.choices[0].message.content or "",
        )
    return resp.choices[0].message.content or ""


def complete_json(messages: list[dict[str, str]], *, purpose: str, **kw) -> dict:
    """Like complete(), but asks for JSON and parses it. Put the expected JSON shape in your prompt."""
    raw = complete(messages, purpose=purpose, json_mode=True, temperature=kw.pop("temperature", 0.2), **kw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"_parse_error": True, "raw": raw}


def text_model() -> tuple[str, str]:
    with _client_lock:
        provider = os.getenv("LLM_PROVIDER", "openai").lower()
        return provider, _default_model(provider)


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
