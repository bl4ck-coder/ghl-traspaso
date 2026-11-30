// VERIFICADOR · P6/P7 en el EDITOR real de GHL (ventana propia ~1920×1040, TAB_NAME=hermes-ver).
//   node fiel/verificar/fiel_editor.cjs <pagina|pageId> <salidaDir> [--sin-p6] [--sin-p7]
// Solo en páginas marcadas «listo para verificar». Con lock fiel/locks/<pageId>.lock (se niega si hay otro).
// Pasos:
//   0. respaldo exacto del pageData (comun/api.cjs leer) → <salida>/antes.json
//   1. abre el editor en ventana propia; lienzo en presets desktop/tablet/mobile → lienzo-<preset>.json + captura
//   2. P7: «Guardar» sin cambios; cierra; relee → p7-despues.json (diff lo hace fiel.py)
//   3. P6: reabre; agrega « FVEDIT» al primer H1 y al primer párrafo editable (clic real + insertText); Guardar;
//      cierra; relee (p6-editado.json); preview debe mostrar FVEDIT en ESE H1 y ESE párrafo; reabre y el lienzo también;
//      cierra; RESTAURA por API el pageData de después de P7 (exacto) y relee (p6-restaurado.json) → debe ser igual.
// Nunca publica. Cierra solo SUS pestañas. Borra el lock siempre. No imprime tokens.
const fs = require('node:fs'), path = require('node:path');
process.env.TAB_NAME = process.env.TAB_NAME || 'hermes-ver';
const {targets, connect, sleep} = require('../../comun/cdp.cjs');
const api = require('../../comun/api.cjs');
const IDS = require('../../comun/caso.cjs').IDS;   // de paginas.json
const [arg, OUT, ...flags] = process.argv.slice(2);
const ID = IDS[arg] || arg;
const LOCK = path.join(__dirname, '..', 'locks', ID + '.lock');
const MARCA = ' FVEDIT';
fs.mkdirSync(OUT, {recursive: true});
const log = (...a) => { const l = new Date().toTimeString().slice(0, 8) + ' ' + a.join(' '); console.log(l); fs.appendFileSync(path.join(OUT, 'editor.log'), l + '\n'); };
const save = (n, o) => fs.writeFileSync(path.join(OUT, n), JSON.stringify(o, null, 1));

async function browser() {
  const v = await (await fetch((process.env.CDP_URL || 'http://127.0.0.1:9333') + '/json/version')).json();
  const ws = new WebSocket(v.webSocketDebuggerUrl); let n = 0; const pend = {};
  await new Promise(r => ws.onopen = r);
  ws.onmessage = e => { const d = JSON.parse(e.data); if (d.id && pend[d.id]) { pend[d.id](d); delete pend[d.id]; } };
  return {send: (m, p = {}) => new Promise(r => { const i = ++n; pend[i] = r; ws.send(JSON.stringify({id: i, method: m, params: p})); }), close: () => ws.close()};
}
const mias = async () => (await targets()).filter(t => t.type === 'page' && t.url.includes('/page-builder/' + ID));

let PAGINA = null;  // mi pestaña del editor
async function abrir(b) {
  if ((await mias()).length) throw Error('ya hay un editor abierto de ' + ID + ' (no lo toco)');
  const url = `${api.APP}/location/${api.LOC}/page-builder/${ID}?source=website`;
  const antes = new Set((await targets()).filter(t => t.type === 'iframe').map(t => t.id));
  const r = await b.send('Target.createTarget', {url, newWindow: true, width: 1920, height: 1040});
  PAGINA = r.result.targetId;
  for (let i = 0; i < 60; i++) {
    await sleep(3000);
    const f = (await targets()).find(t => t.type === 'iframe' && !antes.has(t.id) && t.url.includes('page-builder'));
    if (!f) continue;
    const p = await connect(f);
    const ok = await Promise.race([p.evaluate('!!document.querySelector("#pg-website-builder__btn--save") && !!document.querySelector("#previewer") && innerWidth'), sleep(6000).then(() => 0)]).catch(() => 0);
    if (ok) { log('editor listo, innerWidth', ok); await sleep(6000); return p; }
    p.close();
  }
  throw Error('el editor no cargó en 180 s');
}
async function cerrar(b) {
  for (const t of await mias()) if (t.id === PAGINA || !PAGINA) { await b.send('Target.closeTarget', {targetId: t.id}); log('cerrada mi pestaña', t.id); }
  PAGINA = null; await sleep(3000);
}
// R5: el guardado del editor puede fallar sin cambiar nada (modal «¡Error al crear la página!», TypeError en
// getColorsFromElements). Espío fetch/XHR y console.error en el iframe y exijo un pedido de escritura sin error.
const ESPIA = `(()=>{ if (window.__fvReqs) { window.__fvReqs.length=0; window.__fvErr.length=0; return 1; } window.__fvReqs=[]; window.__fvErr=[];
  const f=window.fetch; window.fetch=function(u,o){ const m=((o&&o.method)||(u&&u.method)||'GET').toUpperCase(), url=String(u&&u.url||u).slice(0,160);
    window.__fvReqs.push({m,url}); return f.apply(this,arguments).then(r=>{ window.__fvReqs.push({m,url,st:r.status}); return r; }); };
  const op=XMLHttpRequest.prototype.open, sd=XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.open=function(m,u){ this.__fv={m:String(m).toUpperCase(),url:String(u).slice(0,160)}; return op.apply(this,arguments); };
  XMLHttpRequest.prototype.send=function(b){ const x=this.__fv||{}; window.__fvReqs.push(x); this.addEventListener('loadend',()=>window.__fvReqs.push(Object.assign({},x,{st:this.status}))); return sd.apply(this,arguments); };
  const ce=console.error; console.error=function(){ try{ window.__fvErr.push([...arguments].map(a=>a&&a.stack?a.stack.slice(0,300):String(a).slice(0,300)).join(' | ')); }catch(e){} return ce.apply(this,arguments); };
  return 1; })()`;
