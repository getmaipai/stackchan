/* Host test for the open update handle (patch SF265): a failed update that left the flash writer open is closed by the next one.
 * cc -std=gnu99 -Wall -Wextra -Werror -I<hal dir> otahandle_core_test.c -o t && ./t */
#include <stdio.h>
#include "maipai_otahandle_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

/* A model of the ESP-IDF writer: one may be open; esp_ota_begin refuses while one is, abort closes it. */
static int sdk_open, sdk_handle_next = 7;
static int sdk_begin(uint32_t* handle) { if (sdk_open) return -1; sdk_open = 1; *handle = (uint32_t)sdk_handle_next++; return 0; }
static void sdk_abort(uint32_t handle) { (void)handle; sdk_open = 0; }

/* The update as ota.cc runs it: heal a stale writer, begin, then fail the download (fail_read), fail a write, or end. Returns 1 when the update began and ended. */
static int update(mot_t* m, int fail_read, int fail_write)
{
    uint32_t stale = 0, h = 0;
    if (mot_take_stale(m, &stale)) sdk_abort(stale);
    if (sdk_begin(&h) != 0) return -1;   /* "already in progress" */
    mot_opened(m, h);
    if (fail_read) { sdk_abort(h); mot_closed(m); return 0; }
    if (fail_write) { sdk_abort(h); mot_closed(m); return 0; }
    mot_closed(m);   /* esp_ota_end */
    sdk_open = 0;
    return 1;
}

int main(void)
{
    mot_t m = {0, 0};
    uint32_t h = 123;
    CHECK(!mot_take_stale(&m, &h) && h == 123);   /* nothing open: nothing to close */
    /* the fixed paths: a failed download closes its own writer, so the next update begins */
    CHECK(update(&m, 1, 0) == 0 && !sdk_open);
    CHECK(update(&m, 0, 1) == 0 && !sdk_open);
    CHECK(update(&m, 0, 0) == 1 && !sdk_open);
    /* the bug: a writer left open (the old read failure path never aborted it) blocks every later update... */
    sdk_open = 0; mot_closed(&m);
    {
        uint32_t hh = 0;
        CHECK(sdk_begin(&hh) == 0);
        mot_opened(&m, hh);   /* the download then failed and nothing closed it */
        CHECK(sdk_open == 1);
        /* ...and without the heal it would fail: begin is refused */
        uint32_t other = 0;
        CHECK(sdk_begin(&other) == -1);
    }
    /* with the heal the next update closes it first and goes through */
    CHECK(update(&m, 0, 0) == 1 && !sdk_open && !m.open);
    /* a handle of 0 is a handle too: it is still closed */
    mot_opened(&m, 0u);
    CHECK(mot_take_stale(&m, &h) && h == 0u && !m.open);
    if (failures) { printf("%d failures\n", failures); return 1; }
    printf("otahandle core ok\n");
    return 0;
}
