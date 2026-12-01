"""VERIFICADOR · R5b (D23/H13) · P6-plano = el lienzo del editor igual a la PREVIEW EN REPOSO (solo se aflojan animaciones).
Compara fiel/verificar/rasgos.js medido en el lienzo (editor_rasgos.cjs → rasgos-editor.json) contra la preview real del
mismo pageId en reposo (reduced motion, recorrida entera y de vuelta arriba), a los mismos anchos que el lienzo.
uso: PYTHONUTF8=1 uv run -q --with playwright --with pillow python fiel/verificar/p6_plano.py <pageId> <dir con rasgos-editor.json>
Salida: <dir>/p6-plano.json y p6-plano.txt. Solo lectura sobre GHL.

Tolerancias (TOL_*) fijadas en la ronda 5 con verdad conocida (PRUEBA §15): ver constantes abajo.
"""
import json, re, sys, time
from pathlib import Path

import os
TOL_PX = float(os.environ.get('P6_TOL_PX', 2))  # caja de textos/imágenes/cards (x, y relativos a su sección; ancho y alto)
TOL_SEC = float(os.environ.get('P6_TOL_SEC', 2))       # alto de sección
TOL_FS = 0.5      # tamaño de letra (px)
TOL_COL = 3      # color por canal (0–255)
TOL_REC = 0.5       # recorte de imagen visible (% del ancho/alto natural)
TOL_SOMBRA = 0.5  # cada número de box-shadow (px)
TOL_APROX = float(os.environ.get('P6_TOL_APROX', 24))  # posición de un pseudo (caja estimada): solo para emparejar/fallar gruesos

AQUI = Path(__file__).parent
RASGOS = (AQUI / __import__('os').environ.get('RASGOS_JS', 'rasgos.js')).read_text(encoding='utf-8')
SCROLL = (AQUI / 'scroll.js').read_text(encoding='utf-8')
# t12 (V38): copia de ponerRaiz() de fiel/runtime/isla.js (solo lo estático de <html>/<body>, sin animaciones ni hidratación)
PONER_RAIZ = r'''window.__raiz_ok = false; try { const n = document.getElementById('fiel-rt-datos'); const D = n ? JSON.parse(n.textContent) : null;
 if (D && D.raiz) { window.__raiz_ok = true; for (const [tag, el] of [['html', document.documentElement], ['body', document.body]]) { if (!el) continue;
  for (const [k, v] of Object.entries(D.raiz[tag] || {})) { if (k === 'class') v.split(/\s+/).filter(Boolean).forEach(c => el.classList.add(c));
   else if (k === 'style') v.split(';').forEach(d => { const i = d.indexOf(':'); if (i > 0) el.style.setProperty(d.slice(0, i).trim(), d.slice(i + 1).trim()); });
   else if (el.getAttribute(k) === null) el.setAttribute(k, v); } } } } catch (e) { window.__raiz_ok = false; }
'''


def alto_ventana(w):
    return 844 if w < 500 else 950


def cruz_igual(a, b):
    """t16 (D28): mismo dibujo con otra técnica: un lado sin fondo pero con barras finas de color (::before/::after < 4 px,
    rasgos.js `barras`), el otro con un fondo hecho SOLO de linear-gradient(C, C) sólidos; iguales si los colores coinciden
    uno a uno (la cruz del ícono de la pregunta abierta: preview = <i> con dos barras, lienzo = pseudo con dos degradés)."""
    def solidas(x):
        capas, prof, cur = [], 0, ''  # partir por comas de nivel 0 (los degradés llevan rgb(...) adentro)
        for ch in (x or '') + ',':
            if ch == ',' and prof == 0: capas.append(cur.strip()); cur = ''; continue
            prof += (ch == '(') - (ch == ')'); cur += ch
        capas = [c for c in capas if c and c != 'none']
        out = []
        for c in capas:
            m = re.fullmatch(r'linear-gradient\((rgba?\([^)]*\)),\s*(rgba?\([^)]*\))\)', c)
            if not m or m.group(1) != m.group(2): return None
            out.append(m.group(1))
        return sorted(out) or None
    for x, y in ((a, b), (b, a)):
        if not sin_url(x.get('bgi')) and x.get('barras') and solidas(y.get('bgi')) == sorted(x['barras']): return True
    return False


def sin_url(s):
    """capas de fondo sin las url(): la foto se compara aparte como imagen; quedan los degradés (t9, L15a)."""
    capas = [c.strip() for c in re.split(r',\s*(?![^()]*\))', s or '') if c.strip() and c.strip() != 'none']
    return ', '.join(c for c in capas if not c.startswith('url('))


# t16 (D28): «preview con las preguntas abiertas». La opción D deja en el LIENZO las respuestas de las preguntas frecuentes
# ABIERTAS (diferencia aprobada); la preview en reposo las tiene cerradas. Se abre cada <details> de #section-preguntas antes de
# medir; lo que viene abajo baja igual en la preview abierta, así que ese corrimiento no cuenta como falla.
ABRIR = r'''(() => { let n = 0; document.querySelectorAll('#section-preguntas details').forEach(d => { if (!d.open) { d.open = true; n++; } }); return n; })()'''
SEC_FAQ = 'section-preguntas'


def medir_preview(pid, anchos, js=True, abiertas=False):
    from playwright.sync_api import sync_playwright
    out = {}
    with sync_playwright() as p:
        nav = p.chromium.launch(channel='msedge')
        for preset, w in anchos.items():
            # t9 (L15b): mismo alto de ventana que el vh del lienzo (lienzo.py: --fz-vh 9.5px; 8.44px si el lienzo < 500 px)
            c = nav.new_context(viewport={'width': int(round(w)), 'height': alto_ventana(w)}, device_scale_factor=1, reduced_motion='reduce', java_script_enabled=js)
            pg = c.new_page()
            pg.goto(f'https://sites.leadconnectorhq.com/preview/{pid}?c={int(time.time())}', wait_until='load', timeout=90000)
            pg.wait_for_timeout(3000)
            h = pg.evaluate('document.documentElement.scrollHeight')
            for y in range(0, h + 950, 700):
                pg.evaluate(f'window.scrollTo(0,{y})'); pg.wait_for_timeout(120)
            pg.evaluate('window.scrollTo(0,0)'); pg.wait_for_timeout(2500)
            if abiertas:
                n_ab = pg.evaluate(ABRIR); pg.wait_for_timeout(1500)
            if js:
                pg.evaluate(RASGOS + ';1'); out[preset] = pg.evaluate('window.__rasgos(document)')
                pg.evaluate(SCROLL + ';1'); out[preset]['scroll'] = pg.evaluate("window.__scroll(document.querySelector('#preview-container') || document.body)")
            else:  # sin JS de la página: igual que el lienzo del editor, que no corre JS; rasgos se evalúa por CDP aislado
                # t12 (V38): antes de medir, el mismo «arranque» estático que pone la isla (D.raiz: clases, style y atributos de
                # <html>/<body> de la fuente); sin eso las custom properties de body (--eq-tinte) faltan y un fondo estático
                # que el editor no dibuja pasaba por «animación quieta».
                out[preset] = pg.evaluate('(' + '() => {' + PONER_RAIZ + RASGOS + '; const r = window.__rasgos(document); r.arranque_aplicado = window.__raiz_ok; return r}' + ')()')
            out[preset]['alto_ventana'] = alto_ventana(w)
            if abiertas: out[preset]['abiertas'] = n_ab
            c.close()
        nav.close()
    return out


