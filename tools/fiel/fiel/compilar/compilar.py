"""COMPILADOR · ruta FIEL · fuente HTML/CSS → pageData nativo de GHL (determinístico, idempotente).

Uso (desde la raíz de trabajo, tools/fiel/):
  PYTHONUTF8=1 uv run -q --with tinycss2 --with beautifulsoup4 python fiel/compilar/compilar.py <pagina> \
      --base <snapshot.json fresco> [--salida fiel/compilar/salida] [--sin-runtime]
  → escribe <salida>/<pagina>.json (formato de `node comun/api.cjs guardar`) + <pagina>.css + <pagina>.informe.json

Forma (CONTRATO v1):
  · bloque superior (header, main>section, footer) → c-section; contenedor → c-row / c-column alternando según el padre;
    hojas sueltas bajo una fila → columna anónima `fz-anon`; hoja de texto → c-heading/c-rich-text con las clases en
    customClass (cae en div.text-output); imagen sola → c-image; subárbol sin par nativo (svg, input/label, enlace
    decorado) → c-rich-text «átomo» con el HTML tal cual.
  · marcas: `fz-n` (nodo de la fuente), `fz-<tag>`, `fz-uno` (texto representante: div.text-output > div > <tag>),
    `fz-atomo`, `fz-anon`; C3 `fd--`/`fid--`, C4 `fs--`/`fu-<hash>`.
  · CSS: todas las hojas en orden, selectores reescritos (ver reescribir_selector), prefijo
    `:is(#preview-container,#previewer)`, @media → también @container lienzo para el editor.
"""
import argparse, hashlib, json, os, re, sys, copy
from pathlib import Path
from urllib.parse import urljoin, urlsplit, unquote

import tinycss2
from bs4 import BeautifulSoup, NavigableString, Tag, Comment

VERSION = 'v2'   # R5: v1c + los arreglos de compilar_r3.py (v1d + wrap, urange, sombra, hijo, d7b, d7min, i14) escritos adentro
AQUI = Path(__file__).resolve().parent
P = AQUI.parents[1]
import sys as _s; _s.path.insert(0, str(Path(__file__).resolve().parents[2] / 'comun')); import caso as CASO  # noqa: E402  datos del caso (paginas.json / FIEL_*), ver comun/caso.py
SITIO = CASO.SITIO
sys.path.insert(0, str(P / 'fiel' / 'runtime'))

PAGINAS = CASO.PAGINAS   # nombre: (archivo fuente, pageId GHL), de paginas.json
PROTEGIDAS = CASO.PROTEGIDAS

PFX = '#preview-container'   # v1: solo la preview; el lienzo (#previewer) va en v2 con el DOM medido por INVESTIGACIÓN
PFX_L = '#previewer'
LIENZO = False      # bloque viejo partes_l (reemplazado por lienzo.py)
LIENZO_PY = True    # ronda 2: CSS del lienzo del editor de LIENZO (L01/L02)
FILE2SLUG = {s['file'].replace('\\', '/'): s['slug'] for s in json.loads((P / 'fuentes.json').read_text(encoding='utf-8'))}
FILE2SLUG.setdefault('home/index.html', '/home')

TXT = {'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'blockquote'}
LISTA = {'ul', 'ol'}
FRASE = {'a', 'b', 'strong', 'em', 'i', 'u', 's', 'br', 'small', 'span', 'sup', 'sub', 'mark', 'code', 'time', 'abbr', 'q', 'wbr'}
ATOMICO = {'svg', 'img', 'picture', 'input', 'label', 'button', 'select', 'textarea', 'video', 'canvas', 'iframe', 'form',
           'details', 'summary', 'audio', 'object', 'table'}
CONTENEDOR = {'div', 'section', 'header', 'footer', 'nav', 'main', 'article', 'aside', 'ul', 'ol', 'li', 'address',
              'figure', 'figcaption', 'dl', 'dt', 'dd'}
# etiquetas que en GHL pasan a div (contenedor) o a div.text-output (texto representante)
MAPEADAS = CONTENEDOR | TXT
HTML_CLASES = {'js', 'no-js'}
# propiedades que GHL fuerza con !important en filas/columnas/secciones o anima (sectionStyles: #col{animation:none!important})
FORZAR = re.compile(r"^(width|min-width|flex|flex-[a-z]+|padding|padding-[a-z-]+|margin|margin-[a-z-]+)$")  # M04: sin animation (ganaba al reduced-motion de la fuente)
WIDGETS = {'c-calendar', 'c-form', 'c-order-form', 'c-blog', 'c-blog-subscribe-form'}


# ============================================================== utilidades
def hid(*partes, n=10):
    h = hashlib.sha1('|'.join(map(str, partes)).encode()).digest()
    A = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
    num = int.from_bytes(h, 'big')
    s = ''
    for _ in range(n):
        num, r = divmod(num, 62); s += A[r]
    return s


def cod(v):
    out = []
    for ch in str(v):
        if re.match(r'[A-Za-z0-9_-]', ch): out.append(ch)
        else: out.extend('_x%02X_' % b for b in ch.encode('utf-8'))
    return ''.join(out)


def norm(t):
    return re.sub(r'\s+', ' ', t or '').strip()


def mapa_activos():
    m = {}
    for f in (P / 'activos.json', P / 'fiel/activos/MANIFIESTO.json'):
        if not f.exists(): continue
        for k, v in json.loads(f.read_text(encoding='utf-8')).items():
            if k.startswith('_'): continue
            u = v.get('url') if isinstance(v, dict) else v
            if isinstance(u, str) and 'leadconnectorhq' in u: m[k] = u
    return m


MAPA = mapa_activos()


def a_biblio(u, base_dir):
    if not u or u.startswith(('http', 'data:', '#', 'mailto:', 'tel:', 'javascript:')): return u
    try:
        rel = (base_dir / unquote(u.split('?')[0].split('#')[0])).resolve().relative_to(SITIO).as_posix()
    except Exception:
        return u
    if rel not in MAPA: raise SystemExit(f'activo sin URL de la biblioteca: {rel}')
    return MAPA[rel]


def a_slug(href, archivo, secciones):
    """CONTRATO C1: enlaces de la fuente → slugs GHL; #x → #section-x."""
    if not href or href.startswith(('mailto:', 'tel:', 'javascript:')): return href
    if href.startswith('#'):
        if len(href) == 1:   # «#» de la fuente = esta misma página (V09: Kit «Kit Bienestar» con aria-current) → su slug
            return FILE2SLUG.get(archivo, href)
        return '#section-' + href[1:]
    base = 'http://f/' + archivo
    u = urlsplit(urljoin(base, href))
    if u.netloc != 'f': return href
    ruta = unquote(u.path).lstrip('/')
    if ruta == '' or ruta.endswith('/'): ruta += 'index.html'
    frag = ('#section-' + u.fragment) if u.fragment else ''
    slug = FILE2SLUG.get(ruta)
    if not slug: raise SystemExit(f'enlace sin slug: {href} → {ruta}')
    return slug + frag


# ============================================================== clasificación de la fuente
def hijos(e):
    return [c for c in e.children if isinstance(c, Tag)]


def texto_directo(e):
    return any(isinstance(c, NavigableString) and not isinstance(c, Comment) and c.strip() for c in e.children)


def solo_frase(e):
    for d in e.descendants:
        if isinstance(d, Tag) and d.name not in FRASE: return False
    return True


CTRL = ('input', 'label', 'select', 'textarea', 'button')
# D29 (Nacho 30/11 21:25) · C1: un control de formulario vuelve átomo SOLO al elemento que lo tiene como hijo directo
# (nav con la casilla del menú, label con su input) o al propio <form> (ya en ATOMICO). Un contenedor con un formulario
# más abajo pasa a ser contenedor nativo y sus textos salen nativos (kit comprar: «Cuánto cuesta» c-heading).
# Apagado por defecto (C1=0 = regla de siempre: cualquier descendiente). Prototipo: fiel/r5/editables/compilar_c1.py.
C1 = os.environ.get('C1', '0') == '1'


def tipo(e):
    """'img' | 'texto' | 'atomo' | 'cont'"""
    n = e.name
    if n == 'img': return 'img'
    if n in ATOMICO or (any(c.name in CTRL for c in hijos(e)) if C1 else e.find(list(CTRL))): return 'atomo'
    if n in TXT and solo_frase(e): return 'texto'
    if n in LISTA and hijos(e) and all(c.name == 'li' and not c.attrs and solo_frase(c) for c in hijos(e)) \
            and not texto_directo(e): return 'texto'
    if n in CONTENEDOR and not texto_directo(e) and hijos(e):
        hs = hijos(e)
        # contenedor de solo átomos (botones, redes): viaja entero para que los scripts vean sus hijos directos
        if all(tipo(c) == 'atomo' for c in hs) and not any(c.name in TXT for c in e.find_all(True)): return 'atomo'
        return 'cont'
    return 'atomo'


# ============================================================== moldes
def neutro_estilos(st):
    out = {}
    for k, v in (st or {}).items():
        if k == 'fontWeight': out[k] = {'value': '', 'desktop': ''}
        elif k in ('width',): out[k] = v
        elif isinstance(v, dict) and isinstance(v.get('value'), list): out[k] = {'value': []}
        # ↑ R5 · V26: el editor hace `styles.inlineColors.value.map(...)` al guardar; con "" revienta («¡Error al crear la
        #   página!», TypeError a1.map) y no guarda nada. Las listas quedan vacías, como en las plantillas.
        else: out[k] = {'value': '', 'unit': ''}
    return out


class Moldes:
    def __init__(self, base_pd):
        f = AQUI / 'moldes.json'
        if not f.exists():
            T = json.loads((P / 'comun/plantillas.json').read_text(encoding='utf-8'))
            todos = [e for s in base_pd['sections'] for e in s['elements']]
            rt = next(e for e in todos if e.get('tagName') == 'c-rich-text')
            m = {k: T[k] for k in ('c-section', 'c-row', 'c-column', 'c-heading', 'c-image', 'c-custom-code', 'c-svg')}
            m['c-rich-text'] = rt
            m['_general_seccion'] = base_pd['sections'][0].get('general', {})
            f.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding='utf-8')
        self.m = json.loads(f.read_text(encoding='utf-8'))

    def nuevo(self, tag, eid):
        e = copy.deepcopy(self.m[tag])
        e['id'] = eid; e['child'] = []
        pref = tag[2:]
        if 'extra' in e and 'nodeId' in e.get('extra', {}): e['extra']['nodeId'] = 'c' + eid
        e.pop('classStr', None)
        for k in ('mobileStyles', 'tabletStyles', 'mobileWrapper', 'tabletWrapper', 'mobileExtra'): e[k] = {}
        if tag in ('c-heading', 'c-rich-text', 'c-image', 'c-custom-code', 'c-svg'):
            e['styles'] = neutro_estilos(e.get('styles'))
            e['wrapper'] = {k: {'value': '', 'unit': ''} for k in (e.get('wrapper') or {})}
            ex = e['extra']
            for k in ('desktopFontSize', 'mobileFontSize'):
                if k in ex: ex[k] = {'value': '', 'unit': ''}
            if 'typography' in ex: ex['typography'] = {'value': ''}
            ex['visibility'] = {'value': {'hideDesktop': False, 'hideTablet': False, 'hideMobile': False}}
            e.setdefault('class', {})['entranceAnimation'] = {'value': None}
        if tag in ('c-section', 'c-row', 'c-column'):
            e.setdefault('class', {})['disableAnimationsOnMobile'] = {'value': False}
            e['class']['entranceAnimation'] = {'value': None}
        return e


