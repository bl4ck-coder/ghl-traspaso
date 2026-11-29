"""LIENZO · compila una página con el CSS de los ÁTOMOS (fiel/compilar/atomos.py) SIN tocar compilar.py (D10).
Mismo patrón que fiel/movimiento/compilar_prop.py: importa compilar y envuelve dos cosas:
  · Compilador.hoja → registra (id GHL, nodo fuente, es_texto) de cada átomo rich-text y de cada lista de texto (ul/ol);
  · css_pagina      → agrega atomos.css_atomos(...) al final (todo bajo #previewer: la preview no cambia).
compilar.py ya trae lienzo.py (LIENZO_PY=True), así que acá no se agrega de nuevo.
Base: v1d del COMPILADOR (fiel/compilar/compilar_r3.py, R3 por defecto); BASE_A=v1c para compilar.py solo.

  PYTHONUTF8=1 uv run -q --with tinycss2 --with beautifulsoup4 python fiel/lienzo/compilar_a.py <pagina> \\
      --base <snapshot.json> --salida <dir> [--sin-runtime]
"""
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / 'compilar'))
import os  # noqa
if os.environ.get('BASE_A', 'v1d') == 'v1d':
    import compilar_r3  # noqa  · v1d del COMPILADOR (lo que tienen las 14 desde C08): parchea compilar al importarse
import compilar as K  # noqa
import atomos  # noqa
import lienzo  # noqa
lienzo.ATOMOS = True

_hoja = K.Compilador.hoja


def hoja(self, e, path, els):
    x = _hoja(self, e, path, els)
    cc = x.get('extra', {}).get('customClass', {}).get('value') or []
    reg = self.__dict__.setdefault('atomos_reg', [])
    if 'fz-atomo' in cc:
        reg.append((x['id'], e, False))
    elif 'fz-uno' in cc and e.name in ('ul', 'ol'):
        reg.append((x['id'], e, True))
    elif 'fz-uno' in cc and e.get('class'):
        reg.append((x['id'], e, 'caja'))
    return x


K.Compilador.hoja = hoja
_css = K.css_pagina


def css_pagina(C, log):
    css, anim = _css(C, log)
    return css + '\n' + atomos.css_atomos(C, anim, log, K), anim


K.css_pagina = css_pagina

if __name__ == '__main__':
    K.main()