async function guardarEditor(p) {
  await p.evaluate(ESPIA);
  const r = await p.evaluate(`(async()=>{const b=document.getElementById('pg-website-builder__btn--save'); if(!b) return {error:'sin botón'}; b.click();
     await new Promise(r=>setTimeout(r,9000));
     const modales=[...document.querySelectorAll('.n-modal, .n-dialog, [role=dialog], .n-message, .n-notification')].map(x=>x.innerText.trim().slice(0,160)).filter(Boolean);
     const esc=(window.__fvReqs||[]).filter(q=>/^(POST|PUT|PATCH)$/.test(q.m) && /leadconnectorhq|msgsndr|firebase|googleapis/.test(q.url));
     return {modales, escrituras: esc.slice(0,12), errores: (window.__fvErr||[]).slice(0,6)}})()`);
  const malModal = (r.modales || []).some(m => /error/i.test(m));
  const okEsc = (r.escrituras || []).some(q => q.st && q.st < 400);
  r.ok = !r.error && !malModal && okEsc;
  log('guardar del editor:', JSON.stringify(r).slice(0, 700));
  await sleep(4000);
  return r;
}

const LIENZO = `(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const norm = t => (t||'').replace(/\\s+/g,' ').trim();
  const out = {};
  for (const d of ['desktop', 'tablet', 'mobile']) {
    document.getElementById('pg-website-builder__btn--' + d).click(); await sleep(3500);
    const pv = document.querySelector('#previewer'); const R = pv.getBoundingClientRect();
    const secs = [...pv.querySelectorAll('.c-section')].filter(s => !s.parentElement.closest('.c-section'));
    // la fila de secciones empieza en 0: cajas relativas al #previewer + scroll del contenedor
    const sc = (pv.closest('[class*=scroll]') || pv.parentElement);
    const caja = e => { const r = e.getBoundingClientRect(); return [r.left - R.left, r.top - R.top, r.width, r.height].map(v => Math.round(v*10)/10); };
    const bc = secs.map(caja);
    const textos = [];
    for (const e of pv.querySelectorAll('*')) {  // R5: cualquier elemento con texto directo, como fiel.py en la fuente (TipTap pone u/s/mark/b/i/blockquote)
      if (['SCRIPT','STYLE','NOSCRIPT','TEMPLATE','OPTION','TITLE'].includes(e.tagName) || e.closest('svg')) continue;
      const directo = [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()); if (!directo) continue;
      if (e.closest('.ui, .ui-element, style')) continue;   // rótulos y controles del editor, no son de la página
      const r = e.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue;
      // R5 (L07): igual que visible() de fiel.py en la fuente: sin visibility:hidden y con texto visible
      if ((e.checkVisibility && !e.checkVisibility({visibilityProperty: true})) || !norm(e.innerText)) continue;
      const b = secs.findIndex(s => s.contains(e)); if (b < 0) continue;
      const c = caja(e);
      textos.push({k: norm(e.innerText).slice(0,200), tag: e.tagName, b, box: [c[0]-bc[b][0], c[1]-bc[b][1], c[2], c[3]],
        editable: !!e.closest('.ProseMirror, [contenteditable=true]'), enCodigo: !!e.closest('.c-custom-code')});
    }
    const fueraEl = [...pv.querySelectorAll('*')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 2 && (r.right > R.right + 2 || r.left < R.left - 2) && !e.closest('[class*=overlay],[class*=toolbar],.ui'); });
    const fuera = fueraEl.length;
    // R5 (L06): cuánto se sale (px) para compararlo con el desborde de la fuente al mismo ancho
    const fuera_max = Math.round(Math.max(0, ...fueraEl.map(e => { const r = e.getBoundingClientRect(); return Math.max(r.right - R.right, R.left - r.left); })) * 10) / 10;
    out[d] = {ancho: Math.round(R.width), pill: (document.querySelector('#pg-website-builder__btn--device-width')||{}).innerText,
      bloques: secs.map((s,i) => ({i, id: s.id, cls: s.className.toString().slice(0,120), box: bc[i]})), textos, fuera, fuera_max,
      islas: pv.querySelectorAll('.c-custom-code').length};
  }
  document.getElementById('pg-website-builder__btn--desktop').click(); await sleep(1500);
  return out;
})()`;

