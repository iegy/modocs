// Small pieces every screen shares: elements, icons, words, sheets.
const saved = key => { try { return localStorage.getItem('modocs.' + key); } catch { return null; } };
export const keep = (key, value) => { try { value == null ? localStorage.removeItem('modocs.' + key) : localStorage.setItem('modocs.' + key, value); } catch { } };
export const kept = saved;
// Arabic for a phone set to Arabic, or one in an Arab country whose menus are in another language.
const arabic = navigator.languages.some(l => l.startsWith('ar')) || /Cairo|Riyadh|Dubai|Kuwait|Qatar|Bahrain|Muscat|Aden|Baghdad|Amman|Beirut|Damascus|Gaza|Hebron|Khartoum|Tripoli|Tunis|Algiers|Casablanca|Nouakchott|Mogadishu|Djibouti/.test(Intl.DateTimeFormat().resolvedOptions().timeZone);
export const lang = () => saved('lang') ?? (arabic ? 'ar' : 'en');
export const t = (ar, en) => lang() === 'ar' ? ar : en;
export const own = thing => thing[lang()];
export const num = n => Number(n).toLocaleString(lang() === 'ar' ? 'ar-EG' : 'en');
export const size = bytes => { const mb = bytes / 1048576; return mb >= 1 ? `${num(Math.round(mb * 10) / 10)} ${t('ميجا', 'MB')}` : `${num(Math.max(1, Math.round(bytes / 1024)))} ${t('كيلو', 'KB')}`; };

export function el(tag, set = {}, ...inside) {
  const [name, ...classes] = tag.split('.'), node = document.createElement(name || 'div');
  if (classes.length) node.className = classes.join(' ');
  for (const [key, value] of Object.entries(set ?? {})) {
    if (value == null || value === false) continue;
    if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else if (key === 'style') node.style.cssText = value;
    else if (key in node && typeof value !== 'string' && key !== 'list') node[key] = value;
    else node.setAttribute(key, value === true ? '' : value);
  }
  node.append(...inside.flat().filter(c => c != null && c !== false)); return node;
}

