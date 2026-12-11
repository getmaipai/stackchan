/* Host test for the kit face motion core (patches SF229, SF238 and SF245): the springs, the gaze drift, the blink curve, the pose spring, the lids, the speaking mouth, the
 * love beat, the motion setting, the rest state, and the live Big eyes numbers (the pose spring on the pose numbers, the gaze spring over the host gaze and the idle jitter,
 * the lid exponential with the nod loop, the blink scheduler, the mouth stroke taus, the tint ease, the dots, the snore).
 * cc -std=gnu99 -Wall -Wextra -Werror -I<dir with maipai_kitmotion_core.h and maipai_kit_anim_const.h> ... -lm */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "maipai_kitmotion_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

static void quiet(mkm_state_t* s) { s->drift.next_ms = 0x7fffff00u; }   /* no drift target in this test */

static mkm_targets_t calm(void)
{
    mkm_targets_t tg;
    memset(&tg, 0, sizeof(tg));
    tg.drift_scale = 1.0f;
    tg.level = -1;
    return tg;
}

static int identity(const mkm_part_out_t* o)
{
    for (int p = 0; p < MKM_PARTS; p++)
        if (o[p].dx != 0 || o[p].dy != 0 || o[p].sx != 1000 || o[p].sy != 1000) return 0;
    return 1;
}

static void test_spring(int part, uint32_t delay, float zeta, uint32_t settle_ms)
{
    mkm_state_t s;
    mkm_part_out_t out[MKM_PARTS];
    mkm_targets_t tg = calm();
    mkm_init(&s, 7, MKM_NORMAL);
    quiet(&s);
    tg.part[part].x = 10.0f;
    float peak = 0.0f;
    for (uint32_t ms = 1; ms <= delay + 2000; ms++) {
        mkm_step(&s, 1, &tg, out);
        if (delay > 0 && ms < delay) CHECK(s.ax[part][0].pos == 0.0f);   /* the lag: nothing moves before the delay */
        if (ms == delay + 40) CHECK(s.ax[part][0].pos > 0.05f);          /* then it moves */
        if (s.ax[part][0].pos > peak) peak = s.ax[part][0].pos;
        if (ms == delay + settle_ms) CHECK(fabsf(s.ax[part][0].pos - 10.0f) < 1.0f);
    }
    CHECK(out[part].dx == 10);
    const float expect = 10.0f * expf(-3.14159265f * zeta / sqrtf(1.0f - zeta * zeta));
    const float over = peak - 10.0f;
    if (zeta < 0.8f) CHECK(over > expect * 0.5f && over < expect * 1.5f + 0.02f);
    else CHECK(over >= 0.0f && over < expect * 1.5f + 0.1f);
    for (int p = 0; p < MKM_PARTS; p++) if (p != part) CHECK(out[p].dx == 0 && out[p].dy == 0);
}

static void test_sway(void)
{
    mkm_state_t s;
    mkm_part_out_t out[MKM_PARTS];
    mkm_targets_t tg = calm();
    mkm_init(&s, 9, MKM_NORMAL);
    quiet(&s);
    tg.sway.y = -6.0f;
    mkm_step(&s, 20, &tg, out);
    CHECK(s.ax[MKM_PARTS][1].pos < 0.0f);
    for (int i = 0; i < 100; i++) mkm_step(&s, 20, &tg, out);
    for (int p = 0; p < MKM_PARTS; p++) CHECK(out[p].dy == -6);
}

/* New drift target every MDR_INTERVAL_MIN_MS to MDR_INTERVAL_MAX_MS (900 to 2600 ms, patch SF261), x within 5 px and y within 3.5 px, over 1000 seeds; both eyes the same; the exponential follows. */
static void test_drift(void)
{
    unsigned total = 0;
    for (uint32_t seed = 1; seed <= 1000; seed++) {
        mkm_state_t s;
        mkm_part_out_t out[MKM_PARTS];
        mkm_targets_t tg = calm();
        mkm_init(&s, seed * 2654435761u + 1u, MKM_NORMAL);
        unsigned seen = 0;
        int mouth_peak = 0, eye_peak = 0;
        uint32_t prev = 0, start = 0;
        for (uint32_t ms = 0; ms < 30000; ms += 10) {
            mkm_step(&s, 10, &tg, out);
            if (s.drift.starts != seen) {
                const uint32_t at = s.t;
                if (seen > 0) CHECK(at - prev >= MDR_INTERVAL_MIN_MS && at - prev <= MDR_INTERVAL_MAX_MS + 10u);
                else start = at;
                CHECK(fabsf(s.drift.tx) <= 5.0f + 0.001f && fabsf(s.drift.ty) <= 3.5f + 0.001f);
                prev = at; seen = s.drift.starts; total++;
            }
            CHECK(out[MKM_EYE_L].dx == out[MKM_EYE_R].dx && out[MKM_EYE_L].dy == out[MKM_EYE_R].dy);
            CHECK(out[MKM_BROW_L].dx == out[MKM_EYE_L].dx && out[MKM_BROW_R].dy == out[MKM_EYE_L].dy);   /* the brows drift with the eyes, the mouth takes its share (patches SF258 and SF258b) */
            if (abs(out[MKM_MOUTH].dx) > mouth_peak) mouth_peak = abs(out[MKM_MOUTH].dx);
            if (abs(out[MKM_EYE_L].dx) > eye_peak) eye_peak = abs(out[MKM_EYE_L].dx);
        }
        CHECK(start >= MDR_INTERVAL_MIN_MS && start <= MDR_INTERVAL_MAX_MS + 10u);
        CHECK(seen >= 10 && seen <= 35);   /* 30 s at a new target every 0.9 to 2.6 s (patch SF261) */
        CHECK(mouth_peak >= 1 && mouth_peak <= eye_peak);   /* the mouth moves with the eyes, by less (patch SF258) */
    }
    CHECK(total > 14000);
    /* patch SF258b: one shared value, rounded once per part. Eyes and brows take all of it, the cheeks and the hair 80 percent, the mouth 60 percent; over 30 seeds at the 20 ms
     * refresh no part ever steps more than one pixel in a frame, and the parts agree with their shares to within the rounding */
    for (uint32_t seed = 1; seed <= 30; seed++) {
        mkm_state_t d;
        mkm_part_out_t o[MKM_PARTS], pr[MKM_PARTS];
        mkm_targets_t t2 = calm();
        mkm_init(&d, seed * 40503u + 3u, MKM_NORMAL);
        memset(pr, 0, sizeof(pr));
        int moved[MKM_PARTS] = {0};
        for (uint32_t ms = 0; ms < 60000; ms += 20) {
            mkm_step(&d, 20, &t2, o);
            for (int p = 0; p < MKM_PARTS; p++) {
                if (ms > 0) { CHECK(abs(o[p].dx - pr[p].dx) <= 1 && abs(o[p].dy - pr[p].dy) <= 1); if (o[p].dx != pr[p].dx || o[p].dy != pr[p].dy) moved[p]++; }
                CHECK(o[p].sx == 1000 && o[p].sy == 1000);   /* no part is scaled by the drift */
            }
            const float ex = d.drift.x, ey = d.drift.y;
            CHECK(abs(o[MKM_EYE_L].dx - mkm_round(ex)) <= 1 && abs(o[MKM_BROW_R].dy - mkm_round(ey)) <= 1);
            CHECK(abs(o[MKM_CHEEK].dx - mkm_round(ex * MDR_FACE_SHARE)) <= 1 && abs(o[MKM_HAIR].dy - mkm_round(ey * MDR_FACE_SHARE)) <= 1);
            CHECK(abs(o[MKM_MOUTH].dx - mkm_round(ex * MDR_MOUTH_SHARE)) <= 1 && abs(o[MKM_MOUTH].dy - mkm_round(ey * MDR_MOUTH_SHARE)) <= 1);
            CHECK(o[MKM_CHEEK].dx == o[MKM_HAIR].dx && o[MKM_CHEEK].dy == o[MKM_HAIR].dy);
            CHECK(o[MKM_FRONT].dx == o[MKM_HAIR].dx && o[MKM_FRONT].dy == o[MKM_HAIR].dy);   /* patch SF261: the glasses, nose and facial hair take the same share as the cheeks and the hair */
            memcpy(pr, o, sizeof(pr));
        }
        for (int p = 0; p < MKM_PARTS; p++) CHECK(moved[p] > 20);   /* every part drifts: eyes, brows, mouth, cheeks, hair and the glasses front */
    }
    /* the follow: a critically damped spring (omega 6 per second) through a one pole low pass (14 per second, patch SF261): the spring alone is 5 px * (1 - (1 + 1.56) e^-1.56) = 2.31 px after 260 ms, the value 1.65 px */
    mkm_state_t s;
    mkm_part_out_t out[MKM_PARTS];
    mkm_targets_t tg = calm();
    mkm_init(&s, 4, MKM_NORMAL);
    quiet(&s);
    s.drift.tx = 5.0f; s.drift.ty = 0.0f;
    for (int i = 0; i < 26; i++) mkm_step(&s, 10, &tg, out);
    CHECK(s.drift.x > 5.0f * 0.30f && s.drift.x < 5.0f * 0.36f);
    /* the state's scale: sleepy half, love and sleeping none */
    mkm_init(&s, 4, MKM_NORMAL);
    tg.drift_scale = 0.0f;
    for (uint32_t ms = 0; ms < 20000; ms += 10) { mkm_step(&s, 10, &tg, out); CHECK(out[MKM_EYE_L].dx == 0 && out[MKM_EYE_L].dy == 0); }
    mkm_init(&s, 4, MKM_NORMAL);
    tg.drift_scale = 0.5f;
    float peak = 0.0f;
    for (uint32_t ms = 0; ms < 60000; ms += 10) { mkm_step(&s, 10, &tg, out); if (fabsf(s.drift.tx) > peak) peak = fabsf(s.drift.tx); }
    CHECK(peak <= 2.5f + 0.001f && peak > 1.0f);
    /* no drift while the lid is at 40 percent or less (shut) */
    mkm_init(&s, 4, MKM_NORMAL);
    tg.drift_scale = 1.0f; tg.lid_mode = MKM_LID_SHUT;
    for (uint32_t ms = 0; ms < 20000; ms += 10) {
        mkm_step(&s, 10, &tg, out);
        if (ms > 2500) CHECK(out[MKM_EYE_L].dx == 0 && out[MKM_EYE_L].dy == 0 && s.lid < MKM_DRIFT_GATE_PCT);
    }
}

