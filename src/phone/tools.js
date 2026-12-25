// Every tool screen is made from the description the tool gives of itself, so a phone and a computer offer the same choices.
import { sortable } from './drag.js';
import * as engine from './engine.js';
import { host } from './host.js';
import { badge, busy, el, extension, fileBadge, go, head, icon, keep, kept, num, own, round, sheet, show, size, t, toast, told } from './ui.js';

const looks = {
  'pdf.merge': 'join', 'pdf.split': 'split', 'pdf.extract': 'tools', 'pdf.delete': 'trash', 'pdf.rotate': 'turn', 'pdf.images_to_pdf': 'picture', 'pdf.to_images': 'picture', 'pdf.to_text': 'text', 'pdf.extract_images': 'picture', 'pdf.compress': 'shrink',
  'pdf.watermark': 'drop', 'pdf.number': 'number', 'pdf.insert': 'blank', 'convert.encoding': 'text', 'convert.office_pdf': 'pdf', 'convert.pdf_word': 'doc', 'convert.pdf_excel': 'sheet', 'image.convert': 'convert', 'image.resize': 'shrink', 'image.compress': 'shrink', 'image.enhance': 'eye', 'image.watermark': 'drop', 'scan.clean': 'scan',
  'protect.redact': 'black', 'protect.lock': 'lock', 'protect.unlock': 'lock', 'protect.sign': 'sign', 'protect.signatures': 'shield', 'protect.inspect': 'eye', 'protect.clean': 'shield', 'file.rescue': 'file',
};
export const tint = { pdf: 'pdf', convert: 'word', image: 'picture', scan: 'sheet', archive: 'slide', protect: 'brand', file: 'slide' };
export const look = tool => badge(looks[tool.key] ?? { pdf: 'pdf', convert: 'convert', image: 'picture', scan: 'scan', archive: 'archive', protect: 'shield', file: 'file' }[tool.category], tint[tool.category]);
export const card = tool => el('button.card', { 'data-tool': tool.key, onclick: () => go('#tool/' + tool.key) }, look(tool), el('span', {}, own(tool)));
export const fits = (tool, name) => tool.inputs.includes('*') || tool.inputs.includes('.' + extension(name));
const heavy = 200 * 1048576;

export async function choose(options) {
  const files = await host.pick(options), big = files.filter(f => f.size > heavy);
  if (big.length) toast(t(`${big[0].name} كبير على ذاكرة الموبايل. الحد ٢٠٠ ميجا.`, `${big[0].name} is too large for a phone. The limit is 200 MB.`));
  return files.filter(f => f.size <= heavy);
}

// Everything in one folder. Its files share the phone's memory, so the limit is for all of them together.
export async function chooseFolder() {
  const folder = await host.folder(), all = folder.files.reduce((n, f) => n + f.size, 0);
  if (!folder.files.length) return null;
  if (folder.cut || all > heavy) { toast(t('المجلد كبير على ذاكرة الموبايل. الحد ٢٠٠ ميجا أو ٢٠٠٠ ملف.', 'The folder is too large for a phone. The limit is 200 MB or 2,000 files.')); return null; }
  return folder;
}

// Pages chosen by looking at them.
export async function choosePages(file, chosen = []) {
  const path = await engine.put(file); let total = 1;
  const picked = new Set(chosen);
  try {
    return await sheet(t('المس الصفحات المطلوبة', 'Tap the pages you want'), done => {
      const grid = el('div.pages'), go = el('button.main', { onclick: () => done([...picked].sort((a, b) => a - b)) });
      const label = () => { go.textContent = picked.size ? t(`تمام، ${num(picked.size)} صفحة`, `Use ${num(picked.size)} pages`) : t('كل الصفحات', 'All pages'); }; label();
      const fill = async () => {
        for (let first = 0; first < total && grid.isConnected; first += 6) {
          const part = await engine.api('pdf.pages', { path, first, count: 6 }); total = part.total;
          for (const [i, shot] of part.files.entries()) {
            const n = first + i + 1, tile = el('button.page', { 'aria-selected': String(picked.has(n)), onclick: () => { picked.has(n) ? picked.delete(n) : picked.add(n); tile.setAttribute('aria-selected', picked.has(n)); label(); } }, el('img', { src: await engine.picture(shot), alt: '' }), num(n));
            grid.append(tile);
          }
        }
      };
      setTimeout(() => fill().catch(e => { toast(told(e)); done(null); }), 0);
      return [grid, el('div.go', { style: 'position:sticky;bottom:-20px;padding:10px 0;background:var(--paper)' }, go)];
    });
  } finally { engine.forget(path).catch(() => { }); }
}

