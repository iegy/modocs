import * as engine from './engine.js';
import { host } from './host.js';
import { chain, compare, remember, returned, scan, vault, versions } from './extras.js';
import { openPdf } from './pages.js';
import { room } from './room.js';
import { card, choose, offer, toolScreen } from './tools.js';
import { badge, busy, el, extension, fileBadge, go, icon, keep, kept, kind, lang, own, round, sheet, show, shut, t, toast, told, write } from './ui.js';

const office = ['docx', 'doc', 'odt', 'rtf', 'xlsx', 'xls', 'ods', 'csv', 'pptx', 'ppt', 'odp'];
const start = ['pdf.merge', 'pdf.images_to_pdf', 'pdf.compress', 'protect.lock', 'image.compress', 'pdf.watermark'];
let manifest;
const tools = async () => manifest ??= await busy(t('تجهيز الأدوات', 'Getting ready'), engine.start, engine);
const guard = f => (...a) => Promise.resolve(f(...a)).catch(e => { if (e.message !== 'stopped') { console.error(e); toast(told(e)); } });

function dress() {
  document.documentElement.lang = lang(); document.dir = lang() === 'ar' ? 'rtl' : 'ltr';
  const dark = kept('dark') ?? 'auto', on = dark === 'on' || dark === 'auto' && matchMedia('(prefers-color-scheme: dark)').matches;
  document.documentElement.toggleAttribute('data-dark', on); document.documentElement.dataset.palette = kept('palette') ?? 'ocean'; host.look(on, lang(), getComputedStyle(document.documentElement).getPropertyValue('--paper').trim())?.catch(() => { });
}
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', dress);

async function open(file) {
  if (office.includes(extension(file.name)) && file.uri) { const kept_ = remember(file).catch(() => { }); await Promise.race([kept_, new Promise(d => setTimeout(d, 1500))]); return host.open(file.uri); }
  const found = await tools();
  if (kind(file.name) === 'pdf') return openPdf(file, found);
  if (extension(file.name) === 'tmo') return openPdf(await tmo(file), found);
  return offer(found, file);
}

// A TMO document is shown as the pages it makes. Its own file is only read.
async function tmo(file) {
  const path = await engine.put(file); let password = '';
  for (;;) {
    try { const got = await busy(t('فتح الملف', 'Opening'), () => engine.api('tmo.view', { path, password }), engine), bytes = await engine.read(got.path); return { ...file, name: file.name.replace(/\.tmo$/i, '.pdf'), uri: '', bytes: async () => bytes.slice() }; }
    catch (error) { if (!error.told || !/كلمة|password/i.test(error.message)) throw error; password = await write(error.message, { hint: t('كلمة السر', 'Password') }); if (password == null) throw new Error('stopped'); }
  }
}

