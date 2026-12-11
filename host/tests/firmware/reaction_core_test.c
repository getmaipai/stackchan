/* Host test for the reaction table (component character.behavior). cc -std=gnu99 -Wall -Wextra -Werror -I<dir with the header>. */
#include <stdio.h>
#include "maipai_reaction_core.h"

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
    mrt_table_t t;
    mrt_reset(&t);
    mrt_row_t touch = mrt_get(&t, MRT_EV_HEAD_TOUCH);
    CHECK(touch.emotion == 4 && touch.motion == 1 && touch.cue == 1);
    CHECK(mrt_get(&t, MRT_EV_TURN_LISTEN).motion == 0); /* listening never moves the head on its own */

    mrt_row_t none = mrt_get(&t, 99);
    CHECK(none.emotion == 0 && none.light == 0 && none.motion == 0 && none.cue == 0); /* unknown event: nothing happens */
    CHECK(mrt_get(&t, -1).cue == 0 && mrt_get(NULL, 0).cue == 0);

    mrt_row_t r = {7, 2, 3, 5};
    CHECK(mrt_set(&t, MRT_EV_LOW_BATTERY, r) == MRT_OK);
    CHECK(mrt_get(&t, MRT_EV_LOW_BATTERY).emotion == 7 && mrt_get(&t, MRT_EV_LOW_BATTERY).motion == 3);
    CHECK(mrt_get(&t, MRT_EV_HEAD_TOUCH).emotion == 4); /* other rows stay */

    mrt_row_t bad_motion = {1, 1, MRT_MOTION_MAX, 0}, bad_emotion = {MRT_EMOTION_MAX, 0, 0, 0}, bad_light = {0, MRT_LIGHT_MAX, 0, 0}, bad_cue = {0, 0, 0, MRT_CUE_MAX};
    CHECK(mrt_set(&t, MRT_EV_TURN_THINK, bad_motion) == MRT_ERR_RANGE);
    CHECK(mrt_set(&t, MRT_EV_TURN_THINK, bad_emotion) == MRT_ERR_RANGE);
    CHECK(mrt_set(&t, MRT_EV_TURN_THINK, bad_light) == MRT_ERR_RANGE);
    CHECK(mrt_set(&t, MRT_EV_TURN_THINK, bad_cue) == MRT_ERR_RANGE);
    CHECK(mrt_get(&t, MRT_EV_TURN_THINK).emotion == 2); /* a refused change leaves the row alone */
    CHECK(mrt_set(&t, MRT_EV_COUNT, r) == MRT_ERR_EVENT && mrt_set(&t, -1, r) == MRT_ERR_EVENT && mrt_set(NULL, 0, r) == MRT_ERR_EVENT);

    mrt_reset(&t);
    CHECK(mrt_get(&t, MRT_EV_LOW_BATTERY).emotion == 5); /* reset brings the defaults back */

    if (failures) {
        printf("%d failure(s)\n", failures);
        return 1;
    }
    printf("reaction core: all checks passed\n");
    return 0;
}
