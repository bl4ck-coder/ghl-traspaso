"""COMPILADOR · qué reglas ganan en la preview GHL para un nodo (CDP CSS.getMatchedStylesForNode). Solo lectura.
uso: python reglas.py <pageId> <ancho> '<selector>[@i]' <prop> [<prop>...]"""
import sys, time
from playwright.sync_api import sync_playwright
pid, ancho, sel = sys.argv[1], int(sys.argv[2]), sys.argv[3]
props = sys.argv[4:]
idx = 0
if '@' in sel: sel, idx = sel.rsplit('@', 1); idx = int(idx)
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge')
    pg = b.new_page(viewport={'width': ancho, 'height': 950})
    pg.goto(f'https://sites.leadconnectorhq.com/preview/{pid}?c={int(time.time())}', wait_until='load', timeout=90000)
    pg.wait_for_timeout(4000)
    h = pg.evaluate('document.documentElement.scrollHeight')
    for y in range(0, h, 400): pg.evaluate(f'scrollTo(0,{y})'); pg.wait_for_timeout(50)
    cdp = pg.context.new_cdp_session(pg)
    cdp.send('DOM.enable'); cdp.send('CSS.enable')
    doc = cdp.send('DOM.getDocument', {'depth': -1})
    ids = cdp.send('DOM.querySelectorAll', {'nodeId': doc['root']['nodeId'], 'selector': sel})['nodeIds']
    print('matches', len(ids))
    n = ids[idx]
    m = cdp.send('CSS.getMatchedStylesForNode', {'nodeId': n})
    comp = {x['name']: x['value'] for x in cdp.send('CSS.getComputedStyleForNode', {'nodeId': n})['computedStyle']}
    for pr in props: print('COMPUTADO', pr, '=', comp.get(pr))
    for r in reversed(m.get('matchedCSSRules', [])):
        rule = r['rule']
        for d in rule['style'].get('cssProperties', []):
            if any(d['name'] == pr or d['name'].startswith(pr + '-') or pr.startswith(d['name']) for pr in props) and d.get('text'):
                print(f"  {rule['selectorList']['text'][:230]}\n      → {d['text'][:120]}")
    b.close()
