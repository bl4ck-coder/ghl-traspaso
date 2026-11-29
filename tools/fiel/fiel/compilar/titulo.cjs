// COMPILADOR · R5 · escribe meta.title de UNA página por el panel SEO del editor (copia de idioma.cjs; solo cambia el paso del panel).
//   node fiel/compilar/titulo.cjs <pagina> "<título exacto>"  → comprueba meta.title por API y el <title> de la preview, IGUALES (no prefijo).
//   Después: bash fiel/compilar/pasar.sh <pagina> (el Guardar del editor regenera sectionStyles).
// Ciclo: lock fiel/locks/<pageId>.lock (se niega si hay lock o editor ajeno) → ventana propia 1920x1040 (newWindow) →
// panel SEO → «Idioma» → escribir la etiqueta → clic real en «<codigo> - …» → Guardar → registra los POST/PUT que manda
// el editor (sin tokens, en scratch/comp/idioma-<pagina>-red.json) → cierra SOLO su pestaña → suelta el lock →
// comprueba meta.language por API (GET /funnels/page). El Guardar del editor reescribe sectionStyles (I01.3):
// después hay que correr `bash fiel/compilar/pasar.sh <pagina>` para dejar el pageData compilado exacto (meta no lo toca).
const fs = require('node:fs'), path = require('node:path');
const {targets, connect, sleep} = require('../../comun/cdp.cjs');
const api = require('../../comun/api.cjs');
const [pag, titulo] = process.argv.slice(2);
if (!titulo) { console.error('uso: node fiel/compilar/titulo.cjs <pagina> "<título exacto de la fuente>"'); process.exit(2); }
const CASO = require('../../comun/caso.cjs');
const S = path.join(CASO.SCRATCH, 'comp');
const PAG = CASO.IDS;   // nombre -> pageId, de paginas.json
const id = PAG[pag];
if (!id) { console.error('página desconocida: ' + pag); process.exit(2); }
const LOCK = path.join(__dirname, '..', 'locks', id + '.lock');

async function browser() {
  const v = await (await fetch((process.env.CDP_URL || 'http://127.0.0.1:9333') + '/json/version')).json();
  const ws = new WebSocket(v.webSocketDebuggerUrl); let n = 0; const pend = {};
  await new Promise(r => ws.onopen = r);
  ws.onmessage = e => { const d = JSON.parse(e.data); if (d.id && pend[d.id]) { pend[d.id](d); delete pend[d.id]; } };
  return {send: (method, params = {}) => new Promise(r => { const i = ++n; pend[i] = r; ws.send(JSON.stringify({id: i, method, params})); }), close: () => ws.close()};
}
const editores = async () => (await targets()).filter(t => t.type === 'page' && t.url.includes('/page-builder/' + id));

async function metaActual() {
  const p = await api.miTab();
  try {
    return await p.evaluate(`(async()=>{const db=await new Promise((ok,ko)=>{const q=indexedDB.open('firebaseLocalStorageDb');q.onsuccess=()=>ok(q.result);q.onerror=()=>ko(q.error)});
      const rows=await new Promise((ok,ko)=>{const t=db.transaction('firebaseLocalStorage','readonly').objectStore('firebaseLocalStorage').getAll();t.onsuccess=()=>ok(t.result);t.onerror=()=>ko(t.error)});
      const u=rows.map(r=>r.value).find(v=>v&&v.stsTokenManager);
      const H={'token-id':u.stsTokenManager.accessToken,channel:'APP',source:'WEB_USER',version:'2021-07-28'};
      const d=await (await fetch('https://backend.leadconnectorhq.com/funnels/page/${id}?locationId=${api.LOC}',{headers:H})).json();
      const m=(d.page||d).meta||{}; return {language:m.language, title:m.title, description:(m.description||'').slice(0,40)};})()`);
  } finally { p.close(); }
}

