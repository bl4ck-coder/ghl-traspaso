"""LIENZO · ruta FIEL · CSS del lienzo del editor de GHL (P6/P7). Dueño: rol LIENZO (D4). El COMPILADOR solo lo llama.

Integración (una línea en compilar.css_pagina, al final):
    import lienzo; css += '\\n' + lienzo.css_lienzo(C, anim, log)

Qué genera (todo acotado a `#previewer`, que solo existe en el lienzo → la preview no cambia):
  · `#previewer{container:lienzo/inline-size}`; los presets del editor cambian el ancho de #previewer (1235/810/390)
    con el viewport siempre en 1920, así que cada `@media` de ancho de la fuente viaja como `@container lienzo (…)`.
  · unidades de viewport de la fuente (vw/vmin/vmax) → cqw/cqmin/cqmax: en el lienzo 1vw = 19,2 px siempre.
  · `:root`/`html` de la fuente → `#previewer` (sus variables heredan desde ahí, con cqw resuelto en el lienzo).
  · puentes del COMPILADOR re-emitidos con `#previewer` + puentes de la cadena del lienzo
    (texto: `.c<tipo>-<id>.<clases> > div > div.tiptap.ProseMirror > h*`; imagen: clase en `div.image-container`;
    `.ui.ui-element` y `<style>` del editor fuera de flujo; `container-type` de sección/fila/columna neutralizado).
  · el CSS de la fuente portado otra vez con prefijo `#previewer` (sin @keyframes/@font-face: ya están globales).
"""
import re
import sys

import tinycss2

PFX_L = '#previewer'
VERSION = 'L1'


def _K():
    for n in ('compilar', '__main__'):
        m = sys.modules.get(n)
        if m is not None and hasattr(m, 'reescribir_selector') and hasattr(m, 'decls_txt'):
            return m
    import compilar  # noqa
    return compilar


# ------------------------------------------------------------------ unidades
VW = {'vw': 'cqw', 'svw': 'cqw', 'lvw': 'cqw', 'dvw': 'cqw', 'vi': 'cqi', 'vmin': 'cqmin', 'vmax': 'cqmax'}


VH = {'vh', 'svh', 'lvh', 'dvh', 'vb'}


def unidades(texto):
    """vw→cqw; vh→calc(N*var(--fz-vh)) (por tokens; no toca strings ni url()).
    R5: el lienzo del editor no tiene un alto de ventana que signifique algo (72vh del héroe de las fichas daba 640
    en vez de 684): se usa el alto de la ventana con que se mide la fuente (950; 844 a 390), en --fz-vh."""
    if not re.search(r'\d(?:s|l|d)?v(?:w|i|h|b|min|max)\b', texto): return texto
    def walk(toks):
        for k, t in enumerate(toks):
            if t.type == 'dimension' and t.lower_unit in VW:
                t.unit = VW[t.lower_unit]; t.lower_unit = t.unit
                t.representation = t.representation  # el número queda igual
            elif t.type == 'dimension' and t.lower_unit in VH:
                toks[k] = tinycss2.parse_component_value_list(f'calc({t.representation} * var(--fz-vh,9.5px))')[0]
            elif t.type == 'function':
                walk(t.arguments)
            elif t.type in ('() block', '[] block', '{} block'):
                walk(t.content)
    toks = tinycss2.parse_component_value_list(texto)
    walk(toks)
    return tinycss2.serialize(toks)


# ------------------------------------------------------------------ media → container
def media_a_container(pre):
    """Prelude de @media → condición de @container, o None si depende de algo que no es el ancho."""
    p = re.sub(r'/\*.*?\*/', '', pre.lower()).strip()
    p = re.sub(r'^(only\s+)?(screen|all)\s+and\s+', '', p).strip()
    if p in ('screen', 'all', ''): return ''
    if re.search(r'prefers|hover|pointer|orientation|print|resolution|aspect|height|color|display-mode|scripting|forced', p):
        return None
    if ',' in p: return None
    p = re.sub(r'device-width', 'width', p)
    if not re.fullmatch(r'(\(\s*(?:(?:max|min)-width\s*:\s*[\d.]+(?:px|em|rem)|width\s*[<>]=?\s*[\d.]+(?:px|em|rem)|[\d.]+(?:px|em|rem)\s*[<>]=?\s*width(?:\s*[<>]=?\s*[\d.]+(?:px|em|rem))?)\s*\)\s*(?:and\s*)?)+', p):
        return None
    # em/rem en container queries se resuelven contra el font-size del contenedor; la fuente usa 16px → px
    p = re.sub(r'([\d.]+)r?em', lambda m: f'{float(m.group(1)) * 16:g}px', p)
    return p


# ------------------------------------------------------------------ selectores
RAIZ_L = '#previewer>.page-wrapper'   # html/:root/body de la fuente: dentro de @container no se puede estilar el contenedor


