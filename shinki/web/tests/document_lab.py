"""Loopback-only Manager consumer and separate, pinned document host."""
from contextlib import ExitStack
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from threading import Thread
import json, sys, time
from PIL import Image
from playwright.sync_api import sync_playwright
from synthetic import files as synthetic
from target_probe import fixture

ui = '--ui' in sys.argv
if ui:
    sys.argv.remove('--ui')
    synthetic['/scene.tjs'] = synthetic['/startup.tjs']
    synthetic['/startup.tjs'] = b'Scripts.execStorage("entry.tjs");'
    synthetic['/entry.tjs'] = b'Scripts.execStorage("scene.tjs");'

here = Path(__file__).resolve().parent
root = here.parents[2]
out = root/'.git/e609/session'
repo = Path(sys.argv[1]).resolve()
web = repo/'Platforms/Web'
pkg = repo/'target/pkg'
raw = {'/index.wasm': (root/'.git/e609/engine-pin/index.wasm').read_bytes(),
       '/glue.mjs': (out/'glue.mjs').read_bytes(), '/adapter.js': (here.parent/'adapter.js').read_bytes()}
def digest(data):
    return sha256(data).hexdigest()

# Reviewed c007c68 build only. Never derive trust from a downloaded manifest.
pins = dict(wasm='d67e347e9223e53c5e171385f91f4e455398e23e8c33441b4a1f0fd1342053a0',
            glue='e67fb64c3abc6f7e56d71b209302a2c0568e374ab12639afbf721f69976e49ac',
            adapter='0d99333246b4c0321ce1f1cb890873105c5c4e08ab1c56ed0b83751860f74fa9')
if list(map(digest,raw.values())) != list(pins.values()):
    raise ValueError('Review local module digests before changing the fixture')

class Local(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_GET(self):
        server = self.server
        if self.headers.get('Host') != server.origin[7:] or self.path not in server.routes:
            return self.send_error(404)
        if self.path == '/probe.zip':
            server.downloads += 1
        frame = self.path=='/host.html'
        if frame and self.headers.get('Sec-Fetch-Dest')!='iframe':
            return self.send_error(403)
        data = server.routes[self.path]
        self.send_response(200)
        if self.path != '/plain.html':
            self.send_header('Cross-Origin-Opener-Policy','same-origin')
            self.send_header('Cross-Origin-Embedder-Policy','require-corp')
        self.send_header('Cross-Origin-Resource-Policy','cross-origin' if frame else 'same-origin')
        csp = server.csp
        if self.path == '/worker.js':
            csp = "default-src 'none'; script-src 'self' blob: 'wasm-unsafe-eval'"
        self.send_header('Content-Security-Policy',csp)
        self.send_header('Permissions-Policy',f'cross-origin-isolated=(self "{host.origin}"), camera=(), microphone=(), geolocation=()')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Type',{'.js':'text/javascript','.wasm':'application/wasm',
            '.svg':'image/svg+xml','.css':'text/css','.html':'text/html','.json':'application/json'}.get(Path(self.path if self.path!='/' else 'index.html').suffix,'application/octet-stream'))
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)

def serve(stack):
    server = stack.enter_context(ThreadingHTTPServer(('127.0.0.1',0),Local))
    server.downloads = 0
    server.origin = f'http://127.0.0.1:{server.server_port}'
    return server

