# Contrato TipTap, estilos nativos y cero Save Drift

## 1. Esquema real de TipTap en el editor (`engine/tiptap/canon.mjs`)
Extraído de `createEditorConfig` (`index.efd2ab4b.js`, verificado `2026-12-18`):
- GHL monta `TextEditor` con `editorType = "simple"` (**sin extensión `TextAlign`**): cualquier `style="text-align:..."` inline se borra al editar; la alineación va siempre en `styles.textAlign`.
- `component = tagName` para `c-heading` y `c-sub-heading`, y `component = element.id` para el resto (`c-paragraph`, `c-bullet-list`, `c-rich-text`).
- `SubHeadingNode` (`c-sub-heading`) extiende `Heading` con `level: { default: 2, rendered: false }`, por lo que expone `ToolbarHeadingPicker` (`H1`–`H6`) y al vaciar/reescribir vuelve siempre a `<h2>` (nunca `<h1>` ni `<p>`).
- Todo tag estructural (`div`, `svg`, `img` sin `data-graphic`, `nav`, `details`, `summary`, `small`, `input`, `table`, `button`) y todo atributo `class` (salvo `ul.list-disc`), `id`, `aria-*` o `data-*` (salvo `data-graphic`/`data-dtr-token`) es eliminado por TipTap al primer toque.
- Invariante obligatoria (`O3`): **100 % de los textos editables deben ser punto fijo (`canon(html, component) === html`)** antes de subirse.

## 2. Reparto de estilos («Panel vivo» + cero Save Drift)
- **Propiedades nativas primero:** colores registrados en `general.general.colors` (`var(--gt-c-*)`), fuentes Google en `settings.settings.typography.fonts.{headlineFont,contentFont}` + `general.general.fontsToLoad`, fuentes propias vía `/funnels/custom-fonts` (`customhl-<id>-<name>` en `general.general.customFonts`), tamaños (`desktopFontSize`/`mobileFontSize`), `fontWeight`, `textAlign`, `borderRadius` y fondos base viven en los campos del nodo.
- **No pelear contra el panel lateral:** `pageStyles` no usa `!important` sobre propiedades editables de color/tipografía; fallbacks tipográficos y el adaptador de `subText` de `c-button` usan `:where(...)` (especificidad cero) para que cualquier cambio del usuario en el editor gane siempre.
- **`section.general.sectionStyles`:** el editor lo descarta y recompila desde los nodos en cada Guardar. `engine/compile/css_emit.mjs` lo precompila determinísticamente solo desde campos nativos para evitar drift entre preview pre-Guardar y post-Guardar.

## 3. Responsive real en Editor y Preview (`DEVICE_WIDTH_CONFIG`)
- Cortes nativos verificados en `index.efd2ab4b.js`: móvil `320–767px` (default `390px`), tablet `768–1024px` (default `810px`), escritorio `≥1025px`.
- El iframe del editor mantiene `innerWidth: 1920` en los 3 presets y solo cambia el ancho de `#previewer`.
- **Prohibido `@media (min-width: ...)` de ancho en la salida (`O4`):** una regla `min-width` aplicaría siempre dentro del lienzo móvil `390px`. Todas las reglas de ancho se emiten escritorio-base con un único emisor de pares `@media (max-width: Npx)` + `@container gt-canvas (max-width: Npx)` (`#previewer { container: gt-canvas / inline-size }`).
- La conversión `vw → cqw` se realiza mediante AST (`css-tree`), dejando `vh` y `dvh` intactas.

## 4. Las 8 Leyes Geométricas Anti-Rotura al editar textos
1. Cero `height` fija en ancestros de texto (`height: auto`; usar `min-height` si corresponde).
2. Cero `max-height`, `overflow: hidden`, `line-clamp` o `aspect-ratio` recortando texto editable.
3. Cero `position: absolute` para texto de flujo (capas visuales van detrás con `pointer-events: none`).
4. Prohibido `white-space: nowrap` en etiquetas editables.
5. Pistas `minmax(0, 1fr)` + `min-width: 0` + **`overflow-wrap: anywhere`** (evita expansión intrínseca `min-content` ante palabras largas sin espacios).
6. Grillas en `.c-row.gt-grid > .inner` con `align-items: stretch`; cada card `.c-column.gt-card > .inner` en columna flex (`height: 100%`) y `margin-top: auto` en el CTA inferior.
7. Neutralización acotada en `#previewer` solo de `div.ui.ui-row` dentro de filas grid/flex (`position: absolute !important`), sin alterar globalmente los controles `.ui` del editor.
8. Cero márgenes negativos que puedan solapar bloques hermanos al crecer un texto.
