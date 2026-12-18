# Relevamiento de repos públicos de GoHighLevel (actualizado `2026-12-18`)

## Estado oficial de la plataforma (diciembre 2026)
- **No existe API pública ni importador JSON oficial** para crear o escribir el árbol de elementos del Page Builder de Sites/Funnels.
- **AI Studio** sigue sin exportar directamente a árboles nativos editables de Sites/Funnels.
- **Endpoints oficiales seguros:** subida de medios (`POST /medias/upload-file?locationId=`), redirecciones 301, y Schema JSON-LD nativo desde el panel SEO del Page Builder.

## Proyectos públicos relevantes y qué aportan
- **`uxieee/uxie-ghl-factory` (`2026-11`):** referencia más completa de ingeniería inversa del modelo de datos de GHL (catálogo de 77 kinds en `funnel-elements.json`, `kind-builder-defaults.mjs`, `style-layer.mjs`, `builder-save-drift.mjs`, `page-fonts.mjs`). Diseñado para construir páginas desde un DSL/spec nativo, **no** para compilar páginas arbitrarias vibe-codeadas ni certificar edición TipTap. En `ghl-traspaso` v2 se contrastaron sus hallazgos de presencia (`extra` obligatorios, `extra.nodeId` solo en hojas, `builderSaveDrift` en `borderRadius`, `fontsToLoad`) directamente contra el bundle vivo `index.efd2ab4b.js`.
- **`NickBhai-GH/ghl-internal-api` y `hanifmalik1436/CMO2`:** clientes pioneros del autosave interno `/funnels/builder/autosave`; sin compilación desde HTML/CSS/JS arbitrario ni oráculo TipTap.
- **`Clone2GHL_CE`, `yashcoga/html-to-ghl`, `tenfoldmarc/ghl-page-skill`, `trevorotts1/999-setup`:** recurren a `c-custom-code` / Custom HTML o automatización básica de UI; pierden editabilidad nativa al editar textos.
- **`zakkonanz-creator/ghl-claude-skills`, `soyemmamkt/gohighlevel-skills`:** skills operativas sobre API oficial de GHL (sin compilación nativa de páginas).

## Brecha que cubre `ghl-traspaso` v2
Ningún repositorio público combinaba: (1) extracción universal de páginas arbitrarias vibe-codeadas, (2) emisión 100 % TipTap-canónica verificada con ProseMirror real en memoria, (3) leyes geométricas anti-rotura + espejo `@container` para los presets del editor (`1900`/`810`/`390`), y (4) puertas de certificación con edición humana real + Guardar + reapertura.
