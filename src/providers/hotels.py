"""Real hotels near a destination, from OpenStreetMap Nominatim (no key needed)."""

from functools import lru_cache

import requests

from src.providers import HEADERS
from src.providers.places import locate

NOMINATIM_SEARCH = "https://nominatim.openstreetmap.org/search"

# Half-width of the search box in degrees, roughly 13 km at the equator.
SEARCH_RADIUS_DEGREES = 0.12


@lru_cache(maxsize=128)
def hotels_near(destination: str, limit: int = 10) -> str:
    """
    A plain-text list of hotel names around the destination.

    Nominatim is a free public service, so results are cached and the
    request is made once per destination.
    """

    place = locate(destination)
    lat, lon, d = place["lat"], place["lon"], SEARCH_RADIUS_DEGREES

    reply = requests.get(
        NOMINATIM_SEARCH,
        params={
            "q": "hotel",
            "format": "jsonv2",
            "limit": limit,
            "bounded": 1,
            "viewbox": f"{lon - d},{lat + d},{lon + d},{lat - d}",
        },
        headers=HEADERS,
        timeout=20,
    )
    reply.raise_for_status()

    names = []

    for item in reply.json():
        name = (item.get("name") or "").strip()

        if name and name.lower() != "hotel" and name not in names:
            names.append(name)

    if not names:
        return f"No hotels were found near {place['name']} in OpenStreetMap."

    lines = "\n".join(f"- {name}" for name in names)

    return f"Hotels near {place['name']} (OpenStreetMap):\n{lines}"