def rgba(s):
    n = [float(x) for x in re.findall(r'[\d.]+', s or '')]
    return (n + [1.0])[:4] if len(n) >= 3 else None


def col_ok(a, b):
    A, B = rgba(a), rgba(b)
    if A is None or B is None: return (a or '') == (b or '')
    return all(abs(A[k] - B[k]) <= TOL_COL for k in range(3)) and abs(A[3] - B[3]) <= 0.06


def sombra_ok(a, b):
    if bool(a) != bool(b): return False
    if not a: return True
    na = [float(x) for x in re.findall(r'-?[\d.]+(?=px)', a)]; nb = [float(x) for x in re.findall(r'-?[\d.]+(?=px)', b)]
    ca = re.findall(r'rgba?\([^)]*\)', a); cb = re.findall(r'rgba?\([^)]*\)', b)
    return len(na) == len(nb) and all(abs(x - y) <= TOL_SOMBRA for x, y in zip(na, nb)) and len(ca) == len(cb) and all(col_ok(x, y) for x, y in zip(ca, cb))


def emparejar(A, B, clave):
    """por (sección, clave) en orden de aparición; devuelve pares, faltan (en A no en B), sobran."""
    from collections import defaultdict
    cola = defaultdict(list)
    for j, x in enumerate(B): cola[(x['b'], clave(x))].append(j)
    pares, faltan = [], []
    # misma clave: pares por costo GLOBAL (centro + tamaño), del más barato al más caro (tanda 4, 30/11): el codicioso en orden
    # de aparición cruzaba nodos genéricos (rt/ps): un nodo de la preview se llevaba el del lienzo que era de otro.
    cen = lambda z: (z['box'][0] + z['box'][2] / 2, z['box'][1] + z['box'][3] / 2)
    grupos = defaultdict(list)
    for i, x in enumerate(A): grupos[(x['b'], clave(x))].append(i)
    for g, ii in grupos.items():
        q = cola.get(g, [])
        cand = []
        for i in ii:
            cx, cy = cen(A[i])
            for j in q:
                lejos = abs(cen(B[j])[0] - cx) + abs(cen(B[j])[1] - cy)
                if g[1] in ('rt', 'ps', 'data-svg') and lejos > 24 + 2 * TOL_APROX: continue
                cand.append((lejos + abs(B[j]['box'][2] - A[i]['box'][2]) + abs(B[j]['box'][3] - A[i]['box'][3]), i, j))
        ti, tj = set(), set()
        for _, i, j in sorted(cand):
            if i in ti or j in tj: continue
            ti.add(i); tj.add(j); pares.append((i, j))
        faltan += [i for i in ii if i not in ti]
    faltan.sort()
    usados = {j for _, j in pares}
    # segunda pasada por geometría (misma sección, centro a < 24 px y tamaño parecido): el editor cambia clases y etiquetas
    # (B→STRONG, A.cta→A) de lo que es el mismo nodo
    resto = []
    for i in faltan:
        a = A[i]['box']; cx, cy = a[0] + a[2] / 2, a[1] + a[3] / 2; mejor = None
        for j, y in enumerate(B):
            if j in usados or y['b'] != A[i]['b']: continue
            b = y['box']; d = abs(b[0] + b[2] / 2 - cx) + abs(b[1] + b[3] / 2 - cy)
            if d < (24 + 2 * TOL_APROX if (A[i].get('aprox') or y.get('aprox')) else 24) and abs(b[2] - a[2]) < max(12, a[2] * .15) and abs(b[3] - a[3]) < max(12, a[3] * .15) and (mejor is None or d < mejor[0]): mejor = (d, j)
        if mejor: pares.append((i, mejor[1])); usados.add(mejor[1])
        else: resto.append(i)
    return pares, resto, [j for j in range(len(B)) if j not in usados]


CHICAS = []  # (preset, dueño, texto): diferencias de lo editable aunque estén dentro de tolerancia (D25)


# ---- t12 (V38, L17): «estilo de arranque» = lo que la isla copia de <html>/<body> de la fuente al cargar (D.raiz: clases,
# style con custom properties, atributos). Es estático, no animación: la preview SIN JS no lo tiene, pero el editor tiene que
# tenerlo (D25). Una diferencia que solo «desaparece» contra la preview sin JS porque a esa preview le falta el arranque NO es
# «animación quieta»: es falla.
SITIO = Path(__file__).resolve().parents[3] / 'paginas'
ETQ_PAG = {'ten': 'tensiometro', 'ox': 'oximetro', 'te': 'termometro', 'rs': 'reloj-sos', 'gk': 'gracias-kit', 'gg': 'gracias-gestion',
           'gc': 'gracias-cuidadores', 'ga': 'gracias-adaptacion', 'g-kit': 'gracias-kit', 'g-gestion': 'gracias-gestion',
           'g-cuid': 'gracias-cuidadores', 'g-adapt': 'gracias-adaptacion', 'ki': 'kit', 'ho': 'home', 'ge': 'gestion',
           'ad': 'adaptacion', 'cu': 'cuidadores', 'so': 'sobre-adicio'}  # t14 (L19): ad/cu/so
PAGS = ('tensiometro', 'oximetro', 'termometro', 'reloj-sos', 'gracias-kit', 'gracias-gestion', 'gracias-cuidadores',
        'gracias-adaptacion', 'kit', 'home', 'gestion', 'adaptacion', 'cuidadores', 'sobre-adicio')


def pagina_de(d):
    """nombre de la página fuente: --pagina X, o una carpeta del camino con su nombre, o la etiqueta (ten-9, base-ten, mut-ten…)."""
    if '--pagina' in sys.argv: return sys.argv[sys.argv.index('--pagina') + 1]
    for part in reversed(Path(d).resolve().parts):
        if part in PAGS: return part
    for part in reversed(Path(d).resolve().parts):
        for pre in sorted(ETQ_PAG, key=len, reverse=True):
            if re.match(r'^(base-|mut-|mutscroll-)?' + re.escape(pre) + r'(-\d+[a-z0-9]*|\d*)?$', part): return ETQ_PAG[pre]
    return None


def capa_como_pseudo(c, EI, tol=2):
    """t14 (V40): una capa de fondo que el JS monta como DIV con background-image url(X) en la preview y que el lienzo dibuja
    como ::before/::after (A19) la sonda la ve como «card» de un lado e «imagen» (aprox) del otro. Es la misma capa si la img
    del lienzo es X, de la misma sección y con la misma caja (±tol px)."""
    m = re.search(r'url\(["\']?([^"\')]+)', c.get('bgi') or '')
    if not m: return False
    x = m.group(1).rsplit('/', 1)[-1]
    return any(e.get('ps') and e['k'].rsplit('/', 1)[-1] == x and e['b'] == c['b']
               and max(abs(p - q) for p, q in zip(e['box'], c['box'])) <= tol for e in EI)


def fuente_de(pag):
    # t14 (L19): home es home/heroe/variante-a1.html (compilar.py), no paginas/index.html
    for f in (SITIO.parent / 'home' / 'heroe' / 'variante-a1.html' if pag == 'home' else None,
              SITIO / 'kit' / f'{pag}.html', SITIO / pag / 'index.html', SITIO / 'index.html' if pag == 'home' else None):
        if f and f.exists(): return f
    return None


