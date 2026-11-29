"""ACTIVOS · ruta FIEL · inventario de todo lo visual que usan las 14 páginas fuente.

Dos pasadas que se suman:
  1. estática: HTML (img/srcset/picture/video/poster/source/icon/og:image/style url()/data-* con extensión),
     CSS que carga cada página (recursivo por @import, url() resueltas contra la hoja), JS que carga cada página
     (strings con extensión de imagen/video/fuente, y los mapas de detalles.js / ronda8.js que arman rutas).
  2. red: Playwright (Edge) sobre el servidor propio, registrando cada pedido image/media/font/fetch/xhr/other
     durante una pasada completa (bajar lento, subir, hover en lo clickeable, abrir acordeones y menú móvil)
     a 1920/768/390, con y sin reduced-motion.
Salida: fiel/activos/INVENTARIO.json  { ruta_local: {paginas, usos, bytes, sha256, mime, existe} , ... }
        y bajo la clave "_externos" lo que viene de otro host (Google Fonts, cdnjs).
uso: uv run -q --with playwright python inventario.py [--solo gracias-gestion] [--sin-red] [--anchos 1920,768,390]
"""
import argparse, hashlib, json, mimetypes, os, re, sys, time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse, unquote

import sys as _s; _s.path.insert(0, str(Path(__file__).resolve().parents[2] / 'comun')); import caso as CASO  # noqa: E402  datos del caso (paginas.json / FIEL_*), ver comun/caso.py
RAIZ = CASO.SITIO
PUERTO = 18915
BASE = f'http://127.0.0.1:{PUERTO}/'
OUT = Path(__file__).with_name('INVENTARIO.json')

PAGINAS = CASO.ARCHIVOS   # de paginas.json
EXT = r'(?:webp|png|jpe?g|gif|svg|avif|ico|mp4|webm|mov|woff2?|ttf|otf)'
RX_EXT = re.compile(r'\.' + EXT + r'$', re.I)
VIDEO_HERMANOS = ('.webm', '.mp4', '.webp')

inv = {}     # ruta -> dict
ext = {}     # url externa -> dict


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def local_de_url(u):
    """URL del servidor propio -> ruta relativa a RAIZ (o None si es externa)."""
    pu = urlparse(u)
    if pu.scheme in ('data', 'blob', 'about', 'javascript'):
        return 'DATA'
    if pu.netloc and pu.netloc != f'127.0.0.1:{PUERTO}':
        return None
    return unquote(pu.path).lstrip('/')


def anotar(u, pagina, uso):
    loc = local_de_url(u)
    if loc == 'DATA':
        return
    if loc is None:
        e = ext.setdefault(u, {'paginas': set(), 'usos': set()})
        e['paginas'].add(pagina); e['usos'].add(uso)
        return
    loc = loc.split('#')[0]
    if not loc or loc.endswith('/'):
        return
    e = inv.setdefault(loc, {'paginas': set(), 'usos': set()})
    e['paginas'].add(pagina); e['usos'].add(uso)


