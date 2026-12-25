// Mo Drop — Powered by Jisr: this phone opens a private room, and a browser on the same Wi-Fi joins it.
import * as engine from './engine.js';
import { host } from './host.js';
import { choose } from './tools.js';
import { ask, busy, el, fileBadge, go, head, icon, num, sheet, show, size, t, toast, told } from './ui.js';

const guard = f => async (...a) => { try { return await f(...a); } catch (e) { if (e.message !== 'stopped') { console.error(e); toast(told(e)); } } };
const bar = (done, all) => el('div.meter', { style: 'margin-top:6px' }, el('i', { style: `width:${all ? Math.round(done / all * 100) : 100}%` }));

function drawCode(rows) {
  const edge = 4, n = rows.length + edge * 2, scale = 8, canvas = el('canvas', { width: n * scale, height: n * scale, role: 'img', 'aria-label': t('كود الدخول', 'The code to join'), 'data-code': '1', style: 'width:min(68vw,270px);border-radius:16px;display:block;margin:0 auto' }), pen = canvas.getContext('2d');
  pen.fillStyle = '#fff'; pen.fillRect(0, 0, n * scale, n * scale); pen.fillStyle = '#121e50';
  rows.forEach((row, y) => [...row].forEach((cell, x) => cell === '1' && pen.fillRect((x + edge) * scale, (y + edge) * scale, scale, scale)));
  return canvas;
}

