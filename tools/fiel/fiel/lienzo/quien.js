(() => {
  // reglas que matchean un nodo y fijan una propiedad (para saber quién gana en el lienzo). Edita SEL/PROP abajo.
  const SEL = window.__SEL || '#previewer .g-soporte .tiptap a', PROPS = (window.__PROPS || 'font-size,line-height').split(',');
  const e = document.querySelector(SEL); if (!e) return 'no existe ' + SEL;
  const hits = [];
  const walk = (L, cond) => { for (const r of L) { if (r.cssRules && !r.selectorText) { walk(r.cssRules, (cond || '') + (r.conditionText ? ' @' + r.conditionText : '')); continue; }
    if (!r.selectorText) continue; let m = false; try { m = e.matches(r.selectorText); } catch (x) {}
    if (!m) continue; for (const p of PROPS) { const v = r.style.getPropertyValue(p); if (v) hits.push(`${p}: ${v}${r.style.getPropertyPriority(p) ? ' !imp' : ''}  ⇐ ${r.selectorText.slice(0, 160)} ${cond || ''}`); } } };
  for (const s of document.styleSheets) { try { walk(s.cssRules, ''); } catch (x) {} }
  const c = getComputedStyle(e); return {sel: SEL, computed: PROPS.map(p => p + '=' + c.getPropertyValue(p)), hits};
})()
