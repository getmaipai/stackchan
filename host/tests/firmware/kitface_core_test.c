/* Host test for kit face selection and blink timing: cc -std=c99 -Wall -Wextra -Werror. */
#include <stdio.h>
#include <string.h>
#include "maipai_kitface_core.h"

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
    static const struct { int device_state, net_lost_ms, host_lost_ms, error; } error_cases[] = {
        {0, 0, 0, 0}, {4, 59999, 0, 0}, {4, 60000, 0, 1},
        {3, 0, 59999, 0}, {3, 0, 60000, 1}, {11, 0, 0, 1},
        {4, 0, 0, 0}, {9, 0, 0, 0},
    };
    for (unsigned i = 0; i < sizeof(error_cases) / sizeof(error_cases[0]); ++i) {
        CHECK(mkf_error_from_state(error_cases[i].device_state, error_cases[i].net_lost_ms, error_cases[i].host_lost_ms) == error_cases[i].error);
    }

    static const struct { int bits, muted, quiet, camera_off; } privacy_cases[] = {
        {0, 0, 0, 0}, {1, 1, 0, 0}, {2, 0, 0, 1}, {4, 0, 1, 0},
        {3, 1, 0, 1}, {5, 1, 1, 0}, {6, 0, 1, 1}, {7, 1, 1, 1},
    };
    for (unsigned i = 0; i < sizeof(privacy_cases) / sizeof(privacy_cases[0]); ++i) {
        int muted = -1, quiet = -1, camera_off = -1;
        mkf_privacy_state(privacy_cases[i].bits, &muted, &quiet, &camera_off);
        CHECK(muted == privacy_cases[i].muted && quiet == privacy_cases[i].quiet && camera_off == privacy_cases[i].camera_off);
    }

    static const char* const emotion_names[] = {"neutral", "happy", "angry", "sad", "confused", "sleepy", "surprised", "tired", "sleepy", "sleeping", "loving", "neutral", "joy", "excited", "shocked", "curious", "worried"};
    for (int e = 0; e < (int)(sizeof(emotion_names) / sizeof(emotion_names[0])); e++) CHECK(mkf_emotion_frame(e) == mkf_frame_by_name(emotion_names[e]));
    CHECK(mkf_emotion_frame(-1) == MKF_NEUTRAL && mkf_emotion_frame(99) == MKF_NEUTRAL);

    mkf_state_t s = {1, 1, 1, 1, 1, 1, 1, 1, 0, -1};
    CHECK(mkf_choose(&s) == MKF_MUTED);
    s.muted = 0; CHECK(mkf_choose(&s) == MKF_QUIET);
    s.quiet = 0; CHECK(mkf_choose(&s) == MKF_CAMERA_OFF);
    s.vision_off = 0; CHECK(mkf_choose(&s) == MKF_ERROR);
    s.error = 0; CHECK(mkf_choose(&s) == MKF_SPEAKING);
    s.speaking = 0; CHECK(mkf_choose(&s) == MKF_LISTENING);
    s.listening = 0; CHECK(mkf_choose(&s) == MKF_THINKING);
    s.thinking = 0; CHECK(mkf_choose(&s) == MKF_HAPPY);

    static const int blinkable[] = {MKF_NEUTRAL, MKF_THINKING, MKF_SPEAKING, MKF_LISTENING, MKF_SURPRISED};
    for (unsigned i = 0; i < sizeof(blinkable) / sizeof(blinkable[0]); i++) {
        memset(&s, 0, sizeof(s)); s.named_frame = -1; s.blink = 1;
        if (blinkable[i] == MKF_THINKING) s.thinking = 1;
        else if (blinkable[i] == MKF_SPEAKING) s.speaking = 1;
        else if (blinkable[i] == MKF_LISTENING) s.listening = 1;
        else if (blinkable[i] == MKF_SURPRISED) s.emotion = 6;
        CHECK(mkf_choose(&s) == MKF_BLINK);
    }
    const int fixed[] = {MKF_HAPPY, mkf_frame_by_name("sleeping"), MKF_MUTED, MKF_CAMERA_OFF, MKF_QUIET, MKF_ERROR};
    for (unsigned i = 0; i < sizeof(fixed) / sizeof(fixed[0]); i++) {
        memset(&s, 0, sizeof(s)); s.named_frame = -1; s.blink = 1;
        if (fixed[i] == MKF_HAPPY) s.emotion = 1;
        else if (fixed[i] == mkf_frame_by_name("sleeping")) s.emotion = 9;
        else if (fixed[i] == MKF_MUTED) s.muted = 1;
        else if (fixed[i] == MKF_CAMERA_OFF) s.vision_off = 1;
        else if (fixed[i] == MKF_QUIET) s.quiet = 1;
        else s.error = 1;
        CHECK(mkf_choose(&s) == fixed[i]);
    }

    memset(&s, 0, sizeof(s)); s.named_frame = -1; s.blink = 1; s.emotion = 5;
    CHECK(mkf_choose(&s) == MKF_BLINK);
    s.emotion = 7;
    CHECK(mkf_choose(&s) == mkf_frame_by_name("tired"));
    s.emotion = 8;
    CHECK(mkf_choose(&s) == MKF_SLEEPY);
    s.emotion = 9;
    CHECK(mkf_choose(&s) == mkf_frame_by_name("sleeping"));
    s.emotion = 1;
    CHECK(mkf_choose(&s) == MKF_HAPPY);

    memset(&s, 0, sizeof(s)); s.named_frame = -1;
    CHECK(strcmp(mkf_blink_why(&s, MKF_NEUTRAL, 0), "ok") == 0);
    CHECK(strcmp(mkf_blink_why(&s, MKF_NEUTRAL, 1), "held") == 0);
    s.muted = 1; CHECK(strcmp(mkf_blink_why(&s, MKF_NEUTRAL, 0), "muted") == 0); s.muted = 0;
    s.quiet = 1; CHECK(strcmp(mkf_blink_why(&s, MKF_NEUTRAL, 0), "quiet") == 0); s.quiet = 0;
    s.vision_off = 1; CHECK(strcmp(mkf_blink_why(&s, MKF_NEUTRAL, 0), "camera_off") == 0); s.vision_off = 0;
    s.error = 1; CHECK(strcmp(mkf_blink_why(&s, MKF_NEUTRAL, 0), "error") == 0); s.error = 0;
    s.emotion = 8; CHECK(strcmp(mkf_blink_why(&s, MKF_SLEEPY, 0), "asleep") == 0);
    s.emotion = 9; CHECK(strcmp(mkf_blink_why(&s, MKF_SLEEPY, 0), "asleep") == 0);
    s.emotion = 1; CHECK(strcmp(mkf_blink_why(&s, MKF_HAPPY, 0), "happy") == 0);
    s.emotion = 0; CHECK(strcmp(mkf_blink_why(&s, MKF_SLEEPY, 0), "sleepy") == 0);
    s.emotion = 5; CHECK(strcmp(mkf_blink_why(&s, MKF_SLEEPY, 0), "ok") == 0);
    s.emotion = 7; CHECK(strcmp(mkf_blink_why(&s, MKF_SLEEPY, 0), "ok") == 0);

    CHECK(mkf_pick_available(MKF_NEUTRAL, 0) == -1);
    for (int i = 0; i < MKF_FRAME_COUNT; i++) {
        CHECK(mkf_pick_available(i, UINT64_C(1) << i) == i);
        if (i != MKF_NEUTRAL) CHECK(mkf_pick_available(i, 1u) == MKF_NEUTRAL);
    }
    CHECK(mkf_pick_available(-1, UINT64_C(1)) == -1 && mkf_pick_available(MKF_FRAME_COUNT, UINT64_C(1)) == -1);

    uint64_t seen = 0;
    for (int i = 0; i < MKF_FRAME_COUNT; i++) {
        CHECK(MKF_COMPOSE_ORDER[i] < MKF_FRAME_COUNT);
        seen |= UINT64_C(1) << MKF_COMPOSE_ORDER[i];
    }
    CHECK(MKF_COMPOSE_ORDER[0] == MKF_NEUTRAL && seen == ((UINT64_C(1) << MKF_FRAME_COUNT) - UINT64_C(1)));
    CHECK(strcmp(MK_ALL_FRAME_NAME[MKF_NEUTRAL], "neutral") == 0);
    for (int i = 0; i < MKF_FRAME_COUNT; ++i) {
        CHECK(mkf_frame_by_name(MK_ALL_FRAME_NAME[i]) == i);
    }
    CHECK(mkf_frame_by_name("love") == mkf_frame_by_name("loving"));
    CHECK(mkf_frame_by_name("wink") == mkf_frame_by_name("winking"));
    CHECK(mkf_frame_by_name("doubt") == mkf_frame_by_name("confused"));
    CHECK(mkf_frame_by_name("doubtful") == mkf_frame_by_name("confused"));
    CHECK(mkf_frame_by_name("serene") == mkf_frame_by_name("relaxed"));
    CHECK(mkf_frame_by_name("closing") == MKF_SLEEPY && mkf_emotion_frame(8) == MKF_SLEEPY);
    CHECK(mkf_frame_by_name("camera_off") == MKF_CAMERA_OFF);
    CHECK(mkf_frame_by_name("dizzy") >= 12 && strcmp(MK_ALL_FRAME_NAME[mkf_frame_by_name("dizzy")], "dizzy") == 0);
    CHECK(mkf_frame_by_name("listening") == MKF_LISTENING);
    {
        int found = 0;
        for (int i = 0; i < MEM_ALIAS_COUNT; i++) if (strcmp(MEM_ALIASES[i].name, "listening") == 0 && strcmp(MEM_ALIASES[i].target, "listening") == 0) found = 1;
        CHECK(found);
    }
    CHECK(mkf_frame_by_name("not_an_emotion") == -1);
    CHECK(MK_ALL_FRAMES == 39);
    CHECK(mkf_frame_by_name("Angry") == -1);
    CHECK(mkf_frame_by_name(NULL) == -1);
    CHECK(mkf_frame_by_name("") == -1);
    CHECK(mkf_frame_by_name("Blink") == -1);
    CHECK(mkf_frame_by_name("blink ") == -1);
    for (int i = 12; i < MKF_FRAME_COUNT; ++i) {
        memset(&s, 0, sizeof(s)); s.named_frame = i; s.blink = 1;
        CHECK(mkf_choose(&s) == i);
    }
    {
        const mem_frame_t* angry = &MEM_FRAMES[mkf_frame_by_name("angry") - 12];
        int dx = 0, dy = 0;
        CHECK(angry->poses[0] == 13 && angry->poses[1] == 6 && angry->poses[2] == 15 && angry->poses[3] == 7);
        mkf_motion_offset(angry->motion, angry->steps, angry->step_count, angry->step_ms, 0, &dx, &dy); CHECK(dx == -4 && dy == 0);
        mkf_motion_offset(angry->motion, angry->steps, angry->step_count, angry->step_ms, 55, &dx, &dy); CHECK(dx == 4 && dy == 0);
        mkf_motion_offset(angry->motion, angry->steps, angry->step_count, angry->step_ms, 275, &dx, &dy); CHECK(dx == 0 && dy == 0);
        const mem_frame_t* laughing = &MEM_FRAMES[mkf_frame_by_name("laughing") - 12];
        mkf_motion_offset(laughing->motion, laughing->steps, laughing->step_count, laughing->step_ms, 110, &dx, &dy); CHECK(dx == 0 && dy == -5);
        mkf_motion_offset(0, laughing->steps, laughing->step_count, laughing->step_ms, 110, &dx, &dy); CHECK(dx == 0 && dy == 0);
        CHECK(mkf_tear_frame(0) == mkf_frame_by_name("crying"));
        CHECK(mkf_tear_frame(250) == mkf_frame_by_name("crying_tear1"));
        CHECK(mkf_tear_frame(500) == mkf_frame_by_name("crying_tear2"));
        CHECK(mkf_tear_frame(750) == mkf_frame_by_name("crying_tear3"));
        CHECK(mkf_tear_frame(1000) == mkf_frame_by_name("crying"));
    }

    mkf_blink_t a, b;
    uint32_t now = 100;
    mkf_blink_init(&a, now, 0x181b);
    mkf_blink_init(&b, now, 0x181b);
    CHECK(a.next_ms - now == 2500u);   /* patch SF238: the first blink at 2500 ms */
    for (int step = 0; step < 1000; step++) {
        now = a.next_ms;
        CHECK(mkf_blink_closed(&a, now) == 1 && mkf_blink_closed(&b, now) == 1);
        CHECK(a.until_ms - now == 140u && a.until_ms == b.until_ms && a.next_ms == b.next_ms && a.seed == b.seed);
        const uint32_t end_ms = a.until_ms;
        CHECK(mkf_blink_closed(&a, now + 139u) == 1 && mkf_blink_closed(&b, now + 139u) == 1);
        CHECK(mkf_blink_closed(&a, now + 140u) == 0 && mkf_blink_closed(&b, now + 140u) == 0);
        const uint32_t gap = a.next_ms - end_ms;
        CHECK(gap >= 2600u && gap <= 5199u && a.next_ms - now >= 2740u);   /* 2600 + rand % 2600 after a 140 ms blink */
        CHECK(a.next_ms == b.next_ms && a.seed == b.seed);
    }


    /* Patch SF246: the live Big eyes look of a state, and the recipe that gets it. */
    {
        uint8_t ids[MPP_SHELVES];
        memset(ids, 0, sizeof(ids));
        ids[MPP_SH_EYES] = 17; ids[MPP_SH_MOUTH] = 13;
        CHECK(mkf_live_recipe(ids) == 1);
        ids[MPP_SH_MOUTH] = 12;
        CHECK(mkf_live_recipe(ids) == 0);
        ids[MPP_SH_MOUTH] = 13; ids[MPP_SH_EYES] = 1;
        CHECK(mkf_live_recipe(ids) == 0 && mkf_live_recipe(0) == 0);

        /* Patch FP02: liveness is asked per shelf; only the eyes and the mouth shelves have a live part, and each answers for its own part id alone. */
        memset(ids, 0, sizeof(ids));
        CHECK(mkf_live_shelves(ids) == 0u && mkf_live_shelves(0) == 0u);
        ids[MPP_SH_EYES] = MKF_LIVE_EYES_ID;
        CHECK(mkf_shelf_live(ids, MPP_SH_EYES) == 1 && mkf_shelf_live(ids, MPP_SH_MOUTH) == 0);
        CHECK(mkf_live_shelves(ids) == (1u << MPP_SH_EYES) && mkf_live_recipe(ids) == 0);   /* live eyes with another mouth: the eyes shelf is live, the recipe is not yet */
        ids[MPP_SH_MOUTH] = 5;
        CHECK(mkf_shelf_live(ids, MPP_SH_EYES) == 1 && mkf_shelf_live(ids, MPP_SH_MOUTH) == 0 && mkf_live_recipe(ids) == 0);
        ids[MPP_SH_MOUTH] = MKF_LIVE_MOUTH_ID; ids[MPP_SH_EYES] = 3;
        CHECK(mkf_shelf_live(ids, MPP_SH_MOUTH) == 1 && mkf_shelf_live(ids, MPP_SH_EYES) == 0 && mkf_live_shelves(ids) == (1u << MPP_SH_MOUTH));
        ids[MPP_SH_EYES] = MKF_LIVE_EYES_ID;
        CHECK(mkf_live_shelves(ids) == ((1u << MPP_SH_EYES) | (1u << MPP_SH_MOUTH)) && mkf_live_recipe(ids) == 1);
        ids[MPP_SH_BROWS] = MKF_LIVE_EYES_ID;   /* the same number on a shelf with no live part is not live */
        CHECK(mkf_shelf_live(ids, MPP_SH_BROWS) == 0 && mkf_shelf_live(ids, -1) == 0 && mkf_shelf_live(ids, MPP_SHELVES) == 0 && mkf_live_part_id(MPP_SH_HAT) == 0);
        ids[MPP_SH_BROWS] = 0;

        mkf_look_t lk;
        mkf_state_t st;
        memset(&st, 0, sizeof(st)); st.named_frame = -1;
        mkf_look(&st, 0, &lk);
        CHECK(lk.emotion == MBE_NEUTRAL && lk.lid_mode == MKM_LID_AWAKE && !lk.thinking && !lk.sealed && !lk.snore && lk.tint == MBE_TINT_NONE);
        st.emotion = MBE_ANGRY; mkf_look(&st, 0, &lk);
        CHECK(lk.emotion == MBE_ANGRY && lk.tint == MBE_TINT_RED);   /* angry and sad stay live: a colour, not a picture */
        st.emotion = MBE_SAD; mkf_look(&st, 0, &lk);
        CHECK(lk.emotion == MBE_SAD && lk.tint == MBE_TINT_BLUE);
        st.emotion = MBE_HAPPY; st.speaking = 1; mkf_look(&st, 0, &lk);   /* speaking and listening keep the emotion */
        CHECK(lk.emotion == MBE_HAPPY);
        st.speaking = 0; st.listening = 1; mkf_look(&st, 0, &lk);
        CHECK(lk.emotion == MBE_HAPPY);
        st.listening = 0; st.thinking = 1; mkf_look(&st, 0, &lk);
        CHECK(lk.emotion == MBE_DOUBT && lk.thinking && lk.dots);
        st.speaking = 1; mkf_look(&st, 0, &lk);   /* speaking beats thinking, as in mkf_choose */
        CHECK(lk.emotion == MBE_HAPPY && !lk.thinking && !lk.dots);
        st.speaking = 0; st.thinking = 0;
        st.emotion = MBE_SLEEPY; mkf_look(&st, 0, &lk); CHECK(lk.lid_mode == MKM_LID_SLEEPY);
        st.emotion = MBE_TIRED; mkf_look(&st, 0, &lk); CHECK(lk.lid_mode == MKM_LID_TIRED && lk.yawn);
        st.speaking = 1; mkf_look(&st, 0, &lk); CHECK(!lk.yawn);
        st.speaking = 0;
        st.emotion = MBE_CLOSING; mkf_look(&st, 0, &lk); CHECK(lk.lid_mode == MKM_LID_SHUT && !lk.snore);
        st.emotion = MBE_SLEEPING; mkf_look(&st, 0, &lk); CHECK(lk.lid_mode == MKM_LID_SHUT && lk.snore);
        st.emotion = MBE_LOVE; mkf_look(&st, 0, &lk); CHECK(lk.love);
        st.emotion = MBE_NEUTRAL; st.error = 1; mkf_look(&st, 0, &lk); CHECK(lk.emotion == MBE_NEUTRAL); st.error = 0;
        st.muted = 1; mkf_look(&st, 0, &lk); CHECK(lk.sealed && lk.emotion == MBE_NEUTRAL); st.muted = 0;
        st.vision_off = 1; mkf_look(&st, 0, &lk); CHECK(lk.lowered && lk.lid_mode == MKM_LID_LOWERED); st.vision_off = 0;
        st.quiet = 1; mkf_look(&st, 0, &lk); CHECK(lk.emotion == MBE_SLEEPING && lk.pause_bars); st.quiet = 0;
        mbe_map_t m;
        CHECK(mbe_map_name("laughing", &m) == 1);
        mkf_look(&st, &m, &lk); CHECK(lk.emotion == MBE_HAPPY && lk.grin == 85);
        CHECK(mbe_map_name("winking", &m) == 1);
        mkf_look(&st, &m, &lk); CHECK(lk.wink == 1);
        CHECK(mbe_map_name("silly", &m) == 1);
        mkf_look(&st, &m, &lk); CHECK(lk.wink == 1 && lk.tongue == 1);
        CHECK(mbe_map_name("serene", &m) == 1);
        mkf_look(&st, &m, &lk); CHECK(lk.shut_both == 1);
        st.emotion = MBE_SAD; CHECK(mbe_map_name("speaking", &m) == 1);
        mkf_look(&st, &m, &lk); CHECK(lk.emotion == MBE_SAD);   /* a word that keeps the emotion keeps it */
        CHECK(mbe_map_name("thinking", &m) == 1);
        mkf_look(&st, &m, &lk); CHECK(lk.emotion == MBE_DOUBT && lk.thinking);
    }

    if (failures) { printf("%d failure(s)\n", failures); return 1; }
    printf("kitface core: all passed\n");
    return 0;
}
