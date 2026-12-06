"""
Counted browser checks of the TravelBrain page.

Run it from the project root:

    uv run python scripts/browser_check.py

It starts two throwaway copies of the app on free ports, so nothing real is
touched: one with no Gemini key (the setup path) and one in demo mode (the
planning path, with sample plans). It drives Microsoft Edge when it is
installed and Playwright's Chromium otherwise (`playwright install chromium`).
"""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
QUERY = "Plan a 4 day trip to Jaipur from Delhi, two people, mid-range budget"
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(("PASS  " if ok else "FAIL  ") + name + (f"   [{detail}]" if detail and not ok else ""))


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_app(extra_env):
    port = free_port()
    tmp = tempfile.mkdtemp(prefix="travelbrain-browser-")
    env = {
        **os.environ,
        "GEMINI_API_KEY": "", "GOOGLE_API_KEY": "", "TRAVELBRAIN_DEMO": "",
        "TRAVELBRAIN_DB_PATH": str(Path(tmp) / "check.db"), "REDIS_URL": "",
        "RELOAD": "false", **extra_env,
    }
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app:app", "--port", str(port), "--log-level", "warning"],
        cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    base = f"http://127.0.0.1:{port}"

    for _ in range(60):
        try:
            urllib.request.urlopen(base + "/health", timeout=1)
            return proc, base
        except Exception:
            time.sleep(0.5)

    proc.kill()
    raise RuntimeError("the app did not start")


def launch(p):
    try:
        return p.chromium.launch(channel="msedge", headless=True)
    except Exception:
        return p.chromium.launch(headless=True)


def wait_plan(page, count=1):
    page.wait_for_function(f"document.querySelectorAll('#sections .plan-sec').length >= {count}", timeout=45000)


