# `ghl-traspaso` v2 (`gohighlevel-pages`)

Compilador universal y skill multi-agente (Antigravity, Claude Code, Codex) para pasar **cualquier página web** (vibe-codeada con IA, HTML/CSS/JS, Tailwind o React/Vite estático) a **GoHighLevel Sites y Funnels** (incluidas marcas blancas como Bizur AI) con **100 % de textos editables nativos** que no se rompen ni desordenan al editar, guardar y reabrir en escritorio, iPad (`810px`) y iPhone (`390px`).

## Arquitectura v2

- `catalog/`: catálogo autocontenido de los 13+ kinds nativos de GHL (`kinds.mjs`, `page_shell.mjs`) y contrato versionado (`bundle.lock.json`, verificado contra `index.efd2ab4b.js`).
- `engine/extract/extract_html.mjs`: extractor universal en Chromium headless aislado (o fallback JSDOM offline) hacia la IR canónica de 6 dimensiones (`ir.v2.json`).
- `engine/tiptap/canon.mjs`: oráculo real TipTap 2.27.3 / ProseMirror fiel a `createEditorConfig` de GHL (incluido `SubHeadingNode` y simulación de edición destructiva).
- `engine/compile/compile_ir.mjs` y `css_emit.mjs`: emisor determinista 100 % TipTap-canónico (cero `fz-atomo`, `pageStyles` compacto con 8 leyes geométricas anti-rotura y espejo desktop-first `@media`/`@container` sin `min-width`).
- `engine/runtime/gt_runtime.js`: runtime progresivo universal sin monkey-patching ni hardcodes de sitio.
- `engine/verify/gate_offline.mjs`: puertas bloqueantes `O1`–`O5`.
- `engine/transport/ghl_client.mjs`: transporte seguro solo borradores (`NEVER_PUBLISH` por construcción) con preflight de ToS, backup fuera del repo y sanitización de informes.
- `engine/cli.mjs`: CLI unificada (`extract`, `compile`, `verify`).
- `tests/test_v2.mjs`: suite de pruebas unitarias y de regresión R5/R7.
- `tools/chequear_repo.py` y `scripts/check.py`: verificación obligatoria de seguridad, sintaxis, enlaces, frontmatter y tests.

## Instalación y verificación

```bash
npm install
python scripts/check.py
bash tools/probar_chequear_repo.sh
```

## Uso rápido

```bash
node engine/cli.mjs compile ./mi-pagina/index.html --out ./salida
node engine/cli.mjs verify ./salida/pageData.json --ir ./salida/ir.v2.json
python scripts/contar_titulos.py ./salida/pageData.json
```

La versión anterior (`FIEL R5`) se conserva íntegra en el historial de Git bajo el tag `v1-fiel-legacy`.
