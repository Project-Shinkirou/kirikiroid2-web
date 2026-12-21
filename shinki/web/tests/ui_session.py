"""Real Manager entry, local pinned catalog and synthetic directory test."""
from hashlib import sha256
import json
from pathlib import Path
from PIL import Image
import time
from tempfile import TemporaryDirectory


def prepare(server,web,synthetic,raw,rows,font):
    routes = server.routes
    html = (web/'index.html').read_text(encoding='utf8')
    html = html.replace('<head>', '<head><meta name="document-lab" content="loopback">')
    if 'name="document-lab"' not in html:
        html = html.replace('<title>', '<meta name="document-lab" content="loopback"><title>')
    import tomllib
    version=tomllib.loads((web.parents[1]/'Source/Manager/shinki-emu-manager/Cargo.toml').read_text('utf8'))['package']['version']
    html=html.replace('__MANAGER_VERSION__',version).replace('<!-- mirage -->',(web/'mirage.html').read_text('utf8'))
    key='/pkg/shinki_emu_manager_web.js'
    shim=b"import { ResizeObserver } from '../viewport.js'\n"
    if not routes[key].startswith(shim):
        routes[key]=shim+routes[key]
    routes['/'] = html.replace('/* splash */',(web/'splash.css').read_text(encoding='utf8')).encode()
    routes['/plain.html']=routes['/']
    for pattern in ['*.js','*.css','document-lab/*.js']:
        for p in web.glob(pattern):
            routes['/'+p.relative_to(web).as_posix()] = p.read_bytes()
    for icon in ['shinkiemu-icon','shinkiemu-mark','shinkirou-mark']:
        routes['/'+icon+'.svg']=(web.parents[1]/'Assets/Branding'/(icon+'.svg')).read_bytes()
    routes['/NotoSansJP-Variable.ttf'] = font
    catalog = json.loads(raw['/cores.json'])
    catalog['entries'].extend(rows)
    data = json.dumps(catalog).encode()
    routes['/v2/cores.json'] = data
    meta = dict(schema='shinki.emu.metadata.index.v1',
        source_commit='7044c70101542176f252ec3ce949d698b990d5f8',generated_at_unix_ms=0,
        files=[dict(path='cores.json',size=len(data),sha256=sha256(data).hexdigest())])
    routes['/v2/index.json'] = json.dumps(meta).encode()
    server.csp += "; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; font-src 'self'"


