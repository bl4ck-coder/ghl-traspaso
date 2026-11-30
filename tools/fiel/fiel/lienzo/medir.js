(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const norm = t => (t || '').replace(/\s+/g, ' ').trim();
  const out = {};
  for (const d of ['desktop', 'tablet', 'mobile']) {
    document.getElementById('pg-website-builder__btn--' + d).click(); await sleep(3500);
    const pv = document.querySelector('#previewer'); const R = pv.getBoundingClientRect();
    const secs = [...pv.querySelectorAll('.c-section')].filter(s => !s.parentElement.closest('.c-section'));
    const caja = e => { const r = e.getBoundingClientRect(); return [r.left - R.left, r.top - R.top, r.width, r.height].map(v => Math.round(v * 10) / 10); };
    const bc = secs.map(caja);
    const textos = [];
    for (const e of pv.querySelectorAll('*')) {  // R5: cualquier elemento con texto directo, como fiel.py en la fuente (u/s/mark/code/sup/sub de TipTap incluidos)
      if (['SCRIPT','STYLE','NOSCRIPT','TEMPLATE','OPTION','TITLE'].includes(e.tagName) || e.closest('svg')) continue;
      const directo = [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()); if (!directo) continue;
      if (e.closest('.ui, .ui-element, style')) continue;
      const r = e.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue;
      // R5 t3: un texto con visibility:hidden no se ve (fiel.py en la fuente tampoco lo cuenta) y su innerText da «»: fichas del kit.
      // Solo visibility: la opacidad no (el lienzo no corre JS y los .revela quedan en opacity 0 pero son texto real del editor).
      if (e.checkVisibility && !e.checkVisibility({visibilityProperty: true})) continue;
      if (!norm(e.innerText)) continue;
      // t12 (A16): texto con font-size 0 no se ve (círculo .ce-ir de tensiómetro); rasgos.js (P6-plano) mide glifos y tampoco lo cuenta
      if (parseFloat(getComputedStyle(e).fontSize) === 0) continue;
      const b = secs.findIndex(s => s.contains(e)); if (b < 0) continue;
      const c = caja(e);
      textos.push({k: norm(e.innerText).slice(0, 200), tag: e.tagName, b, box: [c[0] - bc[b][0], c[1] - bc[b][1], c[2], c[3]],
        editable: !!e.closest('.ProseMirror, [contenteditable=true]'), enCodigo: !!e.closest('.c-custom-code'),
        fs: getComputedStyle(e).fontSize, col: getComputedStyle(e).color});
    }
    const fuera = [...pv.querySelectorAll('*')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 2 && (r.right > R.right + 2 || r.left < R.left - 2) && !e.closest('[class*=overlay],[class*=toolbar],.ui'); }).length;
    out[d] = {ancho: Math.round(R.width), pill: (document.querySelector('#pg-website-builder__btn--device-width') || {}).innerText,
      alto: Math.round(pv.scrollHeight), cq: getComputedStyle(pv).containerName + '/' + getComputedStyle(pv).containerType,
      bloques: secs.map((s, i) => ({i, id: s.id, cls: s.className.toString().slice(0, 120), box: bc[i]})), textos, fuera,
      islas: pv.querySelectorAll('.c-custom-code').length};
  }
  document.getElementById('pg-website-builder__btn--desktop').click(); await sleep(1500);
  return out;
})()
