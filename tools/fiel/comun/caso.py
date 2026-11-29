"""Datos del caso para la ruta FIEL: rutas, puertos e ids NO van en el código ni en el repo.

Se leen de variables de entorno o de `paginas.json` en la raíz de trabajo (copiá `paginas.ejemplo.json`):
  FIEL_RAIZ      raíz de trabajo (por defecto tools/fiel, la carpeta padre de comun/)
  FIEL_SITIO     carpeta del sitio fuente que se sirve con http.server (por defecto la carpeta padre de FIEL_RAIZ,
                 igual que en el caso original, donde la raíz de trabajo vivía dentro de la carpeta del sitio)
  FIEL_PAGINAS   json del caso (por defecto FIEL_RAIZ/paginas.json)
  FIEL_SCRATCH   temporales (por defecto <tmp>/fiel; subcarpetas comp/, mov/, lienzo/)
  FIEL_ORQ       pageId de la página de prueba del COMPILADOR/MOVIMIENTO (pisa «orq» del json)
  FIEL_ORQ_LIENZO pageId de la página de prueba del LIENZO (pisa «orq_lienzo»)
  FIEL_DOMINIO   dominio publicado del cliente (pisa «dominio»), lo usa el verificador para aceptar enlaces absolutos
  CDP_URL        Chromium con sesión (por defecto http://127.0.0.1:9333)

Desde shell (desde la raíz de trabajo):  python comun/caso.py id <pagina> | archivo <pagina> | orq | orq_lienzo | sitio | scratch
"""
import json
import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(os.environ.get('FIEL_RAIZ') or Path(__file__).resolve().parents[1])
SITIO = Path(os.environ.get('FIEL_SITIO') or RAIZ.parent)
SCRATCH = Path(os.environ.get('FIEL_SCRATCH') or Path(tempfile.gettempdir()) / 'fiel')
ARCHIVO_CFG = Path(os.environ.get('FIEL_PAGINAS') or RAIZ / 'paginas.json')
CFG = json.loads(ARCHIVO_CFG.read_text(encoding='utf-8')) if ARCHIVO_CFG.exists() else {}

# nombre de página -> (archivo fuente relativo a FIEL_SITIO, pageId del borrador GHL)
PAGINAS = {k: (v['archivo'], v['pageId']) for k, v in CFG.get('paginas', {}).items()}
ARCHIVOS = {k: v[0] for k, v in PAGINAS.items()}
IDS = {k: v[1] for k, v in PAGINAS.items()}
PROTEGIDAS = set(CFG.get('protegidas', []))          # pageIds en los que ningún script guarda
ORQ = os.environ.get('FIEL_ORQ') or CFG.get('orq', '')
ORQ_LIENZO = os.environ.get('FIEL_ORQ_LIENZO') or CFG.get('orq_lienzo', '') or ORQ
FORMS = CFG.get('forms', {})                          # formId -> descripción (solo ids del inventario de la subcuenta)
DOMINIO = os.environ.get('FIEL_DOMINIO') or CFG.get('dominio', '')
VAR_PAGO = CFG.get('var_pago', 'PAGO_URL')            # variable JS de la fuente con el link de pago (`a[data-pago]`)
CDP = os.environ.get('CDP_URL', 'http://127.0.0.1:9333')


def _main(a):
    if not a:
        print(__doc__)
        return 0
    k = a[0]
    if k in ('id', 'archivo'):
        if len(a) < 2 or a[1] not in PAGINAS:
            print(f'página desconocida: {a[1:] or "(falta)"} · definila en {ARCHIVO_CFG}', file=sys.stderr)
            return 2
        print(PAGINAS[a[1]][1 if k == 'id' else 0])
        return 0
    v = {'orq': ORQ, 'orq_lienzo': ORQ_LIENZO, 'sitio': SITIO, 'scratch': SCRATCH, 'raiz': RAIZ}.get(k)
    if v in (None, ''):
        print(f'sin valor para «{k}» · definilo en {ARCHIVO_CFG} o por variable de entorno', file=sys.stderr)
        return 2
    print(v)
    return 0


if __name__ == '__main__':
    sys.exit(_main(sys.argv[1:]))
