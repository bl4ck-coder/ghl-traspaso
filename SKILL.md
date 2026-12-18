---
name: gohighlevel-pages
description: "Pasa páginas a GoHighLevel 100 % editables sin romper."
version: 2.1.0
license: MIT
---

# `ghl-traspaso` v2.1 — Páginas en GoHighLevel 100 % editables, fieles y estables

Convierte cualquier página web (vibe-codeada con IA, HTML/CSS/JS, Tailwind o React/Vite estático) —o diseña una desde cero— hacia **GoHighLevel Sites y Funnels** (incluyendo marcas blancas como Bizur AI) cumpliendo tres garantías no negociables:
1. **100 % editabilidad nativa separada:** todos los textos visibles fuera de controles `<form>` viven en bloques nativos individuales y canónicos para TipTap (`canon(html, kind) === html`), sin `fz-atomo`, sin bloques multi-párrafo ni texto atrapado en Custom HTML.
2. **Fidelidad visual real y componentes independientes:** imágenes (logos, avatares circulares, fotos con radio/sombra), SVGs con `fill`/`stroke` horneados, badges con ícono, CTAs transparentes vs rellenos/gradientes, barras de navegación flotantes, grillas proporcionales (2–5 cols) y filas horizontales ícono+texto se preservan como bloques nativos editables y movibles.
3. **Cero rotura al editar/guardar y manejo dual de animaciones:** reemplazar texto (`Ctrl+A`), alargar párrafos (`2×`/`4×`), guardar en el editor visual y reabrir **nunca** rompe el layout en escritorio (`1440`/`1900`), iPad (`810px`) ni iPhone (`390px`); y las animaciones incompatibles con el editor (`<canvas>`, WebGL, `ScrollTrigger.pin`) se reconocen de antemano y se entregan como posters limpios editables (`c-image` / `bgImage`) en `#previewer`.

## Cuándo usar esta skill
- Traspasar **cualquier página ya construida o vibe-codeada** a GHL/Bizur AI (**Modo A**).
- Construir una página **desde cero ya en forma nativa GHL** (**Modo B**).
- Auditar o reparar borradores existentes de GHL que se desarman al editar textos o al pulsar Guardar.

## Reglas permanentes de seguridad y permisos
1. **Nunca publicar ni tocar producción sin orden aparte.** El cliente de transporte (`engine/transport/ghl_client.mjs`) **no contiene ningún método de publicación** y trabaja únicamente con `pageType: "draft"`.
2. **Autorización explícita de ToS por proyecto.** Usar la API interna del editor contraviene las cláusulas de automatización/ingeniería inversa de GHL (ver `references/api-interna-y-sesion.md`). Antes de escribir un borrador nuevo, pedir OK explícito al dueño de la cuenta y registrar `.tos-accepted.json` **fuera del repositorio** (gitignored).
3. **Preflight obligatorio antes de escribir:** verificar dominio de marca blanca, `locationId`, `funnelId`, `pageId` fuera de la lista de denegación dura, editor cerrado sobre esa página y backup previo **fuera del repositorio**.
4. **Cero secretos o IDs reales en el repo ni en informes compartibles:** el token de Firebase vive solo en memoria del navegador (nunca se imprime ni guarda); `tools/chequear_repo.py` bloquea tokens, rutas personales, URLs firmadas e IDs reales de 20 caracteres.

## Flujo de trabajo (Modo A y Modo B)

