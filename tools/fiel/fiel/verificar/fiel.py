"""VERIFICADOR de la ruta FIEL (ADICIO -> GHL). Solo lectura sobre GHL.

Compara cada página fuente (servida localmente desde FIEL_SITIO) con su borrador GHL
(preview pública) a 1920/768/390 y decide las puertas del BRIEF-MAESTRO:

  P1 píxel        bloques superiores emparejados por orden, diff de píxeles por bloque
  P2 cajas/líneas textos (emparejados por texto) e imágenes (por orden) relativos a su bloque, rectángulos de línea
  P3 contraste    medido en píxeles bajo cada texto (captura con texto transparente); B >= A - 0,1
  P4 movimiento   SIN MEDIR mientras no exista el muestreador de MOVIMIENTO; el chequeo provisorio
                  de acá solo puede dar FALLA (animaciones / GSAP / ScrollTrigger / energía por bloque
                  que faltan), nunca PASA.
  P5 interacción  anclas (destino existe, mismo titular, no queda bajo el nav: elementFromPoint),
                  enlaces internos -> slug GHL esperado (CONTRATO C1), menú móvil a 768/390 (abre,
                  Escape, cierra), acordeones (clic / Enter / Espacio). Nunca envía formularios.
  P6/P7 editor    ver fiel_editor.py (solo con lock y página marcada «listo para verificar»).
  P8 higiene      consola, hosts viejos / rutas locales, textos de plantilla, title/description/lang,
                  H1/H2 frente a la fuente, ids duplicados.

Uso:
  uv run -q --with playwright --with pillow --with numpy python fiel.py <pagina|todas|a,b,c>
      [--anchos 1920,768,390] [--superficie preview] [--salida DIR] [--sin-p4]
  Prueba contra verdad conocida (lado B = la propia fuente, opcionalmente mutada):
      ... fiel.py gracias-gestion --contra fuente [--mutar corrido,fondo,anim,enlace,texto,contraste,higiene]
"""
import argparse, datetime as dt, functools, http.server, io, json, re, socketserver, sys, threading, time
from pathlib import Path
from urllib.parse import urljoin, urlsplit, unquote

import numpy as np
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

AQUI = Path(__file__).resolve().parent
P = AQUI.parents[1]                      # raíz de trabajo (tools/fiel)
import sys as _s; _s.path.insert(0, str(Path(__file__).resolve().parents[2] / 'comun')); import caso as CASO  # noqa: E402  datos del caso (paginas.json / FIEL_*), ver comun/caso.py
SITIO = CASO.SITIO
import os
PUERTO = int(os.environ.get('FV_PUERTO', '18912'))
ORIGEN = f'http://127.0.0.1:{PUERTO}/'

PAGINAS = CASO.PAGINAS   # nombre: (archivo fuente, pageId GHL), de paginas.json
PROTEGIDAS = CASO.PROTEGIDAS
ALTOS = {1920: 950, 768: 1024, 390: 844}

# archivo fuente -> slug GHL (fuentes.json + alias de la home)
FILE2SLUG = {s['file'].replace('\\', '/'): s['slug'] for s in json.loads((P / 'fuentes.json').read_text(encoding='utf-8'))}
FILE2SLUG.setdefault('home/index.html', '/home')

# ---------------------------------------------------------------- umbrales (calibrados con fuente vs fuente)
TOL_CANAL = 32          # diferencia por canal que cuenta como píxel distinto
P1_MAX_PCT = 0.30       # % de píxeles distintos por bloque
P1_MAX_DH = 2           # px de diferencia de alto/ancho de bloque
P2_TOL = 2              # px en cajas relativas al bloque
P3_MARGEN = 0.10        # B >= A - 0,1
# errores que trae el captcha de Cloudflare del formulario nativo de GHL (medido: una preview sin formulario no los tiene)
RUIDO_PLATAFORMA = re.compile(r'challenges\.cloudflare|turnstile|^%c%[do] font-size:0|hagen\.challenges|brunhild|Private Access Token|data:,.*Content Security Policy')
PLANTILLA = ['lorem ipsum', 'add a title here', 'add your subheadline', 'button text', 'texto del botón',
             'your headline', 'add a description', 'click here to edit']
PROHIBIDOS = [r'vercel\.app', r'127\.0\.0\.1', r'localhost:', r'file:///', r'C:[/\\]Users', r'(?:src|href)="\.\./']

# ---------------------------------------------------------------- mutaciones para la prueba contra verdad conocida
MUTACIONES = {
    # un titular corrido 5 px (segundo bloque principal)
    'corrido': "(() => {const h=[...document.querySelectorAll('main > section h2')][0]; if(h){h.style.position='relative'; h.style.top='5px'}; return !!h})()",
    # color de fondo cambiado en un bloque (tercer bloque)
    'fondo': "(() => {const s=document.querySelectorAll('main > section')[2]; if(s){s.style.backgroundImage='none'; s.style.backgroundColor='rgb(255,200,120)'}; return !!s})()",
    # una animación borrada (la primera animación CSS que esté corriendo)
    'anim': "(() => {const B=window.__fv.bloques(); const b=B[1]; if(!b) return false; const st=document.createElement('style'); st.textContent='.fv-quieto,.fv-quieto *,.fv-quieto *::before,.fv-quieto *::after{animation:none!important;transition:none!important}'; document.head.appendChild(st); b.classList.add('fv-quieto'); b.querySelectorAll('video').forEach(v=>{v.pause(); v.removeAttribute('autoplay'); v.style.visibility='hidden'}); b.querySelectorAll('canvas').forEach(c=>c.style.visibility='hidden'); return 'bloque 1 quieto'})()",
    # un enlace roto (primer ancla interna a destino inexistente)
    'enlace': "(() => {const a=[...document.querySelectorAll('a[href^=\"#\"]')].find(a=>a.getAttribute('href').length>1); if(a) a.setAttribute('href','#no-existe-mutado'); return a?a.textContent.trim():false})()",
    # un texto cambiado (primer párrafo del segundo bloque)
    'texto': "(() => {const p=document.querySelectorAll('main > section')[1]?.querySelector('p'); if(p) p.textContent='TEXTO MUTADO POR EL VERIFICADOR'; return !!p})()",
    # una sección con contraste roto (texto blanco sobre su fondo claro): la ÚLTIMA section (cierre)
    'contraste': "(() => {const s=[...document.querySelectorAll('main > section')].at(1); if(!s) return false; s.querySelectorAll('*').forEach(e=>e.style.setProperty('color','rgb(250,250,250)','important')); s.style.setProperty('color','rgb(250,250,250)','important'); return true})()",
    # higiene: error de consola + host viejo
    # D1 (prueba): un widget conectado falso de 30 px en fila propia (ancho completo) al principio del bloque 2: corre 30 px todo lo de abajo
    'widget': "(() => {if(document.getElementById('calendar-FVPRUEBA30')) return 'ya'; const s=document.querySelectorAll('main > section')[1]; const h=s&&(s.querySelector(':scope > .fila')||s.firstElementChild); if(!h) return false; const f=document.createElement('div'); f.className='fz-widget-fila c-row'; f.style.cssText='display:block;margin:0;padding:0;height:30px'; const c=document.createElement('div'); c.id='calendar-FVPRUEBA30'; c.className='c-calendar'; const w=document.createElement('div'); w.className='fz-widget'; w.style.cssText='height:30px;background:rgb(30,120,200);color:#fff'; w.textContent='Calendario de prueba'; c.appendChild(w); f.appendChild(c); h.before(f); return 'widget 30px (fila propia arriba de la primera fila)'})()",

    # D1 (prueba): además del widget, el texto que sigue queda corrido 5 px más (lo que el corrimiento del widget NO explica)
    'widget5': "(() => {const s=document.querySelectorAll('main > section')[1]; const w=document.getElementById('calendar-FVPRUEBA30'); if(!w) return false; const n=[...s.querySelectorAll('p,h3,a,li')].find(e=>w.compareDocumentPosition(e)&Node.DOCUMENT_POSITION_FOLLOWING && !w.contains(e)); if(n){n.style.position='relative'; n.style.top='5px'}; return n?n.textContent.trim().slice(0,30):false})()",
    # D7 (prueba, Home contacto): el formulario maqueta de la columna se reemplaza EN SU LUGAR por un widget conectado falso 60 px más alto
    'widget7': "(() => {if(document.getElementById('form-FVPRUEBA7')) return 'ya'; const m=document.querySelector('.s-contacto form[data-maqueta]'); if(!m) return false; const h=m.getBoundingClientRect().height; m.removeAttribute('data-maqueta'); m.id='form-FVPRUEBA7'; m.classList.add('c-form'); [...m.children].forEach(c=>c.style.setProperty('visibility','hidden','important')); m.style.position='relative'; const w=document.createElement('div'); w.className='fz-widget'; w.style.cssText='position:absolute;left:0;top:0;right:0;bottom:0;background:rgb(30,120,200)'; m.appendChild(w); const r=document.createElement('div'); r.style.cssText='height:60px'; m.appendChild(r); return 'widget en el lugar de la maqueta '+Math.round(m.getBoundingClientRect().height)+' px (maqueta '+Math.round(h)+')'})()",
    # D7 (prueba): el widget en la columna con el MISMO alto que la maqueta (verdad conocida: tiene que dar 0)
    'widget7igual': "(() => {if(document.getElementById('form-FVPRUEBA7')) return 'ya'; const m=document.querySelector('.s-contacto form[data-maqueta]'); if(!m) return false; const h=m.getBoundingClientRect().height; m.removeAttribute('data-maqueta'); m.id='form-FVPRUEBA7'; m.classList.add('c-form'); [...m.children].forEach(c=>c.style.setProperty('visibility','hidden','important')); m.style.position='relative'; const w=document.createElement('div'); w.className='fz-widget'; w.style.cssText='position:absolute;left:0;top:0;right:0;bottom:0;background:rgb(30,120,200)'; m.appendChild(w); const r=document.createElement('div'); r.style.cssText='height:0px'; m.appendChild(r); return 'widget en el lugar de la maqueta, mismo alto '+Math.round(m.getBoundingClientRect().height)+' px (maqueta '+Math.round(h)+')'})()",
    # D7 (prueba): además, el titular de la columna vecina corrido 5 px (tiene que fallar)
    'widget7corrido': "(() => {const h=document.querySelector('.s-contacto h2'); if(!h) return false; h.style.position='relative'; h.style.top='5px'; return h.textContent.trim()})()",
    # D7 (prueba): el widget en fila propia debajo de la fila (lo que D7 prohíbe cuando la maqueta va en columna)
    'widget7fila': "(() => {const m=document.querySelector('.s-contacto form[data-maqueta]'); if(!m) return false; const h=m.getBoundingClientRect().height; const fila=m.closest('.fila'); const f=document.createElement('div'); f.className='fz-widget-fila c-row'; f.style.cssText='display:block;margin:0;padding:0'; const c=document.createElement('div'); c.id='form-FVPRUEBA7'; c.className='c-form'; const w=document.createElement('div'); w.className='fz-widget'; w.style.cssText='height:'+h+'px;background:rgb(30,120,200)'; c.appendChild(w); f.appendChild(c); m.remove(); fila.after(f); return 'widget en fila propia '+Math.round(h)+' px'})()",
    'higiene': "(() => {console.error('error mutado'); const a=document.createElement('a'); a.href='https://prueba-vieja.vercel.app/x'; a.textContent='x'; document.querySelector('footer')?.appendChild(a); return true})()",
}

