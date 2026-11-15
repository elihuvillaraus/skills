# Anti-slop and density rules

Read before writing the scene table (phase 1) and again before the QA gate. These are the failures that cost the most rework.

## Density budget (hard limits; `deck_qa.py` warns past them)
- Headline: ≤ 12 words, one idea, one accent phrase. Lede: ≤ 14 words or none.
- ≤ ~90 words visible per slide including labels; typical good slide: 30–60. Cover and close: ≤ 25.
- Canvas is 1920×1080. Headline 56–64 px (cover/close 88–96), card text 24–28 px, mono labels ≥ 15 px. Nothing below 15 px.
- Content is centered in the space under the headline; no slide with an empty bottom third.
- Anything that needs more words goes to `notes` (required on every main slide). Notes carry sources, caveats, the spoken detail.
- One moving element per slide minimum, one *primary* motion only. Motion must have meaning (packet traveling, sweep, blinking LED), never decoration.

## Blacklist (AI slop) — do not ship
- Rows of 3+ identical cards (same size, icon-in-rounded-square, title, one line). Allowed at most once per deck, and only when items are truly parallel.
- Glowing arches/orbs/gradient blobs as decoration; glassmorphism on everything; "shimmer" borders.
- Emoji or generic icons as the visual idea; stock-icon grids.
- Tables where a picture would do; bullets that restate the headline.
- Numbered eyebrows (01 / 02 / 03) unless the order is real information.
- Copy that narrates the deck ("In this slide we will…") or the roadmap. Marketing adjectives with no fact behind them.
- Inventing product capabilities, prices, savings, or customer names. Everything on screen must be in the claims ledger.

## What good looks like
1. **One metaphor per slide, drawn from the idea's own mechanism**: a sealed cube a radar cannot read; a rack of LEDs for a feature comparison; a document crossing a wall; a rail with sparks for a three-step process.
2. **A recurring motif** (a door, a lens, a route) that appears on the first slide and comes back on the last, transformed.
3. **Real content inside the picture**: a terminal showing actual field names, a panel with plausible rows labelled "ejemplo", real limits on a real scale (180 days vs 10 years drawn to scale).
4. **Hierarchy by ratio**: one bright element, everything else quiet but legible.
5. **Honest limits are visual too**: a dashed border for "in progress", a ✕ with its reason, a "0" that alternates between its two meanings.
6. **Concede first**: put the competitor's real wins on screen before yours; it makes the rest credible with a skeptical buyer.

## Type and color
- Use the brand's fonts and tokens; if a skill (master-slides, motion-showreel) asks for other fonts/accents, the brand wins.
- Color carries meaning (state or data category), with a text label beside it. Never color alone.
- Both sides of a comparison use the same visual grammar; the "ours" side is distinguished by one accent, not by size.

## Non-technical audiences
- Explain with a scene, not a diagram of components. Say "puerta", not "gateway"; "registro", not "audit log".
- Define an unavoidable term once, in plain words, on the slide where it first appears (and in notes).
- Put "what this means for you" before "how it works".
