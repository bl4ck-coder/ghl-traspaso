"""COMPILADOR · compilar_r3.py quedó como ATAJO (ronda 5, 29/11): todos sus arreglos (v1d: pie, atomo, ua, d7, body; R4: wrap,
urange, sombra, hijo, d7b, d7min; R5: i14 y ENV de hijo con .image-container/.svg-component) y el gancho ATOMOS_PY están
ESCRITOS ADENTRO de compilar.py v2. Prueba: `bash fiel/compilar/probar_v2.sh <bases>` dio 14/14 IGUAL byte a byte (JSON y CSS)
contra este archivo con R3 completo antes del cambio. La versión vieja (envoltorios sobre v1c) está en
respaldos/codigo-r5/compilar_r3_v1d-r5.py (+ compilar_v1c.py).
Se mantiene para que lo que lo importa o lo corre siga andando igual (fiel/lienzo/compilar_a.py, fiel/movimiento/v5_orq.sh,
orq.sh/orq_medir.sh): importar este módulo NO cambia nada; correrlo = correr compilar.py. La variable R3 ya no elige arreglos.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import compilar  # noqa

if __name__ == '__main__':
    if compilar.ATOMOS_PAGS: compilar.ATOMOS_HOOK = True
    sys.argv = ['compilar.py'] + sys.argv[1:]
    compilar.main()
