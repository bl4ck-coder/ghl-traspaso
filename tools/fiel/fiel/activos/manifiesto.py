"""ACTIVOS · arma/actualiza fiel/activos/MANIFIESTO.json desde uno o más CRUCE-*.json y mergea en pasaje-ghl/activos.json.

- MANIFIESTO: ruta local -> {url, sha256, bytes, mime, usado_en:[páginas], estado, usos}; más "_paginas" (página -> rutas)
  y "_fuentes" (decisión tipográfica). Se lee el existente y se le agregan/actualizan claves (nunca se borra).
- activos.json: se lee, se agregan claves nuevas y se corrige la url SOLO si la actual es de otro host (vercel/local)
  y la nueva está verificada por sha256. Nunca se regenera entero (BITÁCORA 22).
uso: python manifiesto.py CRUCE-a.json [CRUCE-b.json ...] --inventario INV.json [--inventario INV2.json]
"""
import argparse, json, time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
P = AQUI.parents[1]
MAN = AQUI / 'MANIFIESTO.json'


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('cruces', nargs='+'); ap.add_argument('--inventario', action='append', default=[])
    a = ap.parse_args()
    man = json.loads(MAN.read_text(encoding='utf-8')) if MAN.exists() else {}
    usos = {}
    for f in a.inventario:
        for k, v in json.loads(Path(f).read_text(encoding='utf-8')).items():
            if not k.startswith('_'): usos.setdefault(k, set()).update(v.get('usos', []))
    for f in a.cruces:
        for k, v in json.loads(Path(f).read_text(encoding='utf-8')).items():
            prev = man.get(k, {})
            usado = sorted(set(prev.get('usado_en', [])) | set(v.get('usado_en', [])))
            u = sorted({x.split(':')[0] for x in usos.get(k, set())} | set(prev.get('usos', [])))
            man[k] = {'url': v.get('url'), 'sha256': v.get('sha256'), 'bytes': v.get('bytes'), 'mime': v.get('mime'),
                      'usado_en': usado, 'estado': v['estado'], 'usos': u}
    pags = {}
    for k, v in man.items():
        if k.startswith('_'): continue
        for p in v['usado_en']: pags.setdefault(p, []).append(k)
    man['_paginas'] = {p: {'activos': sorted(r), 'faltan': sorted(x for x in r if man[x]['estado'] != 'ok')} for p, r in sorted(pags.items())}
    man['_meta'] = {'actualizado': time.strftime('%Y-%m-%d %H:%M'), 'regla': 'C7: toda URL visual a files.leadconnectorhq.com; usar url tal cual (puede tener -N o (2), bytes idénticos)'}
    MAN.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding='utf-8')
    # merge en activos.json
    act_p = P / 'activos.json'
    crudo = act_p.read_bytes(); crlf = (b'\r' + b'\n') in crudo[:200]
    act = json.loads(crudo.decode('utf-8'))
    agregadas, corregidas = [], []
    for k, v in man.items():
        if k.startswith('_') or v['estado'] != 'ok' or not v.get('url'): continue
        cur = act.get(k)
        if cur is None:
            act[k] = {'url': v['url'], 'hash': v['sha256'], 'bytes': v['bytes'], 'origen': 'fiel-activos 26/11'}; agregadas.append(k)
        elif 'leadconnectorhq' not in (cur.get('url') or ''):
            cur.setdefault('url_vieja', cur.get('url')); cur['url'] = v['url']; cur['hash'] = v['sha256']; cur['origen'] = 'fiel-activos 26/11 (verificada sha256)'; corregidas.append(k)
    txt = json.dumps(act, ensure_ascii=False, indent=1)
    act_p.write_bytes((txt.replace(chr(10), chr(13) + chr(10)) if crlf else txt).encode('utf-8'))  # mismo formato que tenía
    c = {}
    for k, v in man.items():
        if not k.startswith('_'): c[v['estado']] = c.get(v['estado'], 0) + 1
    print('manifiesto', c, 'paginas', {p: (len(x['activos']), len(x['faltan'])) for p, x in man['_paginas'].items()})
    print('activos.json agregadas', len(agregadas), 'corregidas', corregidas)


if __name__ == '__main__':
    main()