def neutro_caja(e, ancho=None):
    st = e.setdefault('styles', {})
    for k in list(st):
        if k == 'width': continue
        st[k] = {'value': '', 'unit': ''}
    if ancho is not None: st['width'] = {'value': ancho, 'unit': '%'}
    e['wrapper'] = {}
    for k in ('mobileStyles', 'tabletStyles', 'mobileWrapper', 'tabletWrapper'): e[k] = {}


# ============================================================== compilador estructural
class Compilador:
    def __init__(self, nombre, base_pd):
        self.nombre = nombre
        self.archivo, self.page_id = PAGINAS[nombre]
        self.ruta = SITIO / self.archivo
        self.html = self.ruta.read_text(encoding='utf-8')
        self.sopa = BeautifulSoup(self.html, 'html.parser')
        self.base = base_pd
        self.M = Moldes(base_pd)
        self.reglas_fu = []      # (clase, declaraciones) de estilos inline (C4)
        self.reglas_img = []     # (clase, ancho, alto) de atributos width/height de imágenes
        self.textos = []         # textos compilados en orden (para validar)
        self.hojas_ids = set()
        self.ids_seccion = {}
        # D1 (ronda 2): maquetas de formulario de la fuente (`form[data-maqueta]`) que reemplaza un widget conectado.
        # form_sec: formId nombrado en el comentario «GHL: formulario <id>» que precede a la maqueta → id de su sección fuente.
        self.form_sec, self.maqueta_secs = {}, set()
        for m in re.finditer(r'<!--\s*GHL:\s*formulario\s+([A-Za-z0-9]{12,})', self.html):
            sec = self.html.rfind('<section', 0, m.start())
            mid = re.match(r'<section[^>]*\bid="([^"]+)"', self.html[sec:]) if sec >= 0 else None
            if mid: self.form_sec[m.group(1)] = mid.group(1)
        for f in self.sopa.select('form[data-maqueta]'):
            sec = f.find_parent('section')
            if sec is not None and sec.get('id'): self.maqueta_secs.add(sec['id'])
        base_forms = [x for sb in base_pd['sections'] for x in sb['elements'] if x.get('tagName') in WIDGETS]
        en_sec = {sb['id'] for sb in base_pd['sections'] for x in sb['elements'] if x.get('tagName') in WIDGETS}
        ids_form = {(x.get('extra', {}).get('formId') or {}).get('value') for x in base_forms}
        self.reemplaza = {sid for sid in self.maqueta_secs
                          if any(self.form_sec.get(fid) == sid for fid in ids_form) or 'section-' + sid in en_sec}
        # D7 (v1d): maqueta de un formulario conectado DENTRO de una fila/columna de la fuente → hueco `data-fz-d7` que
        # ocupa el widget (columna neutra fz-anon fz-d7). Maqueta hija directa de la sección → D1 (fila propia al final).
        self.d7_slot, self.d7_col = {}, {}
        for f in self.sopa.select('form[data-maqueta]'):
            sec = f.find_parent('section')
            if sec is None or sec.get('id') not in self.reemplaza: continue
            c = f.find_previous_sibling(string=lambda x: isinstance(x, Comment))
            m = re.search(r'GHL:\s*formulario\s+([A-Za-z0-9]{12,})', str(c or ''))
            if f.parent is not sec and f.parent.name != 'section':
                f.attrs = {'data-fz-d7': m.group(1) if m else 'sec:' + sec['id']}; f.clear()
            else:
                f.decompose()
        global PUENTES, HTML_CLASES, FUENTES
        PUENTES = PUENTES_BASE + D7MIN.get(nombre, '')
        # v1d · body: las clases de <html>/<body> de la fuente van delante del prefijo (`.eq-reloj-sos #preview-container …`)
        cl = set(self.sopa.body.get('class') or []) | set((self.sopa.html.get('class') or []) if self.sopa.html else [])
        HTML_CLASES = {'js', 'no-js'} | cl
        FUENTES = fuentes_con_rango(FUENTES0) if 'fonts.googleapis.com' in self.html else FUENTES0

    def clases_caja(self):
        """Clases a las que alguna hoja de la fuente da display flex/grid (selector que termina en .clase)."""
        if not hasattr(self, '_caja'):
            total = '\n'.join(x[2] for x in hojas_de(self.html, self.ruta))
            total = re.sub(r'/\*.*?\*/', '', total, flags=re.S)
            self._caja = set()
            for sel, dec in re.findall(r'([^{}]+)\{([^{}]*)\}', total):
                if re.search(r'display\s*:\s*(inline-)?(flex|grid)', dec):
                    for parte in sel.split(','):
                        m = re.search(r'\.([A-Za-z0-9_-]+)\s*$', parte.strip())
                        if m: self._caja.add(m.group(1))
        return self._caja

    # ---------- marcas C2/C3/C4
    def posicion(self, e):
        """Marcas estáticas de posición entre hermanos de la FUENTE (los pseudo :first/:last/:nth-child se evaluarían
        sobre los envoltorios de GHL)."""
        p = e.parent
        if not isinstance(p, Tag): return []
        hs = [c for c in p.children if isinstance(c, Tag) and c.name not in ('script', 'style')]
        if e not in hs: return []
        i = hs.index(e) + 1; n = len(hs)
        out = [f'fz-i-{i}', f'fz-u-{n - i + 1}', 'fz-i-par' if i % 2 == 0 else 'fz-i-impar',
               'fz-u-par' if (n - i + 1) % 2 == 0 else 'fz-u-impar']
        tipo_h = [c for c in hs if c.name == e.name]
        j = tipo_h.index(e) + 1
        out += [f'fz-t-{j}', f'fz-tu-{len(tipo_h) - j + 1}']
        return out

    def clases(self, e, extra):
        c = list(e.get('class') or [])
        out = c + ['fz-n', 'fz-' + e.name] + self.posicion(e) + extra
        for k, v in e.attrs.items():
            if k.startswith('data-'): out.append(f'fd--{cod(k[5:])}--{cod(v)}')
        if e.get('id') and e.name not in ('section', 'header', 'footer'): out.append('fid--' + cod(e['id']))
        st = e.get('style')
        if st:
            resto = []
            for d in [x.strip() for x in st.split(';') if x.strip()]:
                k, _, v = d.partition(':')
                k = k.strip(); v = v.strip()
                if k.startswith('--'): out.append(f'fs--{cod(k[2:])}--{cod(v)}')
                else: resto.append(f'{k}:{v}')
            if resto:
                cl = 'fu-' + hid(';'.join(resto), n=8)
                self.reglas_fu.append((cl, ';'.join(resto))); out.append(cl)
        return out

    def html_limpio(self, e, con_raiz=True):
        """HTML de un texto/átomo con enlaces e imágenes traducidos."""
        e = copy.copy(e)
        for a in ([e] if e.name == 'a' else []) + e.find_all('a'):
            if a.get('href') is not None:
                if a.has_attr('data-pago') and a['href'] == '#':
                    m = re.search(re.escape(CASO.VAR_PAGO) + r"\s*=\s*'([^']+)'", self.html)
                    a['href'] = m.group(1) if m else '#'   # servicio.js lo pone igual en runtime; así no depende del JS
                else:
                    a['href'] = a_slug(a['href'], self.archivo, self.ids_seccion)
        for t in ([e] if e.name in ('img', 'source', 'video') else []) + e.find_all(['img', 'source', 'video']):
            for k in ('src', 'poster'):
                if t.get(k): t[k] = a_biblio(t[k], self.ruta.parent)
            if t.get('srcset'):
                t['srcset'] = ', '.join(' '.join([a_biblio(p.split()[0], self.ruta.parent)] + p.split()[1:])
                                        for p in t['srcset'].split(','))
        for u in e.find_all(style=True):
            u['style'] = re.sub(r'url\(([\"\']?)([^\"\')]+)\1\)', lambda m: 'url("%s")' % a_biblio(m.group(2), self.ruta.parent), u['style'])
        if con_raiz: return str(e)
        return ''.join(str(c) for c in e.children)

    # ---------- creadores
    def _col(self, path, clases, n=1):
        c = self.M.nuevo('c-column', 'col-' + hid(self.nombre, path, 'col'))
        neutro_caja(c, (lambda w: int(w) if w == int(w) else w)(round(100 / max(1, n), 2)))
        c['extra']['customClass'] = {'value': clases}
        c['extra']['columnLayout'] = {'value': 'column'}
        c['noOfColumns'] = n; c['title'] = '1st Column'
        c['classStr'] = ' '.join(clases)
        return c

    def _fila(self, path, clases):
        r = self.M.nuevo('c-row', 'row-' + hid(self.nombre, path, 'row'))
        neutro_caja(r)
        r['extra']['customClass'] = {'value': clases}
        r['extra']['rowWidth'] = {'value': 100, 'unit': '%'}
        r['title'] = '1 Column Row'
        r['classStr'] = ' '.join(clases + ['row-align-center'])
        return r

    def hoja(self, e, path, els):
        t = tipo(e)
        if t not in ('img', 'texto'):
            # v1d · atomo: los nodos de adentro de átomos/svg llevan sus marcas de posición de la fuente (son hermanos reales
            # también en GHL): `:where(.fz-i-3, :not(.fz-n):nth-child(3))` matchea (tensiómetro «La más baja»).
            for d in [e] + e.find_all(True):
                extra = [c for c in self.posicion(d) if c not in (d.get('class') or [])]
                if extra: d['class'] = list(d.get('class') or []) + extra
        if t == 'img':
            x = self.M.nuevo('c-image', 'image-' + hid(self.nombre, path, 'img'))
            cl = list(e.get('class') or []) + ['fz-n', 'fz-img']
            w, h = e.get('width'), e.get('height')
            if w and h:
                k = 'fu-' + hid('img', w, h, n=8); self.reglas_img.append((k, w, h)); cl.append(k)
            x['extra']['customClass'] = {'value': cl}
            x['extra']['imageProperties'] = {'value': {'url': a_biblio(e.get('src'), self.ruta.parent),
                                                       'altText': e.get('alt', ''), 'compression': False,
                                                       'placeholderBase64': '', 'servingUrl': '', 'imageMeta': ''}}
            x['extra']['imageActions'] = {'value': 'none'}
            els.append(x); return x
        if e.name == 'svg':
            x = self.M.nuevo('c-svg', 'svg-' + hid(self.nombre, path, 'svg'))
            x['extra']['customClass'] = {'value': ['fz-svgw']}
            sv = copy.copy(e)
            for d in [sv] + sv.find_all(True):
                d['class'] = list(d.get('class') or []) + ['fz-n']
            x['extra']['svgProperties'] = {'value': {'url': '', 'width': e.get('width', ''), 'height': e.get('height', ''),
                                                     'svgCode': str(sv)}}
            x['extra']['svgImageActions'] = {'value': 'none'}
            x['styles'] = {k: {'value': '', 'unit': ''} for k in self.M.m['c-svg'].get('styles', {})}
            self.textos.append(norm(e.get_text(' ')))
            els.append(x); return x
        if t == 'texto':
            es_h = e.name in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6')
            tag = 'c-heading' if es_h else 'c-rich-text'
            x = self.M.nuevo(tag, ('heading-' if es_h else 'rich-text-') + hid(self.nombre, path, 'txt'))
            extra = ['fz-uno']
            if set(e.get('class') or []) & self.clases_caja() and any(isinstance(c, Tag) and c.name not in ('br',) for c in e.children):
                extra.append('fz-caja')   # texto que la fuente usa como contenedor flex/grid: sus hijos son los ítems
            x['extra']['customClass'] = {'value': self.clases(e, extra)}
            x['extra']['text'] = {'value': f'<{e.name}>' + self.html_limpio(e, con_raiz=False) + f'</{e.name}>'}
        else:
            x = self.M.nuevo('c-rich-text', 'rich-text-' + hid(self.nombre, path, 'atomo'))
            x['extra']['customClass'] = {'value': ['fz-atomo']}
            at = copy.copy(e)
            for d in [at] + at.find_all(True):
                d['class'] = list(d.get('class') or []) + ['fz-n']
            x['extra']['text'] = {'value': self.html_limpio(at)}
        self.textos.append(norm(e.get_text(' ')))
        els.append(x); return x

    def poner(self, e, path, padre, els):
        """Coloca el nodo fuente e bajo el nodo GHL padre (tipo 'section'|'row'|'col')."""
        if e.has_attr('data-fz-d7'):   # D7: hueco de la maqueta → columna neutra donde widgets() pone el widget
            if padre['type'] == 'row':
                col = self._col(path + '/d7', ['fz-anon', 'fz-d7']); els.append(col); padre['child'].append(col['id'])
            else:   # bajo columna o sección: fila + columna neutras (display:contents), el widget queda en el flujo del padre
                fa = self._fila(path + '/d7', ['fz-anon']); els.append(fa); padre['child'].append(fa['id'])
                col = self._col(path + '/d7', ['fz-anon', 'fz-d7']); els.append(col); fa['child'].append(col['id'])
            self.d7_slot[e['data-fz-d7']] = col['id']
            return
        if e.name == 'form' and e.has_attr('data-maqueta'):
            sec = e.find_parent('section')
            if sec is not None and sec.get('id') in self.reemplaza:
                return   # D1: el formulario conectado del borrador la reemplaza (va en su fila propia al final de la sección)
        pk = padre['type'] if padre['type'] != 'section' else 'section'
        t = tipo(e)
        if t == 'cont':
            if pk == 'row':
                nodo = self._col(path, self.clases(e, []))
            else:
                nodo = self._fila(path, self.clases(e, []))
            els.append(nodo); padre['child'].append(nodo['id'])
            self.hijos_de(e, path, nodo, els)
            return
        # hoja
        if pk == 'col':
            x = self.hoja(e, path, els); padre['child'].append(x['id']); return
        if pk == 'row':
            raise RuntimeError('hoja bajo fila sin anónima')
        # sección → fila + col anónimas
        fa = self._fila(path + '/a', ['fz-anon']); els.append(fa); padre['child'].append(fa['id'])
        ca = self._col(path + '/a', ['fz-anon']); els.append(ca); fa['child'].append(ca['id'])
        x = self.hoja(e, path, els); ca['child'].append(x['id'])

    def hijos_de(self, e, path, nodo, els):
        hs = hijos(e)
        k = nodo['type']
        if k == 'row':
            grupo = None
            for i, c in enumerate(hs):
                if c.has_attr('data-fz-d7'):   # D7: el hueco es una columna propia
                    grupo = None
                    col = self._col(f'{path}/{i}/d7', ['fz-anon', 'fz-d7']); els.append(col); nodo['child'].append(col['id'])
                    self.d7_slot[c['data-fz-d7']] = col['id']
                elif tipo(c) == 'cont':
                    grupo = None; self.poner(c, f'{path}/{i}', nodo, els)
                else:
                    if grupo is None:
                        grupo = self._col(f'{path}/{i}/anon', ['fz-anon']); els.append(grupo); nodo['child'].append(grupo['id'])
                    x = self.hoja(c, f'{path}/{i}', els); grupo['child'].append(x['id'])
            ncol = sum(1 for cid in nodo['child'])
            for el in els:
                if el['id'] in nodo['child']: el['noOfColumns'] = ncol
        else:
            for i, c in enumerate(hs):
                self.poner(c, f'{path}/{i}', nodo, els)

    def bloques(self):
        b = self.sopa.body
        out = []
        for c in hijos(b):
            if c.name == 'main': out += hijos(c)
            elif c.name in ('script', 'style', 'noscript', 'template'): continue
            else: out.append(c)
        return [x for x in out if x.name not in ('script', 'style')]

    def seccion(self, e, i):
        if e.get('id'): sid = 'section-' + e['id']
        else:
            base = 'section-' + ((e.get('class') or [e.name])[0])
            sid = base; k = 2
            while sid in self.ids_seccion.values(): sid = f'{base}-{k}'; k += 1
        self.ids_seccion[i] = sid
        s = self.M.nuevo('c-section', sid)
        neutro_caja(s)
        cl = self.clases(e, [])
        s['extra']['customClass'] = {'value': cl}
        s['extra']['allowRowMaxWidth'] = {'value': True}
        s['extra']['bgImage'] = {'value': {'mediaType': 'image', 'url': '', 'opacity': '1', 'options': 'bgCover',
                                           'svgCode': '', 'videoUrl': '', 'videoThumbnail': '', 'videoLoop': True}}
        s['extra']['sticky'] = {'value': 'noneSticky'}
        s['extra']['visibility'] = {'value': {'hideDesktop': False, 'hideTablet': False, 'hideMobile': False}}
        s['title'] = (e.get('class') or [e.name])[0]
        s['classStr'] = ' '.join(cl + ['fullSection'])
        els = []
        self.hijos_de_seccion(e, str(i), s, els)
        gen = copy.deepcopy(self.M.m.get('_general_seccion') or {})
        gen['sectionStyles'] = ''
        return {'id': sid, 'metaData': s, 'elements': els, 'general': gen}

    def hijos_de_seccion(self, e, path, s, els):
        for j, c in enumerate(hijos(e)):
            if c.name in ('script', 'style'): continue
            self.poner(c, f'{path}/{j}', s, els)

    # ---------- widgets conectados del borrador (CONTRATO: no inventar ids)
    def widgets(self, secciones):
        res = []
        for sb in self.base['sections']:
            E = {x['id']: x for x in sb['elements']}
            todo_sec = ''.join(x.get('extra', {}).get('text', {}).get('value', '') for x in sb['elements'])
            for col in [x for x in sb['elements'] if x.get('type') == 'col']:
                previo = None
                for cid in col.get('child', []):
                    x = E.get(cid)
                    if not x: continue
                    if x.get('tagName') in WIDGETS:
                        # borrador ya compilado por FIEL: el widget vuelve a la misma sección
                        res.append((copy.deepcopy(x), previo or todo_sec, sb['id'] if 'fz-widget' in (x.get('extra', {}).get('customClass', {}).get('value') or []) else None))
                    elif x.get('extra', {}).get('text'):
                        previo = x['extra']['text']['value']
        puestos = []
        for w, previo, sec_previa in res:
            heads = re.findall(r'<h[1-6][^>]*>(.*?)</h[1-6]>', previo or '')
            heads = [norm(BeautifulSoup(h, 'html.parser').get_text()) for h in heads]
            destino = None
            fid = (w.get('extra', {}).get('formId') or {}).get('value')
            if fid in self.form_sec:   # D1: el comentario de la fuente nombra este formulario → va a la sección de su maqueta
                s = next((s for s in secciones if s['id'] == 'section-' + self.form_sec[fid]), None)
                if s: destino = (s, None)
            if not destino and sec_previa:
                s = next((s for s in secciones if s['id'] == sec_previa), None)
                if s: destino = (s, None)
            for s in ([] if destino else secciones):
                E = {x['id']: x for x in s['elements']}
                for col in [x for x in s['elements'] if x.get('type') == 'col']:
                    for cid in col['child']:
                        tx = E[cid].get('extra', {}).get('text', {}).get('value', '')
                        if heads and any(h and h in norm(BeautifulSoup(tx, 'html.parser').get_text()) for h in heads):
                            destino = (s, col)
                if destino: break
            if not destino: raise SystemExit(f'widget {w["id"]} sin destino')
            s, col = destino
            w['extra'].setdefault('customClass', {'value': []})
            w['extra']['customClass']['value'] = ['fz-widget']
            fr = self._fila(s['id'] + '/w/' + w['id'], ['fila', 'fz-widget-fila'])
            cw = self._col(s['id'] + '/w/' + w['id'], ['fz-anon'])
            fr['child'].append(cw['id']); cw['child'].append(w['id'])
            s['metaData']['child'].append(fr['id']); s['elements'] += [fr, cw, w]
            puestos.append({'widget': w['id'], 'tag': w['tagName'], 'seccion': s['id']})
        if not self.d7_slot: return puestos
        for s in secciones:   # D7: el widget sale de su fila propia y entra en el hueco de la maqueta
            E = {x['id']: x for x in s['elements']}
            for fr in [x for x in s['elements'] if 'fz-widget-fila' in (x.get('extra', {}).get('customClass', {}).get('value') or [])]:
                cw = E[fr['child'][0]]; w = E[cw['child'][0]]
                fid = (w.get('extra', {}).get('formId') or {}).get('value')
                slot = self.d7_slot.get(fid)
                if not slot and s['id'].startswith('section-'):
                    slot = self.d7_slot.pop('sec:' + s['id'][len('section-'):], None)
                if not slot or slot not in E: continue
                E[slot]['child'].append(w['id'])
                s['metaData']['child'].remove(fr['id'])
                s['elements'] = [x for x in s['elements'] if x['id'] not in (fr['id'], cw['id'])]
                for p in puestos:
                    if p['widget'] == w['id']: p['d7'] = slot
        return puestos

    def compilar(self):
        bl = self.bloques()
        secs = [self.seccion(e, i) for i, e in enumerate(bl)]
        wid = self.widgets(secs)
        return secs, wid