async function capturar(b, nombre) {
  try {
    const t = (await targets()).find(x => x.id === PAGINA); if (!t) return;
    const p = await connect(t);
    const r = await p.send('Page.captureScreenshot', {format: 'jpeg', quality: 70});
    fs.writeFileSync(path.join(OUT, nombre), Buffer.from(r.data, 'base64')); p.close();
  } catch (e) { log('captura falló', e.message); }
}
async function lienzo(b, p, etq) {
  const L = await p.evaluate(LIENZO);
  save(`lienzo-${etq}.json`, L);
  for (const d of ['desktop', 'tablet', 'mobile']) log(etq, d, 'ancho', L[d].ancho, 'bloques', L[d].bloques.length, 'textos', L[d].textos.length,
    'editables', L[d].textos.filter(t => t.editable).length, 'fuera', L[d].fuera);
  await capturar(b, `lienzo-${etq}-desktop.jpg`);
  return L;
}

async function editar(p, sel, extra) {
  const pos = await p.evaluate(`(()=>{const n=document.querySelector(${JSON.stringify(sel)});if(!n)throw Error('no existe '+${JSON.stringify(sel)});n.scrollIntoView({block:'center'});return 1})()`);
  await sleep(700);
  const q = await p.evaluate(`(()=>{const r=document.querySelector(${JSON.stringify(sel)}).getBoundingClientRect();return {x:r.x+Math.min(30,r.width/2),y:r.y+r.height/2}})()`);
  for (const ty of ['mouseMoved', 'mousePressed', 'mouseReleased']) await p.send('Input.dispatchMouseEvent', {type: ty, x: q.x, y: q.y, button: 'left', buttons: ty === 'mousePressed' ? 1 : 0, clickCount: 1});
  await sleep(900);
  for (const ty of ['mousePressed', 'mouseReleased']) await p.send('Input.dispatchMouseEvent', {type: ty, x: q.x, y: q.y, button: 'left', buttons: ty === 'mousePressed' ? 1 : 0, clickCount: 2});
  await sleep(900);
  const ok = await p.evaluate(`(()=>{const n=document.querySelector(${JSON.stringify(sel)});const pm=n.closest('.ProseMirror');return !!(pm&&pm.isContentEditable)})()`);
  if (!ok) throw Error('no quedó editable: ' + sel);
  await p.evaluate(`(()=>{const n=document.querySelector(${JSON.stringify(sel)});const pm=n.closest('.ProseMirror');pm.focus();const r=document.createRange();r.selectNodeContents(n);r.collapse(false);const s=getSelection();s.removeAllRanges();s.addRange(r);return 1})()`);
  await p.send('Input.insertText', {text: extra});
  await sleep(1500);
  await p.evaluate('document.activeElement && document.activeElement.blur(), 1');
  await p.send('Input.dispatchMouseEvent', {type: 'mousePressed', x: 1900, y: 1000, button: 'left', buttons: 1, clickCount: 1});
  await p.send('Input.dispatchMouseEvent', {type: 'mouseReleased', x: 1900, y: 1000, button: 'left', buttons: 0, clickCount: 1});
  await sleep(3000);
}

