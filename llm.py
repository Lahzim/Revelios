"""The ONLY place that calls a text LLM. Owner: P3. Everyone calls `complete()` or `complete_json()`.

Provider is chosen in .env (LLM_PROVIDER=openai | openrouter). Every call is logged with tokens and
duration (db.llm_calls) so we can watch the shared key budget.
With MOCK=1 nothing goes over the network: a canned answer is returned.

Not for realtime voice: P1's browser talks to the Realtime API directly with a short-lived token.
"""

import json
import os
import time
from typing import Any

from db import store

_client = None
_provider = None


def _get_client():
    global _client, _provider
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


def _default_model(provider: str) -> str:
    if provider == "openrouter":
        return os.getenv("OPENROUTER_TEXT_MODEL", "openai/gpt-4o-mini")
    return os.getenv("OPENAI_TEXT_MODEL", "gpt-4o-mini")


def _mock() -> bool:
    return os.getenv("MOCK", "0") == "1"


def complete(
    messages: list[dict[str, str]],
    *,
    purpose: str,
    session_id: str | None = None,
    model: str | None = None,
    temperature: float = 0.7,
    max_tokens: int = 400,
    json_mode: bool = False,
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
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    t0 = time.perf_counter()
    resp = client.with_options(timeout=60.0, max_retries=0).chat.completions.create(**kwargs)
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
        raise ValueError("Incomplete model response")
    return resp.choices[0].message.content or ""


def complete_json(messages: list[dict[str, str]], *, purpose: str, **kw) -> dict:
    """Like complete(), but asks for JSON and parses it. Put the expected JSON shape in your prompt."""
    raw = complete(messages, purpose=purpose, json_mode=True, temperature=kw.pop("temperature", 0.2), **kw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"_parse_error": True, "raw": raw}


def text_model() -> tuple[str, str]:
    provider = os.getenv("LLM_PROVIDER", "openai").lower()
    return provider, _default_model(provider)
