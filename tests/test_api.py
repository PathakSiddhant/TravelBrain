"""End-to-end tests of the HTTP API, with a fake model and fake data servers."""

import importlib
import sqlite3

import app as webapp
from src.config import settings
from tests.conftest import FINAL_TEXT


def _threads(db_path):
    with sqlite3.connect(db_path) as db:
        return {r[0] for r in db.execute("select distinct thread_id from checkpoints")}


def test_home_page_is_served(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "TravelBrain" in response.text


def test_health_reports_ready_with_a_key(client):
    body = client.get("/health").json()

    assert body["status"] == "ok"
    assert body["ready"] is True
    assert body["cache"]["enabled"] is False


def test_health_reports_missing_key(client, monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)

    body = client.get("/health").json()

    assert body["ready"] is False
    assert body["missing"] == ["GEMINI_API_KEY"]


def test_config_lists_the_gemini_key_only(client):
    credentials = client.get("/api/config").json()["credentials"]

    assert list(credentials) == ["GEMINI_API_KEY"]


def test_saving_a_bad_key_is_rejected(client, monkeypatch):
    monkeypatch.setattr(webapp, "check_gemini_api_key", lambda key: (False, "Google rejected this key (HTTP 400)."))

    response = client.post("/api/config", json={"gemini_api_key": "nope"})

    assert response.status_code == 400
    assert response.json()["errors"]["gemini_api_key"].startswith("Google rejected")


def test_saving_a_good_key_sets_a_session_and_reset_clears_it(client, monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)
    monkeypatch.setattr(webapp, "check_gemini_api_key", lambda key: (True, "ok"))

    assert client.get("/api/config").json()["ready"] is False

    saved = client.post("/api/config", json={"gemini_api_key": "good"})
    assert saved.json()["ready"] is True
    assert saved.json()["credentials"]["GEMINI_API_KEY"]["source"] == "session"
    assert "httponly" in saved.headers["set-cookie"].lower()
    assert "good" not in saved.text

    assert client.delete("/api/config").json()["ready"] is False


def test_empty_message_is_refused(client):
    response = client.post("/api/travel", json={"message": "   "})

    assert response.status_code == 400
    assert response.json()["success"] is False


def test_missing_key_returns_428_so_the_page_can_open_settings(client, monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)

    response = client.post("/api/travel", json={"message": "Plan Goa"})

    assert response.status_code == 428
    assert response.json()["missing"] == ["GEMINI_API_KEY"]


def test_a_trip_is_planned_and_saved_in_the_local_database(client, fake_services, db_path):
    response = client.post("/api/travel", json={"message": "Plan a 4 day trip to Goa from Delhi"})
    body = response.json()

    assert response.status_code == 200
    assert body["success"] is True
    assert body["answer"] == FINAL_TEXT
    assert "IndiGo" in body["flight_results"]
    assert "Calangute" in str(body["hotel_results"])
    assert "clear sky" in body["weather_results"]
    assert body["itinerary"].startswith("Day 1")
    assert body["llm_calls"] >= 3
    assert body["destination"] == "Goa"

    assert body["thread_id"] in _threads(db_path)


def test_a_thread_id_is_reused_for_the_same_trip(client, fake_services, db_path):
    first = client.post("/api/travel", json={"message": "Plan Goa"}).json()
    second = client.post(
        "/api/travel",
        json={"message": "Plan Goa again", "thread_id": first["thread_id"]},
    ).json()

    assert second["thread_id"] == first["thread_id"]

    with sqlite3.connect(db_path) as db:
        count = db.execute(
            "select count(*) from checkpoints where thread_id=?", (first["thread_id"],)
        ).fetchone()[0]

    assert count > 7


def test_two_trips_do_not_share_a_thread(client, fake_services):
    a = client.post("/api/travel", json={"message": "Plan Goa"}).json()["thread_id"]
    b = client.post("/api/travel", json={"message": "Plan Paris"}).json()["thread_id"]

    assert a != b


def test_a_model_failure_returns_a_500_with_the_reason(client, fake_services, monkeypatch):
    itinerary = importlib.import_module("src.agents.itinerary_agent")

    def broken():
        raise RuntimeError("quota exhausted")

    monkeypatch.setattr(itinerary, "get_llm", broken)

    response = client.post("/api/travel", json={"message": "Plan Goa"})

    assert response.status_code == 500
    assert "quota exhausted" in response.json()["error"]


def test_a_failing_flight_service_does_not_stop_the_plan(client, fake_services, monkeypatch):
    flight = importlib.import_module("src.agents.flight_agent")

    async def down(tool_name, tool_args=None):
        raise ConnectionError("aviation server down")

    monkeypatch.setattr(flight, "aviation_mcp_call", down)

    body = client.post("/api/travel", json={"message": "Plan Goa"}).json()

    assert body["success"] is True
    assert body["flight_results"].startswith("Flight information unavailable")


def test_the_gemini_key_never_appears_in_any_response(client, fake_services):
    texts = [
        client.get("/health").text,
        client.get("/api/config").text,
        client.post("/api/travel", json={"message": "Plan Goa"}).text,
    ]

    assert not any("test-key" in text for text in texts)


def test_a_failing_hotel_source_does_not_stop_the_plan(client, fake_services, monkeypatch):
    hotel = importlib.import_module("src.agents.hotel_agent")

    async def down(query, destination):
        raise ConnectionError("hotel source down")

    monkeypatch.setattr(hotel, "find_hotels", down)

    body = client.post("/api/travel", json={"message": "Plan Goa"}).json()

    assert body["success"] is True
    assert body["hotel_results"].startswith("Hotel information unavailable")


def test_a_failing_weather_source_does_not_stop_the_plan(client, fake_services, monkeypatch):
    weather = importlib.import_module("src.agents.weather_agent")

    async def down(city):
        raise ConnectionError("weather source down")

    monkeypatch.setattr(weather, "weather_mcp_search", down)

    body = client.post("/api/travel", json={"message": "Plan Goa"}).json()

    assert body["success"] is True
    assert "Weather information unavailable" in body["weather_results"]
