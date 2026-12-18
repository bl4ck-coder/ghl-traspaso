# Catálogo nativo GHL y contrato de presencia (`catalog/`)

Verificado contra el bundle vivo del Page Builder `index.efd2ab4b.js` (`catalog/bundle.lock.json`, `2026-12-18`) y contrastado con `uxieee/uxie-ghl-factory`.

## Invariantes de presencia (evitan HTTP 500 silencioso y spinner infinito)
Aunque `POST /funnels/builder/autosave/{pageId}` responda `201`, el renderer público devuelve **HTTP 500** o el editor queda en **spinner infinito** si falta alguna de estas piezas:

1. **Raíz de `pageData` (`catalog/page_shell.mjs`):**
   - `general.general.fontsToLoad` (array) y `general.general.colors` (array `{label, value}`).
   - `settings.settings.background` con `backgroundColor: { value }` y `bgImage: { value: { url, options } }` (su ausencia deja el editor en spinner infinito o rompe `backgroundStyle` al guardar).
   - `settings.settings.typography`: `fonts.{headlineFont,contentFont}` como `{ id, text, value: { text, value: "var(--<slug-con-guiones>)" } }` y `colors.{textColor,linkColor}` como `{ value: { label, value } }`. Si falta `typography.colors`, el getter `rootVars` lanza `TypeError` al hacer clic en **Guardar** («¡Error al crear la página!»).
   - `settings.settings.{percentWidth,offsetColor,progressBarSize}` como arrays de opciones `{ text, value }`.
   - `pageData.pageStyles` debe terminar exactamente con `pageData.general.general.pageStyles` (el prefijo son las variables `:root`, donde las fuentes Google usan guiones como `createRootVarLabel`, p. ej. `--space-grotesk`).
2. **Contenedores (`section`, `row`, `col`):**
   - `extra.nodeId` **PROHIBIDO** en `c-section`, `c-row` y `c-column` (rompe estilos del lienzo sin error visible).
   - `section.general.rootVars` debe ser un **objeto** (`{}`), nunca un array (`[]`); `section.metaData.extra.sticky.value` string (`"noneSticky"` o `"top"`) y `elementScreenshot.value` array (`[]`).
   - `c-column` exige `extra.bgImage` como objeto completo (`mediaType`, `url`, `opacity`, `options`, `svgCode`, `videoUrl`, `videoThumbnail`, `videoLoop`) y `columnLayout: { value: "column" }`.
   - `c-row` lleva `extra.rowWidth: { value: 100, unit: "%" }`, `extra.row: { value: { width: "100%" } }`, `extra.name` string, y cada columna ancho porcentual explícito (nunca `auto`).
   - `class.disableAnimationsOnMobile: { value: false }` (si queda `true`, GHL inyecta `animation: none !important` en `≤1024px`).
3. **Hojas (`type: "element"`):**
   - `extra.nodeId === "c" + id` obligatorio en el 100 % de las hojas.
   - `styles.inlineColors = { value: [] }` (nunca `""`: el editor ejecuta `.map()` al Guardar y muestra error).
   - `c-bullet-list`: el `id` **debe incluir `bulletList` en camelCase** (`bulletList-<hash>`), porque `createEditorConfig` activa las extensiones de lista comprobando `component.includes("bulletList")`.
   - `c-custom-code`: `extra.visibility` visible en los 3 dispositivos (la plantilla de GHL trae `hideMobile: true` por defecto).
   - `c-svg`: soporta SVG inline directo sin subir a Media Library mediante `extra.svgProperties.value = { url: "", width, height, svgCode }` (saneado sin `<script>`, `on*` ni `<foreignObject>`).
   - `c-button` y `c-image`: mantener sincronizados `styles.borderRadius` y `class.borderRadius` (`radius<N>`) para cero Save Drift.

## Mapeo canónico por patrón de UI
| Patrón en el origen | Elemento GHL en v2 | Motivo |
|---|---|---|
| `<h1>` único | `c-heading` | `Ctrl+A` mantiene `<h1>` |
| `<h2>`–`<h6>` | `c-sub-heading` | Muestra `ToolbarHeadingPicker` (`H1`–`H6`) y ante `Ctrl+A` vuelve a `<h2>` (nunca crea `<h1>` duplicado ni `<p>`) |
| Párrafos, eyebrows, badges, KPIs, precios, citas | `c-paragraph` | Esquema cerrado a `<p>`; la caja visual va en el contenedor externo |
| Listas simples `<ul>`/`<ol>` | `c-bullet-list` (`bulletList-*`) | HTML canónico `<ul><li><p>…</p></li></ul>` |
| Botones, CTAs, navegación, footers, enlaces solitarios | `c-button` | `text`, `subText`, `iconStart`/`iconEnd` SVG y `action` separados del texto |
| Tarjetas clickeables | `c-column` + `c-button` | *Stretched-link* (`::after{inset:0}`) solo bajo `#preview-container`, nunca en `#previewer` |
| FAQs / Acordeones | Modo A: `c-column` (`c-sub-heading` + `c-paragraph`) · Modo B: `c-faq` | En Modo A preserva semántica de heading, teclado ARIA y edición abierta en 1 clic |
| SVGs inline / Imágenes | `c-svg` / `c-image` | Separados de los textos editables |
| Prosa editorial mixta | `c-rich-text` | Único caso donde se admite `<a>` inline a mitad de oración (registrado en `linkLedger`) |
| Capas visuales puras sin texto | `c-custom-code` (`textContent === ""`) | `z-index: 0; pointer-events: none` detrás del texto nativo |
