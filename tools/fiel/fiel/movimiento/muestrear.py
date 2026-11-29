"""MOVIMIENTO · muestreador de movimiento fuente vs GHL (puerta P4).

Corre la MISMA secuencia en la fuente (servida en 127.0.0.1:18913 desde FIEL_SITIO) y en la preview de GHL, y en
instantes fijos toma el estado de cada efecto del inventario, por familia:
  revela    · clases .visto y opacity/transform calculados de cada .revela (por orden de documento)
  hilo      · --hilo de .pasos ; --p de .recorrido-ad / .so-ventana / .orden ; --avance de .pasos-lista
  cuentas   · texto de [data-cuenta] en t fijos tras entrar en pantalla
  capas     · capas de detalles.js/ronda8/kit-detalles/hilo.js: cuántas, en qué sección (por orden), clases, tamaño
  canvas    · por canvas: tamaño y un hash de píxeles bajado (cambia entre cuadros = anima)
  video     · por video: readyState, paused, currentTime avanza
  gsap      · tweens y ScrollTriggers activos, transform de .halo/.sirve-foto img
  anims     · animaciones CSS activas (getAnimations) por nombre
  hover     · tras pasar el puntero por cada elemento con :hover del inventario (muestra): transform/opacity/box-shadow
  teclado   · menú móvil (390): abrir, Escape cierra; acordeones (details) con clic/Enter/Espacio
Las secciones se emparejan por orden (el contrato C1 mantiene el orden). Los nodos se emparejan por selector de clases
de la fuente + índice (en GHL las clases van en customClass; con el mock, idénticas).

Uso (desde la raíz de trabajo, tools/fiel/):
  PYTHONUTF8=1 uv run -q --with playwright --with pillow --with numpy python fiel/movimiento/muestrear.py \
      <pagina> --ghl <pageId> [--contra fuente|ghl] [--anchos 1920,390] [--reducido] [--mutar <efecto>] [--salida dir]
  --contra fuente : compara la fuente contra sí misma (debe dar 0 fallas)   --mutar: apaga un efecto en el lado B
     (revela|hilo|cuentas|capas|canvas|anim|lento|ola|titulo0) para probar que el muestreador lo detecta.
Salida: <salida>/<pagina>-<ancho>[-rm].json (muestras) y REPORTE.md (fallas por familia). Código de salida 0 = pasa.
"""
import argparse, json, sys, time, hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[0] / 'runtime'))
from armar import PAGINAS, CASO  # noqa

FUENTE = 'http://127.0.0.1:18913/'
PREVIEW = 'https://sites.leadconnectorhq.com/preview/%s'
TIEMPOS = [200, 1000, 2000]             # ms desde que la página quedó lista (fuente: load; GHL: runtime listo)
PASO_T = (200, 900)                     # ms después de cada paso de scroll (estado intermedio y asentado)
POS = [(-0.85, 0), (-0.5, 0), (0, 0), (0, 0.5)]   # (fracción de pantalla, fracción de alto de sección) por paso
TOPS = "(document.querySelector('#preview-container') ? [...document.querySelectorAll('.c-section')] : [...document.querySelectorAll('body > header, main > section, body > footer')])"

