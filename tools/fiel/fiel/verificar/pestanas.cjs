// VERIFICADOR · t25 · K64: cuenta las pestañas «page» del 9333 y deja UNA sola de la lista de páginas (/pages).
// Solo cierra pestañas cuya URL termina en /pages (lista); nunca un editor ni otra cosa. Uso: node fiel/verificar/pestanas.cjs [contar]
(async () => {
  const lista = async () => (await (await fetch((process.env.CDP_URL || 'http://127.0.0.1:9333') + '/json/list')).json()).filter(t => t.type === 'page');
  const ps = await lista();
  console.log('pestañas page:', ps.length); ps.forEach(t => console.log(' ', t.id.slice(0, 8), t.url.slice(0, 120)));
  if (process.argv[2] === 'contar') return;
  const deLista = ps.filter(t => /\/funnels-websites\/websites\/[^/]+\/pages\/?$/.test(t.url));
  const otras = ps.filter(t => !deLista.includes(t));
  if (otras.length) console.log('OJO: hay', otras.length, 'pestañas que no son de lista; no las toco');
  const sobran = otras.length ? deLista : deLista.slice(1);
  if (!sobran.length) { console.log('nada que cerrar'); return; }
  const v = await (await fetch((process.env.CDP_URL || 'http://127.0.0.1:9333') + '/json/version')).json();
  const ws = new WebSocket(v.webSocketDebuggerUrl); let n = 0;
  await new Promise(r => ws.addEventListener('open', r, {once: true}));
  const send = (method, params) => new Promise(res => { const id = ++n;
    const h = e => { const m = JSON.parse(e.data); if (m.id === id) { ws.removeEventListener('message', h); res(m); } };
    ws.addEventListener('message', h); ws.send(JSON.stringify({id, method, params})); });
  for (const t of sobran) { const r = await send('Target.closeTarget', {targetId: t.id}); console.log('cerrar', t.id.slice(0, 8), JSON.stringify(r.result || r.error)); }
  ws.close(); await new Promise(r => setTimeout(r, 1500));
  console.log('quedan page:', (await lista()).length);
})();