with ExitStack() as stack:
    manager,host = serve(stack),serve(stack)
    fixture(raw,root,out,manager.origin,document=True)
    policy = dict(manager=manager.origin,host=host.origin,archive=digest(raw['/probe.zip']),
                  files={k[1:]:digest(v) for k,v in synthetic.items()},payload=pins,save='savedata/probe.txt')
    constants = ('export const policy = '+json.dumps(policy)).encode()
    html = b'<!doctype html><meta charset=utf-8><script type=module src="/lab-client.js"></script>'
    manager.routes = {'/':html,'/plain.html':html,'/document-lab/policy.js':constants,
        '/probe.zip':raw['/probe.zip'],'/cores.json':raw['/cores.json'],
        '/lab-client.js':(here/'lab-client.js').read_bytes(),**synthetic}
    for name in ['viewport.js','catalog.js','storage.js','directory.js','document-lab/client.js']:
        manager.routes['/'+name] = (web/name).read_bytes()
    for name in ['shinki_emu_manager_web.js','shinki_emu_manager_web_bg.wasm']:
        manager.routes['/pkg/'+name] = (pkg/name).read_bytes()
    host.routes = {'/host.html':b'<!doctype html><meta charset=utf-8><button>Resume</button><canvas id=canvas width=640 height=480></canvas><script type=module src="/document-lab/host.js"></script>',
        '/document-lab/host.js':(here/'lab-host.js').read_bytes(),
        '/document-lab/policy.js':constants,'/core-loader.js':(web/'core-loader.js').read_bytes()}
    if len(sys.argv)>2:
        rows = []
        for folder, expected in zip(map(Path,sys.argv[2:4]),[
            '65942e14aa293efb2d5c28a03fb1a18089eee304cd736fc39f44b120dd53edb3',
            '254353b1ee4d731012fb9e7bd761dcab688bb1e6353f269a6bea35e63bbacfd8']):
            entry, = json.loads((folder/'cores.json').read_bytes())['entries']
            name = '/'+entry['plugin_id']+'-web.zip'
            data = (folder/name[1:]).read_bytes()
            if digest(data)!=expected or entry['sha256']!=expected:
                raise ValueError('Unknown Worker fixture')
            manager.routes[name]=data
            entry['url']=manager.origin+name
            rows.append(entry)
        font = (Path(sys.argv[3]).parent/'NotoSansJP-Variable.ttf').read_bytes()
        if digest(font)!='c2f3b4d463500a2ddcd3849cded1fceeb9fd6d1c32e6cbecd568453ba50fc68f':
            raise ValueError('Unexpected test font')
        manager.routes['/font.ttf']=font
        luci = Path(sys.argv[4]).read_bytes()
        if digest(luci)!='0e0f01a90873b60a23b17f8f31ee7716bd6a20550031093cf400ea167b196ce1':
            raise ValueError('Unexpected synthetic input')
        import runpy
        generator=Path(sys.argv[3]).resolve().parents[2]/'crates/shinki-emu-ethornell-rs/web/tests/lifecycle_fixture.py'
        if digest(generator.read_bytes())!='d93ff4548b03716d90a04ad96cd15da954607ad248b9d23f3c979c816a47766e':
            raise ValueError('Review synthetic generator')
        eth=runpy.run_path(str(generator))['lifecycle']()
        manager.routes.update({'/ScRiPt.LpK':luci,'/system.arc':bytes(eth),
            '/ordinary.json':json.dumps(dict(schema='shinki.emu.core_repository.v2',entries=rows)).encode(),
            '/lab-regress.js':(here/'lab-regress.js').read_bytes()})
        for name in ['worker.js','gpu.js','core-loader.js']:
            manager.routes['/'+name]=(web/name).read_bytes()
    base = "default-src 'none'; base-uri 'none'; form-action 'none'; "
    manager.csp = base + "script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'; worker-src 'self'; frame-ancestors 'none'; frame-src "+host.origin
    host.csp = base + "script-src 'self' blob: 'wasm-unsafe-eval'; worker-src blob:; frame-ancestors "+manager.origin
    if ui:
        from ui_session import prepare
        prepare(manager,web,synthetic,raw,rows,font)
    foreign = serve(stack)
    foreign.csp = base + 'frame-src '+host.origin
    foreign.routes = {'/':f'<iframe src="{host.origin}/host.html"></iframe>'.encode()}
    for server in [manager,host,foreign]:
        print(server.origin,server.csp)
        Thread(target=server.serve_forever,daemon=True).start()
        stack.callback(server.shutdown)
    pw = stack.enter_context(sync_playwright())
    browser = pw.chromium.launch(channel='chrome',args=['--enable-automation'],ignore_default_args=['--mute-audio','--autoplay-policy=no-user-gesture-required'])
    stack.callback(browser.close)
    args = browser.new_browser_cdp_session().send('Browser.getBrowserCommandLine')['arguments']
    assert not any(arg.startswith(('--autoplay-policy','--mute-audio','--disable-web-security')) for arg in args)
    print('Chrome',browser.version,'default autoplay, no mute or web security override')
    if ui:
        from ui_session import exercise
        exercise(browser,manager,host,out,synthetic)
        sys.exit(0)
    page = browser.new_page()
    page.set_default_timeout(25000)
    cdp = page.context.new_cdp_session(page)
    nodes,edges = {},[]
    cdp.on('WebAudio.audioNodeCreated',lambda e:nodes.update({e['node']['nodeId']:e['node']['nodeType']}))
    cdp.on('WebAudio.nodesConnected',lambda e:edges.append((e['sourceId'],e['destinationId'])))
    cdp.send('WebAudio.enable')
    errors = []
    page.on('pageerror',lambda e:(errors.append(str(e)),print('PAGE ERROR',str(e)[:260])))
    page.on('console',lambda m:print(m.type,m.text[:200]) if m.type in ('error','warning') or m.text.startswith(('ethornell-rs','shinki.emu.lucifen')) else None)
    page.on('requestfailed',lambda r: print('FAIL',r.url[:85],r.failure))
    page.on('framenavigated',lambda f: print('FRAME',f.url[:85]))
    page.on('response',lambda r: print('HTTP',r.status,r.url[:85]) if r.status!=200 or 'host' in r.url else None)
    top_check = browser.new_page()
    assert top_check.goto(host.origin+'/host.html').status==403
    failures = []
    top_check.on('requestfailed',lambda request:failures.append((request.url,request.failure)))
    top_check.goto(foreign.origin)
    print('FOREIGN EMBED',failures)
    assert (host.origin+'/host.html','net::ERR_BLOCKED_BY_RESPONSE') in failures
    top_check.close()
    print('HOST TOP LEVEL DENIED')
    page.goto(manager.origin+'/plain.html')
    page.get_by_role('button',name='Start').wait_for()
    denied = page.evaluate('setup().catch(e=>e.message)')
    print('PLAIN',denied)
    assert denied == 'COOP/COEP required'
    page.goto(manager.origin)
    if len(sys.argv)>2:
        page.get_by_role('button',name='Start').wait_for()
        print('WORKER',page.evaluate("import('/lab-regress.js').then(()=>regress())"))
    for cycle in (1,2):
        if cycle==2:
            page.context.new_cdp_session(page).send('Network.setCacheDisabled',{'cacheDisabled':True})
            page.reload(wait_until='load')
        page.get_by_role('button',name='Start').wait_for()
        result = page.evaluate('setup()')
        print('INSTALL',result,'DOWNLOADS',manager.downloads)
        assert manager.downloads==1
        assert result==['wasm32-unknown-emscripten','document-v1',['Document plan denied']*3]
        if cycle==1:
            for invalid in ('oversize','path'):
                assert page.evaluate('bad=>start(bad).catch(e=>e.message)',invalid)=='Save denied'
            print('SAVE SIZE AND PATH DENIED')
            denied = page.evaluate('start(true).catch(e=>e.message)')
            print('ALTERED',denied)
            assert 'Untrusted module' in denied and not page.frames[1:]
        page.evaluate('''() => {
          const observer = new MutationObserver(() => {
            if (!document.querySelector('iframe')) return
            observer.disconnect()
            window.postMessage('document-ready',location.origin)
          })
          observer.observe(document.body,{childList:true})
        }''')
        page.get_by_role('button',name='Start').click()
        opened = page.evaluate('opening')
        saved = page.evaluate('restored')
        print('OPEN',cycle,opened,'RESTORED',saved)
        assert opened[0]['family']=='krkr' and opened[1]==1
        assert saved==([] if cycle==1 else [['savedata/probe.txt',14]])
        child = page.frames[1]
        for stage,color in [('open',(192,32,64) if cycle==1 else (32,64,192)),('click',(32,192,64))]:
            if stage=='click':
                page.get_by_role('button',name='Input').click()
                print('BEFORE RESUME', page.evaluate('sent'))
                child.get_by_role('button',name='Resume').click()
                level=page.evaluate('call("audio")')
                graph=[(nodes.get(a),nodes.get(b)) for a,b in edges]
                print('AUDIO',level,'GRAPH',graph[-10:])
                destinations = {a for a,b in edges if nodes.get(b)=='AudioDestination'}
                measured = {a for a,b in edges if nodes.get(b)=='Analyser'}
                assert destinations & measured, graph
                edges.clear()
                assert level[0]=='running' and level[1]>0
            data=child.locator('canvas').screenshot(path=out/f'lab-{cycle}-{stage}.png')
            image=Image.open(BytesIO(data)).convert('RGB')
            pixels=sum(1 for pixel in image.getdata() if pixel==color)
            print('PIXELS',stage,color,pixels)
            assert pixels>image.width*image.height//2
        isolated = child.evaluate("""async () => {
            let denied=false
            try { void parent.document } catch(e) { denied=e.name==='SecurityError' }
            const root=await navigator.storage.getDirectory()
            const names=[]
            for await (const name of root.keys()) names.push(name)
            return [crossOriginIsolated,denied,location.origin,names]
        }""")
        print('ISOLATED',isolated)
        assert isolated[:3]==[True,True,host.origin] and set(isolated[3]) <= {'vlfs-tmp'}
        closed=page.evaluate('stopLab()')
        print('CLOSE',closed)
        assert closed==[[3,0,'closed'],14,0]
        deadline=time.monotonic()+10
        while page.workers and time.monotonic()<deadline:
            page.wait_for_timeout(100)
        assert not page.workers
        print('WORKERS AFTER CLOSE',len(page.workers))
    assert not errors,errors