# ============================================================== CSS
def _split_top(s, sep=','):
    out, buf, d, q = [], '', 0, None
    i = 0
    while i < len(s):
        ch = s[i]
        if q:
            buf += ch
            if ch == '\\' and i + 1 < len(s): buf += s[i + 1]; i += 2; continue
            if ch == q: q = None
        elif ch in '"\'': q = ch; buf += ch
        elif ch in '([': d += 1; buf += ch
        elif ch in ')]': d -= 1; buf += ch
        elif ch == sep and d == 0: out.append(buf); buf = ''
        else: buf += ch
        i += 1
    out.append(buf)
    return [x.strip() for x in out]


def tokens_selector(s):
    """'a > b c' → [(None,'a'),('>','b'),(' ','c')]"""
    res, buf, d, q, comb = [], '', 0, None, None
    i = 0
    s = s.strip()
    while i < len(s):
        ch = s[i]
        if q:
            buf += ch
            if ch == '\\' and i + 1 < len(s): buf += s[i + 1]; i += 2; continue
            if ch == q: q = None
            i += 1; continue
        if ch in '"\'': q = ch; buf += ch; i += 1; continue
        if ch == '\\': buf += s[i:i + 2]; i += 2; continue
        if ch in '([': d += 1
        if ch in ')]': d -= 1
        if d == 0 and (ch in '>+~' or ch.isspace()):
            j = i; c = ' '
            while j < len(s) and (s[j].isspace() or s[j] in '>+~'):
                if s[j] in '>+~': c = s[j]
                j += 1
            if buf: res.append((comb, buf)); buf = ''
            comb = c if res else None
            i = j; continue
        buf += ch; i += 1
    if buf: res.append((comb, buf))
    return res


