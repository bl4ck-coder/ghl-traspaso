#!/usr/bin/env python3
"""Chequeo obligatorio antes de cada push al repo ghl-traspaso. Sale 0 solo si TODO pasa.

  python tools/chequear_repo.py [--raiz .] [--ids ARCHIVO ...] [--diff REF]

(a) secretos y datos personales: tokens (JWT `eyJ…`, `Bearer …`, `pit-…`, `sk-…`), cookies, mails, teléfonos,
    rutas personales (C:/Users/…, /c/Users/…, /home/…), ids con forma de GHL (20 caracteres con mayúscula,
    minúscula y dígito) y, con --ids, los ids reales que listen esos archivos (se leen de tu disco; no se suben).
    Con --diff REF mira solo los archivos que cambian contra REF; sin --diff, todo el árbol.
(b) `python -m py_compile` de cada .py, `node --check` de cada .js/.cjs (los ESM como .mjs), `bash -n` de cada .sh.
(c) cada ruta que nombran SKILL.md, README.md, references/**/*.md y tools/**/README.md (enlaces markdown y rutas
    entre comillas invertidas que empiezan con references/, scripts/, templates/ o tools/) existe en el repo.
(d) scripts/revisar_forma_ghl.py corre con --help y sobre un HTML de ejemplo.
"""
import argparse, importlib.util, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

SECRETOS = [
    ('jwt', r'eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}'),
    ('bearer', r'Bearer\s+(?!\$\{|<|TOKEN|token|\'|"|\+)[A-Za-z0-9._~+/-]{16,}'),
    ('pit', r'\bpit-[0-9a-f]{8}-[0-9a-f-]{8,}'),
    ('sk', r'\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}'),
    ('github', r'\bgh[pousr]_[A-Za-z0-9]{30,}'),
    ('cookie', r'(?i)\b(?:cookie|set-cookie)\s*[:=]\s*["\']?[A-Za-z0-9_.-]+=[^;\s"\']{12,}'),
    ('cookie', r'\b(?:__cf_bm|token-id|_ga|session|sid)=[A-Za-z0-9%._-]{16,}'),
    ('mail', r'[A-Za-z0-9._%+-]+@(?!example\.(?:com|org)\b|cliente\.com\b)[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b'),
    ('telefono', r'(?<![\w.:/-])\+\d{1,3}[\s.-]?\(?\d{1,4}\)?[\s.-]?\d{3,4}[\s.-]?\d{3,4}(?![\w.-])'),
    ('telefono', r'wa\.me/\d{6,}|tel:\+?\d{7,}'),
    ('ruta-personal', r'(?i)[A-Z]:[\\/]+Users[\\/]+(?!<|USUARIO|usuario|you\b)[^\\/\s`\'"]+|/c/Users/[^/\s]+|(?<![\w.:/-])/home/(?!user\b)[a-z][^/\s]*/|ObsidianVaults|mirror-brain'),
    ('id-ghl', r'(?<![A-Za-z0-9_-])(?=[A-Za-z0-9]*\d)(?=[A-Za-z0-9]*[A-Z])(?=[A-Za-z0-9]*[a-z])[A-Za-z0-9]{20}(?![A-Za-z0-9_-])'),
]
BINARIOS = {'.png', '.jpg', '.jpeg', '.webp', '.gif', '.ico', '.pdf', '.zip', '.woff', '.woff2', '.mp4', '.webm'}
DOCS = ['SKILL.md', 'README.md']
RAICES = ('references/', 'scripts/', 'templates/', 'tools/', 'engine/', 'catalog/', 'tests/')
LEGADO_VETADO = [
    ('legacy-client', r'\bADICIO_PAGO\b|\bATOMOS_DEF\b|Bricolage Grotesque|<expediente local>|\bHermes\b|:9333\b'),
]


