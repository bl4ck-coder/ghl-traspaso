// LIENZO · sonda solo lectura: pasa HTML por el parser/serializador REAL de TipTap del editor (sin tocar el documento)
// window.__HTML = ['<p>..</p>', ...] → [html TipTap]
(() => {
  const el = [...document.querySelectorAll('#previewer .ProseMirror')].find(e => e.editor);
  if (!el) return 'sin editor';
  const sc = el.editor.schema; const c = sc.cached;
  const P = c.domParser; if (!P) return {cached: Object.keys(c)};
  // forma compacta: bloque[ texto{marcas} ]
  const fmt = n => n.isText ? JSON.stringify(n.text) + (n.marks.length ? '{' + n.marks.map(m => m.type.name + (Object.values(m.attrs).some(v => v) ? JSON.stringify(Object.fromEntries(Object.entries(m.attrs).filter(([k, v]) => v && k !== 'rel' && k !== 'target'))) : '')).join(',') + '}' : '')
    : n.type.name + (Object.values(n.attrs || {}).some(v => v) ? JSON.stringify(n.attrs) : '') + (n.content.size || n.childCount ? '[' + (() => { const a = []; n.forEach(k => a.push(fmt(k))); return a.join(' '); })() + ']' : '');
  return (window.__HTML || []).map(h => { const d = document.createElement('div'); d.innerHTML = h; return fmt(P.parse(d)); });
})()
