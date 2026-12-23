/* Host test for the rest core (patch SL01): cc -std=c99 -Wall -Wextra -Werror -I<dir with the header>. */
#include <stdio.h>
#include "maipai_rest_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

static mrest_in_t in(int idle, int activity, int face_asleep)
{
    mrest_in_t i = {(uint8_t)idle, (uint8_t)activity, (uint8_t)face_asleep};
    return i;
}

static mrest_act_t quiet_for(mrest_t* r, int seconds)
{
    mrest_act_t last = MREST_NONE;
    const mrest_in_t i = in(1, 0, 0);
    for (int s = 0; s < seconds; s++) {
        last = mrest_step(r, &i);
    }
    return last;
}

/* The owner's case: a unit with no host falls asleep after five quiet minutes, and not a second sooner. */
static void test_sleeps_alone(void)
{
    mrest_t r;
    mrest_init(&r);
    CHECK(r.after_s == 300);
    CHECK(quiet_for(&r, 299) == MREST_NONE && !r.self_asleep);
    CHECK(quiet_for(&r, 1) == MREST_SLEEP && r.self_asleep);
    mrest_in_t i = in(1, 0, 1); /* the face it asked for is showing */
    CHECK(mrest_step(&r, &i) == MREST_NONE && r.self_asleep);
}

static void test_wakes(void)
{
    mrest_t r;
    mrest_in_t i;
    mrest_init(&r);
    quiet_for(&r, 300);
    i = in(1, 1, 1); /* a touch */
    CHECK(mrest_step(&r, &i) == MREST_WAKE && !r.self_asleep && r.quiet_s == 0);
    quiet_for(&r, 300);
    i = in(0, 0, 1); /* the wake word: it is listening */
    CHECK(mrest_step(&r, &i) == MREST_WAKE && !r.self_asleep);
    /* a host changed the face while it slept: the sleep is over and there is nothing to undo */
    quiet_for(&r, 300);
    i = in(1, 0, 0);
    CHECK(mrest_step(&r, &i) == MREST_NONE && !r.self_asleep && r.quiet_s == 0);
}

static void test_activity_restarts_the_count(void)
{
    mrest_t r;
    mrest_in_t i;
    mrest_init(&r);
    quiet_for(&r, 200);
    i = in(1, 1, 0);
    CHECK(mrest_step(&r, &i) == MREST_NONE && r.quiet_s == 0);
    CHECK(quiet_for(&r, 299) == MREST_NONE);
    i = in(0, 0, 0); /* speaking */
    CHECK(mrest_step(&r, &i) == MREST_NONE && r.quiet_s == 0);
}

/* A sleeping face somebody else put on (the host, the lock, full quiet) is theirs: never counted, never woken here. */
static void test_other_sleep_is_left_alone(void)
{
    mrest_t r;
    mrest_in_t i;
    mrest_init(&r);
    i = in(1, 0, 1);
    for (int s = 0; s < 1000; s++) {
        CHECK(mrest_step(&r, &i) == MREST_NONE);
    }
    CHECK(!r.self_asleep && r.quiet_s == 0);
    i = in(1, 1, 1);
    CHECK(mrest_step(&r, &i) == MREST_NONE);
}

static void test_setting(void)
{
    mrest_t r;
    mrest_in_t i;
    mrest_init(&r);
    CHECK(mrest_set_after(&r, 29) == 0 && r.after_s == 300);
    CHECK(mrest_set_after(&r, 3601) == 0 && r.after_s == 300);
    CHECK(mrest_set_after(&r, -1) == 0);
    CHECK(mrest_set_after(&r, 30) == 1 && r.after_s == 30);
    CHECK(quiet_for(&r, 29) == MREST_NONE);
    CHECK(quiet_for(&r, 1) == MREST_SLEEP);
    /* turned off while asleep: it wakes, and never sleeps by itself again */
    CHECK(mrest_set_after(&r, 0) == 1);
    i = in(1, 0, 1);
    CHECK(mrest_step(&r, &i) == MREST_WAKE && !r.self_asleep);
    CHECK(quiet_for(&r, 5000) == MREST_NONE && !r.self_asleep);
}

int main(void)
{
    test_sleeps_alone();
    test_wakes();
    test_activity_restarts_the_count();
    test_other_sleep_is_left_alone();
    test_setting();
    if (failures) {
        printf("%d failure(s)\n", failures);
        return 1;
    }
    printf("rest core: all passed\n");
    return 0;
}
