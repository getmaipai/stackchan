/* Host test for the shared idle drift (patch SF258): one schedule for every face, a mouth share of the same x and y, a floor that only sleep removes.
 * cc -std=gnu99 -Wall -Wextra -Werror -I<hal dir> drift_core_test.c -o t -lm && ./t */
#include <stdio.h>
#include <stdlib.h>
#include "maipai_drift_core.h"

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
    /* the scale: a pose's own factor, never under the floor while awake, none asleep */
    CHECK(mdr_scale(0.0f, 0) == MDR_FLOOR);
    CHECK(mdr_scale(0.05f, 0) == MDR_FLOOR);
    CHECK(mdr_scale(1.0f, 0) == 1.0f);
    CHECK(mdr_scale(1.5f, 0) == 1.5f);
    CHECK(mdr_scale(1.0f, 1) == 0.0f);
    /* over 200 seeds: a new target every 0.7 to 2.2 s inside the reach, the mouth at its share of the eyes, a floor that still moves the face */
    for (uint32_t seed = 1; seed <= 200; seed++) {
        mdr_t d;
        mdr_init(&d, seed * 40503u + 7u, 0);
        unsigned seen = 0;
        uint32_t prev = 0;
        float peak = 0.0f, mpeak = 0.0f;
        for (uint32_t ms = 10; ms <= 60000; ms += 10) {
            mdr_step(&d, ms, 10, 6.0f, 3.6f, mdr_scale(0.0f, 0), 0);   /* a pose with no drift of its own: the floor */
            if (d.starts != seen) {
                if (seen > 0) CHECK(ms - prev >= MDR_INTERVAL_MIN_MS && ms - prev <= MDR_INTERVAL_MAX_MS + 10u);
                CHECK(fabsf(d.tx) <= 6.0f * MDR_FLOOR + 0.001f && fabsf(d.ty) <= 3.6f * MDR_FLOOR + 0.001f);
                prev = ms; seen = d.starts;
            }
            CHECK(fabsf(mdr_mouth_x(&d) - d.x * MDR_MOUTH_SHARE) < 1e-6f && fabsf(mdr_mouth_y(&d) - d.y * MDR_MOUTH_SHARE) < 1e-6f);
            if (fabsf(d.x) > peak) peak = fabsf(d.x);
            if (fabsf(mdr_mouth_x(&d)) > mpeak) mpeak = fabsf(mdr_mouth_x(&d));
        }
        CHECK(seen >= 20 && seen <= 70);   /* 60 s at a new target every 0.9 to 2.6 s */
        CHECK(peak > 0.1f && peak <= 6.0f * MDR_FLOOR + 0.001f);   /* faint, never zero */
        CHECK(mpeak < peak);
    }
    /* asleep: the drift goes home and stays there */
    {
        mdr_t d;
        mdr_init(&d, 9u, 0);
        for (uint32_t ms = 10; ms <= 20000; ms += 10) mdr_step(&d, ms, 10, 6.0f, 3.6f, 1.0f, 0);
        for (uint32_t ms = 20010; ms <= 30000; ms += 10) mdr_step(&d, ms, 10, 6.0f, 3.6f, mdr_scale(1.0f, 1), 0);
        CHECK(d.x == 0.0f && d.y == 0.0f && mdr_mouth_x(&d) == 0.0f);
    }
    /* hold: a shut eye picks no new target and the drift stays where it was */
    {
        mdr_t d;
        mdr_init(&d, 3u, 0);
        for (uint32_t ms = 10; ms <= 5000; ms += 10) mdr_step(&d, ms, 10, 6.0f, 3.6f, 1.0f, 0);
        const unsigned starts = d.starts;
        const float tx = d.tx;
        for (uint32_t ms = 5010; ms <= 15000; ms += 10) mdr_step(&d, ms, 10, 6.0f, 3.6f, 1.0f, 1);
        CHECK(d.starts == starts && d.tx == tx);
    }
    /* patch SF258b, smooth: over 50 seeds at a 20 ms frame the drift never jumps (the step and the change of step stay small), never overshoots its target, and keeps a faint wander
     * while it holds; a stop (the scale to zero) is as soft as a start */
    for (uint32_t seed = 1; seed <= 50; seed++) {
        mdr_t d;
        mdr_init(&d, seed * 977u + 5u, 0);
        float px = 0.0f, pv = 0.0f, maxv = 0.0f, maxa = 0.0f, wmin = 1e9f, wmax = -1e9f;
        for (uint32_t ms = 20; ms <= 120000; ms += 20) {
            mdr_step(&d, ms, 20, 5.0f, 3.5f, 1.0f, 0);
            const float v = d.x - px;
            if (ms > 40) { if (fabsf(v) > maxv) maxv = fabsf(v); if (fabsf(v - pv) > maxa) maxa = fabsf(v - pv); }
            px = d.x; pv = v;
            CHECK(fabsf(d.sx) <= 5.0f + 0.001f && fabsf(d.sy) <= 3.5f + 0.001f);          /* the spring never overshoots the reach */
            if (ms > 30000 && ms < 30000 + 400 && d.tx == d.sx) { if (d.x < wmin) wmin = d.x; if (d.x > wmax) wmax = d.x; }
        }
        CHECK(maxv < 0.55f);   /* before: 0.72 px a frame at the start of a move; the reach is 5 px, so 10 px is the longest move */
        CHECK(maxa < 0.16f);   /* before: 0.72, the speed jumped at every new target */
    }
    {   /* patch SF261: no wander. A face that has settled holds its value exactly (a value creeping across a rounding boundary made a one pixel twitch back and forth) */
        mdr_t d;
        mdr_init(&d, 1u, 0);
        d.next_ms = 0x7fffff00u;   /* no new target */
        float lo = 1e9f, hi = -1e9f;
        for (uint32_t ms = 20; ms <= 30000; ms += 20) { mdr_step(&d, ms, 20, 5.0f, 3.5f, 1.0f, 0); if (ms > 5000) { if (d.x < lo) lo = d.x; if (d.x > hi) hi = d.x; } }
        CHECK(hi - lo < 0.001f);
        /* a stop: sleep ends the drift without a jump */
        float pv = 0.0f, px = d.x, maxa = 0.0f;
        for (uint32_t ms = 30020; ms <= 40000; ms += 20) {
            mdr_step(&d, ms, 20, 5.0f, 3.5f, 0.0f, 0);
            const float v = d.x - px;
            if (fabsf(v - pv) > maxa) maxa = fabsf(v - pv);
            px = d.x; pv = v;
        }
        CHECK(maxa < 0.12f && d.x == 0.0f && d.y == 0.0f);
    }
    {   /* patch SF261: smooth and calm. Over 100 seeds with the reach of the Big eyes: a new target is at most 1.1 reaches from the last, the speed is continuous
         * (no kick at a new target), and the value rounded to whole pixels, as the screen shows it, almost never turns back within 200 ms */
        unsigned steps = 0, twitches = 0;
        float maxa = 0.0f, maxv = 0.0f;
        for (uint32_t seed = 1; seed <= 100; seed++) {
            mdr_t d;
            mdr_init(&d, seed * 40503u + 7u, 0);
            float px = 0.0f, pv = 0.0f, ptx = 0.0f;
            int rx = 0, last_dir = 0;
            long last_ms = -100000;
            unsigned seen = 0;
            for (uint32_t ms = 33; ms <= 120000; ms += 33) {
                mdr_step(&d, ms, 33, 6.0f, 3.6f, 1.0f, 0);
                if (d.starts != seen) { CHECK(fabsf(d.tx - ptx) <= MDR_MAX_STEP * 6.0f + 0.001f); ptx = d.tx; seen = d.starts; }
                const float v = d.x - px;
                if (ms > 66 && fabsf(v - pv) > maxa) maxa = fabsf(v - pv);
                if (ms > 66 && fabsf(v) > maxv) maxv = fabsf(v);
                px = d.x; pv = v;
                const int nx = (int)lroundf(d.x);
                if (nx != rx) {
                    const int dir = nx > rx ? 1 : -1;
                    steps++;
                    if (last_dir != 0 && dir != last_dir && (long)ms - last_ms <= 200) twitches++;
                    last_dir = dir; last_ms = (long)ms; rx = nx;
                }
            }
        }
        CHECK(steps > 2000);
        CHECK(twitches * 100u < steps * 3u);   /* under 3 percent of the steps (before: 6 percent, from the wander) */
        CHECK(maxa < 0.12f && maxv < 0.5f);   /* before: the speed changed by up to 0.39 px a 33 ms frame and reached 1.0; now 0.10 and 0.44, so a move starts and ends softly */
    }
    if (failures) { printf("%d failures\n", failures); return 1; }
    printf("drift core ok\n");
    return 0;
}
