// The vault and the earlier versions, kept in this application's private storage between runs.
// Small files are read when needed. A large sealed file is only a name here until something asks for it.
const BASE = '/keep', SMALL = 256 * 1024;
const known = new Map();
let FS, home;

const split = path => path.slice(BASE.length + 1).split('/');
async function folder(parts, create) { let at = home; for (const part of parts) at = await at.getDirectoryHandle(part, { create }); return at; }
const stamp = path => { const s = FS.stat(path); return `${s.mtime.getTime()}:${s.size}`; };
const place = (path, bytes, lazy) => { FS.writeFile(path, bytes, { canOwn: true }); known.set(path, { stamp: stamp(path), lazy }); };

async function* walk(at, path) { for await (const [name, handle] of at.entries()) { const full = `${path}/${name}`; if (handle.kind === 'directory') { yield [full, null]; yield* walk(handle, full); } else yield [full, handle]; } }
const content = async handle => new Uint8Array(await (await handle.getFile()).arrayBuffer());

/** Brings the stored names in, and the one large file whose name contains `need`. */
export async function load(fs, need) {
  if (!home) {
    FS = fs; FS.mkdirTree(BASE); home = await (await navigator.storage.getDirectory()).getDirectoryHandle('modocs', { create: true });
    navigator.storage.persist?.().catch(() => { });
    for await (const [path, handle] of walk(home, BASE)) {
      if (!handle) { FS.mkdirTree(path); continue; }
      if (path.endsWith('.part')) { await (await folder(split(path).slice(0, -1))).removeEntry(split(path).at(-1)); continue; }
      const big = (await handle.getFile()).size > SMALL; place(path, big ? new Uint8Array() : await content(handle), big);
    }
  }
  if (need) for (const [path, note] of known) if (note.lazy && path.includes(need)) { const parts = split(path); place(path, await content(await (await folder(parts.slice(0, -1))).getFileHandle(parts.at(-1))), false); }
}

async function store(path) {
  const parts = split(path), at = await folder(parts.slice(0, -1), true), name = parts.at(-1), part = await at.getFileHandle(name + '.part', { create: true });
  const out = await part.createSyncAccessHandle(); try { out.truncate(0); out.write(FS.readFile(path), { at: 0 }); out.flush(); } finally { out.close(); }
  // The name changes hands only after the whole file is written, so a sudden stop leaves the earlier one.
  await part.move(at, name);
}

/** Writes what changed: sealed files first, then the lists that mention them, then removals. */
export async function flush() {
  if (!home) return;
  const now = [], look = at => { for (const name of FS.readdir(at)) if (name !== '.' && name !== '..') { const full = `${at}/${name}`; FS.isDir(FS.stat(full).mode) ? look(full) : now.push(full); } }; look(BASE);
  const list = path => /\.(json|bin|new)$/.test(path);
  for (const path of now.filter(p => known.get(p)?.stamp !== stamp(p)).sort((a, b) => list(a) - list(b))) { await store(path); known.set(path, { stamp: stamp(path), lazy: false }); }
  for (const path of [...known.keys()]) if (!now.includes(path)) { const parts = split(path); known.delete(path); await (await folder(parts.slice(0, -1))).removeEntry(parts.at(-1)).catch(() => { }); }
  for (const [path, note] of known) if (!note.lazy && FS.stat(path).size > SMALL) place(path, new Uint8Array(), true);
}
