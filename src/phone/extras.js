// Mo Scan with the camera, Mo Vault, Mo Smart Compare and Mo Time Machine.
import { sortable } from './drag.js';
import * as engine from './engine.js';
import { host } from './host.js';
import { choose, chooseFolder, field, finish, fits, look } from './tools.js';
import { ask, badge, busy, el, extension, fileBadge, go, head, icon, keep, kept, num, own, round, sheet, show, size, t, toast, told, write } from './ui.js';

const guard = f => async (...a) => { try { return await f(...a); } catch (e) { if (e.message !== 'stopped') { if (!e.told) console.error(e); toast(told(e)); } } };
const pictures = ['.png', '.jpg', '.jpeg', '.webp'];
const flip = (label, on, set) => { const b = el('button.switch', { role: 'switch', 'aria-checked': String(on), onclick: () => { on = !on; b.setAttribute('aria-checked', on); set(on); } }, el('span', {}, label), el('i')); return el('div.field', {}, b); };

// Pages from the camera become one PDF whose text can be searched.
export function scan() {
  const shots = []; let clean = true, read = true;
  const grid = el('div.pages', { style: 'margin-bottom:14px' }), go_ = el('button.main', { 'data-action': 'run', onclick: guard(make) }, icon('check'), t('اعمل PDF', 'Make a PDF')), more = el('div');
  const add = files => { for (const file of files) { const tile = el('div.page', { 'data-drag': true, tabindex: '0' }, el('div.wait'), el('button', { style: 'padding:8px;color:var(--danger)', onclick: () => { shots.splice(shots.indexOf(shot), 1); tile.remove(); draw(); } }, t('شيل', 'Remove'))), shot = { file, tile }; shots.push(shot); grid.append(tile);
    file.bytes().then(b => { tile.firstChild.replaceWith(el('img', { src: URL.createObjectURL(new Blob([b])), alt: '' })); }); } draw(); };
  const draw = () => { more.hidden = go_.hidden = !shots.length; };
  sortable(grid, (from, to) => { shots.splice(to, 0, ...shots.splice(from, 1)); });
  more.append(el('p.hint', { style: 'margin:0 4px 10px' }, t('دوس مطوّل على صفحة واسحبها لترتيبها.', 'Hold a page and drag it to reorder.')), flip(t('اقطع الورقة واعدلها ونضفها', 'Crop, straighten and clean'), clean, v => { clean = v; }), flip(t('خلي الكلام قابل للبحث والنسخ', 'Make the text searchable'), read, v => { read = v; }));
  show([head(t('صوّر مستند', 'Scan a document')), el('div.trio', { style: 'grid-template-columns:1fr 1fr;margin:0 0 16px' }, el('button.card', { 'data-action': 'camera', onclick: guard(async () => add(await host.camera())) }, badge('scan', 'sheet'), t('افتح الكاميرا', 'Open the camera')), el('button.card', { 'data-action': 'pick', onclick: guard(async () => add(await choose({ accept: pictures, many: true }))) }, badge('picture', 'picture'), t('من الصور', 'From pictures'))), grid, more, el('div.go', {}, go_)]); draw();

  async function make() {
    const files = await busy(t('تجهيز المستند', 'Making the document'), async () => {
      let pages = []; for (const { file } of shots) pages.push(await engine.put(file));
      const all = records => { const bad = records.find(r => !r.ok); if (bad) throw Object.assign(new Error(t(bad.ar, bad.en)), { told: true }); return records.flatMap(r => r.files.map(f => f.path)); };
      if (clean) pages = all(await engine.run('scan.clean', pages, { format: 'jpg' }));
      if (read) { pages = all(await engine.run('scan.searchable', pages, { clean: false })); if (pages.length > 1) pages = all(await engine.run('pdf.merge', pages, {})); }
      else pages = all(await engine.run('pdf.images_to_pdf', pages, {}));
      const bytes = await engine.read(pages[0]), name = `${t('مسح', 'Scan')} ${new Date().toLocaleDateString('en-CA')}.pdf`;
      return [{ name, ...await host.save(name, bytes), size: bytes.length }];
    }, engine);
    finish({ title: t('المستند جاهز', 'The document is ready'), saved: files });
  }
}

