"""
Demo mode: clearly labelled sample plans, with no Gemini key and no network.

It exists so the interface can be shown, and tested, without an account. It
is only used when TRAVELBRAIN_DEMO=1 and no Gemini key is configured. Every
plan it returns says it is a sample, and the API marks the response
`"demo": true` so the page can show that too.
"""

import re

# One entry per destination in the photo gallery. The details are general,
# well-known facts for a first visit, not live data.
PLACES = {
    "jaipur": dict(
        name="Jaipur", airports="JAI (Jaipur International Airport)", flight_note="about 1 hour from Delhi by air, or 5 to 6 hours by road",
        stay=[("Old City", "heritage havelis a short walk from Hawa Mahal and the City Palace"),
              ("C-Scheme", "central, with cafes and easy taxis"),
              ("Civil Lines", "quiet and leafy, good for families")],
        weather="Cool and dry from October to March, around 10 to 27 C. Summers pass 40 C, so sightsee early.",
        days=["Amer Fort in the morning, then Jal Mahal and a late lunch of dal baati churma.",
              "City Palace, Jantar Mantar and Hawa Mahal, then an evening walk through Johari Bazaar.",
              "Nahargarh Fort for sunrise or sunset, then block printing in Sanganer.",
              "Anokhi Museum or a last market run before the flight."],
        budget=[("Flights (return)", 7000, 14000), ("Stay (3 nights)", 6000, 15000), ("Food", 3000, 6000), ("Local travel and entry tickets", 3000, 5000)]),
    "goa": dict(
        name="Goa", airports="GOI (Dabolim) and GOX (Manohar International, Mopa)", flight_note="about 2 hours 45 minutes non-stop from Delhi",
        stay=[("Baga and Calangute", "lively, close to beach shacks and nightlife"),
              ("Panjim", "the old Latin quarter of Fontainhas, quieter and walkable"),
              ("Palolem", "a calm crescent beach in the south")],
        weather="Dry and pleasant from November to February, around 22 to 32 C. The monsoon from June to September closes many beach shacks.",
        days=["Arrive, check in, then an evening walk at Baga and Calangute.",
              "Old Goa: the Basilica of Bom Jesus and Se Cathedral, then Fontainhas in Panjim.",
              "South Goa: Palolem beach and Cabo de Rama fort.",
              "Fort Aguada or Chapora Fort at sunrise, a market stop, then departure."],
        budget=[("Flights (return)", 9000, 20000), ("Stay (3 nights)", 7000, 16000), ("Food", 4000, 8000), ("Scooter, taxis and entry", 3000, 6000)]),
    "kerala": dict(
        name="Kerala backwaters", airports="COK (Cochin International Airport)", flight_note="the nearest major airport, about 1.5 hours by road from Alappuzha",
        stay=[("Alappuzha", "houseboats and homestays on Vembanad Lake"),
              ("Fort Kochi", "colonial lanes, galleries and seafood"),
              ("Kumarakom", "quiet lakeside resorts and bird life")],
        weather="Best from October to March, around 23 to 33 C. Heavy rain from June to August.",
        days=["Fort Kochi: Chinese fishing nets, Jew Town and a Kathakali evening.",
              "Drive to Alappuzha and board a houseboat for the backwater cruise and a sadya lunch.",
              "Kumarakom bird sanctuary and a village canoe ride.",
              "Spice market stop in Mattancherry, then departure from Kochi."],
        budget=[("Flights (return)", 8000, 18000), ("Houseboat and stay (3 nights)", 10000, 24000), ("Food", 3500, 7000), ("Local travel", 3000, 5000)]),
    "ladakh": dict(
        name="Ladakh", airports="IXL (Kushok Bakula Rimpochee Airport, Leh)", flight_note="about 1.5 hours from Delhi, with views of the Himalaya",
        stay=[("Leh town", "the best base, with guesthouses and good food"),
              ("Nubra Valley", "camps among dunes and apricot orchards"),
              ("Pangong Tso", "lakeside camps for one night")],
        weather="Open from May to September, around 5 to 25 C by day and freezing at night. Altitude is above 3,500 m, so rest on day one.",
        days=["Arrive in Leh and rest. Do not exert yourself on the first day.",
              "Leh Palace, Shanti Stupa and Thiksey Monastery.",
              "Drive over Khardung La to the Nubra Valley.",
              "Pangong Tso, then the return to Leh. Check the current permit rules before you travel."],
        budget=[("Flights (return)", 10000, 22000), ("Stay and camps (3 nights)", 6000, 14000), ("Food", 3000, 6000), ("Taxi hire and permits", 9000, 16000)]),
    "kyoto": dict(
        name="Kyoto", airports="KIX (Kansai International) and ITM (Osaka Itami)", flight_note="KIX is about 75 minutes from Kyoto by the Haruka express train",
        stay=[("Gion and Higashiyama", "traditional lanes, walkable to temples"),
              ("Kyoto Station area", "easy trains to everywhere"),
              ("Arashiyama", "quiet, near the bamboo grove and river")],
        weather="Spring cherry blossom from late March to early April and autumn colour in November are the peaks, around 8 to 25 C. Summer is hot and humid.",
        days=["Fushimi Inari at opening time, then Nishiki Market for lunch.",
              "Kiyomizu-dera, Sannenzaka lanes and an evening in Gion.",
              "Arashiyama bamboo grove, Tenryu-ji and Kinkaku-ji.",
              "A morning at Nijo Castle, then the train to the airport."],
        budget=[("Flights (return)", 45000, 80000), ("Stay (3 nights)", 25000, 50000), ("Food", 9000, 16000), ("Rail pass and entry", 6000, 11000)]),
    "santorini": dict(
        name="Santorini", airports="JTR (Santorini Thira Airport)", flight_note="no direct flights from India, usually one stop in Athens or a Gulf hub",
        stay=[("Oia", "the famous sunsets and the highest prices"),
              ("Fira", "central, with the most restaurants and buses"),
              ("Kamari", "black-sand beach and lower prices")],
        weather="May to October is warm and dry, around 20 to 30 C. Many places close from November to March.",
        days=["Arrive, then sunset at Oia, booked early.",
              "A caldera boat tour with a swim near the volcanic hot springs.",
              "Fira to Imerovigli on the cliff path, then wine tasting.",
              "Red Beach or Akrotiri, then departure."],
        budget=[("Flights (return)", 55000, 95000), ("Stay (3 nights)", 30000, 70000), ("Food", 12000, 22000), ("Local travel and tours", 8000, 15000)]),
    "bali": dict(
        name="Bali", airports="DPS (Ngurah Rai International Airport)", flight_note="about 7 hours from Delhi with one stop, shorter from Mumbai or Bengaluru",
        stay=[("Ubud", "rice terraces, yoga and the art scene"),
              ("Seminyak", "beach clubs and restaurants"),
              ("Uluwatu", "cliff-top temples and surf")],
        weather="The dry season from April to October is best, around 24 to 31 C. The wet season brings short heavy showers.",
        days=["Tegallalang rice terraces and a swing, then the Ubud art market.",
              "Tirta Empul temple in the morning and a cooking class.",
              "Move to Uluwatu and see the temple and a Kecak dance at sunset.",
              "Tanah Lot at low tide, then departure."],
        budget=[("Flights (return)", 30000, 55000), ("Stay (3 nights)", 8000, 22000), ("Food", 5000, 10000), ("Scooter, drivers and entry", 4000, 8000)]),
    "udaipur": dict(
        name="Udaipur", airports="UDR (Maharana Pratap Airport, Dabok)", flight_note="about 1 hour 20 minutes from Delhi or Mumbai",
        stay=[("Lake Pichola", "old-city havelis with lake views"),
              ("Fateh Sagar", "quieter, with sunset promenades"),
              ("Hiran Magri", "residential and calm")],
        weather="October to March is pleasant, around 10 to 28 C. Summers are hot and the lakes can run low.",
        days=["City Palace and the museum, then a sunset boat ride on Lake Pichola.",
              "Jagdish Temple, Saheliyon-ki-Bari and the old bazaars.",
              "Day trip to Kumbhalgarh Fort and Ranakpur temples.",
              "Monsoon Palace for the view, then departure."],
        budget=[("Flights (return)", 7000, 15000), ("Stay (3 nights)", 6000, 16000), ("Food", 3000, 6000), ("Local travel and entry", 2500, 4500)]),
}