MUESTRA = r"""(args) => {
  const [rotulo] = args;
  const raiz = document.querySelector('#preview-container') || document.body;
  const secs = [...raiz.querySelectorAll(':scope main > section, :scope > header, :scope > footer, :scope > main > *, [id^="section-"].c-section')]
    .filter((s, i, a) => a.indexOf(s) === i && !s.closest('.fiel-isla'));
  // secciones = bloques superiores en orden visual
  const tops = (document.querySelector('#preview-container') ? [...document.querySelectorAll('.c-section')] : [...document.querySelectorAll('body > header, main > section, body > footer')]);
  const ix = el => { const s = el.closest(document.querySelector('#preview-container') ? '.c-section' : 'body > header, main > section, body > footer'); return tops.indexOf(s); };
  const r2 = v => Math.round(v * 100) / 100;
  const cs = el => { const c = getComputedStyle(el); return [r2(+c.opacity), c.transform === 'none' ? '' : c.transform.replace(/\s/g, '').slice(0, 60), c.visibility]; };
  const o = {t: rotulo, vh: innerHeight, y: Math.round(scrollY), h: document.documentElement.scrollHeight, alturas: tops.map(s => Math.round(s.getBoundingClientRect().height)), tops: tops.map(s => Math.round(s.getBoundingClientRect().top))};
  o.revela = [...document.querySelectorAll('.revela')].map(e => [ix(e), e.classList.contains('visto') ? 1 : 0, ...cs(e)]);
  const vars = ['--hilo', '--p', '--avance', '--r6-ola-y', '--ola-y', '--h-rad', '--r8-s', '--r8-rad'];
  o.vars = [];
  document.querySelectorAll('[style*="--"]').forEach(e => vars.forEach(v => { const x = e.style.getPropertyValue(v); if (x) o.vars.push([ix(e), v, r2(parseFloat(x) || 0)]); }));
  o.cuentas = [...document.querySelectorAll('[data-cuenta]')].map(e => [ix(e), e.textContent.trim()]);
  const CAPA = '.det-capa,.det-lienzo,.r8-fondo,.r8-seda,.kd-aura,.kd-pulso,.kd-costura,.kd-cierre,.kd-pasos,.kd-ruta,.h-ola,svg.detalle,.detalle,canvas,video';
  o.capas = [...document.querySelectorAll(CAPA)].filter(e => !e.closest('.fiel-isla')).map(e => { const b = e.getBoundingClientRect();
    return [ix(e), e.tagName.toLowerCase() + '.' + [...e.classList].filter(c => !/^(listo|vivo|on|vis|activo)$/.test(c) && !/^(fz-|fd--|fs--|fid--|fu-|text-output$|c?(rich-text|heading|sub-heading|paragraph|image|custom-code|button|row|col|section)-)/.test(c)).slice(0, 2).join('.'), Math.round(b.width), Math.round(b.height)]; });
  o.canvas = [...document.querySelectorAll('canvas')].map(c => { let h = 0; try {
      const k = document.createElement('canvas'); k.width = 16; k.height = 16; const x = k.getContext('2d'); x.drawImage(c, 0, 0, 16, 16);
      const d = x.getImageData(0, 0, 16, 16).data; for (let i = 0; i < d.length; i += 4) h = (h * 31 + d[i] + d[i + 1] * 3 + d[i + 2] * 7) >>> 0; } catch (e) { h = -1; }
    return [ix(c), c.width > 2 ? 1 : 0, h]; });
  o.video = [...document.querySelectorAll('video')].map(v => [ix(v), v.readyState, v.paused ? 1 : 0, r2(v.currentTime)]);
  o.gsap = window.gsap ? [gsap.globalTimeline.getChildren(true, true, false).length, window.ScrollTrigger ? ScrollTrigger.getAll().length : 0] : [0, 0];
  o.gsapx = !window.gsap ? [] : [...document.querySelectorAll('.halo,.sirve-foto img')].map(e => [ix(e), getComputedStyle(e).transform.replace(/\s/g, '').slice(0, 50)]);
  const an = {}; document.getAnimations().forEach(a => { const n = a.animationName || (a.transitionProperty ? 'tr:' + a.transitionProperty : 'js'); if (a.playState === 'running') an[n] = (an[n] || 0) + 1; });
  o.anims = an;
  o.clases = {}; ['visto', 'on', 'vis', 'hecha', 'activo', 'listo', 'vivo', 'det-host', 'r8-heroe', 'kd-host', 'cambia', 'encima', 'escondido'].forEach(c => o.clases[c] = document.querySelectorAll('.' + c).length);
  o.fiel = window.__FIEL ? {listo: __FIEL.listo, perdidas: __FIEL.perdidas, log: __FIEL.log.slice(-4)} : null;
  return o;
}"""

