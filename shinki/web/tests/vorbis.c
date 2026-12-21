#include <ogg/ogg.h>
#include <vorbis/vorbisenc.h>
#include <vorbis/vorbisfile.h>
#include <stdio.h>
#include <string.h>
#if !defined(__wasm32__) || !defined(__EMSCRIPTEN_PTHREADS__)
#error "Expected wasm32 pthreads"
#endif

int main(void) {
    vorbis_info info;
    vorbis_comment comment;
    vorbis_dsp_state dsp;
    vorbis_block block;
    ogg_stream_state stream;
    ogg_packet header[3], packet;
    ogg_page page;
    FILE *out = fopen("tone.ogg", "wb");
    if (!out) return 1;
    vorbis_info_init(&info);
    vorbis_comment_init(&comment);
    if (vorbis_encode_init_vbr(&info, 1, 44100, 0.4f) ||
        vorbis_analysis_init(&dsp, &info) || vorbis_block_init(&dsp, &block) ||
        ogg_stream_init(&stream, 17) ||
        vorbis_analysis_headerout(&dsp, &comment, header, header+1, header+2)) return 2;
    for (int i = 0; i < 3; i++) ogg_stream_packetin(&stream, header+i);
    while (ogg_stream_flush(&stream, &page)) {
        fwrite(page.header, 1, page.header_len, out);
        fwrite(page.body, 1, page.body_len, out);
    }
    float **pcm = vorbis_analysis_buffer(&dsp, 4096);
    for (int i = 0; i < 4096; i++) pcm[0][i] = (i % 100 < 50) ? 0.25f : -0.25f;
    vorbis_analysis_wrote(&dsp, 4096);
    vorbis_analysis_wrote(&dsp, 0);
    while (vorbis_analysis_blockout(&dsp, &block) == 1) {
        if (vorbis_analysis(&block, NULL) || vorbis_bitrate_addblock(&block)) return 3;
        while (vorbis_bitrate_flushpacket(&dsp, &packet) == 1) {
            ogg_stream_packetin(&stream, &packet);
            while (ogg_stream_pageout(&stream, &page)) {
                fwrite(page.header, 1, page.header_len, out);
                fwrite(page.body, 1, page.body_len, out);
            }
        }
    }
    fclose(out);
    ogg_stream_clear(&stream);
    vorbis_block_clear(&block);
    vorbis_dsp_clear(&dsp);
    vorbis_comment_clear(&comment);
    vorbis_info_clear(&info);

    OggVorbis_File vf;
    if (ov_fopen("tone.ogg", &vf)) return 4;
    if (ov_info(&vf, -1)->rate != 44100 || ov_info(&vf, -1)->channels != 1) return 5;
    int samples = 0, section = 0;
    double energy = 0;
    long n;
    while ((n = ov_read_float(&vf, &pcm, 512, &section)) > 0) {
        for (long i = 0; i < n; i++) energy += pcm[0][i] * pcm[0][i];
        samples += n;
    }
    ov_clear(&vf);
    printf("%s mono 44100 samples=%d energy=%.3f\n", vorbis_version_string(), samples, energy);
    return n == 0 && samples == 4096 && energy > 100 && energy < 500 ? 0 : 6;
}
