"""COMPILADOR · vista rápida: captura fuente (servida en 18914) y preview GHL lado a lado, por sección. Solo lectura.
uso: python ver.py <archivo fuente rel> <pageId> <ancho> <salida.png> [--sin-anim]"""
import sys, io, time, functools, http.server, socketserver, threading
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
import sys as _s; _s.path.insert(0, str(Path(__file__).resolve().parents[2] / 'comun')); import caso as CASO  # noqa: E402  datos del caso (paginas.json / FIEL_*), ver comun/caso.py
SITIO = CASO.SITIO
arch, pid, ancho, sal = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
ALTO = {1920: 950, 768: 1024, 390: 844}.get(ancho, 900)
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True; allow_reuse_address = True
srv = S(('127.0.0.1', 18914), functools.partial(Q, directory=str(SITIO)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
ASENTAR = """(() => {for (const a of document.getAnimations()) { try { const t=a.effect.getComputedTiming(); if (isFinite(t.endTime)) a.finish(); else {a.pause(); a.currentTime=0} } catch(e){} } })()"""
def tomar(b, url):
    c = b.new_context(viewport={'width': ancho, 'height': ALTO}, reduced_motion='reduce', extra_http_headers={'Accept-Language': 'es-AR'})
    pg = c.new_page(); errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.goto(url, wait_until='load', timeout=90000); pg.wait_for_timeout(3000)
    h = pg.evaluate('document.documentElement.scrollHeight')
    for y in range(0, h, ALTO // 2):
        pg.evaluate(f'scrollTo(0,{y})'); pg.wait_for_timeout(120)
    pg.evaluate('scrollTo(0,0)'); pg.wait_for_timeout(1500); pg.evaluate(ASENTAR); pg.wait_for_timeout(400)
    info = pg.evaluate("""(() => { const B=[...document.querySelectorAll('.c-section')].filter(e=>!e.parentElement.closest('.c-section'));
      const L = B.length ? B : [...document.querySelectorAll('body>header, main>section, body>footer')];
      return {h: document.documentElement.scrollHeight, sw: document.documentElement.scrollWidth,
              b: L.map(e => { const r=e.getBoundingClientRect(); return [e.className.toString().slice(0,50), Math.round(r.top+scrollY), Math.round(r.height)] })} })()""")
    img = Image.open(io.BytesIO(pg.screenshot(full_page=True))).convert('RGB')
    c.close(); return img, info, errs
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge')
    A, ia, ea = tomar(b, f'http://127.0.0.1:18914/{arch}')
    B, ib, eb = tomar(b, f'https://sites.leadconnectorhq.com/preview/{pid}?c={int(time.time())}')
    b.close()
print('fuente', ia['h'], 'sw', ia['sw']); print('ghl   ', ib['h'], 'sw', ib['sw'])
for x, y in zip(ia['b'], ib['b']): print(f'{x[0][:28]:30} {x[1]:6} {x[2]:6} | {y[1]:6} {y[2]:6}  {y[0][:40]}')
print('errores ghl:', eb[:5])
W = A.width + B.width + 20; H = max(A.height, B.height)
o = Image.new('RGB', (W, H), 'white'); o.paste(A, (0, 0)); o.paste(B, (A.width + 20, 0))
esc = min(1, 2400 / W); o = o.resize((int(W * esc), int(H * esc)))
o.save(sal); print('->', sal, o.size)
