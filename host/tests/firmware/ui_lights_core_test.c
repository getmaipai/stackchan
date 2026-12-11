/* Host test of maipai_ui_lights_core.h (patch UX38, light-bar patterns): every pattern sampled every 10 ms for 30 s never changes direction more than 3 times in any second,
 * never exceeds the day cap (60 percent) or the night cap (20 percent), is 0 in quiet, fills only grow with the step, off patterns are 0, and the same time gives the same level.
 * Placement: host-side test. Upstream: none. */
#include <stdio.h>
#include <string.h>
#include "maipai_ui_lights_core.h"

#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); return 1; } } while (0)

#define STEP_MS 10
#define SPAN_MS 30000
#define DAY_MAX ((255 * MUL_DAY_CAP) / 100)     /* 153 */
#define NIGHT_MAX ((255 * MUL_NIGHT_CAP) / 100) /* 51 */

/* The most direction changes of one light in any window of one second. A change counts when a rise follows a fall or the other way round; flat stretches do not count. */
static int worst_changes_per_second(int id, int light, int mode)
{
    uint32_t at[512];
    int n = 0, last_sign = 0;
    int prev = mul_level((uint8_t)id, 0, (uint8_t)light, (uint8_t)mode);
    for (uint32_t t = STEP_MS; t <= SPAN_MS; t += STEP_MS) {
        const int v = mul_level((uint8_t)id, t, (uint8_t)light, (uint8_t)mode);
        const int sign = v > prev ? 1 : (v < prev ? -1 : 0);
        if (sign != 0) {
            if (last_sign != 0 && sign != last_sign && n < 512) at[n++] = t;
            last_sign = sign;
        }
        prev = v;
    }
    int worst = n < 3 ? n : 3;
    for (int k = 0; k < n; k++) {
        int in_window = 1;
        while (k + in_window < n && at[k + in_window] - at[k] < 1000) in_window++;
        if (in_window > worst) worst = in_window;
    }
    return worst;
}

