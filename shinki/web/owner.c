#include <emscripten.h>
#include "shinki_emu.h"

_Static_assert(ShinkiEmuCORE_LAYOUT == 0x53484b4900040002ULL, "CoreKit v4 required");

// Runtime readiness and an open game session are distinct states.
static enum { idle, starting, ready, playing, stopping, retired } phase;
EM_ASYNC_JS(int, change_runtime, (int start), {
    try {
        if (start) await Module['owner'].start();
        else await Module['owner'].stop();
        return 0;
    } catch (error) {
        Module['ownerError'] = error;
        return 6;
    }
});

EMSCRIPTEN_KEEPALIVE int owner_start(void) {
    if (phase != idle) return ShinkiEmuINVALID_STATE;
    phase = starting;
    int status = change_runtime(1);
    phase = status ? idle : ready;
    return status;
}

EMSCRIPTEN_KEEPALIVE int owner_stop(void) {
    if (phase != ready) return ShinkiEmuINVALID_STATE;
    phase = stopping;
    int status = change_runtime(0);
    phase = status ? ready : idle;
    return status;
}

static int extension(ShinkiEmuBytes key, uint32_t version, const void **out) {
    if (!out) return ShinkiEmuINVALID_ARGUMENT;
    *out = NULL;
    if (!shinki_valid_key(key, version)) return ShinkiEmuINVALID_ARGUMENT;
    return ShinkiEmuUNSUPPORTED;
}

#ifdef KRKR_WEB_SESSION
#include "session.inc"
#else
static int open_game(const ShinkiEmuOpenRequest *req, ShinkiEmuOpenResult *out,
                     ShinkiEmuError *err) {
    if (!req || !out || req->header.version != 4 ||
        req->header.size < sizeof(*req) || !req->session_epoch)
        return ShinkiEmuINVALID_ARGUMENT;
    *out = (ShinkiEmuOpenResult){0};
    return phase == ready ? ShinkiEmuUNSUPPORTED : ShinkiEmuINVALID_STATE;
}

static int describe(ShinkiEmuDescriptor *out, ShinkiEmuError *err) {
    return ShinkiEmuUNSUPPORTED;
}

static int input(ShinkiEmuSession session, const ShinkiEmuInputEvent *events,
                 size_t count, ShinkiEmuError *err) {
    return ShinkiEmuINVALID_STATE;
}

static int state(ShinkiEmuSession session, ShinkiEmuSessionState *out, ShinkiEmuError *err) {
    return ShinkiEmuINVALID_STATE;
}

static void cancel(ShinkiEmuSession session) {
    // No session can exist before game open is implemented.
}

static int close_game(ShinkiEmuSession session, ShinkiEmuError *err) {
    return ShinkiEmuINVALID_STATE;
}

#endif
static const ShinkiEmuCoreApi api = {
    .header = {sizeof(api), ShinkiEmuABI_VERSION},
    .layout = ShinkiEmuCORE_LAYOUT,
    .describe = describe,
    .open = open_game,
    .input = input,
    .state = state,
    .cancel = cancel,
    .close = close_game,
    .extension = extension,
};

EMSCRIPTEN_KEEPALIVE int shinki_emu_query(uint32_t version, const ShinkiEmuCoreApi **out) {
    if (!out) return ShinkiEmuINVALID_ARGUMENT;
    *out = NULL;
    if (version != ShinkiEmuABI_VERSION) return ShinkiEmuUNSUPPORTED;
    *out = &api;
    return 0;
}

EMSCRIPTEN_KEEPALIVE int check_open(void) {
    ShinkiEmuOpenRequest req = {.header = {sizeof(req), 4}, .session_epoch = 1};
    ShinkiEmuOpenResult out = {0};
    return api.open(&req, &out, NULL);
}

EMSCRIPTEN_KEEPALIVE uintptr_t query_slot(void) {
    static const ShinkiEmuCoreApi *slot;
    return (uintptr_t)&slot;
}

#ifdef KRKR_WEB_SESSION
// JSPI entry points use the same function table returned by shinki_emu_query.
static ShinkiEmuOpenResult opened;
static ShinkiEmuDescriptor descriptor;
EMSCRIPTEN_KEEPALIVE const ShinkiEmuDescriptor *web_describe(void) {
    return api.describe(&descriptor, NULL) == 0 ? &descriptor : NULL;
}
EMSCRIPTEN_KEEPALIVE int web_open(uint32_t epoch, uint32_t width, uint32_t height) {
    if (opened.session) return ShinkiEmuINVALID_STATE;
    ShinkiEmuOpenRequest req = {
        .header = {sizeof(req), ShinkiEmuABI_VERSION},
        .game_path = TEXT("/game/startup.tjs"), .session_epoch = epoch,
        .window = {.drawable_width = width, .drawable_height = height, .scale_factor = 1}
    };
    return api.open(&req, &opened, NULL);
}
EMSCRIPTEN_KEEPALIVE int web_pointer(int kind, double x, double y) {
    if (kind < 1 || kind > 3) return ShinkiEmuUNSUPPORTED;
    ShinkiEmuInputEvent event = {
        .kind = kind == 1 ? ShinkiEmuINPUT_POINTER_MOVE : ShinkiEmuINPUT_POINTER_BUTTON,
        .pressed = kind == 2, .button = ShinkiEmuBUTTON_PRIMARY, .x = x, .y = y
    };
    return api.input(opened.session, &event, 1, NULL);
}
EMSCRIPTEN_KEEPALIVE int web_state(void) {
    ShinkiEmuSessionState out = {0};
    return api.state(opened.session, &out, NULL) ? 0 : (int)out.state;
}
EMSCRIPTEN_KEEPALIVE int web_close(void) {
    ShinkiEmuSession session = opened.session;
    opened.session = NULL;
    return api.close(session, NULL);
}
#endif
