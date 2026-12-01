// MOVIMIENTO · tanda 5 · mantiene «despierta» la pestaña del editor mientras corren las sondas.
// Con la ventana tapada la pestaña queda visibilityState=hidden: rAF no corre, las animaciones CSS no avanzan y el mouse de CDP
// no dispara :hover (r5ed3, 30/11 08:03). Emulation.setFocusEmulationEnabled la vuelve visible, pero solo mientras la sesión CDP
// que lo pidió siga conectada: por eso este proceso queda vivo <seg> segundos (o hasta que lo maten) y después suelta.
//   node fiel/movimiento/despertar.cjs <fragmento de la URL de la pestaña> <seg> [puerto=9333]
// Solo emulación (no hace clics, no cambia la ventana salvo Page.bringToFront). Probado offline: toy_despertar.cjs.
const {connect, sleep} = require('../../comun/cdp.cjs');
const [frag, seg = '600', puerto = '9333'] = process.argv.slice(2);
(async () => {
  const l = await (await fetch(`http://127.0.0.1:${puerto}/json/list`)).json();
  const t = l.find(x => x.type === 'page' && x.url.includes(frag));
  if (!t) throw Error('sin pestaña con ' + frag);
  const pg = await connect(t);
  try { await pg.send('Page.bringToFront'); } catch (e) {}
  await pg.send('Emulation.setFocusEmulationEnabled', {enabled: true});
  console.log(new Date().toTimeString().slice(0, 8), 'despierta', t.id, 'por', seg, 's');
  const fin = Date.now() + (+seg) * 1000;
  process.on('SIGTERM', () => process.exit(0)); process.on('SIGINT', () => process.exit(0));
  while (Date.now() < fin) { await sleep(5000); try { await pg.send('Runtime.evaluate', {expression: '1'}); } catch (e) { console.log('pestaña cerrada'); break; } }
  pg.close(); process.exit(0);
})().catch(e => { console.error('ERROR', e.message); process.exit(1); });
