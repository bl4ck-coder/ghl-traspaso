"""COORDINADOR ruta FIEL · junta lo nuevo de un ciclo (solo lectura).
uso: PYTHONUTF8=1 python ciclo.py   -> imprime resumen y guarda offsets en _offsets.json
"""
import json, os, re, time, glob
from pathlib import Path

P = Path(__file__).resolve().parents[2]          # raíz de trabajo (tools/fiel)
F = P / 'fiel'
C = F / 'coordinacion'
LIVE = Path(os.environ.get('HERMES_DELEG_LIVE') or Path.home() / 'AppData/Local/hermes/cache/delegation/live')
import sys; import sys as _s; _s.path.insert(0, str(Path(__file__).resolve().parents[2] / 'comun')); import caso as CASO  # noqa: E402  datos del caso (paginas.json / FIEL_*), ver comun/caso.py
OFF = C / '_offsets.json'
off = json.loads(OFF.read_text(encoding='utf-8')) if OFF.exists() else {}

# ronda 5 (29/11 19:11): un deleg por rol, cada uno con task-0.log (ids en fiel/r5/ROLES.md)
# id de delegación -> rol, uno por rol de la ronda (fiel/coordinacion/roles.json, fuera del repo)
DELEGS = json.loads((C / 'roles.json').read_text(encoding='utf-8')) if (C / 'roles.json').exists() else {}
CARP = {'COMPILADOR': 'compilar', 'LIENZO': 'lienzo', 'MOVIMIENTO': 'movimiento', 'VERIFICADOR': 'verificar',
        'INVESTIGACION': 'investigacion', 'SKILL-REPO': 'skill-repo'}
ALARMAS = [
    (r'\b429\b|rate.?limit|Too Many Requests', 'CUOTA'),
    (r'addRow|1 Columna|gui__builder-card', 'CLICS-ARMADO'),
    (r'publish|publicar\b|/publish', 'PUBLICAR?'),
    *[(rf'{x}.*guardar|guardar.*{x}', 'PROTEGIDA') for x in CASO.PROTEGIDAS],
    (r'json/close', 'CIERRA-PESTANA'),
    (r'Traceback|Error:|ERROR|FALLA|failed', 'ERROR'),
    (r'status=completed|status=failed|end status', 'FIN-AGENTE'),
    (r'!important', 'IMPORTANT'),
    (r'vercel\.app', 'HOST-VIEJO'),
]


def nuevo(path, key, maxc=4000):
    p = Path(path)
    if not p.exists():
        return ''
    b = p.read_bytes()
    o = off.get(key, 0)
    if o > len(b):
        o = 0
    off[key] = len(b)
    t = b[o:].decode('utf-8', 'replace')
    return t if len(t) <= maxc else t[:maxc // 2] + '\n…[cortado]…\n' + t[-maxc // 2:]


print('== ciclo', time.strftime('%d/%m %H:%M:%S'))
# transcripts
for dn, rol in DELEGS.items():
    d = LIVE / dn
    if not d.exists():
        print(f'\n-- {rol} [{dn}] SIN CARPETA de transcript'); continue
    for log in sorted(d.glob('task-*.log')):
        st = log.stat()
        edad = int(time.time() - st.st_mtime)
        t = nuevo(log, f'{d.name}/{log.name}', 200000)
        alar = {}
        for rx, nom in ALARMAS:
            m = re.findall(rx, t)
            if m:
                alar[nom] = len(m)
        ult = [l for l in t.splitlines() if l.strip()][-3:]
        print(f'\n-- {rol} [{d.name}] {st.st_size//1024}KB, sin cambios hace {edad}s, alarmas={alar}')
        for l in ult:
            print('   ', l[:300])
        for l in t.splitlines():
            if re.search(r'\b429\b|usage limit|addRow|1 Columna|status=|iDLZU5VZ2|publish', l):
                print('   !', l[:300])

# archivos del canal
for nom in ['ESTADO.md', 'AVISOS.md', 'BITACORA.md', 'METODO.md', 'PARA-HERMES.md', 'fiel/CONTRATO.md',
            'fiel/CONTRATO-propuestas.md', 'fiel/r5/PARA-SKILL.md', 'LECCIONES.md']:
    t = nuevo(P / nom, nom, 5000)
    if t.strip():
        print(f'\n== nuevo en {nom}:\n{t}')
# checkpoints
for rol, c in CARP.items():
    cp = F / c / 'CHECKPOINT.md'
    fin = F / c / 'FIN.md'
    if cp.exists():
        t = nuevo(cp, f'cp-{c}', 2500)
        age = int(time.time() - cp.stat().st_mtime)
        print(f'\n== CHECKPOINT {rol} (hace {age}s){" [cambió]" if t else ""}:')
        if t:
            print(t)
    else:
        print(f'\n== CHECKPOINT {rol}: no existe')
    if fin.exists():
        print(f'   FIN.md de {rol} existe ({fin.stat().st_size} B)')
    files = [x for x in (F / c).rglob('*') if x.is_file()]
    print(f'   archivos en {c}/: {len(files)}; recientes:',
          [str(x.relative_to(F / c)) for x in sorted(files, key=lambda x: -x.stat().st_mtime)[:6]])
# mtimes clave
for sub in ['compilar/salida', 'runtime', 'lienzo']:
    d = F / sub
    fs = [x for x in d.rglob('*') if x.is_file()] if d.exists() else []
    if fs:
        x = max(fs, key=lambda x: x.stat().st_mtime)
        print(f'   mtime {sub}: {time.strftime("%H:%M", time.localtime(x.stat().st_mtime))} ({x.name}), {len(fs)} archivos')
    else:
        print(f'   {sub}: vacío/no existe')
# locks
print('\n== locks:')
for lk in (F / 'locks').glob('*'):
    age = int(time.time() - lk.stat().st_mtime)
    print('  ', lk.name, f'{age//60} min', lk.read_text(encoding='utf-8', errors='replace')[:200].replace('\n', ' | '),
          '  <-- VIEJO >20min' if age > 1200 else '')
# tablero del verificador
tb = F / 'verificar' / 'TABLERO.md'
if tb.exists():
    t = nuevo(tb, 'tablero-ver', 6000)
    print('\n== TABLERO verificador', '[cambió]' if t else '[igual]')
    if t:
        print(t)
OFF.write_text(json.dumps(off, indent=0), encoding='utf-8')