// Two files side by side: what was removed, what was added, and pages that look different.
export function compare() {
  const files = [null, null], slots = [0, 1].map(i => { const b = el('button.pick', { 'data-slot': i, style: 'margin-bottom:12px;padding:20px', onclick: guard(async () => { const [f] = await choose({ accept: ['.pdf', '.docx', '.xlsx', '.pptx', '.txt', '.md', '.csv'] }); if (!f) return; files[i] = f; b.replaceChildren(fileBadge(f.name), el('span', { dir: 'auto' }, f.name)); run.disabled = !files.every(Boolean); }) }, icon('file'), i ? t('الملف الجديد', 'The newer file') : t('الملف القديم', 'The older file')); return b; });
  const run = el('button.main', { 'data-action': 'run', disabled: true, onclick: guard(async () => {
    if (extension(files[0].name) !== extension(files[1].name)) return toast(t('اختار ملفين من نفس النوع.', 'Choose two files of the same type.'));
    const got = await busy(t('مقارنة الملفين', 'Comparing'), async () => { const [first, second] = [await engine.put(files[0]), await engine.put(files[1])]; const r = await engine.api('compare.run', { first, second }); for (const p of r.pages) if (p.picture) p.url = await engine.picture(p.picture); return r; }, engine);
    show([head(t('نتيجة المقارنة', 'Comparison')), el('div.report', { 'data-result': 'compare' }, el('b', {}, got.same ? t('الملفين متطابقين في النص والشكل.', 'The two files match in text and look.') : t(`${num(got.added)} كلمة اتزودت، ${num(got.removed)} كلمة اتشالت.`, `${num(got.added)} words added, ${num(got.removed)} removed.`))),
      ...got.changes.slice(0, 400).map(c => el('div.report', { dir: 'auto', style: 'white-space:pre-wrap' }, c.pieces.map(([k, text]) => k === 'same' ? text : el(k === 'add' ? 'ins' : 'del', {}, text)))),
      ...got.pages.map(p => el('div.report', {}, el('b', {}, p.only ? t(`صفحة ${num(p.page)} موجودة في ملف واحد فقط`, `Page ${num(p.page)} is in one file only`) : t(`صفحة ${num(p.page)} شكلها مختلف`, `Page ${num(p.page)} looks different`)), p.url && el('img', { src: p.url, alt: '', style: 'width:100%;border-radius:8px;margin-top:8px' }))), el('div.go', {}, el('button.main', { onclick: () => go('#home') }, t('الرئيسية', 'Home')))]);
  }) }, icon('check'), t('قارن', 'Compare'));
  show([head(t('قارن ملفين', 'Compare two files')), el('p.hint', { style: 'margin:-6px 4px 14px' }, t('وورد، إكسل، باوربوينت، PDF أو نص.', 'Word, Excel, PowerPoint, PDF or text.')), slots, el('div.go', {}, run)]);
}

