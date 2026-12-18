---
name: gohighlevel-pages
description: "Pasa páginas a GoHighLevel 100 % editables sin romper."
version: 2.0.0
license: MIT
---

# `ghl-traspaso` v2 — Páginas en GoHighLevel 100 % editables y estables

Convierte cualquier página web (vibe-codeada con IA, HTML/CSS/JS, Tailwind o React/Vite estático) —o diseña una desde cero— hacia **GoHighLevel Sites y Funnels** (incluyendo marcas blancas como Bizur AI) cumpliendo dos garantías no negociables:
1. **100 % editabilidad nativa:** todos los textos visibles viven en campos nativos canónicos para TipTap (`canon(html, kind) === html`), sin `fz-atomo` ni texto atrapado en Custom HTML.
2. **Cero rotura al editar y guardar:** reemplazar texto (`Ctrl+A`), alargar párrafos (`2×`/`4×`), guardar en el editor visual y reabrir **nunca** borra íconos/enlaces/clases ni desordena columnas o tarjetas vecinas en escritorio (`1900`/`1440`), iPad (`810px`) ni iPhone (`390px`).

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
1. **Extracción aislada → IR (`engine/extract/extract_html.mjs`):** abre la página fuente en Chromium headless con **perfil completamente aislado** (sin cookies de GHL), extrae estilos computados, fuentes, `@keyframes`, censo exhaustivo de textos y estructura semántica a `ir.v2.json`.
2. **Compilación determinista 100 % TipTap-canónica (`engine/compile/compile_ir.mjs`):**
   - `<h1>` único → `c-heading`.
   - `<h2>`–`<h6>` → `c-sub-heading` (mantiene selector `ToolbarHeadingPicker` H1–H6 y ante `Ctrl+A` vuelve a `<h2>`, nunca crea `<h1>` duplicado).
   - Párrafos, badges, eyebrows, KPIs, precios → `c-paragraph`.
   - Listas simples → `c-bullet-list` con `id` obligatorio en camelCase `bulletList-<hash>` y HTML `<ul><li><p>…</p></li></ul>`.
   - CTAs, navegación, footers y enlaces solitarios → `c-button` (`text`, `subText`, íconos SVG inline, `action` separada del texto).
   - SVGs inline → `c-svg` (`svgCode` saneado); imágenes → `c-image` (subidas a Media Library vía `--assets`).
   - FAQs → **par canónico editable** (`c-column.gt-faq-item` → `c-sub-heading` + `c-paragraph`) con acordeón ARIA progresivo en preview y respuestas abiertas/editables en el lienzo del editor (opcional `--faq-mode native` para `c-faq`).
   - Prosa editorial mixta → `c-rich-text` (único lugar donde se admiten enlaces `<a>` a mitad de oración, registrados en el libro de enlaces del certificado).
   - Capas animadas puras sin texto (Canvas/WebGL/paneles decorativos) → `c-custom-code` con `textContent` vacío, detrás del contenido editable (`pointer-events: none`).
   - Comando único:
     ```bash
     node engine/cli.mjs compile <entrada.html> --out <carpeta-salida> [--root <carpeta-sitio>] [--assets manifiesto.json] [--slugs rutas.json] [--base borrador.json]
     ```
3. **Puertas offline bloqueantes (`O1`–`O5`, `engine/verify/gate_offline.mjs`):**
   - `O1` Integridad de árbol y presencia completa contra `catalog/bundle.lock.json` (`fontsToLoad`, `colors`, `settings.background`, `col.extra.bgImage`, `inlineColors: []`, `nodeId` solo en hojas).
   - `O2` Censo directo e inverso de textos editables (`0` texto en `c-custom-code`, SVGs saneados, incidencias explícitas `needs-adapter`/`incompatible`).
   - `O3` **TipTap/ProseMirror real en memoria** (`engine/tiptap/canon.mjs`): `canon(html, kind) === html` en el 100 % de los textos + simulación destructiva (`Ctrl+A`, 2×, 4×, palabra de 80 chars, emojis → 0 `<h1>` no solicitados).
   - `O4` Independencia CSS por AST (`0` selectores al interior de TipTap, `0` `@media (min-width)` de ancho, espejo 1:1 `@media (max-width)` / `@container gt-canvas`, `vw→cqw` respetando `vh`/`dvh`).
   - `O5` Proyección offline de Builder Save Drift (`borderRadius`, `fontsToLoad`, `colors`).
4. **Subida a borrador y certificación en vivo (`L0`–`L5`):** subir a borrador vía transporte seguro, verificar preview HTTP 200 + fuentes pintadas + editor sin spinner, ejecutar **doble Guardar `P0→P1→P2`**, probar el panel nativo de estilos, editar arquetipos reales por teclado (incluidos iPad `810px` e iPhone `390px`) + Guardar + reabrir, y auditar reflow geométrico y animaciones.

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
