"""COMPILADOR · r5 tanda 10 · opción D (D27/D28) dentro de compilar.py, con interruptor FAQ_D.

Viene del prototipo de EDITABLES (fiel/r5/editables/faq_rearmar.py + abiertas.py, NOTAS-T5.md), sin cambios de lógica:
  - moldes: cada c-rich-text cuyo texto empieza con <details> y trae <summary><hN> (65 en las 9 páginas);
  - JS faq-rearmar.js v5 (sha 8cd71e1602c2) como PRIMER elemento de headInline de la isla (fiel-rt-datos):
    rearma el acordeón si TipTap lo aplanó, baja un H1 de pregunta a H2 y regenera el FAQPage del JSON-LD si cambió;
  - CSS (los dos pageStyles y <pag>.css): nivel libre del título (:not(.fz-hfaq) / :is(h1..h6)) y, en el lienzo
    del editor, respuestas ABIERTAS y editables con clic (D28.3, faq_abiertas.py = abiertas.py ab1).
Interruptor (env): FAQ_D apagado por defecto → compilar.py sale byte a byte igual que antes.
  FAQ_D=1 (o *) = las 9 con preguntas · FAQ_D=tensiometro,kit = solo esas.
"""
import json, os, re
from pathlib import Path

AQUI = Path(__file__).resolve().parent
JS_ARCHIVO = AQUI / 'faq-rearmar.js'
TODAS = ('tensiometro', 'oximetro', 'reloj-sos', 'termometro', 'home', 'kit', 'gestion', 'adaptacion', 'cuidadores')
ESPERADAS = {'tensiometro': 4, 'oximetro': 4, 'reloj-sos': 6, 'termometro': 3, 'home': 5, 'kit': 13,
             'gestion': 14, 'adaptacion': 5, 'cuidadores': 11}          # 65 (NOTAS-T5 paso 2)
NIVELES = ':is(h1,h2,h3,h4,h5,h6)'
PREV = re.compile(r'(\.text-output>div h([1-6]):not\(\.fz-uno>div>h\2\))')


def paginas():
    v = os.environ.get('FAQ_D', '0').strip()
    if v in ('', '0'): return set()
    if v in ('1', '*'): return set(TODAS)
    return set(x for x in v.split(',') if x)


def _elementos(o):
    if isinstance(o, dict):
        if o.get('tagName') == 'c-rich-text': yield o
        for v in o.values(): yield from _elementos(v)
    elif isinstance(o, list):
        for v in o: yield from _elementos(v)


def _todos(o):
    if isinstance(o, dict):
        yield o
        for v in o.values(): yield from _todos(v)
    elif isinstance(o, list):
        for v in o: yield from _todos(v)


def es_faq(html):
    return bool(re.match(r'\s*<details\b', html or '')) and '<summary' in html and re.search(r'<summary[^>]*>\s*<h[1-6]', html)


def moldes(pd):
    out = {}
    for e in _elementos(pd.get('sections', [])):
        v = ((e.get('extra') or {}).get('text') or {}).get('value', '')
        if es_faq(v): out[e['id']] = v
    return out


def css_nivel(s, ids):
    s = PREV.sub(r'\1:not(.fz-hfaq)', s)
    for i in ids:
        cid = re.escape('.c' + i)          # id rich-text-X → clase del lienzo .crich-text-X
        s = re.sub(r'(' + cid + r'>div>\.tiptap>)h[1-6](:nth-child\(1\))', r'\1' + NIVELES + r'\2', s)
    return s


def css_lienzo(s, ids):
    from faq_abiertas import lienzo_abiertas
    s = css_nivel(s, ids)
    return lienzo_abiertas(s, list(ids))[0]


def js_con(ms):
    return JS_ARCHIVO.read_text(encoding='utf-8').replace('/*MOLDES*/{}/*FIN*/', json.dumps(ms, ensure_ascii=False))


def insertar_js(raw, code):
    m = re.search(r'(<script type="application/json" id="fiel-rt-datos">)(.*?)(</script>)', raw, re.S)
    if not m: raise SystemExit('FAQ_D: sin fiel-rt-datos en la isla')
    txt = m.group(2)
    k = txt.find('"headInline": [')
    if k < 0: raise SystemExit('FAQ_D: sin headInline en la isla')
    k += len('"headInline": [')
    item = json.dumps(code, ensure_ascii=False).replace('<', '\\u003c') + ', '
    return raw[:m.start(2)] + txt[:k] + item + txt[k:] + raw[m.end(2):]


def aplicar(pagina, pd, css):
    """Aplica D al pageData compilado (con isla) y devuelve (css nuevo para <pag>.css, moldes).
    Corta (SystemExit) si el número de preguntas no es el esperado o no hay isla."""
    ms = moldes(pd)
    esp = ESPERADAS.get(pagina)
    if esp is not None and len(ms) != esp:
        raise SystemExit(f'FAQ_D: {pagina} da {len(ms)} preguntas y se esperaban {esp} → no sigo (avisar a EDITABLES)')
    if not ms: return css, ms
    pd['pageStyles'] = css_lienzo(pd.get('pageStyles') or '', ms)
    g = (pd.get('general') or {}).get('general') or {}
    if g.get('pageStyles'): g['pageStyles'] = css_lienzo(g['pageStyles'], ms)
    code = js_con(ms); hecho = 0
    for e in _todos(pd.get('sections', [])):
        cc = ((e.get('extra') or {}).get('customCode') or {})
        if 'fiel-rt-datos' in ((cc.get('value') or {}).get('rawCustomCode', '') if isinstance(cc.get('value'), dict) else ''):
            cc['value']['rawCustomCode'] = insertar_js(cc['value']['rawCustomCode'], code); hecho += 1
    if not hecho: raise SystemExit('FAQ_D: sin isla en el pageData')
    return css_lienzo(css, ms), ms
