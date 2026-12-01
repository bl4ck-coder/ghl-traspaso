"""LIENZO · A19 · capas de fondo QUIETAS que monta el JS de la fuente (detalles.js: `.det-capa` con la foto del héroe),
medidas en la FUENTE en reposo (reduced motion, JS prendido) a los 3 presets del lienzo.
El lienzo del editor no corre JS: atomos.py (A19) dibuja cada capa como ::after del host con la foto como fondo fijo.
Solo entran capas cuyo dibujo en reposo es una imagen de fondo (no video ni canvas: eso es animación, D23).
  PYTHONUTF8=1 uv run -q --with playwright python fiel/lienzo/capas.py <pagina> [<pagina>…]
→ fiel/lienzo/capas/<pagina>.json  {"desktop": [capa…], "tablet": …, "mobile": …}
   capa = {host_id, ps_libre, src (ruta local relativa al sitio), host_box, box, est{propiedad: valor}}
"""
import sys, json, functools, threading, http.server, socketserver
from pathlib import Path
from playwright.sync_api import sync_playwright

AQUI = Path(__file__).resolve().parent
P = AQUI.parents[1]; SITIO = P.parent
PUERTO = 18919
ANCHOS = {'desktop': 1900, 'tablet': 810, 'mobile': 390}
PROPS = ['opacity', 'mix-blend-mode', 'filter', 'mask-image', '-webkit-mask-image', 'background-size',
         'background-position', 'background-repeat', 'background-color', 'border-radius', 'z-index', 'transform']

JS = r"""(PROPS) => {
  const out = [];
  document.querySelectorAll('.det-capa').forEach(c => {
    const h = c.parentElement, s = getComputedStyle(c);
    if (!h || !h.id) return;
    if (c.querySelector('video,canvas,img')) return;              // video/canvas/secuencia = movimiento, no foto quieta
    const bi = s.backgroundImage; if (!bi || bi === 'none') return;
    const m = bi.match(/url\("?([^")]+)"?\)/); if (!m) return;
    const u = new URL(m[1]); const hb = h.getBoundingClientRect(), cb = c.getBoundingClientRect();
    const est = {}; PROPS.forEach(k => est[k] = s.getPropertyValue(k));
    const libre = ['::after', '::before'].find(ps => { const q = getComputedStyle(h, ps).content; return !q || q === 'none' || q === 'normal'; }) || null;
    out.push({host_id: h.id, ps_libre: libre, src: decodeURIComponent(u.pathname.replace(/^\//, '')),
      host_box: [hb.width, hb.height], box: [cb.left - hb.left, cb.top - hb.top, cb.width, cb.height],
      host_pos: getComputedStyle(h).position, host_iso: getComputedStyle(h).isolation, est});
  });
  return out;
}"""


def paginas():
    import re
    s = (P / 'fiel/compilar/compilar.py').read_text(encoding='utf-8')
    return dict(re.findall(r"'([a-z-]+)': \('([^']+)', '[A-Za-z0-9]+'\)", s))


def main():
    PG = paginas()
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k): pass
    class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True; allow_reuse_address = True
    srv = S(('127.0.0.1', PUERTO), functools.partial(Q, directory=str(SITIO)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    (AQUI / 'capas').mkdir(exist_ok=True)
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(channel='msedge')
            for pag in sys.argv[1:]:
                out = {}
                for preset, w in ANCHOS.items():
                    ctx = b.new_context(viewport={'width': w, 'height': 900}, reduced_motion='reduce')
                    pg = ctx.new_page()
                    pg.goto(f'http://127.0.0.1:{PUERTO}/{PG[pag]}', wait_until='load')
                    pg.wait_for_timeout(2500)
                    out[preset] = pg.evaluate(JS, PROPS)
                    ctx.close()
                (AQUI / 'capas' / f'{pag}.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
                print(pag, {k: len(v) for k, v in out.items()})
            b.close()
    finally:
        srv.shutdown()


if __name__ == '__main__':
    main()
