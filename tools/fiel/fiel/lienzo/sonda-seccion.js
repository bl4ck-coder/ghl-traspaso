// LIENZO · tanda 21 · sonda SOLO LECTURA: vuelca el árbol DOM real del lienzo del editor de GHL de UNA sección, en los
// anchos pedidos, para poder reproducirlo después en una maqueta (gestión visita/orden, kit seguimiento).
// No escribe nada en la página: solo cambia el preset de ancho (botones del editor) y vuelve a desktop al final.
// window.__SEC = id de la sección (ej. 'section-visita'); window.__PRESETS = ['desktop','tablet','mobile'] (opcional).
// Devuelve {sec, presets:{<p>:{ancho, nodos:[...], html}}}. Cada nodo: profundidad, tag, id, clases completas, caja
// relativa al #previewer (x, y con scroll, w, h), y los estilos computados que deciden la caja. Incluye los display:contents
// (marcados) para ver la cadena entera que arma GHL (c-row>.inner>c-column>.inner>c-wrapper>…>.tiptap).
(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const PROPS = ['display', 'position', 'boxSizing', 'width', 'height', 'minWidth', 'maxWidth', 'minHeight', 'maxHeight',
    'margin', 'padding', 'borderWidth', 'flexDirection', 'flexWrap', 'flex', 'alignItems', 'justifyContent', 'gap',
    'gridTemplateColumns', 'gridTemplateRows', 'gridColumn', 'gridRow', 'alignSelf', 'order', 'fontSize', 'lineHeight',
    'whiteSpace', 'overflow', 'transform', 'aspectRatio', 'objectFit', 'containerType', 'zIndex', 'inset'];
  const presets = window.__PRESETS || ['desktop', 'tablet', 'mobile'];
  const res = {sec: window.__SEC, presets: {}};
  for (const p of presets) {
    const btn = document.getElementById('pg-website-builder__btn--' + p);
    if (btn) { btn.click(); await sleep(3500); }
    const pv = document.querySelector('#previewer');
    if (!pv) { res.presets[p] = {error: 'sin #previewer'}; continue; }
    const R = pv.getBoundingClientRect();
    const s = pv.querySelector('#' + CSS.escape(window.__SEC)) || [...pv.querySelectorAll('.c-section')].find(e => e.id === window.__SEC);
    if (!s) { res.presets[p] = {error: 'no está la sección', ancho: Math.round(R.width)}; continue; }
    const nodos = [];
    const walk = (e, d) => {
      if (nodos.length > 1500) return;
      if (e.classList && e.classList.contains('ui')) return;          // controles del editor, no son de la página
      const c = getComputedStyle(e), r = e.getBoundingClientRect(), st = {};
      for (const k of PROPS) st[k] = c[k];
      nodos.push({d, tag: e.tagName, id: e.id || '', cls: (e.className && e.className.baseVal !== undefined ? e.className.baseVal : (e.className || '')).toString(),
        caja: [r.left - R.left, r.top - R.top + pv.scrollTop, r.width, r.height].map(v => Math.round(v * 10) / 10),
        st, txt: [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim().slice(0, 60),
        antes: getComputedStyle(e, '::before').content !== 'none' ? getComputedStyle(e, '::before').display : '',
        despues: getComputedStyle(e, '::after').content !== 'none' ? getComputedStyle(e, '::after').display : ''});
      if (e.tagName === 'svg') return;
      for (const h of e.children) walk(h, d + 1);
    };
    walk(s, 0);
    // HTML de la sección sin los dibujos internos de los svg (para armar la maqueta con la misma cadena)
    const cl = s.cloneNode(true);
    cl.querySelectorAll('svg *').forEach(n => n.remove());
    cl.querySelectorAll('.ui').forEach(n => n.remove());
    res.presets[p] = {ancho: Math.round(R.width), seccion: nodos[0] && nodos[0].caja, nodos, html: cl.outerHTML.slice(0, 400000)};
  }
  const b = document.getElementById('pg-website-builder__btn--desktop'); if (b) { b.click(); await sleep(800); }
  return res;
})()
