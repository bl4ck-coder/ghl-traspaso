"""COMPILADOR · sonda solo lectura: rectángulos de línea de un texto (Range.getClientRects) en fuente y preview GHL.
uso: python fiel/compilar/lineas.py <fuente rel a FIEL_SITIO> <pageId> <ancho> '<texto>'"""
import sys, functools, threading, http.server, socketserver, time
from pathlib import Path
from playwright.sync_api import sync_playwright
src, pid, ancho, txt = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
import sys as _s; _s.path.insert(0, str(Path(__file__).resolve().parents[2] / 'comun')); import caso as CASO  # noqa: E402  datos del caso (paginas.json / FIEL_*), ver comun/caso.py
SITIO = CASO.SITIO
PUERTO = 18935
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a, **k): pass
class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True; allow_reuse_address = True
srv = S(('127.0.0.1', PUERTO), functools.partial(Q, directory=str(SITIO)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
JS = r"""(t) => {
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n; while ((n = w.nextNode())) { if (n.textContent.includes(t)) break; }
  if (!n) return null;
  const el = n.parentElement; const r = document.createRange(); r.selectNodeContents(el);
  const cs = getComputedStyle(el);
  const pr = el.getBoundingClientRect();
  return {tag: el.tagName, cls: el.className, texto: JSON.stringify(el.textContent),
    lineas: [...r.getClientRects()].map(x => [+(x.left - pr.left).toFixed(1), +(x.top - pr.top).toFixed(1), +x.width.toFixed(1), +x.height.toFixed(1)]),
    font: cs.font, ls: cs.letterSpacing, ws: cs.wordSpacing, tw: cs.textWrap || cs.textWrapStyle, kern: cs.fontKerning, feat: cs.fontFeatureSettings, varset: cs.fontVariationSettings, ligs: cs.fontVariantLigatures, optical: cs.fontOpticalSizing, synth: cs.fontSynthesis};
}"""
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge')
    for nom, url in [('fuente', f'http://127.0.0.1:{PUERTO}/{src}'), ('ghl', f'https://sites.leadconnectorhq.com/preview/{pid}?c={int(time.time())}')]:
        ctx = b.new_context(viewport={'width': ancho, 'height': 900}, reduced_motion='reduce')
        pg = ctx.new_page(); pg.goto(url, wait_until='load', timeout=120000)
        pg.wait_for_timeout(4000); pg.evaluate('document.fonts.ready')
        print('###', nom, pg.evaluate(JS, txt))
        ctx.close()
    b.close()
