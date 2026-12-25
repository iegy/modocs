// Uses the MoDocs home screen and tools on the emulator with real touches.
// Usage: node home.mjs ADB PACKAGE EVIDENCE   (a PDF was just opened with the application)
import { execFileSync } from 'node:child_process';
import { readFileSync, writeFileSync, appendFileSync } from 'node:fs';
const [adb, pack, evidence] = process.argv.slice(2);
const run = (...a) => execFileSync(adb, a, { timeout: 30000 }).toString(), wait = ms => new Promise(done => setTimeout(done, ms));
let failed = false;
const say = (good, what) => { const line = `${good ? 'ok' : 'FAIL'}  phone: ${what}`; console.log(line); appendFileSync(`${evidence}/result.txt`, line + '\n'); failed ||= !good; };
let page;
for (let n = 0; n < 40 && !page; n++) {
  // A closed application can leave its name in the list for a while, so ask each one.
  for (const [, socket] of run('shell', 'cat', '/proc/net/unix').matchAll(/@(webview_devtools_remote_\d+)/g)) {
    try { run('forward', 'tcp:9334', `localabstract:${socket}`); page = (await (await fetch('http://127.0.0.1:9334/json', { signal: AbortSignal.timeout(5000) })).json()).find(p => p.url.includes('/assets/phone/')); } catch { }
    if (page) break;
  }
  if (!page) await wait(1500);
}
const shot = name => writeFileSync(`${evidence}/phone-${name}.png`, execFileSync(adb, ['exec-out', 'screencap', '-p'], { maxBuffer: 1 << 26 }));
if (!page) { shot('nothing'); say(false, 'the home page is reachable'); process.exit(1); }
// The first connection can break while the page is still starting.
let ws;
for (let n = 0; n < 20; n++) {
  ws = new WebSocket(page.webSocketDebuggerUrl);
  if (await new Promise(done => { ws.onopen = () => done(true); ws.onerror = ws.onclose = () => done(false); setTimeout(() => done(false), 8000); })) break;
  await wait(1500); try { page = (await (await fetch('http://127.0.0.1:9334/json', { signal: AbortSignal.timeout(5000) })).json()).find(p => p.url.includes('/assets/phone/')) ?? page; } catch { }
}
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
// The tools themselves, inside this phone's browser engine: one of each family, and the vault's private storage.
const tools = await js(`(async () => {
  const E = await import('./engine.js'), out = [], pdf = () => fetch('/file/0').then(async r => { const b = new Uint8Array(await r.arrayBuffer()); return E.put({ name: 'ملف.pdf', bytes: async () => b }); });
  const go = async (name, f) => { const t = Date.now(); try { const v = await f(); out.push([true, name, Date.now() - t, String(v ?? '').slice(0, 80)]); } catch (e) { out.push([false, name, Date.now() - t, String(e.message).slice(0, 300)]); } };
  const run = (tool, params, input) => go(tool, async () => { const r = await E.run(tool, [input ?? await pdf()], params ?? {}); if (!r[0].ok) throw new Error(r[0].en); return r[0].files.map(f => f.size); });
  for (const [tool, params] of [['pdf.split'], ['pdf.compress'], ['pdf.to_text'], ['pdf.watermark', { text: 'MoDocs نسخة' }], ['pdf.number'], ['protect.redact', { terms: 'السطر' }], ['protect.lock', { password: 'abc12345', repeat: 'abc12345' }], ['protect.clean'], ['convert.pdf_word'], ['convert.pdf_excel'], ['convert.to_tmo'], ['file.rescue'], ['archive.create', { format: '7z', password: 'سر 12' }]]) await run(tool, params);
  await go('scan.text', async () => { const r = await E.run('pdf.to_images', [await pdf()], { pages: '1' }), t = await E.run('scan.text', [r[0].files[0].path], {}); if (!t[0].ok) throw new Error(t[0].en); return new TextDecoder().decode(await E.read(t[0].files[0].path)); });
  await go('vault', async () => { const s = await E.api('vault.state', {}); if (!s.exists) await E.api('vault.create', { password: 'كلمة سرية 1' }); else await E.api('vault.unlock', { password: 'كلمة سرية 1' }); const r = await E.api('vault.add', { files: [await pdf()] }); await E.api('vault.lock', {}); return r.items.length; });
  await go('compare', async () => { const r = await E.api('compare.run', { first: await pdf(), second: await pdf() }); if (!r.same) throw new Error('the same file differs from itself'); });
  await go('sentence', async () => { const r = await E.api('auto.understand', { text: 'أضف علامة مائية ثم ادمجها', kinds: ['.pdf'] }); if (r.steps.length !== 2) throw new Error(JSON.stringify(r)); });
  await go('versions', async () => { const path = '/docs/test/ملف.pdf'; await E.putAt(path, new TextEncoder().encode('%PDF-1.4 نسخة')); await E.api('versions.add', { path }); const r = await E.api('versions.list', { path }); if (!r.items.length) throw new Error('none'); });
  return JSON.stringify(out); })()`);
