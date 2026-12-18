# Instrucciones del repositorio `ghl-traspaso`

- **Verificación única (fuente de verdad):** `python scripts/check.py` (ejecuta `tools/chequear_repo.py`, lint de `SKILL.md`, `node tests/test_v2.mjs` y `scripts/contar_titulos.py --help`). Prueba de regresión del linter de seguridad: `bash tools/probar_chequear_repo.sh`.
- **Invariantes críticos:**
  - **Cero secretos, rutas personales ni IDs reales de 20 caracteres** en archivos versionados ni informes compartibles.
  - **Cero hardcodes de cliente** en `engine/` o `catalog/` (verificado automáticamente por `tools/chequear_repo.py`).
  - **Nunca agregar endpoints de publicación** en `engine/transport/ghl_client.mjs` (`pageType: "draft"` únicamente).
  - **Invariante TipTap:** todo texto emitido debe cumplir `canon(html, component) === html` (cero `fz-atomo`, cero etiquetas no-TipTap, cero `@media (min-width)` de ancho).
  - `SKILL.md`: frontmatter válido desde byte 0, `name: gohighlevel-pages`, `description <= 60` caracteres, cero enlaces rotos.
- **Revisión:** seguí `REVIEW.md`.
- **Estado de publicación:** `no_en_vivo` (repositorio de librería/skill en desarrollo, libertad de push confirmada `2026-12-18`).
