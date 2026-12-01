"""VERIFICADOR · tanda 16 · control SEO de las preguntas frecuentes en la PREVIEW de GHL (opción D, D28.4).
Mismo JS que fiel/r5/editables/seo_t5.py (EDITABLES t5) + devuelve el JSON-LD y el texto visible completos.
PASA si: un solo <h1> en la página, hay preguntas, y el nodo FAQPage del JSON-LD es IGUAL al texto visible de las preguntas.
Uso: uv run -q --with playwright python fiel/verificar/seo_faq.py <pageId> <salida.json> [pagina]   (sale 0 si PASA, 1 si FALLA)
t25 (C46, home): si se da [pagina] y la FUENTE no tiene FAQPage, pasa con «sin FAQPage» (no se inventa un JSON-LD que la
fuente no tiene) y FALLA si la preview agregó uno. Sin [pagina], o con fuente que sí tiene FAQPage: regla de siempre.
"""
import asyncio, json, os, sys, time
from pathlib import Path
from playwright.async_api import async_playwright

JS = r'''() => {
  const norm = s => String(s || '').replace(/\s+/g, ' ').trim();
  const BL = /^(P|LI|DIV|BR|H[1-6]|UL|OL|BLOCKQUOTE|TR|TD|TH|SECTION|ARTICLE|FIGCAPTION|SUMMARY|DETAILS)$/;
  const vis = n => { let s = ''; const w = x => { if (x.nodeType === 3) { s += x.nodeValue; return; }
    if (x.nodeType !== 1 || /^(SCRIPT|STYLE)$/.test(x.tagName)) return; const b = BL.test(x.tagName); if (b) s += ' ';
    x.childNodes.forEach(w); if (b) s += ' '; }; w(n); return norm(s); };
  const sec = document.querySelector('#section-preguntas');
  const dom = [...sec.querySelectorAll('details')].map(d => { const sm = d.querySelector(':scope>summary');
    return {name: vis(sm), text: norm([...d.childNodes].filter(c => c !== sm).map(c => c.nodeType === 1 ? vis(c) : norm(c.textContent)).join(' '))}; });
  let ld = null;
  for (const s of document.querySelectorAll('script[type="application/ld+json"]')) { let j; try { j = JSON.parse(s.textContent); } catch (e) { continue; }
    const n = j['@type'] === 'FAQPage' ? j : (j['@graph'] || []).find(x => x && x['@type'] === 'FAQPage');
    if (n) ld = n.mainEntity.map(q => ({name: norm(q.name), text: norm(q.acceptedAnswer.text)})); }
  const f = (window.__FIEL && window.__FIEL.faq) || {};
  return {h1: document.querySelectorAll('h1').length, preguntas: dom.length,
    niveles: [...sec.querySelectorAll('details>summary>:is(h1,h2,h3,h4,h5,h6)')].map(h => h.tagName).join(','),
    jsonld: ld ? (JSON.stringify(ld) === JSON.stringify(dom) ? 'igual al visible' : 'DISTINTO') : 'sin FAQPage',
    ld, dom, faq: {rearmadas: f.rearmadas, h1abajo: f.h1abajo, jsonld: f.jsonld, motivo: f.jsonld_motivo}};
}'''


SITIO = Path(__file__).resolve().parents[3] / 'paginas'


def fuente_de(pag):  # misma búsqueda que p6_plano.fuente_de (t14: home es home/heroe/variante-a1.html)
    for f in (SITIO.parent / 'home' / 'heroe' / 'variante-a1.html' if pag == 'home' else None,
              SITIO / 'kit' / f'{pag}.html', SITIO / pag / 'index.html'):
        if f and f.exists(): return f
    return None


async def main(pid, sal, pag=None):
    url = os.environ.get('SEO_URL') or f'https://sites.leadconnectorhq.com/preview/{pid}?c={int(time.time())}'  # SEO_URL: solo para la prueba offline
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='msedge')
        pg = await b.new_page(viewport={'width': 1920, 'height': 900}); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)[:160]))
        await pg.goto(url, wait_until='load')
        try: await pg.wait_for_function('() => !window.__FIEL || window.__FIEL.listo', timeout=20000)
        except Exception: errs.append('sin listo')
        await pg.wait_for_timeout(2500)
        if await pg.evaluate("!!document.querySelector('#section-preguntas')"): r = await pg.evaluate(JS)
        else: r = {'h1': await pg.evaluate("document.querySelectorAll('h1').length"), 'preguntas': 0, 'niveles': '', 'jsonld': 'sin preguntas', 'faq': {}}
        await b.close()
    r.update(url=url, errores=errs)
    r['pasa'] = r['h1'] == 1 and (r['jsonld'] == 'sin preguntas' or (r['preguntas'] > 0 and r['jsonld'] == 'igual al visible'))
    if pag:
        f = fuente_de(pag); r['fuente'] = str(f) if f else None
        r['fuente_faqpage'] = bool(f) and 'FAQPage' in f.read_text(encoding='utf-8', errors='replace')
        if f and not r['fuente_faqpage'] and r['preguntas'] > 0:
            r['pasa'] = r['h1'] == 1 and r['jsonld'] == 'sin FAQPage'
            if r['jsonld'] == 'sin FAQPage': r['jsonld'] = 'sin FAQPage (la fuente tampoco tiene)'
    open(sal, 'w', encoding='utf-8').write(json.dumps(r, ensure_ascii=False, indent=1))
    print(f"SEO {'PASA' if r['pasa'] else 'FALLA'} · h1 {r['h1']} · preguntas {r['preguntas']} · niveles {r['niveles']} · JSON-LD {r['jsonld']} · faq {r['faq']}")
    return r['pasa']


sys.exit(0 if asyncio.run(main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)) else 1)
