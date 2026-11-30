# Animations in the GHL editor canvas (D23)

Rule: include every animation that stays safe in the editor canvas; the rest show their final state, static. The preview keeps every animation (step 6, motion layer). Images, texts and cards in the canvas must look like the preview at rest (size, position, crop, type, colour, background, border, shadow, radius, line breaks); only motion is relaxed. Owner's words (Nacho, 30/11): «tiene que poder ser accesible y modificable sin estar píxel por píxel perfecto» for motion, and «las imágenes y los textos y cards sí tienen que estar igual que en las previsualizaciones».

An animation goes to the canvas only if all five hold:
- (a) the text is visible and legible in its final state;
- (b) nothing intercepts clicks on editable elements;
- (c) it does not move the box of the editable block;
- (d) it does not slow the editor and respects `prefers-reduced-motion`;
- (e) P7 (edit → Save → reopen) still passes.

## Core fact [probado 30/11, read-only probe in the real editor, ADICIO gracias-gestion and tensiómetro]
The GHL page builder does **not run the page's JS**. In the builder iframe the motion island, `gsap` and `ScrollTrigger` are absent, no page script loads, and custom-code blocks show only a `c-custom-code` placeholder. Only **pure CSS `@keyframes` on a native node** run, by themselves, because the global page CSS (`pageStyles`) carries the keyframes. Nothing has to be added for them. There is no "editor variant" of the island to load; the only lever is CSS scoped under `#previewer`.

Probes: `tools/fiel/fiel/movimiento/sondas/editor_anim.js` and `editor_inv_<page>.js`; full per-page inventory in `<expediente local>/fiel/movimiento/EDITOR-ANIM.md` (85 go, 285 stay static, 22 hover untested over 14 pages).

## Decision table by type

| Type | Canvas | Breaks | Why | Evidence |
|---|---|---|---|---|
| `@keyframes` on a pseudo/layer/background of a native node | goes (already runs) | — | keyframes ship in page CSS, node is native | probado 30/11: `hojas`, `seda` (gracias-gestion), `gira`, `flota`, `late`, `pasos-luz`, `papel`, `tramo-velo`, `kit-luz`… (tensiómetro) running |
| `@keyframes` on a node the JS creates | static | (a) no node | scripts don't run, node never exists | probado 30/11: island/gsap absent, nodes 0 |
| `@keyframes` triggered by a JS class (`.visto`, `.activo`, `.vivo`) | static (final state) | (a)/(d) | nobody adds the class | probado 30/11: `det-*` not running |
| `@keyframes` inside an SVG that the canvas atoms render as an image | static | — | the SVG's inner CSS never reaches the DOM | probado 30/11: `trazo`, `tend-corre`, `punto-semana` not running. Untested idea: put the keyframes inside the SVG itself |
| `@keyframes` moving/fading an editable text (transform/opacity on h/p/li/a) | static | (c) | would move the box being edited | untested in the editor (static rule only) |
| `transition` | only outside texts | (c) on texts | `tools/fiel/fiel/compilar/lienzo.py` sets `transition:none` inside `.tiptap` | code rule, in use rounds 3–5 |
| `:hover` / `:focus` | untested | (b) possible | GHL selection overlays may sit on top | — |
| IntersectionObserver / reveal on scroll | static, final state visible | (a) if it started at 0 | no JS, no real scroll | probado 30/11: 13 `.revela` in gracias-gestion, 0 at opacity 0 |
| GSAP / ScrollTrigger (scrub) | static | (a)/(d) | gsap not loaded | probado 30/11 |
| canvas / WebGL | static (not drawn) | (a)/(b) | the JS creates and draws it | probado 30/11: 0 canvas |
| counters, magnet, pointer tilt | static | (c)/(d) | pointer JS; would move editable blocks | untested (no JS anyway) |
| `prefers-reduced-motion` | respected | — | the media rules travel with the CSS | static |

In tensiómetro `hojas`/`seda` on `.e-hero::before`/`.e-kit::before` do not animate in the canvas because the source itself cancels them (`paginas/kit/equipo.css:525` `content:none`, `:637` `animation:none`), not because of the editor [probado 30/11, source CSS read; `<expediente local>/fiel/movimiento/EDITOR-ANIM.md` item 5]. So a static proxy must read the final cascade, not just whether the selector matches: «the selector (no `:hover`, no JS class) matches a node in the source HTML and the final cascade keeps the animation ⇒ it runs in the canvas» was right 35/38 on the two probed pages; the 3 misses are animations inside an SVG the canvas atoms turn into an image (`<expediente local>/fiel/movimiento/editor_anim.py`).

## Make text safe before anything else [probado, ADICIO 2]
A reveal that starts at `opacity:0` or off-place and waits for JS leaves the text invisible in the canvas. Mount the motion layer hydration-safe (content visible in the server HTML, the layer only adds motion), and check in the canvas CSS that no editable text ends at `opacity:0`, `visibility:hidden` or waiting for a scroll class. ADICIO round 5: the A11/A12 canvas atoms left no text at opacity 0 on 11 compiled pages (the only two `opacity:0` were decorative).

## How to test
1. In the real editor (read-only, no Save), list which animations run in `#previewer` (`document.getAnimations()` filtered by node inside the canvas) and which nodes exist; compare with the per-type table.
2. For every animation marked "goes": the editable box does not move between two frames (c), `elementFromPoint` on the editable text returns the text (b), the text is legible in its final state (a).
3. Run P6 (canvas equals preview at rest) and P7 with those animations active.

## Comparing the canvas with the preview (P6-plano, P6-scroll)
- Compare the canvas against the preview **with page JS disabled** as well as at rest: anything the page JS builds (calendar days, counters, generated figures) is legitimately absent in the canvas. List what differs only from the JS-run preview as «static animations» for the motion owner, never as canvas failures [probado 30/11: ~120 false «missing text» on a page that already passed].
- Icons and images that the canvas atoms redraw as `::before`/`::after` (the editor strips `<img>` from rich text) must be measured as pseudo-elements; a probe that only walks `img` reports them missing. Their box is estimated, so judge them on presence and colour, not on exact px.
- Ghost scroll: a container that scrolls in the canvas is a failure only if it does not scroll in the preview at rest on the same axis with the same class (a source chart with `overflow-x:auto` on mobile stays). Containers with `overflow:hidden` that only the page JS would move are a risk list, not a failure [probado 30/11: two real drafts 0 at 1920/768/390, `overflow:auto` mutation fails at all three].
- Calibrate any new canvas probe before trusting it: two openings of the same page give the noise (it was 0), a page already known to pass must PASS, a deliberate mutation must FAIL. A probe that fails the known-good page is broken until shown otherwise.
