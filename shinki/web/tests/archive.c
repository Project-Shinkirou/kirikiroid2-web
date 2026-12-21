#include <archive.h>
#include <archive_entry.h>
#include <stdio.h>
#include <string.h>
#if !defined(__wasm32__) || !defined(__EMSCRIPTEN__) || !defined(__EMSCRIPTEN_PTHREADS__)
#error "wasm32 Emscripten pthreads target required"
#endif
_Static_assert(ARCHIVE_VERSION_NUMBER == 3007007, "Unexpected header version");
int main(void) {
    if (archive_version_number() != ARCHIVE_VERSION_NUMBER) return 1;
    struct archive_entry *e = archive_entry_new();
    if (!e) return 2;
    archive_entry_set_pathname(e, "synthetic.txt");
    archive_entry_set_size(e, 23);
    const int ok = archive_entry_size(e) == 23 && !strcmp(archive_entry_pathname(e), "synthetic.txt");
    archive_entry_free(e);
    if (!ok) return 3;
    printf("%s header=%d wasm32 pthreads metadata PASS\n", archive_version_string(), ARCHIVE_VERSION_NUMBER);
    return 0;
}
