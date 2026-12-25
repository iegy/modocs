// TMO Studio, the owner's own editor and viewer for .tmo documents, inside the phone application.
import { host } from './host.js';
import { ask, el, head, lang, show, t } from './ui.js';

let pending = [], saved = [], frame;
const bytes = data => ArrayBuffer.isView(data) ? new Uint8Array(data.buffer, data.byteOffset, data.byteLength) : new Uint8Array(data);

// The same small set of host functions the Studio has on a computer. studio-bridge.js hands its calls to this one.
window.modocsStudio = async (command, data, { headers = {} } = {}) => {
  if (command === 'take_pending') return pending.map((f, n) => `${n}/${f.name}`);
  if (command === 'read_file') { const file = pending[Number(data.path.split('/')[0])]; const all = await file.bytes(); return all.buffer.slice(all.byteOffset, all.byteOffset + all.byteLength); }
  if (command === 'save_file') { const file = await host.save(decodeURIComponent(headers['x-file-name']), bytes(data)); return saved.push(file) - 1; }
  if (command === 'save_again') { const n = Number(headers['x-file']), file = saved[n]; if (!file) throw new Error('x-file'); saved[n] = await host.saveAgain(file, bytes(data)); return null; }
  if (command === 'open_link') { if (/^(https?|mailto):/.test(data.url)) window.open(data.url, '_blank'); return null; }
  throw new Error(command);
};

export function studio(file) {
  pending = file ? [file] : []; saved = [];
  frame = el('iframe', { src: `studio/${file ? 'view' : 'create'}.html?lang=${lang()}`, title: 'TMO Studio', 'data-studio': '1', style: 'flex:1;width:100%;border:0;background:var(--card)' });
  const box = el('div', { style: 'position:fixed;inset:0;z-index:5;background:var(--paper);display:flex;flex-direction:column' }, el('div', { style: 'padding:4px 12px' }, Object.assign(head('TMO Studio', el('small.hint', {}, t('الحفظ في التنزيلات', 'Saves to Downloads'))), { style: 'margin:0' })), frame);
  show([box], () => { frame = null; pending = []; });
}
// Leaving asks first when the Studio holds words that were not saved.
export async function leaveStudio() {
  if (!frame) return true;
  const free = frame.contentWindow.dispatchEvent(new frame.contentWindow.Event('beforeunload', { cancelable: true }));
  return free || await ask(t('تخرج من غير حفظ؟', 'Leave without saving?'), t('فيه تعديلات في مستند TMO لسه ما اتحفظتش.', 'The TMO document has changes that were not saved.'), t('اخرج', 'Leave'), true);
}
export const inStudio = () => !!frame;