# ---------------------------------------------------------------- JS
JS_LIB = r"""
window.__fv = (() => {
  // Métodos NATIVOS capturados antes de que corra la página (init script): la isla v4 (M06) envuelve
  // getBoundingClientRect/getClientRects para que los display:contents tengan caja; la vara mide con los nativos.
  const gBCR = Element.prototype.getBoundingClientRect, gCR = Element.prototype.getClientRects;
  const BCR = e => gBCR.call(e);
  window.__fvBCR = BCR; window.__fvCR = e => gCR.call(e);
  const norm = t => (t||'').replace(/\s+/g,' ').trim();
  const visible = e => { if(!e.getBoundingClientRect) return false; let r=BCR(e);
     if ((r.width<1 || r.height<1) && getComputedStyle(e).display === 'contents') {   // display:contents no tiene caja: medir su contenido
        const rg=document.createRange(); rg.selectNodeContents(e); r=rg.getBoundingClientRect();
        if (r.width<1 || r.height<1) return false;
        let p=e.parentElement; while (p && getComputedStyle(p).display === 'contents') p=p.parentElement;
        return !p || !p.checkVisibility || p.checkVisibility({opacityProperty:true, visibilityProperty:true}); }
     if (r.width<1 || r.height<1) return false;
     if (e.checkVisibility && !e.checkVisibility({opacityProperty:true, visibilityProperty:true})) return false; return true; };
  function bloques(){
    let b = [...document.querySelectorAll('.c-section')];
    if (b.length) b = b.filter(e => !e.parentElement.closest('.c-section'));
    else b = [...document.querySelectorAll('body > header, header.s-nav, main > section, body > section, body > footer, footer.s-pie')]
            .filter((e,i,a)=>a.indexOf(e)===i).filter(e => !e.parentElement.closest('main > section, header, footer'));
    return b.filter(e => { const r=e.getBoundingClientRect(); return r.height>0 && r.width>0; })
            .sort((a,c)=> (a.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING) ? -1 : 1);
  }
  const caja = e => { let r=BCR(e);
    if ((r.width<1 || r.height<1) && getComputedStyle(e).display === 'contents') {
      // sin caja propia: la del primer ancestro con caja si contiene solo este texto (envoltorio GHL), si no la del contenido
      let a=e.parentElement; while (a && getComputedStyle(a).display === 'contents') a=a.parentElement;
      if (a && norm(a.innerText) === norm(e.innerText)) r=BCR(a);
      else { const rg=document.createRange(); rg.selectNodeContents(e); r=rg.getBoundingClientRect(); } }
    return [r.left+scrollX, r.top+scrollY, r.width, r.height]; };
  return {norm, visible, bloques, caja, BCR};
})();
"""

JS_EXTRAER = r"""(() => {
  const {norm, visible, bloques, caja} = window.__fv;
  const B = bloques();
  const bi = e => B.findIndex(b => b.contains(e));
  const rel = (bx, x) => [x[0]-bx[0], x[1]-bx[1], x[2], x[3]].map(v=>Math.round(v*10)/10);
  const bcajas = B.map(caja);
  const bloq = B.map((b,i) => ({i, tag:b.tagName, id:b.id, cls:b.className.toString().slice(0,140), box:bcajas[i].map(Math.round),
      h: norm((b.querySelector('h1,h2,h3')||{}).innerText).slice(0,90),
      bg: getComputedStyle(b).backgroundColor, bgi: getComputedStyle(b).backgroundImage.slice(0,120)}));
  // D1 (ronda 2): widgets conectados de GHL (calendario/formulario nativos, marcados .fz-widget por el compilador) y,
  // en la fuente, los formularios maqueta (form[data-maqueta]) que esos widgets reemplazan. Fila = banda vertical.
  const bandas = [], bandaEl = [];
  const addB = (el, tipo, id, wbox) => { if (!el || bandaEl.includes(el) || !visible(el)) return; const i = bi(el); if (i < 0) return;
     const r = el.getBoundingClientRect(), cs = getComputedStyle(el), bx = bcajas[i];
     const mt = Math.max(0, parseFloat(cs.marginTop)||0), mb = Math.max(0, parseFloat(cs.marginBottom)||0);
     bandaEl.push(el); bandas.push({b:i, tipo, id, fila: el.className.toString().slice(0,80), propia: el.classList.contains('fz-widget-fila'),
        y0: Math.round((r.top+scrollY-bx[1]-mt)*10)/10, y1: Math.round((r.bottom+scrollY-bx[1]+mb)*10)/10,
        x0: Math.round((r.left+scrollX-bx[0])*10)/10, x1: Math.round((r.right+scrollX-bx[0])*10)/10,
        caja: (wbox||el).getBoundingClientRect ? [Math.round((wbox||el).getBoundingClientRect().width), Math.round((wbox||el).getBoundingClientRect().height)] : null,
        k: el.classList.contains('fz-widget-fila') ? sangria(el, B[i], r.top) : 0}); };
  // I16 (ronda 5): sangría de la sombra (box-shadow no inset) de un elemento del bloque que termina justo en el borde de arriba
  // de la fila del widget: en la fuente esa sangría cae sobre el fondo; en GHL sobre el borde del widget. El corte D1 se corre k px.
  function sangria(fila, blq, top) { let k = 0;
    for (const e of blq.querySelectorAll('*')) { if (fila.contains(e) || e.contains(fila)) continue;
      const bs = getComputedStyle(e).boxShadow; if (!bs || bs === 'none') continue;
      const rb = e.getBoundingClientRect(); if (Math.abs(rb.bottom - top) > 1.5 || rb.width < 1) continue;
      for (const sh of bs.split(/,(?![^(]*\))/)) { if (/inset/.test(sh)) continue;
        const n = (sh.replace(/rgba?\([^)]*\)/g, '').match(/-?[\d.]+px/g) || []).map(parseFloat);
        if (n.length < 2) continue; const v = (n[1] || 0) + (n[2] || 0) + (n[3] || 0); if (v > k) k = v; } }
    return k > 0 ? Math.ceil(k) + 2 : 0; }
  document.querySelectorAll('.c-calendar .fz-widget, .c-form .fz-widget').forEach(w => {
     const wr = w.closest('.c-calendar, .c-form');
     addB(w.closest('.fz-widget-fila') || wr, wr.classList.contains('c-calendar') ? 'calendario' : 'formulario', wr.id || '', wr); });
  document.querySelectorAll('form[data-maqueta]').forEach(f => addB(f, 'maqueta', f.id || f.getAttribute('aria-labelledby') || '', f));
  const wbi = e => bandaEl.findIndex(x => x.contains(e));
  const textos = [];
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
  const saltar = new Set(['SCRIPT','STYLE','NOSCRIPT','svg','SVG','TEMPLATE','IFRAME','OPTION','TITLE']);
  for (let e = tw.currentNode; e; e = tw.nextNode()) {
    if (saltar.has(e.tagName) || e.closest('svg,script,style,noscript,template')) continue;
    const directo = [...e.childNodes].some(n => n.nodeType===3 && n.textContent.trim());
    if (!directo || !visible(e)) continue;
    const i = bi(e); if (i < 0) continue;
    const s = getComputedStyle(e);
    const rg = document.createRange(); rg.selectNodeContents(e);
    const lineas = [];
    for (const r of rg.getClientRects()) { if (r.width<1||r.height<1) continue;
      const y=Math.round(r.top+scrollY); const L=lineas.find(l=>Math.abs(l[1]-y)<4);
      if (L){ const x1=Math.min(L[0],r.left+scrollX), x2=Math.max(L[0]+L[2], r.right+scrollX); L[0]=x1; L[2]=x2-x1; L[3]=Math.max(L[3],r.height);} 
      else lineas.push([r.left+scrollX, y, r.width, r.height]); }
    // GHL pone las clases de la fuente en el envoltorio div.text-output (BRIEF-MAESTRO); si ese envoltorio contiene solo este texto, su caja también cuenta
    const tox = e.closest('.text-output'); const boxw = (tox && tox !== e && norm(tox.innerText) === norm(e.innerText)) ? rel(bcajas[i], caja(tox)) : null;
    textos.push({k: norm(e.innerText).slice(0,200), tag:e.tagName, b:i, box: rel(bcajas[i], caja(e)), boxw, abs: caja(e).map(Math.round),
      lineas: lineas.map(l => rel(bcajas[i], l)), labs: lineas.map(l=>l.map(Math.round)),
      cod: !!e.closest('.c-custom-code'), wb: wbi(e), color: s.color, fill: s.webkitTextFillColor, fs: parseFloat(s.fontSize), fw: parseInt(s.fontWeight)||400, ff: s.fontFamily.slice(0,60)});
  }
  const imgs = [...document.images].filter(visible).map(e => ({b:bi(e), box: bi(e)>=0? rel(bcajas[bi(e)], caja(e)):caja(e), src:(e.currentSrc||e.src).split('?')[0].slice(-90), nat:e.naturalWidth, wb: wbi(e)})).filter(x=>x.b>=0);
  const mascaras = [...document.querySelectorAll('canvas,video,iframe')].filter(visible).map(e => ({b:bi(e), tag:e.tagName, box: bi(e)>=0? rel(bcajas[bi(e)], caja(e)):caja(e)})).filter(x=>x.b>=0);
  const enlaces = [...document.querySelectorAll('a[href]')].map(a => ({t: norm(a.innerText||a.getAttribute('aria-label')||a.querySelector('img')?.alt||'').slice(0,80), href:a.getAttribute('href'), abs:a.href, vis: visible(a), b: bi(a)}));
  const ids = {}; document.querySelectorAll('[id]').forEach(e => ids[e.id] = (ids[e.id]||0)+1);
  const meta = n => document.querySelector(`meta[name="${n}"]`)?.content || '';
  const hs = t => [...document.querySelectorAll(t)].filter(visible).map(h => norm(h.innerText)).filter(Boolean);
  // D3: un id duplicado es «nativo» si TODOS sus elementos viven dentro del DOM que GHL genera para un formulario nativo
  const dupx = Object.entries(ids).filter(([k,v])=>v>1).map(([k,v]) => ({k, v,
      nat: [...document.querySelectorAll('[id]')].filter(e => e.id === k).every(e => !!e.closest('.c-form .fz-widget, .c-form [data-ghl-form-element]'))}));
  return {bloques: bloq, textos, imgs, mascaras, enlaces, bandas, dupx, dup: Object.entries(ids).filter(([k,v])=>v>1).map(([k,v])=>k+'×'+v),
    title: document.title, description: meta('description'), robots: meta('robots'), lang: document.documentElement.lang,
    canonical: document.querySelector('link[rel=canonical]')?.href || '', ld: document.querySelectorAll('script[type="application/ld+json"]').length,
    h1: hs('h1'), h2: hs('h2'), sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
    alto: document.documentElement.scrollHeight, w: innerWidth};
})()"""