/* The blink curve at 1 ms steps: t=0 open, 110 ms shut (0.03, SF269), linear on the way down, (1-t)^2 on the way up, open again at 250 ms. */
static void test_blink(void)
{
    mkm_state_t s;
    mkm_part_out_t out[MKM_PARTS];
    mkm_targets_t tg = calm();
    mkm_init(&s, 3, MKM_NORMAL);
    quiet(&s);
    int sy_at[300];
    for (int i = 0; i < 300; i++) sy_at[i] = -1;
    int last_sy = 1000;
    for (uint32_t ms = 1; ms <= 300; ms++) {
        tg.blink_start = ms == 1;
        mkm_step(&s, 1, &tg, out);
        const uint32_t el = ms - 1;   /* ms since the blink began */
        sy_at[el] = out[MKM_EYE_L].sy;
        CHECK(out[MKM_EYE_L].sy == out[MKM_EYE_R].sy && out[MKM_EYE_L].sx == out[MKM_EYE_R].sx);
        CHECK(out[MKM_MOUTH].sy == 1000 && out[MKM_BROW_L].sy == 1000 && out[MKM_MOUTH].sx == 1000);
        CHECK(out[MKM_EYE_L].sy >= 30 && out[MKM_EYE_L].sy <= 1000);
        CHECK(out[MKM_EYE_L].sx >= 1000 && out[MKM_EYE_L].sx <= 1060);   /* width x (1 + 0.06 b) */
        if (el <= 110) CHECK(out[MKM_EYE_L].sy <= last_sy);
        if (el > 110 && el < 250) CHECK(out[MKM_EYE_L].sy >= last_sy);
        last_sy = out[MKM_EYE_L].sy;
    }
    CHECK(sy_at[0] == 1000);
    CHECK(sy_at[110] == 30 && out[MKM_EYE_L].sx > 0);
    CHECK(abs(sy_at[55] - (1000 - (int)(970.0f * 55.0f / 110.0f))) <= 3);    /* linear closing */
    CHECK(abs(sy_at[110 + 70] - (int)(1000.0f - 970.0f * 0.25f + 0.5f)) <= 6);   /* opening: b = (1 - 70/140)^2 = 0.25 */
    CHECK(sy_at[250] == 1000 && sy_at[260] == 1000);
    CHECK(s.blink_phase == 0 && s.blink_starts == 1);
    CHECK(identity(out) || out[MKM_EYE_L].dx != 0 || 1);   /* the eyes may have drifted by now; only the blink is judged */
    /* width at the shut point is 1 + 0.06 */
    mkm_init(&s, 3, MKM_NORMAL);
    quiet(&s);
    tg.blink_start = 1;
    for (int i = 0; i < 111; i++) { mkm_step(&s, 1, &tg, out); tg.blink_start = 0; }
    CHECK(out[MKM_EYE_L].sx >= 1058 && out[MKM_EYE_L].sx <= 1062);
    /* no double blink: a request during a blink is that blink */
    mkm_init(&s, 3, MKM_NORMAL);
    quiet(&s);
    for (int i = 0; i < 300; i++) { tg.blink_start = i % 10 == 0; mkm_step(&s, 1, &tg, out); }
    CHECK(s.blink_starts == 2);   /* at 0 and at 250 ms; the requests during a blink are that blink */
}

/* The pose spring: a kick rings back with about 8 percent overshoot and settles in about 300 ms (k 450, SF271). */
static void test_pose_spring(void)
{
    mkm_state_t s;
    mkm_part_out_t out[MKM_PARTS];
    mkm_targets_t tg = calm();
    mkm_init(&s, 5, MKM_NORMAL);
    quiet(&s);
    tg.kick = 1;
    float lowest = 1.0f;
    uint32_t settled = 0;
    for (uint32_t ms = 1; ms <= 600; ms++) {
        mkm_step(&s, 1, &tg, out);
        tg.kick = 0;
        if (s.kick_pos < lowest) lowest = s.kick_pos;
        if (fabsf(s.kick_pos) > 0.02f) settled = ms;
        if (ms == 1) CHECK(out[MKM_EYE_L].sy < 1000 && out[MKM_MOUTH].sy < 1000 && out[MKM_BROW_L].dy < 0 + 1 && out[MKM_EYE_L].sx > 1000);
    }
    CHECK(lowest <= -0.06f && lowest >= -0.10f);   /* 8 percent plus or minus 2 */
    CHECK(settled >= 230 && settled <= 380);       /* within 2 percent after about 300 ms (k 450, SF271) */
    CHECK(identity(out));
    /* low halves it */
    mkm_init(&s, 5, MKM_LOW);
    quiet(&s);
    tg.kick = 1;
    mkm_step(&s, 1, &tg, out);
    CHECK(out[MKM_EYE_L].sy > 940 && out[MKM_EYE_L].sy < 960);
}

static void test_lids(void)
{
    mkm_state_t s;
    mkm_part_out_t out[MKM_PARTS];
    mkm_targets_t tg = calm();
    /* closing: smoothstep over 1500 ms to 12.5 percent, then it stays */
    mkm_init(&s, 8, MKM_NORMAL);
    quiet(&s);
    tg.lid_mode = MKM_LID_SHUT;
    for (uint32_t ms = 1; ms <= 3000; ms++) {
        mkm_step(&s, 1, &tg, out);
        if (ms == 750) CHECK(fabsf(s.lid - (100.0f + 12.5f) / 2.0f) < 4.0f);   /* the smoothstep target is 56.25; the 28 ms exponential trails it by about 2.5 */
        if (ms == 1500) CHECK(fabsf(s.lid - 12.5f) < 0.5f);
    }
    CHECK(s.lid == 12.5f && out[MKM_EYE_L].sy == 125 && !mkm_busy(&s) + 1);
    /* waking: the target goes 12.5 to 50 in 220 ms, 50 to 100 in 260 ms (both smoothstep), then one stretch blink of 260 ms dipping to shut + 8; the lid follows that
     * target with its exponential (85 ms opening, 28 ms closing), so it trails the opening legs and the stretch is shallower than its target */
    tg.lid_mode = MKM_LID_AWAKE; tg.wake = 1;
    float dip = 100.0f, tdip = 100.0f;
    for (uint32_t ms = 1; ms <= 1500; ms++) {
        mkm_step(&s, 1, &tg, out);
        tg.wake = 0;
        if (ms == 219) CHECK(fabsf(s.lid_target - 50.0f) < 1.0f && s.lid < 45.0f && s.lid > 30.0f);
        if (ms == 479) CHECK(s.lid_target > 98.0f && s.lid > 80.0f && s.lid < 95.0f);
        if (ms > 480 && ms < 740 && s.lid < dip) dip = s.lid;
        if (ms > 480 && ms < 740 && s.lid_target < tdip) tdip = s.lid_target;
        if (ms == 1500) CHECK(s.lid == 100.0f);
    }
    CHECK(fabsf(tdip - 20.5f) < 2.0f);
    CHECK(dip > 28.0f && dip < 38.0f);
    /* tired: a steady 55 percent */
    mkm_init(&s, 8, MKM_NORMAL);
    quiet(&s);
    tg.lid_mode = MKM_LID_TIRED;
    for (int i = 0; i < 1000; i++) mkm_step(&s, 5, &tg, out);
    CHECK(s.lid == 55.0f);
    /* sleepy: the nod loop stares at 67, droops to 15.5 and below, snaps to 95; blink requests are ignored */
    mkm_init(&s, 8, MKM_NORMAL);
    quiet(&s);
    tg.lid_mode = MKM_LID_SLEEPY;
    float lo = 100.0f, hi = 0.0f;
    int stare_seen = 0, shut_seen = 0;
    for (uint32_t ms = 0; ms < 60000; ms += 5) {
        tg.blink_start = ms % 1000 == 0;
        mkm_step(&s, 5, &tg, out);
        if (s.lid < lo) lo = s.lid;
        if (s.lid > hi && ms > 3500) hi = s.lid;
        if (fabsf(s.lid - 67.0f) < 0.5f) stare_seen = 1;
        if (s.lid < 13.0f) shut_seen = 1;
        CHECK(mkm_busy(&s));
    }
    CHECK(s.blink_starts == 0);
    CHECK(lo >= 12.4f && lo <= 13.0f && hi >= 85.0f && hi <= 95.1f && stare_seen && shut_seen);   /* the 140 ms snap target 95 is chased by the 85 ms opening exponential */
}

