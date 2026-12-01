/* EDITABLES · D27/D28 · faq-rearmar.js v5 (tanda 5) · prototipo para integrar (todavía NO es código vigente).
   Respaldo de la versión probada en GHL (E02): faq-rearmar.t4.js.bak (sha 421b2c2fbcb3).
   Corre en la PREVIEW (primer elemento de headInline de la isla), nunca en el lienzo del editor. Tres cosas, en orden:
   1. REARMAR. El editor de GHL guarda cada texto con TipTap (pb.js `TextEditor` → updateElementOption(TEXT,
      editor.getHTML())) y TipTap no conoce details/summary: al primer cambio en una pregunta la guarda aplanada
      (`<h2>pregunta</h2><p>respuesta</p>`; probado en GHL real, aviso E02). Para cada pregunta del compilado
      (molde = el HTML que guardó el compilador), si el bloque perdió el <details> se arma de nuevo con el título en el
      nivel que eligió el cliente (mismas clases + fz-h<nivel original> + fz-hfaq: la CSS lo pinta igual que antes) y la
      respuesta con el texto que haya quedado. Si el bloque está intacto no se toca. (Igual que la versión t4.)
   2. GUARDA H1 → H2 (D28.4). La página ya tiene su H1; un título de pregunta puesto en Título 1 se baja a H2 con las
      mismas clases (fz-h<nivel original> fz-hfaq), así que se ve igual. Solo dentro de los bloques de preguntas.
   3. JSON-LD (D28.4, decisión de HERMES 30/11): el nodo FAQPage del <script type="application/ld+json"> compilado se
      regenera desde el DOM ya armado (pregunta = texto visible del summary; respuesta = texto visible del resto). Si
      coincide con lo compilado no se escribe nada (página sin editar = JSON-LD byte a byte igual). Si algún bloque de
      pregunta quedó sin <details> o no hay FAQPage, queda el compilado como respaldo.
   Sin JS: título y respuesta abiertos y el JSON-LD compilado (Google lee los dos). */