FUNC = re.compile(r':(is|where|not|matches)\(')
ESTRUCT = re.compile(r':(first-child|last-child|only-child|nth-child\([^)]*\)|nth-last-child\([^)]*\))')


def reescribir_compuesto(c):
    """tag → :where(.text-output>div T:not(.fz-uno>div>T),.fz-T):not(zq) (misma especificidad); recursivo en :is/:where/:not."""
    # recursión en argumentos de :is/:where/:not
    def rec(m_start):
        pass
    out, i = '', 0
    m = re.match(r'^([a-zA-Z][a-zA-Z0-9-]*|\*)', c)
    resto = c
    pre = ''
    if m:
        t = m.group(1).lower(); resto = c[m.end():]
        if t in MAPEADAS:
            pre = f':where(.text-output>div {t}:not(.fz-uno>div>{t}),.fz-{t}):not(zq)'
        else:
            pre = m.group(1)
    # funcionales
    res, i = '', 0
    while i < len(resto):
        mm = FUNC.match(resto, i)
        if mm:
            j = mm.end(); d = 1; k = j
            while k < len(resto) and d:
                if resto[k] == '(': d += 1
                elif resto[k] == ')': d -= 1
                k += 1
            arg = resto[j:k - 1]
            arg2 = ','.join(reescribir_relativo(a) for a in _split_top(arg))
            res += f':{mm.group(1)}({arg2})'; i = k; continue
        ms = ESTRUCT.match(resto, i)
        if ms:
            res += estructural(ms.group(0)); i = ms.end(); continue
        res += resto[i]; i += 1
    return pre + res


