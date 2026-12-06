"""
Shared test setup.

Everything runs against a throwaway SQLite file and a fake Gemini model, so
no real key, network call or user data is involved. The environment must be
prepared before `app` or `src.config.settings` is imported, because settings
read the environment once at import time.
"""

import os
import sys
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="travelbrain-tests-"))

os.environ["TRAVELBRAIN_DB_PATH"] = str(_TMP / "test.db")
os.environ["GEMINI_API_KEY"] = "test-key"
os.environ["REDIS_URL"] = ""
# Pin everything a developer might have in .env, so the tests never depend on it.
for _name in ("TRAVELBRAIN_DEMO", "TAVILY_API_KEY", "AVIATIONSTACK_API_KEY", "OPENWEATHER_API_KEY", "GOOGLE_API_KEY"):
    os.environ[_name] = ""

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402
from langchain_core.messages import AIMessage  # noqa: E402

FLIGHT_TEXT = "Route: DEL to GOI. Airlines: IndiGo, Air India."
ITINERARY_TEXT = "Day 1: arrive. Day 2: beaches."
FINAL_TEXT = "## Trip Summary\nA short trip.\n\n## Final Recommendations\nBook early."


class FakeLLM:
    """Answers each agent by looking at its system prompt."""

    def __init__(self):
        self.calls = 0

    def invoke(self, prompt, *args, **kwargs):
        self.calls += 1

        if isinstance(prompt, str):
            return AIMessage(content="Goa")

        system = prompt[0].content

        if "flight" in system:
            return AIMessage(content=FLIGHT_TEXT)

        if "booking assistant" in system:
            # Gemini can return a list of content parts instead of a string.
            return AIMessage(content=[{"type": "text", "text": FINAL_TEXT}])

        return AIMessage(content=ITINERARY_TEXT)


@pytest.fixture(autouse=True)
def _fresh_rate_limit():
    from src.api import limits

    limits.reset()
    yield
    limits.reset()


@pytest.fixture(scope="session")
def db_path():
    return _TMP / "test.db"


@pytest.fixture()
def fake_services(monkeypatch):
    """Replace the model and the three data servers with fixed answers."""

    import importlib

    agent_modules = {
        name: importlib.import_module(f"src.agents.{name}")
        for name in (
            "flight_agent", "hotel_agent", "weather_agent",
            "itinerary_agent", "final_agent", "destination",
        )
    }

    llm = FakeLLM()

    for name in ("flight_agent", "itinerary_agent", "final_agent", "destination"):
        monkeypatch.setattr(agent_modules[name], "get_llm", lambda: llm)

    async def aviation(tool_name, tool_args=None):
        return "airports: DEL, GOI; airlines: IndiGo, Air India"

    async def hotels(query, destination):
        return [{"type": "text", "text": "Calangute and Baga: mid-range hotels."}]

    async def weather(city):
        return {"city": city, "temperature_c": 29, "condition": "clear sky"}

    async def forecast(city):
        return {"city": city, "forecast": [{"temperature": 30, "weather": "sunny"}]}

    monkeypatch.setattr(agent_modules["flight_agent"], "aviation_mcp_call", aviation)
    monkeypatch.setattr(agent_modules["hotel_agent"], "find_hotels", hotels)
    monkeypatch.setattr(agent_modules["weather_agent"], "weather_mcp_search", weather)
    monkeypatch.setattr(agent_modules["weather_agent"], "forecast_mcp_search", forecast)

    return llm


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient

    import app as webapp

    with TestClient(webapp.app) as test_client:
        yield test_client
