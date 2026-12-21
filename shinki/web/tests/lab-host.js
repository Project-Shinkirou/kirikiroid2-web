import {policy} from './policy.js'
import {instantiate} from '../core-loader.js'

if (location.href !== policy.host + '/host.html' || parent === window ||
    parent !== top || !crossOriginIsolated || !globalThis.SharedArrayBuffer ||
    policy.host === policy.manager) throw Error('Host entry denied')

async function verify(data, expected) {
  const digest = await crypto.subtle.digest('SHA-256',data)
  const hex = Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('')
  if (hex !== expected) throw Error('Untrusted module or fixture')
}

function bind(event) {
  if (event.source !== parent || event.origin !== policy.manager ||
      event.data !== 'bind' || event.ports.length !== 1) return
  removeEventListener('message',bind)
  const [port] = event.ports
  let runtime, session, busy = false, current = 0, ended = false
  let live = false, pump
  async function animate() {
    if (!live) return
    try {
      await session.step()
      if (live) pump = requestAnimationFrame(animate)
    } catch (error) {
      live = false
      port.postMessage({id:0,error:String(error)})
    }
  }
  async function ticks() {
    for (let i=0; i<20; i++) {
      await new Promise(requestAnimationFrame)
      await session.step()
    }
    return runtime.loop.completed
  }
  async function run(type, body) {
    if (type === 'open' && current === 1) {
      const {fixture} = body
      for (const name of ['wasm','glue','adapter']) await verify(body[name],policy.payload[name])
      const paths = Object.keys(policy.files)
      const files = []
      for (const name of paths) {
        await verify(fixture[name],policy.files[name])
        files.push(new File([fixture[name]],name))
      }
      const {module,query,adapter} = await instantiate(body)
      runtime = module.instance()
      session = await adapter.open(module,query,{
        paths, files, width:640, height:480, saves:fixture.saves,
        canvas:document.getElementById('canvas'),
        write:(path,bytes)=>port.postMessage({id:body.live ? 0 : current,save:{path,bytes}})
      })
      const opened = [session.info,runtime.module._web_state(),await ticks()]
      if (body.live) {
        const gesture = document.querySelector('button')
        gesture.onclick = async event => {
          if (!event.isTrusted || !navigator.userActivation.isActive || !runtime.audio()) return
          const [state,peak] = await run('audio')
          gesture.dataset.measured = JSON.stringify([state,peak])
        }
        live = true
        pump = requestAnimationFrame(animate)
      }
      return opened
    }
    if (!session) throw Error('No session')
    if (type === 'input') {
      session.input(1,320,240)
      session.input(2,320,240,1)
      session.input(3,320,240,1)
      await ticks()
      return runtime.audio().audioCtx.state
    }
    if (type === 'audio') {
      const {audioCtx,gain} = runtime.audio()
      const analyser = audioCtx.createAnalyser()
      gain.connect(analyser)
      const samples = new Float32Array(analyser.fftSize)
      let peak = 0
      for (let i=0;i<60 && !peak;i++) {
        await new Promise(requestAnimationFrame)
        analyser.getFloatTimeDomainData(samples)
        peak = Math.max(...samples.map(Math.abs))
      }
      gain.disconnect(analyser)
      return [audioCtx.state,peak]
    }
    if (type === 'close') {
      if (live) { live = false; cancelAnimationFrame(pump) }
      else session.step()
      const context = runtime.audio()?.audioCtx
      await session.requestClose()
      ended = true
      return [session.pollEvent()?.kind,runtime.module._web_state(),context?.state ?? 'unused']
    }
    throw Error('Unknown operation')
  }
  port.onmessage = async ({data:{id,type,body}}) => {
    if (busy || ended || id !== current+1) return
    busy = true
    current = id
    try { port.postMessage({id,result:await run(type,body)}) }
    catch (error) { ended = true; port.postMessage({id,error:String(error)}) }
    finally { busy = false; if (ended) port.close() }
  }
}
addEventListener('message',bind)
parent.postMessage('document-ready',policy.manager)
