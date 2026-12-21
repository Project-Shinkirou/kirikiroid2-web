"""Exercise a production runtime pair with an isolated origin and synthetic TJS."""
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from threading import Thread

from PIL import Image
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[3]
test = Path(__file__).resolve().parent
linked = '--engine' in sys.argv
if linked and ('--pthread' in sys.argv or '--worker' in sys.argv):
    raise SystemExit('--engine tests the document host only')
output = root / ('.git/e609/audio/engine-test' if linked else '.git/probe')
runtime = root / '.git/e609/engine-pin' if linked else output
output.mkdir(exist_ok=True)
subprocess.run([sys.executable, 'cmake/CreateStoredZip.py', output / 'assets.zip',
                'ui/cocos-studio'], cwd=root, check=True)
paths = [test / 'worker-frame.js', test / 'frame.html', test / 'startup.tjs', test.parent / 'frame.js',
         root / 'platforms/web/vlfs.js', output / 'assets.zip',
         runtime / 'index.js', runtime / 'index.wasm']
if '--pthread' in sys.argv:
    paths = [root / '.git/e609' / ('linked.' + suffix) for suffix in ('html','js','wasm')]
host = '--host' in sys.argv
if host:
    paths += [test / 'scheduler.js', test.parent / 'document-host.js']
files = {'/' + p.name: p.read_bytes() for p in paths}
if host:
    import math
    import struct
    import wave
    buf = BytesIO()
    with wave.open(buf, 'wb') as tone:
        tone.setparams((2, 2, 44100, 0, 'NONE', ''))
        tone.writeframes(b''.join(struct.pack('<h', int(512 * math.sin(i * math.tau / 100))) * 2
                                  for i in range(44100 * 5)))
    files['/tone.wav'] = buf.getvalue()
    files['/startup.tjs'] = b'var tone;\n' + files['/startup.tjs'].replace(
        b'win.caption = "INPUT_DONE";',
        b'tone = new WaveSoundBuffer(win); tone.open("tone.wav"); tone.play();')
if '--pthread' not in sys.argv:
    files['/vlfs-worker.js'] = b'(function(window){\n' + files['/vlfs.js'] + b'\n})(self)'
files['/worker.html'] = b'<!doctype html><link rel="icon" href="data:,">'
for name in files:
    print(name, sha256(files[name]).hexdigest())


