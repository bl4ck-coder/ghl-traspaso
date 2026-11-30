// MOVIMIENTO · sonda solo lectura en el iframe del editor de GHL: ¿qué movimiento corre en el lienzo (#previewer)?
// Responde: corre la isla/scripts de la página? animaciones CSS vivas (por nombre)? transiciones? revela/visto?
// canvas dibujados? capas decorativas que tapan textos (elementFromPoint)? reduced-motion?
(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const pv = document.querySelector('#previewer'); if (!pv) return {error: 'sin #previewer'};
  const out = {url: location.href.slice(0, 80), innerWidth, rm: matchMedia('(prefers-reduced-motion: reduce)').matches};
  out.isla = !!window.__FIEL; out.gsap = !!window.gsap; out.st = !!window.ScrollTrigger;
  out.scriptsEnPreviewer = pv.querySelectorAll('script').length;
  out.scriptsDePagina = [...document.scripts].filter(s => /fiel|isla|hilo|equipo|detalles|ronda8|gsap/i.test(s.src + s.textContent.slice(0, 300))).length;
  out.codigoCustom = [...pv.querySelectorAll('*')].filter(e => /HTML\/Javascript|custom-code|c-custom-code/i.test(e.className + ' ' + (e.childElementCount ? '' : e.textContent))).slice(0, 5).map(e => (e.className + '').slice(0, 60));
  const an = pv.getAnimations ? document.getAnimations().filter(a => a.effect && a.effect.target && pv.contains(a.effect.target)) : [];
  const porNombre = {};
  for (const a of an) { const k = (a.animationName || (a.transitionProperty ? 'transition:' + a.transitionProperty : a.constructor.name)) ; const t = a.effect.target; const c = (t.className && t.className.baseVal !== undefined ? t.className.baseVal : t.className) || t.tagName;
    (porNombre[k] = porNombre[k] || {n: 0, estado: {}, ej: (c + '').slice(0, 60)}).n++; porNombre[k].estado[a.playState] = (porNombre[k].estado[a.playState] || 0) + 1; }
  out.animaciones = porNombre; out.nAnim = an.length;
  // keyframes declarados en el doc
  const kf = new Set(); for (const sh of document.styleSheets) { try { for (const r of sh.cssRules) if (r.type === 7) kf.add(r.name); } catch (e) {} }
  out.keyframesDeclarados = kf.size;
  // revela
  const rev = pv.querySelectorAll('.revela'); out.revela = {n: rev.length, visto: pv.querySelectorAll('.revela.visto').length,
    op0: [...rev].filter(e => +getComputedStyle(e).opacity < 0.05).length};
  out.js = document.documentElement.classList.contains('js') || document.body.classList.contains('js');
  // canvas
  out.canvas = [...pv.querySelectorAll('canvas')].map(c => { let px = null; try { const g = c.getContext('2d'); if (g && c.width) { const d = g.getImageData(0, 0, Math.min(c.width, 40), Math.min(c.height, 40)).data; px = d.some(v => v) ? 'dibujado' : 'vacío'; } else px = 'webgl/sin 2d'; } catch (e) { px = 'err'; } return [c.className.slice(0, 40), c.width, c.height, px]; });
  // capas decorativas: tapan textos?
  const capas = [...pv.querySelectorAll('.detalle-capa, .kd-aura, .r8-placa, .r7-agua, [class*="capa"], [class*="aura"]')];
  out.capas = capas.slice(0, 12).map(e => { const c = getComputedStyle(e); return [(e.className.baseVal ?? e.className).slice(0, 40), c.pointerEvents, c.position, c.zIndex]; });
  const textos = [...pv.querySelectorAll('.tiptap p, .tiptap h1, .tiptap h2, .tiptap h3, .tiptap li')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 5 && r.height > 5 && r.top > 0 && r.bottom < innerHeight; }).slice(0, 40);
  out.tapados = textos.map(e => { const r = e.getBoundingClientRect(); const h = document.elementFromPoint(r.x + Math.min(20, r.width / 2), r.y + r.height / 2); return h && (e.contains(h) || h.contains(e)) ? null : [e.textContent.trim().slice(0, 30), h ? ((h.className.baseVal ?? h.className) + '').slice(0, 50) : 'nada']; }).filter(Boolean);
  out.textosMirados = textos.length;
  // ¿se mueven? dos lecturas de transform de los animados, 800 ms
  const vivos = an.filter(a => a.playState === 'running').slice(0, 20).map(a => a.effect.target);
  const t1 = vivos.map(e => getComputedStyle(e).transform + getComputedStyle(e).opacity); await sleep(800);
  out.seMueven = vivos.filter((e, i) => getComputedStyle(e).transform + getComputedStyle(e).opacity !== t1[i]).length + '/' + vivos.length;
  return out;
})()
