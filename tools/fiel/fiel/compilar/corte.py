"""COMPILADOR · verdad conocida de una causa de corte de línea: mide los rectángulos de línea de un texto en la FUENTE
tal cual, y con CSS inyectado (simula GHL) y con el arreglo encima. Uso:
python fiel/compilar/corte.py <fuente rel> <ancho> '<texto>' '<css simula GHL>' '<css arreglo>'"""
import sys, functools, threading, http.server, socketserver
from pathlib import Path
from playwright.sync_api import sync_playwright
src, ancho, txt, sim, fix = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]
import sys as _s; _s.path.insert(0, str(Path(__file__).resolve().parents[2] / 'comun')); import caso as CASO  # noqa: E402  datos del caso (paginas.json / FIEL_*), ver comun/caso.py
SITIO = CASO.SITIO
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a, **k): pass
class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True; allow_reuse_address = True
srv = S(('127.0.0.1', 18939), functools.partial(Q, directory=str(SITIO)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
JS = r"""(t) => { const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n;
 while ((n = w.nextNode())) if (n.textContent.includes(t)) break; if (!n) return null;
 const r = document.createRange(); r.selectNodeContents(n.parentElement);
 return [...r.getClientRects()].map(x => +x.width.toFixed(1)); }"""
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge')
    for nom, css in [('fuente', ''), ('simula GHL', sim), ('GHL + arreglo', sim + '\n' + fix)]:
        ctx = b.new_context(viewport={'width': ancho, 'height': 900}, reduced_motion='reduce'); pg = ctx.new_page()
        pg.goto(f'http://127.0.0.1:18939/{src}', wait_until='load', timeout=90000); pg.wait_for_timeout(1500)
        if css: pg.add_style_tag(content=css); pg.wait_for_timeout(300)
        print(nom, pg.evaluate(JS, txt)); ctx.close()
