/* Host test for the fluid face core (patch H02, trimmed by SF239): the speech level. */
#include <assert.h>
#include <math.h>
#include <stdio.h>

#include "maipai_facefx_core.h"

static int fails;
#define CHECK(c)                                                    \
    do {                                                            \
        if (!(c)) {                                                 \
            printf("FAIL line %d: %s\n", __LINE__, #c);             \
            fails++;                                                \
        }                                                           \
    } while (0)

static void test_level(void)
{
    CHECK(mx_level_from_rms(0.0f) == 0);
    CHECK(mx_level_from_rms(0.5f) == 0);
    CHECK(mx_level_from_rms(100.0f) == 0);   /* about -50 dBFS */
    CHECK(mx_level_from_rms(32768.0f) == 100);
    CHECK(mx_level_from_rms(8000.0f) == 100);  /* -12 dBFS and louder */
    int last = -1;
    for (float rms = 50.0f; rms < 32768.0f; rms *= 1.3f) {
        const int l = mx_level_from_rms(rms);
        CHECK(l >= last);
        CHECK(l >= 0 && l <= 100);
        last = l;
    }
    const int mid = mx_level_from_rms(1500.0f); /* ordinary speech, about -27 dBFS */
    CHECK(mid > 30 && mid < 80);
}

int main(void)
{
    test_level();
    if (fails) {
        printf("%d failed\n", fails);
        return 1;
    }
    printf("facefx core: all passed\n");
    return 0;
}
