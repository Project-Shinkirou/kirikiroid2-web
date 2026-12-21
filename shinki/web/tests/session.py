from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from threading import Thread
from PIL import Image
from target_probe import fixture
from playwright.sync_api import sync_playwright
import sys, time
from synthetic import files as synthetic

here = Path(__file__).resolve().parent
root = here.parents[2]
out = root / '.git/e609/session'
manager = Path(sys.argv[1]) / 'Platforms/Web'
files = {'/'+p.name:p.read_bytes() for p in (
    here/'session.html', here.parent/'adapter.js', out/'glue.mjs',
    root/'.git/e609/engine-pin/index.wasm')}
site = Path(sys.argv[2]) if len(sys.argv)>2 else root.parent/'eth-web-local/target/site'
for name in ['viewport.js','storage.js','catalog.js','directory.js','worker.js','core-loader.js','gpu.js']:
    files['/'+name] = (manager/name).read_bytes()
    assert files['/'+name] == (site/name).read_bytes(), name
for name in ['pkg/shinki_emu_manager_web.js','pkg/shinki_emu_manager_web_bg.wasm']:
    files['/'+name] = (site/name).read_bytes()
files.update(synthetic)

class Local(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split('?')[0]
        if path not in files:
            return self.send_error(404)
        self.send_response(200)
        if self.path != '/session.html?plain':
            self.send_header('Cross-Origin-Opener-Policy', 'same-origin')
            self.send_header('Cross-Origin-Embedder-Policy', 'require-corp')
        self.send_header('Content-Type', {'.js':'text/javascript','.mjs':'text/javascript',
            '.html':'text/html','.wasm':'application/wasm'}.get(Path(path).suffix,'application/octet-stream'))
        self.end_headers()
        self.wfile.write(files[path])

with ThreadingHTTPServer(('127.0.0.1',0),Local) as server, sync_playwright() as pw:
    fixture(files, root, out, f'http://127.0.0.1:{server.server_port}')
    Thread(target=server.serve_forever,daemon=True).start()
    browser=pw.chromium.launch(channel='chrome')
    print('CHROME',browser.version)
    page=browser.new_page()
    cdp=browser.new_browser_cdp_session()
    errors=[]
    page.on('pageerror',lambda error:(errors.append(str(error)), print('PAGE ERROR',str(error)[:260])))
    page.on('console',lambda msg:print(msg.type,msg.text[:190]))
    url=f'http://127.0.0.1:{server.server_port}/session.html'
    page.goto(url+'?plain')
    page.wait_for_function('window.ready')
    plain=page.evaluate('probeWorker()')
    print('PLAIN',plain)
    assert plain['type']=='error' and 'COOP' in plain['message']
    page.goto(url)
    page.wait_for_function('window.ready')
    install=page.evaluate('probeInstall()')
    print('INSTALL',install)
    assert install==['SHINKI_EMU_METADATA_SCHEMA_MISMATCH: runtime.target']*2
    worker=page.evaluate('probeWorker()')
    print('MANAGER WORKER',worker)
    assert worker['type']=='error' and 'document is not defined' in worker['message']
    assert '_krkr2_install_web_audio_resume' in worker['message']
    for cycle in [1,2]:
        status=page.evaluate('Promise.race([launch(),new Promise((_,fail)=>setTimeout(()=>fail(Error("open timeout")),20000))])')
        print('OPEN',cycle,status)
        assert status[0]==dict(plugin='kirikiroid2-web',family='krkr',version='0.1.0') and status[1]==1 and status[2]>=1
        assert page.evaluate('runtime.module._web_open(2,640,480)')==3
        for stage,color in [('open',(192,32,64) if cycle==1 else (32,64,192)),('click',(32,192,64))]:
            if stage=='click': page.evaluate('clickGame()')
            print('FRAMES',page.evaluate('drive()'))
            data=page.locator('canvas').screenshot(path=out/f'{cycle}-{stage}.png')
            im=Image.open(BytesIO(data)).convert('RGB')
            count=sum(1 for pixel in im.getdata() if pixel==color)
            print('PIXELS',stage,color,count)
            assert count>im.width*im.height//2
            if stage=='click':
                page.evaluate('runtime.audio().audioCtx.suspend()')
                assert page.evaluate('runtime.audio().audioCtx.state')=='suspended'
                page.click('#resume')
                page.wait_for_function('runtime.audio().audioCtx.state==="running"',timeout=3000)

        level=page.evaluate('level()')
        print('AUDIO',level)
        assert level[0]=='running' and level[1]>0
        closed=page.evaluate('finish()')
        print('CLOSE',closed)
        assert closed==[3,0,status[2]+41,'closed',3]
        deadline=time.monotonic()+10
        while page.workers and time.monotonic()<deadline:
            page.wait_for_timeout(100)
        targets=[t for t in cdp.send('Target.getTargets')['targetInfos'] if t['type']=='worker']
        print('WORKERS',len(page.workers),len(targets))
        assert not targets and not page.workers
        saved=page.evaluate('savedSize()')
        print('OPFS',saved)
        assert saved==14
    assert not errors, errors
    browser.close()
    server.shutdown()
