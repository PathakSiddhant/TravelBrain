"""Finds hotel options for the destination."""

from langchain_core.messages import AIMessage

from src.agents.destination import extract_destination
from src.agents.prompts import HOTEL_SEARCH_QUERY
from src.graph.state import TravelState
from src.mcp_servers.remote import find_hotels
from src.utils.async_utils import bump_llm_calls, run_async


def hotel_agent(state: TravelState):
    query = HOTEL_SEARCH_QUERY.format(user_query=state["user_query"])

    try:
        destination = state.get("destination") or extract_destination(state["user_query"])
        hotel_results = run_async(find_hotels(query, destination))
    except Exception as e:
        # A missing hotel list should weaken the plan, not stop it. The
        # later agents are told the data was unavailable.
        hotel_results = f"Hotel information unavailable: {str(e)}"

    return {
        "hotel_results": hotel_results,
        "messages": [
            AIMessage(content="Hotel information fetched.")
        ],
        "llm_calls": bump_llm_calls(state),
    }
