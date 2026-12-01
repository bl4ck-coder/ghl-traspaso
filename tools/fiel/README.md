# tools/fiel · ruta FIEL (página idéntica a la fuente en GHL, preview y editor)

Herramientas de la ruta FIEL de la skill (`references/compilador-fiel.md`, `references/parallel-migration.md`). Convierten una página fuente HTML/CSS/JS en un borrador **nativo** de GHL (secciones, filas, columnas, titulares y textos editables), portando el CSS, los scripts y las animaciones de la fuente tal cual, y miden el resultado contra la fuente.

> Usan la API interna del editor y un navegador automatizado: **van contra los términos de GHL** (ver el README de la raíz). Solo con el OK explícito del dueño de la cuenta. Nunca publican.

## Forma de la carpeta
`tools/fiel/` es una **raíz de trabajo**: todos los comandos se corren desde acá (`cd tools/fiel`), igual que en el caso original. Las rutas internas (`fiel/compilar/…`, `comun/…`) son relativas a esta carpeta.

| carpeta | qué hace | dueño en el lote |
|---|---|---|
| `fiel/compilar/` | `compilar.py` (fuente → pageData + CSS de preview), `compilar_r3.py` (envoltorio con los arreglos de rondas 3–4 por bandera), `lienzo.py` + `atomos.py` (CSS del lienzo del editor), `pasar.sh` (ciclo seguro de una página), `repaso.sh`, `orq.sh`/`orq_medir.sh` (probar en la página de prueba), `idioma.cjs` (idioma de la página por el panel SEO), `isla_ok.py`, sondas (`sonda.py`, `reglas.py`, `pseudo.py`, `corte.py`, `hijos.py`, `lineas.py`, `envoltorios.py`, `inv_atomos.py`, `ver.py`) | COMPILADOR |
| `fiel/runtime/` | `isla.js` (runtime de movimiento que corre los scripts de la fuente dentro de GHL), `armar.py` (arma `runtime-<pagina>.json` por página), `insertar.py` (lo mete en el pageData), `fase.py` (mide en la fuente el decimal del borde de cada bloque, `fase-<pagina>.json`, para que la isla corrija la fase subpíxel en bloques con widget) | MOVIMIENTO |
| `fiel/verificar/` | `fiel.py` (puertas P1–P5 y P8 contra la preview), `fiel_editor.cjs` + `fiel_editor_juicio.py` (P6/P7 en el editor real), `editor_rasgos.cjs` + `rasgos.js` + `p6_plano.py` (P6-plano D23/D25: textos, imágenes y cards del lienzo iguales a la preview en reposo; solo lectura), `scroll.js` (P6-scroll D26) | VERIFICADOR |
| `fiel/movimiento/` | `muestrear.py` (P4: misma secuencia de scroll/hover/teclado en fuente y preview), `muestrear_r4.py` (versión final de ronda 5: suma hover, foco con `focusVisible`, WebGL por capturas y espera solo animaciones finitas; `MU_PUERTO` para el puerto de la fuente y `MU_REINTENTOS=0` cuando B tiene que fallar), `inventario.py` (efectos de la fuente), `nativo4.sh` + `guardar_orq.sh` (runtime probado en compilado nativo, en la página de prueba) | MOVIMIENTO |
| `fiel/lienzo/` | `ciclo.sh` (compilar con lienzo → guardar en prueba → medir el lienzo → juicio P6a), `editor.cjs`, `medir.js`, `estados.py`, `diag.py`, `quien.js`, `no_preview.py`, `sonda-tiptap.js`, `sonda-esquema.js` + `sonda-parse.js` (esquema real de TipTap y su parser, solo lectura), `compilar_a.py`, `p6scroll-recorrido.js` + `p6scroll_juicio.py` (scroll fantasma juzgado contra la preview en reposo), `atomos.A11.py` / `atomos.A15.py` (versiones congeladas de los átomos) | LIENZO |
| `fiel/activos/` | `inventario.py`, `cruce.py`, `manifiesto.py`, `fuentes.py`: inventario de imágenes/fuentes/videos y mapa a la biblioteca de medios (`references/activos-ghl.md`) | ACTIVOS |
| `fiel/coordinacion/` | `ciclo.py`: junta lo nuevo de los archivos compartidos y de los logs de cada rol (solo lectura) | COORDINADOR |
| `comun/` | `api.cjs` (leer/guardar el pageData de un borrador por la API interna; se niega si hay un editor abierto o si la página está protegida), `cdp.cjs`, `bloques.py`, `arreglar.py`, `caso.py`/`caso.cjs` (datos del caso) | todos |

## Datos del caso (no van al repo)
Nada del cliente está en el código. Se pone en la raíz de trabajo (todo en `.gitignore`):