JS_ASENTAR = r"""(() => { let n=0; for (const a of document.getAnimations()) { try { const t=a.effect?.getComputedTiming?.();
   if (t && isFinite(t.endTime)) a.finish(); else { a.pause(); a.currentTime = 0; } n++; } catch(e) { try{a.pause()}catch(_){} } } return n; })()"""

JS_ANIM = r"""(() => { const {bloques} = window.__fv; const B=bloques(); const bi=e=>B.findIndex(b=>b.contains(e));
  const lista = document.getAnimations().map(a => ({n: a.animationName || (a.transitionProperty ? 'transition:'+a.transitionProperty : 'web'), b: a.effect?.target ? bi(a.effect.target) : -1, st: a.playState}));
  let tw=0, st=0; try { tw = window.gsap ? window.gsap.globalTimeline.getChildren(true,true,true).length : 0 } catch(e){}
  try { st = window.ScrollTrigger ? window.ScrollTrigger.getAll().length : 0 } catch(e){}
  return {lista, gsap: !!window.gsap, tweens: tw, st, nb: B.length}; })()"""


# ---------------------------------------------------------------- utilidades
def servidor():
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k): pass
    h = functools.partial(Q, directory=str(SITIO))
    class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True; allow_reuse_address = True
    s = S(('127.0.0.1', PUERTO), h)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def lum(rgb):
    def c(v):
        v = v / 255
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    return .2126 * c(rgb[0]) + .7152 * c(rgb[1]) + .0722 * c(rgb[2])


def color(s):
    n = [float(x) for x in re.findall(r'[\d.]+', s or '')]
    if len(n) < 3: return None
    a = n[3] if len(n) > 3 else 1.0
    return n[:3], a


def ratio(l1, l2):
    a, b = max(l1, l2), min(l1, l2)
    return (a + .05) / (b + .05)


def recorrer(pg, vh):
    alto = pg.evaluate('document.documentElement.scrollHeight')
    y = 0
    while y < alto:
        pg.evaluate(f'window.scrollTo(0,{y})'); pg.wait_for_timeout(140)
        y += int(vh * 0.7)
        alto = pg.evaluate('document.documentElement.scrollHeight')
    pg.evaluate('window.scrollTo(0, document.documentElement.scrollHeight)'); pg.wait_for_timeout(500)
    while y > 0:
        y -= int(vh * 1.5); pg.evaluate(f'window.scrollTo(0,{max(0, y)})'); pg.wait_for_timeout(60)
    pg.evaluate('window.scrollTo(0,0)'); pg.wait_for_timeout(700)


def preparar(pg, vh, reduce):
    pg.evaluate('document.fonts && document.fonts.ready.then(()=>1)')
    recorrer(pg, vh)
    pg.evaluate("""Promise.race([Promise.all([...document.images].map(i => i.decode ? i.decode().catch(()=>0) : 0)), new Promise(r=>setTimeout(r,8000))])""")
    pg.evaluate('document.fonts && document.fonts.ready.then(()=>1)')
    pg.wait_for_timeout(600)
    if reduce:
        pg.evaluate(JS_ASENTAR); pg.wait_for_timeout(300); pg.evaluate(JS_ASENTAR)
    pg.evaluate('window.scrollTo(0,0)'); pg.wait_for_timeout(500)


def captura(pg):
    return np.asarray(Image.open(io.BytesIO(pg.screenshot(full_page=True, animations='disabled' if False else 'allow'))).convert('RGB')).astype(np.int16)


def emparejar_textos(ta, tb):
    """Empareja textos fuente/GHL. (1) primero TODOS los pares por (bloque, texto) en orden;
    (2) recién después los sueltos (mismo texto en otro bloque), y solo si los dos son maqueta/widget
    (wb >= 0) o los dos no. Así un texto de maqueta no se lleva el texto real de otro bloque (I11, R5)."""
    from collections import defaultdict, deque
    cola, sueltos = defaultdict(deque), defaultdict(deque)
    for j, t in enumerate(tb):
        cola[(t['b'], t['k'])].append(j); sueltos[t['k']].append(j)
    pares, usados, resto = [], set(), []
    for i, t in enumerate(ta):
        q = cola.get((t['b'], t['k']))
        while q and q[0] in usados: q.popleft()
        if q:
            j = q.popleft(); usados.add(j); pares.append((i, j))
        else:
            resto.append(i)
    falta = []
    for i in resto:
        t = ta[i]; ok = None
        for j in (sueltos.get(t['k']) or ()):
            if j in usados: continue
            if (t.get('wb', -1) >= 0) == (tb[j].get('wb', -1) >= 0): ok = j; break
        if ok is None: falta.append(i)
        else: usados.add(ok); pares.append((i, ok))
    pares.sort()
    sobra = [j for j in range(len(tb)) if j not in usados]
    return pares, falta, sobra


# ---------------------------------------------------------------- slugs (CONTRATO C1)
def slug_esperado(href, archivo_fuente, ids_destino_fuente=None):
    if href is None: return None
    if href.startswith(('mailto:', 'tel:', 'javascript:')): return href
    base = ORIGEN + archivo_fuente
    u = urlsplit(urljoin(base, href))
    if u.netloc != f'127.0.0.1:{PUERTO}':
        return href  # externo: igual
    ruta = unquote(u.path).lstrip('/')
    if ruta == '' or ruta.endswith('/'): ruta += 'index.html'
    frag = ('#section-' + u.fragment) if u.fragment else ''
    if ruta == archivo_fuente:
        return frag or '/' + FILE2SLUG.get(ruta, '?').lstrip('/')
    slug = FILE2SLUG.get(ruta)
    if not slug: return '?sin-mapa:' + ruta
    return slug + frag


def comparar_href(esperado, real):
    if esperado is None or real is None: return False
    if esperado.startswith('#'): return real == esperado
    if esperado.startswith(('mailto:', 'tel:', 'javascript:')) or not esperado.startswith('/'):
        return real.rstrip('/') == esperado.rstrip('/')
    u = urlsplit(real)
    camino = u.path.rstrip('/') or '/'
    if u.netloc and u.netloc not in ('sites.leadconnectorhq.com',) and not (CASO.DOMINIO and u.netloc.endswith(CASO.DOMINIO)):
        return False
    e = urlsplit(esperado)
    return camino == (e.path.rstrip('/') or '/') and u.fragment == e.fragment


# ---------------------------------------------------------------- P5 interacciones (en la página ya preparada)
JS_ANCLA = r"""async (href) => {
  const {visible} = window.__fv;
  const a = [...document.querySelectorAll('a[href]')].find(x => x.getAttribute('href') === href && visible(x))
         || [...document.querySelectorAll('a[href]')].find(x => x.getAttribute('href') === href);
  const t = document.getElementById(decodeURIComponent(href.slice(1)));
  if (!t) return {existe:false};
  scrollTo(0,0); await new Promise(r=>setTimeout(r,250));
  if (a && visible(a)) a.click(); else t.scrollIntoView({block:'start'});
  await new Promise(r=>setTimeout(r,1300));
  const h = t.matches('h1,h2,h3') ? t : (t.querySelector('h1,h2,h3') || t);
  let r = (window.__fvBCR || (x => x.getBoundingClientRect()))(h);
  if ((r.width < 1 || r.height < 1) && getComputedStyle(h).display === 'contents') { const rg = document.createRange(); rg.selectNodeContents(h); r = rg.getBoundingClientRect(); }  // titular display:contents (compilar v1c+)
  const x = r.left + Math.min(r.width/2, 40), y = r.top + Math.min(r.height/2, 12);
  const n = document.elementFromPoint(Math.max(1,x), Math.max(1,Math.min(innerHeight-2,y)));
  return {existe:true, clic: !!(a && visible(a)), sy: Math.round(scrollY), titulo:(h.innerText||'').replace(/\s+/g,' ').trim().slice(0,90), top: Math.round(r.top),
          enVista: r.top >= -1 && r.top < innerHeight, cubierto: !!(n && !h.contains(n) && !n.contains(h)),
          tapa: n ? (n.closest('.c-section,header,section,nav')?.className||n.tagName).toString().slice(0,80) : null};
}"""

JS_MENU = r"""(() => {
  const {visible} = window.__fv;
  const nav = document.querySelector('header.s-nav, .s-nav') || document.querySelector('.c-section');
  if (!nav) return null;
  const cands = [...nav.querySelectorAll('.menu-boton, label[for], button, [aria-controls], [role=button]')].filter(visible)
      .filter(e => /men[uú]|☰/i.test((e.innerText||'')+(e.getAttribute('aria-label')||'')) || e.classList.contains('menu-boton'));
  const links = [...nav.querySelectorAll('a[href]')].filter(a => !a.closest('.logo') && !a.classList.contains('logo'));
  return {boton: cands.length ? (cands[0].className.toString()||cands[0].tagName).slice(0,60) : null,
          visibles: links.filter(visible).length, total: links.length, alto: Math.round(nav.getBoundingClientRect().height)};
})()"""


def p5_menu(pg, ancho):
    r = {'ancho': ancho}
    antes = pg.evaluate(JS_MENU)
    r['antes'] = antes
    if not antes or not antes['boton']:
        return r
    pg.evaluate("""(() => {const {visible}=window.__fv; const nav=document.querySelector('header.s-nav, .s-nav')||document.querySelector('.c-section');
       const c=[...nav.querySelectorAll('.menu-boton, label[for], button, [aria-controls], [role=button]')].filter(visible)
         .filter(e => /men[uú]|☰/i.test((e.innerText||'')+(e.getAttribute('aria-label')||'')) || e.classList.contains('menu-boton'))[0];
       window.__fvBoton=c; const b=c.getBoundingClientRect(); window.__fvXY=[b.left+b.width/2, b.top+b.height/2];})()""")
    x, y = pg.evaluate('window.__fvXY')
    pg.mouse.click(x, y); pg.wait_for_timeout(600)
    r['abierto'] = pg.evaluate(JS_MENU)
    pg.keyboard.press('Escape'); pg.wait_for_timeout(500)
    r['escape'] = pg.evaluate(JS_MENU)
    if r['escape']['visibles'] > antes['visibles']:
        pg.mouse.click(x, y); pg.wait_for_timeout(600)
        r['cierra'] = pg.evaluate(JS_MENU)
    return r


JS_ACORD_LISTA = r"""(() => { const {visible}=window.__fv;
  const q=[...document.querySelectorAll('details > summary, .hl-faq-child-head, .c-faq [aria-expanded], .faq-title')].filter((e,i,a)=>a.indexOf(e)===i);
  window.__fvAcc = q; return q.map(e => ({t:(e.innerText||'').replace(/\s+/g,' ').trim().slice(0,80), vis:visible(e)})); })()"""

JS_ACORD_ALTO = r"""(i) => { const e = window.__fvAcc[i]; const it = e.closest('details, .hl-faq-child, .faq-item') || e.parentElement;
  return {h: Math.round(it.getBoundingClientRect().height), abierto: it.hasAttribute && it.hasAttribute('open') || e.getAttribute('aria-expanded')==='true'}; }"""


