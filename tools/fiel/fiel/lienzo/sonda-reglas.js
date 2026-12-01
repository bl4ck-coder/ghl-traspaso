// LIENZO · tanda 24 · sonda SOLO LECTURA de REGLAS (kit section-seguimiento, ki-10/11/12 = 3 con las mismas alturas).
// Para dejar de adivinar: por cada nodo de la cadena (window.__OBJ y sus ancestros hasta la sección window.__SEC, más
// los ítems efectivos de su grilla bajando por display:contents) lee en el lienzo REAL del editor:
//  · getComputedStyle completo de la caja (display, grid-template-rows/columns, row-gap, padding, margin, min/max/height,
//    box-sizing, align/justify, position, contain, container) y de sus ::before / ::after (content, display, position,
//    height, margin, grid-row);
//  · TODAS las reglas CSS que lo tocan (style rules de todas las hojas, bajando por @media/@container/@supports/@layer),
//    con su hoja (nodo dueño: tag#id.clase o href), índice, selector, especificidad calculada, si es para el pseudo,
//    condición (@media «aplica» con matchMedia; @container se deja el texto) y SOLO las declaraciones de caja.
//  · el estilo en línea (style="…") del nodo.
// No escribe nada en la página: solo cambia el preset de ancho y vuelve a desktop.
// window.__SEC = 'section-seguimiento'; window.__OBJ = '.fila-contexto'; window.__PRESETS opcional.
(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const CAJA = ['display', 'position', 'boxSizing', 'width', 'height', 'minWidth', 'minHeight', 'maxHeight', 'margin',
    'marginTop', 'marginBottom', 'padding', 'paddingTop', 'paddingBottom', 'borderTopWidth', 'borderBottomWidth',
    'gridTemplateRows', 'gridTemplateColumns', 'gridAutoRows', 'gridAutoFlow', 'rowGap', 'columnGap', 'gridRow',
    'gridColumn', 'alignItems', 'alignContent', 'alignSelf', 'justifyItems', 'flexDirection', 'flexWrap', 'flex',
    'contain', 'containerType', 'overflow', 'transform', 'inset', 'zIndex', 'aspectRatio', 'content'];
  const PS = ['content', 'display', 'position', 'width', 'height', 'minHeight', 'margin', 'padding', 'gridRow',
    'gridColumn', 'inset', 'transform', 'boxSizing'];
  const PROP_RE = /^(display|position|box-sizing|(min-|max-)?(width|height)|margin|padding|border(-top|-bottom)?(-width)?|grid|row-gap|column-gap|gap|align|justify|place|flex|contain|container|overflow|inset|top|bottom|aspect-ratio|content|order|translate|transform)/;
  const presets = window.__PRESETS || ['desktop', 'tablet', 'mobile'];
  const res = {sec: window.__SEC, obj: window.__OBJ, presets: {}};
  // especificidad simple (a,b,c) de un selector complejo (sin :where; :is/:not/:has = el argumento más alto)
  const espec = sel => {
    let a = 0, b = 0, c = 0, s = sel.replace(/:where\((?:[^()]|\([^()]*\))*\)/g, '');
    s = s.replace(/:(is|not|has|matches)\(((?:[^()]|\([^()]*\))*)\)/g, (m, f, arg) => {
      const mx = arg.split(',').map(espec).sort((x, y) => (y[0] - x[0]) || (y[1] - x[1]) || (y[2] - x[2]))[0] || [0, 0, 0];
      a += mx[0]; b += mx[1]; c += mx[2]; return ' ';
    });
    a += (s.match(/#[\w-]+/g) || []).length;
    b += (s.match(/\.[\w-]+|\[[^\]]*\]|:(?!:)[\w-]+(\([^)]*\))?/g) || []).length;
    c += (s.match(/(^|[\s>+~(])[a-zA-Z][\w-]*/g) || []).length + (s.match(/::[\w-]+/g) || []).length;
    return [a, b, c];
  };
  const hojaDe = sh => {
    const n = sh.ownerNode;
    if (sh.href) return sh.href.slice(-80);
    if (!n) return '(sin dueño)';
    const cl = (n.className && n.className.toString ? n.className.toString() : '').trim().split(/\s+/).slice(0, 3).join('.');
    const pad = n.parentElement ? (n.parentElement.id || (n.parentElement.className || '').toString().split(/\s+/)[0]) : '';
    return `${n.tagName}${n.id ? '#' + n.id : ''}${cl ? '.' + cl : ''}<${pad}`;
  };
  const reglas = [];   // [{hoja, i, sel, cond, aplica, decl}]
  const juntar = (lista, hoja, cond, aplica) => {
    for (let i = 0; i < lista.length; i++) {
      const r = lista[i];
      try {
        if (r.type === 1) {
          const decl = [];
          for (let k = 0; k < r.style.length; k++) {
            const p = r.style[k];
            if (PROP_RE.test(p)) decl.push(p + ':' + r.style.getPropertyValue(p) + (r.style.getPropertyPriority(p) ? '!important' : ''));
          }
          if (decl.length) reglas.push({hoja, i, sel: r.selectorText, cond, aplica, decl});
          if (r.cssRules && r.cssRules.length) juntar(r.cssRules, hoja, cond + ' &' + r.selectorText.slice(0, 40), aplica);
        } else if (r.media && r.cssRules) {
          let ok = true; try { ok = matchMedia(r.media.mediaText).matches; } catch (e) {}
          juntar(r.cssRules, hoja, cond + ' @media ' + r.media.mediaText, aplica && ok);
        } else if (r.cssRules) {
          const t = r.conditionText || r.name || r.cssText.slice(0, 40);
          juntar(r.cssRules, hoja, cond + ' @' + (r.constructor && r.constructor.name || '?') + ' ' + t, aplica);
        }
      } catch (e) {}
    }
  };
  const leerReglas = () => {
    reglas.length = 0;
    for (const sh of document.styleSheets) { try { juntar(sh.cssRules, hojaDe(sh), '', true); } catch (e) {} }
  };
  const quePegan = (e) => {
    const out = [];
    for (const r of reglas) {
      for (const parte of r.sel.split(/,(?![^()]*\))/)) {
        const p = parte.trim(); let ps = '', base = p;
        const m = p.match(/::?(before|after)\s*$/);
        if (m) { ps = '::' + m[1]; base = p.slice(0, m.index) || '*'; }
        let ok = false; try { ok = e.matches(base); } catch (x) {}
        if (ok) out.push({hoja: r.hoja, i: r.i, sel: p.slice(0, 300), esp: espec(p).join(','), ps, cond: r.cond.trim(), aplica: r.aplica, decl: r.decl});
      }
    }
    return out;
  };
  for (const p of presets) {
    const btn = document.getElementById('pg-website-builder__btn--' + p);
    if (btn) { btn.click(); await sleep(3500); }
    const pv = document.querySelector('#previewer');
    if (!pv) { res.presets[p] = {error: 'sin #previewer'}; continue; }
    const R = pv.getBoundingClientRect();
    const s = pv.querySelector('#' + CSS.escape(window.__SEC));
    const o = s && s.querySelector(window.__OBJ);
    if (!s || !o) { res.presets[p] = {error: 'no está ' + (s ? window.__OBJ : window.__SEC), ancho: Math.round(R.width)}; continue; }
    leerReglas();
    const caja = e => { const r = e.getBoundingClientRect(); return [r.left - R.left, r.top - R.top + pv.scrollTop, r.width, r.height].map(v => Math.round(v * 10) / 10); };
    const ficha = (e, rol) => {
      const c = getComputedStyle(e), st = {}; for (const k of CAJA) st[k] = c[k];
      const pseudo = {};
      for (const ps of ['::before', '::after']) { const q = getComputedStyle(e, ps), x = {}; for (const k of PS) x[k] = q[k]; pseudo[ps] = x; }
      return {rol, tag: e.tagName, id: e.id || '', cls: (e.className || '').toString().slice(0, 200), caja: caja(e), st, pseudo,
        enLinea: e.getAttribute('style') || '', reglas: quePegan(e)};
    };
    const cadena = [];
    for (let e = o; e; e = e.parentElement) { cadena.push(ficha(e, e === o ? 'objeto' : 'ancestro')); if (e === s) break; }
    // ítems efectivos de la grilla/flex del objeto: hijos bajando por display:contents (incluye <style>, que GHL deja
    // en el árbol: si su display no es none es una pista más de la grilla)
    const items = [];
    const bajar = (e, d) => { for (const h of e.children) {
      const c = getComputedStyle(h);
      if (c.display === 'contents') { items.push({d, tag: h.tagName, cls: (h.className || '').toString().slice(0, 120), display: 'contents'}); bajar(h, d + 1); }
      else items.push(Object.assign({d}, ficha(h, 'item'), {reglas: undefined}));
    } };
    bajar(o, 0);
    res.presets[p] = {ancho: Math.round(R.width), seccion: caja(s), cadena, items, nReglas: reglas.length};
  }
  const b = document.getElementById('pg-website-builder__btn--desktop'); if (b) { b.click(); await sleep(800); }
  return res;
})()
