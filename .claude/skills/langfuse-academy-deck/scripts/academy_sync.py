#!/usr/bin/env python3
"""Track the public Langfuse Academy against the snapshot the deck was built from.

The deck folder holds academy.lock.json: the upstream commit the slides were last checked against,
plus the git blob SHA of every tracked file. Comparing blob SHAs against the live tree tells us which
pages changed without downloading anything, and git blob SHAs are exactly what GitHub reports.

Commands (all take --dir <deck folder>):
  check   Drift report: changed, added, removed pages, the commits behind them, and which slides cite
          each page. Exit 0 = in sync, 1 = drift found, 2 = error. Read-only.
  diff    Write a unified diff (pinned vs current) and the full current text of every changed or added
          page to --out, for reading before editing slides. Read-only apart from --out.
  urls    HTTP-check every link the deck carries, both languages. Exit 1 if any is not 200.
  lock    Re-pin academy.lock.json to the current upstream commit. Run only after a refresh is applied
          and reviewed, or to create the first lock.
  pins    Check deck.sources.json, which ties every visible slide field to the Academy passage it comes
          from. Default: every field has a source (or a stated reason for having none) and every quoted
          passage exists at the pinned commit. --upstream: which passages changed since the pin, and so
          which fields a refresh may touch. --offline: the coverage half only, no network.
          Exit 0 = clean, 1 = problems or changed passages, 2 = error.

Stdlib only. Set GITHUB_TOKEN (or GH_TOKEN) to lift the 60 requests/hour anonymous limit; a check
uses three API calls and raw file downloads do not count against it.
"""
import argparse
import difflib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = "langfuse/langfuse-docs"
BRANCH = "main"
INCLUDE = ("content/academy/", "components/academy/")
EXCLUDE = ("content/academy/japan/", "components/academy/japan/")
SITE = "https://langfuse.com"
DECK_FILES = ("deck.json", "deck.es.json")
LOCK = "academy.lock.json"
SOURCES = "deck.sources.json"
# Slide keys the pins do not cover. Most are layout and bookkeeping. Speaker notes are the presenter's talk track,
# footers are links the `urls` command checks, and the eyebrow is the section label above the title: a loop step's
# name (pinned once, through `stages`) or a deck section name.
NOT_FACE = {"id", "tier", "minutes", "layout", "stage", "notes", "footer", "section", "colWeights", "eyebrow"}
DECK_FACE = ("meta.title", "meta.subtitle", "meta.presenter", "stages", "stageTiles", "loopReturns")
UA = {"User-Agent": "langfuse-academy-deck-sync"}


def http(url, accept=None):
    headers = dict(UA)
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    if accept:
        headers["Accept"] = accept
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def api(path):
    return json.loads(http(f"https://api.github.com/repos/{REPO}/{path}", "application/vnd.github+json"))


def raw(ref, path):
    try:
        return http(f"https://raw.githubusercontent.com/{REPO}/{ref}/{path}").decode("utf-8")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def tracked(path):
    return path.startswith(INCLUDE) and not path.startswith(EXCLUDE) and path.endswith((".mdx", ".tsx", ".json"))


def upstream():
    head = api(f"commits/{BRANCH}")
    tree = api(f"git/trees/{head['sha']}?recursive=1")
    if tree.get("truncated"):
        sys.exit("error: upstream tree listing was truncated; cannot compare safely")
    files = {t["path"]: t["sha"] for t in tree["tree"] if t["type"] == "blob" and tracked(t["path"])}
    return head["sha"], head["commit"]["committer"]["date"], files


def commit_history(scope, since):
    """Commits touching scope since the pin, or None when GitHub will not answer.

    The file comparison in `check` is complete without this; the commit messages only add context. GitHub answers this
    query with HTTP 422 ("The request is taking too long to process") often enough that it must not fail the check.
    """
    for attempt in (1, 2):
        try:
            return api(f"commits?path={scope}&since={since}&per_page=50")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429):  # rate limit or bad token: a real error, with its own fix in SKILL.md
                raise
        except (urllib.error.URLError, TimeoutError):
            pass
        if attempt == 1:
            time.sleep(2)
    return None