const ELEGIR = `(()=>{ const pv=document.querySelector('#previewer');
  const h1=[...pv.querySelectorAll('.ProseMirror h1')].find(e=>e.innerText.trim()) || [...pv.querySelectorAll('.ProseMirror h2, .ProseMirror h3')].find(e=>e.innerText.trim());
  const ps=[...pv.querySelectorAll('.ProseMirror p')].filter(e=>e.innerText.trim().length>25 && !e.closest('li'));
  const marcar=(e,k)=>{ if(!e) return null; e.setAttribute('data-fv',k); const w=e.closest('[id^="heading-"],[id^="paragraph-"],[id^="rich-text-"],[id^="sub-heading-"]'); return {sel:'[data-fv="'+k+'"]', texto:e.innerText.trim(), bloque:w&&w.id}; };
  return {h1: marcar(h1,'h1'), p: marcar(ps[0],'p')}; })()`;

async function preview() {
  const r = await (await fetch(`https://sites.leadconnectorhq.com/preview/${ID}?c=${Date.now()}`, {headers: {'Accept-Language': 'es-AR'}})).text();
  return r;
}

(async () => {
  if (fs.existsSync(LOCK)) throw Error('lock ajeno: ' + fs.readFileSync(LOCK, 'utf8'));
  fs.writeFileSync(LOCK, 'verificador ' + new Date().toISOString());
  const b = await browser();
  const t = await api.miTab();
  const res = {pageId: ID, pasos: {}};
  try {
    const antes = await api.leer(t, ID); save('antes.json', antes); log('respaldo v', antes.version);
    let p = await abrir(b);
    res.lienzo = 'lienzo-inicial.json'; await lienzo(b, p, 'inicial');
    if (!flags.includes('--sin-p7')) {
      const g7 = await guardarEditor(p); p.close(); await cerrar(b);
      for (let i = 0; i < 4; i++) { await sleep(5000); }
      const d7 = await api.leer(t, ID); save('p7-despues.json', d7); log('P7 releído v', d7.version);
      res.pasos.p7 = {version_antes: antes.version, version_despues: d7.version, guardar: g7};
    } else { p.close(); await cerrar(b); }
    if (!flags.includes('--sin-p6')) {
      const base = await api.leer(t, ID); save('p6-base.json', base);
      p = await abrir(b);
      const el = await p.evaluate(ELEGIR); log('P6 elegidos', JSON.stringify(el).slice(0, 400));
      res.pasos.p6 = {elegidos: el};
      if (!el.h1 || !el.p) throw Error('P6: no encontré H1 y párrafo editables en el lienzo');
      await editar(p, el.h1.sel, MARCA); await editar(p, el.p.sel, MARCA);
      res.pasos.p6.guardar = await guardarEditor(p); p.close(); await cerrar(b); await sleep(15000);
      const ed = await api.leer(t, ID); save('p6-editado.json', ed);
      let html = ''; for (let i = 0; i < 6 && !(html.split('FVEDIT').length >= 3); i++) { await sleep(10000); html = await preview(); }
      fs.writeFileSync(path.join(OUT, 'p6-preview.html'), html);
      res.pasos.p6.preview_marcas = html.split('FVEDIT').length - 1;
      p = await abrir(b);
      res.pasos.p6.lienzo_marcas = await p.evaluate(`document.querySelector('#previewer').innerText.split('FVEDIT').length-1`);
      await lienzo(b, p, 'editado');
      p.close(); await cerrar(b);
      const g = await api.guardar(t, ID, base.pageData); log('restauro por API', JSON.stringify(g));
      let rest = null;
      for (let i = 0; i < 6; i++) { await sleep(8000); rest = await api.leer(t, ID); if (JSON.stringify(rest.pageData) === JSON.stringify(base.pageData)) break; }
      save('p6-restaurado.json', rest);
      res.pasos.p6.restaurado_igual = JSON.stringify(rest.pageData) === JSON.stringify(base.pageData);
      let h2 = ''; for (let i = 0; i < 6; i++) { await sleep(8000); h2 = await preview(); if (!h2.includes('FVEDIT')) break; }
      res.pasos.p6.preview_tras_restaurar = h2.split('FVEDIT').length - 1;
      log('P6', JSON.stringify(res.pasos.p6).slice(0, 500));
    }
  } catch (e) { res.error = e.message; log('ERROR', e.message); }
  finally {
    try { await cerrar(b); } catch (e) {}
    b.close(); t.close && t.close();
    if (fs.existsSync(LOCK) && fs.readFileSync(LOCK, 'utf8').startsWith('verificador')) fs.unlinkSync(LOCK);
    save('editor.json', res);
  }
})().catch(e => { console.error(e.message); process.exitCode = 1; });
