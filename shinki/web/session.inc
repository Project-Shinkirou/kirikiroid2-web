// One game per Emscripten runtime. A later launch gets a fresh module.
#include <math.h>
#include <string.h>
#define TEXT(s) { (const uint8_t *)(s), sizeof(s) - 1 }
static const ShinkiEmuBytes formats[] = {TEXT("tjs")};
static struct { uint64_t epoch; int cancelled; } game;
static int consumed;

static int fail(ShinkiEmuError *err, int status, const char *code) {
    if (err) {
        *err = (ShinkiEmuError){0};
        err->code_len = strlen(code);
        memcpy(err->code, code, err->code_len);
    }
    return status;
}

static int behavior(ShinkiEmuBytes key, uint32_t version) {
    static const char direct[] = "shinki.emu.direct_surface";
    if (!shinki_valid_key(key, version)) return ShinkiEmuINVALID_ARGUMENT;
    if (key.len != sizeof(direct) - 1 || memcmp(key.data, direct, key.len))
        return ShinkiEmuUNSUPPORTED;
    return version == 1 ? ShinkiEmuOK : ShinkiEmuINCOMPATIBLE;
}

static int describe(ShinkiEmuDescriptor *out, ShinkiEmuError *err) {
    if (!out) return fail(err, ShinkiEmuINVALID_ARGUMENT, "missing_descriptor");
    *out = (ShinkiEmuDescriptor){
        .header = {sizeof(*out), ShinkiEmuABI_VERSION},
        .behavior = behavior, .family_id = TEXT("krkr"), .plugin_id = TEXT("kirikiroid2-web"),
        .version = TEXT("0.1.0"), .display_name = TEXT("Kirikiroid2 Web"),
        .family_name = TEXT("KiriKiri"), .formats = formats, .format_count = 1
    };
    return 0;
}

EM_ASYNC_JS(int, boot_game, (), {
    try {
        if (!globalThis.crossOriginIsolated || !Module['gameHost']) return 1;
        await Module['gameHost'].boot();
        return 0;
    } catch (e) {
        Module['ownerError'] = e;
        try { await Module['gameHost'].shutdown(); } catch (_) {}
        return 6;
    }
});

EM_ASYNC_JS(int, end_game, (), {
    try { await Module['gameHost'].shutdown(); return 0; }
    catch (e) { Module['ownerError'] = e; return 6; }
});

EM_JS(int, send_pointer, (int kind, double x, double y), {
    try { Module['gameHost'].pointer(kind, x, y); return 0; }
    catch (e) { Module['ownerError'] = e; return 6; }
});

static int open_game(const ShinkiEmuOpenRequest *req, ShinkiEmuOpenResult *out,
                     ShinkiEmuError *err) {
    if (out) *out = (ShinkiEmuOpenResult){0};
    if (!req || !out || req->header.version != 4 || req->header.size < sizeof(*req)
        || !req->session_epoch)
        return fail(err, ShinkiEmuINVALID_ARGUMENT, "invalid_request");
    if (phase != idle || consumed)
        return fail(err, phase == ready && !game.epoch ? ShinkiEmuUNSUPPORTED :
                    ShinkiEmuINVALID_STATE, "runtime_unavailable");
    const char path[] = "/game/startup.tjs";
    if (!req->game_path.data)
        return fail(err, ShinkiEmuINVALID_STATE, "no_game_mounted");
    if (req->game_path.len != sizeof(path)-1 ||
        memcmp(req->game_path.data, path, sizeof(path)-1) ||
        req->configuration_count || req->module_owner || req->render_extent.width ||
        req->render_extent.height)
        return fail(err, ShinkiEmuUNSUPPORTED, "unsupported_request");
    phase = starting;
    consumed = 1;
    int rc = boot_game();
    if (rc) {
        phase = retired;
        return fail(err, rc, "runtime_boot_failed");
    }
    game.epoch = req->session_epoch;
    phase = playing;
    out->session = &game;
    out->context_epoch = out->output_epoch = game.epoch;
    // Rendering is owned by the browser canvas, no CPU surface is advertised.
    return 0;
}

static int input(ShinkiEmuSession session, const ShinkiEmuInputEvent *events,
                 size_t count, ShinkiEmuError *err) {
    if (session != &game || !game.epoch || phase != playing || game.cancelled)
        return fail(err, ShinkiEmuINVALID_STATE, "not_running");
    if (!events && count) return fail(err, ShinkiEmuINVALID_ARGUMENT, "missing_events");
    for (size_t i = 0; i < count; ++i) {
        const ShinkiEmuInputEvent *e = &events[i];
        if (!isfinite(e->x) || !isfinite(e->y))
            return fail(err, ShinkiEmuINVALID_ARGUMENT, "invalid_point");
        int kind;
        if (e->kind == ShinkiEmuINPUT_POINTER_MOVE) kind = 1;
        else if (e->kind == ShinkiEmuINPUT_POINTER_BUTTON && e->button == ShinkiEmuBUTTON_PRIMARY)
            kind = e->pressed ? 2 : 3;
        else return fail(err, ShinkiEmuUNSUPPORTED, "unsupported_input");
        int rc = send_pointer(kind, e->x, e->y);
        if (rc) return fail(err, rc, "pointer_failed");
    }
    return 0;
}

static int state(ShinkiEmuSession session, ShinkiEmuSessionState *out, ShinkiEmuError *err) {
    if (!out) return fail(err, ShinkiEmuINVALID_ARGUMENT, "missing_state");
    if (session != &game || !game.epoch || phase != playing)
        return fail(err, ShinkiEmuINVALID_STATE, "not_running");
    *out = (ShinkiEmuSessionState){
        .state = game.cancelled ? ShinkiEmuSESSION_FINISHED : ShinkiEmuSESSION_RUNNING,
        .context_epoch = game.epoch, .output_epoch = game.epoch
    };
    return 0;
}

static void cancel(ShinkiEmuSession session) {
    if (session == &game && game.epoch) game.cancelled = 1;
}

static int close_game(ShinkiEmuSession session, ShinkiEmuError *err) {
    if (session != &game || !game.epoch || phase != playing)
        return fail(err, ShinkiEmuINVALID_STATE, "not_running");
    phase = stopping;
    game.epoch = 0;
    int rc = end_game();
    phase = retired;
    return rc ? fail(err, rc, "shutdown_failed") : 0;
}