def estructural(ps):
    """:first-child/:last-child/:nth-child(n|even|odd) → marca estática de la FUENTE en nodos fz-n (los hermanos reales
    en GHL son envoltorios), el pseudo real en lo demás. Misma especificidad (0,1,0)."""
    m = re.match(r':(first-child|last-child|only-child|nth-child|nth-last-child)(?:\(\s*([^)]*)\))?', ps)
    k, arg = m.group(1), (m.group(2) or '').strip()
    if k == 'first-child': c = '.fz-i-1'
    elif k == 'last-child': c = '.fz-u-1'
    elif k == 'only-child': c = '.fz-i-1.fz-u-1'
    else:
        pre = 'i' if k == 'nth-child' else 'u'
        arg = re.sub(r'/\*.*?\*/|\s', '', arg)
        if re.fullmatch(r'\d+', arg): c = f'.fz-{pre}-{arg}'
        elif arg in ('even', '2n'): c = f'.fz-{pre}-par'
        elif arg in ('odd', '2n+1'): c = f'.fz-{pre}-impar'
        else:
            mm = re.fullmatch(r'([+-]?\d*)n([+-]\d+)?', arg)
            if not mm: raise ValueError('nth no soportado: ' + ps)
            a = int(mm.group(1)) if mm.group(1) not in ('', '+', '-') else (-1 if mm.group(1) == '-' else 1)
            b = int(mm.group(2) or 0)
            ks = sorted({a * n + b for n in range(0, 80) if 1 <= a * n + b <= 80})
            c = ','.join(f'.fz-{pre}-{k}' for k in ks)
        ps = re.sub(r'/\*.*?\*/', '', ps)
    return f':where({c},:not(.fz-n){ps}):not(.zq)'


PSEUDO_EL = re.compile(r'(::?(?:before|after|first-line|first-letter|marker|placeholder|selection|backdrop|details-content|-webkit-[\w-]+|file-selector-button))$')


def reescribir_relativo(sel):
    """Reescribe un selector complejo SIN prefijo (para argumentos de :is/:not). El pseudo-elemento final va al final."""
    toks = tokens_selector(sel)
    if not toks: return sel
    pe = ''
    m = PSEUDO_EL.search(toks[-1][1])
    if m and toks[-1][1] != m.group(1):
        pe = m.group(1); toks[-1] = (toks[-1][0], toks[-1][1][:m.start()])
    return _relativo(toks) + pe


# Envoltorios de GHL entre dos nodos de la fuente (medido en el HTML de las 14 previews): `A > B` en la preview exige que
# entre A y B haya solo estos (R4 · hijo; R5 · + .image-container/.svg-component, K31).
ENV = ':not(.fz-n,.inner,.c-wrapper,.text-output,.fz-anon,.fz-svgw,.image-container,.svg-component,div:not([class]),div[class=""])'
_EN_PREVIEW = [False]   # lo pone reescribir_selector: hijo e i14 solo con el prefijo de la preview (el lienzo tiene otra cadena)


def _relativo(toks):
    if _EN_PREVIEW[0]:
        herm = any(c in ('+', '~') for c, _ in toks)
        if herm: return _relativo_hermano(toks)
        if any(c == '>' for c, _ in toks): return _relativo_hijo(toks)
    return _relativo_v1(toks)


def _relativo_hijo(toks):
    """R4 · hijo (Kit P1): `A > B` = B descendiente de A sin otro nodo fuente NI otro nodo con clase que no sea envoltorio
    de GHL en el medio (los nodos que mete un script, `.kd-aura > i`, ya no matchean)."""
    acc = ''
    for comb, comp in toks:
        c2 = reescribir_compuesto(comp)
        if comb is None: acc = c2
        elif comb == ' ': acc = f'{acc} {c2}'
        elif comb == '>': acc = f'{acc} {c2}:where(:not({acc} .fz-n {c2})):where(:not({acc} {ENV} {c2}))'
    return acc


def _relativo_hermano(toks):
    """R5 · I14: en `A+B`/`A~B` el hermano envuelto va en un .c-wrapper que NO es columna ni fila (las columnas y filas
    son nodos de la fuente). Con W = .c-wrapper,.c-column,.c-row, `.fila-zona h2+p` pegaba en el p de la otra columna."""
    acc = ''
    for comb, comp in toks:
        c2 = reescribir_compuesto(comp)
        if comb is None: acc = c2
        elif comb == ' ': acc = f'{acc} {c2}'
        elif comb == '>': acc = f'{acc} {c2}:where(:not({acc} .fz-n {c2}))'
        elif comb in '+~':
            pre_acc, ult = toks_last(acc)
            W = ':where(.c-wrapper:not(.c-column):not(.c-row))'
            A = f':is({acc},{pre_acc}{W}:has({ult}))'
            acc = f':is({A}{comb}{c2},{A}{comb}{W} {c2})'
    return acc


def _relativo_v1(toks):
    acc = ''
    for comb, comp in toks:
        c2 = reescribir_compuesto(comp)
        if comb is None:
            acc = c2
        elif comb == ' ':
            acc = f'{acc} {c2}'
        elif comb == '>':
            acc = f'{acc} {c2}:where(:not({acc} .fz-n {c2}))'
        elif comb in '+~':
            # el hermano de la fuente puede estar envuelto en un c-wrapper / columna anónima de GHL
            pre_acc, ult = toks_last(acc)
            W = ':where(.c-wrapper,.c-column,.c-row)'
            A = f':is({acc},{pre_acc}{W}:has({ult}))'
            acc = f':is({A}{comb}{c2},{A}{comb}{W} {c2})'
    return acc


