# KiriKiri Web 接入检查

本地候选基线 Project-Shinkirou/kirikiroid2-web shinki 6856ab4527478dc0aa7720d50a359a234e3b9e4c。
对照 ShinkiEMU f3f6e082fc049e89b0075a7f06f43a8e2b09585a 的 Platforms/Web/core-loader.js 和 worker.js、
CoreKit e1de471b7ae6c54a6c1e7fe1b9f1f27cec92d922、BGI b212b233630e9f36e7377db3d0f015eb394556a6 的 web/adapter.js。
探针只执行前述 loader 和公开引擎。未链接 CoreKit 或调用 BGI。

公开站点 https://krkr2.fenghengzhi.com/ 的 HTML 指向 master 443ccb37b181cebe2cdc4472f0aa8c58b88ed51e。
git diff 该版本与候选的 platforms/web 为空，CMakeLists.txt 和部分依赖有差异。无本地源码编译结论。
CMake 和 CI 指定 Emscripten 6.0.9，当前 PATH 无 emcc。此检查不依赖另装 SDK。
在候选根目录用 Python 3.10+、Playwright Python 和已安装的 Chrome 复测，先核对受信任的输入哈希。

~~~powershell
New-Item -ItemType Directory -Force .git/probe
$v='443ccb37b181cebe2cdc4472f0aa8c58b88ed51e-40426910458-1'
foreach ($f in 'index.js','index.wasm') {
  curl.exe -fsSL "https://krkr2.fenghengzhi.com/${f}?v=$v" -o ".git/probe/$f"
  Get-FileHash ".git/probe/$f"
}
python shinki/web/probe.py .git/probe/index.js .git/probe/index.wasm ../mw-ShinkiEMU/Platforms/Web/core-loader.js
curl.exe -sSL -D - https://project-shinkirou.github.io/shinkiemu/play/ -o NUL
~~~

探针退出成功只表明完成观测。以下为 Chrome 实测，依次为普通和隔离的回环地址，所有脚本和 Wasm 同源。哈希为 SHA-256。

~~~text
index.js 343419 ace6eca1625b214b87fd9f3959e9f555450cbe4c0fd88af4b93bd3b45962e4c8
index.wasm 22666739 be071f45c31ffe5f850d98e0241ca9ff2d7c5187abf4afb043ad8cab42aa0a7d
core-loader.js 723 be749a62618f26564106f3c8b3939261682a2baadfec5a9cdaeacd863d6707a6
159.0.8154.112
{"isolated": false, "sab": "undefined", "jspi": true, "gl2": true, "queryExport": false, "memoryImports": [{"module": "env", "name": "memory", "kind": "memory"}], "loaderError": "TypeError: module.default is not a function", "raw": {"initialized": true, "transfer": "DataCloneError: Failed to execute 'postMessage' on 'MessagePort': SharedArrayBuffer transfer requires self.crossOriginIsolated.", "tick": "function", "query": "undefined"}}
{"isolated": true, "sab": "function", "jspi": true, "gl2": true, "queryExport": false, "memoryImports": [{"module": "env", "name": "memory", "kind": "memory"}], "loaderError": "TypeError: module.default is not a function", "raw": {"initialized": true, "transfer": "sent", "tick": "function", "query": "undefined"}}
~~~

- 两组模块 Worker 都可编译 Wasm。独立 classic Worker 用 noInitialRun 到达 onRuntimeInitialized。实际引擎 wasmMemory 经 MessagePort 发送，只有 COOP same-origin 和 COEP require-corp 组成功。未验证 pthread 实际启动。正式 /shinkiemu/play/ GET 200 无这两个头，直接静态加载不足以支持该共享内存路径。未修改托管或验证额外隔离服务。
- 两组调用 Manager 原版 instantiate 都在 default 工厂处失败。公开 glue 是 classic script，未提供 Manager 工厂或 query。shinki/native 的 ABI v3 与 Web 目标无关。仅解决隔离仍无法进入 adapter.open。没有安装包、ABI 协商、Manager 会话、合成游戏运行、真实内容或性能结果。

## 最小接入边界

1. 在独立 Web 链接目标中提供 default({module_or_path}) 和真实的 shinki_emu_query，绑定 CoreKit v4 后由 adapter.open(module, query, host) 打开会话。core-loader.js 导入后立即撤销 Blob URL，pthread 延迟加载不能依赖这个地址。需为同源脚本、Wasm 和线程入口维持会话期资源生命周期。
2. platforms/web/main.cpp 启动 TVPAppDelegate。Cocos CCApplication-emscripten.cpp:25,68 自行注册回调，tick 需要有效 Application 指针。worker.js:123 同步 step 后立即取画面。需要由引擎持有指针和 JSPI 完成状态，串行驱动并发布完成帧，避免同时注册两套循环。保留输入、暂停、尺寸、音频与事件泵。当前探针没有调用 tick。
3. platforms/web/vlfs.js 的 onWriteClose/onUnlink 可接 host.write/remove。打开时恢复 host.saves 并用 host.readAt 提供按需读取。需处理回调写入失败、未完成写入、关闭请求及线程退出，再释放资源。用自制 startup.tjs 验证首帧、写入、删除、关闭和重开后再考虑生成包。

## 后续实测：独立宿主桥

以下步骤使用上述公开 JS/Wasm 对和 Manager loader。使用本机现有 emcc 6.0.6
(ce75e06884093bcefb86a6b8fd56a5d62a4cc245) 仅编译独立 owner.c。
单任务、私有配置和缓存。完整 libc 生成遇到 WinError 206，桥无需 libc，
故直接链接同一 SDK 的 compiler-rt/stack_ops.S。CMakeLists.txt:109 的 6.0.9
限制仍适用于引擎及 tests/web/pthread_jspi_smoke.cpp，未以 6.0.6 重建或替代。

~~~powershell
python shinki/web/build_owner.py $EMSDK/upstream ../.worktrees/codex/corekit-browser-v4
python shinki/web/probe.py .git/probe/index.js .git/probe/index.wasm ../mw-ShinkiEMU/Platforms/Web/core-loader.js .git/probe/owner.mjs
~~~

Chrome 159.0.8154.112 在 COOP/COEP 回环地址返回

