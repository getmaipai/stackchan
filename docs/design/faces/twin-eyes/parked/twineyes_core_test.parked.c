/* Host test for the tall eyes core (patch SF249): the proportions (taller than wide, never round), no mouth, the face area (clear of the status row), the state table,
 * the clean eyes rule (nothing inside an eye except the heart and spiral effects), the Board's spring, blink and voice numbers.
 * cc -std=gnu99 -Wall -Wextra -Werror -I<dir with maipai_twineyes_core.h and maipai_bigeye_core.h> twineyes_core_test.c -lm */
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "maipai_twineyes_core.h"

/* the tests of exact shape lists run with the glow off; the glow has its own tests below */
static inline void test_init(twe_t* e, uint32_t seed) { twe_init(e, seed); e->glow = 0.0f; }
#define twe_init test_init

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

/* The screen box of a shape list moved by (cx + ox, cy + oy); false when nothing is lit. */
static int box_of(const mbe_shape_t* sh, int n, int cx, int cy, float b[4])
{
    if (!mbe_lit_bbox(sh, n, b)) return 0;
    b[0] += (float)cx; b[2] += (float)cx; b[1] += (float)cy; b[3] += (float)cy;
    return 1;
}

static void settle(twe_t* e, int state, float seconds)
{
    twe_set_state(e, state);
    for (float t = 0; t < seconds; t += 0.02f) twe_step(e, 0.02f, 0, -1.0f, 0);
}

