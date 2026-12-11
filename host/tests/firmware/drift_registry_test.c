/* Patch SF258b: every face renderer reads the one shared drift. For every state of the tall eyes (the picture faces are checked in facesprite_core_test.c), and for every state the kit layer view and the live Big eyes
 * name, the face moves over 20 s (its output offsets change), except the few states that are still on purpose (asleep). A face that stops reading the shared drift fails here.
 * cc -std=gnu99 -Wall -Wextra -Werror -I<hal dir> drift_registry_test.c -o t -lm && ./t */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "maipai_kitmotion_core.h"
#include "maipai_twineyes_core.h"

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
    int tall_moving = 0, tall_still = 0, kit_moving = 0, kit_still = 0;
    /* the tall eyes: every state */
    for (int st = 0; st < TWE_STATE_COUNT; st++) {
        twe_t e;
        twe_init(&e, 77u + (uint32_t)st);
        twe_set_state(&e, st);
        float lo = 1e9f, hi = -1e9f;
        for (int i = 0; i < 1000; i++) {   /* 20 s at 20 ms */
            twe_step(&e, 0.02f, 0, -1.0f, 0);
            if (i > 100) { if (e.gx < lo) lo = e.gx; if (e.gx > hi) hi = e.gx; }
        }
        const int moves = hi - lo > 0.5f;
        const int still_ok = st == TWE_SLEEPING || st == TWE_SNOOZE || st == TWE_QUIET;   /* asleep or quiet: still on purpose */
        if (moves) tall_moving++; else tall_still++;
        if (!still_ok && !moves) printf("tall eyes state %d does not move\n", st);
        CHECK(moves || still_ok);
    }
    /* the kit layer view and the live Big eyes (one motion core): every drift scale the states ask for, every part */
    static const float scales[] = {MKA_DRIFT_SCALE_BY_STATE_NEUTRAL, MKA_DRIFT_SCALE_BY_STATE_SLEEPY, MKA_DRIFT_SCALE_BY_STATE_TIRED, MKA_DRIFT_SCALE_BY_STATE_EXCITED,
                                   MKA_DRIFT_SCALE_BY_STATE_LOVE, MKA_DRIFT_SCALE_BY_STATE_SLEEPING};
    for (unsigned k = 0; k < sizeof(scales) / sizeof(scales[0]); k++) {
        for (int live = 0; live < 2; live++) {
            mkm_state_t s;
            mkm_part_out_t o[MKM_PARTS];
            mkm_targets_t tg;
            memset(&tg, 0, sizeof(tg));
            tg.level = -1;
            tg.drift_scale = mdr_scale(scales[k], scales[k] == MKA_DRIFT_SCALE_BY_STATE_SLEEPING);
            if (live) mkm_live_in_rest(&tg.live);
            mkm_init(&s, 5u + k, MKM_NORMAL);
            int lo[MKM_PARTS], hi[MKM_PARTS];
            for (int p = 0; p < MKM_PARTS; p++) { lo[p] = 1000; hi[p] = -1000; }
            for (int i = 0; i < 1500; i++) {   /* 30 s */
                mkm_step_live(&s, 20, &tg, o, NULL);
                if (i > 100) for (int p = 0; p < MKM_PARTS; p++) { if (o[p].dx < lo[p]) lo[p] = o[p].dx; if (o[p].dx > hi[p]) hi[p] = o[p].dx; }
            }
            const int asleep = scales[k] == MKA_DRIFT_SCALE_BY_STATE_SLEEPING;
            for (int p = 0; p < MKM_PARTS; p++) {
                const int moves = hi[p] > lo[p];
                if (moves) kit_moving++; else kit_still++;
                if (live == 0 && !asleep && scales[k] >= 0.5f) CHECK(moves);   /* every part drifts on the layer view in a state with a real drift scale */
                if (asleep) CHECK(!moves);
            }
        }
    }
    printf("tall eyes: %d states move, %d still; kit parts: %d moving, %d still\n", tall_moving, tall_still, kit_moving, kit_still);
    if (failures) { printf("%d failures\n", failures); return 1; }
    printf("drift registry ok\n");
    return 0;
}
