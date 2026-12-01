"""EDITABLES · D28.3 · juicio de la sonda del editor (v5, criterio «clic → editable y cursor adentro»).
Uso: python resumen_sonda.py <sonda.json> [H3,H3,H2,H3]   → sale 0 si PASA (y los títulos son los esperados).
<sonda.json> = salida de sonda_faq_clic.cjs (GHL) o sonda_faq_maqueta.py (maqueta):
  {preguntas, titulos, innerWidth, detalle: [{punto…, estado…, clics}]}
Una pregunta PASA si: respuesta visible, el clic cae en ella (golpe), tarjeta abierta (fondo blanco), y después del clic
(1 o 2 clics reales): el punto es editable, el foco está en su .tiptap, el cursor quedó adentro de la respuesta y la
tarjeta no se movió (±1 px). «editable sin clic» se muestra pero no cuenta (en GHL real es false: E02).
"""
import json, sys


def mala(d):
    if not d.get('visible'): return 'respuesta oculta'
    if not d.get('golpe'): return 'el clic no cae en la respuesta (' + str(d.get('golpe_en')) + ')'
    if '255, 255, 255' not in str(d.get('fondo')): return 'tarjeta no abierta (fondo ' + str(d.get('fondo')) + ')'
    if not d.get('editable'): return 'no editable después del clic'
    if not d.get('foco_en_tiptap'): return 'el foco no está en su tiptap'
    if not d.get('cursor_en_respuesta'): return 'cursor fuera de la respuesta (' + str(d.get('cursor_en')) + ')'
    a, b = d.get('tarjeta_antes') or [], d.get('tarjeta') or []
    if len(a) == 4 and len(b) == 4 and max(abs(x - y) for x, y in zip(a, b)) > 1: return f'la tarjeta se movió {a}→{b}'
    return None


def juzgar(r):
    det = r.get('detalle', [])
    malas = [(d.get('i'), d.get('titulo'), mala(d)) for d in det if mala(d)]
    return {'pasa': bool(det) and not malas and len(det) == r.get('preguntas'), 'malas': malas}


if __name__ == '__main__':
    try:
        r = json.load(open(sys.argv[1], encoding='utf-8'))
    except Exception as e:
        print('EDITOR: sin respuesta de la sonda', e); sys.exit(8)
    j = juzgar(r)
    tit = r.get('titulos') or [d['titulo'].split()[0] for d in r.get('detalle', [])]
    clics = [d.get('clics') for d in r.get('detalle', [])]
    sin = sum(1 for d in r.get('detalle', []) if d.get('editable_sin_clic'))
    print('EDITOR', 'PASA' if j['pasa'] else 'FALLA', '· preguntas', r.get('preguntas'), '· malas', len(j['malas']),
          '· títulos', tit, '· clics', clics, '· editables sin clic', sin, '· ancho', r.get('innerWidth'))
    for m in j['malas']: print('  mala:', m)
    esp = sys.argv[2] if len(sys.argv) > 2 else ''
    if esp and tit != esp.split(','):
        print('  títulos esperados', esp.split(',')); sys.exit(9)
    sys.exit(0 if j['pasa'] else 9)
