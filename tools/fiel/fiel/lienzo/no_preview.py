"""LIENZO · prueba de que el CSS del lienzo NO afecta la preview (solo lectura).
  1) estática: cada selector del bloque del lienzo (desde «LIENZO del editor») empieza con #previewer.
  2) en la preview real de GHL de la página (por defecto mi ORQ) a 1920/768/390: no existe #previewer y
     ninguna regla del CSS de página cuyo selector empiece con #previewer matchea un nodo.
  PYTHONUTF8=1 uv run -q --with playwright --with tinycss2 python fiel/lienzo/no_preview.py <salida.css> [pageId]
"""
import sys, re, time
import tinycss2
sys.path.insert(0, 'fiel/compilar')
from compilar import _split_top, CASO  # noqa
from playwright.sync_api import sync_playwright

css = open(sys.argv[1], encoding='utf-8').read()
pid = sys.argv[2] if len(sys.argv) > 2 else CASO.ORQ_LIENZO
i = css.index('LIENZO del editor')
malos, n = [], 0
def walk(rs):
    global n
    for r in rs:
        if r.type == 'qualified-rule':
            for s in _split_top(tinycss2.serialize(r.prelude)):
                s = s.strip()
                if not s: continue
                n += 1
                if not s.startswith('#previewer'): malos.append(s[:120])
        elif r.type == 'at-rule' and r.content is not None and r.lower_at_keyword in ('container', 'media', 'supports', 'layer'):
            walk(tinycss2.parse_rule_list(r.content, skip_comments=True, skip_whitespace=True))
walk(tinycss2.parse_stylesheet(css[css.index('*/', i) + 2:], skip_comments=True, skip_whitespace=True))
print(f'estática: {n} selectores en el bloque del lienzo, {len(malos)} sin #previewer', malos[:5])
JS = """() => { let m = 0, t = 0; const pv = !!document.querySelector('#previewer');
  const walk = L => { for (const r of L) { if (r.cssRules && !r.selectorText) { walk(r.cssRules); continue; }
    if (r.selectorText && r.selectorText.trim().startsWith('#previewer')) { t++; try { if (document.querySelector(r.selectorText)) m++; } catch (e) {} } } };
  for (const s of document.styleSheets) { try { walk(s.cssRules); } catch (e) {} }
  return {previewer: pv, reglas_lienzo: t, que_matchean: m, cq: getComputedStyle(document.body).containerName}; }"""
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge')
    for w in (1920, 768, 390):
        pg = b.new_page(viewport={'width': w, 'height': 900})
        pg.goto(f'https://sites.leadconnectorhq.com/preview/{pid}?c={int(time.time())}', wait_until='load', timeout=90000)
        pg.wait_for_timeout(4000)
        pg.mouse.wheel(0, 20000); pg.wait_for_timeout(2500)
        print(w, pg.evaluate(JS)); pg.close()
    b.close()
print('OK' if not malos else 'FALLA')
