"""LIENZO · ruta FIEL · forma de los «átomos» en el lienzo del editor (D10). Dueño: rol LIENZO. El COMPILADOR solo lo llama.

Problema (L02): en el lienzo, TipTap vuelve a pintar cada c-rich-text y borra img/svg/input/span/div y todas las clases.
Un átomo (nav con logo, .botones/.cta, redes, g-check) y cada lista de texto (`ul>li` con texto directo) llegan al
lienzo con otra forma, sin clases → el CSS de la fuente no les pega.

Qué hace (todo bajo `#previewer`, que solo existe en el lienzo → la preview NO cambia; lo prueba no_preview.py):
  1. `simular(e)`: arma la forma exacta que TipTap deja del HTML del átomo (p/ul/li/a/strong/em/br; marcas sin texto
     y img/svg/input desaparecen; un div/nav/label con solo contenido en línea pasa a <p>; lo en línea suelto se
     envuelve en un <p> sintético) y recuerda de qué nodo de la fuente sale cada nodo del lienzo.
  2. Trasplante: cada regla de la fuente (en orden, con sus @media como @container lienzo) se evalúa con soupsieve
     sobre el DOM de la FUENTE; para cada nodo que matchea y tiene par en el lienzo, se emite la misma declaración con
     el camino estructural del lienzo `#previewer :where(.c<id>>div>.tiptap>ul:nth-child(2)>li:nth-child(3)>p>a)` +
     relleno de especificidad igual al selector original (`:not(.zq)`…) → la cascada es la de la fuente.
  3. Cajas perdidas sin texto (logo, ícono y flecha de la .cta, círculos de redes, svg del g-check) se dibujan como
     ::before/::after del padre que sí sobrevive (con las reglas de esa caja y la imagen/svg como fondo).
  4. Listas de texto (fz-uno ul/ol): la caja del `li` de la fuente pasa al `li>p` del lienzo (el li queda
     display:contents): así el texto mide la misma caja que en la fuente (viñetas ::before incluidas).

Integración (compilar.css_pagina, detrás de ATOMOS_PY):
    import atomos; css += '\\n' + atomos.css_atomos(C, anim, log)
y en Compilador.hoja registrar `C.atomos_reg.append((x['id'], e))` para átomos y listas (ver gancho en AVISOS L03).
"""
import re
import sys
from urllib.parse import quote

import tinycss2
from bs4 import NavigableString, Tag, Comment

VERSION = 'A32'
PFX = '#previewer'

DROP = {'img', 'svg', 'input', 'select', 'textarea', 'picture', 'video', 'canvas', 'iframe', 'script', 'style',
        'template', 'audio', 'object', 'source', 'noscript', 'hr'}
