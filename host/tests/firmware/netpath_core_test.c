/* Host test for the path policy of Network (component net.reconnect). cc -std=gnu99 -Wall -Wextra -Werror -I<dir with the headers>. */
#include <stdio.h>
#include "maipai_netpath_core.h"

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
    mnp_t n;
    mnp_init(&n);
    CHECK(mnp_best(&n) == MNP_NONE && n.in_use == MNP_NONE);
    const int lan = mnp_add(&n, "lan", 10);
    const int tail = mnp_add(&n, "tailnet", 5);
    CHECK(lan == 0 && tail == 1);
    CHECK(mnp_add(&n, "lan", 1) == MNP_NONE && mnp_add(&n, "", 1) == MNP_NONE && mnp_add(NULL, "x", 1) == MNP_NONE);
    CHECK(mnp_add(&n, "a", 1) == 2 && mnp_add(&n, "b", 1) == 3 && mnp_add(&n, "c", 1) == MNP_NONE); /* the table is full at four */
    CHECK(mnp_try_due(&n, lan, 0) == 1);                                                             /* a new path is tried at once */

    CHECK(mnp_up(&n, tail, 1000) == 1 && n.in_use == tail); /* only the private network is up: use it */
    CHECK(mnp_up(&n, lan, 2000) == 1 && n.in_use == lan);   /* the home network comes up and wins on rank */
    CHECK(mnp_up(&n, lan, 2500) == 0);                      /* a repeat changes nothing */
    CHECK(mnp_try_due(&n, lan, 3000) == 0);                 /* an up path is never retried */

    CHECK(mnp_down(&n, lan, 10000, 0) == 1 && n.in_use == tail); /* the home network drops: fall back */
    CHECK(n.p[lan].down_since == 10000 && n.p[lan].next_try == 10000 + MRC_INITIAL_MS); /* the first wait is the reconnect core's initial delay (0.5 s since SF64) */
    CHECK(mnp_try_due(&n, lan, 10499) == 0 && mnp_try_due(&n, lan, 10500) == 1);
    CHECK(mnp_down(&n, lan, 11000, 0) == 0);                     /* a failed try keeps the first down time */
    CHECK(n.p[lan].down_since == 10000 && n.p[lan].next_try == 11000 + 2 * MRC_INITIAL_MS); /* and the wait grows: 1 s */
    uint32_t t = 13000;
    for (int i = 0; i < 12; i++) { mnp_down(&n, lan, t, 0); t = n.p[lan].next_try; }
    CHECK(t - 10000 < MRC_FAR_AFTER_MS);                           /* still inside the first 10 minutes */
    mnp_down(&n, lan, t, 0);
    CHECK(n.p[lan].next_try - t <= MRC_CAP_NEAR_MS);
    t = 10000 + MRC_FAR_AFTER_MS + 1;
    for (int i = 0; i < 8; i++) { mnp_down(&n, lan, t, 0); t = n.p[lan].next_try; }
    mnp_down(&n, lan, t, 0);
    CHECK(n.p[lan].next_try - t == MRC_CAP_FAR_MS);                /* after 10 minutes away the wait is capped at 120 s */

    CHECK(mnp_up(&n, lan, t + 5) == 1 && n.in_use == lan && n.p[lan].delay_ms == MRC_INITIAL_MS); /* back up: delay starts over */
    CHECK(mnp_set_rank(&n, tail, 20) == 1 && n.in_use == tail); /* the setting to prefer the private network */
    CHECK(mnp_down(&n, tail, t + 10, 0) == 1 && n.in_use == lan);
    CHECK(mnp_down(&n, lan, t + 20, 0) == 1 && n.in_use == MNP_NONE); /* nothing is up */
    CHECK(mnp_down(&n, 9, 0, 0) == 0 && mnp_up(&n, -1, 0) == 0 && mnp_try_due(&n, 9, 0) == 0);

    /* the clock may wrap */
    mnp_t w;
    mnp_init(&w);
    const int x = mnp_add(&w, "x", 1);
    mnp_down(&w, x, 0xFFFFFF00u, 0);
    CHECK(mnp_try_due(&w, x, 0xFFFFFF00u) == 0 && mnp_try_due(&w, x, 0xFFFFFF00u + 1000u) == 1);

    if (failures) {
        printf("%d failure(s)\n", failures);
        return 1;
    }
    printf("net path core: all checks passed\n");
    return 0;
}
