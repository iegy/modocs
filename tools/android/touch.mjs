// Real touch gestures in the document view, sent through the browser engine's own input pipeline.
// Usage: node touch.mjs ADB PACKAGE KIND EVIDENCE
import { execFileSync } from 'node:child_process';
import { writeFileSync, appendFileSync } from 'node:fs';
const [adb, pack, kind, evidence] = process.argv.slice(2);
const run = (...a) => execFileSync(adb, a, { timeout: 30000 }).toString();
const wait = ms => new Promise(done => setTimeout(done, ms));
let failed = false;
const say = (good, what) => { const line = `${good ? 'ok' : 'FAIL'}  ${kind}: ${what}`; console.log(line); appendFileSync(`${evidence}/result.txt`, line + '\n'); failed ||= !good; };

let page;
for (let n = 0; n < 40 && !page; n++) {
  try {
    const socket = run('shell', 'cat', '/proc/net/unix').match(/@(webview_devtools_remote_\d+)/)?.[1];
    if (socket) { run('forward', 'tcp:9333', `localabstract:${socket}`); page = (await (await fetch('http://127.0.0.1:9333/json')).json()).find(p => p.url.includes('cool.html')); }
  } catch { }
  if (!page) await wait(1500);
}
if (!page) { writeFileSync(`${evidence}/${kind}-nothing.png`, execFileSync(adb, ['exec-out', 'screencap', '-p'], { maxBuffer: 1 << 26 })); say(false, 'the editor page is reachable'); process.exit(1); }
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(done => ws.onopen = done);
let next = 0; const open = new Map(), errors = [];
ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id) { open.get(d.id)?.(d); open.delete(d.id); } else if (d.method === 'Runtime.exceptionThrown') errors.push(d.params.exceptionDetails.exception?.description?.slice(0, 200)); };
const call = (method, params = {}) => new Promise(done => { const id = ++next; open.set(id, done); ws.send(JSON.stringify({ id, method, params })); });
const js = async code => { const r = await call('Runtime.evaluate', { expression: code, returnByValue: true, awaitPromise: true }); return r.result.exceptionDetails ? 'ERROR ' + r.result.exceptionDetails.exception?.description?.slice(0, 200) : r.result.result.value; };
const touch = (type, x, y) => call('Input.dispatchTouchEvent', { type, touchPoints: type === 'touchEnd' ? [] : [{ x, y }] });
const tap = async (x, y, hold = 40) => { await touch('touchStart', x, y); await wait(hold); await touch('touchEnd', x, y); };
const shot = name => writeFileSync(`${evidence}/${kind}-${name}.png`, execFileSync(adb, ['exec-out', 'screencap', '-p'], { maxBuffer: 1 << 26 }));
await call('Runtime.enable');

const state = () => js(`JSON.stringify({ permission: app.map._permission, small: window.mode.isSmallScreenDevice(), tablet: window.mode.isTablet(), desktop: window.mode.isDesktop(), touch: window.touch.currentlyUsingTouchscreen(), size: [innerWidth, innerHeight],
  cursor: app.file.textCursor.visible, selection: typeof TextSelections === 'undefined' ? null : TextSelections.isActive(), canvas: (r => [r.x, r.y, r.width, r.height])(document.getElementById('document-canvas').getBoundingClientRect()) })`);
// A single tap in the empty bottom of the page clears a selection.
const clear = async () => { const c = JSON.parse(await state()).canvas; await tap(c[0] + c[2] / 2, c[1] + c[3] - 60); await wait(1500); };
let loaded = false;
for (let n = 0; n < 60 && !loaded; n++) { loaded = await js(`!!(window.app && app.map && app.map._docLoaded && app.activeDocument)`) === true; if (!loaded) await wait(1000); }
await wait(12000); shot('open'); say(loaded, 'the document appears');
if (!loaded) { console.log('page', await js(`JSON.stringify({ ua: navigator.userAgent, body: document.body?.innerText?.slice(0, 200) })`), errors.slice(0, 5)); process.exit(1); }
console.log('state', await state());
const edit = await js(`(e => { if (!e) return null; const r = e.getBoundingClientRect(); return r.width ? [r.x + r.width / 2, r.y + r.height / 2] : null; })(document.getElementById('mobile-edit-button'))`);
if (Array.isArray(edit)) { console.log('pencil at', edit); await tap(...edit); for (let n = 0; n < 30 && await js(`app.map._permission`) !== 'edit'; n++) await wait(1000); await wait(4000); shot('editing'); }
console.log('state', await state());
if (kind !== 'docx') { ws.close(); process.exit(failed ? 1 : 0); }

