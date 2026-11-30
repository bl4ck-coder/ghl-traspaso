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
| `:hover` / `:focus` | the page's rule applies on the canvas node when its selector finds a node; whether a real pointer shows it is open | (c) if the hover moves an editable box (`.nav-equipos a` lifts −3 px, only under the pointer) | rules keyed on classes of text nodes (`.cta`, `.tramo`, `.paso`, `.pregunta summary`) find no node: TipTap strips those classes, so that hover does not exist in the editor | probado 30/11 08:42, r5ed4 (termómetro ORQ, 1920 only, read-only): with `CSS.forcePseudoState` `.menu a` (background, colour), `.s-pie a` (underline), `.nav-equipos a` (background, shadow, −3 px), `.punto` change and revert; nothing on top inside the builder iframe (`elementFromPoint` = same node 5/5, so the builder's selection layer does not cover it); control h1 unchanged without rule, changed with a planted `#previewer h1:hover{outline}`. Observed once: 25 :hover/:focus bases of termómetro have no canvas node vs 4 with node (`diag.sin_nodo`). CDP mouse produced no :hover anywhere, not even on the control — cause untested (see How to test) |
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

Probe mechanics inside the builder iframe over CDP [probado offline on a local fixture (Edge, cross-site iframe), not yet proven in GHL unless marked; source `<expediente local>/fiel/r5/PARA-SKILL.md` MOVIMIENTO 08:36 and 09:10, `<expediente local>/fiel/movimiento/EDITOR-ANIM.md` tandas 5–6]:
- Keep the editor tab awake for the whole probe: `Emulation.setFocusEmulationEnabled({enabled:true})` from a CDP session that stays connected (it ends on disconnect). A hidden tab does not fire `:hover` from mouse events and does not paint frames; a minimized window does not paint even with it, so the shared browser window must not be minimized during the turn (covered is fine).
- Test a `:hover`/`:focus` rule by forcing it (`CSS.forcePseudoState` on the node and its ancestors) and comparing computed style of the node, its children and its `::before/::after`; check separately with `elementFromPoint` what sits on top. Treat real-mouse results only as confirmation.
- Collect the page's animated rules from the canvas CSS rule by rule (selector scoped to `#preview-container`/`#previewer`) and take `@keyframes` from every sheet; never pick sheets by their first N characters — `pageStyles` opens with several KB of `:root` variables, and that filter found 0 of 111 animated rules.
- To check whether an animation moves boxes, seek it (`anim.currentTime` at 25/50/75 % of one iteration) and measure, instead of waiting in real time; it does not depend on the tab painting.
- Known truth for a multi-criterion bar: each planted mutation (text moved, overlay on text, ghost scroll) must be rejected by the criterion it targets, not just rejected; a mutation caught by a blanket rule proves nothing about the criterion it was meant to test. Also require the page to read back unchanged after the probe.
- Do not conclude «this hover does not show in the editor» from CDP mouse events (`Input.dispatchMouseEvent`) until the control with a planted rule changes with that same mouse. In r5ed4 the mouse produced no :hover on any canvas node, not even the control (`matches(':hover')` false), with the tab visible and rAF running; whether the event reaches the iframe is not measured yet (`hover_cdp.cjs` now logs `llega_iframe`/`afuera`, control carries `mouse_ok`) [observed once, r5ed4; cause untested].
- Before measuring whether a candidate animation moves boxes with the tab awake, pause the animations already running in `#previewer` (`getAnimations()`, `pause()`, `play()` at the end) and run a NULL control (same measurement, no style) that must give 0. Otherwise live loops (`flota`, `gira`) move editables by themselves and every candidate falls in (c): in r5ed4 the «layer on top» mutation also fell in (c) with 4.5 px and the restore check failed [probado offline: fixture with an editable image running `flota` reproduces it 2/2; with pause + null control the 3 controls fall only in their criterion and restore is true 2/2, `sondas/editor_css3.js`; in GHL untested].
- Plant the ghost-scroll mutation on an out-of-flow layer (absolute/fixed) with no editables inside, with `overflow:auto` and wide content — not on `.c-section`: `position:relative`/`overflow` on a section changes layout and the mutation falls first in «moves an editable» (r5ed4 dmax 81 px; fixture 1322 px); on the layer it falls only in P6-scroll, dmax 0, 2/2 [probado offline; in GHL untested].

## Comparing the canvas with the preview (P6-plano, P6-scroll)
- Compare the canvas against the preview **with page JS disabled** as well as at rest: anything the page JS builds (calendar days, counters, generated figures) is legitimately absent in the canvas. List what differs only from the JS-run preview as «static animations» for the motion owner, never as canvas failures [probado 30/11: ~120 false «missing text» on a page that already passed].
- Icons and images that the canvas atoms redraw as `::before`/`::after` (the editor strips `<img>` from rich text) must be measured as pseudo-elements; a probe that only walks `img` reports them missing. Their box is estimated, so judge them on presence and colour, not on exact px.
- Ghost scroll: a container that scrolls in the canvas is a failure only if it does not scroll in the preview at rest on the same axis with the same class (a source chart with `overflow-x:auto` on mobile stays). Containers with `overflow:hidden` that only the page JS would move are a risk list, not a failure [probado 30/11: two real drafts 0 at 1920/768/390, `overflow:auto` mutation fails at all three].
- Calibrate any new canvas probe before trusting it: two openings of the same page give the noise (it was 0), a page already known to pass must PASS, a deliberate mutation must FAIL. A probe that fails the known-good page is broken until shown otherwise.
