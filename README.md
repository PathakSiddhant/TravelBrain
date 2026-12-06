# TravelBrain

Write one sentence about a trip. Five agents check flights, hotels and weather, and a model writes a day-by-day plan with a budget.

> "Plan a 5 day trip to Jaipur from Delhi in January, two people, mid-range budget"

TravelBrain is a multi-agent travel planner built on LangGraph, Google Gemini and FastAPI. It started from the open-source project by [KalyanM45](https://github.com/KalyanM45/TravelBrain-Multi-Agent-AI-Travel-Planner) and has since moved to Gemini, a local SQLite database, keyless data sources and a new interface. It is released under the GPL-3.0 licence.

## What you need

One key. Everything else is optional.

| Key | Needed | What it is for | Where to get it |
|---|:---:|---|---|
| `GEMINI_API_KEY` | Yes | The model that writes the guidance and the plan | https://aistudio.google.com/apikey (free tier) |
| `TAVILY_API_KEY` | No | Hotel search through Tavily. Without it, hotels come from OpenStreetMap | https://tavily.com |
| `AVIATIONSTACK_API_KEY` | No | Airport and airline lists. Without it, the nearest airports come from an offline list | https://aviationstack.com |
| `OPENWEATHER_API_KEY` | No | Weather. Without it, weather comes from Open-Meteo | https://openweathermap.org/api |

With only the Gemini key the app uses free public sources: Wikipedia for coordinates, Open-Meteo for weather, OpenStreetMap for hotels and the `airportsdata` package for airports. There is no database to set up either. Trips are saved in a local SQLite file.

## Run it locally

You need Python 3.11 or newer and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/PathakSiddhant/TravelBrain.git
cd TravelBrain
uv sync
cp .env.example .env        # then put your GEMINI_API_KEY in .env
uv run python app.py
```

Open http://127.0.0.1:8000.

### Try it without any key

Set `TRAVELBRAIN_DEMO=1` in `.env`. While no Gemini key is set, the app answers with clearly labelled sample plans for eight destinations. It switches itself off as soon as a real key is present. It is also a safe fallback for a live demo if the network or the quota fails.

### The database

Trips live in `data/travelbrain.db`, created on first use. Move it with `TRAVELBRAIN_DB_PATH`. On a serverless host the file goes to `/tmp` and lasts as long as that instance.

## Put it on Vercel

The whole app, interface and API, runs as one Vercel project.

1. Push this repository to GitHub (already done if you are reading this there).
2. In Vercel choose **Add New, Project** and import the repository. Leave the build settings as they are. Vercel detects `app.py` as a FastAPI app.
3. Under **Environment Variables** add `GEMINI_API_KEY`. That is the only one you must add.
4. Deploy and open the URL.

Things worth knowing:

- Requests may take up to a minute. `vercel.json` allows up to 300 seconds, which the Hobby plan supports.
- Each visitor is limited to 8 plans an hour (`TRAVELBRAIN_RATE_LIMIT`) so a public link cannot use up your Gemini quota.
- Trips are kept per serverless instance, so a saved trip can disappear after a quiet period. The browser also keeps its own copy of recent trips.
- A key typed into the Settings dialog is held in one instance's memory, so on Vercel set the key as an environment variable instead.

## Run it in Docker

```bash
cp .env.example .env
docker compose up -d
```

Compose starts the app and an optional Redis cache, and keeps the SQLite file on a named volume.

## How it works

```
browser  ->  FastAPI  ->  LangGraph
                           flight agent  ->  hotel agent  ->  weather agent  ->  itinerary agent  ->  final agent
                              |                |                 |                    |                    |
                         airports           hotels            weather              Gemini               Gemini
                        (MCP or offline)  (Tavily or OSM)  (OpenWeather or Open-Meteo)
                           state is saved to SQLite after every agent
```

- The flight agent also works out the destination once, and the later agents read it from the shared state.
- If the hotel or weather source fails, the plan still completes and says the data was unavailable.
- Gemini tries a fallback model (`GEMINI_FALLBACK_MODELS`) when the first one is rate limited.
- A Gemini key typed in the page is checked with Google, kept only in server memory and never written to disk.

## Settings

All settings are environment variables. See `.env.example` for the full list.

| Variable | Default | Meaning |
|---|---|---|
| `GEMINI_MODEL` | `gemini-3.6-flash` | Main model |
| `GEMINI_FALLBACK_MODELS` | `gemini-3.5-flash-lite` | Comma-separated fallbacks |
| `TRAVELBRAIN_DB_PATH` | `data/travelbrain.db` | SQLite file |
| `TRAVELBRAIN_DEMO` | off | Sample plans when no key is set |
| `TRAVELBRAIN_RATE_LIMIT` | `8` | Plans per client per hour (0 turns it off) |
| `TRAVELBRAIN_MAX_MESSAGE` | `700` | Longest request in characters |

If you see a "model not found" error, Google has retired a model name. List what your key can use at `https://generativelanguage.googleapis.com/v1beta/models` and set `GEMINI_MODEL`.

## Tests

```bash
uv run pytest
```

The suite runs against a throwaway SQLite file and a fake Gemini model, so it needs no key and no network.

## Project layout

```
app.py              FastAPI app and routes
src/agents/         the five agents and their prompts
src/graph/          LangGraph workflow, state and runner
src/clients/        Gemini client, SQLite checkpointer, Redis cache
src/providers/      keyless sources: places, weather, hotels, airports
src/mcp_servers/    MCP servers used when their keys are set
src/demo.py         labelled sample plans
frontend/           page template, styles, scripts, fonts, photographs
tests/              pytest suite
```

## Credits

Photographs are from Wikimedia Commons under open licences, listed in [CREDITS.md](CREDITS.md). Icons are Phosphor (MIT). The typefaces are Newsreader and Geist (SIL Open Font License).

## Licence

GNU General Public License v3.0. See [LICENSE](LICENSE).
