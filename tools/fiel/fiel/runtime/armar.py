"""MOVIMIENTO · arma el runtime de una página para GHL (contrato C5).

Uso (desde la raíz de trabajo, tools/fiel/):  PYTHONUTF8=1 python fiel/runtime/armar.py <pagina> [<pagina>…]   (o «todas»)
Salida: fiel/runtime/runtime-<pagina>.json = {pagina, isla, headerCode, footerCode, bytes, scripts, notas}
  · isla: rawCustomCode para UN c-custom-code temprano (primer elemento de la primera columna de la primera sección,
    visible en los 3 dispositivos). Lleva un bloque JSON (scripts de la fuente, mapa de activos) + fiel/runtime/isla.js.
  · headerCode/footerCode: vacíos (medido: el trackingCode se inyecta recién al hidratar, ~1,7–2,5 s; la isla corre en
    el parseo). Se dejan en el JSON para que el COMPILADOR no los rellene con otra cosa.
Para pegarlo en un pageData: fiel/runtime/insertar.py (función insertar(pd, runtime)).
Pruebas (K12): FIEL_RT_DIR=<scratch> arma en otra carpeta; FIEL_ISLA=<archivo> usa una isla candidata en vez de isla.js.
v5: si existe fiel/runtime/fase-<pagina>.json (fase.py), va en los datos como `fase` (I10/I15).

Qué viaja, sin reescribir efectos:
  · scripts inline del <head> (html.js, precios) → corren en la isla durante el parseo (como en la fuente).
  · importmap (Kit: three.js de unpkg) → se agrega al <head> en la isla.
  · scripts de la fuente en el ORDEN DE EJECUCIÓN del navegador: clásicos del body en orden, después defer + module en
    orden de documento. Los locales van como texto; los de CDN (gsap/ScrollTrigger) por src, en orden.
  · Adaptación única (de ruta, no de efecto): los clásicos se envuelven en (function(location){…}) con un location que
    tiene el pathname de la fuente, para que detalles.js/hilo.js/ronda8.js elijan la misma configuración por página y
    resuelvan rutas relativas; la isla traduce esas rutas a la biblioteca de GHL (activos.json + MANIFIESTO.json).
"""
import json, re, sys, hashlib, os
from pathlib import Path

AQUI = Path(__file__).resolve().parent
P = AQUI.parents[1]                  # raíz de trabajo (tools/fiel)
import sys as _s; _s.path.insert(0, str(Path(__file__).resolve().parents[2] / 'comun')); import caso as CASO  # noqa: E402  datos del caso (paginas.json / FIEL_*), ver comun/caso.py
SITIO = CASO.SITIO
PAGINAS = CASO.ARCHIVOS   # nombre: archivo fuente, de paginas.json


def mapa_activos():
    m = {}
    for f in (P / 'activos.json', P / 'fiel/activos/MANIFIESTO.json'):
        if not f.exists():
            continue
        for k, v in json.loads(f.read_text(encoding='utf-8')).items():
            if k.startswith('_'):
                continue
            u = v.get('url') if isinstance(v, dict) else v
            if isinstance(u, str) and 'leadconnectorhq' in u:
                m[k] = u
    return m


ENVOLTURA = "(function(location){\n%s\n}).call(window, window.__FIEL && window.__FIEL.loc);"


