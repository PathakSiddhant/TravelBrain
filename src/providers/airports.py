"""Nearest airports to a place, from the offline airportsdata package."""

import math
import re
from functools import lru_cache

import airportsdata

from src.providers.places import PlaceNotFound, locate

EARTH_DIAMETER_KM = 12742


@lru_cache(maxsize=1)
def _airports() -> list[dict]:
    return [a for a in airportsdata.load("IATA").values() if a.get("iata")]


def _distance_km(lat1, lon1, lat2, lon2) -> float:
    p = math.pi / 180
    h = (
        math.sin((lat2 - lat1) * p / 2) ** 2
        + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2
    )

    return EARTH_DIAMETER_KM * math.asin(math.sqrt(h))


def nearest_airports(lat: float, lon: float, count: int = 3, max_km: float = 300) -> list[dict]:
    ranked = sorted(
        _airports(),
        key=lambda a: _distance_km(lat, lon, a["lat"], a["lon"]),
    )

    found = []

    for airport in ranked[: count * 4]:
        km = _distance_km(lat, lon, airport["lat"], airport["lon"])

        if km > max_km:
            break

        found.append({**airport, "km": round(km)})

        if len(found) == count:
            break

    return found


def _label(airports: list[dict]) -> str:
    if not airports:
        return "no airport within 300 km"

    return "; ".join(f"{a['iata']} {a['name']} ({a['km']} km)" for a in airports)


def origin_from_query(query: str) -> str | None:
    """The city after 'from', if the traveller named one."""

    match = re.search(r"\bfrom\s+([A-Z][\w'.-]*(?:\s+[A-Z][\w'.-]*)*)", query or "")

    return match.group(1) if match else None


def airports_for_trip(query: str, destination: str) -> str:
    """Text describing the airports at both ends of the trip."""

    lines = []

    origin = origin_from_query(query)

    if origin:
        try:
            place = locate(origin)
            lines.append(f"Departure airports near {origin}: "
                         + _label(nearest_airports(place["lat"], place["lon"])))
        except PlaceNotFound:
            lines.append(f"Departure city '{origin}' could not be located.")

    if destination:
        try:
            place = locate(destination)
            lines.append(f"Arrival airports near {destination}: "
                         + _label(nearest_airports(place["lat"], place["lon"])))
        except PlaceNotFound:
            lines.append(f"Destination '{destination}' could not be located.")

    return "\n".join(lines) or "No airport data could be worked out from the request."
