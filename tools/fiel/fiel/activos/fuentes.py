"""ACTIVOS · ¿las fuentes locales de home/heroe/ dibujan igual que Google Fonts? Mide ancho de texto largo y diff 1:1.
Arma 2 páginas mínimas servidas desde 18915: una con @font-face local, otra con el <link> de Google Fonts, mismo texto,
pesos 400/500/600/700/800, tamaños 16/40/72. Compara getBoundingClientRect().width y pixeles (captura del bloque).
uso: uv run -q --with playwright --with pillow --with numpy python fuentes.py
"""
import json, io
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops
import numpy as np

import sys as _s; _s.path.insert(0, str(Path(__file__).resolve().parents[2] / 'comun')); import caso as CASO  # noqa: E402  datos del caso (paginas.json / FIEL_*), ver comun/caso.py
RAIZ = CASO.SITIO
OUT = CASO.SCRATCH / 'act' / 'fuentes'; OUT.mkdir(parents=True, exist_ok=True)
TXT = 'Cuidamos con sentido: acompañamiento profesional en casa, gestión de turnos y recetas, 0123456789 ¿Qué incluye? ¡Hablemos!'
GF = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500..800&family=Figtree:wght@400;500;600;700&display=swap">'
LOCAL = '<style>@font-face{font-family:"BG";src:url("http://127.0.0.1:18915/home/heroe/BricolageGrotesque-normal-400-800.woff2") format("woff2");font-weight:400 800}@font-face{font-family:"FT";src:url("http://127.0.0.1:18915/home/heroe/Figtree-var.ttf") format("truetype");font-weight:300 900}</style>'


def pagina(modo):
    fam = {'gf': ("'Bricolage Grotesque'", 'Figtree'), 'local': ("'BG'", "'FT'")}[modo]
    filas = []
    for f, pesos in ((fam[0], (500, 600, 700, 800)), (fam[1], (400, 500, 600, 700))):
        for w in pesos:
            for s in (16, 40, 72):
                filas.append(f'<p data-k="{"bric" if f == fam[0] else "fig"}-{w}-{s}" style="font-family:{f};font-weight:{w};font-size:{s}px;margin:0 0 8px;white-space:nowrap;display:inline-block">{TXT}</p><br>')
    return f'<!doctype html><meta charset=utf-8>{GF if modo == "gf" else LOCAL}<body style="margin:0;background:#fff;color:#000">{"".join(filas)}</body>'


res = {}
with sync_playwright() as pw:
    b = pw.chromium.launch(channel='msedge')
    for modo in ('gf', 'local'):
        pg = b.new_page(viewport={'width': 6000, 'height': 2000}, device_scale_factor=1)
        (Path(__file__).parent / f'_fuentes-{modo}.html').write_text(pagina(modo), encoding='utf-8')
        pg.goto(f'http://127.0.0.1:18915/pasaje-ghl/fiel/activos/_fuentes-{modo}.html', wait_until='load', timeout=90000); pg.evaluate('document.fonts.ready.then(()=>1)'); pg.wait_for_timeout(800)
        res[modo] = {'anchos': pg.evaluate("Object.fromEntries([...document.querySelectorAll('p')].map(p=>[p.dataset.k,+p.getBoundingClientRect().width.toFixed(2)]))"),
                     'cargadas': pg.evaluate("[...document.fonts].filter(f=>f.status=='loaded').map(f=>f.family+' '+f.weight).slice(0,30)")}
        pg.screenshot(path=str(OUT / f'{modo}.png'), full_page=True)
        pg.close()
    b.close()
a, l = Image.open(OUT / 'gf.png').convert('L'), Image.open(OUT / 'local.png').convert('L')
w, h = min(a.width, l.width), min(a.height, l.height)
d = np.asarray(ImageChops.difference(a.crop((0, 0, w, h)), l.crop((0, 0, w, h))))
filas = {k: {'gf': res['gf']['anchos'][k], 'local': res['local']['anchos'].get(k), 'dif_px': round(res['local']['anchos'].get(k, 0) - res['gf']['anchos'][k], 2)} for k in res['gf']['anchos']}
resumen = {'max_dif_px': max(abs(v['dif_px']) for v in filas.values()), 'pixeles_distintos_%': round(100 * (d > 40).mean(), 3),
           'filas': filas, 'cargadas': {m: res[m]['cargadas'] for m in res}}
(OUT / 'medicion.json').write_text(json.dumps(resumen, indent=1, ensure_ascii=False), encoding='utf-8')
print(json.dumps({k: resumen[k] for k in ('max_dif_px', 'pixeles_distintos_%')}))
for k, v in filas.items():
    if abs(v['dif_px']) > 0.5: print(k, v)