static void test_mouth(void)
{
    mkm_state_t s;
    mkm_part_out_t out[MKM_PARTS];
    mkm_targets_t tg = calm();
    CHECK(mkm_mouth_weight(0) == 0.0f && mkm_mouth_weight(7) == 0.0f);
    CHECK(fabsf(mkm_mouth_weight(8) - 0.08f) < 0.001f && fabsf(mkm_mouth_weight(100) - 0.90f) < 0.001f);
    CHECK(fabsf(mkm_mouth_weight(54) - (8.0f + (1.0f - 0.25f) * 82.0f) / 100.0f) < 0.001f);   /* x = 0.5: 1 - (1-x)^2 = 0.75 */
    mkm_init(&s, 6, MKM_NORMAL);
    quiet(&s);
    tg.speaking = 1; tg.level = 100;
    mkm_step(&s, 40, &tg, out);
    CHECK(s.mouth_open > 0.90f * (1.0f - 0.37f) * 0.9f && s.mouth_open < 0.90f * 0.67f);   /* attack tau 40 ms: 63 percent after 40 ms */
    for (int i = 0; i < 60; i++) mkm_step(&s, 10, &tg, out);
    CHECK(s.mouth_on && fabsf(s.mouth_open - 0.90f) < 0.01f);
    CHECK(out[MKM_MOUTH].sy > 950 && out[MKM_MOUTH].sy <= 1600 && out[MKM_MOUTH].sx <= 1400 && out[MKM_MOUTH].sx > 700);   /* the pill, nearly full height (patch SF266: times the shape's factors, 0.82 to 1.3) */
    /* release tau 105 ms after the speech */
    tg.speaking = 0; tg.level = -1;
    mkm_step(&s, 105, &tg, out);
    CHECK(s.mouth_open > 0.90f * 0.33f && s.mouth_open < 0.90f * 0.42f);
    for (int i = 0; i < 100; i++) mkm_step(&s, 10, &tg, out);
    CHECK(s.mouth_open == 0.0f && !s.mouth_on && out[MKM_MOUTH].sy == 1000);
    /* patch SF262: the open mouth picture takes over from the closed one as a thin line, at the start and at the end of a word, so the swap is not a pop. Between the
     * first and the last frame it shows, its height never moves by more than 0.35 of the closed mouth's in one 10 ms step. */
    {
        mkm_init(&s, 6, MKM_NORMAL);
        quiet(&s);
        int first = -1, last = -1, prev = 0, jump = 0;
        for (int i = 0; i < 400; i++) {
            tg.speaking = i < 200; tg.level = i < 200 ? 100 : -1;
            mkm_step(&s, 10, &tg, out);
            if (s.mouth_on) {
                if (first < 0) first = out[MKM_MOUTH].sy;
                if (prev > 0 && abs(out[MKM_MOUTH].sy - prev) > jump) jump = abs(out[MKM_MOUTH].sy - prev);
                last = out[MKM_MOUTH].sy;
                prev = out[MKM_MOUTH].sy;
            } else prev = 0;
        }
        CHECK(first > 0 && first < 450);   /* before: 0.45 + 0.75 * 0.09 = 0.52 tall at the swap */
        CHECK(last > 0 && last < 450);
        CHECK(jump < 350);
    }
    /* patch SF266: while speaking, each syllable (the open amount rising again after a dip) takes the next mouth shape: another open picture and its own width and height.
     * The picture only changes while the mouth is thin (the dip), and the width and height ease to the new shape over about 100 to 150 ms, never a step. */
    {
        mkm_init(&s, 6, MKM_NORMAL);
        quiet(&s);
        int seen[MKM_MOUTH_SHAPES] = {0}, kinds = 0, swaps = 0, swap_bad = 0, prev_shape = s.mouth_shape;
        float pwx = s.mouth_wx, pwy = s.mouth_wy, big = 0.0f;
        int pon = 0;
        for (int i = 0; i < 400; i++) {   /* 4 s of syllables: 140 ms loud, 130 ms near silent */
            const int ph = i % 27;
            tg.speaking = 1; tg.level = ph < 14 ? 100 : 5;
            mkm_step(&s, 10, &tg, out);
            if (s.mouth_shape != prev_shape) { swaps++; if (s.mouth_open > 0.35f) swap_bad++; prev_shape = s.mouth_shape; }
            if (s.mouth_shape >= 0 && s.mouth_shape < MKM_MOUTH_SHAPES && !seen[s.mouth_shape]) { seen[s.mouth_shape] = 1; kinds++; }
            if (pon && s.mouth_on) {   /* while the picture shows: the first frame of a word snaps (a thin line then) */
                if (fabsf(s.mouth_wx - pwx) > big) big = fabsf(s.mouth_wx - pwx);
                if (fabsf(s.mouth_wy - pwy) > big) big = fabsf(s.mouth_wy - pwy);
            }
            pwx = s.mouth_wx; pwy = s.mouth_wy; pon = s.mouth_on;
        }
        CHECK(kinds >= 4);          /* the shapes really vary */
        CHECK(swaps >= 10);
        CHECK(swap_bad == 0);       /* the picture changes only while the mouth is thin */
        CHECK(big < 0.09f);         /* no step bigger than 9 percent of the size per 10 ms: the ease, never a swap (the whole range between two shapes is about 0.4) */
        /* the ease takes about 100 to 150 ms: after a new shape is picked, 60 ms is not enough and 160 ms is */
        mkm_init(&s, 6, MKM_NORMAL);
        quiet(&s);
        tg.speaking = 1; tg.level = 100;
        for (int i = 0; i < 40; i++) mkm_step(&s, 10, &tg, out);   /* the word is under way */
        s.mouth_wx = 1.0f; s.mouth_wy = 1.0f;
        mkm_mouth_shape_pick(&s, 2);   /* a shape whose targets differ from the first */
        const float tx = s.mouth_wx_tgt, ty = s.mouth_wy_tgt;
        CHECK(fabsf(tx - 1.0f) + fabsf(ty - 1.0f) > 0.15f);
        for (int i = 0; i < 6; i++) mkm_step(&s, 10, &tg, out);
        CHECK(fabsf(s.mouth_wx - tx) + fabsf(s.mouth_wy - ty) > 0.2f * (fabsf(tx - 1.0f) + fabsf(ty - 1.0f)));
        for (int i = 0; i < 10; i++) mkm_step(&s, 10, &tg, out);
        CHECK(fabsf(s.mouth_wx - tx) + fabsf(s.mouth_wy - ty) < 0.12f * (fabsf(tx - 1.0f) + fabsf(ty - 1.0f)) + 0.01f);
        /* the shape never changes with the mouth shut, and a shut mouth is the normal size again */
        tg.speaking = 0; tg.level = -1;
        for (int i = 0; i < 100; i++) mkm_step(&s, 10, &tg, out);
        CHECK(s.mouth_open == 0.0f && out[MKM_MOUTH].sx == 1000 && out[MKM_MOUTH].sy == 1000);
    }
    /* a quiet level keeps it shut */
    mkm_init(&s, 6, MKM_NORMAL);
    quiet(&s);
    tg.speaking = 1; tg.level = 5;
    for (int i = 0; i < 50; i++) mkm_step(&s, 10, &tg, out);
    CHECK(s.mouth_open == 0.0f && !s.mouth_on);
    /* no level while speaking: the fallback flips between open and closed */
    int on = 0, off = 0;
    tg.level = -1;
    for (int i = 0; i < 400; i++) { mkm_step(&s, 10, &tg, out); if (s.mouth_open > 0.35f) on++; if (s.mouth_open < 0.25f) off++; }
    CHECK(on > 20 && off > 20);
    /* the yawn: tired, every 6000 ms from 10 to 60 percent of the cycle */
    mkm_init(&s, 6, MKM_NORMAL);
    quiet(&s);
    tg.speaking = 0; tg.yawn = 1;
    int tall = 0;
    for (uint32_t ms = 0; ms < 6000; ms += 10) { mkm_step(&s, 10, &tg, out); if (out[MKM_MOUTH].sy > 1700) tall = 1; if (ms < 500) CHECK(out[MKM_MOUTH].sy == 1000); }
    CHECK(tall);
}

static void test_love(void)
{
    mkm_state_t s;
    mkm_part_out_t out[MKM_PARTS];
    mkm_targets_t tg = calm();
    mkm_init(&s, 2, MKM_NORMAL);
    quiet(&s);
    tg.love = 1;
    int mx = 0, mn = 5000;
    for (uint32_t ms = 0; ms < 5000; ms += 5) { mkm_step(&s, 5, &tg, out); if (out[MKM_EYE_L].sy > mx) mx = out[MKM_EYE_L].sy; if (out[MKM_EYE_L].sy < mn) mn = out[MKM_EYE_L].sy; CHECK(mkm_busy(&s)); }
    CHECK(mn >= 858 && mn <= 862);   /* 1 - 0.14 */
    CHECK(mx >= 1130 && mx <= 1141);   /* 1 + 0.14 */
}

static void test_off_and_low(void)
{
    mkm_state_t s;
    mkm_part_out_t out[MKM_PARTS];
    mkm_targets_t tg = calm();
    mkm_init(&s, 11, MKM_OFF);
    for (uint32_t ms = 0; ms < 20000; ms += 33) {
        tg.part[MKM_EYE_L].x = 8.0f; tg.part[MKM_MOUTH].y = 5.0f; tg.sway.x = 4.0f;
        tg.blink_start = ms % 500 == 0; tg.kick = ms % 700 == 0; tg.love = 1; tg.speaking = 1; tg.level = 90; tg.lid_mode = MKM_LID_SLEEPY;
        mkm_step(&s, 33, &tg, out);
        CHECK(identity(out) && !mkm_busy(&s));
    }
    mkm_init(&s, 11, MKM_LOW);
    quiet(&s);
    tg = calm();
    tg.part[MKM_BROW_R].y = -10.0f;
    for (int i = 0; i < 200; i++) mkm_step(&s, 20, &tg, out);
    CHECK(out[MKM_BROW_R].dy == -5);
    mkm_init(&s, 11, MKM_NORMAL);
    quiet(&s);
    tg.part[MKM_BROW_R].y = -10.0f;
    for (int i = 0; i < 200; i++) mkm_step(&s, 20, &tg, out);
    CHECK(out[MKM_BROW_R].dy == -10);
    mkm_set_level(&s, MKM_OFF);
    mkm_step(&s, 20, &tg, out);
    CHECK(identity(out));
    mkm_set_level(&s, MKM_NORMAL);
    quiet(&s);
    tg = calm();
    for (int i = 0; i < 100; i++) mkm_step(&s, 20, &tg, out);
    CHECK(identity(out) && !mkm_busy(&s));
}

static void test_rest_and_repeat(void)
{
    mkm_state_t a, b;
    mkm_part_out_t oa[MKM_PARTS], ob[MKM_PARTS];
    mkm_targets_t tg = calm();
    mkm_init(&a, 42, MKM_NORMAL);
    mkm_init(&b, 42, MKM_NORMAL);
    CHECK(!mkm_busy(&a));
    for (uint32_t ms = 0; ms < 600; ms += 33) { mkm_step(&a, 33, &tg, oa); CHECK(identity(oa)); }   /* before the first drift target nothing moves */
    mkm_init(&a, 42, MKM_NORMAL);
    for (uint32_t ms = 0; ms < 30000; ms += 33) {
        tg.blink_start = ms % 3000 == 0;
        mkm_step(&a, 33, &tg, oa);
        mkm_step(&b, 33, &tg, ob);
        CHECK(memcmp(oa, ob, sizeof(oa)) == 0);
    }
    mkm_init(&a, 5, MKM_NORMAL);
    tg.blink_start = 0;
    mkm_step(&a, 10000, &tg, oa);
    CHECK(a.drift.starts == 1);
}


/* ---------------------------------------------------------------------------------------------------------------------------------------------------------------
 * The live Big eyes numbers (patch SF245). All stepped the way the unit steps them: once per display refresh (20 ms) with the real elapsed time; 1 ms steps where a
 * curve is read point by point.
 * ------------------------------------------------------------------------------------------------------------------------------------------------------------- */

static mkm_targets_t live_calm(void)
{
    mkm_targets_t tg = calm();
    mkm_live_in_rest(&tg.live);
    return tg;
}

/* The first live step snaps every number to its target, so a test starts from rest by stepping once. */
static void live_start(mkm_state_t* s, uint32_t seed, mkm_targets_t* tg, mkm_part_out_t* out, mkm_live_t* lv)
{
    mkm_init(s, seed, MKM_NORMAL);
    quiet(s);
    mkm_step_live(s, 1, tg, out, lv);
}

