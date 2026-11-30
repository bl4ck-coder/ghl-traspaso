// VERIFICADOR · R5b (D26/H15) · P6-scroll: scroll fantasma dentro del lienzo del editor (solo lectura; restaura todo).
// window.__scroll(pv) → {nodos:[...], bordes:[...], huecos:[...], extra}
//  · nodos: todo nodo de #previewer (incluido él) con scrollHeight>clientHeight+1 o scrollWidth>clientWidth+1 que de verdad
//    se mueve con scrollTop/scrollLeft += 50, o que muestra barra (overflow auto/scroll con canal de barra).
//  · bordes: en el borde entre cada par de secciones, el nodo bajo el puntero y sus ancestros hasta #previewer: si alguno se
//    mueve con scroll (lo que haría la rueda ahí), falla.
//  · huecos/extra: alto del lienzo que no es de ninguna sección (espacio entre una sección y la siguiente o al final).
window.__scroll = (pv) => {
  const out = {nodos: [], bordes: [], huecos: [], extra: 0};
  const desc = e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + [...e.classList].slice(0, 4).map(c => '.' + c).join('');
  const sec = e => { const s = e.closest('.c-section'); return s ? (s.id || '?') : '-'; };
  const capa = e => !!e.closest('[class*="anim-"],[class*="det-"],.r8-placa,.kd-aura,.halo,[class*="capa"]');
  const mueve = e => {
    const r = {y: false, x: false};
    if (e.scrollHeight > e.clientHeight + 1) { const t = e.scrollTop; e.scrollTop = t + 50; r.y = e.scrollTop !== t; e.scrollTop = t; }
    if (e.scrollWidth > e.clientWidth + 1) { const l = e.scrollLeft; e.scrollLeft = l + 50; r.x = e.scrollLeft !== l; e.scrollLeft = l; }
    return r;
  };
  for (const e of pv.querySelectorAll('*')) {  // #previewer es el scroller legítimo del lienzo (la página): no cuenta
    const oy = e.scrollHeight > e.clientHeight + 1, ox = e.scrollWidth > e.clientWidth + 1;
    const cs = getComputedStyle(e);
    const barras = (/(auto|scroll)/.test(cs.overflowY) && e.offsetWidth - e.clientWidth > 1 + parseFloat(cs.borderLeftWidth) + parseFloat(cs.borderRightWidth)) ||
                   (/(auto|scroll)/.test(cs.overflowX) && e.offsetHeight - e.clientHeight > 1 + parseFloat(cs.borderTopWidth) + parseFloat(cs.borderBottomWidth));
    if (!oy && !ox && !barras) continue;
    const m = mueve(e);
    if (m.y || m.x || barras) out.nodos.push({n: desc(e), sec: sec(e), dy: Math.round(e.scrollHeight - e.clientHeight), dx: Math.round(e.scrollWidth - e.clientWidth),
      mueve_y: m.y, mueve_x: m.x, barras, ov: cs.overflowX + '/' + cs.overflowY, capa: capa(e)});
  }
  // scroller del lienzo (ancestro de #previewer): es el scroll legítimo de la página; lo uso para traer cada borde a la vista
  let sc = pv.parentElement;
  while (sc && sc !== document.body) { const c = getComputedStyle(sc); if (/(auto|scroll)/.test(c.overflowY) && sc.scrollHeight > sc.clientHeight + 5) break; sc = sc.parentElement; }
  if (!sc || sc === document.body) sc = document.scrollingElement;
  const t0 = sc.scrollTop;
  const secs = [...pv.querySelectorAll('.c-section')].filter(s => !s.parentElement.closest('.c-section'));
  const pr = pv.getBoundingClientRect(); let suma = 0;
  for (let i = 0; i < secs.length; i++) {
    const r = secs[i].getBoundingClientRect(); suma += r.height;
    if (i + 1 < secs.length) {
      const n = secs[i + 1].getBoundingClientRect(); const g = n.top - r.bottom;
      if (Math.abs(g) > 0.5) out.huecos.push({entre: (secs[i].id || i) + ' → ' + (secs[i + 1].id || i + 1), px: Math.round(g * 10) / 10});
      // borde a mitad de la ventana del scroller
      const vh = sc === document.scrollingElement ? innerHeight : sc.clientHeight;
      const top0 = sc === document.scrollingElement ? 0 : sc.getBoundingClientRect().top;
      sc.scrollTop += (r.bottom - top0) - vh / 2;
      const r2 = secs[i].getBoundingClientRect();
      for (const dy of [-2, 2]) {
        const y = r2.bottom + dy, x = pr.left + pr.width / 2;
        let e = document.elementFromPoint(x, y);
        for (; e && e !== pv; e = e.parentElement) {
          if (e === sc) break;
          const m = mueve(e);
          if (m.y || m.x) { { const c = getComputedStyle(e); out.bordes.push({entre: (secs[i].id || i) + ' → ' + (secs[i + 1].id || i + 1), dy, n: desc(e), sec: sec(e), capa: capa(e), ov: c.overflowX + '/' + c.overflowY}); } break; }
        }
      }
    }
  }
  sc.scrollTop = t0;
  // alto de scroll que sobra después de la última sección (cola en blanco del lienzo)
  const ult = secs[secs.length - 1];
  out.extra = ult ? Math.round((sc.scrollHeight - (ult.getBoundingClientRect().bottom - (sc === document.scrollingElement ? 0 : sc.getBoundingClientRect().top) + sc.scrollTop)) * 10) / 10 : 0;
  out.scroller = desc(sc); out.suma = Math.round(suma);
  out.secciones = secs.length;
  return out;
};
