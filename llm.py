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
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
from contextlib import closing
from pathlib import Path
from typing import Any

from db import store

_TLOG = logging.getLogger("bedside.llm.text")

PURPOSES = {"patient", "rater", "grader", "sim_student", "checker", "extractor", "labeler"}


class LLMError(Exception):
    """A text-LLM call failed after the client's own retries. The message is safe to show (no secrets)."""


class MissingKeyError(LLMError, KeyError):
    """No API key configured. Also a KeyError, as on main (os.environ[...] raised KeyError there), so the
    grader keeps classifying it the same way."""

    def __str__(self) -> str:  # KeyError would quote the message
        return str(self.args[0]) if self.args else ""


class IncompleteResponse(LLMError, ValueError):
    """The model stopped early (finish_reason != "stop"). Also a ValueError, as on main."""


_client = None
_client_key: tuple | None = None
_provider = None  # main: provider of the cached client (reset by reload_text_configuration)
_client_lock = threading.RLock()


class IncompleteResponseError(IncompleteResponse):
    """A provider stopped generation; incomplete text must never become grading JSON.
    (main's class; also an LLMError and a ValueError via IncompleteResponse.)"""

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


def _mock() -> bool:
    return os.getenv("MOCK", "0") == "1"


def _provider_name() -> str:
    p = os.getenv("LLM_PROVIDER", "openai").strip().lower()
    if p not in ("openai", "openrouter", "grok"):
        raise LLMError(f"Unknown LLM_PROVIDER '{p}' (use openai, openrouter or grok).")
    return p


def _get_client(http_client=None):
    """Create (or reuse) the client. `http_client` is only for tests (fake transport, no network)."""
    with _client_lock:
        return _get_client_locked(http_client)


def _get_client_locked(http_client=None):
    global _client, _client_key, _provider
    provider = _provider_name()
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
            raise MissingKeyError(f"No API key for provider '{provider}' in .env.")
        _client = OpenAI(api_key=api_key, **kwargs)
        _client_key = key
        _provider = provider
    return _client, provider