~~~text
/bridge.js 6e5b7492bf49634cbd67ba5e87dae5da9babbbe7052e6f0025ba37be4143dd85
/owner.wasm 7ab1c09d8d184f75ec8d989899c2e6efed0a4d340bf7410e7baa5d773c957d8d
{"isolated": true, "abi": 4, "runtimeCycles": 2, "vlfs": "read/write/restore/unlink", "gameOpen": "unsupported"}
~~~

- Manager 原版 loader 的 Blob 路径加载桥。握手测试读取 C 表版本和布局，拒绝 v3 和空输出。该诊断表不提供描述、游戏或扩展。无可发布包。
- owner_start 通过 JSPI 等待专用 classic Worker 的预初始化和真实共享内存回传。无效路径失败后可重试。两次启动均拒绝并发启动和提前停止。owner_stop 终止尚未运行 main 的 Worker，二次终止失败。没有测试运行中游戏关闭或线程 join。
- files.js 将浏览器 File 交给原 VLFS，测试服务只在词法作用域内将其 window 参数绑定至 self。独立 fixture.js 使用新建的合成 startup.tjs 和内存 Map 测试 savedata/ 回调、重挂载和删除。未执行脚本，未接入 Manager 持久化或验证游戏实际存档路径。
- 真实引擎的 Application 指针只在主循环注册时传入。独立 owner.wasm 与引擎不共享地址空间。下一步需在 6.0.9 的引擎链接目标中捕获回调和参数并取得 JSPI 完成信号，验证 pthread 脚本定位和 Cocos/SDL 事件与渲染后才可启用 pump。当前没有暂停、帧、音频或输入能力。生产隔离要求不变。

## 6.0.9 同实例夹具与真实引擎帧验证

以下是两组独立产物。Chrome 159.0.8154.112 全部在带 COOP same-origin 和
COEP require-corp 的 127.0.0.1 临时端口运行。没有生成 Manager 安装包。

### 工具链和 pthread 夹具

按 .github/workflows/build-web.yml 的官方来源选用 emsdk tag 6.0.9，
提交 5eb0bde7585670252e8ba05e9d361627bffd08b5。emscripten-releases-tags.json
给出 f04ea239d533260dd1db760dd2d668d5f9a88d6b。按 emsdk_manifest.json 的
Windows 路径取包，实测 654169912 字节，CRC32C 和响应头均为 SL95uA==。
emcc 报 6.0.9-git，revision 4e4223852a0835923411059a3929907d7df1232e。
未 activate。私有缓存位于 .git/e609/cache，开启 EMCC_USE_NINJA=1 及
EMCC_CORES=2 解决默认批量编译 libc 的 WinError 206。

首次准备命令（已准备的目录跳过此段）

~~~powershell
git clone --depth 1 --branch 6.0.9 https://github.com/emscripten-core/emsdk.git .git/e609
curl.exe -fsSL https://storage.googleapis.com/webassembly/emscripten-releases-builds/win/f04ea239d533260dd1db760dd2d668d5f9a88d6b/wasm-binaries.zip -o .git/e609/sdk.zip
if ((Get-FileHash .git/e609/sdk.zip).Hash -ne 'F7512EAB6E69AD9D7DE5ADBF39E68D7D6773B317B13E70EC5003EF1D10F92980') { throw 'SDK mismatch' }
tar -xf .git/e609/sdk.zip -C .git/e609
~~~

复测命令。使用前述 CoreKit 提交、Python Playwright、Pillow、Chrome、Node 和 Ninja。

~~~powershell
python shinki/web/tests/build_pthread.py ../.worktrees/codex/corekit-browser-v4
python shinki/web/tests/frame.py --pthread
~~~

owner.c、platforms/web/pthread_jspi.c 和 tests/web/pthread_jspi_smoke.cpp
共同链接。query.js 在同一实例 main 前验证 v4 布局和 v3 拒绝。两次运行均得到
CoreKit v4 + pthread JSPI PASS，覆盖 32 个活跃线程、64 次复用、128 次退出和
join、冷启动子线程、创建失败与恢复。编译器提示 pthreadCreateProxied 为内部符号，
Chrome 提示主线程阻塞风险。此夹具只验证查询与线程机制，没有链接游戏引擎。

- linked.wasm SHA-256 54956e39df9eb9777438d0b25be9174ecb0fe1942921a2e501c7c14c53b4bb64
- linked.js SHA-256 13b33f3a5e264ae4a49acab0252e1086423694da0fba67b2c089939d7426e2a6

### 真实引擎与合成输入

~~~powershell
python shinki/web/tests/frame.py
python shinki/web/tests/frame.py --worker
~~~

第一条使用前述公开 index.js、index.wasm 以及 cmake/CreateStoredZip.py
从 ui/cocos-studio 生成的 assets.zip（本次 SHA-256
843df2bdbf1a5cf4c15f2ac153510ae13e61dec490c472868ef15f11703afe5f）。
自制 startup.tjs 创建 Window 和 Layer，鼠标按下改变填充色。未加载上游网页。
frame.js 经 Module.instantiateWasm 接管 Cocos 注册，在对应实例内封闭回调与
Application 参数，只向调用方暴露无指针 step 和 drain。注册符号和表名依赖
该构建。每次 step 等待 WebAssembly.promising 返回值兑现，期间拒绝重入。
drain 禁止新帧并等待在途调用。回调完成不等于 GPU 提交，测试另取实际截图。

两个独立浏览器上下文分别执行了 42 次回调。两轮均从画布中测得 251520 个
RGB(192,32,64) 像素，点击后测得 251520 个 RGB(32,192,64) 像素。
两轮排空后均拒绝继续 step。截图与日志留在 .git/probe。关闭和重开的是浏览器
上下文，未验证同一实例的游戏销毁、线程回收或存档持久化。

第二条返回 1。独立 Worker 中的实际 main 在 platforms/web/main.cpp:21
调用 platforms/web/jspi_jsc_mainloop_fix.js:152 的音频恢复安装函数，
因 document.addEventListener 抛出 ReferenceError: document is not defined。
需将真实可信手势和音频上下文交给页面宿主协作，不能靠关闭音频通过。
Manager worker.js 的同步 step 也仍须等到桥发布完成帧后再消费。

### 完整源码构建的独立门槛

本地只读检查已安装依赖，未拉取新的 vcpkg registry 或包。命令在独立 PowerShell 进程内运行。

