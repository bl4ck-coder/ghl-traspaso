// LIENZO (ruta FIEL) · editor de GHL en ventana propia, SOLO sobre la página de prueba del rol (ORQ).
//   node fiel/lienzo/editor.cjs ciclo <pageData.json> <salidaDir> [--p7]
//      lock → guardar por API → releer (backoff) → abrir editor → medir lienzo 3 presets (+capturas) → [P7: Guardar
//      del editor sin cambios → cerrar → releer → p7-despues.json] → cerrar → soltar lock
//   node fiel/lienzo/editor.cjs medir <salidaDir>       (abre, mide, cierra; sin guardar nada)
//   node fiel/lienzo/editor.cjs eval <archivo.js>        (abre si hace falta, evalúa en el iframe, NO cierra)
//   node fiel/lienzo/editor.cjs cerrar
// Nunca publica. Cierra solo SUS pestañas. No imprime tokens.
const fs = require('node:fs'), path = require('node:path');
process.env.TAB_NAME = process.env.TAB_NAME || 'hermes-lienzo';
const {targets, connect, sleep} = require('../../comun/cdp.cjs');
const api = require('../../comun/api.cjs');
const ID = require('../../comun/caso.cjs').ORQ_LIENZO;   // página de prueba del LIENZO
const LOCK = path.join(__dirname, '..', 'locks', ID + '.lock');
const IFF = path.join(__dirname, '_iframe.txt');
const [cmd, a1, a2, ...flags] = process.argv.slice(2);
let OUT = null;
const log = (...a) => { const l = new Date().toTimeString().slice(0, 8) + ' ' + a.join(' '); console.log(l); if (OUT) fs.appendFileSync(path.join(OUT, 'editor.log'), l + '\n'); };
const save = (n, o) => fs.writeFileSync(path.join(OUT, n), JSON.stringify(o, null, 1));

async function browser() {
  const v = await (await fetch((process.env.CDP_URL || 'http://127.0.0.1:9333') + '/json/version')).json();
  const ws = new WebSocket(v.webSocketDebuggerUrl); let n = 0; const pend = {};
  await new Promise(r => ws.onopen = r);
  ws.onmessage = e => { const d = JSON.parse(e.data); if (d.id && pend[d.id]) { pend[d.id](d); delete pend[d.id]; } };
  return {send: (m, p = {}) => new Promise(r => { const i = ++n; pend[i] = r; ws.send(JSON.stringify({id: i, method: m, params: p})); }), close: () => ws.close()};
}
const mias = async () => (await targets()).filter(t => t.type === 'page' && t.url.includes('/page-builder/' + ID));
let PAGINA = null;

async function abrir(b) {
  const ya = await mias();
  if (ya.length) {  // ya abierto (mío): reusar su iframe
    PAGINA = ya[0].id;
    const k = fs.existsSync(IFF) ? fs.readFileSync(IFF, 'utf8').trim() : '';
    const f = (await targets()).find(t => t.id === k) || (await targets()).find(t => t.type === 'iframe' && t.url.includes('page-builder/' + ID));
    if (f) { fs.writeFileSync(IFF, f.id); return connect(f); }
  }
  const url = `${api.APP}/location/${api.LOC}/page-builder/${ID}?source=website`;
  const antes = new Set((await targets()).filter(t => t.type === 'iframe').map(t => t.id));
  const r = await b.send('Target.createTarget', {url, newWindow: true, width: 1920, height: 1040});
  PAGINA = r.result.targetId;
  for (let i = 0; i < 100; i++) {
    await sleep(3000);
    const f = (await targets()).find(t => t.type === 'iframe' && !antes.has(t.id) && t.url.includes('page-builder/' + ID));
    if (!f) continue;
    const p = await connect(f);
    const ok = await Promise.race([p.evaluate('!!document.querySelector("#pg-website-builder__btn--save") && !!document.querySelector("#previewer .c-section") && innerWidth'), sleep(6000).then(() => 0)]).catch(() => 0);
    if (ok) { fs.writeFileSync(IFF, f.id); log('editor listo, innerWidth', ok); await sleep(6000); return p; }
    p.close();
  }
  throw Error('el editor no cargó en 180 s');
}
async function cerrar(b) {
  for (const t of await mias()) { await b.send('Target.closeTarget', {targetId: t.id}); log('cerrada mi pestaña', t.id); }
  PAGINA = null; if (fs.existsSync(IFF)) fs.unlinkSync(IFF); await sleep(3000);
}
async function guardarEditor(p) {
  const r = await p.evaluate(`(async()=>{const b=document.getElementById('pg-website-builder__btn--save'); if(!b) return 'sin botón'; b.click();
     await new Promise(r=>setTimeout(r,9000)); return 'clic'})()`);
  log('guardar del editor:', r); await sleep(4000);
}

// medición: igual que fiel_editor.cjs del VERIFICADOR (mismo formato → fiel_editor_juicio.py) + estilos clave
const LIENZO = fs.readFileSync(path.join(__dirname, 'medir.js'), 'utf8');

