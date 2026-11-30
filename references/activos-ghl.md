# Assets to the GHL Media Library: inventory, sha256 cross-check, one-by-one upload, manifest

Use when a page migration needs every visual asset (img, CSS `url()`, SVG, video, texture, font) hosted on `files.leadconnectorhq.com`. Proven on ADICIO FIEL (26/11): 14 pages, 80 assets, 0 missing.

## Inventory: static + network, never one alone
- Static pass misses assets that JS builds by string concatenation (e.g. `${BASE}tanda2/${v}` + `.webm/.mp4/.webp`). Parse those maps explicitly per page.
- Network pass (Edge via Playwright, own static server): scroll down slowly, back up, hover clickables, open `<details>`, toggle the mobile menu; at 1920/768/390, with and without `reduced_motion`. Lazy videos only request the format the browser picks (webm) — the static pass must add the sibling `.mp4`/poster.
- Count only real files; external code (gsap on cdnjs) and Google Fonts go to a separate `_externos` list.
- Scripts: `tools/fiel/fiel/activos/inventario.py`, `cruce.py`, `manifiesto.py`, `listar.cjs`, `fuentes.py`.

## Cross-check by bytes, not by name
- Candidates = existing manifest + upload logs + library names normalised (strip `pruba-`, `-N`, ` (N)`, lowercase).
- Download each candidate with curl and a browser User-Agent (urllib gets 403) and compare sha256 with the local file. States: ok / distinta / falta.

## Uploading
- One file per call into the media tab's `#file-upload-input` (`DOM.setFileInputFiles`), 3 s apart. Re-check the library first: re-uploading creates `-2` / `(2)`.
- **webm and fonts (woff2/ttf) upload fine but the upload response with the URL is not captured** → `urls:[]`. Do not retry (that duplicates). Read the URL from the library listing and verify sha256.
- The library listing (`/medias/files` responses) returns nothing from a background tab: start `Page.startScreencast` + `Emulation.setFocusEmulationEnabled` before navigating.
- Font URLs come back with the file name **lowercased**. CDN serves `font/woff2` / `font/ttf` with `access-control-allow-origin: *`, so `@font-face` from a GHL page works [probado, `<expediente local>/41-adicio-sitio/pasaje-ghl/BITACORA.md` §75: 2 fonts + 21 videos sha256-checked, manifest 80/80; file name lowercased as in `<expediente local>/fiel/activos/MANIFIESTO.json` (`BricolageGrotesque-…` → `pruba-bricolagegrotesque-…`)].

## Fonts decision
- Measure before choosing: same long text (accents, digits, signs) in each weight × size, local `@font-face` vs Google Fonts link, compare `getBoundingClientRect().width` and a 1:1 pixel diff. ADICIO: 24 combos, 0.00 px, 0 % pixels → local files = Google; host them in GHL and drop the external link.
- Test-page pitfalls: double-quoted family names inside a `style="..."` attribute break the rule silently (falls back, widths look 6000 px); `set_content` (about:blank) won't load local fonts — serve the test page from the same origin.

## Manifest and the shared asset file
- Merge, never regenerate: read, add new keys, replace `url` only when the current one is off-GHL and the new one is sha256-verified; keep the old as `url_vieja`. Preserve the file's indent, CRLF and missing final newline, or the diff becomes the whole file.
- Done means: every page's `faltan` = [] AND no `url` field outside `files.leadconnectorhq.com` (historic `url_vercel` fields are fine; grep the `url` field, not the whole file).
