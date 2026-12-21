if (typeof document !== 'undefined') {
  Module['onRuntimeInitialized'] = () => {
    const slot = Module['_query_slot']()
    const query = Module['_shinki_emu_query']
    if (query(4, slot) !== 0) throw Error('Missing ABI v4')
    const view = new DataView(wasmMemory.buffer)
    const api = view.getUint32(slot, true)
    if (!api || view.getUint32(api + 4, true) !== 4 ||
        view.getBigUint64(api + 8, true) !== 0x53484b4900040002n)
      throw Error('Wrong CoreKit layout')
    if (query(3, slot) !== 1 || view.getUint32(slot, true)) throw Error('Accepted v3')
    document.documentElement.dataset.abi = '4'
  }
}
