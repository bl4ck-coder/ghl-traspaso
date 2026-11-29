// LIENZO · sonda solo lectura: esquema de TipTap del editor (nodos, marcas y sus reglas parseDOM)
(() => {
  const el = [...document.querySelectorAll('#previewer .ProseMirror')].find(e => e.editor || e.pmViewDesc);
  if (!el) return 'sin editor';
  const ed = el.editor; const sc = ed ? ed.schema : el.pmViewDesc.node.type.schema;
  const f = t => Object.fromEntries(Object.entries(t).map(([k, v]) => [k, {parse: (v.spec.parseDOM || []).map(r => (r.tag || '') + (r.style ? ' style=' + r.style : '') + (r.getAttrs ? ' (fn)' : '')), attrs: Object.keys(v.spec.attrs || {}), group: v.spec.group, inline: v.spec.inline, content: v.spec.content}]));
  return {nodes: f(sc.nodes), marks: f(sc.marks), ext: ed ? ed.extensionManager.extensions.map(x => x.name) : null};
})()