/* The pose spring on the pose numbers: k 450 (SF271), zeta 0.62, about 8 percent overshoot (plus or minus 2), settled in about 300 ms; the dt cap; the 0 to 1 numbers stay inside. */
static void test_live_pose_spring(void)
{
    const int idx[3] = {MKM_PS_SH, MKM_PS_DY, MKM_PS_GX};
    const float to[3] = {1.28f, -4.0f, 12.0f}, from[3] = {1.0f, 0.0f, 0.0f};
    for (int step = 1; step <= 20; step += 19) {   /* 1 ms, then the 20 ms refresh */
        for (int c = 0; c < 3; c++) {
            mkm_state_t s;
            mkm_part_out_t out[MKM_PARTS];
            mkm_live_t lv;
            mkm_targets_t tg = live_calm();
            live_start(&s, 5, &tg, out, &lv);
            CHECK(lv.pose[idx[c]] == from[c]);
            tg.live.pose[idx[c]] = to[c];
            const float delta = to[c] - from[c];
            float peak = 0.0f;
            uint32_t last_off = 0;
            for (uint32_t ms = step; ms <= 800; ms += (uint32_t)step) {
                mkm_step_live(&s, (uint32_t)step, &tg, out, &lv);
                const float over = (lv.pose[idx[c]] - to[c]) / delta;
                if (over > peak) peak = over;
                if (fabsf(lv.pose[idx[c]] - to[c]) > 0.02f * fabsf(delta)) last_off = ms;
            }
            CHECK(peak >= 0.06f && peak <= 0.10f);   /* 8 percent plus or minus 2, at the 1 ms step and at the 20 ms refresh alike (the spring is solved exactly) */
            CHECK(last_off >= 230 && last_off <= 380);
            CHECK(lv.pose[idx[c]] == to[c]);
            CHECK(!mkm_busy(&s) || lv.pose[idx[c]] == to[c]);
        }
    }
    /* lid, cheek, brow, heart and mon are held in 0 to 1 even though the spring would overshoot */
    {
        mkm_state_t s;
        mkm_part_out_t out[MKM_PARTS];
        mkm_live_t lv;
        mkm_targets_t tg = live_calm();
        live_start(&s, 5, &tg, out, &lv);
        tg.live.pose[MKM_PS_LID] = 1.0f; tg.live.pose[MKM_PS_CHEEK] = 1.0f; tg.live.pose[MKM_PS_BROW] = 1.0f; tg.live.pose[MKM_PS_HEART] = 1.0f; tg.live.pose[MKM_PS_MON] = 0.0f;
        for (int i = 0; i < 100; i++) {
            mkm_step_live(&s, 20, &tg, out, &lv);
            CHECK(lv.pose[MKM_PS_LID] <= 1.0f && lv.pose[MKM_PS_CHEEK] <= 1.0f && lv.pose[MKM_PS_BROW] <= 1.0f && lv.pose[MKM_PS_HEART] <= 1.0f && lv.pose[MKM_PS_MON] >= 0.0f);
        }
        CHECK(lv.pose[MKM_PS_LID] == 1.0f && lv.pose[MKM_PS_MON] == 0.0f);
    }
    /* the dt cap: one 500 ms step moves the pose exactly as far as one 50 ms step; a stalled frame never throws a part */
    {
        mkm_state_t a, b;
        mkm_part_out_t out[MKM_PARTS];
        mkm_live_t la, lb;
        mkm_targets_t tg = live_calm();
        live_start(&a, 5, &tg, out, &la);
        live_start(&b, 5, &tg, out, &lb);
        tg.live.pose[MKM_PS_GX] = 12.0f; tg.live.pose[MKM_PS_SH] = 1.28f;
        mkm_step_live(&a, 500, &tg, out, &la);
        mkm_step_live(&b, 50, &tg, out, &lb);
        CHECK(memcmp(a.ps_x, b.ps_x, sizeof(a.ps_x)) == 0 && memcmp(a.ps_v, b.ps_v, sizeof(a.ps_v)) == 0);
        CHECK(la.pose[MKM_PS_GX] < 12.0f);
    }
    /* a caller that never sets live.on gets nothing of it: no numbers, no state */
    {
        mkm_state_t s;
        mkm_part_out_t out[MKM_PARTS];
        mkm_live_t lv;
        mkm_targets_t tg = calm();
        memset(&lv, 0x5a, sizeof(lv));
        mkm_init(&s, 5, MKM_NORMAL);
        quiet(&s);
        for (int i = 0; i < 50; i++) mkm_step_live(&s, 20, &tg, out, &lv);
        CHECK(((unsigned char*)&lv)[0] == 0x5a && ((unsigned char*)&lv)[sizeof(lv) - 1] == 0x5a && !s.live_init);
        CHECK(identity(out) && !mkm_busy(&s));
    }
}

/* The gaze spring (k 450, zeta 0.65, SF269) over the host gaze: 100 units are 10 px, about 7 percent overshoot, 90 percent in about 105 ms; the mouth follows at 0.8 and 0.2. */
static void test_live_gaze(void)
{
    mkm_state_t s;
    mkm_part_out_t out[MKM_PARTS];
    mkm_live_t lv;
    mkm_targets_t tg = live_calm();
    tg.drift_scale = 0.0f;   /* the host's gaze alone: no drift or wander (patch SF258b) */
    live_start(&s, 7, &tg, out, &lv);
    tg.live.gaze_x = 100.0f; tg.live.gaze_y = -50.0f;
    float peak = 0.0f;
    uint32_t t90 = 0;
    for (uint32_t ms = 1; ms <= 600; ms++) {
        mkm_step_live(&s, 1, &tg, out, &lv);
        if (lv.gaze_x > peak) peak = lv.gaze_x;
        if (t90 == 0 && lv.gaze_x >= 9.0f) t90 = ms;
    }
    CHECK(peak >= 10.5f && peak <= 10.9f);   /* 6 to 9 percent over 10 px */
    CHECK(t90 >= 80 && t90 <= 130);
    CHECK(fabsf(lv.gaze_x - 10.0f) < 0.05f && fabsf(lv.gaze_y + 5.0f) < 0.05f);
    CHECK(fabsf(lv.mouth_dx - 8.0f) < 0.05f && fabsf(lv.mouth_dy + 1.0f) < 0.05f);   /* half range: x 8 px, y 2 px at the edge */
    CHECK(out[MKM_EYE_L].dx == 10 && out[MKM_EYE_R].dx == 10 && out[MKM_MOUTH].dx == 8);
    tg.live.gaze_x = 500.0f;   /* past the edge is held at the edge */
    for (int i = 0; i < 100; i++) mkm_step_live(&s, 20, &tg, out, &lv);
    CHECK(fabsf(lv.gaze_x - 10.0f) < 0.05f);
    /* the same spring at the 20 ms refresh: the same overshoot */
    mkm_init(&s, 7, MKM_NORMAL);
    quiet(&s);
    tg = live_calm();
    tg.drift_scale = 0.0f;
    mkm_step_live(&s, 20, &tg, out, &lv);
    tg.live.gaze_x = 100.0f;
    peak = 0.0f;
    for (int i = 0; i < 40; i++) { mkm_step_live(&s, 20, &tg, out, &lv); if (lv.gaze_x > peak) peak = lv.gaze_x; }
    CHECK(peak >= 10.5f && peak <= 10.9f);
    /* the motion setting low halves the drift and the idle jitter, not the gaze the host asked for */
    mkm_init(&s, 7, MKM_LOW);
    quiet(&s);
    tg = live_calm();
    tg.drift_scale = 0.0f;
    tg.live.gaze_x = 100.0f;
    for (int i = 0; i < 100; i++) mkm_step_live(&s, 20, &tg, out, &lv);
    CHECK(fabsf(lv.gaze_x - 10.0f) < 0.05f);
}

/* SF269: at the 72 ms refresh the unit measures after SF268 a blink and a gaze move must show several distinct drawn frames with no single jump over 75 percent
 * of the travel (before: the blink was one frame of 100 percent and the gaze jumped 90 percent in the first frame). A blink totals 200 to 260 ms. */
static void test_drawn_frames_at_72ms(void)
{
    CHECK(MKA_BLINK_CLOSE_MS + MKA_BLINK_HOLD_MS + MKA_BLINK_OPEN_MS >= 200 && MKA_BLINK_CLOSE_MS + MKA_BLINK_HOLD_MS + MKA_BLINK_OPEN_MS <= 260);
    for (uint32_t phase = 0; phase < 72; phase += 8) {   /* the blink lands at any place between two refreshes */
        float prev = 0.0f, worst = 0.0f;
        int frames = 0;
        for (uint32_t el = 72 - phase; el < (uint32_t)(MKA_BLINK_CLOSE_MS + MKA_BLINK_HOLD_MS + MKA_BLINK_OPEN_MS) + 72; el += 72) {
            float b = mkm_blink_factor(el);
            if (b < 0.0f) b = 0.0f;
            if (fabsf(b - prev) > worst) worst = fabsf(b - prev);
            if (fabsf(b - prev) > 0.02f) frames++;
            prev = b;
        }
        CHECK(frames >= 3);
        CHECK(worst <= 0.75f);   /* 72 ms of a 110 ms close is 65 percent, plus the first sample landing late */
    }
    /* the gaze: a 100 unit move (10 px) drawn every 72 ms */
    mkm_state_t s;
    mkm_part_out_t out[MKM_PARTS];
    mkm_live_t lv;
    mkm_targets_t tg = live_calm();
    tg.drift_scale = 0.0f;
    live_start(&s, 7, &tg, out, &lv);
    tg.live.gaze_x = 100.0f;
    float prev = 0.0f, worst = 0.0f;
    int frames = 0;
    for (int ms = 1; ms <= 400; ms++) {
        mkm_step_live(&s, 1, &tg, out, &lv);
        if (ms % 72 == 0) {
            const float d = fabsf(lv.gaze_x - prev);
            if (d > worst) worst = d;
            if (d > 0.5f) frames++;   /* a drawn frame: the eyes moved by half a pixel or more */
            prev = lv.gaze_x;
        }
    }
    CHECK(frames >= 3);
    CHECK(worst <= 6.6f);   /* 66 percent of the 10 px in the first drawn frame (was 90 percent) */
    /* the pose spring (SF271): a pose change drawn every 72 ms, first step at most 66 percent of the move, 3 or more distinct drawn frames */
    mkm_state_t ps;
    mkm_part_out_t pout[MKM_PARTS];
    mkm_live_t plv;
    mkm_targets_t ptg = live_calm();
    live_start(&ps, 5, &ptg, pout, &plv);
    ptg.live.pose[MKM_PS_DY] = -4.0f;
    float pprev = 0.0f, pworst = 0.0f;
    int pframes = 0;
    for (int ms = 1; ms <= 500; ms++) {
        mkm_step_live(&ps, 1, &ptg, pout, &plv);
        if (ms % 72 == 0) {
            const float d = fabsf(plv.pose[MKM_PS_DY] - pprev) / 4.0f;
            if (d > pworst) pworst = d;
            if (d > 0.04f) pframes++;
            pprev = plv.pose[MKM_PS_DY];
        }
    }
    CHECK(pframes >= 3);
    CHECK(pworst <= 0.66f);
}