(async () => {
  if (fs.existsSync(LOCK)) throw Error('LOCK ajeno: ' + fs.readFileSync(LOCK, 'utf8'));
  if ((await editores()).length) throw Error('hay un editor de ' + id + ' abierto (ajeno): no sigo');
  console.log('antes', JSON.stringify(await metaActual()));
  fs.writeFileSync(LOCK, 'compilador titulo ' + new Date().toISOString());
  const b = await browser(); let tab = null; const red = [];
  try {
    const antes = new Set((await targets()).filter(t => t.type === 'iframe').map(t => t.id));
    const url = `${api.APP}/location/${api.LOC}/page-builder/${id}?source=website`;
    tab = (await b.send('Target.createTarget', {url, newWindow: true, width: 1920, height: 1040})).result.targetId;
    let f = null;
    for (let i = 0; i < 80 && !f; i++) {
      await sleep(3000);
      const c = (await targets()).find(t => t.type === 'iframe' && !antes.has(t.id) && t.url.includes('page-builder/' + id));
      if (i % 10 === 9) console.log('esperando editor…', i * 3, 's', c ? 'iframe visto' : 'sin iframe');
      if (c) { const q = await connect(c); const ok = await Promise.race([q.evaluate('!!document.querySelector("#pg-website-builder__btn--save")'), sleep(5000).then(() => false)]).catch(() => false); q.close(); if (ok) f = c; }
    }
    if (!f) throw Error('el editor no cargó en 240 s');
    await sleep(6000);
    const p = await connect(f);
    p.on(d => { if (d.method === 'Network.requestWillBeSent' && d.params.request.method !== 'GET' && /leadconnectorhq|msgsndr/.test(d.params.request.url))
      red.push({id: d.params.requestId, m: d.params.request.method, u: d.params.request.url.replace(/token=[^&]+/, 'token=X').slice(0, 160), post: d.params.request.postData, has: d.params.request.hasPostData});
      if (d.method === 'Network.responseReceived') { const q = red.find(x => x.id === d.params.requestId); if (q) q.status = d.params.response.status; } });
    await p.send('Network.enable', {maxPostDataSize: 2 * 1024 * 1024});
    const pt = await connect((await targets()).find(t => t.id === tab));
    let on = true; const pump = (async () => { while (on) { await pt.send('Page.captureScreenshot', {format: 'jpeg', quality: 5, clip: {x: 0, y: 0, width: 40, height: 40, scale: 0.2}}).catch(() => {}); await sleep(150); } })();
    try {
      const TIT = 'input[placeholder="Título"],input[placeholder="Title"]';
      const visible = () => p.evaluate(`!!document.querySelector(${JSON.stringify(TIT)})?.getBoundingClientRect().width`);
      await sleep(8000);
      // un clic por vez y mirar: el botón SEO es un interruptor (dos clics = cerrado). Ronda 5: el panel ya no usa hr-collapse.
      for (let k = 0; k < 4 && !await visible(); k++) {
        const abierto = await p.evaluate("[...document.querySelectorAll('input,textarea')].some(x=>x.getBoundingClientRect().width&&x.getBoundingClientRect().x>1000)");
        if (!abierto) {
          if (k % 2) { const b2 = await p.evaluate("(()=>{const b=document.querySelector('#hl-builder-seo-meta-data-button');const r=b.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()"); await p.clickAt(b2); }
          else await p.evaluate("document.querySelector('#hl-builder-seo-meta-data-button')?.click()");
          await sleep(5000);
        }
        if (await visible()) break;
        const cab = await p.evaluate("(()=>{const x=[...document.querySelectorAll('*')].find(x=>x.children.length<3&&/^(Contenido|Content|Básico|Basic|General)$/.test((x.innerText||'').trim())&&x.getBoundingClientRect().width);if(!x)return null;x.scrollIntoView({block:'center'});const r=x.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()");
        if (cab) { await p.clickAt(cab); await sleep(2500); }
      }
      if (!await visible()) {
        console.log('cabeceras', JSON.stringify(await p.evaluate("[...document.querySelectorAll('.hr-collapse-item__header-main')].map(x=>x.innerText.trim()+':'+Math.round(x.getBoundingClientRect().width))")));
        console.log('inputs', JSON.stringify(await p.evaluate("[...document.querySelectorAll('input,textarea')].filter(x=>x.getBoundingClientRect().width).map(x=>(x.placeholder||x.name||x.id)+'='+(x.value||'').slice(0,30)).slice(0,30)")));
        console.log('seo', JSON.stringify(await p.evaluate("[...document.querySelectorAll('[id*=seo],[class*=seo]')].map(x=>x.tagName+'#'+x.id+'.'+String(x.className).slice(0,60)+':'+Math.round(x.getBoundingClientRect().width)).slice(0,20)")));
        console.log('textos', JSON.stringify(await p.evaluate("[...document.querySelectorAll('body *')].filter(x=>x.children.length===0&&/^(SEO|Título|Title|Contenido|Content|Idioma|Language|Configuración|Settings)/.test((x.innerText||'').trim())).map(x=>x.tagName+'.'+String(x.className).slice(0,40)+':'+(x.innerText||'').trim().slice(0,30)+':'+Math.round(x.getBoundingClientRect().width)).slice(0,30)")));
        try { const sh = await pt.send('Page.captureScreenshot', {format: 'png'}); fs.writeFileSync(path.join(S, 'titulo-fallo.png'), Buffer.from((sh.result||sh).data, 'base64')); console.log('captura', path.join(S, 'titulo-fallo.png')); } catch (er) { console.log('sin captura', er.message); }
        throw Error('no se abrió el campo de título del panel SEO');
      }
      const poner = async v => {
        await p.evaluate(`(()=>{const x=document.querySelector(${JSON.stringify(TIT)});x.focus();Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(x,${JSON.stringify(v)});x.dispatchEvent(new Event('input',{bubbles:true}));})()`);
        await sleep(400);
        await p.evaluate(`(()=>{const x=document.querySelector(${JSON.stringify(TIT)});x.dispatchEvent(new Event('change',{bubbles:true}));x.blur();})()`);
        await sleep(800);
      };
      console.log('título en el panel', JSON.stringify(await p.evaluate(`document.querySelector(${JSON.stringify(TIT)}).value`)));
      await poner(titulo);
      console.log('título escrito', JSON.stringify(await p.evaluate(`document.querySelector(${JSON.stringify(TIT)}).value`)));
      await p.evaluate("document.getElementById('pg-website-builder__btn--save').click()");
      for (let i = 0; i < 40 && !red.some(x => /autosave/.test(x.u) && x.status); i++) await sleep(1000);
      await sleep(4000);
      for (const q of red) if (!q.post && q.has) { try { q.post = (await p.send('Network.getRequestPostData', {requestId: q.id})).postData; } catch {} }
    } finally { on = false; await pump; p.close(); pt.close(); }
  } finally {
    const resumen = red.map(x => {
      let keys = null, meta = null;
      try { const j = JSON.parse(x.post || 'null'); if (j && typeof j === 'object') { keys = Object.keys(j); meta = j.meta || null; } } catch {}
      return {m: x.m, u: x.u, status: x.status, keys, meta, largo: (x.post || '').length};
    });
    fs.writeFileSync(path.join(S, `titulo-${pag}-red.json`), JSON.stringify(resumen, null, 1));
    console.log('red', JSON.stringify(resumen.map(x => [x.m, x.u.replace(/^https:\/\/[^/]+/, ''), x.status, x.keys && x.keys.join(',')])));
    if (tab) { await b.send('Target.closeTarget', {targetId: tab}); console.log('pestaña cerrada'); }
    b.close();
    if (fs.existsSync(LOCK)) fs.unlinkSync(LOCK);
  }
  for (let i = 0; i < 6; i++) { await sleep(5000); const m = await metaActual(); console.log('después', JSON.stringify(m));
    const html = await (await fetch(`https://sites.leadconnectorhq.com/preview/${id}?c=${Date.now()}`, {headers: {'User-Agent': 'Mozilla/5.0', 'Cache-Control': 'no-cache'}})).text();
    const t = ((html.match(/<title[^>]*>([^<]*)/) || [])[1] || '').replace(/&amp;/g, '&').trim();
    console.log('preview <title>', JSON.stringify(t));
    if (m.title === titulo && t === titulo) { console.log('TITULO-OK'); return; } }
  console.error('el título NO quedó igual (meta y preview)'); process.exitCode = 1;
})().catch(e => { console.error(e.message); if (fs.existsSync(LOCK) && fs.readFileSync(LOCK, 'utf8').startsWith('compilador titulo')) fs.unlinkSync(LOCK); process.exitCode = 1; });
