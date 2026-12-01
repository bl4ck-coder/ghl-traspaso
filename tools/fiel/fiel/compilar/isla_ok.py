"""COMPILADOR · comprueba que la isla del runtime actual quedó en la salida y en la relectura de GHL.
Uso (desde la raíz de trabajo, tools/fiel/): python fiel/compilar/isla_ok.py <pagina> [<pagina>…]   (o «todas»)
Compara fiel/runtime/runtime-<p>.json['isla'] con el rawCustomCode de la isla (data-fiel-isla) en
fiel/compilar/salida/<p>.json y en scratch/comp/<p>-post.json (relectura de pasar.sh). Salida 0 = todo igual.
"""
import json, sys
from pathlib import Path

P = Path(__file__).resolve().parents[2]
import sys as _s; _s.path.insert(0, str(Path(__file__).resolve().parents[2] / 'comun')); import caso as CASO  # noqa: E402  datos del caso (paginas.json / FIEL_*), ver comun/caso.py
S = CASO.SCRATCH / 'comp'


def islas(pd):
    out = []
    for s in pd['sections']:
        for e in s['elements']:
            if e.get('tagName') == 'c-custom-code':
                v = e['extra']['customCode']['value'].get('rawCustomCode', '')
                if 'data-fiel-isla' in v:
                    out.append(v)
    return out


def main(pags):
    if pags == ['todas']:
        pags = sorted(f.stem[len('runtime-'):] for f in (P / 'fiel/runtime').glob('runtime-*.json'))
    mal = 0
    for p in pags:
        rt = json.loads((P / f'fiel/runtime/runtime-{p}.json').read_text(encoding='utf-8'))['isla']
        fila = [p]
        for nom, f in (('salida', P / f'fiel/compilar/salida/{p}.json'), ('ghl', S / f'{p}-post.json')):
            if not f.exists():
                fila.append(f'{nom}=sin archivo'); mal += 1; continue
            pd = json.loads(f.read_text(encoding='utf-8'))['pageData']
            i = islas(pd)
            ok = len(i) == 1 and i[0] == rt
            d = ''
            if not ok and len(i) == 1:   # opción D (FAQ_D): la isla = runtime + faq-rearmar.js primero en headInline
                sys.path.insert(0, str(P / 'fiel/compilar')); import faq_d
                ms = faq_d.moldes(pd)
                if ms and i[0] == faq_d.insertar_js(rt, faq_d.js_con(ms)): ok, d = True, f'+D{len(ms)}'
            mal += not ok
            fila.append(f'{nom}={"OK" if ok else "MAL"}{d}({len(i)})')
        print(' · '.join(fila))
    sys.exit(1 if mal else 0)


if __name__ == '__main__':
    main(sys.argv[1:])
