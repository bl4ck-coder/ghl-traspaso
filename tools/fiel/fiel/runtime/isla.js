/* ADICIO · ruta FIEL · runtime de movimiento (C5) · isla temprana. Dueño: MOVIMIENTO.
   Va como script inline dentro de un c-custom-code (primer elemento de la primera columna de la primera sección),
   precedido por un bloque script type=application/json id=fiel-rt-datos que arma fiel/runtime/armar.py.
   Corre durante el parseo (medido: readyState 'loading'). Qué hace, en orden:
   1. Solo en la preview/sitio (no en el lienzo del editor).
   2. Corre ya los scripts inline del <head> de la fuente (ej. html.js, ADICIO_PRECIOS), igual que la fuente.
   3. Pone el importmap de la fuente si tiene (three.js del Kit).
   4. Hidratación: GHL hidrata cada sección perezosamente con un IntersectionObserver rootMargin '0px 0px 100% 0px'
      y al hidratar REEMPLAZA los hijos (lo que un script haya inyectado se pierde). Se fuerzan solo esos observadores
      a «visible» para que todas las secciones se hidraten de una al cargar (medido: después no hay más reemplazos).
   5. Rutas: los scripts de la fuente piden imágenes/videos con rutas locales; se traducen a la biblioteca de GHL con el
      mapa de activos (setters de src/poster/backgroundImage), y las imágenes de la biblioteca pedidas por JS van con
      crossOrigin='anonymous' (la biblioteca manda ACAO:*; sin eso WebGL no puede leerlas).
   6. Restaura C3/C4 (clases fd--, fid--, fs--) como atributos, ids y custom properties, y lo repite si GHL cambia nodos.
   7. Cuando GHL terminó de hidratar (evento hydrationDone + 250 ms sin cambios), corre los scripts de la fuente en el
      orden en que los ejecuta el navegador en la fuente (clásicos del body, después defer y module en orden).
   8. (v5/v6) Widgets conectados: parte la .r8-placa de una consulta que tiene widget (I13) y pone la fase subpíxel de la
      fuente debajo de cada bloque con widget (I10/I15, decimal medido por fiel/runtime/fase.py).
   No reescribe efectos: los scripts van tal cual (salvo las adaptaciones de ruta listadas en runtime-<pagina>.json). */
