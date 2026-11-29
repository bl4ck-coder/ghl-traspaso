"""COMÚN (piloto2, 26/11) · armar bloques NATIVOS de GHL dentro de un pageData (sin editor, sin subir nada).

Uso desde Python:
    import sys; sys.path.insert(0, 'comun'); from bloques import *
    pd = json.load(...)['pageData']
    B = Bloques(pd)                              # usa como molde la primera row/col/rich-text/image de la página
    B.rehacer('section-XYZ', [                   # reemplaza TODO el contenido de la sección por estas filas
        [[B.texto('<h2>Título</h2><p>…</p>')]],                     # fila de 1 columna
        [[B.imagen(url, alt), B.texto('<h3>…</h3>')]] * 3,          # fila de 3 columnas (tarjetas con foto)
        [[B.faq([('¿Pregunta?', '<p>Respuesta</p>'), …])]],          # acordeón nativo c-faq
        [[B.form('FORM_ID')]],                          # formulario nativo (solo IDs del inventario)
    ], clase='tarjetas')                         # clase CSS opcional en las columnas de filas con >1 columna
Cada elemento nuevo recibe id/nodeId propios. Las URLs de imagen tienen que ser de la biblioteca (activos.json).
`url_activo('imagenes/web/kit-vida.webp')` devuelve la URL de la biblioteca o corta con error (no sube nada).
"""
import json, random, string
from pathlib import Path

P = Path(__file__).resolve().parent.parent
import sys; sys.path.insert(0, str(Path(__file__).resolve().parent)); from caso import FORMS  # noqa: E402
_ACT = None


def url_activo(clave):
    global _ACT
    if _ACT is None:
        _ACT = json.load(open(P / 'activos.json', encoding='utf-8'))
    v = _ACT.get(clave)
    u = v.get('url') if isinstance(v, dict) else v
    if not u or 'leadconnectorhq' not in u:
        raise SystemExit(f'{clave}: no está en la biblioteca GHL (activos.json); no se sube nada')
    return u


def _id(n=10):
    return ''.join(random.choice(string.ascii_letters + string.digits) for _ in range(n))


def _clon(o):
    return json.loads(json.dumps(o))


class Bloques:
    def __init__(self, pd):
        self.pd = pd
        todos = [e for s in pd['sections'] for e in s['elements']]
        pick = lambda f: _clon(next(e for e in todos if f(e)))
        self.m_row = pick(lambda e: e['type'] == 'row')
        self.m_col = pick(lambda e: e['type'] == 'col')
        self.m_txt = pick(lambda e: e.get('tagName') == 'c-rich-text')
        self.m_img = pick(lambda e: e.get('tagName') == 'c-image')
        self.T = json.load(open(Path(__file__).with_name('plantillas.json'), encoding='utf-8'))

    def _nuevo(self, molde, pref, npref):
        e = _clon(molde); k = _id()
        e['id'] = f'{pref}-{k}'
        if 'extra' in e and 'nodeId' in e['extra']:
            e['extra']['nodeId'] = f'{npref}-{k}'
        e['child'] = []
        for c in ('customClass',):
            if c in e.get('extra', {}):
                e['extra'][c] = {'value': []}
        return e

    def texto(self, html, clase=None):
        e = self._nuevo(self.m_txt, 'rich-text', 'crich-text')
        e['extra']['text'] = {'value': html}
        if clase: e['extra']['customClass'] = {'value': [clase]}
        return e

    def imagen(self, url, alt='', clase=None):
        e = self._nuevo(self.m_img, 'image', 'cimage')
        e['extra']['imageProperties'] = {'value': {'url': url, 'altText': alt, 'compression': True}}
        if clase: e['extra']['customClass'] = {'value': [clase]}
        return e

    def faq(self, items):
        e = self._nuevo(self.T['c-faq'], 'faq', 'cfaq')
        e['extra']['faqList'] = {'value': [{'id': i + 1, 'heading': f'<h4>{q}</h4>', 'text': r, 'showImage': False,
                                            'image': '', 'active': False, 'compression': True} for i, (q, r) in enumerate(items)]}
        return e

    def form(self, form_id):
        if form_id not in FORMS:
            raise SystemExit(f'formulario {form_id} no está en el inventario; no invento IDs')
        e = self._nuevo(self.T['c-form'], 'form', 'cform')
        e['extra']['formId'] = {'value': form_id, 'text': FORMS[form_id]}
        return e

    def rehacer(self, sec_id, filas, clase=None):
        """filas: lista de filas; cada fila es lista de columnas; cada columna, lista de elementos."""
        s = next(x for x in self.pd['sections'] if x['id'] == sec_id)
        nuevos, rows = [], []
        for fila in filas:
            r = self._nuevo(self.m_row, 'row', 'crow'); rows.append(r['id']); nuevos.append(r)
            n = len(fila); r['title'] = f'{n} Column Row'
            for i, col in enumerate(fila):
                c = self._nuevo(self.m_col, 'col', 'ccol')
                c['styles']['width'] = {'value': round(100 / n, 1), 'unit': '%'}
                c['noOfColumns'] = n
                c['title'] = f'{i + 1}st Column'
                if clase and n > 1:
                    c['extra']['customClass'] = {'value': [clase]}
                for el in col:
                    c['child'].append(el['id']); nuevos.append(el)
                r['child'].append(c['id']); nuevos.append(c)
        s['elements'] = nuevos
        s['metaData']['child'] = rows
        return s