def page_url(path):
    """content/academy/evaluate/index.mdx -> https://langfuse.com/academy/evaluate"""
    m = re.match(r"content/(academy(?:/.*)?)\.mdx$", path)
    if not m:
        return None
    slug = re.sub(r"/index$", "", m.group(1))
    return f"{SITE}/{slug}"


def deck_slides(deck_dir):
    path = Path(deck_dir) / "deck.json"
    return json.loads(path.read_text())["slides"]


def citations(deck_dir):
    """url (no anchor) -> [slide numbers that link it in the footer, a link, or the notes]"""
    cites = {}
    for n, s in enumerate(deck_slides(deck_dir), 1):
        urls = set()
        if s.get("footer"):
            urls.add(s["footer"]["url"])
        for item in s.get("links", []):
            urls.add(item[2])
        if s.get("link"):
            urls.add(s["link"]["url"])
        for note in s.get("notes", []):
            urls.update(re.findall(r"https?://[^\s)]+", note))
            urls.update("https://" + u for u in re.findall(r"(?<!/)langfuse\.com/[^\s),]+", note))
        for u in urls:
            cites.setdefault(u.split("#")[0].rstrip("/.").rstrip("/"), set()).add(n)
    return {u: sorted(v) for u, v in cites.items()}


def slides_for(path, cites, deck_dir):
    if path.endswith("components/academy/LoopDiagram.tsx"):
        layouts = {"title", "loop", "loop-close"}
        return sorted(n for n, s in enumerate(deck_slides(deck_dir), 1) if s["layout"] in layouts), "loop diagram tiles (stageTiles in both deck files)"
    url = page_url(path)
    if url:
        return cites.get(url, []), url
    return [], "component (check whether a slide redraws it)"


def load_lock(deck_dir):
    p = Path(deck_dir) / LOCK
    if not p.exists():
        sys.exit(f"error: no {LOCK} in {deck_dir}; run `lock` once to pin the current upstream")
    return json.loads(p.read_text())


def cmd_check(a):
    lock = load_lock(a.dir)
    head, head_date, now = upstream()
    old = lock["files"]
    changed = sorted(p for p in now if p in old and now[p] != old[p])
    added = sorted(p for p in now if p not in old)
    removed = sorted(p for p in old if p not in now)
    cites = citations(a.dir)
    commits, no_history = [], []
    if changed or added or removed:
        for scope in ("content/academy", "components/academy"):
            found = commit_history(scope, lock["commitDate"])
            if found is None:
                no_history.append(scope)
                continue
            for c in found:
                if c["sha"] != lock["commit"]:
                    commits.append((c["commit"]["committer"]["date"][:10], c["sha"][:10], c["commit"]["message"].split("\n")[0]))
    report = {
        "pinned": {"commit": lock["commit"][:10], "date": lock["commitDate"][:10], "lockedAt": lock["lockedAt"]},
        "upstream": {"commit": head[:10], "date": head_date[:10]},
        "changed": [], "added": [], "removed": [],
        "commits": sorted(set(commits), reverse=True),
        "commitsUnavailable": no_history,
    }
    for key, paths in (("changed", changed), ("added", added), ("removed", removed)):
        for p in paths:
            slides, what = slides_for(p, cites, a.dir)
            report[key].append({"path": p, "slides": slides, "maps_to": what})
    if a.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Pinned  {report['pinned']['commit']} ({report['pinned']['date']}), locked {lock['lockedAt']}")
        print(f"Upstream {report['upstream']['commit']} ({report['upstream']['date']})")
        if not (changed or added or removed):
            print("In sync: no tracked Academy file changed since the pin.")
        for key, label in (("changed", "Changed"), ("added", "Added upstream (new page: decide whether it needs a slide)"), ("removed", "Removed upstream")):
            if report[key]:
                print(f"\n{label}:")
                for r in report[key]:
                    s = ", ".join(map(str, r["slides"])) or "none"
                    print(f"  {r['path']}\n      slides {s}  ({r['maps_to']})")
        if report["commits"]:
            print("\nUpstream commits touching the Academy since the pin:")
            for d, sha, msg in report["commits"]:
                print(f"  {d} {sha} {msg}")
        if no_history:
            print(f"\nNOTE GitHub did not return the commit list for {' or '.join(no_history)}. The file list above is complete; "
                  "the commit messages are context only. Rerun later to see them.")
    return 1 if (changed or added or removed) else 0


