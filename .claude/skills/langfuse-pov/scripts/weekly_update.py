#!/usr/bin/env python3
"""Draft the weekly POV status email from pov.json, in the POV's language. It never sends anything.

    uv run --with python-docx --with openpyxl python weekly_update.py <pov.json> [--since YYYY-MM-DD] [--today YYYY-MM-DD] [--out PATH]

What changed comes from each requirement's `updated` date (import_tracker.py moves it to the import day
on progress) and each Log item's `date`. The window defaults to the 7 days before --today. Run it right
after an `--update` import so those dates are current. Writes a Gmail-ready HTML draft next to pov.json
and prints a plain-text preview; the SA reviews, edits, and sends it.

Exit codes: 0 ok, 1 pov.json fails validation, 2 usage.
"""
import argparse
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from render_pov import LINK, validate  # noqa: E402

EMAIL = {
    "en": {
        "subject": "{customer} · Langfuse POV: week of {date}",
        "hello": "Hi team,",
        "headline": "{passing} of {must} Must requirements pass, {new} of them this week.",
        "headline_none": "{passing} of {must} Must requirements pass.",
        "passed": "Passed this week",
        "progress": "Moved this week",
        "blocked": "Blocked",
        "decided": "Decided this week",
        "need": "What we need from you",
        "ours": "On our side",
        "joint": "Both teams",
        "next": "Next week",
        "due": "by {date}",
        "overdue": "overdue since {date}",
        "more": "and {n} more in the tracker",
        "tracker": "Tracker",
        "bye": "Thanks,",
    },
    "es": {
        "subject": "{customer} · Langfuse POV: semana del {date}",
        "hello": "Hola equipo,",
        "headline": "{passing} de {must} requerimientos obligatorios cumplen, {new} de ellos esta semana.",
        "headline_none": "{passing} de {must} requerimientos obligatorios cumplen.",
        "passed": "Cumplieron esta semana",
        "progress": "Avanzaron esta semana",
        "blocked": "Bloqueados",
        "decided": "Decidido esta semana",
        "need": "Lo que necesitamos de ustedes",
        "ours": "De nuestro lado",
        "joint": "Ambos equipos",
        "next": "Próxima semana",
        "due": "para el {date}",
        "overdue": "vencido desde el {date}",
        "more": "y {n} más en el tracker",
        "tracker": "Tracker",
        "bye": "Saludos,",
    },
}
LIST_CAP = 8  # longer lists point at the tracker instead
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def plain(text):
    return LINK.sub(r"\1", text)


def first_name(name):
    return name.split()[0] if name else name


