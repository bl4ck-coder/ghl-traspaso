"""LIENZO · diagnóstico: para cada texto pedido, cadena de estilos computados (elemento + 4 ancestros) en la FUENTE
servida a un ancho y en el LIENZO del editor (7LNvaedf, preset). Solo lectura.

  PYTHONUTF8=1 uv run -q --with playwright python fiel/lienzo/diag.py <pagina> <preset desktop|tablet|mobile> "texto1" "texto2" ...
"""
import json, subprocess, sys, os, threading, functools, http.server, socketserver
from pathlib import Path

AQUI = Path(__file__).resolve().parent
P = AQUI.parents[1]
import sys as _s; _s.path.insert(0, str(Path(__file__).resolve().parents[2] / 'comun')); import caso as CASO  # noqa: E402  datos del caso (paginas.json / FIEL_*), ver comun/caso.py
SITIO = CASO.SITIO
sys.path.insert(0, str(P / 'fiel' / 'compilar'))
PAG = {l.split(':')[0]: l.split(':')[1] for l in []}
from playwright.sync_api import sync_playwright

PROPS = ['display', 'position', 'width', 'height', 'max-width', 'margin', 'padding', 'font-size', 'line-height', 'font-family',
         'font-weight', 'grid-template-columns', 'flex-direction', 'gap', 'text-transform', 'letter-spacing', 'color', 'background-color', 'top', 'transform', 'opacity', 'visibility']
JS = r"""([textos, props, raiz]) => {
  const norm = t => (t || '').replace(/\s+/g, ' ').trim().toLowerCase();
  const R = document.querySelector(raiz) || document.body; const RB = R.getBoundingClientRect();
  const out = {};
  for (const t of textos) {
    const e = [...R.querySelectorAll('*')].find(x => [...x.childNodes].some(n => n.nodeType === 3 && norm(n.textContent).startsWith(norm(t))));
    if (!e) { out[t] = null; continue; }
    const ch = []; let x = e;
    for (let i = 0; x && i < 11 && x !== R; i++, x = x.parentElement) {
      const c = getComputedStyle(x); const r = x.getBoundingClientRect(); const o = {n: x.tagName.toLowerCase() + '.' + (x.getAttribute('class') || '').split(/\s+/).filter(k => !/^fz-[iut]|^fz-(i|u)-|^fz-t/.test(k)).slice(0, 6).join('.'), box: [r.x - RB.x, r.y - RB.y, r.width, r.height].map(Math.round)};
      for (const p of props) o[p] = c.getPropertyValue(p);
      ch.push(o);
    }
    out[t] = ch;
  }
  return out;
}"""


def main():
    pag, preset, *textos = sys.argv[1:]
    import compilar as K
    archivo = K.PAGINAS[pag][0]
    ancho = {'desktop': None, 'tablet': 810, 'mobile': 390}[preset]
    # lienzo
    js = f"(async()=>{{document.getElementById('pg-website-builder__btn--{preset}').click(); await new Promise(r=>setTimeout(r,3000)); const f={JS}; const r=f({json.dumps([textos, PROPS, '#previewer'])}); r._ancho=document.querySelector('#previewer').clientWidth; return r}})()"
    (AQUI / '_diag.js').write_text(js, encoding='utf-8')
    env = dict(os.environ, TAB_NAME='hermes-lienzo')
    s = subprocess.run(['node', str(AQUI / 'editor.cjs'), 'eval', str(AQUI / '_diag.js')], capture_output=True, text=True, encoding='utf-8', env=env, cwd=str(P))
    t = s.stdout; L = json.loads(t[t.index('{'):])
    ancho = ancho or L['_ancho']
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k): pass
    class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True; allow_reuse_address = True
    srv = S(('127.0.0.1', int(os.environ.get('DIAG_PUERTO', '18919'))), functools.partial(Q, directory=str(SITIO)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        b = p.chromium.launch(channel='msedge')
        pg = b.new_page(viewport={'width': ancho, 'height': 950}, reduced_motion='reduce')
        pg.goto(f'http://127.0.0.1:{os.environ.get("DIAG_PUERTO", "18919")}/{archivo}'); pg.wait_for_timeout(1500)
        F = pg.evaluate(JS, [textos, PROPS, 'body'])
        b.close()
    srv.shutdown()
    print('ancho', ancho)
    for t in textos:
        print(f'\n##### «{t}»')
        a, b2 = F.get(t), L.get(t)
        if not a or not b2: print('  fuente', bool(a), 'lienzo', bool(b2)); continue
        print('  FUENTE:'); [print('   ', x['n'][:70], x['box'], {k: x[k] for k in PROPS if x[k] not in ('normal', 'none', 'auto', '0px', 'static', 'visible', '1')}) for x in a]
        print('  LIENZO:'); [print('   ', x['n'][:70], x['box'], {k: x[k] for k in PROPS if x[k] not in ('normal', 'none', 'auto', '0px', 'static', 'visible', '1')}) for x in b2]


if __name__ == '__main__':
    main()