| archivo | qué es | de dónde sale |
|---|---|---|
| `paginas.json` | ids de la subcuenta, del sitio, de las páginas y de la página de prueba; dominio; formularios | copiá `paginas.ejemplo.json` y completalo con el inventario de la subcuenta |
| `fuentes.json` | `[{file, slug}]`: archivo fuente → slug en GHL (para traducir enlaces internos) | lo armás al planear el sitio |
| `activos.json`, `fiel/activos/MANIFIESTO.json` | ruta local de cada activo → URL en la biblioteca de medios de GHL | `fiel/activos/` (`references/activos-ghl.md`) |
| `comun/plantillas.json`, `fiel/compilar/moldes.json` | elementos reales de GHL tomados de un borrador propio (moldes de sección/fila/columna/texto) | leer un borrador con `node comun/api.cjs leer <pageId>` y extraer los elementos |
| `fiel/runtime/runtime-<pagina>.json`, `fase-<pagina>.json` | runtime armado por página y fase subpíxel de la fuente | `python fiel/runtime/fase.py todas` y después `python fiel/runtime/armar.py todas` |

Variables de entorno (todas con valor por defecto, ver `comun/caso.py`):

| variable | por defecto | para qué |
|---|---|---|
| `FIEL_SITIO` | carpeta padre de `tools/fiel` | carpeta del sitio fuente (se sirve con `http.server` para medir) |
| `FIEL_PAGINAS` | `paginas.json` en la raíz de trabajo | otro json de caso |
| `FIEL_SCRATCH` | `<tmp>/fiel` | temporales y logs (`comp/`, `mov/`, `lienzo/`). Si tu carpeta temporal se poda sola, copiá a la carpeta del caso el log y el resumen de cada corrida que cites |
| `FIEL_ORQ`, `FIEL_ORQ_LIENZO` | `orq`, `orq_lienzo` del json | página de prueba donde se guarda sin tocar las reales |
| `GHL_APP`, `GHL_LOCATION_ID`, `GHL_SITE_ID` | `app`, `location_id`, `site_id` del json | dominio de la app (marca blanca), subcuenta y sitio |
| `CDP_URL` | `http://127.0.0.1:9333` | Chromium con la sesión de GHL |
| `TAB_NAME` | uno por rol | nombre de la pestaña propia de cada rol |
| `FV_PUERTO` | 18912 | puerto del servidor local del verificador (uno distinto por rol) |

## Flujo (una página)
Requisitos: Python 3.11+, `uv`, Node 22+ (usa `fetch` y `WebSocket` nativos), Chromium con la sesión de GHL en `CDP_URL`.

1. **Compilar** (no toca GHL):
   `PYTHONUTF8=1 uv run -q --with tinycss2 --with beautifulsoup4 python fiel/compilar/compilar.py <pagina> --base <snapshot.json> [--salida DIR] [--sin-runtime]`
   → `<pagina>.json` (para guardar), `.css`, `.informe.json`. Dos corridas dan el mismo JSON byte a byte.
2. **Guardar por API, con todo el ciclo seguro**: `bash fiel/compilar/pasar.sh <pagina>` (lock `fiel/locks/<pageId>.lock` → leer el borrador fresco → respaldo → compilar ×2 e idempotencia → guardar → releer con espera y comparar → soltar el lock). Códigos: 2 lock ajeno, 3 no pudo leer, 4 error del compilador, 5 no idempotente, 6 guardado ≠ 201, 7 relectura distinta. Por defecto usa `compilar_r3.py` (`COMP=` para otro).
   Para probar un cambio sin tocar las páginas reales: `bash fiel/compilar/orq.sh <pagina> [compilador]` guarda en la página de prueba.
3. **Isla / runtime de movimiento**: `python fiel/runtime/armar.py <pagina>|todas` arma `runtime-<pagina>.json`; el compilador lo inserta solo en el paso 1. Después de guardar: `python fiel/compilar/isla_ok.py todas` confirma que la isla guardada es byte a byte la del archivo.
4. **Verificar P1–P5 y P8 en la preview** (solo lectura):
   `uv run -q --with playwright --with pillow --with numpy python fiel/verificar/fiel.py <pagina|todas> [--anchos 1920,768,390] [--salida DIR] [--ghl <pageId de prueba>]`
   P1 píxel por bloque · P2 cajas y líneas de texto · P3 contraste en píxeles · P4 movimiento (lo da `fiel/movimiento/muestrear.py`) · P5 interacción (anclas, enlaces, menú, acordeones) · P8 higiene (consola, hosts viejos, SEO, H1/H2). Antes de creerle, probalo contra verdad conocida: `fiel.py <pagina> --contra fuente` tiene que pasar y `--mutar corrido,fondo,anim,enlace,texto,contraste,higiene` tiene que fallar en cada mutación.
