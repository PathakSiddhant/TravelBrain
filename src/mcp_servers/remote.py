"""
Remote MCP servers, reached over HTTP.

Currently: Tavily (hotel / general web search). Without a Tavily key the hotel
search uses the keyless OpenStreetMap source instead.
"""

from src.clients.cache import async_cached
import asyncio

from src.config.settings import CACHE_TTL_HOTELS, TAVILY_API_KEY
from src.mcp_servers.config import load_tools, require_tools

SERVER_NAME = "tavily"
SEARCH_TOOL_NAME = "tavily_search"


_search_tool = None


async def _get_search_tool():
    """Connect to Tavily once and keep the search tool handle."""

    global _search_tool

    if _search_tool is not None:
        return _search_tool

    tools = await load_tools(SERVER_NAME)
    require_tools(SERVER_NAME, tools, SEARCH_TOOL_NAME)

    _search_tool = tools[SEARCH_TOOL_NAME]

    return _search_tool


@async_cached(prefix="tavily:search", ttl=CACHE_TTL_HOTELS)
async def tavily_mcp_search(query: str):
    """Search the web. Cached, because the same trip is asked about often."""

    tool = await _get_search_tool()

    return await tool.ainvoke({"query": query})


async def find_hotels(query: str, destination: str):
    """Hotels for the trip: Tavily when a key is set, OpenStreetMap otherwise."""

    if TAVILY_API_KEY:
        return await tavily_mcp_search(query)

    from src.providers.hotels import hotels_near

    return await asyncio.to_thread(hotels_near, destination)