~~~powershell
$env:EM_CONFIG="$PWD\.git\e609\config"; $env:EM_CACHE="$PWD\.git\e609\cache"; $env:EMCC_CORES='1'; $env:TEMP="$PWD\.git\e609"; $env:TMP=$env:TEMP; $em='.git/e609/install/emscripten';
$env:PATH="$PWD\.git\e609\install\emscripten;$env:PATH"; $env:EMCC_USE_NINJA='1'; $env:VCPKG_DISABLE_METRICS='1'; $env:CCACHE_DISABLE='1'; cmake --preset 'Web Release Config' -B .git/e609/engine "-DCMAKE_TOOLCHAIN_FILE=$PWD/.git/e609/install/emscripten/cmake/Modules/Platform/Emscripten.cmake" -DVCPKG_MANIFEST_INSTALL=OFF "-DVCPKG_INSTALLED_DIR=$PWD/.git/e609/vcpkg_installed" -DCCACHE_PROGRAM=OFF *> .git/e609/configure.log; Get-Content .git/e609/configure.log -Tail 19
~~~

6.0.9 版本门槛已通过，cpp/external/minizip/CMakeLists.txt:17 首先缺少
ZLIB_LIBRARY 和 ZLIB_INCLUDE_DIR。现有 vcpkg installed 只有 x64-windows。
需要 vcpkg-configuration.json 基线 b1e15efef6758eaa0beb0a8732cfa66f6a68a81d
及仓库 overlay 的 wasm32-emscripten 完整依赖集。ZLIB 是首项失败，其他依赖尚未逐个验证。

## 锁定 vcpkg 的 ZLIB 和文档宿主

在上述隔离的 SDK 中，先用 --use-port=zlib 构建官方 port 1.3.2，解压往返
24 字节通过。该 libz.a 的 SHA-256 为
da66fa90c0780460fdc623bb0dec8daea734ff22e06009e8135ebc9fcd0744d4。
正式 preset 随后改用仓库基线锁定的 1.3.1，未混用这两套头文件和库。

vcpkg 的 ports 和 scripts 在 .git/e609/vcpkg，来源为本机 Git 对象只读共享克隆，
checkout b1e15efef6758eaa0beb0a8732cfa66f6a68a81d。工具二进制复用本机
2026-03-04-4b3e4c276b5b87a649e66341e11553e8c577459c，未切换公共环境。
sdk/upstream 为本目录内指向 install 的 junction。以下命令在仓库根目录独立进程运行，
使用已准备好的目录。vcpkg 只写私有 buildtrees、downloads 和 installed。

~~~powershell
$env:EM_CONFIG="$PWD\.git\e609\config"; $env:EM_CACHE="$PWD\.git\e609\cache"; $env:EMCC_CORES='1'; $env:TEMP="$PWD\.git\e609"; $env:TMP=$env:TEMP; $em='.git/e609/install/emscripten'; $env:EMCC_USE_NINJA='1'; $env:EMCC_CORES='2'; $env:EM_PORTS="$PWD\.git\e609\ports"; $env:PATH="$PWD\.git\e609\install\emscripten;$env:PATH"; $base="$PWD\.git\e609"; $env:VCPKG_ROOT="$base\vcpkg"; $env:VCPKG_DOWNLOADS="$base\downloads"; $env:VCPKG_DISABLE_METRICS='1'; $env:VCPKG_BINARY_SOURCES='clear'; $env:VCPKG_MAX_CONCURRENCY='2'; $env:VCPKG_KEEP_ENV_VARS='EM_CONFIG;EM_CACHE;EM_PORTS;EMCC_USE_NINJA;EMCC_CORES;EMSCRIPTEN;TMP;TEMP'; $env:EMSCRIPTEN="$base\install\emscripten"; $env:EMSCRIPTEN_ROOT=$env:EMSCRIPTEN; $env:EMSDK="$base\sdk";
& "$env:VCPKG_ROOT/vcpkg.exe" install --classic zlib:wasm32-emscripten "--overlay-triplets=$PWD/vcpkg/triplets" "--overlay-ports=$PWD/vcpkg/ports" "--x-install-root=$base\vcpkg_installed"
$lib="$base/vcpkg_installed/wasm32-emscripten"
python "$em/emcc.py" shinki/web/tests/zlib.c -I "$lib/include" "$lib/lib/libz.a" -pthread -fwasm-exceptions -O1 -sASSERTIONS=2 -sEXIT_RUNTIME=1 -o .git/e609/check-pin.js
node .git/e609/check-pin.js
cmake -S shinki/web/tests -B .git/e609/owner-z -G Ninja "-DCMAKE_TOOLCHAIN_FILE=$PWD/.git/e609/install/emscripten/cmake/Modules/Platform/Emscripten.cmake" "-DPREFIX=$lib" "-DCMAKE_PROJECT_krkr2_INCLUDE=$PWD/shinki/web/attach.cmake" "-DKRKR_COREKIT=$PWD/../.worktrees/codex/corekit-browser-v4"
cmake --build .git/e609/owner-z -j 2
node .git/e609/owner-z/krkr2.js
$env:PATH="$PWD\.git\e609\install\emscripten;$env:PATH"; $env:EMCC_USE_NINJA='1'; $env:VCPKG_DISABLE_METRICS='1'; $env:CCACHE_DISABLE='1'; cmake --preset 'Web Release Config' -B .git/e609/engine-pin "-DCMAKE_TOOLCHAIN_FILE=$PWD/.git/e609/install/emscripten/cmake/Modules/Platform/Emscripten.cmake" -DVCPKG_MANIFEST_INSTALL=OFF "-DVCPKG_INSTALLED_DIR=$PWD/.git/e609/vcpkg_installed" -DCCACHE_PROGRAM=OFF "-DZLIB_LIBRARY=$PWD/.git/e609/vcpkg_installed/wasm32-emscripten/lib/libz.a" "-DZLIB_INCLUDE_DIR=$PWD/.git/e609/vcpkg_installed/wasm32-emscripten/include" "-DCMAKE_PROJECT_krkr2_INCLUDE=$PWD/shinki/web/attach.cmake" "-DKRKR_COREKIT=$PWD/../.worktrees/codex/corekit-browser-v4" *> .git/e609/configure-pin.log; Get-Content .git/e609/configure-pin.log -Tail 19
~~~

- vcpkg 的 madler-zlib-v1.3.1.tar.gz SHA-256 为 17e88863f3600672ab49182f217281b6fc4d3c762bde361935e436a95214d05c。
  仓库 triplet 的 -pthread -fwasm-exceptions 生效。目标 libz.a SHA-256 为
  6f31576d406d19138f5f0d8c616e1d23b7fe1e57df83d21314b06f0e44e78517。