def main():
    nokey_proc, nokey = start_app({})
    demo_proc, demo = start_app({"TRAVELBRAIN_DEMO": "1", "TRAVELBRAIN_DEMO_DELAY": "1.5"})
    errors = []

    try:
        with sync_playwright() as p:
            browser = launch(p)

            # ------------------------------------------------ no key
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(nokey, wait_until="networkidle")

            check("Setup: status asks for a Gemini key", "Add a Gemini key" in page.inner_text("#statusText"))
            check("Setup: the composer explains what is missing", "Gemini key" in page.inner_text("#composerNote"))
            page.fill("#prompt", QUERY)
            page.click("#submit")
            page.wait_for_timeout(400)
            check("Setup: planning opens Settings instead of failing", page.evaluate("document.getElementById('settingsDialog').open"))
            check("Setup: the workspace stays closed", page.is_hidden("#workspace"))
            page.fill("#keyRows input", "not-a-real-key")
            page.click("#settingsSave")
            page.wait_for_selector("#keyError:not([hidden])", timeout=20000)
            check("Setup: a wrong key shows a clear error", len(page.inner_text("#keyError")) > 5)
            page.keyboard.press("Escape")
            check("Setup: Escape closes Settings", not page.evaluate("document.getElementById('settingsDialog').open"))
            ctx.close()

            # ------------------------------------------------ demo, desktop
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            posted = []
            page.on("request", lambda r: posted.append(json.loads(r.post_data)) if r.url.endswith("/api/travel") else None)
            page.goto(demo, wait_until="networkidle")

            check("Home: status says Demo mode", "Demo mode" in page.inner_text("#statusText"))
            check("Home: the headline is visible without scrolling", page.is_visible("#hero-title"))
            check("Home: hero photographs load", page.evaluate("[...document.querySelectorAll('.collage img')].every(i => i.complete && i.naturalWidth > 0)"))
            check("Home: no sideways scroll", not page.evaluate("document.documentElement.scrollWidth > innerWidth + 1"))

            page.keyboard.press("/")
            check("Home: the / key focuses the sentence box", page.evaluate("document.activeElement.id") == "prompt")

            page.evaluate("document.getElementById('places').scrollIntoView()")
            page.wait_for_timeout(900)
            check("Home: all eight destination photos load", page.evaluate("[...document.querySelectorAll('.place img')].filter(i => i.complete && i.naturalWidth > 0).length") == 8)
            page.click(".place.p-kyoto")
            check("Home: a destination fills in the sentence", "Kyoto" in page.input_value("#prompt"))
            page.fill("#prompt", "")

            page.click("#submit")
            page.wait_for_timeout(300)
            check("Home: an empty sentence does not start a plan", page.is_hidden("#workspace"))

            page.evaluate("window.scrollTo(0, 0)")
            page.click("#builderToggle")
            page.wait_for_timeout(90)
            early = page.evaluate("document.querySelector('.builder-clip').getBoundingClientRect().height")
            page.wait_for_timeout(700)
            late = page.evaluate("document.querySelector('.builder-clip').getBoundingClientRect().height")
            check("Builder: opens smoothly, growing over time", 0 <= early < late and late > 150, f"{early} then {late}")
            check("Builder: reachable once open", page.evaluate("!document.getElementById('builder').inert"))
            page.click("#builderApply")
            check("Builder: asks for a destination first", "destination" in page.inner_text("#toast").lower())
            page.fill("#fFrom", "Delhi")
            page.fill("#fTo", "Jaipur")
            page.fill("#fDays", "4")
            page.fill("#fPeople", "2")
            page.select_option("#fBudget", "mid-range")
            page.click("#interests .chip >> nth=0")
            page.click("#builderApply")
            sentence = page.input_value("#prompt")
            check("Builder: writes a full sentence", all(w in sentence for w in ("4 day", "Jaipur", "Delhi", "2 travellers", "mid-range", "food")), sentence)

            page.click("#submit")
            page.wait_for_selector("#workspace:not([hidden])", timeout=5000)
            check("Plan: the workspace opens", page.is_visible("#workspace"))
            check("Plan: a loading skeleton is shown", page.locator(".sk-block").count() >= 1)
            check("Plan: the progress rail has five agents", page.locator("#steps .step").count() == 5)
            check("Plan: the send buttons are locked while working", page.is_disabled("#followSubmit"))
            wait_plan(page)
            page.wait_for_timeout(1200)

            check("Result: seven sections", page.locator("#sections .plan-sec").count() == 7)
            check("Result: a section index with seven links", page.locator("#toc a").count() == 7)
            check("Result: the itinerary is a timeline of days", page.locator(".day").count() >= 3)
            check("Result: the budget has a bar and a table", page.locator(".budget-bar").count() == 1 and page.locator(".md table").count() == 1)
            check("Result: the page shows no credits or technology logos", not page.evaluate("/credit|wikimedia|kalyan|gpl/i.test(document.body.innerText) || !!document.querySelector('.stack, .logo')"))
            check("Result: a photograph of the destination is shown", page.evaluate("document.getElementById('tripHero').dataset.photo") == "on")
            check("Result: demo plans are labelled as samples", "sample plan" in page.inner_text(".demo-flag").lower())
            check("Result: the plan has no emoji or long dashes", not page.evaluate("/[\\u{1F300}-\\u{1FAFF}\\u2014\\u2013]/u.test(document.getElementById('sections').innerText)"))
            check("Result: the send buttons are free again", not page.is_disabled("#followSubmit"))

            with page.expect_download() as download:
                page.click("#downloadBtn")
            check("Result: Markdown download works", download.value.suggested_filename.endswith(".md"))

            page.fill("#followInput", "Make it cheaper")
            page.keyboard.press("Enter")
            page.wait_for_selector("#earlier:not([hidden])", timeout=30000)
            check("Follow-up: the same trip thread is reused", len(posted) == 2 and posted[0]["thread_id"] is None and bool(posted[1]["thread_id"]))
            check("Follow-up: the earlier plan is kept", page.locator("#earlierList .earlier-item").count() == 1)

            page.click("#tripsBtn")
            page.wait_for_timeout(300)
            check("Saved trips: the trip is listed", page.locator("#tripList .trip-item").count() == 1)
            page.click("#tripList .icon-btn")
            check("Saved trips: a trip can be deleted", page.locator("#tripList .empty").count() == 1)
            page.keyboard.press("Escape")

            page.go_back()
            page.wait_for_timeout(500)
            check("Navigation: the browser back button returns home", page.is_visible("#home") and page.is_hidden("#workspace"))

            before = page.evaluate("document.documentElement.dataset.theme")
            page.click("#themeBtn")
            after = page.evaluate("document.documentElement.dataset.theme")
            page.reload(wait_until="networkidle")
            check("Theme: the toggle switches and is remembered", before != after and page.evaluate("document.documentElement.dataset.theme") == after)

            # print layout
            page.fill("#prompt", QUERY)
            page.click("#submit")
            wait_plan(page)
            page.emulate_media(media="print")
            check("Print: the page chrome is hidden", page.evaluate("getComputedStyle(document.querySelector('.nav')).display") == "none")
            page.emulate_media(media="screen")

            # failure paths, simulated at the network layer
            page.click("#backHome")
            page.wait_for_timeout(500)
            page.route("**/api/travel", lambda route: route.abort())
            page.fill("#prompt", QUERY)
            page.click("#submit")
            page.wait_for_selector(".notice", timeout=10000)
            check("Failure: a network error is explained", "reach the server" in page.inner_text(".notice").lower())
            check("Failure: it offers Try again", "Try again" in page.inner_text(".notice"))
            page.unroute("**/api/travel")

            page.click("#backHome")
            page.wait_for_timeout(500)
            page.route("**/api/travel", lambda route: route.fulfill(
                status=429, content_type="application/json",
                body=json.dumps({"success": False, "error": "This demo has reached its hourly limit."})))
            page.fill("#prompt", QUERY)
            page.click("#submit")
            page.wait_for_selector(".notice", timeout=10000)
            check("Failure: the hourly limit message is shown", "hourly limit" in page.inner_text(".notice").lower())
            ctx.close()

            # ------------------------------------------------ phone
            phone = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
            page = phone.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(demo, wait_until="networkidle")
            check("Phone: no sideways scroll on the home page", not page.evaluate("document.documentElement.scrollWidth > innerWidth + 1"))
            page.fill("#prompt", QUERY)
            page.click("#submit")
            wait_plan(page)
            page.wait_for_timeout(800)
            check("Phone: no sideways scroll on a plan", not page.evaluate("document.documentElement.scrollWidth > innerWidth + 1"))
            check("Phone: the follow-up box is reachable", page.is_visible("#followInput"))
            phone.close()
            browser.close()

        check("No JavaScript errors on any page", not errors, str(errors))
    finally:
        for proc in (nokey_proc, demo_proc):
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except Exception:
                proc.kill()

    passed = sum(1 for _, ok in results if ok)
    print(f"\n{passed} of {len(results)} checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
