"""LIENZO · compila una página con los ÁTOMOS del lienzo (fiel/compilar/atomos.py) SIN tocar compilar.py (D10).
Usa el MISMO gancho que integra el COMPILADOR: `atomos.enganchar(compilar)` (A6e):
  · Compilador.hoja → registra átomos rich-text, listas de texto (ul/ol), textos con caja y textos con piezas en línea;
  · Compilador.html_limpio → (PIEZAS=1, por defecto) cada pieza en línea con texto propio que comparte párrafo lleva
    `style="text-decoration:underline|line-through transparent"` y cada envoltorio sin texto con ≥2 piezas viaja como
    <mark class="… fz-mk"> (TipTap los conserva; en la preview son no-op, medido con fiel.py --ghl);
  · css_pagina → + regla :where(mark.fz-mk) + atomos.css_atomos (todo bajo #previewer).
  PIEZAS=0 apaga las piezas (vuelve a la forma de A5: la preview queda byte a byte la de compilar_r3.py).
compilar.py ya trae lienzo.py (LIENZO_PY=True). Base: v1d del COMPILADOR (compilar_r3.py); BASE_A=v1c para compilar.py.

  PYTHONUTF8=1 uv run -q --with tinycss2 --with beautifulsoup4 python fiel/lienzo/compilar_a.py <pagina> \
      --base <snapshot.json> --salida <dir> [--sin-runtime]
"""
import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / 'compilar'))
if os.environ.get('BASE_A', 'v1d') == 'v1d':
    import compilar_r3  # noqa  · v1d del COMPILADOR: parchea compilar al importarse (su gancho L03 solo corre como programa)
if os.environ.get('ATOMOS_ARCHIVO'):  # K33: versión de atomos fuera del lugar (dev o congelada)
    import importlib.util
    _sp = importlib.util.spec_from_file_location('atomos', str(Path(os.environ['ATOMOS_ARCHIVO']).resolve()))
    _m = importlib.util.module_from_spec(_sp); sys.modules['atomos'] = _m; _sp.loader.exec_module(_m)
import compilar as K  # noqa
import atomos  # noqa

atomos.enganchar(K, piezas=os.environ.get('PIEZAS', '1') == '1')

if __name__ == '__main__':
    K.main()
