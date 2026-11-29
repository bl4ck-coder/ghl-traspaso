(() => {
  const q = s => document.querySelector(s);
  const cad = e => { const o = []; for (let i = 0; e && i < 12; i++, e = e.parentElement) { const c = getComputedStyle(e);
    o.push(`${e.tagName}#${e.id}.${(e.getAttribute('class') || '').trim().replace(/\s+/g, '.').slice(0, 140)} [${c.display} ct:${c.containerType}]`); } return o; };
  const r = {inner: [innerWidth, innerHeight]};
  const h1 = q('#previewer h1'); r.h1 = cad(h1);
  const pr = [...document.querySelectorAll('#previewer .tiptap p')][3]; r.p = cad(pr);
  const img = q('#previewer img'); r.img = cad(img);
  const sec = q('#previewer .c-section'); r.secHtml = sec ? sec.outerHTML.replace(/<!---->/g, '').replace(/<style[\s\S]*?<\/style>/g, '<style/>').slice(0, 5000) : null;
  const at = q('#previewer .fz-atomo, #previewer [class*="fz-atomo"]'); r.atomo = at ? cad(at) : null;
  r.atomoHtml = at ? at.outerHTML.replace(/<!---->/g, '').slice(0, 2500) : null;
  const sv = q('#previewer svg'); r.svg = sv ? cad(sv) : null;
  return JSON.stringify(r, null, 1);
})()
