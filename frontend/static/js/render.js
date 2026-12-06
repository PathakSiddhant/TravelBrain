/*
  Turns the agents' Markdown answer into a structured page.

  The final agent is asked for seven named sections, so the answer is split on
  its headings and each section gets its own layout. Anything that does not
  parse cleanly falls back to plain rendered Markdown, so a model that words
  things differently still produces a readable page.
*/

import { el, icon } from "./dom.js";

const KINDS = [
  { kind: "summary", test: /summary|overview/i, icon: "note-pencil" },
  { kind: "flights", test: /flight|airfare|getting there/i, icon: "airplane-takeoff" },
  { kind: "hotels", test: /hotel|stay|accommodation|lodging/i, icon: "bed" },
  { kind: "weather", test: /weather|climate/i, icon: "cloud-sun" },
  { kind: "itinerary", test: /itinerary|day-by-day|schedule/i, icon: "map-trifold" },
  { kind: "budget", test: /budget|cost|price/i, icon: "coins" },
  { kind: "tips", test: /recommend|tips|advice|final/i, icon: "lightbulb" },
];

/* The interface carries no emoji, so drop any the model adds, and keep long dashes out of the text. */
export function clean(text) {
  return String(text || "")
    .replace(/[\p{Extended_Pictographic}️‍]/gu, "")
    .replace(/[ \t]*[—–][ \t]*/g, " - ")
    .replace(/[ \t]{2,}/g, " ");
}

function kindOf(title) {
  return KINDS.find((entry) => entry.test.test(title)) || null;
}

