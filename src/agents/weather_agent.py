"""Fetches current weather and forecast for the extracted destination."""

from langchain_core.messages import AIMessage

from src.agents.destination import extract_destination
from src.agents.prompts import WEATHER_RESULTS_TEMPLATE
from src.graph.state import TravelState
from src.mcp_servers.local import forecast_mcp_search, weather_mcp_search
from src.utils.async_utils import run_async


def weather_agent(state: TravelState):
    city = state.get("destination") or extract_destination(state["user_query"])

    try:
        weather_data = run_async(weather_mcp_search(city))
        forecast_data = run_async(forecast_mcp_search(city))
    except Exception as e:
        weather_data = f"Weather information unavailable: {str(e)}"
        forecast_data = "Forecast unavailable."

    return {
        "weather_results": WEATHER_RESULTS_TEMPLATE.format(
            weather_data=weather_data,
            forecast_data=forecast_data,
        ),
        "destination": city,
        "messages": [
            AIMessage(content="Weather information fetched")
        ],
    }
