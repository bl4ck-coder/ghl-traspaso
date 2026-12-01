"""LIENZO · dos compilados con DOS versiones de átomos (mismas piezas/marcas): ¿la preview es idéntica?
Todo el pageData tiene que ser igual byte a byte, salvo el CSS desde «LIENZO del editor» (solo #previewer).
  PYTHONUTF8=1 python fiel/lienzo/igual_version.py <a.json> <b.json>   → IGUAL (sale 0) o DISTINTO en <ruta>
"""
import json, sys
def corta(s):
    i = s.find('LIENZO del editor'); return s[:i] if i >= 0 else s
def cmp(a, b, r=''):
    if type(a) != type(b): return r + ' (tipo)'
    if isinstance(a, dict):
        if set(a) != set(b): return r + ' (claves)'
        for k in a:
            x = cmp(a[k], b[k], f'{r}.{k}')
            if x: return x
        return None
    if isinstance(a, list):
        if len(a) != len(b): return r + ' (largo)'
        for i, (x, y) in enumerate(zip(a, b)):
            z = cmp(x, y, f'{r}[{i}]')
            if z: return z
        return None
    if isinstance(a, str): return None if corta(a) == corta(b) else r
    return None if a == b else r
a, b = (json.load(open(f, encoding='utf-8')) for f in sys.argv[1:3])
r = cmp(a, b)
print('IGUAL · preview idéntica byte a byte (solo cambia el CSS bajo #previewer)' if r is None else f'DISTINTO en {r}')
sys.exit(0 if r is None else 1)
