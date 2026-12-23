/* Host test for the sound reason log and the once-per-stay "full" tone (patch SR01):
 * cc -std=c99 -Wall -Wextra -Werror -I<dir with the headers>. */
#include <stdio.h>
#include <string.h>
#include "maipai_soundlog_core.h"
#include "maipai_sounds_core.h"
#include "maipai_link_quiet_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

static void test_log(void)
{
    msl_t l;
    msl_init(&l);
    CHECK(msl_at(&l, 0) == 0);
    msl_add(&l, 3, MSL_WHY_BATTERY_FULL, 0, 100, 1800000000u);
    msl_add(&l, 5, MSL_WHY_HOURLY_CHIME, 4, 160, 0);
    const msl_entry_t* e = msl_at(&l, 0);
    CHECK(e != 0 && e->snd == 5 && e->why == MSL_WHY_HOURLY_CHIME && e->held == 4 && e->at_s == 160 && e->wall_s == 0);
    e = msl_at(&l, 1);
    CHECK(e != 0 && e->snd == 3 && e->why == MSL_WHY_BATTERY_FULL && e->held == 0);
    CHECK(msl_at(&l, 2) == 0 && msl_at(&l, -1) == 0);

    char out[144];
    CHECK(msl_entry_json(e, "charged", "played", 130, out, sizeof(out)) > 0);
    CHECK(strcmp(out, "{\"name\":\"charged\",\"why\":\"battery_full\",\"result\":\"played\",\"ago_s\":30,\"at\":1800000000}") == 0);
    char tiny[16];
    CHECK(msl_entry_json(e, "charged", "played", 130, tiny, sizeof(tiny)) == 0);

    /* the ring keeps the last eight, newest first */
    for (int i = 0; i < 20; i++) {
        msl_add(&l, i, MSL_WHY_GAME, 0, (uint32_t)(200 + i), 0);
    }
    CHECK(l.count == MSL_N);
    for (int i = 0; i < MSL_N; i++) {
        CHECK(msl_at(&l, i)->snd == 19 - i);
    }
    CHECK(msl_at(&l, MSL_N) == 0);

    /* a bad reason or sound number never reads out of the tables */
    msl_add(&l, 999, 999, -1, 1, 1);
    e = msl_at(&l, 0);
    CHECK(e->snd == -1 && e->why == MSL_WHY_UNKNOWN && e->held == 255);
    CHECK(strcmp(msl_why_word(-5), "unknown") == 0 && strcmp(msl_why_word(MSL_WHY_COUNT), "unknown") == 0);
    for (int i = 0; i < MSL_WHY_COUNT; i++) {
        CHECK(MSL_WHY_WORDS[i] != 0 && MSL_WHY_WORDS[i][0] != 0);
    }
    CHECK(strcmp(msl_why_word(MSL_WHY_BACK_ONLINE), "back_online") == 0 && strcmp(msl_why_word(MSL_WHY_PAGE), "page") == 0);
}

static ms_power_event_t polls(ms_power_t* p, int ext, int charging, int n)
{
    ms_power_event_t last = MS_PWR_NONE;
    for (int i = 0; i < n; i++) {
        const ms_power_event_t e = ms_power_update(p, ext, charging);
        if (e != MS_PWR_NONE) last = e;
    }
    return last;
}

/* The owner's case: a unit left on its cable tops up again and again. "Full" is said once per stay on the cable. */
static void test_full_once_per_stay(void)
{
    ms_power_t p;
    ms_power_init(&p);
    CHECK(polls(&p, 0, 0, 5) == MS_PWR_NONE);
    CHECK(polls(&p, 1, 1, 5) == MS_PWR_PLUG);
    CHECK(polls(&p, 1, 0, 5) == MS_PWR_FULL);
    for (int round = 0; round < 6; round++) { /* six top-ups: not one more tone */
        CHECK(polls(&p, 1, 1, 5) == MS_PWR_NONE);
        CHECK(polls(&p, 1, 0, 5) == MS_PWR_NONE);
    }
    CHECK(polls(&p, 0, 0, 5) == MS_PWR_UNPLUG);
    CHECK(polls(&p, 1, 1, 5) == MS_PWR_PLUG);
    CHECK(polls(&p, 1, 0, 5) == MS_PWR_FULL); /* a new stay says it again */

    /* a unit that starts on its cable says "full" once, then stays silent through the top-ups */
    ms_power_init(&p);
    CHECK(polls(&p, 1, 1, 5) == MS_PWR_NONE);
    CHECK(polls(&p, 1, 0, 5) == MS_PWR_FULL);
    CHECK(polls(&p, 1, 1, 5) == MS_PWR_NONE);
    CHECK(polls(&p, 1, 0, 5) == MS_PWR_NONE);
}

/* The back-online tone: only after an outage that reached the three minute mark, and once. A blip never chimes. */
static void test_back_online_needs_a_real_outage(void)
{
    mq_link_t l;
    mq_init(&l);
    for (int i = 0; i < 20; i++) { /* twenty short drops in a row: no tone */
        mq_down(&l, (uint32_t)(i * 60000));
        CHECK(mq_poll(&l, (uint32_t)(i * 60000 + 59000), 0) == 0);
        CHECK(mq_up(&l) == 0);
    }
    mq_down(&l, 5000000u);
    CHECK(mq_poll(&l, 5000000u + MQ_OFFLINE_SOUND_AFTER_MS - 1, 0) == 0);
    CHECK(mq_poll(&l, 5000000u + MQ_OFFLINE_SOUND_AFTER_MS, 0) == 1);
    CHECK(mq_poll(&l, 5000000u + MQ_OFFLINE_SOUND_AFTER_MS + 1000, 0) == 0);
    CHECK(mq_up(&l) == 1);
    CHECK(mq_up(&l) == 0);
}

int main(void)
{
    test_log();
    test_full_once_per_stay();
    test_back_online_needs_a_real_outage();
    if (failures) {
        printf("%d failure(s)\n", failures);
        return 1;
    }
    printf("sound log core: all passed\n");
    return 0;
}
