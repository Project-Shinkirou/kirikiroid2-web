// The browser document owns Cocos input, OpenAL and the Emscripten instance.
// Only scheduling messages cross the port. A frame is acknowledged after JSPI.
export function serveFrames(owner, port, release) {
  let closing = false
  port.onmessage = async ({data: {id, op}}) => {
    try {
      if (closing) throw Error('Session draining')
      if (op === 'frame') {
        const completed = await owner.step()
        port.postMessage({id, completed})
      } else if (op === 'drain') {
        closing = true
        await owner.drain()
        await release()
        port.postMessage({id, completed:owner.completed})
      } else throw Error('Unsupported command')
    } catch (error) {
      port.postMessage({id, error:error.stack || String(error)})
    }
  }
  return () => port.close()
}