// The brand script of the next build, tried in this one.
import { readFileSync } from 'node:fs';
const here = new URL('.', import.meta.url).pathname; await js(readFileSync(here + 'branding.js', 'utf8') + ';0'); await js(`document.head.append(Object.assign(document.createElement('style'), { textContent: ${JSON.stringify(readFileSync(here + 'branding.css', 'utf8'))} })); 0`); await wait(6000); shot('fit'); console.log('zoom', await js('app.map.getZoom()'), await js('JSON.stringify([app.activeDocument.fileSize.pX, app.activeDocument.activeLayout.frameSize.pX, app.activeDocument.activeLayout.scrollProperties.viewX, typeof app.activeDocument.activeLayout.scroll])'), errors.slice(0, 3));
// A word near the start of the text: put the cursor there with a tap, then read where the editor drew it.
const box = JSON.parse(await state()).canvas;
await tap(box[0] + box[2] / 2, box[1] + 90); await wait(1500);
await js(`app.map._docLayer._postKeyboardEvent('input', 0, 1028 | 0x2000); app.map._docLayer._postKeyboardEvent('up', 0, 1028 | 0x2000)`); await wait(1500);
const spot = JSON.parse(await js(`(() => { const p = app.sectionContainer.getSectionWithName(app.CSections.MouseControl.name).getCursorCanvasPosition(); return JSON.stringify(p); })()`) ?? 'null');
console.log('cursor', spot); shot('cursor');
const x = box[0] + Math.min(box[2] - 20, Math.max(20, (spot?.x ?? box[2] / 2) + 18)), y = box[1] + (spot?.y ?? 90) - 8;
await js(`window.modocsSeen = []; for (const n of ['touchstart', 'touchend', 'click', 'dblclick', 'contextmenu']) document.addEventListener(n, e => modocsSeen.push(n + '@' + Math.round(e.timeStamp)), true)`);
const place = q => js(`(e => { const r = e?.getBoundingClientRect(); return r?.width ? [r.x + r.width / 2, r.y + r.height / 2] : null; })(document.querySelector('${q}'))`);
const selected = () => js(`TextSelections.isActive()`);

for (const [name, gesture] of [
  ['bar', async () => { await tap(x, y, 900); await wait(1500); const b = await place('#modocs-bar button:nth-child(4)'); say(b, 'the bar appears beside the selection'); shot('bar'); if (b) { await tap(...b); await wait(1500); console.log('bold', await js(`app.map['stateChangeHandler'].getItemValue('.uno:Bold')`)); shot('bold'); } }],
  ['quick-double-tap', async () => { await tap(x, y); await wait(90); await tap(x, y); }],
  ['relaxed-double-tap', async () => { await tap(x, y, 80); await wait(220); await tap(x, y, 80); }],
  ['long-press', async () => { await tap(x, y, 900); }],
]) {
  await clear(); const before = await selected(); await js(`modocsSeen.length = 0`); await gesture(); await wait(2500);
  const after = await selected(); shot(name); say(before === false && after === true, `${name} selects a word (before ${before}, after ${after})`); console.log('events', await js(`modocsSeen.join(' ')`));
}
// Dragging: the end of a selection, then the picture.
const drag = async (a, b, steps = 14) => { await touch('touchStart', ...a); await wait(120); for (let i = 1; i <= steps; i++) { await touch('touchMove', a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps); await wait(30); } };
const width = () => js(`(a => { const s = TextSelections.getStartRectangle(), e = TextSelections.getEndRectangle(); return [s?.x1, s?.y1, e?.x1, e?.y1]; })()`);
await clear(); await tap(x, y, 900); await wait(2000); const end = await place('.text-selection-handle-end'), was = await width(); console.log('handle', end, was);
if (end) { await drag(end, [end[0] + 110, end[1] - 4]); shot('handle-moving'); console.log('while moving', await width()); await touch('touchEnd'); await wait(2000); const now = await width(); shot('handle-moved'); say(String(was) !== String(now), `pulling the end handle selects more (${was} -> ${now})`); }
await clear(); const c = JSON.parse(await state()).canvas, picture = [c[0] + 160, c[1] + 270]; await tap(...picture); await wait(2500); shot('picture');
const frame = () => js(`(r => r ? [Math.round(r.pX1), Math.round(r.pY1), Math.round(r.pWidth)] : null)(app.definitions.graphicSelection.rectangle)`); const first = await frame(); console.log('picture at', first);
if (first) { await drag(picture, [picture[0] + 70, picture[1] + 60]); shot('picture-moving'); await touch('touchEnd'); await wait(2500); const then = await frame(); shot('picture-moved'); say(then && String(then) !== String(first), `a picture moves with the finger (${first} -> ${then})`); }
if (errors.length) console.log('page errors', errors.slice(0, 5));
ws.close(); process.exit(failed ? 1 : 0);
