import { $, $$, el, icon, toast, autosize, prefersReducedMotion } from "./dom.js";
import { getConfig, saveKey, resetKey, planTrip } from "./api.js";
import { destinationPhoto, loadImage } from "./photos.js";
import { loadTrips, saveTrip, removeTrip } from "./trips.js";
import { renderPlan, mdBlock, clean } from "./render.js";

const THEME_KEY = "travelbrain.theme";

const state = {
  config: null,
  threadId: null,
  busy: false,
  trip: null,      // { id, title, query, results: [{ query, at, data }] }
  lastRequest: null,
};

/* How long each agent is expected to take, as a share of the whole run. The
   server answers once at the end, so this is an estimate and not a live feed. */
const PHASES = [0.2, 0.18, 0.14, 0.24, 0.24];

/* ============================================================
   theme
   ============================================================ */

function setTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);

  try { localStorage.setItem(THEME_KEY, theme); } catch (error) { /* private mode */ }
}

$("#themeBtn").addEventListener("click", () => {
  setTheme(document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark");
});

/* ============================================================
   configuration and status
   ============================================================ */

function applyConfig(config) {
  state.config = config;

  const pill = $("#status");
  const text = $("#statusText");

  if (!config) {
    pill.dataset.state = "down";
    text.textContent = "Server unreachable";
  } else if (config.demo) {
    pill.dataset.state = "demo";
    text.textContent = "Demo mode";
  } else if (config.ready) {
    pill.dataset.state = "live";
    text.textContent = "Gemini connected";
  } else {
    pill.dataset.state = "setup";
    text.textContent = "Add a Gemini key";
  }

  updateComposerNote();

  if (!$("#settingsDialog").hidden && $("#settingsDialog").open) renderSettings();
}

async function refreshConfig() {
  try {
    applyConfig(await getConfig());
  } catch (error) {
    applyConfig(null);
  }
}

function updateComposerNote() {
  const note = $("#composerNote");
  note.textContent = "";

  const config = state.config;

  if (!config) {
    note.textContent = "The server is not answering. Start it again, then reload this page.";
  } else if (config.demo) {
    note.append("Demo mode: you will get a sample plan, not live data. ",
      el("button", { type: "button", onclick: openSettings, text: "Add a Gemini key" }), " for the real thing.");
  } else if (!config.ready) {
    note.append("Planning needs a Gemini key. ",
      el("button", { type: "button", onclick: openSettings, text: "Add one in Settings" }), ".");
  }
}

/* ============================================================
   settings dialog
   ============================================================ */

const settings = $("#settingsDialog");

function renderSettings() {
  const rows = $("#keyRows");
  rows.replaceChildren();

  const credentials = (state.config && state.config.credentials) || {};

  for (const [name, info] of Object.entries(credentials)) {
    const tone = info.source ? "ok" : "warn";
    const label = info.source === "env" ? "From server .env" : info.source === "session" ? "Set for this session" : "Not set";

    rows.append(el("div", { class: "key-row" },
      el("div", { class: "key-head" },
        el("label", { for: "key-" + name, text: info.label }),
        el("span", { class: "badge", "data-tone": tone, text: label })),
      el("p", { class: "key-hint", text: info.hint }),
      el("div", { class: "key-field" },
        el("input", {
          id: "key-" + name, type: "password", autocomplete: "off", spellcheck: "false",
          placeholder: info.configured ? "Leave blank to keep the current key" : info.placeholder,
          "data-cred": name,
        }),
        el("button", {
          class: "icon-btn", type: "button", "aria-label": "Show or hide the key",
          onclick: (event) => {
            const input = event.currentTarget.parentElement.querySelector("input");
            input.type = input.type === "password" ? "text" : "password";
          },
        }, icon("eye"))),
      el("p", { class: "key-error", id: "keyError", hidden: true, role: "alert" })));
  }

  const facts = $("#facts");
  facts.replaceChildren();

  const lines = [];

  if (state.config && state.config.demo) {
    lines.push(["info", "Demo mode is on, so plans are samples. It switches off by itself once a key is set."]);
  }

  lines.push(["database", "Your trips are saved on the machine that runs the app, and a copy of recent ones stays in this browser."]);

  for (const [name, text] of lines) facts.append(el("li", {}, icon(name), el("span", { text })));
}

function openSettings() {
  renderSettings();

  if (!settings.open) settings.showModal();
}

$("#settingsBtn").addEventListener("click", openSettings);
$("#status").addEventListener("click", openSettings);
$("#footerSettings").addEventListener("click", openSettings);
$("#settingsClose").addEventListener("click", () => settings.close());

$("#settingsSave").addEventListener("click", async () => {
  const input = $("#keyRows input");
  const error = $("#keyError");
  const value = input ? input.value.trim() : "";

  if (!value) {
    if (error) { error.textContent = "Paste a key first."; error.hidden = false; }
    return;
  }

  const button = $("#settingsSave");
  button.disabled = true;
  if (error) error.hidden = true;

  try {
    const { ok, data } = await saveKey(value);

    if (!ok || data.success === false) {
      const detail = (data.errors && data.errors.gemini_api_key) || data.error || "That key was not accepted.";
      error.textContent = detail;
      error.hidden = false;
      return;
    }

    applyConfig(data);
    settings.close();
    toast("Gemini key connected.");
  } catch (failure) {
    error.textContent = "Could not reach the server.";
    error.hidden = false;
  } finally {
    button.disabled = false;
  }
});

$("#settingsReset").addEventListener("click", async () => {
  try {
    applyConfig(await resetKey());
    toast("Session key cleared. Using the server .env.");
  } catch (error) {
    toast("Could not reach the server.");
  }
});

/* ============================================================
   views
   ============================================================ */

function setView(view) {
  const apply = () => {
    document.body.dataset.view = view;
    $("#home").hidden = view !== "home";
    $("#workspace").hidden = view !== "workspace";
    window.scrollTo(0, 0);
  };

  if (document.startViewTransition && !prefersReducedMotion()) document.startViewTransition(apply);
  else apply();
}

function enterWorkspace() {
  if (document.body.dataset.view === "workspace") return;

  history.pushState({ view: "workspace" }, "", "#trip");
  setView("workspace");
}

function goHome() {
  stopProgress();
  setView("home");
  $("#prompt").focus({ preventScroll: true });
}

window.addEventListener("popstate", () => { if (!state.busy) goHome(); else setView("home"); });

$("#backHome").addEventListener("click", () => {
  if (history.state && history.state.view === "workspace") history.back();
  else goHome();
});

$("#brand").addEventListener("click", (event) => {
  if (document.body.dataset.view === "workspace") {
    event.preventDefault();
    $("#backHome").click();
  }
});

/* ============================================================
   composer and trip builder
   ============================================================ */

const prompt = $("#prompt");

prompt.addEventListener("input", () => autosize(prompt));
prompt.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    $("#composer").requestSubmit();
  }
});