5. **Lienzo del editor, P6/P7**: `bash fiel/lienzo/ciclo.sh <pagina> <etiqueta> [--p7] [--fresco]` (compila con el CSS del lienzo, guarda en la página de prueba del lienzo, mide desktop/tablet/mobile en el editor real y corre el juicio P6a; `--p7` guarda desde el editor sin cambios y compara el pageData). En un borrador real: `node fiel/verificar/fiel_editor.cjs <pagina> <salida>` + `fiel_editor_juicio.py`. `python fiel/lienzo/no_preview.py <salida.css>` prueba que el CSS del lienzo no toca la preview.

Una página es «fiel» solo cuando pasan P1–P8 en los tres anchos, en el borrador real, medido por alguien que no la construyó (`references/parallel-migration.md`, «Acceptance gates»).

## Versiones
- `fiel/compilar/atomos.py` es la versión **A7d** de los átomos del lienzo (la que está en los borradores desde C14; en el caso original vivía congelada como `fiel/lienzo/atomos.L05-A7d.py` mientras LIENZO seguía editando la suya). Para probar otra sin tocar esta: `ATOMOS_ARCHIVO=<ruta> bash fiel/compilar/pasar.sh <pagina>`.
- `compilar.py` es la v2 (C12: `compilar_r3.py` quedó como atajo que importa sin parchear) con el gancho de átomos de LIENZO (`atomos.enganchar`), `ATOMOS_PY` = páginas con átomos, `PIEZAS=1`.
- `fiel/lienzo/atomos.A11.py` es la versión **A11** de los átomos (sha del original c705ae991540): la que tienen tensiómetro y las 4 gracias en sus borradores (C21/C24: P1/P2/P3/P5/P8 a 1920 y 390 en el borrador real; P6a = 0 en la ORQ del LIENZO, L09). Se usa con `ATOMOS_ARCHIVO=fiel/lienzo/atomos.A11.py bash fiel/compilar/pasar.sh <pagina>`; el resto de las páginas sigue en A7d hasta su turno.
- `fiel/lienzo/atomos.A15.py` (sha del original fac2b70a8c25) es la primera versión con una página **PASA ENTERA** (gracias-kit, V33: preview 3 anchos, P4, P6-editable, P7, P6-plano 0 y P6-scroll 0 en el borrador real). Se carga igual, con `ATOMOS_ARCHIVO`; si la preview da byte a byte igual a la versión anterior, se puede guardar sin turno de medición (ver `references/compilador-fiel.md`).
- `fiel/lienzo/atomos.A16.py` (sha del original 185071eb043e): círculo-botón con `font-size:0` y el ícono en `::after`. Con ella gracias-gestion, gracias-cuidadores y gracias-adaptación **PASA ENTERA** en sus borradores reales (V34).
- `fiel/lienzo/atomos.A17.py` (sha del original 3d88345ffea4) = A16 sin emular el `li` sin texto como `::before` del `ul`. Con ella tensiómetro, oxímetro y termómetro pasaron el cierre en sus borradores reales (V36, V37), pero la vara corregida de V38 los reabrió: faltaban los fondos que usan las variables inline de `<body>`. La preview da byte a byte igual que con A16 en las 11 páginas con átomos.
- `fiel/lienzo/atomos.A18.py` (sha del original e885696949e8) = A17 + las custom properties inline de `<html>/<body>` como `#previewer{--x:…}` (`A18_PAGINAS`, por defecto `reloj-sos`; `*` = todas). Cargada en las 4 fichas (C37, 09:58) con la preview byte a byte igual; reloj-sos con A18 PASA P6-plano en la página de prueba (rs-7). **Probada en GHL (V39, 11:24):** las 4 fichas PASA ENTERA en el borrador real (preview 3 anchos, P4 85/85, P6-scroll, P6-plano 0, editar/Guardar OK) con la vara V38 (`p6_plano.py` 88d2f250, `rasgos.js` f5165615, `muestrear_r4` e6d1d855). Pendiente A19: la capa de foto del héroe montada por JS no aparece en el editor (imagen que falta; decisión de Nacho).
- `compilar.py` trae **M10** prendido por defecto (C25): una regla de la fuente `body X` se reescribe como `div#preview-container X` para no perder la especificidad de tipo; 10 de 14 páginas compilan byte a byte igual que sin M10. Para apagarlo: `M10=0`.
- `fiel/runtime/isla.js` es la isla v6 (M08).
- `fiel/lienzo/atomos.A32.py` (sha del original b7d55b6aa908) es la última versión de los átomos del lienzo de la ronda 5 (A19 → A32: capa de foto que monta el JS como `::after`, `html[data-x]` evaluado contra la fuente, `@media (prefers-reduced-motion:reduce)` siempre en el lienzo, filas flex que GHL envuelve, `div.image-container`, `div.ui.ui-row` de GHL en filas grid, alto reservado del c-form). Cada versión nueva se chequeó sin GHL para que el lienzo de las páginas ya cerradas no cambie (`fiel/lienzo/chk_version2.sh`). Con estas versiones las **14 páginas del caso quedaron PASA ENTERA** en sus borradores reales (V40–V50, 30/11–01/12). Cada página quedó con la receta con la que se cerró, por ejemplo `ATOMOS_PY=<pagina> ATOMOS_ARCHIVO=fiel/lienzo/atomos.A32.py PIEZAS=1 A18_PAGINAS=* A19_PAGINAS=* FAQ_D=1` (home); `PIEZAS=0` solo en páginas sin piezas en línea, porque TipTap las funde con su párrafo.
- **Preguntas frecuentes, opción D** (`FAQ_D=1`, apagado por defecto = byte a byte como antes): `fiel/compilar/faq_d.py` + `faq-rearmar.js` (en la isla: rearma el acordeón si GHL guarda la pregunta aplanada, baja un H1 a H2, regenera el FAQPage del JSON-LD desde el DOM y no lo inventa si la fuente no lo tiene) + `faq_abiertas.py` (respuestas abiertas y clicables en el lienzo). Cargar con `fiel/compilar/cargar_faq.sh`, que exige que el JSON a guardar sea byte a byte el chequeado offline. Probado en GHL real y en las 9 páginas con preguntas.
- `compilar.py` trae además **C1** (`C1=1`, apagado por defecto): una regla de `tipo()` que deja editables los textos de una sección agrupada; en el caso solo cambió kit.
- Verificación del cierre (`fiel/verificar/cierre_d21.sh <pagina> <pageId>`, una página; `cierre_varias.sh` varias en un solo turno): suma la sonda de preguntas en el editor (`editor_faq.cjs` → `fiel/r5/editables/sonda_editor_faq.js`, juicio `resumen_sonda.py`: clic en la respuesta → editable y cursor adentro) y el control SEO `seo_faq.py <pageId> <salida.json> [pagina]` (un solo H1; FAQPage igual al texto visible, o ausente si la fuente no lo tiene). La vara `p6_plano.py` aprueba por ZONA las diferencias «solo en el editor» (preguntas abiertas D28, formularios D29/D30) y empareja los textos que TipTap parte en dos nodos.
- `fiel/movimiento/muestrear_r4.py` decide qué lienzo es WebGL por su contexto (`getContext('2d') === null`) y mide los 2D centrados en pantalla contando cambios seguidos (M20). `despertar.cjs` mantiene despierta la pestaña del editor al medir animaciones o hover.
- Sondas de solo lectura del lienzo real: `fiel/lienzo/sonda-seccion.js` (vuelca el DOM de una sección para armar una maqueta) y `sonda-reglas.js` (reglas CSS y grilla efectiva de un nodo y sus ancestros). `capas.py` mide en la fuente las capas que monta el JS. Turnos: `fiel/lienzo/turno2.sh` (+ `lanzar_turno2.sh`) compara `HASTA` como hora absoluta y cruza medianoche. `fiel/verificar/pestanas.cjs` deja una sola pestaña de lista en el navegador compartido (solo cierra URLs de lista).

