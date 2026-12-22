#!/usr/bin/env python3
"""Render a Langfuse POV document (.docx), tracker (.xlsx), and kickoff deck from one pov.json.

All three come from the same data, so IDs cannot drift between them. The deck renders only when pov.json has
a `deck` block (see render_deck.py); it lands in <pov folder>/deck/ whatever --out-dir says.

    uv run --with python-docx --with openpyxl python render_pov.py <pov.json> [--out-dir DIR] [--check] [--no-deck] [--no-pdf]

--check validates the data and exits without writing anything.
--no-deck skips the deck; --no-pdf builds it but skips the PDF (headless Chrome).
Exit codes: 0 ok, 1 validation or deck checks failed, 2 usage or deck build failure.
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

# "Next phase": not proven in the POV and carried into adoption. It is not a failure and not a drop.
REQ_STATUS = ["Not started", "In progress", "Blocked", "Pass", "Fail", "Descoped", "Next phase"]
PREREQ_STATUS = ["Open", "Blocked", "Done"]
LOG_TYPES = ["Decision", "Open item"]
LOG_STATE = ["Open", "Closed"]
SC_STATUS = ["Agreed", "Proposed"]
PRIORITY = ["Must", "Should"]
TYPES = ["Functional", "Technical"]
MEASURED_IN = ["Langfuse", "Your BI", "Both"]
# Optional per requirement: how it is validated. Documentation rows are proven by reading, not by a test.
METHODS = ["Demo", "Your environment", "Documentation"]
# Sections that can carry a "Needs your input" note when we cannot fill them yet.
NOTE_SECTIONS = ["value", "objective", "criteria", "scope", "prereqs", "timeline", "decision"]
# Requirement IDs: FR-n / TR-n by default, or the customer's own scheme (OBS-01, GATE-05) when they sent a matrix.
REQ_ID = re.compile(r"^[A-Z]{2,6}-\d+$")
# Where the POV runs. Never self-hosted open source: self-hosted always means the Enterprise key.
DEPLOY_TYPES = ["Cloud", "Self-hosted Enterprise", "Not decided"]
CLOUD_PLANS = ["Hobby", "Core", "Pro", "Enterprise"]  # ascending
# A row's `requires.cloud` lists acceptable Cloud options: "Pro" means Pro or higher; "Pro+Teams" means Pro with the add-on.
CLOUD_OPTION = re.compile(r"^(?:" + "|".join(CLOUD_PLANS) + r")(?:\+[A-Za-z]+)*$")
VERSION = re.compile(r"^\d+\.\d+\.\d+$")
REQUIRES_KEYS = {"cloud", "cloud_only", "self_hosted_only", "min_version"}

# Customer-facing text must not carry these (see sa-persona.md and the customer-doc voice rule).
BANNED = ["\u2014", "\u2192", "lorem", "disposition", "time ask", "strawman",
          "back-channel", "our read", "scoped work", "force feeding", "will bite", "gotcha"]
# Placeholder markers match as uppercase whole words, so Spanish "todo" and "método" pass.
BANNED_WORDS = re.compile(r"\b(?:TODO|TBD|XXX)\b")
PLACEHOLDER = re.compile(r"\{[^}]*\}")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


# ---------------------------------------------------------------- language

# pov.json always stores the canonical (English) enum values; `lang` only changes what renders.
# import_tracker.py maps a localized tracker back to the canonical values.
LANGS = {
    "en": {
        "title": "Langfuse Proof of Value: {app}",
        "subtitle": "{customer} and ClickHouse  ·  {version}  ·  {date}",
        "footer": "{customer} and ClickHouse  ·  Langfuse POV {version}",
        "value": "Business value",
        "needs_input": "Needs your input: ",
        "value_headers": ["What you're after", "Your target", "Proven by", "Measured in", "Status"],
        "delivered": "Already delivering",
        "delivered_none": "Nothing yet: the first results arrive with tracing in week 1.",
        "meta": {"window": "POV window", "tracker": "Tracker", "tracker_link": "Shared tracker"},
        "sections": ["Objective", "Success criteria", "Scope", "Prerequisites", "Timeline", "Decision",
                     "Open items", "Change log"],
        "criteria_headers": ["ID", "Criterion", "How we measure it", "Requirements", "Status"],
        "legend": "Requirement IDs in green have passed; amber are in progress.",
        "scope": {"in": "In scope", "out": "Out of scope"},
        "prereq_headers": ["ID", "What's needed", "Owner", "Due"],
        "timeline_headers": ["When", "Focus", "Criteria"],
        "decision": {"outcome": "Outcome", "rule": "Go / no-go", "readout": "Readout",
                     "decision_makers": "Decision makers"},
        "open_headers": ["ID", "Item", "Owner", "Needed by"],
        "tabs": {"Summary": "Summary", "Requirements": "Requirements", "Prereqs": "Prereqs", "Log": "Log"},
        "headers": {},
        "sum_title": "{customer} · Langfuse POV tracker",
        "sum_note": "Figures update as statuses change on the Requirements, Prereqs, and Log tabs.",
        "sum_sections": ["Business value", "Totals", "Success criteria"],
        "kpis": ["Must requirements passing", "Requirements blocked", "Prerequisites done",
                 "Carried into the next phase", "Open log items"],
        "of": " of ",
        "target": "Target: ",
        "value_sum_headers": ["ID", "What you're after", "Status", "Proven by", "Met", "Measured in", "Progress",
                              "Roll-up"],
        "crit_sum_headers": ["ID", "Criterion", "Status", "Must", "Must passing", "Must blocked", "Progress",
                             "Roll-up"],
        "rollup": {},
        "enum": {},
        "dropdown_error": ("Pick a value from the list", "Invalid value"),
    },
    "es": {
        "title": "Langfuse Proof of Value: {app}",
        "subtitle": "{customer} y ClickHouse  ·  {version}  ·  {date}",
        "footer": "{customer} y ClickHouse  ·  Langfuse POV {version}",
        "value": "Valor de negocio",
        "needs_input": "Necesitamos su input: ",
        "value_headers": ["Lo que buscan", "Su meta", "Lo demuestra", "Se mide en", "Estado"],
        "delivered": "Ya demostrado",
        "delivered_none": "Todavía nada: los primeros resultados llegan con el tracing en la semana 1.",
        "meta": {"window": "Ventana del POV", "tracker": "Tracker", "tracker_link": "Tracker compartido"},
        "sections": ["Objetivo", "Criterios de éxito", "Alcance", "Prerrequisitos", "Cronograma", "Decisión",
                     "Pendientes", "Historial de cambios"],
        "criteria_headers": ["ID", "Criterio", "Cómo lo medimos", "Requerimientos", "Estado"],
        "legend": "IDs en verde: cumplen. En ámbar: en curso.",
        "scope": {"in": "Dentro del alcance", "out": "Fuera del alcance"},
        "prereq_headers": ["ID", "Qué se necesita", "Responsable", "Fecha"],
        "timeline_headers": ["Cuándo", "Foco", "Criterios"],
        "decision": {"outcome": "Resultado", "rule": "Go / no-go", "readout": "Cierre",
                     "decision_makers": "Quién decide"},
        "open_headers": ["ID", "Pendiente", "Responsable", "Para"],
        "tabs": {"Summary": "Resumen", "Requirements": "Requerimientos", "Prereqs": "Prerrequisitos",
                 "Log": "Registro"},
        "headers": {
            "Type": "Tipo", "Area": "Prueba", "Requirement": "Requerimiento",
            "Acceptance criteria": "Criterio de aceptación", "Method": "Validación", "Criterion": "Criterio de éxito",
            "Priority": "Prioridad", "Origin": "Origen", "Owner": "Responsable", "Target": "Fecha objetivo",
            "Status": "Estado", "Evidence": "Evidencia", "Notes": "Notas", "Updated": "Actualizado",
            "Prerequisite": "Prerrequisito", "Due": "Vence", "Date": "Fecha", "Entry": "Entrada", "State": "Estado",
        },
        "sum_title": "{customer} · Langfuse POV tracker",
        "sum_note": "Las cifras se actualizan al cambiar los estados en Requerimientos, Prerrequisitos y Registro.",
        "sum_sections": ["Valor de negocio", "Totales", "Criterios de éxito"],
        "kpis": ["Requerimientos obligatorios que cumplen", "Requerimientos bloqueados", "Prerrequisitos listos",
                 "Pasan a la siguiente fase", "Pendientes abiertos"],
        "of": " de ",
        "target": "Meta: ",
        "value_sum_headers": ["ID", "Lo que buscan", "Estado", "Lo demuestra", "Cumplido", "Se mide en", "Avance",
                              "Resultado"],
        "crit_sum_headers": ["ID", "Criterio", "Estado", "Obligatorios", "Cumplen", "Bloqueados", "Avance",
                             "Resultado"],
        "rollup": {"Proven": "Demostrado", "Partly proven": "Parcial", "Not yet proven": "Pendiente",
                   "Met": "Cumplido", "Partly met": "Parcial", "Not met": "No cumplido"},
        "enum": {
            "Agreed": "Acordado", "Proposed": "Propuesto", "Must": "Obligatorio", "Should": "Deseable",
            "Functional": "Funcional", "Technical": "Técnico", "Not started": "Sin iniciar",
            "In progress": "En curso", "Blocked": "Bloqueado", "Pass": "Cumple", "Fail": "No cumple",
            "Descoped": "Fuera de alcance", "Next phase": "Siguiente fase", "Open": "Abierto", "Done": "Listo",
            "Closed": "Cerrado", "Decision": "Decisión", "Open item": "Pendiente", "Your BI": "Su BI",
            "Both": "Ambos", "Joint": "Conjunto", "Demo": "Demo", "Your environment": "Su ambiente",
            "Documentation": "Documentación",
        },
        "dropdown_error": ("Elija un valor de la lista", "Valor no válido"),
    },
}


def lang(d):
    return LANGS[d.get("lang", "en")]


def tr(d, value):
    """Display form of a canonical enum value."""
    return lang(d)["enum"].get(value, value)


def untr(d, value):
    """Canonical form of a displayed enum value (used by the importer)."""
    back = {v: k for k, v in lang(d)["enum"].items()}
    return back.get(value, value)


def has_methods(d):
    return any(r.get("method") for r in d.get("requirements", []))


def req_columns(d):
    """Requirements tab columns as (canonical header, field, width). Summary formulas find columns by field."""
    cols = [("ID", "id", 8), ("Type", "type", 11), ("Area", "area", 15), ("Requirement", "requirement", 48),
            ("Acceptance criteria", "acceptance", 36)]
    if has_methods(d):
        cols.append(("Method", "method", 14))
    cols += [("Criterion", "criterion", 10), ("Priority", "priority", 11), ("Origin", "origin", 11),
             ("Owner", "owner", 17), ("Target", "target", 11), ("Status", "status", 12), ("Evidence", "evidence", 28),
             ("Docs", "docs", 24), ("Notes", "notes", 36), ("Updated", "updated", 11)]
    return cols


PREREQ_COLUMNS = [("ID", "id", 8), ("Prerequisite", "item", 60), ("Owner", "owner", 18), ("Due", "due", 11),
                  ("Status", "status", 11), ("Notes", "notes", 40)]
LOG_COLUMNS = [("ID", "id", 8), ("Date", "date", 11), ("Type", "type", 11), ("Entry", "entry", 70),
               ("Owner", "owner", 18), ("Due", "due", 11), ("State", "state", 9)]
# Fields whose values are enums, so a localized tracker shows (and the importer reads back) translated values.
ENUM_FIELDS = {"type", "priority", "origin", "owner", "status", "state", "method"}


def header(d, canonical):
    return lang(d)["headers"].get(canonical, canonical)


# ---------------------------------------------------------------- validation

def customer_strings(d):
    """Every string that renders into a customer-facing file. `internal` is excluded."""
    out = []

    def walk(x, path):
        if isinstance(x, str):
            out.append((path, x))
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, f"{path}[{i}]")
        elif isinstance(x, dict):
            for k, v in x.items():
                if k != "internal":
                    walk(v, f"{path}.{k}")

    walk(d, "pov")
    return out


def validate(d):
    errs = []
    need = ["customer", "app", "version", "date", "window", "tracker", "people", "value", "objective", "criteria",
            "scope", "prereqs", "timeline", "decision", "requirements", "log", "changelog"]
    for k in need:
        if k not in d:
            errs.append(f"missing top-level key: {k}")
    if errs:
        return errs

    names = {p["name"] for p in d["people"]} | {"Joint"}
    sc_ids = [c["id"] for c in d["criteria"]]
    req_ids = [r["id"] for r in d["requirements"]]
    for label, ids in (("criteria", sc_ids), ("requirements", req_ids),
                       ("prereqs", [p["id"] for p in d["prereqs"]]), ("log", [l["id"] for l in d["log"]])):
        dupes = {i for i in ids if ids.count(i) > 1}
        if dupes:
            errs.append(f"duplicate {label} IDs: {sorted(dupes)}")

    for c in d["criteria"]:
        if not re.fullmatch(r"SC-\d+", c["id"]):
            errs.append(f"{c['id']}: criterion ID must look like SC-n")
        if c["status"] not in SC_STATUS:
            errs.append(f"{c['id']}: status must be one of {SC_STATUS}")
        if not any(r["criterion"] == c["id"] for r in d["requirements"]):
            errs.append(f"{c['id']}: no requirement tests this criterion")

    open_log = {l["id"] for l in d["log"] if l["state"] == "Open"}
    for i, n in enumerate(d.get("needs_input", [])):
        tag = f"needs_input[{i}]"
        if n.get("section") not in NOTE_SECTIONS:
            errs.append(f"{tag}: section must be one of {NOTE_SECTIONS}")
        if not n.get("text"):
            errs.append(f"{tag}: missing text")
        if n.get("log") not in open_log:
            errs.append(f"{tag}: log must name an open Log item, so the ask is tracked with an owner and a date")

    outcomes = d["value"].get("outcomes", [])
    if not outcomes:
        errs.append("value.outcomes: at least one business outcome is required")
    for i, o in enumerate(outcomes):
        tag = f"value.outcomes[{i}]"
        for f in ("outcome", "detail", "target", "proven_by", "measured_in", "status"):
            if not o.get(f):
                errs.append(f"{tag}: missing {f}")
        for x in o.get("proven_by", []):
            if x not in sc_ids and x not in req_ids:
                errs.append(f"{tag}: proven_by {x} is not a criterion or requirement")
        if o.get("status") not in SC_STATUS:
            errs.append(f"{tag}: status must be one of {SC_STATUS}")
        if o.get("measured_in") not in MEASURED_IN:
            errs.append(f"{tag}: measured_in must be one of {MEASURED_IN}")

    origins = {d["customer"], "Proposed"}
    for r in d["requirements"]:
        rid = r["id"]
        if not REQ_ID.match(rid) or rid.startswith(("SC-", "P-", "L-")):
            errs.append(f"{rid}: requirement ID must look like FR-n, TR-n, or the customer's own PREFIX-n")
        if r["criterion"] not in sc_ids:
            errs.append(f"{rid}: criterion {r['criterion']} does not exist")
        if (rid.startswith("FR") and r["type"] != "Functional") or (rid.startswith("TR") and r["type"] != "Technical"):
            errs.append(f"{rid}: ID prefix and type disagree")
        for field, allowed in (("type", TYPES), ("priority", PRIORITY), ("status", REQ_STATUS)):
            if r[field] not in allowed:
                errs.append(f"{rid}: {field} must be one of {allowed}")
        if r.get("method") and r["method"] not in METHODS:
            errs.append(f"{rid}: method must be one of {METHODS}")
        if r["origin"] not in origins:
            errs.append(f"{rid}: origin must be {sorted(origins)}")
        if r["owner"] not in names:
            errs.append(f"{rid}: owner {r['owner']!r} is not in people")
        for f in ("target", "updated"):
            if not DATE.match(r[f]):
                errs.append(f"{rid}: {f} must be YYYY-MM-DD")
        if not r.get("docs", {}).get("url", "").startswith("https://"):
            errs.append(f"{rid}: every requirement links an official doc")
        if r["status"] == "Pass" and not re.search(r"\d{4}-\d{2}-\d{2}", r["evidence"]):
            errs.append(f"{rid}: a Pass needs evidence naming where and when it was shown (with a YYYY-MM-DD date)")

    for p in d["prereqs"]:
        if p["owner"] not in names:
            errs.append(f"{p['id']}: owner {p['owner']!r} is not in people")
        if p["status"] not in PREREQ_STATUS:
            errs.append(f"{p['id']}: status must be one of {PREREQ_STATUS}")
        if not DATE.match(p["due"]):
            errs.append(f"{p['id']}: due must be YYYY-MM-DD")

    for l in d["log"]:
        if l["type"] not in LOG_TYPES or l["state"] not in LOG_STATE:
            errs.append(f"{l['id']}: bad type or state")
        if l["owner"] not in names:
            errs.append(f"{l['id']}: owner {l['owner']!r} is not in people")
        if l["state"] == "Open" and not DATE.match(l["due"]):
            errs.append(f"{l['id']}: an open item needs a due date")

    dep = d.get("deployment")
    if dep is not None:
        if dep.get("type") not in DEPLOY_TYPES:
            errs.append(f"deployment.type must be one of {DEPLOY_TYPES}")
        if dep.get("plan") and dep["plan"] not in CLOUD_PLANS:
            errs.append(f"deployment.plan must be one of {CLOUD_PLANS}")
        if dep.get("version") and not VERSION.match(dep["version"]):
            errs.append("deployment.version must look like 4.27.0")
        if not isinstance(dep.get("addons", []), list):
            errs.append("deployment.addons must be a list")
    for r in d["requirements"]:
        q = r.get("requires")
        if q is None:
            continue
        if not isinstance(q, dict) or set(q) - REQUIRES_KEYS:
            errs.append(f"{r['id']}: requires takes only {sorted(REQUIRES_KEYS)}")
            continue
        for o in q.get("cloud", []):
            if not CLOUD_OPTION.match(o):
                errs.append(f"{r['id']}: requires.cloud option {o!r} must look like Pro or Pro+Teams")
        if q.get("min_version") and not VERSION.match(q["min_version"]):
            errs.append(f"{r['id']}: requires.min_version must look like 3.153.0")
        if q.get("cloud_only") and q.get("self_hosted_only"):
            errs.append(f"{r['id']}: a row cannot be both Cloud only and self-hosted only")

    # Cross-references like FR-11, OBS-03, P-02, L-08 must resolve.
    known = set(sc_ids) | set(req_ids) | {p["id"] for p in d["prereqs"]} | {l["id"] for l in d["log"]}
    prefixes = {"SC", "FR", "TR", "P", "L"} | {i.split("-")[0] for i in req_ids}
    ref_re = re.compile(r"\b(?:" + "|".join(sorted(prefixes)) + r")-\d+\b")
    if d.get("lang", "en") not in LANGS:
        errs.append(f"lang must be one of {sorted(LANGS)}")
    for path, s in customer_strings(d):
        for ref in ref_re.findall(s):
            if ref not in known:
                errs.append(f"{path}: reference {ref} does not exist")
        for bad in BANNED:
            if bad.lower() in s.lower():
                errs.append(f"{path}: contains banned text {bad!r}")
        for bad in BANNED_WORDS.findall(s):
            errs.append(f"{path}: contains banned text {bad!r}")
        if PLACEHOLDER.search(s):
            errs.append(f"{path}: contains a placeholder")
        if re.search(r"[?!.]\.(?!\.)|\?\?", s):
            errs.append(f"{path}: doubled punctuation")
    return errs


# ---------------------------------------------------------------- gating

def _version(v):
    return tuple(int(x) for x in v.split("."))


def _cloud_ok(dep, option):
    plan, *addons = option.split("+")
    if addons:
        return dep.get("plan") == plan and set(addons) <= set(dep.get("addons", []))
    return CLOUD_PLANS.index(dep["plan"]) >= CLOUD_PLANS.index(plan)


def gating_warnings(d):
    """Rows whose `requires` the deployment does not meet. Warnings: a plan change during the POV is a valid answer."""
    gated = [r for r in d["requirements"] if r.get("requires")]
    dep = d.get("deployment") or {}
    if not gated:
        return []
    if dep.get("type") in (None, "Not decided"):
        return [f"deployment is not decided: {len(gated)} gated row(s) unchecked"]
    warns = []
    for r in gated:
        q, tag = r["requires"], f"{r['id']} ({r['priority']})"
        if dep["type"] == "Cloud":
            if q.get("self_hosted_only"):
                warns.append(f"{tag}: self-hosted only, and this POV runs on Cloud")
            opts = q.get("cloud", [])
            have = "+".join([dep.get("plan") or "?"] + dep.get("addons", []))
            if opts and not dep.get("plan"):
                warns.append(f"{tag}: needs {' or '.join(opts)} on Cloud, and the plan is unknown")
            elif opts and not any(_cloud_ok(dep, o) for o in opts):
                warns.append(f"{tag}: needs {' or '.join(opts)} on Cloud, and this POV has {have}")
        else:
            if q.get("cloud_only"):
                warns.append(f"{tag}: Cloud only, and this POV is self-hosted")
            mv = q.get("min_version")
            if mv and not dep.get("version"):
                warns.append(f"{tag}: needs server {mv} or later, and the version is unknown")
            elif mv and _version(dep["version"]) < _version(mv):
                warns.append(f"{tag}: needs server {mv} or later, and this POV runs {dep['version']}")
    return warns


# ---------------------------------------------------------------- concision

# Word budgets per customer-facing field, calibrated on a trimmed real POV (2026-10-01): it drew 0 warnings, its untrimmed draft 37.
# Over budget is a warning, not a failure: fix it in the concision pass, or keep it when every word carries a fact.
BUDGETS = {
    "needs_input": 15, "value.outcome": 10, "value.detail": 12, "value.target": 10, "objective": 45,
    "criterion.title": 12, "criterion.measure": 20, "scope": 16, "prereq.item": 14, "prereq.notes": 16,
    "timeline.focus": 10, "log.entry": 18, "people.role": 4,
    "requirement": 16, "acceptance": 18, "requirement.notes": 32,
}


def concision_warnings(d):
    warns = []

    def check(key, label, text):
        n = len(text.split())
        if n > BUDGETS[key]:
            warns.append(f"{label}: {n} words (budget {BUDGETS[key]})")

    for n in d.get("needs_input", []):
        check("needs_input", f"needs_input[{n['section']}]", n["text"])
    for i, o in enumerate(d["value"]["outcomes"]):
        for f in ("outcome", "detail", "target"):
            check(f"value.{f}", f"value.outcomes[{i}].{f}", o[f])
    for i, para in enumerate(d["objective"]):
        check("objective", f"objective[{i}]", LINK.sub(r"\1", para))
    for c in d["criteria"]:
        check("criterion.title", f"{c['id']}.title", c["title"])
        check("criterion.measure", f"{c['id']}.measure", c["measure"])
    for k in ("in", "out"):
        for i, s in enumerate(d["scope"][k]):
            check("scope", f"scope.{k}[{i}]", s)
    for p in d["prereqs"]:
        check("prereq.item", f"{p['id']}.item", p["item"])
        check("prereq.notes", f"{p['id']}.notes", p["notes"])
    for t in d["timeline"]:
        check("timeline.focus", f"timeline[{t['when']}]", t["focus"])
    for l in d["log"]:
        check("log.entry", f"{l['id']}.entry", l["entry"])
    for p in d["people"]:
        check("people.role", f"people[{p['name']}].role", p.get("role", ""))
    for r in d["requirements"]:
        check("requirement", f"{r['id']}.requirement", r["requirement"])
        check("acceptance", f"{r['id']}.acceptance", r["acceptance"])
        check("requirement.notes", f"{r['id']}.notes", r["notes"])
    return warns


# ---------------------------------------------------------------- shared helpers

def as_date(s):
    return dt.date.fromisoformat(s) if s else None


def open_items(d):
    return [l for l in d["log"] if l["state"] == "Open"]


# ---------------------------------------------------------------- docx

INK, MUTED, RULE, HEAD, LINKC = "1A1F29", "5A6371", "D5DAE1", "F1F3F5", "2446C7"
AGREED_BG, AGREED_FG = "E0F1E7", "1C6B43"
NOTE_BG, NOTE_FG = "FAEED3", "7E5200"
FONT = "Arial"


def render_docx(d, path):
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_BREAK
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor, Inches

    T = lang(d)
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    for m in ("left_margin", "right_margin"):
        setattr(sec, m, Inches(0.9))
    sec.top_margin = sec.bottom_margin = Inches(0.8)

    base = doc.styles["Normal"]
    base.font.name = FONT
    base.font.size = Pt(10.5)
    base.font.color.rgb = RGBColor.from_string(INK)
    base.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    base.paragraph_format.space_after = Pt(6)
    base.paragraph_format.line_spacing = 1.15

    def nobreak_text(r_el, text):
        """Append text to a w:r with non-breaking hyphens, so an ID like EVA-03 never splits."""
        t = OxmlElement("w:t")
        t.text = text.replace("-", "\u2011")  # U+2011 NON-BREAKING HYPHEN survives Word, Docs, and Quick Look
        t.set(qn("xml:space"), "preserve")
        r_el.append(t)

    def run(p, text, size=None, bold=False, italic=False, color=None, nobreak=False):
        r = p.add_run("" if nobreak else text)
        if nobreak:
            nobreak_text(r._r, text)
        r.bold, r.italic = bold, italic
        if size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = RGBColor.from_string(color)
        return r

    def hyperlink(p, url, text, size=None, color=LINKC, bold=False, nobreak=False):
        rid = p.part.relate_to(url, RT.HYPERLINK, is_external=True)
        h = OxmlElement("w:hyperlink")
        h.set(qn("r:id"), rid)
        r = OxmlElement("w:r")
        rpr = OxmlElement("w:rPr")
        c = OxmlElement("w:color")
        c.set(qn("w:val"), color)
        u = OxmlElement("w:u")
        u.set(qn("w:val"), "single")
        rpr.extend([c, u])
        if bold:
            rpr.append(OxmlElement("w:b"))
        if size:
            sz = OxmlElement("w:sz")
            sz.set(qn("w:val"), str(int(size * 2)))
            rpr.append(sz)
        r.append(rpr)
        if nobreak:
            nobreak_text(r, text)
        else:
            t = OxmlElement("w:t")
            t.text = text
            t.set(qn("xml:space"), "preserve")
            r.append(t)
        h.append(r)
        p._p.append(h)

    def rich(p, text, size=None):
        """Plain text with [label](url) links."""
        pos = 0
        for m in LINK.finditer(text):
            if m.start() > pos:
                run(p, text[pos:m.start()], size=size)
            hyperlink(p, m.group(2), m.group(1), size=size)
            pos = m.end()
        if pos < len(text):
            run(p, text[pos:], size=size)

    def shade(cell, fill):
        tcpr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), fill)
        tcpr.append(shd)

    def borders(table, color=RULE, show=True):
        tblpr = table._tbl.tblPr
        b = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            e = OxmlElement(f"w:{edge}")
            e.set(qn("w:val"), "single" if show else "nil")
            e.set(qn("w:sz"), "4")
            e.set(qn("w:color"), color)
            b.append(e)
        tblpr.append(b)

    def fix_widths(table, widths):
        """Pin column widths: grid, every cell, total width, fixed layout. Word and Docs both honor this."""
        tblpr = table._tbl.tblPr
        tw = OxmlElement("w:tblW")
        tw.set(qn("w:w"), str(int(sum(widths) * 1440)))
        tw.set(qn("w:type"), "dxa")
        for old in tblpr.findall(qn("w:tblW")):
            tblpr.remove(old)
        tblpr.append(tw)
        lay = OxmlElement("w:tblLayout")
        lay.set(qn("w:type"), "fixed")
        tblpr.append(lay)
        for i, w in enumerate(widths):
            table.columns[i].width = Inches(w)
            for cell in table.columns[i].cells:
                cell.width = Inches(w)

    def needs_input(section):
        """Say plainly what is missing, right under the heading, tied to the Log item that tracks it."""
        for n in (x for x in d.get("needs_input", []) if x["section"] == section):
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.keep_with_next = True
            ppr = p._p.get_or_add_pPr()
            shd = OxmlElement("w:shd")
            shd.set(qn("w:val"), "clear")
            shd.set(qn("w:color"), "auto")
            shd.set(qn("w:fill"), NOTE_BG)
            ppr.append(shd)
            run(p, T["needs_input"], size=9.5, bold=True, color=NOTE_FG)
            rich(p, n["text"], size=9.5)
            run(p, f" ({n['log']})", size=9.5, color=MUTED)

    def heading(n, title):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(16)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.keep_with_next = True
        run(p, f"{n}   ", size=11, color=MUTED)
        run(p, title, size=13, bold=True)

    def table(headers, rows, widths, fills=None):
        t = doc.add_table(rows=1, cols=len(headers))
        t.alignment = WD_TABLE_ALIGNMENT.LEFT
        t.autofit = False
        borders(t)
        for i, h in enumerate(headers):
            c = t.rows[0].cells[i]
            c.width = Inches(widths[i])
            shade(c, HEAD)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            run(p, h, size=9, bold=True)
        # Repeat the header row on each page.
        trpr = t.rows[0]._tr.get_or_add_trPr()
        th = OxmlElement("w:tblHeader")
        th.set(qn("w:val"), "true")
        trpr.append(th)
        for ri, row in enumerate(rows):
            cells = t.add_row().cells
            for i, val in enumerate(row):
                c = cells[i]
                c.width = Inches(widths[i])
                p = c.paragraphs[0]
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.1
                if callable(val):
                    val(p)
                else:
                    rich(p, str(val), size=9)
                if fills and fills[ri] and fills[ri][i]:
                    shade(c, fills[ri][i])
        fix_widths(t, widths)
        return t

    def status_cell(s):
        return lambda p: run(p, tr(d, s), size=9, bold=s == "Agreed", italic=s == "Proposed",
                             color=AGREED_FG if s == "Agreed" else MUTED)

    # Header
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    run(p, T["title"].format(**d), size=20, bold=True)
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(10)
    run(p, T["subtitle"].format(**d), size=10, color=MUTED)

    # Business value leads the document: what the customer gets, and wants, before any mechanics.
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    run(p, T["value"], size=13, bold=True)
    needs_input("value")

    def ids_stacked(ids):
        """One ID per line, so a narrow column never splits an ID at its hyphen."""
        def f(p):
            for i, x in enumerate(ids):
                if i:
                    p.add_run().add_break()
                run(p, x, size=9, nobreak=True)
        return f

    def outcome_cell(o):
        def f(p):
            run(p, o["outcome"], size=9.5, bold=True)
            p.add_run().add_break()
            run(p, o["detail"], size=9)
        return f

    vrows, vfills = [], []
    for o in d["value"]["outcomes"]:
        vrows.append([outcome_cell(o), o["target"], ids_stacked(o["proven_by"]), tr(d, o["measured_in"]),
                      status_cell(o["status"])])
        vfills.append([None, None, None, None, AGREED_BG if o["status"] == "Agreed" else None])
    table(T["value_headers"], vrows,
          [2.6, 1.9, 0.8, 0.75, 0.75], vfills)
    # Always present so every POV has the same structure; a cold start says so plainly.
    delivered = d["value"].get("delivered", [])
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    run(p, T["delivered"], size=10, bold=True)
    if not delivered:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        run(p, T["delivered_none"], size=10, italic=True, color=MUTED)
    for item in delivered:
        b = doc.add_paragraph(style="List Bullet")
        b.paragraph_format.space_after = Pt(2)
        rich(b, item, size=10)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)

    def people(org):
        ps = [x for x in d["people"] if x["org"] == org]
        ps.sort(key=lambda x: not x.get("lead"))
        return ", ".join(f"{x['name']} ({x['role']})" if x.get("role") else x["name"] for x in ps)

    tracker = d["tracker"]

    def tracker_cell(p):
        if tracker.get("url"):
            hyperlink(p, tracker["url"], T["meta"]["tracker_link"], size=9.5)
        else:
            run(p, tracker["file"], size=9.5)

    orgs = [d["customer"], "ClickHouse"]
    meta = [(T["meta"]["window"], d["window"])] + [(o, people(o)) for o in orgs] + [(T["meta"]["tracker"], tracker_cell)]
    mt = doc.add_table(rows=0, cols=2)
    borders(mt, show=False)
    for k, v in meta:
        cells = mt.add_row().cells
        cells[0].width, cells[1].width = Inches(1.2), Inches(5.5)
        pk = cells[0].paragraphs[0]
        pk.paragraph_format.space_after = Pt(2)
        run(pk, k, size=9.5, bold=True, color=MUTED)
        pv = cells[1].paragraphs[0]
        pv.paragraph_format.space_after = Pt(2)
        v(pv) if callable(v) else run(pv, v, size=9.5)
    fix_widths(mt, [1.2, 5.5])

    # 1 Objective
    H = T["sections"]
    heading(1, H[0])
    needs_input("objective")
    for para in d["objective"]:
        rich(doc.add_paragraph(), para)

    # 2 Success criteria
    heading(2, H[1])
    needs_input("criteria")
    reqs_for = lambda sc: [r["id"] for r in d["requirements"] if r["criterion"] == sc]

    status_of = {r["id"]: r["status"] for r in d["requirements"]}
    id_color = {"Pass": AGREED_FG, "In progress": NOTE_FG, "Blocked": "A6241B", "Fail": "A6241B"}

    def ids_cell(ids):
        """Each ID colored by its status, so progress reads at a glance."""
        def f(p):
            for i, rid in enumerate(ids):
                if i:
                    run(p, "  ", size=9)
                color = id_color.get(status_of[rid])
                if tracker.get("url"):
                    hyperlink(p, tracker["url"], rid, size=9, color=color or LINKC, bold=status_of[rid] == "Pass",
                              nobreak=True)
                else:
                    run(p, rid, size=9, color=color, bold=status_of[rid] == "Pass", nobreak=True)
        return f

    rows, fills = [], []
    for c in d["criteria"]:
        rows.append([c["id"], c["title"], c["measure"], ids_cell(reqs_for(c["id"])), status_cell(c["status"])])
        fills.append([None, None, None, None, AGREED_BG if c["status"] == "Agreed" else None])
    table(T["criteria_headers"], rows, [0.5, 2.0, 2.2, 1.3, 0.75], fills)
    if any(r["status"] in id_color for r in d["requirements"]):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(4)
        run(p, T["legend"], size=8.5, italic=True, color=MUTED)

    # 3 Scope
    heading(3, H[2])
    needs_input("scope")
    for label, key in ((T["scope"]["in"], "in"), (T["scope"]["out"], "out")):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        run(p, label, size=10, bold=True)
        for item in d["scope"][key]:
            b = doc.add_paragraph(style="List Bullet")
            b.paragraph_format.space_after = Pt(2)
            rich(b, item)

    # 4 Prerequisites
    heading(4, H[3])
    needs_input("prereqs")
    table(T["prereq_headers"],
          [[x["id"], x["item"], tr(d, x["owner"]), x["due"]] for x in d["prereqs"]], [0.5, 4.2, 1.2, 0.85])

    # 5 Timeline
    heading(5, H[4])
    needs_input("timeline")
    table(T["timeline_headers"],
          [[t["when"], t["focus"], t["criteria"]] for t in d["timeline"]], [1.3, 4.3, 1.15])

    # 6 Decision
    heading(6, H[5])
    needs_input("decision")
    dec = d["decision"]
    dt_ = doc.add_table(rows=0, cols=2)
    borders(dt_, show=False)
    DL = T["decision"]
    rows = [(DL["outcome"], dec["outcome"])] if dec.get("outcome") else []
    rows += [(DL["rule"], dec["rule"]), (DL["readout"], dec["readout"]), (DL["decision_makers"], dec["decision_makers"])]
    for k, v in rows:
        cells = dt_.add_row().cells
        cells[0].width, cells[1].width = Inches(1.3), Inches(5.4)
        pk = cells[0].paragraphs[0]
        pk.paragraph_format.space_after = Pt(3)
        run(pk, k, size=10, bold=True)
        pv = cells[1].paragraphs[0]
        pv.paragraph_format.space_after = Pt(3)
        rich(pv, v, size=10)
    fix_widths(dt_, [1.3, 5.4])

    # 7 Open items
    heading(7, H[6])
    oi = open_items(d)
    table(T["open_headers"],
          [[l["id"], l["entry"], tr(d, l["owner"]), l["due"]] for l in oi], [0.5, 4.2, 1.2, 0.85])

    # 8 Change log
    heading(8, H[7])
    for c in d["changelog"]:
        p = doc.add_paragraph()
        run(p, c["date"] + "   ", size=9.5, color=MUTED)
        rich(p, c["text"], size=10)

    # Footer
    fp = sec.footer.paragraphs[0]
    run(fp, T["footer"].format(**d), size=8, color=MUTED)

    doc.core_properties.title = T["title"].format(**d)
    doc.core_properties.author = next(x["name"] for x in d["people"] if x["org"] == "ClickHouse" and x.get("lead"))
    doc.save(path)


# ---------------------------------------------------------------- xlsx

def render_xlsx(d, path):
    from openpyxl import Workbook
    from openpyxl.formatting.rule import CellIsRule, DataBarRule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()
    thin = Side(style="thin", color="D9DEE4")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    head_fill = PatternFill("solid", fgColor=HEAD)
    head_font = Font(name=FONT, bold=True, size=10)
    body_font = Font(name=FONT, size=10)
    link_font = Font(name=FONT, size=10, color=LINKC, underline="single")
    wrap = Alignment(wrap_text=True, vertical="top")
    MAXROW = 500

    fills = {
        "pass": (PatternFill("solid", fgColor="E0F1E7"), Font(name=FONT, size=10, color="1C6B43", bold=True)),
        "prog": (PatternFill("solid", fgColor="FAEED3"), Font(name=FONT, size=10, color="7E5200", bold=True)),
        "block": (PatternFill("solid", fgColor="FCE5E2"), Font(name=FONT, size=10, color="A6241B", bold=True)),
        "idle": (PatternFill("solid", fgColor="ECEFF3"), Font(name=FONT, size=10, color="566070")),
        "next": (PatternFill("solid", fgColor="E6ECFF"), Font(name=FONT, size=10, color="2446C7")),
    }

    def paint(ws, rng, mapping):
        for value, key in mapping.items():
            f, fo = fills[key]
            ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=[f'"{value}"'], fill=f, font=fo))

    def sheet(ws, headers, widths, rows, start=1):
        for i, (h, w) in enumerate(zip(headers, widths), 1):
            c = ws.cell(row=start, column=i, value=h)
            c.font, c.fill, c.border, c.alignment = head_font, head_fill, box, Alignment(vertical="center")
            ws.column_dimensions[get_column_letter(i)].width = w
        for r_i, row in enumerate(rows, start + 1):
            for c_i, val in enumerate(row, 1):
                c = ws.cell(row=r_i, column=c_i)
                if isinstance(val, tuple):  # (label, url)
                    c.value, c.hyperlink, c.font = val[0], val[1], link_font
                else:
                    c.value, c.font = val, body_font
                if isinstance(val, dt.date):
                    c.number_format = "yyyy-mm-dd"
                c.border, c.alignment = box, wrap
        ws.freeze_panes = ws.cell(row=start + 1, column=2)
        ws.auto_filter.ref = f"A{start}:{get_column_letter(len(headers))}{start + len(rows)}"

    T = lang(d)
    E = lambda v: tr(d, v)  # noqa: E731  stored value of a canonical enum in this tracker's language

    def dropdown(ws, rng, values):
        dv = DataValidation(type="list", formula1='"' + ",".join(values) + '"', allow_blank=True)
        dv.error, dv.errorTitle = T["dropdown_error"]
        ws.add_data_validation(dv)
        dv.add(rng)

    def col_range(cols, field):
        letter = get_column_letter(next(i for i, c in enumerate(cols, 1) if c[1] == field))
        return letter, f"{letter}2:{letter}{MAXROW}"

    owners = [p["name"] for p in d["people"]] + [E("Joint")]
    if len(",".join(owners)) > 250:
        raise SystemExit("owner list too long for an inline dropdown")

    tabs = T["tabs"]
    # Formulas reference other tabs by name; quote names so any language works.
    REQ, PRE, LOG = (f"'{tabs[k]}'" for k in ("Requirements", "Prereqs", "Log"))

    # Summary (formulas only, filled below once the other tabs exist)
    ws = wb.active
    ws.title = tabs["Summary"]

    # Requirements: the Summary formulas locate columns by field, so an optional column shifts nothing.
    rcols = req_columns(d)

    def req_cell(r, field):
        v = r.get(field, "")
        if field == "docs":
            return (v["label"], v["url"])
        if field in ("target", "updated"):
            return as_date(v)
        return E(v) if field in ENUM_FIELDS else v

    wr = wb.create_sheet(tabs["Requirements"])
    reqs = d["requirements"]
    sheet(wr, [header(d, c[0]) for c in rcols], [c[2] for c in rcols],
          [[req_cell(r, c[1]) for c in rcols] for r in reqs])
    A, _ = col_range(rcols, "id")
    F, f_rng = col_range(rcols, "criterion")
    G, g_rng = col_range(rcols, "priority")
    H, h_rng = col_range(rcols, "origin")
    K, k_rng = col_range(rcols, "status")
    dropdown(wr, col_range(rcols, "type")[1], [E(x) for x in TYPES])
    dropdown(wr, f_rng, [c["id"] for c in d["criteria"]])
    dropdown(wr, g_rng, [E(x) for x in PRIORITY])
    dropdown(wr, h_rng, [d["customer"], E("Proposed")])
    dropdown(wr, col_range(rcols, "owner")[1], owners)
    dropdown(wr, k_rng, [E(x) for x in REQ_STATUS])
    if has_methods(d):
        dropdown(wr, col_range(rcols, "method")[1], [E(x) for x in METHODS])
    paint(wr, k_rng, {E("Pass"): "pass", E("In progress"): "prog", E("Blocked"): "block", E("Fail"): "block",
                      E("Not started"): "idle", E("Descoped"): "idle", E("Next phase"): "next"})
    paint(wr, h_rng, {d["customer"]: "pass", E("Proposed"): "idle"})

    def plain_cell(x, field):
        v = x[field]
        if field in ("due", "date"):
            return as_date(v)
        return E(v) if field in ENUM_FIELDS else v

    wp = wb.create_sheet(tabs["Prereqs"])
    sheet(wp, [header(d, c[0]) for c in PREREQ_COLUMNS], [c[2] for c in PREREQ_COLUMNS],
          [[plain_cell(p, c[1]) for c in PREREQ_COLUMNS] for p in d["prereqs"]])
    dropdown(wp, col_range(PREREQ_COLUMNS, "owner")[1], owners)
    PS, ps_rng = col_range(PREREQ_COLUMNS, "status")
    dropdown(wp, ps_rng, [E(x) for x in PREREQ_STATUS])
    paint(wp, ps_rng, {E("Done"): "pass", E("Open"): "prog", E("Blocked"): "block"})

    wl = wb.create_sheet(tabs["Log"])
    sheet(wl, [header(d, c[0]) for c in LOG_COLUMNS], [c[2] for c in LOG_COLUMNS],
          [[plain_cell(l, c[1]) for c in LOG_COLUMNS] for l in d["log"]])
    dropdown(wl, col_range(LOG_COLUMNS, "type")[1], [E(x) for x in LOG_TYPES])
    dropdown(wl, col_range(LOG_COLUMNS, "owner")[1], owners)
    LS, ls_rng = col_range(LOG_COLUMNS, "state")
    dropdown(wl, ls_rng, [E(x) for x in LOG_STATE])
    paint(wl, ls_rng, {E("Open"): "prog", E("Closed"): "idle"})

    # Summary: Business value first (same order as the doc), then totals, then criteria.
    # Row positions are fixed up front because the value roll-ups reference the criteria rows below.
    from openpyxl.cell.rich_text import CellRichText, TextBlock
    from openpyxl.cell.text import InlineFont

    RU = lambda v: T["rollup"].get(v) or E(v)  # noqa: E731  roll-up label in this tracker's language
    OF = T["of"]
    must, pas = E("Must"), E("Pass")
    kpis = [
        f'=COUNTIFS({REQ}!{G}:{G},"{must}",{REQ}!{K}:{K},"{pas}")&"{OF}"&'
        f'COUNTIFS({REQ}!{G}:{G},"{must}",{REQ}!{K}:{K},"<>{E("Descoped")}")',
        f'=COUNTIF({REQ}!{K}:{K},"{E("Blocked")}")',
        f'=COUNTIF({PRE}!{PS}:{PS},"{E("Done")}")&"{OF}"&(COUNTA({PRE}!A:A)-1)',
        f'=COUNTIF({REQ}!{K}:{K},"{E("Next phase")}")',
        f'=COUNTIF({LOG}!{LS}:{LS},"{E("Open")}")',
    ]
    kpis = list(zip(T["kpis"], kpis))
    outcomes = d["value"]["outcomes"]
    v_label = 4
    v_hdr = v_label + 1
    v_first, v_last = v_hdr + 1, v_hdr + len(outcomes)
    k_label = v_last + 2
    k_first = k_label + 1
    c_label = k_first + len(kpis) + 1
    c_hdr = c_label + 1
    c_first, c_last = c_hdr + 1, c_hdr + len(d["criteria"])

    ws["A1"] = T["sum_title"].format(**d)
    ws["A1"].font = Font(name=FONT, bold=True, size=14)
    ws["A2"] = T["sum_note"]
    ws["A2"].font = Font(name=FONT, italic=True, size=10, color=MUTED)
    for row, label in zip((v_label, k_label, c_label), T["sum_sections"]):
        ws.cell(row=row, column=1, value=label).font = Font(name=FONT, bold=True, size=12)

    widths = [8, 58, 11, 14, 13, 13, 11, 15]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    def header_row(row, headers):
        for i, h in enumerate(headers, 1):
            c = ws.cell(row=row, column=i, value=h)
            c.font, c.fill, c.border = head_font, head_fill, box

    def met_count(ids):
        """How many proving items are done: a criterion counts when its roll-up is Met, a requirement when it passes."""
        parts = []
        for x in ids:
            if x.startswith("SC-"):
                parts.append(f'COUNTIFS($A${c_first}:$A${c_last},"{x}",$H${c_first}:$H${c_last},"{RU("Met")}")')
            else:
                parts.append(f'COUNTIFS({REQ}!{A}:{A},"{x}",{REQ}!{K}:{K},"{pas}")')
        return "+".join(parts)

    header_row(v_hdr, T["value_sum_headers"])
    for j, o in enumerate(outcomes):
        n = v_first + j
        ids, cnt = o["proven_by"], met_count(o["proven_by"])
        text = CellRichText(TextBlock(InlineFont(rFont=FONT, sz=10, b=True), o["outcome"]),
                            TextBlock(InlineFont(rFont=FONT, sz=10, color=MUTED), f"\n{T['target']}{o['target']}"))
        vals = [f"BV-{j + 1}", text, E(o["status"]), ", ".join(ids), f'=({cnt})&"{OF}{len(ids)}"',
                E(o["measured_in"]), f"=({cnt})/{len(ids)}",
                f'=IF(G{n}=1,"{RU("Proven")}",IF(G{n}>0,"{RU("Partly proven")}","{RU("Not yet proven")}"))']
        for i, v in enumerate(vals, 1):
            c = ws.cell(row=n, column=i, value=v)
            c.border, c.alignment = box, wrap
            if i != 2:
                c.font = body_font
        ws.cell(row=n, column=7).number_format = "0%"

    for i, (k, f) in enumerate(kpis):
        ws.cell(row=k_first + i, column=2, value=k).font = Font(name=FONT, size=10, color=MUTED)
        c = ws.cell(row=k_first + i, column=3, value=f)
        c.font = Font(name=FONT, size=12, bold=True)
        c.alignment = Alignment(horizontal="left")

    header_row(c_hdr, T["crit_sum_headers"])
    for j, sc in enumerate(d["criteria"]):
        n = c_first + j
        crit = f"{REQ}!{F}:{F},A{n}"
        mst = f'{REQ}!{G}:{G},"{must}"'
        nxt = f'COUNTIFS({crit},{mst},{REQ}!{K}:{K},"{E("Next phase")}")'
        vals = [
            sc["id"], sc["title"], E(sc["status"]),
            f'=COUNTIFS({crit},{mst},{REQ}!{K}:{K},"<>{E("Descoped")}")',
            f'=COUNTIFS({crit},{mst},{REQ}!{K}:{K},"{pas}")',
            f'=COUNTIFS({crit},{mst},{REQ}!{K}:{K},"{E("Blocked")}")',
            f"=IF(D{n}=0,0,E{n}/D{n})",
            # Met: every Must passed. Partly met: some passed and the rest carry to the next phase.
            f'=IF(COUNTIFS({crit},{mst},{REQ}!{K}:{K},"{E("Fail")}")>0,"{RU("Not met")}",'
            f'IF(AND(D{n}>0,E{n}=D{n}),"{RU("Met")}",IF(F{n}>0,"{RU("Blocked")}",'
            f'IF(AND(D{n}>0,E{n}>0,E{n}+{nxt}=D{n}),"{RU("Partly met")}",'
            f'IF(AND(D{n}>0,{nxt}=D{n}),"{RU("Next phase")}",'
            f'IF(COUNTIFS({crit},{REQ}!{K}:{K},"{E("Not started")}")=COUNTIF({REQ}!{F}:{F},A{n}),'
            f'"{RU("Not started")}","{RU("In progress")}"))))))',
        ]
        for i, v in enumerate(vals, 1):
            c = ws.cell(row=n, column=i, value=v)
            c.font, c.border, c.alignment = body_font, box, wrap
        ws.cell(row=n, column=7).number_format = "0%"

    bar = DataBarRule(start_type="num", start_value=0, end_type="num", end_value=1, color="1C6B43")
    for a, b in ((v_first, v_last), (c_first, c_last)):
        ws.conditional_formatting.add(f"G{a}:G{b}", bar)
        paint(ws, f"C{a}:C{b}", {E("Agreed"): "pass", E("Proposed"): "idle"})
    paint(ws, f"H{v_first}:H{v_last}", {RU("Proven"): "pass", RU("Partly proven"): "prog", RU("Not yet proven"): "idle"})
    paint(ws, f"H{c_first}:H{c_last}", {RU("Met"): "pass", RU("Partly met"): "prog", RU("In progress"): "prog",
                                         RU("Blocked"): "block", RU("Not met"): "block", RU("Not started"): "idle",
                                         RU("Next phase"): "next"})

    wb.properties.title = f"{d['customer']} Langfuse POV tracker"
    wb.save(path)


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pov", type=Path)
    ap.add_argument("--out-dir", type=Path)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--no-deck", action="store_true")
    ap.add_argument("--no-pdf", action="store_true")
    a = ap.parse_args()
    try:
        d = json.loads(a.pov.read_text())
    except (OSError, json.JSONDecodeError) as e:
        print(f"cannot read {a.pov}: {e}", file=sys.stderr)
        return 2

    errs = validate(d)
    deck_warns = []
    if "deck" in d and not errs:
        import render_deck
        derrs, deck_warns = render_deck.validate_deck(d)
        errs += derrs
    reqs = d.get("requirements", [])
    must = [r for r in reqs if r["priority"] == "Must" and r["status"] != "Descoped"]
    print(f"{len(d.get('criteria', []))} criteria, {len(reqs)} requirements "
          f"({sum(r['status'] == 'Pass' for r in must)} of {len(must)} Must passing), "
          f"{len(d.get('prereqs', []))} prereqs, {len(open_items(d)) if 'log' in d else 0} open items")
    if errs:
        print(f"FAIL: {len(errs)} problem(s)", file=sys.stderr)
        for e in errs:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print("PASS: data valid")
    warns = concision_warnings(d) + deck_warns
    if warns:
        print(f"CONCISION: {len(warns)} field(s) over their word budget (warnings only, see Step 9 of SKILL.md)")
        for w in warns:
            print(f"  - {w}")
    gates = gating_warnings(d)
    if gates:
        print(f"GATING: {len(gates)} row(s) depend on something this deployment lacks (warnings, see Step 8 of SKILL.md)")
        for g in gates:
            print(f"  - {g}")
    if a.check:
        return 0

    out = a.out_dir or a.pov.parent
    out.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", d["customer"].lower()).strip("-")
    docx_path = out / f"{d['date']}-{slug}-langfuse-pov.docx"
    xlsx_path = out / d["tracker"]["file"]
    render_docx(d, docx_path)
    render_xlsx(d, xlsx_path)
    print(f"wrote {docx_path}\nwrote {xlsx_path}")
    if "deck" in d and not a.no_deck:
        import render_deck
        return render_deck.render(a.pov, d, pdf=not a.no_pdf)
    return 0


if __name__ == "__main__":
    sys.exit(main())