### Modo A — Traspasar cualquier página vibe-codeada
1. **Extracción aislada → IR + clasificación de efectos (`engine/extract/extract_html.mjs`):** abre la página fuente en Chromium headless con **perfil completamente aislado** (sin cookies de GHL), extrae estilos computados completos (superficies, gradientes, sombras, glass, proporciones de columnas, filas media+texto, micro-tipografía), hornea colores computados en SVGs, separa overlays decorativos `position: absolute` del flujo de columnas, clasifica animaciones en 4 niveles (`effectsManifest`) y **captura automáticamente posters PNG limpios sin texto** en `<out>/posters/stage-N.png` para escenas Nivel 4 (`<canvas>`, WebGL, Lottie, `<video>`).
2. **Activos y posters a Media Library:** si hay imágenes locales o `certificate.posterAssetsNeeded`, subirlos a Media Storage de GHL (`#file-upload-input` y consultar `/medias/files?altId=<loc>&altType=location&type=file`) y pasar el mapa en `--assets`.
3. **Compilación determinista 100 % TipTap-canónica (`engine/compile/compile_ir.mjs`):**
   - `<h1>` único → `c-heading`.
   - `<h2>`–`<h6>` → `c-sub-heading` (mantiene selector `ToolbarHeadingPicker` H1–H6 y ante `Ctrl+A` vuelve a `<h2>`, nunca crea `<h1>` duplicado).
   - Párrafos, badges, eyebrows, KPIs, precios, notas editoriales dentro de `<form>` → `c-paragraph` individuales.
   - Listas simples → `c-bullet-list` con `id` obligatorio en camelCase `bulletList-<hash>` y color de viñeta preservado.
   - CTAs, navegación, footers y etiquetas CTA de tarjetas clickeables (`<a>`) → `c-button` (`transparent` permanece transparente, gradientes/sombras/radios y `subText`/íconos preservados).
   - SVGs inline → `c-svg` (`svgCode` saneado con `fill`/`stroke` horneados); imágenes y posters Nivel 4 protagonistas → `c-image` (dimensiones exactas, avatares circulares `object-fit: cover`); shaders/canvas de fondo → `section.metaData.extra.bgImage`.
   - FAQs → **par canónico editable** (`c-column.gt-faq-item` → `c-sub-heading` + `c-paragraph`) con acordeón ARIA progresivo en preview y respuestas abiertas/editables en el lienzo del editor (opcional `--faq-mode native` para `c-faq`).
   - Overlays decorativos `position: absolute` sin texto y paneles CSS animados puros → `c-custom-code` con `textContent` vacío (`.gt-bg-stage` detrás del contenido editable, `pointer-events: none`; para que un gráfico animado también sea WYSIWYG dentro del editor, usar `c-svg` o `c-image`).
   - Comando único:
     ```bash
     node engine/cli.mjs compile <entrada.html> --out <carpeta-salida> [--root <carpeta-sitio>] [--assets manifiesto.json] [--slugs rutas.json] [--base borrador.json]
     ```
4. **Puertas offline bloqueantes (`O1`–`O5`, `engine/verify/gate_offline.mjs`):**
   - `O1` Integridad de árbol y contrato vivo de Guardar (`catalog/bundle.lock.json`, `settings.settings.typography.{fonts,colors}`, `background.backgroundColor`, `section.general.rootVars` objeto, `col.extra.bgImage`, `inlineColors: []`, `nodeId` solo en hojas).
   - `O2` Censo directo e inverso de textos editables (`100 %` de textos fuera de controles `<form>`, `0` texto en `c-custom-code`, SVGs saneados, reporte explícito de escenas Nivel 4).
   - `O3` **TipTap/ProseMirror real en memoria** (`engine/tiptap/canon.mjs`): `canon(html, kind) === html` en el 100 % de los textos + simulación destructiva (`Ctrl+A`, 2×, 4×, palabra de 80 chars, emojis → 0 `<h1>` no solicitados).
   - `O4` Independencia CSS por AST (`0` selectores al interior de TipTap, `0` `@media (min-width)` de ancho, espejo 1:1 `@media (max-width)` / `@container gt-canvas`, `vw→cqw` respetando `vh`/`dvh`).
   - `O5` Proyección offline de Builder Save Drift (`borderRadius`, `fontsToLoad`, `colors`).
5. **Subida a borrador, auditoría visual lado a lado y certificación en vivo (`L0`–`L5`):** subir a borrador vía transporte seguro, inspeccionar visualmente capturas lado a lado (**original vs preview público vs lienzo vivo `#previewer`**) verificando textos, imágenes, botones, proporciones y posters Nivel 4; ejecutar **Guardar real** sin errores ni spinner; editar bloques reales por teclado + recargar y verificar persistencia + reflow limpio en Desktop, iPad (`810px`) e iPhone (`390px`).

### Modo B — Construir desde cero en forma GHL
1. Seguir `references/forma-ghl.md` y validar la fuente con `python scripts/revisar_forma_ghl.py pagina.html [estilos.css ...]`.
2. Compilar con el mismo `engine/cli.mjs compile` (opcional `--faq-mode native`) y ejecutar las mismas puertas `O1`–`O5` y `L0`–`L5`.

## Verificación del repositorio
```bash
python scripts/check.py
bash tools/probar_chequear_repo.sh
```

## Referencias técnicas
- [Arquitectura v2 e IR canónica](references/arquitectura-v2.md)
- [Catálogo nativo GHL y contrato de presencia](references/catalogo-nativo-ghl.md)
- [Contrato TipTap, estilos nativos y cero Save Drift](references/contrato-tiptap-y-estilos.md)
- [Animaciones, hidratación lazy y runtime universal](references/animaciones-y-runtime.md)
- [API interna, sesión Chrome flexible y límites ToS](references/api-interna-y-sesion.md)
- [Puertas de verificación offline y en vivo](references/verificacion-y-puertas.md)
- [Forma GHL para Modo B (construcción desde cero)](references/forma-ghl.md)
- [Relevamiento de repos públicos de GHL](references/community-repos.md)