ALIASES = {"backwaters": "kerala", "alleppey": "kerala", "alappuzha": "kerala", "leh": "ladakh", "pangong": "ladakh", "oia": "santorini"}

DEFAULT = "goa"


def pick_place(message: str, default: str = DEFAULT) -> tuple[str, bool]:
    """The demo destination for a request, and whether it was matched."""

    text = (message or "").lower()

    for key in PLACES:
        if re.search(rf"\b{key}\b", text):
            return key, True

    for alias, key in ALIASES.items():
        if re.search(rf"\b{alias}\b", text):
            return key, True

    return default, False


def _rs(n: int) -> str:
    return f"Rs {n:,}"


def build_demo_plan(message: str, thread_id: str | None = None) -> dict:
    """
    A response shaped like the real /api/travel payload.

    A follow-up arrives with the trip's thread id, so it keeps the same
    destination and the same thread, as the live planner does.
    """

    previous = thread_id[5:] if thread_id and thread_id.startswith("demo_") else None
    key, matched = pick_place(message, previous if previous in PLACES else DEFAULT)
    matched = matched or previous in PLACES
    p = PLACES[key]

    low = sum(b[1] for b in p["budget"])
    high = sum(b[2] for b in p["budget"])

    stays = "\n".join(f"- **{area}:** {why}" for area, why in p["stay"])
    days = "\n".join(f"{i}. **Day {i}:** {text}" for i, text in enumerate(p["days"], 1))
    rows = "\n".join(f"| {item} | {_rs(a)} to {_rs(b)} |" for item, a, b in p["budget"])

    note = "" if matched else (
        f" Your destination is not in the demo set, so this sample shows {p['name']} instead."
    )

    answer = f"""## Trip Summary
A sample plan for {p['name']}, written from your request: "{message.strip()[:160].rstrip(' .!?')}".{note}

## Flight Information
- Airports: {p['airports']}
- {p['flight_note'][0].upper() + p['flight_note'][1:]}.
- Fares move a lot with the season and how early you book. Live prices are not part of this sample.

## Hotel Suggestions
{stays}

## Weather Information
- {p['weather']}

## Day-by-Day Itinerary
{days}

## Estimated Budget
| Item | Estimate (2 people) |
|---|---|
{rows}
| **Total** | **about {_rs(low)} to {_rs(high)}** |

## Final Recommendations
This is a sample plan from demo mode. It uses general knowledge, not live flights, hotels or weather. Add a Gemini key to get a plan built from live data for your exact dates.
"""

    return {
        "success": True,
        "demo": True,
        "thread_id": thread_id or f"demo_{key}",
        "answer": answer,
        "flight_results": f"Airports: {p['airports']}",
        "hotel_results": stays,
        "weather_results": p["weather"],
        "itinerary": days,
        "llm_calls": 0,
        "destination": p["name"],
    }
