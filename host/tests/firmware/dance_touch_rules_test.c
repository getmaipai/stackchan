/* Host test for the dance touch rules (patch DS04): cc -std=c99 -Wall -Wextra -Werror -I<dir with the header>. */
#include <stdio.h>
#include "maipai_dance_touch_rules.h"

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
    mdr_strip_t s = {0};
    /* a firm sample ends a dance at once */
    CHECK(mdr_strip_update(&s, 2));
    CHECK(mdr_strip_update(&s, 3));
    /* the owner's weak tap on build 12526 (reading 1 for a short run) must end it: three samples in a row */
    CHECK(!mdr_strip_update(&s, 1));
    CHECK(!mdr_strip_update(&s, 1));
    CHECK(mdr_strip_update(&s, 1));
    /* a lone phantom sample, and phantoms with gaps, never end it */
    CHECK(!mdr_strip_update(&s, 0));
    CHECK(!mdr_strip_update(&s, 1));
    CHECK(!mdr_strip_update(&s, 0));
    CHECK(!mdr_strip_update(&s, 1));
    CHECK(!mdr_strip_update(&s, 1));
    CHECK(!mdr_strip_update(&s, 0));
    CHECK(!mdr_strip_update(&s, 1));
    /* a shake: not inside the start grace, not when no dance start was seen, yes after it */
    CHECK(!mdr_shake_ends_dance(1000, 0));
    CHECK(!mdr_shake_ends_dance(5000, -1));
    CHECK(mdr_shake_ends_dance(1500, 0));
    CHECK(mdr_shake_ends_dance(9000, 100));
    /* a stalled sampler is a gap over 200 ms */
    CHECK(!mdr_stalled(50));
    CHECK(!mdr_stalled(200));
    CHECK(mdr_stalled(201));
    if (failures == 0) printf("all passed\n");
    return failures ? 1 : 0;
}
