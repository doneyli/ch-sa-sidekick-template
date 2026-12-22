---
name: langfuse-pov
description: Build and maintain a Langfuse Proof of Value (POV): a concise POV document, a shared requirements tracker, and a six-slide kickoff deck, all rendered from one pov.json. A five-question intake (own success criteria, Cloud or self-hosted Enterprise, already on Langfuse, who decides and by when, language) sets the posture: customer-led with an internal gap check, or prescriptive (only what Langfuse proves without limitation). Langfuse Cloud or self-hosted Enterprise only, never open source; English unless the SA asks for Spanish. Also drafts the weekly status email (--weekly). Use when a customer wants a Langfuse POC, POV, pilot, or evaluation; when defining success criteria or drafting a POC plan; when updating the tracker after a call or after the customer edits it; or when preparing a kickoff call or a technical-win readout. Trigger phrases: "POV for X", "success criteria for X", "Langfuse POC plan", "update the X tracker", "what do we need to prove for X", "kickoff deck for X".
arguments: customer-name [--lang en|es] [--update [tracker.xlsx | notes path]] [--weekly [--since YYYY-MM-DD]] [--check]
model: opus
compatibility: Needs the Langfuse Docs MCP for the research gate; uses Circleback, Gmail, and Drive MCPs when available. Rendering needs Python with python-docx and openpyxl (uv pulls them per run). The deck needs Node (pptxgenjs is cached on first use) and Chrome for its PDF. Everything else ships in this folder; the deck builder comes from the langfuse-academy-deck skill, or from deck-builder/ in the packaged zip.
---

# Langfuse POV

Build or update the Langfuse Proof of Value for: **$ARGUMENTS**

Design spec and the reasoning behind every rule here: `specs/2026-09-23-langfuse-pov-skill-spec.md`.

## What this produces

| File | Audience | Made by |
|---|---|---|
| `customers/<name>/pov/pov.json` | Internal source of truth | You, starting from the template Step 2 picks |
| `customers/<name>/pov/YYYY-MM-DD-<name>-langfuse-pov.docx` | Customer | `scripts/render_pov.py` |
| `customers/<name>/pov/YYYY-MM-DD-<name>-langfuse-pov-tracker.xlsx` | Customer and us, edited by both | `scripts/render_pov.py` |
| `customers/<name>/pov/deck/YYYY-MM-DD-<name>-langfuse-pov-deck-{light,dark}.{html,pptx}` and `.pdf` | Customer, on the kickoff call | `scripts/render_deck.py`, called by `render_pov.py` |
| `customers/<name>/pov/YYYY-MM-DD-<name>-gap-check.md` | Internal, customer-led posture only | You, in Step 5 |
| `customers/<name>/pov/YYYY-MM-DD-<name>-weekly-update.html` | Customer, after the SA edits and sends it | `scripts/weekly_update.py` (`--weekly`) |

All three render from `pov.json`, so IDs, owners, dates, and open items cannot drift between them. **Never hand-edit the .docx, .xlsx, or the deck (including `deck/deck.json`, which is a build product).** Change `pov.json` and re-render. The `internal` block in `pov.json` (sources, review flags, confidence) is never rendered.

The document always has the same structure: title, **Business value** (outcome table plus Already delivering), details block, then 1 Objective, 2 Success criteria, 3 Scope, 4 Prerequisites, 5 Timeline, 6 Decision, 7 Open items (rendered from the Log), 8 Change log. No review or provenance disclaimer at the end. The tracker always has Summary (business value roll-up, totals, criteria roll-up, all formulas), Requirements, Prereqs, Log. What varies per customer is the content and how many rows are Agreed versus Proposed. Customer input changes what is in a section, never which sections exist or their order. A section we cannot fill yet still appears, with what we have plus a **Needs your input** note under its heading.