MUTAR = {
    'revela': "document.querySelectorAll('.revela').forEach(e=>{e.classList.remove('revela')});",
    'hilo': "const _s=CSSStyleDeclaration.prototype.setProperty;CSSStyleDeclaration.prototype.setProperty=function(k,v,p){if(k==='--hilo'||k==='--p'||k==='--avance')return;return _s.call(this,k,v,p)};",
    'cuentas': "document.querySelectorAll('[data-cuenta]').forEach(e=>e.removeAttribute('data-cuenta'));",
    'canvas': "HTMLCanvasElement.prototype.getContext=function(){return null};",
    'anim': "const _st=document.createElement('style');_st.textContent='*{animation:none!important}';document.documentElement.appendChild(_st);",
    'lento': "const _st=document.createElement('style');_st.textContent='.revela{transition-duration:3s!important}';document.documentElement.appendChild(_st);",
    'ola': "const _s=CSSStyleDeclaration.prototype.setProperty;CSSStyleDeclaration.prototype.setProperty=function(k,v,p){if(k==='--r6-ola-y'&&typeof v==='string'){v=(parseFloat(v)*0.4)+'px'}return _s.call(this,k,v,p)};",
    # V16.1/D14: títulos h1/h2 con caja 0 (como un display:contents sin la isla v4) → hilo.js no dibuja figuras a 390
    'titulo0': "const _g=Element.prototype.getBoundingClientRect;Element.prototype.getBoundingClientRect=function(){if(/^H[12]$/.test(this.tagName))return new DOMRect(0,0,0,0);return _g.call(this)};",
    'capas': "const _p=Element.prototype.prepend;Element.prototype.prepend=function(...n){if(n.some(x=>x&&x.classList&&[...x.classList].some(c=>/^(det|r8|kd)-/.test(c))))return;return _p.apply(this,n)};",
}


def recorrer(pg, url, mutar=None, reducido=False):
    if mutar:
        pg.add_init_script('(() => { const f = () => { %s }; if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", f, true); else f(); })();' % MUTAR[mutar]
                           if mutar in ('revela', 'cuentas', 'anim', 'lento') else MUTAR[mutar])
    errs, red = [], []
    pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
    import re as _re
    ACT = _re.compile(r'fuente\.invalid|assets-sol/|imagenes/|/paginas/|files\.leadconnectorhq\.com|unpkg|jsdelivr|cdnjs')
    pg.on('requestfailed', lambda q: red.append(f'{q.failure} {q.url[:160]}') if ACT.search(q.url) else None)
    pg.on('response', lambda q: red.append(f'HTTP {q.status} {q.url[:160]}') if q.status >= 400 and ACT.search(q.url) else None)
    pg.goto(url, wait_until='load')
    es_ghl = 'leadconnectorhq' in url
    if es_ghl:   # esperar a que el runtime termine (o 8 s), así los tiempos de la secuencia arrancan igual que en la fuente
        try: pg.wait_for_function('window.__FIEL && __FIEL.listo', timeout=8000)
        except Exception: pass
    else:
        pg.wait_for_timeout(300)
    t_listo = pg.evaluate('performance.now()')
    muestras = []
    def foto(r):
        muestras.append(pg.evaluate(MUESTRA, [r]))
    for t in TIEMPOS: pg.wait_for_timeout(t - (TIEMPOS[TIEMPOS.index(t) - 1] if TIEMPOS.index(t) else 0)); foto(f'carga+{t}')
    # recorrido alineado por SECCIÓN (no por píxel absoluto): para cada bloque superior, 4 posiciones relativas a su
    # caja (entra por abajo, a mitad de pantalla, arriba, mitad de la sección). Así una diferencia de alto de layout
    # (que mide el VERIFICADOR en P1/P2) no se confunde con una diferencia de movimiento.
    n = pg.evaluate(TOPS + '.length'); i = 0
    for k in range(n):
        for fr in POS:
            i += 1
            pg.evaluate('(a) => { const s = (%s)[a[0]]; const r = s.getBoundingClientRect(); const y = scrollY + r.top + a[1][0] * innerHeight + a[1][1] * r.height; window.scrollTo({top: Math.max(0, y), behavior: "instant"}); }' % TOPS, [k, fr])
            prev = 0
            for t in PASO_T:
                pg.wait_for_timeout(t - prev); prev = t; foto(f's{k}.{POS.index(fr)}+{t}')
    pg.wait_for_timeout(1500); foto('fin')
    inter = interaccion(pg)
    pg.evaluate('window.scrollTo({top:0,behavior:"instant"})'); pg.wait_for_timeout(800); foto('arriba')
    return {'muestras': muestras, 'errores': errs, 'red': sorted(set(red)), 't_listo': round(t_listo), 'inter': inter}


