"""
Central configuration.

Everything that reads the environment lives here, so the rest of the
code never touches os.getenv directly.
"""

import os
from pathlib import Path

import certifi
from dotenv import load_dotenv

load_dotenv()


# Windows / corporate networks need an explicit CA bundle for outbound TLS.
os.environ["SSL_CERT_FILE"] = certifi.where()
os.environ["REQUESTS_CA_BUNDLE"] = certifi.where()


# =========================
# Paths
# =========================

SRC_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = SRC_DIR.parent


# =========================
# API keys
# =========================

# GOOGLE_API_KEY is accepted as an alias because it is the name Google's own
# SDKs and examples use for the same Gemini key.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")
AVIATIONSTACK_API_KEY = os.getenv("AVIATIONSTACK_API_KEY")
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")


# =========================
# LLM
# =========================

# Google retires Gemini models over time. If a model_not_found error appears,
# list the models your key can use with
#   GET https://generativelanguage.googleapis.com/v1beta/models
# and set GEMINI_MODEL in .env.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")

# Comma-separated models tried in order when the main model is rate limited or
# overloaded. Leave empty to disable the fallback.
GEMINI_FALLBACK_MODELS = tuple(
    name.strip()
    for name in os.getenv("GEMINI_FALLBACK_MODELS", "gemini-3.5-flash-lite").split(",")
    if name.strip()
)


# =========================
# Database
# =========================

# Trips are saved in a local SQLite file that lives with the app, so there is
# no database server to run and nothing outside the machine to configure.
# Every copy of the app (a laptop, or a hosted instance) keeps its own file.
# Point TRAVELBRAIN_DB_PATH at a persistent disk when hosting.
#
# On a serverless host such as Vercel the project folder is read-only and only
# /tmp is writable, so the file goes there (it lives as long as the instance).
SERVERLESS = bool(os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"))

_DEFAULT_DB = (
    Path("/tmp/travelbrain.db") if SERVERLESS else PROJECT_DIR / "data" / "travelbrain.db"
)

DATABASE_PATH = Path(os.getenv("TRAVELBRAIN_DB_PATH") or _DEFAULT_DB).expanduser()


# =========================
# Demo mode and abuse limits
# =========================

# With no Gemini key and TRAVELBRAIN_DEMO=1 the app answers with a clearly
# labelled sample plan, so the interface can be shown without any account.
DEMO_ENABLED = os.getenv("TRAVELBRAIN_DEMO", "").lower() in ("1", "true", "yes")

# Plans per client address per hour. A public demo spends the owner's quota,
# so this keeps one visitor from using it all. 0 turns the limit off.
RATE_LIMIT_PER_HOUR = int(os.getenv("TRAVELBRAIN_RATE_LIMIT", "8"))

# Longest trip request accepted, in characters.
MAX_MESSAGE_CHARS = int(os.getenv("TRAVELBRAIN_MAX_MESSAGE", "700"))


# =========================
# Prompt truncation limits
# =========================

AIRPORT_DATA_CHAR_LIMIT = int(os.getenv("AIRPORT_DATA_CHAR_LIMIT", "3000"))
AIRLINE_DATA_CHAR_LIMIT = int(os.getenv("AIRLINE_DATA_CHAR_LIMIT", "3000"))


# =========================
# Redis cache
# =========================

# No default. An unset REDIS_URL means "no cache", which is the safe answer
# on a hosted service - guessing localhost there would point at nothing and
# make every request pay a failed connection.
REDIS_URL = os.getenv("REDIS_URL") or None

# Explicit off switch. Caching also requires REDIS_URL to be set at all.
CACHE_ENABLED = (
    os.getenv("CACHE_ENABLED", "true").lower() not in ("false", "0", "no")
    and REDIS_URL is not None
)

# How long to wait before retrying a Redis connection that failed. Without
# this a single blip - a restart, a deploy - would disable the cache for the
# whole life of the process.
CACHE_RECONNECT_SECONDS = int(os.getenv("CACHE_RECONNECT_SECONDS", "60"))

CACHE_KEY_PREFIX = os.getenv("CACHE_KEY_PREFIX", "travelbrain")

# TTLs in seconds, chosen to match how fast each source actually changes.
CACHE_TTL_AIRPORTS = int(os.getenv("CACHE_TTL_AIRPORTS", str(7 * 24 * 3600)))
CACHE_TTL_AIRLINES = int(os.getenv("CACHE_TTL_AIRLINES", str(7 * 24 * 3600)))
CACHE_TTL_HOTELS = int(os.getenv("CACHE_TTL_HOTELS", str(6 * 3600)))
CACHE_TTL_WEATHER = int(os.getenv("CACHE_TTL_WEATHER", str(10 * 60)))
CACHE_TTL_FORECAST = int(os.getenv("CACHE_TTL_FORECAST", str(3600)))
CACHE_TTL_DESTINATION = int(os.getenv("CACHE_TTL_DESTINATION", str(24 * 3600)))


# =========================
# Cross-origin / cookies
# =========================

# Comma-separated origins allowed to call this API from a browser. Leave unset
# when the frontend is proxied onto the same origin (see vercel.json), which
# keeps the session cookie first-party.
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip()
]

# A cross-site cookie must be SameSite=None, and SameSite=None requires
# Secure. Configuring CORS therefore implies both.
COOKIE_SAMESITE = os.getenv(
    "COOKIE_SAMESITE",
    "none" if CORS_ORIGINS else "lax",
).lower()

COOKIE_SECURE = os.getenv(
    "COOKIE_SECURE",
    "true" if COOKIE_SAMESITE == "none" else "false",
).lower() in ("true", "1", "yes")


def get_gemini_api_key() -> str:
    if not GEMINI_API_KEY:
        raise ValueError(
            "GEMINI_API_KEY is missing. Please add it to your .env file."
        )

    return GEMINI_API_KEY