class Local(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split('?')[0]
        if path not in files:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Cross-Origin-Opener-Policy', 'same-origin')
        self.send_header('Cross-Origin-Embedder-Policy', 'require-corp')
        self.send_header('Content-Type', {'.js': 'text/javascript', '.html': 'text/html',
                          '.wasm': 'application/wasm'}.get(Path(path).suffix, 'application/octet-stream'))
        self.end_headers()
        self.wfile.write(files[path])


def check_color(canvas, cycle, stage, expected):
    data = canvas.screenshot(path=output / f'{cycle}-{stage}.png')
    image = Image.open(BytesIO(data)).convert('RGB')
    count = sum(1 for pixel in image.getdata() if pixel == expected)
    print(cycle, stage, expected, count)
    if count < image.width * image.height // 2:
        raise RuntimeError('Unexpected rendered pixels')


with ThreadingHTTPServer(('127.0.0.1', 0), Local) as server, sync_playwright() as pw:
    Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(channel='chrome')
    print(browser.version)
    try:
        if '--pthread' in sys.argv:
            page = browser.new_page()
            page.on('pageerror', lambda error: print('error', error))
            page.on('console', lambda message: print(message.text[:160]))
            page.goto(f'http://127.0.0.1:{server.server_port}/linked.html')
            page.wait_for_function("""document.title === 'pthread JSPI PASS' &&
                document.documentElement.dataset.abi === '4' && crossOriginIsolated""",
                timeout=60000)
            print('CoreKit v4 +', page.title())
            raise SystemExit(0)
        if '--worker' in sys.argv:
            page = browser.new_page()
            page.goto(f'http://127.0.0.1:{server.server_port}/worker.html')
            status = page.evaluate("""() => new Promise(resolve => {
              const worker = new Worker('/worker-frame.js')
              worker.onmessage = event => resolve(event.data)
              worker.onerror = event => resolve({error:event.message})
              setTimeout(() => resolve({error:'worker timeout'}), 15000)
            })""")
            print(status)
            if status.get('completed') != 1:
                raise SystemExit(1)
            raise SystemExit(0)
        for cycle in (1, 2):
            context = browser.new_context()
            page = context.new_page()
            page.on('console', lambda m: print(m.text[:600]))
            errors = []
            page.on('pageerror', lambda error: (print(error), errors.append(str(error))))
            page.goto(f'http://127.0.0.1:{server.server_port}/frame.html' + ('?host' if host else ''))
            page.wait_for_function('!!(window.owner || window.failure)', timeout=15000)
            if problem := page.evaluate('window.failure'):
                raise RuntimeError(problem)
            if linked:
                abi = page.evaluate('''() => {
                  if (!crossOriginIsolated) throw Error('Isolation required')
                  const slot = Module._query_slot()
                  const query = Module._shinki_emu_query
                  if (!slot || query(4, slot) !== 0) throw Error('ABI query failed')
                  const view = new DataView(wasmMemory.buffer)
                  const api = view.getUint32(slot, true)
                  if (!api || view.getUint32(api + 4, true) !== 4 ||
                      view.getBigUint64(api + 8, true) !== 0x53484b4900040002n)
                    throw Error('Unexpected CoreKit layout')
                  if (query(3, slot) !== 1 || view.getUint32(slot, true))
                    throw Error('Accepted ABI v3')
                  return {version: 4, isolated: crossOriginIsolated}
                }''')
                print('Linked engine query', abi)
                if host:
                    status = page.evaluate('''async () => {
                      // The document has already booted TJS. Bind scheduler
                      // ownership only, never report an ABI game session.
                      Module.owner = {
                        start: async () => { await drive(1) },
                        stop: async () => { await drive(0) }
                      }
                      return [Module._check_open(), await Module._owner_start(),
                              owner.completed, Module._check_open(), await Module._owner_start()]
                    }''')
                    print('Scheduler start and ABI open guard', status)
                    if status != [3, 0, 2, 1, 3]:
                        raise RuntimeError(status)
            canvas = page.locator('canvas')
            for stage, color in [('open', (192, 32, 64)), ('click', (32, 192, 64))]:
                if stage == 'click':
                    canvas.click()
                page.evaluate("""async () => {
                  if (window.drive) return drive(20)
                  for (let i = 0; i < 20; i++) {
                    await new Promise(requestAnimationFrame)
                    await owner.step()
                  }
                }""")
                check_color(canvas, cycle, stage, color)
            if host:
                level = page.evaluate("""async () => {
                  const {audioCtx, gain} = AL.currentCtx
                  const analyser = audioCtx.createAnalyser()
                  gain.connect(analyser)
                  const samples = new Float32Array(analyser.fftSize)
                  let peak = 0
                  for (let i=0; i<40 && !peak; ++i) {
                    await new Promise(requestAnimationFrame)
                    analyser.getFloatTimeDomainData(samples)
                    peak = Math.max(...samples.map(Math.abs))
                  }
                  gain.disconnect(analyser)
                  return [audioCtx.state,peak]
                }""")
                print('OpenAL', level)
                if level[0] != 'running' or level[1] <= 0:
                    raise RuntimeError('Silent synthetic tone')
                if linked:
                    status = page.evaluate('''async () => [
                      await Module._owner_stop(), owner.completed,
                      Module._check_open(), await Module._owner_stop()
                    ]''')
                    print('Scheduler stop and ABI open guard', status)
                    if status != [0, 42, 3, 3] or errors:
                        raise RuntimeError((status, errors))
                elif page.evaluate('drive(0)') != 41 or errors:
                    raise RuntimeError(errors)
                print('Drained and audio closed')
                context.close()
                continue
            result = page.evaluate("""async () => {
              const frame = owner.step()
              await owner.drain()
              const rejected = await owner.step().then(() => false, () => true)
              return [await frame, owner.completed, rejected]
            }""")
            print('drained', result)
            if errors or result != [42, 42, True]:
                raise RuntimeError((errors, result))
            context.close()
    finally:
        browser.close()
        server.shutdown()
