# Web 本地实验的分发审查清单

范围为 c007c68 引擎、独立文档宿主实验与合成包 probe.zip。这里记录本机证据及待核项，不作法律结论。没有准备可发布物。

## 人工审定项

- probe.zip 仅在 licenses/ 下携带仓库根 LICENSE。该文本含 W.Dee 及其他贡献者和第三方条款。需对照实际使用文件核对归属、修改说明、源码及许可文本。测试包标注 Local test only。不能把根文件视作全部第三方通知。
- bindings.js 内嵌 assets.zip。确认其中有 DroidSansFallback.ttf 与 DroidSansFallback.LICENSE.txt，后者载明字体署名及 Apache-2.0 相关说明。逐项核对 Cocos 界面图像和其他资源的来源、许可及其随包可见性，尚未审完。
- FFmpeg 3.3.9 的 copyright 提供 LGPL 文本，实际启用的组件、构建参数、静态链接、对应源码与重新链接材料另核。旧版本的维护状态和生产安全性另行评审。不能由单份文本推定整个 Wasm 的许可。
- 7zip 的通知明确区分文件及额外限制。UnRAR 的本机 SPDX 摘要标为 BSD-1-Clause，随附的原始文本却另列使用、分发条件。两者须按原始文件、实际纳入范围和组合方式人工核查，不能仅依据摘要。
- libgdiplus 的简短说明列出 GNU Library GPL 或 MPL 1.1，Cairo、GLib、gettext、图像和音频编解码器、OpenCV、Cocos2d-x 的聚合通知及其嵌套组件需逐项复核。还需核查 Boost 模块、头文件依赖、项目插件、CoreKit ABI 头、Emscripten 6.0.9 运行库和 ports、SDL/OpenAL、libc++、libm 和 libdl 等未由本表完整覆盖的输入。
- Manager 独立构建。其 Cargo 工作区声明 GPL-3.0-only，Web 包继承工作区设置。另核 Manager 根许可文件、Slint UI、Material 与图标、字体、着色器、绑定工具生成物及两端宿主的分发边界。Lucifen 和 BGI 仅为回归输入，不包含在本实验核心包，未审查其发布权利。
- 未验证其他平台、最终优化剔除、逐对象来源、许可证选择、兼容性、完整署名或源码交付。生产前需基于实际发布构建和具体分发方式重新审定。

## 本机静态链接输入

读取 .git/e609/engine-pin/build.ninja 中含 avcodec 的 LINK_LIBRARIES 行。53 个直接指名的 vcpkg 归档路径和按 -l 名称推定的路径去重后，64 项可对应到 42 个包。匹配来源为 .git/e609/vcpkg_installed/vcpkg/info 下的 wasm32-emscripten.list 清单。星号表示仅由 -l 名称匹配，尚未检查最终解析。归档被列为输入不代表其中每个对象均被纳入。版本来自清单文件名，不包含所有 port 修订。

下表摘要为原始 .git/e609/vcpkg_installed/wasm32-emscripten/share/包名/copyright 的 SHA-256，供复核文件变化。