export function field(param, values, files) {
  const name = own(param), set = v => { values[param.name] = v; };
  if (values[param.name] !== undefined) param = { ...param, default: values[param.name] };
  if (param.default !== undefined && param.type !== 'file') set(param.default);
  if (param.type === 'bool') {
    const button = el('button.switch', { role: 'switch', 'aria-checked': String(!!param.default), onclick: () => { const on = button.getAttribute('aria-checked') !== 'true'; button.setAttribute('aria-checked', on); set(on); } }, el('span', {}, name), el('i'));
    return el('div.field', {}, button);
  }
  const box = el('div.field', { 'data-field': param.name }, el('span.label', {}, name));
  if (param.type === 'choice') {
    const list = param.choices.map(([value, en, ar]) => el('button', { 'aria-pressed': String(value === param.default), onclick: e => { set(value); list.forEach(b => b.setAttribute('aria-pressed', b === e.currentTarget)); } }, t(ar, en)));
    box.append(el('div.chips', {}, list));
  } else if (param.type === 'int') {
    const low = param.min ?? 0, high = param.max ?? 99999, d = Math.abs(param.default ?? 0), step = d >= 1000 ? 100 : d >= 100 ? 10 : d >= 20 ? 5 : 1;
    const input = el('input', { inputmode: 'numeric', value: String(param.default ?? low), 'aria-label': name, oninput: () => set(input.value) });
    const move = by => { const now = Math.min(high, Math.max(low, (parseInt(input.value, 10) || 0) + by)); input.value = now; set(now); };
    box.append(el('div.stepper', {}, el('button', { 'aria-label': t('أقل', 'Less'), onclick: () => move(-step) }, '−'), input, el('button', { 'aria-label': t('أكثر', 'More'), onclick: () => move(step) }, '+')));
  } else if (param.type === 'color') box.append(el('input', { type: 'color', value: param.default, 'aria-label': name, oninput: e => set(e.target.value) }));
  else if (param.type === 'file') {
    const button = el('button.row', { style: 'box-shadow:none;background:var(--paper);margin:0', onclick: async () => { const [file] = await choose({ accept: param.filter ?? ['*'] }); if (file) { values[param.name] = file; button.replaceChildren(fileBadge(file.name), el('b.grow', {}, file.name)); } } }, badge('folder'), el('span.grow', {}, t('اختار ملف', 'Choose a file')));
    box.append(button);
  } else if (param.type === 'folder') {
    const button = el('button.row', { 'data-action': 'folder', style: 'box-shadow:none;background:var(--paper);margin:0', onclick: async () => { const folder = await chooseFolder().catch(e => toast(told(e))); if (folder) { values[param.name] = folder; button.replaceChildren(badge('folder'), el('span.grow', {}, el('b', {}, folder.name), el('small', {}, t(`${num(folder.files.length)} ملف`, `${num(folder.files.length)} files`)))); } } }, badge('folder'), el('span.grow', {}, t('اختار مجلد', 'Choose a folder')));
    box.append(button);
  } else if (param.type === 'pages') {
    const input = el('input', { dir: 'ltr', placeholder: param.required ? '1-3, 7' : t('كل الصفحات', 'All pages'), 'aria-label': name, oninput: () => set(input.value) });
    box.append(input, el('div.chips', { style: 'margin-top:8px' }, el('button', { onclick: async () => {
      if (!files.length) return toast(t('اختار الملف الأول.', 'Choose the file first.'));
      const pages = await choosePages(files[0], input.value.split(',').map(Number).filter(Boolean)).catch(e => toast(told(e)));
      if (pages) { input.value = pages.join(', '); set(input.value); }
    } }, t('اختار بالعين من الصفحات', 'Choose by looking'))));
  } else if (param.type === 'lines') box.append(el('textarea', { dir: 'auto', 'aria-label': name, placeholder: t('كل كلمة أو جملة في سطر', 'One word or phrase on each line'), oninput: e => set(e.target.value) }));
  else box.append(el('input', { dir: 'auto', type: param.type === 'password' ? 'password' : 'text', autocomplete: 'off', value: param.default ?? '', 'aria-label': name, oninput: e => set(e.target.value) }));
  return box;
}