def p5_acordeones(pg):
    lista = pg.evaluate(JS_ACORD_LISTA)
    res = {'n': len(lista), 'pruebas': []}
    if not lista:
        return res
    for i in sorted({0, len(lista) - 1}):
        pr = {'i': i, 't': lista[i]['t']}
        for modo in ('clic', 'Enter', 'Space'):
            pg.evaluate("(i)=>window.__fvAcc[i].scrollIntoView({block:'center'})", i); pg.wait_for_timeout(250)
            a = pg.evaluate(JS_ACORD_ALTO, i)
            if modo == 'clic':
                bx = pg.evaluate("(i)=>{const r=window.__fvAcc[i].getBoundingClientRect(); return [r.left+Math.min(r.width/2,60), r.top+r.height/2]}", i)
                pg.mouse.click(*bx)
            else:
                pg.evaluate("(i)=>window.__fvAcc[i].focus()", i)
                foco = pg.evaluate("(i)=>document.activeElement===window.__fvAcc[i]", i)
                if not foco:
                    pr[modo] = 'sin-foco'; continue
                pg.keyboard.press(modo)
            pg.wait_for_timeout(700)
            d = pg.evaluate(JS_ACORD_ALTO, i)
            cambio = d['h'] != a['h'] or d['abierto'] != a['abierto']
            pr[modo] = 'abre' if cambio and (d['h'] > a['h'] or d['abierto']) else ('cierra' if cambio else 'nada')
            # devolver al estado inicial
            if cambio:
                pg.evaluate("(i)=>{const e=window.__fvAcc[i]; const d=e.closest('details'); if(d) d.open=false; else e.click();}", i)
                pg.wait_for_timeout(500)
        res['pruebas'].append(pr)
    return res


# ---------------------------------------------------------------- medición de un lado
def medir_lado(navegador, url, ancho, *, mutar=(), rutas_mut=False, reduce=True, interaccion=True, js=True):
    vh = ALTOS[ancho]
    ctx = navegador.new_context(viewport={'width': ancho, 'height': vh}, device_scale_factor=1,
                                reduced_motion='reduce' if reduce else 'no-preference',
                                is_mobile=ancho < 500, has_touch=ancho < 500, locale='es-AR',
                                extra_http_headers={'Accept-Language': 'es-AR,es;q=0.9'})
    ctx.add_init_script(JS_LIB)
    if not js:   # P6a «fuente estática»: el documento sin ningún <script> de la página (lo que muestra el lienzo: HTML+CSS, sin scripts)
        def _sin_scripts(route):
            r = route.fetch(); t = r.text()
            route.fulfill(response=r, body=re.sub(r'<script\b[^>]*>[\s\S]*?</script\s*>', '', t, flags=re.I))
        ctx.route(lambda u: u.split('#')[0].split('?')[0] == url.split('#')[0].split('?')[0], _sin_scripts)
    pg = ctx.new_page()
    errores, fallidos = [], []
    pg.on('console', lambda m: m.type == 'error' and errores.append(m.text[:220]))
    pg.on('pageerror', lambda e: errores.append('PAGEERROR ' + str(e)[:220]))
    pg.on('requestfailed', lambda r: fallidos.append(r.url[:160] + ' ' + (r.failure or '')[:40]))
    pg.on('response', lambda r: r.status >= 400 and fallidos.append(f'HTTP {r.status} ' + r.url[:200]))
    t0 = time.time()
    try:
        pg.goto(url, wait_until='load', timeout=90000)
    except Exception as ex:
        errores.append('GOTO ' + str(ex)[:160])
    pg.wait_for_timeout(1200)
    mut = {}
    for m in mutar:
        try: mut[m] = pg.evaluate(MUTACIONES[m])
        except Exception as ex: mut[m] = 'ERROR ' + str(ex)[:80]
    preparar(pg, vh, reduce)
    for m in mutar:  # re-aplicar las que dependen del estado final (son idempotentes)
        if m in ('texto', 'contraste', 'corrido', 'fondo', 'anim', 'widget', 'widget5'):
            mut[m] = pg.evaluate(MUTACIONES[m])
    pg.wait_for_timeout(300)
    out = {'url': url, 'ancho': ancho, 'mutaciones': mut}
    if not reduce:
        # P4 provisorio: animaciones + energía por bloque
        out['anim'] = pg.evaluate(JS_ANIM)
        energia = []
        nb = len(pg.evaluate("window.__fv.bloques().map(b=>1)"))
        for i in range(min(nb, 14)):
            pg.evaluate(f"(()=>{{const b=window.__fv.bloques()[{i}]; scrollTo(0, Math.max(0, b.getBoundingClientRect().top+scrollY-80));}})()")
            pg.wait_for_timeout(150)
            f0 = np.asarray(Image.open(io.BytesIO(pg.screenshot())).convert('L')).astype(np.int16)
            pg.wait_for_timeout(1300)
            f1 = np.asarray(Image.open(io.BytesIO(pg.screenshot())).convert('L')).astype(np.int16)
            energia.append(round(float((np.abs(f1 - f0) > 16).mean() * 100), 3))
        out['energia'] = energia
        out['anim_scroll'] = pg.evaluate(JS_ANIM)
        out['errores'] = errores
        ctx.close()
        return out, None, None
    d = pg.evaluate(JS_EXTRAER)
    out.update(d)
    img = captura(pg)
    # captura sin texto para P3
    pg.add_style_tag(content='*,*::before,*::after{color:transparent!important;-webkit-text-fill-color:transparent!important;text-shadow:none!important;caret-color:transparent!important;text-decoration-color:transparent!important}')
    pg.wait_for_timeout(350)
    sin = captura(pg)
    pg.evaluate("document.querySelectorAll('style').forEach(s=>{if(s.textContent.startsWith('*,*::before,*::after{color:transparent')) s.remove()})")
    pg.wait_for_timeout(200)
    if interaccion:
        # P5 anclas
        anclas = []
        for href in list(dict.fromkeys(e['href'] for e in d['enlaces'] if e['href'] and e['href'].startswith('#') and len(e['href']) > 1))[:12]:
            try: anclas.append([href, pg.evaluate(JS_ANCLA, href)])
            except Exception as ex: anclas.append([href, {'error': str(ex)[:120]}])
        out['anclas'] = anclas
        pg.evaluate('scrollTo(0,0)'); pg.wait_for_timeout(300)
        out['menu'] = p5_menu(pg, ancho) if ancho < 1000 else None
        pg.evaluate('scrollTo(0,0)'); pg.wait_for_timeout(300)
        try: out['acordeones'] = p5_acordeones(pg)
        except Exception as ex: out['acordeones'] = {'error': str(ex)[:160]}
        try: out['html'] = pg.content()
        except Exception: out['html'] = ''
    out['errores'] = errores
    out['fallidos'] = fallidos
    out['seg'] = round(time.time() - t0, 1)
    ctx.close()
    return out, img, sin


# ---------------------------------------------------------------- puertas
def recorte(img, box, H=None):
    x, y, w, h = [int(round(v)) for v in box]
    x = max(0, x); y = max(0, y)
    return img[y:y + h, x:x + w]


# ---------------------------------------------------------------- D1 (ronda 2): widgets conectados
# Solo pueden usar la excepción los calendarios/formularios nativos cuyo id de elemento GHL está en el snapshot de la
# página (retoma-paralela/snapshots/<pagina>.json, D1: «ids de los snapshots, sin tocarlos»). En la fuente, la única
# contraparte aceptada es un form[data-maqueta] del mismo bloque. Todo lo demás se compara normal.
D1_PRUEBA = set()            # ids extra que habilita la prueba contra verdad conocida (mutación «widget»)

def d1_permitidos(nombre):
    f = P / 'retoma-paralela' / 'snapshots' / f'{nombre}.json'
    txt = f.read_text(encoding='utf-8') if f.exists() else ''
    return {m for m in re.findall(r'"((?:calendar|form)-[A-Za-z0-9_-]{6,14})"', txt)} | D1_PRUEBA


def d1_cortes(A, B, permitidos):
    """{bloque: {'a': (y0,y1)|None, 'b': (y0,y1), 'd': corrimiento, 'info': str}} y lista de widgets no permitidos."""
    cortes, ajenos = {}, []
    for w in B.get('bandas') or []:
        if w['tipo'] not in ('calendario', 'formulario'): continue
        if w['id'] not in permitidos:
            ajenos.append(f"bloque {w['b']}: {w['tipo']} {w['id']} no está en el snapshot (no puede usar D1)"); continue
        if w['b'] in cortes:
            ajenos.append(f"bloque {w['b']}: segundo widget {w['id']} en el mismo bloque (D1 admite uno por bloque)"); continue
        ma = [x for x in (A.get('bandas') or []) if x['tipo'] == 'maqueta' and x['b'] == w['b']]
        if w['tipo'] == 'formulario' and not ma:
            otros = sorted({x['b'] for x in (A.get('bandas') or []) if x['tipo'] == 'maqueta'})
            ajenos.append(f"bloque {w['b']}: formulario {w['id']} fuera del bloque de su maqueta (la fuente tiene formularios maqueta en bloque {otros})"); continue
        mb = [x for x in (B.get('bandas') or []) if x['tipo'] == 'maqueta' and x['b'] == w['b']]
        if ma and not mb and 'x0' in ma[0]:
            c7 = d7_corte(A, B, w, ma[0])
            if c7 == 'fuera':
                ajenos.append(f"D7: bloque {w['b']}: la maqueta de la fuente va en una columna (al lado del texto) y el {w['tipo']} {w['id']} "
                              f"quedó {'en fila propia' if w['propia'] else 'fuera de esa columna'}; D7 pide el widget en la columna, en el lugar de la maqueta")
            elif c7:
                cortes[w['b']] = c7; continue
        a = (ma[0]['y0'], ma[0]['y1']) if ma and not mb else None   # si GHL conserva la maqueta, el widget es un agregado puro
        hb, ha = w['y1'] - w['y0'], (a[1] - a[0]) if a else 0
        hbl = B['bloques'][w['b']]['box'][3]
        k = max(0, min(w.get('k') or 0, hbl - w['y1'])) if w.get('propia') else 0   # I16: corte corrido k px (sangría de sombra)
        cortes[w['b']] = {'a': a, 'b': (w['y0'], w['y1']), 'k': k, 'd': round(hb - ha, 1), 'id': w['id'], 'tipo': w['tipo'],
                          'info': f"widget conectado (D1): bloque {w['b']} {w['tipo']} {w['id']} caja {w['caja'][0]}×{w['caja'][1]} px, "
                                  f"fila {round(hb)} px{' (fila propia)' if w['propia'] else ' (SIN fila propia)'}"
                                  + (f", reemplaza la maqueta de la fuente ({round(ha)} px)" if a else (', GHL conserva además la maqueta de la fuente' if mb else ', sin contraparte en la fuente'))
                                  + f"; corrimiento corregido debajo: {round(hb - ha, 1)} px"
                                  + (f"; corte corrido {k} px por la sombra de arriba (I16)" if k else '')}
    return cortes, ajenos


def _caja_items(X, b, banda):
    """cajas [x,y,w,h] (relativas al bloque) de textos e imágenes del bloque b que NO están dentro de la banda dada."""
    bi = (X.get('bandas') or []).index(banda)
    return [t['box'] for t in X['textos'] + X['imgs'] if t['b'] == b and t.get('wb', -1) != bi]