const paths = {
  home: 'M4 11l8-7 8 7v8a1 1 0 0 1-1 1h-5v-6h-4v6H5a1 1 0 0 1-1-1z', tools: 'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM17 14v6M14 17h6', settings: 'M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4',
  folder: 'M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z', back: 'M15 5l-7 7 7 7', close: 'M6 6l12 12M18 6L6 18', plus: 'M12 5v14M5 12h14', check: 'M5 12.5l4.5 4.5L19 7.5', done: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM8 12.5l3 3 5-6',
  doc: 'M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6', sheet: 'M5 4h14v16H5zM5 9h14M5 14h14M11 4v16', slide: 'M3 5h18v11H3zM12 16v4M8 20h8M8 12l3-3 2 2 3-3', pdf: 'M6 3h8l4 4v14H6zM14 3v4h4M9 17c3-1 4-5 3-7-1 3 2 5 4 5-2 0-5 0-7 2z',
  picture: 'M4 5h16v14H4zM4 16l5-5 4 4 2-2 5 5M15.5 9.5h.01', share: 'M12 15V4M8 8l4-4 4 4M5 12v7h14v-7', save: 'M12 4v11M8 11l4 4 4-4M5 19h14', grip: 'M9 6h.01M15 6h.01M9 12h.01M15 12h.01M9 18h.01M15 18h.01', trash: 'M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13M10 11v5M14 11v5',
  turn: 'M19 12a7 7 0 1 1-2-5l2 2M19 4v5h-5', copy: 'M9 9h11v11H9zM5 15H4V4h11v1', undo: 'M8 5L4 9l4 4M4 9h10a6 6 0 0 1 0 12h-3', sign: 'M4 16c4-1 6-11 8-11 3 0-4 12-1 12 2 0 3-4 5-4 1 0 0 3 4 3M4 20h16', pen: 'M4 20l1-4L16 5l3 3L8 19zM14 7l3 3', text: 'M5 6V4h14v2M12 4v16M9 20h6',
  mark: 'M9 14l-3 3v2h4l2-2M9 14l7-9 4 3-7 9zM9 14l4 3M4 21h16', note: 'M4 5h16v11h-9l-4 4v-4H4zM8 9h8M8 12h5', shape: 'M4 9h10v10H4zM10 9a5.5 5.5 0 1 1 4 6', black: 'M4 6h16M4 18h16M4 10h16v4H4z', edit: 'M4 6h9M4 11h6M4 16h5M12 19l1-3 6-6 2 2-6 6z', lock: 'M6 11h12v9H6zM8 11V8a4 4 0 0 1 8 0v3M12 15v2', shield: 'M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6zM9 12l2 2 4-4',
  convert: 'M5 9h13l-3-3M19 15H6l3 3', scan: 'M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4M4 12h16', archive: 'M4 5h16v4H4zM5 9v11h14V9M10 13h4', file: 'M12 3v5M12 21a7 7 0 1 1 0-13M12 8a7 7 0 0 1 0 13M9 14h6M12 11v6', join: 'M5 4h7v7H5zM12 13h7v7h-7zM5 15v4h4M19 9V5h-4', split: 'M12 4v16M8 8l-4 4 4 4M16 8l4 4-4 4', shrink: 'M4 9h5V4M20 9h-5V4M4 15h5v5M20 15h-5v5', drop: 'M12 3c4 5 6 8 6 11a6 6 0 0 1-12 0c0-3 2-6 6-11z', number: 'M9 4L7 20M17 4l-2 16M4 9h16M4 15h16', more: 'M6 12h.01M12 12h.01M18 12h.01', search: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM16 16l4 4', blank: 'M6 3h8l4 4v14H6zM12 11v6M9 14h6', wifi: 'M3 9c5-5 13-5 18 0M6 12.5c3.4-3.4 8.6-3.4 12 0M9 16c1.7-1.7 4.3-1.7 6 0M12 19.5h.01', up: 'M12 19V5M6 11l6-6 6 6', eye: 'M3 12c3-5 6-7 9-7s6 2 9 7c-3 5-6 7-9 7s-6-2-9-7zM12 9.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z',
};
export function icon(name) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); svg.setAttribute('viewBox', '0 0 24 24'); svg.setAttribute('class', 'i'); svg.setAttribute('aria-hidden', 'true');
  const path = document.createElementNS(svg.namespaceURI, 'path'); path.setAttribute('d', paths[name] ?? paths.doc); if (name === 'grip' || name === 'more') path.setAttribute('stroke-width', '3'); svg.append(path);
  if (name === 'back' && document.dir === 'rtl') svg.style.transform = 'scaleX(-1)'; return svg;
}
const kinds = { doc: 'word', docx: 'word', odt: 'word', rtf: 'word', txt: 'word', xlsx: 'sheet', xls: 'sheet', ods: 'sheet', csv: 'sheet', pptx: 'slide', ppt: 'slide', odp: 'slide', pdf: 'pdf', png: 'picture', jpg: 'picture', jpeg: 'picture', webp: 'picture', gif: 'picture', bmp: 'picture', tif: 'picture', tiff: 'picture' };
export const extension = name => (name.match(/\.([^.\/\\]+)$/)?.[1] ?? '').toLowerCase();
export const kind = name => kinds[extension(name)] ?? 'other';
export const badge = (name, tint) => el('span.badge', { style: tint && `--tint: var(--${tint})` }, icon(name));
export const fileBadge = name => { const k = kind(name); return badge({ word: 'doc', sheet: 'sheet', slide: 'slide', pdf: 'pdf', picture: 'picture' }[k] ?? 'file', k === 'other' ? null : k); };
export const round = (name, label, onclick) => el('button.round', { 'aria-label': label, title: label, onclick }, icon(name));

