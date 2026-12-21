let bridge
export function instance() { return bridge }

export default async function init({module_or_path}) {
  const compiled = module_or_path instanceof WebAssembly.Module
    ? module_or_path : await WebAssembly.compile(module_or_path)
  let raw
  bridge = await createOwner({
    instantiateWasm(imports, receive) {
      const wasm = new WebAssembly.Instance(compiled, imports)
      raw = wasm.exports
      receive(wasm, compiled)
      return raw
    }
  })
  bridge.rawMemory = raw.memory
  return raw
}

// Worker lifetime is independent of the glue Blob revoked by core-loader.js.
// This owns a pre-main runtime only. No game callbacks can be outstanding.
export function runtimeOwner(url, host) {
  let child
  return {
    async start() {
      if (!crossOriginIsolated || !WebAssembly.promising || !WebAssembly.Suspending)
        throw Error('KiriKiri needs isolation and JSPI')
      if (child) throw Error('Runtime already started')
      child = new Worker(url)
      try {
        await new Promise((resolve, reject) => {
          const timer = setTimeout(() => reject(Error('Runtime startup timed out')), 12000)
          child.onerror = event => {
            clearTimeout(timer)
            reject(Error(event.message))
          }
          child.postMessage({paths:host.paths, files:host.files, saves:host.saves})
          child.onmessage = ({data}) => {
            if (data.persist) {
              if (data.bytes === null) host.remove(data.persist)
              else host.write(data.persist, data.bytes)
              return
            }
            clearTimeout(timer)
            if (data.error || !data.tick || !(data.memory instanceof WebAssembly.Memory)
                || !(data.memory.buffer instanceof SharedArrayBuffer)) {
              reject(Error(data.error || 'Incomplete runtime handshake'))
            } else resolve()
          }
        })
      } catch (error) {
        child.terminate()
        child = undefined
        throw error
      }
    },
    async stop() {
      child.terminate()
      child = undefined
    }
  }
}
