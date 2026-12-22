---
name: langfuse-academy-deck
description: Maintain the customer-facing "Langfuse Foundations" enablement deck built from the public Langfuse Academy - check whether the upstream Academy changed since the deck was last synced, refresh the affected slides (English by default, the Spanish edition too when asked), and rebuild every variant (light and dark HTML and .pptx, the .pptx being the source for Google Slides, plus PDF leave-behinds). Use when asked whether the Academy changed, to refresh or update the Academy deck, to rebuild the foundations deck after an edit, to mark the deck reviewed, or when someone mentions the Langfuse Academy slides, the customer enablement deck, or the foundations session. Trigger phrases: "did the Academy change", "refresh the Academy deck", "update the foundations slides", "rebuild the deck", "I reviewed the deck".
arguments: "[--check | --refresh | --build | --reviewed] [--lang en|es|en,es]"
model: opus
compatibility: Network access to api.github.com, raw.githubusercontent.com, and langfuse.com. Building needs node and npm (pptxgenjs 3.12.0 is installed once into ~/.cache/langfuse-academy-deck, nothing global). Visual QA needs Google Chrome, pdftoppm (Poppler), and uv for Pillow. The langfuse-docs MCP is required in --refresh for verifying product facts in speaker notes. The packaged zip carries the deck content in deck/.
---

# Langfuse Academy deck

Maintain the Langfuse Foundations deck: **$ARGUMENTS** (no argument means `--check`).