def cmd_diff(a):
    lock = load_lock(a.dir)
    head, _, now = upstream()
    old = lock["files"]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    paths = sorted(p for p in now if old.get(p) != now[p]) + sorted(p for p in old if p not in now)
    if not paths:
        print("Nothing to diff: in sync.")
        return 0
    for p in paths:
        before = raw(lock["commit"], p) if p in old else ""
        after = raw(head, p) if p in now else ""
        stem = p.replace("/", "__")
        diff = difflib.unified_diff((before or "").splitlines(keepends=True), (after or "").splitlines(keepends=True),
                                    fromfile=f"{p}@{lock['commit'][:10]}", tofile=f"{p}@{head[:10]}")
        (out / f"{stem}.diff").write_text("".join(diff))
        if after:
            (out / f"{stem}.current").write_text(after)
        print(f"{p}\n  diff    {out / (stem + '.diff')}" + (f"\n  current {out / (stem + '.current')}" if after else "\n  (removed upstream)"))
    return 0


def cmd_urls(a):
    urls = set()
    for name in DECK_FILES:
        f = Path(a.dir) / name
        if not f.exists():
            continue
        text = f.read_text()
        urls.update(u.rstrip('",.') for u in re.findall(r"https://[^\s\"')]+", text))
    bad = 0
    for u in sorted(urls):
        try:
            req = urllib.request.Request(u, headers=UA, method="GET")
            with urllib.request.urlopen(req, timeout=30) as r:
                code = r.status
        except urllib.error.HTTPError as e:
            code = e.code
        except Exception as e:  # network failure is a failure, not a pass
            code = f"error: {e}"
        if code != 200:
            bad += 1
            print(f"  {code}  {u}")
    print(f"{len(urls)} links checked, {bad} not OK")
    return 1 if bad else 0


def cmd_lock(a):
    head, head_date, now = upstream()
    lock = {
        "repo": REPO, "branch": BRANCH, "commit": head, "commitDate": head_date,
        "lockedAt": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "tracked": {"include": list(INCLUDE), "exclude": list(EXCLUDE)},
        "files": dict(sorted(now.items())),
    }
    (Path(a.dir) / LOCK).write_text(json.dumps(lock, indent=2) + "\n")
    print(f"Pinned {len(now)} files at {head[:10]} ({head_date[:10]}) in {Path(a.dir) / LOCK}")
    return 0


# ---------------------------------------------------------------- source pins

def parse_path(text):
    """'cards[2].head' -> ('cards', 2, 'head')"""
    out = []
    for name, idx in re.findall(r"([^.\[\]]+)|\[(\d+)\]", text):
        out.append(name if name else int(idx))
    if not out or show_path(out) != text:
        raise ValueError(f"cannot read field path '{text}'")
    return tuple(out)


def show_path(keys):
    out = ""
    for k in keys:
        out += f"[{k}]" if isinstance(k, int) else (("." if out else "") + k)
    return out


def walk(obj, keys):
    """The value at keys, or raise KeyError."""
    for k in keys:
        if isinstance(k, int):
            if not isinstance(obj, list) or k >= len(obj):
                raise KeyError(k)
            obj = obj[k]
        else:
            if not isinstance(obj, dict) or k not in obj:
                raise KeyError(k)
            obj = obj[k]
    return obj


