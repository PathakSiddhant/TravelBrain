"""
Helpers for calling async MCP tools from the synchronous graph nodes.

The graph runs in a worker thread (see app.py), where asyncio.run() is safe.
run_async also copes with being called on a thread that already has a running
loop, so it never depends on patching the event loop.
"""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Awaitable, TypeVar

T = TypeVar("T")


def run_async(coroutine: Awaitable[T]) -> T:
    """Run a coroutine to completion from synchronous code."""

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coroutine)

    # A loop is already running on this thread: finish the coroutine on its own thread.
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coroutine).result()


def bump_llm_calls(state: dict, count: int = 1) -> int:
    """Return the incremented LLM call counter for a node's state update."""

    return state.get("llm_calls", 0) + count


def truncate(value: Any, limit: int) -> str:
    """Stringify a tool payload and clip it so prompts stay within budget."""

    return str(value)[:limit]


def content_text(content: Any) -> str:
    """
    Plain text of a chat model reply.

    Gemini can return its answer as a list of content parts (text plus
    reasoning or metadata parts) instead of one string. Only the text parts
    are kept, so every caller can treat the reply as a string.
    """

    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts = []

        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict) and part.get("type") == "text":
                parts.append(part.get("text", ""))

        return "".join(parts)

    return str(content)