const view = document.getElementById('view');
let leave;
export function show(nodes, onleave) { leave?.(); leave = onleave; view.replaceChildren(...nodes.flat().filter(Boolean)); view.scrollTop = 0; view.focus({ preventScroll: true }); }
// Going to the screen that is already open draws it again.
export const go = to => { location.hash === to ? dispatchEvent(new HashChangeEvent('hashchange')) : location.hash = to; };
export const head = (title, ...more) => el('header.head', {}, round('back', t('رجوع', 'Back'), () => window.phoneBack()), el('h1', {}, title), ...more);

const layer = document.getElementById('layer');
let closer;
export const shut = () => { if (!layer.childElementCount) return false; const c = closer; closer = null; layer.replaceChildren(); c?.(null); return true; };
// A sheet from the bottom of the screen. It answers with what its buttons hand to done().
export function sheet(title, build, { fixed } = {}) {
  shut();
  return new Promise(answer => {
    closer = answer;
    const done = value => { closer = null; layer.replaceChildren(); answer(value); };
    const box = el('div.sheet', { role: 'dialog', 'aria-modal': 'true', 'aria-label': title }, title && el('h3', {}, title)); box.append(...[build(done)].flat().filter(Boolean));
    // The touch that opened the sheet must not also count as a touch beside it.
    const born = performance.now();
    layer.replaceChildren(el('div.veil', { onclick: event => !fixed && performance.now() - born > 400 && event.target === event.currentTarget && done(null) }, box));
  });
}
export const ask = (title, text, yes, danger) => sheet(title, done => [el('p', { style: 'margin:0 4px 16px' }, text), el('div.go', {}, el('button.main.plain', { onclick: () => done(false) }, t('إلغاء', 'Cancel')), el(`button.main${danger ? '.danger' : ''}`, { onclick: () => done(true) }, yes))]);
export const write = (title, { value = '', long, hint, yes = t('تمام', 'OK') } = {}) => sheet(title, done => {
  const box = el(long ? 'textarea' : 'input', { dir: 'auto', placeholder: hint ?? '', value }); setTimeout(() => box.focus(), 60);
  box.addEventListener('keydown', e => { if (e.key === 'Enter' && !long) done(box.value); });
  return [box, el('div.go', {}, el('button.main', { onclick: () => done(box.value) }, yes))];
});
let fading;
export function toast(text) { document.querySelector('.toast')?.remove(); clearTimeout(fading); const box = el('div.toast', { role: 'status' }, text); document.body.append(box); fading = setTimeout(() => box.remove(), 3600); }
export const told = error => error.told ? error.message : /MemoryError|memory|allocation/i.test(error.message) ? t('ذاكرة الموبايل لا تكفي لهذا الملف.', 'This phone does not have enough memory for this file.') : t('حصلت مشكلة ولم يكتمل العمل. الملف الأصلي كما هو.', 'Something went wrong. Your original file is unchanged.');

// Work in progress: a sheet with a bar, and a button that stops it.
export async function busy(title, work, { watch, cancel, wait = 350 }) {
  let bar, note, over = false, opened = false;
  const open = () => { if (over) return; opened = true; sheet('', () => [el('div.busy', {}, el('h3', {}, title), note = el('p.hint', { style: 'min-height:1.6em;margin:0', dir: 'auto' }), el('div.meter', {}, bar = el('i')), cancel && el('button.main.plain', { style: 'width:100%', onclick: () => { cancel(); } }, t('إيقاف', 'Stop')))], { fixed: true }); };
  const timer = setTimeout(open, wait), quit = watch(({ stage, fraction, note: text }) => { if (!bar) return; bar.style.width = Math.round((fraction ?? 0) * 100) + '%'; note.textContent = stage === 'start' ? t('تجهيز الأدوات أول مرة…', 'Getting the tools ready…') : text ?? ''; });
  try { return await work(); } finally { over = true; clearTimeout(timer); quit(); if (opened) shut(); }
}
