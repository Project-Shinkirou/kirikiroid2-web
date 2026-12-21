importScripts('./vlfs-worker.js', './files.js')
self.onmessage = async ({data}) => {
  try {
    mountFiles(data)
    self.Module = {
      noInitialRun: true,
      canvas: new OffscreenCanvas(4, 4),
      locateFile: name => new URL(name, location.href).href,
      onAbort: message => postMessage({error: String(message)}),
      onRuntimeInitialized() {
        postMessage({memory: wasmMemory, tick: typeof Module._krkr2_main_loop_tick === 'function'})
      }
    }
    self.onunhandledrejection = event => postMessage({error: String(event.reason)})
    importScripts('./index.js')
  } catch (error) { postMessage({error: String(error)}) }
}
