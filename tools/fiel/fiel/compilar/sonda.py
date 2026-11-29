"""COMPILADOR · sonda de estilos computados fuente vs GHL (solo lectura).
uso: python sonda.py <fuente rel> <pageId> <ancho> '<selector>' ['<selector>'...] [--props a,b,c]
Para cada selector toma el i-ésimo match en las dos superficies y muestra las props que difieren + caja."""
import sys, time, functools, http.server, socketserver, threading, json
from pathlib import Path
from playwright.sync_api import sync_playwright
import sys as _s; _s.path.insert(0, str(Path(__file__).resolve().parents[2] / 'comun')); import caso as CASO  # noqa: E402  datos del caso (paginas.json / FIEL_*), ver comun/caso.py
SITIO = CASO.SITIO
args = [a for a in sys.argv[1:] if not a.startswith('--')]
props = None
for a in sys.argv:
    if a.startswith('--props='): props = a.split('=', 1)[1].split(',')
arch, pid, ancho, sels = args[0], args[1], int(args[2]), args[3:]
PROPS = props or ['display', 'width', 'height', 'margin-top', 'margin-bottom', 'margin-left', 'margin-right', 'padding-top', 'padding-bottom',
                  'padding-left', 'padding-right', 'font-size', 'font-weight', 'line-height', 'font-family', 'color', 'flex-wrap',
                  'flex-direction', 'gap', 'grid-template-columns', 'justify-content', 'align-items', 'position', 'max-width',
                  'min-height', 'background-color', 'background-image', 'opacity', 'transform', 'white-space', 'letter-spacing']
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True; allow_reuse_address = True
srv = S(('127.0.0.1', 18914), functools.partial(Q, directory=str(SITIO)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
JS = """([sels, props]) => sels.map(s => { const m = s.match(/^(.*?)(?:@(\\d+))?$/); const L=[...document.querySelectorAll(m[1])]; const e = L[+(m[2]||0)];
  if (!e) return null; const c = getComputedStyle(e); const r = e.getBoundingClientRect();
  const o = {n: L.length, caja: [Math.round(r.left), Math.round(r.top+scrollY), Math.round(r.width), Math.round(r.height)], cls: e.className.toString().slice(0,80)};
  props.forEach(p => o[p] = c.getPropertyValue(p)); return o; })"""
def medir(b, url):
    c = b.new_context(viewport={'width': ancho, 'height': {1920: 950, 768: 1024, 390: 844}.get(ancho, 900)}, reduced_motion='reduce')
    pg = c.new_page(); pg.goto(url, wait_until='load', timeout=90000); pg.wait_for_timeout(3500)
    h = pg.evaluate('document.documentElement.scrollHeight')
    for y in range(0, h, 400): pg.evaluate(f'scrollTo(0,{y})'); pg.wait_for_timeout(60)
    pg.evaluate('scrollTo(0,0)'); pg.wait_for_timeout(1200)
    r = pg.evaluate(JS, [sels, PROPS]); c.close(); return r
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge')
    A = medir(b, f'http://127.0.0.1:18914/{arch}')
    B = medir(b, f'https://sites.leadconnectorhq.com/preview/{pid}?c={int(time.time())}')
    b.close()
for s, a, g in zip(sels, A, B):
    print('###', s)
    if not a or not g: print('   fuente', bool(a), 'ghl', bool(g)); continue
    print(f"   n {a['n']} / {g['n']}   caja {a['caja']} / {g['caja']}")
    for k in PROPS:
        if a[k] != g[k]: print(f'   {k:22} {a[k][:70]:72} | {g[k][:70]}')
