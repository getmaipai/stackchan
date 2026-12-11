/* Host test for the dance touch core (patch DS03): cc -std=c99 -Wall -Wextra -Werror -I<dir with the header>. */
#include <stdio.h>
#include "maipai_dance_touch_core.h"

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
    /* every way a dance runs counts; nothing running counts as idle */
    CHECK(mdt_dance_running(1, 0, 0));
    CHECK(mdt_dance_running(0, 3, 0));
    CHECK(mdt_dance_running(0, 0, 1));
    CHECK(!mdt_dance_running(0, 0, 0));
    /* one firm sample ends it (the old press rule needed two); a weak reading is phantom noise */
    CHECK(mdt_strip_ends_dance(2));
    CHECK(mdt_strip_ends_dance(3));
    CHECK(!mdt_strip_ends_dance(1));
    CHECK(!mdt_strip_ends_dance(0));
    /* one stop per touch */
    CHECK(mdt_due(1000, -1000000));
    CHECK(!mdt_due(1200, 1000));
    CHECK(mdt_due(1500, 1000));
    if (failures == 0) printf("all passed\n");
    return failures ? 1 : 0;
}
