"""
Per-session credentials.

Keys can come from two places:

* the server's .env  - shared by everyone, set once at deploy time
* the browser session - typed into the settings panel, held in memory only

Session values take precedence, are never written to disk, and disappear
when the session expires. Resolution happens through a ContextVar so the
agents can stay unaware of where a key came from.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

from src.config import settings


@dataclass(frozen=True)
class Credentials:
    gemini_api_key: str | None = None


EMPTY = Credentials()

_current: ContextVar[Credentials] = ContextVar("travelbrain_credentials", default=EMPTY)


class MissingCredentialsError(RuntimeError):
    """Raised when a required key is configured in neither .env nor the session."""

    def __init__(self, missing: list[str]):
        self.missing = missing

        super().__init__(
            "Missing credentials: "
            + ", ".join(missing)
            + ". Add them in Settings, or set them in the server's .env file."
        )


def get_credentials() -> Credentials:
    return _current.get()


@contextmanager
def use_credentials(credentials: Credentials | None):
    """Bind session credentials for the duration of one request."""

    token = _current.set(credentials or EMPTY)

    try:
        yield
    finally:
        _current.reset(token)


# =========================
# Resolution
# =========================

def resolve_gemini_api_key() -> str | None:
    return get_credentials().gemini_api_key or settings.GEMINI_API_KEY


def require(*names: str) -> None:
    """Raise MissingCredentialsError listing whichever of these is absent."""

    resolvers = {
        "GEMINI_API_KEY": resolve_gemini_api_key,
    }

    missing = [name for name in names if not resolvers[name]()]

    if missing:
        raise MissingCredentialsError(missing)


# =========================
# Status, for the settings UI
# =========================

CREDENTIAL_LABELS = {
    "GEMINI_API_KEY": {
        "label": "Gemini API key",
        "hint": "Powers every agent. Create one at aistudio.google.com/apikey.",
        "placeholder": "AIza...",
    },
}


def credential_status() -> dict:
    """
    Describe what is configured and where it came from, without ever
    returning the secret itself.
    """

    session = get_credentials()

    sources = {
        "GEMINI_API_KEY": (
            "session" if session.gemini_api_key
            else "env" if settings.GEMINI_API_KEY
            else None
        ),
    }

    credentials = {
        name: {
            **CREDENTIAL_LABELS[name],
            "configured": source is not None,
            "source": source,
        }
        for name, source in sources.items()
    }

    missing = [name for name, source in sources.items() if source is None]

    # Demo mode stands in for a missing key, and never overrides a real one.
    demo = settings.DEMO_ENABLED and bool(missing)

    return {
        "ready": not missing or demo,
        "demo": demo,
        "missing": [] if demo else missing,
        "credentials": credentials,
    }
