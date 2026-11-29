"""MOVIMIENTO · inventario de efectos de las 14 páginas fuente (estático + medido en Edge).

Uso (desde la raíz de trabajo, tools/fiel/, con la fuente servida en 127.0.0.1:18913 desde FIEL_SITIO):
  PYTHONUTF8=1 uv run -q --with playwright python fiel/movimiento/inventario.py
Salida: fiel/movimiento/inventario.json + INVENTARIO.md

Estático: por página, hojas y scripts que carga (en orden), @keyframes, reglas con transition/animation,
reglas :hover/:focus, reglas `.js …`, `.visto`, custom properties que mueven los scripts.
Medido: carga + recorrido con scroll por pasos; registra qué nodos cambian (clases nuevas, custom properties
inline, transform/opacity), qué crean los scripts (canvas, video, svg, capas), contadores, GSAP,
animaciones CSS activas, y lo mismo con prefers-reduced-motion.
"""
import json, re, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

AQUI = Path(__file__).resolve().parent
import sys as _s; _s.path.insert(0, str(Path(__file__).resolve().parents[2] / 'comun')); import caso as CASO  # noqa: E402  datos del caso (paginas.json / FIEL_*), ver comun/caso.py
SITIO = CASO.SITIO
BASE = 'http://127.0.0.1:18913/'
PAGINAS = CASO.ARCHIVOS   # de paginas.json

# ---------- estático ----------
def recursos(html, ruta):
    css, js = [], []
    for m in re.finditer(r'<link[^>]+>', html):
        t = m.group(0)
        h = re.search(r'href="([^"]+)"', t)
        if h and ('stylesheet' in t or h.group(1).endswith('.css')):
            css.append((ruta.parent / h.group(1)).resolve() if not h.group(1).startswith('http') else h.group(1))
    for m in re.finditer(r'<script([^>]*)>(.*?)</script>', html, re.S):
        a, b = m.group(1), m.group(2)
        if 'ld+json' in a: continue
        s = re.search(r'src="([^"]+)"', a)
        if s:
            u = s.group(1)
            js.append({'src': u if u.startswith('http') else str((ruta.parent / u).resolve().relative_to(SITIO)).replace('\\', '/'),
                       'defer': 'defer' in a, 'module': 'module' in a})
        else:
            js.append({'inline': len(b), 'tipo': ('importmap' if 'importmap' in a else 'module' if 'module' in a else 'js'),
                       'id': (re.search(r'id="([^"]+)"', a) or [None, None])[1], 'inicio': b.strip()[:90]})
    styles = [b for b in re.findall(r'<style[^>]*>(.*?)</style>', html, re.S)]
    return css, js, styles

def analizar_css(texto):
    texto = re.sub(r'/\*.*?\*/', '', texto, flags=re.S)
    kf = sorted(set(re.findall(r'@keyframes\s+([\w-]+)', texto)))
    reglas = re.findall(r'([^{}]+)\{([^{}]*)\}', texto)
    tr = [s.strip()[:90] for s, d in reglas if re.search(r'(^|;|\s)transition\s*:', d)]
    an = [(s.strip()[:90], (re.search(r'animation(?:-name)?\s*:\s*([^;]+)', d) or [None, ''])[1][:60]) for s, d in reglas if re.search(r'(^|;|\s)animation(-name)?\s*:', d)]
    hv = [s.strip()[:90] for s, d in reglas if ':hover' in s or ':focus' in s]
    js = [s.strip()[:90] for s, d in reglas if re.search(r'(^|[\s,])\.js[\s.]', s)]
    visto = [s.strip()[:90] for s, d in reglas if '.visto' in s]
    vars_ = sorted(set(re.findall(r'var\((--[\w-]+)', texto)))
    return {'keyframes': kf, 'transition': tr, 'animation': an, 'hover_focus': hv, 'reglas_js': js, 'reglas_visto': visto, 'vars': vars_}

# ---------- medido ----------
INIT = r"""
(() => {
  window.__inv = {creados: {}, gsap: 0, st: 0, io: 0, raf: 0, ls: {}};
  const IO = window.IntersectionObserver;
  window.IntersectionObserver = class extends IO { constructor(c, o) { super(c, o); __inv.io++; } };
  const ael = EventTarget.prototype.addEventListener;
  EventTarget.prototype.addEventListener = function (t, f, o) { __inv.ls[t] = (__inv.ls[t] || 0) + 1; return ael.call(this, t, f, o); };
  const raf = window.requestAnimationFrame; window.requestAnimationFrame = f => { __inv.raf++; return raf(f); };
  const ce = Document.prototype.createElement;
  Document.prototype.createElement = function (n, o) { const k = String(n).toLowerCase(); __inv.creados[k] = (__inv.creados[k] || 0) + 1; return ce.call(this, n, o); };
  const cen = Document.prototype.createElementNS;
  Document.prototype.createElementNS = function (ns, n, o) { const k = 'svg:' + n; __inv.creados[k] = (__inv.creados[k] || 0) + 1; return cen.call(this, ns, n, o); };
})();
"""
FOTO = r"""() => {
  const out = {};
  const sel = (el) => { if (el.id) return '#' + el.id; const c = [...el.classList].filter(x => !['visto','on','vis','activo','abierto'].includes(x)).slice(0,2); return el.tagName.toLowerCase() + (c.length ? '.' + c.join('.') : ''); };
  document.querySelectorAll('body *').forEach((el, i) => {
    const st = el.getAttribute('style') || '';
    const vars = (st.match(/--[\w-]+\s*:/g) || []).map(x => x.replace(/\s*:$/, ''));
    const cls = [...el.classList].filter(x => ['visto','on','vis','activo','abierto','listo','r8-heroe','det-host'].includes(x) || /^(det|r8|kd|hilo|fig)-/.test(x));
    if (vars.length || cls.length || ['CANVAS','VIDEO'].includes(el.tagName)) out[i] = [sel(el), el.tagName, cls, vars];
  });
  const anims = document.getAnimations().map(a => (a.animationName || a.transitionProperty || (a.effect && a.effect.target && a.effect.target.tagName) || '?'));
  const cnt = {}; anims.forEach(a => cnt[a] = (cnt[a] || 0) + 1);
  const cuentas = [...document.querySelectorAll('[data-cuenta]')].map(b => b.textContent.trim());
  return {nodos: out, anims: cnt, cuentas, gsap: !!window.gsap, tweens: window.gsap ? gsap.globalTimeline.getChildren(true, true, false).length : 0,
          triggers: window.ScrollTrigger ? ScrollTrigger.getAll().length : 0, inv: window.__inv, alto: document.documentElement.scrollHeight,
          revela: document.querySelectorAll('.revela').length, vistos: document.querySelectorAll('.revela.visto').length};
}"""