def _columna(cajas, x0, x1, y0, y1):
    """fondo (y máx) de la columna vecina: cajas sin cruce horizontal con [x0,x1] desde la primera que está a la par de [y0,y1]."""
    lado = [c for c in cajas if c[0] + c[2] <= x0 + 1 or c[0] >= x1 - 1]
    par = [c for c in lado if c[1] < y1 and c[1] + c[3] > y0]
    if not par: return None
    top = min(c[1] for c in par)
    return max(c[1] + c[3] for c in lado if c[1] >= top - 1)


def d7_corte(A, B, w, m):
    """D7 (ronda 3): si la maqueta de la fuente está en una columna con texto al lado, el widget tiene que estar en esa columna.
    Devuelve None (no aplica: la maqueta ocupa el ancho, sigue D1), 'fuera' (falla D7) o el corte:
    se enmascara el rectángulo de la columna (maqueta | widget) y se quita SOLO la diferencia de alto del fondo de la fila
    (Ra = fondo de la fila en la fuente, Rb = en GHL); la columna de texto vecina y lo de abajo se comparan normal."""
    b = w['b']; bw = A['bloques'][b]['box'][2]
    sa = _columna(_caja_items(A, b, m), m['x0'], m['x1'], m['y0'], m['y1'])
    if (m['x1'] - m['x0']) >= 0.75 * bw or sa is None:
        return None
    if w.get('propia') or 'x0' not in w or min(w['x1'], m['x1']) - max(w['x0'], m['x0']) < 0.5 * (m['x1'] - m['x0']):
        return 'fuera'
    sb = _columna(_caja_items(B, b, w), w['x0'], w['x1'], w['y0'], w['y1'])
    Ra = max(m['y1'], sa); Rb = max(w['y1'], sb if sb is not None else 0)
    d = round(Rb - Ra, 1)
    rect = (min(m['x0'], w['x0']), min(m['y0'], w['y0']), max(m['x1'], w['x1']), min(Ra, Rb))
    return {'a': (Rb, Ra) if Ra > Rb else (Ra, Ra), 'b': (Ra, Rb) if Rb > Ra else (Rb, Rb), 'd': d, 'id': w['id'], 'tipo': w['tipo'],
            'rect': rect, 'd7': True,
            'info': f"widget conectado (D7): bloque {b} {w['tipo']} {w['id']} caja {w['caja'][0]}×{w['caja'][1]} px en la columna de la maqueta "
                    f"({round(m['x1'] - m['x0'])}×{round(m['y1'] - m['y0'])} px); fondo de la fila fuente {round(Ra)} / GHL {round(Rb)} px; "
                    f"columna enmascarada {[round(v) for v in rect]}; corrimiento corregido debajo: {d} px"}


def d1_quitar_filas(img, y0, y1):
    y0, y1 = max(0, int(round(y0))), max(0, int(round(y1)))
    return np.concatenate([img[:y0], img[y1:]], axis=0) if y1 > y0 else img


def d1_ajustar(B, cortes):
    """Copia de B con los ítems del widget quitados y los de debajo subidos el corrimiento (coordenadas relativas al bloque)."""
    import copy
    if not cortes: return B
    B2 = copy.copy(B)
    def mover(x, key):
        c = cortes.get(x['b'])
        if not c: return x
        x = copy.deepcopy(x)
        if x[key][1] >= c['b'][1] - 0.5:
            x[key][1] = round(x[key][1] - c['d'], 1)
            if x.get('boxw'): x['boxw'][1] = round(x['boxw'][1] - c['d'], 1)
            for l in x.get('lineas', []): l[1] = round(l[1] - c['d'], 1)
        return x
    B2['textos'] = [mover(t, 'box') for t in B['textos'] if not (t.get('wb', -1) >= 0 and t['b'] in cortes)]
    B2['imgs'] = [mover(t, 'box') for t in B['imgs'] if not (t.get('wb', -1) >= 0 and t['b'] in cortes)]
    return B2


def d1_ajustar_fuente(A, cortes):
    """Copia de A sin los textos/imágenes de la maqueta que reemplaza un widget permitido (mismo bloque)."""
    import copy
    if not cortes: return A
    A2 = copy.copy(A)
    A2['textos'] = [t for t in A['textos'] if not (t.get('wb', -1) >= 0 and t['b'] in cortes and cortes[t['b']]['a'])]
    A2['imgs'] = [t for t in A['imgs'] if not (t.get('wb', -1) >= 0 and t['b'] in cortes and cortes[t['b']]['a'])]
    # la maqueta corre lo de debajo en la fuente: se compara con el corrimiento ya descontado del lado GHL (d = hB - hA)
    return A2


def p1(A, B, ia, ib, dirx, ancho, guardar_dif, cortes=None):
    cortes = cortes or {}
    fallas, filas = [], []
    na, nb = len(A['bloques']), len(B['bloques'])
    if na != nb:
        fallas.append(f'cantidad de bloques distinta: fuente {na}, GHL {nb}')
    for i in range(min(na, nb)):
        ba, bb = A['bloques'][i], B['bloques'][i]
        ca, cb = recorte(ia, ba['box']), recorte(ib, bb['box'])
        c = cortes.get(i)
        hfa, hfb = ba['box'][3], bb['box'][3]
        if c:  # D1: se quitan las filas del widget (y de la maqueta en la fuente) y se compara lo de arriba y lo de abajo pegados
            k = c.get('k') or 0
            cb = d1_quitar_filas(cb, c['b'][0] + k, c['b'][1] + k); hfb -= (c['b'][1] - c['b'][0])
            if c['a']: ca = d1_quitar_filas(ca, *c['a']); hfa -= (c['a'][1] - c['a'][0])
        h, w = min(ca.shape[0], cb.shape[0]), min(ca.shape[1], cb.shape[1])
        if h < 2 or w < 2:
            fallas.append(f'bloque {i} vacío'); continue
        va = np.ones((h, w), bool)
        for m in A['mascaras'] + B['mascaras']:
            if m['b'] != i: continue
            x, y, mw, mh = [int(round(v)) for v in m['box']]
            if c:  # la máscara del lado B debajo del widget también sube
                es_b = any(m is q for q in B['mascaras'])
                if es_b:
                    if y >= c['b'][0] - 1 and y + mh <= c['b'][1] + 1: continue   # iframe del propio widget
                    if y >= c['b'][1] - 1: y -= int(round(c['b'][1] - c['b'][0]))
                elif c['a'] and y >= c['a'][1] - 1:
                    y -= int(round(c['a'][1] - c['a'][0]))
            va[max(0, y):max(0, y + mh), max(0, x):max(0, x + mw)] = False
        if c and c.get('rect'):  # D7: la columna maqueta|widget se enmascara en ambos lados
            x0, y0, x1, y1 = [int(round(v)) for v in c['rect']]
            va[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] = False
        dif = (np.abs(ca[:h, :w] - cb[:h, :w]).max(axis=2) > TOL_CANAL) & va
        pct = float(dif.sum() / max(1, va.sum()) * 100)
        dh, dw = round(hfb - hfa), round(bb['box'][2] - ba['box'][2])
        ok = pct <= P1_MAX_PCT and abs(dh) <= P1_MAX_DH and abs(dw) <= P1_MAX_DH
        fila = {'b': i, 'fuente': ba['cls'][:40] or ba['tag'], 'ghl': (bb['id'] or bb['cls'][:40]), 'pct': round(pct, 3), 'dh': dh, 'dw': dw,
                'alto_f': ba['box'][3], 'alto_g': bb['box'][3], 'ok': ok}
        if c: fila['d1'] = c['info']
        if not ok:
            ys = np.where(dif.any(axis=1))[0]
            fila['primera_y'] = int(ys[0]) if len(ys) else None
            if guardar_dif:
                fila['captura'] = guardar_trio(ca[:h, :w], cb[:h, :w], dif, dirx / f'p1-{ancho}-b{i:02d}.jpg')
            fallas.append(f"bloque {i} «{ba['h'][:40]}»: {pct:.2f}% píxeles distintos, Δalto {dh}px, Δancho {dw}px"
                          + (f", primera diferencia a y={fila['primera_y']}" if fila.get('primera_y') is not None else ''))
        filas.append(fila)
    return {'ok': not fallas, 'fallas': fallas, 'bloques': filas}


def guardar_trio(a, b, dif, ruta):
    h, w = a.shape[:2]
    roja = b.copy(); roja[dif] = [255, 0, 0]
    t = np.concatenate([a, b, roja], axis=1).clip(0, 255).astype(np.uint8)
    im = Image.fromarray(t)
    esc = min(1.0, 2400 / im.width, 6000 / max(1, im.height))
    if esc < 1: im = im.resize((max(1, int(im.width * esc)), max(1, int(im.height * esc))))
    ruta.parent.mkdir(parents=True, exist_ok=True)
    im.save(ruta, quality=78)
    return ruta.name


def p2(A, B, pares, falta, sobra):
    fallas = []
    ta, tb = A['textos'], B['textos']
    for i in falta[:200]:
        t = ta[i]
        fallas.append(f"texto faltante en bloque {t['b']} ({t['tag']}): «{t['k'][:60]}»")
    for j in sobra[:200]:
        t = tb[j]
        fallas.append(f"texto de más en bloque {t['b']} ({t['tag']}): «{t['k'][:60]}»")
    en_codigo = [tb[j] for _, j in pares if tb[j].get('cod')] + [tb[j] for j in sobra if tb[j].get('cod')]
    if en_codigo:  # K10: texto de la fuente dentro de un c-custom-code = no editable (falla C2/P6 aunque se vea igual)
        fallas.append(f"{len(en_codigo)} textos de la fuente dentro de un bloque de código (no nativos, no editables); ej. «{en_codigo[0]['k'][:50]}»")
    for i, j in pares:
        a, b = ta[i], tb[j]
        if a['b'] != b['b']:
            fallas.append(f"«{a['k'][:50]}» cambió de bloque {a['b']}→{b['b']}"); continue
        d = [round(b['box'][k] - a['box'][k], 1) for k in range(4)]
        if max(abs(v) for v in d) > P2_TOL and b.get('boxw'):
            # la clase de la fuente vive en el envoltorio text-output de GHL: vale su caja, con las líneas iguales (se comparan abajo)
            dw = [round(b['boxw'][k] - a['box'][k], 1) for k in range(4)]
            if max(abs(v) for v in dw) <= P2_TOL: d = dw
        if max(abs(v) for v in d) > P2_TOL:
            fallas.append(f"bloque {a['b']} «{a['k'][:50]}»: caja Δx {d[0]} Δy {d[1]} Δw {d[2]} Δh {d[3]} px")
        elif len(a['lineas']) != len(b['lineas']):
            fallas.append(f"bloque {a['b']} «{a['k'][:50]}»: {len(a['lineas'])} líneas en fuente, {len(b['lineas'])} en GHL")
        else:
            for la, lb in zip(a['lineas'], b['lineas']):
                if max(abs(lb[k] - la[k]) for k in range(4)) > P2_TOL:
                    fallas.append(f"bloque {a['b']} «{a['k'][:50]}»: rectángulo de línea corrido {[round(lb[k]-la[k],1) for k in range(4)]}"); break
    # imágenes por orden dentro del bloque
    from collections import defaultdict
    ga, gb = defaultdict(list), defaultdict(list)
    for x in A['imgs']: ga[x['b']].append(x)
    for x in B['imgs']: gb[x['b']].append(x)
    for k in sorted(set(ga) | set(gb)):
        if len(ga[k]) != len(gb[k]):
            fallas.append(f"bloque {k}: {len(ga[k])} imágenes en fuente, {len(gb[k])} en GHL")
        for a, b in zip(ga[k], gb[k]):
            d = [round(b['box'][q] - a['box'][q], 1) for q in range(4)]
            if max(abs(v) for v in d) > P2_TOL:
                fallas.append(f"bloque {k} imagen {a['src'][-40:]}: caja Δ{d}")
            if b['nat'] == 0 and a['nat'] > 0:
                fallas.append(f"bloque {k} imagen sin cargar en GHL: {b['src'][-60:]}")
    return {'ok': not fallas, 'fallas': fallas, 'emparejados': len(pares), 'faltan': len(falta), 'sobran': len(sobra), 'textos_fuente': len(ta)}


