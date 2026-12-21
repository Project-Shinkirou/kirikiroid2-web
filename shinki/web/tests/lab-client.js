import init from '/pkg/shinki_emu_manager_web.js'
import {mount,list} from '/storage.js'
import {installLab,launch,checkPlan} from '/document-lab/client.js'
import {policy} from '/document-lab/policy.js'
await init()
let pkg, session, game
window.setup = async () => {
  pkg = await installLab()
  const denied = []
  for (const [entry,spec] of [
    [{...pkg.entry,runtime:{target:'wasm32-unknown-unknown'}},pkg.spec],
    [pkg.entry,{...pkg.spec,host:'worker'}],
    [{...pkg.entry,sha256:'0'.repeat(64)},pkg.spec]
  ]) {
    try { checkPlan(entry,spec) } catch (error) { denied.push(error.message) }
  }
  return [pkg.entry.runtime.target,pkg.spec.host,denied]
}
window.start = async (bad=false) => {
  game = {id:'synthetic',handle:await navigator.storage.getDirectory()}
  const storage = await mount(game,await list(game.handle),pkg.spec.userFiles)
  window.restored = storage.saves.map(([path,bytes]) => [path,bytes.length])
  const fixture = {saves:storage.saves}
  for (const path of Object.keys(policy.files))
    fixture[path] = await (await fetch('/'+path)).arrayBuffer()
  if (bad==='oversize') fixture.saves=[[policy.save,new Uint8Array(4097)]]
  if (bad==='path') fixture.saves=[['elsewhere',new Uint8Array(1)]]
  session = await launch(bad===true ? {...pkg,adapter:new Uint8Array(1)} : pkg, fixture, storage.persist)
  return session.info
}
window.call = type => session.call(type)
window.stopLab = async () => {
  const status = await session.close()
  const dir = await game.handle.getDirectoryHandle('savedata')
  const file = await (await dir.getFileHandle('probe.txt')).getFile()
  return [status,file.size,document.querySelectorAll('iframe').length]
}
window.ready = true
const play = document.createElement('button')
play.textContent = 'Start'
play.onclick = () => { window.opening = window.start() }
document.body.append(play)

const action = document.createElement('button')
action.textContent='Input'
action.onclick = () => { window.sent = session.call('input') }
document.body.append(action)