ESTADO_EL = r"""(el) => { const c = getComputedStyle(el); return [Math.round(+c.opacity * 100) / 100, c.transform.replace(/\s/g, '').slice(0, 50),
  c.boxShadow.slice(0, 40), c.backgroundColor, c.color, c.borderColor.slice(0, 30)]; }"""


def interaccion(pg):
    """hover (muestra de elementos con :hover), menú móvil y acordeones. Devuelve estados comparables."""
    out = {'hover': [], 'menu': None, 'acordeon': []}
    w = pg.evaluate('innerWidth')
    if w >= 800:
        n = pg.evaluate("""() => { const sel = '.cta, .boton-linea, .tarjeta, .servicio, a.red-circulo, .cta-equipo, .nav-cta, .valor, .caso, .paso, .tarea';
          const els = [...document.querySelectorAll(sel)].filter(e => e.getBoundingClientRect().width > 0 && !e.closest('header, .s-nav, .fz-header') && !e.closest('form, [data-maqueta], .c-form, .c-calendar, .fz-widget, .fz-widget-fila') ).slice(0, 12);
          // D1: los formularios/calendarios conectados de GHL reemplazan la maqueta de la fuente; su botón no es de la fuente
          window.__hv = els; return els.length; }""")
        for i in range(n):
            try:
                pg.evaluate('(i) => __hv[i].scrollIntoView({block: "center", behavior: "instant"})', i); pg.wait_for_timeout(250)
                antes = pg.evaluate('(i) => (' + ESTADO_EL + ')(__hv[i])', i)
                bb = pg.evaluate('(i) => { const r = __hv[i].getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }', i)
                pg.mouse.move(bb[0], bb[1]); pg.wait_for_timeout(700)
                dur = pg.evaluate('(i) => (' + ESTADO_EL + ')(__hv[i])', i)
                pg.mouse.move(2, 2); pg.wait_for_timeout(100)
                out['hover'].append([i, antes, dur])
            except Exception as e:
                out['hover'].append([i, 'error', str(e)[:80]])
    else:
        try:
            pg.evaluate('window.scrollTo({top:0,behavior:"instant"})'); pg.wait_for_timeout(300)
            ok = pg.evaluate("() => !!document.querySelector('label[for=menu-abrir], .menu-boton')")
            if ok:
                pg.click('label[for=menu-abrir], .menu-boton', timeout=3000); pg.wait_for_timeout(500)
                ab = pg.evaluate("() => { const c = document.getElementById('menu-abrir'); const m = document.querySelector('.menu'); const r = m && m.getBoundingClientRect(); return [c && c.checked, r ? Math.round(r.height) : 0, m ? getComputedStyle(m).visibility : ''] }")
                pg.keyboard.press('Escape'); pg.wait_for_timeout(500)
                ce = pg.evaluate("() => { const c = document.getElementById('menu-abrir'); return c && c.checked }")
                out['menu'] = [ab[0], ab[1] > 0 and ab[2] != 'hidden', ce]
        except Exception as e:
            out['menu'] = ['error', str(e)[:80]]
    n = pg.evaluate("() => { window.__dt = [...document.querySelectorAll('details')].slice(0, 3); return __dt.length; }")
    for i in range(n):
        r = []
        for modo in ('clic', 'Enter', ' '):
            try:
                pg.evaluate('(i) => __dt[i].scrollIntoView({block: "center", behavior: "instant"})', i); pg.wait_for_timeout(150)
                antes = pg.evaluate('(i) => __dt[i].open', i)
                if modo == 'clic': pg.evaluate('(i) => __dt[i].querySelector("summary").click()', i)
                else: pg.evaluate('(i) => __dt[i].querySelector("summary").focus()', i); pg.keyboard.press(modo if modo != ' ' else 'Space')
                pg.wait_for_timeout(700)
                r.append([modo, antes, pg.evaluate('(i) => [__dt[i].open, Math.round(__dt[i].getBoundingClientRect().height)]', i)])
            except Exception as e:
                r.append([modo, 'error', str(e)[:60]])
        out['acordeon'].append(r)
    return out


