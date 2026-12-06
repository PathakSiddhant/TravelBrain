# Design system

Scene: someone planning a trip on a laptop in the evening, or a presenter on a projector in a bright seminar hall. Light is the default theme. Dark ("night flight") is a full second theme, chosen by the system setting or the toggle.

## Colour (OKLCH)

Strategy: restrained. A cool, almost-white paper and a deep ink carry the page. One vermilion accent, the colour of an airline livery, is used for the single main action and small marks. Warmth comes from the photographs, not from a tinted background.

| Token | Light | Dark |
|---|---|---|
| `--bg` | `oklch(0.985 0.003 250)` | `oklch(0.17 0.02 255)` |
| `--surface` | `oklch(1 0 0)` | `oklch(0.21 0.022 255)` |
| `--surface-2` | `oklch(0.962 0.006 250)` | `oklch(0.25 0.024 255)` |
| `--ink` | `oklch(0.22 0.03 255)` | `oklch(0.95 0.008 250)` |
| `--ink-2` (body) | `oklch(0.38 0.025 255)` | `oklch(0.80 0.015 255)` |
| `--line` | `oklch(0.90 0.008 250)` | `oklch(0.32 0.02 255)` |
| `--accent` | `oklch(0.54 0.2 33)` | `oklch(0.74 0.16 45)` |
| `--on-accent` | `oklch(0.99 0 0)` | `oklch(0.2 0.03 40)` |

Body text on `--bg` is above 7:1. White text on the light accent is above 4.5:1.

## Type

- Display: Newsreader (variable, self-hosted). Editorial, because the page is a travel magazine that also works. Italic is used for one emphasised word per headline, with extra line-height for descenders.
- Interface and body: Geist (variable, self-hosted). Neutral, so the serif can carry the voice. The two sit on a contrast axis (serif and sans).
- Scale: 13, 15, 17, 20, 28, clamp(40, 6vw, 84). Body line length is capped at 62ch.

## Shape and space

One radius scale: 6px for controls, 14px for panels, 999px for pills. Spacing steps are 4, 8, 12, 16, 24, 32, 48, 80, 128. Cards are used only where a thing is a separate object (a trip, a hotel); everything else is grouped with space and a hairline.

## Motion

Ease-out-quart (`cubic-bezier(0.25, 1, 0.5, 1)`), 180ms for feedback, 320ms for panels, 700ms for the hero entrance. Only `transform` and `opacity` animate. Every animation has a `prefers-reduced-motion` fallback. Motion is used for three things: the hero entrance, scroll reveals that start from a visible default, and the agent progress rail.

## Layers

`--z-sticky: 20`, `--z-drawer: 40`, `--z-dialog: 60`, `--z-toast: 80`.

## Components

Composer (large sentence box with a trip-builder drawer), agent rail, photo mosaic, plan section (icon, serif heading, body), timeline of days, budget bar, trip card, settings dialog, toast, status pill, skeleton.

## Imagery

Wikimedia Commons photographs, 1800px WebP with a 720px twin for cards, credited in `CREDITS.md`. The destination hero on a result page is fetched from the Wikipedia REST API at run time. Icons are Phosphor (MIT), shipped as one SVG sprite. No emoji.