def contraste_px(t, sin):
    c = color(t['fill'] if t.get('fill') and color(t['fill']) and color(t['fill'])[1] > 0 else t['color'])
    if not c or c[1] < 0.05: return None
    rgb, alfa = c
    px = []
    for x, y, w, h in t['labs']:
        x0, y0 = max(0, x), max(0, y); x1, y1 = min(sin.shape[1], x + w), min(sin.shape[0], y + h)
        if x1 - x0 < 2 or y1 - y0 < 2: continue
        px.append(sin[y0:y1, x0:x1].reshape(-1, 3))
    if not px: return None
    px = np.concatenate(px)
    if len(px) > 4000: px = px[np.linspace(0, len(px) - 1, 4000).astype(int)]
    L = np.array([lum(p) for p in px])
    peor = None
    for q in (5, 50, 95):
        idx = int(np.argsort(L)[int((len(L) - 1) * q / 100)])
        fondo = px[idx]
        texto = [rgb[k] * alfa + fondo[k] * (1 - alfa) for k in range(3)]
        r = ratio(lum(texto), lum(fondo))
        peor = r if peor is None else min(peor, r)
    return round(peor, 2)


def p3(A, B, sa, sb, pares):
    fallas, med = [], 0
    for i, j in pares:
        a, b = A['textos'][i], B['textos'][j]
        ca, cb = contraste_px(a, sa), contraste_px(b, sb)
        if ca is None or cb is None: continue
        med += 1
        if cb < ca - P3_MARGEN:
            fallas.append(f"bloque {b['b']} «{b['k'][:50]}»: contraste {cb}:1 en GHL vs {ca}:1 en fuente")
    return {'ok': not fallas, 'fallas': fallas, 'medidos': med}


def p4(A, B):
    if A is None or B is None:
        return {'estado': 'sin medir', 'fallas': []}
    fallas = []
    from collections import Counter
    def nombres(x):
        return Counter((a['b'], a['n']) for a in (x['anim']['lista'] + x['anim_scroll']['lista']) if not a['n'].startswith('transition:'))
    na, nb = nombres(A), nombres(B)
    for (bq, n), c in na.items():
        if nb.get((bq, n), 0) < c and sum(v for (b2, n2), v in nb.items() if n2 == n) < sum(v for (b2, n2), v in na.items() if n2 == n):
            fallas.append(f"animación «{n}» del bloque {bq} ausente en GHL")
    for k in ('gsap',):
        if A['anim'][k] and not B['anim'][k]: fallas.append('GSAP no está cargado en GHL')
    if A['anim_scroll']['st'] > B['anim_scroll']['st']:
        fallas.append(f"ScrollTrigger: {A['anim_scroll']['st']} en fuente, {B['anim_scroll']['st']} en GHL")
    for i, (ea, eb) in enumerate(zip(A['energia'], B['energia'])):
        if ea > 0.2 and eb < ea * 0.25:
            fallas.append(f"bloque {i}: la fuente se mueve ({ea}% px en 1,3 s) y GHL casi quieto ({eb}%)")
    return {'estado': 'falla' if fallas else 'sin medir (provisorio: sin fallas detectadas; no certifica)', 'fallas': fallas,
            'energia_f': A['energia'], 'energia_g': B['energia'], 'gsap': [A['anim']['gsap'], B['anim']['gsap']], 'st': [A['anim_scroll']['st'], B['anim_scroll']['st']]}


def p5(A, B, archivo, contra_fuente, ancho):
    fallas, heredadas = [], []
    # anclas: una falla que ya tiene la fuente con la misma ancla es «heredada» (se informa aparte, no bloquea)
    def mal(r):
        if 'error' in r: return 'error ' + r['error']
        if not r['existe']: return 'destino inexistente'
        if not r['enVista']: return 'el clic no lleva al destino (scrollY %s, titular a %spx)' % (r.get('sy'), r['top'])
        if r['cubierto']: return 'titular tapado por ' + str(r['tapa'])
        return None
    mal_f = {h: mal(r) for h, r in (A.get('anclas') or [])}
    for href, r in (B.get('anclas') or []):
        m = mal(r)
        if not m: continue
        base = '#' + (href[len('#section-'):] if href.startswith('#section-') else href[1:])
        txt = f"ancla {href}" + (f" → «{r.get('titulo','')[:40]}»" if r.get('existe') else '') + f": {m}"
        if mal_f.get(base) and (('inexistente' in m) == ('inexistente' in mal_f[base])):
            heredadas.append(txt + ' [igual en la fuente]')
        else:
            fallas.append(txt)
    # enlaces: cada enlace de la fuente (por texto+orden) -> href esperado
    from collections import defaultdict, deque
    cola = defaultdict(deque)
    for e in B['enlaces']:
        cola[e['t']].append(e)
    for e in A['enlaces']:
        q = cola.get(e['t'])
        esperado = e['href'] if contra_fuente else slug_esperado(e['href'], archivo)
        if not q:
            fallas.append(f"enlace «{e['t'][:40]}» ({e['href']}) no existe en GHL"); continue
        real = q.popleft()['href']
        if esperado and esperado.startswith('?sin-mapa'):
            continue  # destino fuera de las 14 (lo reporta P8 si queda ruta local)
        if not (real == esperado if contra_fuente else comparar_href(esperado, real)):
            fallas.append(f"enlace «{e['t'][:40]}»: esperado {esperado}, GHL {real}")
    # menú móvil
    ma, mb = A.get('menu'), B.get('menu')
    if ma and ma.get('antes') and ma['antes'].get('boton'):
        if not mb or not mb.get('antes') or not mb['antes'].get('boton'):
            fallas.append(f"menú móvil: la fuente tiene botón «Menú» a {ancho}px y GHL no (nav {((mb or {}).get('antes') or {}).get('alto')}px con {((mb or {}).get('antes') or {}).get('visibles')} enlaces a la vista vs {ma['antes']['alto']}px con {ma['antes']['visibles']})")
        else:
            if abs(mb['antes']['alto'] - ma['antes']['alto']) > P2_TOL:
                fallas.append(f"nav cerrado mide {mb['antes']['alto']}px en GHL vs {ma['antes']['alto']}px en fuente")
            if mb['antes']['visibles'] != ma['antes']['visibles']:
                fallas.append(f"nav cerrado muestra {mb['antes']['visibles']} enlaces en GHL vs {ma['antes']['visibles']} en fuente")
            if mb.get('abierto', {}).get('visibles') != ma.get('abierto', {}).get('visibles'):
                fallas.append(f"menú abierto: {mb.get('abierto', {}).get('visibles')} enlaces visibles en GHL vs {ma.get('abierto', {}).get('visibles')} en fuente")
            cierra_f = ma.get('escape', {}).get('visibles') == ma['antes']['visibles']
            cierra_g = mb.get('escape', {}).get('visibles') == mb['antes']['visibles']
            if cierra_f and not cierra_g: fallas.append('menú: Escape cierra en la fuente y no en GHL')
            if not cierra_g and mb.get('cierra') and mb['cierra']['visibles'] != mb['antes']['visibles']:
                fallas.append('menú: el botón no vuelve a cerrar en GHL')
    # acordeones
    aa, ab = A.get('acordeones') or {}, B.get('acordeones') or {}
    if aa.get('n', 0) != ab.get('n', 0):
        fallas.append(f"acordeones: {aa.get('n', 0)} en fuente, {ab.get('n', 0)} en GHL")
    for pa, pb in zip(aa.get('pruebas', []), ab.get('pruebas', [])):
        for modo in ('clic', 'Enter', 'Space'):
            if pa.get(modo) == 'abre' and pb.get(modo) != 'abre':
                fallas.append(f"acordeón «{pa['t'][:40]}»: {modo} abre en fuente, en GHL «{pb.get(modo)}»")
    return {'ok': not fallas, 'fallas': fallas, 'heredadas': heredadas}


def p8(A, B, contra_fuente=False):
    fallas = []
    ea = set(re.sub(r'\d+', '#', e) for e in A['errores'])
    nuevos = [e for e in B['errores'] if re.sub(r'\d+', '#', e) not in ea]
    plataforma = [e for e in nuevos if RUIDO_PLATAFORMA.search(e)]
    nuevos = [e for e in nuevos if not RUIDO_PLATAFORMA.search(e)]
    for e in list(dict.fromkeys(nuevos))[:15]: fallas.append('consola: ' + e[:160])
    malos_a = {re.sub(r'[?#].*', '', x.split(' ', 2)[-1]) for x in A.get('fallidos', [])}
    for x in dict.fromkeys(B.get('fallidos', [])):
        if x.startswith('HTTP') and not RUIDO_PLATAFORMA.search(x) and re.sub(r'[?#].*', '', x.split(' ', 2)[-1]) not in malos_a: fallas.append('recurso: ' + x[:200])
    html = B.get('html') or ''
    for pat in PROHIBIDOS:
        m = re.findall(r'.{0,60}' + pat + r'.{0,40}', html)
        if contra_fuente:  # en la prueba solo cuenta lo que se agregó respecto de la fuente
            m = m[len(re.findall(r'.{0,60}' + pat + r'.{0,40}', A.get('html') or '')):]
        if m: fallas.append(f'host/ruta prohibida «{pat}» ×{len(m)}: {m[0][:110]}')
    texto = ' '.join(t['k'] for t in B['textos']).lower()
    for p in PLANTILLA:
        if p in texto: fallas.append(f'texto de plantilla: «{p}»')
    pendientes = []
    limpio = lambda k, X: re.sub(r'^\[[^\]]*\]\s*', '', X.get(k) or '')  # rótulo de borrador en la fuente: «[Variante A1 del héroe] …»
    for k in ('title', 'description'):
        if limpio(k, A) != limpio(k, B):
            fallas.append(f"SEO {k}: fuente «{A.get(k)}» / GHL «{B.get(k)}»")
    # K05/K08: lang vive en meta.language de la PÁGINA (panel SEO, paso final); hasta cargarlo es «pendiente SEO»
    la, lb = (A.get('lang') or '').lower(), (B.get('lang') or '').lower()
    if la != lb and not (la.split('-')[0] == lb == 'es'):  # D2 (ronda 2): GHL no da es-AR; «es» vale como fiel
        pendientes.append(f"SEO lang (pendiente SEO, meta.language): fuente «{A.get('lang')}» / GHL «{B.get('lang')}»")
    if A['ld'] and B['ld'] < A['ld']:
        fallas.append(f"JSON-LD: la fuente trae {A['ld']} bloque(s), GHL {B['ld']}")
    for k in ('h1', 'h2'):
        if A[k] != B[k]:
            fallas.append(f"{k.upper()} distintos: fuente {A[k][:6]} / GHL {B[k][:6]}")
    dup_a = set(A['dup'])
    nativos = {x['k'] for x in (B.get('dupx') or []) if x['nat']}  # D3: generados por GHL dentro de formularios nativos
    dup = [d for d in B['dup'] if d not in dup_a and d.rsplit('×', 1)[0] not in nativos]
    ruido_d3 = [d for d in B['dup'] if d.rsplit('×', 1)[0] in nativos]
    if dup: fallas.append(f"ids duplicados en GHL: {dup[:8]}")
    if B['sw'] > B['cw'] + 1: fallas.append(f"desborde horizontal: {B['sw']} > {B['cw']}")
    info = {'robots': [A['robots'], B['robots']], 'canonical': [A['canonical'], B['canonical']], 'ld': [A['ld'], B['ld']],
            'fallidos_ghl': B['fallidos'][:10], 'consola_plataforma': len(plataforma), 'lang': [A.get('lang'), B.get('lang')],
            'ruido_d3_ids_formulario_nativo': ruido_d3}
    return {'ok': not fallas, 'fallas': fallas, 'info': info, 'heredadas': pendientes}