def toks_last(acc):
    t = tokens_selector(acc)
    if len(t) <= 1: return ('', t[0][1] if t else acc)
    ult = t[-1][1]
    pre = acc[:acc.rfind(ult)]
    return (pre, ult)


def es_html(comp):
    if comp in ('html', ':root'): return True
    if comp.startswith('html'): return True
    cl = re.findall(r'\.([\w-]+)', comp)
    resto = re.sub(r'\.[\w-]+', '', comp)
    return bool(cl) and all(c in HTML_CLASES for c in cl) and resto.strip() == ''


def reescribir_selector(sel, pfx=PFX):
    _EN_PREVIEW[0] = (pfx == PFX)
    try: return _reescribir_selector(sel, pfx)
    finally: _EN_PREVIEW[0] = False


def _reescribir_selector(sel, pfx=PFX):
    sel = sel.strip()
    toks = tokens_selector(sel)
    if not toks: return sel
    if len(toks) == 1 and toks[0][1] in ('html', ':root'): return sel
    cab = ''
    if es_html(toks[0][1]):
        cab = toks[0][1] + ' '; toks = toks[1:]
        if not toks: return sel
    primero = toks[0][1]
    if re.match(r'^body\b', primero):
        resto_c = primero[4:]
        # M10 (r5): `body …` pesa (0,0,1) de tipo en la fuente; `#preview-container` (un div) lo pierde y empata con reglas
        # sin body (termómetro .escala>.tramo:hover transparente). Con M10=1 la preview usa `div#preview-container`.
        p0 = 'div' + pfx if (pfx == PFX and len(toks) > 1 and os.environ.get('M10', '1') == '1') else pfx  # solo `body X` (body solo no compite)
        base = p0 + reescribir_compuesto(resto_c) if resto_c else p0
        cola = ''.join((' ' if c == ' ' else c) + x for c, x in toks[1:])
        if cola:
            return cab + base + ' ' + reescribir_relativo(re.sub(r'^\s*[>+~]?\s*', '', cola)) if toks[1][0] == ' ' \
                else cab + reescribir_relativo(base + cola)
        return cab + base
    rel = ''.join(((' ' + c + ' ') if c and c in '>+~' else (' ' if c else '')) + x for c, x in toks)
    return cab + pfx + ' ' + reescribir_relativo(rel)


def props_animadas(css_txt):
    s = set()
    for m in re.finditer(r'@keyframes[^{]+\{((?:[^{}]*\{[^}]*\})*)\s*\}', css_txt):
        s |= set(re.findall(r'([a-z-]+)\s*:', m.group(1)))
    return s


def decls_txt(contenido, animadas, forzar=True):
    ds = tinycss2.parse_declaration_list(contenido, skip_comments=True, skip_whitespace=True)
    out = []
    for d in ds:
        if d.type != 'declaration': continue
        v = tinycss2.serialize(d.value).strip()
        imp = d.important
        n = d.lower_name if not d.name.startswith('--') else d.name
        if forzar and not imp and FORZAR.match(n) and n not in animadas: imp = True
        out.append(f'{n}:{v}' + ('!important' if imp else ''))
    return ';'.join(out)


def portar(css_txt, url_fn, pfx, animadas, log, en_contenedor=False):
    reglas = tinycss2.parse_stylesheet(css_txt, skip_comments=True, skip_whitespace=True)
    out = []
    for r in reglas:
        if r.type == 'qualified-rule':
            pre = tinycss2.serialize(r.prelude).strip()
            if re.match(r'^(from|to|\d)', pre): continue
            sels = []
            for s in _split_top(pre):
                try: sels.append(reescribir_selector(s, pfx))
                except Exception as ex: log.append(f'selector no reescrito: {s} ({ex})'); sels.append(pfx + ' ' + s)
            out.append(','.join(sels) + '{' + decls_txt(url_fn(tinycss2.serialize(r.content)), animadas) + '}')
        elif r.type == 'at-rule':
            k = r.lower_at_keyword
            pre = tinycss2.serialize(r.prelude).strip()
            if k in ('keyframes', '-webkit-keyframes', 'font-face', 'property', 'counter-style'):
                if en_contenedor: continue
                out.append(f'@{k} {pre}' + '{' + url_fn(tinycss2.serialize(r.content)) + '}')
            elif k in ('media', 'supports', 'layer'):
                inner = portar(tinycss2.serialize(r.content), url_fn, pfx, animadas, log, en_contenedor)
                if en_contenedor and k == 'media':
                    cq = media_a_container(pre)
                    if cq is None: continue
                    out.append(f'@container lienzo {cq}' + '{' + inner + '}')
                else:
                    out.append(f'@{k} {pre}' + '{' + inner + '}')
            elif k == 'import':
                log.append('@import ignorado: ' + pre)
            else:
                log.append('at-rule ignorada: @' + k)
    return '\n'.join(out)


def media_a_container(pre):
    """'(max-width:640px)' → '(max-width:640px)'; si hay otra cosa que no sea ancho → None (no aplica al lienzo)."""
    p = pre.lower().replace('screen and', '').strip()
    if re.search(r'prefers|hover|pointer|orientation|print|resolution', p): return None
    if not re.fullmatch(r'(\(\s*(max|min)-width\s*:\s*[\d.]+px\s*\)\s*(and\s*)?)+', p): return None
    return p


def reescribir_urls(texto, base):
    """url() reales (tokens de tinycss2), sin tocar lo que va adentro de data: URIs."""
    def walk(toks):
        for t in toks:
            if t.type == 'url':
                if not t.value.startswith(('data:', '#', 'http')):
                    t.value = a_biblio(t.value, base)
                    t.representation = 'url("%s")' % t.value
            elif t.type == 'function' and t.lower_name == 'url':
                a = [x for x in t.arguments if x.type == 'string']
                if a and not a[0].value.startswith(('data:', '#', 'http')):
                    a[0].value = a_biblio(a[0].value, base); a[0].representation = '"%s"' % a[0].value
            elif t.type == 'function':
                walk(t.arguments)
            elif t.type in ('() block', '[] block', '{} block'):
                walk(t.content)
    toks = tinycss2.parse_component_value_list(texto)
    walk(toks)
    return tinycss2.serialize(toks)


def hojas_de(html, ruta):
    """Hojas en el ORDEN DEL DOCUMENTO (<link rel=stylesheet> y <style> intercalados): la cascada depende de eso
    (Kit tiene un <style> antes de los <link> de _detalles y cinco después; v1b ponía todos los <link> primero)."""
    out = []
    for m in re.finditer(r'<link[^>]+rel="stylesheet"[^>]*href="([^"]+)"[^>]*>|<style[^>]*>(.*?)</style>', html, re.S):
        h, s = m.group(1), m.group(2)
        if h is not None:
            if h.startswith('http'): continue
            f = (ruta.parent / h).resolve()
            out.append(('h', f, f.read_text(encoding='utf-8')))
        else:
            out.append(('s', ruta, s))
    return out


