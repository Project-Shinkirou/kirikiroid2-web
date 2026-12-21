#include <cstdio>
#include <cstring>
#include "platform/CCPlatformMacros.h"
#if !defined(__wasm32__) || !defined(__EMSCRIPTEN_PTHREADS__)
#error "Expected wasm32 pthreads"
#endif
NS_CC_BEGIN
CC_DLL const char* cocos2dVersion();
NS_CC_END
int main() {
    const char* version = cocos2d::cocos2dVersion();
    std::puts(version);
    return std::strcmp(version, "cocos2d-x-3.17.2") != 0;
}
