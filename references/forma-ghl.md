# Forma GHL — Modo B (construcción nativa desde cero)

Usar esta guía cuando se diseña una página desde cero pensando directamente en GoHighLevel Sites/Funnels, para que pase 1:1 por `engine/cli.mjs compile` con fidelidad máxima y 100 % de editabilidad nativa.

Validar la fuente HTML/CSS antes de compilar con:
```bash
python scripts/revisar_forma_ghl.py PAGINA.html [estilos.css ...]
```

## Mapeo recomendado de origen → elemento GHL
| Pieza en HTML fuente | Elemento GHL en v2 | Dónde vive su estilo |
|---|---|---|
| `<section>` | `c-section` | Campos nativos + clase externa `.gt-*` |
| Grilla o fila de tarjetas | `c-row` + `c-column` por tarjeta | `.gt-grid > .inner` (`minmax(0, 1fr)`, `align-items: stretch`) |
| `<h1>` único | `c-heading` | `typography: var(--headlinefont)`, `desktopFontSize`/`mobileFontSize` |
| `<h2>`–`<h6>` | `c-sub-heading` | `typography: var(--headlinefont)`, selector H1–H6 disponible sin riesgo de `<h1>` extra |
| `<p>`, badges, KPIs, citas | `c-paragraph` | Caja/borde/fondo en el nodo o contenedor externo |
| `<a>` botón / CTA / link de nav | `c-button` | `text`, `subText`, `iconStart`/`iconEnd` SVG y `action` separados |
| `<img>` | `c-image` | Subida a Media Library (`--assets manifiesto.json`) |
| `<svg>` ícono/logo | `c-svg` | `svgCode` inline saneado |
| `<ul>` / `<ol>` simple | `c-bullet-list` (`bulletList-*`) | `<ul><li><p>…</p></li></ul>` |
| FAQ `<details>` | Par canónico (`c-sub-heading` + `c-paragraph`) o `--faq-mode native` (`c-faq`) | Abierto y editable en el lienzo; acordeón ARIA en preview |
| `<form>` | `c-form` conectado (`--base`) | Reutiliza `formId` existente en la subcuenta |
| Fondo animado / Canvas sin texto | `c-custom-code` (`textContent === ""`) | `z-index: 0; pointer-events: none` detrás del contenido nativo |

## Reglas clave (R1–R12)
- **R1 · Cero markup estructural dentro de texto:** sin `class`, `id`, `data-*`, `<svg>`, `<img>` ni `<div>` dentro de títulos o párrafos.
- **R2 · Ganchos de animación solo en contenedores/elementos externos** (`customClass`), nunca dentro del HTML editable.
- **R3 · Anclas locales (`#seccion`)** se resuelven a `scroll-to-element` sobre el `section-<slug>` nativo.
- **R4 · Sin alturas fijas ni `position: absolute` en bloques con texto:** las tarjetas crecen verticalmente con `height: auto`, `min-width: 0` y `overflow-wrap: anywhere`.
- **R5 · Tres bandas nativas (`≤767`, `768–1024`, `≥1025`):** usar escritorio-base con `max-width` (nunca `@media (min-width)` de ancho en `pageStyles`).
- **R6 · Etiquetas sin par nativo (`<table>`, `<details>`, `<blockquote>`):** el compilador v2 las descompone en filas/columnas/párrafos nativos canónicos.
- **R7 · Imágenes con `alt` y sin `loading="lazy"`** si bloquean capturas en reposo.
- **R8 · Exactamente un `<h1>` por página**, sin saltos rotos de jerarquía.
- **R9 · Estilar por clases externas reutilizables**, no por IDs internos efímeros.
- **R10 · Falla segura sin JS:** nada inicia en `opacity: 0` en el CSS base (el lienzo del editor no ejecuta JS).
- **R11 · Cero texto editorial horneado en imágenes de fondo o Canvas.**
- **R12 · Scripts de animación** van en `trackingCode.footerCode` sin depender de `DOMContentLoaded` y respetando `prefers-reduced-motion: reduce`.
