"""Wrap the locally linked classic script for the Manager ES module loader."""
from base64 import b64encode
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parents[1]
runtime = root / '.git/e609/engine-pin'
output = root / '.git/e609/session'
output.mkdir(exist_ok=True)
glue = (runtime / 'index.js').read_text(encoding='utf-8')
if 'Module["_web_open"]' not in glue or 'Module["_web_close"]' not in glue:
    raise SystemExit('Rebuild krkr2 with shinki/web/attach.cmake')
# Keep pthread entry bytes available after the Manager revokes its import URL.
# The generated classic code uses __filename for its own worker script URL.
parts = [
    (here / 'frame.js').read_text(encoding='utf-8'),
    'function installVLFS(window) {',
    (root / 'platforms/web/vlfs.js').read_text(encoding='utf-8'),
    '}',
    'function createEngine(Module, __filename) {',
    glue,
    """
    return {
      fs: () => FS,
      view: () => new DataView(wasmMemory.buffer),
      main: () => callMain([]),
      audio: () => AL.currentCtx,
      async release() {
        JSEvents.removeAllEventListeners()
        PThread.terminateAllThreads()
        const ctx = AL.currentCtx?.audioCtx
        if (ctx && ctx.state !== 'closed') await ctx.close()
      }
    }
    }
    """,
    "const assetData = '" + b64encode((output / 'assets.zip').read_bytes()).decode('ascii') + "'",
    (here / 'engine-glue.js').read_text(encoding='utf-8'),
]
(output / 'glue.mjs').write_text('\n'.join(parts), encoding='utf-8')
