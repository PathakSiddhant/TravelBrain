"""Current weather and a short forecast from Open-Meteo (no key needed)."""

import requests

from src.providers import HEADERS
from src.providers.places import locate

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# WMO weather interpretation codes, as documented by Open-Meteo.
WMO = {
    0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast",
    45: "fog", 48: "rime fog",
    51: "light drizzle", 53: "drizzle", 55: "heavy drizzle",
    56: "freezing drizzle", 57: "heavy freezing drizzle",
    61: "light rain", 63: "rain", 65: "heavy rain",
    66: "freezing rain", 67: "heavy freezing rain",
    71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow grains",
    80: "light showers", 81: "showers", 82: "violent showers",
    85: "snow showers", 86: "heavy snow showers",
    95: "thunderstorm", 96: "thunderstorm with hail", 99: "severe thunderstorm with hail",
}


def describe(code) -> str:
    return WMO.get(int(code), "unsettled") if code is not None else "unknown"


def _fetch(city: str) -> dict:
    place = locate(city)

    reply = requests.get(
        FORECAST_URL,
        params={
            "latitude": place["lat"],
            "longitude": place["lon"],
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,"
                       "weather_code,wind_speed_10m",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                     "precipitation_probability_max",
            "forecast_days": 7,
            "timezone": "auto",
        },
        headers=HEADERS,
        timeout=15,
    )
    reply.raise_for_status()

    return {"place": place, "data": reply.json()}


def current_weather(city: str) -> dict:
    data = _fetch(city)["data"]
    now = data["current"]

    return {
        "city": city,
        "temperature_c": now["temperature_2m"],
        "feels_like_c": now["apparent_temperature"],
        "humidity": now["relative_humidity_2m"],
        "condition": describe(now["weather_code"]),
        "wind_speed": now["wind_speed_10m"],
        "source": "Open-Meteo",
    }


def forecast(city: str, days: int = 5) -> dict:
    daily = _fetch(city)["data"]["daily"]

    entries = []

    for i in range(min(days, len(daily["time"]))):
        entries.append({
            "date": daily["time"][i],
            "min_c": daily["temperature_2m_min"][i],
            "max_c": daily["temperature_2m_max"][i],
            "weather": describe(daily["weather_code"][i]),
            "rain_chance_percent": daily["precipitation_probability_max"][i],
        })

    return {"city": city, "forecast": entries, "source": "Open-Meteo"}
