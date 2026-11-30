"""LIENZO · D26 + aclaración H17: P6-scroll del lienzo CONTRA la preview en reposo (solo lectura, offline del lado fuente).

  uv run -q --with playwright python fiel/lienzo/p6scroll_juicio.py <pagina> <scroll.json> [--salida juicio-scroll.json]

Lado lienzo: <scroll.json> que dejó ciclo.sh (fiel/verificar/scroll.js en los 3 presets del editor).
Lado preview: la FUENTE servida a los mismos anchos (P1–P5 pasan = la preview es la fuente), después de 2,5 s quieta,
con la MISMA función window.__scroll (raíz = body). Un nodo del lienzo que scrollea se acepta solo si en la preview hay
un nodo que scrollea en el mismo eje y comparte una clase propia (no de GHL). Falla:
  · nodo que scrollea en el lienzo y no en la preview (o con barras que la preview no tiene),
  · borde entre secciones donde la rueda mueve algo que no es un scroller aceptado,
  · hueco entre secciones > 1 px, o alto extra al final > 1 px.
Verdad conocida: fiel/lienzo/p6scroll_prueba.py (scroll.json real + mutación overflow:auto plantada).
"""
import json, sys, re, importlib.util
from pathlib import Path

AQUI = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('fiel', AQUI.parent / 'verificar' / 'fiel.py'); F = importlib.util.module_from_spec(spec); spec.loader.exec_module(F)
SCROLL_JS = (AQUI.parent / 'verificar' / 'scroll.js').read_text(encoding='utf-8')
ANCHOS = {'desktop': 1900, 'tablet': 810, 'mobile': 390}
GHL = re.compile(r'^(c-|fz-|cheading|cparagraph|crich|cimage|cbutton|csvg|ccustom|row-|col-|section-|inner|w-100|element|ui|tiptap|ProseMirror|bg-|hl_|page-wrapper)')


def clases(desc):
    return {c for c in desc.split('.')[1:] if c and not GHL.match(c)}


def leer(p):
    t = Path(p).read_text(encoding='utf-8')
    return json.loads(t[t.find('{'):])


def preview(nombre, w):
    from playwright.sync_api import sync_playwright
    archivo = F.PAGINAS[nombre][0]
    with sync_playwright() as p:
        nav = p.chromium.launch(channel='msedge')
        ctx = nav.new_context(viewport={'width': w, 'height': 950}, device_scale_factor=1)
        pg = ctx.new_page(); pg.goto(F.ORIGEN + archivo, wait_until='load', timeout=90000); pg.wait_for_timeout(2500)
        pg.add_script_tag(content=SCROLL_JS)
        r = pg.evaluate('() => window.__scroll(document.body).nodos')
        ctx.close(); nav.close()
    return r


USUARIO = lambda k: k['barras'] or any(v in k['ov'] for v in ('auto', 'scroll', 'overlay'))


def juzgar(lz, pv):
    """Misma vara que p6_plano.py del VERIFICADOR (usuario puede scrollear = falla; overflow hidden movido por código =
    riesgo) + H17: un scroller que la preview en reposo también tiene (misma clase propia, mismo eje) se acepta."""
    fallas, acept, riesgo = [], [], []
    ocultos = set()
    for n in lz['nodos']:
        if n['n'].startswith('div#previewer'): continue   # el scroll legítimo de la página
        if not USUARIO(n):
            ocultos.add(n['n']); riesgo.append(f"por código: {n['n']} sec {n['sec']} dx {n['dx']} dy {n['dy']}"); continue
        c = clases(n['n'])
        par = [m for m in pv if USUARIO(m) and (c & clases(m['n'])) and ((n['mueve_x'] and m['mueve_x']) or (n['mueve_y'] and m['mueve_y']))]
        if par: acept.append(f"{n['n']} (= preview {par[0]['n']})")
        else: fallas.append(f"scrollea en el lienzo y no en la preview: {n['n']} sec {n['sec']} dx {n['dx']} dy {n['dy']} ov {n['ov']}{' barras' if n['barras'] else ''}")
    ok = {x.split(' (=')[0] for x in acept}
    for b in lz['bordes']:
        if b['n'].startswith('div#previewer') or b['n'] in ok: continue
        if b['n'] in ocultos or (b.get('ov') and 'auto' not in b['ov'] and 'scroll' not in b['ov']):
            riesgo.append(f"borde {b['entre']} cae en {b['n']} (overflow hidden)"); continue
        fallas.append(f"rueda en el borde {b['entre']} mueve {b['n']}")
    for h in lz['huecos']:   # negativo = solape que la fuente ya tiene (nav pegajoso con margin-bottom −90)
        if h['px'] > 1: fallas.append(f"hueco {h['entre']}: {h['px']} px")
    if (lz.get('extra') or 0) > 1: fallas.append(f"alto extra al final: {lz['extra']} px")
    return fallas, acept, riesgo


def main():
    nombre, arch = sys.argv[1], sys.argv[2]
    sal = sys.argv[sys.argv.index('--salida') + 1] if '--salida' in sys.argv else str(Path(arch).with_name('juicio-scroll.json'))
    L = leer(arch); res = {}
    srv = F.servidor()
    try:
        for pr in ('desktop', 'tablet', 'mobile'):
            lz = L.get(pr)
            if not lz: continue
            pv = preview(nombre, ANCHOS[pr])
            f, a, r = juzgar(lz, pv)
            res[pr] = {'ancho': ANCHOS[pr], 'fallas': f, 'aceptados': a, 'riesgo': r, 'preview_usuario': [m['n'] for m in pv if USUARIO(m)]}
    finally:
        srv.shutdown()
    Path(sal).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    n = sum(len(v['fallas']) for v in res.values())
    print(f"P6-scroll {nombre}: {'PASA' if n == 0 else f'NO PASA ({n})'} · " + ' · '.join(f"{p} {len(v['fallas'])} fallas/{len(v['aceptados'])} aceptados" for p, v in res.items()))
    for p, v in res.items():
        for x in v['fallas'][:8]: print(f'  {p}: {x}')


if __name__ == '__main__':
    main()