$("#composer").addEventListener("submit", (event) => {
  event.preventDefault();
  startPlan(prompt.value);
});

/* The builder opens by animating its height (see .builder-wrap in components.css). */
$("#builderToggle").addEventListener("click", () => {
  const toggle = $("#builderToggle");
  const wrap = $("#builder");
  const open = wrap.dataset.open !== "true";

  wrap.dataset.open = String(open);
  wrap.inert = !open;
  toggle.setAttribute("aria-expanded", String(open));

  if (open) {
    // Wait for the panel to finish opening, then move focus and keep it on screen.
    setTimeout(() => {
      $("#fTo").focus({ preventScroll: true });
      $("#composer").scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "nearest" });
    }, prefersReducedMotion() ? 0 : 380);
  }
});

function interests() {
  return $$("input[name=interest]:checked").map((box) => box.value);
}

$("#builderApply").addEventListener("click", () => {
  const to = $("#fTo").value.trim();

  if (!to) {
    $("#fTo").focus();
    toast("Add a destination first.");
    return;
  }

  const days = $("#fDays").value.trim();
  const from = $("#fFrom").value.trim();
  const people = $("#fPeople").value.trim();
  const budget = $("#fBudget").value;
  const date = $("#fDate").value;
  const picks = interests();

  let sentence = "A " + (days ? days + " day " : "") + "trip to " + to;

  if (from) sentence += " from " + from;

  if (date) {
    const when = new Date(date + "T00:00:00");

    if (!isNaN(when)) sentence += ", leaving on " + when.toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" });
  }

  if (people) sentence += ", for " + people + (people === "1" ? " traveller" : " travellers");
  if (budget) sentence += ", " + budget + " budget";
  if (picks.length) sentence += ", interested in " + picks.join(", ");

  prompt.value = sentence + ".";
  autosize(prompt);
  prompt.focus();
});