def hex_rgb(v):
    v = v.strip()
    m = re.fullmatch(r'#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})', v)
    if m:
        h = m.group(1); h = ''.join(c * 2 for c in h) if len(h) == 3 else h
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.fullmatch(r'rgba?\(\s*(\d+)[ ,]+(\d+)[ ,]+(\d+).*\)', v)
    return tuple(int(x) for x in m.groups()) if m else None


def arranque(pag):
    """custom properties inline (color) de <html>/<body> de la fuente → {'--eq': (r,g,b), …} y sus clases."""
    f = fuente_de(pag) if pag else None
    if not f: return {'pagina': pag, 'fuente': None, 'vars': {}, 'clases': []}
    h = f.read_text(encoding='utf-8')
    vars_, clases = {}, []
    for tag in ('html', 'body'):
        m = re.search(r'<' + tag + r'\b([^>]*)>', h, re.I)
        if not m: continue
        st = re.search(r'\bstyle="([^"]*)"', m.group(1)); cl = re.search(r'\bclass="([^"]*)"', m.group(1))
        if cl: clases += cl.group(1).split()
        for decl in (st.group(1).split(';') if st else []):
            if ':' in decl:
                k, v = decl.split(':', 1)
                if k.strip().startswith('--') and hex_rgb(v): vars_[k.strip()] = hex_rgb(v)
    return {'pagina': pag, 'fuente': str(f), 'vars': vars_, 'clases': clases}


def usa_arranque(v, ARR):
    """¿el valor medido trae un color que viene de una custom property del arranque?"""
    if not v or not ARR['vars']: return False
    tri = {tuple(int(x) for x in m) for m in re.findall(r'rgba?\((\d+), (\d+), (\d+)', v)}
    return any(c in tri for c in ARR['vars'].values())


def con_arranque(P, S, ARR):
    """preview SIN JS + estilo de arranque, reconstruida offline: donde la preview CON JS tiene un valor que usa un color del
    arranque y la sin JS no, se copia el de la preview (la regla es estática; el editor la tiene que dibujar). Las cards que
    la sin JS ni lista (sin decoración) y que la preview decora con el arranque se agregan. Devuelve (S', n.º de cambios)."""
    if not ARR['vars']: return S, 0
    import copy
    S2 = copy.deepcopy(S); n = 0
    for pr in S2:
        if pr not in P or not isinstance(P[pr], dict) or 'secciones' not in P[pr]: continue
        A, B = P[pr], S2[pr]
        sb = {x['id']: x for x in B['secciones']}
        for x in A['secciones']:
            y = sb.get(x['id'])
            if not y: continue
            for f in ('bg', 'bgi'):
                if usa_arranque(x.get(f), ARR) and not usa_arranque(y.get(f), ARR): y[f] = x[f]; n += 1
        for L, campos, clave in (('textos', ('col',), lambda z: z['k']), ('cards', ('bg', 'bgi', 'borde', 'sombra'), lambda z: 'rt' if z['k'] in ('rt', 'ps') else z['k'])):
            pares, faltan, _ = emparejar(A[L], B[L], clave)
            for i, j in pares:
                for f in campos:
                    if usa_arranque(A[L][i].get(f), ARR) and not usa_arranque(B[L][j].get(f), ARR): B[L][j][f] = A[L][i][f]; n += 1
            if L == 'cards':
                for i in faltan:
                    if any(usa_arranque(A[L][i].get(f), ARR) for f in campos): B[L].append(dict(A[L][i])); n += 1
    return S2, n


def chica(preset, duenio, txt):
    CHICAS.append(f'{preset}: [{duenio}] {txt}')


def caja_q(preset, a, b, quien):
    """caja de imagen/card. Si un lado es un pseudo (aprox: posición estimada, getBoundingClientRect no existe para pseudos),
    el tamaño se juzga igual de estricto y la posición solo falla si se corre > TOL_APROX; si no, va a «dentro de tolerancia»."""
    d = caja_d(a['box'], b['box'])
    if a.get('aprox') or b.get('aprox'):
        q = []
        # tamaño: estricto si los dos lados son caja real o los dos pseudos con tamaño medible; si uno es pseudo (TipTap
        # redibujó la img como ::before/::after) la caja del pseudo es la del dibujo, no la de la img → tolerancia TOL_APROX
        tol_t = TOL_PX if bool(a.get('aprox')) == bool(b.get('aprox')) else TOL_APROX
        if max(abs(d[2]), abs(d[3])) > tol_t: q.append(f'tamaño Δ{d[2:]}')
        elif max(abs(d[2]), abs(d[3])) > TOL_PX: chica(preset, 'LIENZO', f'{quien} tamaño Δ{d[2:]} (img redibujada como pseudo)')
        if max(abs(d[0]), abs(d[1])) > TOL_APROX: q.append(f'posición Δ{d[:2]} (pseudo, aprox)')
        elif max(abs(d[0]), abs(d[1])) > TOL_PX: chica(preset, 'LIENZO', f'{quien} posición Δ{d[:2]} (pseudo: posición aproximada)')
        return q
    if max(abs(x) for x in d) > TOL_PX: return [f'caja Δ{d}']
    if max(abs(x) for x in d) >= 0.5: chica(preset, 'LIENZO', f'{quien} caja Δ{d}')
    return []


def caja_d(a, b):
    return [round(b[k] - a[k], 1) for k in range(4)]


def K(preset, fam, L, i):
    """clave estable de un elemento: (ancho, familia, sección, clave, n.º de aparición de esa clave en la sección)."""
    x = L[i]; n = sum(1 for y in L[:i] if y['b'] == x['b'] and y['k'] == x['k'])
    return (preset, fam, x['b'], x['k'], n)


def KE(preset, fam, j):
    """t9 (L15c): clave por el nodo del LIENZO (índice j en la lista del editor, la misma contra las dos previews). Antes la
    clave era el n.º de aparición del texto en la PREVIEW, y el JS de la fuente que reescribe un texto (pie del paso a paso =
    h3 del paso activo) corría los números: la «falta» de una preview chocaba con la «caja» de otro nodo en la otra."""
    return (preset, fam, 'E', j)


def KF(preset, fam, L, faltan, i):
    """clave de una «falta» (nodo de la preview sin pareja): m-ésima falta del mismo texto/clave en la sección. Es real solo
    si contra la otra preview también faltan por lo menos m+1 (por cantidad, no por posición)."""
    x = L[i]; m = sum(1 for z in faltan if z < i and L[z]['b'] == x['b'] and L[z]['k'] == x['k'])
    return (preset, fam, 'falta', x['b'], x['k'], m)


# ---- t19 (L23): texto PARTIDO por TipTap. La fuente tiene un texto en un solo nodo (o un nodo con hijos, ej. <span><b>20+</b>
# años…</span>) y el lienzo lo trae en 2+ nodos hermanos (<u>20+</u><u> años…</u>). Sin esto la vara daba «texto falta» +
# «texto de más» aunque el texto quedara en su lugar. Regla: un texto de la preview sin pareja cuyo texto (sin espacios) es
# la concatenación de 2+ textos CONTIGUOS del lienzo en la misma sección, donde los pedazos que ya tienen pareja son hijos
# suyos (su texto está dentro del de este) y los que no tienen pareja son los que llevan su texto propio. Se compara la caja
# de esos pedazos sin pareja (unidos) contra la caja de la preview, que rasgos.js mide sobre los nodos de texto PROPIOS
# (sin hijos): así un pedazo corrido sigue fallando. P6_PARTIDOS=0 apaga la regla (para comparar).
def _se(t): return re.sub(r'\s+', '', t)