PUENTES = """
/* ===== FIEL · puentes del COMPILADOR (antes del CSS de la fuente; ver references/compilador-fiel.md) ===== */
{P} :where(.c-section>.inner,.c-row>.inner,.c-column>.inner,.fz-anon,.c-heading.c-wrapper,.c-rich-text.c-wrapper,.c-paragraph.c-wrapper,.c-image.c-wrapper,.image-container,.image-container>div,.image-container>div>div,.fz-atomo,.fz-uno>div,.fz-uno>div>:is(ul,ol),.fz-svgw,.fz-svgw>.svg-component,.c-svg.c-wrapper,.fz-widget-fila>.inner){display:contents}
{P} :where(.fz-atomo>div){display:contents}
{P} :where(.fz-atomo) :where(input,button,select,textarea,label,fieldset,legend){all:revert}
{P} :where(.c-wrapper,.inner,.image-container,.svg-component)>span:empty{display:none}
{P} :where(.fz-n.c-section,.fz-n.c-row,.fz-n.c-column,.fz-anon){width:auto!important;flex:0 1 auto!important;padding-left:0!important;padding-right:0!important;margin-left:0!important;margin-right:0!important;padding-top:0;padding-bottom:0;margin-top:0;margin-bottom:0;max-width:none;position:static;z-index:auto;background:none;box-shadow:none;border:0;border-radius:0;backdrop-filter:none;animation:none}
{P} :where(.fz-n.fz-figure,.fz-n.fz-blockquote){margin:1em 40px!important}
{P} :where(.fz-n.fz-dl){margin-top:1em;margin-bottom:1em}
{P} :where(.fz-n.fz-dd){margin-left:40px!important}
{P} :where(.fz-uno,.fz-atomo,.fz-atomo>div,.fz-uno>div){font-family:inherit;font-size:inherit;font-weight:inherit;font-style:inherit;line-height:inherit;color:inherit;letter-spacing:inherit;text-align:inherit;text-transform:inherit;text-shadow:none;word-break:normal;padding:0;margin:0;background:none;border:0;box-shadow:none;width:auto;height:auto}
{P} :where(.fz-uno>div>:is(h1,h2,h3,h4,h5,h6,p,blockquote)){display:contents}
{P} :where(.fz-n):is(h1,h2,h3,h4,h5,h6,p):empty::after{content:none}
{P} .fz-uno>div>*{margin:0!important;padding:0!important;font:inherit!important;color:inherit!important;letter-spacing:inherit!important;text-transform:inherit!important;text-align:inherit!important;text-wrap:inherit!important;line-height:inherit!important;list-style:inherit!important}
{P} :where(.c-heading,.c-rich-text,.c-paragraph,.c-image).c-wrapper{word-break:normal}
{P} :where(.text-output li){padding-left:0}
{P} :where(.text-output li)::before{content:none;display:inline;font-weight:inherit;margin:0;text-align:inherit;white-space:inherit;width:auto}
{P} :where(.c-custom-code.c-wrapper:has(.fiel-isla),.c-custom-code.c-wrapper:has(.fiel-ld)){position:absolute!important;width:0!important;height:0!important;overflow:hidden!important;padding:0!important;margin:0!important}
{P} :where(img.fz-img){max-width:100%}
"""
# v1d · pie: display:contents en el div>h/p de TODOS los textos (antes solo fz-caja): la caja del texto es la de la fuente (V13 «©»).
# v1d · atomo: el div interno del átomo es display:contents (el átomo vuelve a ser ítem flex/grid de su padre, V13 círculos).
# v1d · ua: márgenes del navegador de figure/blockquote/dl/dd, que en GHL son div (V13 retrato de Daniel).
# R4 · wrap: GHL pone body{overflow-wrap:break-word}; la fuente hereda normal (reloj-sos 390, adaptación 1920).
# R4 · sombra (I08): la fila de la fuente justo antes de un widget conectado sube a su propio contexto (sin :where: el
#      puente fz-n pone position:static con la misma especificidad).
# R4 · d7b (I12.1): el hermano de una columna D7 va arriba (align-self:start), como en la fuente (Home blog 1920).
PUENTES = (PUENTES + '\n{P}{overflow-wrap:normal;word-wrap:normal}\n'
           + '{P} .c-row.fz-n:has(+ .fz-widget-fila){position:relative;z-index:1}\n'
           + '{P} :where(.inner>.c-row.fz-n:has(~ .c-row>.inner>.fz-d7)){align-self:start}\n')
PUENTES_BASE = PUENTES
# R4 · d7min (I12.2): en Home la maqueta D7 (min-content 362 por el <select>) ensanchaba la pista 1fr de .fila-contacto
# (≤1100 px); sin maqueta la pista mide 350. Solo Home. Se suma por página en Compilador.__init__.
D7MIN = {'home': '@media (max-width:1100px){{P} .fila-contacto{grid-template-columns:minmax(362px,1fr)!important}}\n'}
FUENTES0 = None   # se fija abajo (urange)

FUENTES = """@font-face{font-family:"Bricolage Grotesque";src:url("https://files.leadconnectorhq.com/file/6b08f14a3abd658855d91b2a/pruba-bricolagegrotesque-normal-400-800.woff2") format("woff2");font-weight:400 800;font-style:normal;font-display:swap}
@font-face{font-family:"Figtree";src:url("https://files.leadconnectorhq.com/file/6b08f16eab9c968c9c94ff42/pruba-figtree-var.ttf") format("truetype");font-weight:300 900;font-style:normal;font-display:swap}
"""
FUENTES0 = FUENTES


def fuentes_con_rango(fu):
    """R4 · urange: la fuente carga Google Fonts = subconjuntos con unicode-range; un glifo fuera de ellos («≤», «→») lo
    dibuja una fuente del sistema. Nuestros archivos son completos: el @font-face lleva la unión de los rangos de Google
    (google-rangos.json). Solo si la página usa Google Fonts (la home usa archivos locales completos)."""
    rangos = json.loads((AQUI / 'google-rangos.json').read_text(encoding='utf-8'))
    def r(m):
        b = m.group(0); fam = re.search(r'font-family:"([^"]+)"', b).group(1)
        return b[:-1] + ';unicode-range:' + rangos[fam] + '}' if fam in rangos else b
    return re.sub(r'@font-face\{[^}]*\}', r, fu)


def css_pagina(C, log):
    hojas = hojas_de(C.html, C.ruta)
    total = '\n'.join(x[2] for x in hojas)
    anim = props_animadas(re.sub(r'/\*.*?\*/', '', total, flags=re.S))
    partes_p, partes_l = [], []
    for kind, f, txt in hojas:
        base = f.parent
        def url_fn(s, base=base):
            return reescribir_urls(s, base)
        nombre = f.relative_to(SITIO).as_posix() if kind == 'h' else 'style@' + f.name
        partes_p.append(f'/* {nombre} */\n' + portar(txt, url_fn, PFX, anim, log))
        if LIENZO: partes_l.append(portar(txt, url_fn, PFX_L, anim, log, en_contenedor=True))
    extra = []
    for cl, w, h in C.reglas_img:
        extra.append(f'{PFX} :where(.{cl}){{width:{w}px;aspect-ratio:{w}/{h}}}')
    for cl, d in C.reglas_fu:
        # estilo inline de la fuente: gana a todo salvo !important → mismo trato que las reglas (FORZAR) + doble id
        extra.append(f'{PFX}{PFX} .{cl}{{{decls_txt(reescribir_urls(d, C.ruta.parent), anim)}}}')
    css = (FUENTES + PUENTES.replace('{P}', PFX) + '\n'.join(extra) + '\n' + '\n'.join(partes_p)
           + '\n/* ===== FIEL · lienzo del editor: @media de la fuente como @container lienzo ===== */\n'
           + '\n'.join(x for x in partes_l if x.strip()))
    if LIENZO_PY:
        import lienzo   # fiel/compilar/lienzo.py (dueño LIENZO, D4): todo bajo #previewer, la preview no cambia (L02.3)
        css = css + '\n' + lienzo.css_lienzo(C, anim, log)
    return css, anim


# Átomos del lienzo (dueño LIENZO, `fiel/compilar/atomos.py`): el gancho es `atomos.enganchar(compilar, activo, piezas)`
# (L05, el mismo que usa fiel/lienzo/compilar_a.py). ATOMOS_PY = páginas (coma), 'todas' o '' (apagado); PIEZAS=0 apaga
# las piezas D13 (raya transparente / <mark fz-mk> / <blockquote fz-bq>, que SÍ cambian el HTML de la preview).
# Solo cuando corre como programa (pasar.sh/orq.sh/repaso.sh o el atajo compilar_r3.py): `enganchar_atomos()`.
ATOMOS_DEF = ('gracias-gestion,gracias-cuidadores,gracias-adaptacion,gracias-kit,'   # L04 (familia gracias)
              'termometro,tensiometro,oximetro,reloj-sos')                          # L05 (familia fichas, A7d)
ATOMOS_PAGS = set(x for x in os.environ.get('ATOMOS_PY', ATOMOS_DEF).split(',') if x)


def enganchar_atomos():
    if not ATOMOS_PAGS: return
    cargar_atomos().enganchar(sys.modules[__name__], activo=atomos_en, piezas=os.environ.get('PIEZAS', '1') == '1')