def selector_lienzo(s, K):
    s = s.strip()
    toks = K.tokens_selector(s)
    if not toks: return s
    c0 = toks[0][1]
    if K.es_html(c0) and re.search(r'\.js\b', c0):
        return None                       # el lienzo no corre JS: html.js nunca está
    if K.es_html(c0) and '.no-js' in c0:
        s = re.sub(r'^\S+\s*', '', s, count=1); toks = K.tokens_selector(s)
        if not toks: return RAIZ_L
    if len(toks) == 1 and K.es_html(toks[0][1]):
        return RAIZ_L
    if K.es_html(toks[0][1]):           # html .x → .x
        s = re.sub(r'^\S+\s*', '', s, count=1)
    if re.match(r'^body\b', s):
        return _cadena(K.reescribir_selector(s, RAIZ_L))
    return _cadena(K.reescribir_selector(s, PFX_L))


ATOMOS = False   # True cuando atomos.py da la forma de átomos y listas (lo pone fiel/lienzo/compilar_a.py o el COMPILADOR)
_TT = '.tiptap:not(:is(.fz-atomo,.fz-uno.fz-ul,.fz-uno.fz-ol)>div>.tiptap)'


def _cadena(sel):
    """Cadena de la preview → cadena del lienzo (texto dentro de div.tiptap).
    Con ATOMOS, las reglas de etiqueta genéricas (`p`, `li`, `a`…) no entran a átomos ni listas: ahí TipTap inventa
    `li>p` y `p` que la fuente no tiene, y atomos.py ya trasplanta las reglas nodo por nodo."""
    tt = _TT if ATOMOS else '.tiptap'
    sel = sel.replace('.text-output>div ', tt + ' ').replace('.text-output>div>', '.tiptap>')
    sel = sel.replace('.fz-uno>div>', '.fz-uno>div>.tiptap>')
    sel = sel.replace('.text-output ', '.tiptap ')
    return sel


# ------------------------------------------------------------------ portar
def portar_lienzo(css_txt, url_fn, anim, log, K):
    reglas = tinycss2.parse_stylesheet(css_txt, skip_comments=True, skip_whitespace=True)
    out = []
    for r in reglas:
        if r.type == 'qualified-rule':
            pre = tinycss2.serialize(r.prelude).strip()
            if re.match(r'^(from|to|\d)', pre): continue
            sels = []
            for s in K._split_top(pre):
                try:
                    x = selector_lienzo(s, K)
                except Exception as ex:
                    log.append(f'lienzo: selector no reescrito: {s} ({ex})'); x = None
                if x: sels.append(x)
            if not sels: continue
            d = K.decls_txt(unidades(url_fn(tinycss2.serialize(r.content))), anim)
            d = _decls_lienzo(d)
            if d: out.append(','.join(sels) + '{' + d + '}')
        elif r.type == 'at-rule':
            k = r.lower_at_keyword
            pre = tinycss2.serialize(r.prelude).strip()
            if k == 'media':
                cq = media_a_container(pre)
                if cq is None: continue
                inner = portar_lienzo(tinycss2.serialize(r.content), url_fn, anim, log, K)
                if not inner.strip(): continue
                out.append(inner if cq == '' else f'@container lienzo {cq}' + '{' + inner + '}')
            elif k in ('supports', 'layer'):
                inner = portar_lienzo(tinycss2.serialize(r.content), url_fn, anim, log, K)
                if inner.strip(): out.append(f'@{k} {pre}' + '{' + inner + '}')
            # keyframes/font-face/property: ya están en el CSS global de la preview; nada más
    return '\n'.join(out)


def _decls_lienzo(d):
    """position:fixed en el lienzo se pega al iframe del editor y tapa el lienzo → absolute."""
    return re.sub(r'(^|;)position:fixed(!important)?', r'\1position:absolute\2', d)