def build(d, since, today):
    E = EMAIL[d.get("lang", "en")]
    soon = today + dt.timedelta(days=7)
    in_window = lambda s: bool(s) and since < dt.date.fromisoformat(s) <= today  # noqa: E731
    org_of = {p["name"]: p["org"] for p in d["people"]}

    reqs = d["requirements"]
    must = [r for r in reqs if r["priority"] == "Must" and r["status"] != "Descoped"]
    passing = [r for r in must if r["status"] == "Pass"]
    new = [r for r in passing if in_window(r["updated"])]

    sections = []

    def section(key, items):
        if not items:
            return
        shown = items[:LIST_CAP]
        if len(items) > LIST_CAP:
            shown.append(E["more"].format(n=len(items) - LIST_CAP))
        sections.append((E[key], shown))

    line = lambda r: f"{r['id']}: {plain(r['requirement'])}"  # noqa: E731
    section("passed", [line(r) for r in reqs if r["status"] == "Pass" and in_window(r["updated"])])
    section("progress", [line(r) for r in reqs if r["status"] == "In progress" and in_window(r["updated"])])
    section("blocked", [line(r) for r in reqs if r["status"] == "Blocked"])
    section("decided", [f"{l['id']}: {plain(l['entry'])}" for l in d["log"]
                        if l["type"] == "Decision" and in_window(l["date"])])

    # Asks due within a week (or overdue): open Log items and open prerequisites, split by who owns them.
    asks = {"need": [], "ours": [], "joint": []}
    pending = [(l["id"], l["entry"], l["owner"], l["due"]) for l in d["log"] if l["state"] == "Open"]
    pending += [(p["id"], p["item"], p["owner"], p["due"]) for p in d["prereqs"] if p["status"] != "Done"]
    for iid, text, owner, due in sorted(pending, key=lambda x: x[3] or "9999"):
        if not due or dt.date.fromisoformat(due) > soon:
            continue
        when = (E["overdue"] if dt.date.fromisoformat(due) < today else E["due"]).format(date=due)
        if owner == "Joint":
            asks["joint"].append(f"{iid}: {plain(text)} ({when})")
        else:
            side = "ours" if org_of.get(owner) == "ClickHouse" else "need"
            asks[side].append(f"{iid}: {plain(text)} ({first_name(owner)}, {when})")
    for key in ("need", "ours", "joint"):
        section(key, asks[key])

    # Next week: the first timeline row that starts after today.
    upcoming = []
    for t in d["timeline"]:
        found = DATE.findall(t["when"])
        if found and dt.date.fromisoformat(found[0]) > today:
            upcoming.append((found[0], t))
    if upcoming:
        _, t = min(upcoming, key=lambda x: x[0])
        sections.append((E["next"], [f"{t['focus']} ({t['criteria']})"]))

    sa = next((p["name"] for p in d["people"] if p["org"] == "ClickHouse" and p.get("lead")), "")
    head = (E["headline"] if new else E["headline_none"]).format(passing=len(passing), must=len(must), new=len(new))
    return {
        "subject": E["subject"].format(customer=d["customer"], date=today.isoformat()),
        "hello": E["hello"],
        "headline": head,
        "sections": sections,
        "tracker": (E["tracker"], d["tracker"].get("url", "")),
        "bye": (E["bye"], first_name(sa)),
    }


def to_html(m):
    esc = html.escape
    out = [f"<html><head><meta charset=\"utf-8\"><title>{esc(m['subject'])}</title></head>",
           "<body style=\"font-family: Arial, sans-serif; font-size: 14px; color: #1A1F29;\">",
           f"<p>{esc(m['hello'])}</p>", f"<p><b>{esc(m['headline'])}</b></p>"]
    for title, items in m["sections"]:
        out.append(f"<p><b>{esc(title)}</b></p><ul>")
        out += [f"<li>{esc(i)}</li>" for i in items]
        out.append("</ul>")
    label, url = m["tracker"]
    if url:
        out.append(f"<p>{esc(label)}: <a href=\"{esc(url)}\">{esc(url)}</a></p>")
    bye, name = m["bye"]
    out.append(f"<p>{esc(bye)}<br>{esc(name)}</p>")
    out.append("</body></html>")
    return "\n".join(out) + "\n"


def to_text(m):
    lines = [f"Subject: {m['subject']}", "", m["hello"], "", m["headline"]]
    for title, items in m["sections"]:
        lines += ["", title] + [f"- {i}" for i in items]
    label, url = m["tracker"]
    if url:
        lines += ["", f"{label}: {url}"]
    bye, name = m["bye"]
    lines += ["", bye, name]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pov", type=Path)
    ap.add_argument("--today", default=dt.date.today().isoformat())
    ap.add_argument("--since", help="start of the window, exclusive (default: 7 days before --today)")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    try:
        d = json.loads(a.pov.read_text())
        today = dt.date.fromisoformat(a.today)
        since = dt.date.fromisoformat(a.since) if a.since else today - dt.timedelta(days=7)
    except (OSError, ValueError) as e:
        print(f"cannot read input: {e}", file=sys.stderr)
        return 2
    errs = validate(d)
    if errs:
        print(f"FAIL: pov.json has {len(errs)} problem(s); run render_pov.py --check", file=sys.stderr)
        return 1
    m = build(d, since, today)
    slug = re.sub(r"[^a-z0-9]+", "-", d["customer"].lower()).strip("-")
    out = a.out or a.pov.parent / f"{today.isoformat()}-{slug}-weekly-update.html"
    out.write_text(to_html(m))
    print(to_text(m))
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
