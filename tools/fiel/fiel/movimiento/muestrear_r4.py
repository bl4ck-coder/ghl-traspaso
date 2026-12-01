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
  teclado   · menú móvil (390): abrir, Escape cierra; acordeones (todos los details visibles, hasta 16) con clic/Enter/Espacio
  scroll    · (ronda 4) opacity/transform/radio que escriben los scripts con el scroll: notas de gestión, placas de la
              home y del Kit, fichas/velo/cielo del recorrido 3D del Kit, halo y fotos GSAP de las fichas
  r5        · figuras de hilo.js (capa, formas, avance del trazo, geometría al final) · lienzos WebGL que se mueven
              (dos capturas de su caja) · foco con Tab (estilo de :focus/:focus-visible) · ScrollTrigger.refresh() en los dos
              lados antes del recorrido (I17) · carga descartable de la fuente (I16.3) · reintento de la fuente (MU_REINTENTOS)
  hover     · (ronda 4) un nodo por CADA selector con :hover de las hojas de la fuente (hasta 24) + puntero por JS
              (gráfico del tensiómetro, producto del héroe de las fichas)
Las secciones se emparejan por orden (el contrato C1 mantiene el orden). Los nodos se emparejan por selector de clases
de la fuente + índice (en GHL las clases van en customClass; con el mock, idénticas).

Uso (desde la raíz de trabajo, tools/fiel/):
  PYTHONUTF8=1 uv run -q --with playwright --with pillow --with numpy python fiel/movimiento/muestrear.py \
      <pagina> --ghl <pageId> [--contra fuente|ghl] [--anchos 1920,390] [--reducido] [--mutar <efecto>] [--salida dir]
  --contra fuente : compara la fuente contra sí misma (debe dar 0 fallas)   --mutar: apaga un efecto en el lado B
     (revela|hilo|cuentas|capas|canvas|anim|lento|ola|titulo0) para probar que el muestreador lo detecta.
