#!/usr/bin/env python3
"""Read a returned POV tracker (.xlsx) back into pov.json. Dry run by default.

    uv run --with python-docx --with openpyxl python import_tracker.py <pov.json> <tracker.xlsx> [--apply]

Reads the Requirements, Prereqs, and Log tabs by header name, in the language the tracker was
rendered in (pov.json `lang`); the Summary tab is formulas and is ignored. Rows with an existing ID are updated, new IDs are added, IDs missing from
the sheet are reported and kept (rows are never deleted by an import). The merged data must
pass render_pov.validate() before anything is written.

Exit codes: 0 ok (or nothing to change), 1 validation failed, 2 usage or header mismatch.
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from render_pov import ENUM_FIELDS, LOG_COLUMNS, PREREQ_COLUMNS, header, lang, req_columns, untr, validate  # noqa: E402


def tabs(d):
    """Tab name and {header as rendered: field} per tab, matching how render_pov wrote this tracker."""
    names = lang(d)["tabs"]
    spec = {"requirements": ("Requirements", req_columns(d)), "prereqs": ("Prereqs", PREREQ_COLUMNS),
            "log": ("Log", LOG_COLUMNS)}
    return {key: (names[tab], {header(d, c[0]): c[1] for c in cols}) for key, (tab, cols) in spec.items()}
# Fields whose change counts as progress, so the row's Updated date moves to today.
PROGRESS = {"status", "evidence", "notes", "owner", "target"}


class HeaderMismatch(Exception):
    pass


def cell_value(cell, field):
    v = cell.value
    if field == "docs":
        return {"label": str(v or ""), "url": cell.hyperlink.target if cell.hyperlink else ""}
    if isinstance(v, (dt.datetime, dt.date)):
        return v.date().isoformat() if isinstance(v, dt.datetime) else v.isoformat()
    return "" if v is None else str(v).strip()


def read_tab(wb, tab, columns, d):
    if tab not in wb.sheetnames:
        raise HeaderMismatch(f"tracker has no {tab!r} tab")
    ws = wb[tab]
    headers = [c.value for c in ws[1]]
    expected = list(columns)
    if headers[:len(expected)] != expected:
        raise HeaderMismatch(f"{tab}: headers changed, stopping so nothing is misread.\n"
                         f"  expected {expected}\n  found    {headers}")
    rows = []
    for r in ws.iter_rows(min_row=2):
        if not r[0].value:
            continue
        row = {columns[h]: cell_value(r[i], columns[h]) for i, h in enumerate(expected)}
        rows.append({f: untr(d, v) if f in ENUM_FIELDS else v for f, v in row.items()})
    return rows


def merge(current, incoming, key, today, track_updated):
    changes, by_id = [], {x["id"]: x for x in current}
    seen = set()
    for row in incoming:
        rid = row["id"]
        seen.add(rid)
        if rid not in by_id:
            if track_updated and not row.get("updated"):
                row["updated"] = today
            current.append(row)
            changes.append(f"+ {key} {rid}: added")
            continue
        old = by_id[rid]
        diff = {f: (old.get(f), v) for f, v in row.items() if f != "id" and (old.get(f) or "") != (v or "")}
        if track_updated:
            diff.pop("updated", None)
        if not diff:
            continue
        for f, (_, v) in diff.items():
            old[f] = v
        if track_updated and PROGRESS & diff.keys():
            old["updated"] = today
        for f, (a, b) in diff.items():
            changes.append(f"~ {key} {rid}.{f}: {a!r} -> {b!r}")
    for rid in by_id:
        if rid not in seen:
            changes.append(f"! {key} {rid}: missing from the sheet, kept in pov.json")
    return changes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pov", type=Path)
    ap.add_argument("tracker", type=Path)
    ap.add_argument("--apply", action="store_true", help="write the merged pov.json")
    ap.add_argument("--today", default=dt.date.today().isoformat())
    a = ap.parse_args()

    from openpyxl import load_workbook
    try:
        d = json.loads(a.pov.read_text())
        wb = load_workbook(a.tracker)
    except Exception as e:  # noqa: BLE001
        print(f"cannot read input: {e}", file=sys.stderr)
        return 2

    changes = []
    try:
        incoming = {key: read_tab(wb, tab, cols, d) for key, (tab, cols) in tabs(d).items()}
    except HeaderMismatch as e:
        print(e, file=sys.stderr)
        return 2
    for key in incoming:
        changes += merge(d[key], incoming[key], key, a.today, track_updated=(key == "requirements"))
    d["log"].sort(key=lambda l: int(l["id"].split("-")[1]), reverse=True)

    if not changes:
        print("no changes: the tracker matches pov.json")
        return 0
    print("\n".join(changes))
    errs = validate(d)
    if errs:
        print(f"FAIL: merged data has {len(errs)} problem(s); nothing written", file=sys.stderr)
        for e in errs:
            print(f"  - {e}", file=sys.stderr)
        return 1
    if not a.apply:
        print(f"PASS: {len(changes)} change(s) valid. Dry run; re-run with --apply to write.")
        return 0
    a.pov.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n")
    print(f"PASS: wrote {len(changes)} change(s) to {a.pov}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
