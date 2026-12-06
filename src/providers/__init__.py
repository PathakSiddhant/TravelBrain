"""
Keyless data sources.

TravelBrain can plan a trip with nothing but a Gemini key. When the optional
Tavily, AviationStack or OpenWeather keys are missing (or the app runs on a
serverless host that cannot start the stdio MCP servers), the agents fall back
to the free public sources in this package:

    places.py    destination coordinates (Wikipedia, then OpenStreetMap)
    weather.py   current weather and forecast (Open-Meteo)
    hotels.py    hotels near the destination (OpenStreetMap Nominatim)
    airports.py  nearest airports (the offline airportsdata package)
"""

USER_AGENT = (
    "TravelBrain/1.0 (educational project; "
    "https://github.com/PathakSiddhant/TravelBrain)"
)

HEADERS = {"User-Agent": USER_AGENT, "Accept": "application/json"}
