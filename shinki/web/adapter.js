// Document-backed Web session. The unmodified Manager currently loads this in
// a module Worker, which cannot supply the upstream document / audio host.
function pathFor(path) {
  if (typeof path !== 'string' || /[\\:\x00]/.test(path) ||
      path.split('/').some(part => !part || part === '.' || part === '..'))
    throw Error('Invalid game path')
  return '/game/' + path
}

function descriptor(runtime, query) {
  const m = runtime.module
  const slot = m._query_slot()
  if (!slot || query(4, slot)) throw Error('KiriKiri ABI v4 unavailable')
  const ptr = m._web_describe()
  const view = runtime.view()
  const api = view.getUint32(slot, true)
  if (!ptr || !api || view.getUint32(api + 4, true) !== 4 ||
      view.getBigUint64(api + 8, true) !== 0x53484b4900040002n ||
      view.getUint32(ptr + 4, true) !== 4)
    throw Error('KiriKiri ABI layout mismatch')
  const read = offset => {
    const address = view.getUint32(ptr + offset, true)
    const size = view.getUint32(ptr + offset + 4, true)
    return new TextDecoder().decode(new Uint8Array(view.buffer, address, size).slice())
  }
  return {family:read(8), plugin:read(16), version:read(24)}
}

export async function open(module, query, host) {
  if (!globalThis.crossOriginIsolated) throw Error('KiriKiri requires COOP/COEP')
  const runtime = module.instance()
  const m = runtime.module
  if (m.gameHost) throw Error('KiriKiri instance already used')
  const {canvas, paths, files, saves, width, height} = host
  let info
  try { info = descriptor(runtime, query) }
  catch (error) { await runtime.dispose(); throw error }
  const {loop} = runtime
  let primaryDown = false
  let closing, pending, failure, closed = false, notified = false, paused = false

  m.canvas = canvas
  m.gameHost = {
    async boot() {
      if (typeof document !== 'undefined' && document.getElementById('canvas') !== canvas)
        throw Error('KiriKiri requires the active #canvas')
      if (paths.length !== files.length || !paths.includes('startup.tjs'))
        throw Error('Missing startup.tjs')
      const entries = paths.map(pathFor)
      if (new Set(entries).size !== entries.length) throw Error('Duplicate path')
      const fs = await runtime.mount()
      entries.forEach((path, i) => fs.registerBlobFile(path, files[i]))
      for (const [path, bytes] of saves) {
        if (!path.startsWith('savedata/')) throw Error('Unexpected save path')
        fs.registerOverlayFile(pathFor(path), new Uint8Array(bytes))
      }
      fs.onWriteClose = (path, bytes) => {
        if (path.startsWith('/game/savedata/')) host.write(path.slice(6), bytes.slice())
      }
      fs.onUnlink = path => {
        if (path.startsWith('/game/savedata/')) host.remove(path.slice(6))
      }
      fs.mkdir('/game/savedata')
      await runtime.main()
      await loop.registered
      // Registration and the first tick can both precede startup.tjs.
      for (let frame = 0; frame < 120; ++frame) {
        await loop.step()
        if (m._web_window_count() > 0) return
        await new Promise(resolve => setTimeout(resolve, 16))
      }
      throw Error('No KiriKiri window after 120 ticks')
    },
    pointer(kind, x, y) {
      if (kind !== 1) primaryDown = kind === 2
      const rect = canvas.getBoundingClientRect()
      canvas.dispatchEvent(new MouseEvent(['','mousemove','mousedown','mouseup'][kind], {
        bubbles:true, cancelable:true, button:0, buttons:primaryDown ? 1 : 0,
        clientX:rect.left + x * rect.width / canvas.width,
        clientY:rect.top + y * rect.height / canvas.height
      }))
    },
    shutdown: runtime.dispose
  }
  const status = await m._web_open(1, width, height)
  if (status) {
    const error = m.ownerError || Error('KiriKiri open failed: ' + status)
    if (typeof document === 'undefined' && error instanceof ReferenceError) {
      const frame = error.stack?.split('\n')[1]?.trim()
      throw Error('KiriKiri Web host: ' + error.message + (frame ? ' (' + frame + ')' : ''))
    }
    throw error
  }
  function requestClose() {
    if (!closing) {
      closing = m._web_close().then(code => {
        if (code) throw m.ownerError || Error('KiriKiri close failed: ' + code)
        closed = true
      })
      closing.catch(error => { failure = error })
    }
    return closing
  }
  return {
    info,
    step() {
      if (failure) throw failure
      if (pending || closing || paused) return
      if (m._web_state() !== 1) return requestClose()
      pending = loop.step().catch(error => { failure = error }).finally(() => { pending = null })
      return pending
    },
    input(kind, x, y, code) {
      if (kind === 7 && primaryDown) { kind = 3; code = 1 }
      if (kind !== 1 && code !== 1) return
      if (closing || paused || kind < 1 || kind > 3) return
      if (m._web_pointer(kind, x, y)) throw m.ownerError || Error('Pointer rejected')
    },
    snapshot: host.readSurface,
    pause(mask) { paused = !!mask },
    resize(w,h) { canvas.width = w; canvas.height = h },
    pollEvent() {
      if (failure) throw failure
      if (!closed || notified) return
      notified = true
      return {kind:3, free() {}}
    },
    requestClose,
    free: requestClose
  }
}