- 两个 Node 检查均输出 zlib 1.3.1 roundtrip 24。attach.cmake 在测试目标中
  成功保留原 tick 导出设置并加入 owner.c。owner-z/krkr2.wasm SHA-256 为
  fba514e3f69a12751b2c25547b007e8094f423c234356e1a090659b7538d877a，
  有 shinki_emu_query、owner_start 和 owner_stop 导出。只含测试程序和诊断桥。
- 正式 preset 找到 1.3.1 后在 cpp/core/tjs2/CMakeLists.txt:129 停止，
  缺 BoostConfig.cmake 或 boost-config.cmake（Boost::locale 1.88.0#1）。
  完整日志 .git/e609/configure-pin.log。完整清单 dry-run 共 118 包。实际安装
  剩余 116 包，100 秒限时到达时在第 2 包 7zip 26.4 的 182/289，Ninja 输出
  build stopped: interrupted by user。由本地计时器中断，无残留编译进程。
  详见 .git/e609/manifest.log 和 .git/e609/vcpkg/buildtrees/7zip/install-wasm32-emscripten-rel-out.log。
  下一步需在以上环境给完整安装留出更长时间，然后重跑 preset 并构建 krkr2。
  本轮没有完成真实引擎与 ABI 的联合链接。

~~~powershell
& "$env:VCPKG_ROOT/vcpkg.exe" install --triplet=wasm32-emscripten "--x-install-root=$base\vcpkg_installed"
~~~

### 页面拥有引擎和音频的实验路径

~~~powershell
python shinki/web/tests/frame.py --host
~~~

公开引擎和自制 TJS 使用真实 document、OpenAL 和原版可信手势监听器。
document-host.js 在页面持有当前实例，专用 Worker 经 MessagePort 请求帧和排空，
跨线程只传命令、序号和结果。页面等待 JSPI 兑现才确认。没有伪造 DOM 或用户手势。
测试生成 44100 Hz 双声道 16 位正弦 WAV。启动脚本立即播放时曾在调度阶段超时，
本次通过的脚本在画布点击时创建 WaveSoundBuffer(win) 并启动播放，未验证自动播放。

Chrome 159.0.8154.112 两轮每轮完成 41 帧，点击前后各有 251520 个目标色像素。
在 OpenAL 主增益节点并联 AnalyserNode，两轮 AudioContext 均为 running，峰值
0.015624618157744408 和 0.01562347449362278。排空后关闭实际音频上下文，
验证其为 closed 并拒绝后续帧，终止测试调度 Worker 后释放页面，在新浏览器上下文重开。
证据在 .git/probe/host.log。未验证原生会话析构、同一引擎实例重开或存档落盘。
Manager 现有 player.js 将画布转交 Worker 并独立创建音频上下文，故此页面宿主
还需 Manager 选择对应运行路径。未改 Manager，无可安装包。

## 隔离依赖续建记录

沿用本工作树 .git/e609 的 SDK、vcpkg 和 wasm32-emscripten triplet，双路并行。
7zip 26.4 复用原有 182 个目标文件，Oniguruma 6.9.10 复用已生成的静态库，
两者使用私有续建端口。Oniguruma 的附带测试未完成。Boost::locale 1.88.0#1、
unrar 6.0.7#1 均已安装。再次检查时以上三库及 ZLIB 1.3.1 的文件哈希不变。

