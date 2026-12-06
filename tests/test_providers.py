"""The keyless data sources, with the network faked."""

import pytest
import requests

from src.providers import airports, hotels, places, weather


class _Reply:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status
        self.ok = 200 <= status < 300

    def json(self):
        return self._payload

    def raise_for_status(self):
        if not self.ok:
            raise requests.HTTPError(f"HTTP {self.status_code}")


@pytest.fixture(autouse=True)
def _clear_caches():
    places.locate.cache_clear()
    hotels.hotels_near.cache_clear()


def test_locate_uses_wikipedia_coordinates(monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: _Reply(
        {"title": "Goa", "type": "standard", "coordinates": {"lat": 15.5, "lon": 73.83}}))

    assert places.locate("Goa") == {"name": "Goa", "lat": 15.5, "lon": 73.83}


def test_locate_falls_back_to_openstreetmap_for_a_disambiguation_page(monkeypatch):
    def fake_get(url, **kwargs):
        if "wikipedia" in url:
            return _Reply({"type": "disambiguation"})
        return _Reply([{"lat": "32.24", "lon": "77.19"}])

    monkeypatch.setattr(requests, "get", fake_get)

    assert places.locate("Manali")["lat"] == 32.24


def test_locate_reports_an_unknown_place(monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: _Reply({}, status=404))

    with pytest.raises(places.PlaceNotFound):
        places.locate("zzzz")


def test_locate_rejects_an_empty_destination():
    with pytest.raises(places.PlaceNotFound):
        places.locate("  ")


def test_weather_is_turned_into_readable_text(monkeypatch):
    monkeypatch.setattr(places, "locate", lambda city: {"name": city, "lat": 1, "lon": 2})
    monkeypatch.setattr(weather, "locate", places.locate)
    monkeypatch.setattr(requests, "get", lambda *a, **k: _Reply({
        "current": {"temperature_2m": 22.5, "apparent_temperature": 21, "relative_humidity_2m": 40,
                    "weather_code": 0, "wind_speed_10m": 7},
        "daily": {"time": ["2026-12-06", "2026-12-07"], "weather_code": [0, 61],
                  "temperature_2m_max": [27, 24], "temperature_2m_min": [15, 14],
                  "precipitation_probability_max": [0, 70]},
    }))

    now = weather.current_weather("Jaipur")
    week = weather.forecast("Jaipur", 2)

    assert now["condition"] == "clear sky" and now["temperature_c"] == 22.5
    assert [d["weather"] for d in week["forecast"]] == ["clear sky", "light rain"]
    assert week["forecast"][1]["rain_chance_percent"] == 70


def test_weather_codes_have_a_safe_default():
    assert weather.describe(999) == "unsettled"
    assert weather.describe(None) == "unknown"


def test_hotels_are_listed_without_duplicates_or_placeholders(monkeypatch):
    monkeypatch.setattr(hotels, "locate", lambda d: {"name": d, "lat": 26.9, "lon": 75.8})
    monkeypatch.setattr(requests, "get", lambda *a, **k: _Reply(
        [{"name": "Hotel"}, {"name": "Rambagh Palace"}, {"name": "Rambagh Palace"}, {"name": "Samode Haveli"}]))

    text = hotels.hotels_near("Jaipur")

    assert text.count("Rambagh Palace") == 1
    assert "- Samode Haveli" in text
    assert "- Hotel\n" not in text


def test_hotels_say_so_when_none_are_found(monkeypatch):
    monkeypatch.setattr(hotels, "locate", lambda d: {"name": d, "lat": 0, "lon": 0})
    monkeypatch.setattr(requests, "get", lambda *a, **k: _Reply([]))

    assert "No hotels were found" in hotels.hotels_near("Nowhere")


def test_nearest_airports_are_ranked_by_distance():
    found = airports.nearest_airports(15.5, 73.83)

    assert found[0]["iata"] == "GOI"
    assert found[0]["km"] <= found[1]["km"]


def test_no_airport_far_from_everything():
    assert airports.nearest_airports(-60, -150) == []


def test_origin_city_is_read_from_the_request():
    assert airports.origin_from_query("Plan a trip to Goa from New Delhi in May") == "New Delhi"
    assert airports.origin_from_query("Plan a trip to Goa") is None


def test_airports_for_trip_names_both_ends(monkeypatch):
    coords = {"Delhi": {"name": "Delhi", "lat": 28.61, "lon": 77.21},
              "Goa": {"name": "Goa", "lat": 15.5, "lon": 73.83}}
    monkeypatch.setattr(airports, "locate", lambda c: coords[c])

    text = airports.airports_for_trip("Plan a trip to Goa from Delhi", "Goa")

    assert "DEL" in text and "GOI" in text