PUENTES_L = """
/* ===== FIEL · LIENZO del editor (fiel/compilar/lienzo.py {V}; solo #previewer: la preview no lo ve) ===== */
#previewer{container:lienzo/inline-size;scrollbar-width:none}
#previewer>.page-wrapper{--fz-vh:9.5px}
@container lienzo (max-width:499px){#previewer>.page-wrapper{--fz-vh:8.44px}}
#previewer :is(.c-section,.c-row,.c-column):where(.fz-n){display:block}
#previewer :where(.c-section,.c-row,.c-column,.c-wrapper,.inner){container-type:normal!important}
#previewer :where(.c-section>.inner,.c-row>.inner,.c-column>.inner,.fz-anon,.c-heading.c-wrapper,.c-rich-text.c-wrapper,.c-paragraph.c-wrapper,.c-sub-heading.c-wrapper,.c-bullet-list.c-wrapper,.c-image.c-wrapper,.image-container>div,.image-container>div>div,.fz-atomo,.fz-atomo>div,.fz-atomo>div>.tiptap,.fz-uno>div,.fz-uno>div>.tiptap,.fz-uno>div>.tiptap>:is(ul,ol),.fz-svgw,.fz-svgw>.svg-component,.c-svg.c-wrapper,.fz-widget-fila>.inner,.vertical.inner,.inner.w-100){display:contents}
#previewer :where(.image-container:not(.fz-n)){display:contents}
#previewer :where(.image-container.fz-n){display:block;height:auto;max-width:100%}
#previewer :where(.image-container.fz-n img){display:block;width:100%;height:100%;max-width:none;object-fit:inherit;object-position:inherit;border-radius:inherit;aspect-ratio:inherit}
#previewer :where(.c-wrapper,.inner,.image-container,.svg-component)>span:empty{display:none}
#previewer :where(.ui.ui-element,.c-wrapper>style,.c-style){position:absolute!important}
#previewer :where(.fz-n.c-section,.fz-n.c-row,.fz-n.c-column,.fz-anon){width:auto!important;flex:0 1 auto!important;padding-left:0!important;padding-right:0!important;margin-left:0!important;margin-right:0!important;padding-top:0;padding-bottom:0;margin-top:0;margin-bottom:0;max-width:none;position:static;z-index:auto;background:none;box-shadow:none;border:0;border-radius:0;backdrop-filter:none;animation:none;min-height:0}
#previewer :where(.fz-uno,.fz-atomo,.fz-uno>div){font-family:inherit;font-size:inherit;font-weight:inherit;font-style:inherit;line-height:inherit;color:inherit;letter-spacing:inherit;text-align:inherit;text-transform:inherit;text-shadow:none;word-break:normal;padding:0;margin:0;background:none;border:0;box-shadow:none;width:auto;height:auto}
#previewer .fz-uno>div>.tiptap>*{margin:0!important;padding:0!important;font:inherit!important;color:inherit!important;letter-spacing:inherit!important;text-transform:inherit!important;text-align:inherit!important;text-wrap:inherit!important;line-height:inherit!important;list-style:inherit!important}
#previewer :where(.tiptap){white-space:normal;word-wrap:normal;outline:0}
#previewer .tiptap{word-break:normal;overflow-wrap:normal;white-space:normal}
#previewer .tiptap a,#previewer .tiptap a *{word-break:inherit!important;overflow-wrap:inherit!important;hyphens:inherit!important}
#previewer :where(.c-heading,.c-rich-text,.c-paragraph,.c-image).c-wrapper{word-break:normal}
#previewer :where(.tiptap li){padding-left:0}
#previewer :where(.tiptap li)::before{content:none;display:inline;font-weight:inherit;margin:0;text-align:inherit;white-space:inherit;width:auto}
#previewer :where(.tiptap li>p){display:inline;margin:0}
#previewer :where(.tiptap a,.tiptap a *){font-size:inherit;line-height:inherit}
#previewer .tiptap,#previewer .tiptap *,#previewer .tiptap *::before,#previewer .tiptap *::after{transition:none!important}
#previewer :where(.c-custom-code.c-wrapper:has(.fiel-isla),.c-custom-code.c-wrapper:has(.fiel-ld),.c-custom-code.c-wrapper){position:absolute!important;width:0!important;height:0!important;overflow:hidden!important;padding:0!important;margin:0!important}
#previewer :where(img.fz-img){max-width:100%}
#previewer :where(.c-custom-code.c-wrapper){left:0;top:0}
#previewer .c-custom-code.c-wrapper .custom-code{justify-content:flex-start!important}
"""


def css_lienzo(C, anim, log, K=None):
    """CSS del lienzo para la página compilada C (objeto Compilador). `anim` = props_animadas de css_pagina."""
    K = K or _K()
    hojas = K.hojas_de(C.html, C.ruta)
    partes = [PUENTES_L.replace('{V}', VERSION)]
    for cl, w, h in C.reglas_img:
        partes.append(f'{PFX_L} :where(.{cl}){{width:{w}px;aspect-ratio:{w}/{h}}}')
    for cl, d in C.reglas_fu:
        dd = _decls_lienzo(K.decls_txt(unidades(K.reescribir_urls(d, C.ruta.parent)), anim))
        partes.append(f'{PFX_L}{PFX_L} .{cl}{{{dd}}}')
    # custom properties inline de la fuente (`style="--n:2"`): en la preview las restaura la isla (JS) desde la clase
    # `fs--n--2`; el lienzo no corre JS → sin esto `.g-pasos .pasos{grid-template-columns:repeat(var(--n,3),1fr)}` usa 3
    # columnas (gracias-adaptacion: pasos −194,7 px de ancho). Doble id como el resto del estilo inline.
    vistos = set()
    for e in C.sopa.find_all(style=True):
        for d in [x.strip() for x in e['style'].split(';') if x.strip()]:
            k, _, v = d.partition(':'); k = k.strip(); v = v.strip()
            if not k.startswith('--'): continue
            cl = f'fs--{K.cod(k[2:])}--{K.cod(v)}'
            if cl in vistos: continue
            vistos.add(cl)
            vv = _decls_lienzo(unidades(K.reescribir_urls(f'{k}:{v}', C.ruta.parent)))
            partes.append(f'{PFX_L}{PFX_L} .{cl}{{{vv}}}')
    for kind, f, txt in hojas:
        base = f.parent
        def url_fn(s, base=base):
            return K.reescribir_urls(s, base)
        nombre = f.relative_to(K.SITIO).as_posix() if kind == 'h' else 'style@' + f.name
        partes.append(f'/* lienzo · {nombre} */\n' + portar_lienzo(txt, url_fn, anim, log, K))
    return '\n'.join(partes)
