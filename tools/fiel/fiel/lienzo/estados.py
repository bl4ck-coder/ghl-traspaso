"""LIENZO · clases que los scripts de la fuente ponen al cargar, medidas en la FUENTE al ancho de cada preset del lienzo.
El lienzo no corre JS: atomos.py las aplica con @container lienzo por preset (desktop 1900, tablet 810, mobile 390).
Hoy: detalles.js `pares()` → `.botones` con `par-igual|par-libre|par-apilado`.
  PYTHONUTF8=1 uv run -q --with playwright python fiel/lienzo/estados.py <pagina> [<pagina>…]
→ fiel/lienzo/estados/<pagina>.json  {"desktop": [[i, [clases]]…], "tablet": …, "mobile": …}  (i = índice de .botones)
"""
import sys, json, functools, threading, http.server, socketserver
from pathlib import Path
from playwright.sync_api import sync_playwright

AQUI = Path(__file__).resolve().parent
P = AQUI.parents[1]
import sys as _s; _s.path.insert(0, str(Path(__file__).resolve().parents[2] / 'comun')); import caso as CASO  # noqa: E402  datos del caso (paginas.json / FIEL_*), ver comun/caso.py
SITIO = CASO.SITIO
sys.path.insert(0, str(P / 'fiel' / 'verificar'))
PUERTO = 18917
ANCHOS = {'desktop': 1900, 'tablet': 810, 'mobile': 390}
CLASES = ['par-igual', 'par-libre', 'par-apilado']


def paginas():
    import re
    sys.path.insert(0, str(P / 'comun')); import caso  # noqa: E402  (antes leía el dict de compilar.py como texto)
    return dict(caso.ARCHIVOS)


def main():
    PG = paginas()
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k): pass
    class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True; allow_reuse_address = True
    srv = S(('127.0.0.1', PUERTO), functools.partial(Q, directory=str(SITIO)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    (AQUI / 'estados').mkdir(exist_ok=True)
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(channel='msedge')
            for pag in sys.argv[1:]:
                out = {}
                for preset, w in ANCHOS.items():
                    ctx = b.new_context(viewport={'width': w, 'height': 900}, reduced_motion='reduce')
                    pg = ctx.new_page(); pg.goto(f'http://127.0.0.1:{PUERTO}/{PG[pag]}', wait_until='load', timeout=90000)
                    pg.wait_for_timeout(1500)
                    out[preset] = pg.evaluate("""(C) => [...document.querySelectorAll('.botones')].map((b,i) => [i, C.filter(c => b.classList.contains(c))])""", CLASES)
                    ctx.close()
                (AQUI / 'estados' / f'{pag}.json').write_text(json.dumps(out), encoding='utf-8')
                print(pag, out)
            b.close()
    finally:
        srv.shutdown()


if __name__ == '__main__':
    main()
