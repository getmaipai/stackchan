/* Host test for the listen end rules (patch LG01): cc -std=c99 -Wall -Wextra -Werror -I<dir with the header>. */
#include <stdio.h>
#include "maipai_listen_end_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

int main(void)
{
    mlg_t g = {0};

    /* A listen with no frame ends with no_audio at 1.0 s, once. */
    CHECK(mlg_open(&g, 5000) == 1);
    CHECK(mlg_tick(&g, 5999) == MLG_NONE);
    CHECK(mlg_tick(&g, 6000) == MLG_NO_AUDIO);
    CHECK(mlg_tick(&g, 7000) == MLG_NONE);

    /* A listen that sent a frame is never ended by the guard; the turn number goes up. */
    CHECK(mlg_open(&g, 10000) == 2);
    mlg_frame_sent(&g);
    CHECK(mlg_tick(&g, 12000) == MLG_NONE);
    mlg_close(&g);
    CHECK(mlg_tick(&g, 20000) == MLG_NONE);

    /* A clock that wrapped still counts the elapsed time. */
    CHECK(mlg_open(&g, 0xFFFFFF00u) == 3);
    CHECK(mlg_tick(&g, 0x100u) == MLG_NONE);
    CHECK(mlg_tick(&g, 0x300u) == MLG_NO_AUDIO);

    /* Pre-roll: fewer than the ring holds come back oldest first, then the ring is empty. */
    mlg_t p = {0};
    uint32_t out[MLG_PREROLL_FRAMES];
    for (uint32_t s = 100; s < 103; s++) mlg_preroll_push(&p, s);
    CHECK(mlg_preroll_take(&p, out) == 3);
    CHECK(out[0] == 100 && out[1] == 101 && out[2] == 102);
    CHECK(mlg_preroll_take(&p, out) == 0);

    /* More than the ring holds: only the last 10 (600 ms) survive, in order. */
    for (uint32_t s = 1; s <= 25; s++) mlg_preroll_push(&p, s);
    CHECK(mlg_preroll_take(&p, out) == MLG_PREROLL_FRAMES);
    for (uint32_t i = 0; i < MLG_PREROLL_FRAMES; i++) CHECK(out[i] == 16 + i);

    if (failures) {
        printf("listen_end_core_test: %d failures\n", failures);
        return 1;
    }
    printf("listen_end_core_test: all passed\n");
    return 0;
}
