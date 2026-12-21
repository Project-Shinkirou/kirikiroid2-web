#include <libavcodec/avcodec.h>
#include <libavfilter/avfilter.h>
#include <libavformat/avformat.h>
#include <libavutil/avutil.h>
#include <libswresample/swresample.h>
#include <libswscale/swscale.h>
#include <stdio.h>
#include <string.h>

#if !defined(__wasm32__) || !defined(__EMSCRIPTEN_PTHREADS__)
#error "Expected wasm32 pthreads"
#endif

int main(void) {
    if (avcodec_version() != LIBAVCODEC_VERSION_INT ||
        avformat_version() != LIBAVFORMAT_VERSION_INT ||
        avfilter_version() != LIBAVFILTER_VERSION_INT ||
        avutil_version() != LIBAVUTIL_VERSION_INT ||
        swresample_version() != LIBSWRESAMPLE_VERSION_INT ||
        swscale_version() != LIBSWSCALE_VERSION_INT) return 1;
    printf("FFmpeg %s headers match all six libraries\n", av_version_info());
    if (strcmp(av_version_info(), "3.3.9")) return 2;

    const uint8_t rgb[12] = {255,0,0, 0,255,0, 0,0,255, 1,2,3};
    const uint8_t *src[4] = {rgb};
    const int stride[4] = {6};
    uint8_t pixels[64] = {0};
    uint8_t *dst[4] = {pixels};
    const uint8_t expected[12] = {0,0,255, 0,255,0, 255,0,0, 3,2,1};
    struct SwsContext *ctx = sws_getContext(2, 2, AV_PIX_FMT_RGB24,
        2, 2, AV_PIX_FMT_BGR24, SWS_POINT, NULL, NULL, NULL);
    if (!ctx) return 3;
    int rows = sws_scale(ctx, src, stride, 0, 2, dst, stride);
    sws_freeContext(ctx);
    if (rows != 2 || memcmp(expected, pixels, sizeof(expected))) return 4;
    puts("synthetic 2x2 RGB to BGR PASS");
    return 0;
}