def partidos_tiptap(PT, ET, pares, faltan, sobran):
    if os.environ.get('P6_PARTIDOS') == '0': return [], faltan, sobran
    par_e = {j: i for i, j in pares}
    libres = set(sobran); out, quedan = [], []
    for i in faltan:
        a = PT[i]; ka = _se(a['k']); trunc = len(a['k']) >= 80; run = None
        for j0 in range(len(ET)):
            if ET[j0]['b'] != a['b']: continue
            acc, r = '', []
            for j in range(j0, len(ET)):
                if ET[j]['b'] != a['b']: break
                acc += _se(ET[j]['k']); r.append(j)
                if acc == ka or (trunc and acc.startswith(ka)):
                    if len(r) >= 2: run = r
                    break
                if not ka.startswith(acc): break
            if run: break
        if not run: quedan.append(i); continue
        nuevos = [j for j in run if j in libres]; otros = [j for j in run if j not in libres]
        if not nuevos or any(j not in par_e or _se(PT[par_e[j]]['k']) not in ka for j in otros): quedan.append(i); continue
        for j in nuevos: libres.discard(j)
        out.append((i, nuevos))
    return out, quedan, [j for j in sobran if j in libres]


def _comparar0(P, E, preset):
    """P = preview en reposo, E = lienzo del editor (mismo preset). Devuelve lista de fallas legibles."""
    fa = []
    w = E['ancho']
    if abs(P['ancho'] - w) > 2: fa.append(((preset, 'ancho'), f'{preset}: ancho preview {P["ancho"]} vs lienzo {w}'))
    ip = [s['id'] for s in P['secciones']]; ie = [s['id'] for s in E['secciones']]
    if ip != ie:
        fa.append(((preset, 'secs'), f'{preset}: secciones distintas u otro orden: preview {len(ip)}, lienzo {len(ie)}; faltan {[x for x in ip if x not in ie][:4]}, sobran {[x for x in ie if x not in ip][:4]}'))
    # mapear índice de sección por id
    mp = {s['id']: s['i'] for s in P['secciones']}; me = {s['id']: s['i'] for s in E['secciones']}
    e2p = {me[k]: mp[k] for k in me if k in mp}
    for s in E['secciones']:
        if s['id'] not in mp: continue
        sp = P['secciones'][mp[s['id']]]
        dh = s['box'][3] - sp['box'][3]
        # D1: sección con widget conectado (calendario/formulario de GHL): en la preview es el widget real, en el lienzo un
        # placeholder de otro alto → su alto no se juzga (va a «dentro de tolerancia»), igual que P1/P2 recortan esa fila
        if any(('appointment_widgets' in c['k'] or 'c-form' in c['k'] or 'form-builder' in c['k']) and c['b'] == mp[s['id']] for c in P['cards']):
            if abs(dh) >= 0.5: chica(preset, 'D1', f'sección {s["id"]} (widget conectado) alto Δ{round(dh, 1)}')
        elif s['box'][3] < 8: fa.append(((preset, 'sec', s['id'], 'alto'), f'{preset}: sección {s["id"]} COLAPSADA en el lienzo (alto {s["box"][3]})'))
        elif abs(dh) > TOL_SEC: fa.append(((preset, 'sec', s['id'], 'alto'), f'{preset}: sección {s["id"]} alto {s["box"][3]} vs preview {sp["box"][3]} (Δ{round(dh, 1)})'))
        elif abs(dh) >= 0.5: chica(preset, 'LIENZO', f'sección {s["id"]} alto Δ{round(dh, 1)}')
        if not col_ok(s['bg'], sp['bg']): fa.append(((preset, 'sec', s['id'], 'bg'), f'{preset}: sección {s["id"]} fondo {s["bg"]} vs {sp["bg"]}'))
        if s['bgi'] != sp['bgi']: fa.append(((preset, 'sec', s['id'], 'bgi'), f'{preset}: sección {s["id"]} imagen de fondo distinta'))
    # reindexar sección del lienzo a la de la preview
    def rb(L): return [dict(x, b=e2p.get(x['b'], -1 - x['b'])) for x in L]
    ET, EI, EC = rb(E['textos']), rb(E['imgs']), rb(E['cards'])
    sid = lambda b: P['secciones'][b]['id'] if 0 <= b < len(P['secciones']) else f'?{b}'
    # textos
    pares, faltan, sobran = emparejar(P['textos'], ET, lambda x: x['k'])
    partidos, faltan, sobran = partidos_tiptap(P['textos'], ET, pares, faltan, sobran)
    for i, js in partidos:
        a = P['textos'][i]; xs = [ET[j]['box'] for j in js]
        u = [min(x[0] for x in xs), min(x[1] for x in xs)]; u += [max(x[0] + x[2] for x in xs) - u[0], max(x[1] + x[3] for x in xs) - u[1]]
        b = dict(ET[js[0]], box=[round(v, 1) for v in u]); q = []
        d = caja_d(a['box'], b['box'])
        if max(abs(x) for x in d) > TOL_PX: q.append(f'caja Δ{d}')
        if len(js) == 1 and a['lineas'] != b['lineas']: q.append(f'líneas {a["lineas"]}→{b["lineas"]}')
        for k in ('ff', 'fw', 'fst', 'tt'):
            if a[k] != b[k]: q.append(f'{k} {a[k]}→{b[k]}')
        if abs(a['fs'] - b['fs']) > TOL_FS: q.append(f'fs {a["fs"]}→{b["fs"]}')
        if not col_ok(a['col'], b['col']): q.append(f'color {a["col"]}→{b["col"]}')
        t = f'texto partido por TipTap ({sid(a["b"])}) «{a["k"][:40]}» = {len(js)} pedazo(s) propio(s)'
        if q: fa.append((KE(preset, 't', js[0]), f'{preset}: {t}: ' + ', '.join(q)))
        else: chica(preset, 'SONDA-partido', t + (f' caja Δ{d}' if max(abs(x) for x in d) >= 0.5 else ''))
    for i in faltan: fa.append((KF(preset, 't', P['textos'], faltan, i), f'{preset}: texto falta en el lienzo ({sid(P["textos"][i]["b"])}): «{P["textos"][i]["k"][:50]}»'))
    for j in sobran: fa.append((KE(preset, 't', j), f'{preset}: texto de más en el lienzo ({sid(ET[j]["b"])}): «{ET[j]["k"][:50]}»'))
    for i, j in pares:
        a, b = P['textos'][i], ET[j]; q = []
        d = caja_d(a['box'], b['box'])
        if max(abs(x) for x in d) > TOL_PX: q.append(f'caja Δ{d}')
        elif max(abs(x) for x in d) >= 0.5: chica(preset, 'LIENZO', f'texto ({sid(a["b"])}) «{a["k"][:40]}» caja Δ{d}')
        if a['lineas'] != b['lineas']: q.append(f'líneas {a["lineas"]}→{b["lineas"]}')
        for k in ('ff', 'fw', 'fst', 'tt'):
            if a[k] != b[k]: q.append(f'{k} {a[k]}→{b[k]}')
        if abs(a['fs'] - b['fs']) > TOL_FS: q.append(f'fs {a["fs"]}→{b["fs"]}')
        if not col_ok(a['col'], b['col']): q.append(f'color {a["col"]}→{b["col"]}')
        if q: fa.append((KE(preset, 't', j), f'{preset}: texto ({sid(a["b"])}) «{a["k"][:40]}»: ' + ', '.join(q)))
    # imágenes
    pares, faltan, sobran = emparejar(P['imgs'], EI, lambda x: x['k'])
    # tanda 4 (30/11): un PSEUDO (::before/::after, aprox) no tiene caja medible ni nodo editable: que «falte» o «sobre» o que
    # su tamaño estimado no coincida es de la SONDA (GHL/TipTap redibuja imgs como pseudos y viceversa), no del lienzo. Va a
    # «dentro de tolerancia» con [SONDA-pseudo]; lo editable (nodo real) sigue fallando igual.
    for i in faltan:
        t = f'imagen falta en el lienzo ({sid(P["imgs"][i]["b"])}): {P["imgs"][i]["k"][:60]}'
        if P['imgs'][i].get('aprox'): chica(preset, 'SONDA-pseudo', t)
        else: fa.append((KF(preset, 'i', P['imgs'], faltan, i), f'{preset}: ' + t))
    for j in sobran:
        t = f'imagen de más en el lienzo ({sid(EI[j]["b"])}): {EI[j]["k"][:60]}'
        if EI[j].get('aprox'): chica(preset, 'SONDA-pseudo', t)
        else: fa.append((KE(preset, 'i', j), f'{preset}: ' + t))
    for i, j in pares:
        a, b = P['imgs'][i], EI[j]
        q = caja_q(preset, a, b, f'imagen ({sid(a["b"])}) {a["k"]}')
        if a.get('aprox') or b.get('aprox'):
            if q: chica(preset, 'SONDA-pseudo', f'imagen ({sid(a["b"])}) {a["k"][:60]}: ' + ', '.join(q))
            continue
        if a['fit'] != b['fit']: q.append(f'object-fit {a["fit"]}→{b["fit"]}')
        if max(abs(a['recorte'][k] - b['recorte'][k]) for k in (0, 1)) > TOL_REC: q.append(f'recorte {a["recorte"]}→{b["recorte"]}')
        if a['pos'] != b['pos'] and a['fit'] == 'cover' and min(a['recorte']) < 99.5: q.append(f'object-position {a["pos"]}→{b["pos"]}')
        if a['radio'] != b['radio']: q.append(f'radio {a["radio"]}→{b["radio"]}')
        if q: fa.append((KE(preset, 'i', j), f'{preset}: imagen ({sid(a["b"])}) {a["k"]}: ' + ', '.join(q)))
    # cards
    pares, faltan, sobran = emparejar(P['cards'], EC, lambda x: 'rt' if x['k'] in ('rt', 'ps') else x['k'])
    for i in faltan:
        t = f'card falta en el lienzo o perdió su decoración ({sid(P["cards"][i]["b"])}): {P["cards"][i]["k"]}'
        if P['cards'][i].get('aprox'): chica(preset, 'SONDA-pseudo', t)
        elif capa_como_pseudo(P['cards'][i], EI): chica(preset, 'SONDA-capa', t + ' = misma imagen y caja como ::before/::after en el lienzo')
        else: fa.append((KF(preset, 'c', P['cards'], faltan, i), f'{preset}: ' + t))
    for j in sobran:
        t = f'card de más en el lienzo ({sid(EC[j]["b"])}): {EC[j]["k"]}'
        if EC[j].get('aprox'): chica(preset, 'SONDA-pseudo', t)
        else: fa.append((KE(preset, 'c', j), f'{preset}: ' + t))
    for i, j in pares:
        a, b = P['cards'][i], EC[j]
        q = caja_q(preset, a, b, f'card ({sid(a["b"])}) {a["k"]}')
        if not col_ok(a['bg'], b['bg']): q.append(f'fondo {a["bg"]}→{b["bg"]}')
        if a.get('aprox') or b.get('aprox'):
            # t9 (L15a): un lado es pseudo (TipTap/LIENZO redibuja la caja como ::before con url(foto) + degradé): se comparan
            # solo los degradés; la foto ya se compara como imagen. Un pseudo medido con la sonda vieja (bgi sin leer) no se
            # puede juzgar: sigue fallando, marcado para re-medir.
            if sin_url(a['bgi']) != sin_url(b['bgi']) and not cruz_igual(a, b):
                vieja = any(x.get('aprox') and not x.get('bgiLeida') for x in (a, b))
                q.append('imagen de fondo distinta' + (' (sonda vieja: fondo del pseudo sin leer, re-medir)' if vieja else ''))
        elif a['bgi'] != b['bgi']: q.append('imagen de fondo distinta')
        if a['borde'] != b['borde'] and not (a['borde'] and b['borde'] and a['borde'].split(' rgb')[0] == b['borde'].split(' rgb')[0] and col_ok('rgb' + a['borde'].split(' rgb', 1)[1], 'rgb' + b['borde'].split(' rgb', 1)[1])):
            q.append(f'borde {a["borde"]}→{b["borde"]}')
        if a['radio'] != b['radio']: q.append(f'radio {a["radio"]}→{b["radio"]}')
        if not sombra_ok(a['sombra'], b['sombra']): q.append(f'sombra «{a["sombra"][:50]}»→«{b["sombra"][:50]}»')
        if q: fa.append((KE(preset, 'c', j), f'{preset}: card ({sid(a["b"])}) {a["k"]}: ' + ', '.join(q)))
    # nada fuera del lienzo (más allá de lo que ya desborda la preview)
    np_, ne = _afuera(P), _afuera(E)
    if ne > np_: fa.append(((preset, 'afuera'), f'{preset}: {ne} elementos salen del lienzo (la preview: {np_})'))
    return fa


