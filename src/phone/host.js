// The phone itself: choosing, saving, opening and sharing files. In a plain browser the same calls use what a browser has.
const native = window.MoDocsPhone;
const waiting = new Map();
let next = 0;
window.fromPhone = (id, value, failure) => { const { done, fail } = waiting.get(id) ?? {}; waiting.delete(id); failure ? fail?.(new Error(failure)) : done?.(value); };
const ask = (action, args = {}) => new Promise((done, fail) => { const id = ++next; waiting.set(id, { done, fail }); native.call(id, action, JSON.stringify(args)); });

const fetched = async url => { const reply = await fetch(url); if (!reply.ok) throw new Error(url); return new Uint8Array(await reply.arrayBuffer()); };
const incoming = item => ({ ...item, bytes: () => fetched(item.url) });

function base64(bytes) {
  let text = '';
  for (let i = 0; i < bytes.length; i += 0x8000) text += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(text);
}

const browser = {
  pick: ({ accept, many }) => new Promise(done => {
    const input = Object.assign(document.createElement('input'), { type: 'file', multiple: !!many, accept: accept?.includes('*') ? '' : accept?.join(',') ?? '' });
    input.onchange = () => done([...input.files].map(f => ({ name: f.name, size: f.size, uri: '', bytes: async () => new Uint8Array(await f.arrayBuffer()) })));
    input.oncancel = () => done([]);
    input.dataset.testid = 'file'; input.hidden = true; document.body.append(input); input.click(); setTimeout(() => input.remove(), 60000);
  }),
  folder: () => new Promise(done => {
    const input = Object.assign(document.createElement('input'), { type: 'file', webkitdirectory: true });
    input.onchange = () => done({ name: input.files[0]?.webkitRelativePath.split('/')[0], files: [...input.files].map(f => ({ name: f.name, path: f.webkitRelativePath.split('/').slice(1).join('/'), size: f.size, uri: '', bytes: async () => new Uint8Array(await f.arrayBuffer()) })) });
    input.oncancel = () => done({ files: [] }); input.hidden = true; document.body.append(input); input.click(); setTimeout(() => input.remove(), 60000);
  }),
  save: async (name, bytes) => { const url = URL.createObjectURL(new Blob([bytes])); Object.assign(document.createElement('a'), { href: url, download: name }).click(); setTimeout(() => URL.revokeObjectURL(url), 30000); return { uri: '', name }; },
};

export const host = {
  native: !!native,
  vibrate(ms) { try { native ? native.vibrate(ms) : navigator.vibrate?.(ms); } catch { } },
  pick: async options => native ? (await ask('pick', options)).map(incoming) : browser.pick(options),
  folder: async () => { if (!native) return browser.folder(); const got = await ask('folder'); return { ...got, files: got.files.map(incoming) }; },
  camera: async () => native ? (await ask('camera')).map(incoming) : browser.pick({ accept: ['image/*'], many: true }),
  // A result goes to Downloads/MoDocs in pieces, because the bridge carries text only.
  async save(name, bytes, folder = '') {
    if (!native) return browser.save(name, bytes);
    const { ticket } = await ask('saveStart', { name, folder });
    for (let at = 0; at < bytes.length; at += 768 * 1024) await ask('savePart', { ticket, data: base64(bytes.subarray(at, at + 768 * 1024)) });
    return incoming(await ask('saveEnd', { ticket }));
  },
  // Saving once more into a file this application made since it started. The phone refuses any other file.
  async saveAgain(file, bytes) {
    if (!native) return browser.save(file.name, bytes);
    const { ticket } = await ask('saveAgain', { uri: file.uri });
    for (let at = 0; at < bytes.length; at += 768 * 1024) await ask('savePart', { ticket, data: base64(bytes.subarray(at, at + 768 * 1024)) });
    return incoming(await ask('saveEnd', { ticket }));
  },
  open: uri => native ? ask('open', { uri }) : Promise.reject(new Error('browser')),
  convert: async (uri, format, name) => incoming(await ask('convert', { uri, format, name })),
  share: uris => native ? ask('share', { uris }) : Promise.reject(new Error('browser')),
  create: (kind, name) => native ? ask('create', { kind, name }) : Promise.reject(new Error('browser')),
  version: async () => native ? ask('version') : '',
  recent: async () => native ? (await ask('recent')).map(incoming) : [],
  forget: uri => native ? ask('forget', { uri }) : Promise.resolve(),
  given: async () => native ? (await ask('given')).map(incoming) : [],
  addresses: () => ask('addresses'),
  room: (action = '', args = {}) => ask('room' + action, args),
  look: (dark, lang, back) => native && ask('look', { dark, lang, back }),
};
