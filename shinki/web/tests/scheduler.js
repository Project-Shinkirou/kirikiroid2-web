// Synthetic scheduler. No DOM, AudioContext or Wasm pointers in this Worker.
self.onmessage = ({data:port}) => {
  let serial = 0
  const replies = new Map()
  port.onmessage = ({data}) => {
    const pending = replies.get(data.id)
    replies.delete(data.id)
    if (data.error) pending.reject(Error(data.error))
    else pending.resolve(data.completed)
  }
  function call(op) {
    return new Promise((resolve, reject) => {
      const id = ++serial
      replies.set(id, {resolve, reject})
      port.postMessage({id, op})
    })
  }
  self.onmessage = async ({data}) => {
    try {
      for (let i=0; i<data; ++i) await call('frame')
      if (!data) {
        await call('drain')
        if (await call('frame').then(() => true, () => false)) throw Error('Frame after drain')
      }
      postMessage({ok:true})
    } catch (e) { postMessage({error:String(e)}) }
  }
  postMessage({ok:true})
}