export function toolScreen(tool, given = []) {
  const files = [...given], values = {}, single = tool.mode === 'report', many = !single;
  const list = el('div'), body = el('div'), go = el('button.main', { 'data-action': 'run', onclick: () => work(tool, files, values) }, icon('check'), t('ابدأ', 'Start'));
  const pick = el('button.pick', { 'data-action': 'pick', onclick: async () => add(await choose({ accept: tool.inputs, many })) });
  const add = more => { if (single) files.length = 0; files.push(...more); draw(); };
  function draw() {
    pick.className = files.length ? 'main plain' : 'pick';
    pick.replaceChildren(...(files.length ? [icon('plus'), single ? t('ملف تاني', 'Another file') : t('زود ملفات', 'Add files')] : [icon('folder'), many ? t('اختار الملفات', 'Choose files') : t('اختار الملف', 'Choose a file'), el('small', { dir: 'ltr' }, tool.inputs.slice(0, 7).join('  '))]));
    list.replaceChildren(...files.map((file, i) => el('div.row', { 'data-drag': true, tabindex: '0' }, fileBadge(file.name), el('span.grow', {}, el('b', {}, file.name), el('small', {}, size(file.size))),
      el('button.round', { 'aria-label': t('شيل', 'Remove'), onclick: () => { files.splice(files.indexOf(file), 1); draw(); } }, icon('close')), tool.mode === 'join' && files.length > 1 && el('span.grip', { 'aria-hidden': 'true' }, icon('grip')))));
    hint.hidden = !(tool.mode === 'join' && files.length > 1); body.hidden = go.hidden = !(files.length || !tool.inputs.length); pick.hidden = !tool.inputs.length;
  }
  const hint = el('p.hint', { style: 'margin:2px 4px 10px' }, t('اسحب الملفات بصباعك لترتيبها.', 'Drag the files with your finger to order them.'));
  sortable(list, (from, to) => { files.splice(to, 0, ...files.splice(from, 1)); });
  const main = tool.params.filter(p => !p.advanced), rest = tool.params.filter(p => p.advanced);
  body.append(...main.map(p => field(p, values, files)));
  if (rest.length) body.append(el('details', {}, el('summary', {}, t('اختيارات أكتر', 'More options')), rest.map(p => field(p, values, files))));
  if (main.length) body.prepend(el('h2', {}, t('الاختيارات', 'Options')));
  show([head(own(tool)), el('p.hint', { style: 'margin:-6px 4px 14px' }, t(tool.hint_ar, tool.hint_en)), list, hint, pick, body, el('div.go', {}, go)]); draw(); engine.start().catch(() => { });
}

// The application opens each document in its engine, one after the other, and comes back here with the new files.
async function convert(tool, files, values) {
  const format = tool.key === 'convert.office_pdf' ? 'pdf' : values.format, made = [], failed = [];
  for (const file of files) {
    const name = file.name.replace(/\.[^.]+$/, '') + '.' + format;
    try { const bytes = await (await host.convert(file.uri, format, name)).bytes(); made.push({ name, ...await host.save(name, bytes), size: bytes.length }); }
    catch (error) { console.error(error); failed.push({ ar: `تعذر تحويل ${file.name}.`, en: `${file.name} could not be converted.` }); }
  }
  finish({ title: made.length ? t('تم', 'Done') : t('لم يكتمل', 'Not finished'), saved: made, failed });
}

