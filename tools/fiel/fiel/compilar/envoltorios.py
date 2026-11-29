"""COMPILADOR · solo lectura: qué nodos de GHL quedan ENTRE un nodo fuente (fz-n) y su padre fuente en la preview (HTML del servidor).
Sirve para definir el conjunto «envoltorios GHL» del arreglo `hijo` (A > B no debe matchear nodos que insertan los scripts).
uso: python fiel/compilar/envoltorios.py <pageId> [<pageId>...]"""
import sys, time, collections, urllib.request
from bs4 import BeautifulSoup
C = collections.Counter()
for pid in sys.argv[1:]:
    h = urllib.request.urlopen(f'https://sites.leadconnectorhq.com/preview/{pid}?c={int(time.time())}').read().decode('utf-8')
    s = BeautifulSoup(h, 'html.parser')
    root = s.select_one('#preview-container') or s
    for e in root.select('.fz-n'):
        a = e.parent
        while a is not None and a is not root and 'fz-n' not in (a.get('class') or []):
            cl = [c for c in (a.get('class') or []) if not c.startswith(('rich-text-', 'col-', 'row-', 'section-', 'heading-', 'image-', 'c' + 'rich', 'cheading', 'form-', 'calendar-', 'custom-code-')) and not c[-10:].isalnum() or c in ('inner', 'c-wrapper')]
            C[(a.name, ' '.join(sorted(set(cl)))[:80])] += 1
            a = a.parent
for k, v in C.most_common(60): print(v, k)