try { for (const [good, name, time, note] of JSON.parse(tools)) say(good, `${name} in ${time} ms ${good ? '' : note}`); } catch { say(false, 'the tools run: ' + tools); }
// Mo Drop: the phone opens a room. The guest is this computer: the emulator leads one of its ports to the phone's own network address.
await js(`location.hash = '#home'`); await wait(800); await tap('[data-go=drop]'); await middle('[data-action=start]');
await js(`[...document.querySelectorAll('.chips button')].find(b => b.textContent === '10.0.2.15')?.click()`); await tap('[data-action=start]'); const code = await middle('[data-code]'); await wait(800); shot('drop'); say(code, 'a Mo Drop room opens');
if (code) {
  const [url, pin] = JSON.parse(await js(`JSON.stringify([document.querySelector('[data-url]').dataset.url, document.querySelector('[data-pin]').dataset.pin])`)), port = new URL(url).port; let cookie = '';
  console.log(url, run('emu', 'redir', 'add', `tcp:9555:${port}`).trim());
  const { request } = await import('node:https'), { createHash } = await import('node:crypto'), sha = x => createHash('sha256').update(x).digest('hex');
  const guest = (method, path, body, headers = {}) => new Promise(done => { const r = request({ host: '127.0.0.1', port: 9555, method, path, rejectUnauthorized: false, agent: false, timeout: 20000, headers: { Host: new URL(url).host, Cookie: cookie, ...(body ? { 'Content-Length': Buffer.byteLength(body) } : {}), ...headers } }, a => { const parts = []; a.on('data', d => parts.push(d)); a.on('end', () => { cookie = a.headers['set-cookie']?.[0].split(';')[0] ?? cookie; done([a.statusCode, Buffer.concat(parts).toString()]); }); }); r.on('timeout', () => r.destroy()); r.on('error', e => done([0, e.message])); r.end(body); });
  const page = await guest('GET', '/'); say(page[0] === 200 && page[1].includes('drop.js'), `the guest's page loads (${page[0]} ${page[0] ? '' : page[1]})`);
  say((await guest('GET', '/state'))[0] === 401, 'a stranger sees nothing'); say((await guest('POST', '/pair', JSON.stringify({ proof: pin })))[0] === 200, 'the number lets a guest ask');
  say((await guest('GET', '/state'))[0] === 403, 'the guest waits for the person'); await tap('[data-action=allow]'); await wait(1500); say((await guest('GET', '/state'))[0] === 200, 'the guest is let in');
  const sent = 'Mo Drop على أندرويد', begun = JSON.parse((await guest('POST', '/begin', JSON.stringify({ name: 'from-guest.txt', size: Buffer.byteLength(sent) })))[1]), put = await guest('PUT', `/up/${begun.id}?offset=0`, sent, { 'X-SHA256': sha(sent) });
  say(put[1].includes(sha(sent)), 'a file arrives and matches'); await middle('[data-received]'); shot('drop-live'); say(run('shell', "cat '/sdcard/Download/MoDocs/Mo Drop/from-guest.txt'") === sent, 'it is in Downloads');
  await tap('[data-action=stop]'); await js(`document.querySelector('.sheet .main:last-child').click()`); await wait(1500); say((await guest('GET', '/'))[0] === 0, 'the room is closed'); run('emu', 'redir', 'del', 'tcp:9555');
}
// TMO Studio: a document is written, laid out and saved.
await js(`location.hash = '#studio'`); const inside = `document.querySelector('[data-studio]').contentWindow`; let ready = false;
for (let i = 0; i < 40 && !(ready = await js(`!!${inside}?.document.getElementById('wys')?.isContentEditable && ${inside}.document.readyState === 'complete'`) === true); i++) await wait(500);
await wait(2500); await js(`(() => { const d = ${inside}.document, box = d.getElementById('wys'); box.focus(); d.execCommand('selectAll'); d.execCommand('insertText', false, 'مستند من المحاكي'); d.getElementById('modePreview').click(); })()`);
await wait(3500); shot('studio'); await js(`${inside}.document.getElementById('saveBtn').click()`); await wait(3000);
const studio = run('shell', 'ls -la /sdcard/Download/MoDocs').split('\n').filter(l => /\.tmo$/.test(l.trim())); console.log(studio.join(' ')); say(ready && studio.length > 0, 'TMO Studio writes and saves a document');
// Word to PDF: the application leaves this page for its document engine and comes back with the file.
const word = readFileSync(new URL('../../tests/fixtures/windows-engine/writer.docx', import.meta.url)).toString('base64');
const converted = await js(`(async () => { const { host } = await import('./host.js'); const file = await host.save('كلمة.docx', Uint8Array.from(atob('${word}'), c => c.charCodeAt(0))); const made = await host.convert(file.uri, 'pdf', 'محضر.pdf'); const b = await made.bytes(); return made.name + ' ' + b.length + ' ' + String.fromCharCode(...b.slice(0, 5)); })()`);
say(/%PDF-/.test(converted), `a Word file becomes a PDF (${converted})`); shot('converted');
const lost = await js(`(async () => { const { host } = await import('./host.js'); try { await host.convert('content://media/external/file/999999', 'pdf', 'x.pdf'); return 'converted'; } catch (e) { return 'told ' + e.message; } })()`);
say(/^told/.test(lost), `a file out of reach is a message, not a crash (${lost})`);
if (problems.length) console.log('problems', problems.slice(0, 8));
ws.close(); process.exit(failed ? 1 : 0);
