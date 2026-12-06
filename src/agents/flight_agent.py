"""Turns the user query into concrete flight guidance using airport data."""

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from src.agents.destination import extract_destination
from src.agents.prompts import FLIGHT_AGENT_PROMPT, FLIGHT_SYSTEM_PROMPT
from src.clients.llm import get_llm
from src.config.settings import (
    AIRLINE_DATA_CHAR_LIMIT,
    AIRPORT_DATA_CHAR_LIMIT,
)
from src.graph.state import TravelState
from src.mcp_servers.local import aviation_mcp_call
from src.utils.async_utils import bump_llm_calls, content_text, run_async, truncate


def flight_agent(state: TravelState):
    print("\nINSIDE FLIGHT AGENT\n")

    query = state["user_query"]

    # The first agent works out where the trip goes, once. The hotel and
    # weather agents read it from the shared state.
    try:
        destination = extract_destination(query)
    except Exception:
        destination = ""

    try:
        airports = run_async(aviation_mcp_call(
            "list_airports", {"query": query, "destination": destination}
        ))
        airlines = run_async(aviation_mcp_call("list_airlines"))

        print("\nAIRPORTS:", airports)
        print("\nAIRLINES:", airlines)

        prompt = FLIGHT_AGENT_PROMPT.format(
            query=query,
            airport_data=truncate(airports, AIRPORT_DATA_CHAR_LIMIT),
            airline_data=truncate(airlines, AIRLINE_DATA_CHAR_LIMIT),
        )

        response = get_llm().invoke([
            SystemMessage(content=FLIGHT_SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ])

        flight_data = content_text(response.content)

    except Exception as e:
        flight_data = f"Flight information unavailable: {str(e)}"

    return {
        "flight_results": flight_data,
        "destination": destination,
        "messages": [
            AIMessage(content="Flight recommendations generated")
        ],
        "llm_calls": bump_llm_calls(state),
    }
