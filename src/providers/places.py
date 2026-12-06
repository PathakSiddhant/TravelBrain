"""Find where a destination is, without an API key."""

from functools import lru_cache
from urllib.parse import quote

import requests

from src.providers import HEADERS

WIKIPEDIA_SUMMARY = "https://en.wikipedia.org/api/rest_v1/page/summary/{title}"
NOMINATIM_SEARCH = "https://nominatim.openstreetmap.org/search"


class PlaceNotFound(LookupError):
    """The destination could not be located by any source."""


@lru_cache(maxsize=256)
def locate(destination: str) -> dict:
    """
    Return {"name", "lat", "lon"} for a destination such as "Goa" or "Kyoto".

    Wikipedia comes first because it resolves famous regions the way a
    traveller means them ("Goa" is the Indian state). OpenStreetMap is the
    fallback for smaller places that have no article coordinates.
    """

    name = (destination or "").strip()

    if not name:
        raise PlaceNotFound("No destination was given.")

    try:
        reply = requests.get(
            WIKIPEDIA_SUMMARY.format(title=quote(name.replace(" ", "_"), safe="")),
            headers=HEADERS,
            timeout=12,
        )

        if reply.ok:
            data = reply.json()
            coordinates = data.get("coordinates")

            if coordinates and data.get("type") != "disambiguation":
                return {
                    "name": data.get("title", name),
                    "lat": coordinates["lat"],
                    "lon": coordinates["lon"],
                }
    except requests.RequestException:
        pass

    try:
        reply = requests.get(
            NOMINATIM_SEARCH,
            params={"q": name, "format": "jsonv2", "limit": 1},
            headers=HEADERS,
            timeout=15,
        )

        results = reply.json() if reply.ok else []

        if results:
            return {
                "name": name,
                "lat": float(results[0]["lat"]),
                "lon": float(results[0]["lon"]),
            }
    except (requests.RequestException, ValueError):
        pass

    raise PlaceNotFound(f"Could not find '{name}' on the map.")
