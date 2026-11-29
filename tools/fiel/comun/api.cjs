// COMÚN (piloto2, 26/11) · leer y guardar el pageData de un BORRADOR por la API interna del editor
// (la misma ruta de tools/ghl-api/subir.py; va contra los términos de GHL: usala solo con el OK explícito del dueño de la cuenta). Nunca publica.
//
//   node comun/api.cjs tab                       → crea (o reusa) TU pestaña (window.name=$TAB_NAME, default hermes-piloto2), id en comun/_tab-<name>.txt
//   node comun/api.cjs leer <pageId> [salida]    → guarda {version, pageData} en salida (default comun/_pd-<pageId>.json)
//   node comun/api.cjs guardar <pageId> <archivo> → autosave draft (pageVersion+1, conserva schemaMarkupId) e imprime status
//
// Reglas: (1) antes de guardar, ninguna pestaña del EDITOR de esa página debe estar abierta (su autosave pisa lo tuyo):
// `guardar` se niega si encuentra una. (2) El token se lee de IndexedDB dentro de la pestaña y nunca se imprime.
// (3) Releé con `leer` después de guardar y mirá la preview con ?c=<ts>.
const fs = require('node:fs'), path = require('node:path');
const {targets, connect, sleep} = require('./cdp.cjs');
const {LOC, FUNNEL, APP, PROTEGIDAS} = require('./caso.cjs');   // de paginas.json / GHL_* (nunca en el código)
const NAME = process.env.TAB_NAME || 'hermes-piloto2';
const TABF = path.join(__dirname, `_tab-${NAME}.txt`);
const LISTA = `${APP}/v2/location/${LOC}/funnels-websites/websites/${FUNNEL}/pages`;

async function miTab() {
  let id = fs.existsSync(TABF) ? fs.readFileSync(TABF, 'utf8').trim() : '';
  let t = (await targets()).find(x => x.id === id);
  if (!t) {
    const r = await (await fetch((process.env.CDP_URL || 'http://127.0.0.1:9333') + '/json/new?' + LISTA, {method: 'PUT'})).json();
    id = r.id; fs.writeFileSync(TABF, id);
    await sleep(9000);
    t = (await targets()).find(x => x.id === id);
  }
  const p = await connect(t);
  await p.evaluate(`window.name=${JSON.stringify(NAME)}`);
  return p;
}

const TOKEN = `(async()=>{const db=await new Promise((ok,ko)=>{const q=indexedDB.open('firebaseLocalStorageDb');q.onsuccess=()=>ok(q.result);q.onerror=()=>ko(q.error)});
const rows=await new Promise((ok,ko)=>{const t=db.transaction('firebaseLocalStorage','readonly').objectStore('firebaseLocalStorage').getAll();t.onsuccess=()=>ok(t.result);t.onerror=()=>ko(t.error)});
const u=rows.map(r=>r.value).find(v=>v&&v.stsTokenManager);return {'token-id':u.stsTokenManager.accessToken,channel:'APP',source:'WEB_USER',version:'2021-07-28','content-type':'application/json'}})()`;

async function leer(p, pageId) {
  return p.evaluate(`(async()=>{const H=await ${TOKEN};const B='https://backend.leadconnectorhq.com';
    const doc=await (await fetch(B+'/funnels/page/${pageId}?locationId=${LOC}',{headers:H})).json();
    const pd=await (await fetch(doc.pageDataDownloadUrl+(doc.pageDataDownloadUrl.includes('?')?'&':'?')+'c='+Date.now())).json();
    const page=doc.page||doc;
    return {version:doc.pageVersion||page.pageVersion, name:page.name, url:page.url, pageData:pd};})()`);
}

async function editorAbierto(pageId) {
  return (await targets()).filter(t => t.type === 'page' && t.url.includes('/page-builder/' + pageId));
}

async function guardar(p, pageId, pageData) {
  if (PROTEGIDAS.has(pageId)) throw Error('Página protegida: ' + pageId);
  const abiertos = await editorAbierto(pageId);
  if (abiertos.length) throw Error('Hay un editor abierto de ' + pageId + ' (cerralo antes: su autosave pisa): ' + abiertos.map(t => t.id).join(','));
  return p.evaluate(`(async(pd)=>{const H=await ${TOKEN};const B='https://backend.leadconnectorhq.com';
    const doc=await (await fetch(B+'/funnels/page/${pageId}?locationId=${LOC}',{headers:H})).json();
    const page=doc.page||doc; const v=doc.pageVersion||page.pageVersion||1;
    const hist=(page.versionHistory||[]).filter(x=>x&&x.schemaMarkupId).sort((a,b)=>String(b.updatedAt||'').localeCompare(String(a.updatedAt||'')));
    const schemaMarkupId=hist.length?hist[0].schemaMarkupId:undefined;
    const body={funnelId:'${FUNNEL}',pageData:pd,pageVersion:v+1,pageType:'draft',manualSave:true,...(schemaMarkupId?{schemaMarkupId}:{}),
      integrations:{videoBackground:false,blogMeta:{selectedBlogCategories:[],categoryNavigationList:[]},heading:1,popup:false}};
    const r=await fetch(B+'/funnels/builder/autosave/${pageId}',{method:'POST',headers:H,body:JSON.stringify(body)});
    return {versionAntes:v,status:r.status,respuesta:(await r.text()).slice(0,160)};})(${JSON.stringify(pageData)})`);
}

module.exports = {miTab, leer, guardar, editorAbierto, LOC, FUNNEL, APP};

if (require.main === module) (async () => {
  const [cmd, id, file] = process.argv.slice(2);
  const p = await miTab();
  try {
    if (cmd === 'tab') console.log('tab', fs.readFileSync(TABF, 'utf8').trim(), await p.evaluate('location.href'));
    if (cmd === 'leer') {
      const r = await leer(p, id);
      const out = file || path.join(__dirname, `_pd-${id}.json`);
      fs.writeFileSync(out, JSON.stringify(r, null, 1));
      console.log('leído', id, 'v', r.version, r.name, r.url, 'secciones', (r.pageData.sections || []).length, '→', out);
    }
    if (cmd === 'guardar') {
      const r = JSON.parse(fs.readFileSync(file, 'utf8'));
      console.log(JSON.stringify(await guardar(p, id, r.pageData || r)));
    }
  } finally { p.close(); }
})().catch(e => { console.error(e.message); process.exitCode = 1; });
