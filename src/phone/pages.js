// A PDF on the phone: pages move by dragging, and everything placed on a page is moved and sized by finger before it is set.
import { movable, sortable } from './drag.js';
import * as engine from './engine.js';
import { host } from './host.js';
import { choose, finish, offer } from './tools.js';
import { ask, busy, el, go as goTo, icon, keep, kept, num, round, sheet, show, t, toast, told, write } from './ui.js';

const inks = ['#1E50A2', '#000000', '#D6336C', '#0B7A4B'];

export async function openPdf(file, manifest) {
  let trail, at = 0, clean = 0, order = [], picked = new Set(), closed = false;
  const now = () => trail[at];
  const guard = f => async (...a) => { try { return await f(...a); } catch (e) { if (e.message !== 'stopped') { console.error(e); toast(told(e)); } } };

  async function begin() {
    const path = await engine.put(file); let password = '';
    for (;;) {
      try { const got = await engine.api('pdf.begin', { path, password }); engine.forget(path); if (got.signed) await ask(t('ملف موقّع', 'Signed file'), t('أي تعديل هيلغي التوقيع الرقمي الموجود. الأصل هيفضل زي ما هو.', 'Any change cancels the digital signature in the new copy. The original stays as it is.'), t('كمّل', 'Go on')); return got; }
      catch (error) {
        if (!error.told || !/كلمة|password/i.test(error.message)) throw error;
        password = await write(error.message, { hint: t('كلمة السر', 'Password') }); if (password == null) return null;
      }
    }
  }
  const first = await busy(t('فتح الملف', 'Opening'), begin, engine); if (!first) return goTo('#home');
  trail = [{ path: first.path, pages: first.pages }];

  // Every change makes a new private revision, so undo is a step back along the trail.
  async function change(action, args, title = t('تنفيذ التعديل', 'Applying')) {
    const got = await busy(title, () => engine.api('pdf.apply', { path: now().path, action, args }), engine);
    trail.splice(at + 1).forEach(r => engine.forget(r.path)); trail.push({ path: got.path, pages: got.pages });
    if (trail.length > 25) { engine.forget(trail.shift().path); clean = Math.max(-1, clean - 1); }
    at = trail.length - 1; return got;
  }
  const dirty = () => at !== clean;
  const save = guard(async () => {
    const name = file.name.replace(/\.pdf$/i, '') + t(' - معدّل', ' - edited') + '.pdf', bytes = await engine.read(now().path);
    const done = await host.save(name, bytes); clean = at; finish({ title: t('اتحفظ', 'Saved'), saved: [{ name, ...done, size: bytes.length }] });
  });
  const leave = () => { closed = true; };
  addEventListener('beforeunload', e => { if (!closed && dirty()) e.preventDefault(); });

  // Page overview ------------------------------------------------------------
  let grid, kit, seen;
  function overview() {
    closed = false; window.leavePdf = back; grid = el('div.pages', { 'data-grid': 'pages' }); order = [...Array(now().pages).keys()]; picked.clear();
    const act = (name, label, run, always) => el('button', { 'data-act': name, 'data-need': always ? null : 'pick', onclick: guard(run) }, icon(name), label);
    kit = el('div.kit', { role: 'toolbar' }, act('sign', t('توقيع', 'Sign'), () => page(0, 'sign'), true), act('edit', t('كتابة ورسم', 'Mark up'), () => page([...picked][0] ?? 0), true), act('turn', t('تدوير', 'Rotate'), () => alter('rotate', { pages: chosen(), angle: 90 })),
      act('trash', t('حذف', 'Delete'), remove), act('copy', t('استخراج', 'Extract'), extract), act('plus', t('زود صفحات', 'Add'), insert, true), act('undo', t('تراجع', 'Undo'), async () => { if (at) { at--; overview(); } }, true), act('more', t('أدوات تانية', 'More tools'), async () => offer(manifest, { name: file.name, size: 0, bytes: () => engine.read(now().path) }), true));
    show([head_(file.name, round('save', t('حفظ', 'Save'), save)), kit, el('p.hint', { style: 'margin:0 4px 12px' }, t('دوس مطوّل على أي صفحة واسحبها لمكانها. المسها لتحديدها، ومرتين لفتحها.', 'Hold a page and drag it to its place. Tap to select it, twice to open it.')), grid], leave);
    tiles(); need();
    sortable(grid, guard(async (from, to) => { const next = order.map((_, i) => i); next.splice(to, 0, ...next.splice(from, 1)); await change('order', { pages: next }, t('ترتيب الصفحات', 'Ordering pages')); label(); }));
  }
  const head_ = (title, ...more) => el('header.head', {}, round('back', t('رجوع', 'Back'), () => window.leavePdf()), el('h1', { dir: 'auto', style: 'font-size:18px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap' }, title), ...more);
  async function back() { if (dirty() && !await ask(t('في تعديلات لم تُحفظ', 'You have unsaved changes'), t('لو خرجت دلوقتي هتضيع.', 'They are lost if you leave now.'), t('اخرج من غير حفظ', 'Leave without saving'), true)) return; closed = true; goTo('#home'); }
  const all = () => [...grid.children];
  const chosen = () => all().flatMap((tile, i) => picked.has(tile) ? [i] : []);
  const label = () => all().forEach((tile, i) => { tile.lastChild.textContent = num(i + 1); });
  const need = () => kit.querySelectorAll('[data-need]').forEach(b => { b.disabled = !picked.size; });
  function tiles() {
    seen?.disconnect(); let queue = Promise.resolve();
    seen = new IntersectionObserver(entries => entries.forEach(({ isIntersecting, target }) => { if (!isIntersecting) return; seen.unobserve(target); queue = queue.then(() => thumb(target)).catch(() => { }); }), { root: document.getElementById('view'), rootMargin: '400px' });
    for (let i = 0; i < now().pages; i++) {
      let last = 0;
      const tile = el('button.page', { 'data-drag': true, 'aria-selected': 'false', onclick: guard(async event => {
        if (event.timeStamp - last < 380) { picked.clear(); return page(all().indexOf(tile)); }
        last = event.timeStamp; picked.has(tile) ? picked.delete(tile) : picked.add(tile); tile.setAttribute('aria-selected', picked.has(tile)); need();
      }) }, el('div.wait'), el('span', {}, num(i + 1))); grid.append(tile); seen.observe(tile);
    }
  }
  async function thumb(tile) { const i = all().indexOf(tile); if (i < 0) return; const { files } = await engine.api('pdf.pages', { path: now().path, first: i, count: 1, width: 260 }); tile.firstChild.replaceWith(el('img', { src: await engine.picture(files[0]), alt: '' })); }
  async function alter(action, args) { await change(action, args); overview(); }
  async function remove() { const gone = chosen(); if (gone.length === now().pages) return toast(t('لازم تفضل صفحة واحدة على الأقل.', 'At least one page must stay.')); await alter('order', { pages: order.map((_, i) => i).filter(i => !gone.includes(i)) }); toast(t(`اتحذفت ${num(gone.length)} صفحة. تقدر تتراجع.`, `${num(gone.length)} pages deleted. You can undo.`)); }
  async function extract() { const got = await busy(t('تجهيز النسخة', 'Preparing'), () => engine.api('pdf.apply', { path: now().path, action: 'order', args: { pages: chosen() } }), engine), name = file.name.replace(/\.pdf$/i, '') + t(' - صفحات', ' - pages') + '.pdf', bytes = await engine.read(got.path); await host.save(name, bytes); engine.forget(got.path); toast(t('اتحفظت نسخة بالصفحات المختارة.', 'A copy with those pages was saved.')); }
  async function insert() {
    const what = await sheet(t('تزود إيه؟', 'Add what?'), done => [['blank', t('صفحة فاضية', 'A blank page')], ['pdf', t('صفحات من PDF تاني', 'Pages from another PDF')], ['picture', t('صورة كصفحة', 'A picture as a page')]].map(([k, l]) => el('button.row', { onclick: () => done(k) }, icon(k), el('b', {}, l))));
    if (!what) return; const after = picked.size ? Math.max(...chosen()) + 1 : now().pages; let other = null;
    if (what !== 'blank') { const [f] = await choose({ accept: what === 'pdf' ? ['.pdf'] : ['.png', '.jpg', '.jpeg', '.webp'] }); if (!f) return; other = await engine.put(f); }
    await alter('insert', { after, other });
  }

  // One page -----------------------------------------------------------------
  function page(index, tool) {
    let info, piece, mode, zoom = 1, strokes = [], rects = [], color = inks[0], style = 'highlight';
    const stage = el('div.stage'), hold = el('div', { style: 'overflow:auto;margin:0 -16px;padding:4px 16px' }, stage), foot = el('div.go'), colors = el('div'), tip = el('p.hint', { style: 'text-align:center;min-height:1.6em;margin:0 0 8px' });
    const sheetPen = el('canvas'), scale = () => stage.clientWidth / info.w, where = e => { const r = stage.getBoundingClientRect(); return [(e.clientX - r.left) / scale(), (e.clientY - r.top) / scale()]; };
    const say = (en, ar) => { tip.textContent = t(ar, en); };
    const modes = { sign: ['sign', t('توقيع', 'Sign')], text: ['text', t('نص', 'Text')], picture: ['picture', t('صورة', 'Picture')], mark: ['mark', t('تظليل', 'Highlight')], pen: ['pen', t('قلم', 'Pen')], shape: ['shape', t('شكل', 'Shape')], note: ['note', t('ملاحظة', 'Note')], edit: ['edit', t('تعديل سطر', 'Edit line')], black: ['black', t('طمس', 'Black out')] };
    const buttons = Object.entries(modes).map(([key, [i, l]]) => el('button', { 'data-mode': key, 'aria-pressed': 'false', onclick: guard(() => use(key)) }, icon(i), l));
    const count = el('span'), turnTo = by => guard(async () => { if (index + by < 0 || index + by >= now().pages) return; quit(); index += by; await draw(); });
    show([head_(file.name, round('undo', t('تراجع', 'Undo'), guard(async () => { quit(); if (at) { at--; index = Math.min(index, now().pages - 1); await draw(); } })), round('save', t('حفظ', 'Save'), save)),
      el('div.kit', { role: 'toolbar' }, buttons), tip, colors, hold, el('div.turn', {}, round('back', t('السابقة', 'Previous'), turnTo(-1)), count, el('button.round', { 'aria-label': t('التالية', 'Next'), onclick: turnTo(1) }, (i => { i.style.transform = document.dir === 'rtl' ? '' : 'scaleX(-1)'; return i; })(icon('back')))), foot], leave);
    closed = false; window.leavePdf = () => { quit(); overview(); };

    async function draw() {
      const width = Math.min(document.getElementById('view').clientWidth - 32, 900), ratio = Math.min(2.5, devicePixelRatio || 1);
      info = await engine.api('pdf.look', { path: now().path, page: index, scale: 1 }); const sharp = await engine.api('pdf.look', { path: now().path, page: index, scale: width * Math.max(1, zoom) * ratio / info.w });
      stage.style.width = width * zoom + 'px'; stage.style.height = width * zoom * info.h / info.w + 'px';
      stage.replaceChildren(el('img', { src: await engine.picture(sharp.file), alt: '' }), sheetPen); count.textContent = t(`صفحة ${num(index + 1)} من ${num(now().pages)}`, `Page ${num(index + 1)} of ${num(now().pages)}`);
      sheetPen.width = stage.clientWidth * ratio; sheetPen.height = stage.clientHeight * ratio; paint();
    }
    function paint() {
      const g = sheetPen.getContext('2d'), k = sheetPen.width / info.w; g.setTransform(k, 0, 0, k, 0, 0); g.clearRect(0, 0, info.w, info.h);
      g.lineWidth = 2; g.lineCap = g.lineJoin = 'round'; g.strokeStyle = color; for (const s of strokes) { g.beginPath(); s.forEach(([x, y], i) => i ? g.lineTo(x, y) : g.moveTo(x, y)); g.stroke(); }
      for (const [x, y, w, h] of rects) { g.fillStyle = mode === 'black' ? '#000c' : mode === 'edit' ? '#2b5fd922' : '#ffd43b88'; g.fillRect(x, y, w, h); }
    }
    function quit() { piece?.remove(); piece = null; mode = null; strokes = []; rects = []; delete stage.dataset.mode; foot.replaceChildren(); colors.replaceChildren(); tip.textContent = ''; buttons.forEach(b => b.setAttribute('aria-pressed', 'false')); if (info) paint(); }
    const set = (action, args) => guard(async () => { const a = typeof args === 'function' ? args() : args; if (!a) return; await change(action, { page: index, ...a }); quit(); await draw(); });
    const confirm = (label, run) => foot.replaceChildren(el('button.main.plain', { onclick: quit }, t('إلغاء', 'Cancel')), el('button.main', { 'data-action': 'set', onclick: run }, icon('check'), label));
    const spot = () => ({ x: piece.offsetLeft / scale(), y: piece.offsetTop / scale(), w: piece.offsetWidth / scale(), h: piece.offsetHeight / scale() });
    function drop(node, w, h, options) {
      piece = node; const top = Math.max(0, Math.min(stage.clientHeight - h, document.getElementById('view').getBoundingClientRect().top + innerHeight * .38 - stage.getBoundingClientRect().top));
      node.style.cssText += `;left:${(stage.clientWidth - w) / 2}px;top:${top}px;width:${w}px;${node.dataset.text ? '' : `height:${h}px`}`; node.append(el('span.corner', { 'aria-hidden': 'true' })); stage.append(node); movable(node, stage, options);
      say('Drag it into place. Pull the dot, or use two fingers, to change its size.', 'اسحبه لمكانه. شد النقطة أو استخدم صباعين لتغيير حجمه.');
    }
    const palette = after => el('div.chips', { style: 'margin-bottom:10px' }, inks.map(c => el('button', { 'aria-label': c, 'aria-pressed': String(c === color), 'data-color': c, style: `width:46px;background:${c};border-color:${c === color ? 'var(--mint)' : 'transparent'}`, onclick: () => { color = c; after(); colors.querySelectorAll('[data-color]').forEach(b => { b.style.borderColor = b.dataset.color === c ? 'var(--mint)' : 'transparent'; }); } })));

    async function use(key) {
      quit(); mode = key; buttons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.mode === key)));
      if (key === 'sign' || key === 'picture') {
        const drawn = key === 'sign' ? await signature() : (await choose({ accept: ['.png', '.jpg', '.jpeg', '.webp'] })).map(f => ({ file: f }))[0]; if (!drawn) return quit();
        const path = await engine.put(drawn.file), url = URL.createObjectURL(new Blob([await engine.read(path)])), img = el('img', { alt: '' }); await new Promise((ok, no) => { img.onload = ok; img.onerror = no; img.src = url; });
        const w = stage.clientWidth * (key === 'sign' ? .42 : .6); drop(el('div.piece', {}, img), w, w * img.naturalHeight / img.naturalWidth);
        confirm(t('ثبّته هنا', 'Set it here'), set('picture', () => ({ ...spot(), file: path, signature: !!drawn.photo })));
      } else if (key === 'text') {
        const words = await write(t('اكتب النص', 'Write the text'), { long: true }); if (!words?.trim()) return quit();
        const size = 20, p = el('p', { dir: 'auto' }, words), node = el('div.piece', { 'data-text': '1' }, p); let base;
        const fit = () => { p.style.fontSize = size * scale() * (base ? node.offsetWidth / base : 1) + 'px'; }; p.style.color = color; p.style.fontSize = size * scale() + 'px'; stage.append(node); base = Math.min(stage.clientWidth * .95, node.offsetWidth + 2); node.remove(); drop(node, base, 40, { changed: fit });
        confirm(t('ثبّته هنا', 'Set it here'), set('text', () => ({ x: spot().x, y: spot().y, text: words, size: Math.round(size * piece.offsetWidth / base * 10) / 10, color })));
        colors.replaceChildren(palette(() => { p.style.color = color; }));
      } else if (key === 'shape') {
        const form = await sheet(t('الشكل', 'Shape'), done => el('div.chips', {}, el('button', { onclick: () => done('rectangle') }, t('مستطيل', 'Rectangle')), el('button', { onclick: () => done('ellipse') }, t('دائرة', 'Ellipse')))); if (!form) return quit();
        const w = stage.clientWidth * .4; drop(el('div.piece', { style: `border:${2 * scale()}px solid #D6336C;border-radius:${form === 'ellipse' ? '50%' : '0'}` }), w, w * .6, { ratio: false }); confirm(t('ثبّته هنا', 'Set it here'), set('shape', () => ({ ...spot(), kind: form })));
      } else if (key === 'pen') { stage.dataset.mode = key; colors.replaceChildren(palette(paint)); say('Draw with your finger, then press Set.', 'ارسم بصباعك وبعدها دوس ثبّت.'); confirm(t('ثبّت الرسم', 'Set drawing'), set('ink', () => strokes.length && { strokes, color })); }
      else if (key === 'mark') { stage.dataset.mode = key; say('Slide your finger over the words.', 'مرّر صباعك على الكلام.'); foot.replaceChildren(el('div.chips', { style: 'justify-content:center;width:100%' }, [['highlight', t('تظليل', 'Highlight')], ['underline', t('خط تحت', 'Underline')], ['strike', t('شطب', 'Strike')]].map(([v, l]) => el('button', { 'aria-pressed': String(v === style), onclick: e => { style = v; e.currentTarget.parentNode.childNodes.forEach(b => b.setAttribute('aria-pressed', b === e.currentTarget)); } }, l)))); }
      else if (key === 'note') { stage.dataset.mode = key; say('Touch the place of the note.', 'المس مكان الملاحظة.'); }
      else if (key === 'edit') { const { items } = await busy(t('قراءة السطور', 'Reading lines'), () => engine.api('pdf.lines', { path: now().path, page: index }), engine); if (!items.length) { quit(); return toast(t('الصفحة دي صورة، مفيهاش نص يتعدل.', 'This page is a picture. It has no text to edit.')); } stage.dataset.mode = key; stage.lines = items; rects = items.map(l => [l.x, l.y, l.w, l.h]); paint(); say('Touch the line you want to change.', 'المس السطر المطلوب تعديله.'); }
      else if (key === 'black') { stage.dataset.mode = key; say('Drag over what must disappear for good.', 'اسحب على الجزء المطلوب إخفاؤه نهائيًا.'); confirm(t('اطمس نهائيًا', 'Remove for good'), guard(async () => { if (!rects.length) return; const areas = { [index]: rects }; if (!await ask(t('طمس نهائي', 'Remove for good'), t('الكلام تحت المربعات السودا هيتشال من النسخة الجديدة ومش هيرجع.', 'What is under the black boxes is removed from the new copy and cannot be recovered.'), t('اطمس', 'Remove'), true)) return; await change('redact', { areas }); quit(); await draw(); })); }
    }

    let from, line;
    stage.addEventListener('pointerdown', e => { if (!stage.dataset.mode || piece) return; e.preventDefault(); stage.setPointerCapture(e.pointerId); from = where(e); if (mode === 'pen') { line = [from]; strokes.push(line); } });
    stage.addEventListener('pointermove', e => { if (!from) return; const p = where(e); if (mode === 'pen') line.push(p); else if (mode === 'black') rects.live = [Math.min(from[0], p[0]), Math.min(from[1], p[1]), Math.abs(p[0] - from[0]), Math.abs(p[1] - from[1])]; const old = rects; if (rects.live) rects = [...rects, rects.live]; paint(); rects = old; });
    stage.addEventListener('pointerup', guard(async e => {
      if (!from) return; const start = from, end = where(e); from = null;
      if (mode === 'black') { if (rects.live?.[2] > 3) rects.push(rects.live); delete rects.live; paint(); }
      else if (mode === 'mark') { const { rects: found, text } = await engine.api('pdf.select', { path: now().path, page: index, x1: start[0], y1: start[1], x2: end[0], y2: end[1] }); if (!found.length) return toast(t('مافيش نص هنا.', 'There is no text here.')); await change('mark', { page: index, rects: found, style, text, color: style === 'highlight' ? '#FFE066' : '#D6336C' }); await draw(); }
      else if (mode === 'note') { const words = await write(t('الملاحظة', 'Note'), { long: true }); if (words?.trim()) { await change('note', { page: index, x: end[0], y: end[1], text: words }); quit(); await draw(); } }
      else if (mode === 'edit') { const hit = stage.lines.filter(l => end[0] >= l.x - 4 && end[0] <= l.x + l.w + 4 && end[1] >= l.y - 5 && end[1] <= l.y + l.h + 5)[0]; if (!hit) return; const words = await write(t('عدّل السطر', 'Change the line'), { value: hit.text }); if (words == null || words === hit.text) return; await change('replace', { page: index, index: hit.index, text: words, before: hit.text }); quit(); await draw(); }
    }));
    stage.addEventListener('pointercancel', () => { from = null; });

    // Two fingers on the page make it larger; one finger then moves around it.
    let pinch; const span = e => Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
    hold.addEventListener('touchstart', e => { if (e.touches.length === 2 && !piece) { pinch = { span: span(e), zoom }; from = null; if (mode === 'pen') strokes.pop(); } }, { passive: true });
    hold.addEventListener('touchmove', e => { if (!pinch || e.touches.length !== 2) return; e.preventDefault(); const next = Math.max(1, Math.min(4, pinch.zoom * span(e) / pinch.span)), k = next / zoom; stage.style.width = stage.clientWidth * k + 'px'; stage.style.height = stage.clientHeight * k + 'px'; zoom = next; }, { passive: false });
    hold.addEventListener('touchend', guard(async e => { if (pinch && e.touches.length < 2) { pinch = null; await draw(); } }));

    return draw().then(() => tool && use(tool));
  }

  // A signature is drawn once and offered again next time. It stays on this phone.
  async function signature() {
    const old = kept('signature'), from64 = data => Uint8Array.from(atob(data.split(',')[1]), c => c.charCodeAt(0));
    const answer = await sheet(t('توقيعك', 'Your signature'), done => {
      const pad = el('canvas.pad'), g = pad.getContext('2d'); let box, last, any = false;
      setTimeout(() => { pad.width = pad.clientWidth * 3; pad.height = pad.clientHeight * 3; g.scale(3, 3); g.lineCap = g.lineJoin = 'round'; g.lineWidth = 3; g.strokeStyle = '#14318c'; }, 30);
      const p = e => { const r = pad.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
      pad.addEventListener('pointerdown', e => { e.preventDefault(); pad.setPointerCapture(e.pointerId); last = p(e); }); pad.addEventListener('pointerup', () => { last = null; });
      pad.addEventListener('pointermove', e => { if (!last) return; for (const m of e.getCoalescedEvents?.() ?? [e]) { const n = p(m); g.beginPath(); g.moveTo(...last); g.lineTo(...n); g.stroke(); last = n; any = true; box = box ? [Math.min(box[0], n[0]), Math.min(box[1], n[1]), Math.max(box[2], n[0]), Math.max(box[3], n[1])] : [...n, ...n]; } });
      const crop = () => { const m = 8, [x1, y1, x2, y2] = [box[0] - m, box[1] - m, box[2] + m, box[3] + m], cut = el('canvas', { width: Math.max(1, (x2 - x1) * 3), height: Math.max(1, (y2 - y1) * 3) }); cut.getContext('2d').drawImage(pad, -x1 * 3, -y1 * 3); return cut.toDataURL('image/png'); };
      return [old && el('button.row', { 'data-action': 'old', onclick: () => done({ data: old }) }, el('img', { src: old, alt: '', style: 'height:44px;max-width:140px;background:#fff;border-radius:8px;object-fit:contain' }), el('b.grow', {}, t('استخدم توقيعك المحفوظ', 'Use your saved signature')), round('trash', t('امسحه', 'Forget it'), e => { e.stopPropagation(); keep('signature', null); done(null); })),
        el('p.hint', { style: 'margin:0 4px 8px' }, t('وقّع بصباعك هنا', 'Sign here with your finger')), pad,
        el('div.go', {}, el('button.main.plain', { onclick: () => done({ photo: true }) }, icon('picture'), t('من صورة', 'From a photo')), el('button.main', { 'data-action': 'signed', onclick: () => any ? done({ data: crop(), fresh: true }) : toast(t('وقّع الأول.', 'Sign first.')) }, t('تمام', 'OK')))];
    });
    if (!answer) return null;
    if (answer.photo) { const [f] = await choose({ accept: ['.png', '.jpg', '.jpeg', '.webp'] }); return f && { file: f, photo: true }; }
    if (answer.fresh) keep('signature', answer.data); const bytes = from64(answer.data); return { file: { name: 'signature.png', size: bytes.length, bytes: async () => bytes } };
  }
  overview();
}
