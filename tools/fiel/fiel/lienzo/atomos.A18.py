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

VERSION = 'A18'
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
                         f'list-style:none;white-space:normal;outline:0;min-height:0;width:auto;height:auto;'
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
    A = Atomos(C, K, log)
    for reg in getattr(C, 'atomos_reg', []):
        A.registrar(*reg)
    return A.css()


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
        return css + '\n' + css_atomos(C, anim, log, K) + ('\n' + raiz if raiz else ''), anim

    K.Compilador.hoja, K.Compilador.html_limpio, K.css_pagina = hoja, html_limpio, css_pagina