// Several tools in a row over many files. The steps are ordered by dragging and can be kept for next time.
export function chain({ tools }) {
  const by = Object.fromEntries(tools.map(x => [x.key, x])), able = tools.filter(x => x.mode !== 'report' && x.inputs.length && x.key !== 'convert.office'), files = [], steps = []; let saved = [];
  try { saved = JSON.parse(kept('recipes') ?? '[]'); } catch { }
  const list = el('div'), picked = el('p.hint', { style: 'margin:0 4px 12px' }), run = el('button.main', { 'data-action': 'run', onclick: guard(go_) }, icon('check'), t('شغّل الخطوات', 'Run the steps'));
  const add = (key, params = {}) => { if (!by[key]) return toast(t('خطوة غير متاحة على الموبايل.', 'A step is not available on the phone.')); steps.push({ tool: by[key], params }); draw(); };
  const edit = step => sheet(own(step.tool), done => [...step.tool.params.map(q => field(q, step.params, files)), el('div.go', {}, el('button.main', { onclick: () => done(true) }, t('تمام', 'OK')))]);
  const draw = () => {
    list.replaceChildren(...steps.map(step => el('div.row', { 'data-drag': true, tabindex: '0', 'data-step': step.tool.key }, look(step.tool), el('button.grow', { onclick: () => step.tool.params.length && edit(step) }, el('b', {}, own(step.tool)), step.tool.params.length > 0 && el('small', {}, t('المس لتغيير الاختيارات', 'Tap to change its options'))), el('button.round', { 'aria-label': t('شيل', 'Remove'), onclick: () => { steps.splice(steps.indexOf(step), 1); draw(); } }, icon('close')), steps.length > 1 && el('span.grip', { 'aria-hidden': 'true' }, icon('grip')))));
    picked.textContent = files.length ? t(`${num(files.length)} ملف: ${files.slice(0, 3).map(f => f.name).join('، ')}`, `${num(files.length)} files: ${files.slice(0, 3).map(f => f.name).join(', ')}`) : ''; run.disabled = !(files.length && steps.length); save.hidden = !steps.length;
  };
  sortable(list, (from, to) => { steps.splice(to, 0, ...steps.splice(from, 1)); });
  const sentence = el('input', { placeholder: t('ادمج الملفات ثم اضغطها ثم أضف علامة مائية', 'merge then compress then add a watermark'), 'aria-label': t('اكتب المطلوب', 'Say what you want'), 'data-field': 'sentence' });
  const read = guard(async () => { const got = await engine.api('auto.understand', { text: sentence.value, kinds: files.map(f => '.' + extension(f.name)) }); steps.length = 0; for (const s of got.steps) add(s.op, s.params ?? {}); draw(); if (got.unknown.length) toast(t(`ما فهمتش: ${got.unknown.join('، ')}`, `Not understood: ${got.unknown.join(', ')}`)); });
  const save = el('button.main.plain', { style: 'width:100%;margin-top:6px', onclick: guard(async () => { const name = await write(t('اسم الخطوات', 'Name these steps')); if (name?.trim()) { saved = [{ name: name.trim(), steps: steps.map(s => ({ op: s.tool.key, params: Object.fromEntries(Object.entries(s.params).filter(([k, v]) => typeof v !== 'object' && !s.tool.params.some(q => q.name === k && q.type === 'password'))) })) }, ...saved.filter(r => r.name !== name.trim())].slice(0, 20); keep('recipes', JSON.stringify(saved)); chain({ tools }); } }) }, icon('save'), t('احفظ الخطوات دي', 'Keep these steps'));
  show([head(t('خطوات متتالية', 'Steps in a row')), el('button.main.plain', { 'data-action': 'pick', style: 'width:100%;margin-bottom:8px', onclick: guard(async () => { files.push(...await choose({ accept: ['*'], many: true })); draw(); }) }, icon('folder'), t('اختار الملفات', 'Choose files')), el('button.main.plain', { 'data-action': 'folder', style: 'width:100%;margin-bottom:8px', onclick: guard(async () => { const folder = await chooseFolder(); if (folder) { files.push(...folder.files); draw(); } }) }, icon('folder'), t('أو مجلد كامل', 'Or a whole folder')), picked,
    el('div.field', {}, el('span.label', {}, t('اكتب المطلوب بالكلام', 'Say what you want')), sentence, el('button.main.plain', { 'data-action': 'read', style: 'width:100%;margin-top:8px', onclick: read }, t('اعمل الخطوات', 'Make the steps'))),
    saved.length > 0 && el('div.field', {}, el('span.label', {}, t('خطوات محفوظة', 'Kept steps')), el('div.chips', {}, saved.map(r => el('button', { onclick: () => { steps.length = 0; r.steps.forEach(s => add(s.op, { ...s.params })); } }, r.name)))),
    el('h2', {}, t('الخطوات', 'Steps')), list, el('button.main.plain', { 'data-action': 'add', style: 'width:100%', onclick: guard(async () => { const tool = await sheet(t('زود خطوة', 'Add a step'), done => el('div.tools', {}, able.map(x => el('button.card', { onclick: () => done(x) }, look(x), el('span', {}, own(x)))))); if (tool) { add(tool.key); if (tool.params.length) await edit(steps.at(-1)); } }) }, icon('plus'), t('زود خطوة', 'Add a step')), save, el('div.go', {}, run)]); draw();

  async function go_() {
    const made = await busy(t('تشغيل الخطوات', 'Running the steps'), async () => {
      let now = [];
      for (const file of files) {
        if (steps[0].tool.key === 'convert.office_pdf') { const pdf = await host.convert(file.uri, 'pdf', file.name.replace(/\.[^.]+$/, '') + '.pdf'); now.push({ name: pdf.name, path: await engine.put(pdf) }); } else now.push({ name: file.name, path: await engine.put(file) });
      }
      for (const [n, step] of steps.entries()) {
        if (step.tool.key === 'convert.office_pdf') { if (n) throw Object.assign(new Error(t('خلي تحويل أوفيس أول خطوة.', 'Put the Office conversion first.')), { told: true }); continue; }
        const fit = now.filter(f => fits(step.tool, f.name)), rest = now.filter(f => !fits(step.tool, f.name)), params = { ...step.params };
        if (!fit.length) throw Object.assign(new Error(t(`خطوة «${own(step.tool)}» لا تقبل الملفات اللي وصلت لها.`, `The step “${own(step.tool)}” does not take the files that reach it.`)), { told: true });
        for (const q of step.tool.params) { if (q.type === 'file' && params[q.name]) params[q.name] = await engine.put(params[q.name]); if (q.name === 'repeat') params.repeat = params.password; }
        const records = await engine.run(step.tool.key, fit.map(f => f.path), params), bad = records.find(r => !r.ok); if (bad) throw Object.assign(new Error(own(bad)), { told: true });
        now = [...records.flatMap(r => r.files), ...rest];
      }
      const out = []; for (const f of now) { const bytes = await engine.read(f.path), name = steps.slice(0, -1).reduce((s, x) => s.replace(` - ${x.tool.suffix}`, ''), f.name); out.push({ name, ...await host.save(name, bytes), size: bytes.length }); }
      return out;
    }, engine);
    finish({ title: t('تم', 'Done'), saved: made });
  }
}

