# Scene catalog: idea → scene

Pick the scene from the idea's mechanism. Reference implementation (working code, brand-tokened) in
`assets/reference/controlai-tres-puertas/scenes.mjs`; base CSS primitives in `build.mjs` (same folder); how the finished deck looked in
`approved-contact-1.jpg` / `-2.jpg`. Copy and adapt the function; do not re-invent. For more patterns, open
`~/.claude/skills/master-slides/component-library.html` (bento pack, iso scenes) and adapt to brand tokens.

| The idea is… | Scene | Function in scenes.mjs | Moving element |
|---|---|---|---|
| Several parallel paths/options (e.g. three ways in) | **Doors elevation**: framed openings in a wall, pixel people at each | `puerta(n)` + `fig()` | people bob, light spill, document floating out |
| A hub connected to inputs and outputs | **Hub and spokes**: node cards on both sides, ring pulses | `.hub` markup in `html.copilot` | dashed lines flowing, ring pulse |
| Something cannot be observed / a boundary blocks visibility | **Radar sweep** over a sealed object, readout lines beside it | `radar()` + `cubo` | sweep rotation, "sin señal" blink |
| What a system does NOT show you | **Bento of unlike mini-graphics**: terminal with redacted line, flat bar vs hidden usage, people dots, to-scale timeline | `html.sinver` | terminal lines typing |
| A feature comparison | **Two racks with LEDs** facing each other, labels in the middle | `html.lado` | LED blink |
| Two domains and what crosses between them | **Territories** with a dashed border and labelled bridges | `html.conviven` | marching dashes on bridges |
| A leak / data leaving a controlled zone | **Wall diagram**: person → packet → wall → external cloud | `html.sombra` | packet travels |
| A multi-step process | **Rail with sparks** + a tiny animated UI mock per station | `html.atender` | sparks on rail, cursor click, stamp |
| What we can and cannot see at an edge | **Radar with blips inside the ring, ghosts outside** + alternating zero | `html.limitesombra` | sweep, alternating labels |
| Where the product sits between sources and providers | **Gateway diagram**: source nodes → card with colored rows → provider nodes | `html.sipodemos` (in `build.mjs`) | flowing dashes |
| Recap of everything | **Return to the opening motif** with meters under each | `html.mapa` | meters |
| Cover / close | Brand hero image full-bleed with a left scrim; headline overlapping | `.fondo` + `.vela-izq` | threads/light in the image |

## Chrome (motion-showreel grammar)
Corner crop marks, mark + product name top-left, a small path tracker top-right when the deck has parallel tracks, slide counter bottom-left,
chapter ruler bottom-center (ticks grouped by chapter), chapter label bottom-right. See `chrome()` in `scenes.mjs`.

## Pixel figures
`fig(color, scale)` draws an 8×12 pixel person from a string grid at build time (no canvas). Use them wherever the idea is "people": they
carry story (queue, entering, leaving with a document) at very low visual cost.

## When nothing fits
Run a mini exploration: draw 3 variants of that one scene as separate slides in a scratch deck, screenshot, pick, then promote the winner
into `scene-catalog.md` and `scenes.mjs`. Do not ship a generic card grid as a fallback.