int main(void)
{
    CHECK(MUL_ID_COUNT > 0 && MUL_ID_COUNT < 255);
    CHECK(DAY_MAX == 153 && NIGHT_MAX == 51);

    for (int id = 0; id < MUL_ID_COUNT; id++) {
        const mul_row_t* r = &MUL_TABLE[id];
        CHECK(r->peak <= MUL_DAY_CAP);
        CHECK(r->color < MUL_C_COUNT);
        for (int light = 0; light < MUL_LIGHTS; light++) {
            int day_top = 0, night_top = 0;
            for (uint32_t t = 0; t <= SPAN_MS; t += STEP_MS) {
                const int d = mul_level((uint8_t)id, t, (uint8_t)light, MUL_MODE_DAY);
                const int n = mul_level((uint8_t)id, t, (uint8_t)light, MUL_MODE_NIGHT);
                CHECK(mul_level((uint8_t)id, t, (uint8_t)light, MUL_MODE_QUIET) == 0);
                CHECK(mul_level((uint8_t)id, t, (uint8_t)light, 7) == 0);          /* an unknown mode is dark */
                CHECK(d == mul_level((uint8_t)id, t, (uint8_t)light, MUL_MODE_DAY)); /* same time, same level */
                CHECK(d <= DAY_MAX && n <= NIGHT_MAX && n <= d);
                if (d > day_top) day_top = d;
                if (n > night_top) night_top = n;
                if (r->kind == MUL_K_OFF) CHECK(d == 0 && n == 0);
            }
            CHECK(worst_changes_per_second(id, light, MUL_MODE_DAY) <= 3);
            CHECK(worst_changes_per_second(id, light, MUL_MODE_NIGHT) <= 3);
            if (r->kind == MUL_K_PULSE || r->kind == MUL_K_DOUBLE) {   /* a pulse really reaches its peak and the night one is a softer copy */
                CHECK(day_top >= (r->peak * 255 / 100) * 9 / 10 && night_top > 0 && night_top < day_top);
            }
            if (r->kind == MUL_K_STEADY) {
                CHECK(mul_level((uint8_t)id, MUL_SETTLE_MS, (uint8_t)light, MUL_MODE_DAY) == mul_level((uint8_t)id, 20000, (uint8_t)light, MUL_MODE_DAY));
                CHECK(mul_level((uint8_t)id, 0, (uint8_t)light, MUL_MODE_DAY) == 0);
            }
            if (r->kind == MUL_K_PULSE || r->kind == MUL_K_FILL) {      /* repeating patterns repeat */
                for (uint32_t t = 0; t < 4000; t += 70)
                    CHECK(mul_level((uint8_t)id, t, (uint8_t)light, MUL_MODE_DAY) == mul_level((uint8_t)id, t + r->period_ms, (uint8_t)light, MUL_MODE_DAY));
            }
            if (mul_once_ms((uint8_t)id) != 0) {                         /* once-only patterns are dark when they end and stay dark */
                for (uint32_t t = mul_once_ms((uint8_t)id); t < SPAN_MS; t += 130) CHECK(mul_level((uint8_t)id, t, (uint8_t)light, MUL_MODE_DAY) == 0);
            }
        }
        if (r->kind == MUL_K_OFF) CHECK(mul_once_ms((uint8_t)id) == 0);
    }

    /* an unknown pattern or light is dark */
    CHECK(mul_level(MUL_ID_NONE, 100, 0, MUL_MODE_DAY) == 0 && mul_level(MUL_ID_COUNT, 100, 0, MUL_MODE_DAY) == 0);
    CHECK(mul_level(0, 1000, MUL_LIGHTS, MUL_MODE_DAY) == 0);

    /* fills only grow with the step: for every time and light, the next adopting step is never darker; the bar fills from the base; the last step fills all six */
    for (int id = MUL_ID_ADOPTING_STEP_1_OF_4; id < MUL_ID_ADOPTING_STEP_4_OF_4; id++) {
        for (uint32_t t = 0; t < 3000; t += STEP_MS) {
            for (int light = 0; light < MUL_LIGHTS; light++) CHECK(mul_level((uint8_t)(id + 1), t, (uint8_t)light, MUL_MODE_DAY) >= mul_level((uint8_t)id, t, (uint8_t)light, MUL_MODE_DAY));
        }
    }
    for (uint32_t t = 0; t < 2000; t += STEP_MS) {
        for (int light = 1; light < MUL_LIGHTS; light++) {           /* the fill from the base: a higher light is never brighter than the one below it */
            CHECK(mul_level(MUL_ID_ADOPTING_STEP_2_OF_4, t, (uint8_t)light, MUL_MODE_DAY) <= mul_level(MUL_ID_ADOPTING_STEP_2_OF_4, t, (uint8_t)(light - 1), MUL_MODE_DAY));
        }
    }
    CHECK(mul_level(MUL_ID_ADOPTING_STEP_1_OF_4, 500, 5, MUL_MODE_DAY) == 0 && mul_level(MUL_ID_ADOPTING_STEP_1_OF_4, 500, 0, MUL_MODE_DAY) > 0);
    for (int light = 0; light < MUL_LIGHTS; light++) CHECK(mul_level(MUL_ID_ADOPTING_STEP_4_OF_4, 500, (uint8_t)light, MUL_MODE_DAY) > 0);
    /* the update percent drives the fill: every light only brightens as the percent grows, and the helper never lets it retreat */
    for (uint32_t t = 0; t < 2000; t += 50) {
        for (int light = 0; light < MUL_LIGHTS; light++) {
            int prev = 0;
            for (int pm = 0; pm <= 1000; pm += 10) {
                const int v = mul_level_fill(MUL_ID_UPDATE_PROGRESS, t, (uint8_t)light, MUL_MODE_DAY, (uint16_t)pm);
                CHECK(v >= prev);
                prev = v;
            }
        }
    }
    CHECK(mul_fill_keep(500, 250) == 500 && mul_fill_keep(250, 500) == 500 && mul_fill_keep(0, 0) == 0);
    for (int light = 0; light < MUL_LIGHTS; light++) CHECK(mul_level_fill(MUL_ID_UPDATE_PROGRESS, 300, (uint8_t)light, MUL_MODE_DAY, 0) == 0);  /* 0 percent: nothing lit */

    /* a sweep travels up the bar: the brightest light moves from the base to the top */
    {
        int best_prev = -1;
        for (uint32_t t = 0; t < 600; t += STEP_MS) {
            int best = 0, top = -1;
            for (int light = 0; light < MUL_LIGHTS; light++) {
                const int v = mul_level(MUL_ID_UPDATE_DONE, t, (uint8_t)light, MUL_MODE_DAY);
                if (v > top) { top = v; best = light; }
            }
            CHECK(best >= best_prev);
            best_prev = best;
        }
        CHECK(best_prev == MUL_LIGHTS - 1);
    }

    /* the colors: the level scales the documented color, level 0 is black, the three colors differ */
    {
        uint8_t full[3], half[3], dark[3];
        mul_rgb(MUL_ID_UPDATE_PROGRESS, 255, full);
        mul_rgb(MUL_ID_UPDATE_PROGRESS, 0, dark);
        mul_rgb(MUL_ID_UPDATE_PROGRESS, 128, half);
        CHECK(full[0] == 0xf4 && full[1] == 0xf6 && full[2] == 0xfa);
        CHECK(dark[0] == 0 && dark[1] == 0 && dark[2] == 0);
        CHECK(half[0] > 0 && half[0] < full[0]);
        mul_rgb(MUL_ID_UPDATE_FAILED, 255, full);
        CHECK(full[0] == 0xff && full[1] == 0xb0 && full[2] == 0x20);
        mul_rgb(MUL_ID_WIFI_SETUP_WAITING_FOR_THE_PHONE, 255, full);
        CHECK(full[0] == 0x19 && full[1] == 0xd3 && full[2] == 0xe8);
    }

    printf("all passed (%d patterns)\n", MUL_ID_COUNT);
    return 0;
}
