// LIENZO · sonda solo lectura: estructura que TipTap dejó en cada texto del lienzo (para validar atomos.simular).
// Devuelve {<id del elemento GHL>: {cls: clases del envoltorio, html: estructura sin atributos salvo class de ul/ol}}
(() => {
  const limpio = n => {
    if (n.nodeType === 3) return n.textContent.replace(/\s+/g, ' ');
    if (n.nodeType !== 1) return '';
    const t = n.tagName.toLowerCase();
    if (t === 'style' || t === 'br' && n.classList.contains('ProseMirror-trailingBreak')) return '';
    const c = (t === 'ul' || t === 'ol') && n.getAttribute('class') ? ` class="${n.getAttribute('class')}"` : '';
    return `<${t}${c}>` + [...n.childNodes].map(limpio).join('') + `</${t}>`;
  };
  const out = {};
  for (const tt of document.querySelectorAll('#previewer .tiptap')) {
    const w = tt.parentElement && tt.parentElement.parentElement; if (!w) continue;
    const el = w.closest('[id^="rich-text-"],[id^="heading-"]') || w.parentElement;
    const key = (el && el.id) || w.className.toString();
    out[key] = {cls: w.className.toString().slice(0, 200), wid: w.id || '', html: [...tt.childNodes].map(limpio).join('')};
  }
  return out;
})()