def scripts_de(html, ruta):
    head_end = html.find('</head>')
    head_inline, cuerpo, diferidos, importmap = [], [], [], None
    for m in re.finditer(r'<script([^>]*)>(.*?)</script>', html, re.S):
        a, code = m.group(1), m.group(2)
        if 'ld+json' in a:
            continue
        if 'importmap' in a:
            importmap = code.strip(); continue
        src = re.search(r'src="([^"]+)"', a)
        modulo = 'module' in a
        diferido = 'defer' in a or modulo
        if src:
            u = src.group(1)
            if u.startswith('http'):
                it = {'nombre': u.split('/')[-1], 'src': u}
            else:
                f = (ruta.parent / u).resolve()
                c = f.read_text(encoding='utf-8')
                it = {'nombre': str(f.relative_to(SITIO)).replace('\\', '/'), 'code': c if modulo else ENVOLTURA % c, 'module': modulo,
                      'sha256': hashlib.sha256(c.encode('utf-8')).hexdigest()[:16]}
        else:
            it = {'nombre': 'inline@%d' % m.start(), 'code': code if modulo else ENVOLTURA % code, 'module': modulo,
                  'sha256': hashlib.sha256(code.encode('utf-8')).hexdigest()[:16]}
        if m.start() < head_end and not src and not modulo and not diferido:
            head_inline.append(it['code'])
        elif diferido:
            diferidos.append(it)
        else:
            cuerpo.append(it)
    return head_inline, cuerpo + diferidos, importmap


def armar(nombre):
    rel = PAGINAS[nombre]
    ruta = SITIO / rel
    html = ruta.read_text(encoding='utf-8')
    head_inline, scripts, importmap = scripts_de(html, ruta)
    mapa = mapa_activos()
    cuerpo = html[html.find('<body'):]
    ids = re.findall(r'<(?:section|header|footer|nav|div)\b[^>]*\bid="([^"]+)"', cuerpo)
    tops = set(re.findall(r'<(?:section|header|footer)\b[^>]*\bid="([^"]+)"', cuerpo))
    def atrs(tag):
        m = re.search(r'<' + tag + r'\b([^>]*)>', html)
        return dict(re.findall(r'([\w:-]+)="([^"]*)"', m.group(1))) if m else {}
    raiz = {'html': {k: v for k, v in atrs('html').items() if k not in ('lang',)}, 'body': atrs('body')}
    datos = {'pagina': nombre, 'pathname': '/' + rel, 'raiz': raiz, 'headInline': head_inline, 'importmap': importmap, 'idsSeccion': sorted(tops),
             'scripts': scripts, 'mapa': mapa, 'quietoMs': 250, 'maxEsperaMs': 6000}
    # v5 (I10/I15): decimal del borde de abajo de cada bloque en la fuente, por ancho exacto (lo mide fase.py; si falta,
    # la isla no ajusta la fase). Solo [clase, n, decimal] por bloque: pocos bytes.
    ff = AQUI / f'fase-{nombre}.json'
    if ff.exists():
        datos['fase'] = json.loads(ff.read_text(encoding='utf-8'))['anchos']
    j = json.dumps(datos, ensure_ascii=False).replace('<', '\\u003c')
    isla_js = Path(os.environ.get('FIEL_ISLA') or (AQUI / 'isla.js')).read_text(encoding='utf-8')   # FIEL_ISLA: isla candidata (pruebas)
    assert '</script' not in isla_js.lower()
    isla = f'<script type="application/json" id="fiel-rt-datos">{j}</script>\n<script data-fiel-isla="1">\n{isla_js}\n</script>'
    out = {'pagina': nombre, 'fuente': rel, 'isla': isla, 'headerCode': '', 'footerCode': '', 'bytes': len(isla.encode('utf-8')),
           'scripts': [{k: v for k, v in s.items() if k != 'code'} for s in scripts],
           'notas': 'Isla = primer elemento de la primera columna de la primera sección, visible en desktop/tablet/mobile. '
                    'Las clases de la fuente (customClass) y C3/C4 (fd--/fid--/fs--) son las que el runtime necesita.'}
    destino = Path(os.environ.get('FIEL_RT_DIR') or AQUI)   # pruebas de MOVIMIENTO: a su scratch (K12), no al compartido
    destino.mkdir(parents=True, exist_ok=True)
    (destino / f'runtime-{nombre}.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    return out


if __name__ == '__main__':
    pags = list(PAGINAS) if sys.argv[1:] == ['todas'] else sys.argv[1:]
    for n in pags:
        o = armar(n)
        print(n, o['bytes'], 'bytes', ' → '.join(s['nombre'].split('/')[-1] for s in o['scripts']))
