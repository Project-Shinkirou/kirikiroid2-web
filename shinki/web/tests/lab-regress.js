import {install,unpack} from '/catalog.js'
import {repository_entry,document_lab_entries} from '/pkg/shinki_emu_manager_web.js'
import {checkPlan} from '/document-lab/client.js'

window.regress = async () => {
  const rows = new Uint8Array(await (await fetch('/ordinary.json')).arrayBuffer())
  const entries = JSON.parse(repository_entry(rows))
  if (entries.length!==2 || JSON.parse(document_lab_entries(rows)).length)
    throw Error('Worker selection failed')
  const results = []
  for (const entry of entries.reverse()) {
    const core = await install({id:'local',url:location.origin},entry)
    let denied = 0
    try { checkPlan(entry,core.spec) } catch { denied++ }
    try { unpack('local',entry,new ArrayBuffer(0),'document-v1') }
    catch (e) { if (e.message==='Invalid host target') denied++ }
    if (denied!==2) throw Error('Worker gained document access')
    const luci = entry.family_id==='lucifen' || entry.plugin_id==='shinki.emu.lucifen'
    const path = luci ? 'ScRiPt.LpK' : 'system.arc'
    const file = new File([await (await fetch('/'+path)).arrayBuffer()],path)
    const font = luci ? undefined : await (await fetch('/font.ttf')).arrayBuffer()
    const element = document.createElement('canvas')
    element.width=640
    element.height=480
    document.body.append(element)
    const width = luci ? 200 : 640, height = luci ? 100 : 480
    const canvas = luci ? new OffscreenCanvas(width,height) : element.transferControlToOffscreen()
    const worker = new Worker('/worker.js',{type:'module'})
    const seen = []
    let timer
    try {
      await new Promise((resolve,reject)=>{
        timer=setTimeout(()=>reject(Error('Worker timeout '+JSON.stringify(seen))),15000)
        worker.onerror=e=>reject(Error(e.message))
        worker.onmessage=({data})=>{
          console.log(entry.plugin_id,data.type,data.fps)
          if (data.type==='confirm') {
            worker.postMessage({type:'pause',mask:0})
            worker.postMessage({type:'answer',id:data.id,result:1})
          }
          if (data.type==='error') reject(Error(data.message))
          if (data.type==='started') {
            seen.push('started')
            if (luci) {
              for (const kind of [2,3,4,5])
                worker.postMessage({type:'input',kind,code:kind>3?13:0,x:15,y:25})
              worker.postMessage({type:'menu'})
            }
            else setTimeout(()=>{
              for (const kind of [4,5]) worker.postMessage({type:'input',kind,code:13,x:0,y:0})
              worker.postMessage({type:'snapshot'})
            },850)
          }
          if (data.type==='surface') {
            if (!data.size) reject(Error('Empty capture'))
            seen.push(['surface',data.size])
            worker.postMessage({type:'close'})
          }
          if (data.type==='menu') {
            seen.push(['menu',data.data.length,...data.data.slice(0,4)])
            if (!data.data.length || (luci && data.data.slice(0,4).join()!=='64,128,192,255'))
              reject(Error('Unexpected frame '+JSON.stringify(seen)))
            worker.postMessage({type:'pause',mask:0})
            worker.postMessage({type:'close'})
          }
          if (data.type==='closed') { seen.push('closed'); resolve() }
        }
        worker.postMessage({...core,type:'start',canvas,width,height,
          display:{period:0,passes:[]},files:[file],paths:[path],saves:[],
          font,settings:{},sampleRate:48000},[canvas])
      })
      if (seen.length!==3) throw Error('Incomplete session')
      results.push([entry.plugin_id,denied,seen])
    } finally { clearTimeout(timer); worker.terminate(); element.remove() }
  }
  return results
}
