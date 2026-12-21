"""Compile only the diagnostic CoreKit + repository pthread fixture."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

base = Path('.git/e609').resolve()
sdk = base / 'install'
em = sdk / 'emscripten'
if (em / 'emscripten-revision.txt').read_text().strip() != '4e4223852a0835923411059a3929907d7df1232e':
    raise RuntimeError('Expected official emsdk 6.0.9 Windows build')
config = base / 'config'
config.write_text(
    f"LLVM_ROOT = '{sdk.as_posix()}/bin'\n"
    f"BINARYEN_ROOT = '{sdk.as_posix()}'\n"
    f"NODE_JS = [{Path(shutil.which('node')).as_posix()!r}]\n", encoding='utf-8')
env = dict(os.environ, EM_CONFIG=str(config), EM_CACHE=str(base / 'cache'),
           EMCC_CORES='2', EMCC_USE_NINJA='1', TEMP=str(base), TMP=str(base))
common = ['-pthread', '-fwasm-exceptions', '-O1']


def build(compiler, *args):
    subprocess.run([sys.executable, em / compiler, *args, *common], env=env, check=True)


include = Path(sys.argv[1]) / 'Source/FamilyApi/shinki-emu-abi/include'
build('emcc.py', '-c', 'platforms/web/pthread_jspi.c', '-o', '.git/e609/pthread.o')
build('emcc.py', '-c', 'shinki/web/owner.c', '-I', include, '-o', '.git/e609/owner.o')
build('em++.py', 'tests/web/pthread_jspi_smoke.cpp', '.git/e609/pthread.o',
      '.git/e609/owner.o', '--pre-js', 'shinki/web/tests/query.js',
      '-sJSPI_EXPORTS=["owner_start","owner_stop"]', '--js-library',
      'platforms/web/pthread_jspi.js', '-sJSPI=1', '-sPTHREAD_POOL_SIZE=0',
      '-sEXIT_RUNTIME=1', '-sASSERTIONS=2', '-sINITIAL_MEMORY=67108864',
      '-sDEFAULT_PTHREAD_STACK_SIZE=1048576', '-Wl,--wrap=pthread_create',
      '-Wl,--wrap=__pthread_create', '-Wl,--wrap=emscripten_builtin_pthread_create',
      '-o', '.git/e609/linked.html')