def exercise(browser,manager,host,out,synthetic):
    plain=browser.new_page(locale='en-US')
    plain.goto(manager.origin+'/plain.html')
    plain.locator('#splash').wait_for(state='detached',timeout=25000)
    print('UNAVAILABLE',plain.locator('#status').text_content())
    assert 'COOP/COEP required' in plain.locator('#status').text_content()
    plain.close()
    page = browser.new_page(locale='en-US',viewport={'width':1200,'height':850})
    page.set_default_timeout(20000)
    page.on('dialog',lambda d:(print('DIALOG',d.message[:72]),d.accept()))
    page.on('pageerror',lambda e:print('PAGE ERROR',str(e)[:190]))
    page.on('console',lambda m:print(m.type,m.text[:2000]) if m.type in ('error','warning') else None)
    page.on('response',lambda r:print('HTTP',r.url[:100]) if r.status!=200 else None)
    cdp = page.context.new_cdp_session(page)
    nodes,edges = {},[]
    cdp.on('WebAudio.audioNodeCreated',lambda e:nodes.update({e['node']['nodeId']:e['node']['nodeType']}))
    cdp.on('WebAudio.nodesConnected',lambda e:edges.append((e['sourceId'],e['destinationId'])))
    cdp.send('WebAudio.enable')
    page.goto(manager.origin)
    page.locator('#splash').wait_for(state='detached')
    page.wait_for_timeout(1000)
    print('STATUS',page.locator('#status').text_content())
    print('SOURCES',page.evaluate("""async()=> (await (await import('./storage.js')).state('sources-v4-layout2')).map(s=>[s.id,s.status,s.entries?.map(r=>r.plugin_id),s.error])"""))
    page.screenshot(path=out/'ui.png')
    with TemporaryDirectory(dir=out) as tmp:
        folder=Path(tmp)/'Synthetic'
        for name, paths in [('Kiri',synthetic),('BGI',{'/system.arc':manager.routes['/system.arc']}),
                            ('Luci',{'/ScRiPt.LpK':manager.routes['/ScRiPt.LpK']})]:
            (folder/name).mkdir(parents=True)
            for path,data in paths.items():
                (folder/name/path[1:]).write_bytes(data)
        def choose():
            page.locator('#folder').set_input_files(folder)
            page.wait_for_timeout(2000)
            print('GAMES',page.evaluate("""async()=> (await (await import('./storage.js')).state('games'))?.map(g=>[g.name,g.id,g.hits,g.history?.length])"""))
            print('STATUS',page.locator('#status').text_content())
        choose()
        page.screenshot(path=out/'ui-library.png')
        page.mouse.click(41,175)
        page.wait_for_timeout(600)
        page.screenshot(path=out/'ui-cores.png')
        def click(x,y):
            page.mouse.click(x,y)
            page.wait_for_timeout(450)
        click(245,376)
        page.screenshot(path=out/'ui-kiri.png')
        def inventory():
            return page.evaluate("""async()=> (await (await import('./storage.js')).state('cores-v4-layout2')??[]).map(([k,c])=>[k,c.entry.runtime.target,c.spec.host])""")
        for n,y in enumerate([375,375,448],1):
            click(205,y)
            click(1114,113)
            for attempt in range(12):
                page.wait_for_timeout(600)
                installed=inventory()
                if len(installed)==n:break
            print('INSTALLED',installed,page.locator('#status').text_content())
            page.screenshot(path=out/f'ui-installed-{n}.png')
            assert len(installed)==n
        click(40,61)
        click(380,195)
        page.screenshot(path=out/'ui-detail.png')
        def drained():
            deadline=time.monotonic()+10
            while page.workers and time.monotonic()<deadline:
                page.wait_for_timeout(100)
            print('RELEASED',len(page.frames)-1,len(page.workers))
            assert len(page.frames)==1 and not page.workers
        def open_kiri(cycle):
            click(905,233)
            page.screenshot(path=out/f'ui-consent-{cycle}.png')
            start=page.get_by_role('button',name='Start isolated session')
            start.wait_for(timeout=6000)
            assert not page.frames[1:]
            if not cycle:
                start.evaluate('button=>button.click()')
                page.wait_for_timeout(150)
                assert len(page.frames)==1 and start.is_visible()
                print('PROGRAMMATIC START REJECTED')
            start.click()
            page.locator('iframe').wait_for()
            if not cycle:
                page.locator('#exit').click()
                page.locator('#stage').wait_for(state='hidden')
                drained()
                print('CANCELLED')
                return
            page.get_by_text('Starting isolated session',exact=False).wait_for(state='detached')
            page.wait_for_timeout(350)
            page.screenshot(path=out/f'ui-open-{cycle}.png')
            frame=page.frames[1]
            print('HOST',frame.url)
            canvas=frame.locator('#canvas')
            canvas.click()
            page.wait_for_timeout(850)
            page.screenshot(path=out/f'ui-click-{cycle}.png')
            gesture=frame.get_by_role('button',name='Resume')
            gesture.click()
            page.wait_for_timeout(550)
            audio=json.loads(gesture.get_attribute('data-measured'))
            print('AUDIO',audio)
            assert audio[0]=='running' and audio[1]>0
            measured={a for a,b in edges if nodes.get(b)=='Analyser'}
            output={a for a,b in edges if nodes.get(b)=='AudioDestination'}
            assert measured & output,[(nodes.get(a),nodes.get(b)) for a,b in edges]
            print('OUTPUT: measured Gain directly connected to AudioDestination')
            edges.clear()
            for stage,color in [('open',(192,32,64) if cycle==1 else (32,64,192)),('click',(32,192,64))]:
                im=Image.open(out/f'ui-{stage}-{cycle}.png').convert('RGB')
                count=sum(v for v,c in im.getcolors(im.width*im.height) if c==color)
                print('PIXELS',stage,color,count)
                assert count>150000
            page.locator('#exit').click()
            page.locator('#stage').wait_for(state='hidden')
            result=page.evaluate("""async()=>{
                const {state}=await import('./storage.js')
                const game=(await state('games')).find(g=>g.name==='Kiri')
                const saved=await state('writes:'+game.id)
                return [game.history,saved?.['savedata/probe.txt']?.bytes?.length]
            }""")
            print('EXIT',result)
            assert len(result[0])==cycle and result[0][0]['ended_by']=='finished' and result[1]==14
            drained()
        open_kiri(0)
        open_kiri(1)
        page.screenshot(path=out/'ui-return.png')
        cdp.send('Network.setCacheDisabled',{'cacheDisabled':True})
        page.reload()
        page.locator('#splash').wait_for(state='detached')
        print('AFTER RELOAD',inventory(),'DOWNLOADS',manager.downloads)
        assert manager.downloads==1 and len(inventory())==3
        choose()
        page.screenshot(path=out/'ui-reconnected.png')
        click(382,186)
        page.screenshot(path=out/'ui-reselected.png')
        open_kiri(2)
        for name,x in [('BGI',188),('Luci',572)]:
            click(x,185)
            click(904,232)
            page.locator('#stage').wait_for(state='visible',timeout=9000)
            page.wait_for_timeout(1100)
            page.screenshot(path=out/f'ui-{name}.png')
            workers=[w.url for w in page.workers]
            print('DEFAULT WORKER',name,workers)
            assert len(page.frames)==1 and manager.origin+'/worker.js' in workers
            page.locator('#exit').click()
            page.locator('#stage').wait_for(state='hidden',timeout=10000)
            drained()
            history=page.evaluate("""async name=> (await (await import('./storage.js')).state('games')).find(g=>g.name===name).history""",name)
            print("SESSION",name,history)
            assert len(history)==1 and history[0]["ended_by"]=="finished"
