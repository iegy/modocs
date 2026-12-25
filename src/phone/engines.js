// Text recognition and archives: the same open-source engines the computer uses, built for a browser.
const here = import.meta.url;
const bytes = async path => { const reply = await fetch(new URL(path, here)); if (!reply.ok) throw new Error(`${path}: ${reply.status}`); return new Uint8Array(await reply.arrayBuffer()); };

let recogniser, language, seven, sevenModule;

export async function prepareScan(wanted) {
  if (!recogniser) {
    const { default: core } = await import('./engines/tesseract.js');
    recogniser = await core({ wasmBinary: await bytes('engines/tesseract.wasm'), print() { }, printErr() { } });
    recogniser.FS.mkdir('/data'); recogniser.FS.writeFile('/data/pdf.ttf', await bytes('engines/pdf.ttf')); recogniser.ready = new Set();
  }
  for (const code of wanted.split('+')) if (!recogniser.ready.has(code)) { recogniser.FS.writeFile(`/data/${code}.traineddata`, await bytes(`engines/${code}.traineddata`)); recogniser.ready.add(code); }
}

/** Reads one picture. Python calls this, so it answers at once: { text, pdf }. */
export function recognise(picture, wanted, dpi, withPdf) {
  const T = recogniser, FS = T.FS; FS.writeFile('/input', picture.toJs ? picture.toJs() : picture);
  if (language?.name !== wanted) { language?.api.End(); const api = new T.TessBaseAPI(); if (api.Init('/data', wanted, 1)) throw new Error('language'); language = { name: wanted, api }; }
  const { api } = language; api.SetVariable('textord_noise_rejrows', '0'); api.SetVariable('user_defined_dpi', String(dpi)); api.SetPageSegMode(3);
  try {
    if (api.SetImageFile(0, 0)) throw new Error('picture');
    if (api.Recognize(null)) throw new Error('recognition');
    const text = api.GetUTF8Text(); let pdf = null;
    if (withPdf) {
      const out = new T.TessPDFRenderer('/out', '/data', false); out.BeginDocument('MoDocs'); out.AddImage(api); out.EndDocument(); T._free?.(out);
      pdf = FS.readFile('/out.pdf'); FS.unlink('/out.pdf');
    }
    return { text, pdf };
  } finally { api.Clear(); FS.unlink('/input'); }
}

// An engine runs one command and is then thrown away. Starting one takes a moment, and Python cannot wait, so they stand ready.
const shelf = [];
export async function prepareArchive(wanted) {
  if (!seven) { seven = (await import('./engines/7zz.js')).default; sevenModule = await WebAssembly.compile(await bytes('engines/7zz.wasm')); }
  while (shelf.length < wanted) {
    const run = { typed: [], at: 0, out: [], code: 0 };
    run.engine = await seven({ stdin: () => run.at < run.typed.length ? run.typed[run.at++] : null, stdout: c => { run.out.push(c); }, stderr: c => { run.out.push(c); }, quit: status => { run.code = status; throw { status, name: 'ExitStatus' }; },
      instantiateWasm: (imports, done) => { WebAssembly.instantiate(sevenModule, imports).then(instance => done(instance, sevenModule)); return {}; } });
    shelf.push(run);
  }
}

const folderOf = path => path.slice(0, path.lastIndexOf('/')) || '/';
const inside = (FS, path, use) => { for (const name of FS.readdir(path)) { if (name === '.' || name === '..') continue; const full = `${path === '/' ? '' : path}/${name}`, mode = FS.lstat(full).mode; FS.isLink(mode) ? use(full, 'link') : FS.isDir(mode) ? (use(full, 'folder'), inside(FS, full, use)) : use(full, 'file'); } };

/** One 7-Zip command in an engine of its own. Files are lent to it from the tools' folder, and what it makes is taken back. */
export function archive(from, args, password, cwd, lend) {
  const run = shelf.pop(); if (!run) throw new Error('No archive engine is ready');
  const { FS } = run.engine, given = new Map(); run.typed = new TextEncoder().encode(`${password}\n${password}\n`);
  const copy = path => { const { mode, mtime } = from.stat(path); if (from.isDir(mode)) { FS.mkdirTree(path); inside(from, path, (p, kind) => kind === 'folder' ? FS.mkdirTree(p) : kind === 'file' && copy(p)); return; } FS.mkdirTree(folderOf(path)); FS.writeFile(path, from.readFile(path), { canOwn: true }); FS.utime(path, +mtime, +mtime); given.set(path, FS.stat(path).mtime.getTime()); };
  for (const path of lend) copy(path);
  FS.mkdirTree(cwd); FS.chdir(cwd);
  try { const got = run.engine.callMain(args); if (typeof got === 'number') run.code = got; } catch (stop) { if (stop?.name !== 'ExitStatus') throw stop; run.code = stop.status; }
  const back = path => { if (given.get(path) === FS.stat(path).mtime.getTime()) return; from.mkdirTree(folderOf(path)); from.writeFile(path, FS.readFile(path), { canOwn: true }); };
  if (FS.analyzePath('/work').exists) inside(FS, '/work', (path, kind) => { if (kind === 'folder') from.mkdirTree(path); else if (kind === 'file') back(path); else { from.mkdirTree(folderOf(path)); from.symlink(FS.readlink(path), path); } });
  for (const path of given.keys()) if (!FS.analyzePath(path).exists && from.analyzePath(path).exists) from.unlink(path);
  return { code: run.code, text: new TextDecoder().decode(new Uint8Array(run.out)) };
}
