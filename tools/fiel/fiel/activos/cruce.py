"""ACTIVOS · cruce por sha256 entre el inventario y lo ya subido a la Biblioteca de GHL.

Fuentes de URLs conocidas (todas solo lectura):
  pasaje-ghl/activos.json · verif-final/_subidas*.jsonl · retoma-paralela/iconos-recuperados.json ·
  fiel/activos/_subidas-fiel.jsonl (lo que sube este rol) · MANIFIESTO.json previo.
Cada URL candidata se descarga con curl (UA de navegador: urllib da 403) y se compara el sha256 con el local.
Estados: ok (bytes idénticos), distinta (hay URL pero no coincide ninguna), falta (sin URL).
uso: python cruce.py INVENTARIO.json [--manifiesto MANIFIESTO.json]
"""
import argparse, hashlib, json, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

AQUI = Path(__file__).resolve().parent
P = AQUI.parents[1]                      # raíz de trabajo (tools/fiel)
RX = re.compile(r'\.(webp|png|jpe?g|gif|svg|avif|ico|mp4|webm|mov|woff2?|ttf|otf)$', re.I)
CACHE = AQUI / '_sha_urls.json'


def norm(nombre):
    """pruba-x-2.webp / x (2).webp / x-1.webp -> x.webp"""
    n = nombre.rsplit('/', 1)[-1]
    n = re.sub(r'^pruba-', '', n)
    n = re.sub(r'\s*\(\d+\)(?=\.[^.]+$)', '', n)
    n = re.sub(r'-\d(?=\.[^.]+$)', '', n)
    return n.lower()


def urls_conocidas():
    out = {}  # nombre normalizado -> set(urls) ; ruta -> set(urls)
    por_ruta = {}
    a = json.loads((P / 'activos.json').read_text(encoding='utf-8'))
    for k, v in a.items():
        u = v.get('url') if isinstance(v, dict) else v
        if u and 'leadconnectorhq' in u:
            por_ruta.setdefault(k, set()).add(u)
    lineas = []
    for f in list((P / 'verif-final').glob('_subidas*.jsonl')) + [AQUI / '_subidas-fiel.jsonl']:
        if f.exists(): lineas += [l for l in f.read_text(encoding='utf-8').splitlines() if l.strip()]
    for l in lineas:
        try: d = json.loads(l)
        except Exception: continue
        for u in d.get('urls', []) + ([d['url']] if d.get('url') else []):
            out.setdefault(norm(u), set()).add(u)
    ir = P / 'retoma-paralela/iconos-recuperados.json'
    if ir.exists():
        d = json.loads(ir.read_text(encoding='utf-8'))
        it = d.items() if isinstance(d, dict) else [(x.get('ruta') or x.get('clave'), x) for x in d]
        for k, v in it:
            u = v.get('url') if isinstance(v, dict) else v
            if u: (por_ruta.setdefault(k, set()) if k else out.setdefault(norm(u), set())).add(u)
    for k, s in por_ruta.items():
        for u in s: out.setdefault(norm(u), set()).add(u)
    return por_ruta, out


def sha_url(u, cache):
    if u in cache: return cache[u]
    r = subprocess.run(['curl', '-sL', '--max-time', '60', '-A', 'Mozilla/5.0 (Windows NT 10.0) Chrome/120', u], capture_output=True)
    h = hashlib.sha256(r.stdout).hexdigest() if r.returncode == 0 and r.stdout else None
    cache[u] = h
    return h


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('inventario'); ap.add_argument('--salida', default=str(AQUI / 'CRUCE.json'))
    a = ap.parse_args()
    inv = json.loads(Path(a.inventario).read_text(encoding='utf-8'))
    por_ruta, por_nombre = urls_conocidas()
    cache = json.loads(CACHE.read_text(encoding='utf-8')) if CACHE.exists() else {}
    act = {k: v for k, v in inv.items() if not k.startswith('_') and RX.search(k)}
    cands = {k: sorted(por_ruta.get(k, set()) | por_nombre.get(norm(k), set())) for k in act}
    todas = sorted({u for s in cands.values() for u in s if u not in cache})
    with ThreadPoolExecutor(8) as ex:
        for u, h in zip(todas, ex.map(lambda u: sha_url(u, {}), todas)): cache[u] = h
    CACHE.write_text(json.dumps(cache, indent=0), encoding='utf-8')
    res = {}
    for k, v in act.items():
        if not v.get('existe'):
            res[k] = {'estado': 'no-existe-local', **v}; continue
        ok = [u for u in cands[k] if cache.get(u) == v['sha256']]
        # preferir la que ya usa activos.json, si coincide
        pref = [u for u in ok if u in por_ruta.get(k, set())]
        url = (pref or ok or [None])[0]
        res[k] = {'estado': 'ok' if url else ('distinta' if cands[k] else 'falta'), 'url': url,
                  'candidatas': cands[k], 'sha256': v['sha256'], 'bytes': v['bytes'], 'mime': v['mime'], 'usado_en': v['paginas']}
    Path(a.salida).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    c = {}
    for v in res.values(): c[v['estado']] = c.get(v['estado'], 0) + 1
    print(c)
    for k, v in res.items():
        if v['estado'] != 'ok': print(v['estado'], k, v.get('bytes'), v.get('candidatas'))


if __name__ == '__main__':
    main()