(function () {
  var M = /*MOLDES*/{}/*FIN*/;
  var HS = /^H[1-6]$/, F = window.__FIEL || {};
  F.faq = F.faq || { rearmadas: 0, ids: [] };
  F.faq.h1abajo = F.faq.h1abajo || 0; F.faq.jsonld = F.faq.jsonld || 0; F.faq.jsonld_motivo = F.faq.jsonld_motivo || '';
  function bloquesDe(box) { var out = []; for (var i = 0; i < box.children.length; i++) out.push(box.children[i]); return out; }
  function alinear(de, a) { var al = de.style && de.style.textAlign; if (al && al !== 'left' && al !== 'start') a.style.textAlign = al; }
  function norm(s) { return String(s || '').replace(/\s+/g, ' ').trim(); }
  function nivelMolde(id) {            // nivel del título en el molde compilado ('h3'…)
    var m = /<summary[^>]*>\s*<(h[1-6])\b/i.exec(M[id] || ''); return m ? m[1].toLowerCase() : 'h3';
  }
  // ---------- 1. rearmar ----------
  function rearmar() {
    for (var id in M) {
      var w = document.getElementById(id); if (!w) continue;
      var box = w.querySelector('.text-output>div'); if (!box || box.querySelector(':scope>details')) continue;
      var kids = bloquesDe(box), qi = -1;
      for (var i = 0; i < kids.length; i++) if (HS.test(kids[i].tagName)) { qi = i; break; }
      if (qi < 0) continue;                                   // sin título: no se adivina, queda como lo dejó GHL
      var t = document.createElement('template'); t.innerHTML = M[id];
      var det = t.content.querySelector('details'); if (!det) continue;
      var sm = det.querySelector(':scope>summary'), h0 = null;
      for (var j = 0; sm && j < sm.children.length; j++) if (HS.test(sm.children[j].tagName)) { h0 = sm.children[j]; break; }
      if (!h0) continue;
      var q = kids[qi], h = document.createElement(q.tagName);
      for (var a = 0; a < h0.attributes.length; a++) h.setAttribute(h0.attributes[a].name, h0.attributes[a].value);
      h.classList.add('fz-' + h0.tagName.toLowerCase(), 'fz-hfaq');
      // mismo texto que el molde → se conserva el HTML del molde (clases internas); si el cliente lo cambió, el suyo
      alinear(q, h); h.innerHTML = norm(q.textContent) === norm(h0.textContent) ? h0.innerHTML : q.innerHTML; h0.replaceWith(h);
      var resp = null;
      for (var k = 0; k < det.children.length; k++) if (det.children[k] !== sm) { resp = det.children[k]; break; }
      var resto = kids.slice(qi + 1), txtResto = norm(resto.map(function (x) { return x.textContent; }).join(' '));
      if (resp && txtResto !== norm(resp.textContent)) {     // respuesta cambiada: bloques del cliente con las clases del molde
        var ps = bloquesDe(resp), nuevos = kids.slice(qi + 1).filter(function (x) { return x.textContent.trim() || x.querySelector('img,br'); });
        resp.replaceChildren.apply(resp, nuevos.map(function (x, n) {
          var base = ps[Math.min(n, ps.length - 1)], el;
          if (base && base.tagName === x.tagName) el = base.cloneNode(false);
          else { el = document.createElement(x.tagName); if (base && base.className) el.className = base.className; }
          alinear(x, el); el.innerHTML = x.innerHTML; return el;
        }));
      }
      box.replaceChildren(det);
      F.faq.rearmadas++; if (F.faq.ids.indexOf(id) < 0) F.faq.ids.push(id);
    }
  }
  // ---------- 2. guarda H1 → H2 ----------
  function sinH1() {
    for (var id in M) {
      var w = document.getElementById(id); if (!w) continue;
      var hs = w.querySelectorAll('.text-output h1');
      for (var i = 0; i < hs.length; i++) {
        var h1 = hs[i], h2 = document.createElement('h2');
        for (var a = 0; a < h1.attributes.length; a++) h2.setAttribute(h1.attributes[a].name, h1.attributes[a].value);
        if (!h2.classList.contains('fz-hfaq')) h2.classList.add('fz-' + nivelMolde(id), 'fz-hfaq');   // para que se vea igual
        while (h1.firstChild) h2.appendChild(h1.firstChild);
        h1.replaceWith(h2); F.faq.h1abajo++;
      }
    }
  }
  // ---------- 3. JSON-LD FAQPage desde el DOM ----------
  var BLOQUE = /^(P|LI|DIV|BR|H[1-6]|UL|OL|BLOCKQUOTE|TR|TD|TH|SECTION|ARTICLE|FIGCAPTION|SUMMARY|DETAILS)$/;
  function textoVisible(n) {          // los bloques separan con espacio; lo inline no
    var s = '';
    (function walk(x) {
      if (x.nodeType === 3) { s += x.nodeValue; return; }
      if (x.nodeType !== 1 || x.tagName === 'SCRIPT' || x.tagName === 'STYLE') return;
      var b = BLOQUE.test(x.tagName); if (b) s += ' ';
      for (var c = x.firstChild; c; c = c.nextSibling) walk(c);
      if (b) s += ' ';
    })(n);
    return norm(s);
  }
  function preguntas() {              // en orden del DOM; null si algún bloque de pregunta quedó sin <details>
    var out = [], ws = document.querySelectorAll('[id]');
    for (var i = 0; i < ws.length; i++) {
      if (!Object.prototype.hasOwnProperty.call(M, ws[i].id)) continue;
      var box = ws[i].querySelector('.text-output>div'); if (!box) continue;   // todavía no está en el DOM
      var d = box.querySelector(':scope>details'); if (!d) return null;
      var sm = d.querySelector(':scope>summary'); if (!sm) return null;
      var resp = [];
      for (var c = d.firstChild; c; c = c.nextSibling) if (c !== sm) resp.push(c.nodeType === 1 ? textoVisible(c) : norm(c.nodeValue));
      out.push({ name: textoVisible(sm), text: norm(resp.join(' ')) });
    }
    return out;
  }
  function jsonld() {
    var it = preguntas();
    if (!it) { F.faq.jsonld_motivo = 'bloque sin details: queda el compilado'; return; }
    if (!it.length) return;
    var ss = document.querySelectorAll('script[type="application/ld+json"]');
    for (var i = 0; i < ss.length; i++) {
      var j; try { j = JSON.parse(ss[i].textContent); } catch (e) { continue; }
      var nodo = null;
      if (j && j['@type'] === 'FAQPage') nodo = j;
      else if (j && Array.isArray(j['@graph'])) for (var g = 0; g < j['@graph'].length; g++) if (j['@graph'][g] && j['@graph'][g]['@type'] === 'FAQPage') { nodo = j['@graph'][g]; break; }
      if (!nodo) continue;
      var ya = (nodo.mainEntity || []).map(function (q) { return { name: norm(q && q.name), text: norm(q && q.acceptedAnswer && q.acceptedAnswer.text) }; });
      if (JSON.stringify(ya) === JSON.stringify(it)) { F.faq.jsonld_motivo = F.faq.jsonld ? 'regenerado desde el DOM' : 'igual al compilado'; continue; }
      nodo.mainEntity = it.map(function (q) { return { '@type': 'Question', name: q.name, acceptedAnswer: { '@type': 'Answer', text: q.text } }; });
      ss[i].textContent = JSON.stringify(j).replace(/</g, '\\u003c');
      F.faq.jsonld++; F.faq.jsonld_motivo = 'regenerado desde el DOM';
    }
  }
  function todo() { rearmar(); sinH1(); jsonld(); }
  F.faq.rearmar = todo;
  // Vue/GHL puede volver a poner el HTML guardado (hidratación de la sección): se rehace en el mismo microtask, antes
  // de pintar. Idempotente: si no hay nada que cambiar no escribe (el observer no entra en bucle con el JSON-LD).
  try { new MutationObserver(todo).observe(document.documentElement, { childList: true, subtree: true }); } catch (e) {}
  todo();
  document.addEventListener('DOMContentLoaded', todo);
})();