function tidyTitle(raw) {
  return clean(raw)
    .replace(/^\s*\d+[.)]\s*/, "")
    .replace(/[*_`#]/g, "")
    .replace(/:\s*$/, "")
    .trim();
}

const HEADING = /^\s{0,3}(#{1,4})\s+(.*?)\s*#*\s*$/;
const BOLD_LINE = /^\s*(?:\d+[.)]\s*)?(?:\*\*|__)(.+?)(?:\*\*|__):?\s*$/;

export function parseSections(markdown) {
  const lines = String(markdown || "").replace(/\r\n?/g, "\n").split("\n");
  const sections = [];
  let current = null;
  let preface = [];

  const open = (title, level) => {
    current = { title: tidyTitle(title), level, lines: [] };
    sections.push(current);
  };

  for (const line of lines) {
    const heading = line.match(HEADING);
    const bold = !heading && line.match(BOLD_LINE);

    if (heading) {
      const title = tidyTitle(heading[2]);

      // A lone top-level title above the sections names the plan, it is not a section.
      if (heading[1].length === 1 && !kindOf(title) && !sections.length) continue;

      open(heading[2], heading[1].length);
      continue;
    }

    if (bold && kindOf(tidyTitle(bold[1]))) {
      open(bold[1], 2);
      continue;
    }

    if (current) current.lines.push(line);
    else preface.push(line);
  }

  const out = sections
    .map((section) => ({
      title: section.title,
      meta: kindOf(section.title),
      body: clean(section.lines.join("\n")).trim(),
    }))
    .filter((section) => section.body || section.title);

  const lead = clean(preface.join("\n")).trim();

  if (lead) out.unshift({ title: "", meta: null, body: lead, lead: true });

  return out;
}

/* ---------- itinerary ---------- */

const DAY = /^\s{0,3}(?:[-*+]\s+|\d+[.)]\s+|#{1,6}\s+)?(?:\*\*|__)?\s*Day\s+(\d+)\b\s*(?:\(([^)]*)\))?\s*(?:\*\*|__)?\s*[:.\-]?\s*(?:\*\*|__)?\s*(.*)$/i;

export function parseDays(body) {
  const days = [];
  const before = [];
  let current = null;

  for (const line of body.split("\n")) {
    const match = line.match(DAY);

    if (match) {
      current = {
        n: Number(match[1]),
        note: (match[2] || "").trim(),
        head: match[3].replace(/(\*\*|__)\s*$/, "").trim(),
        lines: [],
      };
      days.push(current);
    } else if (current) {
      current.lines.push(line);
    } else {
      before.push(line);
    }
  }

  return { days, before: before.join("\n").trim() };
}

function renderItinerary(body) {
  const { days, before } = parseDays(body);

  if (days.length < 2) return mdBlock(body);

  const wrap = el("div");

  if (before) wrap.append(mdBlock(before));

  const list = el("ol", { class: "days" });

  for (const day of days) {
    const rest = day.lines.join("\n").trim();
    const content = el("div", { class: "day-body" });

    if (day.head && rest) {
      content.append(el("p", { class: "day-head", text: day.head }), mdBlock(rest));
    } else if (day.head) {
      content.append(mdBlock(day.head));
    } else if (rest) {
      content.append(mdBlock(rest));
    }

    list.append(el("li", { class: "day" },
      el("div", { class: "day-n" }, el("strong", { text: "Day " + day.n }), day.note ? el("span", { text: day.note }) : null),
      content));
  }

  wrap.append(list);

  return wrap;
}

/* ---------- budget ---------- */

const NUMBER = /(\d[\d,]*(?:\.\d+)?)/;

export function parseBudget(body) {
  const items = [];

  for (const line of body.split("\n")) {
    if (!line.includes("|") || /^\s*\|?\s*:?-{2,}/.test(line)) continue;

    const cells = line.trim().replace(/^\||\|$/g, "").split("|").map((cell) => cell.trim());

    if (cells.length < 2) continue;

    const label = cells[0].replace(/[*_]/g, "");
    const match = cells[1].match(NUMBER);

    if (!match || /total/i.test(label) || /^item$/i.test(label)) continue;

    const value = Number(match[1].replace(/,/g, ""));

    if (value > 0) items.push({ label, value });
  }

  return items;
}

function renderBudget(body) {
  const items = parseBudget(body);
  const wrap = el("div");

  if (items.length >= 2) {
    const sum = items.reduce((total, item) => total + item.value, 0);
    const shade = (index) => "color-mix(in oklch, var(--accent) " + Math.max(30, 100 - index * 24) + "%, transparent)";

    const bar = el("div", { class: "budget-bar", role: "img", "aria-label": "Share of the budget by item" });
    const key = el("ul", { class: "budget-key" });

    items.forEach((item, index) => {
      const share = (item.value / sum) * 100;

      bar.append(el("i", { style: "width:" + share.toFixed(1) + "%;background:" + shade(index), title: item.label }));
      key.append(el("li", {}, el("i", { style: "background:" + shade(index) }), item.label + " " + Math.round(share) + "%"));
    });

    wrap.append(bar, key);
  }

  wrap.append(mdBlock(body));

  return wrap;
}

/* ---------- sections ---------- */

export function mdBlock(markdown) {
  return el("div", { class: "md", html: window.MD.render(markdown) });
}

function renderBody(section) {
  switch (section.meta && section.meta.kind) {
    case "itinerary": return renderItinerary(section.body);
    case "budget": return renderBudget(section.body);
    default: return mdBlock(section.body);
  }
}

/* Returns { nodes, toc } for one answer. */
export function renderPlan(answer, prefix = "sec") {
  const sections = parseSections(answer);
  const nodes = [];
  const toc = [];

  // Nothing parsed into sections: show the whole answer as Markdown.
  if (!sections.some((section) => section.title)) {
    nodes.push(el("section", { class: "plan-sec" }, mdBlock(clean(answer))));
    return { nodes, toc };
  }

  sections.forEach((section, index) => {
    if (section.lead) {
      nodes.push(el("section", { class: "plan-sec sec-summary" }, mdBlock(section.body)));
      return;
    }

    const id = prefix + "-" + index;
    const kind = section.meta ? section.meta.kind : "other";

    nodes.push(el("section", { class: "plan-sec sec-" + kind, id },
      el("div", { class: "sec-head" },
        el("span", { class: "sec-ico" }, icon(section.meta ? section.meta.icon : "file-text")),
        el("h2", { text: section.title })),
      renderBody(section)));

    toc.push({ id, title: section.title });
  });

  return { nodes, toc };
}
