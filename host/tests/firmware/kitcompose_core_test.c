/* Host test for the kit face compose order and the request and cancel logic (patch SF260).
 * cc -std=gnu99 -Wall -Wextra -Werror -I<hal dir with the final cores> kitcompose_core_test.c -o t */
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include "maipai_kitface_core.h"
#include "maipai_kitcompose_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

/* One worker: composes frames in MKF_COMPOSE_ORDER for the look it took; between frames it asks whether to stop. After `clicks_left` more clicks (one per frame) it ends.
 * Returns the look that finished, or -1 when it was stopped. */
static int run_compose(mkc_t* c, int look, int* pending_look, int* clicks_left, int* next_click_look, uint64_t* mask, int* shown_look, int* frames_done)
{
    *frames_done = 0;
    for (int i = 0; i < MKF_FRAME_COUNT; i++) {
        if (mkc_should_stop(c)) return -1;
        const int frame = MKF_COMPOSE_ORDER[i];
        *mask = mkc_mask_after_store(*mask, frame, i == 0);
        if (i == 0) *shown_look = look;   /* the neutral swaps the older face out */
        (*frames_done)++;
        if (*clicks_left > 0) {   /* a click lands between two frames */
            (*clicks_left)--;
            *pending_look = (*next_click_look)++;
            mkc_request(c);
        }
    }
    return look;
}

int main(void)
{
    /* order: neutral first, then speaking, listening, thinking, happy, and every frame exactly once */
    CHECK(MKF_COMPOSE_ORDER[0] == MKF_NEUTRAL);
    CHECK(MKF_COMPOSE_ORDER[1] == MKF_SPEAKING);
    CHECK(MKF_COMPOSE_ORDER[2] == MKF_LISTENING);
    CHECK(MKF_COMPOSE_ORDER[3] == MKF_THINKING);
    CHECK(MKF_COMPOSE_ORDER[4] == MKF_HAPPY);
    uint64_t seen = 0;
    for (int i = 0; i < MKF_FRAME_COUNT; i++) seen |= UINT64_C(1) << MKF_COMPOSE_ORDER[i];
    CHECK(seen == ((UINT64_C(1) << MKF_FRAME_COUNT) - 1));

    /* the first frame of a new face drops every older frame; a frame not composed yet falls back to the new neutral */
    uint64_t old_face = (UINT64_C(1) << MKF_FRAME_COUNT) - 1;
    uint64_t m = mkc_mask_after_store(old_face, MKF_NEUTRAL, 1);
    CHECK(m == 1u);
    for (int want = 0; want < MKF_FRAME_COUNT; want++) CHECK(mkf_pick_available(want, m) == MKF_NEUTRAL);
    m = mkc_mask_after_store(m, MKF_SPEAKING, 0);
    CHECK(mkf_pick_available(MKF_SPEAKING, m) == MKF_SPEAKING && mkf_pick_available(MKF_HAPPY, m) == MKF_NEUTRAL);

    /* a lone request starts a compose and is never refused */
    mkc_t c; mkc_init(&c);
    CHECK(mkc_request(&c) == 1 && c.composing == 1);
    CHECK(mkc_take(&c) == 1 && !mkc_should_stop(&c));
    CHECK(mkc_finish(&c) == 0 && c.composing == 0);

    /* five clicks while the first compose runs: only the first starts it, the rest are kept as one pending request, the compose stops, and the fifth composes to the end */
    mkc_init(&c);
    int pending_look = 0, next_click_look = 1, clicks_left = 4, shown_look = -1, frames_done = 0, finished = -2, composes = 0;
    uint64_t mask = old_face;
    CHECK(mkc_request(&c) == 1);   /* look 0 */
    int look = 0;
    while (1) {
        CHECK(mkc_take(&c) == 1);
        look = pending_look;
        finished = run_compose(&c, look, &pending_look, &clicks_left, &next_click_look, &mask, &shown_look, &frames_done);
        composes++;
        if (!mkc_finish(&c)) break;
        CHECK(composes < 10);
    }
    CHECK(finished == 4 && shown_look == 4 && pending_look == 4);   /* ends on the fifth; no frame of looks 0 to 3 is left */
    CHECK(composes >= 2 && frames_done == MKF_FRAME_COUNT);
    CHECK(c.requests == 5 && c.composing == 0 && c.pending == 0);

    /* a click after the compose already ended starts a new one at once */
    CHECK(mkc_request(&c) == 1);
    CHECK(mkc_take(&c) == 1 && mkc_finish(&c) == 0);

    /* a click that arrives while the worker is finishing is not lost */
    mkc_init(&c);
    mkc_request(&c); mkc_take(&c);
    CHECK(mkc_request(&c) == 0);
    CHECK(mkc_should_stop(&c) == 1);
    CHECK(mkc_finish(&c) == 1 && c.composing == 1);
    CHECK(mkc_take(&c) == 1 && mkc_finish(&c) == 0);

    if (failures) { printf("%d failures\n", failures); return 1; }
    printf("kitcompose_core_test: ok\n");
    return 0;
}
