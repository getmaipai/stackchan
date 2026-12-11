/* Host test for the first-boot trial rule (patch FM01): cc -std=c99 -Wall -Wextra -Werror -I<dir with the header>.
 * Each scenario is a script of boots; run_boot plays one boot with a given uptime and link, as the unit's timer would. */
#include <stdio.h>
#include "maipai_update_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

/* The record as flash keeps it between boots. */
static muc_trial_t flash;

/* One boot: ends when the trial is decided or `lifetime_s` seconds pass (a crash or a power cut). camera_at_s is the
 * second the camera settles (negative: it never does in this boot). Returns the last step. */
static muc_step_t run_boot(int lifetime_s, int camera_at_s, bool host_up_from_start, bool loop_alive)
{
    muc_step_t last = MUC_STEP_WAIT;
    for (int s = 0; s <= lifetime_s; s++) {
        bool dirty;
        bool cam = camera_at_s >= 0 && s >= camera_at_s;
        last = muc_step(&flash, (uint32_t)s, cam, loop_alive, host_up_from_start, &dirty);
        if (last != MUC_STEP_WAIT) {
            return last;
        }
    }
    return last;
}

static muc_boot_t boot(bool pending, bool crash)
{
    bool dirty;
    return muc_boot(&flash, pending, crash, &dirty);
}