# t21 (L26): la cuenta «salen del lienzo» a nivel de módulo para que comparar() la rehaga sin la zona D29 del lienzo
def _afuera(X): return sum(1 for L in ('textos', 'imgs', 'cards') for x in X[L] if not x.get('aprox') and (x['box'][0] + X['secciones'][max(0, min(x['b'], len(X['secciones']) - 1))]['box'][0] < -2 or x['box'][0] + x['box'][2] + X['secciones'][max(0, min(x['b'], len(X['secciones']) - 1))]['box'][0] > X['ancho'] + 2)) if X['secciones'] else 0  # t6: cajas estimadas de pseudos (aprox) no cuentan (L14)


# ---- t19 (D29, Nacho 30/11 21:25): el formulario de pago de kit (form.pedido de section-comprar) puede verse distinto en el
# EDITOR (sus campos no se editan desde ahí). Diferencia aprobada SOLO para los nodos dentro de ese formulario: en cada lado
# (preview y lienzo) la zona es la card más grande de section-comprar que contiene el texto «1 · tus datos» (primer rótulo del
# formulario) y NO contiene el rótulo «precio» de la columna de al lado. Los textos/imágenes/cards cuyo origen cae adentro
# salen del juicio en los dos lados (van a «dentro de tolerancia» [D29] con la cuenta). El alto de section-comprar se perdona
# solo si su diferencia la explica la del formulario (±TOL_SEC). Todo lo demás de comprar se juzga igual. P6_D29=0 la apaga.
D29_SEC, D29_ANCLA, D29_FUERA = 'section-comprar', '1 · tus datos', 'precio'


def _dentro(c, x): return c[0] - 1 <= x[0] and c[1] - 1 <= x[1] and x[0] + x[2] <= c[0] + c[2] + 1 and x[1] + x[3] <= c[1] + c[3] + 1