BLOCKS = {'p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'blockquote', 'ul', 'ol', 'pre'}
# etiquetas que ProseMirror trata como bloque (prosemirror-model blockTags) aunque no estén en el esquema
BLOCK_TAGS = {'address', 'article', 'aside', 'blockquote', 'canvas', 'dd', 'div', 'dl', 'fieldset', 'figcaption',
              'figure', 'footer', 'form', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'header', 'hgroup', 'hr', 'li', 'noscript',
              'ol', 'output', 'p', 'pre', 'section', 'table', 'tfoot', 'ul', 'nav', 'main', 'details', 'summary'}
UA_DISPLAY = {'li': 'list-item', 'img': 'inline', 'svg': 'inline'}
UA_EXTRA = {'p': 'margin:1em 0', 'ul': 'margin:1em 0;padding-left:40px;list-style-type:disc',
            'ol': 'margin:1em 0;padding-left:40px;list-style-type:decimal', 'figure': 'margin:1em 40px',
            'b': 'font-weight:bold', 'strong': 'font-weight:bold', 'small': 'font-size:smaller', 'em': 'font-style:italic',
            'i': 'font-style:italic', 'a': 'color:-webkit-link;text-decoration:underline;cursor:pointer',
            'address': 'font-style:italic', 'h1': 'font-size:2em;font-weight:bold;margin:.67em 0',
            'h2': 'font-size:1.5em;font-weight:bold;margin:.83em 0', 'h3': 'font-size:1.17em;font-weight:bold;margin:1em 0',
            'blockquote': 'margin:1em 40px', 'u': 'text-decoration:underline', 's': 'text-decoration:line-through'}
INLINE_SRC = {'a', 'span', 'b', 'strong', 'em', 'i', 'small', 'label', 'u', 's', 'code', 'sup', 'sub', 'mark', 'time',
              'abbr', 'q', 'br', 'img', 'svg', 'input', 'select', 'textarea', 'button', 'wbr', 'picture'}
A12 = __import__('os').environ.get('A12', '1') != '0'   # A12: % de ancho de img también al div.image-container del lienzo
A13 = __import__('os').environ.get('A13', '1') != '0'   # A13: dos <a> vecinos con el mismo href (kit .botones) → el 2.º lleva target=_self (TipTap los fundía)
A16 = __import__('os').environ.get('A16', '1') != '0'   # A16: el círculo .ce-ir sin texto visible (font-size:0) y la flecha en ::after (sin url en el círculo)
A15 = __import__('os').environ.get('A15', '1') != '0'   # A15: img con % (≠ width:100%) → div.image-container display:contents; círculo .ce-ir sobre su <em>
A14 = __import__('os').environ.get('A14', '1') != '0'   # A14: padding de un envoltorio borrado (span.cta-texto) → margin de su único hijo; reglas copiadas con :not() no entran a átomos
A17 = __import__('os').environ.get('A17', '1') != '0'   # A17: prende A12b por defecto (pie tablet de tensiómetro: col. 4 168 vs 164,2 por el ::before de 0 px + gap 8 del ul de redes; D25 pide cerrarlo)
A12B = __import__('os').environ.get('A12B', '1' if A17 else '0') != '0'  # A12b: el li de una lista no se emula como pseudo del ul (si no: ítem flex de 0 px + gap de más en ul.redes-pie)
A18 = __import__('os').environ.get('A18', '1') != '0'   # A18: custom properties inline de <html>/<body> (las fichas: --eq, --eq-tinte) van a #previewer;
# en la preview las pone la isla (raiz.body.style); el lienzo no corre JS y body no es un elemento de GHL → var(--eq-tinte) quedaba
# sin definir y el halo (conic), section-antes, tabla-ficha y el radial del héroe salían sin degradé en el editor (rs-6, L17).
# Solo en las páginas de A18_PAGINAS (por defecto reloj-sos): las ya cerradas con A17 no cambian su lienzo.
A18_PAGINAS = set(x for x in __import__('os').environ.get('A18_PAGINAS', 'reloj-sos').split(',') if x)
A19 = __import__('os').environ.get('A19', '1') != '0'   # A19: capas de foto QUIETAS que monta el JS (detalles.js .det-capa, la foto del héroe
# de las fichas) van al lienzo como ::after del host con la foto de fondo fija (D25: imagen, no animación; V39). Medidas en la
# fuente en reposo por fiel/lienzo/capas.py → fiel/lienzo/capas/<pagina>.json. Solo A19_PAGINAS (por defecto las 4 fichas).
A19_PAGINAS = set(x for x in __import__('os').environ.get('A19_PAGINAS', 'tensiometro,oximetro,reloj-sos,termometro').split(',') if x)
A20 = __import__('os').environ.get('A20', '1') != '0'   # A20: una regla `html[attr=v] .x` de la fuente entra al lienzo SOLO si el <html> de la
# fuente tiene ese atributo con ese valor (antes lienzo.py borraba el `html[...]` siempre: en kit entraban las dos variantes
# data-u5 «ola-suave» y «ola-turquesa» y `.r6-ola-b{display:none}` escondía la ola de atrás en el editor).

A21 = __import__('os').environ.get('A21', '1') != '0'   # A21: el lienzo toma las reglas `@media (prefers-reduced-motion:reduce)` de la
# fuente como si siempre valieran (la vara P6-plano mide la preview con reduced_motion='reduce': esa es la preview «en reposo»).
# Sin esto la escena de scroll queda con su alto en vh (adaptación .recorrido-ad 340vh → 3230 px contra 1083,8; sobre-adicio
# .so-ventana 260vh → 2470 contra 760) y con los ítems apagados. `no-preference` y el resto de las prefers siguen fuera.
# Solo A21_PAGINAS (por defecto las 6 que faltan): el lienzo de las 8 cerradas no cambia.
A22 = __import__('os').environ.get('A22', '1') != '0'   # A22: `… img{width:Npx;flex:none}` de la fuente: en el lienzo el
# flex-item es div.image-container (el img va adentro) y con `width:min(N,100%)` se achica al lado de un texto largo (cuidadores
# .pilar: ícono 40 → 27,2 px, texto corrido −12,8 px; cu-2). El `flex:none`/`flex-shrink:0` de la fuente pasa al contenedor.
# Solo A22_PAGINAS (por defecto las 5 abiertas): el lienzo de las 9 cerradas no cambia.
A22_PAGINAS = set(x for x in __import__('os').environ.get('A22_PAGINAS', 'adaptacion,cuidadores,gestion,home,kit').split(',') if x)
_A22_ON = [False]
A22B = __import__('os').environ.get('A22B', '1') != '0'   # A22b: la columna anónima (fz-anon) que el compilador mete en una
# fila no existe en la fuente. Si la fila es `display:flex` en la fuente (adaptación .nota-cuid: ícono + texto en fila), la
# columna de GHL (flex en columna) apila los hijos: texto 60 px abajo y la nota +60 de alto (ad-2).
# → `.X>.inner>.c-column.fz-anon{display:contents}`: los hijos vuelven a ser ítems de la fila, como en la fuente.
A22C = __import__('os').environ.get('A22C', '1') != '0'   # A22c: `.X>img{…}` de la fuente llega al lienzo como
# `.X img:where(:not(.X .fz-n img))` (la guarda deja afuera imágenes de otros nodos). Pero en el lienzo la imagen vive en
# div.image-container.fz-n, así que la guarda la deja afuera A ELLA MISMA y la regla no aplica nunca (gestión: íconos de
# 52 px con círculo menta → 224,5 px cuadrados, ge-2). La guarda no cuenta el image-container. Y la regla de ancho para el
# contenedor (`img…:is(.image-container)`, que nunca matchea) pasa a `:is(.image-container.fz-img)` con la misma guarda.
def _a22c(css):
    # solo reglas del lienzo (#previewer …): la parte de la preview (#preview-container) no se toca
    n = [0]
    def g(m):
        n[0] += 1
        return m.group(1) + '.fz-n:not(.image-container) img))'
    def una(r):
        if not r.lstrip().startswith('#previewer'): return r
        r = re.sub(r'img(:where\(:not\([^(){}]*? \.fz-n img\)\)):is\(\.image-container\)', r':is(.image-container.fz-img)\1', r)
        return re.sub(r'((?:img|\.fz-img\)):where\(:not\([^(){}]*? )\.fz-n img\)\)', g, r)
    out = ''.join(una(r) for r in re.split(r'(?<=\})', css))
    return out, n[0]


def _a22b(css):
    cl = sorted(set(re.findall(r'#previewer \.([\w-]+)\{display:flex[;}]', css)))
    return ''.join(f'#previewer :is(.{c}>.inner>.c-column.fz-anon,.{c}>.c-column.fz-anon){{display:contents!important}}' + chr(10) for c in cl)
A23 = __import__('os').environ.get('A23', '1') != '0'   # A23 (t17), solo en A22_PAGINAS (las 9 cerradas no cambian):
# A23a: en el editor la fila de GHL (c-row) envuelve (flex-wrap:wrap): una fila que en la fuente es `display:flex` sin
#   flex-wrap (adaptación .nota-cuid) manda el texto al renglón de abajo (+60 px, ad-2 = ad-3 byte a byte aunque A22b
#   ya estaba: la columna fz-anon era display:contents desde lienzo.py). → `.X.c-row{flex-wrap:nowrap}` (el valor de la fuente).
# A23b: una clase que en la fuente va en un <img> con box-shadow (cuidadores .hero-foto) cae en el div.image-container del
#   lienzo: la sombra queda en el div (la sonda lo ve como «card de más», cu-3). → la sombra pasa al <img> (misma caja y radio).
def _a23a(css, C):
    fl = set(re.findall(r'#previewer \.([\w-]+)\{display:flex[;}]', css))
    out = []
    for c in sorted(fl):
        if re.search(r'\.' + re.escape(c) + r'\b[^{}]*\{[^}]*(flex-wrap|flex-direction|display:(block|grid|none))', css): continue
        try: hits = C.sopa.select('.' + c)
        except Exception: continue
        if not hits: continue
        out.append(f'#previewer :is(.{c}.c-row,.{c}.c-row>.inner){{flex-wrap:nowrap!important;flex-direction:row!important}}#previewer .{c}.c-row>.inner{{gap:inherit;align-items:inherit;justify-content:inherit}}#previewer .{c}.c-row>.inner>.c-column.fz-anon>.inner>.c-image .image-container.fz-img,#previewer .{c}.c-row .image-container.fz-img{{flex-shrink:0!important}}' + chr(10))
    return ''.join(out)


def _a23b(css, C):
    out = []
    for m in re.finditer(r'#previewer \.([\w-]+)\{([^{}]*?)box-shadow:([^;}]+)', css):
        c, v = m.group(1), m.group(3).replace('!important', '')
        try: hits = C.sopa.select('img.' + c)
        except Exception: continue
        if not hits or c == 'fz-n': continue
        out.append(f'#previewer .image-container.{c}{{box-shadow:none!important}}#previewer .image-container.{c} img{{box-shadow:{v}!important}}' + chr(10))
    return ''.join(dict.fromkeys(out))
A24 = __import__('os').environ.get('A24', '1') != '0'   # A24 (t18), solo en A22_PAGINAS:
# A24a: la preview se mide con reduced_motion='reduce' y ahí el JS de la fuente pone TODAS las clases de estado
#   (adaptación recorrido.js: `li.classList.toggle('on', on || quieto.matches)`, `.m` 'on'/'vis'). El lienzo no corre JS →
#   las zonas quedaban sin fondo/borde turquesa y sin translateX(4px) (ad-4 recorrido: 18 fallas). → en el lienzo, las
#   reglas `X.on`/`X.vis` de esas listas valen también sin la clase (mismo valor, !important para ganarle al estado base).
A24_ESTADOS = {'adaptacion': (('on', 'vis'), ('zonas', 'plano'))}
def _a24a(css, C):
    cfg = A24_ESTADOS.get(C.nombre)
    if not cfg: return ''
    cls, ambito = cfg
    out = []
    for m in re.finditer(r'(@container[^{]*\{)?([^{}@]+)\{([^{}]*)\}', css):
        sel, body = m.group(2).strip(), m.group(3)
        if not sel.startswith('#previewer') or not any(a in sel for a in ambito): continue
        nsel = sel
        for c in cls: nsel = re.sub(r'\.' + c + r'(?![\w-])', '', nsel)
        if nsel == sel: continue
        dec = ';'.join(d.strip() + ('' if '!important' in d else '!important') for d in body.split(';') if d.strip() and ':' in d and not re.match(r'\s*(animation|transition)', d))
        if not dec: continue
        r = f'{nsel}{{{dec}}}'
        out.append((m.group(1) + r + '}' if m.group(1) else r) + chr(10))
    return ''.join(dict.fromkeys(out))
A25 = __import__('os').environ.get('A25', '1') != '0'   # A25 (t19): A24a apuntaba a `#previewer .zonas li`, pero en el lienzo
# de GHL esa lista es un átomo TipTap (`.crich-text-<id>>div>.tiptap>ol>li>p`): sin la clase `zonas` y con la caja del li en
# el p (ad-5 = ad-4, 60 = 60, rasgos idénticos). El estado que el JS deja con reduced-motion (`li.on`, `.m.on.vis`) se pone
# en la FUENTE (sopa) solo mientras corre el trasplante: así `.zonas li.on{…}` cae, por el camino de siempre, en el
# `li>p` real del lienzo. La preview no cambia (la sopa se restaura y no se toca el HTML de la página).
A25_PAGINAS = set(x for x in __import__('os').environ.get('A25_PAGINAS', 'adaptacion,gestion,home,kit').split(',') if x)
_A25_ON = [False]
# A25c (t19): el reset de cada nodo del átomo ponía `min-height:0`; la fuente tiene el valor por defecto `auto`. En una
# grilla con fila `auto` y un ítem que ocupa 2 filas (`.zonas li::before{grid-row:span 2}`) el mínimo 0 del <b> hace que
# el navegador reparta el ::before mitad y mitad (15+15) antes de crecer la fila 1 → cada ítem 52,6 en vez de 42 (ad-5:
# 5 ítems × 10,6 = el corrimiento acumulado de 10,6/21,2/31,8/42,4 px). Solo en A25_PAGINAS (las 4 abiertas).
A25_ESTADOS = {'adaptacion': (('.zonas li', ('on',)), ('.plano .m', ('on', 'vis')))}


def _a25_poner(C):
    puestas = []
    for sel, cls in A25_ESTADOS.get(C.nombre, ()):
        try: hits = C.sopa.select(sel)
        except Exception: hits = []
        for h in hits:
            for c in cls:
                if c not in (h.get('class') or []):
                    h['class'] = list(h.get('class') or []) + [c]; puestas.append((h, c))
    return puestas


def _a25_sacar(puestas):
    for h, c in puestas:
        h['class'] = [x for x in h['class'] if x != c]
        if not h['class']: del h['class']


# A25b (t19): el svg `.plano` (viewBox 760×520, sin width/height, `max-height:68vh` y 34vh ≤980) va dentro de la caja
# `.rec-plano` (padding): en el lienzo es el ::before del .tiptap del átomo y queda SIN alto (solo el padding: 36/16 px)
# → la sección del recorrido mide 270 (tablet) / 174 (mobile) px menos. Se le da a la caja de contenido del pseudo la
# proporción del viewBox con el mismo max-height de la fuente, y el dibujo se pinta en esa caja centrado (= svg width:100%
# height:auto con preserveAspectRatio meet). Solo cambia el lienzo de adaptación.
A25_SVG = {'adaptacion': ('plano', 760, 520, (('', '68vh', 38), ('(max-width:980px)', '34vh', 18)))}
# (condición, max-height del svg, padding+borde horizontal de la caja .rec-plano): con max-height el aspect-ratio
# achica el ancho; el svg de la fuente es width:100% → min-width = 100% - (padding + borde) a cada lado.


def _a25b(css, C):
    cfg = A25_SVG.get(C.nombre)
    if not cfg: return ''
    cl, w, h, maxs = cfg
    ids = dict.fromkeys(re.findall(r'#previewer \.crich-text-([\w-]+)>div>\.tiptap::before\{background-image:url\("data:image/svg\+xml,%3Csvg[^"]*?class=%22' + cl + r'(?:%22| )', css))
    out = []
    for i in ids:
        sel = f'#previewer#previewer .crich-text-{i}>div>.tiptap::before'
        out.append(f'{sel}{{box-sizing:content-box!important;height:auto!important;aspect-ratio:{w}/{h}!important;'
                   f'background-origin:content-box,padding-box!important;background-size:contain,100% 100%!important;'
                   f'background-position:center,center!important}}' + chr(10))
        for cond, mh, pb in maxs:
            if A26: mh = re.sub(r'^([\d.]+)vh$', lambda z: f'calc({z.group(1)} * var(--fz-vh,9.5px))', mh)
            r = f'{sel}{{max-height:{mh}!important;min-width:calc(100% - {pb}px)!important}}'
            out.append((f'@container lienzo {cond}{{{r}}}' if cond else r) + chr(10))
    return ''.join(out)



A26 = __import__('os').environ.get('A26', '1') != '0'   # A26 (t20)
# A26a (t20): el plano del recorrido (svg + caja vidrio .rec-plano) se dibujaba en el ::before del .tiptap del átomo, con el
# .tiptap en display:contents. Dos problemas medidos en GHL (ad-6 = 4): (1) max-height:34vh usaba el vh REAL del editor
# (ventana 889 px en tablet) y no el de la fuente (950) → 302,3 en vez de 323 (sección −20,8); (2) la caja de un pseudo
# no se puede ubicar desde afuera (su padre no tiene caja) y la sonda la daba como card faltante. Ahora la decoración y el
# dibujo van en el .tiptap mismo (display:block, ítem de la grilla como la .rec-plano de la fuente) y el ::before se apaga.
# Se copian, en el mismo orden, todas las reglas del ::before de ese átomo (también las de @container), sin content/display.
def _a26a(css, C):
    cfg = A25_SVG.get(C.nombre)
    if not cfg: return ''
    cl = cfg[0]
    ids = dict.fromkeys(re.findall(r'#previewer \.crich-text-([\w-]+)>div>\.tiptap::before\{background-image:url\("data:image/svg\+xml,%3Csvg[^"]*?class=%22' + cl + r'(?:%22| )', css))
    out = []
    i0 = css.find('/* ===== FIEL · LIENZO del editor')
    for i in ids:
        el = f'#previewer#previewer#previewer .crich-text-{i}>div>.tiptap'
        out.append(f'{el}{{display:block!important;position:relative!important;margin:0!important}}' + chr(10))
        for m in re.finditer(r'(@container[^{]*\{)?([^{}@]*)\{([^{}]*)\}', css[max(i0, 0):]):
            sel, body = m.group(2), m.group(3)
            if f'crich-text-{i}>div>.tiptap' not in sel or '::before' not in sel or ',' in sel: continue
            ds = []
            for d in body.split(';'):
                d = d.strip()
                if not d or ':' not in d: continue
                k = d.split(':', 1)[0].strip()
                if k in ('content', 'display', 'flex', 'position'): continue
                ds.append(d if '!important' in d else d + '!important')
            if not ds: continue
            r = f'{el}{{{";".join(ds)}}}'
            out.append((m.group(1) + r + '}' if m.group(1) else r) + chr(10))
        out.append(f'{el}::before{{content:none!important;display:none!important}}' + chr(10))
    return ''.join(out)


# A26b (t20): fila en grilla con columnas `fr` cuyo bloque de la fuente tiene un <form> (C1 lo agrupa en un átomo, D29):
# en el lienzo el ítem de la grilla es el envoltorio del átomo (la columna anónima va en display:contents) y su ancho
# mínimo es el del formulario aplanado por TipTap (ki-8: 761 px) → la columna vecina (.precio) quedaba en 326,7 en vez de
# 544, el título nativo «Cuánto cuesta» partía en 2 líneas y los precios y la lista se corrían. En la fuente el form se
# achica (sus campos no tienen ancho mínimo). → min-width:0 a los ítems de esa grilla (también a través de la columna
# anónima). El formulario puede verse distinto en el editor (D29); la preview no cambia.
A27 = __import__('os').environ.get('A27', '1') != '0'   # A27 (t21)
A27B = __import__('os').environ.get('A27B', '1') != '0'
# A27a (t21): un <blockquote> de la fuente con texto suelto (sin <p>) va a TipTap como blockquote>p. El reseteo del átomo
# (`:where(.crich-text-X>div>.tiptap>blockquote:nth-child(n)){margin:0…}`) cubre el blockquote pero no ese <p> nuevo, y en
# GHL el <p> toma el margen de arriba de la base (ki-9 kit para-quien: texto y card rt +20 px en los 3 anchos; la maqueta
# con el control A26 da las mismas 6). → mismo reseteo para el <p> agregado (solo si la fuente no tenía <p> ahí: si ya
# existía, el generador ya lo reseteó).
def _a27a(css, C):
    i0 = css.find('/* ===== FIEL · LIENZO del editor')
    L = css[max(i0, 0):]
    out = []
    for m in re.finditer(r'#previewer :where\(\.crich-text-([\w-]+)>div>\.tiptap>blockquote:nth-child\((\d+)\)\)\{margin:0;', L):
        b = f'.crich-text-{m.group(1)}>div>.tiptap>blockquote:nth-child({m.group(2)})'
        if (b + '>p') in L: continue
        out.append(f'#previewer {b}>p:only-child{{margin:0!important;padding:0!important}}' + chr(10))   # !important: la base de GHL le gana a un :where
    return ''.join(dict.fromkeys(out))


# A27b (t21): capa decorativa de la fuente (`.cielo`, fondo con animación `hojas`) que en el lienzo es el .tiptap de un
# átomo vacío. La fuente la apaga con `@media (prefers-reduced-motion:reduce){… .cielo{animation:none}}`; A21 trae ese
# @media al lienzo SIN animation (la animación es de MOVIMIENTO, D23), y el mapeo al .tiptap tampoco la recibe: en GHL la
# capa queda en el primer cuadro de `hojas` (translate −1,5% y scale 1.03): ki-9 recorrido card rt Δ[−65,2 −33 +68,9 +45,5]
# desktop (= 2052×1,03 y −1,5%), lo mismo en tablet y mobile; la maqueta con el control A26 da las 3. → solo para esas
# capas (regla del .tiptap con animation, copia exacta de una regla de la fuente que el @media reduce apaga) animation:none
# en el lienzo. Solo en A21_PAGINAS (las fichas cerradas tienen capas así y pasan: no se tocan). Interruptor A27B=0 (si MOVIMIENTO decide dejar la animación en el editor, la falla vuelve).
def _a27b(css, C):
    pre = L = css   # el preview usa #preview-container y el lienzo #previewer: no se mezclan
    apagados = set()
    for m in re.finditer(r'@media[^{]*prefers-reduced-motion\s*:\s*reduce[^{]*\{', pre):
        j, prof = m.end(), 1
        while prof and j < len(pre):
            prof += {'{': 1, '}': -1}.get(pre[j], 0); j += 1
        for r in re.finditer(r'([^{}]+)\{([^{}]*)\}', pre[m.end():j]):
            if re.search(r'animation\s*:\s*none', r.group(2)):
                for x in r.group(1).split(','):
                    x = x.strip()
                    if x.startswith('#preview-container '): apagados.add(x[len('#preview-container '):])
    cuerpos = {}
    for r in re.finditer(r'(?:^|(?<=\}))\s*#previewer ([^{}@,]+?)\s*\{([^{}]*)\}', L):
        cuerpos.setdefault(r.group(2).strip(), set()).add(r.group(1).strip())
    out = []
    for r in re.finditer(r'#previewer :where\(\.crich-text-([\w-]+)>div>\.tiptap\):not\(\.zq\)\s*\{([^{}]*)\}', L):
        body = r.group(2).strip()
        if 'animation:' not in body: continue
        if not (cuerpos.get(body, set()) & apagados): continue
        out.append(f'#previewer .crich-text-{r.group(1)}>div>.tiptap{{animation:none!important}}' + chr(10))
    return ''.join(dict.fromkeys(out))


# ===== A28 (t22) · arreglos hechos sobre el ÁRBOL DOM REAL del editor (sonda-seccion.js → corridas/<etq>/dom-<sec>.json;
# maqueta maquetas/maq_dom.py + juicio_dom.py: con A27 reproduce las fallas de ki-10/ge-6). Interruptor A28=0 (todo) y
# A28_PAGINAS (por defecto las 3 abiertas: las 11 cerradas no cambian).
A28 = __import__('os').environ.get('A28', '1') != '0'
A28_PAGINAS = set(x for x in __import__('os').environ.get('A28_PAGINAS', 'kit,gestion,home').split(',') if x)


def _ultima_clase(sel):
    """clase del último compuesto de un selector, sin los :where(...)/:not(...) finales (paréntesis balanceados)"""
    s = sel.rstrip()
    while s.endswith(')'):
        n, i = 0, len(s) - 1
        while i >= 0:
            n += s[i] == ')'; n -= s[i] == '('
            if n == 0: break
            i -= 1
        j = s.rfind(':', 0, i)
        if j < 0: return None
        s = s[:j].rstrip(':')
    m = re.search(r'\.([\w-]+)$', s)
    return m.group(1) if m else None


# A28a · kit section-seguimiento (ki-10: −20/−67,4/−28): en el editor la c-row `.fila-contexto` tiene un ::after de la fuente
# (halo, position:absolute) que GHL deja EN FLUJO (el volcado da grid-template-rows «928,7px 4px»: una pista de 4 px más el
# gap de 96/48,6/32 px). La maqueta con el DOM real y una regla «::after estático de 4 px» da exactamente la altura medida
# (1028,7/1859,95/1808,3). Arreglo: el ::after de una fila vuelve a absolute con !important y
# dos ids (sin grid-area: en un hijo absoluto de grilla cambiaría su caja de referencia y movería el halo).
def _a28a(css):
    out = []
    i = css.find('/* ===== FIEL · LIENZO del editor')
    for m in re.finditer(r'(?:^|\})\s*(#previewer [^{}@]*?)::?after\{([^{}]*)\}', css[max(i, 0):]):
        if not re.search(r'position:\s*absolute', m.group(2)): continue
        for parte in m.group(1).split(','):
            c = _ultima_clase(parte.strip())
            if c and c not in ('c-row', 'c-column', 'c-section', 'inner'): out.append(c)
    return ''.join(f'#previewer#previewer .{c}.c-row::after{{position:absolute!important}}' + chr(10)
                   for c in dict.fromkeys(out))


# A28b · gestión section-visita «20+ años…» (ge-6: «20+» Δ[204,4, −33,7], «años…» Δ[−46,8], todo lo de abajo −4): con el
# DOM real, el div `.crich-text-<id>` (flex wrap) tiene como ítems los pedazos de TipTap (strong «500+», u « familias…»,
# strong «20+», span « años…», u «Miembros…»): el pedazo «20+» entra en la 1.ª línea y «años…» baja solo. En la fuente cada
# par va en un span nowrap. Arreglo: el div pasa a flujo de línea (block), los pedazos van inline sin cortar adentro, el corte
# de línea va SOLO al final de cada par (::after con espacio de ancho cero) y «Miembros…» queda en bloque. Alto de línea y
# corrimiento calibrados contra la preview medida en GHL (ge-6) en los 3 anchos: juicio_dom da 0 fallas en section-visita.
A28_RESPALDO = {'gestion': 'XtTngSqB88'}


def _a28b(css, C):
    i = A28_RESPALDO.get(C.nombre)
    if not i: return ''
    base = f'#previewer#previewer .crich-text-{i}>div>.tiptap>p:nth-child(1)'
    fin = (f'{base}>span:nth-child(2)>u:nth-child(1)', f'{base}>s:nth-child(4)>span:nth-child(1)')
    if not all(f.split('#previewer#previewer ')[1] in css for f in fin): return ''
    return (f'#previewer#previewer .crich-text-{i}{{display:block!important;line-height:33.7px!important;position:relative!important;top:-2.05px!important}}' + chr(10) +
            f'{base}>strong:nth-child(1),{base}>strong:nth-child(3){{display:inline!important}}' + chr(10) +
            f'{fin[0]},{fin[1]}{{display:inline!important;white-space:nowrap!important}}' + chr(10) +
            f'{fin[0]}::after,{fin[1]}::after{{content:"\\200b";white-space:normal}}' + chr(10) +
            f'{base}>u:nth-child(5){{display:block!important;margin-top:1.95px!important;margin-bottom:-2.05px!important;line-height:19.6px!important}}' + chr(10))


# ===== A29 (t23) · interruptor A29=0 vuelve a A28; A29_PAGINAS (por defecto las 3 abiertas: las 11 cerradas no cambian).
A29 = __import__('os').environ.get('A29', '1') != '0'
A29_PAGINAS = set(x for x in __import__('os').environ.get('A29_PAGINAS', 'kit,gestion,home').split(',') if x)


# A29a · kit section-seguimiento (ki-11 = ki-10 byte a byte: A28a no hizo efecto). GHL deja el ::after de la c-row en
# flujo con una regla propia que gana aunque A28a tenga dos ids + !important (la maqueta con «GHL simulado» de tres ids
# reproduce exactamente ki-11 = 3). En vez de pelear position/display/height, se apaga el pseudo: content:none no lo
# toca GHL y sin content el ::after no existe (no hay pista de 4 px ni gap). En el lienzo ese halo ya no se veía (quedaba
# estático de 4 px). Probado en maqueta: con GHL simulado (position+height+display forzados) seguimiento 3 → 0.
# Solo filas con el ::after EN FLUJO visto en un volcado real (ki-10: grid-template-rows «… 4px»); en las demás filas
# GHL respeta el halo absoluto y apagarlo crearía una «card falta».
A29A_FILAS = {'kit': ('fila-contexto',)}


def _a29a(css, C=None):
    cs = []
    for m in re.finditer(r'#previewer#previewer \.([\w-]+)\.c-row::after\{position:absolute!important\}', css):
        if C is None or m.group(1) in A29A_FILAS.get(C.nombre, ()): cs.append(m.group(1))
    return ''.join(f'#previewer#previewer#previewer .{c}.c-row.c-wrapper::after{{content:none!important}}' + chr(10)
                   for c in dict.fromkeys(cs))


# A29b · gestión section-zona (ge-7: 4 en mobile, Δy +2,1 en todo lo de abajo de la lista). La regla de la fuente
# `.fila-zona h2 + p{margin-top:16px}` pasa al lienzo con el envoltorio `:where(.c-wrapper,.c-column,.c-row):has(h2)`:
# la COLUMNA del título tiene el h2 adentro, así que «columna + columna p» le da 16 px a la nota de la otra columna
# (colapsa con el margin-bottom 14 de la lista: 16 en vez de 14). En la preview el mismo envoltorio es
# `.c-wrapper:not(.c-column):not(.c-row)`: se usa ese también en el lienzo.
def _a29b(css):
    a = ':where(.c-wrapper,.c-column,.c-row):has('
    return css.replace(a, ':where(.c-wrapper:not(.c-column):not(.c-row)):has('), css.count(a)


# A29c · home section-servicios / section-blog (ho-5: 75 + ~56): cada tarjeta-enlace `<a class="servicio|nota"><img><div>…`
# es un átomo c-rich-text (fz-atomo = display:contents). El TipTap REAL del editor no la deja como un <p><a>…</a></p>
# (lo que suponía el compilador) sino que la parte en bloques h3>a, p>a, p>a… y BORRA el <img> (volcados de ho-5). Sin la
# envoltura, cada bloque cae en su propia celda de la grilla .servicios/.notas (tarjetas desparramadas). Arreglo: la
# envoltura .crich-text-ID pasa a ser la tarjeta (flex columna + fondo/radio/sombra de la fuente), la foto va como ::before
# con la misma url y proporción, el div hace de cuerpo (padding/gap) y cada bloque toma el estilo de su elemento de la
# fuente. Maqueta con el DOM real: servicios 78 → 0, blog 80 → 25 (lo que queda es el formulario «suscribir», familia c-form).
A29C_TARJ = {
 'home': {
 'servicio': dict(ids=('qmBm3eMT1J','d4SuwgyZlP','e58OEf2jB9'), ratio='3/2',
   card='border-radius:34px;overflow:hidden;background:#fff;color:var(--tinta);box-shadow:0 30px 60px -34px rgba(0,0,0,.6)',
   cuerpo='gap:6px;flex:1;padding:24px 26px 26px',
   bloques=('h3','p','pir')),
 'nota': dict(ids=('wqLIqrQGTc','9OoQuGgi0F','0bSqegzHHd'), ratio='16/10',
   card='border-radius:30px;overflow:hidden;background:#fff;color:var(--tinta);box-shadow:0 0 0 1.5px #dbe7f2,0 24px 50px -36px rgba(10,43,78,.5)',
   cuerpo='gap:8px;padding:22px 24px 24px;flex:1',
   bloques=('small','h3n','p','ir')),
}}
A29C_EST = {
 'h3': 'font-family:var(--f-titular);font-weight:700;letter-spacing:-.02em;font-size:clamp(22px,1.6cqw,28px);line-height:1.2;color:var(--hondo);margin:0;text-wrap:balance',
 'h3n': 'font-family:var(--f-titular);font-weight:700;letter-spacing:-.02em;font-size:22px;line-height:1.2;color:var(--hondo);margin:0;text-wrap:balance',
 'p': 'margin:0;font-size:17px;color:#33475b;line-height:1.6;text-wrap:pretty',
 'small': 'margin:0;font-weight:700;font-size:14px;letter-spacing:.1em;text-transform:uppercase;color:var(--verde);line-height:1.6',
 'ir': 'margin:auto 0 0;padding-top:10px;font-weight:700;color:var(--azul)',
 'pir': 'margin:0;flex:1;display:flex;flex-direction:column;gap:6px',
}
def _a29c(css, C):
    out=[]
    for k,t in A29C_TARJ.get(C.nombre, {}).items():
        for i in t['ids']:
            c=f'#previewer#previewer .crich-text-{i}'
            m=re.search(r'\.crich-text-'+i+r'>div>\.tiptap>p:nth-child\(1\)>a:nth-child\(1\)::before\s*\{\s*background-image:(url\("[^"]+"\))', css)
            src=m.group(1) if m else 'none'
            out.append(f'{c}{{display:flex!important;flex-direction:column!important;{t["card"]}}}')
            out.append(f'{c}::before{{content:"";display:block;flex:none;width:100%;aspect-ratio:{t["ratio"]};background:{src} center/cover no-repeat}}')
            out.append(f'{c}>div{{display:flex!important;flex-direction:column!important;{t["cuerpo"]}}}')
            out.append(f'{c}>div>.tiptap{{display:contents!important}}')
            out.append(f'{c}>div>.tiptap>*>a,{c}>div>.tiptap>*>a *{{color:inherit!important;text-decoration:none!important;font:inherit!important;letter-spacing:inherit!important;text-transform:inherit!important;background:none!important;padding:0!important;margin:0!important;display:inline}}')
            out.append(f'{c}>div>.tiptap>*>a::before,{c}>div>.tiptap>*>a::after,{c}>div>.tiptap>*>a *::after{{content:none!important;display:none!important}}')
            for n,b in enumerate(t['bloques'],1):
                out.append(f'{c}>div>.tiptap>:nth-child({n}){{{A29C_EST[b]}!important}}'.replace(';','!important;').replace('!important!important','!important'))
            if 'pir' in t['bloques']:
                n=t['bloques'].index('pir')+1
                out.append(f'{c}>div>.tiptap>:nth-child({n})>a{{display:flex!important;flex-direction:column!important;flex:1;gap:6px}}')
                out.append(f'{c}>div>.tiptap>:nth-child({n})>a>span{{display:block!important;font-weight:700!important;color:var(--verde)!important;font-size:16px!important}}')
                out.append(f'{c}>div>.tiptap>:nth-child({n})>a>s{{display:inline-flex!important;align-items:center;gap:8px;margin-top:auto!important;padding-top:14px!important;font-weight:700!important;color:var(--azul)!important}}')
    return ('\n'.join(out)+'\n') if out else ''


# ===== A30 (t24) · interruptor A30=0 vuelve a A29; A30_PAGINAS (por defecto solo home: las 11 cerradas y kit no cambian).
A30 = __import__('os').environ.get('A30', '1') != '0'
A30_PAGINAS = set(x for x in __import__('os').environ.get('A30_PAGINAS', 'home').split(',') if x)


# A30a · home section-quienes (ho-6: 51): el retrato de Daniel es un <figure> de la fuente que en GHL es una columna
# (fz-n fz-figure). El puente de columnas pone margin-left/right:0!important; en la PREVIEW el puente «ua» de compilar.py
# (`:where(.fz-n.fz-figure,.fz-n.fz-blockquote){margin:1em 40px!important}`, V13) va después y devuelve los márgenes del
# navegador, pero en el LIENZO ese puente no estaba: la foto salía 80 px más ancha (h +100 por 4/5) y todo lo de abajo
# corría +62/+44. Arreglo: los mismos puentes «ua» en #previewer. Maqueta con el DOM real de ho-6: quienes 53 → 2
# (quedan los 2 «hueco» de P6-scroll, que salen del scroll viejo de ho-6).
A30A = """#previewer :where(.fz-n.fz-figure,.fz-n.fz-blockquote){margin:1em 40px!important}
#previewer :where(.fz-n.fz-dl){margin-top:1em;margin-bottom:1em}
#previewer :where(.fz-n.fz-dd){margin-left:40px!important}
"""


# A30b · home section-productos (ho-6: 51): las 4 tarjetas «equipo» son un átomo (P>a×4 en grilla). En la preview la foto
# es <img max-width:100%> (reemplazado comprimible: no empuja la columna); en el lienzo es el ::before del <a> con
# aspect-ratio y alto fijo, así que su min-content (termómetro 900/324 × 110 = 305 px) ensanchaba la 4.ª columna de la
# grilla (225/225/225/331 en vez de 252×4) y la columna interna del <a>. Arreglo: el <a> con min-width:0 y una sola
# columna minmax(0,1fr), y el ::before con max-width:100% y la foto en contain (como object-fit:contain).
# Maqueta con el DOM real de ho-6: productos 54 → 3 (los 3 «hueco» de P6-scroll del scroll viejo).
A30B_GRILLAS = {'home': ('RkvHQTHSWQ',)}


def _a30(C):
    out = [A30A]
    for i in A30B_GRILLAS.get(C.nombre, ()):
        a = f'#previewer#previewer .crich-text-{i}>div>.tiptap>p:nth-child(1)>a'
        out.append(f'{a}{{min-width:0;grid-template-columns:minmax(0,1fr)!important}}' + chr(10))
        out.append(f'{a}::before{{max-width:100%;background-size:contain!important}}' + chr(10))
    return ''.join(out)


# ===== A31 (t25) · interruptor A31=0 vuelve a A30; A31_PAGINAS (por defecto kit y home: las 12 cerradas no cambian).
A31 = __import__('os').environ.get('A31', '1') != '0'
A31_PAGINAS = set(x for x in __import__('os').environ.get('A31_PAGINAS', 'kit,home').split(',') if x)


# A31a · kit section-seguimiento (ki-13 = 3, alturas −20/−67,4/−28). Confirmada H1 con la sonda de reglas (ki-13,
# reglas-section-seguimiento.json, ítems de la grilla .fila-contexto): el 3.er ítem efectivo es `div.ui.ui-row`
# (display:block, position:relative, alto 4 px), un nodo de la interfaz del editor de GHL que va adentro de la c-row.
# En una fila con display:grid ese nodo abre una 3.ª pista «4px» y suma su row-gap (96/48,6/32): por eso las pistas
# eran «928.7 4px» / «988.9 769.8 4px». La sonda-seccion.js lo borra del volcado (.ui), así que la maqueta sin él daba 0.
# Maqueta con el DOM real + el ui-row insertado: A30 reproduce 3 (−20/−67,4/−28 exactos) y A31 da 0.
# Arreglo: el ui-row de esas filas sale del flujo (absoluto, pegado abajo de la fila: sigue visible para el editor).
A31A_FILAS = {'kit': ('fila-contexto',)}


def _a31a(C):
    return ''.join(f'#previewer#previewer#previewer .{c}.c-row>.ui.ui-row{{position:absolute!important;left:0;right:0;'
                   f'bottom:0;top:auto;margin:0!important}}' + chr(10) for c in A31A_FILAS.get(C.nombre, ()))


# A31b · home section-inicio, foto del héroe (ho-7: alto +88 / +55 / −376). En la preview el <img> ES .hero-foto
# (absoluto, inset 0, alto 100 %, object-fit cover). En el editor GHL lo envuelve en div.image-container.hero-foto y el
# <img> de adentro queda con alto natural (1045 / 1013 px) y sin cover. Reglas reales (ho-7, reglas-section-inicio):
# `#previewer .hv-ax .hero-foto` (position:absolute; height:100%) cae en el div, y el div lleva además
# `.image-container{margin-top:.5em!important}` de la hoja STYLE<n-config-provider #137. Arreglo: el div sin margen y
# el <img> llena el div con cover y la misma posición. Maqueta: imagen alto +88/+55/−376 → −9,5/−9,5/−8,5 (el resto es
# la escala de la animación hv-camara en el momento de la foto de la preview).
A31B_HERO = {'home': ('hv-ax',)}


def _a31b(C):
    out = []
    for k in A31B_HERO.get(C.nombre, ()):
        out.append(f'#previewer#previewer .{k} .image-container.hero-foto{{margin:0!important}}' + chr(10))
        out.append(f'#previewer#previewer .{k} .image-container.hero-foto>img{{display:block!important;width:100%!important;'
                   f'height:100%!important;max-width:none!important;object-fit:cover!important;object-position:inherit!important}}' + chr(10))
    return ''.join(out)


# A31c · home section-inicio «hero-zonas» (ho-7: 26 corridas −2,2/−4,3/−4,6 + «texto partido» y la de x −18/+44). La fuente
# es p>span(img + b + texto)×2 (inline-flex, gap 8). TipTap lo deja p>strong>span>u(«Kit Bienestar:») + span>u(« todo el
# país») y igual con s: el compilador puso el ícono (::before) en el SEGUNDO pedazo con tamaño y en el primero sin
# tamaño, y el strong queda en línea con el ::before en la línea de base (alto 23,8 en vez de 19,5: la columna centrada
# corre todo 2 px). Arreglo: el ícono va al primer pedazo (inline-flex centrado, gap 8), el segundo sin ícono y con
# margen 8 a la izquierda; el espacio entre pares (22 px) va como margen. Maqueta: inicio 36 → 5 (quedan 3 de la foto y
# 2 en mobile: el 2.º par se corta distinto al envolver).
A31C_ZONAS = {'home': ('A6X2u7Duw9',)}


def _a31c(C):
    out = []
    for i in A31C_ZONAS.get(C.nombre, ()):
        P = f'#previewer#previewer .crich-text-{i}>div>.tiptap>p:nth-child(1)'
        A1, A3 = f'{P}>strong:nth-child(1)>span:nth-child(1)>u:nth-child(1)', f'{P}>strong:nth-child(3)>s:nth-child(1)>span:nth-child(1)'
        B2, B4 = f'{P}>span:nth-child(2)>u:nth-child(1)', f'{P}>s:nth-child(4)>span:nth-child(1)'
        out += [f'{P}{{column-gap:0!important}}',
                f'{A1},{A3}{{display:inline-flex!important;align-items:center!important;gap:8px!important}}',
                f'{A1}::before,{A3}::before{{content:""!important;display:inline-block!important;flex:none!important;width:18px!important;height:18px!important;opacity:.85}}',
                f'{B2}::before,{B4}::before{{content:none!important;display:none!important}}',
                f'{B2},{B4}{{margin-left:8px!important}}',
                f'{B2}{{margin-right:22px!important}}',
                f'{P}>strong:nth-child(1),{P}>strong:nth-child(3){{display:flex!important;align-items:center!important}}']
    return ('\n'.join(out) + '\n') if out else ''


# ===== A32 (t26) · interruptor A32=0 vuelve a A31; A32_PAGINAS (por defecto solo home: las 12 cerradas y kit no cambian).
A32 = __import__('os').environ.get('A32', '1') != '0'
A32_PAGINAS = set(x for x in __import__('os').environ.get('A32_PAGINAS', 'home').split(',') if x)
# A32a · formularios nativos (D30, ho-8 = 11 de 18): en el lienzo el widget no carga y la envoltura del c-form mide 150 fijos
# (ho-5: div.c-form → div.cform-<id> → iframe inline 150). La preview mide el form: blog 200 en los 3 anchos; contacto
# 575/554/596 (1900/810/390) y en mobile 362 de ancho (sale 12 px de su columna de 350, igual que en la preview).
# Decisión de HERMES (L29/V48): el lienzo le reserva al CONTENEDOR (no al iframe) el alto de la preview por ancho.
A32A_FORMS = {'home': (('0XGPevLA0W', (200, 200, 200), None), ('kVR8BHkfLK', (575, 554, 596), 362))}
# A32b · .suscribir es grilla con align-items:center; en la preview el bloque de texto queda arriba (h3 en la y del form):
# con el form a 200 el texto del lienzo bajaba +36. La fila del texto va arriba.
A32B_ARRIBA = {'home': ('suscribir', 'IHpl9bTLTr')}
# A32c · foto del héroe: la preview se mide en reposo con hv-camara en scale(1.04) (caja 869,4×988 sobre el marco 836×950);
# el lienzo la dejaba en 1.03 (861,1×978,5: −9,5 de alto). Quieta en 1.04.
A32C_HERO = {'home': ('hv-ax', 1.04)}
# A32d · «hero-zonas» en mobile (ho-8 «en casa:» Δx 221 / Δy −25 y el partido −80,7): en la preview el 2.º par va entero en
# el 2.º renglón (gap de fila 6). TipTap deja los 4 pedazos sueltos en el flex: un ::after de 100 % fuerza el corte antes
# del 2.º par; sin row-gap y con margen 6 arriba del 2.º par (si no, el ::after suma dos gaps).
A32D_ZONAS = {'home': ('A6X2u7Duw9',)}
_A32_ANCHO = ('(min-width:901px)', '(min-width:641px) and (max-width:900px)', '(max-width:640px)')


def _a32(C):
    out = []
    for i, altos, ancho_m in A32A_FORMS.get(C.nombre, ()):
        for q, h in zip(_A32_ANCHO, altos):
            extra = f';min-width:{ancho_m}px!important' if (ancho_m and 'max-width:640' in q and 'min' not in q) else ''
            out.append(f'@container lienzo {q}{{#previewer#previewer #form-{i}.c-form{{min-height:{h}px!important{extra}}}}}')
    if C.nombre in A32B_ARRIBA:
        c, r = A32B_ARRIBA[C.nombre]
        out.append(f'#previewer#previewer .{c} #row-{r}{{align-self:start!important}}')
    if C.nombre in A32C_HERO:
        k, e = A32C_HERO[C.nombre]
        out.append(f'#previewer#previewer .{k} .hero-foto{{animation:none!important;transform:scale({e})!important}}')
    for i in A32D_ZONAS.get(C.nombre, ()):
        P = f'#previewer#previewer .crich-text-{i}>div>.tiptap>p:nth-child(1)'
        out.append('@container lienzo (max-width:640px){'
                   f'{P}{{row-gap:0!important}}'
                   f'{P}::after{{content:""!important;display:block!important;flex:0 0 100%!important;height:0!important;order:1!important}}'
                   f'{P}>strong:nth-child(3),{P}>s:nth-child(4)>span:nth-child(1){{order:2!important;margin-top:6px!important}}}}')
    return ('\n'.join(out) + '\n') if out else ''


# A28c · gestión section-orden (ge-6: 57 de 87): el título «cambia» (dos fases superpuestas en grilla) se compila como
# h2>mark>(span>u, s>span), pero el elemento Título de GHL NO guarda el <mark> (volcado: H2>SPAN>U + S>SPAN): las reglas
# del mark no tocan nada, las dos fases quedan una abajo de la otra (h2 365 px) y la columna centrada corre todo ±91 px.
# Arreglo: si el hN no tiene mark, el hN hace de grilla y las dos fases van a la misma celda (igual que .cambia).
def _a28c(css):
    out = []
    for h in sorted(set(re.findall(r'(\.cheading-[\w-]+>div>\.tiptap>h[1-6]:nth-child\(1\))>mark:nth-child\(1\)', css))):
        hijos = sorted(set(re.findall(re.escape(h) + r'>mark:nth-child\(1\)>(\w+:nth-child\(\d+\))>(\w+:nth-child\(\d+\))', css)))
        if len(hijos) < 2: continue
        H = f'#previewer {h}:not(:has(>mark))'
        out.append(f'{H}{{display:grid!important;justify-items:start}}' + chr(10))
        out.append(','.join(f'{H}>{a}' for a, _ in hijos) + '{display:contents!important}' + chr(10))
        out.append(','.join(f'{H}>{a}>{b}' for a, b in hijos) +
                   '{grid-area:1/1;margin:0;padding:0;border:0;background:none;font:inherit;color:inherit;text-decoration:inherit;letter-spacing:inherit;text-transform:inherit}' + chr(10))
    return ''.join(out)


# A28d · gestión section-orden «Pendientes de mamá»: la fuente es div.lista-marco>span>(texto + b). TipTap saca el span y
# deja el texto suelto en el <p> → la regla `.lista-marco span` (700 15px mayúsculas verde) no llega (fw 700→400, fs 15→19).
# Arreglo: el cuerpo de `.lista-marco span` va al <p> (en longhands) con el alto de línea del bloque de la fuente
# (1,6 × tamaño del texto de la página: el span es inline dentro de un bloque de 19/18 px) y el <strong> vuelve a «bolder».
A28_SPAN = {'gestion': (('lLUyDnsl07', 'lista-marco'),)}


def _a28d(css, C):
    out = []
    for i, k in A28_SPAN.get(C.nombre, ()):
        m = re.search(r'#previewer \.' + re.escape(k) + r' span\{([^{}]*)\}', css)
        if not m: continue
        body = m.group(1)
        f = re.search(r'font:\s*(\d{3})\s+([\d.]+px)\s+([^;]+)', body)
        if f: body = body.replace(f.group(0), f'font-weight:{f.group(1)};font-size:{f.group(2)};font-family:{f.group(3)}')
        P = f'#previewer#previewer .crich-text-{i}>div>.tiptap>p:nth-child(1)'
        out.append(f'{P}{{{body};line-height:30.4px}}' + chr(10))
        out.append(f'@container lienzo (max-width:640px){{{P}{{line-height:28.8px}}}}' + chr(10))
        out.append(f'{P}>strong:nth-child(1){{font-weight:bolder}}' + chr(10))
    return ''.join(out)


def _a26b(css, C):
    out = []
    for c in sorted(set(re.findall(r'#previewer \.([\w-]+)\s*\{[^{}]*display:grid[^{}]*grid-template-columns:[^;}]*fr', css))):
        try: hits = C.sopa.select('.' + c)
        except Exception: continue
        if not hits or not any(h.find('form') for h in hits): continue
        A = f'.{c}.c-row>.inner>.c-column.fz-anon>.inner>.c-wrapper'   # la cadena va en display:contents hasta el .tiptap
        out.append(f'#previewer :is(.{c}.c-row>.inner>*,{A},{A}>.fz-atomo,{A}>.fz-atomo>div,{A}>.fz-atomo>div>.tiptap){{min-width:0!important}}' + chr(10))
    return ''.join(out)


# A25e (t19): en el lienzo la clase de tamaño natural de la imagen (`fu-…{width:1122px;aspect-ratio:1122/1402}`) cae en el
# div.image-container; si la fuente le da al <img> OTRA proporción (`.quien-foto img{aspect-ratio:4/3.4}`), el img la
# respeta pero el contenedor queda con la natural → la columna mide 0,4×ancho de más (ad-5: retrato −101,8 px en
# desktop = la mitad de 203,7 = 0,4×509,2, centrado; +291,3 tablet = 0,4×729; +139,8 mobile = 0,4×350). Para cada
# `#previewer X img{…aspect-ratio…}` el contenedor de la imagen nativa toma el alto del img.
def _a25e(css):
    out = []
    i = css.find('/* ===== FIEL · LIENZO del editor')
    for m in re.finditer(r'(?:^|\})\s*(#previewer [^{}@]*?)\bimg\{([^{}]*)\}', css[max(i, 0):]):
        pre = m.group(1).strip()
        if 'aspect-ratio' not in m.group(2) or ',' in pre or ':' in pre: continue
        out.append(f'{pre} :is(.image-container.fz-img){{aspect-ratio:auto!important;height:auto!important}}' + chr(10))
    return ''.join(dict.fromkeys(out))


# A25f (t19): `.respaldo-linea` (flex, gap 8px 22px) tiene 3 hijos (span, span, small). TipTap parte cada span en varios
# nodos (strong>span>u «20+», span>u « años…»; strong>s>span «500+», s>span « familias…»; u «Miembros…») y en el lienzo
# cada pedazo es un ítem flex → el gap de 22 px se mete también ADENTRO de cada span (ad-5: «años…» +22, «500+» +18,1).
# El <p> queda sin gap de columna y el último pedazo de cada span lleva el gap como margen derecho (al final de la línea
# un margen derecho no corre nada, a diferencia de un margen izquierdo cuando el span baja de renglón). Esos pedazos
# empiezan con espacio (« años…», « familias…»): como ítem flex el espacio inicial se colapsa (−3,8 px) → white-space:pre
# (el span de la fuente ya es nowrap).
A25_RESPALDO = {'adaptacion': 'yosIryATsl', 'gestion': 'XtTngSqB88'}
A25_RESPALDO_FIN = ('span:nth-child(2)>u:nth-child(1)', 's:nth-child(4)>span:nth-child(1)')


def _a25f(css, C):
    i = A25_RESPALDO.get(C.nombre)
    if not i: return ''
    base = f'.crich-text-{i}>div>.tiptap>p:nth-child(1)'
    if not all(f'{base}>{x}' in css for x in A25_RESPALDO_FIN): return ''
    m = re.search(r'#previewer \.respaldo-linea\{[^}]*\bgap:\s*([\d.]+px)\s+([\d.]+px)', css)
    gx = m.group(2) if m else '22px'
    fin = ','.join(f'#previewer#previewer {base}>{x}' for x in A25_RESPALDO_FIN)
    # el contenedor flex en el lienzo es el div .crich-text-<id> (lleva la clase; div/.tiptap/p quedan display:contents)
    return (f'#previewer#previewer .crich-text-{i}{{column-gap:0!important}}' + chr(10) +
            f'{fin}{{margin-right:{gx}!important;white-space:pre!important}}' + chr(10))


A21_PAGINAS = set(x for x in __import__('os').environ.get('A21_PAGINAS', 'adaptacion,cuidadores,sobre-adicio,gestion,home,kit').split(',') if x)
_RM = re.compile(r'\(\s*prefers-reduced-motion\s*:\s*reduce\s*\)', re.I)


def _media_a21(orig):
    """media_a_container que deja pasar `(prefers-reduced-motion:reduce)` (sola o con condiciones de ancho). Devuelve la
    condición con una MARCA (`(min-width:0.001px)`, siempre cierta) para que _a21_limpiar le saque después animation/transition:
    A21 trae la forma en reposo (alto, posición, opacidad), no apaga animaciones CSS del editor (eso es de MOVIMIENTO, D23)."""
    def f(pre):
        p = re.sub(r'/\*.*?\*/', '', pre).strip()
        if ',' not in p and _RM.search(p):
            resto = _RM.sub('', p).strip()
            resto = re.sub(r'^(only\s+)?(screen|all)\s*(and\s*)?', '', resto, flags=re.I).strip()
            resto = re.sub(r'^and\s+|\s+and$', '', resto, flags=re.I).strip()
            if not resto: return _A21_MARCA
            q = orig(resto)
            return None if q is None else (_A21_MARCA + (' and ' + q if q else ''))
        return orig(pre)
    return f


_A21_MARCA = '(min-width:0.001px)'
_A21_ANIM = re.compile(r'(?<![\w-])(?:animation|transition)(?:-[\w-]+)?\s*:[^;{}]*(?:;|(?=\}))')


def _a21_limpiar(css):
    """Bloques `@container lienzo (min-width:0.001px)…{…}` (los de A21): sin animation*/transition*; la marca se va; si no
    queda condición, las reglas salen del @container; las reglas que quedan sin declaraciones se borran."""
    out, i, cab = [], 0, '@container lienzo ' + _A21_MARCA
    while True:
        j = css.find(cab, i)
        if j < 0: out.append(css[i:]); break
        out.append(css[i:j])
        k = css.index('{', j); prel = css[j + len('@container lienzo '):k].strip()
        n, m = 1, k + 1
        while n:
            c = css[m]; n += (c == '{') - (c == '}'); m += 1
        inner = _A21_ANIM.sub('', css[k + 1:m - 1])
        inner = re.sub(r'(?:^|(?<=\}))\s*[^{}@]+\{\s*;*\s*\}', '', inner)
        cond = prel[len(_A21_MARCA):].strip()
        cond = re.sub(r'^and\s+', '', cond)
        if inner.strip():
            out.append(inner if not cond else '@container lienzo ' + cond + '{' + inner + '}')
        i = m
    return ''.join(out)

DINAMICOS = re.compile(r':(hover|focus|focus-visible|focus-within|active|checked|target|visited|indeterminate|'
                       r'placeholder-shown|autofill|user-invalid|invalid|valid|open|popover-open|playing|paused)\b')
PSEUDO_EL = re.compile(r'(::?(?:before|after|marker|placeholder|first-line|first-letter|selection|backdrop|'
                       r'file-selector-button|-webkit-[\w-]+))\s*$')


def _K():
    for n in ('compilar', '__main__'):
        m = sys.modules.get(n)
        if m is not None and hasattr(m, 'hojas_de') and hasattr(m, 'decls_txt'):
            return m
    import compilar  # noqa
    return compilar


# ============================================================== 1. simulación de TipTap
# A6 (ronda 5): modelo de MARCAS de ProseMirror medido en el editor real (fiel/lienzo/sonda-esquema.js, sonda-parse.js):
#   · marcas = link(a[href]) · highlight(mark) · bold(strong,b) · code · italic(em,i) · strike(s,del,strike) ·
#     textStyle(CUALQUIER span con atributo style; attrs color/fontFamily) · underline(u) · superscript · subscript;
#     se ordenan por ese rango y marcas iguales (tipo+attrs) de textos vecinos se FUNDEN en un solo elemento;
#   · el texto de un <svg> NO se pierde: queda como texto en línea (el <title> sí se ignora);
#   · todo lo demás en línea (small, label, span sin style…) es transparente: su texto se pega al de al lado.
# PIEZAS (D13 sin partir átomos): un elemento en línea con texto propio que comparte párrafo con otro texto (small de
# .cta, span.pasos-actual, span «!») lleva en el HTML guardado `style="text-decoration:underline transparent"` (o
# `line-through transparent` si el texto anterior ya usa la primera: dos marcas iguales vecinas se funden). En la
# preview es un no-op (raya transparente, mismo nodo, misma caja: P2 mide el mismo elemento); en el lienzo TipTap lo
# conserva como <u>/<s> (marca underline/strike por estilo) → cada pieza es un texto propio editable.
MARK_TAG = {'a': 'link', 'mark': 'highlight', 'strong': 'bold', 'b': 'bold', 'code': 'code', 'em': 'italic',
            'i': 'italic', 's': 'strike', 'del': 'strike', 'strike': 'strike', 'u': 'underline', 'sup': 'superscript',
            'sub': 'subscript'}
MARK_OUT = {'link': 'a', 'highlight': 'mark', 'bold': 'strong', 'code': 'code', 'italic': 'em', 'strike': 's',
            'textStyle': 'span', 'underline': 'u', 'superscript': 'sup', 'subscript': 'sub'}
RANGO = {k: i for i, k in enumerate(['link', 'highlight', 'bold', 'code', 'italic', 'strike', 'textStyle', 'underline',
                                     'superscript', 'subscript'])}
MARKS = set(MARK_TAG)          # compat: etiquetas fuente que son marca
IGNORA = {'script', 'style', 'template', 'title', 'noscript', 'head', 'object'}
PIEZA_TAGS = {'span', 'small', 'label', 'time', 'abbr', 'q', 'cite', 'var', 'dfn', 'kbd', 'samp', 'data', 'bdi', 'bdo',
              'button', 'ins', 'big', 'font', 'tt', 'td', 'th'}   # td/th: TipTap no tiene tabla (todo un párrafo)
VAR_STYLE = {'a': 'text-decoration:underline transparent', 'b': 'text-decoration:line-through transparent'}
VAR_KEY = {'a': 'underline', 'b': 'strike'}


class O:
    """Nodo del lienzo: tag de salida, nodo fuente (o None si es sintético) e hijos (O o str)."""
    __slots__ = ('tag', 'src', 'kids', 'syn', 'neutro', 'oculto', 'ff', 'caja', 'hl')

    def __init__(self, tag, src=None, syn=False):
        self.tag, self.src, self.kids, self.syn, self.neutro = tag, src, [], syn, False
        self.oculto = self.ff = self.hl = False
        self.caja = None


def _txt(n):
    return isinstance(n, NavigableString) and not isinstance(n, Comment)


def _txt_todo(e, ocultos=frozenset()):
    return re.sub(r'\s+', '', ''.join(str(s) for s in e.find_all(string=True) if _txt(s) and not any(
        isinstance(p, Tag) and (p.name in DROP or id(p) in ocultos) for p in s.parents)))


def _tiene_texto(e):
    """Texto VISIBLE (el del svg no cuenta): decide qué cajas se perdieron."""
    if _txt(e): return bool(e.strip())
    if not isinstance(e, Tag) or e.name in DROP: return False
    return any(_tiene_texto(c) for c in e.children)


def _tt(e):
    """Texto que TipTap conserva (incluye el texto de un svg; no script/style/title)."""
    if _txt(e): return bool(e.strip())
    if not isinstance(e, Tag) or e.name in IGNORA or (e.name in DROP and e.name != 'svg'): return False
    return any(_tt(c) for c in e.children)


def _solo_svg(e):
    """¿todo el texto TipTap de e sale de un svg? (párrafo que en la fuente no se mide como texto)"""
    return _tt(e) and not _tiene_texto(e)


def _bloqueante(e):
    """¿e (en contexto de bloque) produce algún bloque propio? (entonces su padre bloque queda transparente)"""
    if not isinstance(e, Tag) or e.name in DROP: return False
    if e.name in BLOCKS or e.name in BLOCK_TAGS:
        return _tt(e) or e.name in ('ul', 'ol')
    return any(_bloqueante(c) for c in e.children if isinstance(c, Tag))


def _es_bloque(t):
    return t.name in BLOCKS or t.name in BLOCK_TAGS


def _key_style(st):
    d = dict((k.strip().lower(), v.strip()) for k, _, v in (x.partition(':') for x in (st or '').split(';')) if k.strip())
    return (d.get('color') or None, d.get('font-family') or None)


def _flujo(B, fuera=None):
    """Texto TipTap del flujo en línea de B (sin los bloques anidados ni el subárbol `fuera`)."""
    s = []
    def rec(n):
        for c in n.children:
            if _txt(c): s.append(str(c)); continue
            if not isinstance(c, Tag) or c is fuera or c.name in IGNORA or (c.name in DROP and c.name != 'svg'): continue
            if _es_bloque(c) or c.name == 'li': continue
            rec(c)
    rec(B)
    return re.sub(r'\s+', '', ''.join(s))


def _flujo_corrida(B, c):
    """A10: texto TipTap del MISMO párrafo que c dentro de B (sin c). TipTap corta el flujo en línea de B en cada hijo
    de bloque (ul, div con texto…): el texto de otra corrida va en otro <p>. Con _flujo(B) a secas el «Menú» del
    label del nav compartía «párrafo» con el CTA que está después de la ul → pieza <u> → «Menú» perdido a 810/390."""
    top = c
    while top.parent is not None and top.parent is not B:
        top = top.parent
    if top.parent is not B or (top is not c and _bloqueante(top)):
        return _flujo(B, fuera=c)
    run, cur, hay = [], [], False
    for h in B.children:
        corta = isinstance(h, Tag) and (_es_bloque(h) or h.name == 'li' or _bloqueante(h))
        if corta:
            if hay: break
            cur = []; continue
        cur.append(h)
        if h is top: hay = True
    run = cur if hay else []
    s = []
    for h in run:
        if _txt(h): s.append(str(h)); continue
        if not isinstance(h, Tag) or h.name in IGNORA or (h.name in DROP and h.name != 'svg'): continue
        if h is c: continue
        if h is top:
            s.append(_flujo(h, fuera=c)); continue
        s.append(_flujo_tag(h))
    return re.sub(r'\s+', '', ''.join(s))


def _flujo_tag(h):
    """texto en línea de un elemento en línea (sin sus bloques anidados)."""
    tmp = []
    def rec(n):
        for x in n.children:
            if _txt(x): tmp.append(str(x)); continue
            if not isinstance(x, Tag) or x.name in IGNORA or (x.name in DROP and x.name != 'svg'): continue
            if _es_bloque(x) or x.name == 'li': continue
            rec(x)
    rec(h)
    return ''.join(tmp)


def es_pieza(t):
    """Elemento en línea sin marca propia en TipTap, con texto directo, solo contenido en línea."""
    if not isinstance(t, Tag) or t.name not in PIEZA_TAGS: return False
    if not any(_txt(c) and c.strip() for c in t.children): return False
    if any(_bloqueante(c) for c in t.children if isinstance(c, Tag)): return False
    # hijos sin texto (ícono, svg) dejarían de ser cajas aparte si TipTap… no: el estilo va en t mismo, pero su caja
    # emulada (::before) no convive con una marca; solo piezas de texto puro o con marcas
    if re.search(r'text-decoration', t.get('style') or ''): return False
    if any(isinstance(p, Tag) and p.name in DROP for p in t.parents): return False
    return True


def _marcas_vecinas(root):
    """Etiquetas-marca (em, b, strong, i…) con texto propio cuyo texto vecino (antes o después, mismo párrafo) lleva la
    MISMA marca desde otro elemento: TipTap las funde en un solo <em> («1 s2 s3 s4 s» del reloj). Esas también son piezas."""
    runs = []   # (id elemento-marca por tipo {tipo: id}, bloque)
    def rec(n, act, blq):
        for c in n.children:
            if _txt(c):
                if c.strip(): runs.append((dict(act), blq, c))
                continue
            if not isinstance(c, Tag) or c.name in IGNORA or c.name in DROP: continue
            if _es_bloque(c) or c.name == 'li':
                rec(c, {}, id(c)); continue
            a2 = dict(act)
            if c.name in MARK_TAG and not (c.name == 'a' and not c.get('href')) and c.name != 'a':
                a2[MARK_TAG[c.name]] = c
            rec(c, a2, blq)
    rec(root, {}, id(root))
    res = set()
    for k in range(len(runs)):
        act, blq, tx = runs[k]
        for tipo, el in act.items():
            if tx.parent is not el: continue                  # el elemento-marca dueño directo de este texto
            for v in (k - 1, k + 1):
                if 0 <= v < len(runs) and runs[v][1] == blq and tipo in runs[v][0] and runs[v][0][tipo] is not el \
                        and not (el in runs[v][0][tipo].parents or runs[v][0][tipo] in el.parents):
                    res.add(id(el))
    return res


def links_vecinos(root):
    """A13 · ids de <a href> cuyo hermano anterior (sin texto entre medio) es otro <a> con el MISMO href/target/rel, en
    línea (sin bloques adentro): TipTap funde las dos marcas link iguales en un solo <a> («Reservar… Enviar una
    pregunta» del kit) y el 2.º botón pierde su caja. El 2.º lleva target="_self" (= la navegación por defecto: en la
    preview no cambia nada) y así las attrs de la marca difieren."""
    res = set()
    if not A13: return res
    for a in root.find_all('a', href=True):
        if a.get('target') or any(_bloqueante(c) for c in a.children if isinstance(c, Tag)): continue
        prev = a.previous_sibling
        while prev is not None and _txt(prev) and not prev.strip(): prev = prev.previous_sibling
        if not (isinstance(prev, Tag) and prev.name == 'a' and prev.get('href') == a.get('href')): continue
        if prev.get('target') or prev.get('rel') != a.get('rel'): continue
        if any(_bloqueante(c) for c in prev.children if isinstance(c, Tag)): continue
        res.add(id(a))
    return res


def variantes(root):
    """{id(tag): 'a'|'b'} de las piezas que hay que envolver bajo root (mismo resultado sobre la fuente y su copia)."""
    res, last = {}, [None]
    mv = _marcas_vecinas(root)
    def bloque_de(t):
        for p in t.parents:
            if p is root.parent or p is None: break
            if _es_bloque(p) or p.name == 'li': return p
            if p is root: return root
        return root
    def rec(n, cur):
        for c in n.children:
            if _txt(c):
                if c.strip(): last[0] = cur
                continue
            if not isinstance(c, Tag) or c.name in IGNORA or (c.name in DROP and c.name != 'svg'): continue
            if es_pieza(c) or id(c) in mv:
                B = bloque_de(c)
                if id(c) in mv or _flujo_corrida(B, c):        # comparte su párrafo con otro texto → pieza
                    v = 'b' if last[0] == VAR_KEY['a'] else 'a'
                    if A13 and cur in VAR_KEY.values():
                        # A13 · pieza DENTRO de otra pieza (span[data-precio] dentro del small del CTA): con la misma marca
                        # la de adentro reemplaza a la de afuera y el small se parte en dos <u> («· envío incluido» suelto)
                        v = 'a' if cur == VAR_KEY['b'] else 'b'
                    elif A13 and last[0] != VAR_KEY['b'] and any(es_pieza(d) or id(d) in mv for d in c.find_all(True)):
                        # …y la de afuera va con la marca de rango MENOR (strike < textStyle/underline): así queda POR
                        # FUERA de la de adentro y su texto sigue junto en un solo nodo
                        v = 'b'
                    res[id(c)] = v; rec(c, VAR_KEY[v]); continue
            if _es_bloque(c) or c.name == 'li':
                last[0] = None; rec(c, None); last[0] = None; continue
            rec(c, cur)
    rec(root, None)
    return res


def envolver(root, src=None):
    """Marca (en el lugar) cada pieza de root con su estilo no-op (raya transparente) y pasa cada envoltorio a <mark>.
    root puede ser una copia de `src` (nodo de la fuente, misma forma): las decisiones se toman sobre src (BLOQ usa
    ids de la fuente) y se aplican a la copia por posición. Devuelve cuántos nodos tocó."""
    ts = [root] + root.find_all(True)
    fs = ([src] + src.find_all(True)) if src is not None else None
    if fs is None or len(fs) != len(ts) or any(a.name != b.name for a, b in zip(fs, ts)):
        fs = ts
    vs0 = variantes(fs[0]); ws0 = envoltorios(fs[0]); bq0 = bloques_env(fs[0]); lv0 = links_vecinos(fs[0])
    vs = {id(t): vs0[id(f)] for f, t in zip(fs, ts) if id(f) in vs0}
    ws = {id(t): ws0[id(f)] for f, t in zip(fs, ts) if id(f) in ws0}
    bq = {id(t) for f, t in zip(fs, ts) if id(f) in bq0}
    n = 0
    for f, t in zip(fs, ts):
        if id(f) in lv0: t['target'] = '_self'; n += 1
    for t in ts:
        v = vs.get(id(t))
        if v:
            st = (t.get('style') or '').strip().rstrip(';')
            t['style'] = (st + ';' if st else '') + VAR_STYLE[v]; n += 1
        if id(t) in ws:
            t.name = 'mark'; t['class'] = list(t.get('class') or []) + ['fz-mk']; n += 1
            if ws[id(t)] == 'b': t['data-color'] = 'transparent'
        if id(t) in bq:
            t.name = 'blockquote'; t['class'] = list(t.get('class') or []) + ['fz-bq']; n += 1
    return n


_LV = set()    # id(tag fuente) de los <a> que llevan target=_self (A13)
_VARS = {}      # id(tag fuente) → variante, del átomo que se está simulando
_ENV = {}      # id(tag fuente) -> 'a'|'b' de los envoltorios que viajan como <mark> ('b' = data-color transparent)
_BQ = set()    # id(tag fuente) de los envoltorios de bloque que viajan como <blockquote>
BLOQ = set()    # id(tag fuente) que una regla nombra por etiqueta: no se cambia de etiqueta


def preparar_selectores(hojas, sopa):
    """Nodos de la fuente que alguna regla nombra por su ETIQUETA (span.x, .cta span b, small…): ese nodo NO puede
    cambiar de etiqueta (la regla dejaría de pegarle en la preview). Por cada selector y cada compuesto con tipo de
    PIEZA_TAGS, el prefijo del selector hasta ese compuesto se evalúa sobre la fuente (soupsieve)."""
    BLOQ.clear()
    for _k, _f, txt in hojas:
        for r in tinycss2.parse_stylesheet(txt, skip_comments=True, skip_whitespace=True):
            pres = []
            def junta(rr):
                for x in rr:
                    if x.type == 'qualified-rule': pres.append(tinycss2.serialize(x.prelude))
                    elif x.type == 'at-rule' and x.content is not None and x.lower_at_keyword in ('media', 'supports', 'layer', 'container'):
                        junta(tinycss2.parse_rule_list(x.content, skip_comments=True, skip_whitespace=True))
            junta([r])
            for pre in pres:
                for sel in _split_top(pre):
                    sel = re.sub(r'::?[\w-]+(\([^)]*\))?', lambda m: m.group(0) if m.group(0).startswith((':not', ':is', ':where', ':has', ':nth')) else '', sel)
                    partes = re.split(r'(\s*[>+~]\s*|\s+)', sel.strip())
                    for k in range(0, len(partes), 2):
                        m = re.match(r'^([a-zA-Z][\w-]*)', partes[k] or '')
                        if not m or m.group(1).lower() not in (PIEZA_TAGS | BQ_TAGS): continue
                        pref = ''.join(partes[:k + 1]).strip()
                        try:
                            for h in sopa.select(pref): BLOQ.add(id(h))
                        except Exception:
                            pass


def envoltorios(root):
    """Contenedores en línea sin texto propio con ≥2 hijos de texto (span.cta-texto: b + small; span.dato): TipTap los
    borra y su caja (grilla b/small) se pierde. Viajan como <mark class="… fz-mk"> (TipTap conserva la marca highlight,
    de rango bajo: queda POR FUERA de bold/underline, así envuelve a sus piezas)."""
    res = {}
    for t in root.find_all(True):
        if t.name not in PIEZA_TAGS or t.name in ('td', 'th'): continue
        if any(_txt(c) and c.strip() for c in t.children): continue
        if any(isinstance(p, Tag) and (p.name in DROP or id(p) in res) for p in t.parents): continue
        if t.find('a') is not None or t.find('mark') is not None: continue
        if sum(1 for c in t.children if isinstance(c, Tag) and _tt(c)) < 2: continue
        if any(_bloqueante(c) for c in t.children if isinstance(c, Tag)): continue
        if id(t) in BLOQ: continue
        prev = t.find_previous_sibling(lambda x: isinstance(x, Tag) and _tt(x))
        # dos marcas vecinas iguales se fundirían: la segunda lleva data-color (attrs distintas)
        res[id(t)] = 'b' if (prev is not None and res.get(id(prev)) == 'a') else 'a'
    return res


BQ_TAGS = {'div', 'section', 'article', 'aside', 'header', 'footer', 'nav', 'figure', 'figcaption', 'main', 'address',
           'hgroup', 'fieldset', 'form'}


def bloques_env(root):
    """Contenedores de BLOQUE sin texto propio con >=2 hijos que dan bloque (div.g-kpis con 4 tarjetas, div.g-col):
    TipTap los vuelve transparentes y su caja (grilla, columna, fondo) se pierde. Viajan como
    <blockquote class="... fz-bq">: TipTap conserva blockquote (nodo de bloque con block+ adentro, anidable)."""
    res = set()
    for t in root.find_all(True):
        if t.name not in BQ_TAGS: continue
        if any(_txt(c) and c.strip() for c in t.children): continue
        if any(isinstance(p, Tag) and p.name in DROP for p in t.parents): continue
        if sum(1 for c in t.children if isinstance(c, Tag) and _bloqueante(c)) < 1: continue
        tmp = []
        _bloques(list(t.children), tmp)                 # párrafos/bloques que TipTap arma adentro (svg suelto incluido)
        if len(tmp) < 2: continue
        if any(isinstance(c, Tag) and c.name in ('ul', 'ol') for c in t.children): continue
        if id(t) in BLOQ: continue
        res.add(id(t))
    return res


def _runs(nodos, marks, out):
    """Contenido en línea → lista de (texto|'BR', marcas[(nombre, key, src)], es_svg)."""
    for n in nodos:
        if _txt(n):
            out.append((str(n), marks, False)); continue
        if not isinstance(n, Tag) or n.name in IGNORA: continue
        if n.name == 'svg':
            for s in n.find_all(string=True):
                if _txt(s) and not any(isinstance(p, Tag) and p.name in IGNORA for p in s.parents):
                    out.append((str(s), marks, True))
            continue
        if n.name in DROP: continue
        if n.name == 'br':
            out.append(('BR', marks, False, n)); continue
        ms = []
        if n.name in MARK_TAG and not (n.name == 'a' and not n.get('href')):
            nm = MARK_TAG[n.name]
            key = (n.get('href'), n.get('target') or ('_self' if id(n) in _LV else None), n.get('rel')) if nm == 'link' else None
            ms.append((nm, key, n))
        elif id(n) in _ENV:
            ms.append(('highlight', _ENV[id(n)], n))
        if n.name == 'span' and (n.has_attr('style') or id(n) in _VARS):
            ms.append(('textStyle', _key_style(n.get('style', '')), n))   # span con style (propio o de pieza)
        if id(n) in _VARS:
            ms.append((VAR_KEY[_VARS[id(n)]], None, n))                  # raya transparente de la pieza
        if not ms:
            _runs(n.children, marks, out); continue
        nuevas = [x for x in marks if x[0] not in [y[0] for y in ms]] + ms   # la marca interna del mismo tipo reemplaza
        _runs(n.children, nuevas, out)


def _render(runs):
    """Serializador de ProseMirror: marcas por rango, se mantienen abiertas mientras el texto siguiente las comparta."""
    # espacios: colapsar, sin espacio al principio, sin doble espacio, sin espacio final
    limpio, prev_esp = [], True
    for r in runs:
        t = r[0]
        if t == 'BR':
            limpio.append(r); prev_esp = True; continue
        t = re.sub(r'\s+', ' ', t)
        if prev_esp: t = t.lstrip(' ')
        if not t: continue
        prev_esp = t.endswith(' ')
        limpio.append((t,) + tuple(r[1:]))
    while limpio and limpio[-1][0] != 'BR':
        t = limpio[-1][0].rstrip(' ')
        if t: limpio[-1] = (t,) + tuple(limpio[-1][1:]); break
        limpio.pop()
    top, pila = [], []
    for r in limpio:
        ms = sorted(r[1], key=lambda x: RANGO[x[0]])
        k = 0
        while k < len(pila) and k < len(ms) and pila[k][0][:2] == ms[k][:2]: k += 1
        del pila[k:]
        for m in ms[k:]:
            o = O(MARK_OUT[m[0]], m[2])
            o.ff = m[0] == 'textStyle' and m[1][1] is not None
            o.hl = m[0] == 'highlight' and m[1] == 'b'
            (pila[-1][1].kids if pila else top).append(o); pila.append((m, o))
        dest = pila[-1][1].kids if pila else top
        if r[0] == 'BR':
            dest.append(O('br', r[3]))
        else:
            dest.append(r[0])
    # una pieza que sale como dos marcas (span con style → textStyle + underline): el nodo fuente va a la de adentro
    def interna(lista):
        for o in lista:
            if not isinstance(o, O): continue
            ks = [k for k in o.kids if isinstance(k, O)]
            if o.src is not None and any(k.src is o.src for k in ks):
                o.src, o.syn = None, True
            interna(o.kids)
    interna(top)
    return top, all(r[2] for r in limpio if r[0] != 'BR') and any(r[0] != 'BR' for r in limpio)


def _inline(nodos, out):
    """Contenido en línea → lista de O/str en `out` (forma serializada de TipTap). Devuelve True si es solo texto de svg."""
    runs = []
    _runs(nodos, [], runs)
    kids, solo_svg = _render(runs)
    out.extend(kids)
    return solo_svg


def _limpiar(kids):
    while kids and isinstance(kids[0], str) and not kids[0].strip(): kids.pop(0)
    while kids and isinstance(kids[-1], str) and not kids[-1].strip(): kids.pop()
    return kids


def _flush(corrida, out):
    if not any(_tt(n) or (isinstance(n, Tag) and n.name == 'br') for n in corrida):
        corrida.clear(); return
    elems = [n for n in corrida if isinstance(n, Tag) and n.name not in DROP and (_tt(n) or n.name == 'br')]
    sueltos = [n for n in corrida if _txt(n) and n.strip()]
    if len(elems) == 1 and not sueltos and elems[0].name not in MARK_TAG and elems[0].name != 'br' \
            and id(elems[0]) not in _VARS and id(elems[0]) not in _ENV and not (elems[0].name == 'span' and elems[0].has_attr('style')):
        p = O('p', elems[0])                          # p que representa al único elemento en línea (label, span…)
        p.oculto = _inline(elems[0].children, p.kids)
    else:
        p = O('p', None, syn=True); p.oculto = _inline(corrida, p.kids)
        if p.oculto:
            svs = [n for n in corrida if isinstance(n, Tag) and _tt(n)]
            if len(svs) == 1: p.caja = svs[0]                 # el svg suelto es la caja de este párrafo
    _limpiar(p.kids)
    out.append(p); corrida.clear()


def _bloques(nodos, out):
    corrida = []
    for n in nodos:
        if _txt(n):
            corrida.append(n); continue
        if not isinstance(n, Tag) or n.name in IGNORA: continue
        if n.name in DROP and n.name != 'svg': continue
        if n.name in ('ul', 'ol'):
            _flush(corrida, out); out.append(_lista(n)); continue
        if n.name in BLOCKS:
            _flush(corrida, out)
            if n.name == 'blockquote':
                o = O('blockquote', n); _bloques(n.children, o.kids)
                if not o.kids: o.kids.append(O('p', None, syn=True))
            else:
                o = O(n.name, n); o.oculto = _inline(n.children, o.kids); _limpiar(o.kids)
            out.append(o); continue
        if n.name in BLOCK_TAGS:
            _flush(corrida, out)
            if id(n) in _BQ:
                o = O('blockquote', n); _bloques(n.children, o.kids)     # envoltorio de bloque (A7)
                if not o.kids: o.kids.append(O('p', None, syn=True))
                out.append(o)
            elif any(_bloqueante(c) for c in n.children if isinstance(c, Tag)):
                _bloques(n.children, out)            # contenedor con bloques adentro: transparente
            elif _tt(n):
                o = O('p', n); o.oculto = _inline(n.children, o.kids); _limpiar(o.kids); out.append(o)
                if o.oculto: o.caja = n
            continue
        corrida.append(n)                             # en línea (marcas, label, span, small, svg…)
    _flush(corrida, out)


def _lista(n):
    o = O(n.name, n)
    for li in [c for c in n.children if isinstance(c, Tag) and c.name == 'li']:
        x = O('li', li); _bloques(li.children, x.kids)
        if not x.kids: x.kids.append(O('p', None, syn=True))
        ps = [k for k in x.kids if isinstance(k, O)]
        if len(ps) == 1 and ps[0].tag == 'p' and ps[0].syn and not ps[0].oculto:
            # li con solo texto en línea: TipTap lo deja li>p y el texto vive en el p → la caja del li va al p
            ps[0].src, ps[0].syn = li, False
            x.src, x.syn = None, True
        o.kids.append(x)
    return o


def simular(e):
    """Forma TipTap del átomo e. Devuelve (raiz, hijos): raiz = nodo fuente que queda representado por div.tiptap
    (o None), hijos = lista de O de primer nivel."""
    global _VARS, _ENV, _BQ, _LV
    _LV = links_vecinos(e)
    _VARS = variantes(e)
    _ENV = envoltorios(e)
    _BQ = bloques_env(e)
    out = []
    _bloques([e], out)
    raiz = None
    if not any(o.src is e for o in _todos(out)):
        raiz = e                                      # el átomo no tiene par propio: lo representa el div.tiptap
    if not out: out.append(O('p', None, syn=True))
    return raiz, out


def _todos(lista):
    for o in lista:
        if isinstance(o, O):
            yield o
            yield from _todos(o.kids)


def html_sim(lista):
    """HTML de la simulación (mismo formato que fiel/lienzo/sonda-tiptap.js, para validar)."""
    s = ''
    for o in lista:
        if isinstance(o, str): s += re.sub(r'\s+', ' ', o); continue
        if o.tag == 'br': s += '<br></br>'; continue
        c = ''
        if o.tag in ('ul', 'ol'):
            cl = [k for k in (o.src.get('class') or [])] if o.src is not None else []
            c = f' class="{" ".join(cl + ["fz-n"])}"' if cl else ' class="list-disc"'
        s += f'<{o.tag}{c}>' + html_sim(o.kids) + f'</{o.tag}>'
    return s


# ============================================================== 2. especificidad y selectores
def _split_top(s, sep=','):
    out, buf, d = [], '', 0
    for ch in s:
        if ch in '([': d += 1
        elif ch in ')]': d -= 1
        if ch == sep and d == 0: out.append(buf); buf = ''; continue
        buf += ch
    out.append(buf)
    return [x.strip() for x in out if x.strip()]


def especificidad(sel):
    a = b = c = 0
    i, n = 0, len(sel)
    while i < n:
        ch = sel[i]
        if ch == '\\': i += 2; continue
        if ch == '#':
            a += 1; i += 1
            while i < n and re.match(r'[\w-]', sel[i]): i += 1
            continue
        if ch == '.':
            b += 1; i += 1
            while i < n and re.match(r'[\w-]', sel[i]): i += 1
            continue
        if ch == '[':
            b += 1; d = 1; i += 1
            while i < n and d:
                if sel[i] == '[': d += 1
                elif sel[i] == ']': d -= 1
                i += 1
            continue
        if ch == ':':
            pe = sel.startswith('::', i)
            j = i + (2 if pe else 1)
            k = j
            while k < n and re.match(r'[\w-]', sel[k]): k += 1
            nombre = sel[j:k].lower()
            arg = None
            if k < n and sel[k] == '(':
                d = 1; m = k + 1
                while m < n and d:
                    if sel[m] == '(': d += 1
                    elif sel[m] == ')': d -= 1
                    m += 1
                arg = sel[k + 1:m - 1]; k = m
            if pe or nombre in ('before', 'after', 'first-line', 'first-letter'):
                c += 1
            elif nombre == 'where':
                pass
            elif nombre in ('is', 'not', 'has', 'matches') and arg is not None:
                m = max((especificidad(x) for x in _split_top(arg)), default=(0, 0, 0))
                a += m[0]; b += m[1]; c += m[2]
            elif nombre in ('nth-child', 'nth-last-child') and arg and ' of ' in arg:
                b += 1
                m = max((especificidad(x) for x in _split_top(arg.split(' of ', 1)[1])), default=(0, 0, 0))
                a += m[0]; b += m[1]; c += m[2]
            else:
                b += 1
            i = k; continue
        if re.match(r'[a-zA-Z]', ch) and (i == 0 or sel[i - 1] in ' >+~(,'):
            c += 1
            while i < n and re.match(r'[\w-]', sel[i]): i += 1
            continue
        i += 1
    return (a, b, c)


def relleno(spec):
    a, b, c = spec
    return ':not(#zq)' * a + ':not(.zq)' * b + ':not(zq)' * c


# ============================================================== 3. CSS
def _reglas(hojas, K, log):
    """Recorre las hojas en orden → (condición @container|None, selector, decls_txt crudo, base_dir)."""
    import lienzo
    def rec(txt, conds, base):
        for r in tinycss2.parse_stylesheet(txt, skip_comments=True, skip_whitespace=True):
            if r.type == 'qualified-rule':
                pre = tinycss2.serialize(r.prelude).strip()
                if re.match(r'^(from|to|\d)', pre): continue
                yield conds, pre, tinycss2.serialize(r.content), base
            elif r.type == 'at-rule':
                k = r.lower_at_keyword
                pre = tinycss2.serialize(r.prelude).strip()
                if k == 'media':
                    cq = lienzo.media_a_container(pre)
                    if cq is None: continue
                    yield from rec(tinycss2.serialize(r.content), conds + ([('container', cq)] if cq else []), base)
                elif k in ('supports', 'layer'):
                    yield from rec(tinycss2.serialize(r.content), conds + [(k, pre)], base)
    for kind, f, txt in hojas:
        yield from rec(txt, [], f.parent)


def _envolver(conds, regla):
    for k, v in reversed(conds):
        regla = (f'@container lienzo {v}' if k == 'container' else f'@{k} {v}') + '{' + regla + '}'
    return regla


# html.parser pasa a minúsculas etiquetas y atributos; dentro de un data: URI el svg es XML (distingue mayúsculas):
# `viewbox` o `lineargradient` no existen ahí y el dibujo sale sin escala ni degradé. Se devuelven a su forma camelCase.
SVG_CAMEL = ['viewBox', 'preserveAspectRatio', 'gradientUnits', 'gradientTransform', 'patternUnits', 'patternTransform',
             'patternContentUnits', 'clipPathUnits', 'stdDeviation', 'spreadMethod', 'markerWidth', 'markerHeight',
             'markerUnits', 'refX', 'refY', 'textLength', 'lengthAdjust', 'startOffset', 'maskUnits', 'maskContentUnits',
             'filterUnits', 'primitiveUnits', 'attributeName', 'attributeType', 'repeatCount', 'repeatDur', 'keyTimes',
             'keySplines', 'keyPoints', 'calcMode', 'baseFrequency', 'numOctaves', 'pathLength', 'tableValues',
             'kernelMatrix', 'surfaceScale', 'specularExponent', 'diffuseConstant', 'xChannelSelector', 'yChannelSelector',
             'linearGradient', 'radialGradient', 'clipPath', 'textPath', 'foreignObject', 'animateTransform',
             'animateMotion', 'feGaussianBlur', 'feOffset', 'feColorMatrix', 'feBlend', 'feFlood', 'feComposite',
             'feMerge', 'feMergeNode', 'feDropShadow', 'feMorphology', 'feTurbulence', 'feDisplacementMap',
             'feComponentTransfer', 'feFuncA', 'feFuncR', 'feFuncG', 'feFuncB', 'feImage', 'feTile', 'feSpecularLighting',
             'feDiffuseLighting', 'fePointLight', 'feSpotLight', 'feDistantLight', 'feConvolveMatrix']


def _svg_camel(s):
    for k in SVG_CAMEL:
        s = re.sub(r'(?<=[\s<])(/?)' + k.lower() + r'(?=[\s=>/])', lambda m: m.group(1) + k, s)
    return s


def _vb(sv):
    return sv.get('viewBox') or sv.get('viewbox')


def _url_svg(sv):
    s = _svg_camel(str(sv))
    if 'xmlns=' not in s: s = s.replace('<svg', '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    s = re.sub(r'\s+', ' ', s)
    return 'url("data:image/svg+xml,' + quote(s, safe=' =:/;,.-_#()\'') .replace('"', "'") + '")'


# A8 · (selector de la FUENTE, declaraciones para su nodo en el lienzo). Reloj-sos «1 s…4 s»: en la fuente cada `em` va
# absoluto (right:0; top:20px) dentro de su `i` (barra de 14 px, columna de la grilla 4×1fr, gap 6). TipTap funde los 4 `i`
# en un solo <em> (italic, display:contents) → las piezas s/u caen como items de la grilla del <mark>: se alinean a la
# derecha de su columna y bajan 20 px sin ocupar alto (la grilla mide 14 como en la fuente). Las barras van de fondo.
_BARRA = 'rgba(255,255,255,.16)'
AJUSTES = [
    ('.g-sos-seg i > em', 'position:relative!important;top:20px!important;right:auto!important;left:auto!important;'
                          'justify-self:end!important;align-self:start!important'),
    ('.g-sos-seg', f'grid-auto-rows:14px!important;background:linear-gradient(to right,{_BARRA} 0 calc(25% - 4.5px),'
                   f'transparent 0 calc(25% + 1.5px),{_BARRA} 0 calc(50% - 3px),transparent 0 calc(50% + 3px),'
                   f'{_BARRA} 0 calc(75% - 1.5px),transparent 0 calc(75% + 4.5px),{_BARRA} 0) 0 0/100% 14px no-repeat!important'),
]

# A15 · .ce-ir (fichas, «Los otros equipos del kit»): TipTap borra el <span class="ce-ir"> (círculo blanco 54 px con la
# flecha svg) y deja solo su <em>Abrir</em> (max-width:0, invisible). El círculo se dibuja sobre ese <em>: mismo tamaño,
# fondo blanco y la flecha como fondo svg en la posición del svg de la fuente (padding derecho 15 px; 12 en ≤640).
_FLECHA_CE = ('url("data:image/svg+xml,' + quote("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' width='20' height='20'>"
              "<path d='M5 12h13m-5-6 6 6-6 6' fill='none' stroke='#0A2B4E' stroke-width='2.2' stroke-linecap='round' "
              "stroke-linejoin='round'/></svg>", safe=" =:/;,.-_#()'") + '")')
AJUSTES_A15 = [
    ('.ce-ir > em', 'display:block!important;margin-left:auto!important;flex:none!important;box-sizing:border-box!important;'
                    'width:54px!important;min-width:54px!important;max-width:none!important;height:54px!important;'
                    'padding:0!important;border-radius:999px!important;opacity:1!important;overflow:hidden!important;'
                    + ('position:relative!important;font-size:0!important;line-height:0!important;color:transparent!important;background:#fff!important'
                       if A16 else 'text-indent:200px!important;white-space:nowrap!important;color:transparent!important;'
                                   f'background:#fff {_FLECHA_CE} right 15px center/20px 20px no-repeat!important')), 
    ('.ce-ir > em', 'width:46px!important;min-width:46px!important;height:46px!important;'
                    + ('' if A16 else 'background-position:right 12px center!important'), '(max-width:640px)'), 
]
# A16 · la flecha del círculo .ce-ir va en ::after (en la fuente es un <svg> hijo, no un fondo del círculo): así el círculo
# queda blanco liso como en la preview, y el texto «Abrir» (oculto en la fuente: max-width:0, opacity:0) no deja caja
# (con text-indent quedaba una caja de texto fuera del círculo y fuera del lienzo a 768). (selector, pseudo, decl, cond)
AJUSTES_PE_A16 = [
    ('.ce-ir > em', '::after', f'content:""!important;position:absolute!important;top:50%!important;right:15px!important;'
                               f'width:20px!important;height:20px!important;margin-top:-10px!important;'
                               f'background:{_FLECHA_CE} center/20px 20px no-repeat!important', None),
    ('.ce-ir > em', '::after', 'right:12px!important', '(max-width:640px)'),
]


def _pad_h(dec):
    """A14 · padding-left/right (longhand o shorthand) de una lista de declaraciones → 'margin-left:…;margin-right:…'."""
    L = R = None
    for k, v in re.findall(r'(?:^|;)\s*(padding(?:-left|-right)?)\s*:\s*([^;]+)', dec):
        v = v.replace('!important', '').strip()
        if k == 'padding':
            p = v.split()
            if not p or len(p) > 4: continue
            R = p[1] if len(p) > 1 else p[0]
            L = p[3] if len(p) == 4 else R
        elif k == 'padding-left': L = v
        else: R = v
    out = [f'margin-{lado}:{v}!important' for lado, v in (('left', L), ('right', R))
           if v and re.fullmatch(r'[\d.]+(px|em|rem)?', v) and float(re.match(r'[\d.]+', v).group()) > 0]
    return ';'.join(out)


def _subj_fuera_de_atomos(sel):
    """A14 · regla de la fuente copiada tal cual al lienzo (lienzo.portar_lienzo) cuyo sujeto lleva :not(...): TipTap
    borra las clases, así que `a:not(.cta)` matchea el <a> del botón dentro del átomo (kit sección 4: texto celeste
    #a9dcff del link de .s-consulta encima del CTA). Dentro de átomos y listas manda el trasplante nodo a nodo
    (que evalúa la regla sobre el DOM de la fuente): la copia cruda se excluye ahí, sin sumar especificidad."""
    m = PSEUDO_EL.search(sel)
    base, pe = (sel[:m.start()], sel[m.start():]) if m else (sel, '')
    prof, ult = 0, 0
    for i, ch in enumerate(base):
        if ch in '([': prof += 1
        elif ch in ')]': prof -= 1
        elif prof == 0 and ch in ' >+~': ult = i + 1
    suj = base[ult:]
    while ':where(' in suj:   # los :where(...) del compilador (fz-n, fz-i) no cuentan: quitar el grupo entero
        i = suj.index(':where('); j, d = i + 7, 1
        while j < len(suj) and d:
            d += {'(': 1, ')': -1}.get(suj[j], 0); j += 1
        suj = suj[:i] + suj[j:]
    if '.tiptap' in base or ':not(' not in re.sub(r':not\(\.?zq\)', '', suj): return sel
    return base + ':where(:not(:is(.fz-atomo,.fz-uno.fz-ul,.fz-uno.fz-ol)>div>.tiptap *))' + pe


class Atomos:
    def __init__(self, C, K, log):
        self.C, self.K, self.log = C, K, log
        self._a15 = set()      # A15: reglas display:contents ya emitidas
        self.mapa = {}         # id(tag fuente) → [selector camino en el lienzo]
        self.tags = {}         # id → Tag
        self.base = []         # reglas base (reset + UA de la etiqueta fuente)
        self.pseudo = {}       # id(tag perdido) → (selector camino del padre, '::before'|'::after')
        self.slots = set()     # (id(tag padre), pseudo) ocupados por una caja emulada
        self.imgs = {}         # id(img/svg interior) → (id tag perdido)
        self.tam = {}          # id(img interior) → {prop: (spec, orden, valor)}
        self.n_atomos = self.n_listas = 0
        # caminos de textos con caja: el puente de lienzo.py `#previewer .fz-uno>div>.tiptap>*{margin:0!important…}`
        # (1,2,1) les ganaba a las reglas trasplantadas (1,1,0 para `.pie-legal`): el «©» perdía su margin-top 36.
        # Sus reglas llevan +(0,2,0) de refuerzo (todas igual: el orden de la fuente entre ellas no cambia).
        self.cam_caja = set()
        self.cam_ff = set()        # caminos de <span style="font-family:inherit"> (pieza variante b)
        self.cam_hl = set()        # caminos de <mark data-color="transparent"> (envoltorio variante b)
        self.pseudo_cams = set()   # (camino, pseudo) ya usados por una caja emulada
        self.minw = {}             # id(svg interior) → (camino, pseudo) de la caja que toma su min-width
        self.n_piezas = 0
        self.celdas = {}           # id(td/th) → (camino del <p> de la tabla, nº de columna)

    # ---------- caminos
    def registrar(self, eid, e, es_texto=False):
        cl = '.c' + eid
        raiz_tt = f'{cl}>div>.tiptap'
        es_lista = es_texto is True and e.name in ('ul', 'ol')
        if es_texto in ('caja', 'piezas'):
            # texto nativo cuya clase en la fuente le da caja (padding/ancho/borde: p.fila del «©»): en el lienzo la clase
            # cae en el envoltorio y TipTap mete un <p> adentro → el texto mide sin el padding. Envoltorio contents y la
            # caja de la fuente al <p>.
            cam_p = f'{raiz_tt}>{e.name}:nth-child(1)'
            if es_texto == 'caja' and id(e) in self._cajas():
                self.n_cajas_txt = getattr(self, 'n_cajas_txt', 0) + 1
                self.base.append(f'{PFX} {cl}{{display:contents!important}}')
                self.cam_caja.add(cam_p)
                self._poner(e, cam_p)
            elif es_texto == 'caja' and id(e) in self._flex() and any(isinstance(c, Tag) for c in e.children):
                # A7c · texto que la fuente usa como contenedor flex/grid (p.g-leyenda con 3 span): en la preview el
                # compilador deja su div>p en contents (fz-caja); en el lienzo el <p> de TipTap también, así las
                # piezas son los ítems del flex del envoltorio (si no, el gap 22 px entre ítems se perdía)
                self.base.append(f'{PFX} {cam_p}{{display:contents!important}}')
            if any(isinstance(c, Tag) and c.name != 'br' for c in e.children):
                # A6 · piezas en línea del texto (b/small/span/i con clase): mismo trasplante que en un átomo, sin la raíz
                # (las reglas de la raíz ya van al envoltorio por lienzo.py)
                _r, hijos = simular(e)
                if hijos and isinstance(hijos[0], O) and hijos[0].src is e:
                    self.n_piezas += 1
                    self._hijos(hijos[0].kids, cam_p)
            return
        if es_lista:
            self.n_listas += 1
            lista = _lista(e)
            lis = [c for c in e.children if isinstance(c, Tag) and c.name == 'li']
            for k, li in enumerate(lista.kids, 1):
                cam_li = f'{raiz_tt}>{e.name}>li:nth-child({k})'
                self.base.append(f'{PFX} {cam_li}{{display:contents!important}}')
                self.base.append(f'{PFX} {cam_li}::before,{PFX} {cam_li}::after{{content:none!important}}')
                # la caja del li de la fuente va al primer p del li del lienzo
                ps = [o for o in li.kids if isinstance(o, O)]
                if ps:
                    p0 = ps[0]; p0.src, p0.syn = lis[k - 1], False
                    for j, o in enumerate(ps, 1):
                        self._mapear(o, f'{cam_li}>{o.tag}:nth-child({j})', raiz=False)
            return
        self.n_atomos += 1
        raiz, hijos = simular(e)
        sm = e.find('summary', recursive=False) if (raiz is e and e.name == 'details') else None
        if sm is not None:
            # details (acordeón): TipTap deja tiptap>[h3 del summary, p de la respuesta]. El details va al div
            # intermedio y el summary al .tiptap (su caja flex/padding/min-height existe y el h3 queda ítem flex);
            # el `<i>` del summary sale como ::after del .tiptap.
            self._poner(e, f'{cl}>div', es_raiz=True)
            self._poner(sm, raiz_tt)
        elif raiz is not None:
            self._poner(raiz, raiz_tt, es_raiz=True)
        self._hijos(hijos, raiz_tt, raiz if sm is None else sm)
        self._cerrados(e)
        self._tablas(e)

    def _tablas(self, e):
        """Tabla de la fuente: en TipTap es UN párrafo con una pieza (<u>/<s>) por celda. Se emula con grilla: el <p>
        en display:grid con una columna por celda de la fila (ancho = el `width` de la fuente para esa celda, vía
        --fz-cN; si no tiene, 1fr) y cada celda bloque de ancho auto."""
        for T in ([e] if e.name == 'table' else []) + e.find_all('table'):
            if id(T) not in self.mapa: continue
            filas = [[c for c in tr.find_all(['td', 'th'], recursive=False)] for tr in T.find_all('tr')]
            if not filas or not filas[0]: continue
            n = len(filas[0])
            if any(len(f) != n for f in filas) or any(c.get('colspan') or c.get('rowspan') for f in filas for c in f): continue
            if not all(id(c) in self.mapa for f in filas for c in f): continue
            camT = self.mapa[id(T)][0]
            cols = ' '.join(f'var(--fz-c{k},1fr)' for k in range(1, n + 1))
            self.base.append(f'{PFX} {camT}{{display:grid!important;grid-template-columns:{cols};align-items:stretch}}')
            for f in filas:
                for k, c in enumerate(f, 1):
                    self.celdas[id(c)] = (camT, k)
                    for cam in self.mapa[id(c)]:
                        self.base.append(f'{PFX} {cam}{{display:block!important;width:auto!important}}')

    def _cerrados(self, e):
        """details cerrado de la fuente: lo que no es summary no se pinta → en el lienzo display:none."""
        ocultos = set()
        for d in ([e] if e.name == 'details' else []) + e.find_all('details'):
            if d.has_attr('open'): continue
            for c in d.children:
                if not isinstance(c, Tag) or c.name == 'summary': continue
                for x in [c] + c.find_all(True):
                    ocultos.add(id(x))
                    for cam in self.mapa.get(id(x), []):
                        self.base.append(f'{PFX} {cam}{{display:none!important}}')
        # A9: atributo `hidden` de la fuente (paso 2 del pedido del kit: <fieldset data-paso="2" hidden>). TipTap lo saca
        # y la regla `fieldset[hidden]{display:none}` ya no matchea en el lienzo → display:none por camino.
        for x in ([e] if e.has_attr('hidden') else []) + e.find_all(hidden=True):
            for y in [x] + x.find_all(True):
                ocultos.add(id(y))
                for cam in self.mapa.get(id(y), []):
                    self.base.append(f'{PFX} {cam}{{display:none!important}}')
        return ocultos

    def _hijos(self, lista, cam, padre=None):
        os_ = [o for o in lista if isinstance(o, O)]
        for j, o in enumerate(os_, 1):
            if o.oculto and o.caja is not None and (j == 1 or j == len(os_)):
                # A7b: p del texto de un svg en el borde: la caja va como pseudo del PADRE (un pseudo propio del p dejaba
                # una línea con el interlineado del padre: +35 px) y el p sale del flujo sin caja medible
                ps = '::before' if j == 1 else '::after'
                if (cam, ps) not in self.pseudo_cams:
                    self.pseudo_cams.add((cam, ps))
                    c = f'{cam}>{o.tag}:nth-child({j})'
                    self.base.append(f'{PFX} {c}{{position:absolute!important;width:0!important;height:0!important;'
                                     f'overflow:hidden!important;margin:0!important;padding:0!important}}')
                    self._emular(o.caja, cam, ps, padre)
                    continue
            self._mapear(o, f'{cam}>{o.tag}:nth-child({j})', raiz=False)

    def _mapear(self, o, cam, raiz):
        if o.oculto:
            # párrafo que TipTap arma con el texto de un <svg> (la fuente no lo mide ni lo muestra como texto). Si ese
            # svg (o su contenedor sin texto visible) es una caja de la fuente, el p queda display:contents con el texto
            # en 0 y la caja se dibuja como su ::before (fondo = el svg); si no, display:none.
            if o.caja is not None:
                self.base.append(f'{PFX} {cam}{{display:contents!important;font-size:0!important;line-height:0!important;'
                                 f'color:transparent!important}}')
                self._emular(o.caja, cam, '::before', None)
            else:
                self.base.append(f'{PFX} {cam}{{display:none!important}}')
            return
        if o.hl:
            self.cam_hl.add(cam)       # <mark data-color> de TipTap: su inline (fondo/color) le gana a las reglas
        if o.ff:
            self.cam_ff.add(cam)       # <span style="font-family:…"> de TipTap: su inline le gana a las reglas
        if o.tag == 'li' and (o.syn or o.src is None):
            self.base.append(f'{PFX} {cam}::before,{PFX} {cam}::after{{content:none!important}}')
        if o.syn or o.src is None:
            vacio = not any(isinstance(k, O) or (isinstance(k, str) and k.strip()) for k in o.kids)
            self.base.append(f'{PFX} {cam}{{display:{"none" if vacio else "contents"}!important}}')
        else:
            self._poner(o.src, cam)
        self._hijos(o.kids, cam, o.src)

    def _poner(self, src, cam, es_raiz=False):
        self.mapa.setdefault(id(src), []).append(cam)
        self.tags[id(src)] = src
        t = src.name
        disp = UA_DISPLAY.get(t, 'inline' if t in INLINE_SRC else 'block')
        extra = UA_EXTRA.get(t, '')
        self.base.append(f'{PFX} :where({cam}){{margin:0;padding:0;border:0;background:none;box-shadow:none;'
                         f'font:inherit;color:inherit;text-decoration:inherit;letter-spacing:inherit;text-transform:inherit;'
                         f'list-style:none;white-space:normal;outline:0;min-height:' + ('auto' if _A25_ON[0] else '0') + ';width:auto;height:auto;'
                         f'display:{disp}' + (';' + extra if extra else '') + '}')
        st = src.get('style') if hasattr(src, 'get') else None
        if st:
            # estilo inline de la fuente (custom properties incluidas): TipTap borra el atributo; gana como inline (2 ids)
            dd = self.K.reescribir_urls(st, self.C.ruta.parent)
            import lienzo
            dd = lienzo._decls_lienzo(lienzo.unidades(self.K.decls_txt(dd, getattr(self.C, '_anim', set()))))
            if dd: self.base.append(f'{PFX}{PFX} :where({cam}):not(#zq){{{dd}}}')
        self._perdidas(src, cam)

    def _perdidas(self, src, cam):
        """Cajas sin texto que TipTap borró al principio/final de src -> ::before/::after de su par en el lienzo."""
        hs = [c for c in src.children if isinstance(c, Tag) and c.name not in ('script', 'style', 'template')]
        if A14:
            # A14 · el texto suelto también cuenta como contenido: en `<a>Cómo se usa <svg>` el svg va DESPUÉS del texto
            # (::after); mirando solo etiquetas quedaba como ::before y el texto se corría +30 px (svg 18 + gap 12)
            hs = [c for c in src.children if (isinstance(c, Tag) and c.name not in ('script', 'style', 'template'))
                  or (isinstance(c, NavigableString) and not isinstance(c, Comment) and str(c).strip())]
        def perdida(c):
            if not isinstance(c, Tag): return False
            # A12: el li de una lista NO se pierde (TipTap deja li>p aunque quede vacío, y su caja ya va a ese par);
            # emularlo además como ::before del ul metía un ítem flex de 0 px + un gap de más (pie a 390: +8 px)
            if A12B and c.name == 'li' and src.name in ('ul', 'ol'): return False
            return not _tt(c) and not (c.name == 'br')
        def candidata(c):
            return perdida(c) and c.name not in ('input', 'select', 'textarea')
        ini = []
        for c in hs:
            if not perdida(c): break
            ini.append(c)
        fin = []
        for c in reversed(hs):
            if not perdida(c) or c in ini: break
            fin.append(c)
        for grupo, ps in ((ini, '::before'), (fin, '::after')):
            cs = [c for c in grupo if candidata(c)]
            if not cs: continue
            self._emular(cs[0], cam, ps, src)

    def _emular(self, L, cam, ps, src):
        """Dibuja la caja perdida L (img/svg o contenedor de uno) como pseudo `ps` del nodo del lienzo `cam`."""
        self.pseudo[id(L)] = (cam, ps); self.tags[id(L)] = L
        self.pseudo_cams.add((cam, ps))
        if src is not None: self.slots.add((id(src), ps))
        img = L if L.name in ('img', 'svg') else L.find(['img', 'svg'])
        dec = ['content:""', 'flex:none', 'box-sizing:border-box',
               'display:' + ('block' if L.name in BLOCK_TAGS or (L.name == 'svg' and id(L) in self._bloque_svg())
                                 else 'inline-block')]
        imp = []
        if img is not None:
            if img.name == 'img' and img.get('src'):
                u = self.K.a_biblio(img['src'], self.C.ruta.parent)
                imp += [f'background-image:url("{u}")']
            elif img.name == 'svg':
                imp += ['background-image:' + _url_svg(img)]
            imp += ['background-repeat:no-repeat', 'background-position:center']
            w, h = img.get('width'), img.get('height')
            if not (w and h) and img.name == 'svg' and _vb(img):
                vb = _vb(img).split()
                if len(vb) == 4: w, h = vb[2], vb[3]
            num = w and h and re.fullmatch(r'[\d.]+', str(w)) and re.fullmatch(r'[\d.]+', str(h))
            if img is L:
                imp += ['background-size:100% 100%']
                if num:
                    dec += ([f'width:{w}px', f'height:{h}px'] if (img.get('width') and img.get('height')) else []) + [f'aspect-ratio:{w}/{h}']
            elif self._puro(L, img):
                imp += ['background-size:100% 100%']
                self.pseudo[id(img)] = (cam, ps); self.tags[id(img)] = img
                if num: dec += [f'aspect-ratio:{w}/{h}']
            else:
                self.imgs[id(img)] = id(L); self.tags[id(img)] = img
                self.__dict__.setdefault('emu_img', {})[(cam, ps)] = imp[0].split(':', 1)[1] if imp and imp[0].startswith('background-image:') else None
                if num and img.get('width') and img.get('height'):
                    self.tam[id(img)] = {'width': ((0, 0, 0), -1, f'{w}px'), 'height': ((0, 0, 0), -1, f'{h}px')}
                else:
                    self.tam.setdefault(id(img), {})
                    # contenedor sin alto propio cuyo único contenido en flujo es el svg (div.g-lienzo>svg+tooltip):
                    # la caja toma la proporción del viewBox (si no, el pseudo mide 0 de alto)
                    if num and id(L) not in self._cajas() and not _tiene_texto(L):
                        # alto = ancho del svg (100% o su min-width si es mayor: g-lienzo con scroll) × h/w
                        dec += ['height:0', f'padding-bottom:calc(max(100%, var(--fz-minw, 0px)) * {h} / {w})']
                        self.minw[id(img)] = (cam, ps)
                        imp_bs = f'background-size:max(100%, var(--fz-minw, 0px)) auto'
                        self.base.append(f'{PFX} {cam}{ps}{{{imp_bs}!important;background-position:left top!important}}')
        sel = f'{PFX} :where({cam}){ps}'
        self.base.append(sel + '{' + ';'.join(dec) + '}')
        if imp:
            self.base.append(f'{PFX} {cam}{ps}' + '{' + ';'.join(x + '!important' for x in imp) + '}')

    def _cajas(self):
        if not hasattr(self, '_con_caja'): self._puro(None, None)
        return self._con_caja

    def _bloque_svg(self):
        """A11 · svg a los que alguna regla de la fuente les da display:block (.grafico svg). Los demás svg son inline
        como en la fuente (g-check de las gracias: con block el ::before cambiaba el lienzo — V27, 7 fallas contra 0)."""
        if not hasattr(self, '_con_bsvg'):
            self._con_bsvg = set()
            for conds, pre, cont, base in _reglas(self.K.hojas_de(self.C.html, self.C.ruta), self.K, self.log):
                if not re.search(r'(^|;)\s*display\s*:\s*block', cont): continue
                for x in _split_top(pre):
                    x = PSEUDO_EL.sub('', x.strip()).strip()
                    if not x or DINAMICOS.search(x) or re.match(r'^(html)?\.js', x): continue
                    try:
                        for h in self.C.sopa.select(x):
                            if h.name == 'svg': self._con_bsvg.add(id(h))
                    except Exception:
                        pass
        return self._con_bsvg

    def _flex(self):
        """Nodos de la fuente a los que alguna regla les da display flex/grid."""
        if not hasattr(self, '_con_flex'):
            self._con_flex = set()
            for conds, pre, cont, base in _reglas(self.K.hojas_de(self.C.html, self.C.ruta), self.K, self.log):
                if not re.search(r'(^|;)\s*display\s*:\s*(inline-)?(flex|grid)', cont): continue
                for x in _split_top(pre):
                    x = PSEUDO_EL.sub('', x.strip()).strip()
                    if not x or DINAMICOS.search(x) or re.match(r'^(html)?\.js\b', x): continue
                    try:
                        for h in self.C.sopa.select(x): self._con_flex.add(id(h))
                    except Exception:
                        pass
        return self._con_flex

    def _puro(self, L, img):
        """L solo envuelve a img (a.logo>img): sin reglas propias de caja → la caja la da la imagen."""
        if not hasattr(self, '_con_caja'):
            self._con_caja = set()
            for conds, pre, cont, base in _reglas(self.K.hojas_de(self.C.html, self.C.ruta), self.K, self.log):
                if not re.search(r'(^|;)\s*(width|height|padding[\w-]*|min-width|min-height)\s*:', cont): continue
                for x in _split_top(pre):
                    x = PSEUDO_EL.sub('', x.strip()).strip()
                    if not x or DINAMICOS.search(x): continue
                    try:
                        for h in self.C.sopa.select(x): self._con_caja.add(id(h))
                    except Exception: pass
        if L is None: return False
        hs = [c for c in L.children if isinstance(c, Tag)]
        if hs != [img]: return False
        return id(L) not in self._con_caja

    # ---------- trasplante
    def css(self):
        K = self.K
        hojas = K.hojas_de(self.C.html, self.C.ruta)
        out_reglas, n = [], 0
        anim = getattr(self.C, '_anim', set())
        # imágenes nativas (c-image): en el lienzo la clase de la fuente cae en div.image-container (no reemplazado).
        # En la fuente `img{max-width:100%}` hace que un `width:200px` sea comprimible en el min-content (grilla 1fr del
        # pie: 143,9 px); en el contenedor suma 200 fijos (+56 en todo el pie a 390). → `width:min(V,100%)` en el lienzo.
        img_comp = any(re.fullmatch(r'\s*img\s*', pre) and re.search(r'max-width\s*:\s*100%', cont)
                       for _c, pre, cont, _b in _reglas(hojas, K, self.log))
        import lienzo as _L
        for orden, (conds, pre, cont, base) in enumerate(_reglas(hojas, K, self.log)):
            sels_ok = {}
            cols_ok = {}
            minw_ok = {}
            pad_ok = {}
            for s in _split_top(pre):
                if DINAMICOS.search(s): continue
                s0 = s.strip()
                if re.match(r'^(html)?\.js\b', s0) or re.match(r'^html\.js\b', s0) or s0.startswith(':root.js'): continue
                pe = ''
                m = PSEUDO_EL.search(s0)
                if m:
                    pe = m.group(1); s0 = s0[:m.start()].strip()
                    if pe in (':before', ':after'): pe = ':' + pe
                if not s0 or s0.endswith(('>', '+', '~')): continue
                variantes = [(None, None)]
                if CL_SCRIPT.search(s0):
                    est = getattr(self.C, '_estados', {})
                    if not est: continue
                    variantes = [(pr, est[pr]) for pr in PRESETS if pr in est]
                spec = especificidad(s.strip())
                oculta = bool(re.search(r'(^|;)\s*display\s*:\s*none', cont))
                for pr, est_pr in variantes:
                  bots = self.C.sopa.select('.botones') if pr else []
                  puestas = []
                  for k, b in enumerate(bots):
                      for c in (est_pr or {}).get(k, []):
                          if c not in (b.get('class') or []): b['class'] = list(b.get('class') or []) + [c]; puestas.append((b, c))
                  try:
                      hits = self.C.sopa.select(s0)
                  except Exception:
                      hits = []
                  for b, c in puestas: b['class'] = [x for x in b['class'] if x != c]
                  if img_comp and not pe and pr is None:
                      for h in hits:
                          if h.name != 'img' or id(h) in self.tags or 'fz-atomo' in str(h.find_parent(class_='fz-atomo') or ''): continue
                          if any(id(a) in self.tags for a in h.parents): continue
                          if A15:
                              # A15 · `… img{width:62%}` o `{height:118%}`: en la fuente el % se mide contra el padre (grilla
                              # .pasos-visual, figura .sirve-foto con aspect-ratio). En el lienzo el img va dentro de
                              # div.image-container (alto auto, ancho del área): el alto % no funciona y el img queda a la
                              # izquierda. Sin caja propia el contenedor deja que el % se mida contra el mismo padre.
                              pcs = [(d.lower_name, tinycss2.serialize(d.value).strip())
                                     for d in tinycss2.parse_declaration_list(cont, skip_comments=True, skip_whitespace=True)
                                     if d.type == 'declaration' and d.lower_name in ('width', 'height', 'max-width', 'max-height')]
                              if any('%' in v and not (k in ('width', 'max-width') and v == '100%') for k, v in pcs):
                                  sl15 = _L.selector_lienzo(s0, K)
                                  if sl15 and re.search(r'(^|[\s>])img$', sl15):
                                      sc15 = re.sub(r'img$', ':is(.image-container.fz-img)', sl15)
                                      for r15 in (f'{sc15}{{display:contents!important}}',):
                                          r15 = _envolver(conds, r15)
                                          if r15 not in self._a15: out_reglas.append(r15); self._a15.add(r15); n += 1
                          for d in tinycss2.parse_declaration_list(cont, skip_comments=True, skip_whitespace=True):
                              if d.type != 'declaration' or d.lower_name != 'width': continue
                              v = tinycss2.serialize(d.value).strip()
                              pct = v == '100%'   # A12: solo `… img{width:100%}` (otro % se aplicaría dos veces: img dentro del div)
                              if not pct and (not re.search(r'\d(px|em|rem|vw|cqw)\b', v) or '%' in v or 'min(' in v): continue
                              sl = _L.selector_lienzo(s0, K)
                              if not sl: continue
                              if pct:
                                  # A12: en el lienzo la imagen va en div.image-container y, sin ancho propio, ese div queda
                                  # con el ancho natural de la imagen: en una grilla fr empuja la otra columna (kit bloques
                                  # 3-4: +890/+647 px). El % va también al contenedor (el img ya lo recibe por el trasplante).
                                  if A12 and re.search(r'(^|[\s>])img$', sl):
                                      sl_c = re.sub(r'img$', ':is(.image-container.fz-img)', sl)
                                      out_reglas.append(_envolver(conds, f'{sl_c}{{width:{v}!important}}')); n += 1
                                  break
                              v = _L.unidades(v)
                              hv = ''
                              for d2 in tinycss2.parse_declaration_list(cont, skip_comments=True, skip_whitespace=True):
                                  if d2.type == 'declaration' and d2.lower_name == 'height':
                                      v2 = tinycss2.serialize(d2.value).strip()
                                      if re.fullmatch(r'\d+(\.\d+)?px', v2): hv = f';height:{v2}!important;aspect-ratio:auto!important'
                              if re.search(r'(^|[\s>])img$', sl):
                                  sl_c = re.sub(r'img$', ':is(.image-container.fz-img)', sl)
                              else:
                                  sl_c = f'{sl}:is(.image-container)'; hv = ''
                              if _A22_ON[0] and re.search(r'(^|;)\s*(flex\s*:\s*none|flex-shrink\s*:\s*0)\b', cont):
                                  hv += ';flex-shrink:0!important'
                              out_reglas.append(_envolver(conds, f'{sl_c}{{width:min({v},100%)!important{hv}}}')); n += 1
                          break
                  for h in hits:
                      hid_ = id(h)
                      if A14 and not pe and hid_ not in self.mapa and hid_ not in self.pseudo:
                          # A14 · envoltorio que TipTap borra (span.cta-texto) con un solo hijo con par: su padding
                          # horizontal pasa como margin al hijo (sin esto el botón queda 4 px más angosto)
                          hk = [c for c in h.children if isinstance(c, Tag)]
                          if len(hk) == 1 and id(hk[0]) in self.mapa:
                              pad_ok.setdefault((spec, pr), []).extend(self.mapa[id(hk[0])])
                      if hid_ in self.celdas and not pe:
                          cols_ok.setdefault((spec, pr), set()).add(self.celdas[hid_])
                      if hid_ in self.minw and not pe:
                          minw_ok.setdefault((spec, pr), set()).add(self.minw[hid_])
                      if hid_ in self.imgs and not pe and not conds and pr is None:
                          self._tam(hid_, spec, orden, cont)
                      if not pe and hid_ in self.pseudo:
                          cam, ps = self.pseudo[hid_]
                          sels_ok.setdefault((spec, ps, pr), []).append(cam)
                      if oculta and not pe and hid_ not in self.mapa and hid_ not in self.pseudo:
                          # nodo sin par (span que TipTap borró) que la fuente oculta → ocultar sus descendientes con par
                          for d in h.find_all(True):
                              for cam in self.mapa.get(id(d), []):
                                  sels_ok.setdefault((spec, '', pr), []).append(cam)
                      if hid_ in self.mapa:
                          if pe in ('::before', '::after') and (hid_, pe) in self.slots: continue
                          if pe and pe not in ('::before', '::after', '::marker', '::placeholder', '::first-line', '::first-letter'):
                              continue
                          for cam in self.mapa[hid_]:
                              sp = (spec[0], spec[1] + 2, spec[2]) if cam in self.cam_caja else spec
                              sels_ok.setdefault((sp, pe, pr), []).append(cam)
            if not sels_ok and not cols_ok and not minw_ok and not pad_ok: continue
            dec = K.decls_txt(K.reescribir_urls(cont, base), anim)
            import lienzo
            dec = lienzo._decls_lienzo(lienzo.unidades(dec))
            # menú cerrado (visibility:hidden fuera de flujo): en el lienzo no hay JS ni :checked → display:none, que
            # pinta igual y no deja cajas invisibles que el medidor cuenta como texto de más
            if re.search(r'(^|;)visibility:hidden', dec) and re.search(r'(^|;)position:(absolute|fixed)', dec):
                dec += ';display:none'
            if not dec: continue
            for (spec, pr), cams in pad_ok.items():
                pl = _pad_h(dec)
                if not pl: continue
                cc = conds + ([('container', PRESETS[pr])] if pr else [])
                cams = list(dict.fromkeys(cams))
                out_reglas.append(_envolver(cc, f'{PFX} :where({",".join(cams)}){relleno((spec[0], spec[1] + 2, spec[2]))}{{{pl}}}')); n += 1
            mmin = re.search(r'(?:^|;)min-width:([^;!]+)', dec)
            for (spec, pr), cs in (minw_ok.items() if mmin else []):
                cc = conds + ([('container', PRESETS[pr])] if pr else [])
                for camP, psP in sorted(cs):
                    out_reglas.append(_envolver(cc, f'{PFX} :where({camP}){relleno(spec)}{psP}{{--fz-minw:{mmin.group(1)}}}')); n += 1
            mw = re.search(r'(?:^|;)width:([^;]+)', dec)
            for (spec, pr), cs in (cols_ok.items() if mw else []):
                cc = conds + ([('container', PRESETS[pr])] if pr else [])
                for camT, k in sorted(cs):
                    out_reglas.append(_envolver(cc, f'{PFX} :where({camT}){relleno(spec)}{{--fz-c{k}:{mw.group(1)}}}')); n += 1
            emu = getattr(self, 'emu_img', {})
            for (spec, pe, pr), cams in sels_ok.items():
                cams = list(dict.fromkeys(cams))
                if A14 and pe and emu:
                    # A14 · caja emulada con imagen interior (span.ce-foto>img como ::before): la url de la img va
                    # !important y su `background-image` tapaba el degradé propio de la caja (recuadros del kit sin
                    # gradiente). Se apilan: imagen arriba, degradé abajo.
                    gr = re.findall(r'(?:^|;)background(?:-image)?:((?:linear|radial|conic|repeating-[a-z]+)-gradient\(.*?\))(?=;|$)', dec)
                    for c in cams:
                        u = emu.get((c, pe))
                        if u and gr:
                            cc = conds + ([('container', PRESETS[pr])] if pr else [])
                            out_reglas.append(_envolver(cc, f'{PFX}{PFX} {c}{pe}{{background-image:{u},{gr[-1]}!important}}')); n += 1
                            self.__dict__.setdefault('emu_grad', set()).add((c, pe))
                sel = f'{PFX} :where({",".join(cams)}){relleno(spec)}{pe}'
                cc = conds + ([('container', PRESETS[pr])] if pr else [])
                out_reglas.append(_envolver(cc, sel + '{' + dec + '}')); n += 1
                hlc = [c for c in cams if c in self.cam_hl]
                if hlc:
                    imp_hl = [f'{k}:{v}!important' for k, v in re.findall(r'(?:^|;)(color|background-color|background):([^;!]+)', dec)]
                    if imp_hl:
                        out_reglas.append(_envolver(cc, f'{PFX} :where({",".join(hlc)}){relleno(spec)}{pe}{{{";".join(imp_hl)}}}')); n += 1
                ffc = [c for c in cams if c in self.cam_ff]
                mff = re.search(r'(?:^|;)font-family:([^;]+)', dec) if ffc else None
                if mff and '!important' not in mff.group(1):
                    # la pieza variante b es <span style="font-family:inherit"> en el lienzo: su inline le gana a la regla
                    out_reglas.append(_envolver(cc, f'{PFX} :where({",".join(ffc)}){relleno(spec)}{pe}'
                                                    f'{{font-family:{mff.group(1)}!important}}')); n += 1
        # tamaño de la imagen interior de una caja emulada (ícono 27px dentro del círculo de 54px)
        tam = []
        for iid, d in self.tam.items():
            L = self.imgs[iid]; cam, ps = self.pseudo[L]
            w = d.get('width', (None, None, None))[2]; h = d.get('height', (None, None, None))[2]
            bs = f'{w or "auto"} {h or "auto"}' if (w or h) else 'contain'
            if (cam, ps) in getattr(self, 'emu_grad', set()):
                bs += ',100% 100%'   # A14: el degradé apilado ocupa toda la caja
            tam.append(f'{PFX} {cam}{ps}{{background-size:{bs}!important}}')
        cab = (f'/* ===== FIEL · ÁTOMOS en el lienzo (fiel/compilar/atomos.py {VERSION}; solo #previewer) · '
               f'{self.n_atomos} átomos, {self.n_listas} listas, {len(self.mapa)} nodos con par, {len(self.pseudo)} cajas emuladas ===== */')
        self.log.append(f'atomos {VERSION}: {self.n_atomos} átomos, {self.n_listas} listas, {len(self.mapa)} nodos, {len(self.pseudo)} cajas, {n} reglas')
        # A8 · ajustes puntuales (AJUSTES): selector de la FUENTE → declaraciones para su nodo en el lienzo
        for sel, pe, dec, cond in (AJUSTES_PE_A16 if (A15 and A16) else []):
            try: hits = self.C.sopa.select(sel)
            except Exception: hits = []
            for t in hits:
                for cam in self.mapa.get(id(t), []):
                    r = f'{PFX}{PFX} {cam}{pe}{{{dec}}}'
                    out_reglas.append(f'@container lienzo {cond}{{{r}}}' if cond else r)
        for aj in AJUSTES + (AJUSTES_A15 if A15 else []):
            sel, dec = aj[0], aj[1]
            cond = aj[2] if len(aj) > 2 else None
            try: hits = self.C.sopa.select(sel)
            except Exception: hits = []
            for t in hits:
                for cam in self.mapa.get(id(t), []):
                    r = f'{PFX}{PFX} {cam}{{{dec}}}'
                    out_reglas.append(f'@container lienzo {cond}{{{r}}}' if cond else r)
        return '\n'.join([cab] + self.base + out_reglas + tam)

    def _tam(self, iid, spec, orden, cont):
        for d in tinycss2.parse_declaration_list(cont, skip_comments=True, skip_whitespace=True):
            if d.type != 'declaration' or d.lower_name not in ('width', 'height'): continue
            v = tinycss2.serialize(d.value).strip()
            act = self.tam[iid].get(d.lower_name)
            if act is None or (spec, orden) >= (act[0], act[1]):
                self.tam[iid][d.lower_name] = (spec, orden, v)


PRESETS = {'desktop': '(min-width:1000px)', 'tablet': '(min-width:500px) and (max-width:999px)', 'mobile': '(max-width:499px)'}
CL_SCRIPT = re.compile(r'\.(par-igual|par-libre|par-apilado)\b')


def estados_script(C):
    """Clases que los scripts de la fuente ponen al cargar, por preset del lienzo (el lienzo no corre JS).
    Medidas en la fuente por fiel/lienzo/estados.py (detalles.js pares(): .botones → par-igual|par-libre|par-apilado).
    Devuelve {preset: {índice de .botones: [clases]}} o {} si no hay medición."""
    from pathlib import Path
    f = Path(__file__).resolve().parents[1] / 'lienzo' / 'estados' / f'{C.nombre}.json'
    if not f.exists(): return {}
    import json
    d = json.loads(f.read_text(encoding='utf-8'))
    return {pr: {i: cl for i, cl in v} for pr, v in d.items()}


def css_atomos(C, anim, log, K=None):
    """CSS del lienzo para los átomos y listas registrados en C.atomos_reg [(id elemento GHL, Tag fuente)]."""
    K = K or _K()
    C._estados = estados_script(C)
    log.append(f'atomos: estados de script por preset {sum(len(v) for v in C._estados.values())}')
    C._anim = anim
    preparar_selectores(K.hojas_de(C.html, C.ruta), C.sopa)
    _A25_ON[0] = A25 and ('*' in A25_PAGINAS or C.nombre in A25_PAGINAS)
    A = Atomos(C, K, log)
    for reg in getattr(C, 'atomos_reg', []):
        A.registrar(*reg)
    puestas = _a25_poner(C) if _A25_ON[0] else []
    if puestas: log.append(f'atomos A25: estados del JS (reduced-motion) en la fuente durante el trasplante: {len(puestas)}')
    try:
        return A.css()
    finally:
        _a25_sacar(puestas)


def vars_raiz(C):
    """A18: custom properties inline de <html>/<body> de la fuente como regla de #previewer (el lienzo no corre la isla)."""
    ds = []
    for t in (C.sopa.html, C.sopa.body):
        if t is None or not t.get('style'): continue
        for d in [x.strip() for x in t['style'].split(';') if x.strip()]:
            k, _, v = d.partition(':'); k = k.strip(); v = v.strip()
            if k.startswith('--') and v and 'url(' not in v: ds.append(f'{k}:{v}')
    return f'{PFX}{{{";".join(ds)}}}' if ds else ''


# ============================================================== 4. gancho único (COMPILADOR y LIENZO usan el mismo)
MARK_PREVIEW = '#preview-container :where(mark.fz-mk){background-color:transparent;color:inherit}'
BQ_PREVIEW = ('#preview-container :where(blockquote.fz-bq){margin:0;padding:0;border:0;font:inherit;color:inherit;'
              'background:none;quotes:none;box-shadow:none}')


def capas_quietas(C, K):
    """A19: capas .det-capa con foto quieta (medidas por capas.py en la fuente en reposo) → ::after del host en el lienzo.
    Host = sección de la fuente con id X → en GHL `#section-X` (CONTRATO C1). Igual en los 3 presets → una regla;
    si cambia por preset → una por preset con @container lienzo."""
    from pathlib import Path
    import json
    f = Path(__file__).resolve().parents[1] / 'lienzo' / 'capas' / f'{C.nombre}.json'
    if not f.exists(): return ''
    d = json.loads(f.read_text(encoding='utf-8'))
    out = []
    for i, c0 in enumerate(d.get('desktop', [])):
        reglas = {}
        for pr in PRESETS:
            L = [c for c in d.get(pr, []) if c['host_id'] == c0['host_id'] and c['src'] == c0['src']]
            if not L: continue
            c = L[0]
            if c.get('ps_libre') not in ('::after', '::before'): continue
            u = K.MAPA.get(c['src'])
            if not u: raise SystemExit(f'A19: activo sin URL de la biblioteca: {c["src"]}')
            e = c['est']
            dec = ['content:""', 'position:absolute', 'inset:0', 'pointer-events:none', 'display:block',
                   f'background:url("{u}") {e["background-position"]}/{e["background-size"]} {e["background-repeat"]}',
                   f'background-color:{e["background-color"]}', f'opacity:{e["opacity"]}',
                   f'mix-blend-mode:{e["mix-blend-mode"]}', f'filter:{e["filter"]}', f'z-index:{e["z-index"]}',
                   f'border-radius:{e["border-radius"]}', f'transform:{e["transform"]}',
                   f'-webkit-mask-image:{e["-webkit-mask-image"]}', f'mask-image:{e["mask-image"]}']
            reglas[pr] = (c['ps_libre'], ';'.join(x + '!important' for x in dec))
        if not reglas: continue
        hid = c0['host_id']
        if len(set(reglas.values())) == 1 and len(reglas) == len(PRESETS):
            ps, txt = next(iter(reglas.values()))
            out.append(f'{PFX} #section-{hid}{ps}{{{txt}}}')
        else:
            for pr, (ps, txt) in reglas.items():
                out.append(f'@container lienzo {PRESETS[pr]}{{{PFX} #section-{hid}{ps}{{{txt}}}}}')
    return chr(10).join(out)


def enganchar(K, activo=lambda nombre: True, piezas=True):
    """Engancha atomos.py en el módulo `compilar` K (sin editarlo). `activo(nombre_pagina)` decide por página.
      · Compilador.hoja: registra átomos, listas de texto, textos con caja y textos con piezas en línea;
      · Compilador.html_limpio (piezas=True): marca las piezas (raya transparente) y pasa los envoltorios a <mark>
        — CAMBIA el HTML de la preview (no-op medido con fiel.py: P1–P5 y P4 iguales en termómetro);
      · css_pagina: + regla :where(mark.fz-mk) (si hubo marcas) + css_atomos (todo bajo #previewer).
    Integración en compilar_r3.py: `import atomos; atomos.enganchar(compilar, activo=_atomos_en)` en lugar del gancho L03."""
    import copy as _copy
    import lienzo as _L
    _hoja, _limpio, _css = K.Compilador.hoja, K.Compilador.html_limpio, K.css_pagina

    def hoja(self, e, path, els):
        self._src_hoja = e
        x = _hoja(self, e, path, els)
        if not activo(self.nombre): return x
        cc = x.get('extra', {}).get('customClass', {}).get('value') or []
        reg = self.__dict__.setdefault('atomos_reg', [])
        if 'fz-atomo' in cc: reg.append((x['id'], e, False))
        elif 'fz-uno' in cc and e.name in ('ul', 'ol'): reg.append((x['id'], e, True))
        elif 'fz-uno' in cc and e.get('class'): reg.append((x['id'], e, 'caja'))
        elif 'fz-uno' in cc and piezas and any(isinstance(c, Tag) and c.name != 'br' for c in e.children):
            reg.append((x['id'], e, 'piezas'))
        return x

    def html_limpio(self, e, con_raiz=True):
        if not (piezas and activo(self.nombre)): return _limpio(self, e, con_raiz)
        if not getattr(self, '_sel_ok', False):
            preparar_selectores(K.hojas_de(self.html, self.ruta), self.sopa); self._sel_ok = True
        src = e if e.parent is not None else getattr(self, '_src_hoja', None)   # átomo: `e` es una copia del nodo
        e2 = _copy.copy(e)
        envolver(e2, src)
        h = _limpio(self, e2, con_raiz)
        self.__dict__.setdefault('_textos_html', []).append(h)
        return h

    def css_pagina(C, log):
        if not activo(C.nombre):
            _L.ATOMOS = False
            return _css(C, log)
        _L.ATOMOS = True
        _sl = _L.selector_lienzo
        if A14:
            def _sl14(s, KK):
                x = _sl(s, KK)
                return _subj_fuera_de_atomos(x) if x else x
            _L.selector_lienzo = _sl14
        if A20:
            _sl_a = _L.selector_lienzo
            def _sl20(s, KK):
                m = re.match(r'^\s*(html(?:\[[^\]]*\]|[.#][\w-]+|:[\w-]+(?:\([^)]*\))?)*)(?=[\s>+~]|$)', s)
                if m and '[' in m.group(1) and C.sopa.html is not None:
                    try:
                        ok = C.sopa.html in C.sopa.select(m.group(1))
                    except Exception:
                        ok = True
                    if not ok:
                        log.append(f'atomos A20: regla de html con atributo que la fuente no tiene, fuera del lienzo: {s[:80]}')
                        return None
                return _sl_a(s, KK)
            _L.selector_lienzo = _sl20
        _mc = _L.media_a_container
        a21 = A21 and ('*' in A21_PAGINAS or C.nombre in A21_PAGINAS)
        _A22_ON[0] = A22 and ('*' in A22_PAGINAS or C.nombre in A22_PAGINAS)
        if a21:
            _L.media_a_container = _media_a21(_mc)
            log.append('atomos A21: @media (prefers-reduced-motion:reduce) de la fuente vale siempre en el lienzo')
        try:
            css, anim = _css(C, log)
        finally:
            _L.selector_lienzo = _sl
        extra = ''.join(r + '\n' for k, r in (('fz-mk', MARK_PREVIEW), ('fz-bq', BQ_PREVIEW))
                        if piezas and any(k in h for h in getattr(C, '_textos_html', [])))
        if extra:
            i = css.find('/* ===== FIEL · LIENZO del editor')
            css = (css[:i] + extra + css[i:]) if i >= 0 else css + '\n' + extra
        raiz = vars_raiz(C) if (A18 and ('*' in A18_PAGINAS or C.nombre in A18_PAGINAS)) else ''
        if raiz: log.append(f'atomos A18: vars de html/body en #previewer: {raiz}')
        capas = capas_quietas(C, K) if (A19 and ('*' in A19_PAGINAS or C.nombre in A19_PAGINAS)) else ''
        if capas: log.append(f'atomos A19: capas quietas del JS en el lienzo: {capas.count("::")}'); raiz = (raiz + chr(10) + capas) if raiz else capas
        try:
            ca = css_atomos(C, anim, log, K)
        finally:
            _L.media_a_container = _mc
        if a21:
            css, ca = _a21_limpiar(css), _a21_limpiar(ca)
        if _A22_ON[0] and A22C:
            i22 = css.find('/* ===== FIEL · LIENZO del editor')
            n1 = 0
            if i22 >= 0:
                t22, n1 = _a22c(css[i22:]); css = css[:i22] + t22
            ca, n2 = _a22c(ca)
            if n1 + n2: log.append(f'atomos A22c: guardas de img hija directa sin contar el image-container: {n1 + n2}')
        if _A22_ON[0] and A22B:
            b = _a22b(css + ca)
            if b: log.append(f'atomos A22b: filas flex con columna anónima: {b.count(chr(10))}'); ca = ca + chr(10) + b
        if _A22_ON[0] and A23:
            b = _a23a(css + ca, C) + _a23b(css + ca, C)
            if b: log.append(f'atomos A23: filas nowrap + sombras de img: {b.count(chr(10))}'); ca = ca + chr(10) + b
        if _A22_ON[0] and A24:
            b = _a24a(css + ca, C)
            if b: log.append(f'atomos A24a: estados del JS con reduced-motion fijos en el lienzo: {b.count(chr(10))}'); ca = ca + chr(10) + b
        if _A25_ON[0]:
            b = _a25b(css + ca, C) + _a25e(css + ca) + _a25f(css + ca, C)
            if b: log.append(f'atomos A25b/e/f: plano svg, contenedor de imagen con proporción del img, respaldo-linea: {b.count(chr(10))}'); ca = ca + chr(10) + b
            if A26:
                b = _a26a(css + ca, C)
                if b: log.append(f'atomos A26a: plano svg en el .tiptap (no en el ::before): {b.count(chr(10))}'); ca = ca + chr(10) + b
                b = _a26b(css + ca, C)
                if b: log.append(f'atomos A26b: grilla con formulario agrupado, ítems min-width:0: {b.count(chr(10))}'); ca = ca + chr(10) + b
                if A27:
                    b = _a27a(css + ca, C)
                    if b: log.append(f'atomos A27a: <p> que TipTap mete en un blockquote de texto suelto, sin margen: {b.count(chr(10))}'); ca = ca + chr(10) + b
                    b = _a27b(css + ca, C) if (A27B and ('*' in A21_PAGINAS or C.nombre in A21_PAGINAS)) else ''   # fichas cerradas: sin cambio
                    if b: log.append(f'atomos A27b: capa decorativa con animación que la fuente apaga en reduce: {b.count(chr(10))}'); ca = ca + chr(10) + b
        if A28 and ('*' in A28_PAGINAS or C.nombre in A28_PAGINAS):
            b = _a28a(css + ca) + _a28b(css + ca, C) + _a28c(css + ca) + _a28d(css + ca, C)
            if b: log.append(f'atomos A28: ::after de fila absoluto, respaldo-linea en línea, título sin mark, span aplanado: {b.count(chr(10))}'); ca = ca + chr(10) + b
        if A29 and ('*' in A29_PAGINAS or C.nombre in A29_PAGINAS):
            i29 = css.find('/* ===== FIEL · LIENZO del editor')
            n1 = 0
            if i29 >= 0:
                t29, n1 = _a29b(css[i29:]); css = css[:i29] + t29
            ca, n2 = _a29b(ca)
            if n1 + n2: log.append(f'atomos A29b: envoltorio de «h + p» sin columnas ni filas: {n1 + n2}')
            b = _a29c(css + ca, C)
            if b: log.append(f'atomos A29c: tarjetas-enlace partidas por TipTap: {b.count(chr(10))}'); ca = ca + chr(10) + b
            b = _a29a(css + ca, C)
            if b: log.append(f'atomos A29a: ::after de fila apagado (content:none): {b.count(chr(10))}'); ca = ca + chr(10) + b
        if A30 and ('*' in A30_PAGINAS or C.nombre in A30_PAGINAS):
            b = _a30(C)
            if b: log.append(f'atomos A30: puentes ua (figure/blockquote/dl/dd) y grilla de tarjetas con foto en ::before: {b.count(chr(10))}'); ca = ca + chr(10) + b
        if A31 and ('*' in A31_PAGINAS or C.nombre in A31_PAGINAS):
            b = _a31a(C) + _a31b(C) + _a31c(C)
            if b: log.append(f'atomos A31: ui-row fuera de la grilla, foto del héroe llena, zonas del héroe: {b.count(chr(10))}'); ca = ca + chr(10) + b
        if A32 and ('*' in A32_PAGINAS or C.nombre in A32_PAGINAS):
            b = _a32(C)
            if b: log.append(f'atomos A32: alto de formularios nativos, texto de .suscribir arriba, héroe 1.04, zonas mobile: {b.count(chr(10))}'); ca = ca + chr(10) + b
        return css + '\n' + ca + ('\n' + raiz if raiz else ''), anim

    K.Compilador.hoja, K.Compilador.html_limpio, K.css_pagina = hoja, html_limpio, css_pagina
