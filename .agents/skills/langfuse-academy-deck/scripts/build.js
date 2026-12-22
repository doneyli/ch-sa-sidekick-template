// Langfuse Foundations deck builder (part of the langfuse-academy-deck skill).
//
// One content file per language in the deck folder (deck.json for English, deck.es.json for
// Spanish) renders to outputs that stay in sync. English builds by default; --lang es builds the
// Spanish edition instead, --lang en,es both. For each language, suffix "" (en) or "-es", dated
// by meta.date in the content file:
//   <date>-langfuse-foundations-deck{-es}-light.html   HTML deck locked to the light theme
//   <date>-langfuse-foundations-deck{-es}-dark.html    HTML deck locked to the dark theme
//   <date>-langfuse-foundations-deck{-es}-light.pptx   PowerPoint, light, the source for a Google Slides copy
//   <date>-langfuse-foundations-deck{-es}-dark.pptx    PowerPoint, dark, the source for a Google Slides copy
// The PDFs come from qa_render.sh, which prints the light HTML. Outputs from an older meta.date are
// removed so the folder only ever holds one dated set, and so is the older single, unthemed .pptx.
//
// Run through scripts/build.sh, which supplies pptxgenjs:
//   .claude/skills/langfuse-academy-deck/scripts/build.sh <deck folder> [--html-only] [--lang en|es|en,es] [--presenter "Name · Role"]

const fs = require("fs");
const path = require("path");

const argDir = process.argv.indexOf("--dir");
if (argDir < 0) { console.error("usage: node build.js --dir <deck folder> [--html-only] [--lang en|es|en,es] [--presenter \"Name · Role\"]"); process.exit(2); }
const HERE = path.resolve(process.argv[argDir + 1]);
const BRAND_DIR = path.join(__dirname, "..", "assets", "brand");
const LANGS = {
  en: { file: "deck.json", suffix: "" },
  es: { file: "deck.es.json", suffix: "-es" },
};
// Interface strings the content files don't carry.
const STRINGS = {
  en: {
    goDeeper: "Go deeper", deepDive: "Deep dive", speakerNotes: "Speaker notes", core: "Core", example: "Example",
    obsTypes: "Observation types", goodFor: "Good for", limit: "Limit", slide: "Slide", required: "Required",
    prev: "Previous slide", next: "Next slide", corePath: "Core path", notes: "Notes", controls: "Slide controls",
    coreTitle: "Skip deep-dive slides (C)", notesTitle: "Show speaker notes (N)",
    hint: "Arrow keys move · N notes · C core path · Print for PDF",
    flagRow: "conversation_8f2a · turn 2", flag: "thumbs down", deploy: "DEPLOY",
    loopAll: "The AI Engineering Loop: Trace, Monitor, Build datasets, Experiment, Evaluate, then deploy and repeat",
    loopStep: (st) => `The AI Engineering Loop, ${st} step`,
    sections: { opening: "Opening", examples: "Examples", close: "Close", reference: "Reference" },
  },
  es: {
    goDeeper: "Más detalle (en inglés)", deepDive: "Deep dive", speakerNotes: "Notas del presentador", core: "Esencial", example: "Ejemplo",
    obsTypes: "Tipos de observation", goodFor: "Ideal para", limit: "Límite", slide: "Slide", required: "Obligatorio",
    prev: "Slide anterior", next: "Slide siguiente", corePath: "Ruta esencial", notes: "Notas", controls: "Controles de la presentación",
    coreTitle: "Saltar las slides de deep dive (C)", notesTitle: "Mostrar notas del presentador (N)",
    hint: "Flechas para avanzar · N notas · C ruta esencial · Imprimir para PDF",
    flagRow: "conversation_8f2a · turn 2", flag: "thumbs down", deploy: "DEPLOY",
    loopAll: "El AI Engineering Loop: Trace, Monitor, Build datasets, Experiment, Evaluate, luego deploy y repetir",
    loopStep: (st) => `El AI Engineering Loop, paso ${st}`,
    sections: { opening: "Apertura", examples: "Casos", close: "Cierre", reference: "Referencia" },
  },
};
let LANG = "en";
let deck = null;
let UI = STRINGS.en;
// meta.stem in the content file renames the outputs, for a customer deck built from the same layouts.
const DEFAULT_STEM = "langfuse-foundations-deck";
let STEM = DEFAULT_STEM;
const outputRe = (stem) => new RegExp(`^(\\d{4}-\\d{2}-\\d{2})-${stem}(-es)?(-light|-dark)?\\.(html|pptx|pdf)$`);
const STAGE_KEYS = ["trace", "monitor", "datasets", "experiment", "evaluate"];

// ---------------------------------------------------------------- shared helpers

const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
// `code` spans in deck.json become <code> in HTML and mono runs in PPTX.
const inline = (s) => esc(s).split("`").map((p, i) => (i % 2 ? `<code>${p}</code>` : p)).join("");
const stageLabel = (k) => deck.stages[k] || "";
const slideNo = (id) => deck.slides.findIndex((s) => s.id === id) + 1;

// ---------------------------------------------------------------- HTML

// The loop drawn the way the Academy draws it: five cards in a row, ONLINE/OFFLINE tags,
// and a highlighted DEPLOY line returning from Evaluate to Trace. Drawing space is 1000 x 290.
const LOOP = { cw: 172, gap: 35, y: 20, h: 168 };
const cardX = (i) => i * (LOOP.cw + LOOP.gap);
// Wrap a tag list onto lines of at most max characters. Tags joined with " · " lose the dot at a line break.
// Tags joined with ", " keep the comma at the end of the line, as a wrapped sentence would.
function packTags(str, max = 22, sep = " · ") {
  const comma = sep === ", ";
  const lines = [];
  for (const part of str.split(sep)) {
    const last = lines[lines.length - 1];
    if (last && (last + sep + part).length <= max - (comma ? 1 : 0)) lines[lines.length - 1] = last + sep + part;
    else lines.push(part);
  }
  return comma ? lines.map((l, i) => (i < lines.length - 1 ? l + "," : l)) : lines;
}
// The loop tiles' tags: comma-separated, as the Academy's diagram joins them, or with the older middle dot.
const tileTags = (tags) => packTags(tags, 22, tags.includes(" · ") ? " · " : ", ");

// The return lines under the loop row, in the loop's drawing units: each runs from the bottom of one card (x1) down
// to y, back to an earlier card (x2), and up into it, with a label (lw wide) on the run.
//
// A content file with no loopReturns gets the single DEPLOY line the loop has always had. loopReturns lists the
// lines to draw as { from, to, label } with stage keys, mirroring RETURN_PATHS in the Academy's LoopDiagram.tsx.
// As there, a line that spans another runs deeper, and where two lines meet a card they sit either side of its
// centre so they never share a stroke.
function returnLines() {
  const mid = (i) => cardX(i) + LOOP.cw / 2;
  if (!deck.loopReturns) return [{ x1: mid(4), x2: mid(0), y: 262, label: UI.deploy, lw: 90 }];
  const lines = deck.loopReturns.map((r) => {
    const from = STAGE_KEYS.indexOf(r.from), to = STAGE_KEYS.indexOf(r.to);
    if (from < 0 || to < 0 || to >= from) throw new Error(`loopReturns: '${r.from}' to '${r.to}' must go from a loop step back to an earlier one`);
    return { from, to, label: String(r.label).toUpperCase() };
  });
  // level 1 for a line with nothing under its span, one more for each layer of lines it spans
  const spanned = (r) => lines.filter((o) => o.to >= r.to && o.from <= r.from && (o.to !== r.to || o.from !== r.from));
  const levelOf = (r) => 1 + Math.max(0, ...spanned(r).map(levelOf));
  lines.forEach((r) => { r.level = levelOf(r); });
  const legX = (r, i) => {
    const at = lines.filter((o) => o.from === i || o.to === i);
    if (at.length > 2) throw new Error(`loopReturns: more than two lines meet at '${STAGE_KEYS[i]}'`);
    if (at.length === 1) return mid(i);
    const inner = at[0].level <= at[1].level ? at[0] : at[1]; // the shorter line leans toward its own other end
    const lean = (inner.from === i ? inner.to : inner.from) > i ? 1 : -1;
    return mid(i) + 12 * (r === inner ? lean : -lean);
  };
  return lines.map((r) => {
    if (r.level > 2) throw new Error("loopReturns: lines nest more than two deep, which the drawing has no room for");
    return { x1: legX(r, r.from), x2: legX(r, r.to), y: 190 + 36 * r.level, label: r.label, lw: r.label.length * 9 + 40 };
  });
}

function loopSVG(hl, mode) {
  const mini = mode === "mini";
  const { cw, y, h } = LOOP;
  const parts = [];
  const bottom = y + h;
  if (mini) {
    const retX0 = cardX(0) + cw / 2, retX4 = cardX(4) + cw / 2;
    parts.push(`<path d="M ${retX4} ${bottom} V 262 H ${retX0} V ${bottom}" style="fill:none;stroke:var(--muted);stroke-width:12;opacity:0.45"/>`);
  } else {
    const lines = returnLines();
    lines.forEach((r) => parts.push(`<path d="M ${r.x1} ${bottom} V ${r.y} H ${r.x2} V ${bottom + 10}" style="fill:none;stroke:var(--hl-line);stroke-width:3;opacity:1"/>`));
    lines.forEach((r) => parts.push(`<path d="M ${r.x2 - 8} ${bottom + 12} L ${r.x2} ${bottom + 1} L ${r.x2 + 8} ${bottom + 12} Z" style="fill:var(--hl-line)"/>`));
    lines.forEach((r) => {
      const cx = (r.x1 + r.x2) / 2;
      parts.push(`<rect x="${cx - r.lw / 2}" y="${r.y - 12}" width="${r.lw}" height="24" rx="3" style="fill:var(--surface);stroke:var(--line);stroke-width:1.5"/><text x="${cx}" y="${r.y + 4.5}" class="lp-tag" style="text-anchor:middle;fill:var(--ink2)">${esc(r.label)}</text>`);
    });
  }
  STAGE_KEYS.forEach((k, i) => {
    const x = cardX(i);
    const cur = hl === k, lit = hl === "all" || cur;
    if (mini) {
      parts.push(`<rect x="${x}" y="${y}" width="${cw}" height="${h}" rx="10" style="fill:${lit ? "var(--hl)" : "none"};stroke:${lit ? "var(--ink)" : "var(--muted)"};stroke-width:12;opacity:${lit ? 1 : 0.5}"/>`);
      return;
    }
    const tile = deck.stageTiles[k];
    const tag = tile.half.toUpperCase();
    parts.push(`<rect x="${x}" y="${y}" width="${cw}" height="${h}" rx="6" style="fill:var(--card);stroke:${cur ? "var(--ink)" : "var(--line)"};stroke-width:${cur ? 2.5 : 1.5}"/>`);
    parts.push(`<rect x="${x + 14}" y="${y + 14}" width="${tag.length * 8.2 + 12}" height="21" rx="2" style="fill:var(--hl)"/><text x="${x + 20}" y="${y + 29}" class="lp-tag" style="fill:var(--on-hl)">${tag}</text>`);
    parts.push(`<circle cx="${x + cw - 16}" cy="${y + 24}" r="4" style="fill:var(--line)"/>`);
    const name = stageLabel(k).split(" ");
    const titleLines = name.length > 1 && stageLabel(k).length > 12 ? name : [stageLabel(k)];
    titleLines.forEach((t, j) => parts.push(`<text x="${x + 14}" y="${y + (titleLines.length > 1 ? 78 : 92) + j * 25}" class="lp-title">${esc(t)}</text>`));
    tileTags(tile.tags).forEach((t, j) => parts.push(`<text x="${x + 14}" y="${y + 126 + j * 14}" class="lp-sub">${esc(t)}</text>`));
    if (i < 4) {
      const ax1 = x + cw + 5, ax2 = cardX(i + 1) - 6, ay = y + 90;
      parts.push(`<path d="M ${ax1} ${ay} H ${ax2 - 7}" style="stroke:var(--ink2);stroke-width:1.5"/><path d="M ${ax2 - 8} ${ay - 5} L ${ax2} ${ay} L ${ax2 - 8} ${ay + 5} Z" style="fill:var(--ink2)"/>`);
    }
  });
  const label = hl === "all" ? UI.loopAll : UI.loopStep(stageLabel(hl));
  return `<svg viewBox="0 0 1000 ${mini ? 290 : 285}" role="img" aria-label="${esc(label)}">${parts.join("")}</svg>`;
}

