// VERIFICADOR · tanda 16 · preguntas frecuentes en el EDITOR de un borrador (opción D, D28). Nunca publica.



//   node fiel/verificar/editor_faq.cjs sonda <pageId> <salida.json>



//      abre el editor del pageId (ventana propia, pestaña despierta), corre fiel/r5/editables/sonda_editor_faq.js:



//      por pregunta, clic real CDP en la respuesta (1, a lo sumo 2) y lee editable/foco/cursor → salida.json



//      (mismo formato que sonda_faq_clic.cjs → fiel/r5/editables/resumen_sonda.py). NO teclea ni guarda. Cierra SU pestaña.



//   node fiel/verificar/editor_faq.cjs h1 <pageId> <salidaDir> [i=0]



//      abre el editor, clic en la pregunta i (selecciona el bloque), pasa su título a Título 1 con el mismo comando de



//      TipTap que usa el selector de nivel de GHL (toggleHeading/setHeading level 1), Guardar del editor, cierra.



//      La restauración la hace quien llama (api.cjs guardar antes.json) con el editor cerrado.



const fs = require('node:fs'), path = require('node:path');



process.env.TAB_NAME = process.env.TAB_NAME || 'hermes-ver';



const {targets, connect, sleep} = require('../../comun/cdp.cjs');



const api = require('../../comun/api.cjs');



const [cmd, ID, SAL, I0] = process.argv.slice(2);



const IFF = path.join(__dirname, '_iframe_ver_faq.txt');



const log = (...a) => console.error(new Date().toTimeString().slice(0, 8) + ' ' + a.join(' '));



const SONDA = fs.readFileSync(path.join(__dirname, '..', 'r5', 'editables', 'sonda_editor_faq.js'), 'utf8');







async function browser() {



  const v = await (await fetch((process.env.CDP_URL || 'http://127.0.0.1:9333') + '/json/version')).json();



  const ws = new WebSocket(v.webSocketDebuggerUrl); let n = 0; const pend = {};



  await new Promise(r => ws.onopen = r);



  ws.onmessage = e => { const d = JSON.parse(e.data); if (d.id && pend[d.id]) { pend[d.id](d); delete pend[d.id]; } };



  return {send: (m, p = {}) => new Promise(r => { const i = ++n; pend[i] = r; ws.send(JSON.stringify({id: i, method: m, params: p})); }), close: () => ws.close()};



}



const mias = async () => (await targets()).filter(t => t.type === 'page' && t.url.includes('/page-builder/' + ID));



let DESP = null;



async function abrir(b) {



  if ((await mias()).length) throw Error('ya hay un editor abierto de ' + ID + ' (cerralo antes)');



  const url = `${api.APP}/location/${api.LOC}/page-builder/${ID}?source=website`;



  const antes = new Set((await targets()).filter(t => t.type === 'iframe').map(t => t.id));



  const r = await b.send('Target.createTarget', {url, newWindow: true, width: 1920, height: 1040});



  const pag = (await targets()).find(t => t.id === r.result.targetId);



  if (pag) { DESP = await connect(pag); try { await DESP.send('Page.bringToFront'); } catch (e) {}



    await DESP.send('Emulation.setFocusEmulationEnabled', {enabled: true}); }   // despertar.cjs: rAF y clics con ventana tapada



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



  try { DESP && DESP.close && DESP.close(); } catch (e) {}



  for (const t of await mias()) { await b.send('Target.closeTarget', {targetId: t.id}); log('cerrada mi pestaña', t.id); }



  if (fs.existsSync(IFF)) fs.unlinkSync(IFF); await sleep(3000);



}



const clic = async (p, x, y) => {



  await p.send('Input.dispatchMouseEvent', {type: 'mouseMoved', x, y});



  await p.send('Input.dispatchMouseEvent', {type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount: 1});



  await p.send('Input.dispatchMouseEvent', {type: 'mouseReleased', x, y, button: 'left', buttons: 0, clickCount: 1});



};



