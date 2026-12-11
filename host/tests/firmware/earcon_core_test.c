#include <stdio.h>
#include <string.h>
#include "maipai_earcon_core.h"

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d: %s\n", __LINE__, #x); return 1; } } while (0)

/* The owner's gate table: every sound plays by day; at night only these. */
static int night_allowed(int snd, int urgent) {
    switch (snd) {
    case MS_SND_GOODBYE: case MS_SND_SHUTTER: case MS_SND_POPUP: case MS_SND_VIBRATION:
    case MS_SND_EXCLAMATION: case MS_SND_LOW_BATTERY:
        return 1;
    case MS_SND_NEEDS_YOU:
        return urgent;
    default:
        return 0;
    }
}

static int gate_table(void) {
    ms_policy_t p; ms_policy_default(&p);
    for (int s = 0; s < MS_SND_COUNT; s++) {
        CHECK(ms_decide(&p, s, 0, 0, 0) == MS_OK);
        for (int urgent = 0; urgent <= 1; urgent++) {
            ms_reason_t want = night_allowed(s, urgent) ? MS_OK : MS_NIGHT;
            CHECK(ms_decide(&p, s, urgent, 1, 0) == want);
        }
    }
    p.muted = 1;
    for (int s = 0; s < MS_SND_COUNT; s++) CHECK(ms_decide(&p, s, 1, 0, 0) == MS_MUTED);
    p.muted = 0; p.enabled = 0;
    for (int s = 0; s < MS_SND_COUNT; s++) {
        ms_reason_t want = (s == MS_SND_SHUTTER) ? MS_OK : MS_DISABLED;
        CHECK(ms_decide(&p, s, 0, 0, 0) == want);
    }
    CHECK(ms_decide(&p, MS_SND_NEEDS_YOU, 1, 0, 0) == MS_OK);
    return 0;
}

static int charger(void) {
    CHECK(me_power_sound(MS_PWR_NONE) == -1);
    CHECK(me_power_sound(MS_PWR_PLUG) == MS_SND_PLUG_IN);
    CHECK(me_power_sound(MS_PWR_UNPLUG) == MS_SND_UNPLUG);
    CHECK(me_power_sound(MS_PWR_FULL) == MS_SND_CHARGED);
    ms_power_t p; ms_power_init(&p);
    CHECK(ms_power_update(&p, 0, 0) == MS_PWR_NONE);              /* the first poll only learns */
    ms_power_event_t ev = MS_PWR_NONE;
    for (int i = 0; i < MS_PWR_CONFIRM; i++) ev = ms_power_update(&p, 1, 1);
    CHECK(me_power_sound(ev) == MS_SND_PLUG_IN);
    for (int i = 0; i < MS_PWR_CONFIRM; i++) ev = ms_power_update(&p, 1, 0);
    CHECK(me_power_sound(ev) == MS_SND_CHARGED);
    for (int i = 0; i < MS_PWR_CONFIRM; i++) ev = ms_power_update(&p, 0, 0);
    CHECK(me_power_sound(ev) == MS_SND_UNPLUG);
    return 0;
}

static int link_and_setup(void) {
    me_once_t o; memset(&o, 0, sizeof(o));
    CHECK(me_link_cue(&o, MS_LINK_NO_WIFI).snd == -1);
    CHECK(me_link_cue(&o, MS_LINK_CONNECTING).snd == -1);
    CHECK(me_link_cue(&o, MS_LINK_NO_HOST).snd == MS_SND_OFFLINE);
    CHECK(me_link_cue(&o, MS_LINK_NO_HOST).snd == -1);            /* once per outage */
    me_cue_t r = me_link_cue(&o, MS_LINK_REFUSED);
    CHECK(r.snd == MS_SND_NEEDS_YOU && r.urgent == 0);            /* approval wait: day only */
    CHECK(me_link_cue(&o, MS_LINK_REFUSED).snd == -1);
    CHECK(me_link_cue(&o, MS_LINK_UP).snd == -1);
    CHECK(me_link_cue(&o, MS_LINK_NO_HOST).snd == MS_SND_OFFLINE); /* the next outage sounds again */
    me_cue_t s = me_setup_cue(&o, 1);
    CHECK(s.snd == MS_SND_NEEDS_YOU && s.urgent == 1);            /* first setup: also at night */
    CHECK(me_setup_cue(&o, 1).snd == -1);
    CHECK(me_setup_cue(&o, 0).snd == -1);
    CHECK(me_setup_cue(&o, 1).snd == MS_SND_NEEDS_YOU);           /* leaving the state re-arms it */
    return 0;
}

int main(void) {
    if (gate_table() || charger() || link_and_setup()) return 1;
    puts("earcon_core_test ok");
    return 0;
}
