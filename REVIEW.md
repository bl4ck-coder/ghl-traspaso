# Guía de revisión de código — `ghl-traspaso` v2

Revisar priorizando riesgos reales (sin repetir verificaciones que ya corre `python scripts/check.py`; máximo 5 nits).

## Rutas críticas a auditar con mayor rigor
1. `engine/transport/ghl_client.mjs`: verificar ausencia total de endpoints de publicación, preflight de ToS/host/location/funnel/deny-list, backups fuera del repo y sanitización de tokens/URLs firmadas/IDs reales.
2. `catalog/kinds.mjs` y `catalog/page_shell.mjs`: verificar presencia completa de `extra` (evitar HTTP 500 o spinner infinito), `extra.nodeId` únicamente en `type === "element"`, `bulletList` en camelCase, `styles.inlineColors.value` como array, y saneamiento de `<svg>`.
3. `engine/tiptap/canon.mjs` y `engine/verify/gate_offline.mjs`: verificar fidelidad contra `index.efd2ab4b.js` y cobertura de pruebas negativas (R5/R7).
4. `engine/compile/css_emit.mjs`: verificar ausencia de `@media (min-width)` de ancho, ausencia de selectores al interior de TipTap, preservación de `vh`/`dvh` y compatibilidad con el panel nativo de GHL.
5. `engine/runtime/gt_runtime.js`: verificar salida inmediata en `#previewer`, ausencia de monkey-patching global, preservación de roles ARIA (`heading` intacto en FAQs) y respeto a `prefers-reduced-motion`.