class H(HTMLParser):
    def __init__(s):
        super().__init__(); s.refs = []; s.css = []; s.js = []; s.inline_css = []; s.inline_js = []; s._en = None

    def handle_starttag(s, tag, a):
        a = dict(a)
        if tag == 'img':
            for k in ('src', 'data-src'):
                if a.get(k): s.refs.append((a[k], 'img'))
            for k in ('srcset', 'data-srcset'):
                if a.get(k):
                    for p in a[k].split(','):
                        if p.strip(): s.refs.append((p.strip().split()[0], 'img-srcset'))
        if tag == 'source':
            if a.get('src'): s.refs.append((a['src'], 'source'))
            if a.get('srcset'):
                for p in a['srcset'].split(','):
                    if p.strip(): s.refs.append((p.strip().split()[0], 'source-srcset'))
        if tag == 'video':
            if a.get('src'): s.refs.append((a['src'], 'video'))
            if a.get('poster'): s.refs.append((a['poster'], 'video-poster'))
        if tag == 'link':
            rel = (a.get('rel') or '').lower()
            if 'stylesheet' in rel and a.get('href'): s.css.append(a['href'])
            elif ('icon' in rel or 'preload' in rel or 'image' in rel) and a.get('href'): s.refs.append((a['href'], 'link-' + rel))
        if tag == 'meta' and (a.get('property') or a.get('name') or '') in ('og:image', 'twitter:image') and a.get('content'):
            s.refs.append((a['content'], 'og:image'))
        if tag == 'script':
            if a.get('src'): s.js.append(a['src'])
            else: s._en = 'js'
        if tag == 'style': s._en = 'css'
        if a.get('style'):
            for m in re.finditer(r'url\(\s*([\'"]?)([^\'")]+)\1\s*\)', a['style']): s.refs.append((m.group(2), 'style-attr'))
        for k, v in a.items():
            if k.startswith('data-') and v and RX_EXT.search(v.split('?')[0]):
                s.refs.append((v, 'attr-' + k))
            if k in ('href',) and v and RX_EXT.search(v.split('?')[0]) and tag == 'a':
                s.refs.append((v, 'a-href'))

    def handle_endtag(s, tag):
        s._en = None

    def handle_data(s, d):
        if s._en == 'css': s.inline_css.append(d)
        if s._en == 'js': s.inline_js.append(d)


def css_refs(texto, base_url, pagina, vistos, uso='css'):
    texto = re.sub(r'/\*.*?\*/', '', texto, flags=re.S)
    for m in re.finditer(r'@import\s+(?:url\()?\s*[\'"]?([^\'")\s;]+)', texto):
        u = urljoin(base_url, m.group(1)); hoja(u, pagina, vistos)
    for m in re.finditer(r'url\(\s*([\'"]?)([^\'")]+)\1\s*\)', texto):
        r = m.group(2).strip()
        if r.startswith('data:') or r.startswith('#'): continue
        u = urljoin(base_url, r)
        fuente = bool(re.search(r'\.(woff2?|ttf|otf)(\?|$)', r, re.I))
        anotar(u, pagina, ('fuente-css' if fuente else uso) + ':' + (local_de_url(base_url) or base_url))


def hoja(u, pagina, vistos):
    if u in vistos: return
    vistos.add(u)
    anotar(u, pagina, 'hoja-css')
    loc = local_de_url(u)
    if loc and loc != 'DATA':
        p = RAIZ / loc
        if p.exists(): css_refs(p.read_text(encoding='utf-8', errors='replace'), u, pagina, vistos)
    # externas (Google Fonts) las resuelve la pasada de red


def js_refs(texto, base_url, pagina, origen):
    for m in re.finditer(r'[\'"`]([^\'"`\s${}]*?\.' + EXT + r')(?:\?[^\'"`]*)?[\'"`]', texto, re.I):
        r = m.group(1)
        if r.startswith('data:'): continue
        cands = [urljoin(base_url, r), urljoin(BASE, r.lstrip('/'))]
        for c in cands:
            loc = local_de_url(c)
            if loc and loc != 'DATA' and (RAIZ / loc).exists():
                anotar(c, pagina, 'js-string:' + origen); break


