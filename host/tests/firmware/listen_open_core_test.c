/* Host test for the rule that lets a host open the microphone (patch LW01):
 * cc -std=c99 -Wall -Wextra -Werror -I<dir with the header>. */
#include <stdio.h>
#include <string.h>
#include "maipai_listen_open_core.h"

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
    mlo_in_t ready = {1, 0, 0, 0, 1};
    CHECK(mlo_decide(&ready) == MLO_OK);

    mlo_in_t in = ready;
    in.muted = 1;
    CHECK(mlo_decide(&in) == MLO_MUTED);
    in = ready;
    in.quiet = 1;
    CHECK(mlo_decide(&in) == MLO_QUIET);
    in = ready;
    in.locked = 1;
    CHECK(mlo_decide(&in) == MLO_LOCKED);
    in = ready;
    in.idle = 0;
    CHECK(mlo_decide(&in) == MLO_BUSY);
    in = ready;
    in.link_up = 0;
    CHECK(mlo_decide(&in) == MLO_NO_LINK);

    /* a muted microphone wins over everything: nothing but the person unmutes it */
    mlo_in_t all = {0, 1, 1, 1, 0};
    CHECK(mlo_decide(&all) == MLO_MUTED);

    /* every refusal says what went wrong and what to do, and fits the tool's answer */
    for (int r = MLO_MUTED; r <= MLO_NO_LINK; r++) {
        const char* e = mlo_error((mlo_result_t)r);
        CHECK(strlen(e) > 20 && strlen(e) < 120 && strchr(e, '"') == 0);
        CHECK(strlen(mlo_word((mlo_result_t)r)) > 0);
    }
    CHECK(strcmp(mlo_word(MLO_OK), "ok") == 0 && mlo_error(MLO_OK)[0] == 0);

    if (failures) {
        printf("%d failure(s)\n", failures);
        return 1;
    }
    printf("listen open core: all passed\n");
    return 0;
}