## Qué cambiar para otro sitio
- `paginas.json`, `fuentes.json`, activos y moldes (tabla de arriba). Con eso compilar, guardar, verificar y lienzo funcionan igual.
- `fiel/movimiento/muestrear.py` e `inventario.py` muestrean las **familias de efectos del caso ADICIO** (`.revela`, `--hilo`, `[data-cuenta]`, capas de `detalles.js`…). Para otro sitio armá el inventario de efectos de esa fuente y agregá sus familias; el método (misma secuencia en fuente y preview, estados intermedios y finales, mutación por familia para probar el muestreador) no cambia.
- `compilar.py` traduce `a[data-pago][href="#"]` con la variable JS `var_pago` del json (en ADICIO era `ADICIO_PAGO`) y los formularios conectados por el comentario `<!-- GHL: formulario <formId> -->` de la fuente.
- `idioma.cjs` pone `es-ar` / «Argentina» por defecto: `node fiel/compilar/idioma.cjs <pagina> <código> <etiqueta>`.
- `fiel/coordinacion/ciclo.py` lee los roles de `fiel/coordinacion/roles.json` (`{"<id de delegación>": "ROL"}`) y los logs de `HERMES_DELEG_LIVE`.

## Procedencia
Copia limpia de las herramientas del caso ADICIO (rondas 1–5, noviembre 2026). Se cambiaron solo rutas, puertos e ids por `comun/caso.py`/`caso.cjs`; la compilación y el runtime dan el mismo resultado byte a byte que los originales (comprobado con `compilar.py`, `compilar_r3.py` y `armar.py` sobre dos páginas del caso).