def archivos(raiz, diff=None):
    if diff:
        out = subprocess.run(['git', '-C', str(raiz), 'diff', '--name-only', '--diff-filter=ACMR', diff], capture_output=True, text=True, encoding='utf-8', errors='replace').stdout
        out += subprocess.run(['git', '-C', str(raiz), 'ls-files', '--others', '--exclude-standard'], capture_output=True, text=True, encoding='utf-8', errors='replace').stdout
    else:
        r = subprocess.run(['git', '-C', str(raiz), 'ls-files', '--cached', '--others', '--exclude-standard'], capture_output=True, text=True, encoding='utf-8', errors='replace')
        out = r.stdout if r.returncode == 0 else '\n'.join(str(p.relative_to(raiz)) for p in raiz.rglob('*') if p.is_file() and '.git' not in p.parts)
    vistos = []
    for ln in sorted(set(out.split('\n'))):
        ln = ln.strip()
        if ln and (raiz / ln).is_file():
            vistos.append(ln)
    return vistos


def chequear_secretos(raiz, lista, ids_reales):
    hall = []
    pats = [(n, re.compile(p)) for n, p in SECRETOS]
    for rel in lista:
        if Path(rel).suffix.lower() in BINARIOS or rel.endswith('chequear_repo.py'):
            continue
        t = (raiz / rel).read_text(encoding='utf-8', errors='replace')
        for i, ln in enumerate(t.split('\n'), 1):
            for n, p in pats:
                for m in p.finditer(ln):
                    hall.append(f'{rel}:{i}: {n}: {m.group(0)[:6]}…')
            for x in ids_reales:
                if x in ln or re.search(r'(?<![A-Za-z0-9])' + re.escape(x[:8]) + r'(?![A-Za-z0-9])', ln):   # también abreviado
                    hall.append(f'{rel}:{i}: id-real: {x[:4]}…')
    return hall


def bash_bin():
    """bash de git en Windows (el de System32 es WSL y no sirve para `bash -n`); en el resto, el del PATH."""
    if os.environ.get('BASH_BIN'): return os.environ['BASH_BIN']
    g = shutil.which('git')
    if os.name == 'nt' and g:
        for base in list(Path(g).resolve().parents)[:3]:
            for sub in ('usr/bin/bash.exe', 'bin/bash.exe'):
                if (base / sub).exists(): return str(base / sub)
    return shutil.which('bash') or 'bash'


def py_con_bs4():
    """python que tenga beautifulsoup4 (revisar_forma_ghl.py lo usa): este, o uno efímero con uv."""
    if importlib.util.find_spec('bs4'): return [sys.executable]
    if shutil.which('uv'): return ['uv', 'run', '-q', '--with', 'beautifulsoup4', 'python']
    return [sys.executable]


def chequear_sintaxis(raiz, lista):
    malos = []
    BASH = bash_bin()
    for rel in lista:
        f = raiz / rel
        suf = f.suffix
        if suf == '.py':
            with tempfile.TemporaryDirectory() as d:
                r = subprocess.run([sys.executable, '-c', 'import py_compile,sys; py_compile.compile(sys.argv[1], cfile=sys.argv[2], doraise=True)',
                                    str(f), os.path.join(d, 'x.pyc')], capture_output=True, text=True, encoding='utf-8', errors='replace')
        elif suf in ('.js', '.cjs', '.mjs'):
            src = f
            t = f.read_text(encoding='utf-8', errors='replace')
            tmp = None
            if suf == '.js' and re.search(r'^\s*(export|import)\s', t, re.M):   # ESM con extensión .js
                tmp = tempfile.NamedTemporaryFile('w', suffix='.mjs', delete=False, encoding='utf-8'); tmp.write(t); tmp.close(); src = Path(tmp.name)
            r = subprocess.run(['node', '--check', str(src)], capture_output=True, text=True, encoding='utf-8', errors='replace')
            if tmp: os.unlink(tmp.name)
        elif suf == '.sh':
            r = subprocess.run([BASH, '-n', str(f)], capture_output=True, text=True, encoding='utf-8', errors='replace')
        else:
            continue
        if r.returncode != 0:
            malos.append(f'{rel}: {(r.stderr or r.stdout).strip().splitlines()[-1:]}')
    return malos


def docs(raiz):
    ds = [raiz / d for d in DOCS if (raiz / d).exists()]
    ds += sorted((raiz / 'references').rglob('*.md')) if (raiz / 'references').exists() else []
    ds += sorted((raiz / 'tools').rglob('README.md')) if (raiz / 'tools').exists() else []
    return ds