// The vault. Its key lives only in the running tools and is forgotten when the screen is left.
let shutting; const locked = () => engine.api('vault.lock', {}).catch(() => { });
document.addEventListener('visibilitychange', () => { clearTimeout(shutting); if (document.hidden) shutting = setTimeout(() => { if (document.querySelector('[data-vault=open]')) { locked(); go('#vault'); } }, 60000); });
const secret = (label, key) => el('input', { type: 'password', autocomplete: 'off', placeholder: label, 'aria-label': label, 'data-secret': key });

export async function vault() {
  const state = await busy(t('الخزنة', 'Vault'), () => engine.api('vault.state', {}), engine);
  if (state.open) return inside(await engine.api('vault.list', {}));
  const lock = el('div.done', { style: 'color:var(--soft)' }, icon('lock')), title = t('الخزنة', 'Vault');
  if (!state.exists) {
    const one = secret(t('كلمة سر من ٨ أحرف أو أكثر', 'A password of 8 or more characters'), 'one'), two = secret(t('اكتبها تاني', 'Write it again'), 'two');
    return show([head(title), lock, el('p.report', {}, t('ملفاتك هنا بتتقفل بتشفير قوي وبكلمة سر تعرفها أنت بس. محدش يقدر يفتحها من غيرها، ولا إحنا.', 'Files here are locked with strong encryption and a password only you know. Nobody can open them without it, and neither can we.')), el('div.field', {}, one, el('div', { style: 'height:10px' }), two),
      el('div.go', {}, el('button.main', { 'data-action': 'create', onclick: guard(async () => {
        if (one.value !== two.value) return toast(t('كلمتين السر مش زي بعض.', 'The passwords do not match.'));
        const { recovery } = await busy(t('إنشاء الخزنة', 'Creating the vault'), () => engine.api('vault.create', { password: one.value }), engine);
        await sheet(t('احتفظ بمفتاح الاسترداد', 'Keep the recovery key'), done => [el('p', { style: 'margin:0 4px 12px' }, t('ده الطريق الوحيد لو نسيت كلمة السر. اكتبه في ورقة واحفظه بعيد عن الموبايل.', 'This is the only way in if you forget the password. Write it down and keep it away from the phone.')), el('p.report', { 'data-recovery': '1', dir: 'ltr', style: 'font:600 18px/1.8 monospace;text-align:center' }, recovery), el('div.go', {}, el('button.main', { onclick: () => done(true) }, t('كتبته عندي', 'I wrote it down')))], { fixed: true });
        inside(await engine.api('vault.list', {}));
      }) }, t('أنشئ الخزنة', 'Create the vault')))], null);
  }
  const word = secret(t('كلمة السر', 'Password'), 'one'), open = guard(async args => inside(await busy(t('فتح الخزنة', 'Opening the vault'), () => engine.api('vault.unlock', args), engine)));
  word.addEventListener('keydown', e => e.key === 'Enter' && open({ password: word.value }));
  show([head(title), lock, el('div.field', {}, word), el('button.main.plain', { style: 'width:100%', onclick: async () => { const code = await write(t('مفتاح الاسترداد', 'Recovery key')); if (code) open({ recovery: code }); } }, t('نسيت كلمة السر', 'I forgot the password')), el('div.go', {}, el('button.main', { 'data-action': 'unlock', onclick: () => open({ password: word.value }) }, icon('lock'), t('افتح', 'Open')))]);
}

