"""Gemini chat model, resolved per session and cached per distinct key."""

from functools import lru_cache

from langchain_core.runnables import Runnable
from langchain_google_genai import ChatGoogleGenerativeAI

from src.config.session import require, resolve_gemini_api_key
from src.config.settings import GEMINI_FALLBACK_MODELS, GEMINI_MODEL


def _chat_model(model: str, api_key: str) -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=model,
        google_api_key=api_key,
        temperature=0.3,
        max_retries=2,
    )


@lru_cache(maxsize=8)
def _build_llm(model: str, fallbacks: tuple[str, ...], api_key: str) -> Runnable:
    primary = _chat_model(model, api_key)

    if not fallbacks:
        return primary

    # A rate-limited or overloaded model hands over to the next one in the
    # chain, so a free-tier quota on one model does not stop a trip plan.
    return primary.with_fallbacks([_chat_model(name, api_key) for name in fallbacks])


def get_llm() -> Runnable:
    """
    The key comes from the current session if one supplied it, otherwise
    from the server's .env. One client is reused per distinct key.
    """

    require("GEMINI_API_KEY")

    return _build_llm(GEMINI_MODEL, GEMINI_FALLBACK_MODELS, resolve_gemini_api_key())