仓库基线的 WinFlexBison 2.5.24 只包含 GNU Bison 3.7.4。
改用 [WinFlexBison 2.5.26 官方发布包](https://github.com/lexxmark/winflexbison/releases/download/v2.5.26/win_flex_bison-2.5.26.zip)，
对照发布 API 的 digest 验证 SHA-256
d6b348e63ef2a1101298ace92f70db4ce917af9ac85afd4e822bea9aa7f9e18a。
解压到 .git/e609/bison26。win_bison.exe 的 SHA-256 为
631e45ab6a90bb6039b4c268dd1c7b8780c70b07d24c9afbcdfd8f8c47048f64。
只在隔离构建中传入 -DBISON_EXECUTABLE 指向该文件。--version 为 GNU Bison 3.8.2。
Web Release Config 已为 tjs、tjsdate、tjspp 生成三对 .tab.cpp/.tab.hpp。

本次安装了 bzip2 1.0.8#6、expat 2.7.1、liblzma 5.8.1、lz4 1.7.4 和 zstd 1.5.7。
libzstd.a SHA-256 为 64ddae27c072685862d4fa714bd870f5e0e0ffc01f802b43050fe2196ddbb30f。
LibArchive 3.7.7 源码包 SHA-256 为
fa62384995e8aa4f5a901c184fb5c91e56a29e24c05b6881a7f8fd5bbea694d2。
815 秒计时器在 LibArchive 配置期间退出，最后完成的函数检查是 getline。
完整 preset 仍在 cpp/core/base/CMakeLists.txt:43 缺少 LibArchive_LIBRARY 和
LibArchive_INCLUDE_DIR。未完成全引擎链接或 Manager 验证。

当前本机工作树的续建命令如下。先确认没有活动写入进程。vcpkg 可能重新执行
未完成的 LibArchive 配置检查。原始日志快照和已通过检查的清单保留作证据，
没有向正式配置强制写入探测结果。

~~~powershell
. .git/e609/local-env.ps1
python .git/e609/resume.py 815 libarchive zstd
. .git/e609/configure-archive.ps1
~~~

本机证据位于 .git/e609 下的 resume.log、archive-configure.snapshot.yaml、
archive-hashes.txt、configure-archive.log。以上脚本及缓存仅存在于本机工作树。

### LibArchive 3.7.7 续建结果

上次超时前 getline 已成功，getpwnam_r 的 glibc stub 检查尚未完成。
vcpkg_cmake_configure 会清理生成目录。此次在同一 wasm32-emscripten-rel
目录仅复用日志中 68 项成功检查，重新执行失败及未完成项。getpwnam_r
检出成功，配置耗时 593.5 秒，archive_static 以 -j2 完成 123/123。
本机临时 overlay 从该目录继续安装和修正静态头文件，未改上游 port。
安装前后 libarchive.a 的 SHA256 均为
F57E911D4BEDF5C87A916E846F6CCDBB4E6B029861AC243D0089DCB3A65EDC96。

本机隔离环境下复验安装后的头文件、运行时版本和合成条目元数据（Emscripten 6.0.9）：

~~~powershell
. .git/e609/local-env.ps1
$t="$base/vcpkg_installed/wasm32-emscripten"
$lib="$t/lib"
python "$em/emcc.py" shinki/web/tests/archive.c -I "$t/include" -DLIBARCHIVE_STATIC "$lib/libarchive.a" "$lib/libzstd.a" "$lib/liblz4.a" "$lib/liblzma.a" "$lib/libbz2.a" "$lib/libz.a" "$lib/libexpat.a" -pthread -fwasm-exceptions -sASSERTIONS=2 -sEXIT_RUNTIME=1 -O1 -o "$base/archive-installed-check.js"
if ($LASTEXITCODE) { throw 'Probe link failed' }
node "$base/archive-installed-check.js"
~~~

输出为 libarchive 3.7.7 header=3007007 wasm32 pthreads metadata PASS。
本机 .git/e609 下的 archive-once-configure.log、archive-once-build.log、
archive-installed-proof.txt 和 configure-after-archive.log 保存了证据。
Web Release 已找到目标 LibArchive，随后 cpp/core/base/CMakeLists.txt:45
缺少 cocos2dxConfig.cmake 或 cocos2dx-config.cmake。cocos-plan.log
预检指向仓库 overlay 的 cocos2dx:wasm32-emscripten@3.17.2#44。
全引擎与 ABI 尚未联合链接，未验证 Manager 会话。

### cocos2dx 3.17.2#44 续建结果

仓库 vcpkg/ports/cocos2dx 锁定的 cocos2d-x-3.17.2.tar.gz 已通过 SHA512 校验。
Emscripten 6.0.9 在自动构建 libpng 和 FreeType 时将 WASM_LEGACY_EXCEPTIONS
写成 True，emcc 要求 1/0。使用 SDK 的 libpng-mt-legacysjlj 和
freetype-legacysjlj 变体保留原异常模式。前者单独构建 embuilder 生成的
Ninja 子目录，后者仅在 embuilder 子进程关闭 Ninja，避免重建无关系统库。
本机临时 overlay 从原生成目录继续 vcpkg_cmake_install 和配置文件修正，
保留 577 个对象文件。未修改 SDK、引擎源码或仓库 port。

安装后 libcocos2d.a SHA256 为
2190CF3A937AEBEC936D682598A99F80774D10BC510D9D549AA9AFF3196EE72E。
以下测试仅链接并调用版本符号，在 Node 下输出 cocos2d-x-3.17.2。

~~~powershell
. .git/e609/local-env.ps1
$t="$base/vcpkg_installed/wasm32-emscripten"
python "$em/em++.py" shinki/web/tests/cocos-version.cpp -I "$t/include/cocos" "$t/lib/libcocos2d.a" -pthread -fwasm-exceptions -O1 -sEXIT_RUNTIME=1 -o "$base/cocos-check.js"
if ($LASTEXITCODE) { throw 'Probe link failed' }
node "$base/cocos-check.js"
~~~

本机 .git/e609/configure-after-cocos.log 记录 Web Release 已找到目标
share/cocos2dx/cocos2dx-config.cmake，随后 cpp/core/movie/CMakeLists.txt:52
缺少 FFMPEG。resume.log 的 dry-run 指向仓库 ffmpeg:wasm32-emscripten@3.3.9。
尚未生成完整引擎或验证 Manager 生命周期。

### FFmpeg 3.3.9 隔离重建及链接验证

上一次续建的 vcpkg_cmake_get_vars 间接清空了 FFmpeg 派生目录。原 1280 个
对象无法恢复。修正后的临时 overlay 在函数内将 CURRENT_BUILDTREES_DIR
指向 kk-vars-only。单独的哨兵测试运行实际工具链探测，确认 rel 和 dbg
标记均保留，随后主动终止以免安装测试包。新建独立目录，从仓库锁定的
ffmpeg/ffmpeg n3.3.9 和原补丁重新构建，未复用旧对象。Emscripten 6.0.9
以 -j2 完成 1453 个对象的编译及六个静态库的安装。隔离目录下的证据见
.git/e609/ff-recovery/{probe.log,fresh.log,libs.sha256,link.log,check.log}。

~~~powershell
. .git/e609/local-env.ps1
$x="$base/ff-recovery"
$t="$base/vcpkg_installed/wasm32-emscripten"
$libs=@('avfilter','avformat','avcodec','swresample','swscale','avutil') | ForEach-Object {"$t/lib/lib$_.a"}
python "$em/emcc.py" shinki/web/tests/ffmpeg.c -I "$t/include" $libs "$t/lib/libz.a" -pthread -fwasm-exceptions -O1 -sEXIT_RUNTIME=1 -o "$x/ff-check.js"
if ($LASTEXITCODE) { throw 'FFmpeg link failed' }
node "$x/ff-check.js"
if ($LASTEXITCODE) { throw 'FFmpeg check failed' }
~~~

六库版本与头文件一致，2×2 自制像素 RGB 到 BGR 转换通过。仅验证可信合成
输入，未验证视频解码。生产前须独立评审 FFmpeg 版本更新与支持状态。
Web Release 已找到 FFmpeg，随后 cpp/core/sound/CMakeLists.txt:41 缺少
Vorbis，预检列出 libogg 1.3.6#1 和 libvorbis 1.3.7#4。完整引擎与 ABI
尚未联合链接，Manager 会话仍未验证。

### Ogg/Vorbis 合成往返测试

Web 工作流锁定 vcpkg b1e15efef6758eaa0beb0a8732cfa66f6a68a81d。
xiph/ogg v1.3.6（端口 #1）和 xiph/vorbis v1.3.7（端口 #4）
按仓库 wasm32-emscripten triplet 构建。仅在 Wasm 内存文件系统写入
自制方波，编码后经 Vorbisfile 解码，检查声道数、采样率、样本数和能量。
本机 Emscripten 6.0.9 与 Node 实测输出如下。

~~~
Xiph.Org libVorbis 1.3.7 mono 44100 samples=4096 energy=257.071
~~~

~~~powershell
. .git/e609/local-env.ps1
$x="$base/audio"
$t="$base/vcpkg_installed/wasm32-emscripten"
$libs=@('vorbisfile','vorbisenc','vorbis','ogg') | ForEach-Object {"$t/lib/lib$_.a"}
python "$em/emcc.py" shinki/web/tests/vorbis.c -I "$t/include" $libs -pthread -fwasm-exceptions -O1 -sEXIT_RUNTIME=1 -o "$x/vorbis.js"
if ($LASTEXITCODE) { throw 'Vorbis link failed' }
node "$x/vorbis.js"
if ($LASTEXITCODE) { throw 'Vorbis round trip failed' }
~~~

Web Release 随后通过 Opus、OpusFile、WebP、libjpeg-turbo、OpenCV 4.12.0
及 Boost 1.88.0 的 Phoenix、Spirit、Iostreams 配置检查，继续到
cpp/plugins/layerex_draw/CMakeLists.txt:22 的 libgdiplus。依赖日志、
源码 SHA512 和库 SHA256 位于本机 .git/e609/audio/ 下的 run.log、
sources.sha512 和 verified-libs.sha256。此测试没有运行 Manager 音频路径。

### 真实 Web 引擎与诊断桥同实例链接

本次已跨过 libgdiplus 和链接阶段。上轮 GLib 配置因时间上限中断，未生成
Meson coredata。新目录沿用同一交叉配置，long 对齐检查结果为 4。
GLib 2.86.3、libexif 0.6.25、TIFF 4.7.0 和 libgdiplus 5.6.1#6
已安装到隔离的 wasm32-emscripten 目录。前序 39 库及新增四库哈希均已复核。

使用 Web Release Config、Emscripten 6.0.9、CoreKit
e1de471b7ae6c54a6c1e7fe1b9f1f27cec92d922 和本仓库的 attach.cmake。
首次编译时 SDL2_ttf 请求 libfreetype.a 导致嵌套的 SDK 缓存锁断言。
在独立子进程使用 SDK embuilder build freetype（EMCC_USE_NINJA=0）
准备相应端口。确认 layerExImage 位于仓库锁定的
23a9214f9b6e9bc3267b964707efa269c041b919 后重新生成并增量编译，
两个插件源文件均已编译。krkr2 目标链接了 platforms/web/main.cpp 和
shinki/web/owner.c。本机命令使用 .git/e609 下的隔离配置和已安装依赖。

~~~powershell
. .git/e609/local-env.ps1
& .git/e609/audio/configure.ps1
cmake --build .git/e609/engine-pin --target krkr2 --parallel 2
python shinki/web/tests/frame.py --engine
python shinki/web/tests/frame.py --engine --host
~~~

本轮产物 SHA256 见 .git/e609/audio/engine.sha256。

| 产物 | SHA256 |
| --- | --- |
| index.js | 0ee090319626f023e2bc010cd919c1435c6ba265da2a3673bf5248e013f9047a |
| index.wasm | 04e9db66795022b583a14d816e29a9554b3349e51a9526099442cad36d51c031 |

--engine 使用本地 engine-pin 中的 JS 与 Wasm。Chrome 159.0.8154.112 在
127.0.0.1、COOP same-origin、COEP require-corp 下验证跨源隔离、ABI v4
布局和拒绝 v3。每轮用两个独立浏览器上下文启动自制 TJS，画布在点击前后
各有 251520 个目标色像素。--host 通过 JSPI owner_start 启动调度，
Worker 经 MessageChannel 请求帧，文档持有引擎实例与 OpenAL。自制音调
在 Web Audio 分析器中有非零信号。owner_stop 等到第 42 帧排空，关闭音频，
拒绝后续帧。直接帧测试及两次 --host 测试均通过。证据见 .git/e609/audio/
下 engine-direct.log、engine-owner.log、engine-repeat.log 及 engine-test/。

**仍缺 Manager 会话接入。** TJS 在文档宿主中已由上游入口启动。诊断桥
check_open 在调度前、就绪后、停止后分别返回 INVALID_STATE、UNSUPPORTED、
INVALID_STATE。describe 仍未实现。下一步需把实际游戏打开、输入和保存生命周期
交给 ABI 宿主并验证会话所有权。这里没有 Manager 安装包、Manager PCM 回调、
存档读写或同实例游戏重开结论。测试只使用合成内容，不涵盖性能和真实游戏。

## ABI v4 真实会话和 Manager 接口复验

本轮从 dbd83720d20d2ba4d01dea00031567e6ed96132d 继续。上一节的
check_open 仍测试无挂载的旧诊断入口。新入口在真实 krkr2 目标中启用
KRKR_WEB_SESSION，describe 返回 krkr / kirikiroid2-web / 0.1.0。
web_open 经同一个 ABI 表和 JSPI 启动 /game/startup.tjs，逐帧等待引擎
TVPGetWindowCount() 大于零。帧仍由 frameOwner 驱动，指针经 ABI input
到浏览器 canvas。每个实例只打开一次，页面可以另建实例重开。未承诺
任意 TJS 启动成功、游戏自然结束、完整输入、暂停或 CPU 帧输出。

### 本地复现

沿用上节已配置的 engine-pin、43 个目标库和 Emscripten 6.0.9。
CoreKit e1de471b7ae6c54a6c1e7fe1b9f1f27cec92d922，
Manager 872f9ac9f77839317c1a441b2d3201cb100a4b82。
只读使用 ../eth-web-local/target/site/pkg 的已构建 Manager 绑定，
测试先逐字节核对该 site 和 Manager 的七个相关 JS 文件。
在 KiriKiri Web 仓库根目录 运行，需 Chrome、Python Playwright 和 Pillow。

~~~powershell
. .git/e609/local-env.ps1
$env:CCACHE_DISABLE='1'
emcc -dumpmachine
cmake --build .git/e609/engine-pin --target krkr2 --parallel 2
if (!(Test-Path .git/e609/session/assets.zip)) {
  python cmake/CreateStoredZip.py .git/e609/session/assets.zip ui/cocos-studio
}
python shinki/web/build_glue.py
python -B -u shinki/web/tests/session.py ../mw-cut-manager ../eth-web-local/target/site
python -B -u shinki/web/tests/frame.py --engine --host
~~~

build_glue.py 收入静态 UI zip、原有 VLFS 和本地链接的 classic JS，
单独保留 pthread 启动脚本 URL。测试仅监听随机端口 127.0.0.1，使用
临时 Chrome 上下文、合成 TJS 和正弦波。Chrome 159.0.8154.112 结果见
.git/e609/session/verified.log 和 verified-frame.log。测试通过包含下列
两个预期失败，任一接口变化都需要重新核实。

* **安装失败。** emcc 报 wasm32-unknown-emscripten。Manager 的
  repository_entry 和 catalog.install 均报
  SHINKI_EMU_METADATA_SCHEMA_MISMATCH: runtime.target。参见
  core_runtime.rs 的 target_platform、Platforms/Web/src/lib.rs 的 TARGET
  和 core-distribution 的 web_target.rs。只有 wasm32-unknown-unknown
  在 Web 白名单。target-probe.zip 仅供负例，未完成全包来源、许可和发布
  审核，未改写目标，也未验证通过目标检查后的安装步骤。
* **正式 Worker 启动失败。** 独立将本地组件交给原 worker.js 测试宿主。
  无隔离时明确拒绝。COOP same-origin、COEP require-corp 下，栈顶
  _krkr2_install_web_audio_resume 报 document is not defined。
  platforms/web/main.cpp 在启动时调用 jspi_jsc_mainloop_fix.js 中的
  文档事件注册。后续还需要文档拥有的 OpenAL AudioContext 和输入。
  Manager 需明确支持对应目标及文档宿主或提供跨线程的正式宿主接口。
  未修改 Manager，未伪造 DOM，未将文档实验当成已安装的 Worker 核心。
* **文档宿主通过。** 相同 core-loader.js 和 adapter 在同页两轮均在第
  4 次 tick 观察到窗口。主键点击使首轮红色、次轮蓝色各变成绿色，
  每次目标色 251520 像素。TJS Array.save 写出 savedata/probe.txt，
  经 Manager storage.js 的 mount/persist 写到临时 OPFS，实测 14 字节。
  第二次重新 list、mount 后 Array.load 读回 probe 才绘制蓝色。未测
  用户目录、浏览器重启或完整 Manager 界面持久化。
* 文档侧将可信手势监听限定在单次会话内。点击恢复后原 OpenAL 图的
  Web Audio Analyser 峰值约 0.01562。未验证物理设备或 Manager PCM。
  重入打开返回 3。第 45 帧在途关闭，排空后才上报 kind 3，重复关闭
  返回 3，音频上下文关闭、VLFS 卸载，Playwright 和 CDP 均观测到零
  Worker。旧诊断回归仍为 [0, 42, 3, 3]。未测试商业内容、兼容性或性能。

本次本机 SHA-256，重新生成 zip 时文件时间及换行可能改变字节。

| 文件 | SHA-256 |
| --- | --- |
| index.js | d9d36d9f8b82849f8b2484c03c4f8c668fccae7be360347fd57ff6de52782524 |
| index.wasm | d67e347e9223e53c5e171385f91f4e455398e23e8c33441b4a1f0fd1342053a0 |
| assets.zip | 843df2bdbf1a5cf4c15f2ac153510ae13e61dec490c472868ef15f11703afe5f |
| glue.mjs | e67fb64c3abc6f7e56d71b209302a2c0568e374ab12639afbf721f69976e49ac |
| adapter.js | 0d99333246b4c0321ce1f1cb890873105c5c4e08ab1c56ed0b83751860f74fa9 |
| target-probe.zip | b1b16003cadb76711ba52a459b27e0e39a383c2315c87ece0333b602111c27b2 |
| shinki_emu_manager_web_bg.wasm | 5b538ee86cad3f04f8bfe8a0325fc8d4d662a65af3bdfc0ccdd35e18b2dcb609 |

## 独立 Manager 文档宿主实验

Manager 基线 872f9ac9f77839317c1a441b2d3201cb100a4b82，独立本地 checkout
相邻的 kk-mgr-lab 工作树，实验提交 6d523d470cc6c8dc07caee9f4779aba5d19fcf7b。
保留 c007c68bde826824c5d4fa6690652fa9eceaea69 的真实引擎、绑定与适配器，
上节负例用原版 Manager 复验仍通过。新包新增明确的 document-v1 声明和
源修订号，目标保留 wasm32-unknown-emscripten。沿用原构建输出，不重建静态库。
下列命令只供隔离联测，不应把实验入口加入正式托管。

先按 Manager 的 Platforms/Web/document-lab/README.md 构建 Web 绑定。
在 KiriKiri Web 仓库根目录 启动合成测试。最后三个参数供默认 Worker
回归，可以一并省略。程序只接受经过核对的本地组件 SHA-256。

~~~powershell
python -B -u shinki/web/tests/document_lab.py ../kk-mgr-lab ../luci-web/preview/v2 ../eth-web-local/target/site/v2 ../luci-web/fixture.lpk
~~~

Chrome 159.0.8154.112 本地记录位于 .git/e609/session/lab16.log，
截图 lab-1-open.png 至 lab-2-click.png。原版负例记录 baseline-lab.log。
Manager 端为实验页面，实际调用重编的 Rust 目录及 Package 校验、
catalog.install 和 storage.js，使用独立 IndexedDB 清单。未接入正式
Slint 界面、普通目录发现和 player.js 的完整游戏流程。

* 三个随机端口分别提供 Manager、可信文档和拒绝测试。文档入口仅允许
  iframe 导航，CSP frame-ancestors 固定为当前 Manager 来源，非授权嵌入
  触发 ERR_BLOCKED_BY_RESPONSE，直接导航 403。无 COOP/COEP 时拒绝。
  两端核对 origin 和 source，测试在握手时另发来自父窗口自身的 ready。
  绑定仅用一次性 MessageChannel。子页不能读 parent.document。
  Manager 禁止 blob 脚本，宿主允许本地脚本、已核验模块的 blob 和
  pthread，connect-src 继承 default-src none。二者均未开放 JS unsafe-eval。
* 真实包只下载一次。干净配置中点击 Start，首轮红色，点击 Input 后变绿。
  Manager 通过 mount/persist 写入其 OPFS 的 savedata/probe.txt，14 字节。
  第一次关闭后禁用缓存刷新顶层页面，第二次启动从 Manager 清单和目录恢复，
  TJS 读取 probe 后显示蓝色，再次点击变绿。四次各有 251520 个目标色像素。
  子页只看到自己的 vlfs-tmp，未传目录句柄。错误路径、4097 字节存档、
  被替换的适配器、错误目标及错误宿主都被拒绝。
* Chrome 默认音频策略，无强制播放或静音参数。两次在点击 Resume 之前
  AudioContext 已 running。分析器峰值 0.015625 和 0.015624618，
  CDP 确认测量节点与 AudioDestination 接在同一个 Gain 输出。
  没有测扬声器或 Manager PCM。两次关闭返回 kind 3、状态 0、音频 closed，
  页面移除 iframe，Worker 计数归零。
* 普通 Lucifen 和 Ethornell 仍由原 worker.js 启动和关闭，均拒绝文档权限。
  Lucifen 读取 80000 字节菜单图，首像素为 64/128/192/255。
  Ethornell 使用项目 lifecycle_fixture.py 的 lifecycle 合成脚本，
  收到 persist 事件和 1228800 字节 surface，仅验证读取长度。
  probe_only 的五字节负例不会处理正常关闭事件。

本地 SHA-256 记录如下。

| 文件 | SHA-256 |
| --- | --- |
| .git/e609/session/probe.zip | 6c4d4a5165c2892dd45d503f362cd9661994d8053cc1659194cac368f54d2e9d |
| Manager shinki_emu_manager_web_bg.wasm | 469e5e99a5e41cc983be515f982ed0fb7ce4178de2cdf86042f7f4d99267222f |
| Manager shinki_emu_manager_web.js | 66c4e678a3258b8b4e8dd494d8578c4f27b7372b62c5abcaf18c1e19ddcdd43f |

正式发布仍需独立无凭据的宿主站点、可信组件授权和完整 UI 生命周期评审。
端口隔离不能隔离 Cookie。测试仅使用临时浏览器配置和自制或仓库合成夹具。
该压缩包没有完成分发许可审核，未验证真实作品、性能或生产站点。

## 实际 Manager UI 生命周期验收

基于 7044c70101542176f252ec3ce949d698b990d5f8 继续，配套的隔离 Manager
提交为 91faf9c1c8c1f47ba26a649c924d18ec0095c7cf。该 checkout 在
相邻的 kk-mgr-lab 工作树。使用其 Platforms/Web/document-lab/README.md
中的离线命令编译 Web 绑定。沿用上节已核验的引擎与 probe.zip。
不需要修改首发 Manager、门户或托管设置。

在 KiriKiri Web 仓库根目录 执行下列两项。第一项实测真实 Slint UI，
第二项保留独立宿主的负例和 OPFS 回读。目录参数指向先前已核验的只读合成产物。

~~~powershell
python -B -u shinki/web/tests/document_lab.py --ui ../kk-mgr-lab ../luci-web/preview/v2 ../eth-web-local/target/site/v2 ../luci-web/fixture.lpk
python -B -u shinki/web/tests/document_lab.py ../kk-mgr-lab ../luci-web/preview/v2 ../eth-web-local/target/site/v2 ../luci-web/fixture.lpk
~~~

### 已验证

- Chrome 159.0.8154.112 临时配置，默认音频策略。Manager 通过真实的
  index.html、startup.js、manager.js、Rust 绑定和 Slint 画布启动。
  测试服务器按 web.py 为本地页面填充版本、启动样式、mirage 及绑定作用域
  的 ResizeObserver。实验标记、policy.js 和受信任的独立端口只在本地提供。
  外部订阅及元数据请求被 CSP 拒绝，预期日志中有离线错误。
- UI 测试将合成脚本拆为 startup.tjs、entry.tjs、scene.tjs，使用真实
  Scripts.execStorage 调用。浏览器目录输入扫描到 Kiri、BGI、Luci 三项。
  通过实际核心页逐个点击安装并确认。游戏详情页显示 Kirikiroid2 Web 0.1.0。
  无隔离时显示 COOP/COEP 提示。没有用脚本替换系统目录选择 API。
- 点击 Start game 后，隔离会话按钮要求可信事件且用户激活有效。
  程序触发的按钮点击被拒绝。授权启动后，在 iframe 创建期间按 Exit 取消，
  观测到零子框架、零 Worker，也没有增加成功会话历史。
- 两轮用鼠标直接点击文档画布。首轮红色 251520 像素，次轮读取 14 字节
  存档后蓝色 251520 像素。两次点击后均为绿色 307200 像素。Web Audio
  检测到 running，峰值约 0.01562，两个分析器均与 AudioDestination
  连接同一输出 Gain。实际 Manager 历史记录为 finished。所有退出后
  iframe 和 Worker 数均为零。
- 两轮之间禁用浏览器缓存并刷新顶层页面。Manager 的三个已装核心仍在，
  核心实验包只下载一次。重新选择原合成文件夹并确认 Reconnect，
  原记录复用，新增游戏数为零。此轮使用只读文件夹导入，14 字节存档
  由 Manager 的 IndexedDB 写入日志保留。独立实验另验 Manager OPFS。
  未验证操作系统文件夹选择对话框、外部目录持久授权或写回用户磁盘。
- 第二轮退出后，依次通过同一 Manager 游戏库进入 BGI、Lucifen。
  实测均使用原 worker.js，退出后有 finished 记录且无子框架或 Worker。
  独立实验仍拒绝错误目标、错误宿主、普通包取得文档权限、篡改模块、
  存档越界、未隔离启动、宿主顶层直接打开和第三来源嵌入。

### 本机证据及边界

证据位于 .git/e609/session/ui11.log、lab17.log、ui-cores.png、
ui-kiri.png、ui-installed-1.png、ui-detail.png、ui-consent-1.png、
ui-open-1.png、ui-click-1.png、ui-open-2.png、ui-click-2.png、
ui-BGI.png 和 ui-Luci.png。重复执行会更新截图。绑定哈希指生成文件，
测试服务器为 UI 另在内存中加上 web.py 的 ResizeObserver 导入。

| 产物 | SHA-256 |
| --- | --- |
| Manager Wasm | fcbf3772968bbde39cb4c5dfccf36a0c146979c857bc2d3a4fe765d2e5244f93 |
| Manager 绑定 JS | ad2b236bfc246d76e4bf687c7dd0dd778f25001b02a55189cff0a209a103fd31 |
| Kiri probe.zip | 6c4d4a5165c2892dd45d503f362cd9661994d8053cc1659194cac368f54d2e9d |

该实验只授权固定合成文件和单一存档槽。未验证正式站点、通用内容、
物理扬声器、Manager PCM、文档宿主菜单和扩展或真实性能。仍需独立受信任
无凭据站点、真实隔离响应头和人工分发审核，见 DISTRIBUTION_REVIEW.md。
