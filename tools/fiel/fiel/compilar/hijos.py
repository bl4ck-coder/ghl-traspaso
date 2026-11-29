"""COMPILADOR · sonda solo lectura: hijos directos (cajas) de un contenedor de la fuente en fuente y preview GHL.
uso: python fiel/compilar/hijos.py <fuente rel> <pageId> <ancho> '<selector>'"""
import sys, functools, threading, http.server, socketserver, time
from pathlib import Path
from playwright.sync_api import sync_playwright
src, pid, ancho, sel = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
import sys as _s; _s.path.insert(0, str(Path(__file__).resolve().parents[2] / 'comun')); import caso as CASO  # noqa: E402  datos del caso (paginas.json / FIEL_*), ver comun/caso.py
SITIO = CASO.SITIO
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a, **k): pass
class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True; allow_reuse_address = True
srv = S(('127.0.0.1', 18942), functools.partial(Q, directory=str(SITIO)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
JS = r"""(sel) => { const e = document.querySelector(sel); if (!e) return null;
  const out = []; const R = e.getBoundingClientRect();
  const walk = (n, d) => { for (const c of n.children) { const cs = getComputedStyle(c);
    if (cs.display === 'contents') { walk(c, d + 1); continue; }
    const r = c.getBoundingClientRect();
    out.push([d, c.tagName, (c.className || '').toString().split(' ').filter(x => !x.startsWith('fz-')).slice(0, 4).join('.'),
      Math.round(r.left - R.left), Math.round(r.top - R.top), Math.round(r.width), Math.round(r.height), cs.alignSelf]); } };
  walk(e, 0); return {caja: [Math.round(R.width), Math.round(R.height)], hijos: out}; }"""
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge')
    for nom, url in [('fuente', f'http://127.0.0.1:18942/{src}'), ('ghl', f'https://sites.leadconnectorhq.com/preview/{pid}?c={int(time.time())}')]:
        ctx = b.new_context(viewport={'width': ancho, 'height': 950}, reduced_motion='reduce'); pg = ctx.new_page()
        pg.goto(url, wait_until='load', timeout=120000); pg.wait_for_timeout(5000)
        r = pg.evaluate(JS, sel); print('###', nom, r and r['caja'])
        for h in (r or {}).get('hijos', [])[:14]: print('   ', h)
        ctx.close()
