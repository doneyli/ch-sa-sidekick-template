#!/usr/bin/env python3
"""Render the POV kickoff deck from pov.json: six slides, every one generated from the same data as the POV
document and the tracker, so the deck cannot drift from them.

    1 Title          customer, POV window, presenter
    2 Use case       the use case, the top journeys to support first, what we know already
    3 Goals          business value outcomes and how the customer will know
    4 Timeline       the timeline rows, titled with the weeks to the readout
    5 Criteria       success criteria at a high level: ID, criterion, status (measures in the notes)
    6 Next steps     open customer-side prereqs and Log items, soonest first; our side and the decision in the notes

Slide 2's text comes from the optional `deck` block in pov.json; without that block there is no deck.
Speaker notes are generated from the data, plus any extra notes in deck.notes.<slide id>.

The slides use the langfuse-academy-deck layouts and builder: light and dark HTML and .pptx, then a PDF.
Output goes to <pov folder>/deck/: deck.json (deck.es.json when pov.json has "lang": "es") and the built files.
deck.json is a build product: never hand-edit it. Change pov.json and re-render.

    uv run --with python-docx --with openpyxl python render_deck.py <pov.json> [--check] [--no-pdf]

render_pov.py calls this on every render when pov.json has a deck block.
--check   validate pov.json and the deck block, write nothing
--no-pdf  skip the PDF and contact sheets (headless Chrome)
Exit codes: 0 ok, 1 validation or deck checks failed, 2 usage or build failure.
"""
import argparse
import datetime as dt
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import render_pov as rp  # noqa: E402

# In the repo the deck builder and the loop's stage tiles come from the langfuse-academy-deck skill. The packaged
# zip for claude.ai (scripts/package_skill.sh) carries a copy in deck-builder/, which wins when present.
BUNDLED = HERE.parent / "deck-builder"
REPO = HERE.parents[3] if len(HERE.parents) > 3 else HERE.parent
ACADEMY = BUNDLED / "scripts" if (BUNDLED / "scripts" / "build.sh").exists() else REPO / ".claude/skills/langfuse-academy-deck/scripts"
ACADEMY_CONTENT = REPO / "langfuse-assets/customer-enablement/academy-foundations"
ISO = re.compile(r"\d{4}-\d{2}-\d{2}")
DECK_KEYS = {"title", "use_case", "journeys", "journeys_head", "known", "question", "notes"}
SLIDE_IDS = ["title", "use-case", "goals", "timeline", "criteria", "next"]
MAX_ASKS = 8
LOOP = "https://langfuse.com/academy/ai-engineering-loop"

MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
           "noviembre", "diciembre"],
}
WEEKS_WORD = {
    "en": ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"],
    "es": ["cero", "una", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce"],
}

UI = {
    "en": {
        "file": "deck.json",
        "title": "Langfuse Proof of Value",
        "range": "{a} to {b}",
        "sections": ("Opening", "Plan"),
        "use_case": {"eyebrow": "The use case", "journeys": "Top journeys to support first",
                     "known": "What we know already",
                     "ask": "Which 2 or 3 journeys come first? We confirm them today.",
                     "confirm": "Confirm today: the environment, the instrumentation approach, sample data, and who does the work."},
        "goals": {"eyebrow": "Goals", "title": "What you get if the POV passes",
                  "header": ["Goal", "How you'll know", "Criterion"]},
        "timeline": {"eyebrow": "Timeline", "title": "{Weeks} weeks to a {readout} readout",
                     "title_nodate": "The plan to the readout", "header": ["When", "Focus", "Criteria"]},
        "criteria": {"eyebrow": "Success criteria", "title": "What we'll measure ourselves on",
                     "header": ["ID", "Success criterion", "Status"], "musts": "Musts passing", "of": "{a} of {b}"},
        "next": {"eyebrow": "Next steps", "title": "What we need from you, and by when",
                 "header": ["ID", "What we need", "Owner", "By"]},
        "status": {"Agreed": "Agreed", "Proposed": "Proposed"},
        "n_window": "{Weeks} weeks, with a readout on {readout}.",
        "n_agenda": "Agenda: the use case and what we know, your goals, the timeline, success criteria, next steps.",
        "n_all_proposed": "All {n} {noun} are proposed until you confirm them.",
        "n_all_agreed": "All {n} {noun} are agreed.",
        "n_mixed": "{a} of {n} {noun} agreed; the rest are proposed.",
        "noun_goals": "goals", "noun_criteria": "criteria",
        "n_open": "Still open: {text}, due {date} ({log}).",
        "n_bi": "{outcome}: measured in your BI, joined on session and user IDs.",
        "n_delivered": "Already delivering: {item}.",
        "n_measure": "{id}: {measure}.",
        "n_rule": "Go means: {rule}",
        "n_owner": "{owner} owns these on your side.",
        "n_more": "Also open on your side: {items}.",
        "n_ours": "On our side: {items}.",
        "n_item": "{text} ({id}, {owner}, {date})",
        "n_readout": "Readout: {readout}.",
        "n_makers": "Decision makers: {makers}",
        "n_tracker": "Shared tracker: {url}",
        "n_weeks_from": "Counted from {start} to the readout on {readout}.",
    },
    "es": {
        "file": "deck.es.json",
        "title": "Proof of Value de Langfuse",
        "range": "{a} a {b}",
        "sections": ("Apertura", "Plan"),
        "use_case": {"eyebrow": "El caso de uso", "journeys": "Los journeys que van primero",
                     "known": "Lo que ya sabemos",
                     "ask": "¿Cuáles 2 o 3 journeys van primero? Los confirmamos hoy.",
                     "confirm": "Confirmar hoy: el ambiente, el enfoque de instrumentación, los datos de muestra y quién hace el trabajo."},
        "goals": {"eyebrow": "Objetivos", "title": "Lo que obtienen si la POV cumple",
                  "header": ["Objetivo", "Cómo lo sabrán", "Criterio"]},
        "timeline": {"eyebrow": "Cronograma", "title": "{Weeks} semanas hasta el cierre del {readout}",
                     "title_nodate": "El plan hasta el cierre", "header": ["Cuándo", "Foco", "Criterios"]},
        "criteria": {"eyebrow": "Criterios de éxito", "title": "Con qué nos vamos a medir",
                     "header": ["ID", "Criterio de éxito", "Estado"], "musts": "Obligatorios que cumplen",
                     "of": "{a} de {b}"},
        "next": {"eyebrow": "Próximos pasos", "title": "Lo que necesitamos de ustedes, y para cuándo",
                 "header": ["ID", "Qué necesitamos", "Responsable", "Fecha"]},
        "status": {"Agreed": "Acordado", "Proposed": "Propuesto"},
        "n_window": "{Weeks} semanas, con cierre el {readout}.",
        "n_agenda": "Agenda: el caso de uso y lo que sabemos, sus objetivos, el cronograma, los criterios de éxito, los próximos pasos.",
        "n_all_proposed": "Los {n} {noun} están propuestos hasta que ustedes los confirmen.",
        "n_all_agreed": "Los {n} {noun} están acordados.",
        "n_mixed": "{a} de {n} {noun} acordados; el resto, propuestos.",
        "noun_goals": "objetivos", "noun_criteria": "criterios",
        "n_open": "Pendiente: {text}, para el {date} ({log}).",
        "n_bi": "{outcome}: se mide en su BI, unido por los IDs de sesión y usuario.",
        "n_delivered": "Ya entregado: {item}.",
        "n_measure": "{id}: {measure}.",
        "n_rule": "Regla de decisión: {rule}",
        "n_owner": "{owner} es responsable de estos de su lado.",
        "n_more": "También pendiente de su lado: {items}.",
        "n_ours": "De nuestro lado: {items}.",
        "n_item": "{text} ({id}, {owner}, {date})",
        "n_readout": "Cierre: {readout}.",
        "n_makers": "Quién decide: {makers}",
        "n_tracker": "Tracker compartido: {url}",
        "n_weeks_from": "Contadas del {start} al cierre del {readout}.",
    },
}


# ---------------------------------------------------------------- helpers

def plain(s):
    """Markdown links become their label: slides carry no inline links."""
    return rp.LINK.sub(r"\1", s).strip()


def sentence(s):
    s = s.strip()
    return s if s[-1:] in ".?!" else s + "."


def long_date(d, lang):
    m = MONTHS[lang][d.month - 1]
    return f"{m} {d.day}" if lang == "en" else f"{d.day} de {m}"


def short_date(d, lang):
    m = MONTHS[lang][d.month - 1][:3]
    return f"{m} {d.day}" if lang == "en" else f"{d.day} {m}"


def weeks_word(n, lang, cap=False):
    w = WEEKS_WORD[lang][n] if 0 <= n < len(WEEKS_WORD[lang]) else str(n)
    return w[:1].upper() + w[1:] if cap else w


def footer(url):
    return {"label": url.removeprefix("https://"), "url": url}


class Ctx:
    def __init__(self, d):
        self.d = d
        self.lang = d.get("lang", "en")
        self.S = UI[self.lang]
        window = d["window"]
        m = re.search(r"readout (\d{4}-\d{2}-\d{2})", window)
        # the window's span is its dates other than a labelled readout ("2026-11-02 to 2026-12-31, readout 2026-12-16")
        dates = [dt.date.fromisoformat(x) for x in ISO.findall(window.replace(m.group(0), "") if m else window)]
        self.start = dates[0] if dates else None
        self.end = dates[-1] if dates else None
        ro = ISO.search(d["decision"].get("readout", ""))
        self.readout = (dt.date.fromisoformat(ro.group(0)) if ro
                        else dt.date.fromisoformat(m.group(1)) if m else self.end)
        self.weeks = (math.ceil((self.readout - self.start).days / 7)
                      if self.start and self.readout and self.readout > self.start else None)
        self.customer_people = {p["name"] for p in d["people"] if p.get("org") == d["customer"]}
        self.reqs = {r["id"]: r for r in d["requirements"]}

    def fill(self, template, **kw):
        if self.weeks:
            kw.setdefault("weeks", weeks_word(self.weeks, self.lang))
            kw.setdefault("Weeks", weeks_word(self.weeks, self.lang, cap=True))
        if self.readout:
            kw.setdefault("readout", long_date(self.readout, self.lang))
        return template.format(**kw)

    def status_note(self, items, noun):
        n, agreed = len(items), sum(i["status"] == "Agreed" for i in items)
        key = "n_all_agreed" if agreed == n else "n_all_proposed" if agreed == 0 else "n_mixed"
        return self.S[key].format(n=n, a=agreed, noun=self.S[noun])

    def open_notes(self, section):
        out = []
        log = {l["id"]: l for l in self.d["log"]}
        for n in self.d.get("needs_input", []):
            if n["section"] == section and n["log"] in log:
                due = log[n["log"]].get("due")
                date = long_date(dt.date.fromisoformat(due), self.lang) if due else ""
                out.append(self.S["n_open"].format(text=plain(n["text"]), date=date, log=n["log"]))
        return out


# ---------------------------------------------------------------- slides

def slide(ctx, sid, layout, minutes, section, url, notes, **fields):
    extra = ctx.d["deck"].get("notes", {}).get(sid, [])
    return {"id": sid, "tier": "core", "minutes": minutes, "layout": layout,
            "section": ctx.S["sections"][section], **fields,
            "notes": [x for x in notes if x] + extra, "footer": footer(url)}


def s_title(ctx):
    S = ctx.S
    notes = [ctx.fill(S["n_window"]) if ctx.weeks else "", S["n_agenda"]]
    return slide(ctx, "title", "title", 1, 0, LOOP, notes)


def s_use_case(ctx):
    S, dk = ctx.S["use_case"], ctx.d["deck"]
    journeys = [plain(j) for j in dk.get("journeys", [])] or [S["ask"]]
    bottom = plain(dk["question"]) if dk.get("question") else (
        ctx.fill(ctx.S["n_window"]) if ctx.weeks else "")
    notes = [S["confirm"]] + ctx.open_notes("scope") + ctx.open_notes("objective")
    return slide(ctx, "use-case", "now-later", 10, 0, "https://langfuse.com/docs", notes,
                 eyebrow=S["eyebrow"], title=plain(dk["use_case"]),
                 columns=[{"head": plain(dk.get("journeys_head") or S["journeys"]), "items": journeys},
                          {"head": S["known"], "items": [plain(k) for k in dk["known"]]}],
                 bottom=bottom)


def s_goals(ctx):
    S, value = ctx.S, ctx.d["value"]
    rows = []
    for o in value["outcomes"]:
        scs = []
        for x in o["proven_by"]:
            sc = x if x.startswith("SC-") else ctx.reqs[x]["criterion"]
            if sc not in scs:
                scs.append(sc)
        rows.append([plain(o["outcome"]), plain(o["target"]), ", ".join(scs)])
    notes = [ctx.status_note(value["outcomes"], "noun_goals")] + ctx.open_notes("value")
    notes += [S["n_bi"].format(outcome=plain(o["outcome"])) for o in value["outcomes"] if o["measured_in"] != "Langfuse"]
    notes += [S["n_delivered"].format(item=plain(x).rstrip(".")) for x in value.get("delivered", [])]
    return slide(ctx, "goals", "table", 5, 0, LOOP, notes, eyebrow=S["goals"]["eyebrow"], title=S["goals"]["title"],
                 colWeights=[0.4, 0.45, 0.15], table={"header": S["goals"]["header"], "rows": rows})


def s_timeline(ctx):
    S = ctx.S["timeline"]
    title = ctx.fill(S["title"]) if ctx.weeks else S["title_nodate"]
    notes = []
    if ctx.weeks:
        notes.append(ctx.S["n_weeks_from"].format(start=long_date(ctx.start, ctx.lang),
                                                  readout=long_date(ctx.readout, ctx.lang)))
    notes += ctx.open_notes("timeline")
    rows = [[plain(t["when"]), plain(t["focus"]), plain(t["criteria"])] for t in ctx.d["timeline"]]
    return slide(ctx, "timeline", "table", 5, 1, LOOP, notes, eyebrow=S["eyebrow"], title=title,
                 colWeights=[0.2, 0.6, 0.2], table={"header": S["header"], "rows": rows})


def s_criteria(ctx):
    S, d = ctx.S, ctx.d
    S_c = S["criteria"]
    musts = {c["id"]: [r for r in d["requirements"] if r["criterion"] == c["id"] and r["priority"] == "Must"
                       and r["status"] != "Descoped"] for c in d["criteria"]}
    progress = any(r["status"] == "Pass" for rs in musts.values() for r in rs)
    header = S_c["header"][:2] + ([S_c["musts"]] if progress else []) + S_c["header"][2:]
    rows = []
    for c in d["criteria"]:
        row = [c["id"], plain(c["title"])]
        if progress:
            rs = musts[c["id"]]
            row.append(S_c["of"].format(a=sum(r["status"] == "Pass" for r in rs), b=len(rs)))
        rows.append(row + [S["status"].get(c["status"], c["status"])])
    weights = [0.08, 0.62, 0.16, 0.14] if progress else [0.08, 0.76, 0.16]
    notes = [ctx.status_note(d["criteria"], "noun_criteria")] + ctx.open_notes("criteria")
    notes += [S["n_measure"].format(id=c["id"], measure=plain(c["measure"]).rstrip(".")) for c in d["criteria"]]
    notes.append(S["n_rule"].format(rule=plain(d["decision"]["rule"])))
    return slide(ctx, "criteria", "table", 15, 1, "https://langfuse.com/workshop", notes,
                 eyebrow=S_c["eyebrow"], title=S_c["title"], colWeights=weights,
                 table={"header": header, "rows": rows})


def s_next(ctx):
    S, d = ctx.S, ctx.d
    items = [{"id": p["id"], "text": p["item"], "owner": p["owner"], "due": p["due"]}
             for p in d["prereqs"] if p["status"] != "Done"]
    items += [{"id": l["id"], "text": l["entry"], "owner": l["owner"], "due": l["due"]}
              for l in d["log"] if l["state"] == "Open" and l["type"] == "Open item"]
    items.sort(key=lambda x: (x["due"], x["id"]))
    ours = [i for i in items if i["owner"] not in ctx.customer_people | {"Joint"}]
    theirs = [i for i in items if i not in ours]
    shown, more = theirs[:MAX_ASKS], theirs[MAX_ASKS:]
    owners = {i["owner"] for i in shown}
    one = len(owners) == 1
    H = S["next"]["header"]
    header = [H[0], H[1], H[3]] if one else H
    weights = [0.1, 0.72, 0.18] if one else [0.09, 0.56, 0.2, 0.15]
    rows = [[i["id"], plain(i["text"])] + ([] if one else [i["owner"]])
            + [short_date(dt.date.fromisoformat(i["due"]), ctx.lang)] for i in shown]

    def item_list(xs):
        return "; ".join(S["n_item"].format(text=plain(x["text"]), id=x["id"], owner=x["owner"],
                                            date=long_date(dt.date.fromisoformat(x["due"]), ctx.lang)) for x in xs)

    notes = [S["n_owner"].format(owner=next(iter(owners)))] if one and shown else []
    if more:
        notes.append(S["n_more"].format(items=item_list(more)))
    if ours:
        notes.append(S["n_ours"].format(items=item_list(ours)))
    notes += [S["n_readout"].format(readout=plain(d["decision"]["readout"]).rstrip(".")),
              sentence(S["n_makers"].format(makers=plain(d["decision"]["decision_makers"])))]
    if d["decision"].get("outcome"):
        notes.insert(0, sentence(plain(d["decision"]["outcome"])))
    if d["tracker"].get("url"):
        notes.append(S["n_tracker"].format(url=d["tracker"]["url"]))
    notes += ctx.open_notes("decision") + ctx.open_notes("prereqs")
    return slide(ctx, "next", "table", 5, 1, "https://langfuse.com/docs", notes, eyebrow=S["next"]["eyebrow"],
                 title=S["next"]["title"], colWeights=weights, table={"header": header, "rows": rows})


# ---------------------------------------------------------------- deck

def validate_deck(d):
    """Errors and concision warnings for the optional `deck` block. No block means no deck, and no errors."""
    errs, warns = [], []
    dk = d.get("deck")
    if dk is None:
        return errs, warns
    if not isinstance(dk, dict):
        return ["deck: must be an object"], warns
    for k in sorted(set(dk) - DECK_KEYS):
        errs.append(f"deck.{k}: unknown key (allowed: {', '.join(sorted(DECK_KEYS))})")
    if d.get("lang", "en") not in UI:
        errs.append(f"lang: must be one of {sorted(UI)} for the deck")
    if not isinstance(dk.get("use_case"), str) or not dk["use_case"].strip():
        errs.append("deck.use_case: one sentence naming the use case (it is the use-case slide's title)")
    elif len(plain(dk["use_case"])) > 75:
        warns.append(f"deck.use_case: {len(plain(dk['use_case']))} characters; a slide title fits 75")
    for key, lo, hi in (("journeys", 0, 4), ("known", 1, 5)):
        v = dk.get(key, [] if key == "journeys" else None)
        if not isinstance(v, list) or not all(isinstance(x, str) and x.strip() for x in v):
            errs.append(f"deck.{key}: a list of short strings")
            continue
        if not lo <= len(v) <= hi:
            errs.append(f"deck.{key}: {lo} to {hi} items, not {len(v)}")
        if key == "journeys" and len(v) > 3:
            warns.append(f"deck.journeys: {len(v)} items; a kickoff names the top 2 or 3")
        for i, x in enumerate(v):
            if len(plain(x)) > 80:
                warns.append(f"deck.{key}[{i}]: {len(plain(x))} characters; a slide bullet fits about 80")
    for key in ("title", "journeys_head", "question"):
        if key in dk and (not isinstance(dk[key], str) or not dk[key].strip()):
            errs.append(f"deck.{key}: a non-empty string when present")
    if dk.get("question") and len(plain(dk["question"])) > 120:
        warns.append(f"deck.question: {len(plain(dk['question']))} characters; the bottom line fits 120")
    notes = dk.get("notes", {})
    if not isinstance(notes, dict):
        errs.append("deck.notes: an object of slide id to a list of notes")
    else:
        for sid, v in notes.items():
            if sid not in SLIDE_IDS:
                errs.append(f"deck.notes.{sid}: no such slide (slides: {', '.join(SLIDE_IDS)})")
            elif not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                errs.append(f"deck.notes.{sid}: a list of strings")
    return errs, warns


def academy_defaults(lang):
    """The loop drawing's stage names and tiles come from the Academy deck, in the same language."""
    bundled = BUNDLED / "stages.json"
    a = json.loads(bundled.read_text())[lang] if bundled.exists() else json.loads((ACADEMY_CONTENT / UI[lang]["file"]).read_text())
    return a["stages"], a["stageTiles"]


def build_deck(d):
    ctx = Ctx(d)
    dk, lang = d["deck"], ctx.lang
    stages, tiles = academy_defaults(lang)
    lead = next((p for p in d["people"] if p.get("org") != d["customer"] and p.get("lead")), None)
    presenter = f"{lead['name']} · {lead['role']}, {lead['org']}" if lead and lead.get("role") else (lead or {}).get("name", "")
    if ctx.start and ctx.end:
        a, b = short_date(ctx.start, lang), short_date(ctx.end, lang)
        span = ctx.S["range"].format(a=a, b=b) + (f", {ctx.end.year}" if lang == "en" else f" de {ctx.end.year}")
        subtitle = f"{d['customer']} · {span}"
    else:
        subtitle = d["customer"]
    slug = re.sub(r"[^a-z0-9]+", "-", d["customer"].lower()).strip("-")
    return {
        "meta": {
            "date": d["date"],
            "stem": f"{slug}-langfuse-pov-deck",
            "coreBudget": [20, 50],
            "title": plain(dk.get("title") or ctx.S["title"]),
            "subtitle": subtitle,
            "presenter": presenter,
            "generatedBy": "langfuse-pov render_deck.py from pov.json. Do not edit: change pov.json and re-render.",
        },
        "stages": stages,
        "stageTiles": tiles,
        "slides": [s_title(ctx), s_use_case(ctx), s_goals(ctx), s_timeline(ctx), s_criteria(ctx), s_next(ctx)],
    }


def render(pov_path, d, pdf=True):
    """Write deck.json, build it, and print it to PDF. Returns 0 on success, 1 when the deck checks flag
    something (the files are still written), 2 when the build itself fails."""
    deck = build_deck(d)
    lang = d.get("lang", "en")
    out = pov_path.parent / "deck"
    out.mkdir(parents=True, exist_ok=True)
    src = out / UI[lang]["file"]
    src.write_text(json.dumps(deck, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {src}")
    b = subprocess.run(["bash", str(ACADEMY / "build.sh"), str(out), "--lang", lang])
    status = 0 if b.returncode == 0 else 1
    if b.returncode not in (0, 1):
        print(f"deck build failed (exit {b.returncode})", file=sys.stderr)
        return 2
    if status:
        print("deck checks flagged problems above; the files are written, fix pov.json and re-render", file=sys.stderr)
    if pdf:
        env = dict(os.environ)
        env.setdefault("QA_OUT", str(Path(os.environ.get("TMPDIR", "/tmp")) / "langfuse-pov-deck-qa"))
        q = subprocess.run(["bash", str(ACADEMY / "qa_render.sh"), str(out), "--lang", lang, "title", "criteria"], env=env)
        if q.returncode:
            print("PDF not rebuilt: an older PDF in the deck folder is now stale", file=sys.stderr)
            status = status or 1
    return status


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pov", type=Path)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--no-pdf", action="store_true")
    a = ap.parse_args()
    try:
        d = json.loads(a.pov.read_text())
    except (OSError, json.JSONDecodeError) as e:
        print(f"cannot read {a.pov}: {e}", file=sys.stderr)
        return 2
    errs = rp.validate(d)
    derrs, warns = validate_deck(d)
    if "deck" not in d:
        print("no deck block in pov.json: nothing to render (see templates/pov.template.json)", file=sys.stderr)
        return 2
    if errs or derrs:
        print(f"FAIL: {len(errs) + len(derrs)} problem(s)", file=sys.stderr)
        for e in errs + derrs:
            print(f"  - {e}", file=sys.stderr)
        return 1
    for w in warns:
        print(f"  CONCISION {w}")
    if a.check:
        print("PASS: deck data valid")
        return 0
    return render(a.pov, d, pdf=not a.no_pdf)


if __name__ == "__main__":
    sys.exit(main())