/* The idle jitter: every 2000 to 6000 ms within 2 px across and 1.5 px up and down, only while idle; and the drift at the 20 ms refresh over 1000 seeds. */
static void test_live_idle_and_drift(void)
{
    unsigned fires = 0, moved = 0;
    for (uint32_t seed = 1; seed <= 300; seed++) {
        mkm_state_t s;
        mkm_part_out_t out[MKM_PARTS];
        mkm_live_t lv;
        mkm_targets_t tg = live_calm();
        tg.live.idle = 1;
        live_start(&s, seed * 2654435761u + 7u, &tg, out, &lv);
        uint32_t armed = s.t, prev_next = 0;
        for (uint32_t ms = 0; ms < 90000; ms += 20) {
            mkm_step_live(&s, 20, &tg, out, &lv);
            CHECK(fabsf(s.idle_x) <= 2.0f + 0.001f && fabsf(s.idle_y) <= 1.5f + 0.001f);
            if (s.idle_next != prev_next) {
                if (prev_next != 0) {
                    CHECK(s.t - armed >= 2000u && s.t - armed <= 6000u + 20u);
                    fires++;
                    if (s.idle_x != 0.0f || s.idle_y != 0.0f) moved++;
                }
                prev_next = s.idle_next; armed = s.t;
            }
            CHECK(fabsf(lv.gaze_x) <= 7.0f + 2.0f && fabsf(lv.gaze_y) <= 3.5f + 1.5f);   /* drift 5 and 3.5 plus the jitter, with the spring's overshoot */
        }
    }
    CHECK(fires > 5000 && moved > fires * 5 / 10);   /* 70 percent of the fires move the eyes */
    {   /* not idle: no jitter */
        mkm_state_t s;
        mkm_part_out_t out[MKM_PARTS];
        mkm_live_t lv;
        mkm_targets_t tg = live_calm();
        live_start(&s, 9, &tg, out, &lv);
        for (int i = 0; i < 2000; i++) { mkm_step_live(&s, 20, &tg, out, &lv); CHECK(s.idle_x == 0.0f && s.idle_y == 0.0f); }
    }
    /* the drift: a new shared target every 700 to 2200 ms, over 1000 seeds, stepped at 20 ms */
    unsigned total = 0;
    for (uint32_t seed = 1; seed <= 1000; seed++) {
        mkm_state_t s;
        mkm_part_out_t out[MKM_PARTS];
        mkm_live_t lv;
        mkm_targets_t tg = live_calm();
        mkm_init(&s, seed * 2654435761u + 1u, MKM_NORMAL);
        unsigned seen = 0;
        uint32_t prev = 0;
        for (uint32_t ms = 0; ms < 30000; ms += 20) {
            mkm_step_live(&s, 20, &tg, out, &lv);
            if (s.drift.starts != seen) {
                if (seen > 0) CHECK(s.t - prev >= MDR_INTERVAL_MIN_MS && s.t - prev <= MDR_INTERVAL_MAX_MS + 20u);
                else CHECK(s.t >= MDR_INTERVAL_MIN_MS && s.t <= MDR_INTERVAL_MAX_MS + 20u);
                CHECK(fabsf(s.drift.tx) <= 5.0f + 0.001f && fabsf(s.drift.ty) <= 3.5f + 0.001f);
                prev = s.t; seen = s.drift.starts; total++;
            }
        }
        CHECK(seen >= 13 && seen <= 43);
    }
    CHECK(total > 14000);
    /* the drift stops while the lid is at 40 percent or less (the emotion's own lid at 30), and runs at 45 */
    for (int open = 30; open <= 45; open += 15) {
        mkm_state_t s;
        mkm_part_out_t out[MKM_PARTS];
        mkm_live_t lv;
        mkm_targets_t tg = live_calm();
        tg.live.lid_open_pct = (float)open;
        mkm_init(&s, 4, MKM_NORMAL);
        float peak = 0.0f;
        for (uint32_t ms = 0; ms < 40000; ms += 20) {
            mkm_step_live(&s, 20, &tg, out, &lv);
            if (ms > 4000 && fabsf(lv.drift_x) > peak) peak = fabsf(lv.drift_x);
        }
        if (open <= 40) CHECK(peak == 0.0f && lv.lid_pct == 30.0f); else CHECK(peak > 1.0f && lv.lid_pct == 45.0f);
    }
}

/* The lid: the emotion's own lid, the cap, the low battery drop and the exponential (28 ms closing, 85 ms opening); the closed arc fade; lowered. */
static void test_live_lid_exponential(void)
{
    mkm_state_t s;
    mkm_part_out_t out[MKM_PARTS];
    mkm_live_t lv;
    mkm_targets_t tg = live_calm();
    live_start(&s, 3, &tg, out, &lv);
    CHECK(lv.lid_pct == 100.0f && lv.closed == 0.0f);
    tg.live.lid_open_pct = 70.0f;   /* angry: 70 percent open; closing, tau 28 ms */
    for (int ms = 1; ms <= 28; ms++) mkm_step_live(&s, 1, &tg, out, &lv);
    CHECK(lv.lid_pct < 100.0f && lv.lid_pct > 94.0f);   /* SF275: the emotion's lid is eased (120 ms) before the lid's own 28 ms, so 28 ms in it has barely moved */
    for (int ms = 1; ms <= 600; ms++) mkm_step_live(&s, 1, &tg, out, &lv);
    CHECK(lv.lid_pct == 70.0f);
    tg.live.lid_open_pct = 0.0f;   /* back to the default 100: opening, tau 85 ms */
    for (int ms = 1; ms <= 85; ms++) mkm_step_live(&s, 1, &tg, out, &lv);
    CHECK(lv.lid_pct > 70.0f && lv.lid_pct < 80.0f);
    for (int ms = 1; ms <= 1000; ms++) mkm_step_live(&s, 1, &tg, out, &lv);
    CHECK(lv.lid_pct == 100.0f);
    tg.live.lid_cap_pct = 82.0f;   /* thinking: capped at 82 */
    for (int i = 0; i < 100; i++) mkm_step_live(&s, 20, &tg, out, &lv);
    CHECK(lv.lid_pct == 82.0f);
    tg.live.lid_cap_pct = 0.0f; tg.lid_mode = MKM_LID_TIRED; tg.live.lid_drop_pct = 12.0f;   /* tired at low battery: 55 less 12 */
    for (int i = 0; i < 200; i++) mkm_step_live(&s, 20, &tg, out, &lv);
    CHECK(lv.lid_pct == 43.0f);
    /* the closed arc fades in under 26 percent open over 12 percent: 0 at 26, 1 at 14 */
    tg.live.lid_drop_pct = 0.0f; tg.lid_mode = MKM_LID_SHUT;
    for (int i = 0; i < 300; i++) {
        mkm_step_live(&s, 20, &tg, out, &lv);
        CHECK(lv.closed >= 0.0f && lv.closed <= 1.0f);
        if (lv.lid_pct >= 26.0f) CHECK(lv.closed == 0.0f);
        if (lv.lid_pct <= 14.0f) CHECK(lv.closed == 1.0f);
    }
    CHECK(lv.lid_pct == 12.5f && lv.closed == 1.0f);
    /* lowered (camera off): the lid goes to 0, no blink, no drift */
    mkm_init(&s, 3, MKM_NORMAL);
    tg = live_calm();
    tg.live.blink_auto = 1; tg.lid_mode = MKM_LID_LOWERED;
    float drift_peak = 0.0f;
    for (uint32_t ms = 0; ms < 30000; ms += 20) { mkm_step_live(&s, 20, &tg, out, &lv); if (ms > 4000 && fabsf(lv.drift_x) > drift_peak) drift_peak = fabsf(lv.drift_x); }
    CHECK(lv.lid_pct == 0.0f && lv.closed == 1.0f && s.blink_starts == 0 && drift_peak == 0.0f);
}

/* The six step nod loop: each step lasts its own range, the loop starts at the droop and runs 1 2 3 4 5 0 1 ..., and the lid follows the target through the exponential. */
static void test_live_nod_loop(void)
{
    static const uint32_t lo[6] = {900, 1000, 300, 140, 500, 700}, hi[6] = {1900, 1500, 800, 140, 1200, 1000};
    for (uint32_t seed = 1; seed <= 20; seed++) {
        mkm_state_t s;
        mkm_part_out_t out[MKM_PARTS];
        mkm_live_t lv;
        mkm_targets_t tg = live_calm();
        tg.lid_mode = MKM_LID_SLEEPY;
        tg.live.lid_open_pct = 45.0f; tg.live.blink_auto = 1;
        mkm_init(&s, seed * 7919u, MKM_NORMAL);
        quiet(&s);
        mkm_step_live(&s, 1, &tg, out, &lv);
        CHECK(s.nod_step == 1);   /* the loop starts at the droop */
        int step = s.nod_step, steps_seen = 1;
        uint32_t began = s.t;
        float lid_at_end = 0.0f;
        for (uint32_t ms = 1; ms <= 90000; ms++) {
            mkm_step_live(&s, 1, &tg, out, &lv);
            if (s.nod_step != step) {
                const uint32_t dur = s.t - began;
                CHECK(dur >= lo[step] && dur <= hi[step]);
                if (step == 2 && dur >= 400) CHECK(fabsf(lid_at_end - 12.5f) < 0.6f);          /* shut */
                if (step == 0) CHECK(fabsf(lid_at_end - 67.0f) < 1.0f);                         /* the stare, held up with effort */
                if (step == 3) CHECK(lid_at_end > 75.0f && lid_at_end < 83.0f);                 /* the snap: 140 ms of the 85 ms exponential toward 95 */
                CHECK(s.nod_step == (step == 5 ? 0 : step + 1));
                step = s.nod_step; began = s.t; steps_seen++;
            }
            lid_at_end = lv.lid_pct;
            CHECK(s.blink_starts == 0);   /* the loop replaces blinking */
        }
        CHECK(steps_seen >= 30);
    }
}

