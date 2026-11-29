"""Tests for llm.py and db/store.py (owner P3). No network, no cost: the real OpenAI client runs against a fake
HTTP transport. If one fails, fix the code, not the test (rule 14)."""
import importlib
import json
import sqlite3

import httpx
import pytest


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """Fresh DB + clean env for every test; reloads modules so the DB connection and client are new."""
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.sqlite"))
    for k in ("MOCK", "LLM_PROVIDER", "OPENAI_API_KEY", "OPENROUTER_API_KEY", "LLM_PRICE_IN_PER_M",
              "LLM_PRICE_OUT_PER_M", "LLM_MAX_RETRIES", "GROK_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    import db.store as store
    import llm
    importlib.reload(store)
    importlib.reload(llm)
    store.init_db()
    return store, llm, monkeypatch


def fake_http(status=200, content="Hello there, friend.", usage=(12, 5), seen=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append({"url": str(request.url), "body": json.loads(request.content),
                         "auth": request.headers.get("authorization")})
        if status != 200:
            return httpx.Response(status, json={"error": {"message": "nope", "type": "x"}})
        return httpx.Response(200, json={
            "id": "c1", "object": "chat.completion", "created": 0, "model": "m",
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": usage[0], "completion_tokens": usage[1],
                      "total_tokens": usage[0] + usage[1]}})
    return httpx.Client(transport=httpx.MockTransport(handler))


MSG = [{"role": "user", "content": "hi"}]


def test_mock_mode_makes_no_call(env):
    store, llm, mp = env
    mp.setenv("MOCK", "1")
    assert llm.complete(MSG, purpose="rater").startswith("[mock]")
    assert store.usage_summary()[0]["provider"] == "mock"


def test_purpose_is_validated(env):
    _, llm, _ = env
    with pytest.raises(ValueError):
        llm.complete(MSG, purpose="whatever")


def test_real_path_through_openai_client(env):
    store, llm, mp = env
    mp.setenv("MOCK", "0")
    mp.setenv("OPENAI_API_KEY", "sk-test-not-real")
    seen = []
    out = llm.complete(MSG, purpose="rater", session_id="s1", max_tokens=50, _http_client=fake_http(seen=seen))
    assert out == "Hello there, friend."
    req = seen[0]
    assert req["url"].endswith("/chat/completions")
    assert req["body"]["model"] == "gpt-4o-mini" and req["body"]["max_tokens"] == 50
    row = store.usage_summary()[0]
    assert (row["provider"], row["input_tokens"], row["output_tokens"]) == ("openai", 12, 5)
    assert row["cost_usd"] is None  # no prices configured -> no guessed cost


def test_openrouter_uses_its_base_url(env):
    _, llm, mp = env
    mp.setenv("MOCK", "0")
    mp.setenv("LLM_PROVIDER", "openrouter")
    mp.setenv("OPENROUTER_API_KEY", "or-test")
    seen = []
    llm.complete(MSG, purpose="grader", _http_client=fake_http(seen=seen))
    assert seen[0]["url"].startswith("https://openrouter.ai/api/v1/")
    assert seen[0]["body"]["model"] == "openai/gpt-4o-mini"


def test_grok_uses_xai_base_url(env):
    _, llm, mp = env
    mp.setenv("MOCK", "0")
    mp.setenv("LLM_PROVIDER", "grok")
    mp.setenv("GROK_API_KEY", "xai-test")
    seen = []
    llm.complete(MSG, purpose="sim_student", _http_client=fake_http(seen=seen))
    assert seen[0]["url"].startswith("https://api.x.ai/v1/")
    assert seen[0]["body"]["model"] == "grok-4-fast"
    assert seen[0]["auth"] == "Bearer xai-test"


def test_cost_estimate_when_prices_set(env):
    store, llm, mp = env
    mp.setenv("MOCK", "0")
    mp.setenv("OPENAI_API_KEY", "sk-test")
    mp.setenv("LLM_PRICE_IN_PER_M", "1.0")
    mp.setenv("LLM_PRICE_OUT_PER_M", "2.0")
    llm.complete(MSG, purpose="rater", _http_client=fake_http(usage=(1_000_000, 500_000)))
    assert store.usage_summary()[0]["cost_usd"] == pytest.approx(2.0)


def test_rate_limit_becomes_llm_error(env):
    _, llm, mp = env
    mp.setenv("MOCK", "0")
    mp.setenv("OPENAI_API_KEY", "sk-test")
    mp.setenv("LLM_MAX_RETRIES", "0")
    with pytest.raises(llm.LLMError, match="Rate limit"):
        llm.complete(MSG, purpose="rater", _http_client=fake_http(status=429))


def test_missing_key_is_clear_error(env):
    _, llm, mp = env
    mp.setenv("MOCK", "0")
    with pytest.raises(llm.LLMError, match="No API key"):
        llm.complete(MSG, purpose="rater", _http_client=fake_http())


def test_json_mode_parses_and_survives_garbage(env):
    _, llm, mp = env
    mp.setenv("MOCK", "0")
    mp.setenv("OPENAI_API_KEY", "sk-test")
    seen = []
    assert llm.complete_json(MSG, purpose="grader", _http_client=fake_http(content='{"a": 1}', seen=seen)) == {"a": 1}
    assert seen[0]["body"]["response_format"] == {"type": "json_object"}
    bad = llm.complete_json(MSG, purpose="grader", _http_client=fake_http(content="not json"))
    assert bad["_parse_error"] is True


def test_migration_adds_cost_column_and_keeps_data(tmp_path, monkeypatch):
    path = tmp_path / "old.sqlite"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE llm_calls (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, purpose TEXT, "
                "provider TEXT, model TEXT, input_tokens INTEGER, output_tokens INTEGER, ms REAL, t TEXT)")
    con.execute("INSERT INTO llm_calls (purpose, provider, model, input_tokens, output_tokens, ms) "
                "VALUES ('rater','openai','m',3,4,1.0)")
    con.commit()
    con.close()
    monkeypatch.setenv("DB_PATH", str(path))
    import db.store as store
    importlib.reload(store)
    store.init_db()
    store.init_db()  # idempotent
    rows = store.usage_summary()
    assert rows[0]["input_tokens"] == 3 and rows[0]["cost_usd"] is None


def test_session_roundtrip(env):
    store, _, _ = env
    store.start_session("s1", "stud", "case", "persona", "text")
    store.log_turn("s1", 1, "student", "Do you smoke?")
    store.log_unlock("s1", 1, "smoking", "f_smoking", "vague")
    store.log_flag("s1", 1, "leak", "x")
    store.save_report("s1", {"session_id": "s1", "ok": True})
    assert store.get_turns("s1")[0]["text"] == "Do you smoke?"
    assert store.get_unlocks("s1")[0]["stage"] == "vague"
    assert store.get_flags("s1")[0]["type"] == "leak"
    assert store.get_report("s1") == {"session_id": "s1", "ok": True}
    assert store.get_student_reports("stud") == [{"session_id": "s1", "ok": True}]
