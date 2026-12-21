#include <emscripten.h>

// Query the same engine as the JSPI tick, without retaining a window pointer.
extern int TVPGetWindowCount();
extern "C" EMSCRIPTEN_KEEPALIVE int web_window_count() {
    return TVPGetWindowCount();
}