$("#builderClear").addEventListener("click", () => {
  ["fFrom", "fTo", "fDate", "fDays", "fPeople"].forEach((id) => { $("#" + id).value = ""; });
  $("#fBudget").value = "";
  $$("input[name=interest]").forEach((box) => { box.checked = false; });
});

/* destination gallery fills the sentence, it does not send it */
$$(".place").forEach((button) => {
  button.addEventListener("click", () => {
    prompt.value = "Plan a 4 day trip to " + button.dataset.place + ", mid-range budget";
    autosize(prompt);
    $("#composer").scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "center" });
    prompt.focus({ preventScroll: true });
  });
});

/* ============================================================
   progress rail
   ============================================================ */

let progressTimer = null;
let progressStart = 0;

function setSteps(activeIndex, allDone = false) {
  $$("#steps .step").forEach((step, index) => {
    step.dataset.state = allDone || index < activeIndex ? "done" : index === activeIndex ? "run" : "todo";
  });
}

function startProgress() {
  stopProgress();

  const expected = state.config && state.config.demo ? 4500 : 45000;
  progressStart = Date.now();

  const tick = () => {
    const elapsed = Date.now() - progressStart;
    const ratio = Math.min(elapsed / expected, 0.97);
    let edge = 0;
    let index = PHASES.length - 1;

    for (let i = 0; i < PHASES.length; i++) {
      edge += PHASES[i];
      if (ratio < edge) { index = i; break; }
    }

    setSteps(index);
    $("#railTime").textContent = "Working for " + Math.floor(elapsed / 1000) + " seconds";
  };

  tick();
  progressTimer = setInterval(tick, 400);
}

function stopProgress(doneMessage) {
  clearInterval(progressTimer);
  progressTimer = null;

  if (doneMessage) {
    setSteps(0, true);
    $("#railTime").textContent = doneMessage;
  } else {
    setSteps(-1);
    $("#railTime").textContent = "";
  }
}

/* ============================================================
   planning
   ============================================================ */

function skeleton() {
  const block = () => el("div", { class: "sk-block" },
    el("div", { class: "sk sk-title" }),
    el("div", { class: "sk sk-line", style: "width:92%" }),
    el("div", { class: "sk sk-line", style: "width:84%" }),
    el("div", { class: "sk sk-line", style: "width:66%" }));

  return [block(), block(), block()];
}

function setStageBusy(busy) {
  state.busy = busy;
  $("#sections").setAttribute("aria-busy", String(busy));
  $("#submit").disabled = busy;
  $("#followSubmit").disabled = busy;
}

function guessDestination(query) {
  const match = /\b(?:to|in|visit|visiting)\s+([A-Z][\w'-]*(?:\s+[A-Z][\w'-]*)*)/.exec(query || "");

  return match ? match[1] : "";
}

