// Loaded first in each page of TMO Studio. The Studio looks for this object to learn that an application holds it.
if (parent !== window && parent.modocsStudio) window.__TAURI__ = { core: { invoke: (command, data, options) => parent.modocsStudio(command, data, options) }, event: { listen: async () => () => { } } };