def zona_d29(X):
    """→ (índice de sección, caja de la zona) o None"""
    si = [i for i, sc in enumerate(X['secciones']) if sc['id'] == D29_SEC]
    if not si: return None
    si = si[0]
    an = [t for t in X['textos'] if t['b'] == si and t['k'].startswith(D29_ANCLA)]
    fu = [t for t in X['textos'] if t['b'] == si and t['k'] == D29_FUERA]
    if not an: return None
    cs = [c for c in X['cards'] if c['b'] == si and not c.get('aprox') and _dentro(c['box'], an[0]['box'][:2] + [1, 1])
          and not any(_dentro(c['box'], t['box']) for t in fu)]
    if not cs: return None
    return si, max(cs, key=lambda c: c['box'][2] * c['box'][3])['box']


def _sacar(X, z):
    si, cz = z; n = 0; Y = dict(X)
    for L in ('textos', 'imgs', 'cards'):
        keep = [x for x in X[L] if not (x['b'] == si and _dentro(cz, x['box'][:2] + [1, 1]))]
        n += len(X[L]) - len(keep); Y[L] = keep
    return Y, n


def _comparar_d29(P, E, preset):
    zp, ze = (zona_d29(P), zona_d29(E)) if os.environ.get('P6_D29') != '0' else (None, None)
    if not (zp and ze): return _comparar0(P, E, preset)
    P2, np_ = _sacar(P, zp); E2, ne = _sacar(E, ze)
    # lo de fuera de section-comprar (y la cuenta de «salen del lienzo») sale de la corrida completa, sin tocar
    n0 = len(CHICAS); full = [x for x in _comparar0(P, E, preset) if D29_SEC not in x[1]]
    ch_full = [c for c in CHICAS[n0:] if D29_SEC not in c]; del CHICAS[n0:]
    n1 = len(CHICAS); cut = [x for x in _comparar0(P2, E2, preset) if D29_SEC in x[1]]
    ch_cut = [c for c in CHICAS[n1:] if D29_SEC in c]; del CHICAS[n1:]
    CHICAS.extend(ch_full + ch_cut); fa = full + cut
    # t21 (L26, D29.2): los nodos del LIENZO dentro de la zona D29 no cuentan en «salen del lienzo» (la preview se cuenta
    # entera, como siempre). Lo que sale fuera de la zona sigue fallando. P6_D29_AFUERA=0 vuelve a la cuenta completa.
    if os.environ.get('P6_D29_AFUERA') != '0':
        fa = [x for x in fa if x[0] != (preset, 'afuera')]
        a_p, a_e, a_e2 = _afuera(P), _afuera(E), _afuera(E2)
        if a_e2 > a_p: fa.append(((preset, 'afuera'), f'{preset}: {a_e2} elementos salen del lienzo (la preview: {a_p})'))
        if a_e != a_e2:
            chica(preset, 'D29', f'{a_e - a_e2} elemento(s) del formulario de pago de {D29_SEC} salen del lienzo '
                                 f'(diferencia aprobada; fuera de la zona salen {a_e2}, la preview {a_p})')
    dform = ze[1][3] - zp[1][3]
    out = []
    for k, t in fa:
        if isinstance(k, tuple) and k[1:4] == ('sec', D29_SEC, 'alto'):
            dh = E['secciones'][ze[0]]['box'][3] - P['secciones'][zp[0]]['box'][3]
            if abs(dh - dform) <= TOL_SEC:
                chica(preset, 'D29', f'sección {D29_SEC} alto Δ{round(dh, 1)} = lo que cambia el formulario de pago (Δ{round(dform, 1)})'); continue
        out.append((k, t))
    chica(preset, 'D29', f'formulario de pago de {D29_SEC} (diferencia aprobada en el editor): {np_} nodos en la preview, {ne} en el lienzo, '
                         f'caja {[round(v) for v in zp[1]]} → {[round(v) for v in ze[1]]}')
    return out


# ---- t23 (D30, HERMES 01/12 03:06, por analogía con D29; Nacho puede cambiarla): en HOME los formularios NATIVOS de GHL
# (elemento c-form: contacto y «suscribir» del blog) se configuran en el constructor de formularios de GHL, no desde la
# página. En el EDITOR son un iframe de alto fijo (150 px) y se juzgan como UNA caja: (a) el formulario está en el lienzo,
# (b) dentro de su columna (misma c-column que en la preview y adentro de su caja) y en la misma franja horizontal
# (x y ancho ±TOL_PX) que en la preview, (c) el alto de la sección ±TOL_SEC (2 px) como cualquier otra sección (ya no
# lo perdona D1). Lo de ADENTRO del formulario (campos, rótulos, botón, textos legales) sale del juicio en los dos lados y va
# a «dentro de tolerancia» como [GHL-form] diferencia aprobada. Lo de afuera se juzga normal. La PREVIEW no cambia: sus
# puertas P1–P8 siguen juzgando todo. Zona en la preview = clave «formularios» de rasgos.js (t23) o, en corridas viejas, la
# card form-builder--wrap más externa. Lienzo medido con rasgos viejo (sin «formularios») → no se puede ver (a)/(b): falla
# de SONDA «re-medir». P6_D30=0 la apaga (vuelve D1).
def zonas_d30(X):
    if X.get('formularios'):
        return [dict(f, fuente='c-form') for f in X['formularios']]
    ws = [c for c in X['cards'] if c['k'].startswith('DIV.form-builder--wrap') and not c.get('aprox')]
    ws = [c for c in ws if not any(o is not c and o['b'] == c['b'] and _dentro(o['box'], c['box']) and o['box'] != c['box'] for o in ws)]
    return [{'b': c['b'], 'box': c['box'], 'id': '', 'colId': '', 'col': None, 'fuente': 'form-builder--wrap'} for c in ws]


def _sacar_zonas(X, zs):
    Y = dict(X); n = 0
    for L in ('textos', 'imgs', 'cards'):
        keep = [x for x in X[L] if not any(x['b'] == z['b'] and _dentro(z['box'], x['box'][:2] + [1, 1]) for z in zs)]
        n += len(X[L]) - len(keep); Y[L] = keep
    return Y, n


