// Run the same production main in a dedicated Worker, without a DOM shim.
if (self.name === 'em-pthread') {
  importScripts('./index.js')
} else {
  self.onunhandledrejection = event => postMessage({error:String(event.reason), stack:event.reason?.stack})
  async function boot() {
    importScripts('./vlfs-worker.js')
    const {frameOwner} = await import('./frame.js')
    await VLFS.init()
    await VLFS.registerZipBlob(await (await fetch('assets.zip')).blob(), {stripPrefix:''})
    VLFS.registerOverlayFile('/game/startup.tjs',
      new Uint8Array(await (await fetch('startup.tjs')).arrayBuffer()))
    const owner = frameOwner(await (await fetch('index.wasm')).arrayBuffer())
    self.Module = {
      canvas:new OffscreenCanvas(640,480), noExitRuntime:true,
      preRun:[() => FS.mkdir('/savedata')], instantiateWasm:owner.instantiateWasm
    }
    importScripts('./index.js')
    await owner.registered
    await owner.step()
    postMessage({completed:owner.completed})
  }
  boot().catch(error => postMessage({error:String(error), stack:error.stack}))
}
