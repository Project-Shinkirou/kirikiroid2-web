"""Build only the pre-main owner with a private Emscripten cache."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

sdk, corekit = (Path(arg).resolve() for arg in sys.argv[1:])
output = Path('.git/probe').resolve()
output.mkdir(parents=True, exist_ok=True)
config = output / 'emconfig'
config.write_text(
    f"LLVM_ROOT = '{sdk.as_posix()}/bin'\n"
    f"BINARYEN_ROOT = '{sdk.as_posix()}'\n"
    f"NODE_JS = [{Path(shutil.which('node')).as_posix()!r}]\n", encoding='utf-8')
em = sdk / 'emscripten'
subprocess.run([
    sys.executable, em / 'emcc.py', 'shinki/web/owner.c',
    '-I', corekit / 'Source/FamilyApi/shinki-emu-abi/include',
    em / 'system/lib/compiler-rt/stack_ops.S', '-nostdlib', '--no-entry',
    '-O1', '-sJSPI=1', '-sJSPI_EXPORTS=["owner_start","owner_stop"]',
    '-sMODULARIZE=1', '-sEXPORT_ES6=1', '-sEXPORT_NAME=createOwner',
    '-sENVIRONMENT=worker', '-sFILESYSTEM=0', '-o', output / 'owner.mjs'
], check=True, env=dict(os.environ, EM_CONFIG=str(config),
                        EM_CACHE=str(output / 'cache'), EMCC_CORES='1'))
