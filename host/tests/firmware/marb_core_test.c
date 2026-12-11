/* Host test for the motion arbiter rules (patch MA01): cc -std=c99 -Wall -Wextra -Werror -I<dir with the header>. */
#include <stdio.h>
#include "maipai_marb_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

static marb_req_t req(uint8_t src, uint16_t hold) { return (marb_req_t){src, 100, 450, 300, hold, 0}; }

int main(void)
{
    marb_t a;
    marb_req_t r, out;

    /* A free head goes to the first asker; a lower priority is busy, a higher one takes it. */
    marb_init(&a);
    r = req(MSRC_GESTURE, 2000);
    CHECK(marb_offer(&a, &r, 1000) == MV_MOVED);
    r = req(MSRC_IDLE, 1000);
    CHECK(marb_offer(&a, &r, 1100) == MV_BUSY);
    r = req(MSRC_SPEAK, 1000);
    CHECK(marb_offer(&a, &r, 1100) == MV_BUSY);
    r = req(MSRC_PET, 1000);
    CHECK(marb_offer(&a, &r, 1100) == MV_MOVED); /* pet outranks gesture */
    r = req(MSRC_GESTURE, 1000);
    CHECK(marb_offer(&a, &r, 1150) == MV_BUSY); /* and now gesture is below the owner */
    r = req(MSRC_DANCE, 3000);
    CHECK(marb_offer(&a, &r, 1200) == MV_MOVED && a.owner == MSRC_DANCE);
    r = req(MSRC_DANCE, 3000);
    CHECK(marb_offer(&a, &r, 1300) == MV_MOVED); /* same priority: the newer request wins */
    CHECK(a.refused[MSRC_IDLE] == 1 && a.last_why[MSRC_IDLE] == MV_BUSY);

    /* Speak and idle never take the head from a live owner, but fill a gap. */
    marb_init(&a);
    r = req(MSRC_IDLE, 500);
    CHECK(marb_offer(&a, &r, 0) == MV_MOVED);

    /* Release sends the safe center after 300 ms, once; another source taking the head cancels it. */
    marb_init(&a);
    r = req(MSRC_USER, 5000);
    CHECK(marb_offer(&a, &r, 0) == MV_MOVED);
    marb_release(&a, MSRC_USER, 1000);
    CHECK(marb_step(&a, 1100, 0, &out) == 0);
    CHECK(marb_step(&a, 1300, 0, &out) == 1 && out.src == MSRC_SAFE && out.pitch == MARB_CENTER_PITCH);
    CHECK(marb_step(&a, 1400, 0, &out) == 0);
    r = req(MSRC_USER, 5000);
    CHECK(marb_offer(&a, &r, 2000) == MV_MOVED);
    marb_release(&a, MSRC_USER, 2100);
    r = req(MSRC_GESTURE, 1000);
    CHECK(marb_offer(&a, &r, 2200) == MV_MOVED);
    CHECK(marb_step(&a, 2500, 0, &out) == 0);

    /* A hold that runs out is a release. */
    marb_init(&a);
    r = req(MSRC_GAME, 1000);
    CHECK(marb_offer(&a, &r, 0) == MV_MOVED);
    CHECK(marb_step(&a, 1000, 0, &out) == 0);
    CHECK(marb_step(&a, 1300, 0, &out) == 1);

    /* Gates: listening holds everything, safe included; carried too; battery spares safe; brownout allows user only. */
    marb_init(&a);
    a.gates = MARB_G_LISTENING;
    for (uint8_t s = 0; s < MSRC_COUNT; s++) { r = req(s, 100); CHECK(marb_offer(&a, &r, 10) == MV_GATED); }
    a.gates = MARB_G_CARRIED;
    r = req(MSRC_SAFE, 0);
    CHECK(marb_offer(&a, &r, 10) == MV_GATED);
    marb_init(&a); a.gates = MARB_G_BATTERY;
    CHECK(marb_offer(&a, &r, 10) == MV_MOVED);
    r = req(MSRC_USER, 100);
    CHECK(marb_offer(&a, &r, 10) == MV_GATED);
    marb_init(&a); a.gates = MARB_G_BROWNOUT;
    CHECK(marb_offer(&a, &r, 10) == MV_MOVED);
    r = req(MSRC_DANCE, 100);
    CHECK(marb_offer(&a, &r, 10) == MV_GATED);
    marb_init(&a); a.gates = MARB_G_SPEAKING;
    CHECK(marb_offer(&a, &r, 10) == MV_MOVED);
    r = req(MSRC_SEEK, 100);
    CHECK(marb_offer(&a, &r, 10) == MV_GATED);
    marb_init(&a); a.gates = MARB_G_NIGHT;
    CHECK(marb_offer(&a, &r, 10) == MV_GATED);
    r = req(MSRC_GAME, 100);
    CHECK(marb_offer(&a, &r, 10) == MV_MOVED);

    /* A gate that closes stops a move under way. */
    marb_init(&a);
    r = req(MSRC_DANCE, 5000);
    CHECK(marb_offer(&a, &r, 0) == MV_MOVED);
    CHECK(marb_step(&a, 100, 0, &out) == 0);
    CHECK(marb_step(&a, 200, MARB_G_LISTENING, &out) == 2);

    /* Budgets: seek 4 a minute, the window rolls over after 60 s. */
    marb_init(&a);
    for (int i = 0; i < 4; i++) { r = req(MSRC_SEEK, 10); CHECK(marb_offer(&a, &r, 1000u * (uint32_t)i) == MV_MOVED); }
    r = req(MSRC_SEEK, 10);
    CHECK(marb_offer(&a, &r, 5000) == MV_BUDGET);
    CHECK(marb_offer(&a, &r, 61000) == MV_MOVED);

    /* An unknown source is refused; the range is the servo layer's business (the core has no range). */
    marb_init(&a);
    r = (marb_req_t){MSRC_COUNT, 0, 0, 300, 100, 0};
    CHECK(marb_offer(&a, &r, 0) == MV_BAD);
    CHECK(marb_allow(&a, MSRC_COUNT, 100, 0) == MV_BAD);

    /* marb_allow: ownership and gates without a budget; one command per axis does not use up a budget. */
    marb_init(&a);
    for (int i = 0; i < 20; i++) CHECK(marb_allow(&a, MSRC_SEEK, 1500, (uint32_t)i) == MV_MOVED);
    CHECK(marb_allow(&a, MSRC_IDLE, 800, 100) == MV_BUSY);
    CHECK(marb_allow(&a, MSRC_DANCE, 1500, 200) == MV_MOVED); /* dance outranks seek */
    CHECK(marb_allow(&a, MSRC_SEEK, 1500, 300) == MV_BUSY);
    CHECK(marb_allow(&a, MSRC_IDLE, 800, 5000) == MV_MOVED); /* the dance hold ran out */
    a.gates = MARB_G_LISTENING;
    CHECK(marb_allow(&a, MSRC_USER, 3000, 5100) == MV_GATED);
    CHECK(marb_allow(&a, MSRC_SAFE, 0, 5100) == MV_GATED);

    if (failures) {
        printf("marb_core_test: %d failures\n", failures);
        return 1;
    }
    printf("marb_core_test: all passed\n");
    return 0;
}
