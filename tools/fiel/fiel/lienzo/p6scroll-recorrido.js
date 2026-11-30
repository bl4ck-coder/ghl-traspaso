;(async () => {   // LIENZO · D26: corre window.__scroll (fiel/verificar/scroll.js) en los 3 presets del editor. Solo lectura.
  const sleep = ms => new Promise(r => setTimeout(r, ms)); const out = {};
  for (const pr of ['desktop', 'tablet', 'mobile']) {
    const b = document.getElementById('pg-website-builder__btn--' + pr); if (b) { b.click(); await sleep(3000); }
    const r = window.__scroll(document.querySelector('#previewer'));
    out[pr] = {nodos: r.nodos, bordes: r.bordes, huecos: r.huecos, extra: r.extra, secciones: r.secciones};
  }
  const b = document.getElementById('pg-website-builder__btn--desktop'); if (b) b.click();
  return out;
})()
