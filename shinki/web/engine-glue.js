// ES module footer for the linked Emscripten build. The instance remains in
// this realm. The Manager loader revokes its glue Blob immediately on import.
let runtime
export function instance() { return runtime }

export default async function init({module_or_path}) {
  if (!globalThis.crossOriginIsolated || !globalThis.SharedArrayBuffer)
    throw Error('KiriKiri requires COOP same-origin and COEP require-corp')
  if (!WebAssembly.promising || !WebAssembly.Suspending)
    throw Error('KiriKiri requires JSPI')
  if (runtime) throw Error('Use a fresh module for each KiriKiri launch')

  const loop = frameOwner(module_or_path)
  const workers = URL.createObjectURL(new Blob([
    '(', createEngine.toString(), ')({}, self.location.href)'
  ], {type: 'text/javascript'}))
  let resolve, reject
  const initialized = new Promise((yes, no) => { resolve = yes; reject = no })
  const gestures = new AbortController()
  // The standalone page installs a permanent listener for its first AL
  // context. Scope the same trusted gestures to this launch on a document.
  function installResume() {
    const resume = event => {
      if (!event.isTrusted) return
      const ctx = runtime.audio()?.audioCtx
      if (ctx?.state === 'suspended') ctx.resume().catch(() => {})
    }
    for (const event of ['pointerdown','mousedown','touchstart','keydown','click'])
      document.addEventListener(event, resume, {
        capture:true, passive:true, signal:gestures.signal
      })
  }
  const Module = {
    noInitialRun: true, noExitRuntime: true,
    instantiateWasm(imports, receive) {
      if (typeof document !== 'undefined' &&
          typeof imports.env.krkr2_install_web_audio_resume === 'function')
        imports.env.krkr2_install_web_audio_resume = installResume
      return loop.instantiateWasm(imports, receive)
    },
    onRuntimeInitialized: resolve,
    onAbort: reason => reject(Error(String(reason))),
    preRun: [() => runtime.fs().mkdir('/savedata')]
  }
  try {
    runtime = createEngine(Module, workers)
    let mounted
    runtime.mount = async () => {
      if ('VLFS' in globalThis) throw Error('VLFS host already in use')
      installVLFS(globalThis)
      const fs = mounted = globalThis.VLFS
      await fs.init()
      const assets = new Blob([Uint8Array.fromBase64(assetData)])
      await fs.registerZipBlob(assets, {stripPrefix: ''})
      return fs
    }
    runtime.loop = loop
    runtime.module = Module
    runtime.dispose = async () => {
      try {
        await loop.drain()
      } finally {
        gestures.abort()
        try { await runtime.release() }
        finally {
          if (mounted && globalThis.VLFS === mounted) delete globalThis.VLFS
          URL.revokeObjectURL(workers)
        }
      }
    }
    await Promise.race([initialized, loop.registered])
    return {shinki_emu_query: Module._shinki_emu_query}
  } catch (error) {
    if (runtime?.dispose) await runtime.dispose()
    else URL.revokeObjectURL(workers)
    throw error
  }
}