def leaves(obj, prefix=()):
    """Every string or number under obj, as key tuples."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from leaves(v, prefix + (k,))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from leaves(v, prefix + (i,))
    elif isinstance(obj, (str, int, float)) and not isinstance(obj, bool):
        yield prefix


def squash(text):
    """Whitespace-insensitive form, so a re-wrapped line upstream is not a change."""
    return re.sub(r"\s+", " ", text).strip()


def nearest(quote, text):
    """The stretch of text that most resembles quote, widened to whole words or a sentence, or None when nothing is close."""
    q, t = squash(quote), squash(text)
    if not q or not t:
        return None
    width, step = int(len(q) * 1.15) + 10, max(8, len(q) // 6)

    def score(i):
        return difflib.SequenceMatcher(None, q, t[i:i + width], autojunk=False).ratio()

    last = max(1, len(t) - width + step)
    best, at = max((score(i), i) for i in range(0, last, step))
    best, at = max((score(i), i) for i in range(max(0, at - step), min(len(t), at + step + 1)))  # then to the character
    if best < 0.45:
        return None
    lo, hi = at, min(len(t), at + width)
    cut = t.rfind(". ", max(0, lo - 80), lo + 1)
    lo = cut + 2 if cut >= 0 else t.rfind(" ", 0, lo + 1) + 1
    stop = t.find(". ", max(hi - 20, lo), hi + 80)
    if stop >= 0:
        hi = stop + 1
    else:
        gap = t.find(" ", hi)
        hi = len(t) if gap < 0 else gap
    return t[lo:hi].strip()


def replaced_block(quote, old, new):
    """What stands in new where quote stood in old: the lines a line diff puts in its place, squashed.

    None when quote is not in old, '' when its lines were deleted.
    """
    old_lines, new_lines = old.splitlines(), new.splitlines()
    starts, parts, pos = [], [], 0
    for line in old_lines:  # where each old line begins in the squashed text
        starts.append(pos)
        sq = squash(line)
        if sq:
            parts.append(sq)
            pos += len(sq) + 1
    q = squash(quote)
    k = " ".join(parts).find(q)
    if k < 0:
        return None
    first = max(i for i, st in enumerate(starts) if st <= k)
    final = max(i for i, st in enumerate(starts) if st < k + len(q))
    spans = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old_lines, new_lines, autojunk=False).get_opcodes():
        if i2 <= first or i1 > final:
            continue
        if tag == "equal":
            spans += [j1 + max(i1, first) - i1, j1 + min(i2, final + 1) - i1]
        else:
            spans += [j1, j2]
    return squash("\n".join(new_lines[min(spans):max(spans)])) if spans else ""


def current_passage(quote, old, new):
    """The text that replaced quote upstream, or None when nothing close is left.

    A line diff says what stands in its place. When that is unrelated text, the page was rewritten around it, so
    fall back to the closest stretch anywhere on the page.
    """
    q = squash(quote)
    block = replaced_block(quote, old, new) if old else None
    if block and len(block) > 2 * len(q) + 120:
        block = nearest(quote, block)
    if block and difflib.SequenceMatcher(None, q, block, autojunk=False).ratio() >= 0.45:
        return block
    return nearest(quote, new)


def load_sources(deck_dir):
    p = Path(deck_dir) / SOURCES
    if not p.exists():
        print(f"error: no {SOURCES} in {deck_dir}; this deck has no source pins", file=sys.stderr)
        sys.exit(2)
    return json.loads(p.read_text())


def read_pins(deck, src):
    """-> (pins, own, problems). A pin is {slide, n, base, fields, file, quote}; own maps (slide, keys) to a reason.

    slide is the slide id, or None for deck-level fields (stages, stageTiles, the title-slide meta); base is the object
    the field paths are read from. Problems cover unknown slides, paths that do not exist, and unreadable entries.
    """
    by_id = {s["id"]: (n, s) for n, s in enumerate(deck["slides"], 1)}
    pins, own, problems = [], {}, []
    blocks = [(None, 0, deck, src.get("deck", {}))]
    for sid, block in src.get("slides", {}).items():
        if sid not in by_id:
            problems.append(f"{SOURCES}: slide '{sid}' is not in deck.json")
            continue
        blocks.append((sid, by_id[sid][0], by_id[sid][1], block))
    for sid, n, base, block in blocks:
        where = f"slide {n} ({sid})" if sid else "deck"
        for pin in block.get("pins", []):
            if not pin.get("file") or not pin.get("quote", "").strip() or not pin.get("fields"):
                problems.append(f"{where}: a pin needs fields, file, and quote: {json.dumps(pin, ensure_ascii=False)[:120]}")
                continue
            fields = []
            for f in pin["fields"]:
                try:
                    keys = parse_path(f)
                    walk(base, keys)
                    fields.append(keys)
                except (ValueError, KeyError):
                    problems.append(f"{where}: pinned field '{f}' does not exist")
            pins.append({"slide": sid, "n": n, "base": base, "fields": fields, "file": pin["file"], "quote": pin["quote"]})
        for f, reason in block.get("own", {}).items():
            try:
                keys = parse_path(f)
                walk(base, keys)
                own[(sid, keys)] = reason
            except (ValueError, KeyError):
                problems.append(f"{where}: 'own' field '{f}' does not exist")
            if not str(reason).strip():
                problems.append(f"{where}: 'own' field '{f}' needs a reason")
    return pins, own, problems


def coverage(deck, pins, own):
    """-> (total leaves, [uncovered 'where: path']). Every visible leaf needs a pin or an 'own' reason at or above it."""
    covered = {}
    for pin in pins:
        covered.setdefault(pin["slide"], set()).update(pin["fields"])
    for (sid, keys) in own:
        covered.setdefault(sid, set()).add(keys)

    def is_covered(sid, leaf):
        return any(leaf[:len(c)] == c for c in covered.get(sid, ()))

    total, missing = 0, []
    for f in DECK_FACE:
        keys = parse_path(f)
        try:
            sub = walk(deck, keys)
        except KeyError:
            continue
        for leaf in leaves(sub, keys):
            total += 1
            if not is_covered(None, leaf):
                missing.append(f"deck: {show_path(leaf)}")
    for n, s in enumerate(deck["slides"], 1):
        for key, value in s.items():
            if key in NOT_FACE:
                continue
            for leaf in leaves(value, (key,)):
                total += 1
                if not is_covered(s["id"], leaf):
                    missing.append(f"slide {n} ({s['id']}): {show_path(leaf)}")
    return total, missing


def cmd_pins(a):
    deck_dir = Path(a.dir)
    src = load_sources(deck_dir)
    deck = json.loads((deck_dir / "deck.json").read_text())
    pins, own, problems = read_pins(deck, src)
    total, missing = coverage(deck, pins, own)
    problems += [f"{m} has no source pin and no 'own' reason" for m in missing]
    es, note = deck_dir / "deck.es.json", None
    if es.exists():  # the pins are per field, so they hold for the Spanish edition as long as the fields line up
        es_deck = json.loads(es.read_text())
        if es_deck["meta"].get("date") == deck["meta"].get("date"):
            es_pins, es_own, es_problems = read_pins(es_deck, src)
            _, es_missing = coverage(es_deck, es_pins, es_own)
            es_problems += [f"{m} has no source pin and no 'own' reason" for m in es_missing]
            problems += [f"deck.es.json: {p}" for p in es_problems if p not in problems]
        else:  # an English-only refresh leaves the Spanish edition behind on purpose: not an error
            note = (f"NOTE deck.es.json is dated {es_deck['meta'].get('date')}, against {deck['meta'].get('date')} here: "
                    "its fields are not checked against the pins until it is refreshed")
    n_own = len(own)
    head_line = f"{len(pins)} pins and {n_own} 'own' fields cover {total - len(missing)} of {total} visible values"
    if note:
        head_line += "\n  " + note

    if a.offline:
        print(head_line)
        for p in problems:
            print("  PROBLEM", p)
        print("source pins (coverage only): " + ("clean" if not problems else f"{len(problems)} problem(s)"))
        return 1 if problems else 0

    lock = load_lock(a.dir)
    for f in sorted({pin["file"] for pin in pins}):
        if f not in lock["files"]:
            problems.append(f"{f} is quoted by a pin but is not a tracked Academy file, so drift there would go unseen")
    cache = {}

    def text_at(ref, path):
        if (ref, path) not in cache:
            cache[(ref, path)] = raw(ref, path)
        return cache[(ref, path)]

    if not a.upstream:
        for pin in pins:
            text = text_at(lock["commit"], pin["file"])
            if text is None or squash(pin["quote"]) not in squash(text):
                where = f"slide {pin['n']} ({pin['slide']})" if pin["slide"] else "deck"
                fields = ", ".join(show_path(f) for f in pin["fields"])
                problems.append(f"{where} {fields}: quote not found in {pin['file']} at the pinned commit: \"{squash(pin['quote'])[:90]}\"")
        print(head_line)
        print(f"Quotes checked against {lock['commit'][:10]} ({lock['commitDate'][:10]})")
        for p in problems:
            print("  PROBLEM", p)
        print("source pins: " + ("clean" if not problems else f"{len(problems)} problem(s)"))
        return 1 if problems else 0

    head, head_date, now = upstream()
    moved = {f for f in {pin["file"] for pin in pins} if now.get(f) != lock["files"].get(f)}
    changed = []
    for pin in pins:
        if pin["file"] not in moved:
            continue  # same blob as at the pin: the passage cannot have changed
        text = text_at(head, pin["file"]) if pin["file"] in now else None
        if text is not None and squash(pin["quote"]) in squash(text):
            continue
        changed.append({
            "slide": pin["slide"], "n": pin["n"], "file": pin["file"],
            "fields": [show_path(f) for f in pin["fields"]],
            "deck": [walk(pin["base"], f) for f in pin["fields"]],
            "pinned": squash(pin["quote"]),
            "now": None if text is None else current_passage(pin["quote"], text_at(lock["commit"], pin["file"]), text),
            "removed": text is None,
        })
    flagged = {(c["slide"], f) for c in changed for f in c["fields"]}
    slides_hit = sorted({c["n"] for c in changed if c["slide"]})
    report = {
        "pinned": {"commit": lock["commit"][:10], "date": lock["commitDate"][:10]},
        "upstream": {"commit": head[:10], "date": head_date[:10]},
        "pins": len(pins), "pinsChanged": len(changed), "fieldsFlagged": len(flagged), "slides": slides_hit,
        "changed": changed, "problems": problems,
    }
    if a.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 1 if (changed or problems) else 0
    print(f"Pinned  {report['pinned']['commit']} ({report['pinned']['date']})")
    print(f"Upstream {report['upstream']['commit']} ({report['upstream']['date']})")
    print(f"{len(pins)} pins: {len(pins) - len(changed)} unchanged upstream, {len(changed)} changed.")
    if not changed:
        print("No pinned passage changed. Every pinned slide field stays as it is.")
    last = object()
    for c in sorted(changed, key=lambda c: (c["n"], c["fields"])):
        if c["slide"] != last:
            print(f"\nSlide {c['n']} ({c['slide']})" if c["slide"] else "\nDeck-level fields")
            last = c["slide"]
        for f, v in zip(c["fields"], c["deck"]):
            print(f"  {f}")
            print(f"      deck    {json.dumps(v, ensure_ascii=False)[:200]}")
        print(f"      pinned  \"{c['pinned']}\"")
        if c["removed"]:
            print(f"      now     {c['file']} was removed upstream")
        elif c["now"]:
            print(f"      now     \"{c['now']}\"")
        else:
            print(f"      now     no close passage left in {c['file']}: rewritten or removed, read the page")
    if changed:
        print(f"\n{len(flagged)} field(s) on slide(s) {', '.join(map(str, slides_hit)) or 'none'} to review. Fields not listed here have "
              "an unchanged source: leave them as they are.\nA passage new to the Academy has no pin yet, so read the changed pages for additions too (`diff`).")
    for p in problems:
        print("  PROBLEM", p)
    return 1 if (changed or problems) else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "diff", "urls", "lock", "pins"):
        p = sub.add_parser(name)
        p.add_argument("--dir", required=True, help="deck folder holding deck.json and academy.lock.json")
        if name in ("check", "pins"):
            p.add_argument("--json", action="store_true")
        if name == "pins":
            mode = p.add_mutually_exclusive_group()
            mode.add_argument("--upstream", action="store_true", help="report passages that changed since the pin")
            mode.add_argument("--offline", action="store_true", help="coverage only: no network, no quote check")
        if name == "diff":
            p.add_argument("--out", required=True, help="folder for .diff and .current files")
    a = ap.parse_args()
    try:
        return {"check": cmd_check, "diff": cmd_diff, "urls": cmd_urls, "lock": cmd_lock, "pins": cmd_pins}[a.cmd](a)
    except urllib.error.URLError as e:
        print(f"error: network: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
