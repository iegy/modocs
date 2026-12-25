// Calls into the worker that holds the tools.
import { host } from './host.js';
import { lang } from './ui.js';
export const byApplication = key => key === 'convert.office_pdf' || key === 'convert.office';
let worker, next = 0, open, ready;
const watchers = new Set();
export const watch = f => { watchers.add(f); return () => watchers.delete(f); };

function begin() {
  open = new Map(); worker = new Worker(new URL('./worker.js', import.meta.url), { type: 'module' });
  worker.onmessage = ({ data }) => {
    if (data.stage) { watchers.forEach(f => f(data)); return; }
    const { done, fail } = open.get(data.id) ?? {}; open.delete(data.id);
    data.failure ? fail?.(new Error(data.failure)) : done?.(data.value);
  };
  worker.onerror = event => { for (const { fail } of open.values()) fail(new Error(event.message ?? 'worker')); open.clear(); ready = null; };
  // A plain browser has no document engine for these two.
  ready = send('ready').then(m => ({ ...m, tools: m.tools.filter(x => host.native || !byApplication(x.key)) }));
}
const send = (action, extra, transfer = []) => new Promise((done, fail) => { const id = ++next; open.set(id, { done, fail }); worker.postMessage({ id, action, ...extra }, transfer); });
export const start = () => { if (!ready) begin(); return ready; };
// Stopping means ending the worker: the tools have one thread, so a message could not reach them.
export const cancel = () => { worker?.terminate(); for (const { fail } of open?.values() ?? []) fail(new Error('stopped')); ready = null; watchers.clear(); };

const answer = reply => { if (!reply.ok) throw Object.assign(new Error(reply[lang()]), { told: true }); return reply.value; };
export async function put(file) { await start(); const bytes = await file.bytes(); return send('put', { name: file.name, bytes }, [bytes.buffer]); }
export async function putAt(path, bytes) { await start(); return send('putAt', { path, bytes }, [bytes.buffer]); }
export const run = async (tool, inputs, params) => { await start(); return answer(await send('run', { tool, inputs, params, batch: String(Date.now()) })); };
export const api = async (name, args) => { await start(); return answer(await send('call', { name, args })); };
export const read = path => send('read', { path });
export const forget = path => send('forget', { path });
export async function picture(path) { const url = URL.createObjectURL(new Blob([await read(path)])); return url; }