# ---------------------------------------------------------------- P4 con el muestreador de MOVIMIENTO
MUESTREADOR = P / 'fiel' / 'movimiento' / 'muestrear.py'


def sha_corto(p):
    import hashlib
    try: return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:10]
    except OSError: return None
MAPA_MUT_P4 = {'anim': 'anim'}

def p4_mov(nombre, pid, anchos, dirx, contra_fuente, mutar):
    """Corre fiel/movimiento/muestrear.py (sin modificarlo; FUENTE apuntada a mi servidor). Devuelve {ancho: p4}."""
    import subprocess
    out = {}
    corridas = [(w, False) for w in anchos if w in (1920, 390)] + ([(390, True)] if 390 in anchos else [])
    mut = next((MAPA_MUT_P4[m] for m in mutar if m in MAPA_MUT_P4), None)
    for w, rm in corridas:
        cod = ("import sys,runpy; sys.argv=%r; sys.path.insert(0,%r); import muestrear as m; m.FUENTE=%r; m.main()"
               % (['muestrear.py', nombre, '--ghl', pid, '--contra', 'fuente' if contra_fuente else 'ghl', '--anchos', str(w),
                   '--salida', str(dirx / 'p4')] + (['--reducido'] if rm else []) + (['--mutar', mut] if mut else []),
                  str(MUESTREADOR.parent), ORIGEN))
        try:
            r = subprocess.run([sys.executable, '-c', cod], cwd=str(P), capture_output=True, text=True, timeout=900,
                               encoding='utf-8', errors='replace', env={**os.environ, 'PYTHONUTF8': '1'})
            txt = r.stdout
        except Exception as ex:
            txt, r = 'ERROR ' + str(ex), None
        fallas, fam = [], None
        for ln in txt.splitlines():
            if ln.startswith('  [') and '] ' in ln:
                fam = ln[3:ln.index(']')]
                if fam != 'layout':
                    fallas.append(f"[{fam}{' · reducido' if rm else ''}] " + ln[ln.index('·') + 1:].strip()[:400])
        ok_proc = r is not None and r.returncode in (0, 1) and 'P4 movimiento:' in txt
        if not ok_proc:
            fallas.append('muestreador no terminó: ' + (txt[-300:] + ((r.stderr or '')[-300:] if r else '')).replace('\n', ' '))
        d = out.setdefault(w, {'estado': 'pasa', 'fallas': [], 'fuente': 'fiel/movimiento/muestrear.py', 'corridas': []})
        d['fallas'] += fallas; d['corridas'].append({'reducido': rm, 'codigo': r.returncode if r else None})
        if d['fallas']: d['estado'] = 'falla'
    return out


# ---------------------------------------------------------------- K15: una corrida vale solo si nadie guardó la página mientras se medía
def estado_escritura(nombre, pid):
    """(mtime del último respaldo del COMPILADOR de esa página, dueño del lock si hay)."""
    rs = sorted((P / 'fiel' / 'compilar' / 'respaldos').glob(f'{nombre}-[0-9]*.json'), key=lambda x: x.stat().st_mtime)
    rs = [x for x in rs if re.fullmatch(re.escape(nombre) + r'-\d{4}-\d{6}\.json', x.name)]
    lk = P / 'fiel' / 'locks' / f'{pid}.lock'
    dueno = lk.read_text(encoding='utf-8', errors='replace').split()[0] if lk.exists() else None
    return (rs[-1].stat().st_mtime if rs else 0.0), dueno


def listos(nombre, texto=None):
    """(cantidad, etiqueta del último) de «listo para verificar» de la página en ESTADO.md. K32 (ronda 5): acepta líneas
    «hh:mm · …», «dd/mm hh:mm · …» y sin hora (« · compilador · listo …»). La validez K15 se decide por CANTIDAD
    (si aparece un «listo» nuevo durante la corrida, es inválida), no por comparar horas."""
    t = texto if texto is not None else (P / 'ESTADO.md').read_text(encoding='utf-8', errors='replace')
    hs = re.findall(r'^[ \t]*(?:(\d\d/\d\d) )?(?:(\d\d:\d\d) )?· compilador · listo para verificar · ' + re.escape(nombre) + r' ·', t, re.M)
    if not hs: return 0, None
    f, h = hs[-1]
    return len(hs), (f + ' ' if f else '') + (h or 'sin hora')


def ultimo_listo(nombre):
    """etiqueta del último «listo para verificar» de la página en ESTADO.md (ver listos)."""
    return listos(nombre)[1]


