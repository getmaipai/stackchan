/* Host test for the live Big eyes geometry core (patch SF244): the style row, the pose table, the eye (pupil, blink, lid, cheek, arc, heart), the brows, the mouth
 * (open pill, yawn, sealed bar), the dots, the tint, the host word map and the bounds. It asserts the numbers of the earlier Big eyes drawing.
 * cc -std=gnu99 -Wall -Wextra -Werror -I<dir with maipai_bigeye_core.h> bigeye_core_test.c -lm */
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "maipai_bigeye_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)
#define NEAR(a, b, eps)                                                                    \
    do {                                                                                   \
        if (fabsf((float)(a) - (float)(b)) > (float)(eps)) {                               \
            printf("FAIL line %d: %s = %f, want %f\n", __LINE__, #a, (double)(a), (double)(b)); \
            failures++;                                                                    \
        }                                                                                  \
    } while (0)

static mbe_eye_in_t plain_eye(int side)
{
    mbe_eye_in_t in;
    memset(&in, 0, sizeof(in));
    in.side = side;
    in.ew = 79.0f;
    in.eh = 85.0f;
    in.beat = 1.0f;
    return in;
}

static const mbe_shape_t* first_of(const mbe_shape_t* sh, int n, int kind, int skip)
{
    for (int i = 0; i < n; i++)
        if (sh[i].kind == kind && skip-- == 0) return &sh[i];
    return NULL;
}

static int count_kind(const mbe_shape_t* sh, int n, int kind)
{
    int c = 0;
    for (int i = 0; i < n; i++) c += sh[i].kind == kind;
    return c;
}

static void test_style_and_layout(void)
{
    CHECK(MBE_STYLE.ew == 79 && MBE_STYLE.eh == 85);
    CHECK(MBE_STYLE.eye_x == 70 && MBE_STYLE.eye_y == -14 && MBE_STYLE.mouth_y == 56);
    CHECK(MBE_STYLE.mouth_w == 38 && MBE_STYLE.mouth_t == 7 && MBE_STYLE.blw == 7 && MBE_STYLE.drift == 5 && MBE_STYLE.r_pct == 100);
    CHECK(mbe_eye_cx(-1) == 90 && mbe_eye_cx(1) == 230 && mbe_eye_cy() == 92);
    CHECK(mbe_mouth_cx() == 160 && mbe_mouth_cy() == 162);
    CHECK(sizeof(mbe_shape_t) == 36);
}

static void test_eye_numbers(void)
{
    mbe_shape_t sh[MBE_MAX_SHAPES];
    mbe_eye_in_t in = plain_eye(-1);
    int n = mbe_eye_shapes(&in, sh, MBE_MAX_SHAPES);
    CHECK(n == 4); /* the stadium, the pupil and two highlights; no ring, no lid, no cheek */
    const mbe_shape_t* e = first_of(sh, n, MBE_SH_RRECT, 0);
    CHECK(e != NULL && e->col == MBE_COL_FG && e->opa == 255);
    NEAR(e->v[2], 79, 0.001);
    NEAR(e->v[3], 85, 0.001);
    NEAR(e->v[4], 39.5, 0.001); /* radius 100 percent of half the short side: a stadium */
    const mbe_shape_t* p = first_of(sh, n, MBE_SH_CIRCLE, 0);
    CHECK(p != NULL && p->col == MBE_COL_BG);
    NEAR(p->v[2], 29.23, 0.05); /* pupil r 0.37 x 79 = 29.2 */
    NEAR(p->v[0], 0, 0.001);
    NEAR(p->v[1], 1.7, 0.001); /* 0.02 x eh below the middle */
    const mbe_shape_t* h1 = first_of(sh, n, MBE_SH_CIRCLE, 1);
    const mbe_shape_t* h2 = first_of(sh, n, MBE_SH_CIRCLE, 2);
    CHECK(h1 != NULL && h2 != NULL && h1->col == MBE_COL_HL && h2->col == MBE_COL_HL);
    NEAR(h1->v[2], 0.26f * p->v[2], 0.01); /* 7.6 */
    NEAR(h2->v[2], 0.12f * p->v[2], 0.01); /* 3.5 */
    NEAR(h1->v[0], p->v[0] - 0.34f * p->v[2], 0.01);
    NEAR(h2->v[1], p->v[1] + 0.34f * p->v[2], 0.01);

    /* the pupil clamp: 26.3 px from the eye centre, at any gaze, and then the ring mask appears */
    in.gx = 100;
    in.gy = 0;
    n = mbe_eye_shapes(&in, sh, MBE_MAX_SHAPES);
    p = first_of(sh, n, MBE_SH_CIRCLE, 0);
    NEAR(sqrtf(p->v[0] * p->v[0] + p->v[1] * p->v[1]), 26.3, 0.05);
    const mbe_shape_t* ring = first_of(sh, n, MBE_SH_RING, 0);
    CHECK(ring != NULL && ring->col == MBE_COL_BG);
    NEAR(ring->v[5], 18, 0.001);
    in.gx = -100;
    in.gy = 100;
    n = mbe_eye_shapes(&in, sh, MBE_MAX_SHAPES);
    p = first_of(sh, n, MBE_SH_CIRCLE, 0);
    NEAR(sqrtf(p->v[0] * p->v[0] + p->v[1] * p->v[1]), 26.3, 0.05);
    /* the pupil moves 1.3 x the gaze in x and 1.2 x in y, inside the clamp */
    in.gx = 3;
    in.gy = 2;
    n = mbe_eye_shapes(&in, sh, MBE_MAX_SHAPES);
    p = first_of(sh, n, MBE_SH_CIRCLE, 0);
    NEAR(p->v[0], 3.9, 0.001);
    NEAR(p->v[1], 2.4 + 1.7, 0.001);
    CHECK(first_of(sh, n, MBE_SH_RING, 0) == NULL);
}

static void test_blink(void)
{
    mbe_shape_t sh[MBE_MAX_SHAPES];
    mbe_eye_in_t in = plain_eye(-1);
    const float bs[] = {0.0f, 0.25f, 0.5f, 1.0f};
    for (int i = 0; i < 4; i++) {
        in.blink = bs[i];
        const int n = mbe_eye_shapes(&in, sh, MBE_MAX_SHAPES);
        const mbe_shape_t* e = first_of(sh, n, MBE_SH_RRECT, 0);
        float want = 85.0f * (1.0f - 0.97f * bs[i]);
        if (want < 2.0f) want = 2.0f;
        NEAR(e->v[3], want, 0.001);
        NEAR(e->v[2], 79.0f * (1.0f + 0.06f * bs[i]), 0.001);
        const mbe_shape_t* p = first_of(sh, n, MBE_SH_CIRCLE, 0);
        NEAR(p->v[2], 0.37f * (e->v[2] < e->v[3] ? e->v[2] : e->v[3]) * (1.0f - 0.2f * bs[i]), 0.001);
    }
    /* a full blink is a bar 84 by 2.6 (the wink) */
    in.blink = 1.0f;
    const int n = mbe_eye_shapes(&in, sh, MBE_MAX_SHAPES);
    const mbe_shape_t* e = first_of(sh, n, MBE_SH_RRECT, 0);
    NEAR(e->v[2], 83.74, 0.01);
    NEAR(e->v[3], 2.55, 0.01);
    NEAR(e->v[4], 1.275, 0.01);
}

static void test_arc_and_heart(void)
{
    mbe_shape_t sh[MBE_MAX_SHAPES];
    mbe_eye_in_t in = plain_eye(-1);
    in.closed = 1.0f;
    int n = mbe_eye_shapes(&in, sh, MBE_MAX_SHAPES);
    CHECK(n == 6 && count_kind(sh, n, MBE_SH_LINE) == 6); /* the eye fades out: only the arc */
    float minx = 1e9f, maxx = -1e9f, maxy = -1e9f;
    for (int i = 0; i < n; i++) {
        minx = fminf(minx, fminf(sh[i].v[0], sh[i].v[2]));
        maxx = fmaxf(maxx, fmaxf(sh[i].v[0], sh[i].v[2]));
        maxy = fmaxf(maxy, fmaxf(sh[i].v[1], sh[i].v[3]));
        NEAR(sh[i].v[4], 9, 0.001); /* clamp(0.12 x 79, 5, 9) */
        CHECK(sh[i].opa == 255);
    }
    NEAR(maxx - minx, 63.2, 0.01); /* 0.8 x 79 */
    NEAR(maxy, 7.0, 0.01);         /* ends at y -2, control 16: the middle dips to y +7 */
    NEAR(sh[0].v[1], -2, 0.001);
    /* half closed: the eye and the arc fade by the same amount */
    in.closed = 0.5f;
    n = mbe_eye_shapes(&in, sh, MBE_MAX_SHAPES);
    CHECK(first_of(sh, n, MBE_SH_RRECT, 0)->opa == 128 && first_of(sh, n, MBE_SH_LINE, 0)->opa == 128);

    in = plain_eye(1);
    in.heart = 1.0f;
    n = mbe_eye_shapes(&in, sh, MBE_MAX_SHAPES);
    CHECK(n == 1 && sh[0].kind == MBE_SH_HEART);
    NEAR(sh[0].v[2], 82.95, 0.01); /* min(79, 85) x 1.05 = 83 */
    NEAR(sh[0].v[1], 2, 0.001);
    in.beat = 1.14f;
    n = mbe_eye_shapes(&in, sh, MBE_MAX_SHAPES);
    NEAR(sh[0].v[2], 82.95 * 1.14, 0.01);
}

static void test_lid_and_cheek(void)
{
    mbe_shape_t sh[MBE_MAX_SHAPES];
    mbe_eye_in_t in = plain_eye(-1);
    in.lid = 0.3f;
    in.slant = 0.85f;
    int n = mbe_eye_shapes(&in, sh, MBE_MAX_SHAPES);
    const mbe_shape_t* q = first_of(sh, n, MBE_SH_QUAD, 0);
    CHECK(q != NULL && q->col == MBE_COL_BG && q->opa == 255);
    /* the edge is tilted: a drop of slant x eh x 0.45 = 32.5 px at the inner rim (the right side of the left eye) */
    const float slope = (q->v[5] - q->v[7]) / (q->v[4] - q->v[6]);
    NEAR(slope, 32.5 / 39.5, 0.002);
    NEAR(slope * 39.5, 32.5, 0.1);
    /* the right eye mirrors it */
    mbe_eye_in_t r = plain_eye(1);
    r.lid = 0.3f;
    r.slant = 0.85f;
    mbe_shape_t sr[MBE_MAX_SHAPES];
    n = mbe_eye_shapes(&r, sr, MBE_MAX_SHAPES);
    const mbe_shape_t* qr = first_of(sr, n, MBE_SH_QUAD, 0);
    NEAR((qr->v[5] - qr->v[7]) / (qr->v[4] - qr->v[6]), -32.5 / 39.5, 0.002);
    /* sad: the outer corner is low (negative slant) */
    in.slant = -0.55f;
    in.lid = 0.16f;
    n = mbe_eye_shapes(&in, sh, MBE_MAX_SHAPES);
    q = first_of(sh, n, MBE_SH_QUAD, 0);
    NEAR((q->v[5] - q->v[7]) / (q->v[4] - q->v[6]) * 39.5, -0.55 * 85 * 0.45, 0.1);
    /* an open, straight eye draws no lid */
    in.slant = 0;
    in.lid = 0;
    n = mbe_eye_shapes(&in, sh, MBE_MAX_SHAPES);
    CHECK(first_of(sh, n, MBE_SH_QUAD, 0) == NULL);
    /* a happy cheek is ten strips, each a quad in the screen colour */
    in.cheek = 1.0f;
    n = mbe_eye_shapes(&in, sh, MBE_MAX_SHAPES);
    CHECK(count_kind(sh, n, MBE_SH_QUAD) == 10);
    for (int i = 0; i < n; i++)
        if (sh[i].kind == MBE_SH_QUAD) CHECK(sh[i].col == MBE_COL_BG);
}

static void test_pose_table(void)
{
    CHECK(MBE_P_N == 16);
    /* open percent of the lid, the numbers of the state table */
    NEAR(mbe_emotion_open_pct(MBE_NEUTRAL, 0), 100, 0.01);
    NEAR(mbe_emotion_open_pct(MBE_ANGRY, 0), 70, 0.01);
    NEAR(mbe_emotion_open_pct(MBE_SAD, 0), 84, 0.01);
    NEAR(mbe_emotion_open_pct(MBE_SLEEPY, 0), 45, 0.01);
    NEAR(mbe_emotion_open_pct(MBE_TIRED, 0), 55, 0.01);
    NEAR(mbe_emotion_open_pct(MBE_DOUBT, 0), 80, 0.01);
    NEAR(mbe_emotion_open_pct(MBE_DOUBT, 1), 82, 0.01); /* thinking caps it at 82 */
    /* the drift scale: the amplitude is 5 x this */
    NEAR(mbe_drift_scale(MBE_NEUTRAL) * MBE_STYLE.drift, 5, 0.001);
    NEAR(mbe_drift_scale(MBE_SLEEPY) * MBE_STYLE.drift, 2.5, 0.001);
    NEAR(mbe_drift_scale(MBE_TIRED) * MBE_STYLE.drift, 2, 0.001);
    NEAR(mbe_drift_scale(MBE_EXCITED) * MBE_STYLE.drift, 7.5, 0.001);
    NEAR(mbe_drift_scale(MBE_LOVE), 0, 0.001);
    NEAR(mbe_drift_scale(MBE_SLEEPING), 0, 0.001);
    /* the pose numbers of a few states */
    float t[MBE_P_N];
    mbe_pose_target(MBE_SURPRISED, 0, t);
    NEAR(79.0f * t[MBE_P_SW], 86.9, 0.05);
    NEAR(85.0f * t[MBE_P_SH], 108.8, 0.05);
    NEAR(t[MBE_P_BROW], 1, 0.001);
    NEAR(t[MBE_P_BLIFT], 12, 0.001);
    mbe_pose_target(MBE_DOUBT, 1, t);
    NEAR(t[MBE_P_GX], 12, 0.001);
    NEAR(t[MBE_P_GY], -10, 0.001);
    NEAR(t[MBE_P_RSCALE], 0.88, 0.001);
    NEAR(t[MBE_P_RLIFT], -12, 0.001); /* the doubt pose keeps its lift */
    NEAR(t[MBE_P_MON], 0, 0.001);
    mbe_pose_target(MBE_DOUBT, 0, t);
    NEAR(t[MBE_P_RSCALE], 0.62, 0.001);
    NEAR(t[MBE_P_GX], 6, 0.001);
    NEAR(t[MBE_P_MON], 1, 0.001);
    mbe_pose_target(MBE_HAPPY, 0, t);
    NEAR(t[MBE_P_CHEEK], 1, 0.001);
    NEAR(t[MBE_P_DY], -2, 0.001);
    mbe_pose_target(MBE_SAD, 0, t);
    NEAR(85.0f * t[MBE_P_SH], 80.75, 0.01);
    CHECK(mbe_pose_is_unit(MBE_P_LID) && mbe_pose_is_unit(MBE_P_HEART) && !mbe_pose_is_unit(MBE_P_GX) && !mbe_pose_is_unit(MBE_P_SW));
}

static void test_brows(void)
{
    mbe_shape_t sh[MBE_MAX_SHAPES];
    /* surprised: raised far, so the zone rule clamps it: y -54.5 from the eye centre (screen y 37.5), flat, 68 long */
    int n = mbe_brow_shapes(-1, 79.0f * 1.1f, 85.0f * 1.28f, 1.0f, 0, 0, 0, 1, 12, 0, sh, MBE_MAX_SHAPES);
    CHECK(n == 1 && sh[0].kind == MBE_SH_LINE && sh[0].col == MBE_COL_FG);
    NEAR(sh[0].v[1], -54.5, 0.001);
    NEAR(sh[0].v[3], -54.5, 0.001);
    NEAR(sh[0].v[2] - sh[0].v[0], 67.8, 0.1);
    NEAR(sh[0].v[4], 7, 0.001);
    NEAR((float)mbe_eye_cy() + sh[0].v[1] - 3.5f, 34, 0.001); /* the top of the line is at screen y 34, under the 32 line */
    /* every raised brow lands on the same height; only tilt and length differ: angry (tilt +1) is lower at the inner end */
    n = mbe_brow_shapes(-1, 79, 85, 1.0f, 0, 0, 0, 1, -2, 1, sh, MBE_MAX_SHAPES);
    CHECK(n == 1);
    const float low = fminf(sh[0].v[1], sh[0].v[3]);
    NEAR(low, -54.5, 0.001);
    CHECK(fabsf(sh[0].v[1] - sh[0].v[3]) > 20.0f);
    /* the right eye of the doubt pose: lifted 12 and 12 more by br, smaller, 38 long, at the limit */
    n = mbe_brow_shapes(1, 79, 85, 0.62f, 6, -12, 12, 1, 0, 0, sh, MBE_MAX_SHAPES);
    NEAR(sh[0].v[2] - sh[0].v[0], 79 * 0.62 * 0.78, 0.01);
    NEAR(sh[0].v[1], -54.5, 0.001);
    NEAR((sh[0].v[0] + sh[0].v[2]) * 0.5f, 6 * 0.6, 0.01); /* x centre = gaze x 0.6 */
    /* off: no brow */
    CHECK(mbe_brow_shapes(-1, 79, 85, 1, 0, 0, 0, 0.0f, 0, 0, sh, MBE_MAX_SHAPES) == 0);
}

static void test_mouth(void)
{
    mbe_shape_t sh[MBE_MAX_SHAPES];
    float b[4];
    /* the resting rows scaled to the style: w x 38/36, t x 0.9375 */
    mbe_mouth_t m = mbe_mouth_target(MBE_NEUTRAL, 0, 0, 0, 0);
    NEAR(m.w, 25.33, 0.01);
    NEAR(m.t, 7.5, 0.001);
    NEAR(m.bend, 8, 0.001);
    m = mbe_mouth_target(MBE_HAPPY, 0, 0, 0, 0);
    NEAR(m.w, 31.67, 0.01);
    NEAR(m.split, 1, 0.001);
    m = mbe_mouth_target(MBE_SAD, 0, 0, 0, 0);
    NEAR(m.w, 23.22, 0.01);
    NEAR(m.t, 6.56, 0.01);
    NEAR(m.bend, -7, 0.001);
    m = mbe_mouth_target(MBE_DOUBT, 0, 0, 0, 0);
    NEAR(m.wob, 1.6, 0.001);
    NEAR(m.tilt, 9, 0.001);
    /* sealed: a flat bar 32 by 5 whatever the emotion */
    m = mbe_mouth_target(MBE_HAPPY, 1, 0, 0, 0);
    NEAR(m.w, 31.67, 0.01);
    NEAR(m.t, 4.69, 0.01);
    CHECK(m.bend == 0 && m.split == 0 && m.wob == 0);
    /* a full open mouth is a pill about 38 wide and 28 tall: chord 9.9, thickness 28.1 */
    m = mbe_mouth_target(MBE_NEUTRAL, 0, 1, 1.0f, 0);
    NEAR(m.w, 9.91, 0.01);
    NEAR(m.t, 28.09, 0.01);
    CHECK(m.bend == 0);
    int n = mbe_mouth_shapes(&m, 0, 1.0f, sh, MBE_MAX_SHAPES);
    CHECK(n > 0 && mbe_lit_bbox(sh, n, b));
    NEAR(b[2] - b[0], 38, 1.01);
    NEAR(b[3] - b[1], 28, 0.01);
    /* the curve flattens first: at open 0.3 the bend is down by 2.2 x 0.3 = 66 percent, the width has not yet halved */
    mbe_mouth_t half = mbe_mouth_speaking(mbe_mouth_target(MBE_NEUTRAL, 0, 0, 0, 0), 0.3f);
    NEAR(half.bend, 8 * (1 - 0.66), 0.001);
    CHECK(half.w > 18.0f);
    mbe_mouth_t half2 = mbe_mouth_speaking(mbe_mouth_target(MBE_NEUTRAL, 0, 0, 0, 0), 0.455f);
    NEAR(half2.bend, 0, 0.001); /* flat from 1/2.2 on */
    /* a grin: happy at weight 85 is chord 13.2 and thickness 25.0; excited (surprised at 60) is 7.2 and 25.1 */
    m = mbe_mouth_target(MBE_HAPPY, 0, 0, 0.85f, 0);
    NEAR(m.w, 13.2, 0.05);
    NEAR(m.t, 25.0, 0.05);
    m = mbe_mouth_target(MBE_SURPRISED, 0, 0, 0.6f, 0);
    NEAR(m.w, 7.2, 0.05);
    NEAR(m.t, 25.1, 0.05);
    /* the stroke: 17 points, 16 pieces, a smile bowed up at the ends: the middle is lower on screen (y down) */
    mbe_pt_t p[MBE_MOUTH_PTS];
    m = mbe_mouth_target(MBE_NEUTRAL, 0, 0, 0, 0);
    mbe_mouth_points(&m, 0, p);
    CHECK(p[0].x == -13 && p[16].x == 13);
    CHECK(p[8].x == 0 && p[8].y == 4 && p[0].y == -4); /* bend 8: the middle at +4, the ends at -4 */
    n = mbe_mouth_shapes(&m, 0, 1.0f, sh, MBE_MAX_SHAPES);
    CHECK(n == 16 && count_kind(sh, n, MBE_SH_LINE) == 16);
    NEAR(sh[0].v[4], 8, 0.001); /* round(7.5) */
    /* the surprised O: a disc about 21 across */
    m = mbe_mouth_target(MBE_SURPRISED, 0, 0, 0, 0);
    NEAR(m.w, 3.17, 0.01);
    NEAR(m.t, 20.625, 0.01);
    n = mbe_mouth_shapes(&m, 0, 1.0f, sh, MBE_MAX_SHAPES);
    CHECK(n == 1 && sh[0].kind == MBE_SH_CIRCLE);
    NEAR(sh[0].v[2] * 2, 21, 0.001);
    /* off: nothing (the dots take the place) */
    CHECK(mbe_mouth_shapes(&m, 0, 0.0f, sh, MBE_MAX_SHAPES) == 0);
    /* the cat mouth is two curves meeting in the middle */
    m = mbe_mouth_target(MBE_HAPPY, 0, 0, 0, 0);
    mbe_mouth_points(&m, 0, p);
    CHECK(p[0].x < 0 && p[16].x > 0);
    /* the tongue of a silly face hangs under the lowest line */
    n = mbe_mouth_frame(&m, 0, 1.0f, 1, sh, MBE_MAX_SHAPES);
    CHECK(sh[n - 1].kind == MBE_SH_RRECT);
    NEAR(sh[n - 1].v[2], 17, 0.001);
    NEAR(sh[n - 1].v[3], 20, 0.001);
    NEAR(sh[n - 1].v[0], 9, 0.001);
    float low = -1e9f;
    for (int i = 0; i + 1 < n; i++) low = fmaxf(low, fmaxf(sh[i].v[1], sh[i].v[3]) + sh[i].v[4] * 0.5f);
    NEAR(sh[n - 1].v[1], roundf(low + 1.0f), 1.01);
    /* wobble moves with the phase */
    m = mbe_mouth_target(MBE_DOUBT, 0, 0, 0, 0);
    mbe_pt_t p2[MBE_MOUTH_PTS];
    mbe_mouth_points(&m, 0, p);
    mbe_mouth_points(&m, 0.25f, p2);
    CHECK(memcmp(p, p2, sizeof(p)) != 0);
}

static void test_yawn(void)
{
    mbe_mouth_t base = mbe_mouth_target(MBE_TIRED, 0, 0, 0, 0); /* ms 0: before the yawn */
    NEAR(base.t, 9.375, 0.001);
    NEAR(base.w, 14.78, 0.01);
    mbe_mouth_t y = mbe_mouth_target(MBE_TIRED, 0, 0, 0, 2100); /* 35 percent of the cycle: the peak */
    NEAR(y.t, 9.375 + 18, 0.01);
    NEAR(y.w, 14.78 - 4, 0.01);
    y = mbe_mouth_target(MBE_TIRED, 0, 0, 0, 5000); /* past 60 percent: shut again */
    NEAR(y.t, 9.375, 0.001);
    y = mbe_mouth_target(MBE_TIRED, 0, 1, 0, 2100); /* speaking: no yawn */
    NEAR(y.t, 9.375, 0.001);
    y = mbe_mouth_target(MBE_NEUTRAL, 0, 0, 0, 2100); /* only a tired mouth yawns */
    NEAR(y.t, 7.5, 0.001);
}

static void test_dots_and_extras(void)
{
    mbe_dot_t d = mbe_dot(0, 0);
    CHECK(d.x == -26 && d.y == 0 && d.d == 13 && d.opa == 89);
    d = mbe_dot(1, 0);
    CHECK(d.x == 0);
    d = mbe_dot(2, 0);
    CHECK(d.x == 26);
    d = mbe_dot(0, 600); /* the crest of the first dot */
    CHECK(d.y == -8 && d.opa == 255);
    for (uint32_t t = 0; t < 2400; t += 50)
        for (int i = 0; i < 3; i++) {
            d = mbe_dot(i, t);
            CHECK(d.opa >= 89 && d.y <= 0 && d.y >= -8);
        }
    /* the dots are offset by 400 ms */
    NEAR(mbe_dot_k(0, 0), mbe_dot_k(1, 400), 0.001);
    NEAR(mbe_dot_k(2, 0), mbe_dot_k(0, 400), 0.001);
    NEAR(mbe_dot_k(0, 0), mbe_dot_k(0, 1200), 0.001);
    mbe_shape_t sh[MBE_MAX_SHAPES];
    int n = mbe_dots_shapes(600, 1.0f, sh, MBE_MAX_SHAPES);
    CHECK(n == 3 && sh[0].kind == MBE_SH_CIRCLE);
    NEAR(sh[0].v[2], 6.5, 0.001);
    CHECK(mbe_dots_shapes(600, 0.0f, sh, MBE_MAX_SHAPES) == 0);
    /* pause bars: 7 by 22, radius 3, screen x 147..154 and 166..173, y 34..56 */
    n = mbe_pause_shapes(sh, MBE_MAX_SHAPES);
    CHECK(n == 2);
    for (int i = 0; i < 2; i++) {
        NEAR(sh[i].v[2], 7, 0.001);
        NEAR(sh[i].v[3], 22, 0.001);
        NEAR(sh[i].v[4], 3, 0.001);
        NEAR(MBE_ZONE_CY + sh[i].v[1] - 11, 34, 0.001);
        NEAR(MBE_ZONE_CY + sh[i].v[1] + 11, 56, 0.001);
    }
    CHECK(MBE_ZONE_CX + lroundf(sh[0].v[0] - 3.5f) == 147); /* the left edge as the drawer rounds it */
    CHECK(MBE_ZONE_CX + lroundf(sh[1].v[0] - 3.5f) == 166);
    /* snore: the puff rises 16 px, drifts 10 and fades from 200; the drool slides 16 px and fades 220 to 70 */
    n = mbe_snore_shapes(0.0f, -1.0f, sh, MBE_MAX_SHAPES);
    CHECK(n == 0);
    n = mbe_snore_shapes(0.5f, 0.0f, sh, MBE_MAX_SHAPES);
    CHECK(n == 2);
    CHECK(sh[0].opa == 100 && sh[1].opa == 220);
    n = mbe_snore_shapes(1.0f, 1.0f, sh, MBE_MAX_SHAPES);
    CHECK(n == 1 && sh[0].opa == 0);
}

static void test_tint(void)
{
    const uint8_t white[3] = {255, 255, 255};
    uint8_t o[3];
    mbe_tinted(white, MBE_TINT_RED, 0.6f, o);
    NEAR(o[0], 255, 1); NEAR(o[1], 173, 1); NEAR(o[2], 161, 1);
    mbe_tinted(white, MBE_TINT_BLUE, 0.6f, o);
    NEAR(o[0], 178, 1); NEAR(o[1], 204, 1); NEAR(o[2], 255, 1);
    mbe_tinted(white, MBE_TINT_PINK, 0.6f, o);
    NEAR(o[0], 255, 1); NEAR(o[1], 192, 1); NEAR(o[2], 219, 1);
    mbe_tinted(white, MBE_TINT_DIM, 0.6f, o);
    NEAR(o[0], 197, 1); NEAR(o[1], 197, 1); NEAR(o[2], 197, 1);
    mbe_tinted(white, MBE_TINT_NONE, 0.6f, o);
    CHECK(o[0] == 255 && o[1] == 255 && o[2] == 255);
    mbe_tinted(white, MBE_TINT_RED, 0.0f, o);
    CHECK(o[0] == 255 && o[1] == 255 && o[2] == 255);
    CHECK(mbe_tint_of(MBE_ANGRY) == MBE_TINT_RED && mbe_tint_of(MBE_SAD) == MBE_TINT_BLUE && mbe_tint_of(MBE_LOVE) == MBE_TINT_PINK);
    CHECK(mbe_tint_of(MBE_SLEEPY) == MBE_TINT_DIM && mbe_tint_of(MBE_TIRED) == MBE_TINT_DIM && mbe_tint_of(MBE_NEUTRAL) == MBE_TINT_NONE);
    /* the palette: highlights follow the tinted eye colour, the screen colour is untouched */
    const uint8_t mint[3] = {0x7F, 0xE0, 0xB8}, scr[3] = {2, 3, 4};
    mbe_palette_t p;
    mbe_palette_make(mint, scr, MBE_TINT_NONE, 0.6f, &p);
    CHECK(memcmp(p.fg, mint, 3) == 0 && memcmp(p.hl, p.fg, 3) == 0 && memcmp(p.bg, scr, 3) == 0);
    mbe_palette_make(mint, scr, MBE_TINT_RED, 0.6f, &p);
    CHECK(memcmp(p.hl, p.fg, 3) == 0 && memcmp(p.fg, mint, 3) != 0 && memcmp(p.bg, scr, 3) == 0);
}

static void test_names(void)
{
    static const char* const kit[] = {"neutral", "happy", "thinking", "sleepy", "speaking", "listening", "surprised", "muted", "camera_off", "quiet", "error", "blink",
                                      "laughing", "funny", "sad", "angry", "crying", "loving", "embarrassed", "shocked", "winking", "cool", "relaxed", "delicious",
                                      "kissy", "confident", "silly", "confused", "tired", "sleeping", "content", "joy", "excited", "curious", "worried", "dizzy",
                                      "crying_tear1", "crying_tear2", "crying_tear3", "love", "wink", "doubt", "doubtful", "serene", "closing"};
    mbe_map_t m;
    for (unsigned i = 0; i < sizeof(kit) / sizeof(kit[0]); i++) CHECK(mbe_map_name(kit[i], &m) == 1);
    CHECK(mbe_map_name("no_such_face", &m) == 0 && m.emotion == MBE_NEUTRAL);
    CHECK(mbe_map_name(NULL, &m) == 0 && m.emotion == MBE_NEUTRAL);
    mbe_map_name("thinking", &m);
    CHECK(m.emotion == MBE_DOUBT && m.thinking == 1);
    mbe_map_name("laughing", &m);
    CHECK(m.emotion == MBE_HAPPY && m.grin == 85);
    mbe_map_name("joy", &m);
    CHECK(m.emotion == MBE_HAPPY && m.grin == 85);
    mbe_map_name("excited", &m);
    CHECK(m.emotion == MBE_SURPRISED && m.grin == 60);
    mbe_map_name("winking", &m);
    CHECK(m.emotion == MBE_HAPPY && m.wink == 1 && m.tongue == 0);
    mbe_map_name("silly", &m);
    CHECK(m.emotion == MBE_HAPPY && m.wink == 1 && m.tongue == 1);
    mbe_map_name("serene", &m);
    CHECK(m.emotion == MBE_HAPPY && m.shut_both == 1);
    mbe_map_name("crying", &m);
    CHECK(m.emotion == MBE_SAD);
    mbe_map_name("shocked", &m);
    CHECK(m.emotion == MBE_SURPRISED);
    mbe_map_name("love", &m);
    CHECK(m.emotion == MBE_LOVE);
    mbe_map_name("loving", &m);
    CHECK(m.emotion == MBE_NEUTRAL);
    mbe_map_name("muted", &m);
    CHECK(m.emotion == MBE_KEEP && m.sealed == 1);
    mbe_map_name("camera_off", &m);
    CHECK(m.emotion == MBE_KEEP && m.lowered == 1);
    mbe_map_name("quiet", &m);
    CHECK(m.emotion == MBE_SLEEPING && m.pause_bars == 1);
    mbe_map_name("speaking", &m);
    CHECK(m.emotion == MBE_KEEP);
    mbe_map_name("listening", &m);
    CHECK(m.emotion == MBE_KEEP);
    mbe_map_name("doubtful", &m);
    CHECK(m.emotion == MBE_DOUBT && m.thinking == 0);
    mbe_map_name("closing", &m);
    CHECK(m.emotion == MBE_CLOSING);
    mbe_map_name("sleeping", &m);
    CHECK(m.emotion == MBE_SLEEPING);
    mbe_map_name("tired", &m);
    CHECK(m.emotion == MBE_TIRED);
    mbe_map_name("curious", &m);
    CHECK(m.emotion == MBE_NEUTRAL); /* the old face never drew its curious row */
}

static void test_bounds(void)
{
    mbe_shape_t sh[MBE_MAX_SHAPES];
    mbe_eye_in_t in = plain_eye(-1);
    in.gx = 4;
    const int n = mbe_eye_shapes(&in, sh, MBE_MAX_SHAPES);
    mbe_rect_t r;
    CHECK(mbe_list_bounds(sh, n, 0, 0, &r));
    CHECK(r.x1 <= -41 && r.x2 >= 41 && r.y1 <= -44 && r.y2 >= 44);
    mbe_rect_t moved;
    mbe_list_bounds(sh, n, 7, -3, &moved);
    CHECK(moved.x1 == r.x1 + 7 && moved.y1 == r.y1 - 3 && moved.x2 == r.x2 + 7 && moved.y2 == r.y2 - 3);
    CHECK(mbe_list_bounds(sh, 0, 0, 0, &r) == 0);
    /* every shape lies inside the union */
    mbe_list_bounds(sh, n, 0, 0, &r);
    for (int i = 0; i < n; i++) {
        mbe_rect_t t;
        mbe_shape_bounds(&sh[i], 0, 0, &t);
        CHECK(t.x1 >= r.x1 && t.y1 >= r.y1 && t.x2 <= r.x2 && t.y2 <= r.y2);
    }
    mbe_rect_t a = {0, 0, 10, 10}, b = {-5, 3, 4, 20};
    const mbe_rect_t u = mbe_rect_union(a, b);
    CHECK(u.x1 == -5 && u.y1 == 0 && u.x2 == 10 && u.y2 == 20);
    /* a line's bounds include its round ends */
    mbe_shape_t l;
    memset(&l, 0, sizeof(l));
    l.kind = MBE_SH_LINE;
    l.opa = 255;
    l.v[0] = -10; l.v[1] = 0; l.v[2] = 10; l.v[3] = 4; l.v[4] = 8;
    mbe_shape_bounds(&l, 0, 0, &r);
    CHECK(r.x1 <= -15 && r.x2 >= 15 && r.y1 <= -5 && r.y2 >= 9);
}

/* Every state, with its eye and brows, stays inside the face zone for a sweep of gaze and blink; no list is cut by the shape cap. */
static void test_zone_and_caps(void)
{
    for (int e = 0; e < MBE_COUNT; e++) {
        for (int th = 0; th < 2; th++) {
            float pose[MBE_P_N];
            mbe_pose_target(e, th, pose);
            for (int side = -1; side <= 1; side += 2) {
                for (int g = 0; g < 9; g++) {
                    mbe_frame_in_t f;
                    memset(&f, 0, sizeof(f));
                    f.open_pct = mbe_emotion_open_pct(e, th);
                    f.blink = (g % 3) * 0.5f;
                    f.beat = 1.0f;
                    f.gaze_x = (float)(g % 3 - 1) * 10.0f;
                    f.gaze_y = (float)(g / 3 - 1) * 10.0f;
                    mbe_shape_t sh[MBE_MAX_SHAPES];
                    int ox, oy;
                    const int n = mbe_eye_frame(pose, side, &f, sh, MBE_MAX_SHAPES, &ox, &oy);
                    CHECK(n > 0 && n <= 20);
                    float bb[4];
                    if (mbe_lit_bbox(sh, n, bb)) {
                        CHECK((float)mbe_eye_cy() + (float)oy + bb[1] >= 31.0f);
                        CHECK((float)mbe_eye_cy() + (float)oy + bb[3] <= 181.0f);
                    }
                    mbe_shape_t bs[2];
                    const int bn = mbe_brow_frame(pose, side, &f, bs, 2);
                    for (int i = 0; i < bn; i++) {
                        CHECK((float)mbe_eye_cy() + fminf(bs[i].v[1], bs[i].v[3]) - bs[i].v[4] * 0.5f >= 31.0f);
                    }
                }
            }
        }
        /* the mouth, at rest and open, ends above y 180 */
        for (int o = 0; o <= 10; o += 5) {
            mbe_mouth_t m = mbe_mouth_target(e, 0, o > 0, (float)o / 10.0f, 2100);
            mbe_shape_t sh[MBE_MAX_SHAPES];
            const int n = mbe_mouth_frame(&m, 0, 1.0f, 0, sh, MBE_MAX_SHAPES);
            float bb[4];
            if (n > 0 && mbe_lit_bbox(sh, n, bb)) CHECK((float)mbe_mouth_cy() + bb[3] <= (float)MBE_ZONE_MOUTH_END);
        }
    }
}

static void test_frame_offsets(void)
{
    float pose[MBE_P_N];
    mbe_pose_target(MBE_NEUTRAL, 0, pose);
    mbe_frame_in_t f;
    memset(&f, 0, sizeof(f));
    f.open_pct = 100;
    f.beat = 1;
    f.gaze_x = 6;
    f.gaze_y = -4;
    mbe_shape_t sh[MBE_MAX_SHAPES];
    int ox, oy;
    int n = mbe_eye_frame(pose, -1, &f, sh, MBE_MAX_SHAPES, &ox, &oy);
    CHECK(n == 4 && ox == 6 && oy == -4);
    /* the pupil sits 1.3 x the gaze from the eye's centre: 6 x 1.3 = 7.8 rounded to 8; the eye itself moves 6, so about 2.3 x on screen */
    const mbe_shape_t* p = first_of(sh, n, MBE_SH_CIRCLE, 0);
    NEAR(p->v[0], 8, 0.001);
    /* the right eye of the doubt pose is lifted and smaller */
    mbe_pose_target(MBE_DOUBT, 0, pose);
    f.gaze_x = f.gaze_y = 0;
    f.open_pct = 80;
    n = mbe_eye_frame(pose, 1, &f, sh, MBE_MAX_SHAPES, &ox, &oy);
    CHECK(ox == 6 && oy == -15); /* gy -3 + lift -12 */
    const mbe_shape_t* e = first_of(sh, n, MBE_SH_RRECT, 0);
    NEAR(e->v[2], roundf(79 * 0.62f), 0.001);
    /* the wink: the right eye is a bar, the left eye is not */
    mbe_pose_target(MBE_HAPPY, 0, pose);
    f.wink = 1;
    f.open_pct = 100;
    n = mbe_eye_frame(pose, 1, &f, sh, MBE_MAX_SHAPES, &ox, &oy);
    NEAR(first_of(sh, n, MBE_SH_RRECT, 0)->v[3], 3, 0.001);
    n = mbe_eye_frame(pose, -1, &f, sh, MBE_MAX_SHAPES, &ox, &oy);
    NEAR(first_of(sh, n, MBE_SH_RRECT, 0)->v[3], 85, 0.001);
    /* both eyes shut (serene): arcs only; a lowered lid (open 0) does the same */
    f.wink = 0;
    f.shut_both = 1;
    n = mbe_eye_frame(pose, -1, &f, sh, MBE_MAX_SHAPES, &ox, &oy);
    CHECK(n == 6 && count_kind(sh, n, MBE_SH_LINE) == 6);
    f.shut_both = 0;
    f.open_pct = 0;
    n = mbe_eye_frame(pose, -1, &f, sh, MBE_MAX_SHAPES, &ox, &oy);
    CHECK(count_kind(sh, n, MBE_SH_LINE) == 6 && first_of(sh, n, MBE_SH_RRECT, 0) == NULL);
    /* the arc fades in under 26 percent open, over 12 points */
    f.open_pct = 20;
    n = mbe_eye_frame(pose, -1, &f, sh, MBE_MAX_SHAPES, &ox, &oy);
    CHECK(first_of(sh, n, MBE_SH_LINE, 0)->opa == 128 && first_of(sh, n, MBE_SH_RRECT, 0)->opa == 128);
    f.open_pct = 26;
    n = mbe_eye_frame(pose, -1, &f, sh, MBE_MAX_SHAPES, &ox, &oy);
    CHECK(count_kind(sh, n, MBE_SH_LINE) == 0);
    /* the same input gives the same shapes */
    mbe_shape_t sh2[MBE_MAX_SHAPES];
    int ox2, oy2;
    const int n2 = mbe_eye_frame(pose, -1, &f, sh2, MBE_MAX_SHAPES, &ox2, &oy2);
    CHECK(n2 == n && ox == ox2 && oy == oy2 && memcmp(sh, sh2, sizeof(mbe_shape_t) * (size_t)n) == 0);
    /* a gaze far down is held inside the zone */
    mbe_pose_target(MBE_NEUTRAL, 0, pose);
    f.open_pct = 100;
    f.gaze_y = 80;
    n = mbe_eye_frame(pose, -1, &f, sh, MBE_MAX_SHAPES, &ox, &oy);
    float bb[4];
    mbe_lit_bbox(sh, n, bb);
    CHECK((float)mbe_eye_cy() + (float)oy + bb[3] <= (float)(MBE_ZONE_Y1 - 4) + 1.0f);
    f.gaze_y = -80;
    n = mbe_eye_frame(pose, -1, &f, sh, MBE_MAX_SHAPES, &ox, &oy);
    mbe_lit_bbox(sh, n, bb);
    CHECK((float)mbe_eye_cy() + (float)oy + bb[1] >= (float)MBE_ZONE_EYE_TOP - 1.0f);
}

int main(void)
{
    test_style_and_layout();
    test_eye_numbers();
    test_blink();
    test_arc_and_heart();
    test_lid_and_cheek();
    test_pose_table();
    test_brows();
    test_mouth();
    test_yawn();
    test_dots_and_extras();
    test_tint();
    test_names();
    test_bounds();
    test_zone_and_caps();
    test_frame_offsets();
    printf("bigeye_core_test: shape %zu B, style %zu B, pose %zu B, a frame's eyes+brows+mouth scratch %zu B\n", sizeof(mbe_shape_t), sizeof(mbe_style_t),
           sizeof(float) * MBE_P_N, sizeof(mbe_shape_t) * MBE_MAX_SHAPES * 3);
    if (failures) {
        printf("%d failure(s)\n", failures);
        return 1;
    }
    printf("ok\n");
    return 0;
}
