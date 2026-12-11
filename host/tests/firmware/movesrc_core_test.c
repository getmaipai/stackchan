/* Host test for the motion source note core. cc -std=gnu99 -Wall -Wextra -Werror -I<firmware hal dir>. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "maipai_movesrc_core.h"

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
    mvs_t state;
    mvs_init(&state);

    CHECK(mvs_note(&state, MSRC_DANCE, 100u) == 1);
    for (uint32_t i = 1; i <= 100; i++) {
        CHECK(mvs_note(&state, MSRC_DANCE, 100u + i * 40u) == 0);
    }
    CHECK(mvs_note(&state, MSRC_IDLE, 4101u) == 1);
    CHECK(mvs_note(&state, MSRC_IDLE, 9100u) == 0);
    CHECK(mvs_note(&state, MSRC_IDLE, 9101u) == 1);

    CHECK(mvs_note(&state, MSRC_USER, 20000u) == 0);
    CHECK(mvs_note(&state, MSRC_SPEAK, 20000u) == 0);
    CHECK(mvs_note(&state, MSRC_COUNT, 20000u) == 0);
    CHECK(mvs_note(&state, (uint8_t)(MSRC_COUNT + 1), 20000u) == 0);

    CHECK(strcmp(mvs_name(MSRC_SAFE), "safe") == 0);
    CHECK(strcmp(mvs_name(MSRC_USER), "user") == 0);
    CHECK(strcmp(mvs_name(MSRC_DANCE), "dance") == 0);
    CHECK(strcmp(mvs_name(MSRC_GAME), "game") == 0);
    CHECK(strcmp(mvs_name(MSRC_SEEK), "seek") == 0);
    CHECK(strcmp(mvs_name(MSRC_PET), "pet") == 0);
    CHECK(strcmp(mvs_name(MSRC_GESTURE), "gesture") == 0);
    CHECK(strcmp(mvs_name(MSRC_SPEAK), "speak") == 0);
    CHECK(strcmp(mvs_name(MSRC_IDLE), "idle") == 0);
    CHECK(strcmp(mvs_name(MSRC_COUNT), "untagged") == 0);
    CHECK(strcmp(mvs_name((uint8_t)(MSRC_COUNT + 1)), "unknown") == 0);

    mvs_init(&state);
    CHECK(mvs_note(&state, MSRC_DANCE, UINT32_MAX - 2000u) == 1);
    CHECK(mvs_note(&state, MSRC_DANCE, 2998u) == 0);
    CHECK(mvs_note(&state, MSRC_DANCE, 2999u) == 1);

    if (failures) {
        printf("%d failure(s)\n", failures);
        return 1;
    }
    printf("movesrc core: all checks passed\n");
    return 0;
}
