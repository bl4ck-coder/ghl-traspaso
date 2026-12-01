// EDITABLES · D28.3 · sonda del lienzo del editor de GHL para las preguntas frecuentes · v5 (tanda 5).
// Criterio nuevo (E02): en GHL real la .tiptap NO es contenteditable hasta que se selecciona el bloque con un clic; por
// eso «editable sin clic» no sirve. Ahora cada pregunta se juzga así: «clic en la respuesta → editable y cursor adentro».
// Se usa en dos pasos por pregunta, y el CLIC lo da el que corre la sonda con un clic real (CDP Input / Playwright mouse):
//   window.__SFAQ = {modo: 'punto', i}   → lleva la respuesta i a la vista y devuelve el punto donde hacer clic, más lo
//                                          que se mide sin clic: visible, golpe (elementFromPoint cae en la respuesta),
//                                          fondo/sombra de tarjeta abierta, nivel del título, caja de la tarjeta
//   (clic real en x,y)
//   window.__SFAQ = {modo: 'estado', i}  → después del clic: editable (el punto es isContentEditable), cursor adentro
//                                          (la selección está colapsada adentro de esa respuesta y el foco en su
//                                          .tiptap), y la caja de la tarjeta (para ver que no se movió)
//   sin __SFAQ (o modo 'contar')        → cuántas preguntas hay (y los títulos), sin tocar nada.
// Solo lectura: no teclea ni guarda; el clic solo selecciona el bloque (lo mismo que hace una persona al mirar).
// Runners: sonda_faq_clic.cjs (GHL, puerto 9333, ORQ) y sonda_faq_maqueta.py (maqueta local, verdad conocida).
(async () => {
  const P = window.__SFAQ || {modo: 'contar'};
  const sec = document.querySelector('#section-preguntas');
  if (!sec) return {error: 'sin #section-preguntas'};
  const tts = [...sec.querySelectorAll('.fz-atomo>div>.tiptap')].filter(t => /^H[1-6]$/.test((t.firstElementChild || {}).tagName || ''));
  if (P.modo === 'contar') return {preguntas: tts.length, titulos: tts.map(t => t.firstElementChild.tagName), innerWidth};
  const t = tts[P.i]; if (!t) return {error: 'sin pregunta ' + P.i};
  const card = t.parentElement, q = t.firstElementChild, resp = [...t.children].slice(1);
  const p = resp.length ? (resp[0].tagName === 'P' ? resp[0] : (resp[0].querySelector('p') || resp[0])) : null;
  const caja = e => { const b = e.getBoundingClientRect(); return [Math.round(b.left + scrollX), Math.round(b.top + scrollY), Math.round(b.width), Math.round(b.height)]; };
  const dorm = ms => new Promise(r => setTimeout(r, ms));
  const r = {i: P.i, id: (card.parentElement.className.match(/crich-text-\S+/) || [''])[0], titulo: q.tagName + ' ' + q.textContent.trim().slice(0, 40), tarjeta: caja(card)};
  if (P.modo === 'punto') {
    const cs = getComputedStyle(card);
    r.fondo = cs.backgroundColor; r.sombra = cs.boxShadow !== 'none'; r.partes = resp.length;
    r.visible = resp.length > 0 && resp.every(e => { const c = getComputedStyle(e), b = e.getBoundingClientRect();
      return c.display !== 'none' && c.visibility === 'visible' && b.height > 0 && b.width > 0; });
    if (!r.visible) return r;
    p.scrollIntoView({block: 'center'}); await dorm(80);
    const b = p.getBoundingClientRect();
    r.x = Math.round(b.left + Math.min(40, b.width / 2)); r.y = Math.round(b.top + Math.min(12, b.height / 2));
    const e = document.elementFromPoint(r.x, r.y);
    r.golpe = !!e && (p === e || p.contains(e)); r.golpe_en = e ? e.tagName + '.' + String(e.className).slice(0, 40) : null;
    r.editable_sin_clic = !!e && e.isContentEditable;       // informativo: en GHL real da false (E02), no cuenta
    r.tarjeta = caja(card);
    return r;
  }
  if (P.modo === 'estado') {
    const s = getSelection(), a = document.activeElement;
    const e = p ? document.elementFromPoint(P.x, P.y) : null;
    r.editable = !!e && e.isContentEditable && (p === e || p.contains(e));
    r.foco_en_tiptap = !!a && (a === t || t.contains(a));
    r.cursor_en_respuesta = !!s && s.rangeCount > 0 && s.isCollapsed && !!s.anchorNode && resp.some(x => x === s.anchorNode || x.contains(s.anchorNode));
    r.cursor_en = s && s.anchorNode ? (s.anchorNode.nodeType === 3 ? '#text en ' + s.anchorNode.parentElement.tagName : s.anchorNode.nodeName) : null;
    r.tarjeta = caja(card);
    return r;
  }
  return {error: 'modo desconocido ' + P.modo};
})()