def comparar(A, B, tol):
    fallas = []
    def f(fam, msg): fallas.append((fam, msg))
    asentada = lambda r: r.endswith('+900') or r.startswith('carga+2000') or r in ('fin', 'arriba')
    ma, mb = A['muestras'], B['muestras']
    n = min(len(ma), len(mb))
    def historia(ms):   # por muestra: {sección: máximo (alto de pantalla - top de la sección) alcanzado hasta ahí}
        out, acc = [], {}
        for s in ms:
            for i, tp in enumerate(s['tops']): acc[i] = max(acc.get(i, -1e9), s.get('vh', 950) - tp)
            out.append(dict(acc))
        return out
    hist_a, hist_b = historia(ma), historia(mb)
    # tolerancia temporal (scrubs con suavizado o con start recalculado por ScrollTrigger.refresh en 'load', p. ej. la ola
    # --r6-ola-y del Kit, scrub .6): el valor de B vale si cae dentro del rango que la FUENTE recorre en el paso anterior,
    # este y el siguiente (±1 paso de scroll ≈ ±0,7 s) con un margen de tol['var']. Medido: fuente contra fuente daba
    # 47 px de diferencia en el mismo paso entre dos corridas; con la ventana, 0. Un efecto apagado o con otro recorrido
    # cae fuera del rango (probado con --mutar ola).
    def serie(ms, key):
        return [{(v[0], v[1]): v[2] for v in s_['vars']}.get(key) for s_ in ms]
    _cache = {}
    def en_ventana(k, key, y):
        if key not in _cache: _cache[key] = serie(ma, key)
        vs = [v for v in _cache[key][max(0, k - 2):k + 3] if v is not None]
        if not vs: return False
        lo, hi = min(vs), max(vs); mg = tol['var'] * max(1, abs(lo), abs(hi))
        return lo - mg <= y <= hi + mg
    if abs(len(ma) - len(mb)) > 2: f('alto', f'cantidad de pasos distinta {len(ma)} vs {len(mb)} (alto de página {ma[0]["h"]} vs {mb[0]["h"]})')
    for k in range(n):
        a, b = ma[k], mb[k]; r = a['t']
        # revela
        if len(a['revela']) != len(b['revela']): f('revela', f'{r}: {len(a["revela"])} .revela vs {len(b["revela"])}') if k == 0 else None
        else:
            va = sum(x[1] for x in a['revela']); vb = sum(x[1] for x in b['revela'])
            if asentada(r) and abs(va - vb) > max(1, tol['revela'] * len(a['revela'])):
                dif = [x[0] for x, y in zip(a['revela'], b['revela']) if x[1] != y[1]]
                f('layout' if dif and all(por_layout(k) for k in set(dif)) else 'revela', f'{r}: vistos {va} vs {vb} (secciones {sorted(set(dif))[:5]})')
            op = [i for i, (x, y) in enumerate(zip(a['revela'], b['revela'])) if abs(x[2] - y[2]) > tol['opacidad']]
            if asentada(r) and len(op) > max(1, tol['revela'] * len(a['revela'])): f('layout' if all(por_layout(a['revela'][i][0]) for i in op) else 'revela', f'{r}: opacidad distinta en {len(op)} nodos (ej. #{op[0]}: {a["revela"][op[0]][2]} vs {b["revela"][op[0]][2]})')
        # ¿la diferencia viene del layout? (posición en pantalla de la sección distinta en > 2 % de la pantalla, o su alto)
        def por_layout(sec):
            try:
                if abs(a['tops'][sec] - b['tops'][sec]) > 0.02 * 950 or abs(a['alturas'][sec] - b['alturas'][sec]) > 0.015 * max(1, a['alturas'][sec]):
                    return True
                # estados de una sola vez (.visto, contadores): dependen de hasta dónde llegó la pantalla ANTES. Si en algún
                # paso anterior la sección quedó en otra posición relativa (un bloque de arriba más alto, ej. el calendario
                # conectado D1), la diferencia es de layout aunque ahora la sección esté en el mismo lugar.
                return abs(hist_a[k].get(sec, -1e9) - hist_b[k].get(sec, -1e9)) > 0.02 * 950
            except (IndexError, KeyError):
                return True
        # vars de scroll
        da = {(v[0], v[1]): v[2] for v in a['vars']}; db = {(v[0], v[1]): v[2] for v in b['vars']}
        for key in set(da) | set(db):
            x, y = da.get(key), db.get(key)
            if x is None or y is None:
                if key[1] in ('--hilo', '--p', '--avance'): f('hilo', f'{r}: {key[1]} en sección {key[0]}: {x} vs {y}')
            elif asentada(r) and abs(x - y) > tol['var'] * max(1, abs(x)) and not en_ventana(k, key, y):
                f('layout' if por_layout(key[0]) else 'hilo', f'{r}: {key[1]} sección {key[0]}: {x} vs {y}' + (f' (sección: top {a["tops"][key[0]]} vs {b["tops"][key[0]]}, alto {a["alturas"][key[0]]} vs {b["alturas"][key[0]]})' if por_layout(key[0]) and key[0] < len(a['tops']) and key[0] < len(b['tops']) else ''))
        # cuentas
        if [c[1] for c in a['cuentas']] != [c[1] for c in b['cuentas']] and r in ('fin', 'arriba'): f('cuentas', f'{r}: {a["cuentas"][:4]} vs {b["cuentas"][:4]}')
        # capas
        ca = sorted((c[0], c[1]) for c in a['capas']); cb = sorted((c[0], c[1]) for c in b['capas'])
        if r in ('carga+2000', 'fin', 'arriba') and ca != cb:
            fa = [x for x in ca if x not in cb][:4]; fb = [x for x in cb if x not in ca][:4]
            f('capas', f'{r}: faltan {fa} sobran {fb}')
        # canvas anima
        # video
        if r == 'fin':
            pa = sum(1 for v in a['video'] if not v[2]); pb = sum(1 for v in b['video'] if not v[2])
            if pa != pb: f('video', f'videos reproduciendo {pa} vs {pb}')
        if a['gsap'] != b['gsap'] and r in ('carga+2000', 'fin'): f('gsap', f'{r}: tweens/triggers {a["gsap"]} vs {b["gsap"]}')
        if [g[1] for g in a['gsapx']] != [g[1] for g in b['gsapx']] and asentada(r):
            import re as _re
            num = lambda m: [float(v) for v in _re.findall(r'-?[\d.]+(?:e-?\d+)?', m)]
            def dif(x, y):
                nx, ny = num(x), num(y)
                if len(nx) != len(ny): return True
                return any(abs(u - v) > 0.03 * max(1, abs(u)) for u, v in zip(nx, ny))
            if any(dif(x[1], y[1]) for x, y in zip(a['gsapx'], b['gsapx'])): f('gsap', f'{r}: transform scrub {[g[1][:24] for g in a["gsapx"]]} vs {[g[1][:24] for g in b["gsapx"]]}')
        an_a, an_b = a['anims'], b['anims']
        for nm in set(an_a) | set(an_b):
            if nm.startswith('tr:'): continue
            if (an_a.get(nm, 0) > 0) != (an_b.get(nm, 0) > 0) and r in ('carga+2000', 'fin', 'arriba'): f('anim', f'{r}: @keyframes {nm} corriendo {an_a.get(nm, 0)} vs {an_b.get(nm, 0)}')
        for c, v in a['clases'].items():
            if c in ('visto', 'escondido', 'cambia'): continue
            if abs(v - b['clases'].get(c, 0)) > 0 and r in ('fin', 'arriba'): f('clases', f'{r}: .{c} {v} vs {b["clases"].get(c, 0)}')
    # canvas: anima en A ⇒ anima en B
    def anima(m):
        hs = {}
        for s in m:
            for c in s['canvas']: hs.setdefault(len(hs) if False else (c[0], tuple()), set())
        return None
    ka = [len({tuple(c[2] for c in s['canvas'])[i] if i < len(s['canvas']) else None for s in ma[-6:]}) for i in range(max((len(s['canvas']) for s in ma), default=0))]
    kb = [len({tuple(c[2] for c in s['canvas'])[i] if i < len(s['canvas']) else None for s in mb[-6:]}) for i in range(max((len(s['canvas']) for s in mb), default=0))]
    if len(ka) != len(kb): f('canvas', f'canvas {len(ka)} vs {len(kb)}')
    else:
        for i, (x, y) in enumerate(zip(ka, kb)):
            if (x > 1) != (y > 1): f('canvas', f'canvas #{i} anima: {x > 1} vs {y > 1}')
    ia, ib = A.get('inter') or {}, B.get('inter') or {}
    for x, y in zip(ia.get('hover', []), ib.get('hover', [])):
        if x[1] == 'error' or y[1] == 'error': continue
        cambia_a = x[1] != x[2]; cambia_b = y[1] != y[2]
        if cambia_a != cambia_b: f('hover', f'hover #{x[0]}: cambia {cambia_a} vs {cambia_b} ({x[2][:3]} vs {y[2][:3]})')
    if len(ia.get('hover', [])) != len(ib.get('hover', [])): f('hover', f'elementos con hover {len(ia.get("hover", []))} vs {len(ib.get("hover", []))}')
    if ia.get('menu') != ib.get('menu'): f('menu', f'menú móvil (abre, visible, tras Escape) {ia.get("menu")} vs {ib.get("menu")}')
    if len(ia.get('acordeon', [])) != len(ib.get('acordeon', [])): f('acordeon', f'acordeones {len(ia.get("acordeon", []))} vs {len(ib.get("acordeon", []))}')
    for k, (x, y) in enumerate(zip(ia.get('acordeon', []), ib.get('acordeon', []))):
        for u, v in zip(x, y):
            if u[1:3][0] != v[1:3][0] or (isinstance(u[2], list) and isinstance(v[2], list) and u[2][0] != v[2][0]): f('acordeon', f'acordeón {k} con {u[0]!r}: {u[1:]} vs {v[1:]}')
    if B['errores']: f('consola', f'errores JS en B: {B["errores"][:3]}')
    rb = [x for x in B.get('red', []) if x not in set(A.get('red', []))]
    if rb: f('red', f'{len(rb)} recursos de la fuente fallan en B: {rb[:4]}')
    fb = mb[-1].get('fiel')
    if fb and fb.get('perdidas'): f('hidratacion', f'GHL borró {fb["perdidas"]} nodos animados después del arranque')
    # dedupe por familia+mensaje corto
    vistos, out = set(), []
    for fam, m in fallas:
        k = (fam, m.split(':')[0] if fam != 'capas' else m[:60])
        if (fam, m) in vistos: continue
        vistos.add((fam, m)); out.append((fam, m))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pagina'); ap.add_argument('--ghl', default=None); ap.add_argument('--contra', default='ghl')
    ap.add_argument('--anchos', default='1920,390'); ap.add_argument('--reducido', action='store_true'); ap.add_argument('--mutar', default=None)
    ap.add_argument('--salida', default=str(AQUI / 'muestras'))
    a = ap.parse_args()
    sal = Path(a.salida); sal.mkdir(parents=True, exist_ok=True)
    uf = FUENTE + PAGINAS[a.pagina]
    ub = uf if a.contra == 'fuente' else (PREVIEW % a.ghl)
    tol = {'revela': .04, 'opacidad': .15, 'var': .08}
    # la fuente tiene que estar servida en 18913 (desde FIEL_SITIO); si no hay nadie, se levanta un servidor propio
    import urllib.request, subprocess
    srv = None
    try: urllib.request.urlopen(FUENTE + 'paginas/_b/base.css', timeout=3)
    except Exception:
        srv = subprocess.Popen([sys.executable, '-m', 'http.server', '18913', '--bind', '127.0.0.1'], cwd=str(CASO.SITIO),
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1.5)
    total = []
    with sync_playwright() as p:
        b = p.chromium.launch(channel='msedge', args=['--autoplay-policy=no-user-gesture-required'])
        for w in [int(x) for x in a.anchos.split(',')]:
            h = 950 if w > 800 else 844
            res = {}
            for lado, url, mut in (('A', uf, None), ('B', ub, a.mutar)):
                ctx = b.new_context(viewport={'width': w, 'height': h}, reduced_motion='reduce' if a.reducido else 'no-preference',
                                    has_touch=w < 800, is_mobile=w < 800)
                pg = ctx.new_page()
                res[lado] = recorrer(pg, url + ('&' if '?' in url else '?') + 'c=%d' % time.time(), mut, a.reducido)
                ctx.close()
            fall = comparar(res['A'], res['B'], tol)
            etq = f'{a.pagina}-{w}' + ('-rm' if a.reducido else '') + (f'-mut-{a.mutar}' if a.mutar else '') + (f'-vs-{a.contra}')
            (sal / f'{etq}.json').write_text(json.dumps(res, ensure_ascii=False), encoding='utf-8')
            print(f'== {etq}: {len(fall)} fallas · listo B {res["B"]["t_listo"]} ms · muestras {len(res["A"]["muestras"])}/{len(res["B"]["muestras"])}')
            fams = {}
            for fam, m in fall: fams.setdefault(fam, []).append(m)
            for fam, ms in fams.items(): print(f'  [{fam}] {len(ms)} · ' + ' | '.join(ms[:3]))
            total.append((etq, fams))
        b.close()
    if srv: srv.terminate()
    with open(sal / 'REPORTE.md', 'a', encoding='utf-8') as fh:
        for etq, fams in total:
            fh.write(f'\n## {etq} · {time.strftime("%H:%M")} · P4 {"PASA" if not [k for k in fams if k != "layout"] else "FALLA"}\n')
            for fam, ms in fams.items(): fh.write(f'- **{fam}** ({len(ms)}): ' + ' | '.join(ms[:5]) + '\n')
    # P4 (movimiento): las diferencias de layout las mide el VERIFICADOR (P1/P2); acá se informan pero no cuentan.
    mov = [{k: v for k, v in f.items() if k != 'layout'} for _, f in total]
    print('P4 movimiento:', 'PASA' if all(not f for f in mov) else 'FALLA', '· layout (P1/P2, informativo):', sum(len(f.get('layout', [])) for _, f in total))
    sys.exit(0 if all(not f for f in mov) else 1)


if __name__ == '__main__':
    main()
