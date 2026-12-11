/* Blink rate on every face the unit can show (kit layered face, live Big eyes, tall eyes, both sprite faces), against docs/design/kit-animation-spec.md:
 * a fixed blink gap of 5 s on every face. Over 120 simulated seconds and 60 seeds each face must blink 23 to 25 times and never twice within 4.95 s.
 * cc -std=gnu99 -Wall -Wextra -Werror -I<hal dir with the final cores and maipai_facesprite_data.h> blink_rate_core_test.c -o t -lm */
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include "maipai_kitface_core.h"
#include "maipai_kitmotion_core.h"
#include "maipai_twineyes_core.h"
#include "maipai_facesprite_core.h"

#define SEEDS 60
#define SIM_MS 120000u
#define MIN_BLINKS 23
#define MAX_BLINKS 25
#define MIN_GAP_MS 4950u

static int failures;
static void verdict(const char* face, int count, uint32_t shortest_gap_ms, uint32_t seed)
{
    if (count < MIN_BLINKS || count > MAX_BLINKS || shortest_gap_ms < MIN_GAP_MS) {
        printf("FAIL %s seed %u: %d blinks in 120 s, shortest gap %u ms\n", face, (unsigned)seed, count, (unsigned)shortest_gap_ms);
        failures++;
    }
}

int main(void)
{
    for (uint32_t i = 0; i < SEEDS; i++) {
        const uint32_t seed = i * 40503u + 11u;
        {   /* the kit layered face: the kit-face blink timer asks, the motion core blinks */
            mkf_blink_t b; mkm_state_t s; mkm_part_out_t out[MKM_PARTS]; mkm_targets_t tg;
            mkf_blink_init(&b, 1000u, 0x51f181bu ^ (seed * 2654435761u));
            mkm_init(&s, seed, MKM_NORMAL);
            unsigned seen = 0; uint32_t prev = 0, shortest = 0xffffffffu;
            for (uint32_t ms = 0; ms < SIM_MS; ms += 20u) {
                const uint32_t now = 1000u + ms;
                const int was = b.until_ms != 0 && !mkf_time_reached(now, b.until_ms);
                const int closed = mkf_blink_closed(&b, now);
                memset(&tg, 0, sizeof(tg)); tg.drift_scale = 1.0f; tg.level = -1; tg.lid_mode = MKM_LID_AWAKE;
                tg.blink_start = closed && !was;
                mkm_step(&s, 20u, &tg, out);
                if (s.blink_starts != seen) { seen = s.blink_starts; if (prev && s.blink_t0 - prev < shortest) shortest = s.blink_t0 - prev; prev = s.blink_t0; }
            }
            verdict("kit layered face", (int)seen, shortest, seed);
        }
        {   /* the live Big eyes: the motion core's own scheduler */
            mkm_state_t s; mkm_part_out_t out[MKM_PARTS]; mkm_live_t lv; mkm_targets_t tg;
            mkm_init(&s, seed, MKM_NORMAL);
            unsigned seen = 0; uint32_t prev = 0, shortest = 0xffffffffu;
            for (uint32_t ms = 0; ms < SIM_MS; ms += 20u) {
                memset(&tg, 0, sizeof(tg)); tg.drift_scale = 1.0f; tg.level = -1; tg.lid_mode = MKM_LID_AWAKE;
                mkm_live_in_rest(&tg.live); tg.live.blink_auto = 1; tg.live.idle = 1;
                mkm_step_live(&s, 20u, &tg, out, &lv);
                if (s.blink_starts != seen) { seen = s.blink_starts; if (prev && s.blink_t0 - prev < shortest) shortest = s.blink_t0 - prev; prev = s.blink_t0; }
            }
            verdict("live Big eyes", (int)seen, shortest, seed);
        }
        {   /* the tall eyes, in the states that blink */
            static const int states[] = { TWE_NEUTRAL, TWE_HAPPY, TWE_SPEAKING, TWE_LISTENING };
            for (unsigned k = 0; k < sizeof(states) / sizeof(states[0]); k++) {
                twe_t e; twe_init(&e, seed); twe_set_state(&e, states[k]);
                unsigned seen = 0; uint32_t shortest = 0xffffffffu; double t = 0.0, prev = -1.0;
                for (uint32_t ms = 0; ms < SIM_MS; ms += 20u) {
                    t += 0.02; twe_step(&e, 0.02f, 0, 0.0f, 0);
                    if (e.blinks != seen) { seen = e.blinks; if (prev >= 0.0 && (uint32_t)((t - prev) * 1000.0 + 0.5) < shortest) shortest = (uint32_t)((t - prev) * 1000.0 + 0.5); prev = t; }
                }
                verdict("tall eyes", (int)seen, shortest, seed);
            }
        }
        for (int style = 0; style < MFS_STYLE_COUNT; style++) {   /* the sprite faces */
            mfs_t e; mfs_out_t o; mfs_init(&e, style, seed);
            unsigned seen = 0; uint32_t prev = 0, shortest = 0xffffffffu;
            for (uint32_t ms = 0; ms < SIM_MS; ms += 20u) {
                mfs_step(&e, 20u, &o);
                if (e.blinks != seen) { seen = e.blinks; if (prev && e.blink_t0 - prev < shortest) shortest = e.blink_t0 - prev; prev = e.blink_t0; }
            }
            verdict(style == 0 ? "sprite Flat big eyes" : "sprite Eyes only", (int)seen, shortest, seed);
        }
    }
    if (failures) { printf("%d failure(s)\n", failures); return 1; }
    printf("blink rate: all passed\n");
    return 0;
}