def comparar(P, E, preset):
    if os.environ.get('P6_D30') == '0': return _comparar_d29(P, E, preset)
    zp = zonas_d30(P)
    if not zp: return _comparar_d29(P, E, preset)
    ze = E.get('formularios')
    P2, np_ = _sacar_zonas(P, zp)
    E2, ne = _sacar_zonas(E, ze) if ze else (E, 0)
    fa = _comparar_d29(P2, E2, preset)
    sp = {i: s['id'] for i, s in enumerate(P['secciones'])}
    se = {s['id']: i for i, s in enumerate(E['secciones'])}
    usados = set()
    for sid in sorted({sp.get(z['b']) for z in zp}, key=str):
        zs = sorted([z for z in zp if sp.get(z['b']) == sid], key=lambda z: (z['box'][1], z['box'][0]))
        if ze is None:
            fa.append(((preset, 'd30', sid, 'sonda'), f'{preset}: [VERIFICADOR] formulario nativo de {sid}: el lienzo se midió con rasgos.js '
                        f'viejo (sin «formularios»), no se puede ver si está ni en qué columna: re-medir el lienzo'))
            continue
        ei = se.get(sid)
        fe = sorted([f for f in ze if ei is not None and f['b'] == ei], key=lambda f: (f['box'][1], f['box'][0]))
        for n_, z in enumerate(zs):
            f = next((f for f in fe if z.get('id') and f.get('id') == z['id']), None) or (fe[n_] if n_ < len(fe) else None)
            if f is None:
                fa.append(((preset, 'd30', sid, n_, 'falta'), f'{preset}: [LIENZO] formulario nativo {n_ + 1} de {sid} falta en el lienzo')); continue
            usados.add(id(f)); q = []
            secb = E['secciones'][ei]['box']
            if f['box'][1] < -1 or f['box'][1] + f['box'][3] > secb[3] + 1 or f['box'][0] < -1 or f['box'][0] + f['box'][2] > secb[2] + 1:
                q.append(f'sale de su sección (caja {f["box"]})')
            if f.get('col') and not _dentro(f['col'], f['box']): q.append(f'sale de su columna ({f.get("colTipo")} {f["col"]})')
            if z.get('colId') and f.get('colId') != z['colId']: q.append(f'en otra columna ({f.get("colId")} vs {z["colId"]})')
            if True:  # el c-form (o su form-builder--wrap-full en corridas viejas) ocupa el ancho de su columna en los dos lados
                dx, dw = round(f['box'][0] - z['box'][0], 1), round(f['box'][2] - z['box'][2], 1)
                if max(abs(dx), abs(dw)) > TOL_PX: q.append(f'corrido de su columna Δx {dx} Δancho {dw}')
            if q: fa.append(((preset, 'd30', sid, n_, 'caja'), f'{preset}: [LIENZO] formulario nativo {n_ + 1} de {sid}: ' + ', '.join(q)))
    for f in (ze or []):
        if id(f) not in usados:
            sid = E['secciones'][f['b']]['id'] if 0 <= f['b'] < len(E['secciones']) else f'?{f["b"]}'
            fa.append(((preset, 'd30', sid, f.get('id'), 'demas'), f'{preset}: [LIENZO] formulario nativo de más en el lienzo ({sid}) {f.get("id")}'))
    for z in zp:
        chica(preset, 'D30', f'[GHL-form] formulario nativo de {sp.get(z["b"])} (diferencia aprobada en el editor, adentro no se juzga): '
                             f'caja preview {[round(v) for v in z["box"]]} ({z["fuente"]})')
    chica(preset, 'D30', f'[GHL-form] nodos adentro de los formularios: {np_} en la preview, {ne} en el lienzo (no se juzgan)')
    return fa


