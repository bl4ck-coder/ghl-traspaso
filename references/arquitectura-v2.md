# Arquitectura v2 e IR canónica (`ir.v2.json`)

`ghl-traspaso` v2 reemplaza el enfoque de traducción HTML→átomos (`fz-atomo` + `atomos.A11..A32.py`) por un compilador semántico de 4 etapas donde la **estabilidad bajo edición real** es una invariante de construcción y no un parche posterior.

## Pipeline de 4 etapas

1. **Extracción híbrida aislada (`engine/extract/extract_html.mjs`):**
   - Abre la página fuente en Chromium headless con un **perfil limpio y aislado** (nunca comparte cookies ni tokens con la sesión autenticada de GHL).
   - Muestrea estilos computados, tipografías efectivas, `@keyframes`, recursos (`img`, `svg`, fuentes) y construye un **censo exhaustivo de textos visibles** (DOM, estados ocultos, `::before`/`::after` `content:`, `<details>` cerrados y `<svg><text>`).
   - Incluye modo fallback `--offline-dom` (JSDOM + AST CSS) para pruebas unitarias y CI sin navegador.
2. **Representación Intermedia canónica (`ir.v2.json`):**
   - Desacopla por completo el origen (Tailwind, CSS vanilla, React/Vite estático, diseño propio) del esquema interno de GoHighLevel.
   - Organiza 6 dimensiones: metadatos (`meta`), tokens (`tokens`: fuentes, paleta, `@keyframes`), estructura semántica (`sections[]`), layout, apariencia y evidencia (`evidence.census`).
   - Unifica **Modo A** (traspaso de cualquier página existente) y **Modo B** (diseño nativo desde cero) sobre exactamente el mismo backend, catálogo y puertas.
3. **Emisión determinista 100 % TipTap-canónica (`engine/compile/compile_ir.mjs`):**
   - Resolución multipágina y de anclas en **2 pasadas**: primero asigna IDs deterministas de sección (`section-<slug>`), luego resuelve destinos de `c-button` (`scroll-to-element`, `go-to-funnel-step`, `url`, `click-to-call`, `click-to-mail`).
   - Cada texto pasa por el oráculo real `canon(html, component)` (`engine/tiptap/canon.mjs`) antes de escribirse.
   - Precompila `section.general.sectionStyles` únicamente a partir de campos nativos y genera `pageStyles` compacto sobre clases externas `.gt-*`.
4. **Puertas bloqueantes (`O1`–`O5` offline y `L0`–`L5` en vivo):**
   - Ninguna conversión se sube si falla una puerta offline, y ninguna página se considera cerrada hasta demostrar edición real + Guardar + reapertura + reflow en escritorio, iPad (`810px`) e iPhone (`390px`).

## Taxonomía de estado de componentes
Todo componente del origen se clasifica en:
- `native-verified` / `native-composed` / `native-enhanced`: admitidos tras pasar sus puertas.
- `needs-adapter` / `incompatible`: reportados explícitamente en `certificate.json` (por ejemplo, `<canvas>` interactivo o `<form>` sin `formId` conectado). Nunca se esconde texto editorial dentro de `c-custom-code`.