async function work(tool, files, values) {
  if (engine.byApplication(tool.key)) return convert(tool, files, values);
  const paths = [], extra = [], params = { ...values };
  try {
    const records = await busy(own(tool), async () => {
      for (const file of files) paths.push(await engine.put(file));
      for (const p of tool.params) if (p.type === 'file') { const file = params[p.name]; params[p.name] = file ? await engine.put(file) : ''; if (file) extra.push(params[p.name]); }
      for (const p of tool.params) if (p.type === 'folder' && params[p.name]) {
        const folder = params[p.name], clean = s => s.split('/').filter(x => x && x !== '..' && x !== '.').join('/'), top = `/work/folder/${Date.now()}`; params[p.name] = `${top}/${clean(folder.name) || 'folder'}`; extra.push(top);
        for (const file of folder.files) await engine.putAt(`${params[p.name]}/${clean(file.path)}`, await file.bytes());
      }
      return engine.run(tool.key, paths, params);
    }, engine);
    keep('used', [tool.key, ...(kept('used') ?? '').split(',').filter(k => k && k !== tool.key)].slice(0, 6).join(','));
    await results(tool, records);
  } catch (error) { if (!error.told) console.error(error); if (error.message !== 'stopped') sheet(t('لم يكتمل', 'Not finished'), done => [el('p', { style: 'margin:0 4px 16px', 'data-result': 'error' }, told(error)), el('button.main', { style: 'width:100%', onclick: () => done() }, t('تمام', 'OK'))]); }
  finally { for (const path of [...paths, ...extra]) engine.forget(path).catch(() => { }); }
}

// Results are stored at once, so nothing is lost if the phone closes the application.
async function results(tool, records) {
  const made = records.flatMap(r => r.files ?? []), failed = records.filter(r => !r.ok), reports = records.filter(r => r.report), several = made.length > 1 && tool.mode === 'folder';
  const folder = several ? made[0].path.split('/').at(-2) : '', saved = [];
  const store = async () => { for (const file of made) { const bytes = await engine.read(file.path); saved.push({ ...await host.save(file.name, bytes, folder), size: file.size }); } };
  if (host.native && made.length) await busy(t('حفظ النتيجة', 'Saving'), store, engine);
  finish({ title: made.length ? t('تم', 'Done') : t('النتيجة', 'Result'), saved: host.native ? saved : made, reports, failed, notes: records.map(r => r.note).filter(Boolean), store: !host.native && store });
}

export function finish({ title, saved, reports = [], failed = [], notes = [], store }) {
  const rows = saved.slice(0, 60).map(file => el('div.row', { 'data-result': file.name }, fileBadge(file.name), el('span.grow', {}, el('b', {}, file.name), el('small', {}, size(file.size))),
    file.uri && round('share', t('مشاركة', 'Share'), () => host.share([file.uri])), file.uri && round('eye', t('فتح', 'Open'), () => document.dispatchEvent(new CustomEvent('open-result', { detail: file })))));
  show([head(''), el('div.done', {}, icon('done'), el('h1', {}, title), saved.length > 0 && host.native && el('p.hint', { style: 'margin:0' }, t('اتحفظ في التنزيلات، مجلد MoDocs. ملفك الأصلي كما هو.', 'Saved in Downloads, in the MoDocs folder. Your original file is unchanged.'))),
    ...notes.map(n => el('div.report', { 'data-result': 'note' }, own(n))), ...reports.map(r => report(r.report)), ...failed.map(r => el('div.report', { style: 'color:var(--danger)', 'data-result': 'error' }, own(r))), ...rows,
    el('div.go', {}, saved.length > 1 && host.native && el('button.main.plain', { onclick: () => host.share(saved.map(f => f.uri)) }, icon('share'), t('مشاركة الكل', 'Share all')), store && el('button.main.plain', { 'data-action': 'save', onclick: store }, icon('save'), t('حفظ', 'Save')), el('button.main', { 'data-action': 'home', onclick: () => go('#home') }, t('الرئيسية', 'Home')))]);
}

const report = value => el('div.report', { 'data-result': 'report' }, (value.rows ?? []).map(row => el(`p.${row.level}`, { dir: 'auto' }, own(row))));

// The question asked after opening a file that has no screen of its own.
export async function offer(manifest, file) {
  const tools = manifest.tools.filter(tool => fits(tool, file.name) && !tool.inputs.includes('*'));
  if (!tools.length) return toast(t('لا توجد أداة لهذا النوع على الموبايل حتى الآن.', 'No tool on the phone opens this type yet.'));
  const key = await sheet(file.name, done => [el('div.tools', {}, tools.map(tool => el('button.card', { onclick: () => done(tool) }, look(tool), el('span', {}, own(tool)))))]);
  if (key) toolScreen(key, [file]);
}
