---
name: deck-studio
description: Build a presentation deck that lands on the first try. Orchestrates brief and brand lock, a story with one illustrated scene per slide (no card grids), a standalone offline HTML viewer with speaker notes, and an automatic visual QA gate, then hands off to video. Use whenever the user asks for a deck, slides, presentation, pitch, sales deck, "lámina/presentación/deck", or a deck that will become a video, or asks to redo or improve a deck that came out generic, too dense, off-brand or "AI slop". Uses master-slides and motion-showreel as libraries of patterns, never as identity.
---

# deck-studio

Goal: the user opens the deck once and it is right. Every past rework came from skipping one of the phases below: unclear deliverable, brand not read, too many words, generic cards, bugs only visible in screenshots. Do the phases in order; do not show the user anything before phase 3 passes.

Precedence when instructions conflict: the user's words > the project's real brand > skill defaults (master-slides paper/orange/Instrument Serif, motion-showreel accents). Those skills lend grammar and components; the brand owns identity.

## Phase 0 — Brief and lock (before any drawing)

1. Ask at most 3 questions, only for what is truly unknown: audience and technical level; slide count / will a video follow; anything the deck must not say. Do not ask about format: default is one standalone `viewer.html` (offline, no hosting, no artifact logos). Publish as an Artifact only if the user asks.
2. Read the real brand surfaces, do not guess: the live home/landing, tokens file, logo files, brand book, PRODUCT/DESIGN docs, and any memory notes. Screenshot the home (Playwright) and look at it. Note tokens, fonts, logo file (use pixel-exact, never redraw), motion feel, naming rules, forbidden words.
3. Build the **claims ledger**: every fact on screen with its source, date and status (TODAY / IN PROGRESS / ROADMAP). Verify third-party facts against primary sources; label in-progress features visibly ("EN CONSTRUCCIÓN"); never promise what is not built; label illustrative numbers "ejemplo"; no real customer names.
4. Write `DECK-BRIEF.md` using [references/brief-template.md](references/brief-template.md). It is the contract for the rest of the work.

## Phase 1 — Story and scene table

Read [references/anti-slop-and-density.md](references/anti-slop-and-density.md) and [references/scene-catalog.md](references/scene-catalog.md).

1. Choose one **motif**: a single object that opens the deck and returns, transformed, at the close (a door, a lens, a route).
2. Write the story spine in 5–7 beats. Put the honest limit and the competitor's real strengths on screen; concede first, then win.
3. Produce the **scene table**, one row per slide, before writing HTML:

   | # | idea (≤ 8 words) | scene (from the catalog, drawn from the idea's mechanism) | moving element | on-screen words | notes carry |
   |---|---|---|---|---|---|

   Cards are the last resort: max one parallel-items slide per deck. If nothing fits, sketch 3 variants of that scene in a scratch deck and pick.
4. Show the table to the user in ≤ 15 lines and continue unless they object. This is the cheapest place to correct direction.

## Phase 2 — Build

1. Copy `assets/kit/example-deck.mjs` next to the project as `deck.mjs`. Replace tokens with the brand's. Scenes are functions returning HTML strings plus CSS; start from `assets/reference/controlai-tres-puertas/scenes.mjs` and adapt (doors, radar, hub, racks, rail, territories, wall diagram, terminal, bento). Keep repeated pieces as functions, not pasted HTML.
2. Contract of `deck.mjs`: `{ title, lang, fonts?, css, assetsDir?, slides: [{ id, label, notes, acc?, html, frags?, branchOf?, branchLabel? }] }`. `frags` lists clicks (arrays of element ids revealed together). `branchOf` marks detail slides opened from a button only if the audience asks.
3. Every main slide has `notes` (spoken detail, sources, caveats). Title + scene on screen; everything else in notes.
4. Every slide has one meaningful moving element. Content centers vertically under the title. Use brand tokens only; color always paired with a text label.
5. Assemble: `node ~/.agents/skills/deck-studio/scripts/assemble.mjs deck.mjs` → `viewer.html` (one file, images inlined, index, notes, progress bar, auto-hiding controls, swipe) and `story.json`.

## Phase 3 — QA gate (mandatory; the user sees nothing before this passes)

1. Run `python3 ~/.agents/skills/deck-studio/scripts/deck_qa.py viewer.html --out qa`. It renders every slide and reports errors (console errors, missing charset, clipped or out-of-canvas text, overlapping text) and warnings (word budget, headline length, tiny type, content stuck at the top, CSS classes used but never defined, missing notes).
2. **Read the contact sheets** (`qa/contact-*.png`) with the image viewer, not just the report. Then run the rubric:
   - Five-second test: can a non-expert say what each slide claims after 5 s?
   - Is any slide interchangeable with a generic template? Redesign it.
   - Does the motif return at the end? Is every claim in the ledger? Are limits and "in progress" visible?
   - Does anything look big, cramped, empty, or cropped?
3. Fix, re-run. Loop until zero errors and every warning is either fixed or consciously accepted. Max 3 loops; if still failing, tell the user what remains.
4. When the deck matters (client-facing, high stakes) spawn one blind critic subagent: give it only the contact sheets and the rubric, ask for the three weakest slides and why. Apply what is valid.
5. Validate the gate itself when you change it: it must fail on a deliberately broken control slide (see how `assets/kit/example-deck.mjs` and a copy with overlapping text, tiny type and a typo'd class behave).

## Phase 4 — Deliver

`open viewer.html`. Reply in ≤ 10 lines: file path; keys (←/→, I index, N notes, F fullscreen, "Por clic" mode); what is labelled in-progress or illustrative; what was deliberately left out. Offer single-slide fixes ("dime el número y qué sientes flojo"). Do not publish an Artifact, upload, or send anything unless asked. If the user corrects taste, save it as a feedback memory (what they disliked, why, what to do instead).

## Phase 5 — Video handoff (only if a video follows)

`story.json` is the single source: slide ids, labels, notes, click counts. Turn notes into the voice-over script; then use `hyperframes-helper`, `video-storytelling` and `motion-showreel` (voice paces everything; the viewer is not rendered to MP4 directly). Reuse the motif, the path tracker and the scene functions so deck and video are one visual world. Cut variants (full, 60 s, per-topic) by selecting slide ids, not by rebuilding.

## Resources
- `scripts/assemble.mjs` — deck module → single-file viewer + story.json.
- `scripts/deck_qa.py` — render, check, contact sheets (needs `playwright` and `pillow` for Python).
- `references/brief-template.md`, `references/anti-slop-and-density.md`, `references/scene-catalog.md`.
- `assets/kit/example-deck.mjs` — minimal working deck to copy.
- `assets/reference/controlai-tres-puertas/` — the approved deck's scene code, base CSS and contact sheets: the taste anchor. Look at the contact sheets before designing.