const sonda = (p, o) => p.evaluate(`window.__SFAQ = ${JSON.stringify(o)};` + SONDA);







(async () => {



  if (!['sonda', 'h1'].includes(cmd) || !ID || !SAL) throw Error('uso: editor_faq.cjs sonda <pageId> <salida.json> | h1 <pageId> <salidaDir> [i]');



  const b = await browser();



  try {



    const p = await abrir(b);



    try {



      await p.evaluate(`document.getElementById('pg-website-builder__btn--desktop').click(), 1`); await sleep(3500);



      const c = await sonda(p, {modo: 'contar'});



      if (c.error) throw Error(c.error);



      if (cmd === 'sonda') {



        const det = [];



        for (let i = 0; i < c.preguntas; i++) {



          const a = await sonda(p, {modo: 'punto', i}); const d = {...a, tarjeta_antes: a.tarjeta, clics: 0};



          if (a.visible && a.x != null) {



            let e = {};



            for (const n of [1, 2]) {   // t16: el 1.er clic abre el panel y corre el lienzo → re-medir el punto antes de cada clic



              const q = n === 1 ? a : await sonda(p, {modo: 'punto', i}); if (n > 1) { d.punto2 = [q.x, q.y]; d.tarjeta_antes = q.tarjeta; }



              await clic(p, q.x, q.y); await sleep(600); d.clics = n;



              e = await sonda(p, {modo: 'estado', i, x: q.x, y: q.y}); if (e.editable && e.cursor_en_respuesta) break; }



            const {tarjeta, ...resto} = e; Object.assign(d, resto); d.tarjeta = tarjeta;



          }



          det.push(d);



        }



        fs.writeFileSync(SAL, JSON.stringify({pageId: ID, ...c, detalle: det}, null, 1));



        log('sonda', c.preguntas, 'preguntas');



      } else {



        fs.mkdirSync(SAL, {recursive: true}); const i = +(I0 || 0);



        const a = await sonda(p, {modo: 'punto', i});



        if (!a.visible || a.x == null) throw Error('pregunta ' + i + ' sin punto visible');



        await clic(p, a.x, a.y); await sleep(800);   // 1.er clic: GHL selecciona el bloque (corre el lienzo)



        // t17: el cambio de nivel por la UI real (ToolbarHeadingPicker): clic en el título de la pregunta, botón «H3» de la



        // barra de texto, opción «Heading 1». TipTap solo queda de respaldo si la UI no aparece (se anota cuál se usó).



        const TT = `[...document.querySelectorAll('#previewer #section-preguntas .fz-atomo>div>.tiptap')].filter(t=>/^H[1-6]$/.test((t.firstElementChild||{}).tagName||''))[${i}]`;   // t17: mismo filtro que la sonda (solo preguntas; el 1.er intento tomó el H2 de la sección)



        const hr = await p.evaluate(`(()=>{const t=${TT}; if(!t) return null; const h=t.querySelector(':scope>:is(h1,h2,h3,h4,h5,h6)'); h.scrollIntoView({block:'center'}); const r=h.getBoundingClientRect(); return {x:r.left+Math.min(40,r.width/2), y:r.top+r.height/2, tag:h.tagName, antes:t.innerHTML}})()`);



        if (!hr) throw Error('sin tiptap de la pregunta ' + i);



        await sleep(600); const hr2 = await p.evaluate(`(()=>{const h=${TT}.querySelector(':scope>:is(h1,h2,h3,h4,h5,h6)'); const r=h.getBoundingClientRect(); return {x:r.left+Math.min(40,r.width/2), y:r.top+r.height/2}})()`);



        await clic(p, hr2.x, hr2.y); await sleep(900);

        // E02: la barra de texto (con el selector de nivel) aparece con el texto del título seleccionado → triple clic

        for (const n of [1, 2, 3]) { await p.send('Input.dispatchMouseEvent', {type: 'mousePressed', x: hr2.x, y: hr2.y, button: 'left', buttons: 1, clickCount: n});

          await p.send('Input.dispatchMouseEvent', {type: 'mouseReleased', x: hr2.x, y: hr2.y, button: 'left', buttons: 0, clickCount: n}); }

        await sleep(1200);



        const VIS = `(e=>{const r=e.getBoundingClientRect(); const c=getComputedStyle(e); return r.width>0&&r.height>0&&c.visibility!=='hidden'&&c.display!=='none'})`;



        const boton = await p.evaluate(`(()=>{const vis=${VIS}; const c=[...document.querySelectorAll('button,[role=button],div,span')].filter(e=>vis(e) && /^H[1-6]$/.test((e.innerText||'').trim()) && !e.closest('#previewer'));



          c.sort((a,b)=>a.querySelectorAll('*').length-b.querySelectorAll('*').length); const e=c[0]; if(!e) return null; const r=e.getBoundingClientRect(); return {x:r.left+r.width/2,y:r.top+r.height/2,txt:e.innerText.trim(),cls:String(e.className).slice(0,80),n:c.length}})()`);



        let via = 'ui', r;



        if (boton) {



          log('picker', JSON.stringify(boton)); await clic(p, boton.x, boton.y); await sleep(900);



          const op = await p.evaluate(`(()=>{const vis=${VIS}; const c=[...document.querySelectorAll('li,button,[role=option],[role=menuitem],div,span')].filter(e=>vis(e) && /^(Heading 1|Título 1|Titulo 1|H1)$/.test((e.innerText||'').trim()) && !e.closest('#previewer'));



            c.sort((a,b)=>a.querySelectorAll('*').length-b.querySelectorAll('*').length); const e=c[0]; if(!e) return null; const r=e.getBoundingClientRect(); return {x:r.left+r.width/2,y:r.top+r.height/2,txt:e.innerText.trim(),n:c.length}})()`);



          log('opción', JSON.stringify(op));



          if (op) { await clic(p, op.x, op.y); await sleep(1200); } else via = 'tiptap (sin opción Heading 1 en la UI)';



        } else via = 'tiptap (sin botón de nivel en la UI)';



        if (via !== 'ui') {



          r = await p.evaluate(`(()=>{const t=${TT}; const ed=t&&t.editor; if(!ed) return {error:'sin .editor'}; let pos=null;



            ed.state.doc.forEach((n,off)=>{ if(pos===null && n.type.name==='heading') pos=off+1; });



            const ok=ed.chain().focus().setTextSelection(pos).setHeading({level:1}).run(); return {ok}})()`);



        }



        const fin = await p.evaluate(`(()=>{const t=${TT}; return {despues:t?t.innerHTML:null, titulo:t?t.querySelector(':scope>:is(h1,h2,h3,h4,h5,h6)').tagName:null}})()`);



        r = {ok: fin.titulo === 'H1', via, picker: boton, antes: hr.antes, despues: fin.despues, titulo: fin.titulo, ...(r && r.error ? {error: r.error} : {})};



        fs.writeFileSync(path.join(SAL, 'h1-editor.json'), JSON.stringify(r, null, 1));



        log('h1 en el editor:', JSON.stringify({ok: r.ok, via: r.via, titulo: r.titulo, error: r.error}));



        if (r.error || !r.ok) throw Error('no se pudo pasar a H1: ' + (r.error || 'título quedó ' + r.titulo));



        await sleep(1500);



        const g = await p.evaluate(`(async()=>{const b=document.getElementById('pg-website-builder__btn--save'); if(!b) return 'sin botón'; b.click();



          await new Promise(r=>setTimeout(r,9000)); return {clic:true, modal: !!document.querySelector('.n-modal, .el-dialog, [role=dialog]')}})()`);



        log('guardar del editor:', JSON.stringify(g)); await sleep(4000);



        fs.writeFileSync(path.join(SAL, 'h1-guardar.json'), JSON.stringify(g));



      }



    } finally { p.close && p.close(); await cerrar(b); }



  } finally { b.close(); }



  process.exit(0);



})().catch(e => { console.error('ERROR', e.message); process.exit(1); });



