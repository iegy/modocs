// Uses the MoDocs home screen and tools on the emulator with real touches.
// Usage: node home.mjs ADB PACKAGE EVIDENCE   (a PDF was just opened with the application)
import { execFileSync } from 'node:child_process';
import { writeFileSync, appendFileSync } from 'node:fs';
const [adb, pack, evidence] = process.argv.slice(2);
const run = (...a) => execFileSync(adb, a, { timeout: 30000 }).toString(), wait = ms => new Promise(done => setTimeout(done, ms));
let failed = false;
const say = (good, what) => { const line = `${good ? 'ok' : 'FAIL'}  phone: ${what}`; console.log(line); appendFileSync(`${evidence}/result.txt`, line + '\n'); failed ||= !good; };
let page;
for (let n = 0; n < 40 && !page; n++) {
  try {
    const socket = run('shell', 'cat', '/proc/net/unix').match(/@(webview_devtools_remote_\d+)/)?.[1];
    if (socket) { run('forward', 'tcp:9334', `localabstract:${socket}`); page = (await (await fetch('http://127.0.0.1:9334/json')).json()).find(p => p.url.includes('/assets/phone/')); }
  } catch { }
  if (!page) await wait(1500);
}
const shot = name => writeFileSync(`${evidence}/phone-${name}.png`, execFileSync(adb, ['exec-out', 'screencap', '-p'], { maxBuffer: 1 << 26 }));
if (!page) { shot('nothing'); say(false, 'the home page is reachable'); process.exit(1); }
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(done => ws.onopen = done);
let next = 0; const open = new Map(), problems = [];
ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id) { open.get(d.id)?.(d); open.delete(d.id); } else if (d.method === 'Runtime.exceptionThrown') problems.push(d.params.exceptionDetails.exception?.description?.slice(0, 300)); else if (d.method === 'Runtime.consoleAPICalled' && ['error', 'warning'].includes(d.params.type)) problems.push(d.params.args.map(a => a.value ?? a.description).join(' ').slice(0, 300)); };
const call = (method, params = {}) => new Promise(done => { const id = ++next; open.set(id, done); ws.send(JSON.stringify({ id, method, params })); });
const js = async code => { const r = await call('Runtime.evaluate', { expression: code, returnByValue: true, awaitPromise: true }); return r.result.exceptionDetails ? 'ERROR ' + r.result.exceptionDetails.exception?.description?.slice(0, 200) : r.result.result.value; };
const touch = (type, at) => call('Input.dispatchTouchEvent', { type, touchPoints: at ? [{ x: at[0], y: at[1] }] : [] });
const middle = async (query, n = 0) => { for (let i = 0; i < 80; i++) { const at = await js(`(e => { if (!e) return null; const r = e.getBoundingClientRect(); return r.width ? [r.x + r.width / 2, r.y + r.height / 2] : null; })(document.querySelectorAll(${JSON.stringify(query)})[${n}])`); if (Array.isArray(at)) return at; await wait(500); } return null; };
const tap = async (query, n) => { const at = await middle(query, n); if (!at) { say(false, `${query} appears`); shot('missing'); console.log(await js('document.body.innerText.slice(0, 500)'), problems); process.exit(1); } await touch('touchStart', at); await wait(50); await touch('touchEnd'); await wait(500); };
const drag = async (a, b, hold = 0) => { await touch('touchStart', a); await wait(hold); for (let i = 1; i <= 16; i++) { await touch('touchMove', [a[0] + (b[0] - a[0]) * i / 16, a[1] + (b[1] - a[1]) * i / 16]); await wait(25); } await wait(200); };
await call('Runtime.enable');

const began = Date.now(); const first = await middle('[data-grid] .page img');
say(first, `the PDF opens in the pages screen after ${Math.round((Date.now() - began) / 1000)} s`); await wait(2500); shot('pages');
if (!first) { console.log(await js('document.body.innerText.slice(0, 500)'), problems); process.exit(1); }
const order = () => js(`[...document.querySelectorAll('[data-grid] .page')].map(p => p.dataset.was ??= p.lastChild.textContent).join()`);
const before = await order(); await drag(await middle('.page', 2), await middle('.page', 0), 450); shot('drag'); await touch('touchEnd'); await wait(2500); const after = await order();
say(before !== after, `a page moves by dragging (${before} -> ${after})`);
await tap('[data-act=sign]'); await wait(800); const pad = await js(`(r => [r.x, r.y, r.width, r.height])(document.querySelector('.pad').getBoundingClientRect())`);
await touch('touchStart', [pad[0] + 50, pad[1] + 130]); for (let i = 0; i < 30; i++) { await touch('touchMove', [pad[0] + 50 + i * 7, pad[1] + 120 + 45 * Math.sin(i / 3)]); await wait(12); } await touch('touchEnd'); await wait(500); shot('signature');
await tap('[data-action=signed]'); const piece = await middle('.piece'); say(piece, 'the signature waits on the page'); if (piece) { await drag(piece, [piece[0] - 40, piece[1] + 90]); await touch('touchEnd'); await wait(400); shot('placing'); await tap('[data-action=set]'); await wait(4000); shot('placed'); }
await tap('[aria-label="حفظ"], [aria-label="Save"]'); const row = await middle('[data-result]'); await wait(1500); shot('saved'); say(row, 'the result is listed');
const kept = run('shell', 'ls -la /sdcard/Download/MoDocs').trim(); console.log(kept); say(/\.pdf/.test(kept), 'the new PDF is in Downloads/MoDocs');
await tap('[data-action=home]'); await wait(1500); shot('home'); await js(`location.hash = '#tools'`); await wait(1500); shot('tools');
if (problems.length) console.log('problems', problems.slice(0, 8));
ws.close(); process.exit(failed ? 1 : 0);