(() => {
  const S = document.currentScript;
  if (!S || window.__FIEL) return;
  const enPreview = !!S.closest('.hl_page-preview--content') || /leadconnectorhq|msgsndr|\/preview\//.test(location.href);
  if (!enPreview || /page-builder|\/builder\//.test(location.href)) return;
  let D;
  try { D = JSON.parse(document.getElementById('fiel-rt-datos').textContent); } catch (e) { console.warn('FIEL: sin datos', e); return; }
  const F = window.__FIEL = { pagina: D.pagina, pathname: D.pathname, t0: performance.now(), log: [], perdidas: 0, listo: false };
  const NAT = { gBCR: Element.prototype.getBoundingClientRect };   // v5: cajas nativas para la fase y la placa
  const t = () => Math.round(performance.now() - F.t0);
  const marca = m => F.log.push([t(), m]);

  // ---- 5. rutas ----
  const BASE = 'https://fuente.invalid' + D.pathname;
  // location que ven los scripts de la fuente (armar.py los envuelve en (function(location){…})): mismo pathname que en
  // la fuente, para que elijan la configuración de su página y resuelvan rutas relativas; search y hash reales.
  F.loc = { get pathname() { return D.pathname; }, get search() { return location.search; }, get hash() { return location.hash; },
    get href() { return BASE + location.search + location.hash; }, origin: 'https://fuente.invalid', host: 'fuente.invalid', hostname: 'fuente.invalid',
    protocol: 'https:', port: '', assign: u => location.assign(u), replace: u => location.replace(u), reload: () => location.reload(), toString() { return this.href; } };
  const MAPA = D.mapa || {};
  const claves = Object.keys(MAPA);
  const traducir = u => {
    if (typeof u !== 'string' || !u || /^(data|blob):/.test(u)) return u;
    let p;
    try { const x = new URL(u, BASE); if (x.origin !== 'https://fuente.invalid' && x.origin !== location.origin) return u; p = decodeURIComponent(x.pathname).replace(/^\/+/, ''); }
    catch (e) { return u; }
    if (MAPA[p]) return MAPA[p];
    const k = claves.find(c => p.endsWith('/' + c) || p === c);
    if (k) return MAPA[k];
    F.log.push([t(), 'sin mapa: ' + p]);
    return u;
  };
  const esBiblio = u => /files\.leadconnectorhq\.com|filesafe\.space|storage\.googleapis\.com\/msgsndr/.test(u || '');
  const gancho = (proto, prop, antes) => {
    const d = Object.getOwnPropertyDescriptor(proto, prop); if (!d || !d.set) return;
    Object.defineProperty(proto, prop, { configurable: true, enumerable: d.enumerable, get: d.get, set(v) { d.set.call(this, antes(this, v)); } });
  };
  gancho(HTMLImageElement.prototype, 'src', (el, v) => { const n = traducir(v); if ((n !== v || esBiblio(n)) && !el.isConnected && el.crossOrigin === null && F.activo) el.crossOrigin = 'anonymous'; return n; });
  gancho(HTMLSourceElement.prototype, 'src', (el, v) => traducir(v));
  gancho(HTMLMediaElement.prototype, 'src', (el, v) => traducir(v));
  gancho(HTMLVideoElement.prototype, 'poster', (el, v) => traducir(v));
  const urlCss = v => typeof v === 'string' ? v.replace(/url\((['"]?)([^'")]+)\1\)/g, (m, q, u) => `url("${traducir(u)}")`) : v;
  const sp = CSSStyleDeclaration.prototype.setProperty;
  CSSStyleDeclaration.prototype.setProperty = function (k, v, pr) { return sp.call(this, k, typeof v === 'string' && v.includes('url(') ? urlCss(v) : v, pr); };
  // En Chromium ≥ 15x las propiedades de estilo (backgroundImage, background…) son propiedades PROPIAS de cada
  // CSSStyleDeclaration (interceptor), no accesores del prototipo: un gancho en el prototipo no se llama nunca (medido 27/11,
  // Edge 158: getOwnPropertyDescriptor(CSSStyleDeclaration.prototype,'backgroundImage') = undefined). Por eso
  // `el.style.backgroundImage = url("/assets-sol/…")` de detalles.js/ronda8.js pedía la ruta relativa (404 o
  // ERR_NAME_NOT_RESOLVED). Se envuelve el getter `style` de los elementos en un Proxy que traduce url() al asignar.
  const proxEst = new WeakMap();
  const envolverEstilo = dec => {
    let pr = proxEst.get(dec); if (pr) return pr;
    const fns = new Map();
    pr = new Proxy(dec, {
      get(tg, k) { const v = Reflect.get(tg, k, tg); if (typeof v !== 'function') return v;
        let f = fns.get(k); if (!f) { f = v.bind(tg); fns.set(k, f); } return f; },
      set(tg, k, v) { if (typeof v === 'string' && v.includes('url(')) v = urlCss(v); return Reflect.set(tg, k, v, tg); },
    });
    proxEst.set(dec, pr); return pr;
  };
  for (const Pr of [HTMLElement.prototype, SVGElement.prototype]) {
    const d = Object.getOwnPropertyDescriptor(Pr, 'style') || Object.getOwnPropertyDescriptor(Element.prototype, 'style');
    if (!d || !d.get) continue;
    Object.defineProperty(Pr, 'style', { configurable: true, enumerable: d.enumerable,
      get() { return envolverEstilo(d.get.call(this)); }, set(v) { d.get.call(this).cssText = typeof v === 'string' ? urlCss(v) : v; } });
  }
  const sa = Element.prototype.setAttribute;
  Element.prototype.setAttribute = function (k, v) {
    if (F.activo && (k === 'src' || k === 'poster' || (k === 'href' && this.tagName === 'image') || k === 'xlink:href')) v = traducir(String(v));
    if (k === 'style' && String(v).includes('url(')) v = urlCss(String(v));
    return sa.call(this, k, v);
  };

  // ---- 5b. ids de sección (contrato C1: la sección fuente id="x" es div#section-x en GHL) ----
  // los scripts de la fuente buscan '#x'; si no hay ningún nodo con id x y sí hay #section-x, se busca ese.
  const IDS = D.idsSeccion || [];
  if (IDS.length) {
    const re = new RegExp('#(' + IDS.map(x => x.replace(/[-]/g, '\\-')).join('|') + ')(?![\\w-])', 'g');
    const gid = Document.prototype.getElementById;
    const tr = sel => typeof sel === 'string' && sel.includes('#') ? sel.replace(re, (m, id) => gid.call(document, id) ? m : (gid.call(document, 'section-' + id) ? '#section-' + id : m)) : sel;
    Document.prototype.getElementById = function (id) { return gid.call(this, id) || (IDS.includes(id) ? gid.call(this, 'section-' + id) : null); };
    for (const P of [Document.prototype, Element.prototype, DocumentFragment.prototype]) for (const k of ['querySelector', 'querySelectorAll']) {
      const o = P[k]; if (o) P[k] = function (s) { return o.call(this, tr(s)); };
    }
    for (const k of ['matches', 'closest']) { const o = Element.prototype[k]; Element.prototype[k] = function (s) { return o.call(this, tr(s)); }; }
  }

  // ---- 5c. padres de la fuente (compilado nativo) ----
  // En el compilado cada nodo de la fuente lleva la clase fz-n y queda envuelto en divs de GHL sin clase de la fuente
  // (.c-wrapper, .image-container, .inner…, con display:contents). Un script que usa `parentElement` recibe ese envoltorio
  // (caja 0×0) en vez del padre de la fuente: medido en las fichas, equipo.js arma el ScrollTrigger de `.sirve-foto img` con
  // trigger `im.parentElement` → GHL daba translateY +21,3 contra −42,6 en la fuente. Mientras corren los scripts de la
  // fuente (F.activo), `parentElement` de un nodo fz-n salta hasta el primer ancestro fz-n. Vue usa parentNode (intacto).
  {
    const dPE = Object.getOwnPropertyDescriptor(Node.prototype, 'parentElement');
    const esFz = n => n && n.nodeType === 1 && n.classList && origCLget(n).contains('fz-n');
    const origCLget = n => Object.getOwnPropertyDescriptor(Element.prototype, 'classList').get.call(n);
    Object.defineProperty(Node.prototype, 'parentElement', { configurable: true, enumerable: dPE.enumerable, get() {
      let x = dPE.get.call(this);
      if (!F.activo || !x || this.nodeType !== 1 || !esFz(this) || esFz(x)) return x;
      let y = x;
      while (y && !esFz(y) && !(y.id === 'preview-container')) y = dPE.get.call(y);
      return y && esFz(y) ? y : x;
    } });
  }

  // ---- 5d. cajas de los nodos con display:contents (D14, isla v4) ----
  // El compilado (v1d) pone display:contents en h1/h2/p de los textos para que su caja sea la de la fuente. Pero un
  // elemento display:contents no tiene caja: getBoundingClientRect() da 0×0 en (0,0). En la fuente esos títulos sí
  // tienen caja. Medido (V16.1): hilo.js calcula `ty = tit.getBoundingClientRect().top - R.top`; a 390 usa
  // `B.h = min(ty-24,130)` y `if (B.h < 56) return` → con caja 0 no dibuja ninguna figura .mot. Mientras corren los
  // scripts de la fuente (F.activo), getBoundingClientRect/getClientRects de un elemento display:contents dentro de la
  // página devuelven la caja de su contenido (un Range sobre sus hijos): lo mismo que ve la fuente.
  {
    const gBCR = Element.prototype.getBoundingClientRect, gCR = Element.prototype.getClientRects;
    const gcs = window.getComputedStyle;
    const esContents = el => { try { return el.isConnected && el.nodeType === 1 && gcs(el).display === 'contents' && !!(el.closest && el.closest('#preview-container')); } catch (e) { return false; } };
    const rango = el => { const r = document.createRange(); r.selectNodeContents(el); return r; };
    // La caja de la LÍNEA (no la de las letras): el Range da el alto de la fuente tipográfica (39 px contra 34 de
    // line-height, medido en gracias-gestion) y corre el top ~3 px. GHL envuelve el texto en divs (text-output > div) cuya
    // caja es justo la que tenía el h1/h2 en la fuente: se usa la del primer ancestro con caja si no contiene otro texto.
    const cajaDe = el => {
      const txt = (el.textContent || '').trim();
      let a = el.parentElement;
      while (a && gcs(a).display === 'contents') a = a.parentElement;
      if (a && (a.textContent || '').trim() === txt) { const r = gBCR.call(a); if (r.width || r.height) return r; }
      const c = rango(el).getBoundingClientRect();
      return (c.width || c.height) ? c : null;
    };
    // v6 (I16.2): una sección con fila de widget conectado (.fz-widget-fila, al final de la sección) es más alta que en la
    // fuente; hilo.js usa ese alto (`B.h = H − y0 − 40`, capa de alto H, avance con min(alto, vh)) y dibujaba otra figura
    // (gracias-cuidadores 12 formas contra 10, capa 1080 contra 360 a 1920). Mientras corren los scripts de la fuente, el
    // alto de esa sección se devuelve sin las filas del widget (el top no cambia: la fila va al final).
    const sinWidget = (el, b) => {
      if (!el.matches || !el.matches('.c-section, section')) return b;
      const fs = el.querySelectorAll('.fz-widget-fila'); if (!fs.length) return b;
      let h = b.height; for (const f of fs) if (!f.parentElement.closest('.fz-widget-fila')) h -= gBCR.call(f).height;
      return new DOMRect(b.x, b.y, b.width, Math.max(0, h));
    };
    Element.prototype.getBoundingClientRect = function () {
      const b = gBCR.call(this);
      if (!F.activo) return b;
      if (b.width || b.height) return sinWidget(this, b);
      if (!esContents(this)) return b;
      return cajaDe(this) || b;
    };
    Element.prototype.getClientRects = function () {
      const l = gCR.call(this);
      if (!F.activo || l.length || !esContents(this)) return l;
      return rango(this).getClientRects();
    };
  }

  // ---- 4. hidratación de una ----
  const IO = window.IntersectionObserver;
  const esHidrata = o => o && !o.root && String(o.rootMargin || '').replace(/\s+/g, ' ').trim() === '0px 0px 100% 0px';
  window.IntersectionObserver = class extends IO {
    constructor(cb, o) {
      super(cb, o);
      if (esHidrata(o) && D.forzarHidratacion !== false) {
        const yo = this, obs = IO.prototype.observe;
        this.observe = function (el) {
          obs.call(yo, el);
          setTimeout(() => { if (!el.isConnected) return; const r = el.getBoundingClientRect();
            try { cb([{ target: el, isIntersecting: true, intersectionRatio: 1, boundingClientRect: r, intersectionRect: r, rootBounds: null, time: performance.now() }], yo); } catch (e) { console.warn('FIEL hidratar', e); } }, 0);
        };
        F.hidratadores = (F.hidratadores || 0) + 1;
      }
    }
  };

  // ---- 1b. clases y atributos de <html> y <body> de la fuente (ej. body.eq-tensiometro, html[data-u1]) ----
  const ponerRaiz = () => {
    for (const [tag, el] of [['html', document.documentElement], ['body', document.body]]) {
      if (!el) continue; const a = (D.raiz || {})[tag] || {};
      for (const [k, v] of Object.entries(a)) {
        if (k === 'class') v.split(/\s+/).filter(Boolean).forEach(c => el.classList.add(c));
        else if (k === 'style') v.split(';').forEach(d => { const i = d.indexOf(':'); if (i > 0) el.style.setProperty(d.slice(0, i).trim(), d.slice(i + 1).trim()); });
        else if (el.getAttribute(k) === null) el.setAttribute(k, v);
      }
    }
  };
  ponerRaiz();
  F.ponerRaiz = ponerRaiz;

  // ---- 2. inline del head de la fuente ----
  const correr = (code, tipo) => {
    const s = document.createElement('script');
    if (tipo) s.type = tipo;
    s.textContent = code; s.dataset.fiel = '1';
    (document.head || document.documentElement).appendChild(s);
    return s;
  };
  (D.headInline || []).forEach(c => { try { correr(c); } catch (e) { console.warn(e); } });
  // ---- 3. importmap ----
  if (D.importmap) { const s = document.createElement('script'); s.type = 'importmap'; s.textContent = D.importmap; document.head.appendChild(s); }

  // ---- 6. C3/C4 ----
  const dec = v => v.replace(/_x([0-9A-F]{2})_/gi, (m, h) => '%' + h).replace(/%[0-9A-F]{2}/gi, m => m) ;
  const decod = v => { try { return decodeURIComponent(dec(v)); } catch (e) { return v; } };
  const restaurar = raiz => {
    (raiz || document).querySelectorAll('[class*="fd--"],[class*="fid--"],[class*="fs--"]').forEach(el => {
      for (const c of el.classList) {
        let m;
        if ((m = c.match(/^fd--([a-z0-9-]+?)--(.*)$/))) { const k = 'data-' + m[1]; const v = decod(m[2]); if (el.getAttribute(k) !== v) sa.call(el, k, v); }
        else if ((m = c.match(/^fid--(.+)$/))) { const v = decod(m[1]); if (!el.id || el.id !== v) { if (!document.getElementById(v)) el.id = v; } }
        else if ((m = c.match(/^fs--([a-z0-9-]+?)--(.*)$/))) { const k = '--' + m[1]; const v = decod(m[2]); const vt = v.includes('url(') ? urlCss(v) : v; if (el.style.getPropertyValue(k) !== vt) el.style.setProperty(k, vt); }
      }
    });
  };
  F.restaurar = restaurar;

  // ---- 6b. clases que ponen los scripts ----
  // Vue reescribe el atributo class de los nodos que GHL controla (la c-section) al re-renderizar, y se lleva las clases que
  // un script agregó con classList (medido en Kit: r6-placa, r7-agua-on, r8-seda-on, kd-host desaparecían). Se recuerda lo
  // que agregan/quitan los scripts por nodo y se repone si Vue lo pisa. Vue usa className/setAttribute, no classList.
  const pedidas = new WeakMap(), vigiladas = new Set();
  const DTL = DOMTokenList.prototype, cAdd = DTL.add, cRem = DTL.remove, cTog = DTL.toggle;
  const dueno = new WeakMap();
  const nodoDe = tl => dueno.get(tl);
  const origCL = Object.getOwnPropertyDescriptor(Element.prototype, 'classList');
  Object.defineProperty(Element.prototype, 'classList', { configurable: true, get() { const tl = origCL.get.call(this); if (!dueno.has(tl)) dueno.set(tl, this); return tl; } });
  const anotar = (tl, c, on) => { if (!F.activo) return; const el = nodoDe(tl); if (!el || !(el.matches && el.matches('.c-section,.c-row,.c-column,.text-output,html,body'))) return;
    let m = pedidas.get(el); if (!m) { m = new Map(); pedidas.set(el, m); vigiladas.add(new WeakRef(el)); } m.set(c, on); };
  DTL.add = function (...cs) { cs.forEach(c => anotar(this, c, true)); return cAdd.apply(this, cs); };
  DTL.remove = function (...cs) { cs.forEach(c => anotar(this, c, false)); return cRem.apply(this, cs); };
  DTL.toggle = function (c, f) { const r = cTog.call(this, c, f); anotar(this, c, r); return r; };
  const reponerClases = () => { for (const w of vigiladas) { const el = w.deref(); if (!el) { vigiladas.delete(w); continue; } const m = pedidas.get(el); if (!m) continue;
      const tl = origCL.get.call(el); for (const [c, on] of m) { if (on && !tl.contains(c)) { cAdd.call(tl, c); F.repuestas = (F.repuestas || 0) + 1; } else if (!on && tl.contains(c)) cRem.call(tl, c); } } };
  F.reponerClases = reponerClases;

  // ---- 7. carga de los scripts de la fuente después de la hidratación ----
  let hyd = false, ultimo = performance.now();
  const alHidratar = () => { if (!hyd) { hyd = true; marca('hydrationDone'); } };
  window.addEventListener('hydrationDone', alHidratar, { once: true });
  document.addEventListener('hydrationDone', alHidratar, { once: true });
  const mo = new MutationObserver(ms => {
    let cambio = false, clases = false;
    for (const m of ms) if (m.type === 'attributes') clases = true; else if (m.type === 'childList' && (m.addedNodes.length || m.removedNodes.length)) {
      cambio = true;
      if (F.listo) for (const n of m.removedNodes) if (n.nodeType === 1 && (n.matches('canvas,video,svg,[class*="det-"],[class*="kd-"],[class*="r8-"]') || n.querySelector && n.querySelector('canvas,video'))) {
        // un script de la fuente puede redibujar su propia capa (hilo.js borra y vuelve a poner .detalle-capa): solo es
        // pérdida si 300 ms después la sección no tiene otro nodo igual.
        const sec = m.target.closest && m.target.closest('[id^=section-]'), firma = n.tagName + '.' + [...n.classList].filter(c => !/^(listo|vivo|on|vis|activo)$/.test(c)).join('.');
        setTimeout(() => { if (sec && sec.isConnected && sec.querySelector(firma.toLowerCase().replace(/^([a-z0-9]+)\./, '$1.').replace(/\.$/, ''))) return;
          F.perdidas++; F.log.push([t(), 'perdido ' + firma.slice(0, 50) + ' en ' + (sec && sec.id)]); }, 300);
      }
    }
    if (clases && F.activo) reponerClases();
    if (cambio) { ultimo = performance.now(); if (F.listo) { clearTimeout(F._r); F._r = setTimeout(() => { restaurar(); reponerClases(); try { F.widgets(); } catch (e) {} }, 60); } }
  });
  const arrancarMO = () => mo.observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ['class'] });
  if (document.documentElement) arrancarMO();

  const cargarSrc = u => new Promise(ok => { const s = document.createElement('script'); s.src = u; s.async = false; s.onload = s.onerror = () => ok(); s.dataset.fiel = '1'; document.head.appendChild(s); });
  const correrModulo = code => new Promise(ok => { const id = 'fm' + Math.random().toString(36).slice(2); window[id] = ok; correr(code + `\n;window[${JSON.stringify(id)}]&&window[${JSON.stringify(id)}]();`, 'module'); setTimeout(ok, 8000); });
  // los scripts de la fuente se escribieron para correr antes de DOMContentLoaded/load; si alguno se registra a esos
  // eventos mientras los corremos (ya pasaron), se le llama enseguida, como haría el navegador en la fuente.
  const ael = EventTarget.prototype.addEventListener;
  let cargando = false;
  EventTarget.prototype.addEventListener = function (tipo, f, o) {
    if (cargando && (tipo === 'DOMContentLoaded' || (tipo === 'load' && (this === window || this === document)))) { setTimeout(() => { try { typeof f === 'function' ? f.call(this, new Event(tipo)) : f.handleEvent(new Event(tipo)); } catch (e) { console.error(e); } }, 0); }
    return ael.call(this, tipo, f, o);
  };
  const ejecutar = async () => {
    ponerRaiz(); restaurar(); F.activo = true; cargando = true; marca('cargo scripts');
    // En la fuente los scripts corren casi en el primer cuadro, con los bucles CSS en t≈0; acá corren ~0,3 s después de
    // hidratar. GSAP lee el transform calculado al crear un tween: si un @keyframes infinito ya giró el nodo, GSAP «hornea»
    // ese giro en el estilo inline (medido: .halo de las fichas quedaba rotado 3°). Se vuelven a t=0 SOLO los bucles
    // infinitos (no las entradas), como en la fuente.
    // Se pausan en t=0 mientras corren los scripts y se reanudan al final (ver 'listo').
    let bucles = [];
    try { bucles = document.getAnimations().filter(a => a.animationName && a.effect && a.effect.getComputedTiming().iterations === Infinity && a.playState === 'running');
      bucles.forEach(a => { a.pause(); a.currentTime = 0; }); } catch (e) {}
    for (const s of D.scripts) {
      try {
        if (s.src) await cargarSrc(s.src);
        else if (s.module) await correrModulo(s.code);
        else correr(s.code);
      } catch (e) { console.error('FIEL script', s.nombre, e); }
      marca('corrió ' + s.nombre);
    }
    await new Promise(r => setTimeout(r, 30));
    // solo los que la CSS sigue pidiendo: si un script apagó el bucle (ej. .r8-seda-on::before{animation:none}), play() lo
    // volvería a prender desligado de la CSS (medido en Kit: seda y r6-agua corrían en GHL y no en la fuente).
    bucles.forEach(a => { try { const tg = a.effect && a.effect.target; if (!tg || !tg.isConnected) return;
      const vigentes = getComputedStyle(tg, a.effect.pseudoElement || null).animationName.split(',').map(x => x.trim());
      if (a.playState === 'paused' && vigentes.includes(a.animationName)) a.play(); else if (!vigentes.includes(a.animationName)) a.cancel(); } catch (e) {} });
    cargando = false; F.listo = true; marca('listo');
    try { F.widgets(); } catch (e) { console.warn('FIEL widgets', e); }
    try { window.ScrollTrigger && ScrollTrigger.refresh(); } catch (e) {}
    window.dispatchEvent(new Event('fiel-listo'));
  };
  const esperar = () => {
    const ini = performance.now();
    const tic = () => {
      const ahora = performance.now();
      const quieto = ahora - ultimo > (D.quietoMs || 250);
      if ((hyd && quieto) || ahora - ini > (D.maxEsperaMs || 6000)) { if (!hyd) marca('sin hydrationDone, sigo'); ejecutar(); }
      else setTimeout(tic, 50);
    };
    tic();
  };
  // ---- 8. widgets conectados (isla v5, ronda 5: I13 + I10/I15) ----
  // GHL suma filas que la fuente no tiene: el calendario/formulario conectado (.fz-widget-fila, D1) o el formulario en la
  // columna de la maqueta (.fz-d7, D7). Dos arreglos medidos por INVESTIGACIÓN que van en la isla porque dependen del alto
  // del widget, que se conoce recién cuando el widget carga (ResizeObserver):
  //  a) I13 · placa partida: ronda8.js pone en cada .s-consulta una .r8-placa (degradé azul, position:absolute;inset:0). Si
  //     la sección lleva un widget, la placa se estira con ella y el fondo bajo los textos queda más claro (cuidadores P3:
  //     fondo Δ26, 3,95:1 contra 5,44:1). Se parte en dos copias del alto de la FUENTE (alto sección − alto del widget):
  //     la de arriba recortada hasta donde empieza el widget, la de abajo corrida el alto del widget y recortada desde ahí.
  //     La copia de abajo copia --r8-s/--r8-rad de la original (las anima ronda8.js con el scroll); con transform-origin
  //     50% 0 en cada copia el corrimiento del scale es el mismo que en la fuente.
  //  b) I10/I15 · fase subpíxel: el widget mide con decimales distintos que lo que reemplaza, y todo lo de abajo queda con
  //     otra parte decimal → el texto se rasteriza distinto (P1 0,45–3,25 %). Por cada bloque con widget se suma a su
  //     margin-bottom lo justo (0–1 px) para que su borde de abajo tenga el MISMO decimal que en la fuente. El decimal de la
  //     fuente lo mide fiel/runtime/fase.py (reducido, por ancho exacto: 1920/768/390) y viaja en D.fase; a otro ancho no
  //     se toca nada (la fuente es fluida: no hay un decimal válido para todos los anchos).
  // En la fuente no corre (no hay isla ni widgets): la fuente contra sí misma no cambia.
  {
    const FASE = D.fase || null;
    const bloques = () => [...document.querySelectorAll('.c-section')].filter(e => !e.parentElement.closest('.c-section'));
    const bloqueDe = el => { let s = el.closest('.c-section'), p; while (s && (p = s.parentElement && s.parentElement.closest('.c-section'))) s = p; return s; };
    const widgets = () => [...document.querySelectorAll('#preview-container .fz-widget-fila, #preview-container .fz-d7')];
    const placas = new WeakMap(), vistos = new WeakSet();
    let ro = null, pend = false;
    const imp = (el, k, v) => el.style.setProperty(k, v, 'important');
    const partir = () => {
      for (const w of document.querySelectorAll('#preview-container .fz-widget-fila')) {
        let host = w.parentElement;
        while (host && !host.querySelector(':scope > .r8-placa:not(.fiel-placa-b)')) host = host.parentElement;
        if (!host || !host.closest('#preview-container')) continue;
        const A = host.querySelector(':scope > .r8-placa:not(.fiel-placa-b)');
        let st = placas.get(host);
        if (!st || st.A !== A || !st.B.isConnected) {
          if (st && st.B.isConnected) st.B.remove();
          const B = A.cloneNode(true); B.classList.add('fiel-placa-b'); A.after(B);
          st = { A, B }; placas.set(host, st);
          const copiar = () => { for (const k of ['--r8-s', '--r8-rad']) { const v = A.style.getPropertyValue(k); if (B.style.getPropertyValue(k) !== v) B.style.setProperty(k, v); } };
          new MutationObserver(copiar).observe(A, { attributes: true, attributeFilter: ['style'] }); copiar();
          marca('placa partida en ' + ((bloqueDe(host) || host).id || '?'));
        }
        const S = NAT.gBCR.call(host), W = NAT.gBCR.call(w);
        const hw = W.height, wt = W.top - S.top, hs = S.height - hw;
        if (!(hw > 0 && hs > 0 && wt >= 0)) continue;
        for (const [e, top, clip] of [[st.A, 0, `inset(0px 0px ${(hs - wt).toFixed(3)}px 0px)`], [st.B, hw, `inset(${wt.toFixed(3)}px 0px 0px 0px)`]]) {
          imp(e, 'bottom', 'auto'); imp(e, 'height', hs.toFixed(3) + 'px'); imp(e, 'top', top.toFixed(3) + 'px'); imp(e, 'clip-path', clip);
        }
        F.placa = { hw: +hw.toFixed(3), wt: +wt.toFixed(3), hs: +hs.toFixed(3) };
      }
    };
    const frac = x => x - Math.floor(x);
    const fase = () => {
      const lista = FASE && FASE[String(innerWidth)];
      const secs = [...new Set(widgets().map(bloqueDe).filter(Boolean))];
      for (const s of secs) if (s.dataset.fielFase) { s.style.removeProperty('margin-bottom'); delete s.dataset.fielFase; }
      if (!lista) return;
      const todos = bloques();
      secs.sort((a, b) => todos.indexOf(a) - todos.indexOf(b));
      F.fase = [];
      for (const s of secs) {
        const i = todos.indexOf(s);
        const ok = x => !!x && x[0].split(' ').every(c => s.classList.contains(c));
        let src = ok(lista[i]) ? lista[i] : null;
        if (!src) {   // por clases y orden, si GHL tiene otro número de bloques que la fuente
          const cand = lista.filter(ok);
          const mios = cand.length ? todos.filter(x => cand[0][0].split(' ').every(c => x.classList.contains(c))) : [];
          src = cand[mios.indexOf(s)] || null;
        }
        if (!src || src[2] === null || getComputedStyle(s).transform !== 'none') { F.fase.push([s.id, 'sin dato']); continue; }
        const abajo = NAT.gBCR.call(s).bottom + scrollY;
        // en 1/64 px (la unidad del layout de Chromium: un margen de .203 se trunca a 12/64 y queda corrido 1/64, medido)
        const k = ((Math.round(src[2] * 64) - Math.round(frac(abajo) * 64)) % 64 + 64) % 64, m = k / 64;
        if (!k) { F.fase.push([s.id, 0]); continue; }
        const mb = parseFloat(getComputedStyle(s).marginBottom) || 0;
        imp(s, 'margin-bottom', (mb + m).toFixed(6) + 'px'); s.dataset.fielFase = m.toFixed(6);
        F.fase.push([s.id, +m.toFixed(3)]);
      }
    };
    const todo = () => { pend = false; try { partir(); } catch (e) { console.warn('FIEL placa', e); } try { fase(); } catch (e) { console.warn('FIEL fase', e); } };
    F.widgets = () => {
      const ws = widgets(); if (!ws.length) return;
      if (!ro) ro = new ResizeObserver(() => { if (!pend) { pend = true; requestAnimationFrame(todo); } });
      for (const el of [document.getElementById('preview-container') || document.body, ...ws, ...ws.map(bloqueDe)]) if (el && !vistos.has(el)) { vistos.add(el); ro.observe(el); }
      todo();
    };
  }

  if (document.readyState === 'loading') ael.call(document, 'DOMContentLoaded', () => { restaurar(); esperar(); }); else esperar();
  marca('isla');
})();