async function capturas(b, p, etq) {
  const t = (await targets()).find(x => x.id === PAGINA); if (!t) return;
  const pg = await connect(t);
  try {
    for (const d of ['desktop', 'tablet', 'mobile']) {
      await p.evaluate(`document.getElementById('pg-website-builder__btn--${d}').click(), 1`); await sleep(3000);
      const pos = await p.evaluate(`(()=>{const pv=document.querySelector('#previewer');const sc=(()=>{let e=pv;while(e&&e!==document.body){const c=getComputedStyle(e);if(/(auto|scroll)/.test(c.overflowY)&&e.scrollHeight>e.clientHeight+5)return e;e=e.parentElement}return document.scrollingElement})();
        sc.scrollTop=0; const r=pv.getBoundingClientRect(); return {x:r.x,w:r.width,h:sc.scrollHeight, vh:sc.clientHeight}})()`);
      // posición del iframe dentro de la página
      const fr = await pg.evaluate(`(()=>{const f=[...document.querySelectorAll('iframe')].find(f=>/page-builder/.test(f.src));const r=f.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}})()`);
      for (let k = 0; k < 4; k++) {
        await p.evaluate(`(()=>{const pv=document.querySelector('#previewer');let e=pv;while(e&&e!==document.body){const c=getComputedStyle(e);if(/(auto|scroll)/.test(c.overflowY)&&e.scrollHeight>e.clientHeight+5)break;e=e.parentElement}(e||document.scrollingElement).scrollTop=${k}*${Math.round(pos.vh * 0.9)};return 1})()`);
        await sleep(1200);
        const r = await pg.send('Page.captureScreenshot', {format: 'jpeg', quality: 72, clip: {x: fr.x + pos.x, y: fr.y, width: pos.w, height: fr.h, scale: 1}});
        fs.writeFileSync(path.join(OUT, `cap-${etq}-${d}-${k}.jpg`), Buffer.from(r.data, 'base64'));
      }
    }
    await p.evaluate(`document.getElementById('pg-website-builder__btn--desktop').click(), 1`); await sleep(1500);
  } catch (e) { log('captura falló', e.message); } finally { pg.close(); }
}
async function medir(b, p, etq) {
  const L = await p.evaluate(LIENZO);
  save(`lienzo-${etq}.json`, L);
  for (const d of ['desktop', 'tablet', 'mobile']) log(etq, d, 'ancho', L[d].ancho, 'bloques', L[d].bloques.length, 'alto', L[d].alto, 'textos', L[d].textos.length,
    'editables', L[d].textos.filter(t => t.editable).length, 'fuera', L[d].fuera, 'cq', L[d].cq);
  if (!flags.includes('--sin-cap')) await capturas(b, p, etq);
  return L;
}

(async () => {
  const b = await browser();
  try {
    if (cmd === 'ciclo' || cmd === 'medir') {
      OUT = cmd === 'ciclo' ? a2 : a1; fs.mkdirSync(OUT, {recursive: true});
      if (fs.existsSync(LOCK) && !fs.readFileSync(LOCK, 'utf8').startsWith('lienzo')) throw Error('lock ajeno: ' + fs.readFileSync(LOCK, 'utf8'));
      fs.writeFileSync(LOCK, 'lienzo ' + new Date().toISOString());
      const t = await api.miTab();
      try {
        if (cmd === 'ciclo') {
          if ((await mias()).length) await cerrar(b);
          const pd = JSON.parse(fs.readFileSync(a1, 'utf8')); const pageData = pd.pageData || pd;
          const g = await api.guardar(t, ID, pageData); log('guardado API', JSON.stringify(g).slice(0, 120));
          if (g.status !== 201) throw Error('guardar ≠ 201');
          let ok = false;
          for (const s of [4, 10, 20, 40]) { await sleep(s * 1000); const r = await api.leer(t, ID);
            ok = JSON.stringify(r.pageData.sections) === JSON.stringify(pageData.sections) && r.pageData.pageStyles === pageData.pageStyles;
            if (ok) { save('antes.json', r); break; } }
          log('relectura', ok ? 'igual' : 'DISTINTA'); if (!ok) throw Error('relectura distinta');
        }
        const p = await abrir(b);
        await medir(b, p, 'inicial');
        const res = {pageId: ID, pasos: {}};
        if (flags.includes('--p7')) {
          await guardarEditor(p); p.close(); await cerrar(b); await sleep(8000);
          const d7 = await api.leer(t, ID); save('p7-despues.json', d7); log('P7 releído v', d7.version);
          res.pasos.p7 = {version_despues: d7.version};
        } else { p.close(); await cerrar(b); }
        save('editor.json', res);
      } finally { t.close && t.close(); if (fs.existsSync(LOCK) && fs.readFileSync(LOCK, 'utf8').startsWith('lienzo')) fs.unlinkSync(LOCK); }
    } else if (cmd === 'eval') {
      const p = await abrir(b);
      console.log(JSON.stringify(await p.evaluate(fs.readFileSync(a1, 'utf8')), null, 1)); p.close();
    } else if (cmd === 'cerrar') {
      await cerrar(b);
    }
  } finally { b.close(); }
})().catch(e => { console.error('ERROR', e.message); process.exitCode = 1; });
