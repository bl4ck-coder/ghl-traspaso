"""MOVIMIENTO · pega el runtime (fiel/runtime/runtime-<pagina>.json) en un pageData de GHL.

Uso desde Python:   sys.path.insert(0, 'fiel/runtime'); from insertar import insertar; insertar(pd, rt)
Uso por línea:      PYTHONUTF8=1 python fiel/runtime/insertar.py <entrada.json> <runtime-x.json> <salida.json>
  · Busca la isla vieja (c-custom-code cuyo HTML tiene data-fiel-isla) y la reemplaza; si no hay, crea un c-custom-code
    y lo pone como PRIMER hijo de la primera columna de la primera sección. Idempotente.
  · Deja trackingCode.headerCode/footerCode como vienen en el runtime (hoy vacíos).
"""
import json, random, string, sys
from pathlib import Path

PLANT = Path(__file__).resolve().parents[2] / 'comun' / 'plantillas.json'


def _id(n=10):
    return ''.join(random.choice(string.ascii_letters + string.digits) for _ in range(n))


def _primera_columna(sec):
    por_id = {e['id']: e for e in sec['elements']}
    for rid in sec['metaData'].get('child', []):
        r = por_id.get(rid)
        if r and r.get('child'):
            c = por_id.get(r['child'][0])
            if c and c.get('type') == 'col':
                return c
    return next((e for e in sec['elements'] if e.get('type') == 'col'), None)


def insertar(pd, rt):
    for s in pd['sections']:
        for e in s['elements']:
            if e.get('tagName') == 'c-custom-code' and 'data-fiel-isla' in e['extra']['customCode']['value'].get('rawCustomCode', ''):
                e['extra']['customCode']['value']['rawCustomCode'] = rt['isla']
                break
        else:
            continue
        break
    else:
        T = json.loads(PLANT.read_text(encoding='utf-8'))['c-custom-code']
        e = json.loads(json.dumps(T)); k = _id()
        e['id'] = f'custom-code-{k}'; e['extra']['nodeId'] = f'ccustom-code-{k}'
        e['extra']['visibility'] = {'value': {'hideDesktop': False, 'hideTablet': False, 'hideMobile': False}}
        e['extra']['customClass'] = {'value': ['fiel-isla']}
        e['extra']['customCode']['value']['rawCustomCode'] = rt['isla']
        sec = pd['sections'][0]
        col = _primera_columna(sec)
        if col is None:
            raise SystemExit('la primera sección no tiene columna')
        col['child'].insert(0, e['id'])
        sec['elements'].append(e)
    tc = pd.get('trackingCode') or {}
    if not isinstance(tc, dict): tc = {}
    tc['headerCode'] = rt.get('headerCode', ''); tc['footerCode'] = rt.get('footerCode', '')
    pd['trackingCode'] = tc
    return pd


if __name__ == '__main__':
    ent, rtf, sal = sys.argv[1:4]
    d = json.loads(Path(ent).read_text(encoding='utf-8'))
    pd = d.get('pageData', d)
    insertar(pd, json.loads(Path(rtf).read_text(encoding='utf-8')))
    Path(sal).write_text(json.dumps({'pageData': pd} if 'pageData' in d else pd, ensure_ascii=False), encoding='utf-8')
    print('ok', sal)
