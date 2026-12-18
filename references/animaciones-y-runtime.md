# Animaciones, hidratación lazy y runtime universal (`engine/runtime/gt_runtime.js`)

## Principios de diseño
1. **Reposo CSS = estado final 100 % visible:** el editor visual de GHL no ejecuta JavaScript de página (`trackingCode` ni `c-custom-code`), por lo que el CSS base deja todos los textos, imágenes y tarjetas en `opacity: 1; transform: none`. Nada queda oculto si JS tarda o falla.
2. **Aislamiento inmediato del editor:** la primera línea de `gt_runtime.js` verifica `document.getElementById('previewer') || /page-builder|\/builder\//i.test(location.href)` y retorna sin mutar el DOM del editor.
3. **Cero monkey-patching global:** a diferencia de `isla.js` (v1), v2 **no sobrescribe** `parentElement`, `getBoundingClientRect` ni `IntersectionObserver`. Tampoco utiliza `ScrollTrigger` con `pin: true` sobre nodos nativos (porque reparenta el nodo en un espaciador y choca con la hidratación de Vue/Nuxt); en su lugar usa `position: sticky` + scrub.
4. **Enlace exclusivo por `customClass` externa:** ningún comportamiento depende de clases internas de TipTap ni guarda copias del texto fuente.
5. **Hidratación lazy idempotente:** GHL hidrata secciones de forma perezosa y puede reemplazar una vez hijos inyectados por JS, pero conserva clases en nodos existentes. `gt_runtime.js` registra cada nodo montado en un `WeakMap` y usa un `MutationObserver` acotado + listener `hydrationDone` para remontar idempotentemente tras hidratar.

## Módulos integrados (`gt-runtime-v2`)
- **`.gt-reveal`:** revelado progresivo por `IntersectionObserver` solo para nodos debajo del pliegue inicial, con fail-safe temporal (`3500 ms`) y apagado automático en `prefers-reduced-motion: reduce`.
- **`.gt-counter`:** parsea prefijo, número, separador de miles, decimales y sufijo directamente desde el **`textContent` vivo del DOM**. Si el cliente edita `$12.500+` a `$19.800+` en GHL, el contador anima hasta `19.800` automáticamente; si lo cambia por texto no numérico, se muestra tal cual sin fallar.
- **`.gt-faq-item`:** mejora progresiva sobre el par canónico (`c-sub-heading.gt-faq-q` + `c-paragraph.gt-faq-a`). Inserta un `<button type="button" class="gt-faq-trigger">` **dentro** del encabezado `<hN>` (preservando intacto el rol ARIA `heading` en lectores de pantalla), gestiona `aria-expanded`, `aria-controls` y teclado (`Enter`/`Space`), mientras en el editor todas las respuestas se ven abiertas y editables con 1 clic.
- **`.gt-header` / `.gt-nav-links`:** menú móvil progresivo que alterna clases sobre la **misma fila nativa** de botones (cero textos duplicados), con cierre por `Escape`, cierre al tocar ancla y retorno de foco al disparador. En el lienzo `390px` sin JS los enlaces quedan visibles y editables.
- **Capas visuales puras (`c-custom-code.gt-deco-panel` / Canvas / WebGL):** se colocan con `z-index: 0; pointer-events: none` y `textContent` vacío, detrás del texto nativo editable (`z-index: 2`).
