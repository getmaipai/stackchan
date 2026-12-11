/* Host test for the four top-row icons (patches HS01, HS02): cc -std=c99 -Wall -Wextra -Werror -I<dir with the headers> hearspeak_core_test.c */
#include <stdio.h>
#include <string.h>
#include "maipai_banner_core.h"
#include "maipai_hearspeak_core.h"

static int failures;
#define CHECK(cond)                                                      \
    do {                                                                 \
        if (!(cond)) {                                                   \
            printf("FAIL line %d: %s\n", __LINE__, #cond);               \
            failures++;                                                  \
        }                                                                \
    } while (0)

static mhs_in_t calm(void)
{
    mhs_in_t in;
    memset(&in, 0, sizeof in);
    in.volume = 60;
    return in;
}

int main(void)
{
    /* the two icons are strip glyphs of the banner, after Wi-Fi, and fit the strip with every other glyph on */
    CHECK(MB_FLAG_HEAR == MB_FLAG_WIFI + 1 && MB_FLAG_SPEAK == MB_FLAG_HEAR + 1 && MB_FLAG_BRAIN == MB_FLAG_SPEAK + 1 && MB_FLAG_COUNT == MB_FLAG_BRAIN + 1);
    CHECK(MB_FLAG_COUNT <= 32);
    CHECK(mb_strip_w((1u << MB_FLAG_COUNT) - 1u) < MB_ROW_W);
    CHECK(!(MB_FLAG_ALWAYS_ON & ((1u << MB_FLAG_HEAR) | (1u << MB_FLAG_SPEAK)))); /* they are not privacy cues: the banner's own rule leaves them alone */

    /* the six states */
    mhs_in_t in = calm();
    CHECK(mhs_hear(&in) == MHS_IDLE && mhs_speak(&in) == MHS_IDLE);
    in.listening = 1;
    CHECK(mhs_hear(&in) == MHS_ACTIVE && mhs_speak(&in) == MHS_IDLE);
    in = calm();
    in.speaking = 1;
    CHECK(mhs_speak(&in) == MHS_ACTIVE && mhs_hear(&in) == MHS_IDLE);

    /* not able to hear: mute, full quiet, moving, the engine down, the link down; each alone */
    for (int why = 0; why < 5; why++) {
        in = calm();
        in.listening = 1; /* even a stale listening flag cannot make a deaf robot look like it hears */
        if (why == 0) in.muted = 1;
        if (why == 1) in.quiet = 1;
        if (why == 2) in.moving = 1;
        if (why == 3) in.health = MHS_STT_DOWN;
        if (why == 4) in.link_down = 1;
        CHECK(mhs_hear(&in) == MHS_OFF);
        CHECK(mhs_speak(&in) == (why == 1 ? MHS_OFF : MHS_IDLE)); /* only full quiet takes the voice too */
    }

    /* not able to speak: full quiet, volume zero, the engine down; mute alone does not (it is the microphone) */
    in = calm();
    in.speaking = 1;
    in.muted = 1;
    CHECK(mhs_speak(&in) == MHS_ACTIVE && mhs_hear(&in) == MHS_OFF);
    in = calm();
    in.volume = 0;
    CHECK(mhs_speak(&in) == MHS_OFF && mhs_hear(&in) == MHS_IDLE);
    in.volume = -1; /* unknown volume counts as on */
    CHECK(mhs_speak(&in) == MHS_IDLE);
    in = calm();
    in.health = MHS_TTS_DOWN;
    in.speaking = 1;
    CHECK(mhs_speak(&in) == MHS_OFF && mhs_hear(&in) == MHS_IDLE);
    in = calm();
    in.health = MHS_STT_DOWN | MHS_TTS_DOWN;
    CHECK(mhs_hear(&in) == MHS_OFF && mhs_speak(&in) == MHS_OFF);

    /* the host report: held for MHS_HEALTH_HOLD_MS, then the unit assumes the engines work again; a clock that wraps changes nothing */
    const uint32_t t0 = 5000u;
    const uint32_t until = mhs_health_until(t0);
    CHECK(until == t0 + MHS_HEALTH_HOLD_MS);
    CHECK(mhs_health_bits(MHS_STT_DOWN, until, t0 + 1) == MHS_STT_DOWN);
    CHECK(mhs_health_bits(MHS_STT_DOWN | MHS_TTS_DOWN, until, until - 1) == (MHS_STT_DOWN | MHS_TTS_DOWN));
    CHECK(mhs_health_bits(MHS_STT_DOWN, until, until) == 0 && mhs_health_bits(MHS_STT_DOWN, until, until + 99999u) == 0);
    CHECK(mhs_health_bits(0, until, t0) == 0 && mhs_health_bits(MHS_TTS_DOWN, 0u, t0) == 0); /* no report: nothing is down */
    CHECK(mhs_health_bits(0xFF, until, t0) == (MHS_STT_DOWN | MHS_TTS_DOWN));                  /* stray bits are ignored */
    const uint32_t late = 0xFFFFFF00u;
    CHECK(mhs_health_bits(MHS_STT_DOWN, mhs_health_until(late), late + 100u) == MHS_STT_DOWN);
    CHECK(mhs_health_until(0xFFFFFFFFu - MHS_HEALTH_HOLD_MS) != 0u);

    /* the waves go 0, 1, 2 and round again, one step each */
    CHECK(mhs_wave_phase(0) == 0 && mhs_wave_phase(MHS_WAVE_STEP_MS) == 1 && mhs_wave_phase(2 * MHS_WAVE_STEP_MS) == 2 && mhs_wave_phase(3 * MHS_WAVE_STEP_MS) == 0);


    /* patch HS02: camera and face. Off when vision is off or full quiet is on; active while really used or seen; idle otherwise */
    in = calm();
    CHECK(mhs_camera(&in) == MHS_IDLE && mhs_face(&in) == MHS_IDLE);
    in.camera_use = 1;
    CHECK(mhs_camera(&in) == MHS_ACTIVE && mhs_face(&in) == MHS_IDLE); /* a photo does not make a face appear */
    in = calm();
    in.face_recent = 1;
    CHECK(mhs_face(&in) == MHS_ACTIVE && mhs_camera(&in) == MHS_IDLE); /* a face scan is NOT camera use: the camera stays gray */
    for (int why = 0; why < 2; why++) {
        in = calm();
        in.camera_use = 1;
        in.face_recent = 1;
        if (why == 0) in.vision_off = 1;
        if (why == 1) in.quiet = 1;
        CHECK(mhs_camera(&in) == MHS_OFF && mhs_face(&in) == MHS_OFF);
    }
    in = calm();
    in.muted = 1;
    in.camera_use = 1;
    CHECK(mhs_camera(&in) == MHS_ACTIVE); /* mute is the microphone only */

    /* the hold: a stamp is "recent" for the hold, 0 is never, and the clock may wrap */
    CHECK(!mhs_recent(0u, 1000u, MHS_FACE_HOLD_MS));
    CHECK(mhs_recent(5001u, 5001u, MHS_FACE_HOLD_MS) && mhs_recent(5001u, 5001u + MHS_FACE_HOLD_MS - 1u, MHS_FACE_HOLD_MS));
    CHECK(!mhs_recent(5001u, 5001u + MHS_FACE_HOLD_MS, MHS_FACE_HOLD_MS));
    CHECK(MHS_FACE_HOLD_MS >= 1000u && MHS_CAM_HOLD_MS >= 1000u); /* about a second: a flash is seen and a missed frame does not flicker */
    CHECK(mhs_recent(0xFFFFFFF1u, 0xFFFFFFF1u + 500u, MHS_CAM_HOLD_MS));

    /* the palette: white at half opacity for every idle icon, one dim gray for every off icon, a color per active icon at full opacity, and no red anywhere */
    for (int icon = 0; icon < 4; icon++) {
        CHECK(mhs_color(icon, MHS_IDLE) == 0xFFFFFFu && MHS_COLOR_IDLE == 0xFFFFFFu);
        CHECK(mhs_opa(MHS_IDLE) == MHS_IDLE_OPA && MHS_IDLE_OPA >= 64 && MHS_IDLE_OPA <= 77 && mhs_opa(MHS_ACTIVE) == 255 && mhs_opa(MHS_OFF) == 255);
        CHECK(mhs_color(icon, MHS_OFF) == MHS_COLOR_OFF);
        CHECK(mhs_color(icon, MHS_ACTIVE) != MHS_COLOR_IDLE && mhs_color(icon, MHS_ACTIVE) != MHS_COLOR_OFF);
        for (int st = 0; st < MHS_STATES; st++) {
            const uint32_t c = mhs_color(icon, st);
            const unsigned r = (c >> 16) & 255u, g = (c >> 8) & 255u, b = c & 255u;
            CHECK(!(r > 150u && g < 120u && b < 120u)); /* red is kept for security alerts */
        }
    }
    CHECK(mhs_color(MHS_ICON_HEAR, MHS_ACTIVE) == 0x00FF1Au && mhs_color(MHS_ICON_SPEAK, MHS_ACTIVE) == 0x00E6FFu);
    CHECK(mhs_color(MHS_ICON_FACE, MHS_ACTIVE) == 0xFFD600u && mhs_color(MHS_ICON_CAMERA, MHS_ACTIVE) == 0xFF408Cu);


    /* patch HS02: the connection dot. Raw state from the link look and the engine report */
    CHECK(mhs_dot_raw(MHS_LINK_UP, 0) == MHS_DOT_GREEN);
    CHECK(mhs_dot_raw(MHS_LINK_OFFLINE, 0) == MHS_DOT_RED && mhs_dot_raw(MHS_LINK_OFFLINE, MHS_STT_DOWN) == MHS_DOT_RED);
    CHECK(mhs_dot_raw(MHS_LINK_CONNECTING, 0) == MHS_DOT_ORANGE && mhs_dot_raw(MHS_LINK_WAITING, 0) == MHS_DOT_ORANGE);
    CHECK(mhs_dot_raw(MHS_LINK_UP, MHS_STT_DOWN) == MHS_DOT_ORANGE && mhs_dot_raw(MHS_LINK_UP, MHS_TTS_DOWN) == MHS_DOT_ORANGE);
    /* hysteresis: worse after 3 s, better after 5 s, a flapping input changes nothing */
    mhs_dot_t d;
    memset(&d, 0, sizeof d);
    uint32_t t = 100000u;
    CHECK(mhs_dot_step(&d, MHS_DOT_GREEN, t) == MHS_DOT_GREEN);
    CHECK(mhs_dot_step(&d, MHS_DOT_ORANGE, t + 10) == MHS_DOT_GREEN);
    CHECK(mhs_dot_step(&d, MHS_DOT_ORANGE, t + 10 + MHS_DOT_BAD_MS - 1) == MHS_DOT_GREEN);
    CHECK(mhs_dot_step(&d, MHS_DOT_ORANGE, t + 10 + MHS_DOT_BAD_MS) == MHS_DOT_ORANGE);
    t += 20000u;
    CHECK(mhs_dot_step(&d, MHS_DOT_RED, t) == MHS_DOT_ORANGE);
    CHECK(mhs_dot_step(&d, MHS_DOT_RED, t + MHS_DOT_BAD_MS) == MHS_DOT_RED);
    t += 20000u;
    CHECK(mhs_dot_step(&d, MHS_DOT_GREEN, t) == MHS_DOT_RED);
    CHECK(mhs_dot_step(&d, MHS_DOT_GREEN, t + MHS_DOT_GOOD_MS - 1) == MHS_DOT_RED); /* 5 s of health before it goes back to green */
    CHECK(mhs_dot_step(&d, MHS_DOT_GREEN, t + MHS_DOT_GOOD_MS) == MHS_DOT_GREEN);
    t += 20000u;
    for (int i = 0; i < 20; i++) CHECK(mhs_dot_step(&d, i % 2 ? MHS_DOT_ORANGE : MHS_DOT_GREEN, t + (uint32_t)i * 1000u) == MHS_DOT_GREEN); /* a flap shows nothing */
    /* colors: green half opacity, trouble full; red only for down */
    CHECK(mhs_dot_opa(MHS_DOT_GREEN) == MHS_DOT_OK_OPA && MHS_DOT_OK_OPA >= 140 && MHS_DOT_OK_OPA <= 154 && MHS_DOT_OK_OPA > MHS_IDLE_OPA && mhs_dot_opa(MHS_DOT_ORANGE) == 255 && mhs_dot_opa(MHS_DOT_RED) == 255);
    CHECK(mhs_dot_color(MHS_DOT_GREEN) == 0x00FF1Au && mhs_dot_color(MHS_DOT_ORANGE) == 0xFF7300u && mhs_dot_color(MHS_DOT_RED) == 0xFF4D4Du);


    /* patch HS02: the upper-left corner shows the Wi-Fi icon while Wi-Fi is gone: connecting for 10 s, then disconnected; the dot when it is up */
    mhs_net_t nw;
    memset(&nw, 0, sizeof nw);
    CHECK(mhs_net_step(&nw, 1, 1000u) == MHS_NET_DOT);
    CHECK(mhs_net_step(&nw, 0, 2000u) == MHS_NET_CONNECTING); /* the drop shows the connecting icon at once */
    CHECK(mhs_net_step(&nw, 0, 2000u + MHS_NET_GIVEUP_MS - 1u) == MHS_NET_CONNECTING);
    CHECK(mhs_net_step(&nw, 0, 2000u + MHS_NET_GIVEUP_MS) == MHS_NET_DOWN);
    CHECK(mhs_net_step(&nw, 1, 40000u) == MHS_NET_DOT);        /* back: the dot returns, and its own hysteresis follows */
    CHECK(mhs_net_step(&nw, 0, 41000u) == MHS_NET_CONNECTING); /* a new drop starts a new 10 s */
    CHECK(mhs_net_bars(0) == 1 && mhs_net_bars(220u) == 2 && mhs_net_bars(440u) == 3 && mhs_net_bars(660u) == 1);

    /* patch HS02: the ring is on when the host address is in 100.64.0.0/10 or a .ts.net name */
    CHECK(mhs_url_is_tailnet("ws://100.64.0.1:8765/ws") && mhs_url_is_tailnet("100.127.255.254") && mhs_url_is_tailnet("wss://100.100.100.100/x"));
    CHECK(!mhs_url_is_tailnet("ws://100.63.255.255:8765") && !mhs_url_is_tailnet("ws://100.128.0.1:8765") && !mhs_url_is_tailnet("ws://100.200.1.1"));
    CHECK(!mhs_url_is_tailnet("ws://192.0.2.10:8765/ws") && !mhs_url_is_tailnet("ws://10.0.0.5") && !mhs_url_is_tailnet("ws://example.com:8765"));
    CHECK(mhs_url_is_tailnet("wss://home-hub.tail1234.ts.net:8765/ws") && !mhs_url_is_tailnet("wss://ts.net.example.com/ws"));
    CHECK(!mhs_url_is_tailnet("ws://100.64.0:8765") && !mhs_url_is_tailnet("ws://100.64.0.1.5") && !mhs_url_is_tailnet("ws://1000.64.0.1") && !mhs_url_is_tailnet("") && !mhs_url_is_tailnet(0));
    CHECK(!mhs_url_is_tailnet("ws://192.0.2.10/100.64.0.1") && !mhs_url_is_tailnet("ws://192.0.2.10:8765/?h=100.64.0.1")); /* only the host counts */


    /* patch HS02: events set the icons at once; no polling interval is needed. The events alone (no device state read) drive the answer. */
    {
        mhs_ev_t ev;
        memset(&ev, 0, sizeof ev);
        uint32_t now = 400000u;
        mhs_in_t x = calm(); /* the device state has not caught up: not listening, not speaking */
        mhs_ev_merge(&ev, &x, now);
        CHECK(mhs_hear(&x) == MHS_IDLE && mhs_speak(&x) == MHS_IDLE);
        mhs_ev_apply(&ev, MHS_EV_WAKE, now); /* the wake word: listening in the same instant (no tick, no poll) */
        x = calm();
        mhs_ev_merge(&ev, &x, now);
        CHECK(mhs_hear(&x) == MHS_ACTIVE);
        x = calm();
        mhs_ev_merge(&ev, &x, now + 2999u); /* still pending until the device state confirms it */
        CHECK(mhs_hear(&x) == MHS_ACTIVE);
        x = calm();
        mhs_ev_merge(&ev, &x, now + MHS_WAKE_HOLD_MS); /* a wake that never reached Listening lets go by itself: nothing stays stuck */
        CHECK(mhs_hear(&x) == MHS_IDLE);
        mhs_ev_apply(&ev, MHS_EV_WAKE, now);
        mhs_ev_apply(&ev, MHS_EV_LISTEN_END, now + 500u); /* the turn ends: back to idle at once */
        x = calm();
        mhs_ev_merge(&ev, &x, now + 501u);
        CHECK(mhs_hear(&x) == MHS_IDLE);
        mhs_ev_apply(&ev, MHS_EV_SPEAK_START, now + 600u); /* playback starts: the speaker is active at once */
        x = calm();
        mhs_ev_merge(&ev, &x, now + 601u);
        CHECK(mhs_speak(&x) == MHS_ACTIVE && mhs_hear(&x) == MHS_IDLE);
        mhs_ev_apply(&ev, MHS_EV_SPEAK_END, now + 700u);
        x = calm();
        mhs_ev_merge(&ev, &x, now + 701u);
        CHECK(mhs_speak(&x) == MHS_IDLE);
        mhs_ev_apply(&ev, MHS_EV_SPEAK_START, now);
        x = calm();
        mhs_ev_merge(&ev, &x, now + MHS_SPEAK_SAFETY_MS); /* a lost end event cannot leave the speaker lit for ever */
        CHECK(mhs_speak(&x) == MHS_IDLE);
        /* an event never beats a hard "cannot": a muted unit that hears a wake hit still shows "cannot hear" */
        mhs_ev_apply(&ev, MHS_EV_WAKE, now);
        x = calm();
        x.muted = 1;
        mhs_ev_merge(&ev, &x, now);
        CHECK(mhs_hear(&x) == MHS_OFF);
        /* the device state alone still works (the slow fallback) */
        memset(&ev, 0, sizeof ev);
        x = calm();
        x.listening = 1;
        mhs_ev_merge(&ev, &x, now);
        CHECK(mhs_hear(&x) == MHS_ACTIVE);
        /* the clock may wrap */
        mhs_ev_apply(&ev, MHS_EV_WAKE, 0xFFFFFFF0u);
        x = calm();
        mhs_ev_merge(&ev, &x, 0xFFFFFFF0u + 1000u);
        CHECK(mhs_hear(&x) == MHS_ACTIVE);
        /* the face and camera icons are stamped by their events and hold about a second */
        CHECK(mhs_recent(now | 1u, now + 1u, MHS_FACE_HOLD_MS) && !mhs_recent(now | 1u, now + MHS_FACE_HOLD_MS + 1u, MHS_FACE_HOLD_MS));
    }

    /* patch HS03: the shutter flash is one 150 ms brighten of the lens ring, stamped by the photo event */
    CHECK(MHS_FLASH_MS == 150u && MHS_FLASH_MS < MHS_CAM_HOLD_MS);
    CHECK(mhs_recent(90001u, 90001u + 149u, MHS_FLASH_MS) && !mhs_recent(90001u, 90001u + 150u, MHS_FLASH_MS) && !mhs_recent(0u, 90001u, MHS_FLASH_MS));
    {   /* each camera state: idle, active (a photo then holds 1.2 s), off */
        mhs_in_t c = calm();
        CHECK(mhs_camera(&c) == MHS_IDLE);
        c.camera_use = mhs_recent(5001u, 5001u + 1000u, MHS_CAM_HOLD_MS);
        CHECK(mhs_camera(&c) == MHS_ACTIVE);
        c.camera_use = mhs_recent(5001u, 5001u + MHS_CAM_HOLD_MS, MHS_CAM_HOLD_MS);
        CHECK(mhs_camera(&c) == MHS_IDLE);
        c.vision_off = 1;
        c.camera_use = 1;
        CHECK(mhs_camera(&c) == MHS_OFF);
    }

    /* patch HS05: the brain icon follows the host's report; a stale report is idle; the unit's own link down crosses it out */
    {
        mhs_in_t b = calm();
        CHECK(mhs_brain(&b) == MHS_IDLE);
        b.brain = MHS_BRAIN_THINKING;
        CHECK(mhs_brain(&b) == MHS_ACTIVE);
        b.brain = MHS_BRAIN_DATA;
        CHECK(mhs_brain(&b) == MHS_ACTIVE);
        b.brain = MHS_BRAIN_DOWN;
        CHECK(mhs_brain(&b) == MHS_OFF);
        b = calm();
        b.link_down = 1;
        CHECK(mhs_brain(&b) == MHS_OFF);
        const uint32_t until = mhs_ev_until(70000u, MHS_BRAIN_HOLD_MS);
        CHECK(mhs_brain_live(MHS_BRAIN_THINKING, until, 70001u) == MHS_BRAIN_THINKING);
        CHECK(mhs_brain_live(MHS_BRAIN_THINKING, until, until) == MHS_BRAIN_IDLE); /* the host went away: idle, nothing stuck */
        CHECK(mhs_brain_live(MHS_BRAIN_DATA, 0u, 70001u) == MHS_BRAIN_IDLE && mhs_brain_live(9, until, 70001u) == MHS_BRAIN_IDLE);
        CHECK(mhs_brain_color(MHS_BRAIN_THINKING) == 0xFFFFE6u && mhs_brain_color(MHS_BRAIN_DATA) == 0x7300FFu);
        CHECK(strcmp(mhs_brain_name(MHS_BRAIN_DATA), "data") == 0 && strcmp(mhs_brain_name(MHS_BRAIN_DOWN), "down") == 0 && strcmp(mhs_brain_name(MHS_BRAIN_IDLE), "idle") == 0);
    }

    /* patch HS07: only a photo and a view (while a remote viewer watches) are camera use; a frame taken to look for a face never is */
    CHECK(mhs_cue_wanted(MHS_PURPOSE_DETECT, 0) == 0 && mhs_cue_wanted(MHS_PURPOSE_DETECT, 1) == 0); /* detect: silent even with a remote session on */
    CHECK(mhs_cue_wanted(MHS_PURPOSE_PHOTO, 0) == 1 && mhs_cue_wanted(MHS_PURPOSE_PHOTO, 1) == 1);
    CHECK(mhs_cue_wanted(MHS_PURPOSE_VIEW, 1) == 1 && mhs_cue_wanted(MHS_PURPOSE_VIEW, 0) == 0);    /* the avatar stream is a view only while someone watches */
    CHECK(mhs_cue_wanted(7, 1) == 0 && mhs_cue_wanted(-1, 1) == 0);                                  /* an unknown purpose is silent */
    {   /* and a face seen lights the face icon, never the camera icon */
        mhs_in_t f = calm();
        f.face_recent = 1;
        CHECK(mhs_face(&f) == MHS_ACTIVE && mhs_camera(&f) == MHS_IDLE);
    }

    /* patch HS10: the ink follows the face background */
    {
        int o;
        uint32_t c;
        /* a black face keeps the white idle icon at 28 percent, the colors and the dot exactly as they are */
        c = mhs_ink(MHS_COLOR_IDLE, MHS_IDLE_OPA, 0x000000u, &o);
        CHECK(c == MHS_COLOR_IDLE && o == MHS_IDLE_OPA);
        c = mhs_ink(0x00FF1Au, 255, 0x000000u, &o);
        CHECK(c == 0x00FF1Au && o == 255);
        c = mhs_ink(mhs_dot_color(MHS_DOT_GREEN), MHS_DOT_OK_OPA, 0x000000u, &o);
        CHECK(c == mhs_dot_color(MHS_DOT_GREEN) && o == MHS_DOT_OK_OPA);
        /* on grey, yellow and white the idle icon and the dot all reach a contrast of 3 */
        const uint32_t bgs[] = {0x808080u, 0xA0A0A0u, 0xFFD600u, 0xFFFFFFu, 0xE0E0E0u, 0x40C0FFu};
        for (unsigned i = 0; i < sizeof bgs / sizeof bgs[0]; i++) {
            c = mhs_ink(MHS_COLOR_IDLE, MHS_IDLE_OPA, bgs[i], &o);
            CHECK(mhs_ratio_ok(mhs_blend(c, bgs[i], o), bgs[i], 30));
            CHECK(o > MHS_IDLE_OPA);  /* the dimming is reduced */
            c = mhs_ink(mhs_dot_color(MHS_DOT_GREEN), MHS_DOT_OK_OPA, bgs[i], &o);
            CHECK(mhs_ratio_ok(mhs_blend(c, bgs[i], o), bgs[i], 30));
            for (int icon = 0; icon < 4; icon++) {
                c = mhs_ink(mhs_color(icon, MHS_ACTIVE), 255, bgs[i], &o);
                CHECK(mhs_ratio_ok(mhs_blend(c, bgs[i], o), bgs[i], 30));
            }
            c = mhs_ink(MHS_COLOR_CROSS, 255, bgs[i], &o);
            CHECK(mhs_ratio_ok(mhs_blend(c, bgs[i], o), bgs[i], 30));
        }
        /* white on white turns dark; a color that already shows is left alone */
        c = mhs_ink(MHS_COLOR_IDLE, 255, 0xFFFFFFu, &o);
        CHECK(mhs_lum(c) < 17000u);
        c = mhs_ink(0xFF408Cu, 255, 0xFFFFFFu, &o);
        CHECK(c == 0xFF408Cu && o == 255);
        /* idle (dark gray ink on yellow) stays distinct from active (its color) in more than opacity */
        CHECK(mhs_ink(MHS_COLOR_IDLE, MHS_IDLE_OPA, 0xFFD600u, &o) != mhs_ink(0x00E6FFu, 255, 0xFFD600u, &o));
    }

    /* the names */
    CHECK(strcmp(mhs_state_name(MHS_IDLE), "idle") == 0 && strcmp(mhs_state_name(MHS_ACTIVE), "active") == 0 && strcmp(mhs_state_name(MHS_OFF), "off") == 0);

    if (failures == 0) printf("hearspeak core: all passed\n");
    return failures == 0 ? 0 : 1;
}