def main():
    pid, d = sys.argv[1], Path(sys.argv[2])
    E = json.loads((d / 'rasgos-editor.json').read_text(encoding='utf-8'))
    pv_f = d / 'rasgos-preview.json'
    if pv_f.exists() and '--remedir' not in sys.argv:
        P = json.loads(pv_f.read_text(encoding='utf-8'))
    else:
        P = medir_preview(pid, {k: E[k]['ancho'] for k in ('desktop', 'tablet', 'mobile') if k in E})
        pv_f.write_text(json.dumps(P, ensure_ascii=False, indent=1), encoding='utf-8')
    res = {'pageId': pid, 'mutacion': E.get('mutacion'), 'fallas': [], 'tol': {'px': TOL_PX, 'sec': TOL_SEC, 'fs': TOL_FS, 'col': TOL_COL, 'recorte': TOL_REC, 'sombra': TOL_SOMBRA}, 'cuentas': {}}
    sj_f = d / 'rasgos-preview-sinjs.json'
    if sj_f.exists() and '--remedir' not in sys.argv:
        S = json.loads(sj_f.read_text(encoding='utf-8'))
    else:
        S = medir_preview(pid, {k: E[k]['ancho'] for k in ('desktop', 'tablet', 'mobile') if k in E}, js=False)
        sj_f.write_text(json.dumps(S, ensure_ascii=False, indent=1), encoding='utf-8')
    # Regla (D23): el lienzo del editor no corre JS de la página (probado M11/EDITOR-ANIM). Una diferencia contra la preview en
    # reposo que DESAPARECE contra la preview sin JS es una animación/estado de JS que queda quieto en el editor: se tolera y se
    # lista como «animación quieta» (dueño MOVIMIENTO, D23: sumarla al editor si cumple a–e). Falla solo lo que difiere de las dos.
    res['quietas'] = []
    # t9 (L15b): la preview tiene que medirse con el mismo alto de ventana que el vh del lienzo; si la guardada no lo dice
    # (medida antes de t9 con 950 en todos los anchos) y el ancho es de teléfono, el juicio no vale para lo que usa vh.
    res['avisos'] = [f'{k}: preview {nm} medida con alto {X[k].get("alto_ventana", 950)} y el lienzo usa {alto_ventana(E[k]["ancho"])} '
                     f'(vh distinto): re-medir con --remedir' for nm, X in (('en reposo', P), ('sin JS', S)) for k in ('desktop', 'tablet', 'mobile')
                     if k in E and k in X and X[k].get('alto_ventana', 950) != alto_ventana(E[k]['ancho'])]
    # t12 (V38): la «animación quieta» se mide contra la preview sin JS + estilo de arranque (D.raiz de la fuente). En corridas
    # nuevas medir_preview aplica el arranque al medir sin JS (arranque_aplicado); en las guardadas se reconstruye acá.
    # t16 (D28): si el lienzo muestra las respuestas de las preguntas abiertas (más textos en #section-preguntas que la preview
    # cerrada), se juzga contra la preview con los <details> de esa sección abiertos (con JS y sin JS). Diferencia aprobada.
    res['d28'] = d28 = {}
    def ntx(X, sid):
        ix = [s['i'] for s in X['secciones'] if s['id'] == sid]
        return sum(1 for t in X['textos'] if ix and t['b'] == ix[0]) if ix else None
    abre = [k for k in ('desktop', 'tablet', 'mobile') if k in E and ntx(E[k], SEC_FAQ) is not None and ntx(P.get(k, {'secciones': [], 'textos': []}), SEC_FAQ) is not None
            and ntx(E[k], SEC_FAQ) > ntx(P[k], SEC_FAQ)]
    if abre or os.environ.get('P6_D28') == '1':
        if os.environ.get('P6_D28') == '1': abre = [k for k in ('desktop', 'tablet', 'mobile') if k in E]
        pa_f, sa_f = d / 'rasgos-preview-abierta.json', d / 'rasgos-preview-sinjs-abierta.json'
        if pa_f.exists() and sa_f.exists() and '--remedir' not in sys.argv:
            PA, SA = (json.loads(f.read_text(encoding='utf-8')) for f in (pa_f, sa_f))
        else:
            an = {k: E[k]['ancho'] for k in ('desktop', 'tablet', 'mobile') if k in E}
            PA = medir_preview(pid, an, abiertas=True); SA = medir_preview(pid, an, js=False, abiertas=True)
            pa_f.write_text(json.dumps(PA, ensure_ascii=False, indent=1), encoding='utf-8'); sa_f.write_text(json.dumps(SA, ensure_ascii=False, indent=1), encoding='utf-8')
        for k in abre:
            d28[k] = {'textos_preguntas_lienzo': ntx(E[k], SEC_FAQ), 'cerrada': ntx(P[k], SEC_FAQ), 'abierta': ntx(PA[k], SEC_FAQ), 'abiertas': PA[k].get('abiertas')}
            P[k], S[k] = PA[k], SA[k]
            chica(k, 'D28', f'#{SEC_FAQ}: lienzo con las respuestas abiertas → juzgado contra la preview con las preguntas abiertas ({d28[k]["abiertas"]} details)')
    ARR = arranque(pagina_de(d))
    res['arranque'] = {'pagina': ARR['pagina'], 'vars': {k: 'rgb%s' % (v,) for k, v in ARR['vars'].items()}, 'clases': ARR['clases']}
    if ARR['pagina'] is None: res['avisos'].append('página fuente desconocida: sin estilo de arranque (pasá --pagina <nombre>)')
    if not any(X.get('arranque_aplicado') for X in S.values() if isinstance(X, dict)):
        S, res['arranque']['cambios_offline'] = con_arranque(P, S, ARR)
    for k in ('desktop', 'tablet', 'mobile'):
        if k not in E: continue
        f1 = comparar(P[k], E[k], k)
        n0 = len(CHICAS); f2 = comparar(S[k], E[k], k); del CHICAS[n0:]
        c2 = {c for c, _ in f2}
        res['fallas'] += [t for c, t in f1 if c in c2]
        res['quietas'] += [t for c, t in f1 if c not in c2]
        res['cuentas'][k] = {x: [len(P[k][x]), len(E[k][x])] for x in ('secciones', 'textos', 'imgs', 'cards')}
    # D26 · P6-scroll (si el editor lo midió). FALLA: un nodo dentro del lienzo que el usuario puede scrollear (overflow
    # auto/scroll/overlay y se mueve), la rueda en el borde entre secciones mueve algo que no es el lienzo, un hueco entre
    # secciones que la preview no tiene, o cola en blanco después de la última sección. RIESGO (se reporta, no falla):
    # overflow:hidden con contenido más grande que se mueve por código (lo movería un foco/scrollIntoView del editor).
    # #previewer es el scroller legítimo del lienzo y no cuenta. Dueño: LIENZO, o MOVIMIENTO si es capa/animación.
    fs_ = Path(sys.argv[2]) / 'scroll-editor.json'
    res['P6_scroll'] = None
    if fs_.exists():
        SC = json.loads(fs_.read_text(encoding='utf-8')); fsc = []; riesgo = []
        PR = json.loads((Path(sys.argv[2]) / 'rasgos-preview.json').read_text(encoding='utf-8'))
        ED = json.loads((Path(sys.argv[2]) / 'rasgos-editor.json').read_text(encoding='utf-8'))
        es_pv = lambda s: s.startswith('div#previewer')
        for pr_ in ('desktop', 'tablet', 'mobile'):
            x = SC.get(pr_)
            if not x: continue
            # aclaración D26 (H17): lo que la preview en reposo YA scrollea (p. ej. .g-lienzo de las fichas) no es fantasma
            GHLC = re.compile(r'^(c-|fz-|hl[-_]|row-|col-|section-|custom-code|element|ccustom|revela|visto)')
            nk = lambda n: frozenset(c for c in n.split('#')[0].split('.')[1:] + (['#' + n.split('#')[1].split('.')[0]] if '#' in n else []) if not GHLC.match(c.lstrip('#')))
            pv_sc = [(nk(z['n']), z['mueve_y'], z['mueve_x']) for z in (PR.get(pr_, {}).get('scroll') or {}).get('nodos', [])]
            de_pv = lambda k: any(c and c <= nk(k['n']) and (my or not k['mueve_y']) and (mx or not k['mueve_x']) for c, my, mx in pv_sc)
            if (PR.get(pr_, {}).get('scroll') is None): riesgo.append(f'{pr_}: preview sin medida de scroll (remedir con --remedir)')
            for k in x['nodos']:
                if es_pv(k['n']): continue
                if de_pv(k): CHICAS.append(f"P6-scroll {pr_}: {k['n']} scrollea igual que en la preview (se queda, H17)"); continue
                due = 'MOVIMIENTO' if k['capa'] else 'LIENZO'
                txt = f"{pr_}: [{due}] {k['n']} ({k['sec']}) dy {k['dy']} dx {k['dx']} mueve y/x {k['mueve_y']}/{k['mueve_x']} barras {k['barras']} overflow {k['ov']}"
                usuario = k['barras'] or any(v in k['ov'] for v in ('auto', 'scroll', 'overlay'))
                (fsc if usuario else riesgo).append(('scroll ' if usuario else 'scroll por código ') + txt)
            ocultos = {k['n'] for k in x['nodos'] if not (k['barras'] or any(v in k['ov'] for v in ('auto', 'scroll', 'overlay')))}
            for k in x['bordes']:
                if es_pv(k['n']): continue
                if k['n'] in ocultos or not k.get('ov', 'auto').count('auto') and k.get('ov'):  # overflow:hidden: la rueda no lo mueve
                    riesgo.append(f"{pr_}: [{'MOVIMIENTO' if k['capa'] else 'LIENZO'}] borde {k['entre']} cae en {k['n']} (overflow hidden, se mueve por código)"); continue
                fsc.append(f"{pr_}: [{'MOVIMIENTO' if k['capa'] else 'LIENZO'}] la rueda en el borde {k['entre']} ({k['dy']:+d} px) mueve {k['n']} ({k['sec']})")
            if 'scroller' in x and x['extra'] > 1: fsc.append(f"{pr_}: [LIENZO] cola en blanco después de la última sección: {x['extra']} px")
            # huecos entre secciones: editor contra preview (lo que la preview no tiene)
            se, sp = ED[pr_]['secciones'], PR[pr_]['secciones']
            if len(se) == len(sp):
                for i in range(len(se) - 1):
                    ge = se[i + 1]['box'][1] - (se[i]['box'][1] + se[i]['box'][3]); gp = sp[i + 1]['box'][1] - (sp[i]['box'][1] + sp[i]['box'][3])
                    if ge - gp > 0.5 and abs(gp) <= 0.5: fsc.append(f"{pr_}: [LIENZO] hueco entre {se[i]['id']} → {se[i + 1]['id']}: {round(ge, 1)} px vs preview {round(gp, 1)}")
        res['P6_scroll'] = {'pasa': not fsc, 'fallas': fsc, 'riesgo': riesgo}
        res['fallas'] += ['P6-scroll ' + f for f in fsc]
        CHICAS.extend('P6-scroll riesgo · ' + r for r in riesgo)
    res['chicas'] = CHICAS
    res['veredicto'] = ('PASA' if not res['fallas'] else f'FALLA ({len(res["fallas"])})') + ((' · AVISO: ' + '; '.join(sorted({('preview con otro alto de ventana, re-medir' if '(vh distinto)' in a else a.split(':')[0]
                                                    if a.startswith('página fuente') else a) for a in res['avisos']})))
       if res['avisos'] else '')  # t14 (L19): el veredicto dice el motivo real del aviso
    (d / 'p6-plano.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    txt = [f'P6-plano {pid}: {res["veredicto"]}' + (f' · D28 preguntas abiertas en {",".join(res["d28"])}' if res['d28'] else '') + f' · cuentas preview/lienzo {res["cuentas"]}'] + ['  - ' + f for f in res['fallas']] + ['  ! ' + a for a in res['avisos']] + [f'  · animación quieta en el editor (= preview sin JS; dueño MOVIMIENTO) ({len(res["quietas"])}):'] + ['    · ' + c for c in res['quietas'][:60]] + [f'  · dentro de tolerancia ({len(CHICAS)}):'] + ['    · ' + c for c in CHICAS]
    (d / 'p6-plano.txt').write_text('\n'.join(txt), encoding='utf-8')
    print('\n'.join(txt[:60]))


if __name__ == '__main__':
    main()
