# Product

## What it is

TravelBrain turns one sentence about a trip into a complete plan: flights, hotels, weather, a day-by-day itinerary and a budget. Five specialist agents do the research in turn, Google Gemini writes the guidance, and the finished plan is saved in a local SQLite file.

## Who it is for

- Travellers who would otherwise open six tabs and a notes app to plan a trip.
- The audience at a college project demo, watching on a projector in a bright room, who must understand what it does in under ten seconds.

## Register

Brand. The page has to earn trust and attention the way a good travel magazine does, and it also has to be a working tool. Design is part of the product here, so distinctiveness matters, but the planner itself must stay calm and legible.

## Brand voice

Plain, specific and a little dry. It names real places and real steps. It never says "unlock", "seamless" or "elevate", and it does not pretend a sample is live data.

## Anti-references

- The purple-gradient AI chat clone.
- A centred hero over a dark mesh with three identical feature cards.
- Emoji used as icons.
- Stock-photo travel sites with a pop-up on every click.

## Principles

1. The sentence is the interface. The first thing on the page is the box where the trip is described.
2. Real photographs, real places. No illustrations of people, no emoji, no decorative blobs.
3. Show the work. While the agents run, the person sees which agent is working. When it is done, every claim has its own section.
4. Honest about data. Demo mode, missing data sources and estimated prices are labelled in the interface.
5. Works on a laptop, a phone and a projector, in light and dark.

## Constraints

- Plain HTML, CSS and JavaScript served by FastAPI. No build step, so it deploys to Vercel as it is.
- One accent colour. One corner-radius scale. No em dashes anywhere in the copy.
- Photographs come from Wikimedia Commons under open licences and are credited in `CREDITS.md`.
