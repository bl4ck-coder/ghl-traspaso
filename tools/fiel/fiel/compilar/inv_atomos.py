"""COMPILADOR · inventario solo lectura de los átomos de una página compilada (D13): tag/clase raíz, piezas con texto.
uso: python fiel/compilar/inv_atomos.py <pagina>"""
import json, sys
from bs4 import BeautifulSoup
p = sys.argv[1]
pd = json.load(open(f'fiel/compilar/salida/{p}.json', encoding='utf-8'))['pageData']
def limpia(cs): return ' '.join(c for c in (cs or []) if not c.startswith(('fz-', 'fd--', 'fu-', 'fs--', 'fid--')))
n = 0
for s in pd['sections']:
    for e in s['elements']:
        cc = e.get('extra', {}).get('customClass', {}).get('value') or []
        if 'fz-atomo' not in cc: continue
        n += 1
        t = e['extra'].get('text')
        h = t.get('value', '') if isinstance(t, dict) else ''
        so = BeautifulSoup(h, 'html.parser')
        raiz = so.find(True)
        hojas = [x for x in so.find_all(True) if x.find(string=True, recursive=False) and x.get_text(strip=True)]
        piezas = [f"{x.name}.{limpia(x.get('class')).split(' ')[0]}:{x.get_text(' ', strip=True)[:28]}" for x in hojas]
        print(n, s['id'][:24], raiz.name if raiz else '-', limpia(raiz.get('class')) if raiz else '', '| piezas', len(piezas), piezas[:6])
