// VERIFICADOR · R5b (D23/H13; t23: + formularios D30) · rasgos de presentación «en reposo» de una página GHL, iguales en la preview y en el lienzo
// del editor: secciones, textos (caja, líneas, tipografía, color), imágenes (caja, recorte) y cards (fondo, borde, radio,
// sombra). Uso: definir y llamar window.__rasgos(raiz) con raiz = document (preview) o #previewer (editor).
// Todo relativo a la caja de la sección (las secciones se emparejan por id). Solo lectura.
window.__rasgos = (raiz) => {
  const norm = t => (t || '').replace(/\s+/g, ' ').trim();
  const r1 = v => Math.round(v * 10) / 10;
  const R0 = (raiz === document ? document.documentElement : raiz).getBoundingClientRect();
  const sy = raiz === document ? 0 : 0;
  let secs = [...raiz.querySelectorAll('.c-section')].filter(s => !s.parentElement.closest('.c-section'));
  const caja = e => { const r = e.getBoundingClientRect(); return [r.left - R0.left, r.top - R0.top + sy, r.width, r.height].map(r1); };
  const bc = secs.map(caja);
  const fuera = e => e.closest('.ui, .ui-element, style, script, noscript, template, [class*=overlay], [class*=toolbar], .c-custom-code, .detalle-capa, canvas, .kd-aura');
  // visible = visibility visible y opacidad acumulada > 0.02 (no uso checkVisibility: da false con display:contents, que GHL e
  // isla.js usan en títulos y envoltorios)
  const vis = e => { if (getComputedStyle(e).visibility !== 'visible') return false; let o = 1;
    for (let x = e; x && x !== raiz && x.nodeType === 1; x = x.parentElement) o *= parseFloat(getComputedStyle(x).opacity);
    return o > 0.02; };
  const sec = e => secs.findIndex(s => s.contains(e));
  const rel = (b, c) => [r1(c[0] - bc[b][0]), r1(c[1] - bc[b][1]), c[2], c[3]];
  const GHL = /^(c-|fz-|crich|cheading|cparagraph|csub|cimage|cbutton|ccol|crow|cnav|section-|row-|col-|hl[-_]|inner$|vertical|horizontal|full|bg-|text-output|ProseMirror|tiptap|ui|selected|hover|active|is-|v-|el-|image-container|svg-component|sortable|draggable|elementor)/;
  const RUIDO = /^(row|col|false|true|visto|activo|revela|focus:.*|outline-.*|fs--.*|fd--.*|fz-.*|det-.*)$/;
  const firma = e => e.tagName + '.' + [...e.classList].filter(c => !GHL.test(c) && !RUIDO.test(c) && !/[A-Za-z0-9]{10}$/.test(c)).sort().join('.');
  // En el lienzo TipTap repinta cada c-rich-text: borra img/svg/span/div y sus clases (atomos.py L02) y LIENZO redibuja esas
  // cajas como ::before/::after con la imagen de fondo. Por eso: (1) dentro de un texto enriquecido las cards se emparejan
  // por geometría (clave 'rt'), no por clase; (2) también se miden los pseudos con imagen o decoración (caja aproximada:
  // getBoundingClientRect no existe para pseudos → aprox:true, el juicio afloja solo la posición, no el tamaño).
  const RT = '.c-rich-text, .text-output, .ProseMirror, .tiptap';
  const enRT = e => !!e.closest(RT);
  const urlDe = v => { if (/url\(["']?data:/.test(v || '')) return 'data-svg'; const m = /url\(["']?[^)"']*\/([^/)"'?]+)/.exec(v || ''); return m ? m[1].replace(/^[0-9a-f]{8,}[-_]?/, '') : ''; };
  const pseudos = (e, b, rr, cs) => {
    for (const ps of ['::before', '::after']) {
      const q = getComputedStyle(e, ps); if (!q.content || q.content === 'none' || q.content === 'normal' || q.display === 'none') continue;
      const w = parseFloat(q.width), h = parseFloat(q.height); if (!(w >= 4 && h >= 4)) continue;
      if (q.visibility !== 'visible' || parseFloat(q.opacity) < 0.02) continue;
      const bl = parseFloat(cs.borderLeftWidth), bt = parseFloat(cs.borderTopWidth); let x, y;
      if (/absolute|fixed/.test(q.position)) {
        // t6: el bloque contenedor del pseudo absoluto es el propio elemento SOLO si está posicionado (o con transform);
        // si no, el ancestro posicionado más cercano (antes se usaba siempre el elemento → cajas imposibles, y=−4274, L14).
        let ce = e, cr = rr, cc = cs;
        const posic = c => c.position !== 'static' || (c.transform && c.transform !== 'none');
        if (q.position === 'fixed') { cr = {left: 0, top: 0, right: innerWidth, bottom: innerHeight}; cc = {borderLeftWidth: 0, borderTopWidth: 0, borderRightWidth: 0, borderBottomWidth: 0}; }
        else if (!posic(cs)) { ce = e.parentElement; while (ce && ce !== document.documentElement && !posic(getComputedStyle(ce))) ce = ce.parentElement;
          ce = ce || document.documentElement; cr = ce.getBoundingClientRect(); cc = getComputedStyle(ce); }
        const cbl = parseFloat(cc.borderLeftWidth) || 0, cbt = parseFloat(cc.borderTopWidth) || 0;
        x = q.left !== 'auto' ? cr.left + cbl + parseFloat(q.left) : cr.right - (parseFloat(cc.borderRightWidth) || 0) - parseFloat(q.right) - w;
        y = q.top !== 'auto' ? cr.top + cbt + parseFloat(q.top) : cr.bottom - (parseFloat(cc.borderBottomWidth) || 0) - parseFloat(q.bottom) - h;
      } else if (/grid/.test(cs.display) && /^\d+$/.test(q.gridRowStart) && /^\d+$/.test(q.gridColumnStart)) {
        // t16 (D28): pseudo estático que es una celda de grilla (ícono de la pregunta abierta, faq_abiertas.py) → su caja
        // sale de las pistas RESUELTAS de la grilla (getComputedStyle da px), no de la esquina del contenido (antes: Δy +58).
        const pistas = t => t.split(/\s+/).map(parseFloat).filter(v => !isNaN(v));
        const cols = pistas(cs.gridTemplateColumns), rows = pistas(cs.gridTemplateRows);
        const cg = parseFloat(cs.columnGap) || 0, rg = parseFloat(cs.rowGap) || 0;
        const ci = +q.gridColumnStart - 1, ri = +q.gridRowStart - 1;
        if (ci < cols.length && ri < rows.length) {
          const cx = rr.left + bl + parseFloat(cs.paddingLeft) + cols.slice(0, ci).reduce((m, v) => m + v + cg, 0);
          const cy = rr.top + bt + parseFloat(cs.paddingTop) + rows.slice(0, ri).reduce((m, v) => m + v + rg, 0);
          const al = q.alignSelf === 'auto' || q.alignSelf === 'normal' ? cs.alignItems : q.alignSelf;
          const ju = q.justifySelf === 'auto' || q.justifySelf === 'normal' ? cs.justifyItems : q.justifySelf;
          const off = (modo, libre) => /center/.test(modo) ? libre / 2 : /end/.test(modo) ? libre : 0;
          x = cx + off(ju, cols[ci] - w); y = cy + off(al, rows[ri] - h);
        } else { x = rr.right - parseFloat(cs.borderRightWidth) - parseFloat(cs.paddingRight) - w; y = rr.bottom - parseFloat(cs.borderBottomWidth) - parseFloat(cs.paddingBottom) - h; }
      } else if (ps === '::before') { x = rr.left + bl + parseFloat(cs.paddingLeft); y = rr.top + bt + parseFloat(cs.paddingTop); }
      else { x = rr.right - parseFloat(cs.borderRightWidth) - parseFloat(cs.paddingRight) - w; y = rr.bottom - parseFloat(cs.borderBottomWidth) - parseFloat(cs.paddingBottom) - h;
        // t18 (LIENZO, cu-4): ::after estático que es ítem de una fila flex (align-items/align-self center) → centrado en la caja de contenido
        if (/flex/.test(cs.display) && !/column/.test(cs.flexDirection)) { const al = q.alignSelf === 'auto' || q.alignSelf === 'normal' ? cs.alignItems : q.alignSelf;
          if (/center/.test(al)) { const ct = rr.top + bt + parseFloat(cs.paddingTop), cb = rr.bottom - parseFloat(cs.borderBottomWidth) - parseFloat(cs.paddingBottom); y = ct + (cb - ct - h) / 2; } } }
      const box = rel(b, [x - R0.left, y - R0.top + sy, w, h].map(r1));
      const u = urlDe(q.backgroundImage) || urlDe(q.content) || urlDe(q.maskImage || q.webkitMaskImage);
      if (u) {  // la imagen dibujada: si background-size es en px, su caja centrada según background-position (aprox)
        let ib = box; const m = /^([\d.]+)px(?: ([\d.]+)px)?/.exec(q.backgroundSize || '');
        if (m) { const iw = +m[1], ih = m[2] ? +m[2] : iw; const pp = (q.backgroundPosition || '50% 50%').split(' ');
          const off = (v, libre) => /%$/.test(v) ? libre * parseFloat(v) / 100 : /px$/.test(v) ? parseFloat(v) : libre / 2;
          ib = [r1(box[0] + off(pp[0], w - iw)), r1(box[1] + off(pp[1] || pp[0], h - ih)), r1(iw), r1(ih)]; }
        imgs.push({k: u, b, box: ib, fit: q.backgroundSize === 'cover' ? 'cover' : 'fill', pos: q.backgroundPosition, recorte: [100, 100], radio: q.borderRadius, aprox: true, ps});
      }
      const tbg = q.backgroundColor && !/rgba\(0, 0, 0, 0\)|transparent/.test(q.backgroundColor);
      const tbo = /[1-9]/.test(q.borderTopWidth + q.borderBottomWidth) && (q.borderTopStyle + q.borderBottomStyle) !== 'nonenone';
      const som = q.boxShadow !== 'none' ? q.boxShadow : '';
      if ((tbg || tbo || som) && w >= 24 && h >= 24) cards.push({k: 'ps', b, box, bg: tbg ? q.backgroundColor : '',
        // t9 (L15a): antes bgi:'' fijo → el degradé de un recuadro redibujado como pseudo salía «imagen de fondo distinta»
        bgi: q.backgroundImage && q.backgroundImage !== 'none' ? q.backgroundImage.replace(/url\([^)]*\/([^/)"']+)["']?\)/g, 'url($1)').slice(0, 160) : '', bgiLeida: true, borde: tbo ? q.borderTopWidth + ' ' + q.borderRightWidth + ' ' + q.borderBottomWidth + ' ' + q.borderLeftWidth + ' ' + q.borderTopColor : '', radio: q.borderRadius, sombra: som, aprox: true, ps});
    }
  };
  const textos = [], imgs = [], cards = [];
  for (const e of raiz.querySelectorAll('*')) {
    if (['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'OPTION', 'TITLE'].includes(e.tagName) || e.closest('svg') && e.tagName !== 'svg') continue;
    if (fuera(e)) continue;
    const b = sec(e); if (b < 0) continue;
    const cs = getComputedStyle(e);
    const rr = e.getBoundingClientRect(); const contenido = cs.display === 'contents';
    if (!contenido && (rr.width < 1 || rr.height < 1)) continue;
    if (vis(e)) pseudos(e, b, rr, cs);
    if (e.tagName === 'IMG') {
      if (!vis(e)) continue;
      const nw = e.naturalWidth || 1, nh = e.naturalHeight || 1, w = rr.width, h = rr.height;
      const fit = cs.objectFit; let fx = 1, fy = 1;
      if (fit === 'cover') { const s = Math.max(w / nw, h / nh); fx = Math.min(1, w / (nw * s)); fy = Math.min(1, h / (nh * s)); }
      imgs.push({k: (e.currentSrc || e.src || '').split('/').pop().split('?')[0].replace(/^[0-9a-f]{8,}[-_]?/, ''), b,
        box: rel(b, caja(e)), fit, pos: cs.objectPosition, recorte: [r1(fx * 100), r1(fy * 100)], radio: cs.borderRadius});
      continue;
    }
    const directo = [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
    if (directo && vis(e) && norm(e.innerText) && norm(e.innerText) !== 'HTML/Javascript personalizado') {
      // caja y líneas del TEXTO (rectángulos de los nodos de texto directos), no de la caja del elemento
      let L = 1e9, T = 1e9, Rr = -1e9, B = -1e9; const tops = new Set();
      for (const n of e.childNodes) {
        if (n.nodeType !== 3 || !n.textContent.trim()) continue;
        const g = document.createRange(); g.selectNodeContents(n);
        for (const q of g.getClientRects()) { if (q.width < 1) continue; L = Math.min(L, q.left); T = Math.min(T, q.top); Rr = Math.max(Rr, q.right); B = Math.max(B, q.bottom); tops.add(Math.round(q.top / 4)); }
      }
      if (Rr > L) {
        const c = [L - R0.left, T - R0.top + sy, Rr - L, B - T].map(r1);
        textos.push({k: norm(e.innerText).toLowerCase().slice(0, 80), tag: e.tagName, b, box: rel(b, c), lineas: tops.size,
          ff: cs.fontFamily.split(',')[0].replace(/["']/g, '').trim().toLowerCase(), fs: parseFloat(cs.fontSize), fw: cs.fontWeight,
          fst: cs.fontStyle, col: cs.color, lh: cs.lineHeight, tt: cs.textTransform, ls: cs.letterSpacing});
      }
    }
    // card: caja decorada (fondo propio, borde, sombra o radio) de al menos 24×24 que no sea la sección
    // tanda 5 (L13): el lienzo dibuja decoraciones SOBRE el .tiptap del átomo (píldora de la nav, aro conic, fila con bordes);
    // antes se salteaba todo .tiptap/.ProseMirror y esas cards salían «falta». Ahora el .tiptap entra si tiene decoración propia
    // (fondo, imagen, borde o sombra; abajo); lo demás con outline-none sigue afuera.
    const esTT = e.matches('.ProseMirror, .tiptap');
    if (contenido || (!esTT && e.matches('[class*=outline-none]')) || secs.includes(e) || rr.width < 24 || rr.height < 24 || !vis(e)) continue;
    const bg = cs.backgroundColor, bgi = cs.backgroundImage, bw = cs.borderTopWidth + ' ' + cs.borderRightWidth + ' ' + cs.borderBottomWidth + ' ' + cs.borderLeftWidth;
    const tieneBg = bg && !/rgba\(0, 0, 0, 0\)|transparent/.test(bg), tieneBgi = bgi && bgi !== 'none';
    const tieneBorde = /[1-9]/.test(bw) && cs.borderTopStyle + cs.borderBottomStyle + cs.borderLeftStyle !== 'nonenonenone';
    const sombra = cs.boxShadow !== 'none' ? cs.boxShadow : '';
    if (!(tieneBg || tieneBgi || tieneBorde || sombra)) continue;
    // t16 (D28): barras finas de color sólido dibujadas con ::before/::after del propio elemento (la cruz 14×2 del ícono
    // de la pregunta): no son cards (< 4 px), pero el lienzo puede dibujar lo mismo como linear-gradient → se anotan.
    const barras = [];
    for (const ps of ['::before', '::after']) { const q = getComputedStyle(e, ps);
      if (!q.content || q.content === 'none' || q.content === 'normal' || q.display === 'none') continue;
      const w = parseFloat(q.width), h = parseFloat(q.height), c = q.backgroundColor;
      if (w > 0 && h > 0 && Math.min(w, h) < 4 && q.backgroundImage === 'none' && c && !/rgba\(0, 0, 0, 0\)|transparent/.test(c)) barras.push(c); }
    cards.push({k: enRT(e) ? 'rt' : firma(e), b, box: rel(b, caja(e)), barras: barras.sort(), bg: tieneBg ? bg : '', bgi: tieneBgi ? bgi.replace(/url\([^)]*\/([^/)"']+)["']?\)/g, 'url($1)').slice(0, 160) : '',
      borde: tieneBorde ? bw + ' ' + cs.borderTopColor : '', radio: cs.borderRadius, sombra});
  }
  // t23 (D30): formularios NATIVOS de GHL (elemento c-form). En el lienzo son un iframe de alto fijo; en la preview, el widget
  // real. Se anotan con su caja, su columna (id) y la primera caja con ancho de la columna hacia arriba (en el lienzo la
  // c-column puede ser display:contents). Solo agrega la clave «formularios»; nada más cambia.
  const formularios = [...raiz.querySelectorAll('.c-form')].filter(e => !e.parentElement.closest('.c-form') && sec(e) >= 0).map(e => {
    const b = sec(e), c0 = e.closest('.c-column'); let x = c0;
    while (x && x.getBoundingClientRect().width < 1) x = x.parentElement && x.parentElement.closest('.c-column, .c-row, .c-section');
    return {id: e.id, b, box: rel(b, caja(e)), colId: c0 ? c0.id : '', col: x ? rel(b, caja(x)) : null,
      colTipo: x ? (x.classList.contains('c-column') ? 'columna' : x.classList.contains('c-row') ? 'fila' : 'seccion') : '',
      iframe: !!e.querySelector('iframe'), widget: !!e.querySelector('.form-builder--wrap')};
  });
  return {ancho: r1(R0.width), secciones: secs.map((s, i) => ({i, id: s.id, box: bc[i], bg: getComputedStyle(s).backgroundColor,
    bgi: getComputedStyle(s).backgroundImage.replace(/url\([^)]*\/([^/)"']+)["']?\)/g, 'url($1)').slice(0, 160)})), textos, imgs, cards, formularios};
};