// Opt-in title drawing for decks that aren't about the loop (meta.titleDiagram): clients on the left,
// one highlighted hub, providers on the right, and a highlighted line from the hub down to a label.
// Same drawing space and visual language as the loop: bordered cards, a yellow tag, mono sub-labels.
const FLOW = { cw: 250, hubX: 375, rightX: 750, y: 10, rh: 78, gap: 16, labelY: 300 };
const flowRowY = (i) => FLOW.y + i * (FLOW.rh + FLOW.gap);
const flowHubH = (f) => flowRowY(Math.max(f.left.length, f.right.length) - 1) + FLOW.rh - FLOW.y;
function flowSVG(f) {
  const { cw, hubX, rightX, y, rh, labelY } = FLOW;
  const hubH = flowHubH(f);
  const parts = [];
  const arrow = (x1, x2, ay) =>
    parts.push(`<path d="M ${x1} ${ay} H ${x2 - 7}" style="stroke:var(--ink2);stroke-width:1.5"/><path d="M ${x2 - 8} ${ay - 5} L ${x2} ${ay} L ${x2 - 8} ${ay + 5} Z" style="fill:var(--ink2)"/>`);
  const node = (x, ny, n) => {
    parts.push(`<rect x="${x}" y="${ny}" width="${cw}" height="${rh}" rx="6" style="fill:var(--card);stroke:var(--line);stroke-width:1.5"/>`);
    parts.push(`<text x="${x + 16}" y="${ny + (n.sub ? 34 : 47)}" class="lp-title" style="font-size:24px">${esc(n.title)}</text>`);
    if (n.sub) parts.push(`<text x="${x + 16}" y="${ny + 58}" class="lp-sub" style="font-size:13px">${esc(n.sub)}</text>`);
  };
  f.left.forEach((n, i) => { node(0, flowRowY(i), n); arrow(cw + 6, hubX - 6, flowRowY(i) + rh / 2); });
  f.right.forEach((n, i) => { node(rightX, flowRowY(i), n); arrow(hubX + cw + 6, rightX - 6, flowRowY(i) + rh / 2); });
  const tag = f.hub.tag.toUpperCase();
  parts.push(`<rect x="${hubX}" y="${y}" width="${cw}" height="${hubH}" rx="6" style="fill:var(--card);stroke:var(--ink);stroke-width:2.5"/>`);
  parts.push(`<rect x="${hubX + 16}" y="${y + 16}" width="${tag.length * 8.6 + 14}" height="24" rx="2" style="fill:var(--hl)"/><text x="${hubX + 23}" y="${y + 33}" class="lp-tag" style="fill:var(--on-hl);font-size:13px">${esc(tag)}</text>`);
  parts.push(`<text x="${hubX + 16}" y="${y + 116}" class="lp-title" style="font-size:38px">${esc(f.hub.title)}</text>`);
  packTags(f.hub.sub || "", 28).forEach((t, j) => parts.push(`<text x="${hubX + 16}" y="${y + 152 + j * 19}" class="lp-sub" style="font-size:13px">${esc(t)}</text>`));
  const cx = hubX + cw / 2, lw = f.sink.length * 8 + 28;
  parts.push(`<path d="M ${cx} ${y + hubH} V ${labelY - 8}" style="stroke:var(--hl-line);stroke-width:3"/><path d="M ${cx - 8} ${labelY - 12} L ${cx} ${labelY - 1} L ${cx + 8} ${labelY - 12} Z" style="fill:var(--hl-line)"/>`);
  parts.push(`<rect x="${cx - lw / 2}" y="${labelY}" width="${lw}" height="28" rx="3" style="fill:var(--surface);stroke:var(--line);stroke-width:1.5"/><text x="${cx}" y="${labelY + 19}" class="lp-tag" style="text-anchor:middle;fill:var(--ink2);font-size:13px">${esc(f.sink.toUpperCase())}</text>`);
  const alt = f.alt || `${f.left.map((n) => n.title).join(", ")} call ${f.hub.title}, which routes to ${f.right.map((n) => n.title).join(", ")}`;
  return `<svg viewBox="-3 -2 1006 ${labelY + 34}" role="img" aria-label="${esc(alt)}">${parts.join("")}</svg>`;
}

function card(inner, cls = "", stage) {
  const style = stage ? ` style="--stage:var(--c-${stage})"` : "";
  return `<div class="card${cls ? " " + cls : ""}"${style}>${inner}</div>`;
}

