// Capture the Cocos registration on its owning Emscripten instance. Neither
// the application argument nor the table index is exposed to the host.
export function frameOwner(binary) {
  let instance, invoke, pending, closed = false, completed = 0
  let ready, fail
  const registered = new Promise((resolve, reject) => { ready = resolve; fail = reject })

  function instantiateWasm(imports, receive) {
    if (typeof imports.env.emscripten_set_main_loop_arg !== 'function') {
      fail(Error('Missing Cocos loop registration'))
      return
    }
    imports.env.emscripten_set_main_loop_arg = (index, application, fps, unwind) => {
      if (closed || invoke || !application || fps || unwind)
        throw Error('Unexpected Cocos registration')
      const table = instance.exports.__indirect_function_table
      const tick = WebAssembly.promising(table.get(index))
      invoke = () => tick(application)
      ready()
    }
    WebAssembly.instantiate(binary, imports).then(result => {
      instance = result.instance
      receive(instance, result.module)
    }).catch(fail)
  }

  async function step() {
    if (!invoke || closed || pending) throw Error('Frame unavailable')
    // Keep ownership across every suspension, including file reads.
    pending = Promise.resolve().then(invoke)
    try {
      await pending
      return ++completed
    } catch (error) {
      closed = true
      throw error
    } finally {
      pending = undefined
    }
  }

  async function drain() {
    closed = true
    try { await pending } finally { invoke = undefined }
  }

  return {instantiateWasm, registered, step, drain, get completed() { return completed }}
}
