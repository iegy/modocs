// The tools run here, beside the page, so the screen never freezes.
import { loadPyodide } from './python/pyodide.mjs';
import * as engines from './engines.js';
import * as keep from './keep.js';

let py, phone;
const say = (stage, extra) => postMessage({ stage, ...extra });
const read = async path => { const reply = await fetch(new URL(path, import.meta.url)); if (!reply.ok) throw new Error(`${path}: ${reply.status}`); return new Uint8Array(await reply.arrayBuffer()); };

async function start() {
  const packs = JSON.parse(new TextDecoder().decode(await read('python/packages.json')));
  say('start', { fraction: 0.05 });
  const wheels = packs.map(name => read(`python/${name}`));
  py = await loadPyodide({ indexURL: new URL('./python/', import.meta.url).href });
  const site = py.runPython('import site; site.getsitepackages()[0]');
  let done = 0;
  for (const wheel of wheels) { py.unpackArchive(await wheel, 'zip', { extractDir: site }); say('start', { fraction: 0.3 + 0.4 * ++done / wheels.length }); }
  py.FS.mkdirTree('/tools'); py.unpackArchive(await read('python/tools.zip'), 'zip', { extractDir: '/tools' });
  py.runPython('import sys; sys.path[:0] = ["/tools"]');
  phone = py.pyimport('phone');
  say('start', { fraction: 0.8 });
  return JSON.parse(phone.start((fraction, note) => say('work', { fraction, note }), engines, py.FS));
}

const ready = start();
ready.catch(() => { });

// The larger engines are loaded the first time a tool needs one.
const lasting = name => /^(vault|versions)\./.test(name);
const prepare = (name, params, files = 1) => lasting(name) ? keep.load(py.FS, params?.id) : /^scan\.(searchable|text)/.test(name) ? engines.prepareScan(params?.language || 'ara+eng') : /^(archive\.|file\.backup)/.test(name) ? engines.prepareArchive(4 * files + 2) : null;

const actions = {
  ready: () => ready,
  put({ name, bytes }) { const path = phone.place(name); py.FS.writeFile(path, bytes); return path; },
  async run(request) { await prepare(request.tool, request.params, request.inputs.length); return JSON.parse(phone.run(JSON.stringify(request))); },
  async call(request) { await prepare(request.name, request.args); try { return JSON.parse(phone.call(JSON.stringify(request))); } finally { if (lasting(request.name)) await keep.flush(); } },
  putAt({ path, bytes }) { py.FS.mkdirTree(path.slice(0, path.lastIndexOf('/'))); py.FS.writeFile(path, bytes); },
  read: ({ path }) => py.FS.readFile(path),
  forget({ path }) { phone.forget(path); },
};

onmessage = async ({ data }) => {
  try {
    await ready;
    const value = await actions[data.action](data);
    postMessage({ id: data.id, value }, value instanceof Uint8Array ? [value.buffer] : []);
  } catch (error) {
    postMessage({ id: data.id, failure: String(error).slice(-600) });
  }
};
