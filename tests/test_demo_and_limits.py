"""Demo mode, the request limiter and the size cap."""

import pytest

import app as webapp
from src import demo
from src.api import limits
from src.config import settings


# ---------- limiter ----------

def test_limiter_allows_up_to_the_limit_then_reports_a_wait():
    assert [limits.check("a", 2, now=100.0) for _ in range(2)] == [0, 0]

    wait = limits.check("a", 2, now=200.0)

    assert 3300 < wait <= 3601


def test_limiter_is_per_client_and_expires():
    limits.check("a", 1, now=0.0)

    assert limits.check("b", 1, now=1.0) == 0
    assert limits.check("a", 1, now=3601.0) == 0


def test_limiter_can_be_switched_off():
    assert all(limits.check("a", 0) == 0 for _ in range(50))


# ---------- API ----------

def test_a_long_request_is_refused(client, monkeypatch):
    response = client.post("/api/travel", json={"message": "x" * (settings.MAX_MESSAGE_CHARS + 1)})

    assert response.status_code == 413


def test_the_hourly_limit_returns_429_with_retry_after(client, fake_services, monkeypatch):
    monkeypatch.setattr(webapp, "RATE_LIMIT_PER_HOUR", 2)

    codes = [client.post("/api/travel", json={"message": "Plan Goa"}).status_code for _ in range(3)]

    assert codes == [200, 200, 429]

    blocked = client.post("/api/travel", json={"message": "Plan Goa"})

    assert int(blocked.headers["retry-after"]) > 0
    assert "hourly limit" in blocked.json()["error"]


# ---------- demo mode ----------

@pytest.fixture()
def demo_on(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_ENABLED", True)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)
    monkeypatch.setattr(webapp, "DEMO_DELAY_SECONDS", 0)


def test_demo_is_off_unless_asked_for(client, monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)

    status = client.get("/api/config").json()

    assert status["demo"] is False and status["ready"] is False


def test_demo_makes_the_app_ready_without_a_key(client, demo_on):
    status = client.get("/api/config").json()

    assert status["demo"] is True and status["ready"] is True and status["missing"] == []
    assert client.get("/health").json()["demo"] is True


def test_demo_never_replaces_a_real_key(client, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_ENABLED", True)

    assert client.get("/api/config").json()["demo"] is False


def test_demo_returns_a_labelled_sample_plan(client, demo_on):
    body = client.post("/api/travel", json={"message": "Plan 4 days in Jaipur"}).json()

    assert body["success"] is True and body["demo"] is True
    assert body["destination"] == "Jaipur"
    assert "sample plan" in body["answer"].lower()
    assert body["llm_calls"] == 0


def test_demo_does_not_spend_the_rate_limit(client, demo_on, monkeypatch):
    monkeypatch.setattr(webapp, "RATE_LIMIT_PER_HOUR", 1)

    codes = [client.post("/api/travel", json={"message": "Goa"}).status_code for _ in range(4)]

    assert codes == [200] * 4


# ---------- sample plans ----------

@pytest.mark.parametrize("key", list(demo.PLACES))
def test_every_sample_plan_has_the_seven_sections(key):
    answer = demo.build_demo_plan(f"Plan a trip to {key}")["answer"]
    headings = [line for line in answer.splitlines() if line.startswith("## ")]

    assert len(headings) == 7
    assert "| **Total** |" in answer


def test_an_unknown_destination_says_so():
    plan = demo.build_demo_plan("Plan a trip to Reykjavik")

    assert "not in the demo set" in plan["answer"]


def test_aliases_find_the_right_place():
    assert demo.pick_place("a houseboat in the backwaters") == ("kerala", True)
    assert demo.pick_place("a week in Leh") == ("ladakh", True)


def test_budget_total_is_the_sum_of_the_lines():
    for key, p in demo.PLACES.items():
        total = sum(b[1] for b in p["budget"])
        assert f"{total:,}" in demo.build_demo_plan(key)["answer"]


def test_a_follow_up_keeps_the_destination_and_the_thread():
    first = demo.build_demo_plan("Plan 4 days in Jaipur")
    second = demo.build_demo_plan("Make it cheaper", first["thread_id"])

    assert second["destination"] == "Jaipur"
    assert second["thread_id"] == first["thread_id"]
    assert "not in the demo set" not in second["answer"]
