// COMPILADOR · D2: carga meta.language = es-ar en UNA página por el panel SEO del editor (receta I07 de INVESTIGACIÓN).
//   node fiel/compilar/idioma.cjs <pagina> [codigo=es-ar] [etiqueta=Argentina]
// Ciclo: lock fiel/locks/<pageId>.lock (se niega si hay lock o editor ajeno) → ventana propia 1920x1040 (newWindow) →
// panel SEO → «Idioma» → escribir la etiqueta → clic real en «<codigo> - …» → Guardar → registra los POST/PUT que manda
// el editor (sin tokens, en scratch/comp/idioma-<pagina>-red.json) → cierra SOLO su pestaña → suelta el lock →
// comprueba meta.language por API (GET /funnels/page). El Guardar del editor reescribe sectionStyles (I01.3):
// después hay que correr `bash fiel/compilar/pasar.sh <pagina>` para dejar el pageData compilado exacto (meta no lo toca).
const fs = require('node:fs'), path = require('node:path');
const {targets, connect, sleep} = require('../../comun/cdp.cjs');
const api = require('../../comun/api.cjs');
const [pag, code = 'es-ar', etiqueta = 'Argentina'] = process.argv.slice(2);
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
  fs.writeFileSync(LOCK, 'compilador idioma ' + new Date().toISOString());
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
      const sel = '#hl-builder-seo-select-language';
      const visible = () => p.evaluate(`!!document.querySelector('${sel}')?.getBoundingClientRect().width`);
      await sleep(8000);
      for (let k = 0; k < 10 && !await visible(); k++) {
        const hay = await p.evaluate("!![...document.querySelectorAll('.hr-collapse-item__header-main')].find(x=>['Idioma','Language'].includes(x.innerText.trim())&&x.getBoundingClientRect().width)");
        const boton = await p.evaluate("(()=>{const b=document.querySelector('#hl-builder-seo-meta-data-button');if(!b)return null;const r=b.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()");
        if (!hay) { if (k % 2 && boton) await p.clickAt(boton); else await p.evaluate("document.querySelector('#hl-builder-seo-meta-data-button')?.click()"); }
        else await p.evaluate("[...document.querySelectorAll('.hr-collapse-item__header-main')].find(x=>['Idioma','Language'].includes(x.innerText.trim())&&x.getBoundingClientRect().width).click()");
        await sleep(3000);
      }
      if (!await visible()) {
        console.log('cabeceras', JSON.stringify(await p.evaluate("[...document.querySelectorAll('.hr-collapse-item__header-main')].map(x=>x.innerText.trim()+':'+Math.round(x.getBoundingClientRect().width))")));
        throw Error('no se abrió el selector de idioma');
      }
      const valor = () => p.evaluate(`document.querySelector('${sel}').innerText.trim()`);
      console.log('valor inicial', await valor());
      if (!(await valor()).startsWith(code + ' ')) {
        await p.evaluate(`document.querySelector('${sel}').scrollIntoView({block:'center'})`); await sleep(700);
        const r = await p.evaluate(`(()=>{const b=document.querySelector('${sel}').getBoundingClientRect();return {x:b.x+b.width/2,y:b.y+b.height/2}})()`);
        await p.clickAt(r); await sleep(1500);
        console.log('input', JSON.stringify(await p.evaluate(`(()=>{const i=document.querySelector('${sel} input');if(!i)return null;i.focus();Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(i,'');i.dispatchEvent(new Event('input',{bubbles:true}));return {foco:document.activeElement===i, w:i.getBoundingClientRect().width}})()`)));
        await sleep(800); await p.type(etiqueta); await sleep(2500);
        console.log('escrito', await p.evaluate(`document.querySelector('${sel} input')?.value`), 'menús', await p.evaluate(`[...document.querySelectorAll('[class*=select-menu],[class*=base-select-menu]')].filter(x=>x.getBoundingClientRect().width).length`));
        let ops = [];
        for (let w = 0; w < 6 && !ops.length; w++) {
          ops = await p.evaluate(`[...document.querySelectorAll('body *')].filter(x=>{const t=(x.innerText||'').trim();const b=x.getBoundingClientRect();return b.width&&b.height&&b.height<60&&t.toLowerCase().startsWith(${JSON.stringify(code + ' - ')})&&t.length<60}).map(x=>{const b=x.getBoundingClientRect();return {t:x.innerText.trim(),a:b.width*b.height,x:b.x+b.width/2,y:b.y+b.height/2}}).sort((a,b)=>a.a-b.a).slice(0,3)`);
          if (!ops.length) await sleep(1500);
        }
        if (!ops.length) console.log('con Argentina', JSON.stringify(await p.evaluate(`[...document.querySelectorAll('body *')].filter(x=>(x.innerText||'').includes('Argentina')&&x.getBoundingClientRect().width).map(x=>[x.tagName,x.className.slice?x.className.slice(0,50):'',x.innerText.slice(0,60)]).slice(-6)`)));
        console.log('opciones', JSON.stringify(ops.map(o => o.t)));
        if (!ops.length) console.log('menú dice', JSON.stringify(await p.evaluate(`[...document.querySelectorAll('[class*=select-menu],[class*=base-select-menu]')].filter(x=>x.getBoundingClientRect().width).map(x=>x.innerText.slice(0,300))`)));
        if (!ops.length) throw Error('no apareció la opción ' + code);
        await p.clickAt(ops[0]); await sleep(1500);
        console.log('valor elegido', await valor());
        if (!(await valor()).startsWith(code + ' ')) throw Error('el select no quedó en ' + code);
      }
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
    fs.writeFileSync(path.join(S, `idioma-${pag}-red.json`), JSON.stringify(resumen, null, 1));
    console.log('red', JSON.stringify(resumen.map(x => [x.m, x.u.replace(/^https:\/\/[^/]+/, ''), x.status, x.keys && x.keys.join(',')])));
    if (tab) { await b.send('Target.closeTarget', {targetId: tab}); console.log('pestaña cerrada'); }
    b.close();
    if (fs.existsSync(LOCK)) fs.unlinkSync(LOCK);
  }
  for (let i = 0; i < 4; i++) { await sleep(4000); const m = await metaActual(); console.log('después', JSON.stringify(m)); if (m.language === code) return; }
  console.error('meta.language NO quedó en ' + code); process.exitCode = 1;
})().catch(e => { console.error(e.message); if (fs.existsSync(LOCK) && fs.readFileSync(LOCK, 'utf8').startsWith('compilador idioma')) fs.unlinkSync(LOCK); process.exitCode = 1; });
