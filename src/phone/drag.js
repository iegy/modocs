// One way to drag with a finger, used by every list and grid.
import { host } from './host.js';

// Hold an item, or touch its grip, then move it. Its neighbours make room as it passes.
export function sortable(box, onMove, { hold = 260 } = {}) {
  let item, order, spots, start, point, timer, pointer, scroll, ghost;
  const items = () => [...box.children].filter(c => c.matches('[data-drag]'));
  const edge = box.closest('#view, .sheet') ?? document.scrollingElement;

  function lift(target, event) {
    item = target; order = items(); start = { x: event.clientX, y: event.clientY, top: edge.scrollTop, at: order.indexOf(item) };
    spots = order.map(n => { const r = n.getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height }; });
    item.classList.add('lifted'); box.classList.add('dragging'); order.forEach(n => n !== item && n.classList.add('settle'));
    ghost = start.at; host.vibrate(18); item.setPointerCapture?.(pointer); document.addEventListener('touchmove', block, { passive: false }); scroll = requestAnimationFrame(drift);
  }
  const block = event => event.preventDefault();

  function follow() {
    const moved = edge.scrollTop - start.top, dx = point.x - start.x, dy = point.y - start.y + moved, own = spots[start.at];
    item.style.transform = `translate(${dx}px, ${dy}px)`;
    const cx = own.x + own.w / 2 + dx, cy = own.y + own.h / 2 + dy;
    let near = 0, best = Infinity;
    spots.forEach((s, n) => { const d = (s.x + s.w / 2 - cx) ** 2 + (s.y + s.h / 2 - cy) ** 2; if (d < best) { best = d; near = n; } });
    if (near === ghost) return;
    ghost = near; host.vibrate(6);
    order.forEach((n, i) => {
      if (n === item) return;
      const to = i > start.at && i <= ghost ? i - 1 : i < start.at && i >= ghost ? i + 1 : i;
      n.style.transform = to === i ? '' : `translate(${spots[to].x - spots[i].x}px, ${spots[to].y - spots[i].y}px)`;
    });
  }

  // Near the top or bottom the list scrolls by itself, faster the closer the finger is to the edge.
  function drift() {
    if (!item) return;
    const area = edge.getBoundingClientRect(), up = area.top + 90 - point.y, down = point.y - area.bottom + 90;
    const by = up > 0 ? -up / 7 : down > 0 ? down / 7 : 0;
    if (by) { edge.scrollTop += by; follow(); }
    scroll = requestAnimationFrame(drift);
  }

  function drop(keep) {
    clearTimeout(timer); timer = null;
    if (!item) return;
    cancelAnimationFrame(scroll); document.removeEventListener('touchmove', block);
    const from = start.at, to = keep ? ghost : from, node = item; item = null;
    order.forEach(n => { n.classList.remove('settle', 'lifted'); n.style.transform = ''; }); box.classList.remove('dragging');
    box.addEventListener('click', stop, { capture: true, once: true }); setTimeout(() => box.removeEventListener('click', stop, { capture: true }), 60);
    if (to !== from) { const others = order.filter(n => n !== node); others[to] ? box.insertBefore(node, others[to]) : others.at(-1).after(node); host.vibrate(12); onMove(from, to); }
  }
  const stop = event => { event.stopPropagation(); event.preventDefault(); };

  box.addEventListener('pointerdown', event => {
    const target = event.target.closest('[data-drag]');
    if (!target || target.parentElement !== box || item || event.button) return;
    pointer = event.pointerId; point = { x: event.clientX, y: event.clientY };
    if (event.target.closest('.grip')) { event.preventDefault(); lift(target, event); }
    else if (!event.target.closest('button, input')) timer = setTimeout(() => lift(target, event), hold);
    else if (target.matches('button')) timer = setTimeout(() => lift(target, event), hold);
  });
  addEventListener('pointermove', event => {
    if (event.pointerId !== pointer) return;
    if (timer && !item && Math.hypot(event.clientX - point.x, event.clientY - point.y) > 9) { clearTimeout(timer); timer = null; }
    if (item) { point = { x: event.clientX, y: event.clientY }; follow(); }
  });
  addEventListener('pointerup', event => event.pointerId === pointer && drop(true));
  addEventListener('pointercancel', event => event.pointerId === pointer && drop(false));
  box.addEventListener('contextmenu', event => event.preventDefault());
  // The same moves without dragging, for a keyboard or a screen reader.
  box.addEventListener('keydown', event => {
    const target = event.target.closest('[data-drag]'), step = { ArrowUp: -1, ArrowDown: 1 }[event.key];
    if (!target || !step || !event.altKey) return;
    const all = items(), from = all.indexOf(target), to = from + step;
    if (to < 0 || to >= all.length) return;
    event.preventDefault(); step > 0 ? all[to].after(target) : all[to].before(target); target.focus(); onMove(from, to);
  });
}

// One finger moves the piece. Its corner, or two fingers, change its size.
export function movable(piece, stage, { ratio = true, least = 24, changed = () => { } } = {}) {
  const fingers = new Map(); let base;
  const box = () => ({ x: piece.offsetLeft, y: piece.offsetTop, w: piece.offsetWidth, h: piece.offsetHeight });
  const put = b => {
    const W = stage.clientWidth, H = stage.clientHeight;
    b.w = Math.max(least, Math.min(b.w, W)); if (ratio) b.h = b.w / base.box.w * base.box.h;
    b.x = Math.max(-b.w * .3, Math.min(b.x, W - b.w * .7)); b.y = Math.max(-b.h * .3, Math.min(b.y, H - b.h * .7));
    piece.style.left = b.x + 'px'; piece.style.top = b.y + 'px'; piece.style.width = b.w + 'px'; if (!piece.dataset.text) piece.style.height = b.h + 'px'; changed(b);
  };
  const begin = () => { base = { box: box(), at: [...fingers.values()].map(f => ({ ...f })) }; };
  piece.addEventListener('pointerdown', event => {
    event.preventDefault(); event.stopPropagation(); piece.setPointerCapture(event.pointerId);
    fingers.set(event.pointerId, { x: event.clientX, y: event.clientY, corner: !!event.target.closest('.corner') }); begin(); host.vibrate(8);
  });
  piece.addEventListener('pointermove', event => {
    const finger = fingers.get(event.pointerId); if (!finger) return;
    finger.x = event.clientX; finger.y = event.clientY;
    const now = [...fingers.values()], b = { ...base.box };
    if (now.length > 1) {
      const span = (p, q) => Math.hypot(p.x - q.x, p.y - q.y), grow = span(now[0], now[1]) / Math.max(1, span(base.at[0], base.at[1]));
      b.w *= grow; b.x -= (b.w - base.box.w) / 2; b.y -= (b.w - base.box.w) / 2 * base.box.h / base.box.w;
    } else if (finger.corner) { b.w += finger.x - base.at[0].x; b.h += finger.y - base.at[0].y; } else { b.x += finger.x - base.at[0].x; b.y += finger.y - base.at[0].y; }
    put(b);
  });
  const end = event => { fingers.delete(event.pointerId); if (fingers.size) begin(); };
  piece.addEventListener('pointerup', end); piece.addEventListener('pointercancel', end);
}