Salida: <salida>/<pagina>-<ancho>[-rm].json (muestras) y REPORTE.md (fallas por familia). Código de salida 0 = pasa.
"""
import os
import argparse, json, sys, time, hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[0] / 'runtime'))
from armar import PAGINAS, CASO  # noqa

MU_PUERTO = int(__import__('os').environ.get('MU_PUERTO', '18913'))   # r5: puerto de la fuente (18913 por defecto, el de MOVIMIENTO)
FUENTE = f'http://127.0.0.1:{MU_PUERTO}/'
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
  const vars = ['--hilo', '--p', '--avance', '--r6-ola-y', '--ola-y', '--h-rad', '--r8-s', '--r8-rad', '--r6-rad', '--tx', '--ty', '--ok', '--lm', '--det-op', '--r8-op', '--r8-prad'];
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
  // ronda 4: estilos que los scripts escriben con el scroll (escena de gestión, placas de la home, fichas/fin del Kit,
  // placas r6, GSAP de las fichas): opacity, transform y radio calculados, por orden de documento
  o.scr = [...document.querySelectorAll('.nota, .h-placa, .r6-placa, .recorrido .ficha, .recorrido .fin, .velo, .cielo, .halo, .sirve-foto img')]
    .filter(e => !e.closest('.fiel-isla')).map(e => { const c = getComputedStyle(e);
      // r5: con un @keyframes infinito corriendo, el transform depende del reloj (lo mide la familia anims): no se compara
      const bucles = e.getAnimations().filter(a => a.playState === 'running' && a.effect && a.effect.getComputedTiming().iterations === Infinity);
      const bucle = bucles.length > 0;
      // t8 (V44): si el bucle también anima la opacidad (cuidadores: .halo de hilo.js, det-halo 0,9→0), la opacidad depende
      // del reloj igual que el transform: va -1 en los dos lados (que el keyframe corra lo mide la familia anims)
      const opBucle = bucles.some(a => { try { return a.effect.getKeyframes().some(k => 'opacity' in k); } catch (x) { return false; } });
      return [ix(e), opBucle ? -1 : r2(+c.opacity), bucle ? 'bucle' : (c.transform === 'none' ? '' : c.transform.replace(/\s/g, '').slice(0, 70)), c.borderTopLeftRadius]; });
  // r5 · figuras de hilo.js (.detalle-capa): alto de la capa, cantidad de formas y avance del trazo (1 − dashoffset/L,
  // promedio; 1 si ya quedó .vivo). La geometría (todos los números de d/cx/cy/x/y/width/height/r) solo en la muestra
  // «fin»: así se ve una figura dibujada para otra caja (I16.2: capa 1349 contra 569 px, 12 formas distintas), que antes
  // solo encontraba P1.
  const FIGS = [...document.querySelectorAll('.detalle-capa')].filter(e => !e.closest('.fiel-isla'));
  o.fig = FIGS.map(c => { const sh = [...c.querySelectorAll('path,circle,ellipse,rect,line,polyline')]; let s = 0, n = 0;
    sh.forEach(t => { const L = parseFloat(t.style.strokeDasharray); if (L > 0) { s += 1 - (parseFloat(t.style.strokeDashoffset) || 0) / L; n++; } });
    return [ix(c), r2(parseFloat(c.getAttribute('height')) || 0), sh.length, n ? r2(s / n) : (c.querySelector('.vivo') ? 1 : -1)]; });
  if (rotulo === 'fin') o.figgeo = FIGS.map(c => [ix(c), [...c.querySelectorAll('path,circle,ellipse,rect,line,polyline')].flatMap(t =>
    ['d', 'cx', 'cy', 'x', 'y', 'width', 'height', 'r'].map(a => t.getAttribute(a)).filter(v => v !== null).join(' ').match(/-?\d+(?:\.\d+)?/g) || []).map(Number)]);
  o.gsapx = !window.gsap ? [] : [...document.querySelectorAll('.halo,.sirve-foto img')].map(e => [ix(e), getComputedStyle(e).transform.replace(/\s/g, '').slice(0, 50)]);
  const an = {}; document.getAnimations().forEach(a => { const n = a.animationName || (a.transitionProperty ? 'tr:' + a.transitionProperty : 'js'); if (a.playState === 'running') an[n] = (an[n] || 0) + 1; });
  o.anims = an;
  o.clases = {}; ['visto', 'on', 'vis', 'hecha', 'activo', 'listo', 'vivo', 'det-host', 'r8-heroe', 'kd-host', 'cambia', 'encima', 'escondido', 'hecha', 'activa', 'quieto', 'det-activo'].forEach(c => o.clases[c] = document.querySelectorAll('.' + c).length);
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
    # ronda 4: la escena de gestión / placas de la home / fichas del Kit sin moverse (transform y opacidad congelados)
    'scroll': "const _st=document.createElement('style');_st.textContent='.nota,.h-placa,.r6-placa,.recorrido .ficha,.halo{transform:none!important}';(document.head||document.documentElement).appendChild(_st);",
    # ronda 4: la fuente sin reglas :hover (los cambios al pasar el puntero no ocurren)
    'sinhover': "addEventListener('load',()=>{const w=L=>{for(let i=L.length-1;i>=0;i--){const r=L[i];if(r.cssRules&&!r.selectorText){try{w(r.cssRules)}catch(e){}}else if(r.selectorText&&r.selectorText.includes(':hover')){r.parentStyleSheet?r.parentStyleSheet.deleteRule(i):r.parentRule.deleteRule(i)}}};for(const s of document.styleSheets){try{w(s.cssRules)}catch(e){}}});",
    # contadores congelados en su valor inicial
    'cuentas0': "const _rq=window.requestAnimationFrame;window.requestAnimationFrame=function(f){return _rq.call(window,t=>f(0))};",
    # V16.1/D14: títulos h1/h2 con caja 0 (como un display:contents sin la isla v4) → hilo.js no dibuja figuras a 390
    # r5: el puntero por JS no llega (gráfico del tensiómetro, producto que se inclina)
    'sinpuntero': "const _ae=EventTarget.prototype.addEventListener;EventTarget.prototype.addEventListener=function(t,f,o){if(/^(pointermove|mousemove|pointerenter|mouseenter|pointerover|mouseover)$/.test(t))return;return _ae.call(this,t,f,o)};",
    # r5: los acordeones no abren (clic/Enter/Espacio sobre summary)
    'acordeon': "document.addEventListener('click',e=>{if(e.target&&e.target.closest&&e.target.closest('summary'))e.preventDefault()},true);",
    # r5: hilo.js ve la sección 600 px más alta (como con la fila del widget antes de la isla v6): otra figura
    'fig': "const _gf=Element.prototype.getBoundingClientRect;Element.prototype.getBoundingClientRect=function(){const b=_gf.call(this);if(this.classList&&this.classList.contains('detalle-host'))return new DOMRect(b.x,b.y,b.width,b.height+600);return b};",
    # r5: WebGL congelado (no dibuja más después de montar)
    'webgl0': "for(const P of [window.WebGLRenderingContext,window.WebGL2RenderingContext])if(P){P.prototype.drawArrays=function(){};P.prototype.drawElements=function(){};}",
    # t8: lienzos 2D congelados 1,5 s después de cargar (dejan de dibujar; quedan con el último cuadro)
    'canvas0': "setTimeout(()=>{const P=CanvasRenderingContext2D.prototype;for(const k of ['clearRect','fillRect','strokeRect','fill','stroke','drawImage','fillText','strokeText','putImageData'])P[k]=function(){};},1500);",
    # r5: la fuente sin reglas :focus / :focus-visible
    'sinfoco': "addEventListener('load',()=>{const w=L=>{for(let i=L.length-1;i>=0;i--){const r=L[i];if(r.cssRules&&!r.selectorText){try{w(r.cssRules)}catch(e){}}else if(r.selectorText&&/:focus/.test(r.selectorText)){r.parentStyleSheet?r.parentStyleSheet.deleteRule(i):r.parentRule.deleteRule(i)}}};for(const s of document.styleSheets){try{w(s.cssRules)}catch(e){}}});",
    'titulo0': "const _g=Element.prototype.getBoundingClientRect;Element.prototype.getBoundingClientRect=function(){if(/^H[12]$/.test(this.tagName))return new DOMRect(0,0,0,0);return _g.call(this)};",
    'capas': "const _p=Element.prototype.prepend;Element.prototype.prepend=function(...n){if(n.some(x=>x&&x.classList&&[...x.classList].some(c=>/^(det|r8|kd)-/.test(c))))return;return _p.apply(this,n)};",
}


def recorrer(pg, url, mutar=None, reducido=False, sels_hover=None):
    if mutar:
        pg.add_init_script('(() => { const f = () => { %s }; if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", f, true); else f(); })();' % MUTAR[mutar]
                           if mutar in ('revela', 'cuentas', 'anim', 'lento', 'scroll') else MUTAR[mutar])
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
    # r5 · I17: la fuente recalcula ScrollTrigger en «load», pero su layout se sigue asentando hasta ~1,9 s (kit: héroe
    # 1112 → 1026, kit-vida.webp 339 → 279): en 5 de 6 cargas los start quedan 164 px corridos (ola de la consulta). En GHL
    # los scripts corren con el layout ya asentado. Antes del recorrido con scroll (layout asentado: carga+2000), en los
    # DOS lados, se recalcula ScrollTrigger como pide la fuente. No toca nada que no sea ScrollTrigger (I17: GHL no cambia).
    try:
        pg.evaluate('() => { if (window.ScrollTrigger) ScrollTrigger.refresh(); }'); pg.wait_for_timeout(50)
    except Exception:
        pass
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
    inter = interaccion(pg, sels_hover)
    inter['webgl'] = webgl_vivo(pg)
    inter['lienzo2d'] = canvas_vivo(pg)
    inter['foco'] = foco_teclado(pg)
    pg.evaluate('window.scrollTo({top:0,behavior:"instant"})'); pg.wait_for_timeout(800); foto('arriba')
    return {'muestras': muestras, 'errores': errs, 'red': sorted(set(red)), 't_listo': round(t_listo), 'inter': inter}


ESTADO_EL = r"""(el) => { const c = getComputedStyle(el); return [Math.round(+c.opacity * 100) / 100, c.transform.replace(/\s/g, '').slice(0, 50),
  c.boxShadow.slice(0, 40), c.backgroundColor, c.color, c.borderColor.slice(0, 30)]; }"""


# ronda 4: hover de TODAS las reglas :hover de la fuente (no una lista fija). La lista sale de las hojas de la FUENTE
# (lado A) y el lado B usa los mismos selectores (las clases de la fuente viajan como customClass).
SEL_HOVER = r"""() => { const out = new Set();
  const walk = L => { for (const r of L) { if (r.cssRules && !r.selectorText) { try { walk(r.cssRules); } catch (e) {} continue; }
    if (!r.selectorText || !r.selectorText.includes(':hover')) continue;
    for (let p of r.selectorText.split(',')) { if (!p.includes(':hover')) continue;
      p = p.split(':hover')[0].replace(/:(focus|focus-visible|focus-within|active)\b/g, '').replace(/::?(before|after)\b/g, '').trim();
      if (!p || /^(a|button|html|body|\*)$/.test(p) || /#/.test(p)) continue; out.add(p); } } };
  for (const s of document.styleSheets) { try { walk(s.cssRules); } catch (e) {} }
  return [...out].slice(0, 80); }"""
ELEGIR_HOVER = r"""(sels) => { const L = [];
  for (const s of sels) { let els; try { els = [...document.querySelectorAll(s)]; } catch (e) { continue; }
    els = els.filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && !e.closest('header, .s-nav, .fz-header, form, [data-maqueta], .c-form, .c-calendar, .fz-widget, .fz-widget-fila'); });
    if (els.length) L.push([s, els.length, els[0]]); }
  window.__hv = L.slice(0, 24).map(x => x[2]); return L.slice(0, 24).map(x => [x[0], x[1]]); }"""


def canvas_vivo(pg, n_fotos=6, paso=250):
    """t8 (V44) · lienzos 2D: ¿se mueven MIENTRAS SE VEN? Antes se miraba el hash 16x16 en las 6 últimas muestras del
    recorrido (s11.2…fin, arriba), con todos los lienzos FUERA de pantalla: detalles.js/equipo.js los pausan con un
    IntersectionObserver, así que «anima» dependía solo de si en «arriba» quedaba otro cuadro. Y el «canvas #1» de
    cuidadores es la seda r8-seda, que es WebGL: drawImage de un WebGL sin preserveDrawingBuffer da vacío casi siempre y
    a veces el cuadro real (según en qué momento cae la lectura) → True vs False y False vs True con la misma página. Ahora: cada lienzo 2D visible (>= 40x40, fuera de la isla) se centra en pantalla,
    se espera 600 ms y se sacan n_fotos hashes de TODOS sus píxeles (getImageData a resolución real: un trazo fino no
    desaparece al bajar a 16x16) cada `paso` ms. Se mueve = 2 o más cambios entre fotos seguidas. Los WebGL los mide webgl_vivo (captura de pantalla)."""
    out = []
    try:
        n = pg.evaluate("""() => { window.__c2 = [...document.querySelectorAll('canvas')].filter(c => { const r = c.getBoundingClientRect();
            if (r.width < 40 || r.height < 40 || c.width < 2 || c.height < 2 || c.closest('.fiel-isla')) return false;
            let x = null; try { x = c.getContext('2d'); } catch (e) { x = null; } return !!x; }); return __c2.length; }""")
        HASH = """(i) => { const c = __c2[i]; let h = 2166136261 >>> 0; try { const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
            for (let k = 0; k < d.length; k += 4) { if (!d[k + 3]) continue; h = Math.imul(h ^ (k * 31 + d[k] + d[k + 1] * 3 + d[k + 2] * 7 + d[k + 3] * 11), 16777619) >>> 0; } } catch (e) { return -1; } return h; }"""
        for i in range(min(n, 12)):
            pg.evaluate('(i) => __c2[i].scrollIntoView({block: "center", behavior: "instant"})', i); pg.wait_for_timeout(600)
            hs = []
            for k in range(n_fotos):
                if k: pg.wait_for_timeout(paso)
                hs.append(pg.evaluate(HASH, i))
            sec = pg.evaluate('(i) => { const T = ' + TOPS + '; const s = __c2[i].closest(document.querySelector("#preview-container") ? ".c-section" : "body > header, main > section, body > footer"); return T.indexOf(s); }', i)
            # cambios entre fotos seguidas: un lienzo que se mueve cambia en casi todas (~33 cuadros/s); uno quieto puede
            # cambiar UNA vez si el ResizeObserver de la página le reasigna el ancho al volver a la vista (eso lo borra):
            # medido con la mutación canvas0 en cuidadores (2 hashes distintos, 1 cambio). Se mueve = 2 o más cambios.
            cambios = sum(1 for u, v in zip(hs, hs[1:]) if u != v)
            out.append([sec, cambios >= 2, cambios])
    except Exception as e:
        out.append(['error', str(e)[:80]])
    return out


def webgl_vivo(pg):
    """r5 · lienzos WebGL (bolso 3D y agua del Kit, seda/héroe de ronda8): drawImage no los lee (sin preserveDrawingBuffer
    el hash da 0 en todas las muestras, medido en kit), así que solo se veía que existían. Para cada canvas visible cuyo
    hash 2D da 0: se lo centra en pantalla y se comparan dos capturas de su caja separadas 700 ms (¿el cuadro cambia?)."""
    import hashlib as _h
    out = []
    try:
        n = pg.evaluate("""() => { window.__gl = [...document.querySelectorAll('canvas')].filter(c => { const r = c.getBoundingClientRect(); if (r.width < 40 || r.height < 40 || c.closest('.fiel-isla')) return false;
            // t7 (M19): solo lienzos con contexto WebGL. Antes se elegían por «hash 8x8 = 0», y un lienzo 2D animado con trazos
            // finos (héroe de las fichas: .heroe-trazo) a veces da 0 al bajarlo a 8x8 → se colaba como WebGL en un lado y no en
            // el otro (oxímetro 390: [] vs [[1, True]]). getContext('2d') devuelve null si el lienzo ya es WebGL.
            let gl = false; try { gl = c.getContext('2d') === null; } catch (e) { gl = false; }
            return gl; }); return __gl.length; }""")
        for i in range(min(n, 6)):
            pg.evaluate('(i) => __gl[i].scrollIntoView({block: "center", behavior: "instant"})', i); pg.wait_for_timeout(600)
            bb = pg.evaluate('(i) => { const r = __gl[i].getBoundingClientRect(); return {x: Math.max(0, r.x), y: Math.max(0, r.y), width: Math.min(r.width, innerWidth), height: Math.min(r.height, innerHeight)}; }', i)
            if bb['width'] < 40 or bb['height'] < 40: continue
            h1 = _h.md5(pg.screenshot(clip=bb, animations='allow')).hexdigest(); pg.wait_for_timeout(700)
            h2 = _h.md5(pg.screenshot(clip=bb, animations='allow')).hexdigest()
            sec = pg.evaluate('(i) => { const T = ' + TOPS + '; const s = __gl[i].closest(document.querySelector("#preview-container") ? ".c-section" : "body > header, main > section, body > footer"); return T.indexOf(s); }', i)
            out.append([sec, h1 != h2])
    except Exception as e:
        out.append(['error', str(e)[:80]])
    return out


FOCO = r"""() => { const e = document.activeElement; if (!e || e === document.body || e === document.documentElement) return null;
  if (e.tagName === 'IFRAME' || e.closest('form, [data-maqueta], .c-form, .c-calendar, .fz-widget, .fz-widget-fila, .fiel-isla')) return null;
  const c = getComputedStyle(e); const t = (e.getAttribute('aria-label') || e.textContent || e.getAttribute('href') || e.tagName).replace(/\s+/g, ' ').trim().slice(0, 40);
  return [t, c.outlineStyle === 'none' ? 'none' : c.outlineStyle + ' ' + Math.round(parseFloat(c.outlineWidth)) + ' ' + c.outlineColor,
    c.boxShadow === 'none' ? 'none' : 'sombra', c.transform === 'none' ? '' : c.transform.replace(/\s/g, '').replace(/-?\d+\.\d+/g, x => String(Math.round(+x * 2) / 2)).slice(0, 40), c.backgroundColor, c.color]; }"""


FOCABLES = r"""() => { const sel = 'a[href], button, summary, [tabindex]:not([tabindex="-1"]), input:not([type=hidden]), select, textarea';
  const vis = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden'; };
  window.__fo = [...document.querySelectorAll(sel)].filter(e => vis(e) && !e.closest('form, [data-maqueta], .c-form, .c-calendar, .fz-widget, .fz-widget-fila, .fiel-isla, iframe')).slice(0, 60);
  const vistos = {};
  return __fo.map(e => { let t = (e.getAttribute('aria-label') || e.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 40) || e.tagName.toLowerCase();
    const n = vistos[t] = (vistos[t] || 0) + 1; return t + (n > 1 ? ' #' + n : ''); }); }"""
FOCO_EST = r"""(i) => { const e = __fo[i]; const c = getComputedStyle(e);
  return [c.outlineStyle === 'none' ? 'none' : c.outlineStyle + ' ' + Math.round(parseFloat(c.outlineWidth)) + ' ' + c.outlineColor,
    c.boxShadow === 'none' ? 'none' : 'sombra', c.transform === 'none' ? '' : c.transform.replace(/\s/g, '').replace(/-?\d+\.\d+/g, x => String(Math.round(+x * 2) / 2)).slice(0, 40),
    c.backgroundColor, c.color]; }"""


def foco_teclado(pg, n=60):
    """r5 · estilos de :focus/:focus-visible de cada elemento enfocable (hasta n; afuera formularios, widgets conectados e
    iframes, D1): se le da foco con focusVisible (como el teclado) y se lee el estado a los 450 ms. No sigue el orden de Tab:
    con Tab el calendario conectado (iframe) se comía los focos y los enlaces del pie no llegaban (medido en gracias). El
    orden de teclado del menú y los acordeones lo mide P5. Devuelve [texto, outline, sombra, transform, fondo, color]."""
    out = []
    try:
        claves = pg.evaluate(FOCABLES)
        for k, t in enumerate(claves[:n]):
            pg.evaluate('(i) => __fo[i].focus({focusVisible: true, preventScroll: true})', k); pg.wait_for_timeout(450)
            # r5 (30/11): esperar que terminen las transiciones del elemento enfocado (tope 2 s) antes de leer; a los 450 ms
            # la sombra de .escala>li (ronda3.css:190, transición) a veces seguía a mitad y la fuente fallaba contra sí misma.
            # foco3 (30/11 tanda 3): solo las animaciones FINITAS; las @keyframes infinitas nunca terminan y cada foco esperaba
            # el tope de 2 s → gestion/tensiómetro 1920 pasaban los 420 s del tramo M11 (rc=124).
            pg.evaluate('''(i) => Promise.race([Promise.all(__fo[i].getAnimations({subtree: true}).filter(a => { const t = a.effect && a.effect.getTiming(); return t && t.iterations !== Infinity; }).map(a => a.finished.catch(() => 0))),
                new Promise(r => setTimeout(r, 2000))])''', k)
            out.append([t] + pg.evaluate(FOCO_EST, k))
        pg.evaluate('() => document.activeElement && document.activeElement.blur && document.activeElement.blur()')
    except Exception as e:
        out.append(['error', str(e)[:80]])
    return out


def interaccion(pg, sels=None):
    """hover (todas las reglas :hover de la fuente), JS de puntero (gráfico del tensiómetro, producto que se inclina),
    menú móvil y acordeones. Devuelve estados comparables."""
    out = {'hover': [], 'menu': None, 'acordeon': [], 'hsel': [], 'puntero': {}}
    w = pg.evaluate('innerWidth')
    if w >= 800:
        if sels is None: sels = pg.evaluate(SEL_HOVER)
        out['sels'] = sels
        out['hsel'] = pg.evaluate(ELEGIR_HOVER, sels)
        for i in range(len(out['hsel'])):
            try:
                pg.evaluate('(i) => __hv[i].scrollIntoView({block: "center", behavior: "instant"})', i); pg.wait_for_timeout(250)
                antes = pg.evaluate('(i) => (' + ESTADO_EL + ')(__hv[i])', i)
                bb = pg.evaluate('(i) => { const r = __hv[i].getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }', i)
                pg.mouse.move(bb[0], bb[1]); pg.wait_for_timeout(700)
                dur = pg.evaluate('(i) => (' + ESTADO_EL + ')(__hv[i])', i)
                pg.mouse.move(2, 2); pg.wait_for_timeout(100)
                out['hover'].append(['s:' + out['hsel'][i][0], antes, dur])
            except Exception as e:
                out['hover'].append(['s:' + out['hsel'][i][0], 'error', str(e)[:80]])
        # puntero por JS: gráfico del tensiómetro (.g-col-hit → .encima, tip con el valor) y producto del héroe de las fichas
        try:
            if pg.evaluate("() => !!document.querySelector('.g-col-hit')"):
                pg.evaluate("() => document.querySelector('.g-lienzo').scrollIntoView({block:'center',behavior:'instant'})"); pg.wait_for_timeout(300)
                bb = pg.evaluate("() => { const c = [...document.querySelectorAll('.g-col-hit')]; const r = c[Math.floor(c.length/2)].getBoundingClientRect(); return [r.x + r.width/2, r.y + r.height/2]; }")
                pg.mouse.move(bb[0], bb[1]); pg.wait_for_timeout(500)
                out['puntero']['grafico'] = pg.evaluate("() => { const lz = document.querySelector('.g-lienzo'); const t = lz.querySelector('.g-tip'); return [lz.classList.contains('encima'), t ? t.textContent.replace(/\\s+/g,' ').trim() : '', document.querySelectorAll('.g-punto.activo').length]; }")
                pg.mouse.move(2, 2); pg.wait_for_timeout(300)
            if pg.evaluate("() => !!document.querySelector('.ehero-visual .producto')"):
                pg.evaluate("() => scrollTo({top:0,behavior:'instant'})"); pg.wait_for_timeout(300)
                bb = pg.evaluate("() => { const r = document.querySelector('.ehero-visual').getBoundingClientRect(); return [r.x + r.width*.9, r.y + r.height*.1]; }")
                pg.mouse.move(bb[0], bb[1]); pg.wait_for_timeout(1200)
                tr = pg.evaluate("() => getComputedStyle(document.querySelector('.ehero-visual .producto')).transform")
                out['puntero']['producto'] = tr != 'none'
                pg.mouse.move(2, 2); pg.wait_for_timeout(200)
        except Exception as e:
            out['puntero']['error'] = str(e)[:80]
    if w >= 800:
        pass  # ronda 4: la lista fija de selectores quedó reemplazada por SEL_HOVER (arriba)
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
    n = pg.evaluate("() => { window.__dt = [...document.querySelectorAll('details')].filter(d => d.getBoundingClientRect().width > 0).slice(0, 16); return __dt.length; }")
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
    import re as _re0
    def num_txt(t):
        m_ = _re0.search(r'-?\d+(?:[.,]\d+)?', (t or '').replace('.', '') if _re0.search(r'\d\.\d{3}', t or '') else (t or ''))
        return float(m_.group(0).replace(',', '.')) if m_ else None
    def numeros(x):   # [opacidad, números del transform, radio]
        return [x[1]] + [float(v) for v in _re0.findall(r'-?[\d.]+(?:e-?\d+)?', x[2])] + [float(v) for v in _re0.findall(r'-?[\d.]+', x[3] or '')]
    def rango_scr(k, j, q):
        vs = []
        for s_ in ma[max(0, k - 2):k + 3]:
            sc = s_.get('scr') or []
            if j < len(sc):
                nn = numeros(sc[j])
                if q < len(nn): vs.append(nn[q])
        return (min(vs), max(vs)) if vs else (float('-inf'), float('inf'))
    def en_ventana(k, key, y):
        if key not in _cache: _cache[key] = serie(ma, key)
        vs = [v for v in _cache[key][max(0, k - 2):k + 3] if v is not None]
        if not vs: return False
        lo, hi = min(vs), max(vs); mg = tol['var'] * max(1, abs(lo), abs(hi))
        return lo - mg <= y <= hi + mg
    ga = next((s_['figgeo'] for s_ in reversed(ma) if 'figgeo' in s_), None); gb = next((s_['figgeo'] for s_ in reversed(mb) if 'figgeo' in s_), None)
    if ga is not None and gb is not None and len(ga) == len(gb):
        for j, (x, y) in enumerate(zip(ga, gb)):
            malos = sum(1 for p, q in zip(x[1], y[1]) if abs(p - q) > 2) + abs(len(x[1]) - len(y[1]))
            # fig2 (r5 t4, K57): hilo.js mide el título con getBoundingClientRect en «load»+300 ms; si el título está dentro de
            # un .revela (translateY 28px → 0 en .9 s) lo agarra a mitad de la entrada y TODA la figura queda corrida en y
            # lo que le faltaba a la transición (gracias-gestion 1920: fuente 1,76 px, GHL 4,52 px; las dos dependen del
            # tiempo). Misma figura corrida en bloque ≤ 28 px = carrera de la fuente → informativo [layout], no [figuras].
            # Una figura dibujada para otra caja (mutación fig, I16.2) cambia formas y proporciones → sigue fallando.
            if malos and len(x[1]) == len(y[1]):
                d = [round(q - p, 2) for p, q in zip(x[1], y[1])]
                nz = {v for v in d if abs(v) > .01}
                if len(nz) == 1 and abs(next(iter(nz))) <= 28:
                    f('layout', f'fin: figura {j} (sección {x[0]}) corrida en bloque {next(iter(nz))} px (título a mitad de su .revela cuando hilo.js midió)'); continue
            if malos: f('figuras', f'fin: geometría de la figura {j} (sección {x[0]}): {malos} de {max(len(x[1]), len(y[1]))} números a más de 2 px')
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
        # r5 · figuras de hilo.js: mismas figuras y formas, alto de capa ±2 px, avance del trazo dentro de lo que la fuente
        # recorre en ±2 pasos (+0,08)
        fa, fb = a.get('fig'), b.get('fig')
        if fa is not None and fb is not None and asentada(r):
            if len(fa) != len(fb):
                if k == 0 or r == 'fin': f('figuras', f'{r}: {len(fa)} figuras de hilo.js vs {len(fb)}')
            else:
                for j, (x, y) in enumerate(zip(fa, fb)):
                    if x[2] != y[2] or abs(x[1] - y[1]) > 2:
                        f('figuras', f'{r}: figura {j} (sección {x[0]}) capa {x[1]} px, {x[2]} formas vs {y[1]} px, {y[2]} formas'); continue
                    vs = [s_['fig'][j][3] for s_ in ma[max(0, k - 2):k + 3] if s_.get('fig') and j < len(s_['fig'])]
                    if vs and not (min(vs) - .08 <= y[3] <= max(vs) + .08):
                        f('layout' if por_layout(x[0]) else 'figuras', f'{r}: figura {j} (sección {x[0]}) avance del trazo {x[3]} vs {y[3]}')
        # cuentas
        if [c[1] for c in a['cuentas']] != [c[1] for c in b['cuentas']] and r in ('fin', 'arriba'): f('cuentas', f'{r}: {a["cuentas"][:4]} vs {b["cuentas"][:4]}')
        # ronda 4: también a mitad de la cuenta (contadores que corren al entrar en pantalla): el número de B tiene que caer
        # dentro de lo que la fuente muestra en ±2 pasos (los contadores dependen del momento exacto en que entran).
        elif asentada(r) and len(a['cuentas']) == len(b['cuentas']):
            for j, (x, y) in enumerate(zip(a['cuentas'], b['cuentas'])):
                ny = num_txt(y[1])
                if ny is None or x[1] == y[1]: continue
                vs = [num_txt(s_['cuentas'][j][1]) for s_ in ma[max(0, k - 2):k + 3] if j < len(s_['cuentas'])]
                vs = [v for v in vs if v is not None]
                if vs and not (min(vs) - .02 * max(1, abs(max(vs))) <= ny <= max(vs) + .02 * max(1, abs(max(vs)))):
                    f('layout' if por_layout(x[0]) else 'cuentas', f'{r}: contador {j} (sección {x[0]}) {x[1]!r} vs {y[1]!r}')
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
        # ronda 4 · estilos que el scroll escribe (o.scr): cada número de B dentro del rango que la fuente recorre en ±2
        # pasos (mismo criterio que las vars), opacidad ±tol['opacidad'] y transform/radio ±tol['var'] relativo.
        sa, sb = a.get('scr'), b.get('scr')
        if sa is not None and sb is not None and asentada(r):
            if len(sa) != len(sb):
                if k == 0 or r == 'fin': f('scroll', f'{r}: {len(sa)} nodos animados por scroll vs {len(sb)}')
            else:
                for j, (x, y) in enumerate(zip(sa, sb)):
                    vx, vy = numeros(x), numeros(y)
                    if len(vx) != len(vy):
                        f('layout' if por_layout(x[0]) else 'scroll', f'{r}: nodo {j} (sección {x[0]}) {x[1:]} vs {y[1:]}'); continue
                    ok = True
                    for q, (u, w) in enumerate(zip(vx, vy)):
                        lo, hi = rango_scr(k, j, q)
                        mg = (tol['opacidad'] if q == 0 else tol['var'] * max(1, abs(lo), abs(hi)))
                        if not (lo - mg <= w <= hi + mg): ok = False; break
                    if not ok: f('layout' if por_layout(x[0]) else 'scroll', f'{r}: nodo {j} (sección {x[0]}) {x[1:]} vs {y[1:]}')
        an_a, an_b = a['anims'], b['anims']
        for nm in set(an_a) | set(an_b):
            if nm.startswith('tr:'): continue
            if (an_a.get(nm, 0) > 0) != (an_b.get(nm, 0) > 0) and r in ('carga+2000', 'fin', 'arriba'): f('anim', f'{r}: @keyframes {nm} corriendo {an_a.get(nm, 0)} vs {an_b.get(nm, 0)}')
        for c, v in a['clases'].items():
            if c in ('visto', 'escondido', 'cambia', 'hecha', 'activa'): continue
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
    elif not ((A.get('inter') or {}).get('lienzo2d') is not None and (B.get('inter') or {}).get('lienzo2d') is not None):
        for i, (x, y) in enumerate(zip(ka, kb)):   # corridas viejas sin lienzo2d: criterio de antes
            if (x > 1) != (y > 1): f('canvas', f'canvas #{i} anima: {x > 1} vs {y > 1}')
    # t8 (V44): lienzos 2D medidos centrados en pantalla (canvas_vivo): misma sección y mismo «se mueve»
    la, lb = (A.get('inter') or {}).get('lienzo2d'), (B.get('inter') or {}).get('lienzo2d')
    if la is not None and lb is not None:
        if [x[0] for x in la] != [y[0] for y in lb]: f('canvas', f'lienzos 2D por sección {[x[0] for x in la]} vs {[y[0] for y in lb]}')
        else:
            for i, (x, y) in enumerate(zip(la, lb)):
                if x[1] != y[1]: f('canvas', f'lienzo 2D #{i} (sección {x[0]}) se mueve a la vista: {x[1]} vs {y[1]} (cuadros distintos {x[2]} vs {y[2]})')
    import re as _re1
    ia, ib = A.get('inter') or {}, B.get('inter') or {}
    for x, y in zip(ia.get('hover', []), ib.get('hover', [])):
        if x[1] == 'error' or y[1] == 'error': continue
        cambia_a = x[1] != x[2]; cambia_b = y[1] != y[2]
        if cambia_a != cambia_b: f('hover', f'hover {x[0]}: cambia {cambia_a} vs {cambia_b} ({x[2][:3]} vs {y[2][:3]})')
        # r5 · además, el estado al que LLEGA (700 ms con el puntero encima) tiene que ser el de la fuente, no solo «cambia»:
        # medido en el termómetro real, `.escala>.tramo:hover` queda con fondo transparente en GHL y rgba(4,24,52,.26) en la
        # fuente (la regla `body .escala>.tramo:hover` pierde la especificidad de `body` al reescribirse). Números a 1 decimal.
        elif cambia_a and cambia_b:
            # mismo texto salvo los números; cada número a ≤ 0,05 (opacidad) o ≤ 0,5 (px, canales de color: un alfa
            # .26 contra 0 cae afuera). Fuente contra sí misma: translate 5,942 contra 5,963 al mismo hover.
            def igual(u, v, k):
                nu, nv = _re1.findall(r'-?\d+(?:\.\d+)?(?:e-?\d+)?', str(u)), _re1.findall(r'-?\d+(?:\.\d+)?(?:e-?\d+)?', str(v))
                if _re1.sub(r'-?\d+(?:\.\d+)?(?:e-?\d+)?', '#', str(u)) != _re1.sub(r'-?\d+(?:\.\d+)?(?:e-?\d+)?', '#', str(v)) or len(nu) != len(nv): return False
                t = .05 if k == 0 else .5
                return all(abs(float(p) - float(q)) <= t for p, q in zip(nu, nv))
            dif = [k for k in range(min(len(x[2]), len(y[2]))) if not igual(x[2][k], y[2][k], k)]
            if dif: f('hover', f'hover {x[0]}: llega a otro estado ({", ".join(["opacidad", "transform", "sombra", "fondo", "color", "borde"][k] for k in dif)}): {[x[2][k] for k in dif]} vs {[y[2][k] for k in dif]}')
    if len(ia.get('hover', [])) != len(ib.get('hover', [])): f('hover', f'elementos con hover {len(ia.get("hover", []))} vs {len(ib.get("hover", []))}')
    ha, hb = dict((x[0], x[1]) for x in ia.get('hsel', [])), dict((x[0], x[1]) for x in ib.get('hsel', []))
    for sel in set(ha) | set(hb):
        if (sel in ha) != (sel in hb): f('hover', f'selector con hover {sel!r}: {ha.get(sel, 0)} nodos vs {hb.get(sel, 0)}')
    # r5 · foco con teclado: para cada texto que recibe foco en los dos lados (mismo orden relativo), el mismo estilo de foco
    fa_, fb_ = ia.get('foco'), ib.get('foco')
    if fa_ is not None and fb_ is not None:
        db_ = {}
        for x in fb_: db_.setdefault(x[0], []).append(x)
        usados, malos, faltan = {}, [], []
        for x in fa_:
            k_ = usados.get(x[0], 0); usados[x[0]] = k_ + 1
            ys = db_.get(x[0], [])
            if k_ >= len(ys): faltan.append(x[0]); continue
            if ys[k_][1:] != x[1:]: malos.append(f'{x[0]!r}: {x[1:]} vs {ys[k_][1:]}')
        if malos: f('foco', f'estilo de foco distinto en {len(malos)}: ' + ' | '.join(malos[:3]))
        if len(faltan) > max(2, len(fa_) // 5): f('foco', f'{len(faltan)} de {len(fa_)} focos de la fuente no aparecen en B: {faltan[:4]}')
    wa, wb = ia.get('webgl') or [], ib.get('webgl') or []
    if [x for x in wa if x and x[0] != 'error'] != [x for x in wb if x and x[0] != 'error']:
        f('webgl', f'lienzos WebGL que se mueven (sección, cambia): {wa} vs {wb}')
    if ia.get('puntero') != ib.get('puntero'): f('puntero', f'puntero JS (gráfico / producto) {ia.get("puntero")} vs {ib.get("puntero")}')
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
        srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(MU_PUERTO), '--bind', '127.0.0.1'], cwd=str(CASO.SITIO),
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1.5)
    total = []
    with sync_playwright() as p:
        b = p.chromium.launch(channel='msedge', args=['--autoplay-policy=no-user-gesture-required'])
        try:   # r5 · I16.3: carga descartable para calentar la caché de la fuente (fuentes de Google en frío)
            _c = b.new_context(); _p = _c.new_page(); _p.goto(uf, wait_until='load', timeout=60000); _p.wait_for_timeout(800); _c.close()
        except Exception:
            pass
        for w in [int(x) for x in a.anchos.split(',')]:
            h = 950 if w > 800 else 844
            res = {}
            def lado_(lado, url, mut):
                ctx = b.new_context(viewport={'width': w, 'height': h}, reduced_motion='reduce' if a.reducido else 'no-preference',
                                    has_touch=w < 800, is_mobile=w < 800)
                pg = ctx.new_page()
                r_ = recorrer(pg, url + ('&' if '?' in url else '?') + 'c=%d' % time.time(), mut, a.reducido,
                              (res['A']['inter'].get('sels') if lado == 'B' else None))
                ctx.close(); return r_
            for lado, url, mut in (('A', uf, None), ('B', ub, a.mutar)):
                res[lado] = lado_(lado, url, mut)
            fall = comparar(res['A'], res['B'], tol)
            # r5 · la FUENTE no siempre hace lo mismo (medido 29/11 en kit: el ScrollTrigger del recorrido queda con start
            # 1182 o 1018 según si el refresh de «load» cae antes o después de que el héroe baje 164 px; la ola de la
            # consulta cambia en consecuencia). Si B falla en movimiento, se vuelve a recorrer la fuente y vale la corrida
            # de la fuente más parecida a B: B tiene que hacer algo que la fuente hace. B nunca se repite (una mutación
            # sigue fallando porque ninguna corrida de la fuente la hace).
            mov_ = lambda fl: [x for x in fl if x[0] != 'layout']
            res['intentos_fuente'] = 1
            for _ in range(int(os.environ.get('MU_REINTENTOS', '2'))):
                if not mov_(fall): break
                a2 = lado_('A', uf, None); f2 = comparar(a2, res['B'], tol); res['intentos_fuente'] += 1
                if len(mov_(f2)) < len(mov_(fall)): res['A'], fall = a2, f2
            etq = f'{a.pagina}-{w}' + ('-rm' if a.reducido else '') + (f'-mut-{a.mutar}' if a.mutar else '') + (f'-vs-{a.contra}')
            (sal / f'{etq}.json').write_text(json.dumps(res, ensure_ascii=False), encoding='utf-8')
            print(f'== {etq}: {len(fall)} fallas · listo B {res["B"]["t_listo"]} ms · muestras {len(res["A"]["muestras"])}/{len(res["B"]["muestras"])} · fuente recorrida {res["intentos_fuente"]} vez/veces')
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
