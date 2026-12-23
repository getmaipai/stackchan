/* The idle microphone lease (patch MT01): off at boot, ends by itself, every gate blocks it. Run by tests/test_firmware_fx_cores.py. */
#include "maipai_media_tap_core.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

static mt_gates_t idle(void)
{
    mt_gates_t g = {0};
    g.idle = 1;
    return g;
}

int main(void)
{
    mt_lease_t l = {0};
    assert(!mt_live(&l, 0)); /* off at boot */
    mt_start(&l, 1000, 15);
    assert(mt_live(&l, 1000) && mt_live(&l, 15999));
    assert(!mt_live(&l, 16000)); /* ends by itself */
    mt_start(&l, 0, 600);
    assert(!mt_live(&l, MT_MAX_LEASE_S * 1000u)); /* never longer than the cap */
    mt_start(&l, 0, 0);
    assert(!mt_live(&l, 0));
    mt_start(&l, 0xFFFFFF00u, 10);
    assert(mt_live(&l, 5u)); /* the millisecond clock wraps */
    mt_stop(&l);
    assert(!mt_live(&l, 5u));

    mt_gates_t g = idle();
    assert(mt_block(&g) == NULL);
    g.muted = 1;
    assert(!strcmp(mt_block(&g), "muted"));
    g = idle();
    g.quiet = 1;
    assert(!strcmp(mt_block(&g), "full quiet"));
    g = idle();
    g.locked = 1;
    assert(!strcmp(mt_block(&g), "locked"));
    g = idle();
    g.night = 1;
    assert(!strcmp(mt_block(&g), "night"));
    g = idle();
    g.dancing = 1;
    assert(!strcmp(mt_block(&g), "dancing"));
    g = idle();
    g.idle = 0;
    assert(!strcmp(mt_block(&g), "busy"));
    puts("all passed");
    return 0;
}
