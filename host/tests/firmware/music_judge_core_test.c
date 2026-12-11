/* Host test for the music judge and its session (patch SF166): cc -std=c99 -Wall -Wextra -Werror -I<dir with the header>. */
#include <stdio.h>
#include "maipai_music_judge.h"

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
    mmj_feat_t f = {900, 100, 30, 50, 20, 10, 0};   /* lv bpm tc fl mo ps muted: loud, steady, beat-like */
    CHECK(mmj_judge(&f, MMJ_SENS_MEDIUM, 0).music == 1);
    f.muted = 1;
    CHECK(mmj_judge(&f, MMJ_SENS_MEDIUM, 0).music == 0);

    /* Quiet speech-like input: below the steady level, weak beat count: not music in strict mode. */
    mmj_feat_t s = {600, 90, 12, 60, 30, 30, 0};
    CHECK(mmj_judge(&s, MMJ_SENS_MEDIUM, 0).music == 0 && mmj_judge(&s, MMJ_SENS_MEDIUM, 0).reason == MMJ_WEAK_BEAT);
    CHECK(mmj_judge(&s, MMJ_SENS_MEDIUM, 1).music == 1);   /* the relaxed mode (no longer used by the unit) would have accepted it */

    /* Steady music every second: the nod comes only after eight seconds. */
    mmj_session_t m;
    mmj_session_init(&m);
    int nodded_at = -1;
    for (uint32_t t = 0; t <= 20; t++) {
        if (mmj_session_step(&m, 1000 + t * 1000U, 1) == MMJ_ACTION_NOD && nodded_at < 0) nodded_at = (int)t;
    }
    CHECK(nodded_at >= 8 && nodded_at <= 9);

    /* Speech: sentences of two seconds with a two second pause never reach the nod, however long it goes on. */
    mmj_session_init(&m);
    int nods = 0;
    for (uint32_t t = 0; t < 600; t++) {
        const int music = (t % 4) < 2;
        if (mmj_session_step(&m, 1000 + t * 1000U, music) == MMJ_ACTION_NOD) nods++;
    }
    CHECK(nods == 0);

    if (failures) { printf("%d failure(s)\n", failures); return 1; }
    printf("music judge: all passed\n");
    return 0;
}