def mapas_detalles(pagina, rel):
    """detalles.js arma `${BASE}tandaN/<v>` + .webp/.webm/.mp4; ronda8.js arma imagenes/web/<img>.webp."""
    p = RAIZ / 'paginas/_detalles/detalles.js'
    t = p.read_text(encoding='utf-8')
    vid = dict(re.findall(r"'([a-z0-9-]+)':\s*(T[12])", t))
    clave = rel.replace('paginas/', '').replace('/index.html', '').replace('.html', '')
    usados = set()
    # entradas de P por página
    m = re.search(r"'" + re.escape(clave) + r"':\s*\[(.*?)\]\s*,\n", t, re.S)
    if m: usados |= set(re.findall(r"v:\s*'([a-z0-9-]+)'", m.group(1)))
    if clave.startswith('gracias-'): usados.add('gr-apertura-' + clave[len('gracias-'):])
    html = (RAIZ / rel).read_text(encoding='utf-8')
    usados |= {f for f in re.findall(r'data-fondo="([^"]+)"', html) if not f.startswith('lienzo:')}
    if 'detalles.js' not in html: usados = set()
    for v in usados:
        tanda = {'T1': 'tanda1', 'T2': 'tanda2'}.get(vid.get(v, ''), '')
        for e in VIDEO_HERMANOS:
            for tt in ([tanda] if tanda else ['tanda1', 'tanda2']):
                f = RAIZ / 'assets-sol' / tt / (v + e)
                if f.exists(): anotar(BASE + f'assets-sol/{tt}/{v}{e}', pagina, 'detalles.js-video' if e != '.webp' else 'detalles.js-poster')
    if 'ronda8.js' in html:
        r8 = (RAIZ / 'paginas/_detalles/ronda8.js').read_text(encoding='utf-8')
        if clave in ('gestion', 'adaptacion'):
            mm = re.search(clave + r":\s*\{[^}]*img:\s*'([^']+)'", r8)
            if mm: anotar(BASE + f'imagenes/web/{mm.group(1)}.webp', pagina, 'ronda8.js-heroe')


def estatico(pagina, rel):
    url = BASE + rel
    p = RAIZ / rel
    h = H(); h.feed(p.read_text(encoding='utf-8'))
    for r, uso in h.refs:
        if CASO.DOMINIO and r.startswith(f'https://{CASO.DOMINIO}/'):  # og:image canónica → equivalente local por nombre
            nombre = r.rsplit('/', 1)[-1]
            hits = list(RAIZ.glob('imagenes/**/' + nombre)) + list(RAIZ.glob('media-home/' + nombre))
            for hh in hits: anotar(BASE + hh.relative_to(RAIZ).as_posix(), pagina, uso + '(canónica ' + r + ')')
            if not hits: ext.setdefault(r, {'paginas': set(), 'usos': set()})['usos'].add(uso + ' SIN LOCAL')
            continue
        anotar(urljoin(url, r), pagina, uso)
    vistos = set()
    for c in h.css: hoja(urljoin(url, c), pagina, vistos)
    for c in h.inline_css: css_refs(c, url, pagina, vistos, 'style-inline')
    for j in h.js:
        u = urljoin(url, j); anotar(u, pagina, 'script')
        loc = local_de_url(u)
        if loc and loc != 'DATA' and (RAIZ / loc).exists():
            js_refs((RAIZ / loc).read_text(encoding='utf-8', errors='replace'), u, pagina, loc)
    for j in h.inline_js: js_refs(j, url, pagina, 'inline')
    mapas_detalles(pagina, rel)