# ---------------------------------------------------------------- orquestación
def verificar_pagina(navegador, nombre, anchos, salida, contra_fuente=False, mutar=(), sin_p4=False, sin_d1=False, ghl=None):
    archivo, pid = PAGINAS[nombre]
    # D11: --ghl <pageId> mide la fuente de <nombre> contra OTRA preview (ORQ). Si es el mismo pageId del borrador, es idéntico a no pasarlo.
    orq = bool(ghl) and ghl != pid and not contra_fuente
    if ghl and not contra_fuente: pid = ghl
    sello = dt.datetime.now().strftime('%Y%m%d-%H%M%S')
    sufijo = ('-contra-fuente' + ('-' + '+'.join(mutar) if mutar else '')) if contra_fuente else (f'-orq-{pid}' if orq else '')
    dirx = salida / nombre / (sello + sufijo)
    dirx.mkdir(parents=True, exist_ok=True)
    url_a = ORIGEN + archivo
    url_b = (ORIGEN + archivo) if contra_fuente else f'https://sites.leadconnectorhq.com/preview/{pid}?c={int(time.time())}'
    res = {'pagina': nombre, 'pageId': pid, 'fuente': archivo, 'preview': url_b, 'fecha': sello, 'contra_fuente': contra_fuente,
           'mutar': list(mutar), 'anchos': {}, 'orq': orq}
    res['muestreador_sha'] = res['muestreador_sha_inicio'] = sha_corto(MUESTREADOR)   # K24: con qué vara de P4 se midió
    w0 = estado_escritura(nombre, pid) if not (contra_fuente or orq) else None
    res['listo_estado'] = None if (contra_fuente or orq) else ultimo_listo(nombre)
    n_listos0 = listos(nombre)[0]
    for ancho in anchos:
        A, ia, sa = medir_lado(navegador, url_a, ancho)
        B, ib, sb = medir_lado(navegador, url_b, ancho, mutar=mutar)
        Image.fromarray(ib.clip(0, 255).astype(np.uint8)).resize((ib.shape[1] // 3, ib.shape[0] // 3)).save(dirx / f'ghl-{ancho}.jpg', quality=70)
        if not contra_fuente:
            Image.fromarray(ia.clip(0, 255).astype(np.uint8)).resize((ia.shape[1] // 3, ia.shape[0] // 3)).save(dirx / f'fuente-{ancho}.jpg', quality=70)
        pares, falta, sobra = emparejar_textos(A['textos'], B['textos'])
        cortes, ajenos = ({}, []) if sin_d1 else d1_cortes(A, B, d1_permitidos(nombre))
        A2, B2 = d1_ajustar_fuente(A, cortes), d1_ajustar(B, cortes)
        pares2, falta2, sobra2 = emparejar_textos(A2['textos'], B2['textos'])
        r = {
            'P1': p1(A, B, ia, ib, dirx, ancho, True, cortes),
            'P2': p2(A2, B2, pares2, falta2, sobra2),
            'P3': p3(A, B, sa, sb, pares),
            'P5': p5(A, B, archivo, contra_fuente, ancho),
            'P8': p8(A, B, contra_fuente),
            'D1': {'widgets': [c['info'] for c in cortes.values()], 'no_permitidos': ajenos},
            'mutaciones': B.get('mutaciones'),
            'seg': [A['seg'], B['seg']],
        }
        if ajenos: r['P1']['fallas'] += [(x if x.startswith('D7') else 'D1 no aplica: ' + x) for x in ajenos]; r['P1']['ok'] = False
        if sin_p4 or ancho == 768:
            r['P4'] = {'estado': 'sin medir', 'fallas': []}
        elif MUESTREADOR.exists():
            r['P4'] = {'estado': 'pendiente', 'fallas': []}   # se completa con el muestreador al final
        else:
            MA, _, _ = medir_lado(navegador, url_a, ancho, reduce=False, interaccion=False)
            MB, _, _ = medir_lado(navegador, url_b, ancho, reduce=False, interaccion=False, mutar=mutar)
            r['P4'] = p4(MA, MB)
        res['anchos'][ancho] = r
        for X in (A, B): X.pop('html', None)
        (dirx / f'medidas-{ancho}.json').write_text(json.dumps({'fuente': A, 'ghl': B}, ensure_ascii=False), encoding='utf-8')
        print(nombre, ancho, {g: (r[g].get('ok') if g != 'P4' else r[g]['estado']) for g in ('P1', 'P2', 'P3', 'P4', 'P5', 'P8')}, flush=True)
    if not sin_p4 and MUESTREADOR.exists():
        sha0 = sha_corto(MUESTREADOR)
        m4 = p4_mov(nombre, pid, anchos, dirx, contra_fuente, mutar)
        sha1 = sha_corto(MUESTREADOR)
        res['muestreador_sha'] = sha1
        for w, v in m4.items():
            if sha1 != sha0 or sha1 != res.get('muestreador_sha_inicio', sha1):
                v = {'estado': 'sin medir', 'fallas': [f'muestrear.py cambió durante la corrida ({sha0} → {sha1}): P4 no vale (K24)'], 'fuente': v.get('fuente')}
            res['anchos'][w]['P4'] = v
        print(nombre, 'P4 muestreador', {w: v['estado'] for w, v in m4.items()}, flush=True)
    if w0 is not None:
        w1 = estado_escritura(nombre, pid)
        motivo = []
        if w0[1] and w0[1] != 'verificador': motivo.append(f'lock de {w0[1]} al empezar')
        if w1[1] and w1[1] != 'verificador': motivo.append(f'lock de {w1[1]} al terminar')
        n1, l1 = listos(nombre)
        if n1 > n_listos0: motivo.append(f'el COMPILADOR marcó «listo para verificar» ({l1}) después del inicio de la corrida')
        if w1[0] > w0[0]: motivo.append('el COMPILADOR guardó la página durante la corrida (respaldo nuevo ' + dt.datetime.fromtimestamp(w1[0]).strftime('%H:%M:%S') + ')')
        res['valida'] = not motivo
        res['invalida_por'] = motivo
    if orq:
        res['valida'] = False
        res['invalida_por'] = [f'corrida en ORQ {pid} (D11): sirve para iterar, no entra al TABLERO']
    res['resumen'] = resumir(res)
    if w0 is not None and not res['valida']:
        res['resumen'] = {g: 'INVÁLIDA (K15)' for g in res['resumen']}
    (dirx / 'datos.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    (dirx / 'REPORTE.md').write_text(reporte(res), encoding='utf-8')
    return res, dirx


def resumir(res):
    out = {}
    for g in ('P1', 'P2', 'P3', 'P5', 'P8'):
        n = sum(len(res['anchos'][a][g]['fallas']) for a in res['anchos'])
        out[g] = 'PASA' if n == 0 else f'FALLA ({n})'
    n4 = sum(len(res['anchos'][a]['P4']['fallas']) for a in res['anchos'])
    medido = [a for a in res['anchos'] if res['anchos'][a]['P4'].get('estado') == 'pasa']
    out['P4'] = f'FALLA ({n4})' if n4 else ('PASA (1920/390, ± reducido)' if len(medido) >= 2 else 'SIN MEDIR')
    out['P6'] = out['P7'] = 'NO MEDIDO'
    return out


def reporte(res):
    L = [f"# REPORTE · {res['pagina']} · {res['fecha']}", '',
         f"Fuente: `{res['fuente']}` · GHL: {res['preview']} · pageId `{res['pageId']}`" + (' · **lado B = fuente** (prueba)' if res['contra_fuente'] else ''),
         f"Mutaciones: {res['mutar'] or '—'}", f"Muestreador P4: muestrear.py sha {res.get('muestreador_sha')} · Último «listo para verificar» en ESTADO: {res.get('listo_estado')} · corrida válida (K15): {res.get('valida', '—')} {res.get('invalida_por') or ''}", '', '| Puerta | Resultado |', '|---|---|']
    for g, v in res['resumen'].items():
        L.append(f'| {g} | {v} |')
    for ancho, r in res['anchos'].items():
        L += ['', f'## {ancho} px']
        if r.get('mutaciones'): L.append(f"Mutaciones aplicadas: `{r['mutaciones']}`")
        for g in ('P1', 'P2', 'P3', 'P4', 'P5', 'P8'):
            f = r[g]['fallas']
            extra = ''
            if g == 'P2': extra = f" (emparejados {r[g]['emparejados']}/{r[g]['textos_fuente']}, faltan {r[g]['faltan']}, sobran {r[g]['sobran']})"
            if g == 'P3': extra = f" (medidos {r[g]['medidos']})"
            if g == 'P4': extra = f" — {r[g]['estado']}"
            L.append(f"- **{g}**: {len(f)} fallas{extra}")
            for x in f[:25]: L.append(f'  - {x}')
            for x in r[g].get('heredadas', [])[:10]: L.append(f'  - (heredada, no bloquea) {x}')
            if len(f) > 25: L.append(f'  - … y {len(f) - 25} más (ver datos.json)')
        for x in (r.get('D1') or {}).get('widgets', []): L.append(f'- {x} (excluido de P1/P2)')
        if (r['P8'].get('info') or {}).get('ruido_d3_ids_formulario_nativo'): L.append(f"- Ruido D3 (ids de formularios nativos de GHL): {r['P8']['info']['ruido_d3_ids_formulario_nativo']}")
        caps = [b.get('captura') for b in r['P1']['bloques'] if b.get('captura')]
        if caps: L.append('- Capturas P1 (fuente | GHL | diferencias en rojo): ' + ', '.join(f'`{c}`' for c in caps))
    L += ['', 'Repetir: `uv run -q --with playwright --with pillow --with numpy python fiel/verificar/fiel.py ' + res['pagina'] + '`']
    return '\n'.join(L) + '\n'


def editor_estado(d, ultima_preview):
    """R5: P6/P7 desde la última corrida del editor (<pagina>/editor-*/editor.json + juicio.json).
    P6 = juicio P6a sin fallas + P6b (marcas en preview y al reabrir, restauración exacta) + Guardar ok.
    P7 = Guardar sin cambios ok + una corrida válida de la preview POSTERIOR al editor que pasa P1, P2, P3, P5, P8 y P4."""
    eds = sorted(x for x in d.glob('editor-*') if (x / 'editor.json').exists())
    if not eds: return {}
    e = eds[-1]; ed = json.loads((e / 'editor.json').read_text(encoding='utf-8'))
    ju = json.loads((e / 'juicio.json').read_text(encoding='utf-8')) if (e / 'juicio.json').exists() else None
    pa = ed.get('pasos', {}); p6, p7 = pa.get('p6') or {}, pa.get('p7') or {}
    out = {}
    if ed.get('error'): return {'P6': 'FALLA (editor: ' + ed['error'][:40] + ')', 'P7': 'FALLA (editor)'}
    f6 = []
    if not (p6.get('guardar') or {}).get('ok'): f6.append('guardar')
    if p6.get('preview_marcas', 0) < 2 or p6.get('lienzo_marcas', 0) < 2: f6.append('P6b')
    if not p6.get('restaurado_igual'): f6.append('restauración')
    if ju is None: out['P6'] = 'SIN MEDIR (falta juicio P6a)' if not f6 else f'FALLA ({len(f6)})'
    else:
        n6 = len(ju['P6']['fallas']) + len(f6)
        out['P6'] = 'PASA' if not n6 else f'FALLA ({n6})'
    if not (p7.get('guardar') or {}).get('ok'): out['P7'] = 'FALLA (Guardar)'
    else:
        tE = e.name.replace('editor-', '')
        out['P7'] = 'SIN MEDIR (falta preview después del editor)'
        if ultima_preview[:15] > tE:
            r = json.loads((d / ultima_preview / 'datos.json').read_text(encoding='utf-8'))['resumen']
            malas = [g for g in ('P1', 'P2', 'P3', 'P5', 'P8', 'P4') if not str(r.get(g, '')).startswith('PASA')]
            out['P7'] = 'PASA' if not malas else 'FALLA (preview tras Guardar: ' + ','.join(malas) + ')'
    return out


def tablero(salida):
    filas = []
    for nombre in PAGINAS:
        d = salida / nombre
        corridas = sorted([x for x in d.glob('*') if x.is_dir() and 'contra-fuente' not in x.name and '-orq-' not in x.name and (x / 'datos.json').exists() and json.loads((x / 'datos.json').read_text(encoding='utf-8')).get('valida', True)]) if d.exists() else []
        if not corridas:
            filas.append(f'| {nombre} | {PAGINAS[nombre][1]} | — | sin corrida | | |'); continue
        r = json.loads((corridas[-1] / 'datos.json').read_text(encoding='utf-8'))
        s = dict(r['resumen'])
        s.update(editor_estado(d, corridas[-1].name))
        pasan = [g for g, v in s.items() if v.startswith('PASA')]
        fallan = [f'{g} {v[6:]}' for g, v in s.items() if v.startswith('FALLA')]
        nom = [g for g, v in s.items() if v.startswith(('SIN MEDIR', 'NO MEDIDO'))]
        filas.append(f"| {nombre} | {r['pageId']} | {r['fecha']} | {', '.join(pasan) or '—'} | {', '.join(fallan) or '—'} | {', '.join(nom) or '—'} |")
    txt = ['# TABLERO · ruta FIEL (verificador)', '',
           'Una fila por página, última corrida contra la preview de GHL. «PASA» = 0 fallas a todos los anchos medidos. P4 nunca pasa sin el muestreador de MOVIMIENTO; P6/P7 solo con «listo para verificar».', '',
           '| Página | pageId | Corrida | Pasan | Fallas abiertas (cantidad) | No medido |', '|---|---|---|---|---|---|'] + filas
    previo = (salida / 'TABLERO.md').read_text(encoding='utf-8') if (salida / 'TABLERO.md').exists() else ''
    notas = previo[previo.find('\n## '):] if '\n## ' in previo else ''
    (salida / 'TABLERO.md').write_text('\n'.join(txt) + '\n' + notas, encoding='utf-8')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pagina')
    ap.add_argument('--anchos', default='1920,768,390')
    ap.add_argument('--superficie', default='preview', choices=['preview', 'editor', 'ambas'])
    ap.add_argument('--salida', default=str(AQUI))
    ap.add_argument('--contra', default='ghl', choices=['ghl', 'fuente'])
    ap.add_argument('--mutar', default='')
    ap.add_argument('--sin-p4', action='store_true')
    ap.add_argument('--sin-d1', action='store_true', help='no aplicar la excepción D1 (prueba)')
    ap.add_argument('--d1-prueba', default='', help='ids extra permitidos para D1 (solo prueba contra verdad conocida)')
    ap.add_argument('--ghl', default='', help='D11: pageId de la preview a medir (ORQ) en lugar del borrador; una sola página')
    a = ap.parse_args()
    D1_PRUEBA.update(x for x in a.d1_prueba.split(',') if x)
    anchos = [int(x) for x in a.anchos.split(',')]
    sel = list(PAGINAS) if a.pagina == 'todas' else a.pagina.split(',')
    if a.ghl and len(sel) != 1:
        ap.error('--ghl va con UNA página (la fuente que se compara contra esa preview)')
    if a.ghl in PROTEGIDAS:
        print(f'aviso: {a.ghl} es una página protegida; solo se lee la preview (fiel.py nunca guarda).')
    mutar = [m for m in a.mutar.split(',') if m]
    salida = Path(a.salida)
    if a.superficie in ('editor', 'ambas'):
        print('superficie editor: usar fiel_editor.py (con lock y «listo para verificar»).')
    srv = servidor()
    try:
        with sync_playwright() as p:
            nav = p.chromium.launch(channel='msedge')
            for n in sel:
                try:
                    verificar_pagina(nav, n, anchos, salida, contra_fuente=(a.contra == 'fuente'), mutar=mutar, sin_p4=a.sin_p4, sin_d1=a.sin_d1, ghl=a.ghl or None)
                except Exception as ex:
                    print('ERROR', n, ex, flush=True)
                    (salida / n).mkdir(parents=True, exist_ok=True)
                    (salida / n / 'ultimo-error.txt').write_text(str(ex), encoding='utf-8')
            nav.close()
    finally:
        srv.shutdown()
    if a.contra == 'ghl' and not (a.ghl and a.ghl != PAGINAS[sel[0]][1]):
        tablero(salida)


if __name__ == '__main__':
    main()