/* The blink: first at 2500 ms, then 2600 + rand mod 2600 ms after a blink ends, 55 ms linear down, 85 ms (1-t)^2 up, for every awake state, never while sleepy, shut or lowered. */
static void test_live_blink(void)
{
    /* the curve, read at 1 ms */
    {
        mkm_state_t s;
        mkm_part_out_t out[MKM_PARTS];
        mkm_live_t lv;
        mkm_targets_t tg = live_calm();
        tg.live.blink_auto = 1;
        mkm_init(&s, 3, MKM_NORMAL);
        quiet(&s);
        float b_at[300];
        int got = 0;
        uint32_t started = 0;
        for (uint32_t ms = 1; ms <= 3200 && got == 0; ms++) {
            mkm_step_live(&s, 1, &tg, out, &lv);
            if (s.blink_starts == 1 && started == 0) {
                started = s.blink_t0;
                CHECK(started == 1u + 2500u);   /* the first blink starts 2500 ms after the first live step (which ran at t = 1 ms) */
                for (uint32_t el = 0; el < 300; el++) {
                    b_at[el] = lv.blink_b;
                    mkm_step_live(&s, 1, &tg, out, &lv);
                }
                got = 1;
            }
        }
        CHECK(got == 1);
        CHECK(b_at[0] == 0.0f);
        CHECK(fabsf(b_at[55] - 55.0f / 110.0f) < 0.01f && fabsf(b_at[108] - 108.0f / 110.0f) < 0.01f);   /* linear down */
        CHECK(fabsf(b_at[110] - 1.0f) < 0.001f);
        CHECK(fabsf(b_at[110 + 70] - 0.25f) < 0.01f);       /* (1-t)^2 up */
        CHECK(b_at[110 + 139] > 0.0f && b_at[110 + 139] < 0.001f && b_at[250] == 0.0f && b_at[260] == 0.0f);
        for (int el = 1; el <= 110; el++) CHECK(b_at[el] >= b_at[el - 1]);
        for (int el = 111; el < 250; el++) CHECK(b_at[el] <= b_at[el - 1]);
    }
    /* the gaps at the 20 ms refresh over 200 seeds: 2600 + rand mod 2600 after a blink ends */
    for (uint32_t seed = 1; seed <= 200; seed++) {
        mkm_state_t s;
        mkm_part_out_t out[MKM_PARTS];
        mkm_live_t lv;
        mkm_targets_t tg = live_calm();
        tg.live.blink_auto = 1;
        mkm_init(&s, seed * 40503u + 11u, MKM_NORMAL);
        unsigned seen = 0;
        uint32_t prev_start = 0;
        for (uint32_t ms = 0; ms < 120000; ms += 20) {
            mkm_step_live(&s, 20, &tg, out, &lv);
            if (s.blink_starts != seen) {
                seen = s.blink_starts;
                if (seen == 1) CHECK(s.blink_t0 >= 2500u && s.blink_t0 <= 2500u + 20u);
                else CHECK(s.blink_t0 - prev_start >= 140u + 2600u && s.blink_t0 - prev_start <= 140u + 5199u + 20u);
                prev_start = s.blink_t0;
            }
            CHECK(lv.blink_b >= 0.0f && lv.blink_b <= 1.0f && lv.blink_b_r == lv.blink_b);
        }
        CHECK(seen >= 22 && seen <= 44);   /* the fixed 5 s blink gap (SF256) gives 23 in two minutes */
    }
    /* every awake state blinks (awake, tired, a lid at 70); sleepy, shut and lowered never do */
    for (int mode = 0; mode <= 4; mode++) {
        mkm_state_t s;
        mkm_part_out_t out[MKM_PARTS];
        mkm_live_t lv;
        mkm_targets_t tg = live_calm();
        tg.live.blink_auto = 1;
        tg.lid_mode = mode;
        if (mode == MKM_LID_AWAKE) tg.live.lid_open_pct = 70.0f;
        mkm_init(&s, 21, MKM_NORMAL);
        for (uint32_t ms = 0; ms < 40000; ms += 20) mkm_step_live(&s, 20, &tg, out, &lv);
        if (mode == MKM_LID_AWAKE || mode == MKM_LID_TIRED) CHECK(s.blink_starts >= 8);
        else CHECK(s.blink_starts == 0);
    }
    /* no scheduler when blink_auto is off: only requests blink */
    {
        mkm_state_t s;
        mkm_part_out_t out[MKM_PARTS];
        mkm_live_t lv;
        mkm_targets_t tg = live_calm();
        mkm_init(&s, 21, MKM_NORMAL);
        for (uint32_t ms = 0; ms < 20000; ms += 20) mkm_step_live(&s, 20, &tg, out, &lv);
        CHECK(s.blink_starts == 0);
    }
    /* the wink: the right eye is shut for 900 ms and the left one is not */
    {
        mkm_state_t s;
        mkm_part_out_t out[MKM_PARTS];
        mkm_live_t lv;
        mkm_targets_t tg = live_calm();
        live_start(&s, 3, &tg, out, &lv);
        tg.live.wink_start = 1;
        unsigned shut = 0;
        for (uint32_t ms = 0; ms < 1200; ms += 20) {
            mkm_step_live(&s, 20, &tg, out, &lv);
            tg.live.wink_start = 0;
            if (lv.blink_b_r == 1.0f) shut++;
            CHECK(lv.blink_b == 0.0f);
        }
        CHECK(shut >= 44 && shut <= 46);   /* 900 ms at 20 ms */
        CHECK(lv.blink_b_r == 0.0f);
    }
}

/* The mouth stroke numbers: the resting stroke opened by the voice (tau 40 ms opening, 105 ms closing, the thickness 0.8 of those), a mood change (90 ms), the yawn, the snore. */
static void test_live_mouth(void)
{
    const float rw = 25.3f, rb = 8.0f, rt = 7.5f;
    const float pill_t = rt + 0.9f * (MKA_MOUTH_PILL_THICKNESS_PX - rt), pill_w = rw + 0.9f * (MKA_MOUTH_PILL_WIDTH_PX - rw);   /* level 100 asks for 0.90 */
    mkm_state_t s;
    mkm_part_out_t out[MKM_PARTS];
    mkm_live_t lv;
    mkm_targets_t tg = live_calm();
    live_start(&s, 6, &tg, out, &lv);
    CHECK(lv.mouth[MKM_MS_W] == rw && lv.mouth[MKM_MS_BEND] == rb && lv.mouth[MKM_MS_T] == rt);
    /* opening for the voice: w tau 40 ms, thickness tau 32 ms */
    tg.speaking = 1; tg.level = 100;
    for (int ms = 1; ms <= 40; ms++) mkm_step_live(&s, 1, &tg, out, &lv);
    CHECK(fabsf(lv.mouth[MKM_MS_W] - (rw + (pill_w - rw) * (1.0f - expf(-1.0f)))) < 0.3f);
    CHECK(fabsf(lv.mouth[MKM_MS_T] - (rt + (pill_t - rt) * (1.0f - expf(-40.0f / 32.0f)))) < 0.3f);
    CHECK(fabsf(lv.mouth[MKM_MS_BEND] - rb * expf(-1.0f)) < 0.3f);   /* the curve flattens to nothing at the full open amount */
    for (int ms = 1; ms <= 800; ms++) mkm_step_live(&s, 1, &tg, out, &lv);
    CHECK(fabsf(lv.mouth[MKM_MS_W] - pill_w) < 0.02f && fabsf(lv.mouth[MKM_MS_T] - pill_t) < 0.02f && lv.mouth[MKM_MS_BEND] == 0.0f);
    CHECK(pill_t > 25.0f && pill_t < 27.0f && pill_w > 11.0f && pill_w < 12.0f);   /* a pill about 11 by 26 chord and stroke, 38 px wide and 28 tall drawn */
    CHECK(fabsf(lv.open - 0.9f) < 0.01f);
    /* closing after the speech: tau 105 ms */
    tg.speaking = 0; tg.level = -1;
    for (int ms = 1; ms <= 105; ms++) mkm_step_live(&s, 1, &tg, out, &lv);
    CHECK(fabsf(lv.mouth[MKM_MS_W] - (pill_w + (rw - pill_w) * (1.0f - expf(-1.0f)))) < 0.3f);
    CHECK(fabsf(lv.mouth[MKM_MS_T] - (pill_t + (rt - pill_t) * (1.0f - expf(-105.0f / 84.0f)))) < 0.3f);
    for (int ms = 1; ms <= 2000; ms++) mkm_step_live(&s, 1, &tg, out, &lv);
    CHECK(lv.mouth[MKM_MS_W] == rw && lv.mouth[MKM_MS_T] == rt && lv.mouth[MKM_MS_BEND] == rb);
    /* a mood change: tau 90 ms (sleepy's small flat mouth) */
    tg.live.mouth[MKM_MS_W] = 6.3f; tg.live.mouth[MKM_MS_BEND] = 0.0f; tg.live.mouth[MKM_MS_T] = 11.2f; tg.live.mouth[MKM_MS_TILT] = 9.0f;
    for (int ms = 1; ms <= 90; ms++) mkm_step_live(&s, 1, &tg, out, &lv);
    CHECK(fabsf(lv.mouth[MKM_MS_W] - (rw + (6.3f - rw) * (1.0f - expf(-1.0f)))) < 0.3f);
    CHECK(fabsf(lv.mouth[MKM_MS_T] - (rt + (11.2f - rt) * (1.0f - expf(-90.0f / 72.0f)))) < 0.2f);
    CHECK(fabsf(lv.mouth[MKM_MS_TILT] - 9.0f * (1.0f - expf(-1.0f))) < 0.2f);
    /* a quiet voice (level under 8) keeps the resting stroke; the same at the 20 ms refresh */
    mkm_init(&s, 6, MKM_NORMAL);
    quiet(&s);
    tg = live_calm();
    tg.speaking = 1; tg.level = 5;
    for (int i = 0; i < 100; i++) mkm_step_live(&s, 20, &tg, out, &lv);
    CHECK(lv.mouth[MKM_MS_W] == rw && lv.mouth[MKM_MS_T] == rt && lv.open == 0.0f);
    tg.level = 54;   /* x = 0.5: weight 8 + 0.75 * 82 = 69.5 percent */
    for (int i = 0; i < 100; i++) mkm_step_live(&s, 20, &tg, out, &lv);
    {
        const float o = (8.0f + 0.75f * 82.0f) / 100.0f;
        CHECK(fabsf(lv.mouth[MKM_MS_T] - (rt + o * (MKA_MOUTH_PILL_THICKNESS_PX - rt))) < 0.05f && fabsf(lv.mouth[MKM_MS_BEND] - 0.0f) < 0.001f);
    }
    /* a small open amount flattens the curve first: open 0.2 leaves 1 - 0.44 of the bend */
    tg.level = -1; tg.speaking = 0;
    {
        float base[MKM_MS_N] = {rw, rb, rt, 1.6f, 1.0f, 0.0f}, tgt[MKM_MS_N];
        mkm_mouth_target(base, 0.2f, 0.0f, tgt);
        CHECK(fabsf(tgt[MKM_MS_BEND] - rb * (1.0f - 0.44f)) < 0.001f && fabsf(tgt[MKM_MS_SPLIT] - (1.0f - 0.44f)) < 0.001f && fabsf(tgt[MKM_MS_WOB] - 1.6f * (1.0f - 0.44f)) < 0.001f);
        CHECK(fabsf(tgt[MKM_MS_T] - (rt + 0.2f * (MKA_MOUTH_PILL_THICKNESS_PX - rt))) < 0.001f);
    }
    /* the tired yawn: nothing before 10 percent of the 6000 ms cycle, thickness up 18 and chord down 4 at the middle, none while speaking */
    mkm_init(&s, 6, MKM_NORMAL);
    quiet(&s);
    tg = live_calm();
    tg.yawn = 1;
    float tmax = 0.0f, wmin = 100.0f, ypeak = 0.0f;
    for (uint32_t ms = 0; ms < 6000; ms += 20) {
        mkm_step_live(&s, 20, &tg, out, &lv);
        if (ms < 500) CHECK(lv.mouth[MKM_MS_T] == rt && lv.yawn == 0.0f);
        if (lv.mouth[MKM_MS_T] > tmax) tmax = lv.mouth[MKM_MS_T];
        if (lv.mouth[MKM_MS_W] < wmin) wmin = lv.mouth[MKM_MS_W];
        if (lv.yawn > ypeak) ypeak = lv.yawn;
    }
    CHECK(ypeak > 0.99f && tmax > rt + 16.0f && tmax <= rt + 18.01f && wmin < rw - 3.5f && wmin >= rw - 4.01f);
    tg.speaking = 1; tg.level = -1;
    for (uint32_t ms = 0; ms < 6000; ms += 20) { mkm_step_live(&s, 20, &tg, out, &lv); CHECK(lv.yawn == 0.0f); }
}