def medir(pg, url, reducido):
    pg.goto(url + ('?' if '?' not in url else '&') + 'c=%d' % time.time(), wait_until='load')
    pg.wait_for_timeout(1500)
    f0 = pg.evaluate(FOTO)
    alto = f0['alto']; y = 0; pasos = 0
    while y < alto and pasos < 60:
        y += 500; pasos += 1
        pg.mouse.wheel(0, 500); pg.wait_for_timeout(260)
        alto = pg.evaluate('document.documentElement.scrollHeight')
    pg.wait_for_timeout(900)
    f1 = pg.evaluate(FOTO)
    # hover: elementos con :hover en CSS -> se miden en el muestreador; acá solo contamos
    return f0, f1

def resumen(f0, f1):
    vistos = sorted({v[0] for v in f1['nodos'].values()})
    selvars = {}
    for v in f1['nodos'].values():
        for var in v[3]: selvars.setdefault(var, set()).add(v[0])
    clases = {}
    for v in f1['nodos'].values():
        for c in v[2]: clases[c] = clases.get(c, 0) + 1
    return {'revela': f1['revela'], 'vistos_carga': f0['vistos'], 'vistos_final': f1['vistos'],
            'clases_puestas': clases, 'vars_inline': {k: sorted(s)[:8] for k, s in selvars.items()},
            'canvas': sum(1 for v in f1['nodos'].values() if v[1] == 'CANVAS'),
            'video': sum(1 for v in f1['nodos'].values() if v[1] == 'VIDEO'),
            'creados': f1['inv']['creados'], 'io': f1['inv']['io'], 'listeners': f1['inv']['ls'],
            'raf_activo': f1['inv']['raf'] - f0['inv']['raf'], 'anims_css_activas': f1['anims'],
            'cuentas_final': f1['cuentas'], 'gsap': f1['gsap'], 'tweens': f1['tweens'], 'scrolltriggers': f1['triggers']}

def main():
    solo = sys.argv[1:] or list(PAGINAS)
    res = {}
    with sync_playwright() as p:
        b = p.chromium.launch(channel='msedge')
        for nombre in solo:
            rel = PAGINAS[nombre]; ruta = SITIO / rel
            html = ruta.read_text(encoding='utf-8')
            css, js, styles = recursos(html, ruta)
            est = {'keyframes': set(), 'transition': [], 'animation': [], 'hover_focus': [], 'reglas_js': [], 'reglas_visto': [], 'vars': set()}
            hojas = []
            for c in css:
                if isinstance(c, Path) and c.exists():
                    a = analizar_css(c.read_text(encoding='utf-8')); hojas.append(str(c.relative_to(SITIO)).replace('\\', '/'))
                    for k in est:
                        if isinstance(est[k], set): est[k] |= set(a[k])
                        else: est[k] += a[k]
                else: hojas.append(str(c))
            for s in styles:
                a = analizar_css(s)
                for k in est:
                    if isinstance(est[k], set): est[k] |= set(a[k])
                    else: est[k] += a[k]
            est = {k: (sorted(v) if isinstance(v, set) else v) for k, v in est.items()}
            ent = {'archivo': rel, 'hojas': hojas, 'scripts': js, 'css': est}
            for red in (False, True):
                ctx = b.new_context(viewport={'width': 1920, 'height': 950}, reduced_motion='reduce' if red else 'no-preference')
                pg = ctx.new_page(); pg.add_init_script(INIT)
                errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:160]))
                f0, f1 = medir(pg, BASE + rel, red)
                ent['reducido' if red else 'medido'] = resumen(f0, f1) | {'errores': errs}
                ctx.close()
            res[nombre] = ent
            m = ent['medido']
            print(nombre, 'kf', len(est['keyframes']), 'tr', len(est['transition']), 'hover', len(est['hover_focus']), 'revela', m['revela'], m['vistos_final'],
                  'canvas', m['canvas'], 'video', m['video'], 'clases', m['clases_puestas'], 'vars', list(m['vars_inline']), 'gsap', m['tweens'], m['scrolltriggers'], 'err', m['errores'][:2], flush=True)
        b.close()
    out = AQUI / 'inventario.json'
    viejo = json.loads(out.read_text(encoding='utf-8')) if out.exists() and len(solo) < len(PAGINAS) else {}
    viejo.update(res)
    out.write_text(json.dumps(viejo, ensure_ascii=False, indent=1), encoding='utf-8')
    print('ok', out)

if __name__ == '__main__':
    main()