int main(void)
{
    /* the constants: tall (aspect at least 1.5), soft (a radius well below a circle's), two eyes with a gap, inside the screen */
    CHECK((float)TWE_EH / (float)TWE_EW >= 1.5f);
    CHECK(TWE_RADIUS_PCT < 100 && TWE_RADIUS_PCT >= 40);
    CHECK(TWE_SEP > TWE_EW);
    CHECK(TWE_SEP - TWE_EW >= 60);              /* the gap between the eyes: at least the old Big eyes gap (61 px on the unit, 74 on the Board) */
    CHECK(TWE_HAS_MOUTH == 0);
    CHECK(TWE_TOP >= 22);                       /* the status row is 20 px */
    CHECK(TWE_CX - TWE_SEP / 2 - TWE_EW / 2 >= 0 && TWE_CX + TWE_SEP / 2 + TWE_EW / 2 <= 320);
    CHECK(TWE_EW >= 76 && TWE_EW <= 112 && TWE_EH >= 130 && TWE_EH <= 190);
    CHECK(TWE_CX - TWE_SEP / 2 - TWE_EW / 2 >= TWE_EDGE + 8);   /* room for a look to the side */

    /* the Board's numbers */
    CHECK(TWE_SPRING_K == 420.0f && fabsf(TWE_SPRING_ZETA - 0.62f) < 1e-6f);
    CHECK(TWE_BLINK_GAP_MIN == 2.5f && TWE_BLINK_GAP_MAX == 6.0f);
    CHECK(fabsf(TWE_BLINK_CLOSE + TWE_BLINK_OPEN - 0.14f) < 1e-6f);
    CHECK(fabsf(TWE_BLINK_DOUBLE - 0.15f) < 1e-6f);
    CHECK(fabsf(TWE_BLINK_SQUASH - 0.04f) < 1e-6f);
    CHECK(TWE_BREATH_S == 4.0f && TWE_BREATH_SLEEP_S == 5.0f);
    CHECK(fabsf(TWE_VOICE_PULSE - 0.14f) < 1e-6f);

    /* the resting eye: a tall rounded box, no round shape, no other shape, in both eyes */
    twe_t e;
    twe_init(&e, 7u);
    twe_snap(&e);
    for (int side = -1; side <= 1; side += 2) {
        mbe_shape_t sh[TWE_MAX_SHAPES];
        int ox, oy;
        const int n = twe_eye_shapes(&e, side, sh, TWE_MAX_SHAPES, &ox, &oy);
        CHECK(n == 1);
        CHECK(sh[0].kind == MBE_SH_RRECT);
        CHECK(sh[0].v[3] / sh[0].v[2] >= 1.5f);                       /* taller than wide: aspect at least 1.5 */
        CHECK(sh[0].v[4] < sh[0].v[2] * 0.5f);                        /* the corner radius is below half the width: not a stadium, not a circle */
        float b[4];
        CHECK(box_of(sh, n, twe_eye_cx(side), TWE_CY + oy, b));
        CHECK(b[1] >= (float)TWE_TOP && b[3] <= (float)TWE_BOTTOM);     /* clear of the status row, inside the screen */
        CHECK(b[3] - b[1] >= 125.0f);                                  /* it fills the face area */
    }

    /* every state: lit shapes inside the face area, the two eyes never touch, nothing round inside an eye (no pupil, iris or glint), no mouth shapes */
    for (int st = 0; st < TWE_STATE_COUNT; st++) {
        twe_init(&e, 11u + (uint32_t)st);
        settle(&e, st, 3.0f);
        float lo[2] = {0, 0}, hi[2] = {0, 0};
        for (int k = 0; k < 40; k++) {   /* a second of motion (breathing, drift, the spring's overshoot) */
            twe_step(&e, 0.025f, st == TWE_SPEAKING, -1.0f, 0);
            for (int i = 0; i < 2; i++) {
                const int side = i == 0 ? -1 : 1;
                mbe_shape_t sh[TWE_MAX_SHAPES];
                int ox, oy;
                const int n = twe_eye_shapes(&e, side, sh, TWE_MAX_SHAPES, &ox, &oy);
                float b[4];
                if (!box_of(sh, n, twe_eye_cx(side) + ox, TWE_CY + oy, b)) { b[0] = b[1] = b[2] = b[3] = 0; continue; }
                CHECK(b[1] >= (float)TWE_TOP - 0.5f && b[3] <= (float)TWE_BOTTOM + 0.5f);
                CHECK(b[0] >= (float)TWE_EDGE - 0.5f && b[2] <= (float)(320 - TWE_EDGE) + 0.5f);   /* inside the screen from side to side */
                for (int s = 0; s < n; s++) {
                    CHECK(sh[s].kind != MBE_SH_RING && sh[s].kind != MBE_SH_CIRCLE);   /* no pupil, no glint, no ring */
                    if (sh[s].kind == MBE_SH_HEART) CHECK(st == TWE_LOVE || e.P[TWE_K_HEART] > 0.0f);
                }
                lo[i] = b[0]; hi[i] = b[2];
            }
            mbe_shape_t pr[TWE_MAX_SHAPES];
            const int np = twe_prop_shapes(&e, pr, TWE_MAX_SHAPES);
            float pb[4];
            if (np > 0 && mbe_lit_bbox(pr, np, pb)) {
                CHECK(pb[1] + (float)TWE_CY >= 22.0f);   /* a mark never covers the 20 px status row */
                CHECK(pb[3] + (float)TWE_CY <= 240.0f + 4.0f);
            }
        }
        CHECK(lo[1] > hi[0]);   /* the right eye starts right of the left eye's right edge: they do not overlap */
    }

    /* the state table: the Board's looks */
    twe_init(&e, 3u); settle(&e, TWE_ANGRY, 2.0f);
    CHECK(e.P[TWE_K_SLANT] > 0.8f && e.P[TWE_K_LID] > 0.28f);          /* inner corners down */
    twe_init(&e, 3u); settle(&e, TWE_SAD, 2.0f);
    CHECK(e.P[TWE_K_SLANT] < -0.5f && e.P[TWE_K_SH] < 1.0f);           /* outer corners down, the eye a little smaller */
    twe_init(&e, 3u); settle(&e, TWE_SURPRISED, 2.0f);
    CHECK(e.P[TWE_K_SH] > 1.1f && e.P[TWE_K_SW] > 1.05f);
    twe_init(&e, 3u); settle(&e, TWE_SLEEPING, 2.0f);
    CHECK(e.P[TWE_K_CLOSED] > 0.95f && e.P[TWE_K_DIM] < 0.65f);
    twe_init(&e, 3u); settle(&e, TWE_LOVE, 2.0f);
    CHECK(e.P[TWE_K_HEART] > 0.95f);
    twe_init(&e, 3u); settle(&e, TWE_DIZZY, 2.0f);
    CHECK(e.P[TWE_K_SPIRAL] > 0.95f);
    twe_init(&e, 3u); settle(&e, TWE_HAPPY, 2.0f);
    {
        mbe_shape_t sh[TWE_MAX_SHAPES];
        int ox, oy;
        const int n = twe_eye_shapes(&e, -1, sh, TWE_MAX_SHAPES, &ox, &oy);
        int sil = 0, lines = 0;
        for (int s = 0; s < n; s++) { sil += sh[s].kind == MBE_SH_SIL; lines += sh[s].kind == MBE_SH_LINE; }
        CHECK(sil == 1 && lines == 0);   /* the happy eye is one solid dome silhouette */
    }
    /* doubt: the right eye smaller and higher */
    twe_init(&e, 3u); settle(&e, TWE_DOUBT, 2.0f);
    CHECK(e.P[TWE_K_RSC] < 0.7f && e.P[TWE_K_RLIFT] < -8.0f);

    /* the spring: about 8 percent overshoot, settled in about 350 ms */
    {
        twe_init(&e, 5u);
        twe_set_state(&e, TWE_SURPRISED);
        float peak = 0, at350 = 0;
        const float goal = e.T[TWE_K_SH], from = e.P[TWE_K_SH];
        for (int k = 1; k <= 100; k++) {
            twe_step(&e, 0.01f, 0, -1.0f, 0);
            if (e.P[TWE_K_SH] > peak) peak = e.P[TWE_K_SH];
            if (k == 60) at350 = e.P[TWE_K_SH];
        }
        const float over = (peak - goal) / (goal - from);
        CHECK(over > 0.03f && over < 0.14f);
        CHECK(fabsf(at350 - goal) < 0.25f * (goal - from));
    }

    /* the blink: a scheduled blink closes to the 3 percent floor and squashes the width; the gap is 2.5 to 6 s; blinks happen (about 10 to 24 a minute) */
    {
        twe_init(&e, 9u);
        float maxb = 0; unsigned blinks = 0; int last = 0;
        for (int k = 0; k < 3000; k++) {   /* 60 s at 20 ms */
            twe_step(&e, 0.02f, 0, -1.0f, 0);
            if (e.blink > maxb) maxb = e.blink;
            if (e.bstart >= 0.0f && !last) blinks++;
            last = e.bstart >= 0.0f;
        }
        CHECK(maxb > 0.6f);
        CHECK(e.blinks >= 8 && e.blinks <= 30);
        CHECK(blinks >= 6);
        mbe_shape_t sh[TWE_MAX_SHAPES];
        int ox, oy;
        e.blink = 1.0f; e.blink_r = 1.0f;
        const int n = twe_eye_shapes(&e, -1, sh, TWE_MAX_SHAPES, &ox, &oy);
        CHECK(n >= 1 && sh[0].kind == MBE_SH_RRECT);
        CHECK(sh[0].v[3] >= 0.26f * (float)TWE_EH && sh[0].v[3] <= 0.34f * (float)TWE_EH);   /* the bottom of a blink: the same eye squashed to about 30 percent, a pill and not a line */
        CHECK(sh[0].v[3] >= 3.0f * TWE_MIN_H);
        CHECK(sh[0].v[2] > (float)TWE_EW * 1.03f);   /* squash: wider while shut */
    }

    /* speaking: the eyes pulse with the voice (no mouth): taller by up to 14 percent, narrower by 4 */
    {
        twe_init(&e, 13u);
        twe_set_state(&e, TWE_SPEAKING); twe_snap(&e);
        mbe_shape_t a[TWE_MAX_SHAPES], b[TWE_MAX_SHAPES];
        int ox, oy;
        twe_eye_shapes(&e, -1, a, TWE_MAX_SHAPES, &ox, &oy);
        for (int k = 0; k < 20; k++) twe_step(&e, 0.02f, 1, 1.0f, 0);
        twe_eye_shapes(&e, -1, b, TWE_MAX_SHAPES, &ox, &oy);
        CHECK(b[0].v[3] > a[0].v[3] * 1.08f);
        CHECK(b[0].v[2] < a[0].v[2]);
        CHECK(e.v > 0.9f);
    }

    /* from the firmware's look to a state */
    CHECK(twe_state_of(MBE_NEUTRAL, 0, 0, 0, 0, 0, 0) == TWE_NEUTRAL);
    CHECK(twe_state_of(MBE_NEUTRAL, 0, 0, 1, 0, 0, 0) == TWE_SPEAKING);
    CHECK(twe_state_of(MBE_NEUTRAL, 0, 1, 0, 0, 0, 0) == TWE_LISTENING);
    CHECK(twe_state_of(MBE_HAPPY, 0, 0, 1, 0, 0, 0) == TWE_HAPPY);   /* speaking keeps the emotion */
    CHECK(twe_state_of(MBE_DOUBT, 1, 0, 0, 0, 0, 0) == TWE_THINKING);
    CHECK(twe_state_of(MBE_SLEEPING, 0, 0, 0, 0, 0, 0) == TWE_SLEEPING);
    CHECK(twe_state_of(MBE_NEUTRAL, 0, 0, 0, 0, 1, 0) == TWE_QUIET);
    CHECK(twe_state_of(MBE_NEUTRAL, 0, 0, 0, 0, 0, 1) == TWE_DIZZY);
    CHECK(twe_state_of(MBE_LOVE, 0, 0, 0, 0, 0, 0) == TWE_LOVE);
    CHECK(twe_state_of(MBE_ANGRY, 0, 0, 0, 0, 0, 0) == TWE_ANGRY);

    /* a rerun with the same seed gives the same list (the golden renders depend on it) */
    {
        twe_t x, y;
        twe_init(&x, 99u); twe_init(&y, 99u);
        for (int k = 0; k < 200; k++) { twe_step(&x, 0.02f, 0, -1.0f, 0); twe_step(&y, 0.02f, 0, -1.0f, 0); }
        CHECK(x.gx == y.gx && x.blink == y.blink);
    }

    /* SF250: every card that is a state has a word and a look; the effects draw inside the eye only where they are the effect */
    {
        static const char* const cards[] = {"dizzy", "starstruck", "x_eyes", "look_left", "look_right", "look_up", "look_down", "look_around", "side_look", "bored", "confused",
                                            "crying", "excited", "groove", "grumpy", "laugh", "proud", "scared", "shy", "sick", "silly", "snooze", "yawn", "wake", "love"};
        for (unsigned i = 0; i < sizeof(cards) / sizeof(cards[0]); i++) CHECK(twe_word_state(cards[i]) >= 0);
        CHECK(twe_word_state("not_a_word") < 0);
        twe_init(&e, 21u); settle(&e, TWE_STARSTRUCK, 2.0f);
        CHECK(e.P[TWE_K_STAR] > 0.95f);
        mbe_shape_t sh[TWE_MAX_SHAPES];
        int ox, oy;
        int n = twe_eye_shapes(&e, -1, sh, TWE_MAX_SHAPES, &ox, &oy);
        int quads = 0;
        for (int s2 = 0; s2 < n; s2++) quads += sh[s2].kind == MBE_SH_QUAD;
        CHECK(quads == 5);                                  /* a five point star */
        twe_init(&e, 21u); settle(&e, TWE_XEYES, 2.0f);
        n = twe_eye_shapes(&e, 1, sh, TWE_MAX_SHAPES, &ox, &oy);
        int lines = 0;
        for (int s2 = 0; s2 < n; s2++) lines += sh[s2].kind == MBE_SH_LINE;
        CHECK(lines == 2);                                  /* an X: two strokes */
    }
    /* a wink opens the left eye and arches the right one; look states move the pair */
    {
        twe_init(&e, 5u); settle(&e, TWE_SILLY, 2.0f);
        mbe_shape_t l[TWE_MAX_SHAPES], r[TWE_MAX_SHAPES];
        int ox, oy;
        const int nl = twe_eye_shapes(&e, -1, l, TWE_MAX_SHAPES, &ox, &oy), nr = twe_eye_shapes(&e, 1, r, TWE_MAX_SHAPES, &ox, &oy);
        CHECK(nl >= 1 && l[0].kind == MBE_SH_RRECT && l[0].v[3] > 120.0f);   /* the left eye stays a tall box */
        CHECK(nr >= 1 && r[0].kind == MBE_SH_RRECT && r[0].v[3] >= 0.26f * (float)TWE_EH && r[0].v[3] <= 0.34f * (float)TWE_EH);   /* the right eye is the same eye squashed */
        for (int s2 = 0; s2 < nr; s2++) CHECK(r[s2].kind != MBE_SH_LINE);   /* a wink is not a curve */
        twe_init(&e, 5u); settle(&e, TWE_LOOK_LEFT, 2.0f);
        CHECK(e.gx < -12.0f);
        twe_init(&e, 5u); settle(&e, TWE_LOOK_RIGHT, 2.0f);
        CHECK(e.gx > 12.0f);
        twe_init(&e, 5u); settle(&e, TWE_LOOK_UP, 2.0f);
        CHECK(e.gy < -8.0f);
    }
    /* the sequences: wake opens the shut eye past rest and settles; yawn shuts the eyes and opens them wide; a forced double blink blinks twice */
    {
        twe_init(&e, 8u); settle(&e, TWE_SLEEPING, 2.0f);
        CHECK(e.P[TWE_K_CLOSED] > 0.95f);
        twe_set_state(&e, TWE_NEUTRAL);
        twe_play(&e, TWE_SEQ_WAKE);
        float peak_sh = 0.0f;
        for (int k = 0; k < 120; k++) { twe_step(&e, 0.01f, 0, -1.0f, 0); if (e.P[TWE_K_SH] > peak_sh) peak_sh = e.P[TWE_K_SH]; }
        CHECK(peak_sh > 1.08f);                              /* the pop: taller than rest */
        for (int k = 0; k < 200; k++) twe_step(&e, 0.01f, 0, -1.0f, 0);
        CHECK(e.seq == TWE_SEQ_NONE && e.P[TWE_K_CLOSED] < 0.05f && fabsf(e.P[TWE_K_SH] - 1.0f) < 0.03f);
        twe_init(&e, 8u);
        twe_set_state(&e, TWE_YAWN);
        float maxc = 0.0f;
        for (int k = 0; k < 230; k++) { twe_step(&e, 0.01f, 0, -1.0f, 0); if (e.P[TWE_K_CLOSED] > maxc) maxc = e.P[TWE_K_CLOSED]; }
        CHECK(maxc > 0.9f);                                  /* the yawn squeezes the eyes shut */
        for (int k = 0; k < 300; k++) twe_step(&e, 0.01f, 0, -1.0f, 0);
        CHECK(e.P[TWE_K_CLOSED] < 0.05f);
        twe_init(&e, 8u);
        e.bnext = 100.0f;
        twe_double_blink(&e);
        const unsigned before = e.blinks;
        for (int k = 0; k < 100; k++) twe_step(&e, 0.01f, 0, -1.0f, 0);
        CHECK(e.blinks - before == 2);
    }
    /* brows: an option, off by default, never above the clearance; night: dimmer and warm, no red and no blue */
    {
        mbe_shape_t b[TWE_MAX_SHAPES];
        int ox, oy;
        twe_init(&e, 4u); settle(&e, TWE_ANGRY, 2.0f);
        CHECK(twe_brow_shapes(&e, -1, 0, b, TWE_MAX_SHAPES, &ox, &oy) == 0);   /* off by default */
        e.brows = 1;
        settle(&e, TWE_ANGRY, 1.0f);
        const int nb = twe_brow_shapes(&e, -1, 0, b, TWE_MAX_SHAPES, &ox, &oy);
        CHECK(nb >= 4);
        float bb[4];
        CHECK(mbe_lit_bbox(b, nb, bb));
        CHECK(bb[1] + (float)TWE_CY + (float)oy >= (float)TWE_BROW_TOP - 6.0f);
        twe_init(&e, 4u);
        const uint8_t eye[3] = {246, 244, 246};
        uint8_t day[3], night[3];
        twe_fg(&e, eye, day);
        e.night = 1;
        twe_fg(&e, eye, night);
        CHECK(day[0] == 246 && night[0] < day[0] / 2 + 8);
        CHECK(night[0] >= night[1] && night[1] >= night[2]);    /* warm white */
        CHECK((float)night[0] / (float)(night[2] > 0 ? night[2] : 1) < 1.4f);   /* not red, not blue */
    }
    /* closed eyes are a flat bar, never a curve: the owner's rule for the tall eyes. Only happy, laugh and their kin draw the arch (^), and that is an expression. */
    {
        static const int closed_states[] = {TWE_SLEEPING, TWE_SNOOZE};
        for (unsigned i = 0; i < sizeof(closed_states) / sizeof(closed_states[0]); i++) {
            twe_init(&e, 31u); settle(&e, closed_states[i], 3.0f);
            for (int side = -1; side <= 1; side += 2) {
                mbe_shape_t sh[TWE_MAX_SHAPES];
                int ox, oy;
                const int n = twe_eye_shapes(&e, side, sh, TWE_MAX_SHAPES, &ox, &oy);
                CHECK(n == 1);                                               /* one shape: the bar */
                CHECK(sh[0].kind == MBE_SH_RRECT);                           /* a box, so flat and horizontal: it has no rotation */
                CHECK(sh[0].v[3] >= 0.20f * (float)TWE_EH && sh[0].v[3] <= 0.28f * (float)TWE_EH);   /* asleep: squashed to about 24 percent of the height, one filled pill, no line */
                CHECK(sh[0].v[2] >= (float)TWE_EW - 1.0f);                   /* as wide as the eye */
                CHECK(fabsf(sh[0].v[4] - sh[0].v[3] * 0.5f) <= 1.0f);        /* the cap radius: a pill */
                CHECK(sh[0].v[1] == 0.0f);                                   /* on the eye's center line */
            }
        }
        for (int st = 0; st < TWE_STATE_COUNT; st++) {   /* no state draws a stroke in an eye, apart from the effects that are the point (spiral, X); the happy family is a dome silhouette */
            twe_init(&e, 41u); settle(&e, st, 3.0f);
            mbe_shape_t sh[TWE_MAX_SHAPES];
            int ox, oy;
            const int n = twe_eye_shapes(&e, 1, sh, TWE_MAX_SHAPES, &ox, &oy);
            int lines = 0;
            for (int s2 = 0; s2 < n; s2++) lines += sh[s2].kind == MBE_SH_LINE;
            const int arch = st == TWE_HAPPY || st == TWE_EXCITED || st == TWE_GROOVE || st == TWE_LAUGH || st == TWE_PROUD;
            const int effect = st == TWE_DIZZY || st == TWE_XEYES;
            if (!effect) CHECK(lines == 0);   /* no curve, no stroke: the expression is the silhouette */
            if (arch) { int sil = 0; for (int s2 = 0; s2 < n; s2++) sil += sh[s2].kind == MBE_SH_SIL; CHECK(sil == 1 && lines == 0); }
        }
        /* sleepy is the same eye squashing gradually toward 45 percent while the pair nods: one filled pill-ish box, no lid cut, no curve */
        twe_init(&e, 33u); settle(&e, TWE_SLEEPY, 1.0f);
        float lo_c = 1e9f, hi_c = -1e9f, lo_h = 1e9f, hi_h = -1e9f;
        for (int k = 0; k < 500; k++) {
            twe_step(&e, 0.02f, 0, -1.0f, 0);
            if (e.P[TWE_K_CLOSED] < lo_c) lo_c = e.P[TWE_K_CLOSED];
            if (e.P[TWE_K_CLOSED] > hi_c) hi_c = e.P[TWE_K_CLOSED];
            mbe_shape_t sh[TWE_MAX_SHAPES];
            int ox, oy;
            const int n = twe_eye_shapes(&e, -1, sh, TWE_MAX_SHAPES, &ox, &oy);
            CHECK(n == 1 && sh[0].kind == MBE_SH_RRECT);              /* one shape: no lid cut, no line */
            if (e.blink < 0.01f) {
                if (sh[0].v[3] < lo_h) lo_h = sh[0].v[3];
                if (sh[0].v[3] > hi_h) hi_h = sh[0].v[3];
            }
        }
        CHECK(hi_c - lo_c > 0.15f);                                  /* the squash moves with the nod */
        CHECK(lo_h >= 0.30f * (float)TWE_EH && hi_h <= 0.66f * (float)TWE_EH);   /* between about 35 and 62 percent of the height: it squashes toward 45 */
    }
    /* a blink lasts about 140 ms (normal) or 320 ms (sleepy), never longer */
    {
        twe_init(&e, 77u);
        float run = 0.0f, longest = 0.0f;
        for (int k = 0; k < 3000; k++) {
            twe_step(&e, 0.01f, 0, -1.0f, 0);
            if (e.blink > 0.02f) { run += 0.01f; if (run > longest) longest = run; } else run = 0.0f;
        }
        CHECK(longest <= 0.17f);
        twe_init(&e, 77u); settle(&e, TWE_SLEEPY, 0.5f);
        run = 0.0f; longest = 0.0f;
        for (int k = 0; k < 6000; k++) {
            twe_step(&e, 0.01f, 0, -1.0f, 0);
            if (e.blink > 0.02f) { run += 0.01f; if (run > longest) longest = run; } else run = 0.0f;
        }
        CHECK(longest <= 0.36f);
    }
    /* the host's gaze (self.face.gaze, the dance) is a target the eyes spring to: 100 is 16 px, a move takes 250 to 450 ms, dips first (anticipation), overshoots a little,
     * the eye on the side of travel leads, and nothing ever jumps */
    {
        twe_init(&e, 61u);
        twe_set_state(&e, TWE_NEUTRAL); twe_snap(&e);
        for (int k = 0; k < 100; k++) twe_step(&e, 0.01f, 0, -1.0f, 0);
        e.gtx = e.gty = 0.0f; e.gnext = 100.0f; e.bignext = 100.0f;
        twe_host_gaze(&e, 1, 0, 0);
        for (int k = 0; k < 100; k++) twe_step(&e, 0.01f, 0, -1.0f, 0);
        const float x0 = 0.5f * (e.gxp[0] + e.gxp[1]);
        twe_host_gaze(&e, 1, 100, 0);
        float prev = x0, maxstep = 0.0f, peak = x0, dip = x0, t90 = -1.0f, lead_gap = -1e9f;
        for (int k = 1; k <= 120; k++) {
            twe_step(&e, 0.01f, 0, -1.0f, 0);
            const float m = 0.5f * (e.gxp[0] + e.gxp[1]);
            if (fabsf(m - prev) > maxstep) maxstep = fabsf(m - prev);
            prev = m;
            if (m > peak) peak = m;
            if (k <= 10 && m < dip) dip = m;
            if (t90 < 0.0f && m >= x0 + 0.9f * TWE_GAZE_REACH_X) t90 = (float)k * 0.01f;
            if (k == 8) lead_gap = e.gxp[1] - e.gxp[0];
        }
        CHECK(maxstep < 1.6f);                                      /* a move is eased, never a jump (16 px takes many steps) */
        CHECK(t90 > 0.18f && t90 < 0.45f);                          /* arrives in 180 to 450 ms (90 percent) */
        CHECK(peak - x0 <= TWE_GAZE_REACH_X * 1.16f);               /* a small overshoot, not a swing */
        CHECK(peak - x0 >= TWE_GAZE_REACH_X * 1.02f);               /* but there is one */
        CHECK(dip < x0 - 0.05f && dip > x0 - 4.0f);                 /* the anticipation: a dip against the move, under 4 px */
        CHECK(lead_gap > 0.1f);                                     /* moving right, the right eye is ahead of the left */
        twe_host_gaze(&e, 1, -100, 0);
        for (int k = 0; k < 120; k++) twe_step(&e, 0.01f, 0, -1.0f, 0);
        CHECK(0.5f * (e.gxp[0] + e.gxp[1]) < -TWE_GAZE_REACH_X * 0.9f);
        twe_host_gaze(&e, 0, 0, 0);
    }
    /* nothing is clipped: at every gaze position the whole eye list (the bar, the wink bar, the lids and the arch) stays inside the eye's object box, and a closed bar is lit
     * in full, with its caps */
    {
        const int gz[] = {-100, -50, 0, 50, 100};
        for (int st = 0; st < TWE_STATE_COUNT; st++) {
            for (unsigned a = 0; a < sizeof(gz) / sizeof(gz[0]); a++) {
                for (unsigned b = 0; b < sizeof(gz) / sizeof(gz[0]); b += 2) {
                    twe_init(&e, 91u + (uint32_t)st);
                    settle(&e, st, 1.5f);
                    twe_host_gaze(&e, 1, gz[a], gz[b]);
                    for (int k = 0; k < 150; k++) twe_step(&e, 0.01f, 0, -1.0f, 0);
                    for (int side = -1; side <= 1; side += 2) {
                        mbe_shape_t sh[TWE_MAX_SHAPES];
                        int ox, oy;
                        const int n = twe_eye_shapes(&e, side, sh, TWE_MAX_SHAPES, &ox, &oy);
                        mbe_rect_t r;
                        CHECK(mbe_list_bounds(sh, n, ox, oy, &r));
                        CHECK(r.x1 >= -TWE_OBJ_W / 2 && r.x2 <= TWE_OBJ_W / 2 && r.y1 >= -TWE_OBJ_H / 2 && r.y2 <= TWE_OBJ_H / 2);   /* inside the object: LVGL cuts what leaves it */
                        float bb[4];
                        if (mbe_lit_bbox(sh, n, bb)) {
                            const float cx = (float)twe_eye_cx(side) + (float)ox;
                            CHECK(cx + bb[0] >= (float)TWE_EDGE - 0.5f && cx + bb[2] <= (float)(320 - TWE_EDGE) + 0.5f);
                        }
                    }
                }
            }
        }
        for (unsigned a = 0; a < sizeof(gz) / sizeof(gz[0]); a++) {
            const int closed_states[] = {TWE_SLEEPING, TWE_SILLY};
            for (unsigned c = 0; c < 2; c++) {
                twe_init(&e, 5u); settle(&e, closed_states[c], 1.5f);
                twe_host_gaze(&e, 1, gz[a], -gz[a]);
                for (int k = 0; k < 150; k++) twe_step(&e, 0.01f, 0, -1.0f, 0);
                const int side = closed_states[c] == TWE_SLEEPING ? -1 : 1;   /* the wink bar is the right eye */
                mbe_shape_t sh[TWE_MAX_SHAPES];
                int ox, oy;
                const int n = twe_eye_shapes(&e, side, sh, TWE_MAX_SHAPES, &ox, &oy);
                CHECK(n == 1 && sh[0].kind == MBE_SH_RRECT);
                CHECK(sh[0].v[2] >= (float)TWE_EW - 1.0f && sh[0].v[3] >= 0.20f * (float)TWE_EH && sh[0].v[3] <= 0.34f * (float)TWE_EH);   /* the full width and the full squashed height */
                float bb[4];
                CHECK(mbe_lit_bbox(sh, n, bb));
                CHECK(bb[2] - bb[0] >= (float)TWE_EW - 1.0f && bb[3] - bb[1] >= 0.20f * (float)TWE_EH);    /* all of it is lit */
            }
        }
    }
    /* happy is an arch with a blush and stars, never a bar: the owner took the first thick arch for a closed eye. The size and the gap are the owner's (2026-11-26). */
    {
        CHECK(TWE_SEP >= 150 && TWE_SEP <= 158);
        CHECK(TWE_SEP - TWE_EW >= 70 && TWE_SEP - TWE_EW <= 78);
        static const int arch_states[] = {TWE_HAPPY, TWE_LAUGH};
        for (unsigned a = 0; a < sizeof(arch_states) / sizeof(arch_states[0]); a++) {
            twe_init(&e, 71u); settle(&e, arch_states[a], 3.0f);
            for (int side = -1; side <= 1; side += 2) {
                mbe_shape_t sh[TWE_MAX_SHAPES];
                int ox, oy;
                const int n = twe_eye_shapes(&e, side, sh, TWE_MAX_SHAPES, &ox, &oy);
                int sil = 0, blush = 0, bars = 0;
                float notch = 0.0f, w = 0.0f, h = 0.0f, rt = 0.0f, blush_y = 0.0f;
                for (int i = 0; i < n; i++) {
                    CHECK(sh[i].kind != MBE_SH_LINE);              /* no stroke: a solid silhouette */
                    if (sh[i].kind == MBE_SH_SIL && sh[i].col == MBE_COL_FG) { sil++; w = sh[i].v[0]; h = sh[i].v[1]; rt = sh[i].v[2]; notch = sh[i].v[6]; }
                    if (sh[i].kind == MBE_SH_RRECT && sh[i].col == MBE_COL_HL) { blush++; blush_y = sh[i].v[1]; }
                    if (sh[i].kind == MBE_SH_RRECT && sh[i].col == MBE_COL_FG && sh[i].v[3] <= 0.36f * (float)TWE_EH && sh[i].v[2] >= (float)TWE_EW - 1.0f) bars++;
                }
                CHECK(sil == 1);
                CHECK(h >= 0.50f * (float)TWE_EH && h <= 0.66f * (float)TWE_EH);   /* a dome about 58 percent of the height: far above a closed eye (24 percent) */
                CHECK(rt >= 0.9f * w * 0.5f);                  /* the top is round: a dome, not a box */
                CHECK(notch >= 8.0f);                          /* the notch in the flat bottom edge */
                CHECK(blush == 1 && blush_y > h * 0.5f);       /* a blush oval under the dome */
                CHECK(bars == 0);                              /* it is not the closed pill */
                float bb[4];
                CHECK(mbe_lit_bbox(sh, n, bb) && bb[3] - bb[1] >= 0.5f * (float)TWE_EH);
            }
            mbe_shape_t pr[TWE_MAX_SHAPES];
            const int np = twe_prop_shapes(&e, pr, TWE_MAX_SHAPES);
            CHECK(np >= 4);                                    /* the sparkle stars */
            for (int i = 0; i < np; i++) CHECK(pr[i].kind == MBE_SH_QUAD);
        }
        twe_t z;
        twe_init(&z, 71u); settle(&z, TWE_SLEEPING, 3.0f);
        mbe_shape_t sl[TWE_MAX_SHAPES];
        int ox, oy;
        CHECK(twe_eye_shapes(&z, -1, sl, TWE_MAX_SHAPES, &ox, &oy) == 1 && sl[0].kind == MBE_SH_RRECT);   /* asleep: one bar */
        /* the bounce: about 2 px up and down at 1.4 Hz, and the arch springs up (overshoots) when happy starts */
        twe_init(&e, 73u); twe_set_state(&e, TWE_HAPPY); twe_snap(&e);
        float lo = 1e9f, hi = -1e9f;
        for (int k = 0; k < 200; k++) {
            twe_step(&e, 0.02f, 0, -1.0f, 0);
            const float dy = e.P[TWE_K_DY] + e.spec.osc_amp * sinf(e.t * 6.2831853f * e.spec.osc_hz);
            if (dy < lo) lo = dy;
            if (dy > hi) hi = dy;
        }
        CHECK(hi - lo >= 3.0f && hi - lo <= 8.0f);
        twe_init(&e, 73u); twe_set_state(&e, TWE_HAPPY);
        float peak = 0.0f;
        for (int k = 0; k < 100; k++) { twe_step(&e, 0.01f, 0, -1.0f, 0); if (e.P[TWE_K_CHEEK] > peak) peak = e.P[TWE_K_CHEEK]; }
        CHECK(peak >= 1.02f && peak <= 1.25f);   /* the dome springs up when happy starts */
        /* the blush is pale, not red */
        uint8_t eye[3] = {246, 244, 246}, bl[3];
        twe_init(&e, 73u);
        twe_blush(&e, eye, bl);
        CHECK(bl[0] >= bl[2] && bl[0] - bl[1] < 90);
    }
    /* the silhouette set: expression comes from the outline of each solid eye (a cut corner, a notch, a squash), not from lids or brows */
    {
        mbe_shape_t sh[TWE_MAX_SHAPES];
        int ox, oy;
        /* angry: the inner top corners are cut (the lid line falls toward the nose), mirrored left and right */
        twe_init(&e, 81u); settle(&e, TWE_ANGRY, 2.0f);
        for (int side = -1; side <= 1; side += 2) {
            const int n = twe_eye_shapes(&e, side, sh, TWE_MAX_SHAPES, &ox, &oy);
            const mbe_shape_t* b = NULL;
            for (int i = 0; i < n; i++) if (sh[i].kind == MBE_SH_SIL && sh[i].col == MBE_COL_FG) b = &sh[i];
            CHECK(b != NULL);
            if (b) {
                const float inner = side < 0 ? b->v[5] : b->v[4], outer = side < 0 ? b->v[4] : b->v[5];   /* the left eye's inner edge is its right side */
                CHECK(inner - outer >= 12.0f);                 /* the inner side is cut deeper than the outer */
                float px[MBE_SIL_MAX_POINTS], py[MBE_SIL_MAX_POINTS];
                const int k = mbe_sil_points(b->v, px, py);
                CHECK(k >= 8 && k <= MBE_SIL_MAX_POINTS);
            }
        }
        /* sad: the outer top corners are cut: the mirror image of angry */
        twe_init(&e, 81u); settle(&e, TWE_SAD, 2.0f);
        {
            const int n = twe_eye_shapes(&e, -1, sh, TWE_MAX_SHAPES, &ox, &oy);
            for (int i = 0; i < n; i++)
                if (sh[i].kind == MBE_SH_SIL && sh[i].col == MBE_COL_FG) CHECK(sh[i].v[4] - sh[i].v[5] >= 8.0f);   /* the left eye's outer edge is its left side: cut deeper there */
        }
        /* the outline of every state is a closed polygon inside its own box and star-shaped enough for a fan: no point leaves the box */
        for (int st = 0; st < TWE_STATE_COUNT; st++) {
            twe_init(&e, 85u + (uint32_t)st); settle(&e, st, 2.0f);
            const int n = twe_eye_shapes(&e, 1, sh, TWE_MAX_SHAPES, &ox, &oy);
            for (int i = 0; i < n; i++) {
                if (sh[i].kind != MBE_SH_SIL) continue;
                float px[MBE_SIL_MAX_POINTS], py[MBE_SIL_MAX_POINTS];
                const int k = mbe_sil_points(sh[i].v, px, py);
                CHECK(k >= 3);
                for (int q = 0; q < k; q++) CHECK(fabsf(px[q]) <= sh[i].v[0] * 0.5f + 0.01f && fabsf(py[q]) <= sh[i].v[1] * 0.5f + 0.01f);
            }
        }
    }
    /* the soft glow: dimmer solid copies of the eye, bigger, drawn first, in the face color, breathing with the 4 s breathing; off with the option */
    {
        mbe_shape_t sh[TWE_MAX_SHAPES];
        int ox, oy;
        twe_t g;
        twe_init(&g, 91u); g.glow = 1.0f; settle(&g, TWE_NEUTRAL, 2.0f);
        const int n = twe_eye_shapes(&g, -1, sh, TWE_MAX_SHAPES, &ox, &oy);
        CHECK(n == 4);                                         /* three glow copies, then the eye */
        float prev_w = 1e9f, prev_opa = 1e9f;
        for (int i = 0; i < 3; i++) {
            CHECK(sh[i].kind == MBE_SH_RRECT && sh[i].col == MBE_COL_FG && sh[i].opa > 0 && sh[i].opa < 80);   /* dim */
            CHECK(sh[i].v[2] > sh[3].v[2] && sh[i].v[2] < prev_w);   /* bigger than the eye, the outer first */
            if (i > 0) CHECK((float)sh[i].opa >= prev_opa);          /* the outer copies are dimmer */
            prev_w = sh[i].v[2]; prev_opa = (float)sh[i].opa;
        }
        CHECK(sh[3].opa == 255 && sh[3].v[2] <= (float)TWE_EW * 1.05f);
        /* breathing: the glow opacity swings over 4 s */
        float lo = 1e9f, hi = -1e9f;
        for (int k = 0; k < 200; k++) {
            twe_step(&g, 0.02f, 0, -1.0f, 0);
            const int m = twe_eye_shapes(&g, -1, sh, TWE_MAX_SHAPES, &ox, &oy);
            CHECK(m == 4);
            if (sh[2].opa < lo) lo = (float)sh[2].opa;
            if (sh[2].opa > hi) hi = (float)sh[2].opa;
        }
        CHECK(hi - lo >= 4.0f);
        g.glow = 0.0f;
        CHECK(twe_eye_shapes(&g, -1, sh, TWE_MAX_SHAPES, &ox, &oy) == 1);   /* off: the eye alone */
        /* the whole glow stays inside the eye's object box at every gaze, so LVGL never cuts it */
        twe_init(&g, 93u); g.glow = 1.0f; settle(&g, TWE_ANGRY, 1.5f);
        for (int gx = -100; gx <= 100; gx += 100) {
            twe_host_gaze(&g, 1, gx, 0);
            for (int k = 0; k < 150; k++) twe_step(&g, 0.01f, 0, -1.0f, 0);
            for (int side = -1; side <= 1; side += 2) {
                const int m = twe_eye_shapes(&g, side, sh, TWE_MAX_SHAPES, &ox, &oy);
                mbe_rect_t r;
                CHECK(mbe_list_bounds(sh, m, ox, oy, &r));
                CHECK(r.x1 >= -TWE_OBJ_W / 2 && r.x2 <= TWE_OBJ_W / 2 && r.y1 >= -TWE_OBJ_H / 2 && r.y2 <= TWE_OBJ_H / 2);
            }
        }
    }
    /* the face color option: the pack's color or a pale cyan that is not the speaking cyan of the ring; night overrides it with the warm white */
    {
        twe_t c;
        twe_init(&c, 97u);
        const uint8_t eye[3] = {246, 244, 246};
        uint8_t a[3], b[3], n3[3];
        twe_fg(&c, eye, a);
        CHECK(a[0] == 246 && a[1] == 244 && a[2] == 246);
        c.tone = TWE_TONE_PALE_CYAN;
        twe_fg(&c, eye, b);
        CHECK(b[2] > b[0] && b[1] >= b[2] - 12 && b[0] >= 150);   /* pale: all three channels high, a little more green and blue than red */
        CHECK(!(b[0] < 40 && b[1] > 200 && b[2] > 200));          /* never the saturated speaking cyan */
        c.night = 1;
        twe_fg(&c, eye, n3);
        CHECK(n3[0] >= n3[1] && n3[1] >= n3[2]);                   /* night wins: warm white */
    }
    /* the player stays small: it is the only per-face state, and it lives in PSRAM */
    CHECK(sizeof(twe_t) <= 640);

    if (failures) { printf("%d failures\n", failures); return 1; }
    printf("ok\n");
    return 0;
}