async function home() {
  const start_ = (kept('used') ?? '').split(',').filter(Boolean), recent = el('div');
  const quick = el('div.tools');
  const fresh = (what, name, label, tint) => el('button.card', { onclick: guard(async () => { const title = await write(t('اسم الملف', 'File name'), { value: label, yes: t('أنشئ', 'Create') }); if (title?.trim()) await host.create(what, title.trim()).catch(e => { if (e.message !== 'browser') throw e; toast(t('إنشاء المستندات يعمل داخل تطبيق الموبايل.', 'New documents are made in the phone application.')); }); }) }, badge(name, tint), label);
  show([el('header.head', {}, el('div.brand', {}, el('span', {}, 'MoDocs'), el('img', { src: 'icon.png', alt: '' }))),
    el('button.open', { 'data-action': 'open', onclick: guard(async () => { const [file] = await choose({ accept: ['*'], any: true }); if (file) await open(file); }) }, icon('folder'), el('span', { style: 'opacity:1' }, el('b', {}, t('افتح ملف', 'Open a file')), el('span', {}, t('وورد، إكسل، باوربوينت، PDF، TMO، صور', 'Word, Excel, PowerPoint, PDF, TMO, pictures')))),
    el('div.trio', {}, fresh('docx', 'doc', t('مستند جديد', 'New document'), 'word'), fresh('xlsx', 'sheet', t('جدول جديد', 'New sheet'), 'sheet'), fresh('pptx', 'slide', t('عرض جديد', 'New slides'), 'slide')),
    el('div.trio', {}, el('button.card', { 'data-go': 'scan', onclick: () => go('#scan') }, badge('scan', 'sheet'), t('صوّر مستند', 'Scan')), el('button.card', { 'data-go': 'vault', onclick: () => go('#vault') }, badge('lock', 'brand'), t('الخزنة', 'Vault')), el('button.card', { 'data-go': 'compare', onclick: () => go('#compare') }, badge('copy', 'picture'), t('قارن ملفين', 'Compare'))),
    host.native && el('button.row', { 'data-go': 'drop', style: 'margin:10px 0 0', onclick: () => go('#drop') }, badge('wifi', 'word'), el('span.grow', {}, el('b', {}, t('انقل ملفات بالواي فاي', 'Send files over Wi-Fi')), el('small', {}, t('للكمبيوتر أو لموبايل تاني، من غير إنترنت', 'To a computer or another phone, without the internet')))),
    el('h2', {}, t('أدوات سريعة', 'Quick tools'), el('button', { onclick: () => go('#tools') }, t('كل الأدوات', 'All tools'))), quick,
    host.native && el('h2', {}, t('آخر الملفات', 'Recent files')), host.native && recent]);
  const options = f => sheet(f.name, done => [['undo', t('النسخ السابقة', 'Earlier versions'), () => versions(f)], ['share', t('مشاركة', 'Share'), () => host.share([f.uri])], ['close', t('شيله من القائمة', 'Remove from the list'), async () => { await host.forget(f.uri); home(); }]].map(([i, l, f]) => el('button.row', { onclick: () => { done(); guard(f)(); } }, icon(i), el('b', {}, l))));
  if (host.native) host.recent().then(files => recent.replaceChildren(...(files.length ? files.map(f => el('div.row', {}, fileBadge(f.name), el('button.grow', { onclick: guard(() => open(f)) }, el('b', {}, f.name)), round('more', t('خيارات', 'Options'), () => options(f)))) : [el('p.empty', {}, t('الملفات التي تفتحها ستظهر هنا.', 'Files you open appear here.'))]))).catch(() => { });
  engine.start().then(m => { manifest = m; const by = Object.fromEntries(m.tools.map(x => [x.key, x])); quick.replaceChildren(...[...new Set([...start_, ...start])].map(k => by[k]).filter(Boolean).slice(0, 6).map(card)); }).catch(() => quick.replaceChildren(el('p.empty', { style: 'grid-column:1/-1' }, t('الأدوات لم تعمل على هذا الجهاز. حدّث Android System WebView من متجر Play.', 'The tools did not start on this phone. Update Android System WebView from the Play Store.'))));
}

async function all() {
  const { categories, tools: list } = await tools(), box = el('div');
  const draw = (find = '') => { const near = s => s.toLowerCase().replace(/[أإآ]/g, 'ا').replace(/ة/g, 'ه').replace(/ى/g, 'ي'); box.replaceChildren(...categories.flatMap(c => { const some = list.filter(x => x.category === c.key && near([x.ar, x.en, x.hint_ar, x.hint_en].join(' ')).includes(near(find))); return some.length ? [el('h2', {}, own(c)), el('div.tools', {}, some.map(card))] : []; })); };
  show([el('header.head', {}, el('h1', {}, t('الأدوات', 'Tools'))), el('input.search', { type: 'search', placeholder: t('ابحث: دمج، ضغط، علامة مائية', 'Search: merge, compress, watermark'), 'aria-label': t('بحث', 'Search'), oninput: e => draw(e.target.value) }), el('button.row', { 'data-go': 'steps', onclick: () => go('#steps') }, badge('convert', 'brand'), el('span.grow', {}, el('b', {}, t('خطوات متتالية', 'Steps in a row')), el('small', {}, t('كذا أداة ورا بعض على كل ملفاتك', 'Several tools, one after the other, on all your files')))), box]); draw();
}