export async function room() {
  let running = true, fingerprint = '', shownLink = '', shownState = '', asking = false;
  const now = await host.room();
  if (!now.closed) return live(now);
  const places = await host.addresses(); let place = places[0];
  if (!places.length) return show([head('Mo Drop'), el('div.done', { style: 'color:var(--soft)' }, icon('wifi')), el('p.report', {}, t('وصّل الموبايل بشبكة واي فاي، أو شغّل نقطة الاتصال (Hotspot) بتاعته ووصّل الجهاز التاني عليها. مش محتاج إنترنت.', 'Connect this phone to Wi-Fi, or turn on its hotspot and connect the other device to it. The internet is not needed.')), el('div.go', {}, el('button.main', { onclick: () => go('#drop') }, icon('turn'), t('جرّب تاني', 'Try again')))]);
  show([head('Mo Drop'), el('div.done', { style: 'color:var(--brand)' }, icon('wifi')),
    el('p.report', {}, t('افتح غرفة خاصة، وصوّر الكود من الجهاز التاني وهو على نفس الواي فاي. تبعت له ويبعت لك من المتصفح، من غير تطبيق ومن غير إنترنت.', 'Open a private room and scan the code with the other device on the same Wi-Fi. You exchange files in its browser, with no application and no internet.')),
    places.length > 1 && el('div.field', {}, el('span.label', {}, t('الشبكة', 'Network')), el('div.chips', {}, places.map(p => el('button', { 'aria-pressed': String(p === place), onclick: e => { place = p; e.target.parentNode.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b === e.target)); } }, el('bdi', {}, p))))),
    el('div.go', {}, el('button.main', { 'data-action': 'start', onclick: guard(async () => {
      const made = await busy(t('فتح الغرفة', 'Opening the room'), async () => { const c = await engine.api('phone.certificate', { host: place }); fingerprint = c.fingerprint; return host.room('Start', { host: place, pem: c.pem }); }, engine);
      live(made);
    }) }, icon('wifi'), t('افتح الغرفة', 'Open the room')))]);

  function live(first) {
    const code = el('div'), guests = el('div'), files = el('div'), left = el('p.hint', { style: 'text-align:center' });
    const send = guard(async () => {
      const chosen = await choose({ accept: ['*'], many: true }); if (!chosen.length) return;
      await busy(t('تجهيز الملفات', 'Preparing the files'), async () => { for (const f of chosen) await host.room('Offer', { uri: f.uri }); }, { watch: () => () => { } }); await tick();
    });
    const stop = guard(async () => { if (await ask(t('تقفل الغرفة؟', 'Close the room?'), t('الجهاز التاني هيتفصل. الملفات اللي وصلت كاملة محفوظة.', 'The other device is disconnected. Files that arrived complete are kept.'), t('اقفل', 'Close'))) { running = false; await host.room('Stop'); go('#home'); } });
    show([head('Mo Drop'), code, guests, el('button.main.plain', { 'data-action': 'offer', style: 'width:100%;margin:6px 0 12px', onclick: send }, icon('plus'), t('ابعت ملفات', 'Send files')), files, left, el('div.go', {}, el('button.main.danger', { 'data-action': 'stop', onclick: stop }, t('اقفل الغرفة', 'Close the room')))], () => { running = false; });
    draw(first); (async () => { while (running) { await new Promise(r => setTimeout(r, 1000)); if (running && !document.hidden) await tick().catch(() => { }); } })();
    async function tick() { const s = await host.room(); if (!running) return; if (s.closed) { running = false; toast(t('الغرفة اتقفلت.', 'The room is closed.')); return go('#home'); } await draw(s); }
    async function draw(s) {
      left.textContent = t(`الغرفة بتتقفل لوحدها بعد ${num(Math.ceil(s.left / 60))} دقيقة من غير استعمال. خلي الشاشة مفتوحة.`, `The room closes by itself after ${num(Math.ceil(s.left / 60))} minutes without use. Keep the screen on.`);
      const allowed = s.guests.filter(g => g.state === 'allowed'), waits = s.guests.find(g => g.state === 'waiting');
      if (allowed.length) { if (shownLink !== 'in') { shownLink = 'in'; code.replaceChildren(); } }
      else if (shownLink !== s.link) {
        shownLink = s.link; const rows = await engine.api('phone.code', { text: s.link });
        code.replaceChildren(el('div.report', { style: 'text-align:center' }, drawCode(rows), el('div', { style: 'margin:12px 0 0' }, t('صوّر الكود بكاميرا الجهاز التاني، أو افتح في المتصفح:', 'Scan the code with the other device, or open in a browser:')), el('b', { dir: 'ltr', 'data-url': s.url, style: 'user-select:text;-webkit-user-select:text;overflow-wrap:anywhere' }, s.url), el('div', { style: 'margin:8px 0 0' }, t('واكتب الرقم', 'and type')), el('b', { dir: 'ltr', 'data-pin': s.pin, style: 'font-size:32px;letter-spacing:6px' }, s.pin),
          el('div.hint', { style: 'margin:8px 0 0' }, t('المتصفح هيقول إن الاتصال غير موثوق، لأن الشهادة معمولة على موبايلك دلوقتي ومش من شركة. كمّل عادي.', 'The browser warns about the connection, because this phone made its certificate just now and no company did. Continue.')), fingerprint && el('details', {}, el('summary.hint', {}, t('بصمة الشهادة', 'Certificate fingerprint')), el('small', { dir: 'ltr', style: 'overflow-wrap:anywhere' }, fingerprint))));
      }
      if (waits && !asking) {
        asking = true;
        sheet(t('جهاز عايز يدخل', 'A device wants to join'), done => [el('p', { style: 'margin:0 4px 16px' }, el('bdi', {}, `${waits.kind} · ${waits.address}`)), el('div.go', {}, el('button.main.plain', { 'data-action': 'refuse', onclick: () => done(false) }, t('ارفض', 'Refuse')), el('button.main', { 'data-action': 'allow', onclick: () => done(true) }, t('اسمح', 'Allow')))], { fixed: true })
          .then(async yes => { if (yes != null) await host.room('Allow', { id: waits.id, yes }); }).catch(() => { }).finally(() => { asking = false; });
      }
      const state = JSON.stringify([s.guests, s.offers, s.incoming, s.received]); if (state === shownState) return; shownState = state;
      guests.replaceChildren(...allowed.map(g => el('div.row', { 'data-guest': g.id }, icon('done'), el('span.grow', {}, el('b', {}, t('متصل', 'Connected')), el('small', { dir: 'ltr' }, `${g.kind} · ${g.address}`)))));
      const line = (f, note, extra, ...more) => el('div.row', extra, fileBadge(f.name), el('span.grow', {}, el('b', {}, f.name), el('small', {}, note), ...more));
      files.replaceChildren(
        ...s.incoming.map(f => line(f, t(`بيوصل… ${size(f.done)} من ${size(f.size)}`, `Arriving… ${size(f.done)} of ${size(f.size)}`), {}, bar(f.done, f.size))),
        ...s.received.map(f => el('button.row', { 'data-received': f.name, onclick: guard(async () => document.dispatchEvent(new CustomEvent('open-result', { detail: { ...f, bytes: async () => new Uint8Array(await (await fetch(f.url)).arrayBuffer()) } }))) }, fileBadge(f.name), el('span.grow', {}, el('b', {}, f.name), el('small', {}, t(`وصل كامل · ${size(f.size)} · في التنزيلات`, `Arrived complete · ${size(f.size)} · in Downloads`))))),
        ...s.offers.map(f => { const row = line(f, f.sent >= f.size ? t(`نزّله · ${size(f.size)}`, `Downloaded · ${size(f.size)}`) : f.sent ? t(`بينزل… ${size(f.sent)} من ${size(f.size)}`, `Downloading… ${size(f.sent)} of ${size(f.size)}`) : t(`جاهز للتنزيل · ${size(f.size)}`, `Ready to download · ${size(f.size)}`), { 'data-offer': f.name }, f.sent > 0 && f.sent < f.size && bar(f.sent, f.size)); row.append(el('button.round', { 'aria-label': t('شيل', 'Remove'), onclick: guard(async () => { await host.room('Withdraw', { id: f.id }); await tick(); }) }, icon('close'))); return row; }));
    }
  }
}