def reload_text_configuration() -> None:
    """Explicit local setup action. Reload only provider settings from the project .env."""
    from dotenv import dotenv_values

    global _client, _client_key, _provider
    values = dotenv_values(Path(__file__).resolve().parent / ".env")
    names = (
        "LLM_PROVIDER",
        "OPENAI_API_KEY",
        "OPENROUTER_API_KEY",
        "OPENROUTER_BASE_URL",
        "OPENAI_TEXT_MODEL",
        "OPENROUTER_TEXT_MODEL",
        "GROK_API_KEY",
        "GROK_BASE_URL",
        "GROK_TEXT_MODEL",
    )
    with _client_lock:
        for name in names:
            if name in values:
                os.environ[name] = values[name] or ""
        _client = None
        _client_key = None
        _provider = None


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
def _bedrock_patient(messages: list[dict[str, str]], *, session_id: str | None,
                     model: str | None, temperature: float, max_tokens: int) -> str:
    """Call Bedrock through the installed AWS CLI using a private temporary request file."""
    model = model or os.getenv("BEDROCK_PATIENT_MODEL", "eu.anthropic.claude-haiku-5-5")
    region = os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "eu-central-1"
    system, history = [], []
    for message in messages:
        role, content = message.get("role"), message.get("content")
        if not isinstance(content, str):
            raise ModelError("Invalid text message for Bedrock patient.")
        if role == "system":
            system.append({"text": content})
        elif role in ("user", "assistant"):
            history.append({"role": role, "content": [{"text": content}]})
        else:
            raise ModelError("Unsupported message role for Bedrock patient.")
    if not history or history[-1]["role"] != "user":
        raise ModelError("Bedrock patient requires a student question.")
    payload = {"modelId": model, "system": system, "messages": history,
               "inferenceConfig": {"maxTokens": max_tokens},
               "additionalModelRequestFields": {"thinking": {"type": "disabled"}}}
    env = {**os.environ, "AWS_MAX_ATTEMPTS": "1", "AWS_PAGER": ""}
    started = time.perf_counter()
    request_path = None
    try:
        # Windows does not allow the CLI to reopen an open NamedTemporaryFile.
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".json", delete=False) as request_file:
            request_path = request_file.name
            json.dump(payload, request_file)
        process = subprocess.run(
            ["aws", "bedrock-runtime", "converse", "--region", region, "--output", "json",
             "--no-cli-pager", "--cli-input-json", "file://" + request_path],
            text=True, capture_output=True, timeout=65, env=env, check=False)
    except FileNotFoundError as exc:
        raise ModelError("AWS CLI is not installed or not on the server PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise ModelError("Bedrock request timed out. Check connectivity and retry.") from exc
    finally:
        if request_path is not None:
            Path(request_path).unlink(missing_ok=True)
    if process.returncode:
        # Do not expose CLI stderr: it may contain request or credential details.
        error = process.stderr or ""
        if "AccessDenied" in error or "AccessDeniedException" in error:
            message = "AWS denied Bedrock access. Check the account's model access and IAM permissions."
        elif "NoCredentials" in error or "Unable to locate credentials" in error:
            message = "AWS credentials were not found by the backend. Check the WSL AWS profile."
        elif "Throttling" in error:
            message = "AWS Bedrock throttled the request. Retry later."
        elif "ExpiredToken" in error or "UnrecognizedClient" in error or "InvalidSignature" in error:
            message = "AWS rejected the credentials. Check or refresh the WSL AWS profile."
        elif "ValidationException" in error:
            message = "AWS rejected the Bedrock request configuration (ValidationException)."
        elif "ResourceNotFoundException" in error:
            message = "AWS could not find the Bedrock model or inference profile (ResourceNotFoundException)."
        else:
            message = "AWS Bedrock request failed. Check the server configuration and AWS model access."
        code = re.search(r"An error occurred \(([A-Za-z][A-Za-z0-9_]{0,79})\)", error)
        logging.getLogger(__name__).warning("Bedrock patient request failed (CLI exit %s, AWS code %s)", process.returncode, code.group(1) if code else "unknown")
        raise ModelError(message)
    try:
        result = json.loads(process.stdout)
        blocks = result["output"]["message"]["content"]
        text = "".join(block.get("text", "") for block in blocks if isinstance(block, dict))
        usage = result.get("usage", {})
        store.log_llm_call(session_id, "patient", "bedrock", model,
                           usage.get("inputTokens", 0) or 0, usage.get("outputTokens", 0) or 0,
                           (time.perf_counter() - started) * 1000)
        if result.get("stopReason") != "end_turn" or not text.strip():
            raise ModelError("Bedrock returned an incomplete patient response.")
        return text
    except (KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ModelError("Bedrock returned an invalid patient response.") from exc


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
    _http_client=None,
) -> str:
    """Return the assistant text.

    `purpose` is required, one of PURPOSES. Raises LLMError on failure (after the client's retries).
    """
    if purpose not in PURPOSES:
        raise ValueError(f"purpose must be one of {sorted(PURPOSES)}")
    if _mock():
        text = json.dumps({"mock": True}) if json_mode else "[mock] Honestly, it's probably nothing."
        store.log_llm_call(session_id, purpose, "mock", "mock", 0, 0, 0.0)
        return text

    patient_provider = os.getenv("PATIENT_LLM_PROVIDER", "bedrock").lower()
    if purpose == "patient" and patient_provider == "bedrock":
        if json_mode:
            raise ModelError("JSON mode is not supported for the Bedrock patient path.")
        return _bedrock_patient(messages, session_id=session_id, model=model,
                                temperature=temperature, max_tokens=max_tokens)
    if purpose == "patient" and patient_provider != "default":
        raise ModelError("Unknown PATIENT_LLM_PROVIDER. Use bedrock or default.")
    client, provider = _get_client(_http_client)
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

    import openai

    t0 = time.perf_counter()
    retries = int(os.getenv("LLM_MAX_RETRIES", "0"))
    if stream_guard:
        # main's grader path: provider errors stay raw, the grader classifies them by type and status.
        response = client.with_options(timeout=request_timeout, max_retries=0).chat.completions.create(
            **kwargs, stream=True, stream_options={"include_usage": True},
        )
        return _guarded_stream(
            response, purpose=purpose, session_id=session_id, provider=provider, model=model,
            max_tokens=max_tokens, request_timeout=request_timeout, started=t0,
        )
    try:
        resp = client.with_options(timeout=request_timeout, max_retries=retries).chat.completions.create(**kwargs)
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
        provider = _provider_name()
        return provider, _default_model(provider)


# --- Realtime voice (added on main by Hazem, kept verbatim) ---------------------------------------
LOG = logging.getLogger("medlearn.llm")
MODEL = os.getenv("OPENAI_REALTIME_MODEL") or "gpt-realtime-2.1"


class RealtimeBenchmark:
    """Explicitly capped Realtime benchmark access through the model gateway."""

    def __init__(self, *, confirm: bool, max_responses: int, on_response_start=None):
        if confirm is not True or type(max_responses) is not int or not 1 <= max_responses <= 40:
            raise ValueError("A confirmed response count between 1 and 40 is required")
        if _mock():
            raise ValueError("Realtime benchmark requires live mode; MOCK is enabled")
        from openai import AsyncOpenAI
        self.client = AsyncOpenAI(api_key=os.environ["OPENAI_API_KEY"])
        self.max_responses = max_responses
        self.on_response_start = on_response_start
        self.responses_started = 0
        self._sessions = {}
        self._started_at = {}

    async def open(self):
        manager = self.client.realtime.connect(model=MODEL, max_retries=0)
        connection = await manager.__aenter__()
        self._sessions[id(connection)] = manager
        return connection

    async def close_session(self, connection):
        manager = self._sessions.pop(id(connection), None)
        if manager is not None:
            await manager.__aexit__(None, None, None)

    async def send(self, connection, event: dict):
        if event.get("type") == "response.create":
            if self.responses_started >= self.max_responses:
                raise RuntimeError("Confirmed benchmark response limit reached")
            self.responses_started += 1
            if self.on_response_start is not None:
                self.on_response_start(self.responses_started)
            self._started_at[id(connection)] = time.perf_counter()
        await connection.send(event)

    async def receive(self, connection) -> dict:
        event = await connection.recv()
        data = event.model_dump(mode="json", exclude_none=True)
        if data.get("type") == "response.done":
            usage = data.get("response", {}).get("usage") or {}
            elapsed = (time.perf_counter() - self._started_at.pop(id(connection), time.perf_counter())) * 1000
            store.log_llm_call(None, "latency_benchmark", "openai", MODEL,
                               usage.get("input_tokens", 0), usage.get("output_tokens", 0), elapsed)
        return data

    async def close(self):
        for manager in list(self._sessions.values()):
            try:
                await manager.__aexit__(None, None, None)
            except Exception as exc:  # noqa: BLE001 - Continue closing the remaining benchmark sessions.
                LOG.warning("Benchmark Realtime close failed: %s", type(exc).__name__)
        self._sessions.clear()
        await self.client.close()


class ModelError(Exception):
    pass


def create_live_transcription_secret():
    """Create a short-lived credential for a separate live transcription session."""
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise ModelError("OPENAI_API_KEY is missing from .env or the environment.")
    from openai import OpenAI
    try:
        client = OpenAI(api_key=key, timeout=15.0, max_retries=0)
        result = client.realtime.client_secrets.create(
            expires_after={"anchor": "created_at", "seconds": 60},
            session={"type": "transcription", "audio": {"input": {
                "transcription": {"model": "gpt-live-transcribe", "languages": ["en"], "delay": "low"},
                "turn_detection": None,
            }}},
        )
        if not result.value:
            raise ModelError("Live transcription credential was not returned.")
        return result.value
    except ModelError:
        raise
    except Exception as exc:
        LOG.warning("Live transcription credential request failed: %s", type(exc).__name__)
        raise ModelError("Could not start live captions. Check model access and server logs.") from exc


def create_call(sdp, instructions, voice, *, include_call_id=False, manual_response=False):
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
                    "create_response": not manual_response,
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
    except urllib.error.HTTPError as exc:
        LOG.warning("Realtime hangup failed: HTTP %s; request_id=%s", exc.code,
                    exc.headers.get("x-request-id", "unknown") if exc.headers else "unknown")
        return False
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        LOG.warning("Realtime hangup failed: %s", type(exc).__name__)
        return False