const H = {
  title(s) {
    return `<div class="title-grid">
      <div class="title-text">
        <div class="wordmark"><img class="wm-light" src="${BRAND.wmLight}" alt="Langfuse by ClickHouse"><img class="wm-dark" src="${BRAND.wmDark}" alt="Langfuse by ClickHouse"></div>
        <h1 class="tt">${esc(deck.meta.title)}</h1>
        <p class="tsub">${esc(deck.meta.subtitle)}</p>
        <p class="tby">${esc(deck.meta.presenter)}</p>
      </div>
      <div class="title-loop">${deck.meta.titleDiagram ? flowSVG(deck.meta.titleDiagram) : loopSVG("all", "big")}</div>
    </div>`;
  },
  contrast(s) {
    const straight = `<svg viewBox="0 0 240 90" class="mini-diag" aria-hidden="true"><line x1="20" y1="45" x2="220" y2="45" style="stroke:var(--muted);stroke-width:3"/><circle cx="20" cy="45" r="8" style="fill:var(--ink)"/><circle cx="220" cy="45" r="8" style="fill:var(--ink)"/></svg>`;
    const branches = [[220, 12], [220, 34], [220, 56], [220, 78]];
    const branch = `<svg viewBox="0 0 240 90" class="mini-diag" aria-hidden="true">${branches
      .map(([x, y], i) => `<path d="M 20 45 C 90 45, 110 ${y}, ${x} ${y}" style="fill:none;stroke:var(--muted);stroke-width:3;opacity:${1 - i * 0.15}"/>`)
      .join("")}<circle cx="20" cy="45" r="8" style="fill:var(--ink)"/>${branches.map(([x, y]) => `<circle cx="${x}" cy="${y}" r="6" style="fill:var(--ink)"/>`).join("")}</svg>`;
    return `<div class="grid g2">
      ${card(`<p class="label">${esc(s.left.label)}</p>${straight}<p class="txt">${esc(s.left.text)}</p>`)}
      ${card(`<p class="label">${esc(s.right.label)}</p>${branch}<p class="txt">${esc(s.right.text)}</p>`)}
    </div><p class="bottom">${esc(s.bottom)}</p>`;
  },
  loop(s) {
    return `<div class="loop-big">${loopSVG("all", "big")}</div>
    <div class="grid g5 loop-steps">${s.steps
      .map((st) => `<div class="ls" style="--stage:var(--c-${st.stage})"><p class="ls-h">${esc(stageLabel(st.stage))}</p><p class="ls-t">${esc(st.text)}</p></div>`)
      .join("")}</div>`;
  },
  split(s) {
    const vis = (v) => {
      if (v === "sparkline")
        return `<svg viewBox="0 0 300 70" class="spark" aria-hidden="true"><polyline points="0,46 30,42 60,48 90,36 120,40 150,30 180,34 210,26 240,30 270,20 300,22" style="fill:none;stroke:var(--blue);stroke-width:3;stroke-linejoin:round"/><line x1="0" y1="68" x2="300" y2="68" style="stroke:var(--line);stroke-width:2"/></svg>`;
      if (v === "flag")
        return `<div class="flagrow"><code>trace</code><span class="flag-name">${esc(UI.flagRow)}</span><span class="flag">${esc(UI.flag)}</span></div>`;
      return "";
    };
    return `<div class="grid g2">${s.cards
      .map((c) => card(`<p class="label">${esc(c.label)}</p><p class="head">${esc(c.head)}</p><p class="txt">${esc(c.text)}</p>${vis(c.visual)}`, "", c.stage))
      .join("")}</div>${s.bottom ? `<p class="bottom">${esc(s.bottom)}</p>` : ""}`;
  },
  tree(s) {
    const max = s.root.dur;
    const row = (o, root) => `<div class="tr${root ? " root" : ""}">
        <span class="ty">${esc(o.type)}</span>
        <span class="nm"><span class="nm-n">${esc(o.name)}</span>${o.meta ? `<span class="nm-m">${esc(o.meta)}</span>` : ""}</span>
        <span class="bar"><i style="width:${((o.dur / max) * 100).toFixed(1)}%"></i></span>
        <span class="du">${o.dur}s</span></div>`;
    return `<div class="grid split-a">
      ${card(`${row(s.root, true)}<div class="tr-kids">${s.children.map((c) => row(c)).join("")}</div>`, "trace-card")}
      <div class="types"><p class="label">${esc(UI.obsTypes)}</p><dl>${s.types.map(([t, d]) => `<div><dt><code>${esc(t)}</code></dt><dd>${esc(d)}</dd></div>`).join("")}</dl>
      <p class="caption">${esc(s.caption)}</p></div>
    </div>`;
  },
  sessions(s) {
    return `<div class="grid g2">${s.trees.map((t) => card(`<p class="label">${esc(t.label)}</p><pre class="tree">${t.lines.map(esc).join("\n")}</pre>`)).join("")}</div><p class="bottom">${esc(s.bottom)}</p>`;
  },
  cards(s) {
    return `<div class="grid g4">${s.cards
      .map((c) => card(`<p class="head">${esc(c.head)}</p><p class="txt">${esc(c.text)}</p><p class="ex"><span class="label">${esc(UI.example)}</span>${esc(c.example)}</p>`))
      .join("")}</div><p class="bottom">${esc(s.bottom)}</p>`;
  },
  groups(s) {
    return `<div class="grid g3">${s.groups.map((g) => card(`<p class="head">${esc(g.head)}</p><p class="txt">${esc(g.text)}</p>`)).join("")}</div>
      <div class="chips"><span class="label">${esc(s.chipsLabel)}</span>${s.chips.map((c) => `<span class="chip">${esc(c)}</span>`).join("")}</div>
      <p class="bottom">${esc(s.bottom)}</p>`;
  },
  steps(s) {
    return `<ol class="steps g${s.steps.length}">${s.steps
      .map(([h, t], i) => `<li><span class="n">${i + 1}</span><p class="step-h">${esc(h)}</p><p class="step-t">${esc(t)}</p></li>`)
      .join("")}</ol><p class="bottom callout">${esc(s.bottom)}</p>`;
  },
  item(s) {
    const json = esc(s.json)
      .replace(/(&quot;[A-Za-z_]+&quot;)(:)/g, '<span class="jk">$1</span>$2')
      .replace(/(: |\[)(&quot;[^&]*?&quot;)/g, '$1<span class="js">$2</span>')
      .replace(/(, )(&quot;[^&]*?&quot;)/g, '$1<span class="js">$2</span>');
    return `<div class="grid split-b">
      <div class="fields">${s.fields
        .map(([f, req, d]) => `<div class="field"><div class="field-top"><code>${esc(f)}</code><span class="req${req === UI.required ? " is-req" : ""}">${esc(req)}</span></div><p class="txt">${esc(d)}</p></div>`)
        .join("")}
        <div class="chips"><span class="label">${esc(s.patternsLabel)}</span>${s.patterns.map((p) => `<span class="chip">${esc(p)}</span>`).join("")}</div>
      </div>
      <pre class="json">${json}</pre>
    </div>`;
  },
  "criteria-table"(s) {
    return `<div class="grid split-b">
      <div class="criteria">${s.criteria.map(([h, t]) => `<div><p class="head">${esc(h)}</p><p class="txt muted">${esc(t)}</p></div>`).join("")}</div>
      ${table(s.table, "t-size")}
    </div>`;
  },
  "steps-rules"(s) {
    return `<ol class="pills">${s.steps.map((t, i) => `<li><span class="n">${i + 1}</span>${esc(t)}</li>`).join("")}</ol>
      ${card(`<p class="label">${esc(s.rulesLabel)}</p><ul class="rules">${s.rules.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>`, "rules-card")}`;
  },
  equation(s) {
    const terms = s.terms.map((t) => `<span class="eq-box">${esc(t)}</span>`).join(`<span class="eq-op">+</span>`);
    return `<div class="equation">${terms}<span class="eq-op">=</span><span class="eq-box eq-result">${esc(s.result)}</span></div>
      <div class="chips"><span class="label">${esc(s.chipsLabel)}</span>${s.chips.map((c) => `<span class="chip">${esc(c)}</span>`).join("")}</div>
      <p class="bottom">${esc(s.bottom)}</p>`;
  },
  methods(s) {
    return `<div class="grid g3">${s.cards
      .map((c) => card(`<p class="head">${esc(c.head)}</p><div><p class="label">${esc(UI.goodFor)}</p><p class="txt">${esc(c.good)}</p></div><div><p class="label">${esc(UI.limit)}</p><p class="txt">${esc(c.limit)}</p></div>`))
      .join("")}</div><p class="bottom">${esc(s.bottom)}</p>`;
  },
  matrix(s) {
    return `<div class="grid split-c">
      <div class="matrix">
        <span></span>${s.cols.map((c) => `<span class="mx-col">${esc(c)}</span>`).join("")}
        ${s.rows.map((r, i) => `<span class="mx-row">${esc(r)}</span>${s.cells[i].map((c) => `<span class="mx-cell">${esc(c)}</span>`).join("")}`).join("")}
      </div>
      <div class="side">${s.side.map((d) => card(`<p class="head">${esc(d.head)}</p><p class="txt">${esc(d.text)}</p>`)).join("")}</div>
    </div>`;
  },
  roles(s) {
    return `<div class="grid g3">${s.roles.map((r) => card(`<p class="head">${esc(r.head)}</p><p class="txt">${esc(r.text)}</p>`)).join("")}</div>
      <div><p class="label">${esc(s.filtersLabel)}</p><div class="grid g3 filters">${s.filters.map((f) => `<p class="filter">${esc(f)}</p>`).join("")}</div></div>`;
  },
  "rules-anatomy"(s) {
    return `<div class="grid split-b">
      <div class="rule-list">${s.rules.map(([h, t]) => `<div><p class="rule-h">${esc(h)}</p><p class="txt muted">${esc(t)}</p></div>`).join("")}</div>
      ${card(`<p class="label">${esc(s.anatomyLabel)}</p><ol class="anatomy">${s.anatomy.map((a) => `<li>${esc(a)}</li>`).join("")}</ol>`)}
    </div><p class="bottom">${esc(s.bottom)}</p>`;
  },
  "loop-close"(s) {
    return `<div class="grid split-d"><div class="loop-big">${loopSVG("all", "big")}</div><ul class="points">${s.points.map((p) => `<li>${esc(p)}</li>`).join("")}</ul></div>`;
  },
  table(s) {
    return table(s.table, "t-phases");
  },
  "now-later"(s) {
    return `<div class="grid g2">${s.columns.map((c) => card(`<p class="head">${esc(c.head)}</p><ul class="items">${c.items.map((i) => `<li>${inline(i)}</li>`).join("")}</ul>`)).join("")}</div><p class="bottom">${esc(s.bottom)}</p>`;
  },
  demo(s) {
    const key = (name) => Object.keys(deck.stages).find((k) => deck.stages[k] === name);
    return `<div class="grid g3">${s.items
      .map(([name, stage, ref]) => card(`<p class="label">${esc(stage)}</p><p class="head">${esc(name)}</p><a class="ref" href="#${ref}">${esc(UI.slide)} ${slideNo(ref)}</a>`, "", key(stage)))
      .join("")}</div>
      <p class="bottom"><a href="${esc(s.link.url)}">${esc(s.link.label)}</a></p>`;
  },
  glossary(s) {
    return `<dl class="glossary">${s.terms.map(([t, d]) => `<div><dt>${esc(t)}</dt><dd>${esc(d)}</dd></div>`).join("")}</dl>`;
  },
  links(s) {
    return `<ul class="links">${s.links.map(([n, d, u]) => `<li><a href="${esc(u)}">${esc(n)}</a><span>${esc(d)}</span></li>`).join("")}</ul>`;
  },
};

function table(t, cls) {
  return `<div class="tbl-wrap"><table class="${cls}"><thead><tr>${t.header.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${t.rows
    .map((r) => `<tr>${r.map((c) => `<td>${inline(c)}</td>`).join("")}</tr>`)
    .join("")}</tbody></table></div>`;
}

function renderSlideHTML(s, i) {
  const n = i + 1;
  const deep = s.tier === "extend" ? `<span class="deep">${esc(UI.deepDive)}</span>` : "";
  const notes = `<details class="notes"><summary>${esc(UI.speakerNotes)} <span>${s.tier === "core" ? UI.core : UI.deepDive} · ${s.minutes} min</span></summary><ul>${s.notes.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></details>`;
  const foot = `<footer class="sfoot"><span class="go"><img class="lf-icon" src="${BRAND.icon}" alt=""><span>${esc(UI.goDeeper)}: <a href="${esc(s.footer.url)}">${esc(s.footer.label)}</a></span></span><span class="num">${String(n).padStart(2, "0")}</span></footer>`;
  if (s.layout === "title") {
    return `<section class="slide s-title" id="${s.id}" data-tier="${s.tier}" aria-label="${esc(UI.slide)} ${n}: ${esc(deck.meta.title)}"><div class="sf">${H.title(s)}${foot}</div>${notes}</section>`;
  }
  // meta.stageMarks: false drops the mini loop from slide headers, for decks not organized by the loop
  const mini = s.stage && deck.meta.stageMarks !== false ? `<div class="mini">${loopSVG(s.stage, "mini")}</div>` : "";
  return `<section class="slide l-${s.layout}${s.layout === "links" ? " s-title" : ""}" id="${s.id}" data-tier="${s.tier}" aria-label="${esc(UI.slide)} ${n}: ${esc(s.title)}"><div class="sf">
    <header class="sh"><div><p class="eyebrow"><span class="tag">${esc(s.eyebrow)}</span>${deep}</p><h2 class="st">${esc(s.title)}</h2></div>${mini}</header>
    <div class="sb">${H[s.layout](s)}</div>
    ${foot}</div>${notes}</section>`;
}

const CSS = String.raw`
:root{
  /* Layout: 16:9 slides measured in slide-width units (--u = 1% of the slide); below 760px wide the slides stack and reflow.
     Palette and type follow langfuse.com and the Academy diagrams: warm neutrals, one yellow highlight, logo coral and blue for data marks. */
  --paper:#EDEDE8; --surface:#F7F7F3; --card:#FDFDFB; --tint:#EBEBE5;
  --ink:#0A0A0A; --ink2:#3D3D38; --muted:#6B6B66; --line:#D6D6CF;
  --hl:#FBFF81; --hl-line:#DADC2E; --on-hl:#0A0A0A; --coral:#FF5D5F; --blue:#4E9CFF;
  --show-light:block; --show-dark:none; --title-img:var(--title-img-src);
  --f-display:"Inter Tight","Inter",system-ui,-apple-system,"Segoe UI",sans-serif;
  --f-body:"Inter",system-ui,-apple-system,"Segoe UI",sans-serif;
  --f-mono:"Geist Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  --bar-h:52px;
}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){
  --paper:#0B0B0B; --surface:#121212; --card:#191919; --tint:#212121;
  --ink:#EBEBEB; --ink2:#CFCFCA; --muted:#A3A39E; --line:#34342F; --hl-line:#C4C62E;
  --show-light:none; --show-dark:block; --title-img:none; color-scheme:dark}}
:root[data-theme="dark"]{
  --paper:#0B0B0B; --surface:#121212; --card:#191919; --tint:#212121;
  --ink:#EBEBEB; --ink2:#CFCFCA; --muted:#A3A39E; --line:#34342F; --hl-line:#C4C62E;
  --show-light:none; --show-dark:block; --title-img:none; color-scheme:dark}
*{box-sizing:border-box}
html,body{height:100%}
body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--f-body);-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}
a{color:inherit}
:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
p,h1,h2,ul,ol,dl,dd,pre{margin:0}
.wm-light{display:var(--show-light)}.wm-dark{display:var(--show-dark)}

/* reading mode (default, phones, no JS) */
.deck{display:grid;gap:24px;padding-block:24px;padding-inline:16px}
.slide{container:slide/inline-size;width:100%;max-width:1180px;margin-inline:auto;background:var(--surface);border:1px solid var(--line);border-radius:10px;overflow:hidden}
.sf{--u:clamp(10px,1cqw,12px);display:flex;flex-direction:column;gap:calc(var(--u)*2.2);padding:calc(var(--u)*3.4) calc(var(--u)*4.4) calc(var(--u)*2.4);font-size:calc(var(--u)*1.68);line-height:1.45;color:var(--ink2);height:100%}
.notes{border-top:1px solid var(--line);padding:12px 20px;font-size:14px;color:var(--muted)}
.notes summary{cursor:pointer;font-weight:600;color:var(--ink)}
.notes summary span{font-weight:400;color:var(--muted);margin-left:.5em}
.notes ul{margin-top:8px;padding-left:1.1em;display:grid;gap:6px}

/* presentation mode */
html.present body{overflow:hidden}
html.present .deck{position:fixed;inset:0 0 var(--bar-h) 0;display:grid;place-items:center;padding:16px;gap:0}
html.present .slide{grid-area:1/1;display:none;width:min(calc(100vw - 32px),calc((100dvh - var(--bar-h) - 32px)*16/9));aspect-ratio:16/9;max-width:none;box-shadow:0 1px 2px rgb(0 0 0/.05),0 8px 28px rgb(0 0 0/.07)}
html.present .slide.active{display:block;animation:fade .22s ease}
html.present .sf{--u:1cqw}
html.present .notes{display:none}
@keyframes fade{from{opacity:.4}to{opacity:1}}
@media (prefers-reduced-motion:reduce){html.present .slide.active{animation:none}}

.navbar{display:none}
html.present .navbar{display:flex;position:fixed;left:0;right:0;bottom:0;height:var(--bar-h);align-items:center;justify-content:center;gap:10px;padding-inline:16px;font-size:13px;color:var(--muted)}
.navbar button{font:inherit;color:var(--ink);background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:6px 12px;cursor:pointer}
.navbar button[aria-pressed="true"]{background:var(--hl);color:var(--on-hl);border-color:var(--ink)}
.navbar .count{min-width:5.5em;text-align:center;color:var(--ink);font-family:var(--f-mono)}
.navbar .hint{margin-left:12px}
.notes-panel{position:fixed;left:50%;transform:translateX(-50%);bottom:calc(var(--bar-h) + 8px);width:min(980px,calc(100vw - 32px));max-height:34vh;overflow:auto;background:var(--card);color:var(--ink2);border:1px solid var(--line);border-radius:8px;padding:14px 18px;font-size:15px;line-height:1.5;box-shadow:0 10px 40px rgb(0 0 0/.16);z-index:5}
.notes-panel .meta{font:500 12px var(--f-mono);letter-spacing:.04em;text-transform:uppercase;color:var(--muted);margin-bottom:6px}
.notes-panel ul{padding-left:1.1em;display:grid;gap:6px}

/* slide chrome */
.sh{display:flex;justify-content:space-between;align-items:flex-start;gap:calc(var(--u)*2)}
.eyebrow{display:flex;gap:.7em;align-items:center;margin-bottom:calc(var(--u)*1)}
.tag{font:500 calc(var(--u)*1.05)/1 var(--f-mono);letter-spacing:.04em;text-transform:uppercase;background:var(--hl);color:var(--on-hl);padding:.35em .55em;border-radius:2px}
.deep{font:400 calc(var(--u)*1.0)/1 var(--f-mono);letter-spacing:.04em;text-transform:uppercase;color:var(--muted);border:1px solid var(--line);border-radius:2px;padding:.3em .55em}
.st{font-family:var(--f-display);font-weight:500;font-size:calc(var(--u)*3.2);line-height:1.08;letter-spacing:-.02em;color:var(--ink);text-wrap:balance;max-width:26em}
.mini{flex:none;width:calc(var(--u)*10);padding-top:calc(var(--u)*.4)}
.mini svg,.loop-big svg,.title-loop svg{display:block;width:100%;height:auto}
.sb{flex:1;min-height:0;display:flex;flex-direction:column;justify-content:center;gap:calc(var(--u)*2.4)}
.sfoot{display:flex;justify-content:space-between;align-items:center;gap:1em;font-size:max(calc(var(--u)*1.05),11px);color:var(--muted)}
.sfoot .go{display:flex;align-items:center;gap:.7em;min-width:0}
.lf-icon{width:1.7em;height:1.7em;flex:none;display:block}
.sfoot a{text-decoration:underline;text-decoration-color:var(--line);text-underline-offset:.22em;overflow-wrap:anywhere}
.sfoot a:hover{color:var(--ink)}
.num{font-family:var(--f-mono)}

/* building blocks */
.grid{display:grid;gap:calc(var(--u)*1.8)}
.g2{grid-template-columns:repeat(2,minmax(0,1fr))}.g3{grid-template-columns:repeat(3,minmax(0,1fr))}
.g4{grid-template-columns:repeat(4,minmax(0,1fr))}.g5{grid-template-columns:repeat(5,minmax(0,1fr))}
.split-a{grid-template-columns:minmax(0,1.55fr) minmax(0,1fr)}.split-b{grid-template-columns:minmax(0,1fr) minmax(0,1.15fr)}
.split-c{grid-template-columns:minmax(0,1.7fr) minmax(0,1fr)}.split-d{grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);align-items:center}
.card{background:var(--card);border:1px solid var(--line);border-radius:calc(var(--u)*.5);padding:calc(var(--u)*2) calc(var(--u)*2.2);display:flex;flex-direction:column;gap:calc(var(--u)*.8);min-width:0}
.label{font:500 calc(var(--u)*1.02)/1.2 var(--f-mono);letter-spacing:.05em;text-transform:uppercase;color:var(--muted)}
.head{font-family:var(--f-display);font-weight:500;font-size:calc(var(--u)*2.05);line-height:1.2;letter-spacing:-.01em;color:var(--ink);text-wrap:balance}
.txt{color:var(--ink2)}
.muted{color:var(--muted)}
.caption{color:var(--muted);font-size:calc(var(--u)*1.38)}
.bottom{font-size:calc(var(--u)*1.85);font-weight:500;line-height:1.3;color:var(--ink);max-width:44em;text-wrap:balance}
.bottom a{text-decoration-color:var(--line);text-underline-offset:.2em}
.callout{background:var(--hl);color:var(--on-hl);border-radius:calc(var(--u)*.4);padding:calc(var(--u)*1.4) calc(var(--u)*1.9);max-width:none}
code{font-family:var(--f-mono);font-size:.86em;background:var(--tint);color:var(--ink);padding:.08em .35em;border-radius:3px;overflow-wrap:anywhere}
.chips{display:flex;flex-wrap:wrap;align-items:center;gap:calc(var(--u)*.8)}
.chips .label{margin-right:calc(var(--u)*.6)}
.fields .chips .label{flex-basis:100%}
.chip{border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:3px;padding:.3em .8em;font-size:calc(var(--u)*1.45)}

/* title */
.s-title{background-color:var(--surface);background-image:var(--title-img);background-size:cover;background-position:center}
.title-grid{flex:1;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.15fr);gap:calc(var(--u)*4);align-items:center}
.wordmark{width:calc(var(--u)*21);height:auto}
.wordmark img{width:100%;height:auto}
.tt{font-family:var(--f-display);font-weight:500;font-size:calc(var(--u)*6);line-height:1;letter-spacing:-.035em;color:var(--ink);margin-block:calc(var(--u)*3.2) calc(var(--u)*1.6)}
.tsub{font-size:calc(var(--u)*2);line-height:1.3;color:var(--ink2);max-width:18em;text-wrap:balance}
.tby{margin-top:calc(var(--u)*3.6);font:400 calc(var(--u)*1.2)/1.4 var(--f-mono);color:var(--muted)}
.lp-tag{font:500 12px var(--f-mono);letter-spacing:.5px}
.lp-title{font:500 21px var(--f-display);letter-spacing:-.2px;fill:var(--ink)}
.lp-sub{font:400 10.5px var(--f-mono);fill:var(--muted)}

/* loop */
.loop-big{width:100%}
.loop-steps{margin-top:calc(var(--u)*.4)}
.ls{border-top:1px solid var(--line);padding-top:calc(var(--u)*.9)}
.ls-h{font:500 calc(var(--u)*1.7) var(--f-display);color:var(--ink)}
.ls-t{font-size:calc(var(--u)*1.5);line-height:1.3}

/* contrast + split */
.mini-diag{display:block;width:calc(var(--u)*24);height:auto;margin-block:calc(var(--u)*.6)}
.spark{display:block;width:100%;height:calc(var(--u)*6);margin-top:auto}
.flagrow{margin-top:auto;display:flex;flex-wrap:wrap;align-items:center;gap:.6em;background:var(--surface);border:1px solid var(--line);border-radius:calc(var(--u)*.4);padding:.55em .8em;font-size:calc(var(--u)*1.3)}
.flag-name{font-family:var(--f-mono);font-size:.92em;color:var(--ink)}
.flag{margin-left:auto;background:var(--coral);color:var(--on-hl);border-radius:2px;padding:.2em .6em;font:500 .85em var(--f-mono);text-transform:uppercase;letter-spacing:.04em}

/* trace tree */
.trace-card{gap:0;padding-block:calc(var(--u)*1.3)}
.tr{display:grid;grid-template-columns:calc(var(--u)*8.6) minmax(0,1fr) calc(var(--u)*11) calc(var(--u)*3.6);gap:calc(var(--u)*1.1);align-items:center;padding-block:calc(var(--u)*.85)}
.tr-kids{margin-left:calc(var(--u)*1.2);padding-left:calc(var(--u)*1.4);border-left:1.5px solid var(--line)}
.ty{font:400 calc(var(--u)*1.1) var(--f-mono);text-align:center;color:var(--ink2);border:1px solid var(--line);border-radius:3px;padding:.25em .4em}
.root .ty{background:var(--hl);color:var(--on-hl);border-color:var(--hl)}
.nm{display:flex;flex-direction:column;min-width:0}
.nm-n{font-family:var(--f-mono);font-size:calc(var(--u)*1.4);color:var(--ink);overflow-wrap:anywhere}
.root .nm-n{font-weight:500}
.nm-m{font-size:calc(var(--u)*1.15);color:var(--muted)}
.bar{display:block;height:calc(var(--u)*.9);background:var(--tint);border-radius:2px;overflow:hidden}
.bar i{display:block;height:100%;background:var(--blue);border-radius:2px}
.du{font-family:var(--f-mono);font-size:calc(var(--u)*1.2);text-align:right;color:var(--muted)}
.types{display:flex;flex-direction:column;gap:calc(var(--u)*1.2)}
.types dl{display:grid;gap:calc(var(--u)*1.1)}
.types dt code{font-size:calc(var(--u)*1.35)}
.types dd{color:var(--muted);font-size:calc(var(--u)*1.45);margin-top:.15em}

/* sessions */
.tree{font-family:var(--f-mono);font-size:calc(var(--u)*1.5);line-height:1.75;color:var(--ink);white-space:pre-wrap;overflow-wrap:anywhere}

/* four cards and method cards: rows line up across the set */
.g4 .head{font-size:calc(var(--u)*1.85)}
.l-cards .g4,.l-methods .g3{grid-template-rows:repeat(3,auto)}
.l-cards .g4 > .card,.l-methods .g3 > .card{grid-row:span 3;display:grid;grid-template-rows:subgrid;row-gap:calc(var(--u)*1)}
.ex{padding-top:calc(var(--u)*.8);border-top:1px solid var(--line);display:flex;flex-direction:column;gap:.35em;font-weight:500;color:var(--ink)}

/* steps */
.steps{list-style:none;padding:0;display:grid;gap:calc(var(--u)*1.6);grid-template-columns:repeat(5,minmax(0,1fr))}
.steps li{position:relative;display:flex;flex-direction:column;gap:calc(var(--u)*.6)}
.steps li:not(:last-child)::after{content:"";position:absolute;top:calc(var(--u)*2);left:calc(var(--u)*4.6);right:calc(var(--u)*-1.2);height:1.5px;background:var(--line)}
.steps .n,.pills .n{display:inline-grid;place-items:center;flex:none;border-radius:3px;background:var(--ink);color:var(--surface);font:500 1em var(--f-mono)}
.steps .n{width:calc(var(--u)*4);height:calc(var(--u)*4);font-size:calc(var(--u)*1.6)}
.step-h{font:500 calc(var(--u)*1.9) var(--f-display);color:var(--ink)}
.step-t{color:var(--muted);font-size:calc(var(--u)*1.6);line-height:1.3}

/* dataset item */
.fields{display:flex;flex-direction:column;gap:calc(var(--u)*1.4)}
.field-top{display:flex;align-items:center;gap:.7em}
.field-top code{font-size:calc(var(--u)*1.45)}
.req{font:500 calc(var(--u)*1.0) var(--f-mono);letter-spacing:.04em;text-transform:uppercase;color:var(--muted);border:1px solid var(--line);border-radius:2px;padding:.15em .5em}
.req.is-req{background:var(--hl);color:var(--on-hl);border-color:var(--hl)}
.json{font-family:var(--f-mono);font-size:calc(var(--u)*1.25);line-height:1.55;color:var(--ink2);background:var(--card);border:1px solid var(--line);border-radius:calc(var(--u)*.5);padding:calc(var(--u)*1.6) calc(var(--u)*1.9);overflow:auto;white-space:pre}
.jk{color:var(--ink);font-weight:500}.js{color:var(--ink2)}

/* criteria + tables */
.criteria{display:flex;flex-direction:column;gap:calc(var(--u)*1.6)}
.criteria .head{font-size:calc(var(--u)*1.95)}
.tbl-wrap{overflow-x:auto;min-width:0}
table{border-collapse:collapse;width:100%;font-size:calc(var(--u)*1.55);color:var(--ink2)}
th{text-align:left;font:500 calc(var(--u)*1.05) var(--f-mono);letter-spacing:.04em;text-transform:uppercase;color:var(--muted);padding:calc(var(--u)*.7) calc(var(--u)*1) calc(var(--u)*.7) 0;border-bottom:1.5px solid var(--ink)}
td{padding:calc(var(--u)*.9) calc(var(--u)*1) calc(var(--u)*.9) 0;border-bottom:1px solid var(--line);vertical-align:top}
td:first-child{font-weight:600;color:var(--ink)}
.t-size td:last-child,.t-size th:last-child{text-align:right;padding-right:0}
.t-phases{font-size:calc(var(--u)*1.5)}

/* steps-rules */
.pills{list-style:none;padding:0;display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:calc(var(--u)*1)}
.pills li{display:flex;flex-direction:column;gap:calc(var(--u)*.8);background:var(--card);border:1px solid var(--line);border-radius:calc(var(--u)*.5);padding:calc(var(--u)*1.3) calc(var(--u)*1.2);font-weight:500;color:var(--ink);font-size:calc(var(--u)*1.5);line-height:1.25}
.pills .n{width:calc(var(--u)*2.6);height:calc(var(--u)*2.6);font-size:calc(var(--u)*1.2)}
.rules{padding-left:1.1em;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:calc(var(--u)*.8) calc(var(--u)*3);color:var(--ink)}

/* equation */
.equation{display:flex;flex-wrap:wrap;align-items:center;gap:calc(var(--u)*1.2)}
.eq-box{background:var(--card);border:1px solid var(--line);border-radius:calc(var(--u)*.5);padding:calc(var(--u)*1.3) calc(var(--u)*2.2);font:500 calc(var(--u)*1.9) var(--f-display);color:var(--ink)}
.eq-result{background:var(--hl);color:var(--on-hl);border-color:var(--ink)}
.eq-op{font-size:calc(var(--u)*2.4);color:var(--muted);font-weight:300}

/* roles + filters */
.filters{margin-top:calc(var(--u)*.8)}
.filter{border:1px dashed var(--line);border-radius:calc(var(--u)*.5);padding:calc(var(--u)*1.2) calc(var(--u)*1.5);font-weight:500;color:var(--ink)}

/* matrix */
.matrix{display:grid;grid-template-columns:calc(var(--u)*13) repeat(2,minmax(0,1fr));gap:calc(var(--u)*1)}
.mx-col,.mx-row{font:500 calc(var(--u)*1.05) var(--f-mono);letter-spacing:.04em;text-transform:uppercase;color:var(--muted)}
.mx-col{padding-bottom:calc(var(--u)*.3)}
.mx-row{align-self:center}
.mx-cell{background:var(--card);border:1px solid var(--line);border-radius:calc(var(--u)*.5);padding:calc(var(--u)*1.6);min-height:calc(var(--u)*11);display:flex;align-items:center;color:var(--ink)}
.side{display:flex;flex-direction:column;gap:calc(var(--u)*1.4)}

/* rules-anatomy */
.rule-list{display:flex;flex-direction:column;gap:calc(var(--u)*1.3)}
.rule-h{font:500 calc(var(--u)*1.8) var(--f-display);color:var(--ink)}
.anatomy{padding-left:1.3em;display:grid;gap:calc(var(--u)*.7);color:var(--ink)}

/* close */
.points{list-style:none;padding:0;display:grid;gap:calc(var(--u)*2.2);font-size:calc(var(--u)*2.05);font-weight:500;line-height:1.3;color:var(--ink)}
.points li{padding-left:calc(var(--u)*1.6);border-left:3px solid var(--hl-line)}

/* now-later */
.items{padding-left:1.1em;display:grid;gap:calc(var(--u)*.7)}

/* demo */
.ref{margin-top:auto;font:400 calc(var(--u)*1.25) var(--f-mono);color:var(--muted)}

/* glossary */
.glossary{columns:2;column-gap:calc(var(--u)*4);font-size:calc(var(--u)*1.32);line-height:1.3}
.glossary div{break-inside:avoid;padding-block:calc(var(--u)*.5);border-bottom:1px solid var(--line)}
.glossary dt,.glossary dd{display:inline}
.glossary dt{font-weight:600;color:var(--ink)}
.glossary dt::after{content:": "}
.glossary dd{color:var(--muted)}

/* links */
.links{list-style:none;padding:0;display:grid;gap:calc(var(--u)*1.2)}
.links li{display:grid;grid-template-columns:minmax(0,.9fr) minmax(0,1.6fr);gap:calc(var(--u)*2);align-items:baseline;padding-bottom:calc(var(--u)*1.1);border-bottom:1px solid var(--line)}
.links a{font:500 calc(var(--u)*1.85) var(--f-display);color:var(--ink);text-underline-offset:.2em;text-decoration-color:var(--line)}
.links span{color:var(--muted)}

/* narrow slides: stack everything */
@container slide (max-width: 720px){
  .g2,.g3,.g4,.g5,.split-a,.split-b,.split-c,.split-d,.title-grid,.rules,.filters{grid-template-columns:minmax(0,1fr)}
  .l-cards .g4 > .card,.l-methods .g3 > .card{grid-row:auto;display:flex}
  .steps,.pills{grid-template-columns:minmax(0,1fr)}
  .steps li{flex-direction:row;flex-wrap:wrap;align-items:center;column-gap:.8em}
  .steps li::after{display:none}
  .steps .step-t{flex-basis:100%}
  .pills li{flex-direction:row;align-items:center}
  .mini{display:none}
  .glossary{columns:1}
  .links li{grid-template-columns:minmax(0,1fr);gap:.2em}
  .matrix{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
  .matrix > span:first-child{display:none}
  .mx-row{grid-column:1/-1;margin-top:.6em}
  .tr{grid-template-columns:auto minmax(0,1fr) auto}
  .tr .bar{display:none}
  .loop-big,.title-loop{overflow-x:auto}
  .loop-big svg,.title-loop svg{min-width:560px}
}

/* print: one slide per landscape page, light palette */
@page{size:13.333in 7.5in;margin:0}
@media print{
  html:root:not(#print){--paper:#FFFFFF;--surface:#F7F7F3;--card:#FDFDFB;--tint:#EBEBE5;--ink:#0A0A0A;--ink2:#3D3D38;--muted:#6B6B66;--line:#D6D6CF;--hl-line:#DADC2E;--show-light:block;--show-dark:none;--title-img:var(--title-img-src);color-scheme:light}
  html.present body,body{overflow:visible;background:#fff}
  html.present .deck,.deck{position:static;display:block;padding:0}
  html.present .slide,.slide{display:block!important;width:13.333in;height:7.5in;max-width:none;aspect-ratio:auto;margin:0;border:0;border-radius:0;box-shadow:none;break-after:page;animation:none;-webkit-print-color-adjust:exact;print-color-adjust:exact}
  html.present .sf,.sf{--u:0.13333in}
  .notes,.navbar,.notes-panel{display:none!important}
}
`;

const JS = String.raw`
(function(){
  var root=document.documentElement;
  var slides=Array.prototype.slice.call(document.querySelectorAll('.slide'));
  var count=document.getElementById('count'), panel=document.getElementById('notesPanel');
  var coreBtn=document.getElementById('coreBtn'), notesBtn=document.getElementById('notesBtn');
  var cur=0, coreOnly=false, notesOn=false;
  var mq=window.matchMedia('(min-width: 761px) and (min-height: 430px)');
  function visible(){return slides.filter(function(s){return !coreOnly||s.dataset.tier==='core';});}
  function setHash(id){try{history.replaceState(null,'','#'+id);}catch(e){}}
  function renderNotes(){
    panel.hidden=!(notesOn&&root.classList.contains('present'));
    if(panel.hidden)return;
    var n=slides[cur].querySelector('.notes');
    var meta=n.querySelector('summary span').textContent;
    panel.innerHTML='<p class="meta">Slide '+(cur+1)+' · '+meta+'</p>'+n.querySelector('ul').outerHTML;
  }
  function show(i){
    cur=Math.max(0,Math.min(slides.length-1,i));
    slides.forEach(function(s,k){s.classList.toggle('active',k===cur);});
    var v=visible(), pos=v.indexOf(slides[cur]);
    count.textContent=(pos<0?'–':(pos+1))+' / '+v.length;
    setHash(slides[cur].id); renderNotes();
  }
  function step(d){
    var v=visible(), pos=v.indexOf(slides[cur]);
    if(pos<0){ // current slide is hidden by the core filter: move to the nearest core slide in the direction of travel
      var k=cur; while(k>=0&&k<slides.length&&v.indexOf(slides[k])<0)k+=d>0?1:-1;
      if(k<0||k>=slides.length)k=slides.indexOf(v[d>0?v.length-1:0]);
      return show(k);
    }
    var next=v[Math.max(0,Math.min(v.length-1,pos+d))]; show(slides.indexOf(next));
  }
  function fromHash(){var id=(location.hash||'').slice(1);var k=slides.findIndex(function(s){return s.id===id;});return k<0?0:k;}
  function apply(){root.classList.toggle('present',mq.matches); show(cur);}
  document.getElementById('prev').addEventListener('click',function(){step(-1);});
  document.getElementById('next').addEventListener('click',function(){step(1);});
  coreBtn.addEventListener('click',function(){coreOnly=!coreOnly;coreBtn.setAttribute('aria-pressed',coreOnly);if(coreOnly&&slides[cur].dataset.tier!=='core')step(1);else show(cur);});
  notesBtn.addEventListener('click',function(){notesOn=!notesOn;notesBtn.setAttribute('aria-pressed',notesOn);renderNotes();});
  document.addEventListener('keydown',function(e){
    if(!root.classList.contains('present')||e.metaKey||e.ctrlKey||e.altKey)return;
    var k=e.key;
    if(k==='ArrowRight'||k==='PageDown'||(k===' '&&!e.shiftKey)){e.preventDefault();step(1);}
    else if(k==='ArrowLeft'||k==='PageUp'||(k===' '&&e.shiftKey)){e.preventDefault();step(-1);}
    else if(k==='Home'){e.preventDefault();show(slides.indexOf(visible()[0]));}
    else if(k==='End'){e.preventDefault();var v=visible();show(slides.indexOf(v[v.length-1]));}
    else if(k==='n'||k==='N'){notesBtn.click();}
    else if(k==='c'||k==='C'){coreBtn.click();}
  });
  window.addEventListener('hashchange',function(){var k=fromHash();if(k!==cur)show(k);});
  if(mq.addEventListener)mq.addEventListener('change',apply);else mq.addListener(apply);
  cur=fromHash(); apply();
})();
`;

const b64 = (f) => fs.readFileSync(path.join(BRAND_DIR, f)).toString("base64");
const BRAND = {
  wmLight: "data:image/svg+xml;base64," + b64("langfuse-by-clickhouse.svg"),
  wmDark: "data:image/svg+xml;base64," + b64("langfuse-by-clickhouse-white.svg"),
  icon: "data:image/svg+xml;base64," + b64("langfuse-icon.svg"),
  background: "data:image/png;base64," + b64("langfuse-brand-background.png"),
};

function buildHTML(theme) {
  const slidesHTML = deck.slides.map(renderSlideHTML).join("\n");
  const body = `<title>${esc(deck.meta.title)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Geist+Mono:wght@400;500&family=Inter+Tight:wght@500;600&family=Inter:ital,wght@0,400;0,500;0,600;1,400&display=swap">
<style>:root{--title-img-src:url("${BRAND.background}")}</style>
<style>${CSS}</style>
<main class="deck" id="deck">
${slidesHTML}
</main>
<nav class="navbar" aria-label="${esc(UI.controls)}">
  <button type="button" id="prev" aria-label="${esc(UI.prev)}">&#8249;</button>
  <span class="count" id="count" aria-live="polite">1 / ${deck.slides.length}</span>
  <button type="button" id="next" aria-label="${esc(UI.next)}">&#8250;</button>
  <button type="button" id="coreBtn" aria-pressed="false" title="${esc(UI.coreTitle)}">${esc(UI.corePath)}</button>
  <button type="button" id="notesBtn" aria-pressed="false" title="${esc(UI.notesTitle)}">${esc(UI.notes)}</button>
  <span class="hint">${esc(UI.hint)}</span>
</nav>
<aside class="notes-panel" id="notesPanel" hidden></aside>
<script>${JS}</script>`;
  const standalone = `<!doctype html>\n<html lang="${LANG}" data-theme="${theme}">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n</head>\n<body>\n${body}\n</body>\n</html>\n`;
  return standalone;
}

// ---------------------------------------------------------------- PPTX
// Built lean on purpose for the Google Slides import: each card is one multi-paragraph text box, and
// the corner loop marker is left to the HTML deck (the eyebrow names the step instead).

// One palette per theme, mirroring the HTML tokens in CSS. Slides read colors from the theme slots
// (text1 = dk1, background1 = lt1, ...), so in dark the "dk" slots hold the light ink. Text on the
// yellow highlight and the coral flag stays dark in both themes, like --on-hl.
const PPTX_THEMES = {
  light: {
    name: "Langfuse Foundations",
    colors: {
      dk1: "0A0A0A", lt1: "F7F7F3", dk2: "3D3D38", lt2: "EDEDE8",
      accent1: "FBFF81", accent2: "FF5D5F", accent3: "4E9CFF", accent4: "6B6B66", accent5: "D6D6CF", accent6: "FDFDFB",
      hlink: "3D3D38", folHlink: "3D3D38",
    },
    hlLine: "DADC2E", line: "D6D6CF", rule: "0A0A0A", onHl: "0A0A0A",
    titleBg: "tint", wordmark: "pptx-wordmark.png",
  },
  dark: {
    name: "Langfuse Foundations Dark",
    colors: {
      dk1: "EBEBEB", lt1: "121212", dk2: "CFCFCA", lt2: "212121",
      accent1: "FBFF81", accent2: "FF5D5F", accent3: "4E9CFF", accent4: "A3A39E", accent5: "34342F", accent6: "191919",
      hlink: "CFCFCA", folHlink: "CFCFCA",
    },
    hlLine: "C4C62E", line: "34342F", rule: "EBEBEB", onHl: "0A0A0A",
    titleBg: "paper", wordmark: "pptx-wordmark-white.png", // the dark HTML title drops the background image too
  },
};

async function buildPPTX(outPath, themeName) {
  const pptxgen = require("pptxgenjs");
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
  pres.title = deck.meta.title;
  // the file's author is whoever presents it: the name in front of the first " · " of meta.presenter
  pres.author = String(deck.meta.presenter || "").split(" · ")[0].trim() || deck.meta.title;
  const PT = PPTX_THEMES[themeName];
  // langfuse.com palette: warm neutrals, the Academy's yellow highlight, the logo's coral and blue
  const THEME = { name: PT.name, headFontFace: "Inter Tight", bodyFontFace: "Inter", colors: PT.colors };
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  const C = pres.SchemeColor;
  const INK = C.text1, INK2 = C.text2, PAPER = C.background1, TINT = C.background2;
  const HL = C.accent1, CORAL = C.accent2, BLUE = C.accent3, MUTED = C.accent4, LINE = C.accent5, CARD = C.accent6;
  const ON_HL = PT.onHl;
  const STAGE = { trace: INK, monitor: INK, datasets: INK, experiment: INK, evaluate: INK }; // one accent system, no per-step colors
  const MONO = "Geist Mono";
  const HL_LINE_HEX = PT.hlLine;
  const W = 13.333, M = 0.6, CW = W - 2 * M;
  const LINE_HEX = PT.line;
  const BODY_Y = 2.05;

  pres.defineSlideMaster({
    title: "Title",
    background: { color: PT.titleBg === "paper" ? PAPER : TINT },
    // altText is set on both logos because pptxgenjs otherwise writes the image's absolute path on the build machine
    // as its alt text, which puts a local folder name in the file and makes the .pptx differ from machine to machine
    objects: [{ image: { path: path.join(BRAND_DIR, PT.wordmark), altText: "Langfuse by ClickHouse", x: 0.8, y: 1.05, w: 3.3, h: 3.3 * 293 / 1100 } }],
  });
  pres.defineSlideMaster({
    title: "Content",
    background: { color: PAPER },
    objects: [
      { image: { path: path.join(BRAND_DIR, "pptx-icon.png"), altText: "Langfuse", x: M, y: 6.99, w: 0.26, h: 0.26 } },
      { placeholder: { options: { name: "title", type: "title", x: M, y: 0.8, w: CW, h: 1.05, fontSize: 30, bold: true, color: INK, align: "left", valign: "top", margin: 0, fontFace: THEME.headFontFace }, text: "" } },
    ],
    slideNumber: { x: W - M - 0.6, y: 6.98, w: 0.6, h: 0.3, fontSize: 11, color: MUTED, align: "right" },
  });

  const T = (slide, text, o) => slide.addText(text, { isTextBox: true, margin: 0, valign: "top", color: INK, fontSize: 16, ...o });
  const box = (slide, x, y, w, h, o = {}) =>
    slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.06, fill: { color: CARD }, line: { color: LINE, width: 0.75 }, ...o });
  // `code` spans become mono runs
  const runsCode = (str, base = {}) => {
    const out = [];
    String(str).split("`").forEach((p, i) => { if (p) out.push({ text: p, options: i % 2 ? { ...base, fontFace: MONO } : { ...base } }); });
    return out;
  };
  // One text box holding several paragraphs: [{ text, size, bold, color, after, caps, mono, italic, code }]
  const para = (parts) => {
    const out = [];
    parts.forEach((p, i) => {
      const base = { fontSize: p.size || 16, bold: !!p.bold, color: p.color || INK, paraSpaceAfter: p.after ?? 6 };
      if (p.caps) { base.charSpacing = 1; base.fontFace = MONO; }
      if (p.mono) base.fontFace = MONO;
      if (p.italic) base.italic = true;
      const rr = p.code ? runsCode(p.text, base) : [{ text: p.caps ? p.text.toUpperCase() : p.text, options: base }];
      if (i < parts.length - 1) rr[rr.length - 1].options.breakLine = true;
      out.push(...rr);
    });
    return out;
  };
  const label = (text, color = MUTED) => ({ text, size: 10.5, caps: true, color, after: 6 });
  const cardText = (slide, x, y, w, h, parts, o = {}) => T(slide, para(parts), { x: x + 0.3, y: y + 0.26, w: w - 0.6, h: h - 0.45, ...o });

  // The Academy's loop: five cards with ONLINE/OFFLINE tags, arrows, and the highlighted return lines.
  function loop(slide, x0, y0, w) {
    const s = w / 1000, { cw, y, h } = LOOP;
    const X = (vx) => x0 + vx * s, Y = (vy) => y0 + vy * s;
    const seg = (x, yy, ww, hh, end) => slide.addShape(pres.shapes.LINE, { x, y: yy, w: ww, h: hh, line: { color: HL_LINE_HEX, width: 2.25, ...(end ? { endArrowType: "triangle" } : {}) } });
    const lines = returnLines(); // the same lines the HTML draws
    lines.forEach((r) => {
      const retY = Y(r.y), xTo = X(r.x2), xFrom = X(r.x1);
      seg(xFrom, Y(y + h), 0, retY - Y(y + h));
      seg(xTo, retY, xFrom - xTo, 0);
      slide.addShape(pres.shapes.LINE, { x: xTo, y: Y(y + h) + 0.02, w: 0, h: retY - Y(y + h) - 0.02, flipV: true, line: { color: HL_LINE_HEX, width: 2.25, endArrowType: "triangle" } });
    });
    lines.forEach((r) => {
      const lx = X((r.x1 + r.x2) / 2 - r.lw / 2), ly = Y(r.y - 12);
      box(slide, lx, ly, r.lw * s, 24 * s, { rectRadius: 0.03, fill: { color: PAPER } });
      T(slide, r.label, { x: lx, y: ly, w: r.lw * s, h: 24 * s, fontSize: 8, fontFace: MONO, color: INK2, align: "center", valign: "middle", charSpacing: 1 });
    });
    STAGE_KEYS.forEach((k, i) => {
      const cx = X(cardX(i)), tile = deck.stageTiles[k];
      box(slide, cx, Y(y), cw * s, h * s, { rectRadius: 0.05 });
      const tag = tile.half.toUpperCase();
      T(slide, tag, { x: cx + 14 * s, y: Y(y + 14), w: (tag.length * 8.2 + 12) * s, h: 21 * s, fontSize: Math.min(7.5, Math.round(21 * s * 72 * 0.55 * 2) / 2), fontFace: MONO, color: ON_HL, fill: { color: HL }, align: "center", valign: "middle" });
      const small = s < 0.009; // title and closing slides draw the loop small: names only
      const tags = small ? [] : tileTags(tile.tags);
      T(slide, para([
        { text: stageLabel(k), size: Math.max(8, Math.round(21 * s * 72 * 0.72)), bold: true, after: 4 },
        ...tags.map((t) => ({ text: t, size: 7.5, mono: true, color: MUTED, after: 0 })),
      ]), { x: cx + 14 * s, y: Y(y + (small ? 60 : 70)), w: (cw - 20) * s, h: 98 * s });
      if (i < 4) slide.addShape(pres.shapes.LINE, { x: cx + (cw + 5) * s, y: Y(y + 90), w: (LOOP.gap - 11) * s, h: 0, line: { color: INK2, width: 1, endArrowType: "triangle" } });
    });
  }

  // meta.titleDiagram on the title slide, drawn like flowSVG. Node sub-labels are dropped at this
  // size, as the small loop drops its tags; the hub keeps its sub-label, packed narrower.
  function flow(slide, x0, y0, w, f) {
    const s = w / 1000, { cw, hubX, rightX, y, rh, labelY } = FLOW;
    const X = (vx) => x0 + vx * s, Y = (vy) => y0 + vy * s;
    const hubH = flowHubH(f);
    const arrow = (x1, x2, ay) => slide.addShape(pres.shapes.LINE, { x: X(x1), y: Y(ay), w: (x2 - x1) * s, h: 0, line: { color: INK2, width: 1, endArrowType: "triangle" } });
    const node = (x, ny, n) => {
      box(slide, X(x), Y(ny), cw * s, rh * s, { rectRadius: 0.05 });
      T(slide, n.title, { x: X(x + 14), y: Y(ny), w: (cw - 22) * s, h: rh * s, fontSize: 11, bold: true, valign: "middle" });
    };
    f.left.forEach((n, i) => { node(0, flowRowY(i), n); arrow(cw + 6, hubX - 6, flowRowY(i) + rh / 2); });
    f.right.forEach((n, i) => { node(rightX, flowRowY(i), n); arrow(hubX + cw + 6, rightX - 6, flowRowY(i) + rh / 2); });
    box(slide, X(hubX), Y(y), cw * s, hubH * s, { rectRadius: 0.05, line: { color: INK, width: 1.75 } });
    const tag = f.hub.tag.toUpperCase();
    T(slide, tag, { x: X(hubX + 16), y: Y(y + 16), w: (tag.length * 0.62 * 7.5 + 12) / 72, h: 24 * s, fontSize: 7.5, fontFace: MONO, color: ON_HL, fill: { color: HL }, align: "center", valign: "middle" });
    T(slide, para([
      { text: f.hub.title, size: 15, bold: true, after: 6 },
      ...packTags(f.hub.sub || "", 18).map((t) => ({ text: t, size: 8, mono: true, color: MUTED, after: 0 })),
    ]), { x: X(hubX + 16), y: Y(y + 70), w: (cw - 28) * s, h: (hubH - 80) * s });
    const fs = 7.5, lw = (f.sink.length * 0.62 * fs + 16) / 72, cx = X(hubX + cw / 2);
    slide.addShape(pres.shapes.LINE, { x: cx, y: Y(y + hubH), w: 0, h: Y(labelY - 1) - Y(y + hubH), line: { color: HL_LINE_HEX, width: 2.25, endArrowType: "triangle" } });
    box(slide, cx - lw / 2, Y(labelY), lw, 28 * s, { rectRadius: 0.03, fill: { color: PAPER } });
    T(slide, f.sink.toUpperCase(), { x: cx - lw / 2, y: Y(labelY), w: lw, h: 28 * s, fontSize: fs, fontFace: MONO, color: INK2, align: "center", valign: "middle", charSpacing: 1 });
  }

  function chrome(slide, s) {
    const ew = s.eyebrow.length * 0.103 + 0.24;
    T(slide, s.eyebrow.toUpperCase(), { x: M, y: 0.42, w: ew, h: 0.27, fontSize: 10.5, fontFace: MONO, color: ON_HL, fill: { color: HL }, align: "center", valign: "middle", charSpacing: 0.5 });
    if (s.tier === "extend") T(slide, UI.deepDive.toUpperCase(), { x: M + ew + 0.12, y: 0.42, w: 1.12, h: 0.27, fontSize: 10, fontFace: MONO, color: MUTED, line: { color: LINE, width: 0.75 }, align: "center", valign: "middle", charSpacing: 0.5 });
    slide.addText(s.title, { placeholder: "title" });
    T(slide, [{ text: `${UI.goDeeper}: `, options: {} }, { text: s.footer.label, options: { hyperlink: { url: s.footer.url }, color: INK2 } }], {
      x: M + 0.38, y: 7.0, w: 10, h: 0.26, fontSize: 11, color: MUTED, valign: "middle",
    });
    slide.addNotes(`${(s.tier === "core" ? UI.core : UI.deepDive).toUpperCase()} · ${s.minutes} min\n\n` + s.notes.join("\n\n"));
  }

  const bottomText = (slide, text, y, o = {}) => T(slide, text, { x: M, y, w: CW, h: 0.6, fontSize: 18, ...o });
  const cols = (n, gap) => { const w = (CW - (n - 1) * gap) / n; return [...Array(n)].map((_, i) => [M + i * (w + gap), w]); };

  const P = {
    contrast(slide, s) {
      const h = 3.3;
      cols(2, 0.35).forEach(([x, w], i) => {
        const c = i ? s.right : s.left;
        box(slide, x, BODY_Y, w, h);
        T(slide, c.label.toUpperCase(), { x: x + 0.3, y: BODY_Y + 0.28, w: w - 0.6, h: 0.28, fontSize: 10.5, fontFace: MONO, color: MUTED, charSpacing: 1 });
        const dy = BODY_Y + 1.25, dx = x + 0.4;
        if (i === 0) {
          slide.addShape(pres.shapes.LINE, { x: dx, y: dy, w: 2.6, h: 0, line: { color: MUTED, width: 2 } });
          slide.addShape(pres.shapes.OVAL, { x: dx + 2.6 - 0.09, y: dy - 0.09, w: 0.18, h: 0.18, fill: { color: INK }, line: { type: "none" } });
        } else {
          [-0.45, -0.15, 0.15, 0.45].forEach((off) => {
            slide.addShape(pres.shapes.LINE, { x: dx, y: Math.min(dy, dy + off), w: 2.6, h: Math.abs(off), flipV: off < 0, line: { color: MUTED, width: 2 } });
            slide.addShape(pres.shapes.OVAL, { x: dx + 2.6 - 0.07, y: dy + off - 0.07, w: 0.14, h: 0.14, fill: { color: INK }, line: { type: "none" } });
          });
        }
        slide.addShape(pres.shapes.OVAL, { x: dx - 0.09, y: dy - 0.09, w: 0.18, h: 0.18, fill: { color: INK }, line: { type: "none" } });
        T(slide, c.text, { x: x + 0.3, y: BODY_Y + 2.0, w: w - 0.6, h: 1.0, fontSize: 18 });
      });
      bottomText(slide, s.bottom, 5.75);
    },
    loop(slide, s) {
      loop(slide, M + 0.3, BODY_Y + 0.1, CW - 0.6);
      // the captions start below the loop's deepest return line and its label, which end near y 5.31
      cols(5, 0.25).forEach(([x, w], i) => {
        const st = s.steps[i];
        slide.addShape(pres.shapes.LINE, { x, y: 5.48, w, h: 0, line: { color: LINE_HEX, width: 1 } });
        T(slide, para([{ text: stageLabel(st.stage), size: 16, bold: true, after: 2 }, { text: st.text, size: 14, color: INK2 }]), { x, y: 5.6, w, h: 1.1 });
      });
    },
    split(slide, s) {
      const h = 3.45;
      cols(2, 0.35).forEach(([x, w], i) => {
        const c = s.cards[i];
        const col = c.stage ? STAGE[c.stage] : s.stage && s.stage !== "all" ? STAGE[s.stage] : MUTED;
        box(slide, x, BODY_Y, w, h);
        cardText(slide, x, BODY_Y, w, 2.3, [label(c.label, col), { text: c.head, size: 21, bold: true, after: 8 }, { text: c.text, size: 16 }]);
        const vy = BODY_Y + 2.35;
        if (c.visual === "sparkline") {
          const pts = [46, 42, 48, 36, 40, 30, 34, 26, 30, 20, 22];
          const vw = w - 0.6, step = vw / (pts.length - 1), sc = 0.75 / 50;
          for (let k = 0; k < pts.length - 1; k++) {
            const x1 = x + 0.3 + k * step, y1 = vy + pts[k] * sc, y2 = vy + pts[k + 1] * sc;
            slide.addShape(pres.shapes.LINE, { x: x1, y: Math.min(y1, y2), w: step, h: Math.abs(y2 - y1) || 0.001, flipV: y2 < y1, line: { color: BLUE, width: 2.5 } });
          }
        } else if (c.visual === "flag") {
          box(slide, x + 0.3, vy + 0.15, w - 0.6, 0.55, { fill: { color: PAPER } });
          T(slide, [{ text: "trace ", options: { fontFace: MONO, color: col } }, { text: UI.flagRow, options: { fontFace: MONO } }], { x: x + 0.45, y: vy + 0.28, w: w - 2.55, h: 0.32, fontSize: 11.5 });
          box(slide, x + w - 1.95, vy + 0.25, 1.5, 0.35, { fill: { color: CORAL }, line: { type: "none" }, rectRadius: 0.03 });
          T(slide, UI.flag.toUpperCase(), { x: x + w - 1.95, y: vy + 0.29, w: 1.5, h: 0.28, fontSize: 10, fontFace: MONO, color: ON_HL, align: "center" });
        }
      });
      if (s.bottom) bottomText(slide, s.bottom, 5.8);
    },
    tree(slide, s) {
      const col = STAGE.trace;
      const lw = 7.7, x = M;
      box(slide, x, BODY_Y, lw, 4.3);
      const max = s.root.dur;
      const row = (o, y, indent, root) => {
        const cx = x + 0.3 + indent;
        box(slide, cx, y + 0.06, 1.2, 0.32, { rectRadius: 0.04, fill: { color: root ? HL : CARD }, line: root ? { type: "none" } : { color: LINE, width: 0.75 } });
        T(slide, o.type, { x: cx, y: y + 0.1, w: 1.2, h: 0.26, fontSize: 11, fontFace: MONO, color: root ? ON_HL : INK2, align: "center" });
        const nameParts = [{ text: o.name, size: 14, mono: true, bold: !!root, after: 1 }];
        if (o.meta) nameParts.push({ text: o.meta, size: 11, color: MUTED });
        T(slide, para(nameParts), { x: cx + 1.35, y: y + 0.07, w: 3.3 - indent, h: o.meta ? 0.6 : 0.3 });
        const bx = x + 4.95, bw = 1.9;
        box(slide, bx, y + 0.16, bw, 0.12, { rectRadius: 0.02, fill: { color: TINT }, line: { type: "none" } });
        box(slide, bx, y + 0.16, Math.max(0.06, (bw * o.dur) / max), 0.12, { rectRadius: 0.02, fill: { color: BLUE }, line: { type: "none" } });
        T(slide, `${o.dur}s`, { x: bx + bw + 0.1, y: y + 0.09, w: 0.55, h: 0.28, fontSize: 12, fontFace: MONO, color: MUTED, align: "right" });
      };
      let y = BODY_Y + 0.25;
      row(s.root, y, 0, true);
      y += 0.62;
      slide.addShape(pres.shapes.LINE, { x: x + 0.5, y, w: 0, h: 3.1, line: { color: LINE_HEX, width: 1.25 } });
      s.children.forEach((c) => { row(c, y, 0.4); y += c.meta ? 0.85 : 0.62; });
      const rx = M + lw + 0.4, rw = CW - lw - 0.4;
      const parts = [label(UI.obsTypes, col)];
      s.types.forEach(([t, d]) => { parts.push({ text: t, size: 14, mono: true, color: col, after: 1 }); parts.push({ text: d, size: 14, color: MUTED, after: 10 }); });
      parts.push({ text: s.caption, size: 14, color: MUTED });
      T(slide, para(parts), { x: rx, y: BODY_Y + 0.05, w: rw, h: 4.25 });
    },
    sessions(slide, s) {
      // taller cards for longer trees; the Academy's four-line trees keep the original 2.9 in
      const n = Math.max(...s.trees.map((t) => t.lines.length));
      const h = Math.max(2.9, 0.95 + n * 0.29);
      cols(2, 0.35).forEach(([x, w], i) => {
        const t = s.trees[i];
        box(slide, x, BODY_Y, w, h);
        T(slide, para([label(t.label), ...t.lines.map((l, k) => ({ text: l, size: 14, mono: true, after: k === 0 ? 8 : 4 }))]), { x: x + 0.3, y: BODY_Y + 0.28, w: w - 0.6, h: h - 0.5 });
      });
      bottomText(slide, s.bottom, Math.max(5.35, BODY_Y + h + 0.35));
    },
    cards(slide, s) {
      const col = STAGE[s.stage], h = 3.45;
      cols(s.cards.length, 0.28).forEach(([x, w], i) => {
        const c = s.cards[i];
        box(slide, x, BODY_Y, w, h);
        T(slide, para([{ text: c.head, size: 18, bold: true, color: col, after: 8 }, { text: c.text, size: 15 }]), { x: x + 0.25, y: BODY_Y + 0.25, w: w - 0.5, h: 1.95 });
        slide.addShape(pres.shapes.LINE, { x: x + 0.25, y: BODY_Y + 2.3, w: w - 0.5, h: 0, line: { color: LINE_HEX, width: 1 } });
        T(slide, para([{ text: UI.example, size: 10, bold: true, caps: true, color: MUTED, after: 3 }, { text: c.example, size: 15, bold: true }]), { x: x + 0.25, y: BODY_Y + 2.42, w: w - 0.5, h: 0.95 });
      });
      bottomText(slide, s.bottom, 5.8);
    },
    groups(slide, s) {
      cols(3, 0.3).forEach(([x, w], i) => {
        const g = s.groups[i];
        box(slide, x, BODY_Y, w, 1.85);
        cardText(slide, x, BODY_Y, w, 1.85, [{ text: g.head, size: 20, bold: true, color: STAGE[s.stage], after: 8 }, { text: g.text, size: 16 }]);
      });
      T(slide, s.chipsLabel.toUpperCase(), { x: M, y: 4.32, w: 4, h: 0.28, fontSize: 10.5, fontFace: MONO, color: MUTED, charSpacing: 1 });
      s.chips.forEach((c, i) => {
        const x = M + i * 2.05;
        box(slide, x, 4.68, 1.85, 0.44, { rectRadius: 0.03, fill: { color: CARD }, line: { color: LINE, width: 0.75 } });
        T(slide, c, { x, y: 4.76, w: 1.85, h: 0.3, fontSize: 14, align: "center" });
      });
      bottomText(slide, s.bottom, 5.75);
    },
    steps(slide, s) {
      const n = s.steps.length, gap = 0.25, col = STAGE[s.stage], d = 0.52;
      cols(n, gap).forEach(([x, w], i) => {
        const [h, t] = s.steps[i];
        if (i < n - 1) slide.addShape(pres.shapes.LINE, { x: x + d + 0.1, y: BODY_Y + 0.25 + d / 2, w: w + gap - d - 0.2, h: 0, line: { color: LINE_HEX, width: 1.25 } });
        slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: BODY_Y + 0.25, w: d, h: d, rectRadius: 0.04, fill: { color: INK }, line: { type: "none" } });
        T(slide, String(i + 1), { x, y: BODY_Y + 0.25 + 0.12, w: d, h: 0.3, fontSize: 15, fontFace: MONO, color: PAPER, align: "center" });
        T(slide, para([{ text: h, size: 17, bold: true, after: 4 }, { text: t, size: 15, color: MUTED }]), { x, y: BODY_Y + 1.0, w, h: 1.4 });
      });
      box(slide, M, 4.95, CW, 1.15, { fill: { color: HL }, line: { type: "none" } });
      T(slide, s.bottom, { x: M + 0.35, y: 5.22, w: CW - 0.7, h: 0.65, fontSize: 18, color: ON_HL });
    },
    item(slide, s) {
      const lw = 5.5, col = STAGE[s.stage];
      s.fields.forEach(([f, req, d], i) => {
        const y = BODY_Y + 0.05 + i * 0.85;
        const isReq = req === UI.required;
        T(slide, [{ text: f, options: { fontFace: MONO, color: col, fontSize: 16 } }, { text: `   ${req.toUpperCase()}`, options: { fontSize: 10, bold: true, color: isReq ? col : MUTED, charSpacing: 1, breakLine: true } }, { text: d, options: { fontSize: 15 } }], { x: M, y, w: lw, h: 0.72 });
      });
      T(slide, s.patternsLabel.toUpperCase(), { x: M, y: 4.75, w: lw, h: 0.28, fontSize: 10.5, fontFace: MONO, color: MUTED, charSpacing: 1 });
      s.patterns.forEach((p, i) => {
        const x = M + (i % 2) * 2.8, y = 5.12 + Math.floor(i / 2) * 0.55;
        box(slide, x, y, 2.7, 0.42, { rectRadius: 0.03, fill: { color: CARD }, line: { color: LINE, width: 0.75 } });
        T(slide, p, { x, y: y + 0.09, w: 2.7, h: 0.28, fontSize: 12.5, align: "center" });
      });
      const rx = M + lw + 0.45, rw = CW - lw - 0.45;
      box(slide, rx, BODY_Y, rw, 4.65);
      T(slide, s.json, { x: rx + 0.3, y: BODY_Y + 0.25, w: rw - 0.6, h: 4.2, fontSize: 13, fontFace: MONO, lineSpacingMultiple: 1.15 });
    },
    "criteria-table"(slide, s) {
      const lw = 5.0, col = STAGE[s.stage];
      const parts = [];
      s.criteria.forEach(([h, t]) => { parts.push({ text: h, size: 19, bold: true, color: col, after: 3 }); parts.push({ text: t, size: 16, color: MUTED, after: 20 }); });
      T(slide, para(parts), { x: M, y: BODY_Y + 0.05, w: lw, h: 3.6 });
      tablePPTX(slide, s.table, M + lw + 0.5, BODY_Y, CW - lw - 0.5, [3.9, CW - lw - 0.5 - 3.9], { lastRight: true });
    },
    "steps-rules"(slide, s) {
      const col = STAGE[s.stage];
      cols(s.steps.length, 0.14).forEach(([x, w], i) => {
        box(slide, x, BODY_Y, w, 1.55);
        slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x + 0.18, y: BODY_Y + 0.18, w: 0.36, h: 0.36, rectRadius: 0.03, fill: { color: INK }, line: { type: "none" } });
        T(slide, String(i + 1), { x: x + 0.18, y: BODY_Y + 0.25, w: 0.36, h: 0.24, fontSize: 11, fontFace: MONO, color: PAPER, align: "center" });
        T(slide, s.steps[i], { x: x + 0.15, y: BODY_Y + 0.62, w: w - 0.25, h: 0.85, fontSize: 13.5, bold: true });
      });
      box(slide, M, 3.85, CW, 2.45);
      T(slide, s.rulesLabel.toUpperCase(), { x: M + 0.35, y: 4.1, w: 5, h: 0.28, fontSize: 10.5, fontFace: MONO, color: MUTED, charSpacing: 1 });
      const half = Math.ceil(s.rules.length / 2);
      [s.rules.slice(0, half), s.rules.slice(half)].forEach((list, k) => {
        T(slide, list.map((r, i) => ({ text: r, options: { bullet: true, breakLine: i < list.length - 1 } })), {
          x: M + 0.35 + k * (CW / 2), y: 4.55, w: CW / 2 - 0.6, h: 1.6, fontSize: 16, paraSpaceAfter: 10,
        });
      });
    },
    equation(slide, s) {
      const col = STAGE[s.stage];
      const boxes = [...s.terms, s.result];
      const bw = 2.45, rw = 3.0, opw = 0.55, y = BODY_Y + 0.15, h = 0.95;
      let x = M;
      boxes.forEach((b, i) => {
        const last = i === boxes.length - 1, w = last ? rw : bw;
        box(slide, x, y, w, h, last ? { fill: { color: HL }, line: { color: INK, width: 1 } } : {});
        T(slide, b, { x, y: y + 0.27, w, h: 0.4, fontSize: 20, bold: true, fontFace: THEME.headFontFace, align: "center", color: last ? ON_HL : INK });
        x += w;
        if (!last) { T(slide, i === boxes.length - 2 ? "=" : "+", { x, y: y + 0.2, w: opw, h: 0.5, fontSize: 26, color: MUTED, align: "center" }); x += opw; }
      });
      T(slide, s.chipsLabel.toUpperCase(), { x: M, y: 3.65, w: 5, h: 0.28, fontSize: 10.5, fontFace: MONO, color: MUTED, charSpacing: 1 });
      const cw = [1.3, 1.4, 1.45, 1.85, 2.75];
      let cx = M;
      s.chips.forEach((c, i) => {
        box(slide, cx, 4.02, cw[i], 0.46, { rectRadius: 0.03, fill: { color: CARD }, line: { color: LINE, width: 0.75 } });
        T(slide, c, { x: cx, y: 4.11, w: cw[i], h: 0.3, fontSize: 15, align: "center" });
        cx += cw[i] + 0.18;
      });
      bottomText(slide, s.bottom, 5.35, { h: 0.9 });
    },
    methods(slide, s) {
      const col = STAGE[s.stage], h = 3.45;
      cols(3, 0.3).forEach(([x, w], i) => {
        const c = s.cards[i];
        box(slide, x, BODY_Y, w, h);
        cardText(slide, x, BODY_Y, w, h, [
          { text: c.head, size: 20, bold: true, color: col, after: 12 },
          { text: UI.goodFor, size: 10, bold: true, caps: true, color: MUTED, after: 3 }, { text: c.good, size: 15, after: 14 },
          { text: UI.limit, size: 10, bold: true, caps: true, color: MUTED, after: 3 }, { text: c.limit, size: 15 },
        ]);
      });
      bottomText(slide, s.bottom, 5.8);
    },
    matrix(slide, s) {
      const rhw = 1.9, cw = 2.85, gap = 0.18;
      s.cols.forEach((c, j) => T(slide, c, { x: M + rhw + j * (cw + gap), y: BODY_Y, w: cw, h: 0.32, fontSize: 14, bold: true }));
      s.rows.forEach((r, i) => {
        const y = BODY_Y + 0.5 + i * 1.6;
        T(slide, r, { x: M, y: y + 0.55, w: rhw - 0.15, h: 0.35, fontSize: 14, bold: true });
        s.cells[i].forEach((c, j) => {
          const x = M + rhw + j * (cw + gap);
          box(slide, x, y, cw, 1.42);
          T(slide, c, { x: x + 0.22, y: y + 0.22, w: cw - 0.44, h: 1.0, fontSize: 15, valign: "middle" });
        });
      });
      const sx = M + rhw + 2 * (cw + gap) + 0.3, sw = W - M - sx;
      s.side.forEach((d, i) => {
        const y = BODY_Y + 0.5 + i * 1.6;
        box(slide, sx, y, sw, 1.42, { fill: { color: TINT } });
        T(slide, para([{ text: d.head, size: 18, bold: true, color: STAGE[s.stage], after: 6 }, { text: d.text, size: 15 }]), { x: sx + 0.25, y: y + 0.2, w: sw - 0.5, h: 1.1 });
      });
    },
    roles(slide, s) {
      const col = STAGE[s.stage];
      cols(3, 0.3).forEach(([x, w], i) => {
        const r = s.roles[i];
        box(slide, x, BODY_Y, w, 1.85);
        cardText(slide, x, BODY_Y, w, 1.85, [{ text: r.head, size: 20, bold: true, color: col, after: 8 }, { text: r.text, size: 16 }]);
      });
      T(slide, s.filtersLabel.toUpperCase(), { x: M, y: 4.3, w: 6, h: 0.28, fontSize: 10.5, fontFace: MONO, color: MUTED, charSpacing: 1 });
      cols(3, 0.3).forEach(([x, w], i) => {
        box(slide, x, 4.7, w, 1.0, { fill: { color: PAPER }, line: { color: LINE, width: 0.75, dashType: "dash" } });
        T(slide, s.filters[i], { x: x + 0.3, y: 4.88, w: w - 0.6, h: 0.65, fontSize: 16, valign: "middle" });
      });
    },
    "rules-anatomy"(slide, s) {
      const lw = 6.2, col = STAGE[s.stage];
      const parts = [];
      s.rules.forEach(([h, t]) => { parts.push({ text: h, size: 16, bold: true, color: col, after: 2 }); parts.push({ text: t, size: 14, color: MUTED, after: 12 }); });
      T(slide, para(parts), { x: M, y: BODY_Y, w: lw, h: 3.4 });
      const rx = M + lw + 0.4, rw = CW - lw - 0.4;
      box(slide, rx, BODY_Y, rw, 3.25);
      T(slide, s.anatomyLabel.toUpperCase(), { x: rx + 0.3, y: BODY_Y + 0.25, w: rw - 0.6, h: 0.28, fontSize: 10.5, fontFace: MONO, color: MUTED, charSpacing: 1 });
      T(slide, s.anatomy.map((a, i) => ({ text: a, options: { bullet: { type: "number" }, breakLine: i < s.anatomy.length - 1 } })), {
        x: rx + 0.3, y: BODY_Y + 0.65, w: rw - 0.6, h: 2.45, fontSize: 15, paraSpaceAfter: 6,
      });
      bottomText(slide, s.bottom, 5.6, { h: 0.7 });
    },
    "loop-close"(slide, s) {
      loop(slide, M, BODY_Y + 0.55, 6.9);
      const rx = 8.0, rw = W - M - rx;
      s.points.forEach((p, i) => {
        const y = BODY_Y + 0.4 + i * 1.25;
        slide.addShape(pres.shapes.LINE, { x: rx, y, w: 0, h: 0.95, line: { color: HL_LINE_HEX, width: 3 } });
        T(slide, p, { x: rx + 0.25, y: y + 0.02, w: rw - 0.25, h: 0.95, fontSize: 19 });
      });
    },
    table(slide, s) {
      // colWeights (fractions of the content width) for tables that aren't the four-column phase table
      tablePPTX(slide, s.table, M, BODY_Y, CW, s.colWeights ? s.colWeights.map((f) => f * CW) : [1.95, 2.95, 4.4, CW - 1.95 - 2.95 - 4.4]);
    },
    "now-later"(slide, s) {
      const h = 3.1;
      cols(2, 0.35).forEach(([x, w], i) => {
        const c = s.columns[i];
        box(slide, x, BODY_Y, w, h);
        T(slide, c.head, { x: x + 0.3, y: BODY_Y + 0.28, w: w - 0.6, h: 0.42, fontSize: 20, bold: true });
        const items = [];
        c.items.forEach((it, k) => {
          const rr = runsCode(it, {});
          rr[0].options.bullet = true;
          rr[rr.length - 1].options.breakLine = k < c.items.length - 1;
          items.push(...rr);
        });
        T(slide, items, { x: x + 0.3, y: BODY_Y + 0.85, w: w - 0.6, h: 2.0, fontSize: 16, paraSpaceAfter: 8 });
      });
      bottomText(slide, s.bottom, 5.5, { h: 0.8 });
    },
    demo(slide, s) {
      const h = 1.5;
      const key = (name) => Object.keys(deck.stages).find((k) => deck.stages[k] === name);
      s.items.forEach(([name, stage, ref], i) => {
        const [x, w] = cols(3, 0.3)[i % 3], y = BODY_Y + Math.floor(i / 3) * (h + 0.25);
        box(slide, x, y, w, h);
        T(slide, para([label(stage, STAGE[key(stage)]), { text: name, size: 18, bold: true, after: 4 }, { text: `${UI.slide} ${slideNo(ref)}`, size: 13, color: MUTED }]), { x: x + 0.3, y: y + 0.2, w: w - 0.6, h: h - 0.3 });
      });
      T(slide, [{ text: s.link.label, options: { hyperlink: { url: s.link.url }, color: INK } }], { x: M, y: 5.55, w: CW, h: 0.45, fontSize: 20, bold: true });
    },
    glossary(slide, s) {
      const half = Math.ceil(s.terms.length / 2), cw = (CW - 0.5) / 2;
      [s.terms.slice(0, half), s.terms.slice(half)].forEach((list, k) => {
        const rr = [];
        list.forEach(([t, d], i) => {
          rr.push({ text: t, options: { bold: true } });
          rr.push({ text: `: ${d}`, options: { color: MUTED, breakLine: i < list.length - 1 } });
        });
        T(slide, rr, { x: M + k * (cw + 0.5), y: BODY_Y - 0.1, w: cw, h: 4.85, fontSize: 13, paraSpaceAfter: 5 });
      });
    },
    links(slide, s) {
      // six or more links tighten up so the last row clears the footer
      const step = s.links.length > 5 ? 0.7 : 0.78;
      s.links.forEach(([n, d, u], i) => {
        const y = BODY_Y + i * step;
        T(slide, [{ text: n, options: { hyperlink: { url: u }, color: INK, bold: true } }], { x: M, y, w: 4.2, h: 0.42, fontSize: 19 });
        T(slide, d, { x: M + 4.4, y: y + 0.06, w: CW - 4.4, h: 0.4, fontSize: 15, color: MUTED });
        slide.addShape(pres.shapes.LINE, { x: M, y: y + 0.62, w: CW, h: 0, line: { color: LINE_HEX, width: 1 } });
      });
    },
  };

  function tablePPTX(slide, t, x, y, w, colW, o = {}) {
    const hdr = t.header.map((h, j) => ({
      text: h.toUpperCase(),
      options: { fontFace: MONO, fontSize: 10, color: MUTED, charSpacing: 0.5, border: [{ type: "none" }, { type: "none" }, { pt: 1.25, color: PT.rule }, { type: "none" }], align: o.lastRight && j === t.header.length - 1 ? "right" : "left" },
    }));
    const body = t.rows.map((r) =>
      r.map((c, j) => ({
        text: runsCode(c, {}),
        options: { bold: j === 0, color: INK, border: [{ type: "none" }, { type: "none" }, { pt: 1, color: LINE_HEX }, { type: "none" }], align: o.lastRight && j === r.length - 1 ? "right" : "left", valign: "top" },
      }))
    );
    // Row heights sized from each row's longest cell. PowerPoint and Google Slides grow a row to fit its text, but
    // Keynote keeps the height it is given, so a cell that wraps would spill into the next row. Estimate: Inter at
    // 14pt, ~0.5 em a character (0.54 bold), 1.2 line height, 18pt of cell padding, 8pt right margin. It errs tall.
    const wrapLines = (text, wIn, bold) => {
      const cpl = Math.max(1, Math.floor((wIn * 72 - 8) / (14 * (bold ? 0.54 : 0.5))));
      let lines = 1, used = 0;
      String(text).replace(/`/g, "").split(/\s+/).filter(Boolean).forEach((word) => {
        if (used && used + 1 + word.length > cpl) { lines += 1; used = word.length; } else used += (used ? 1 : 0) + word.length;
      });
      return lines;
    };
    const rowH = t.rows.map((r) => Math.max(0.46, 0.25 + (14 * 1.2 / 72) * Math.max(...r.map((c, j) => wrapLines(c, colW[j], j === 0)))));
    slide.addTable([hdr, ...body], { x, y, w, colW, rowH: [0.38, ...rowH], fontSize: 14, fontFace: THEME.bodyFontFace, margin: [9, 8, 9, 0], autoPage: false });
  }

  // sections follow the loop
  const SEC = UI.sections;
  const sectionOf = (s) =>
    s.section ? s.section
    : s.stage && s.stage !== "all" ? stageLabel(s.stage)
    : ["example-support", "example-dj", "demo"].includes(s.id) ? SEC.examples
    : s.id === "close" ? SEC.close
    : ["glossary", "next"].includes(s.id) ? SEC.reference
    : SEC.opening;
  let lastSection = null;
  deck.slides.forEach((s) => {
    const sec = sectionOf(s);
    if (sec !== lastSection) { pres.addSection({ title: sec }); lastSection = sec; }
    if (s.layout === "title") {
      const slide = pres.addSlide({ masterName: "Title", sectionTitle: sec });
      T(slide, para([
        { text: deck.meta.title, size: 50, bold: true, after: 12 },
        { text: deck.meta.subtitle, size: 20, color: INK2, after: 34 },
        { text: deck.meta.presenter, size: 12, mono: true, color: MUTED },
      ]), { x: 0.8, y: 2.35, w: 5.6, h: 3.4, fontFace: THEME.headFontFace });
      if (deck.meta.titleDiagram) flow(slide, 6.75, 2.45, 5.95, deck.meta.titleDiagram);
      else loop(slide, 6.75, 2.45, 5.95);
      T(slide, [{ text: `${UI.goDeeper}: `, options: {} }, { text: s.footer.label, options: { hyperlink: { url: s.footer.url }, color: INK2 } }], { x: 0.8, y: 7.0, w: 8, h: 0.26, fontSize: 11, color: MUTED, valign: "middle" });
      slide.addNotes(`${UI.core.toUpperCase()} · ${s.minutes} min\n\n` + s.notes.join("\n\n"));
      return;
    }
    const slide = pres.addSlide({ masterName: "Content", sectionTitle: sec });
    chrome(slide, s);
    P[s.layout](slide, s);
  });

  await pres.writeFile({ fileName: outPath, compression: true });
  await writeThemeColors(outPath, THEME);
}

// pptxgenjs sets the theme fonts but leaves Office's stock palette in theme1.xml, so scheme colors
// would resolve to Office blue and orange. Write the deck's twelve colors into the theme part.
async function writeThemeColors(file, theme) {
  const JSZip = require(require.resolve("jszip", { paths: [require.resolve("pptxgenjs")] }));
  const zip = await JSZip.loadAsync(fs.readFileSync(file));
  const part = "ppt/theme/theme1.xml";
  let xml = await zip.file(part).async("string");
  for (const [slot, hex] of Object.entries(theme.colors)) {
    if (!/^[0-9A-F]{6}$/i.test(hex)) throw new Error(`theme color ${slot}=${hex} is not six hex digits`);
    const re = new RegExp(`<a:${slot}>[\\s\\S]*?</a:${slot}>`);
    if (!re.test(xml)) throw new Error(`theme slot ${slot} not found in ${part}`);
    xml = xml.replace(re, `<a:${slot}><a:srgbClr val="${hex.toUpperCase()}"/></a:${slot}>`);
  }
  xml = xml.replace(/(<a:theme [^>]*name=")[^"]*(")/, `$1${theme.name}$2`).replace(/(<a:clrScheme name=")[^"]*(")/, `$1${theme.name}$2`);
  zip.file(part, xml);
  fs.writeFileSync(file, await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
}

// ---------------------------------------------------------------- main

(async () => {
  // English only unless --lang says otherwise: "es" for the Spanish edition, "en,es" for both.
  const li = process.argv.indexOf("--lang");
  const langs = li > -1 ? String(process.argv[li + 1] || "").split(",") : ["en"];
  // --presenter "Name · Role" replaces meta.presenter for this build only (the title slide and the .pptx author),
  // so someone else can present the deck without editing the content file.
  const pi = process.argv.indexOf("--presenter");
  const presenter = pi > -1 ? String(process.argv[pi + 1] || "").trim() : null;
  if (pi > -1 && (!presenter || presenter.startsWith("--"))) throw new Error('--presenter needs a value, for example --presenter "Ada Lovelace · Training"');
  for (const l of langs) {
    if (!LANGS[l]) throw new Error(`--lang: en, es, or en,es (got '${process.argv[li + 1]}')`);
    if (!fs.existsSync(path.join(HERE, LANGS[l].file))) throw new Error(`${LANGS[l].file} not found in ${HERE}`);
  }
  for (const l of langs) {
    LANG = l;
    UI = STRINGS[l];
    deck = JSON.parse(fs.readFileSync(path.join(HERE, LANGS[l].file), "utf8"));
    if (presenter) deck.meta.presenter = presenter;
    if (!/^\d{4}-\d{2}-\d{2}$/.test(deck.meta.date || "")) throw new Error(`${LANGS[l].file}: meta.date must be YYYY-MM-DD`);
    STEM = deck.meta.stem || DEFAULT_STEM;
    const OUTPUT_RE = outputRe(STEM);
    const base = `${deck.meta.date}-${STEM}${LANGS[l].suffix}`;
    for (const f of fs.readdirSync(HERE)) {
      const m = f.match(OUTPUT_RE);
      if (!m || (m[2] || "") !== LANGS[l].suffix) continue;
      const unthemedPPTX = m[4] === "pptx" && !m[3]; // the single .pptx from before the light and dark split
      if (m[1] !== deck.meta.date || unthemedPPTX) { fs.unlinkSync(path.join(HERE, f)); console.log("removed stale", f); }
    }
    for (const theme of ["light", "dark"]) {
      const out = path.join(HERE, `${base}-${theme}.html`);
      fs.writeFileSync(out, buildHTML(theme));
      console.log("wrote", path.basename(out));
    }
    if (!process.argv.includes("--html-only")) {
      for (const theme of ["light", "dark"]) {
        const pptxOut = path.join(HERE, `${base}-${theme}.pptx`);
        await buildPPTX(pptxOut, theme);
        console.log("wrote", path.basename(pptxOut), fs.statSync(pptxOut).size, "bytes");
      }
    }
  }
})().catch((e) => { console.error(e); process.exit(1); });
