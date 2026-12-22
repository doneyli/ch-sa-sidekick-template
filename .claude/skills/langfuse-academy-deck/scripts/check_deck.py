#!/usr/bin/env python3
"""Content checks for the deck folder: run after every edit, before building or sending.

  - when both languages are checked, the English and Spanish files have the same slides, in the same order, with
    the same structure (ids, layouts, tiers, minutes, stages, footers, and the shape of every field), and their
    meta.date and meta.reviewed agree. English only by default; --lang es checks the Spanish edition, --lang en,es
    both. An edition that is present but not checked is reported with its date, as a note, not a problem.
  - no em dashes or arrows anywhere, and none of the filler phrases the SA persona bans
  - every slide has speaker notes, every footer links langfuse.com
  - the core path stays inside meta.coreBudget (default 20 to 30 minutes)

usage: check_deck.py <deck folder> [--lang en|es|en,es]      exit 0 = clean, 1 = problems found
"""
import json
import re
import sys
from pathlib import Path

BANNED_CHARS = {"—": "em dash", "→": "arrow", "←": "arrow", "⇒": "arrow"}
BANNED_PHRASES = [
    "it's worth noting", "that being said", "essentially", "long story short", "going forward",
    "moving forward", "level-set", "level set", "circle back", "touch base", "north star",
    "low-hanging fruit", "gotcha", "here's the kicker", "the money shot", "great question",
]
CORE_BUDGET = (20, 30)


def shape(v):
    if isinstance(v, dict):
        return {k: shape(x) for k, x in v.items()}
    if isinstance(v, list):
        return [shape(x) for x in v]
    return type(v).__name__


def main():
    args = sys.argv[1:]
    langs = ["en"]
    if "--lang" in args:
        i = args.index("--lang")
        langs = args[i + 1].split(",") if i + 1 < len(args) else []
        del args[i:i + 2]
    if len(args) != 1 or not langs or any(l not in ("en", "es") for l in langs):
        sys.exit(__doc__)
    d = Path(args[0])
    problems = []
    files = {"en": d / "deck.json", "es": d / "deck.es.json"}
    missing = [files[l].name for l in langs if not files[l].exists()]
    if missing:
        sys.exit(f"no {' or '.join(missing)} in {d}")
    decks = {k: json.loads(files[k].read_text()) for k in langs}
    main_lang = "en" if "en" in decks else "es"  # a Spanish-only check (a Spanish POV) stands on its own
    for other in ("en", "es"):
        if other not in decks and files[other].exists():
            od = json.loads(files[other].read_text())["meta"].get("date")
            md = decks[main_lang]["meta"].get("date")
            state = "the same date" if od == md else f"dated {od}, against {md} here"
            print(f"  NOTE {files[other].name} not checked or built this run: {state}")

    for lang, deck in decks.items():
        raw = files[lang].read_text()
        for ch, what in BANNED_CHARS.items():
            if ch in raw:
                problems.append(f"{files[lang].name}: {raw.count(ch)} {what}(s); use a regular dash, colon, or comma")
        if lang == "en":
            low = raw.lower()
            for ph in BANNED_PHRASES:
                if ph in low:
                    problems.append(f"{files[lang].name}: banned phrase '{ph}'")
        for n, s in enumerate(deck["slides"], 1):
            if not s.get("notes"):
                problems.append(f"{files[lang].name} slide {n} ({s['id']}): no speaker notes")
            if not s.get("footer", {}).get("url", "").startswith("https://langfuse.com/"):
                problems.append(f"{files[lang].name} slide {n} ({s['id']}): footer must link a langfuse.com page")

    if "es" in decks and "en" in decks:
        en, es = decks["en"], decks["es"]
        for key in ("date", "reviewed"):
            if en["meta"].get(key) != es["meta"].get(key):
                problems.append(f"meta.{key} differs: en={en['meta'].get(key)} es={es['meta'].get(key)}")
        if [s["id"] for s in en["slides"]] != [s["id"] for s in es["slides"]]:
            problems.append("slide ids or order differ between deck.json and deck.es.json")
        else:
            for a, b in zip(en["slides"], es["slides"]):
                for k in ("tier", "minutes", "layout", "stage", "footer"):
                    if a.get(k) != b.get(k):
                        problems.append(f"slide {a['id']}: '{k}' differs between languages")
                sa = {k: shape(v) for k, v in a.items() if k != "notes"}
                sb = {k: shape(v) for k, v in b.items() if k != "notes"}
                if sa != sb:
                    problems.append(f"slide {a['id']}: field structure differs between languages")
        if shape(en.get("stageTiles")) != shape(es.get("stageTiles")):
            problems.append("stageTiles structure differs between languages")
        if en.get("loopReturns") != es.get("loopReturns"):  # the loop's return lines stay in English, like the tiles
            problems.append("loopReturns differs between languages")

    budget = tuple(decks[main_lang]["meta"].get("coreBudget", CORE_BUDGET))
    core = sum(s["minutes"] for s in decks[main_lang]["slides"] if s["tier"] == "core")
    total = sum(s["minutes"] for s in decks[main_lang]["slides"])
    if not budget[0] <= core <= budget[1]:
        problems.append(f"core path is {core:g} min; the brief is {budget[0]} to {budget[1]}")

    print(f"{len(decks[main_lang]['slides'])} slides, languages: {', '.join(decks)}; core path {core:g} min, full deck {total:g} min")
    for p in problems:
        print("  PROBLEM", p)
    print("content checks: " + ("clean" if not problems else f"{len(problems)} problem(s)"))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
