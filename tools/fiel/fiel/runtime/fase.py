"""MOVIMIENTO · ronda 5 (I10/I15) · mide en la FUENTE la parte decimal del borde de abajo de cada bloque (sección), por
ancho de verificación y modo (normal / reducido). armar.py la mete en runtime-<pagina>.json (`fase`) y la isla v5 la usa
para que, debajo de un bloque con widget conectado (.fz-widget-fila / .fz-d7), todo quede en la MISMA fase subpíxel que en
la fuente (si no, el texto se rasteriza distinto: P1 0,45–3,25 % medido por INVESTIGACIÓN en gracias-kit y el pie de home).

Uso (desde la raíz de trabajo, tools/fiel/):  PYTHONUTF8=1 uv run -q --with playwright python fiel/runtime/fase.py <pagina>… | todas
Salida: fiel/runtime/fase-<pagina>.json = {pagina, anchos: {"1920": [[clase, n, dec_abajo], …], "768": …, "390": …}} (reducido)
  · bloques = la misma lista que usa el VERIFICADOR (fiel.py): header/section/footer de primer nivel, en orden.
  · clase = clases del bloque en el HTML de la fuente (sin las que agregan los scripts), separadas por espacio; n = cuántos bloques anteriores tienen esa clase (para emparejar en GHL).
  · dec_abajo = (top + alto) en coordenadas de documento, parte decimal (3 cifras); null si el bloque tiene transform.
Solo vale en esos anchos exactos (la fuente es fluida: el decimal a otro ancho es otro); a otros anchos la isla no toca nada.
"""
import functools, http.server, json, socketserver, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from armar import PAGINAS, SITIO  # noqa

PUERTO = 18913
ANCHOS = [(1920, 950), (768, 1024), (390, 844)]
JS = r"""() => {
  const B = [...document.querySelectorAll('body > header, header.s-nav, main > section, body > section, body > footer, footer.s-pie')]
    .filter((e, i, a) => a.indexOf(e) === i);
  const vistos = {};
  return B.map(e => { const r = e.getBoundingClientRect();
    // clases que pone el HTML de la fuente (no las que agregan los scripts al correr)
    const c = (e.getAttribute('data-fase-clases') ?? e.getAttribute('class') ?? '').split(/\s+/).filter(x => x && !/^(js|visto|revela|vivo|on|r8-|det-|kd-|r6-|r7-|eq-)/.test(x)).join(' ') || e.tagName.toLowerCase();
    const n = vistos[c] = (vistos[c] ?? -1) + 1;
    const ab = r.top + scrollY + r.height;
    const tr = getComputedStyle(e).transform;   // con transform, la caja no es la del layout: no sirve de fase
    return [c, n, tr === 'none' ? +(ab - Math.floor(ab)).toFixed(3) : null, +ab.toFixed(3)]; }); }"""


def servidor():
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True; allow_reuse_address = True
    try:
        s = S(('127.0.0.1', PUERTO), functools.partial(Q, directory=str(SITIO)))
        threading.Thread(target=s.serve_forever, daemon=True).start()
    except OSError:
        pass  # ya hay un servidor de la fuente en ese puerto


def medir(b, url, w, h, reducido):
    c = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=1, reduced_motion='reduce' if reducido else 'no-preference',
                      is_mobile=w < 500, has_touch=w < 500)
    pg = c.new_page()
    # clases originales del HTML (antes de que corran los scripts de la fuente)
    pg.add_init_script("""new MutationObserver(ms=>{for(const m of ms)for(const n of m.addedNodes)if(n.nodeType===1&&/^(HEADER|SECTION|FOOTER)$/.test(n.tagName)&&!n.hasAttribute('data-fase-clases'))n.setAttribute('data-fase-clases',n.getAttribute('class')||'')}).observe(document,{childList:true,subtree:true});""")
    pg.goto(url, wait_until='load', timeout=90000)
    pg.evaluate('document.fonts.ready'); pg.wait_for_timeout(1500)
    alto = pg.evaluate('document.documentElement.scrollHeight')
    for y in range(0, alto, 400):
        pg.evaluate(f'scrollTo(0,{y})'); pg.wait_for_timeout(50)
    pg.evaluate('scrollTo(0,0)'); pg.wait_for_timeout(1200)
    r = pg.evaluate(JS); c.close(); return r


def main(pags):
    servidor()
    with sync_playwright() as p:
        b = p.chromium.launch(channel='msedge')
        for nom in pags:
            url = f'http://127.0.0.1:{PUERTO}/{PAGINAS[nom]}'
            out = {'pagina': nom, 'fuente': PAGINAS[nom], 'anchos': {}}
            for w, h in ANCHOS:
                # reducido: es el estado que mide P1 (en movimiento normal una fase de <1 px no se ve) y no hay transforms
                # de scroll en curso (medido en home: s-servicios .h-placa da .126 normal / .328 reducido a 768)
                out['anchos'][str(w)] = [x[:3] for x in medir(b, url, w, h, True)]
            (AQUI / f'fase-{nom}.json').write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
            print(nom, {k: len(v) for k, v in out['anchos'].items()})
        b.close()


if __name__ == '__main__':
    main(list(PAGINAS) if sys.argv[1:] == ['todas'] else sys.argv[1:])
