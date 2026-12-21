// Runs only in the local fixture. No TJS execution or frame callbacks.
importScripts('./vlfs-worker.js', './files.js')
self.onmessage = async event => {
  mountFiles(event.data)
  try {
    const read = async path => {
      const fd = VLFS.open(path, 0)
      if (fd < 0) throw Error('Missing fixture ' + path)
      try { return await VLFS.read(fd, 64) } finally { VLFS.close(fd) }
    }
    const text = new TextDecoder().decode(await read('/game/startup.tjs'))
    if (text !== 'var synthetic = 1;') throw Error('Bad fixture')
    const path = '/game/savedata/slot.bin'
    if (event.data.saves.length) {
      if ((await read(path))[0] !== 42 || VLFS.unlink(path) !== 0) throw Error('Restore failed')
    } else {
      const fd = VLFS.open(path, 1)
      if (VLFS.write(fd, Uint8Array.of(42)) !== 1 || VLFS.close(fd)) throw Error('Write failed')
    }
    postMessage({tested:true})
  } catch (error) { postMessage({error:String(error)}) }
}