| 包 | 版本 | 归档 | 通知摘要 |
| --- | --- | --- | --- |
| 7zip | 26.4 | `lib7zip.a` | dac8389b6bc39339537bc351772106afe7951cb242cdf03e855b67c3a683deb1 |
| boost-atomic | 1.88.0 | `libboost_atomic.a` | c9bff75738922193e67fa726fa225535870d2aa1059f91452c411736284ad566 |
| boost-charconv | 1.88.0 | `libboost_charconv.a` | c9bff75738922193e67fa726fa225535870d2aa1059f91452c411736284ad566 |
| boost-chrono | 1.88.0 | `libboost_chrono.a` | c9bff75738922193e67fa726fa225535870d2aa1059f91452c411736284ad566 |
| boost-container | 1.88.0 | `libboost_container.a` | c9bff75738922193e67fa726fa225535870d2aa1059f91452c411736284ad566 |
| boost-date-time | 1.88.0 | `libboost_date_time.a` | c9bff75738922193e67fa726fa225535870d2aa1059f91452c411736284ad566 |
| boost-iostreams | 1.88.0 | `libboost_iostreams.a` | c9bff75738922193e67fa726fa225535870d2aa1059f91452c411736284ad566 |
| boost-locale | 1.88.0 | `libboost_locale.a` | c9bff75738922193e67fa726fa225535870d2aa1059f91452c411736284ad566 |
| boost-random | 1.88.0 | `libboost_random.a` | c9bff75738922193e67fa726fa225535870d2aa1059f91452c411736284ad566 |
| boost-system | 1.88.0 | `libboost_system.a` | c9bff75738922193e67fa726fa225535870d2aa1059f91452c411736284ad566 |
| boost-thread | 1.88.0 | `libboost_thread.a` | c9bff75738922193e67fa726fa225535870d2aa1059f91452c411736284ad566 |
| brotli | 1.1.0 | `libbrotlicommon.a*`, `libbrotlidec.a*` | 3d180008e36922a4e8daec11c34c7af264fed5962d07924aea928c38e8663c94 |
| bzip2 | 1.0.8 | `libbz2.a` | c6dbbf828498be844a89eaa3b84adbab3199e342eb5cb2ed2f0d4ba7ec0f38a3 |
| cairo | 1.18.4 | `libcairo.a*` | 7ee8502424c07250c2baea9bc28911c2eaf5a8c2cf620ac65425b940a35bc2ed |
| cocos2dx | 3.17.2 | `libcocos2d.a`, `libext_clipper.a`, `libext_convertUTF.a`, `libext_edtaa3func.a`, `libext_md5.a`, `libext_poly2tri.a`, `libext_tinyxml2.a`, `libext_unzip.a`, `libext_xxhash.a`, `libext_xxtea.a` | 93ed65b0bcb60bfcf107ef867846fea4aa19692cd9faa325e45e24adc3406e64 |
| expat | 2.7.1 | `libexpat.a*` | 31b15de82aa19a845156169a17a5488bf597e561b2c318d159ed583139b25e87 |
| ffmpeg | 3.3.9 | `libavcodec.a`, `libavfilter.a`, `libavformat.a`, `libavutil.a`, `libswresample.a`, `libswscale.a` | b634ab5640e258563c536e658cad87080553df6f34f62269a21d554844e58bfe |
| fmt | 11.2.0 | `libfmt.a` | 07580f2a3b35709ce703d523f447b242f6dfec7582a8c0df102c7fa2849375f8 |
| fontconfig | 2.15.0 | `libfontconfig.a*` | 51a51aa9823704fd90bccc616cdd17ebabb5b2b3e9cbde886ca02c7002288067 |
| freetype | 2.13.3 | `libfreetype.a*` | eb017f4c45e70b0b4a083109ff262dc9ee001bb433a057574e50416338f152bc |
| gettext-libintl | 0.22.5 | `libintl.a*` | 3fe5361f24b7c49ba12911c08f5a33f9cb18871d95d9fb881f5b8a4793e04288 |
| glib | 2.86.3 | `libglib-2.0.a*` | fa6f36630bb1e0c571d34b2bbdf188d08495c9dbf58f28cac112f303fc1f58fb |
| libarchive | 3.7.7 | `libarchive.a` | b2cdf763345de2de34cebf54394df3c61a105c3b71288603c251f2fa638200ba |
| libexif | 0.6.25 | `libexif.a*` | 36b6d3fa47916943fd5fec313c584784946047ec1337a78b440e5992cb595f89 |
| libgdiplus | 5.6.1 | `liblibgdiplus.a` | 91f86875b1116ec9644f2a07a00f2046534fbe1658fd571100602c71655aca6c |
| libjpeg-turbo | 3.1.1 | `libjpeg.a`, `libturbojpeg.a` | 96f5b328adbb78eeaaec6980d73fd558cb1e4d62560ed615646bc3cf5e532430 |
| liblzma | 5.8.1 | `liblzma.a` | 616a3ad264ce29b8f1cb97e53037b139d406899ca8d1f799651e17bfa09830b8 |
| libogg | 1.3.6 | `libogg.a` | d2ab5758336489da61c12cc5bb757da5339c4ae9001f9bb0562b4370249af814 |
| libpng | 1.6.50 | `libpng16.a` | 16d9daaafbf63a31a5bdc91d4600972548fef5aaa1244202393288dbd079c49a |
| libvorbis | 1.3.7 | `libvorbis.a`, `libvorbisenc.a`, `libvorbisfile.a` | ec1815db59fcd302846df949d7424876cb2e2dc5ed1606c5fb0b36787b1cf43a |
| libwebp | 1.6.0 | `libsharpyuv.a`, `libwebp.a`, `libwebpdecoder.a`, `libwebpdemux.a` | 050b5ba2c8eb0bd3b996e12ef79312a1c62237f2de1b3c609843f00bb74744f3 |
| lz4 | 1.7.4 | `liblz4.a` | d15d99c8dc6b0ec22174c0e563a95bc40f9363ca7f9d9d793bb5c5a8e8d0af71 |
| oniguruma | 6.9.10 | `libonig.a` | 70ba5469ea0bab6e18a32d7009068f996503168d27be57747e08da34337ff26f |
| opencv4 | 4.12.0 | `libopencv_core4.a`, `libopencv_imgproc4.a` | e5313db48cd388bb81b5f748aa9ba8b979e592e49ca7cc612ad8c4b01168f6f2 |
| opus | 1.5.2 | `libopus.a` | 01e1167d54a096d123cf6dfbbeb19587278845c6481d2d66d545669846079551 |
| opusfile | 0.12+20221121 | `libopusfile.a` | 0267ae795ab744c4e0f9c45e249440fdf2e75dac8c804f36066b28649bf74aaf |
| pcre2 | 10.46 | `libpcre2-8.a*` | 99272c55f3dcfa07a8a7e15a5c1a33096e4727de74241d65fa049fccfdd59507 |
| pixman | 0.44.2 | `libpixman-1.a*` | fac9270f0987b96ff4533fca3548c633e02083cbba4a0172a3b149b2e4019793 |
| tiff | 4.7.0 | `libtiff.a` | 0780558a8bfba0af1160ec1ff11ade4f41c0d7deafd6ecfc796b492a788e380d |
| unrar | 6.0.7 | `libunrar.a` | 6ecc1687808b7d66b24f874755abfed7464d9751ed0001cd4e8e5d9bf397ff8a |
| zlib | 1.3.1 | `libz.a` | 845efc77857d485d91fb3e0b884aaa929368c717ae8186b66fe1ed2495753243 |
| zstd | 1.5.7 | `libzstd.a` | 434dca949c6da7c500413aef694539fe37f867dd1a94d83d4ed1d260194e2660 |