def red(pagina, rel, anchos, log):
    from playwright.sync_api import sync_playwright
    url = BASE + rel
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel='msedge')
        for w in anchos:
            hgt = {1920: 950, 768: 1024, 390: 844}.get(w, 900)
            for rm in ('no-preference', 'reduce'):
                if w == 768 and rm == 'reduce': continue
                ctx = b.new_context(viewport={'width': w, 'height': hgt}, reduced_motion=rm,
                                    is_mobile=(w == 390), has_touch=(w == 390))
                pg = ctx.new_page()
                tag = f'red-{w}-{rm}'
                def req(r, tag=tag):
                    if r.resource_type in ('document', 'script', 'stylesheet') and not RX_EXT.search(urlparse(r.url).path):
                        if r.resource_type == 'stylesheet': anotar(r.url, pagina, 'hoja-css-red')
                        return
                    anotar(r.url, pagina, tag + ':' + r.resource_type)
                pg.on('request', req)
                fallos = []
                pg.on('requestfailed', lambda r: fallos.append(r.url))
                pg.on('response', lambda r: fallos.append(f'{r.status} {r.url}') if r.status >= 400 else None)
                try:
                    pg.goto(url, wait_until='load', timeout=60000)
                    pg.wait_for_timeout(1200)
                    alto = pg.evaluate('document.documentElement.scrollHeight')
                    y = 0
                    while y < alto:
                        y += int(hgt * .6); pg.evaluate(f'window.scrollTo(0,{y})'); pg.wait_for_timeout(260)
                        alto = pg.evaluate('document.documentElement.scrollHeight')
                    pg.wait_for_timeout(1200)
                    for yy in range(y, -1, -int(hgt * .9)):
                        pg.evaluate(f'window.scrollTo(0,{yy})'); pg.wait_for_timeout(120)
                    # acordeones y botones aria-expanded
                    pg.evaluate("""() => { document.querySelectorAll('details').forEach(d => d.open = true); }""")
                    if w == 390:
                        for sel in ['.menu-boton', '[aria-controls]', 'button[aria-expanded]']:
                            el = pg.query_selector(sel)
                            if el and el.is_visible():
                                try: el.click(timeout=1500); pg.wait_for_timeout(500); el.click(timeout=1500)
                                except Exception: pass
                                break
                    else:
                        els = pg.query_selector_all('a, button, summary, [class*=tarjeta], [class*=cta], [class*=equipo]')[:60]
                        for el in els:
                            try:
                                if el.is_visible(): el.hover(timeout=600); pg.wait_for_timeout(60)
                            except Exception: pass
                    pg.wait_for_timeout(800)
                except Exception as e:
                    log.append(f'{pagina} {tag} ERROR {e}')
                for f in fallos: log.append(f'{pagina} {tag} FALLO {f}')
                ctx.close()
        b.close()


def cerrar():
    out = {}
    for loc, e in sorted(inv.items()):
        p = RAIZ / loc
        d = {'paginas': sorted(e['paginas']), 'usos': sorted(e['usos']), 'existe': p.is_file()}
        if p.is_file():
            d['bytes'] = p.stat().st_size; d['sha256'] = sha(p)
            d['mime'] = mimetypes.guess_type(p.name)[0] or ('font/woff2' if p.suffix == '.woff2' else 'application/octet-stream')
        out[loc] = d
    out['_externos'] = {u: {'paginas': sorted(e['paginas']), 'usos': sorted(e['usos'])} for u, e in sorted(ext.items())}
    return out


def es_activo(loc, d):
    """Visual (va a la biblioteca) vs código (CSS/JS que porta el compilador)."""
    return bool(RX_EXT.search(loc))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--solo', default='')
    ap.add_argument('--sin-red', action='store_true')
    ap.add_argument('--anchos', default='1920,768,390')
    ap.add_argument('--salida', default=str(OUT))
    a = ap.parse_args()
    pags = {k: v for k, v in PAGINAS.items() if not a.solo or k in a.solo.split(',')}
    log = []
    for k, rel in pags.items():
        t0 = time.time(); estatico(k, rel)
        if not a.sin_red: red(k, rel, [int(x) for x in a.anchos.split(',')], log)
        print(k, 'ok', round(time.time() - t0, 1), 's', flush=True)
    res = cerrar()
    res['_log'] = log
    res['_meta'] = {'cuando': time.strftime('%Y-%m-%d %H:%M'), 'paginas': list(pags), 'anchos': a.anchos, 'red': not a.sin_red}
    Path(a.salida).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    act = {k: v for k, v in res.items() if not k.startswith('_') and es_activo(k, v)}
    print('activos', len(act), 'faltan-en-disco', [k for k, v in act.items() if not v['existe']], 'externos', len(res['_externos']), 'log', len(log))