The deck teaches the public [Langfuse Academy](https://langfuse.com/academy) to customer teams in 25 minutes (core path) to an hour (with deep dives). Every slide paraphrases one Academy module and links it. When the Academy changes upstream, this skill finds what changed, maps it to the slides that cite it, and refreshes the English deck, plus the Spanish edition when the SA asks for it. The 2026-10-08 build history and design decisions are in the deck folder's outline.

## Files

Deck folder: `langfuse-assets/customer-enablement/academy-foundations/` in the ch-sa-sidekick repo (below, `$DECK`). Skill scripts: `.claude/skills/langfuse-academy-deck/scripts/` (below, `$S`). The packaged skill for claude.ai carries the deck folder as `deck/` next to this file; see **Running from the packaged skill**.

| File | What it is | Edited by |
|---|---|---|
| `$DECK/deck.json` | English slide copy, speaker notes, footers, tiers, minutes. The source of truth. | You |
| `$DECK/deck.es.json` | Spanish edition: same ids and structure, translated per `references/content-rules.md` | You |
| `$DECK/deck.sources.json` | Source pins: the Academy passage behind every visible slide field, quoted word for word. See **Source pins** | You, in the same edit as the field |
| `$DECK/academy.lock.json` | Upstream commit and blob SHA of every tracked Academy file the deck was last checked against | `academy_sync.py lock` only |
| `$DECK/2026-10-08-outline.md` | Slide outline, timing recipes, status log | You (status line on every refresh) |
| `$DECK/<date>-langfuse-foundations-deck{-es}-light.html` / `-dark.html` | Presentable decks, two per language | `build.sh` |
| `$DECK/<date>-langfuse-foundations-deck{-es}.pdf` | Leave-behinds, all 25 slides, light | `qa_render.sh` |
| `$DECK/<date>-langfuse-foundations-deck{-es}-light.pptx` / `-dark.pptx` | Sources for the Google Slides copies, two per language | `build.sh` |
| `assets/brand/` | Official Langfuse assets from langfuse.com/brand, unmodified | Nobody, except to replace with newer official files |

**Never hand-edit a generated file.** Change the JSON and rebuild. Tracked upstream: `content/academy/**` and `components/academy/**` in `langfuse/langfuse-docs`, excluding the `japan/` folders. `components/academy/LoopDiagram.tsx` holds the loop tile labels the deck mirrors in `stageTiles` and the return lines it mirrors in `loopReturns`.

Run everything from the repo root:

```bash
DECK=langfuse-assets/customer-enablement/academy-foundations
S=.claude/skills/langfuse-academy-deck/scripts
```

### Running from the packaged skill

On claude.ai there is no repo. The skill folder holds `deck/` (the two content files, the source pins, the lock, the outline, and the current .pptx and PDF outputs) and is read-only, so copy the deck folder somewhere writable before any mode, and point `$DECK` there:

```bash
SKILL=<the folder holding this SKILL.md>
S="$SKILL/scripts"
DECK="$PWD/academy-foundations"
[ -d "$DECK" ] || cp -R "$SKILL/deck" "$DECK"
```

Everything above then works unchanged. Where the environment differs:

- **Files to hand over** are the outputs in `$DECK`: put the .pptx and PDF files where the user can download them, not only in the sandbox.
- **The current deck needs no build.** To share the deck as it stands, hand over the .pptx and PDF files in `deck/` directly.
- **No Chrome** means `qa_render.sh` exits 2 and no PDF is rebuilt. Say so, keep the previous PDF out of the hand-over if the content changed, and check the .pptx with the pptx skill instead.
- **No npm registry access** means `build.sh --html-only`, as in the failure table.
- **No GitHub access** means `--check` cannot run. Say so; do not report the deck as in sync.
- **Edits do not persist** between conversations. After a refresh, hand the user the updated `deck.json`, `deck.es.json` when Spanish was in scope, `deck.sources.json`, `academy.lock.json`, and the outline, so the owner of the ch-sa-sidekick repo can commit them and rebuild the zip.

## Source pins

`deck.sources.json` ties each field a customer reads on a slide (titles, cards, steps, table cells, the loop tiles and return lines) to the passage of the Academy it paraphrases, quoted word for word with the upstream file it is in. A field with no Academy source, such as a section label or a question for the room, is listed under `own` with the reason. Speaker notes, footers, and eyebrows are outside the pins.

The pins make a refresh repeatable. While a field's passage is unchanged upstream, the field is not rewritten, so the same Academy gives the same deck. When a passage changes, only the fields pinned to it come up for review, with the old and the current upstream text side by side.

| Command | What it answers | Exit |
|---|---|---|
| `python3 $S/academy_sync.py pins --dir $DECK` | Does every visible field have a source, and does every quote exist at the pinned commit? | 0 clean, 1 problems |
| `python3 $S/academy_sync.py pins --dir $DECK --upstream` | Which pinned passages changed since the pin, and which fields do they feed? | 0 none, 1 some |
| `python3 $S/academy_sync.py pins --dir $DECK --offline` | The coverage half only, no network. `build.sh` runs it on every build. | 0 clean, 1 problems |

The pins are per field, so they also hold for `deck.es.json` while it has the same fields. A Spanish edition that an English-only refresh left behind (an older `meta.date`) is skipped with a note until it is refreshed.

Two limits to keep in mind. The pins show that a field has a source and that the source still reads the same; they do not judge whether the paraphrase is faithful, which is what the SA's review is for. And a passage that is new to the Academy has no pin yet, so additions still come from reading the changed pages.

## Language

English is the default in every mode. The Spanish edition (`deck.es.json` and the `-es` outputs) is refreshed, built, and rendered only when the SA asks for it: `--lang en,es`, `--lang es` for the Spanish files alone, or in words ("Spanish too"). Never assume they want both. When a `--refresh` or `--build` invocation does not say, ask once before the first edit or build: English only, or English and Spanish? In `--refresh`, ask it with the manifest, so there is one stop. The scripts default to English as well, so a forgotten flag builds English, never both. A Spanish edition left behind is not an error: `check_deck.py` prints its date next to the English one as a note, and the report says it is behind.

## Mode: --check (default, read-only)

1. `python3 $S/academy_sync.py check --dir $DECK` (exit 0 in sync, 1 drift, 2 error) and `python3 $S/academy_sync.py urls --dir $DECK` (every link in both languages). On drift, also `python3 $S/academy_sync.py pins --dir $DECK --upstream`.
2. Report in a few lines: pinned commit and date, upstream commit and date, then each changed, added, or removed file with the slides that cite it and the upstream commit messages behind it. Then the slide fields whose pinned passage changed, by slide number. For each changed page, say in one sentence whether it looks like wording only or a change in substance, from the commit message and a skim of `academy_sync.py diff`. Name any dead link.
3. If anything changed, end with the next command: `/langfuse-academy-deck --refresh`. Change nothing.

## Mode: --refresh

### 1. Find and read what changed

1. Run the two `--check` commands. If in sync and every link is live, say so and stop.
2. `python3 $S/academy_sync.py pins --dir $DECK --upstream` lists every slide field whose pinned passage changed, with the deck's text, the passage as pinned, and the passage as it reads now. **These are the only existing fields a refresh may edit.** A field it does not list has an unchanged source: leave it word for word as it is.
3. `python3 $S/academy_sync.py diff --dir $DECK --out "$TMPDIR/academy-diff"` writes a `.diff` and the full `.current` text of each changed or added file.
4. **Read every changed or added page in full, as a student, not just the diff.** A one-line diff can change what a whole section means, and a passage that is new to the Academy has no pin to flag it. For a changed component or diagram, open the live page in the browser to see it rendered.
5. Classify each changed passage and each addition:

   | Change | Action |
   |---|---|
   | Wording only, same meaning | No slide edit. Re-quote the pin so it matches upstream again, and note it in the manifest. |
   | A fact, number, example, or recommendation a slide or note uses | Edit that slide or note |
   | A new concept on an existing page | Add it to the slide's notes, or to the slide if it changes the takeaway |
   | A new deep-dive page or worked example | Propose a new `extend` slide (layout, copy, placement, minutes) |
   | A page removed or its URL moved | Repoint footers, or propose retiring the slide |
   | Loop step renamed, added, removed, or reordered | **Stop.** Bring the SA a redesign proposal; do not patch slides |
   | `LoopDiagram.tsx` labels or return lines changed | Update `stageTiles` or `loopReturns` in both files, then look at slides 1, 3, and 20 |

6. Re-verify the product facts in speaker notes (slides 17 and 21 today) with the `langfuse-docs` MCP, and any new product claim with `/langfuse-research`. If the MCP fails, stop and warn; do not fall back to web search.

### 2. Propose, then stop

Write `specs/runs/YYYY-MM-DD-academy-deck-refresh.md` (from the packaged skill, write it into the working folder instead): the pinned and upstream commits, then one row per field that `pins --upstream` listed and one per addition, with slide number and id, field, current English text, proposed English text, and the upstream passage before and after. Include the "no slide edit" rows so the review is complete. Show the manifest and **stop for the SA's approval**. This deck goes to customers; nothing changes before they say yes.

### 3. Apply after approval

1. Edit `deck.json` per the approved manifest, following `references/content-rules.md`.
2. When Spanish is in scope, mirror every edit into `deck.es.json` under the Spanish register rules in the same reference. Same ids, same structure. Otherwise leave it as it is and say in the report that the Spanish edition is behind.
3. Update `deck.sources.json` in the same pass: for every changed passage, replace the pin's quote with the passage as it reads now, copied word for word from the `.current` file, whether or not the slide field changed. A new field gets a pin, or an `own` reason when it has no Academy source. Do not point a pin at a passage that does not support the field to make the check pass.
4. In every file you edited set `meta.date` to today and `meta.reviewed` to `false`. It records that the SA has not reviewed this content yet; nothing renders from it.
5. If a slide was added or retired, update the slide outline and timing table in the outline doc so slide numbers stay true.
6. Build and check: `$S/build.sh $DECK`, with `--lang en,es` when Spanish is in scope. It writes the four HTML and .pptx files per language, removes that language's outputs from the previous date, and runs `check_deck.py`, the pin coverage check, and `pptx_fit.py`. Fix every problem it reports before going on.
7. Render: `$S/qa_render.sh $DECK [--lang en,es] <changed slide ids>`, the same `--lang` as the build. It writes the PDF per language and prints contact sheets and dark-mode screenshots. **Look at the sheets for every changed slide, in every language built, and the dark screenshots.** Check for overflow, wrapping titles, and anything crowding the footer. Fix, rebuild, and look once more at what you fixed.
8. Optional, when the pptx skill is loaded: run its `scripts/office/validate.py` on the .pptx files you built. `qa_render.sh` does not render the .pptx; to look at them, export each through Keynote with AppleScript (`open`, then `export ... as PDF`), after `tell application "Keynote" to activate`. Keynote started hidden crashes on the export command.
9. Re-pin: `python3 $S/academy_sync.py lock --dir $DECK`, then `check` again to confirm it reports in sync, and `python3 $S/academy_sync.py pins --dir $DECK` to confirm every quote exists at the new commit.
10. Add a dated line to the outline's Status Updates: what changed upstream, which slides changed, and the new pinned commit.

### 4. Report

Changed slides by number per language built, whether the Spanish edition is behind (its `meta.date`) when it was not refreshed, file links, anything you could not verify, and two closing items:

- **Google Slides:** the Drive connector cannot overwrite a file, and a deck-sized .pptx is too big to send through it inline. Ask the SA to import the new .pptx files themselves (Drive, New, File upload, then Open with Google Slides). Offer to check each imported copy by exporting it to PDF with Drive `download_file_content` (`exportMimeType: application/pdf`) and rendering the pages.
- **Review:** the content is unreviewed (`meta.reviewed: false`). When they have reviewed it, run `--reviewed`.

## Mode: --build

After a hand edit to either JSON file: `$S/build.sh $DECK`, then `$S/qa_render.sh $DECK <edited slide ids>`, both with `--lang` matching the file you edited (`deck.es.json` means `--lang es`), and look at the result. Set `meta.reviewed` to `false` if the edit changed what a customer reads. An edit that adds, renames, or removes a visible field needs the matching change in `deck.sources.json`, or the build's coverage check fails.

**Someone else presenting.** `$S/build.sh $DECK --presenter "Name · Role"` puts that name on the title slide and in the .pptx author field for that build. The content files stay as they are, so nothing needs a new review. Run `qa_render.sh` afterwards for a PDF with the same name on it.

### Customer decks from the same builder

A customer workshop that reuses these layouts lives in its own folder (for example `customers/<name>/<date>-langfuse-workshop/`) with an English-only `deck.json`, built with the same `build.sh` and `qa_render.sh`. Optional fields the Academy deck does not use: `meta.stem` renames the outputs, `meta.coreBudget` replaces the 20 to 30 minute core check, a slide's `section` overrides its .pptx section, and a `table` slide's `colWeights` sets column widths as fractions of the content width. For a deck that isn't about the loop, `meta.titleDiagram` (`left` and `right` lists of `{title, sub}`, a `hub` with `tag`, `title`, `sub`, a `sink` label, optional `alt`) replaces the loop on the title slide with a flow diagram, and `meta.stageMarks: false` drops the mini loop from slide headers. A deck that keeps the loop draws the return lines listed in its `loopReturns`, or the single DEPLOY line when it has none; `langfuse-assets/customer-enablement/ai-gateway/deck.json` uses both. The Academy content rules still apply to the reused slides; new slides cite the Langfuse docs page they paraphrase.

## Mode: --reviewed

Only when the SA has said they reviewed the current content. Set `meta.reviewed` to `true` in `deck.json`, and in `deck.es.json` when the Spanish edition was part of what he reviewed, then add a dated "Reviewed by <SA name>" line to the outline's Status Updates. Nothing on the slides changes, so no rebuild is needed. The deck never carries a review or provenance disclaimer (retired 2026-11-03).

## Rules that hold in every mode

- Slide content comes from the Academy and nowhere else. Everything in `references/content-rules.md` applies: voice, structure, Spanish register, brand.
- Do not publish the deck as a claude.ai Artifact or share it anywhere unasked. It carries official Langfuse branding, so where it goes is the SA's call.
- Use the brand assets unmodified. Do not invent palette colors or swap the fonts.
- The lock moves only after a refresh is applied and checked. Re-pinning without refreshing hides drift.
- Every visible field has a source pin or an `own` reason, and a field whose pinned passage did not change upstream is not reworded in a refresh. A wording change the SA asks for is a `--build` edit, not a refresh.

## Failure modes

| Symptom | Cause | Fix |
|---|---|---|
| `academy_sync.py` HTTP 403 | Anonymous GitHub API limit (60 per hour) | Export `GITHUB_TOKEN` and rerun |
| `check` ends with `NOTE GitHub did not return the commit list` | GitHub timed out the commit-history query (HTTP 422) | Nothing to fix: the file list is complete. Rerun later for the commit messages |
| `pins` reports `quote not found ... at the pinned commit` | A quote was retyped, trimmed mid-word, or the lock moved without the pins | Copy the passage again from the upstream file at the commit in `academy.lock.json` |
| `build.sh` stops at `has no source pin and no 'own' reason` | A visible field was added or renamed without its pin | Add the pin, or the `own` reason, in `deck.sources.json` |
| `upstream tree listing was truncated` | GitHub truncated the recursive tree | Stop and report; do not compare a partial tree |
| `build.sh` fails at npm | No network or npm | `$S/build.sh $DECK --html-only` builds the four HTML files; say the .pptx was not rebuilt |
| `check_deck.py` reports structure differs (both languages built) | An edit landed in one language only | Mirror it into the other file |
| `check_deck.py` notes `deck.es.json` is dated earlier | English was refreshed without Spanish | Expected. Refresh the Spanish edition when the SA asks |
| `pptx_fit.py` flags a box | Text longer than the box in the Google copy | Cut words first; widen the box in `build.js` only if the copy is already tight |
| Contact sheets missing | No uv or Pillow | Open the page PNGs `qa_render.sh` printed |
| The langfuse-docs MCP times out | Connector down | Stop and warn the SA; the speaker-note facts cannot be re-verified |

## Packaging for claude.ai

In Claude Code the skill runs from this repo. For claude.ai, build the zip and upload it in claude.ai's skill settings, replacing any earlier upload of langfuse-academy-deck:

```bash
.claude/skills/langfuse-academy-deck/scripts/package_skill.sh
```

It writes `.claude/skills/langfuse-academy-deck.zip` (gitignored): this folder plus `deck/`, a copy of the deck folder's content files, source pins, lock, outline, and current .pptx and PDF outputs (the HTML builds are left out for size and rebuild in seconds). It refuses to build when the frontmatter is over the Agent Skills limits (description 1,024 characters, compatibility 500). Rebuild the zip after any change to this skill or to the deck content.

