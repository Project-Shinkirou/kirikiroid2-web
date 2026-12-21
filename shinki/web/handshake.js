import {instantiate} from './core-loader.js'
const read = async path => (await fetch(path)).arrayBuffer()
function check(ok, message) { if (!ok) throw Error(message) }
try {
  const {module, query} = await instantiate({
    glue: await read('bridge.js'), wasm: await read('owner.wasm')
  })
  const m = module.instance()
  const slot = m._query_slot()
  const view = new DataView(m.rawMemory.buffer)
  check(query(4, 0) === 2, 'null out')
  check(query(4, slot) === 0, 'v4 query')
  const api = view.getUint32(slot, true)
  check(api && view.getUint32(api + 4, true) === 4 &&
    view.getBigUint64(api + 8, true) === 0x53484b4900040002n, 'layout')
  check(query(3, slot) === 1 && !view.getUint32(slot, true), 'reject v3')
  check(m._check_open() === 3, 'open before boot')
  const storage = new Map()
  const host = {
    files:[new File(['var synthetic = 1;'], 'startup.tjs')], paths:['startup.tjs'],
    get saves() { return [...storage] },
    write(path, bytes) { storage.set(path, bytes) },
    remove(path) { storage.delete(path) }
  }
  m.owner = module.runtimeOwner(new URL('runtime.js', location.href), host)
  host.paths[0] = '../outside'
  check(await m._owner_start() === 6, 'invalid mount should fail')
  host.paths[0] = 'startup.tjs'
  for (let n = 0; n < 2; ++n) {
    const fixture = new Worker('fixture.js')
    try {
      await new Promise((resolve, reject) => {
        fixture.onerror = event => reject(Error(event.message))
        fixture.onmessage = ({data}) => {
          if (data.error) return reject(Error(data.error))
          if (data.tested) return resolve()
          if (data.bytes === null) host.remove(data.persist)
          else host.write(data.persist, data.bytes)
        }
        fixture.postMessage({files:host.files, paths:host.paths, saves:host.saves})
      })
      check(n ? !storage.size : storage.get('savedata/slot.bin')?.[0] === 42, 'VLFS overlay')
    } finally { fixture.terminate() }
    const pending = m._owner_start()
    check(pending instanceof Promise, 'JSPI start')
    check(await m._owner_start() === 3, 'overlapping startup')
    check(await m._owner_stop() === 3, 'premature stop')
    check(await pending === 0, String(m.ownerError))
    check(m._check_open() === 1, 'unimplemented game open must fail')
    check(await m._owner_stop() === 0, 'stop')
    check(await m._owner_stop() === 3, 'double stop')
  }
  postMessage({isolated:crossOriginIsolated, abi:4, runtimeCycles:2, vlfs:'read/write/restore/unlink', gameOpen:'unsupported'})
} catch (error) { postMessage({error:String(error), stack:error.stack}) }