The kickoff deck is short and fixed too, six slides in this order: Title, **Use case** (the use case, the top 2 or 3 journeys to support first, what we know already), **Goals** (the business value outcomes), **Timeline** (titled with the weeks to the readout), **Success criteria** (high level: ID, criterion, status; the measures are in the speaker notes), **Next steps** (the customer's open prereqs and Log items, soonest first; our side, the readout, and the decision makers in the notes). Every slide is generated from `pov.json`; only the use-case slide reads the `deck` block, and a POV without that block renders no deck. The deck's job is the kickoff call: high-level objectives and the criteria we measure ourselves on. The document and the tracker carry the requirements, so they stay off the slides.

Run every script from the repo root with:

```bash
uv run --quiet --with python-docx --with openpyxl python .claude/skills/langfuse-pov/scripts/<script>.py ...
```

## Mode: create (default)

### Step 0: Intake (a mini interview, before anything else)

Five short questions decide how much there is to work with, how the POV is written, and in which language. Ask them in one `AskUserQuestion` call, in the SA's language. Skip a question the invocation already answers (a criteria doc in the arguments answers question 1; `--lang es`, or "in Spanish" in the request, answers question 5).

1. **Does the customer have its own success criteria?** Options: yes, here is the document / no, but there are discovery calls / no, nothing yet. On yes, get the document (path, Drive link, or pasted text) before Step 1. On discovery calls, Step 1 mines them.
2. **Is the customer evaluating Langfuse Cloud or self-hosted Enterprise?** Options: Cloud / self-hosted Enterprise / not decided. A POV never runs on self-hosted open source: self-hosted always means the Enterprise license key.
3. **Is the customer already using Langfuse?** Options: in production / in a trial or their own POC / no.
4. **Who decides, and by when?** Options: not known yet / known (the SA types the person, role, and date). When the SA picks known without the details, ask for them once in plain text.
5. **Which language?** Options: English (listed first, the default) / Spanish. Never infer it: a customer whose material is in Spanish still gets an English POV unless the SA picks Spanish here. When the material is in Spanish, say so in the question's description, so the SA decides knowing that.

Record the answers in `internal.intake` and pick the posture:

| What we have | Posture | What the POV looks like |
|---|---|---|
| The customer's success criteria | **Customer-led** | Their criteria supersede ours (Step 3), and a gap check runs before anything is rendered (Step 5) |
| Discovery calls, no criteria | **Prescriptive, in their words** | Our criteria, with the goals, failure modes, and numbers from their calls in the value block, the objective, and SC-3 |
| Nothing | **Prescriptive** | Our criteria only, short |

**Prescriptive means we choose what to prove, and we choose what Langfuse proves without limitation.** Every row must pass on the deployment from question 2 with documented, generally available features: no workaround, no roadmap item, no feature behind a Cloud plan or add-on they will not have, no Cloud-only feature on a self-hosted POV, and nothing on `references/known-limitations.md`. Keep the document simple: start from the prescriptive template for their deployment (Step 2), Must rows only unless a Should row needs no customer input, and drop any row that draws a `GATING` warning instead of keeping it with a caveat. The out-of-scope boundaries stay (runtime guardrails, business KPIs), since they stop a wrong expectation.

**Deployment (question 2)** fills `deployment` in `pov.json`: `type` (`Cloud`, `Self-hosted Enterprise`, or `Not decided`), plus `plan` and `addons` for Cloud (for example `Pro` with `Teams`) or `version` for self-hosted (for example `4.27.0`). Leave a value empty when it is unknown; the gating check then says what it could not check. The answer also sets the docs. Cloud uses the data-regions doc and the Cloud plan tiers. Self-hosted Enterprise uses the self-hosting docs, and always carries a prerequisite for the evaluation agreement and the license key (`LANGFUSE_EE_LICENSE_KEY` on web and worker, per https://langfuse.com/self-hosting/license-key); with the key on, gating is about Cloud-only features and the server version, not the license. Not decided becomes a Log open item, and a prescriptive POV then runs on Cloud unless a data-residency constraint is on record. A customer running open source today (question 3) keeps its setup: the key turns on the Enterprise features without changing what is configured.

**The decision (question 4)** anchors the timeline. With a decision date, the readout lands a few working days before it and the weeks are planned backward from there; when the weeks left are fewer than the criteria need, keep the Must rows that decide the outcome, and tell the SA what was cut. The decision maker goes into `decision.decision_makers` and `people`, after the same domain check as any customer owner. Unknown stays as the template ships it: `needs_input` notes on decision and timeline, each tied to an open Log item.

**Existing use (question 3)** moves the starting point. Step 1 inventories what they already run (deployment, server version, SDK or OpenTelemetry path, features in use). Results that meet a row's acceptance criterion get a dated `Pass` and appear under Already delivering, and the criteria point at what they have not proven yet instead of setup. On self-hosted, the server version decides every version-floored row (observation-level evaluators, v4-only APIs); ask for it when the sources do not say.

**Language (question 5)** sets `lang` in `pov.json`: `"en"` unless the SA picked Spanish, then `"es"`. POVs are in Spanish or English only. The customer's material never decides this on its own (rule changed 2026-11-09; until then, Spanish material meant a Spanish POV).

Tell the SA the posture and the language in one line, with the reason for the posture (for example "Customer-led, in English: their test matrix sets the criteria"), then continue. The SA can override either.

### Step 1: Inventory before asking the customer anything

1. Read `customers/<name>/` fully: README, dated files, `research/`, any customer-authored plan or criteria doc.
2. Mine calls and email. Circleback `SearchMeetings` with the customer's domain, then `ReadMeetings` for the ones that matter; `SearchEmails` with `participant:<domain>`. With more than 3 long sources, spawn one `general-purpose` agent per source (`model: "sonnet"`) that returns: stated goals and numbers, failure modes, decisions, owners and dates, open asks, stack and deployment facts.
3. **Check attribution against attendee domains.** Circleback has misattributed a code owner to the wrong company before (August 2026). A name only becomes a customer owner if their email domain is the customer's.
4. Note the newest source date. Anything after it is unknown, and says so in `internal.flags`.
5. **Competition, from the official comparisons only.** When a call or email names another tool the customer is evaluating, read https://langfuse.com/compare and that vendor's page (`/compare/<vendor>`) in this run. Put the differences that bear on their criteria in `internal.flags`, with the page URL and the date the page says it was checked. In a prescriptive POV, prefer criteria where those pages show a Langfuse advantage. A vendor with no compare page gets a flag saying so, never a comparison from memory. Competitors are never named in the customer files.

### Step 2: Start from the template

The posture from Step 0 picks the template:

| Posture | Template | Shape |
|---|---|---|
| Customer-led | `templates/pov.template.json` | The full baseline (6 criteria, 20 rows) that their criteria merge onto in Step 3 |
| Prescriptive, Cloud (or deployment not decided) | `templates/pov.prescriptive-cloud.template.json` | 6 criteria, 12 Must rows, 4 weeks |
| Prescriptive, self-hosted Enterprise | `templates/pov.prescriptive-self-hosted.template.json` | 6 criteria, 14 Must rows, 4 weeks, the evaluation agreement and key as P-01 |

The prescriptive templates already hold only rows Langfuse passes without limitation on that deployment, with `requires` set from the availability tables read on 2026-10-08. Adapt their wording to the customer; add a row only when it meets the same bar, and drop one only with the reason in `internal.flags`.

Copy the template to `customers/<name>/pov/pov.json`. Fill every `{placeholder}`. Week tokens (`{W1 start}` to `{W5 end}` in the full template, `{W4 end}` in the prescriptive ones) become real dates from the POV start (Monday of week 1), or from the decision date backward (Step 0). For a Spanish POV, write every customer-facing string in Spanish as you fill it; IDs, structure, and enum values stay as they are. The validator refuses to render while any placeholder remains, so an unfilled template cannot reach a customer. Every template carries a `deck` block; delete it only when the SA does not want a deck.

### Step 3: Merge what the customer gave you onto the baseline

The baseline always loads. Customer input merges onto it; it never replaces the structure.

- **Criteria. The customer's criteria supersede ours.** One that fits a baseline SC replaces that SC's wording and target with theirs (their words, their numbers) and the SC becomes `Agreed`. One that fits none becomes SC-7 or later (keep the total at 8 or fewer). Baseline SCs the customer has not covered stay `Proposed`, or are dropped with the reason in `internal.flags` when they cannot apply. A customer criterion that conflicts with the generation rules below becomes a Log open item phrased neutrally, never silently adopted or dropped.
- **Requirements.** Customer-stated rows get `origin: <Customer>`; ours get `Proposed`. Adapt baseline rows to their stack (self-hosted: swap the data-regions doc for the self-hosting doc; OTel-only: swap the integration row). Drop baseline rows that cannot apply, and say why in `internal.flags`. Every row needs an acceptance criterion someone can check, a named owner from `people` (or `Joint`), a target date, and an official doc link. A `Pass` needs evidence.
- **A customer matrix keeps its own IDs.** When the customer sent a numbered list of tests (OBS-01, GATE-05), use their IDs as the requirement IDs instead of FR/TR, so they can check coverage line by line; their pillars become the criteria. Items they raised elsewhere (calls, email) extend the same scheme. FR-n/TR-n stay the default otherwise.
- **How each row is validated.** When the customer distinguishes hands-on tests from things a demo or the docs settle, set `method` on every row: `Your environment` (must work on their stack: a demo moves it to `In progress`, never `Pass`), `Demo` (platform behavior their stack does not change; a dated demo that meets the acceptance criterion is a `Pass`), or `Documentation` (passes when they accept the cited docs). The tracker then gets a Method column. List every demo-based `Pass` for the SA as a judgment call.
- **Language.** With `"lang": "es"` (Step 0), headings, table headers, statuses, and tracker tabs render in Spanish, while `pov.json` keeps the canonical English enum values and the importer maps the tracker back. Keep English technical nouns (traces, evaluators, datasets, prompt) inside Spanish syntax, as in `voice-analysis/1_style-map.md` section 7.
- **Business value (always first in the doc).** 3 to 5 outcomes. Use the customer's own numbers verbatim as targets when they stated them; otherwise "Baseline measured in the POV; target agreed at the readout". Business and commerce KPIs (conversion, AOV, revenue, deflection, NPS) are always `measured_in: "Your BI"` and are proven by the BI-join requirement, never by a whole criterion. `proven_by` lists the SC or FR/TR IDs that demonstrate the outcome, as narrowly as possible. **Already delivering** lists only results that map to a `Pass` requirement; leave it empty on a cold start (the doc says so).
- **Thresholds and targets we propose** (gate percentages, test-set sizes) stay `Proposed` with a Log open item asking the customer to confirm them.
- **Thin sections get a note, not padding and not silence.** When we lack what a section needs, fill in what we do know, then add a `needs_input` entry for that section: `{"section": "scope", "text": "Your priority use cases and the environment we test in", "log": "L-03"}`. It renders as "Needs your input: ..." under the heading. The text says plainly what is missing, written to the customer. `log` must name an open Log item, so the ask has an owner and a due date in the tracker too. Sections that take a note: `value`, `objective`, `criteria`, `scope`, `prereqs`, `timeline`, `decision`. The template ships with notes on every section the baseline fills; remove each one once the customer's input replaces the baseline and its Log item closes (the validator rejects a note whose Log item is closed).
- **Log.** Decisions the customer made are `Decision` / `Closed`. Everything unresolved is an `Open item` with an owner and a due date. Newest first.
- **Deck block (the use-case slide).** `use_case`: one sentence naming the agent or product and who it serves, 75 characters, since it is the slide title. `journeys`: the top 2 or 3 customer journeys the agent must support first, in the customer's words (product search, order status, returns); leave the list empty when they have not named them, and the slide asks the question on the call instead. For a platform team, set `journeys_head` (for example "Priority products, one per type") and list those. `known`: up to 5 short facts already on record from Step 1, the stack, environment, volume, and deadlines, each traceable to a source; never a guess. `question` (optional): the one question the POV answers, 120 characters, shown under the columns. `notes` (optional): extra speaker notes keyed by slide id (`title`, `use-case`, `goals`, `timeline`, `criteria`, `next`).

### Step 4: Research gate

1. Test `mcp__langfuse-docs__searchLangfuseDocs`. If it fails, **stop and tell the SA the MCP is disconnected**. No silent web fallback.
2. Run `/langfuse-research` for any capability the POV claims that is not already backed by this engagement's `research/` folder. Never inherit capability claims from another customer's POV.
3. **Re-verify plan gating on every run** for each gated row: Cloud plan and add-on for a Cloud POV, self-hosted availability for a self-hosted Enterprise POV (some features are Cloud-only). Append `.md` to the doc URL and read its "Where is this feature available?" table. Record it on the row as `requires`, so the validator checks it against `deployment`: `cloud` lists the acceptable Cloud options (`"Pro"` means Pro or higher, `"Pro+Teams"` means Pro with that add-on, so list `"Enterprise"` too when it also qualifies), `cloud_only` or `self_hosted_only` marks a feature that exists on one side only, and `min_version` is the self-hosted server floor (for example `"3.153.0"` for observation-level evaluators). Put what the customer needs to know in the row's notes, and the date checked in `internal.flags`. The template's `requires` values were read on 2026-10-08; re-read them like any other gated row.
4. Every `docs.url` must return HTTP 200.

### Step 5: Gap check (customer-led posture; internal, before the customer sees anything)

When the customer supplied criteria, check every one of their criteria and tests against the product before rendering:

| Verdict | Meaning |
|---|---|
| Native | Documented and generally available on their deployment and plan |
| Needs a plan or add-on | Works on Cloud only with a higher plan or add-on (Teams, Enterprise) they do not have yet |
| Not on their deployment | Cloud-only, or above their self-hosted server version |
| Workaround | Possible with their own code, a collector, a community integration, or an external job |
| Gap | Not supported, roadmap only, or undocumented |

1. Each verdict cites the doc read this run (Step 4) and checks `references/known-limitations.md`, re-reading the doc behind any line it relies on.
2. Write `customers/<name>/pov/YYYY-MM-DD-<name>-gap-check.md` (internal, never shared): one row per customer item with the verdict, the doc link, what we would tell the customer, and a proposed handling: keep it with the workaround named, make it Should, move it to Next phase, descope it with the customer, or raise a feature request.
3. **Stop and show the SA every item that is not Native** before rendering any customer file, and ask how to handle each one (`AskUserQuestion` for up to 4 decisions, the gap-check file for more). Rendering resumes only after the SA decides. The customer then reads each limitation plainly in that row's notes, as the SA decided, and never meets it first at the readout.
4. Carry each verdict into `internal.flags` and into that criterion's confidence.

### Step 6: Generation rules (applied silently, never quoted to the customer)

1. Langfuse is not a runtime guardrail. Blocking belongs to their guardrail layer; Langfuse measures how often it fires.
2. Business KPIs live in the customer's BI, joined on session and user IDs. Never imply native commerce metrics.
3. `expectedOutput` is only scored when an evaluator compares against it. Any dataset or experiment row includes the evaluator wiring.
4. Grounding in tool output (prices, stock, account data) is a custom judge prompt; budget it as a requirement.
5. Ratio and cohort metrics (repeat usage, funnels) are computed via export, not natively.
6. Zone C items (undefined PII posture, extreme scale, undocumented behavior) are Log open items with a customer-side owner, never commitments.
7. Go/no-go is fixed: every Must requirement under an Agreed criterion passes. Should rows inform the readout.
8. CI thresholds live in the customer's experiment script; the `langfuse/experiment-action` fails the job when that script raises a regression. Never describe thresholds as a Langfuse setting.
9. A prompt label change needs no deploy, but running instances pick it up within the SDK cache window (60 seconds by default). Never promise instant.
10. Evaluators score observations or experiment items. There is no automated session-level evaluator; conversation-level quality runs on one observation that carries the full history.
11. Promoting an annotation-queue correction into a dataset is a manual step, and tags are set in code at creation (not editable later).

### Step 7: Fill the internal block

- `intake`: the four Step 0 answers, the posture, and the basis for the language.
- `sources`: every file, call, and email used, with dates.
- `flags`: every unverified status, every Proposed number the customer may not have seen, every gating check with its date, every design choice where a reasonable SA would pick differently (name the alternative), anything newer than the newest source.
- `confidence`: HIGH / MEDIUM / LOW per criterion with the reason. LOW items carry "Not verified against official docs - verify before sending to customer."

### Step 8: Render and validate

```bash
uv run --quiet --with python-docx --with openpyxl python .claude/skills/langfuse-pov/scripts/render_pov.py customers/<name>/pov/pov.json
```

The validator runs first and blocks rendering on any failure: missing sections, broken cross-references (`SC-`, `FR-`, `TR-`, `P-`, `L-`), unknown owners, bad enums or dates, missing doc links, a Pass without evidence, open items without due dates, placeholders, em dashes, arrows, doubled punctuation, known internal vocabulary. Fix `pov.json` and re-run until it passes.

After a pass it prints `CONCISION` warnings for any customer-facing field over its word budget (`BUDGETS` in `render_pov.py`, plus the deck block's character limits). They never block rendering; Step 9 clears them.

With a `deck` block, the same command then writes `deck/deck.json`, builds the light and dark HTML and .pptx, runs the deck checks (`check_deck.py`, `pptx_fit.py`), and prints the PDF and a contact sheet. A flagged overflow means a `pov.json` string is too long for its slide: shorten it there, which tightens the document too. `--no-pdf` skips Chrome; `--no-deck` skips the deck. `scripts/render_deck.py <pov.json>` rebuilds the deck alone.

It then prints `GATING` warnings for every row whose `requires` the `deployment` does not meet: a Cloud plan or add-on they lack, a Cloud-only feature on a self-hosted POV (or the reverse), a server version below the floor, or an unknown plan, version, or deployment. They do not block rendering either, because a plan upgrade or a server upgrade during the POV is a valid answer. Clear each one before the SA sends anything: change the assumption with the customer (a prerequisite or Log item for the upgrade), make the row Should or Next phase, or record why it stays in `internal.flags`. A Must row with an open `GATING` warning is a go/no-go the customer cannot win on that deployment.

### Step 9: Voice and concision pass (after the validator passes)

The validator checks structure, not voice. Read `sa-persona.md` first, then re-read every customer-facing string as the recipient and fix any sentence that:
- talks about the document or our process instead of to the customer;
- uses internal scoping words (disposition, strawman, time ask, back-channel, "our read");
- refers to the named recipient in the third person (they are "you");
- is punchy instead of direct ("will bite you", "gotchas", kicker fragments).

Then cut for length. The POV is read by busy people, so every fact appears once, in the field built for it:
- **A value row does not restate its criterion.** Outcome is the result in a few words, detail is the one line of context, target is the number or the check.
- **A `needs_input` note names the gap in a few words.** The Log item it points at carries the full ask, owner, and date.
- **A requirement says what must be true; its acceptance says how we check it.** Drop "so that" clauses the acceptance already covers.
- **Notes carry only what an engineer needs:** a setting name, a version floor, a filter rule, a network dependency. Never a restatement of the requirement.
- **Roles are titles, not job descriptions.** "Director of Engineering", not the full org line.

Two things are never cut, however long: the out-of-scope boundaries that stop a wrong expectation (Langfuse does not block at runtime, enforce budgets, or compute business KPIs), and the engineering notes that save the customer a day of debugging.

Clear every `CONCISION` warning, or keep the field when every word carries a fact. Re-render after edits. The deck shows the same strings, so this pass covers it; read the speaker notes once too, since they are generated from Log items and measures.

### Step 10: Look once

Render page 1 once and look at it: `qlmanage -t -s 1400 -o <scratchpad> <docx>`, then read the PNG. Tables must span the text width and Agreed/Proposed must read at a glance. Then read the deck's contact sheet, whose path the render prints: nothing wraps into the footer, and the next-steps table holds at most 8 rows. One look, one pass of fixes.

### Step 11: Hand off

1. Add a dated status line and a Files entry to `customers/<name>/README.md`. Mark an older POC plan `Superseded` only after the SA sends the POV.
2. In the terminal, give the SA: the counts (criteria, requirements, Must passing), every `internal.flags` item, confidence per criterion, and this checklist:

   ## Review Before Sending
   - [ ] Confidence levels reviewed for each criterion
   - [ ] Proposed thresholds and targets checked against what the customer has seen
   - [ ] Zone B/C flags addressed
   - [ ] Unverified statuses confirmed with the customer
   - [ ] Tracker uploaded to Drive and `tracker.url` set, then re-rendered so requirement IDs link
   - [ ] Deck use-case slide checked: journeys and known facts are the customer's, not ours

3. Do not upload to Drive, share, or email anything unless the SA asks in this session. When they ask for Drive, follow **Upload to Drive** below. The deck is not part of that upload: the light .pptx is the source for a Google Slides copy when the SA wants one, and the deck carries Langfuse branding, so it is never published as a claude.ai Artifact.

### Upload to Drive

The Drive connector's `create_file` takes the whole file inline as `base64Content` and converts it: an .xlsx becomes a Google Sheet, a .docx a Google Doc. It cannot overwrite an existing file. Order matters, because the doc links to the Sheet:

1. **Sheet first.** `base64 -i <tracker.xlsx> | tr -d '\n'`, then `create_file` into the SA's folder with `contentMimeType: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`.
2. **Set `tracker.url`** to the Sheet's `.../edit` link (drop the `?usp=` query) and re-render.
3. **Slim the doc, then upload it.** The rendered .docx carries ~28 KB of unused Word template parts. Upload a slimmed copy, never the original:

   ```bash
   uv run --quiet --with python-docx python .claude/skills/langfuse-pov/scripts/slim_docx.py customers/<name>/pov/<date>-<name>-langfuse-pov.docx <scratchpad>/upload.docx
   ```

   Then `create_file` with `contentMimeType: application/vnd.openxmlformats-officedocument.wordprocessingml.document`.
4. **Read both back with `read_file_content`, every tab.** A metadata snippet is not a check. The Sheet's Summary must show "Must requirements passing" with a figure, and Requirements, Prereqs, and Log must carry every row. A character corrupted in the inline base64 copy drops that part silently: the other tabs convert and the broken one comes back empty (it happened to Summary on 2026-10-01). If any tab is empty, fix it before linking anything to the Sheet. The size reported at creation can read `1`; that alone is not a failure.
5. **Record both links** in `internal.sources` and the customer README.

**Replacing an upload.** The safest path keeps the link and has no inline copy: the SA opens the existing Sheet and uses File > Import > Upload with the local .xlsx, choosing "Replace spreadsheet". Google Docs has no equivalent. Otherwise, since the connector cannot overwrite, a replacement is a new upload followed by trashing the old file, and trashing needs the SA's OK every time. Once the files are shared with the customer, never replace: the Sheet is the living tracker, and a doc v2 is an in-place edit with the Google Docs connector, so the link the customer has keeps working.

## Mode: --update

For new call notes, an edited tracker, or both.

1. **Get the current tracker.** If the Sheet lives on Drive, export it to .xlsx (Drive connector, or ask the SA for File > Download). Import immediately before re-rendering, so no later edits are lost.
2. **Dry run the import** and show the SA the change list:

   ```bash
   uv run --quiet --with python-docx --with openpyxl python .claude/skills/langfuse-pov/scripts/import_tracker.py customers/<name>/pov/pov.json <tracker.xlsx>
   ```

   It reads Requirements, Prereqs, and Log by header name, updates existing IDs, adds new ones, moves `updated` to today on progress, and never deletes rows. It stops with exit 2 if a header was renamed; ask the SA before touching the sheet. The merged data must pass the validator before `--apply` writes anything.
3. `--apply` once the changes look right.
4. **Merge new notes** with the Step 3 rules: promote Proposed rows and criteria to Agreed when the customer confirms them, close Log items with the decision, add new open items. When a Log item closes, fill its section and remove the matching `needs_input` note; when new information leaves a section thin, add one. The customer's statuses in the sheet win over our notes unless evidence contradicts them; flag any contradiction.
5. Bump `version`, add a dated change log entry (newest first) saying what changed and why. Never rewrite earlier entries or reopen closed items.
6. Re-run Steps 4 (gating, if gated rows changed), 5 (when new customer criteria arrived), 8, 9, and 11. The intake does not repeat on an update; `internal.intake` carries it. Step 8 rebuilds the deck, so a weekly sync or the readout can open the same six slides with current statuses; once any Must passes, the criteria slide adds a "Musts passing" column.
7. Do not re-upload the Sheet once the customer has it: their edits live there, and a new upload is a new link. Update the doc in place with the Google Docs connector. Before the files are shared, a re-upload follows **Upload to Drive** (new files, old ones trashed with the SA's OK).
8. Offer the weekly email (`--weekly` below); the import just moved every changed row's `updated` date, so the draft is current.

## Mode: --weekly

A short status email for the weekly sync, drafted from `pov.json` in the POV's language. Run it after an `--update` import, or on its own when nothing changed in the tracker:

```bash
uv run --quiet --with python-docx --with openpyxl python .claude/skills/langfuse-pov/scripts/weekly_update.py customers/<name>/pov/pov.json [--since YYYY-MM-DD]
```

It reads what changed from each requirement's `updated` date and each Log item's `date` (default window: the last 7 days), and writes `pov/YYYY-MM-DD-<name>-weekly-update.html`, Gmail-ready, plus a text preview. The draft has: the Must count and how many passed this week; what passed, moved, or is blocked; decisions taken; open Log items and prerequisites due within a week or overdue, split into what we need from them, our side, and both teams; next week's focus from the timeline; and the tracker link.

1. Read `sa-persona.md`, then do the Step 9 voice pass on the draft. Lists longer than 8 point at the tracker; keep it that way.
2. Show the SA the preview. Never send it, and create a Gmail draft only if the SA asks in this session.
3. A status the email states must match the tracker. When an import is due, run `--update` first.

## Lookback (after the decision)

When the customer has decided (won or lost), the POV becomes a record of what it proved. Same structure, same files; run it as an update.

1. **Record the outcome** in `decision.outcome` (for example "Go. You chose Langfuse for the support assistant and signed the agreement."). It renders as the first row of the Decision section. Log it as a closed `Decision`, and close the Log item that asked who decides.
2. **Pass only what was shown, with where and when.** A requirement becomes `Pass` only when a source records it meeting its acceptance criterion: a call, a code review, an email, a screenshot. The evidence must name that source with a `YYYY-MM-DD` date; the validator rejects a Pass without one. When something was shown working but the full acceptance criterion is not on record, keep it `In progress` with the evidence you have. List it as a judgment call for the SA, who may have been in the room, rather than rounding it up.
3. **Everything the POV did not reach becomes `Next phase`**, with the reason in its notes. It is not a failure and not a drop. Use `Fail` only for something tested that did not meet its bar, and `Descoped` only for something both sides removed.
4. **Credit what the customer actually built**, even when it was never a row. Add rows with dated evidence for proven work, and add delivered items to Business value > Already delivering. Mine the engagement's full history (every call, not just the latest), and compare against the criteria the customer agreed to earlier, so nothing they named goes missing.
5. **Rewrite the time-bound sections in the past tense**: the objective says what the POV set out to show and that they chose on that evidence; the timeline records what happened, then one next-phase row. Remove `needs_input` notes whose asks are settled, and reword the rest for the next phase.
6. **Keep the version** unless an earlier version was already sent to the customer.

The tracker's roll-ups understand this state: a criterion reads `Partly met` when some Musts passed and the rest are Next phase, and `Next phase` when all of them are. Totals show how many requirements carry forward.

## Mode: --check

Validate only, render nothing: `render_pov.py <pov.json> --check`.

## Packaging for claude.ai

In Claude Code the skill runs from this repo. For claude.ai, build the zip and upload it in claude.ai's skill settings, replacing the existing langfuse-pov:

```bash
.claude/skills/langfuse-pov/scripts/package_skill.sh
```

It writes `.claude/skills/langfuse-pov.zip` (gitignored): this folder plus `deck-builder/`, a copy of the langfuse-academy-deck builder, its brand assets, and the loop's stage tiles, so the deck renders without the repo. It refuses to build when the frontmatter is over the Agent Skills limits (description 1,024 characters, compatibility 500). Where `uv` is missing, install python-docx and openpyxl with pip and run the scripts with `python`; without Chrome, render with `--no-pdf`. Rebuild the zip after any change to this skill or to the deck builder.

## Not this skill

ClickHouse (not Langfuse) POCs: `/drafting-poc-plan`. Pure docs questions: `/langfuse-research`. Doing the Langfuse work itself (instrumenting, datasets, evaluators): the vendored `langfuse` skill.

## Checklist before completing

- [ ] Intake asked (or answered by the invocation); posture and language stated to the SA
- [ ] Customer-led: gap check written and every non-Native item decided by the SA before rendering
- [ ] Prescriptive: every row passes on their deployment with no workaround, roadmap item, missing plan or add-on, or known limitation
- [ ] Self-hosted: the evaluation agreement and Enterprise key are a prerequisite
- [ ] `deployment` filled from the intake; every gated row carries `requires`; every `GATING` warning cleared or decided in `internal.flags`
- [ ] Customer folder, calls, and email mined before anything was proposed; attribution checked against domains
- [ ] Template placeholders all filled; baseline rows adapted or dropped with a reason
- [ ] Business value: 3 to 5 outcomes, customer numbers verbatim, BI metrics measured in Your BI, Already delivering backed by Pass rows
- [ ] Every section present in order; each thin section carries a Needs your input note tied to an open Log item; no note left on a section that is now filled
- [ ] MCP connectivity checked; gating re-verified this run; every doc link returns 200
- [ ] Validator passes; voice and concision pass done, `CONCISION` warnings cleared or justified; page 1 and the deck contact sheet looked at once
- [ ] `internal` block filled: sources, flags, confidence
- [ ] README updated; Review Before Sending printed for the SA
- [ ] Every `Pass` cites a dated source; shown-but-incomplete rows listed for the SA as judgment calls
- [ ] Nothing uploaded or sent without the SA asking
