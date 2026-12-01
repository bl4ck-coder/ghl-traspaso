"""COMPILADOR · r5 tanda 3 (D22.2): ¿dos pageData dan la MISMA preview?
Compara byte a byte todo lo que llega a la preview: sections, trackingCode, fontsForPreview, settings, popups,
popupsList y las dos copias de pageStyles SIN las reglas que nombran #previewer (esas solo pintan el lienzo del editor).
Uso: python fiel/compilar/igual_preview.py <a.json> <b.json>   → imprime IGUAL/DISTINTO y sale 0/1.
"""
import json, re, sys


def fuera(c):
    # misma regla que comparar_atomos.sh: cortar en cada '}' y quedarse con lo que no nombra #previewer
    # (las llaves sueltas son cierres de @media/@container que quedaron vacíos)
    return [r for r in re.split(r'(?<=\})', c or '') if r.strip() and r.strip() != '}' and '#previewer' not in r]


def partes(f):
    pd = json.load(open(f, encoding='utf-8'))['pageData']
    d = {k: json.dumps(pd.get(k), sort_keys=True, ensure_ascii=False)
         for k in ('sections', 'trackingCode', 'fontsForPreview', 'settings', 'popups', 'popupsList')}
    d['pageStyles'] = fuera(pd.get('pageStyles'))
    d['general.general.pageStyles'] = fuera(((pd.get('general') or {}).get('general') or {}).get('pageStyles'))
    return d


a, b = partes(sys.argv[1]), partes(sys.argv[2])
dif = [k for k in a if a[k] != b[k]]
print(('IGUAL' if not dif else 'DISTINTO ' + ','.join(dif)) + f' · reglas fuera de #previewer {len(a["pageStyles"])}/{len(b["pageStyles"])}')
sys.exit(1 if dif else 0)