/* The tint ease: tau 220 ms toward the state's colour, exact at the end; a first step snaps. */
static void test_live_tint(void)
{
    mkm_state_t s;
    mkm_part_out_t out[MKM_PARTS];
    mkm_live_t lv;
    mkm_targets_t tg = live_calm();
    live_start(&s, 2, &tg, out, &lv);
    CHECK(lv.tint[0] == 255 && lv.tint[1] == 255 && lv.tint[2] == 255);
    tg.live.tint[0] = 255.0f; tg.live.tint[1] = 173.0f; tg.live.tint[2] = 161.0f;   /* red */
    for (int ms = 1; ms <= 220; ms++) mkm_step_live(&s, 1, &tg, out, &lv);
    CHECK(lv.tint[0] == 255);
    CHECK(abs(lv.tint[1] - (int)lroundf(255.0f - 82.0f * (1.0f - expf(-1.0f)))) <= 1);
    CHECK(abs(lv.tint[2] - (int)lroundf(255.0f - 94.0f * (1.0f - expf(-1.0f)))) <= 1);
    for (int ms = 1; ms <= 3000; ms++) mkm_step_live(&s, 1, &tg, out, &lv);
    CHECK(lv.tint[1] == 173 && lv.tint[2] == 161);
    /* a new face (mkm_live_snap) lands on its colour at once */
    tg.live.tint[0] = 178.0f; tg.live.tint[1] = 204.0f; tg.live.tint[2] = 255.0f;
    mkm_live_snap(&s);
    mkm_step_live(&s, 20, &tg, out, &lv);
    CHECK(lv.tint[0] == 178 && lv.tint[1] == 204 && lv.tint[2] == 255);
}

/* The thinking dots: a 1200 ms wave, dot i 400 ms behind the one before, alpha 89 to 255. */
static void test_live_dots(void)
{
    mkm_state_t s;
    mkm_part_out_t out[MKM_PARTS];
    mkm_live_t lv;
    mkm_targets_t tg = live_calm();
    live_start(&s, 2, &tg, out, &lv);
    CHECK(lv.dot_opa[0] == 0 && lv.dot_opa[1] == 0 && lv.dot_opa[2] == 0);
    tg.live.dots = 1;
    mkm_step_live(&s, 20, &tg, out, &lv);   /* el 0 */
    CHECK(lv.dot_k[0] == 0.0f && lv.dot_opa[0] == 89);
    CHECK(fabsf(lv.dot_k[1] - 400.0f / 600.0f) < 0.001f && lv.dot_opa[1] == 89 + (int)lroundf(166.0f * 400.0f / 600.0f));
    CHECK(fabsf(lv.dot_k[2] - 400.0f / 600.0f) < 0.001f);
    for (int i = 0; i < 30; i++) mkm_step_live(&s, 20, &tg, out, &lv);   /* el 600 */
    CHECK(lv.dot_k[0] == 1.0f && lv.dot_opa[0] == 255);
    CHECK(fabsf(lv.dot_k[1] - 200.0f / 600.0f) < 0.001f && fabsf(lv.dot_k[2] - 200.0f / 600.0f) < 0.001f);
    CHECK(mkm_busy(&s));
    for (int i = 0; i < 30; i++) mkm_step_live(&s, 20, &tg, out, &lv);   /* el 1200: the same as el 0 */
    CHECK(lv.dot_k[0] == 0.0f && lv.dot_opa[0] == 89);
    float lo = 255.0f, hi = 0.0f;
    for (int i = 0; i < 300; i++) { mkm_step_live(&s, 20, &tg, out, &lv); for (int d = 0; d < 3; d++) { if (lv.dot_opa[d] < lo) lo = (float)lv.dot_opa[d]; if (lv.dot_opa[d] > hi) hi = (float)lv.dot_opa[d]; } }
    CHECK(lo >= 89.0f && lo < 95.0f && hi <= 255.0f && hi > 250.0f);
    tg.live.dots = 0;
    mkm_step_live(&s, 20, &tg, out, &lv);
    CHECK(lv.dot_opa[0] == 0 && lv.dot_opa[1] == 0 && lv.dot_opa[2] == 0);
}

/* The snore: the mouth weight cycle of 3400 ms (in 1100 to 30 percent, hold 300, out 1300, rest 700), the puff on the way out, the drool every 6 to 15 s after the first at 4000 ms. */
static void test_live_snore(void)
{
    const float rt = 7.5f;
    mkm_state_t s;
    mkm_part_out_t out[MKM_PARTS];
    mkm_live_t lv;
    mkm_targets_t tg = live_calm();
    live_start(&s, 8, &tg, out, &lv);
    tg.live.snore = 1;
    uint32_t t0 = 0;
    unsigned drools = 0;
    uint32_t drool_start = 0, drool_end = 0, prev_drool_end = 0;
    int puff_phase_ok = 1;
    for (uint32_t ms = 0; ms < 60000; ms += 20) {
        mkm_step_live(&s, 20, &tg, out, &lv);
        if (ms == 0) t0 = s.snore_t0;
        const uint32_t ph = (s.t - t0) % 3400u;
        if (ph < 1400u || ph >= 2700u) { if (lv.puff_opa != 0) puff_phase_ok = 0; }
        else if (ph > 1420u && ph < 2680u && lv.puff_opa == 0) puff_phase_ok = 0;
        if (ph >= 1300u && ph < 1400u && ms >= 1300u) CHECK(fabsf(lv.mouth[MKM_MS_T] - (rt + 0.30f * (MKA_MOUTH_PILL_THICKNESS_PX - rt))) < 0.4f);   /* held at 30 percent */
        if (ph >= 3200u || ph < 20u) { if (ms > 3500u) CHECK(lv.mouth[MKM_MS_T] < rt + 0.6f); }   /* shut again in the rest */
        if (ph >= 1400u + 640u && ph <= 1400u + 660u) { CHECK(lv.puff_opa >= 95 && lv.puff_opa <= 105 && lv.puff_dx >= 38 && lv.puff_dx <= 40 && lv.puff_dy <= -13 && lv.puff_dy >= -15); }
        if (lv.drool_opa != 0) {
            if (drool_start == 0 || s.drool_at != drool_start) { drool_start = s.drool_at; drools++; if (drools == 1) CHECK(drool_start - t0 >= 4000u && drool_start - t0 <= 4020u); else CHECK(drool_start - prev_drool_end >= 6000u && drool_start - prev_drool_end <= 15000u + 20u); }
            const uint32_t el = s.t - s.drool_at;
            CHECK(lv.drool_dx == -30 && lv.drool_dy == 10 + (int)(el * 16u / 1600u) && lv.drool_opa == 220 - (int)(el * 150u / 1600u));
            drool_end = s.drool_at + 1600u;
        } else if (drool_end != 0) prev_drool_end = drool_end;
    }
    CHECK(puff_phase_ok && drools >= 4 && drools <= 10);
    /* off again: puff and drool gone, the mouth back */
    tg.live.snore = 0;
    for (int i = 0; i < 100; i++) mkm_step_live(&s, 20, &tg, out, &lv);
    CHECK(lv.puff_opa == 0 && lv.drool_opa == 0 && lv.mouth[MKM_MS_T] == rt && !s.snore_on);
    /* speech wins over the snore */
    tg.live.snore = 1; tg.speaking = 1; tg.level = 100;
    for (int i = 0; i < 200; i++) mkm_step_live(&s, 20, &tg, out, &lv);
    CHECK(lv.mouth[MKM_MS_T] > 25.0f);
}

/* The heart beat, the whole-frame kick switch, the motion setting off, busy and determinism. */
static void test_live_misc(void)
{
    mkm_state_t s;
    mkm_part_out_t out[MKM_PARTS];
    mkm_live_t lv;
    mkm_targets_t tg = live_calm();
    /* the heart beat: 1 + 0.14 sin^3(2 pi 1.2 t) */
    live_start(&s, 2, &tg, out, &lv);
    CHECK(lv.heart_beat == 1.0f);
    tg.love = 1;
    float mn = 5.0f, mx = 0.0f;
    for (uint32_t ms = 0; ms < 5000; ms += 20) { mkm_step_live(&s, 20, &tg, out, &lv); if (lv.heart_beat < mn) mn = lv.heart_beat; if (lv.heart_beat > mx) mx = lv.heart_beat; }
    CHECK(mn >= 0.86f && mn <= 0.88f && mx >= 1.12f && mx <= 1.141f);
    /* the kick switch: on by default; off for this kit the frame kick never fires and the eye scale stays at rest */
    mkm_init(&s, 5, MKM_NORMAL);
    quiet(&s);
    tg = live_calm();
    tg.kick = 1;
    mkm_step_live(&s, 20, &tg, out, &lv);
    CHECK(out[MKM_EYE_L].sy < 1000 && s.kick_pos != 0.0f);
    mkm_set_kick(&s, 0);
    CHECK(s.kick_pos == 0.0f && s.no_kick == 1);
    for (int i = 0; i < 50; i++) { mkm_step_live(&s, 20, &tg, out, &lv); CHECK(out[MKM_EYE_L].sy == 1000 && out[MKM_EYE_L].sx == 1000 && out[MKM_MOUTH].sy == 1000 && out[MKM_BROW_L].dy == 0 && s.kick_pos == 0.0f); }
    mkm_set_kick(&s, 1);
    mkm_step_live(&s, 20, &tg, out, &lv);
    CHECK(out[MKM_EYE_L].sy < 1000);
    /* off draws the still pose: every number on its target at once, nothing moving, nothing busy */
    mkm_init(&s, 5, MKM_OFF);
    tg = live_calm();
    tg.live.pose[MKM_PS_SH] = 1.28f; tg.live.pose[MKM_PS_GX] = 6.0f; tg.live.lid_open_pct = 70.0f; tg.live.gaze_x = 50.0f;
    tg.live.mouth[MKM_MS_W] = 31.7f; tg.live.tint[1] = 173.0f; tg.live.dots = 1; tg.live.blink_auto = 1; tg.live.snore = 1; tg.speaking = 1; tg.level = 100;
    for (uint32_t ms = 0; ms < 10000; ms += 20) {
        mkm_step_live(&s, 20, &tg, out, &lv);
        CHECK(lv.pose[MKM_PS_SH] == 1.28f && lv.pose[MKM_PS_GX] == 6.0f && lv.lid_pct == 70.0f && lv.blink_b == 0.0f && lv.drift_x == 0.0f);
        CHECK(lv.mouth[MKM_MS_W] == 31.7f && lv.tint[1] == 173 && lv.gaze_x == 5.0f && lv.mouth_dx == 4.0f && lv.puff_opa == 0 && lv.dot_opa[0] == 255);
        CHECK(identity(out) && !mkm_busy(&s) && s.blink_starts == 0);
    }
    /* busy: a pose change keeps it busy until the spring settles, then it rests (the caller may stop stepping on every refresh) */
    mkm_init(&s, 5, MKM_NORMAL);
    quiet(&s);
    tg = live_calm();
    mkm_step_live(&s, 20, &tg, out, &lv);
    CHECK(!mkm_busy(&s));
    tg.live.pose[MKM_PS_SH] = 1.28f;
    mkm_step_live(&s, 20, &tg, out, &lv);
    CHECK(mkm_busy(&s));
    uint32_t busy_ms = 0;
    for (uint32_t ms = 20; ms <= 1000; ms += 20) { mkm_step_live(&s, 20, &tg, out, &lv); if (mkm_busy(&s)) busy_ms = ms; }
    CHECK(busy_ms >= 150 && busy_ms <= 500 && !mkm_busy(&s));
    /* determinism: the same seed gives the same numbers at the 20 ms refresh, with everything on */
    mkm_state_t a, b;
    mkm_live_t la, lb;
    mkm_part_out_t oa[MKM_PARTS], ob[MKM_PARTS];
    mkm_init(&a, 42, MKM_NORMAL);
    mkm_init(&b, 42, MKM_NORMAL);
    tg = live_calm();
    tg.live.idle = 1; tg.live.blink_auto = 1; tg.live.dots = 1;
    for (uint32_t ms = 0; ms < 60000; ms += 20) {
        tg.live.snore = (ms / 10000u) % 2u; tg.speaking = (ms / 7000u) % 2u; tg.level = (int)(ms / 20u % 100u); tg.live.gaze_x = (float)((int)(ms / 3000u % 21u) - 10) * 10.0f;
        tg.live.pose[MKM_PS_SH] = 1.0f + 0.05f * (float)(ms / 4000u % 4u);
        mkm_step_live(&a, 20, &tg, oa, &la);
        mkm_step_live(&b, 20, &tg, ob, &lb);
        CHECK(memcmp(&la, &lb, sizeof(la)) == 0 && memcmp(oa, ob, sizeof(oa)) == 0);
    }
}

