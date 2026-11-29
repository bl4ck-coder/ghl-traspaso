const fs = require('node:fs/promises');
const { setTimeout: sleep } = require('node:timers/promises');
const base = process.env.CDP_URL || 'http://127.0.0.1:9333';

async function targets() {
  return (await (await fetch(base + '/json/list')).json()).filter(t => ['page','iframe'].includes(t.type));
}

async function connect(target) {
  const socket = new WebSocket(target.webSocketDebuggerUrl);
  const ready = new Promise((resolve, reject) => {
    socket.addEventListener('open', resolve, { once: true });
    socket.addEventListener('error', reject, { once: true });
  });
  let next = 0;
  const pending = new Map();
  socket.addEventListener('message', event => {
    const reply = JSON.parse(event.data);
    if (!pending.has(reply.id)) return;
    const { resolve, reject, timer } = pending.get(reply.id);
    pending.delete(reply.id);
    clearTimeout(timer);
    if (reply.error) reject(new Error(reply.error.message));
    else resolve(reply.result);
  });
  await ready;
  function send(method, params = {}) {
    const id = ++next;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => { pending.delete(id); reject(new Error(method + ' timeout')); }, 25000);
      pending.set(id, { resolve, reject, timer });
      socket.send(JSON.stringify({ id, method, params }));
    });
  }
  async function evaluate(expression) {
    const reply = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (reply.exceptionDetails) throw new Error(reply.exceptionDetails.exception?.description || reply.exceptionDetails.text);
    return reply.result.value;
  }
  async function point(selector) {
    return evaluate(`(() => {
      const e = document.querySelector(${JSON.stringify(selector)});
      if (!e) throw Error(${JSON.stringify(selector)});
      e.scrollIntoView({block:'center',inline:'center'});
      const r = e.getBoundingClientRect();
      return {x:r.x + r.width/2,y:r.y + r.height/2};
    })()`);
  }
  async function mouse(type, { x, y }, more = {}) {
    await send('Input.dispatchMouseEvent', { type, x, y, ...more });
  }
  async function clickAt(pos) {
    await mouse('mouseMoved', pos);
    await mouse('mousePressed', pos, { button:'left', buttons:1, clickCount:1 });
    await mouse('mouseReleased', pos, { button:'left', buttons:0, clickCount:1 });
  }
  async function click(selector) { await clickAt(await point(selector)); }
  async function type(text) { await send('Input.insertText', { text }); }
  async function key(key, code, windowsVirtualKeyCode, modifiers = 0) {
    const options = { key, code, windowsVirtualKeyCode, modifiers };
    await send('Input.dispatchKeyEvent', { type:'rawKeyDown', ...options });
    await send('Input.dispatchKeyEvent', { type:'keyUp', ...options });
  }
  async function shot(path, full = false) {
    const options = { format:'png', captureBeyondViewport:full };
    if (full) {
      const { cssContentSize } = await send('Page.getLayoutMetrics');
      options.clip = { x:0, y:0, width:cssContentSize.width, height:cssContentSize.height, scale:1 };
    }
    const { data } = await send('Page.captureScreenshot', options);
    await fs.writeFile(path, Buffer.from(data, 'base64'));
  }
  const on = (fn) => socket.addEventListener('message', e => { const d = JSON.parse(e.data); if (d.method) fn(d); });
  return {send,evaluate,click,clickAt,point,mouse,type,key,shot,on,close:() => socket.close()};
}

async function withPage(fragment, fn) {
  const builder = fragment.startsWith('builder:');
  const all = (await targets()).filter(t => t.url.includes(builder ? fragment.slice(8) : fragment) && (!builder || t.type === 'iframe'));
  if (!all.length) throw new Error('Pestaña ausente: ' + fragment);
  // BITÁCORA 25: tras cerrar/recargar una pestaña queda un iframe «zombi» que nunca responde. Usar el primero que conteste.
  let page = null;
  for (const t of all) {
    const p = await connect(t);
    const ok = await Promise.race([p.send('Runtime.evaluate', { expression:'1', returnByValue:true }).then(() => true, () => false), sleep(4000).then(() => false)]);
    if (ok) { page = p; break; }
    p.close();
  }
  if (!page) throw new Error('Pestaña sin respuesta (iframe zombi): ' + fragment);
  try { await fn(page); } finally { page.close(); }
}

module.exports = { targets, connect, withPage, sleep };

if (require.main === module) {
  const [fragment, action, arg] = process.argv.slice(2);
  withPage(fragment, async p => {
    if (action === 'eval' || action === 'stdin') {
      let code = arg;
      if (action === 'stdin') {
        process.stdin.setEncoding('utf8');
        code = '';
        for await (const chunk of process.stdin) code += chunk;
      }
      console.log(JSON.stringify(await p.evaluate(code), null, 2));
    }
    if (action === 'click') await p.click(arg);
    if (action === 'shot') await p.shot(arg);
  }).catch(error => { console.error(error.message); process.exitCode = 1; });
}
