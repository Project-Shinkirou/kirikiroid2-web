"""Probe a local production pair against Manager's actual loader. No game data."""
import hashlib
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

WORKER = b"""
import {instantiate} from './core-loader.js'
const r = {isolated:crossOriginIsolated, sab:typeof SharedArrayBuffer,
  jspi:typeof WebAssembly.Suspending === 'function' && typeof WebAssembly.promising === 'function',
  gl2:!!new OffscreenCanvas(4,4).getContext('webgl2')}
try {
  const read = async path => (await fetch(path)).arrayBuffer()
  const [glue,wasm] = await Promise.all(['index.js','index.wasm'].map(read))
  const compiled = await WebAssembly.compile(wasm)
  r.queryExport = WebAssembly.Module.exports(compiled).some(e=>e.name==='shinki_emu_query')
  r.memoryImports = WebAssembly.Module.imports(compiled).filter(e=>e.kind==='memory')
  try {
    const {query} = await instantiate({glue,wasm})
    r.queryType = typeof query
  } catch(e) { r.loaderError = String(e) }
} catch(e) { r.error = String(e) }
r.raw = await new Promise(resolve=>{
  const w = new Worker('/raw.js')
  w.onmessage = e=>resolve(e.data)
  w.onerror = e=>resolve(e.message)
  setTimeout(()=>resolve('timeout'),10000)
})
postMessage(r)
"""
assets = {'/': b'<!doctype html><link rel="icon" href="data:,"><title>probe</title>', '/probe.js': WORKER}
assets['/raw.js'] = b"""
self.Module = {
  noInitialRun:true, canvas:new OffscreenCanvas(4,4),
  locateFile:name=>new URL(name,location.href).href,
  onAbort:msg=>postMessage(String(msg)),
  onRuntimeInitialized:()=>{
    const channel = new MessageChannel()
    let transfer
    try { channel.port1.postMessage(wasmMemory); transfer = 'sent' }
    catch(e) { transfer = String(e) }
    postMessage({initialized:true,transfer,
    tick:typeof Module._krkr2_main_loop_tick, query:typeof Module._shinki_emu_query}) }
}
self.onunhandledrejection=e=>postMessage(String(e.reason))
try { importScripts('/index.js') } catch(e) { postMessage(String(e)) }
"""
for name, path in zip(('index.js', 'index.wasm', 'core-loader.js'), sys.argv[1:4], strict=True):
    data = Path(path).read_bytes()
    print(name, len(data), hashlib.sha256(data).hexdigest())
    assets['/' + name] = data


handshake = len(sys.argv) == 5
if handshake:
    owner = Path(sys.argv[4])
    root = Path(__file__).parent
    marker = b'export default createOwner;'
    glue = owner.read_bytes()
    if glue.count(marker) != 1:
        raise RuntimeError('Unexpected Emscripten factory')
    assets['/bridge.js'] = glue.replace(marker, b'') + b'\n' + (root / 'binding.js').read_bytes()
    assets['/owner.wasm'] = owner.with_suffix('.wasm').read_bytes()
    assets['/files.js'] = (root / 'files.js').read_bytes()
    vlfs = (root.parents[1] / 'platforms/web/vlfs.js').read_bytes()
    assets['/vlfs-worker.js'] = b'(function(window){\n' + vlfs + b'\n})(self)'
    assets['/runtime.js'] = (root / 'runtime.js').read_bytes()
    assets['/fixture.js'] = (root / 'fixture.js').read_bytes()
    assets['/probe.js'] = (root / 'handshake.js').read_bytes()
    for name in ('/bridge.js', '/owner.wasm'):
        print(name, hashlib.sha256(assets[name]).hexdigest())


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in assets:
            return self.send_error(404)
        self.send_response(200)
        if self.server.isolated:
            self.send_header('Cross-Origin-Opener-Policy', 'same-origin')
            self.send_header('Cross-Origin-Embedder-Policy', 'require-corp')
        self.send_header('Content-Type', 'text/javascript' if self.path.endswith('.js')
                         else 'application/wasm' if self.path.endswith('.wasm') else 'text/html')
        self.end_headers()
        self.wfile.write(assets[self.path])


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel='chrome')
    print(browser.version)
    for isolated in ((True,) if handshake else (False, True)):
        with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
            server.isolated = isolated
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                page = browser.new_page()
                page.goto(f'http://127.0.0.1:{server.server_port}/')
                result = page.evaluate("""() => new Promise((resolve,reject)=>{
                  const w = new Worker('/probe.js',{type:'module'})
                  w.onmessage = e => resolve(e.data)
                  w.onerror = e => reject(e.message)
                  setTimeout(()=>reject('worker timeout'),35000)
                })""")
                print(json.dumps(result))
                page.close()
                if result.get('isolated') != isolated or 'error' in result:
                    raise RuntimeError(result)
            finally:
                server.shutdown()
    browser.close()