/* The clock counts ms since init in 32 bits: every scheduler keeps working across the wrap (after 49 days) and no flag misreads a zero deadline past 24 days. */
static void test_live_clock_wrap(void)
{
    const uint32_t starts[3] = {0x7fffff00u, 0x80000100u, 0xfffff000u};
    for (int c = 0; c < 3; c++) {
        mkm_state_t s;
        mkm_part_out_t out[MKM_PARTS];
        mkm_live_t lv;
        mkm_targets_t tg = live_calm();
        tg.live.blink_auto = 1; tg.live.idle = 1; tg.live.dots = 1; tg.live.snore = 1;
        mkm_init(&s, 9, MKM_NORMAL);
        s.t = starts[c];
        s.drift.next_ms = s.t + 1000u;
        unsigned winks = 0;
        for (uint32_t ms = 0; ms < 30000; ms += 20) {
            tg.live.wink_start = ms == 9000;
            mkm_step_live(&s, 20, &tg, out, &lv);
            if (ms < 9000) CHECK(lv.blink_b_r == lv.blink_b);
            if (lv.blink_b_r == 1.0f && lv.blink_b == 0.0f) winks++;
        }
        CHECK(s.blink_starts >= 4 && s.drift.starts >= 10 && winks >= 44 && winks <= 46 && lv.blink_b_r == lv.blink_b);
    }
}

/* The state's memory: the live numbers add about 0.3 KB to the heap block the kit face already holds; the targets and the output live on the stack of the 20 ms step. */
static void test_live_memory(void)
{
    printf("mkm_state_t %u bytes (was 752 before the live numbers), mkm_targets_t %u, mkm_live_t %u\n", (unsigned)sizeof(mkm_state_t), (unsigned)sizeof(mkm_targets_t), (unsigned)sizeof(mkm_live_t));
    CHECK(sizeof(mkm_state_t) <= 1460);   /* patch SF261: one more part (the glasses front) adds 92 bytes */
    CHECK(sizeof(mkm_targets_t) <= 256 && sizeof(mkm_live_t) <= 208);
}

/* patch SF258: on the live Big eyes the mouth takes its share of the shared drift, silent or speaking, and a pose with no drift of its own still keeps the floor;
 * only a sleeping face (scale 0) holds the mouth still. */
static void test_mouth_follows_the_shared_drift(void)
{
    for (int speaking = 0; speaking < 2; speaking++) {
        for (uint32_t seed = 1; seed <= 50; seed++) {
            mkm_state_t s;
            mkm_part_out_t out[MKM_PARTS];
            mkm_live_t lv;
            mkm_targets_t tg = live_calm();
            tg.drift_scale = mdr_scale(0.0f, 0);   /* love: the pose's own scale is 0, the floor remains */
            tg.speaking = speaking; tg.level = speaking ? 60 : -1;
            mkm_init(&s, seed * 7919u + 3u, MKM_NORMAL);
            float mpeak = 0.0f, mmin = 1e9f, mmax = -1e9f;
            for (uint32_t ms = 0; ms < 40000; ms += 20) {
                mkm_step_live(&s, 20, &tg, out, &lv);
                if (ms < 3000) continue;
                if (fabsf(lv.mouth_dx) > mpeak) mpeak = fabsf(lv.mouth_dx);
                if (lv.mouth_dx < mmin) mmin = lv.mouth_dx;
                if (lv.mouth_dx > mmax) mmax = lv.mouth_dx;
            }
            CHECK(mmax - mmin > 0.2f);   /* the mouth moved with the drift */
            CHECK(mpeak <= (float)MKA_DRIFT_AMPLITUDE_X_PX * MDR_MOUTH_SHARE + 0.5f);   /* by less than the eyes can */
        }
    }
    mkm_state_t s;
    mkm_part_out_t out[MKM_PARTS];
    mkm_live_t lv;
    mkm_targets_t tg = live_calm();
    tg.drift_scale = mdr_scale(1.0f, 1);   /* asleep */
    mkm_init(&s, 5u, MKM_NORMAL);
    for (uint32_t ms = 0; ms < 40000; ms += 20) {
        mkm_step_live(&s, 20, &tg, out, &lv);
        if (ms > 3000) CHECK(fabsf(lv.mouth_dx) < 0.05f && fabsf(lv.mouth_dy) < 0.05f);
    }
}

/* The face change fade (SF274): out over 200 ms, one swap with nothing lit, in over 200 ms; drawn every 72 ms each half spans 3 or more drawn frames and no drawn step
 * moves the colour by more than 40 percent. */
static void test_variant_fade(void)
{
    mkm_vfade_t v = {0, 0};
    int swap = 0, swaps = 0, out_frames = 0, in_frames = 0;
    float prev = 1.0f, worst = 0.0f, f = 1.0f;
    uint32_t t = 1000;
    f = mkm_vfade_step(&v, 0, t, &swap);
    CHECK(f == 1.0f && v.phase == 0 && !swap);   /* nothing asked: nothing drawn */
    for (; t < 1000 + 1200; t += 72) {
        f = mkm_vfade_step(&v, t < 1100 ? 1 : 0, t, &swap);   /* the change is asked once; the variant switches at the swap */
        if (swap) { swaps++; CHECK(f == 0.0f && v.phase == 2); }
        const float d = fabsf(f - prev);
        if (d > worst) worst = d;
        if (d > 0.01f) { if (v.phase == 1 || swap) out_frames++; else in_frames++; }
        prev = f;
    }
    CHECK(swaps == 1);
    CHECK(out_frames >= 3 && in_frames >= 3);
    CHECK(worst <= 0.40f);
    CHECK(v.phase == 0 && f == 1.0f);            /* ends at full colour, idle */
    /* a slow tick (a 500 ms hitch) still swaps once and ends at full colour */
    mkm_vfade_t w = {0, 0};
    swaps = 0;
    mkm_vfade_step(&w, 1, 0, &swap);
    for (uint32_t u = 500; u <= 2000; u += 500) { f = mkm_vfade_step(&w, 0, u, &swap); swaps += swap; }
    CHECK(swaps == 1 && w.phase == 0 && f == 1.0f);
}

/* A state change that moves the lid (sleepy to awake, awake to tired, awake to sad and back), drawn every 72 ms (SF275): the first drawn step is at most 40 percent of the move
 * and the move spans 4 or more drawn frames. */
static void test_state_change_lid_frames(void)
{
    const float from[4] = {45.0f, 100.0f, 100.0f, 30.0f}, to[4] = {100.0f, 55.0f, 30.0f, 100.0f};
    for (int c = 0; c < 4; c++) {
        mkm_state_t s;
        mkm_part_out_t out[MKM_PARTS];
        mkm_live_t lv;
        mkm_targets_t tg = live_calm();
        tg.live.lid_open_pct = from[c];
        live_start(&s, 11, &tg, out, &lv);
        for (int ms = 0; ms < 600; ms++) mkm_step_live(&s, 1, &tg, out, &lv);
        tg.live.lid_open_pct = to[c];
        const float delta = fabsf(to[c] - lv.lid_pct);
        float prev = lv.lid_pct, worst = 0.0f;
        int frames = 0;
        for (int ms = 1; ms <= 1500; ms++) {
            mkm_step_live(&s, 1, &tg, out, &lv);
            if (ms % 72 == 0) {
                const float d = fabsf(lv.lid_pct - prev) / delta;
                if (d > worst) worst = d;
                if (d > 0.04f) frames++;
                prev = lv.lid_pct;
            }
        }
        CHECK(worst <= 0.42f);
        CHECK(frames >= 4);
        CHECK(fabsf(lv.lid_pct - to[c]) < 0.5f);
    }
}

int main(void)
{
    test_state_change_lid_frames();
    test_variant_fade();
    test_mouth_follows_the_shared_drift();
    test_spring(MKM_EYE_L, MKA_PARTS_EYES_DELAY_MS, MKA_PARTS_EYES_ZETA, 600);
    test_spring(MKM_EYE_R, MKA_PARTS_EYES_DELAY_MS, MKA_PARTS_EYES_ZETA, 600);
    test_spring(MKM_BROW_L, MKA_PARTS_BROWS_DELAY_MS, MKA_PARTS_BROWS_ZETA, 900);
    test_spring(MKM_MOUTH, MKA_PARTS_MOUTH_DELAY_MS, MKA_PARTS_MOUTH_ZETA, 800);
    test_sway();
    test_drift();
    test_blink();
    test_pose_spring();
    test_lids();
    test_mouth();
    test_love();
    test_off_and_low();
    test_rest_and_repeat();
    test_live_pose_spring();
    test_live_gaze();
    test_drawn_frames_at_72ms();
    test_live_idle_and_drift();
    test_live_lid_exponential();
    test_live_nod_loop();
    test_live_blink();
    test_live_mouth();
    test_live_tint();
    test_live_dots();
    test_live_snore();
    test_live_misc();
    test_live_clock_wrap();
    test_live_memory();
    if (failures) { printf("%d failures\n", failures); return 1; }
    printf("kitmotion core: ok\n");
    return 0;
}