async function startPlan(raw, { follow = false } = {}) {
  const message = String(raw || "").trim();

  if (state.busy) return;

  if (!message) {
    toast("Describe your trip first.");
    return;
  }

  if (!state.config || !state.config.ready) {
    openSettings();
    return;
  }

  state.lastRequest = { message, follow };

  if (!follow) {
    state.threadId = null;
    state.trip = { id: null, title: "", query: message, results: [] };
  }

  enterWorkspace();
  setStageBusy(true);
  $("#railQuery").textContent = state.trip ? state.trip.query : message;
  $("#toc").hidden = true;
  $("#actions").hidden = true;

  if (!follow) {
    $("#tripName").textContent = guessDestination(message) || "Your trip";
    $("#tripHero").dataset.photo = "off";
    $("#tripImg").hidden = true;
    $("#earlier").hidden = true;
  }

  $("#sections").replaceChildren(...skeleton());
  startProgress();

  try {
    const data = await planTrip(message, state.threadId);
    const seconds = Math.max(1, Math.round((Date.now() - progressStart) / 1000));

    stopProgress("Done in " + seconds + " seconds");

    state.threadId = data.thread_id || state.threadId;
    state.trip.id = state.threadId;
    state.trip.title = data.destination || state.trip.title || guessDestination(state.trip.query);
    state.trip.results.push({ query: message, at: Date.now(), data });

    saveTrip(state.trip);
    renderTrip({ withPhoto: !follow });
  } catch (error) {
    stopProgress();
    renderFailure(error);
  } finally {
    setStageBusy(false);
  }
}

function renderFailure(error) {
  let title = "The planner could not finish";
  let tone = "danger";
  const actions = [];

  if (error.network) {
    title = "Could not reach the server";
  } else if (error.status === 428) {
    title = "A Gemini key is needed";
    actions.push(el("button", { class: "btn btn-primary btn-sm", type: "button", onclick: openSettings, text: "Open settings" }));
  } else if (error.status === 429) {
    title = "The hourly limit was reached";
  } else if (error.status === 413) {
    title = "That request is too long";
  }

  actions.push(el("button", {
    class: "btn btn-ghost btn-sm", type: "button", text: "Try again",
    onclick: () => state.lastRequest && startPlan(state.lastRequest.message, { follow: state.lastRequest.follow }),
  }));
  actions.push(el("button", { class: "btn btn-quiet btn-sm", type: "button", text: "Back to search", onclick: () => $("#backHome").click() }));

  $("#tripName").textContent = "Something went wrong";
  $("#sections").replaceChildren(el("div", { class: "notice", "data-tone": tone, role: "alert" },
    icon("warning", "i-lead"),
    el("h2", { text: title }),
    el("p", { text: error.message }),
    el("div", { class: "row" }, actions)));
}

/* ============================================================
   showing a plan
   ============================================================ */

function renderTrip({ withPhoto }) {
  const results = state.trip.results;
  const latest = results[results.length - 1];
  const title = state.trip.title || "Your trip";

  $("#tripName").textContent = title;
  $("#tripMeta").textContent = "";
  $("#railQuery").textContent = state.trip.query;

  const { nodes, toc } = renderPlan(latest.data.answer, "sec");
  const sections = $("#sections");

  sections.replaceChildren();

  if (latest.data.demo) {
    sections.append(el("p", { class: "demo-flag" }, icon("info"),
      "Demo mode: this is a sample plan from general knowledge, not live data."));
  }

  sections.append(...nodes);

  // buttons and table of contents
  const tocNav = $("#toc");
  tocNav.replaceChildren(...toc.map((item) => el("a", { href: "#" + item.id, text: item.title })));
  tocNav.hidden = toc.length < 3;
  $("#actions").hidden = false;
  watchSections();

  // earlier plans in this trip
  const earlier = $("#earlier");
  const list = $("#earlierList");

  list.replaceChildren();

  results.slice(0, -1).reverse().forEach((result) => {
    list.append(el("div", { class: "earlier-item" },
      el("p", { text: "You asked: " + result.query }),
      mdBlock(clean(result.data.answer))));
  });
  earlier.hidden = results.length < 2;

  if (withPhoto) showPhoto(title);
}

