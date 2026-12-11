/* Host test of the state cover core (patch SF235): the words in seven-language order, the ring steps, the setup state mapping and the dwell rule. */
#include <stdio.h>
#include <string.h>
#include "maipai_cover_core.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

int main(void)
{
    /* the English words of the design note */
    CHECK(strcmp(mcv_title(MCV_ADOPTING, 0), "Adopting") == 0);
    CHECK(strcmp(mcv_caption(MCV_ADOPTING, 0), "Installing. Keep the cable plugged in.") == 0);
    CHECK(strcmp(mcv_caption(MCV_WIFI, 0), "Connecting to your Wi-Fi...") == 0);
    CHECK(strcmp(mcv_caption(MCV_FINDING, 0), "Joined. Finding your computer...") == 0);
    CHECK(strcmp(mcv_title(MCV_ADOPTED, 0), "Adopted") == 0);
    CHECK(strstr(mcv_caption(MCV_FAIL, 0), "Check it on your computer and try again.") != NULL);

    /* every state has a title and a caption in every language (off has none) */
    for (int s = 0; s < MCV_COUNT; s++)
        for (int l = 0; l < MCV_LANGS; l++) {
            CHECK((mcv_title(s, l)[0] != 0) == (s != MCV_OFF));
            CHECK((mcv_caption(s, l)[0] != 0) == (s != MCV_OFF));
            CHECK(strstr(mcv_title(s, l), "\xE2\x80\x94") == NULL && strstr(mcv_caption(s, l), "\xE2\x80\x94") == NULL);   /* no em dash */
        }
    CHECK(strcmp(mcv_title(MCV_ADOPTED, 1), "Adoptado") == 0 && strcmp(mcv_title(MCV_ADOPTING, 4), "Adotando") == 0);
    CHECK(strcmp(mcv_caption(MCV_ADOPTING, 99), mcv_caption(MCV_ADOPTING, 0)) == 0);   /* an unknown language is English */
    CHECK(mcv_title(-1, 0)[0] == 0 && mcv_caption(MCV_COUNT, 0)[0] == 0);

    /* ring percent */
    CHECK(mcv_ring_pct(MCV_ADOPTING) == 0 && mcv_ring_pct(MCV_WIFI) == 33 && mcv_ring_pct(MCV_FINDING) == 66 && mcv_ring_pct(MCV_ADOPTED) == 100);
    CHECK(mcv_ring_pct(MCV_FAIL) == MCV_NO_RING && mcv_ring_pct(MCV_OFF) == MCV_NO_RING && mcv_ring_pct(99) == MCV_NO_RING);

    /* names */
    CHECK(mcv_from_name("adopting") == MCV_ADOPTING && mcv_from_name("wifi") == MCV_WIFI && mcv_from_name("finding") == MCV_FINDING);
    CHECK(mcv_from_name("adopted") == MCV_ADOPTED && mcv_from_name("fail") == MCV_FAIL && mcv_from_name("off") == MCV_OFF);
    CHECK(mcv_from_name("nope") == -1 && mcv_from_name(NULL) == -1 && strcmp(mcv_name(MCV_WIFI), "wifi") == 0);

    /* the setup state codes */
    CHECK(mcv_from_setup_state(1) == MCV_ADOPTING && mcv_from_setup_state(0) == MCV_ADOPTING);
    CHECK(mcv_from_setup_state(2) == MCV_WIFI && mcv_from_setup_state(3) == MCV_WIFI);
    CHECK(mcv_from_setup_state(4) == MCV_FAIL);
    CHECK(mcv_from_setup_state(5) == MCV_FINDING && mcv_from_setup_state(6) == MCV_FINDING && mcv_from_setup_state(12) == MCV_FINDING && mcv_from_setup_state(13) == MCV_FINDING);

    /* the dwell: a fast sequence reads as steps */
    int cur = MCV_ADOPTING;
    CHECK(mcv_next(cur, 0, MCV_WIFI) == MCV_ADOPTING);
    CHECK(mcv_next(cur, 1499, MCV_WIFI) == MCV_ADOPTING);
    CHECK(mcv_next(cur, 1500, MCV_WIFI) == MCV_WIFI);
    cur = MCV_WIFI;
    CHECK(mcv_next(cur, 100, MCV_FINDING) == MCV_WIFI && mcv_next(cur, 1500, MCV_FINDING) == MCV_FINDING);
    CHECK(mcv_next(cur, 0, MCV_WIFI) == MCV_WIFI);                  /* the same state: nothing to do */
    CHECK(mcv_next(cur, 0, -5) == MCV_WIFI);                        /* a bad request changes nothing */
    CHECK(mcv_next(MCV_OFF, 0, MCV_ADOPTING) == MCV_ADOPTING);      /* nothing waits to leave off */
    /* a failure shows at once and is not cut short by a step */
    CHECK(mcv_next(MCV_FINDING, 10, MCV_FAIL) == MCV_FAIL);
    CHECK(mcv_next(MCV_FAIL, 100, MCV_WIFI) == MCV_FAIL && mcv_next(MCV_FAIL, 4999, MCV_FINDING) == MCV_FAIL);
    CHECK(mcv_next(MCV_FAIL, 5000, MCV_WIFI) == MCV_WIFI);       /* a retry shows once the failure could be read */
    CHECK(mcv_next(MCV_FAIL, 0, MCV_OFF) == MCV_FAIL && mcv_next(MCV_FAIL, 5000, MCV_OFF) == MCV_OFF);
    CHECK(mcv_next(MCV_ADOPTED, 10, MCV_FAIL) == MCV_ADOPTED);   /* Adopted is not cut short either */
    /* Adopted holds two seconds, then the face */
    CHECK(mcv_hold_ms(MCV_ADOPTED) == 2000 && mcv_hold_ms(MCV_WIFI) == 1500 && mcv_hold_ms(MCV_OFF) == 0 && mcv_hold_ms(MCV_FAIL) == 5000);
    CHECK(mcv_next(MCV_ADOPTED, 1999, MCV_OFF) == MCV_ADOPTED && mcv_next(MCV_ADOPTED, 2000, MCV_OFF) == MCV_OFF);
    CHECK(mcv_next(MCV_FINDING, 1500, MCV_ADOPTED) == MCV_ADOPTED && mcv_next(MCV_FINDING, 100, MCV_ADOPTED) == MCV_FINDING);

    /* a whole sequence: each step is asked 1600 ms after the last, each cover shows at least 1500 ms; a step asked sooner waits (the latest request wins) */
    int shown = MCV_OFF;
    unsigned since = 0, t = 0;
    int want = MCV_ADOPTING;
    int order[8], n = 0;
    for (t = 0; t < 8000; t += 100) {
        if (t == 0) want = MCV_ADOPTING;
        if (t == 1600) want = MCV_WIFI;
        if (t == 3200) want = MCV_FINDING;
        if (t == 4800) want = MCV_ADOPTED;
        const int next = mcv_next(shown, t - since, want);
        if (next != shown) {
            if (n < 8) order[n++] = next;
            if (n > 1) CHECK(t - since >= 1500);
            shown = next;
            since = t;
        }
        if (shown == MCV_ADOPTED && t - since >= 2000) { want = MCV_OFF; }
    }
    CHECK(n == 5 && order[0] == MCV_ADOPTING && order[1] == MCV_WIFI && order[2] == MCV_FINDING && order[3] == MCV_ADOPTED && order[4] == MCV_OFF);

    /* a burst coalesces: asked within 300 ms, only the first and the last show, and the last waits for the dwell */
    shown = MCV_ADOPTING; since = 0; want = MCV_FINDING;
    CHECK(mcv_next(shown, 300, want) == MCV_ADOPTING && mcv_next(shown, 1500, want) == MCV_FINDING);

    if (fails == 0) printf("cover core ok\n");
    return fails ? 1 : 0;
}