def chequear_rutas(raiz):
    rotas, n = [], 0
    for d in docs(raiz):
        t = d.read_text(encoding='utf-8', errors='replace')
        cands = []
        for m in re.finditer(r'\]\(([^)\s]+)\)', t):                      # enlaces markdown
            u = m.group(1)
            if re.match(r'^[a-z]+:|^#|^mailto:', u): continue
            cands.append((u, d.parent))                                    # relativo al .md
        for m in re.finditer(r'`([^`\s]+)`', t):                           # rutas entre comillas invertidas
            u = m.group(1)
            if u.startswith(RAICES):
                cands.append((u, raiz))                                    # relativas a la raíz del repo
        for u, base in cands:
            u = u.split('#')[0].rstrip('.,;:')
            u = re.sub(r':\d+(-\d+)?$', '', u)
            if not u or any(c in u for c in '<>*{}$') or '…' in u: continue
            n += 1
            if not (base / u).exists():
                rotas.append(f'{d.relative_to(raiz)}: {u}')
    return rotas, n


def chequear_forma(raiz):
    s = raiz / 'scripts' / 'revisar_forma_ghl.py'
    if not s.exists():
        return ['falta scripts/revisar_forma_ghl.py']
    malos = []
    PY = py_con_bs4()
    r = subprocess.run(PY + [str(s), '--help'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0: malos.append(f'--help sale {r.returncode}: {r.stderr.strip()[-200:]}')
    html = ('<!doctype html><html lang="es"><head><title>Ejemplo</title><meta name="description" content="x"></head><body>'
            '<header><nav><a href="/">Inicio</a></nav></header><main><section class="s-hero"><h1>Título</h1><p>Texto.</p>'
            '<a class="btn" href="#contacto">Contacto</a></section></main><footer><p>Pie</p></footer></body></html>')
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / 'ejemplo.html'; f.write_text(html, encoding='utf-8')
        r = subprocess.run(PY + [str(s), str(f)], capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode not in (0, 1) or 'Traceback' in r.stderr:   # 1 = avisos de forma, sigue siendo una corrida válida
            malos.append(f'sobre HTML de ejemplo sale {r.returncode}: {r.stderr.strip()[-200:]}')
    return malos


def chequear_legado(raiz, lista):
    hall = []
    pats = [(n, re.compile(p)) for n, p in LEGADO_VETADO]
    for rel in lista:
        norm = rel.replace('\\', '/')
        if not (norm.startswith('engine/') or norm.startswith('catalog/')):
            continue
        t = (raiz / rel).read_text(encoding='utf-8', errors='replace')
        for i, ln in enumerate(t.split('\n'), 1):
            for n, p in pats:
                m = p.search(ln)
                if m:
                    hall.append(f'{rel}:{i}: {n}: {m.group(0)}')
    return hall


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--raiz', default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument('--ids', nargs='*', default=[], help='archivos locales de los que se leen ids reales a buscar')
    ap.add_argument('--diff', help='solo los archivos que cambian contra esta referencia de git (p. ej. origin/main)')
    a = ap.parse_args()
    raiz = Path(a.raiz).resolve()
    pat_id = re.compile(SECRETOS[-1][1])
    ids_reales = set()
    for f in a.ids:
        ids_reales |= set(pat_id.findall(Path(f).read_text(encoding='utf-8', errors='replace')))
    lista = archivos(raiz, a.diff)
    todos = archivos(raiz)
    res = {
        'a secretos y datos personales': chequear_secretos(raiz, lista, ids_reales),
        'b sintaxis (py_compile, node --check, bash -n)': chequear_sintaxis(raiz, todos),
    }
    rotas, n = chequear_rutas(raiz)
    res['c rutas nombradas en la documentación'] = rotas
    res['d scripts/revisar_forma_ghl.py'] = chequear_forma(raiz)
    res['e cero hardcodes legados en engine/ y catalog/'] = chequear_legado(raiz, todos)
    ok = True
    print(f'raíz {raiz} · {len(lista)} archivos escaneados (a) · {len(todos)} en el árbol · {n} rutas citadas · {len(ids_reales)} ids reales de --ids')
    for k, v in res.items():
        print(f'[{"OK" if not v else "FALLA"}] {k}: {len(v)} hallazgos')
        for x in v[:40]:
            print('   ', x)
        ok &= not v
    print('RESULTADO:', 'PASA' if ok else 'NO PASA')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
