"""Negative Manager installation test. Do not relabel the Emscripten target."""
from hashlib import sha256
from io import BytesIO
from json import dumps
from zipfile import ZipFile, ZipInfo


def fixture(files, root, output, origin, document=False):
    def encode(value):
        return dumps(value, sort_keys=True).encode()

    plugin = 'kirikiroid2-web'
    version = '0.1.0'
    identity = dict(plugin_id=plugin, family_id='krkr')
    runtime = dict(display_name='Kirikiroid2 Web', target='wasm32-unknown-emscripten',
                   android_context='optional', implementations=[identity])
    common = dict(plugin_id=plugin, version=version, abi='shinki.emu.native.c.v4', runtime=runtime)
    spec = dict(**identity, version=version, display_name=runtime['display_name'],
                abi_layout='53484b4900040002', userFiles=['savedata/'], settings=[])
    library = 'shinki_emu_core.wasm'
    payload = {library: files['/index.wasm'], 'adapter.js': files['/adapter.js'],
               'bindings.js': files['/glue.mjs'], 'web.json': encode(spec),
               'licenses/LICENSE': (root/'LICENSE').read_bytes()}
    if document:
        spec['host'] = 'document-v1'
        payload['web.json'] = encode(spec)
        payload['source-commit.txt'] = b'c007c68bde826824c5d4fa6690652fa9eceaea69'
    inventory = [dict(path=k, sha256=sha256(v).hexdigest()) for k, v in payload.items()]
    manifest = dict(**common, schema='shinki.emu.core_package.v2', library=library, files=inventory)
    buf = BytesIO()
    with ZipFile(buf, 'w') as archive:
        archive.writestr(ZipInfo('core.json'), encode(manifest))
        for name, data in payload.items():
            archive.writestr(ZipInfo(name), data)
    body = buf.getvalue()
    name = 'probe.zip' if document else 'target-probe.zip'
    (output/name).write_bytes(body)
    files['/'+name] = body
    entry = dict(**common, platform='web-wasm32', license='Local test only, see licenses/LICENSE',
                 release_tag=version, url=origin+'/'+name, size=len(body),
                 sha256=sha256(body).hexdigest())
    print('TARGET PROBE', len(body), entry['sha256'])
    files['/cores.json'] = encode(dict(schema='shinki.emu.core_repository.v2', entries=[entry]))
