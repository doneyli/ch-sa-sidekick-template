# Content rules for the Langfuse Foundations deck

Read this before editing `deck.json` or `deck.es.json`. `check_deck.py` enforces the mechanical rules; the rest are judgment and are yours to hold.

## Source of truth

- **The slide face comes from the public Langfuse Academy only** ([langfuse.com/academy](https://langfuse.com/academy), English pages; the Japanese edition is ignored). Every slide footer links the Academy module it paraphrases. If a fact is not in the Academy, it does not go on a slide.
- **Product facts beyond the Academy live in speaker notes only**, with the docs URL, and only after checking them against the Langfuse docs. Use `/langfuse-research` for anything non-trivial and the `langfuse-docs` MCP for single facts. If the MCP fails or times out, stop and tell the SA; do not fall back to web search. Today two notes carry such facts: slide 17 (trace-level evaluators deprecated in v4, Cloud cutover 2026-11-16) and slide 21 (LLM-as-a-judge targets observations or experiments, not sessions). Re-verify both on every refresh, because they are the most likely to go stale.
- **Paraphrase, do not copy.** At most one short quote per slide, under 15 words, attributed. The Academy's examples (support chatbot, music DJ, the invoice extractor, YouTube clicks, ChatGPT thumbs) are fine to retell in notes.
- **Every field on the slide face has a source pin.** `deck.sources.json` in the deck folder quotes, word for word, the Academy passage each visible field paraphrases, with the upstream file it is in. Change a field and its pin in the same edit. A field with no Academy source (a section label, a question for the room, a column label the deck adds) goes under `own` with the reason; keep those few. A pin must point at the passage that supports the field, not at one that happens to exist. The quotes are provenance, not slide copy, so the paraphrase rule above does not apply to them. `academy_sync.py pins` checks all of this.
- **A field whose passage did not change is not reworded in a refresh.** `academy_sync.py pins --upstream` lists the fields whose source changed; those, plus what is new on the changed pages, are the whole edit surface.

## Structure

- The deck follows the Academy's loop: opening (why, the loop, where to start), Trace, Monitor, Build datasets, Experiment, Evaluate, close, worked examples, demo, vocabulary, go deeper. Keep that order.
- **Tiers:** `core` slides form the 20 to 30 minute path (the checker enforces the budget); `extend` slides are the deep dives that stretch the session to about an hour. Every loop step keeps at least one core slide. A new Academy deep-dive page becomes an `extend` slide placed after its step's core slides. A new worked example becomes an `extend` slide after the existing examples.
- **Slide ids are stable.** Never rename an id; the hash links (`#trace-anatomy`), the demo slide's cross-references, and the language parity check all key on it. A removed slide's id is not reused.
- **Structural upstream changes are not a refresh.** If the Academy renames, adds, removes, or reorders a loop step, or rewrites `components/academy/LoopDiagram.tsx` beyond its labels and return lines, stop and bring the SA a redesign proposal instead of patching slides.

## Writing slide copy

- One message per slide. Content slide titles state the takeaway in a sentence ("A trace records every step of one request"); structural slides (vocabulary, go deeper) keep a label.
- Keep the body to roughly 25 visible words. Detail, examples, and the talk track go in the notes, which are written for the presenter to speak from: the claim, then the mechanism, then the example.
- Layout field lengths that fit at the deck's type sizes, in English. Spanish runs about 20% longer, so leave that room:

  | Field | Fits comfortably |
  |---|---|
  | Slide title | 75 characters (two lines) |
  | Card head | 40 characters |
  | Card text, four-card layouts | 70 characters |
  | Card text, two- and three-card layouts | 110 characters |
  | Step text (`steps`) | 40 characters |
  | Pill text (`steps-rules`) | 30 characters |
  | Bottom line | 120 characters |

  `pptx_fit.py` and the contact sheets are the real test; these are starting limits.
- Voice: casual-professional and direct, after Doneyli's SA persona (`sa-persona.md` in the ch-sa-sidekick repo); the rules here are the part that applies to slides. No em dashes, no arrows, none of the banned fillers ("it's worth noting", "essentially", "level-set", "circle back"; full list in `check_deck.py`). No folksy kickers or emphatic fragments.
- When a term is added or renamed upstream, update the vocabulary slide (`glossary`) in both languages, and keep it to the terms the deck actually uses.

## Spanish edition (`deck.es.json`)

Measured from Doneyli's native Spanish calls (`voice-analysis/1_style-map.md` section 7): English technical nouns stay in English inside Spanish syntax, and "cleaning" them into formal Spanish reads as translated.

- Neutral Latin American Spanish, `tú` for the reader ("¿En qué parte del loop está tu equipo hoy?").
- **Keep in English:** the Academy step names (Trace, Monitor, Build datasets, Experiment, Evaluate), the ONLINE/OFFLINE/DEPLOY tags, and Langfuse product nouns: trace, observation, session, score, dataset, dataset item, input, output, expected output, metadata, experiment, baseline, LLM-as-a-judge, judge, code evaluator, guardrails, prompt, tool, span, generation, retriever, annotation queue, error analysis, open coding, deploy, rollback, schema, ground truth, win rates. Ordinary words are translated: evaluador, métricas, señales, calidad, costo.
- The loop tile labels in `stageTiles` and the return lines in `loopReturns` mirror `LoopDiagram.tsx` and stay in English in both files.
- Footers keep the English URLs; the builder labels them "Más detalle (en inglés)".
- Numbers without a thousands separator ("100 a 1000 items"), because the separator differs across Latin America. Dates stay ISO.
- If a title breaks at a hyphen ("reference-" / "free"), use a non-breaking hyphen (U+2011) in that title.
- Same slides, same ids, same field structure as `deck.json`; translate the notes too. `check_deck.py` fails on any structural drift.

## Brand

- Assets in `assets/brand/` are the official package from [langfuse.com/brand](https://langfuse.com/brand), used unmodified. The `pptx-*.png` files are size-reduced copies for the .pptx, nothing else changed: the icon and the dark wordmark from the official PNGs, and `pptx-wordmark-white.png`, for the dark .pptx, rasterized from the official white SVG at the same size. If langfuse.com/brand publishes new assets, replace the files, keep the names.
- The brand page has no palette or type spec. The tokens in `build.js` come from the assets and langfuse.com: page `#EDEDE8`, ink `#0A0A0A`, body `#3D3D38`, muted `#6B6B66`, Academy highlight `#FBFF81`, logo coral `#FF5D5F` and blue `#4E9CFF`. Headings on langfuse.com use f37Analog (licensed), so the deck uses Inter Tight; body Inter; tags and code Geist Mono.
- The loop drawing mirrors the Academy's own diagram: five bordered cards, ONLINE/OFFLINE tags, yellow return lines under the row (ITERATE from Monitor to Trace and from Evaluate to Experiment, DEPLOY from Evaluate to Trace), no per-step colors. The return lines are content: `loopReturns` in the deck file lists them, mirroring `RETURN_PATHS` in `LoopDiagram.tsx`, and the builder draws what is listed.

## Review state

- `meta.reviewed` records whether the SA who owns the deck has reviewed the current content. Any content change sets it to `false`; only their explicit "reviewed" sets it back to `true` (`--reviewed` mode). It renders nothing: no slide carries a review or provenance disclaimer (retired 2026-11-03).
- `meta.date` is the content date and names every output file. Set it to the day the content changes, in both files.