function settings() {
  const pick = (key, now, options) => el('div.chips', {}, options.map(([v, l]) => el('button', { 'aria-pressed': String(v === now), onclick: () => { keep(key, v); dress(); bar(); settings(); } }, l)));
  show([el('header.head', {}, el('h1', {}, t('الإعدادات', 'Settings'))),
    el('div.field', {}, el('span.label', {}, 'اللغة · Language'), pick('lang', lang(), [['ar', 'العربية'], ['en', 'English']])),
    el('div.field', {}, el('span.label', {}, t('الإضاءة', 'Brightness')), pick('dark', kept('dark') ?? 'auto', [['auto', t('حسب الموبايل', 'Like the phone')], ['off', t('فاتح', 'Light')], ['on', t('داكن', 'Dark')]])),
    el('div.field', {}, el('span.label', {}, t('اللون', 'Colour')), pick('palette', kept('palette') ?? 'ocean', [['ocean', t('محيط', 'Ocean')], ['violet', t('بنفسجي', 'Violet')], ['amber', t('كهرمان', 'Amber')], ['graphite', t('رمادي', 'Graphite')]])),
    el('div.report', {}, t('كل شيء يعمل على موبايلك بدون إنترنت. ملفاتك لا تُرسل إلى أي مكان، إلا للجهاز اللي تسمح له بنفسك في Mo Drop.', 'Everything runs on your phone without the internet. Your files are not sent anywhere, except to a device you allow yourself in Mo Drop.')),
    el('p.hint', { style: 'text-align:center' }, 'MoDocs · ', el('a', { href: 'https://iegy.net', target: '_blank', rel: 'noopener', style: 'color:inherit' }, 'Mohammed Hussein | iegy.net'))]);
}

function bar() {
  const at = location.hash.slice(1).split('/')[0] || 'home';
  document.getElementById('bar').replaceChildren(...[['home', 'home', t('الرئيسية', 'Home')], ['tools', 'tools', t('الأدوات', 'Tools')], ['settings', 'settings', t('الإعدادات', 'Settings')]].map(([key, i, l]) => el('button', { 'aria-current': key === at || key === 'tools' && at === 'tool' ? 'page' : null, onclick: () => go('#' + key) }, icon(i), l)));
}
const route = guard(async () => {
  shut(); bar(); const [page, key] = location.hash.slice(1).split('/');
  if (page === 'tools') return all();
  if (page === 'settings') return settings();
  if (page === 'scan') return scan();
  if (page === 'compare') return compare();
  if (page === 'steps') return chain(await tools());
  if (page === 'vault') return vault();
  if (page === 'drop' && host.native) return room();
  if (page === 'tool') { const tool = (await tools()).tools.find(x => x.key === key); if (tool) return toolScreen(tool); }
  return home();
});
let here = location.hash, before = '';
addEventListener('hashchange', () => { if (here !== location.hash) { before = here; here = location.hash; } route(); });
// The phone's own Back button: close what is on top first. False lets the phone leave the application.
window.phoneBack = () => {
  if (shut()) return true;
  if (document.querySelector('[data-grid=pages], .stage')) { window.leavePdf(); return true; }
  if (document.querySelector('[data-action=open]')) return false;
  go(location.hash.startsWith('#tool/') && before === '#tools' && !document.querySelector('.done') ? '#tools' : '#home'); return true;
};
window.phoneShown = () => { returned(); if (['', '#home'].includes(location.hash) && document.querySelector('[data-action=open]') && !document.querySelector('.sheet')) home(); };
document.addEventListener('open-result', guard(async ({ detail }) => kind(detail.name) === 'pdf' ? openPdf(detail, await tools()) : host.open(detail.uri).catch(() => toast(t('لا يوجد تطبيق يفتح هذا النوع.', 'No application opens this type.')))));
window.phoneOpen = guard(async () => { for (const file of (await host.given()).slice(0, 1)) await open(file); });

dress(); await route(); window.phoneOpen();
