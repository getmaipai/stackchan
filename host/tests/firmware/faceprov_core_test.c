/* Host test for the face provider core (patch SF195). cc -std=gnu99 -Wall -Wextra -Werror -I<dir with the header>. */
#include <stdio.h>
#include "maipai_faceprov_core.h"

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
    /* the pure table: kit_ready, kit_failed, privacy_bits, timer_or_clock_cover */
    CHECK(mfp_decide(0, 0, 0, 0) == MFP_HIDDEN); /* no kit yet: nothing shown */
    CHECK(mfp_decide(1, 0, 0, 0) == MFP_KIT);   /* the neutral frame is ready */
    CHECK(mfp_decide(0, 0, 0, 0) == MFP_HIDDEN); /* cleared */
    CHECK(mfp_decide(1, 1, 0, 0) == MFP_HIDDEN); /* a failed compose */
    CHECK(mfp_decide(0, 1, 0, 0) == MFP_HIDDEN);
    CHECK(mfp_decide(1, 0, 1, 0) == MFP_KIT); /* mute uses a kit frame */
    CHECK(mfp_decide(1, 0, 2, 0) == MFP_KIT); /* camera off uses a kit frame */
    CHECK(mfp_decide(1, 0, 4, 0) == MFP_KIT); /* quiet uses a kit frame */
    CHECK(mfp_decide(1, 0, 7, 0) == MFP_KIT); /* combined privacy bits still use the kit */
    CHECK(mfp_decide(1, 0, 0, 1) == MFP_HIDDEN); /* a ringing timer or the clock hides the kit */

    /* the kit takes the screen at once on the first tick */
    mfp_state_t st;
    mfp_init(&st);
    CHECK(st.mode == MFP_HIDDEN && st.changes == 0);
    CHECK(mfp_step(&st, MFP_HIDDEN) == MFP_HIDDEN && st.changes == 0);
    CHECK(mfp_step(&st, MFP_KIT) == MFP_KIT && st.changes == 1);
    CHECK(mfp_step(&st, MFP_KIT) == MFP_KIT && st.changes == 1); /* no change, no count */

    /* leaving the kit is never delayed */
    CHECK(mfp_step(&st, MFP_HIDDEN) == MFP_HIDDEN && st.changes == 2);

    /* coming back waits for the hold: a flapping cover costs one rebuild per hold, never one per tick */
    int ticks_stock = 0;
    while (mfp_step(&st, MFP_KIT) == MFP_HIDDEN && ticks_stock < 100) ticks_stock++;
    CHECK(ticks_stock == MFP_HOLD_TICKS - 1);
    CHECK(st.mode == MFP_KIT && st.changes == 3);

    unsigned before = st.changes;
    for (int i = 0; i < 40; i++) {
        mfp_step(&st, (i % 2) ? MFP_KIT : MFP_HIDDEN); /* worst case: a new request every tick */
    }
    CHECK(st.changes - before <= 21); /* 20 leaves, at most one return per hold */
    CHECK(st.changes - before < 40);

    /* a clear is at once and leaves the next compose free to take the screen on its first tick */
    mfp_init(&st);
    mfp_step(&st, MFP_KIT);
    mfp_force_hidden(&st);
    CHECK(st.mode == MFP_HIDDEN);
    CHECK(mfp_step(&st, MFP_KIT) == MFP_KIT);
    mfp_force_hidden(&st);
    mfp_force_hidden(&st); /* idempotent: counts one change */
    CHECK(st.mode == MFP_HIDDEN);

    if (failures == 0) printf("faceprov core ok\n");
    return failures ? 1 : 0;
}
