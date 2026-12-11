/* Host test for the boot decision about the face (patches SF198, SF272: the unit carries no kit and installs none): cc -std=c99 -Wall -Wextra -Werror -I<dir with maipai_basekit_core.h>. */
#include <stdio.h>
#include "maipai_basekit_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

typedef struct { const char* what; int has_kit, has_recipe, crashed, pending; mbk_action_t want; } row_t;

int main(void)
{
    static const row_t T[] = {
        {"fresh robot: no kit, the plain first frames show", 0, 0, 0, 0, MBK_NOTHING},
        {"kit from the host, no recipe", 1, 0, 0, 0, MBK_DEFAULT_RECIPE_ONLY},
        /* a saved recipe whose kit is gone: nothing is installed by the unit; the host puts the pack back */
        {"recipe but no kit", 0, 1, 0, 0, MBK_NOTHING},
        {"kit and recipe", 1, 1, 0, 0, MBK_NOTHING},
        {"fresh, crashed boot", 0, 0, 1, 0, MBK_NOTHING},
        {"kit only, crashed boot", 1, 0, 1, 0, MBK_NOTHING},
        {"recipe only, crashed boot", 0, 1, 1, 0, MBK_NOTHING},
        {"fresh, pending marker", 0, 0, 0, 1, MBK_NOTHING},
        {"kit only, pending marker", 1, 0, 0, 1, MBK_NOTHING},
        {"recipe only, pending marker", 0, 1, 0, 1, MBK_NOTHING},
        {"kit and recipe, crashed and pending", 1, 1, 1, 1, MBK_NOTHING},
        {"fresh, crashed and pending", 0, 0, 1, 1, MBK_NOTHING},
    };
    for (unsigned i = 0; i < sizeof(T) / sizeof(T[0]); i++) {
        const mbk_action_t got = mbk_decide(T[i].has_kit, T[i].has_recipe, mbk_boot_state(T[i].crashed, T[i].pending));
        if (got != T[i].want) {
            printf("FAIL %s: got %d want %d\n", T[i].what, (int)got, (int)T[i].want);
            failures++;
        }
    }
    CHECK(mbk_boot_state(0, 0) == MBK_BOOT_OK);
    CHECK(mbk_boot_state(1, 0) == MBK_BOOT_CRASHED);
    CHECK(mbk_boot_state(0, 1) == MBK_BOOT_PENDING);
    CHECK(mbk_boot_state(1, 1) == MBK_BOOT_CRASHED);
    CHECK(mbk_show_const_first(0, MBK_BOOT_OK));
    CHECK(!mbk_show_const_first(1, MBK_BOOT_OK));
    CHECK(!mbk_show_const_first(0, MBK_BOOT_CRASHED));
    CHECK(!mbk_show_const_first(0, MBK_BOOT_PENDING));
    CHECK(mbk_decide(0, 1, mbk_boot_state(0, 0)) == MBK_NOTHING); /* no kit is ever installed from the app image */
    if (failures == 0) printf("basekit core ok\n");
    return failures != 0;
}