async function showPhoto(name) {
  const hero = $("#tripHero");
  const image = $("#tripImg");
  const photo = await destinationPhoto(name);

  if (!photo || $("#tripName").textContent !== name) return;

  const source = await loadImage([photo.src, photo.fallback]);

  if (!source || $("#tripName").textContent !== name) return;

  image.src = source;
  image.alt = "A photograph of " + name;
  image.hidden = false;
  hero.dataset.photo = "on";
}

let observer = null;

function watchSections() {
  if (observer) observer.disconnect();

  const links = $$("#toc a");

  if (!links.length || !("IntersectionObserver" in window)) return;

  observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;

      links.forEach((link) => link.removeAttribute("aria-current"));
      const active = links.find((link) => link.getAttribute("href") === "#" + entry.target.id);

      if (active) active.setAttribute("aria-current", "true");
    });
  }, { rootMargin: "-25% 0px -65% 0px" });

  links.forEach((link) => {
    const section = document.getElementById(link.getAttribute("href").slice(1));

    if (section) observer.observe(section);
  });
}

/* ============================================================
   follow-up, copy, download, print
   ============================================================ */

const follow = $("#followInput");

follow.addEventListener("input", () => autosize(follow));
follow.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    $("#followForm").requestSubmit();
  }
});

$("#followForm").addEventListener("submit", (event) => {
  event.preventDefault();

  const text = follow.value.trim();

  if (!text) return;

  follow.value = "";
  autosize(follow);
  startPlan(text, { follow: true });
});

function planText() {
  const latest = state.trip && state.trip.results[state.trip.results.length - 1];

  if (!latest) return "";

  return "# " + (state.trip.title || "Trip plan") + "\n\n_" + latest.query + "_\n\n" + clean(latest.data.answer);
}

$("#copyBtn").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(planText());
    toast("Plan copied to the clipboard.");
  } catch (error) {
    toast("The browser blocked copying.");
  }
});

$("#downloadBtn").addEventListener("click", () => {
  const url = URL.createObjectURL(new Blob([planText()], { type: "text/markdown;charset=utf-8" }));
  const link = el("a", { href: url, download: "travelbrain-plan.md" });

  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

$("#printBtn").addEventListener("click", () => window.print());

/* ============================================================
   saved trips
   ============================================================ */

const tripsDialog = $("#tripsDialog");

function renderTripList() {
  const list = $("#tripList");
  const trips = loadTrips();

  list.replaceChildren();

  if (!trips.length) {
    list.append(el("div", { class: "empty" },
      el("strong", { text: "No saved trips yet" }),
      el("p", { text: "Plan a trip and it will appear here, so you can come back to it." })));
    return;
  }

  trips.forEach((trip) => {
    list.append(el("div", { class: "trip-item" },
      el("button", { class: "trip-open", type: "button", onclick: () => openTrip(trip) },
        el("strong", { text: trip.title || "Trip" }),
        el("span", { text: trip.query })),
      el("button", {
        class: "icon-btn", type: "button", "aria-label": "Delete this trip",
        onclick: () => { removeTrip(trip.id); renderTripList(); },
      }, icon("trash"))));
  });
}

function openTrip(trip) {
  tripsDialog.close();

  state.trip = trip;
  state.threadId = trip.id;
  state.lastRequest = null;

  enterWorkspace();
  stopProgress("Saved trip");
  renderTrip({ withPhoto: true });
}

$("#tripsBtn").addEventListener("click", () => {
  renderTripList();
  tripsDialog.showModal();
});
$("#tripsClose").addEventListener("click", () => tripsDialog.close());

/* a click on the dialog backdrop closes it */
[settings, tripsDialog].forEach((dialog) => {
  dialog.addEventListener("click", (event) => { if (event.target === dialog) dialog.close(); });
});

/* ============================================================
   keyboard and start-up
   ============================================================ */

document.addEventListener("keydown", (event) => {
  const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement && document.activeElement.tagName);

  if (event.key === "/" && !typing && document.body.dataset.view === "home") {
    event.preventDefault();
    prompt.focus();
  }
});

refreshConfig();