def atomos_en(nombre):
    return 'todas' in ATOMOS_PAGS or nombre in ATOMOS_PAGS


def cargar_atomos():
    """K33: ATOMOS_ARCHIVO=<ruta> fija la versión de atomos.py que entra a los borradores (LIENZO lo cambia en el lugar);
    sin la variable, fiel/compilar/atomos.py."""
    if 'atomos' in sys.modules: return sys.modules['atomos']
    f = os.environ.get('ATOMOS_ARCHIVO')
    if not f:
        import atomos
        return atomos
    import importlib.util
    spec = importlib.util.spec_from_file_location('atomos', str(Path(f).resolve()))
    m = importlib.util.module_from_spec(spec); sys.modules['atomos'] = m; spec.loader.exec_module(m)
    return m


# ============================================================== validación
def validar(C, pd, puestos):
    errores = []
    ids = []
    for s in pd['sections']:
        ids.append(s['id'])
        for e in s['elements']: ids.append(e['id'])
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup: errores.append(f'ids duplicados: {dup[:5]}')
    for s in pd['sections']:
        E = {e['id']: e for e in s['elements']}
        refs = list(s['metaData']['child'])
        for e in s['elements']: refs += e.get('child', [])
        falt = [r for r in refs if r not in E]
        if falt: errores.append(f'{s["id"]}: child sin elemento {falt[:3]}')
        alc = set()
        def rec(i):
            alc.add(i)
            for c in E[i].get('child', []): rec(c)
        for r in s['metaData']['child']: rec(r)
        sueltos = set(E) - alc
        if sueltos: errores.append(f'{s["id"]}: elementos sin padre {sorted(sueltos)[:3]}')
        for e in s['elements']:
            if e.get('type') == 'row' and any(E[c].get('type') != 'col' for c in e.get('child', [])):
                errores.append(f'fila {e["id"]} con hijo que no es columna')
        for r in s['metaData']['child']:
            if E[r].get('type') != 'row': errores.append(f'sección {s["id"]} con hijo que no es fila')
    blob = json.dumps(pd, ensure_ascii=False)
    for pat in (r'vercel\.app', r'127\.0\.0\.1', r'file:///', r'(?:src|href)=\\?"\.\./', r'Add a Title Here', r'Lorem ipsum'):
        if re.search(pat, blob, re.I): errores.append(f'higiene: {pat}')
    # texto: mismo texto que la fuente, en orden
    fuente = norm(' '.join(norm(b.get_text(' ')) for b in C.bloques()))
    comp = norm(' '.join(C.textos))
    if fuente != comp:
        import difflib
        d = list(difflib.unified_diff(fuente.split(), comp.split(), lineterm='', n=2))[:20]
        errores.append('texto distinto: ' + ' '.join(d))
    hs_f = [h.name for b in C.bloques() for h in b.find_all(re.compile('^h[1-6]$'))]
    hs_c = re.findall(r'<(h[1-6])[\s>]', ''.join(e.get('extra', {}).get('text', {}).get('value', '')
                                                  for s in pd['sections'] for e in orden(s)))
    if hs_f != hs_c: errores.append(f'niveles H distintos: {hs_f} vs {hs_c}')
    return errores


def orden(s):
    E = {e['id']: e for e in s['elements']}
    out = []
    def rec(i):
        out.append(E[i])
        for c in E[i].get('child', []): rec(c)
    for r in s['metaData']['child']: rec(r)
    return out


# ============================================================== main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pagina')
    ap.add_argument('--base', required=True)
    ap.add_argument('--salida', default=str(AQUI / 'salida'))
    ap.add_argument('--sin-runtime', action='store_true')
    a = ap.parse_args()
    if a.pagina not in PAGINAS: raise SystemExit('página desconocida')
    base = json.loads(Path(a.base).read_text(encoding='utf-8'))
    base_pd = base.get('pageData', base)
    C = Compilador(a.pagina, base_pd)
    if C.page_id in PROTEGIDAS: raise SystemExit('protegida')
    log = []
    secs, puestos = C.compilar()
    css, anim = css_pagina(C, log)
    pd = copy.deepcopy(base_pd)
    pd['sections'] = secs
    gps = base_pd['general']['general'].get('pageStyles', '')
    ps = base_pd.get('pageStyles', '')
    prefijo = ps[:len(ps) - len(gps)] if gps and ps.endswith(gps) else (ps if not gps else ps.split(gps)[0])
    pd['general']['general']['pageStyles'] = css
    pd['pageStyles'] = prefijo + css
    pd['trackingCode'] = {'headerCode': '', 'footerCode': ''}
    # JSON-LD de la fuente → isla mínima en la última sección (HTML del servidor)
    lds = re.findall(r'<script type="application/ld\+json">(.*?)</script>', C.html, re.S)
    if lds:
        x = C.M.nuevo('c-custom-code', 'custom-code-' + hid(a.pagina, 'ld'))
        x['extra']['customClass'] = {'value': ['fiel-ld']}
        x['extra']['customCode']['value']['rawCustomCode'] = ''.join(
            f'<script type="application/ld+json">{j}</script>' for j in lds)
        last = pd['sections'][-1]
        E = {e['id']: e for e in last['elements']}
        col = next(e for e in orden(last) if e.get('type') == 'col')
        col['child'].append(x['id']); last['elements'].append(x)
    rt = None
    if not a.sin_runtime:
        f = P / 'fiel/runtime' / f'runtime-{a.pagina}.json'
        if f.exists():
            from insertar import insertar
            rt = json.loads(f.read_text(encoding='utf-8'))
            insertar(pd, rt)
            for s in pd['sections']:
                for e in s['elements']:
                    if 'fiel-isla' in (e.get('extra', {}).get('customClass', {}).get('value') or []):
                        nid = 'custom-code-' + hid(a.pagina, 'isla')
                        for o in s['elements'] + [s['metaData']]:
                            o['child'] = [nid if c == e['id'] else c for c in o.get('child', [])]
                        e['id'] = nid; e['extra']['nodeId'] = 'c' + nid
            pd['trackingCode'] = {'headerCode': rt.get('headerCode', ''), 'footerCode': rt.get('footerCode', '')}
        else:
            log.append('sin runtime de MOVIMIENTO todavía')
    # D27/D28 · opción D (preguntas frecuentes con nivel elegible + respuestas abiertas en el lienzo). FAQ_D apagado
    # por defecto: sin la variable esta página sale byte a byte como antes. Ver faq_d.py.
    import faq_d
    if a.pagina in faq_d.paginas():
        if rt is None:
            log.append('FAQ_D: sin isla → opción D NO aplicada')
        else:
            css, _ms = faq_d.aplicar(a.pagina, pd, css)
            log.append(f'FAQ_D: {len(_ms)} preguntas con rearmado')
    errores = validar(C, pd, puestos)
    sal = Path(a.salida); sal.mkdir(parents=True, exist_ok=True)
    (sal / f'{a.pagina}.json').write_text(json.dumps({'pageData': pd}, ensure_ascii=False, indent=1), encoding='utf-8')
    (sal / f'{a.pagina}.css').write_text(css, encoding='utf-8')
    inf = {'version': VERSION, 'pagina': a.pagina, 'pageId': C.page_id, 'secciones': [s['id'] for s in secs],
           'elementos': sum(len(s['elements']) for s in pd['sections']), 'css_bytes': len(css.encode()),
           'widgets': puestos, 'runtime': bool(rt), 'errores': errores, 'log': log[:40],
           'sha256': hashlib.sha256(json.dumps(pd, ensure_ascii=False, sort_keys=True).encode()).hexdigest()}
    (sal / f'{a.pagina}.informe.json').write_text(json.dumps(inf, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({k: inf[k] for k in ('version', 'pagina', 'secciones', 'elementos', 'css_bytes', 'widgets', 'runtime', 'errores', 'sha256')}, ensure_ascii=False, indent=1))
    if log: print('LOG:', *log[:15], sep='\n  ')
    sys.exit(1 if errores else 0)


if __name__ == '__main__':
    sys.modules.setdefault('compilar', sys.modules[__name__])   # lienzo.py/atomos.py ven ESTE módulo (globales por página: HTML_CLASES, FUENTES, PUENTES)
    enganchar_atomos()
    main()