function inside({ items }) {
  const again = guard(async () => inside(await engine.api('vault.list', {})));
  const out = async item => { const { path } = await engine.api('vault.open', { id: item.id }), bytes = await engine.read(path); engine.forget(path); return { name: item.name, size: bytes.length, uri: '', bytes: async () => bytes.slice() }; };
  const menu = item => sheet(item.name, done => [['eye', t('افتح', 'Open'), async () => { const f = await out(item); extension(item.name) === 'pdf' ? document.dispatchEvent(new CustomEvent('open-result', { detail: f })) : toast(t('استخرج نسخة لفتح هذا النوع.', 'Take out a copy to open this type.')); }], ['save', t('استخرج نسخة للتنزيلات', 'Take out a copy to Downloads'), async () => { const f = await out(item); await host.save(f.name, await f.bytes()); toast(t('اتحفظت نسخة غير مقفولة في التنزيلات.', 'An unlocked copy was saved in Downloads.')); }],
    ['trash', t('احذف من الخزنة', 'Delete from the vault'), async () => { if (await ask(item.name, t('هيتحذف نهائيًا.', 'It is deleted for good.'), t('احذف', 'Delete'), true)) { await engine.api('vault.remove', { id: item.id }); again(); } }]].map(([i, l, f]) => el('button.row', { onclick: () => { done(); guard(f)(); } }, icon(i), el('b', {}, l))));
  show([head(t('الخزنة', 'Vault'), round('lock', t('اقفل', 'Lock'), async () => { await locked(); go('#vault'); })), el('div', { 'data-vault': 'open' }), el('button.pick', { 'data-action': 'pick', style: 'margin-bottom:14px;padding:20px', onclick: guard(async () => {
    const files = await choose({ accept: ['*'], many: true }); if (!files.length) return;
    const list = await busy(t('قفل الملفات', 'Locking files'), async () => { const paths = []; for (const f of files) paths.push(await engine.put(f)); const r = await engine.api('vault.add', { files: paths }); paths.forEach(p => engine.forget(p)); return r; }, engine);
    inside(list); toast(t('اتقفلت نسخة في الخزنة. الأصل لسه في مكانه، امسحه بنفسك لو مش محتاجه.', 'A locked copy is in the vault. The original is still in its place; delete it yourself if you do not need it.'));
  }) }, icon('plus'), t('زود ملفات', 'Add files')), ...(items.length ? items.map(i => el('div.row', {}, fileBadge(i.name), el('button.grow', { onclick: () => menu(i) }, el('b', {}, i.name), el('small', {}, size(i.size))), round('more', t('خيارات', 'Options'), () => menu(i)))) : [el('p.empty', {}, t('الخزنة فاضية.', 'The vault is empty.'))]),
    el('p.hint', { style: 'text-align:center' }, t('الخزنة محفوظة على الموبايل ده فقط. لو مسحت التطبيق هتضيع معاه.', 'The vault is on this phone only. Deleting the application deletes it.'))], locked);
}

// Earlier versions: a sealed copy is kept each time a document is opened here, and when you come back from editing it.
let last;
const shelf = async uri => '/docs/' + [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(uri)))].slice(0, 12).map(b => b.toString(16).padStart(2, '0')).join('');
export async function remember(file) {
  last = file; if (!file.uri || file.size > 50 * 1048576) return;
  const path = `${await shelf(file.uri)}/${file.name}`; await engine.putAt(path, await file.bytes()); await engine.api('versions.add', { path }); engine.forget(path);
}
export const returned = () => { const file = last; last = null; if (file) remember(file).then(() => { last = null; }).catch(() => { }); };
export const versions = guard(async file => {
  const path = `${await shelf(file.uri)}/${file.name}`, { items } = await busy(t('النسخ السابقة', 'Earlier versions'), () => engine.api('versions.list', { path }), engine);
  if (!items.length) return toast(t('لسه مفيش نسخ سابقة للملف ده.', 'There are no earlier versions of this file yet.'));
  const pick = await sheet(t('النسخ السابقة', 'Earlier versions'), done => items.map(i => el('button.row', { 'data-version': i.id, onclick: () => done(i) }, icon('undo'), el('span.grow', {}, el('b', {}, new Date(i.time * 1000).toLocaleString(t('ar-EG', 'en'))), el('small', {}, size(i.size))), icon('save'))));
  if (!pick) return; const stem = file.name.replace(/\.[^.]+$/, ''), name = `${stem} - ${new Date(pick.time * 1000).toLocaleString('sv').replace(/[:]/g, '.')}.${extension(file.name)}`, target = `/work/session/${pick.id}.${extension(file.name)}`;
  const { path: made } = await engine.api('versions.restore', { path, id: pick.id, target }), bytes = await engine.read(made); engine.forget(made); const done = await host.save(name, bytes);
  finish({ title: t('رجعت النسخة في ملف جديد', 'The version is back as a new file'), saved: [{ name, ...done, size: bytes.length }] });
});
