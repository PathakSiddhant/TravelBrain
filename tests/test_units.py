"""Unit tests for the small building blocks."""

import sqlite3
import time

import pytest
import requests

from src.api import sessions
from src.api.validation import check_gemini_api_key
from src.clients.checkpointer import get_checkpointer, get_connection
from src.clients.llm import _build_llm
from src.config import session, settings
from src.graph.graph import build_graph
from src.graph.state import initial_state
from src.utils.async_utils import bump_llm_calls, content_text, run_async, truncate


# ---------- text helpers ----------

def test_content_text_passes_a_plain_string_through():
    assert content_text("hello") == "hello"


def test_content_text_joins_only_the_text_parts():
    parts = [
        {"type": "thinking", "thinking": "private"},
        {"type": "text", "text": "Hello "},
        "world",
    ]

    assert content_text(parts) == "Hello world"


def test_truncate_clips_and_stringifies():
    assert truncate("abcdef", 3) == "abc"
    assert truncate({"a": 1}, 100) == "{'a': 1}"


def test_bump_llm_calls_counts_from_zero():
    assert bump_llm_calls({}) == 1
    assert bump_llm_calls({"llm_calls": 4}, 2) == 6


# ---------- workflow ----------

def test_initial_state_is_empty_but_for_the_query():
    state = initial_state("Plan Goa")

    assert state["user_query"] == "Plan Goa"
    assert state["messages"][0].content == "Plan Goa"
    assert state["llm_calls"] == 0
    assert state["itinerary"] == ""


def test_graph_runs_the_five_agents_in_order():
    graph = build_graph().compile()
    nodes = [n for n in graph.get_graph().nodes if not n.startswith("__")]

    assert nodes == [
        "flight_agent", "hotel_agent", "weather_agent",
        "itinerary_agent", "final_agent",
    ]


# ---------- local database ----------

def test_database_lives_at_the_configured_path(db_path):
    assert settings.DATABASE_PATH == db_path


def test_checkpointer_creates_both_tables_in_wal_mode(db_path):
    get_checkpointer()

    with sqlite3.connect(db_path) as db:
        tables = {r[0] for r in db.execute("select name from sqlite_master where type='table'")}
        mode = db.execute("pragma journal_mode").fetchone()[0]

    assert {"checkpoints", "writes"} <= tables
    assert mode == "wal"


def test_connection_is_shared_across_threads():
    assert get_connection() is get_connection()


# ---------- credentials ----------

def test_require_raises_when_the_key_is_missing(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)

    with pytest.raises(session.MissingCredentialsError) as error:
        session.require("GEMINI_API_KEY")

    assert error.value.missing == ["GEMINI_API_KEY"]


def test_session_key_wins_over_the_env_key():
    creds = session.Credentials(gemini_api_key="from-session")

    with session.use_credentials(creds):
        assert session.resolve_gemini_api_key() == "from-session"
        assert session.credential_status()["credentials"]["GEMINI_API_KEY"]["source"] == "session"

    assert session.resolve_gemini_api_key() == "test-key"


def test_credential_status_never_returns_the_secret():
    status = session.credential_status()

    assert "test-key" not in str(status)
    assert status["ready"] is True


def test_session_store_merges_clears_and_expires(monkeypatch):
    sid = sessions.new_session_id()

    sessions.store_credentials(sid, gemini_api_key="  abc  ")
    assert sessions.get_credentials_for(sid).gemini_api_key == "abc"

    sessions.store_credentials(sid, gemini_api_key=None)
    assert sessions.get_credentials_for(sid).gemini_api_key == "abc"

    sessions.store_credentials(sid, gemini_api_key="")
    assert sessions.get_credentials_for(sid).gemini_api_key is None

    sessions.clear_credentials(sid)
    assert sessions.get_credentials_for(sid) is None

    sessions.store_credentials(sid, gemini_api_key="abc")
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now + sessions.SESSION_TTL_SECONDS + 1)
    assert sessions.get_credentials_for(sid) is None


# ---------- key check against Google ----------

class _Reply:
    def __init__(self, status):
        self.status_code = status
        self.ok = 200 <= status < 300


def test_key_check_accepts_a_good_key(monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: _Reply(200))

    assert check_gemini_api_key("k")[0] is True


@pytest.mark.parametrize("status", [400, 401, 403])
def test_key_check_rejects_a_bad_key(monkeypatch, status):
    monkeypatch.setattr(requests, "get", lambda *a, **k: _Reply(status))

    ok, detail = check_gemini_api_key("k")

    assert ok is False
    assert str(status) in detail


def test_key_check_reports_an_unreachable_network(monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError("offline")

    monkeypatch.setattr(requests, "get", boom)

    ok, detail = check_gemini_api_key("k")

    assert ok is False
    assert "Could not reach Google" in detail


def test_key_goes_in_a_header_not_the_url(monkeypatch):
    seen = {}

    def fake_get(url, headers=None, params=None, timeout=None):
        seen.update(url=url, headers=headers, params=params)
        return _Reply(200)

    monkeypatch.setattr(requests, "get", fake_get)
    check_gemini_api_key("secret-key")

    assert "secret-key" not in seen["url"]
    assert "secret-key" not in str(seen["params"])
    assert seen["headers"]["x-goog-api-key"] == "secret-key"


# ---------- model gateway ----------

def test_llm_has_fallbacks_when_configured():
    chain = _build_llm("gemini-3.6-flash", ("gemini-3.5-flash-lite",), "k1")

    assert type(chain).__name__ == "RunnableWithFallbacks"


def test_llm_is_plain_without_fallbacks():
    model = _build_llm("gemini-3.6-flash", (), "k2")

    assert type(model).__name__ == "ChatGoogleGenerativeAI"


# ---------- running async tools from sync code ----------

async def _double(n):
    return n * 2


def test_run_async_works_on_a_plain_thread():
    assert run_async(_double(4)) == 8


def test_run_async_works_when_a_loop_is_already_running():
    import asyncio

    async def outer():
        return run_async(_double(5))

    assert asyncio.run(outer()) == 10