int main(void)
{
    /* A unit with no trial open stays idle through crashes and restarts. */
    flash = (muc_trial_t){0};
    CHECK(boot(false, true) == MUC_BOOT_IDLE);
    CHECK(muc_boot(&flash, false, false, &(bool){false}) == MUC_BOOT_IDLE);

    /* Good install with the host: kept at 20 s, never before. */
    flash = (muc_trial_t){0};
    CHECK(boot(true, false) == MUC_BOOT_START);
    CHECK(flash.active == 1 && flash.boots == 1);
    CHECK(run_boot(19, 3, true, true) == MUC_STEP_WAIT);
    CHECK(run_boot(25, 3, true, true) == MUC_STEP_KEEP_HOST);
    CHECK(flash.active == 0);
    CHECK(boot(false, true) == MUC_BOOT_IDLE); /* a later crash is not this trial's business */

    /* UP01: a trip with no host at all is not kept at 60 s; it rolls back at 120 s (the quiet path is gone). */
    flash = (muc_trial_t){0};
    CHECK(boot(true, false) == MUC_BOOT_START);
    CHECK(run_boot(61, 3, false, true) == MUC_STEP_WAIT);
    CHECK(run_boot(121, 3, false, true) == MUC_STEP_ROLLBACK);

#ifndef MUC_DEV_STRICT /* release images: restarts are free while the trial is open; a dev image counts them (below) */
    /* The vendor camera panic on three cold boots before the camera settles, then a good boot: kept. */
    flash = (muc_trial_t){0};
    CHECK(boot(true, false) == MUC_BOOT_START);
    for (int i = 0; i < MUC_FREE_PASSES; i++) {
        CHECK(run_boot(1, -1, false, true) == MUC_STEP_WAIT); /* dies at 1 s, camera never settled */
        CHECK(boot(false, true) == MUC_BOOT_CONTINUE);
        CHECK(flash.strikes == 0);
    }
    CHECK(flash.free_passes == MUC_FREE_PASSES);
    CHECK(run_boot(70, 3, true, true) == MUC_STEP_KEEP_HOST);

    /* A fourth early crash is no longer free: it is a strike; a fifth rolls back. Early crashes cannot go on forever. */
    flash = (muc_trial_t){0};
    CHECK(boot(true, false) == MUC_BOOT_START);
    for (int i = 0; i < MUC_FREE_PASSES; i++) {
        (void)run_boot(1, -1, false, true);
        CHECK(boot(false, true) == MUC_BOOT_CONTINUE);
    }
    (void)run_boot(1, -1, false, true);
    CHECK(boot(false, true) == MUC_BOOT_CONTINUE);
    CHECK(flash.strikes == 1);
    (void)run_boot(1, -1, false, true);
    CHECK(boot(false, true) == MUC_BOOT_ROLLBACK);
#endif

    /* Two crashes after the camera settled: the image's own fault, roll back at the second one. */
    flash = (muc_trial_t){0};
    CHECK(boot(true, false) == MUC_BOOT_START);
    (void)run_boot(10, 3, true, true); /* camera settled at 3 s, crash at 10 s */
    CHECK(flash.stage == 1);
    CHECK(boot(false, true) == MUC_BOOT_CONTINUE);
    CHECK(flash.strikes == 1 && flash.stage == 0);
    (void)run_boot(10, 3, true, true);
    CHECK(boot(false, true) == MUC_BOOT_ROLLBACK);

#ifndef MUC_DEV_STRICT
    /* A power cut or a software restart in the trial is no fault. */
    flash = (muc_trial_t){0};
    CHECK(boot(true, false) == MUC_BOOT_START);
    for (int i = 0; i < 6; i++) {
        (void)run_boot(8, 3, false, true);
        CHECK(boot(false, false) == MUC_BOOT_CONTINUE);
        CHECK(flash.strikes == 0 && flash.free_passes == 0);
    }
    CHECK(run_boot(65, 3, true, true) == MUC_STEP_KEEP_HOST);
#endif

    /* A main loop that never runs (a hang) keeps nothing, and the stall rule rolls back at 120 s. */
    flash = (muc_trial_t){0};
    CHECK(boot(true, false) == MUC_BOOT_START);
    CHECK(run_boot(119, 3, true, false) == MUC_STEP_WAIT);
    CHECK(run_boot(125, 3, true, false) == MUC_STEP_ROLLBACK);

    /* A camera init that never returns (never settled) is not kept either. */
    flash = (muc_trial_t){0};
    CHECK(boot(true, false) == MUC_BOOT_START);
    CHECK(run_boot(119, -1, true, true) == MUC_STEP_WAIT);
    CHECK(run_boot(125, -1, true, true) == MUC_STEP_ROLLBACK);

    /* A new install while an old trial record lingers starts clean. */
    flash = (muc_trial_t){.active = 1, .strikes = 1, .free_passes = 2, .stage = 1, .boots = 9};
    CHECK(boot(true, false) == MUC_BOOT_START);
    CHECK(flash.strikes == 0 && flash.free_passes == 0 && flash.stage == 0 && flash.boots == 1);

#ifdef MUC_DEV_STRICT
    /* A dev image with dead Wi-Fi: it runs, the host never answers, so the quiet path is off. It is never kept. */
    flash = (muc_trial_t){0};
    CHECK(boot(true, false) == MUC_BOOT_START);
    CHECK(run_boot(100, 3, false, true) == MUC_STEP_WAIT); /* past 60 s with no crash: still on trial */
    CHECK(flash.active == 1);
    CHECK(run_boot(125, 3, false, true) == MUC_STEP_ROLLBACK); /* the stall rule gives it up */

    /* The same image restarting (a bad Wi-Fi setting that resets the unit): the saved counter rolls it back at the
     * third restart, with no crash needed and no host contact. */
    flash = (muc_trial_t){0};
    CHECK(boot(true, false) == MUC_BOOT_START);
    for (int i = 0; i < MUC_DEV_RESTARTS_TO_ROLLBACK - 1; i++) {
        (void)run_boot(8, 3, false, true);
        CHECK(boot(false, false) == MUC_BOOT_CONTINUE); /* restarts 1 and 2: still on trial */
        CHECK(flash.active == 1);
    }
    (void)run_boot(8, 3, false, true);
    CHECK(boot(false, false) == MUC_BOOT_ROLLBACK); /* restart 3 */

    /* Host contact ends the trial before the counter matters: kept at 20 s, and later restarts are nobody's business. */
    flash = (muc_trial_t){0};
    CHECK(boot(true, false) == MUC_BOOT_START);
    (void)run_boot(8, 3, false, true);
    CHECK(boot(false, false) == MUC_BOOT_CONTINUE);
    CHECK(run_boot(30, 3, true, true) == MUC_STEP_KEEP_HOST);
    CHECK(flash.active == 0);
    for (int i = 0; i < 5; i++) {
        CHECK(boot(false, false) == MUC_BOOT_IDLE);
    }
#else
    /* Release images keep the quiet path and have no restart counter: five restarts, still on trial. */
    flash = (muc_trial_t){0};
    CHECK(boot(true, false) == MUC_BOOT_START);
    for (int i = 0; i < 5; i++) {
        CHECK(boot(false, false) == MUC_BOOT_CONTINUE);
    }
#endif

    if (failures == 0) {
        printf("update_core_test: all passed\n");
    }
    return failures == 0 ? 0 : 1;
}
