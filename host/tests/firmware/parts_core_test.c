/* Host test for the face kit pack (patch SF168): cc -std=c99 -Wall -Wextra -Werror -I<dir with the header>. The golden pictures were looked at before they were frozen. */
#include <stdio.h>
#include <string.h>
#include "maipai_parts_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

static const uint16_t PAL[MPP_COLORS] = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17};

static const char* const G_ELLIPSE =
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    ".........######.........\n"
    "......############......\n"
    ".....##############.....\n"
    "....################....\n"
    "....################....\n"
    "....################....\n"
    "....################....\n"
    ".....##############.....\n"
    "......############......\n"
    ".........######.........\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n";
static const char* const G_ELLIPSE_STROKE =
    "........................\n"
    "........................\n"
    "........................\n"
    "........########........\n"
    "......############......\n"
    "....#####......#####....\n"
    "...###............###...\n"
    "..###..............###..\n"
    "..##................##..\n"
    ".###................###.\n"
    ".##..................##.\n"
    ".##..................##.\n"
    ".##..................##.\n"
    ".##..................##.\n"
    ".###................###.\n"
    "..##................##..\n"
    "..###..............###..\n"
    "...###............###...\n"
    "....#####......#####....\n"
    "......############......\n"
    "........########........\n"
    "........................\n"
    "........................\n"
    "........................\n";
static const char* const G_RBOX =
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    ".......##########.......\n"
    ".....##############.....\n"
    "....################....\n"
    "....################....\n"
    "...##################...\n"
    "...##################...\n"
    "...##################...\n"
    "...##################...\n"
    "...##################...\n"
    "...##################...\n"
    "....################....\n"
    "....################....\n"
    ".....##############.....\n"
    ".......##########.......\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n";
static const char* const G_TRI =
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "...........##...........\n"
    "...........##...........\n"
    "..........####..........\n"
    "..........####..........\n"
    ".........######.........\n"
    ".........######.........\n"
    "........########........\n"
    ".......#########........\n"
    ".......##########.......\n"
    "......############......\n"
    "......############......\n"
    ".....##############.....\n"
    ".....##############.....\n"
    "....################....\n"
    "....################....\n"
    "...##################...\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n";
static const char* const G_TRI_MIRROR =
    "........................\n"
    "........................\n"
    "........................\n"
    ".....................##.\n"
    ".....................##.\n"
    "....................###.\n"
    "...................####.\n"
    "...................#.##.\n"
    "..................#..##.\n"
    "..................#..##.\n"
    ".................#...##.\n"
    "................##...##.\n"
    "................#....##.\n"
    "...............#.....##.\n"
    "...............#.....##.\n"
    "..............#......##.\n"
    ".............##......##.\n"
    ".............#.......##.\n"
    "............#........##.\n"
    "............###########.\n"
    "............##########..\n"
    "........................\n"
    "........................\n"
    "........................\n";
static const char* const G_MOON =
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "..........####..........\n"
    ".........######.........\n"
    "........########........\n"
    ".......##########.......\n"
    "......############......\n"
    ".....####......####.....\n"
    ".....#...........##.....\n"
    "....#..............#....\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n";
static const char* const G_SMILE =
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "..##................##..\n"
    "..###..............###..\n"
    "...##..............##...\n"
    "....##............##....\n"
    "....###..........###....\n"
    ".....###........###.....\n"
    "......####....####......\n"
    "........########........\n"
    ".........######.........\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n";
static const char* const G_LINE =
    "........................\n"
    ".##.....................\n"
    ".###....................\n"
    "..###...................\n"
    "...###..................\n"
    "....###.................\n"
    ".....###................\n"
    "......###...............\n"
    ".......###..............\n"
    "........###.............\n"
    ".........###............\n"
    "..........###...........\n"
    "...........###..........\n"
    "............###.........\n"
    ".............###........\n"
    "..............###.......\n"
    "...............###......\n"
    "................###.....\n"
    ".................###....\n"
    "..................###...\n"
    "...................###..\n"
    "....................##..\n"
    "........................\n"
    "........................\n";
static const char* const G_SCALE =
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    ".........######.........\n"
    "........########........\n"
    "........########........\n"
    ".........######.........\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n";
static const char* const G_LID =
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "..####################..\n"
    "..####################..\n"
    "..####################..\n"
    "...##################...\n"
    "...##################...\n"
    "....################....\n"
    "....################....\n"
    ".....##############.....\n"
    ".......##########.......\n"
    ".........######.........\n"
    "........................\n"
    "........................\n";
static const char* const G_RBOX_STROKE =
    "........................\n"
    "........................\n"
    "........................\n"
    ".........######.........\n"
    "......############......\n"
    "....################....\n"
    "....#####......#####....\n"
    "...####..........####...\n"
    "...###............###...\n"
    "...###............###...\n"
    "..###.............###...\n"
    "..###.............###...\n"
    "..###.............###...\n"
    "..###.............###...\n"
    "...###............###...\n"
    "...###............###...\n"
    "...####..........####...\n"
    "....################....\n"
    "....################....\n"
    "......############......\n"
    "........................\n"
    "........................\n"
    "........................\n"
    "........................\n";

/* ---- builders: a shape record, a part, a pack ---- */
/* pts are whole pixels here; they are stored in eighths. put_shape8 takes the stored eighths (for fractions). */
static unsigned put_shape8(uint8_t* b, unsigned kind, unsigned color, unsigned flags, unsigned stroke, unsigned opacity, unsigned np, const int16_t* pts)
{
    b[0] = (uint8_t)kind; b[1] = (uint8_t)color; b[2] = (uint8_t)flags; b[3] = (uint8_t)stroke; b[4] = (uint8_t)opacity; b[5] = (uint8_t)np;
    for (unsigned i = 0; i < np; i++) {
        b[6 + 4 * i] = (uint8_t)(pts[2 * i] & 255); b[7 + 4 * i] = (uint8_t)((pts[2 * i] >> 8) & 255);
        b[8 + 4 * i] = (uint8_t)(pts[2 * i + 1] & 255); b[9 + 4 * i] = (uint8_t)((pts[2 * i + 1] >> 8) & 255);
    }
    return 6 + 4 * np;
}
static unsigned put_shape(uint8_t* b, unsigned kind, unsigned color, unsigned flags, unsigned stroke, unsigned opacity, unsigned np, const int16_t* pts)
{
    int16_t e[2 * MPP_MAX_POINTS];
    for (unsigned i = 0; i < 2 * np; i++) e[i] = (int16_t)(pts[i] * 8);
    return put_shape8(b, kind, color, flags, stroke, opacity, np, e);
}

static void picture(const uint16_t* cv, char* out)
{
    for (int y = 0; y < 24; y++) { for (int x = 0; x < 24; x++) *out++ = cv[y * 24 + x] ? '#' : '.'; *out++ = '\n'; }
    *out = 0;
}

/* One shape in a 24 by 24 box centered at 12,12 on a 24 by 24 canvas. */
static void draw1(char* out, unsigned kind, unsigned flags, unsigned stroke, unsigned np, const int16_t* pts, int mirror, int scale, int lid)
{
    uint8_t sh[200];
    const unsigned n = put_shape(sh, kind, 1, flags, stroke, 100, np, pts);
    mpp_part_t p = {0, 1, 1, 0, 0, 0, 24, 24, 0, 0, NULL, sh, (uint16_t)n};
    uint16_t cv[24 * 24];
    memset(cv, 0, sizeof(cv));
    mpp_canvas_t c = {cv, 24, 24, 24};
    mpp_xf_t xf;
    mpp_xf_default(&xf);
    xf.mirror = mirror; xf.scale_pct = scale; xf.lid = lid;
    CHECK(mpp_render_at(&p, 0, &c, 12, 12, &xf, PAL) == 1);
    picture(cv, out);
}

typedef struct { unsigned shelf, id, anchor, flags, w, h; int ox, oy; const uint8_t* poses; unsigned np; const uint8_t* shapes; unsigned ns, slen; } bp_t;
static unsigned build(uint8_t* buf, const bp_t* parts, unsigned n)
{
    memset(buf, 0, 12);
    memcpy(buf, "MPK2", 4);
    buf[4] = 2; buf[5] = (uint8_t)n; buf[6] = 1;
    unsigned off = MPP_HDR_BYTES + n * MPP_ENTRY_BYTES;
    for (unsigned i = 0; i < n; i++) {
        uint8_t* e = buf + MPP_HDR_BYTES + i * MPP_ENTRY_BYTES;
        const unsigned len = MPP_PART_HDR + 4 * parts[i].np + parts[i].slen;
        memset(e, 0, 8);
        e[0] = (uint8_t)parts[i].shelf; e[1] = (uint8_t)parts[i].id; e[2] = (uint8_t)off; e[3] = (uint8_t)(off >> 8); e[4] = (uint8_t)len; e[5] = (uint8_t)(len >> 8);
        uint8_t* b = buf + off;
        b[0] = (uint8_t)parts[i].ns; b[1] = (uint8_t)parts[i].np; b[2] = (uint8_t)parts[i].anchor; b[3] = (uint8_t)parts[i].flags;
        b[4] = (uint8_t)parts[i].w; b[5] = (uint8_t)(parts[i].w >> 8); b[6] = (uint8_t)parts[i].h; b[7] = (uint8_t)(parts[i].h >> 8);
        b[8] = (uint8_t)parts[i].ox; b[9] = (uint8_t)(parts[i].ox >> 8); b[10] = (uint8_t)parts[i].oy; b[11] = (uint8_t)(parts[i].oy >> 8);
        memcpy(b + 12, parts[i].poses, 4 * parts[i].np);
        memcpy(b + 12 + 4 * parts[i].np, parts[i].shapes, parts[i].slen);
        off += len;
    }
    buf[8] = (uint8_t)off; buf[9] = (uint8_t)(off >> 8); buf[10] = (uint8_t)(off >> 16); buf[11] = (uint8_t)(off >> 24);
    return off;
}

int main(void)
{
    char pic[700];
    draw1(pic, MPP_ELLIPSE, 0, 0, 2, (int16_t[]){12, 12, 8, 5}, 0, 100, 0); CHECK(strcmp(pic, G_ELLIPSE) == 0);
    draw1(pic, MPP_ELLIPSE, 0, 2, 2, (int16_t[]){12, 12, 10, 8}, 0, 100, 0); CHECK(strcmp(pic, G_ELLIPSE_STROKE) == 0);
    draw1(pic, MPP_RBOX, 0, 0, 3, (int16_t[]){3, 5, 18, 14, 6, 0}, 0, 100, 0); CHECK(strcmp(pic, G_RBOX) == 0);
    draw1(pic, MPP_POLYGON, 0, 0, 3, (int16_t[]){12, 3, 21, 20, 3, 20}, 0, 100, 0); CHECK(strcmp(pic, G_TRI) == 0);
    draw1(pic, MPP_POLYGON, 0, 1, 3, (int16_t[]){2, 3, 12, 20, 2, 20}, 1, 100, 0); CHECK(strcmp(pic, G_TRI_MIRROR) == 0);
    draw1(pic, MPP_QPATH, 0, 0, 5, (int16_t[]){4, 16, 12, 0, 20, 16, 12, 10, 4, 16}, 0, 100, 0); CHECK(strcmp(pic, G_MOON) == 0);
    draw1(pic, MPP_QPATH, 0, 2, 3, (int16_t[]){3, 10, 12, 24, 21, 10}, 0, 100, 0); CHECK(strcmp(pic, G_SMILE) == 0);
    draw1(pic, MPP_LINE, 0, 2, 2, (int16_t[]){2, 2, 21, 21}, 0, 100, 0); CHECK(strcmp(pic, G_LINE) == 0);
    draw1(pic, MPP_ELLIPSE, 0, 0, 2, (int16_t[]){12, 12, 8, 5}, 0, 50, 0); CHECK(strcmp(pic, G_SCALE) == 0);
    draw1(pic, MPP_ELLIPSE, 0, 0, 2, (int16_t[]){12, 12, 10, 10}, 0, 100, 128); CHECK(strcmp(pic, G_LID) == 0);
    draw1(pic, MPP_RBOX, 0, 3, 3, (int16_t[]){4, 5, 16, 14, 5, 0}, 0, 100, 0); CHECK(strcmp(pic, G_RBOX_STROKE) == 0);

    /* The shape's own mirror flag draws a second copy flipped about the box's center line; opacity blends over what is there. */
    {
        uint8_t sh[64];
        const unsigned n = put_shape(sh, MPP_ELLIPSE, 3, MPP_FLAG_MIRROR, 0, 100, 2, (int16_t[]){6, 12, 3, 3});   /* color 3 is "white" */
        mpp_part_t p = {0, 1, 1, 0, 0, 0, 24, 24, 0, 0, NULL, sh, (uint16_t)n};
        uint16_t cv[24 * 24];
        memset(cv, 0, sizeof(cv));
        mpp_canvas_t c = {cv, 24, 24, 24};
        mpp_xf_t xf;
        mpp_xf_default(&xf);
        CHECK(mpp_render_at(&p, 0, &c, 12, 12, &xf, PAL) == 1);
        CHECK(cv[12 * 24 + 6] == PAL[3] && cv[12 * 24 + 17] == PAL[3] && cv[12 * 24 + 12] == 0);   /* x 6 and 24-6 = 18 (pixel 17) */
        uint16_t red = 0xF800;
        uint16_t pal2[MPP_COLORS];
        for (int i = 0; i < MPP_COLORS; i++) pal2[i] = 0xFFFF;
        const unsigned n2 = put_shape(sh, MPP_ELLIPSE, 3, 0, 0, 50, 2, (int16_t[]){12, 12, 6, 6});
        mpp_part_t q = {0, 1, 1, 0, 0, 0, 24, 24, 0, 0, NULL, sh, (uint16_t)n2};
        for (int i = 0; i < 24 * 24; i++) cv[i] = red;
        CHECK(mpp_render_at(&q, 0, &c, 12, 12, &xf, pal2) == 1);
        CHECK(cv[12 * 24 + 12] == mpp_blend(red, 0xFFFF, 50) && cv[12 * 24 + 12] != red && cv[12 * 24 + 12] != 0xFFFF && cv[0] == red);
        CHECK(mpp_blend(red, 0xFFFF, 100) == 0xFFFF && mpp_blend(red, 0xFFFF, 0) == red);
    }

    /* Coordinates are eighths of a pixel: a radius of 10 eighths (1.25 px) covers two pixels across the center, 14 eighths (1.75 px) covers four. */
    {
        uint8_t sh[64];
        uint16_t cv[24 * 24];
        mpp_canvas_t c = {cv, 24, 24, 24};
        mpp_xf_t xf;
        mpp_xf_default(&xf);
        const int16_t narrow[4] = {12 * 8, 12 * 8, 10, 10}, wide[4] = {12 * 8, 12 * 8, 14, 14};
        const int16_t* radii[2] = {narrow, wide};
        const int want[2] = {2, 4};
        for (int t = 0; t < 2; t++) {
            const unsigned n = put_shape8(sh, MPP_ELLIPSE, 3, 0, 0, 100, 2, radii[t]);
            mpp_part_t p = {0, 1, 1, 0, 0, 0, 24, 24, 0, 0, NULL, sh, (uint16_t)n};
            memset(cv, 0, sizeof(cv));
            CHECK(mpp_render_at(&p, 0, &c, 12, 12, &xf, PAL) == 1);
            int row = 0;
            for (int x = 0; x < 24; x++) row += cv[11 * 24 + x] != 0;
            CHECK(row == want[t]);
        }
    }

    /* A pack of a head, eyes (a pair, three poses with a shared shape run) and a mouth: parse, find, compose on a 320 by 240 canvas. */
    {
        static uint8_t buf[4096];
        uint8_t head_sh[64], eye_sh[160], mouth_sh[64];
        unsigned hl = put_shape(head_sh, MPP_ELLIPSE, 0, 0, 0, 100, 2, (int16_t[]){140, 110, 130, 100});    /* a big face, color 0 */
        unsigned el = 0;
        el += put_shape(eye_sh + el, MPP_ELLIPSE, 3, 0, 0, 100, 2, (int16_t[]){20, 20, 18, 18});            /* white */
        el += put_shape(eye_sh + el, MPP_ELLIPSE, 5, 0, 0, 100, 2, (int16_t[]){20, 20, 8, 8});             /* pupil: shape 1 */
        el += put_shape(eye_sh + el, MPP_QPATH, 7, 0, 3, 100, 3, (int16_t[]){2, 20, 20, 0, 38, 20});        /* an arch: shape 2, only the "happy" pose */
        const uint8_t eye_poses[12] = {0, 2, 0, 0,  0, 1, 2, 1,  0, 2, 0, 0};                          /* open: white and pupil; arch: white then the arch; lidded: as open */
        unsigned ml = put_shape(mouth_sh, MPP_QPATH, 8, 0, 4, 100, 3, (int16_t[]){4, 6, 40, 30, 76, 6});
        const bp_t parts[3] = {
            {MPP_SH_HEAD, 1, 10, 0, 280, 220, 0, 0, NULL, 0, head_sh, 1, hl},
            {MPP_SH_EYES, 2, 0, MPP_PART_PAIR, 40, 40, 0, 0, eye_poses, 3, eye_sh, 3, el},
            {MPP_SH_MOUTH, 3, 6, 0, 80, 40, 0, 0, NULL, 0, mouth_sh, 1, ml},
        };
        const unsigned len = build(buf, parts, 3);
        mpp_pack_t pk;
        mpp_part_t found;
        CHECK(mpp_parse(buf, len, &pk) == MPP_OK && pk.nparts == 3 && pk.kit == 1);
        CHECK(mpp_find(&pk, MPP_SH_EYES, 2, &found) && found.nposes == 3 && found.nshapes == 3 && found.anchor == 0 && (found.flags & MPP_PART_PAIR));
        CHECK(!mpp_find(&pk, MPP_SH_EYES, 3, &found) && !mpp_find(&pk, MPP_SH_MOUTH, 2, &found));   /* ids are per shelf */
        static uint16_t cv[MPP_FACE_W * MPP_FACE_H];
        memset(cv, 0, sizeof(cv));
        mpp_canvas_t c = {cv, MPP_FACE_W, MPP_FACE_W, MPP_FACE_H};
        c.h = MPP_FACE_H;
        uint8_t ids[MPP_SHELVES] = {0}, poses[MPP_SHELVES] = {0};
        ids[MPP_SH_HEAD] = 1; ids[MPP_SH_EYES] = 2; ids[MPP_SH_MOUTH] = 3;
        CHECK(mpp_compose(&pk, ids, poses, NULL, 100, &c, PAL) == 3);
        CHECK(cv[60 * MPP_FACE_W + 160] == PAL[0]);                   /* the head */
        CHECK(cv[112 * MPP_FACE_W + 100] == PAL[5] && cv[112 * MPP_FACE_W + 220] == PAL[5]);   /* a pupil at each eye anchor (the pair is mirrored) */
        CHECK(cv[112 * MPP_FACE_W + 100 - 14] == PAL[3] && cv[112 * MPP_FACE_W + 220 + 14] == PAL[3]);   /* the white around it */
        CHECK(cv[178 * MPP_FACE_W + 160] == PAL[8] || cv[181 * MPP_FACE_W + 160] == PAL[8] || cv[184 * MPP_FACE_W + 160] == PAL[8]);   /* the mouth curve near its anchor */
        /* The happy eye pose swaps the pupil for the arch. A missing pose draws like pose 0. */
        static uint16_t neutral[MPP_FACE_W * MPP_FACE_H];
        memset(cv, 0, sizeof(cv));
        poses[MPP_SH_EYES] = 0;
        CHECK(mpp_compose(&pk, ids, poses, NULL, 100, &c, PAL) == 3);
        memcpy(neutral, cv, sizeof(cv));
        memset(cv, 0, sizeof(cv));
        poses[MPP_SH_EYES] = 1;
        CHECK(mpp_compose(&pk, ids, poses, NULL, 100, &c, PAL) == 3);
        CHECK(cv[112 * MPP_FACE_W + 100] != PAL[5]);
        uint16_t* keep = cv;
        (void)keep;
        memset(cv, 0, sizeof(cv));
        poses[MPP_SH_EYES] = 9;
        CHECK(mpp_compose(&pk, ids, poses, NULL, 100, &c, PAL) == 3);
        CHECK(memcmp(cv, neutral, sizeof(cv)) == 0);
        /* A part the pack does not have stops the draw and names the shelf. */
        ids[MPP_SH_HAT] = 4;
        CHECK(mpp_compose(&pk, ids, poses, NULL, 100, &c, PAL) == -(MPP_SH_HAT + 1));
        ids[MPP_SH_HAT] = 0;

        /* Patch SF228: a part drawn once into a sprite window with an alpha plane, laid over the background of the other shelves, equals the whole frame. */
        for (int pose = 0; pose < 3; pose++) {
            static uint16_t full[MPP_FACE_W * MPP_FACE_H], bg[MPP_FACE_W * MPP_FACE_H];
            memset(full, 0, sizeof(full)); memset(bg, 0, sizeof(bg));
            poses[MPP_SH_EYES] = (uint8_t)pose; poses[MPP_SH_MOUTH] = 0;
            mpp_canvas_t fc = {full, MPP_FACE_W, MPP_FACE_W, MPP_FACE_H}, bc = {bg, MPP_FACE_W, MPP_FACE_W, MPP_FACE_H};
            CHECK(mpp_compose(&pk, ids, poses, NULL, 100, &fc, PAL) == 3);
            uint8_t ids_bg[MPP_SHELVES] = {0};
            ids_bg[MPP_SH_HEAD] = 1;
            CHECK(mpp_compose(&pk, ids_bg, poses, NULL, 100, &bc, PAL) == 1);
            static const int WIN[3][4] = {{70, 82, 60, 60}, {190, 82, 60, 60}, {110, 160, 100, 50}};   /* left eye, right eye, mouth: x, y, w, h */
            for (int k = 0; k < 3; k++) {
                static uint16_t spx[100 * 60];
                static uint8_t sal[100 * 60];
                memset(spx, 0, sizeof(spx)); memset(sal, 0, sizeof(sal));
                mpp_canvas_t sc = {spx, WIN[k][2], WIN[k][2], WIN[k][3]};
                mpp_win_t w = {WIN[k][0], WIN[k][1], sal};
                CHECK(mpp_compose_part(&pk, k < 2 ? MPP_SH_EYES : MPP_SH_MOUTH, k < 2 ? 2 : 3, k < 2 ? pose : 0, -1, 100, &sc, &w, PAL) == 1);
                int covered = 0;
                for (int y = 0; y < WIN[k][3]; y++) {
                    for (int x = 0; x < WIN[k][2]; x++) {
                        const int at = y * WIN[k][2] + x;
                        CHECK(sal[at] == 0 || sal[at] == 255);                    /* these shapes are opaque */
                        if (sal[at]) { bg[(WIN[k][1] + y) * MPP_FACE_W + WIN[k][0] + x] = spx[at]; covered++; }
                        else CHECK(spx[at] == 0);
                    }
                }
                CHECK(covered > 100);
            }
            CHECK(memcmp(bg, full, sizeof(full)) == 0);   /* the layers at rest are the frame */
        }
        mpp_canvas_t tiny = {NULL, 4, 4, 4};
        CHECK(mpp_compose_part(&pk, MPP_SH_HAT, 4, 0, -1, 100, &tiny, NULL, PAL) == -(MPP_SH_HAT + 1) && mpp_compose_part(&pk, MPP_SH_HAT, 0, 0, -1, 100, &tiny, NULL, PAL) == 0);
    }

    /* Patch SF192: the mirrored copy of a pair can show its own pose (a wink), and the second brow alone can move and turn. The default stays byte-identical. */
    {
        static uint8_t buf[2048];
        static uint16_t base[MPP_FACE_W * MPP_FACE_H], all1[MPP_FACE_W * MPP_FACE_H], got[MPP_FACE_W * MPP_FACE_H], got2[MPP_FACE_W * MPP_FACE_H];
        uint8_t eye_sh[64], brow_sh[64];
        unsigned el = put_shape(eye_sh, MPP_ELLIPSE, 5, 0, 0, 100, 2, (int16_t[]){20, 20, 12, 12});   /* open: shape 0 */
        el += put_shape(eye_sh + el, MPP_LINE, 7, 0, 4, 100, 2, (int16_t[]){4, 20, 36, 20});          /* closed: shape 1 */
        unsigned bl = put_shape(brow_sh, MPP_LINE, 8, 0, 4, 100, 2, (int16_t[]){4, 10, 36, 10});      /* flat: shape 0 */
        bl += put_shape(brow_sh + bl, MPP_LINE, 8, 0, 4, 100, 2, (int16_t[]){4, 14, 36, 6});          /* raised on the outside: shape 1 */
        const uint8_t two_poses[8] = {0, 1, 0, 0,  1, 1, 0, 0};
        const bp_t parts[2] = {
            {MPP_SH_EYES, 1, 0, MPP_PART_PAIR, 40, 40, 0, 0, two_poses, 2, eye_sh, 2, el},
            {MPP_SH_BROWS, 1, 2, MPP_PART_PAIR, 40, 20, 0, 0, two_poses, 2, brow_sh, 2, bl},
        };
        const unsigned len = build(buf, parts, 2);
        mpp_pack_t pk;
        CHECK(mpp_parse(buf, len, &pk) == MPP_OK);
        mpp_canvas_t c = {got, MPP_FACE_W, MPP_FACE_W, MPP_FACE_H};
        uint8_t ids[MPP_SHELVES] = {0}, poses[MPP_SHELVES] = {0}, pb[MPP_SHELVES] = {0};
        ids[MPP_SH_EYES] = 1; ids[MPP_SH_BROWS] = 1;
        memset(base, 0, sizeof(base));
        c.px = base;
        CHECK(mpp_compose(&pk, ids, poses, NULL, 100, &c, PAL) == 2);
        /* poses_b NULL, and a poses_b equal to poses, draw byte-identical to the old call; so does a zero shift and a zero turn */
        memset(got, 0, sizeof(got)); c.px = got;
        CHECK(mpp_compose_b(&pk, ids, poses, NULL, 0, 0, NULL, 100, &c, PAL) == 2);
        CHECK(memcmp(got, base, sizeof(got)) == 0);
        memset(got, 0, sizeof(got));
        CHECK(mpp_compose_b(&pk, ids, poses, poses, 0, 0, NULL, 100, &c, PAL) == 2);
        CHECK(memcmp(got, base, sizeof(got)) == 0);
        /* a wink: the left eye keeps pose 0, the mirrored (right) eye shows pose 1 */
        poses[MPP_SH_EYES] = 1;
        memset(all1, 0, sizeof(all1)); c.px = all1;
        CHECK(mpp_compose(&pk, ids, poses, NULL, 100, &c, PAL) == 2);
        poses[MPP_SH_EYES] = 0;
        pb[MPP_SH_EYES] = 1;
        memset(got, 0, sizeof(got)); c.px = got;
        CHECK(mpp_compose_b(&pk, ids, poses, pb, 0, 0, NULL, 100, &c, PAL) == 2);
        int left_same = 1, right_same = 1, right_differs = 0;
        for (int y = 0; y < MPP_FACE_H; y++) for (int x = 0; x < MPP_FACE_W; x++) {
            const uint16_t g = got[y * MPP_FACE_W + x];
            if (x < 160) { left_same &= g == base[y * MPP_FACE_W + x]; }
            else { right_same &= g == all1[y * MPP_FACE_W + x]; right_differs |= g != base[y * MPP_FACE_W + x]; }
        }
        CHECK(left_same && right_same && right_differs);
        /* the brows: a shift and a turn touch the mirrored copy only */
        memset(pb, 0, sizeof(pb));
        int dy_left = 1, dy_right = 0, tilt_left = 1, tilt_right = 0;
        memset(got, 0, sizeof(got)); c.px = got;
        CHECK(mpp_compose_b(&pk, ids, poses, NULL, 16, 0, NULL, 100, &c, PAL) == 2);
        for (int y = 0; y < MPP_FACE_H; y++) for (int x = 0; x < MPP_FACE_W; x++) {
            if (x < 160) dy_left &= got[y * MPP_FACE_W + x] == base[y * MPP_FACE_W + x]; else dy_right |= got[y * MPP_FACE_W + x] != base[y * MPP_FACE_W + x];
        }
        CHECK(dy_left && dy_right);
        CHECK(got[59 * MPP_FACE_W + 220] == PAL[8] && base[59 * MPP_FACE_W + 220] == PAL[8] && got[56 * MPP_FACE_W + 220] == 0 && base[56 * MPP_FACE_W + 220] == PAL[8]);   /* moved 2 pixels down: row 59 is in both, row 56 only before */
        c.px = got2; memset(got2, 0, sizeof(got2));
        CHECK(mpp_compose_b(&pk, ids, poses, NULL, 0, 300, NULL, 100, &c, PAL) == 2);
        for (int y = 0; y < MPP_FACE_H; y++) for (int x = 0; x < MPP_FACE_W; x++) {
            if (x < 160) tilt_left &= got2[y * MPP_FACE_W + x] == base[y * MPP_FACE_W + x]; else tilt_right |= got2[y * MPP_FACE_W + x] != base[y * MPP_FACE_W + x];
        }
        CHECK(tilt_left && tilt_right);
        /* the turn is clockwise about the anchor: the far end of the right brow (x 236) goes down, the near end goes up; the other way turns the other way; the cap is 45 degrees */
        c.px = got; memset(got, 0, sizeof(got));
        CHECK(mpp_compose_b(&pk, ids, poses, NULL, 0, 450, NULL, 100, &c, PAL) == 2);
        c.px = got2; memset(got2, 0, sizeof(got2));
        CHECK(mpp_compose_b(&pk, ids, poses, NULL, 0, 900, NULL, 100, &c, PAL) == 2);
        CHECK(memcmp(got, got2, sizeof(got)) == 0);
        c.px = all1; memset(all1, 0, sizeof(all1));
        CHECK(mpp_compose_b(&pk, ids, poses, NULL, 0, -450, NULL, 100, &c, PAL) == 2);
        CHECK(memcmp(got, all1, sizeof(got)) != 0);
        CHECK(got[(58 + 12) * MPP_FACE_W + 232] == PAL[8] && got[(58 - 12) * MPP_FACE_W + 208] == PAL[8]);   /* 45 degrees: 16 pixels along the brow is 11 down or up */
        /* a brow pose of its own on the mirrored side */
        pb[MPP_SH_BROWS] = 1;
        memset(got, 0, sizeof(got)); c.px = got;
        CHECK(mpp_compose_b(&pk, ids, poses, pb, 0, 0, NULL, 100, &c, PAL) == 2);
        int bl_same = 1, br_differs = 0;
        for (int y = 0; y < MPP_FACE_H; y++) for (int x = 0; x < MPP_FACE_W; x++) {
            if (x < 160) bl_same &= got[y * MPP_FACE_W + x] == base[y * MPP_FACE_W + x]; else br_differs |= got[y * MPP_FACE_W + x] != base[y * MPP_FACE_W + x];
        }
        CHECK(bl_same && br_differs);
        int sn = 0, cs = 0;
        mpp_sincos10(0, &sn, &cs); CHECK(sn == 0 && cs == 1024);
        mpp_sincos10(450, &sn, &cs); CHECK(sn >= 722 && sn <= 726 && cs >= 722 && cs <= 726);
        mpp_sincos10(-300, &sn, &cs); CHECK(sn == -512 && cs >= 886 && cs <= 888);
    }

    /* The playground's layers: headphones are two layers of one part (pose 0 the band behind the top piece, pose 1 the cups in front), the band is SINGLE
     * (not mirrored), the group scale of 92 percent moves every layer after the head about 160,120, and a lid cut hides the top of an eye. */
    {
        static uint8_t buf[4096];
        uint8_t ph[200], top[64], eye[64];
        unsigned pl = 0;
        pl += put_shape(ph + pl, MPP_RBOX, 12, MPP_FLAG_SINGLE, 0, 100, 3, (int16_t[]){0, 0, 272, 12, 4, 0});      /* band: shape 0, a bar across the head, color 12, single */
        pl += put_shape(ph + pl, MPP_ELLIPSE, 15, 0, 0, 100, 2, (int16_t[]){6, 6, 6, 6});                          /* cup: shape 1, color 15 */
        const uint8_t ph_poses[8] = {0, 1, 0, 0,  1, 1, 0, 0};
        unsigned tl = put_shape(top, MPP_RBOX, 13, 0, 0, 100, 3, (int16_t[]){0, 0, 200, 40, 4, 0});                  /* the top piece, color 13, drawn over the band */
        unsigned el = put_shape(eye, MPP_ELLIPSE, 5, 0, 0, 100, 2, (int16_t[]){3, 3, 3, 3});
        const bp_t parts[3] = {
            {MPP_SH_PHONES, 1, 8, MPP_PART_PAIR, 272, 12, 136, 0, ph_poses, 2, ph, 2, pl},   /* box center = ear_l + (136, 0) = (160, 128) for the band */
            {MPP_SH_TOP, 1, 4, 0, 200, 40, 0, 0, NULL, 0, top, 1, tl},
            {MPP_SH_EYES, 1, 0, 0, 6, 6, 0, 0, NULL, 0, eye, 1, el},
        };
        const unsigned len = build(buf, parts, 3);
        mpp_pack_t pk;
        CHECK(mpp_parse(buf, len, &pk) == MPP_OK);
        static uint16_t cv[MPP_FACE_W * MPP_FACE_H];
        mpp_canvas_t c = {cv, MPP_FACE_W, MPP_FACE_W, MPP_FACE_H};
        c.h = MPP_FACE_H;
        uint8_t ids[MPP_SHELVES] = {0}, poses[MPP_SHELVES] = {0};
        ids[MPP_SH_PHONES] = 1; ids[MPP_SH_TOP] = 1; ids[MPP_SH_EYES] = 1;
        memset(cv, 0, sizeof(cv));
        CHECK(mpp_compose(&pk, ids, poses, NULL, 100, &c, PAL) == 4);   /* band, top, eyes, cups */
        CHECK(cv[128 * MPP_FACE_W + 160] == PAL[12] || cv[128 * MPP_FACE_W + 160] == PAL[13]);   /* the band's row: where the top piece (y 36 to 76) does not reach: band */
        CHECK(cv[56 * MPP_FACE_W + 160] == PAL[13]);                                 /* the top piece is at its anchor (forehead 160,56) */
        CHECK(cv[128 * MPP_FACE_W + 30] == PAL[15] && cv[128 * MPP_FACE_W + 290] == PAL[15]);   /* a cup at each end of the box: the pair mirrored */
        CHECK(cv[128 * MPP_FACE_W + 100] == PAL[12]);                               /* the band runs across, once (SINGLE: no mirrored copy on top of the cups) */
        /* The cups are in front of the band: where they overlap the band, the cup color wins; the top piece covers the band where they overlap. */
        memset(cv, 0, sizeof(cv));
        const bp_t over[2] = {parts[0], {MPP_SH_TOP, 1, 4, 0, 200, 40, 0, 72, NULL, 0, top, 1, tl}};   /* top moved down 72: over the band row */
        mpp_pack_t pk2;
        CHECK(mpp_parse(buf, build(buf, over, 2), &pk2) == MPP_OK);
        ids[MPP_SH_EYES] = 0;
        CHECK(mpp_compose(&pk2, ids, poses, NULL, 100, &c, PAL) == 3);
        CHECK(cv[128 * MPP_FACE_W + 160] == PAL[13]);                               /* top (drawn after the band) covers the band */
        CHECK(cv[128 * MPP_FACE_W + 30] == PAL[15]);                                /* the cups stay on top */
        /* Group scale: an eye at the anchor (100,112) moves to about (104.8,112.6) at 92 percent about (160,120). */
        mpp_pack_t pk3;
        const bp_t only_eye[1] = {parts[2]};
        CHECK(mpp_parse(buf, build(buf, only_eye, 1), &pk3) == MPP_OK);
        memset(cv, 0, sizeof(cv));
        uint8_t ids2[MPP_SHELVES] = {0};
        ids2[MPP_SH_EYES] = 1;
        CHECK(mpp_compose(&pk3, ids2, poses, NULL, 100, &c, PAL) == 1);
        CHECK(cv[112 * MPP_FACE_W + 100] == PAL[5] && cv[112 * MPP_FACE_W + 105] == 0);
        memset(cv, 0, sizeof(cv));
        CHECK(mpp_compose(&pk3, ids2, poses, NULL, 92, &c, PAL) == 1);
        CHECK(cv[112 * MPP_FACE_W + 105] == PAL[5] && cv[112 * MPP_FACE_W + 100] == 0);
        /* A lid cut hides the top of the eye: half the box rows. */
        memset(cv, 0, sizeof(cv));
        mpp_xf_t lid[MPP_SHELVES];
        for (int i = 0; i < MPP_SHELVES; i++) mpp_xf_default(&lid[i]);
        lid[MPP_SH_EYES].lid = 255;   /* the whole box cut away */
        CHECK(mpp_compose(&pk3, ids2, poses, lid, 100, &c, PAL) == 1);
        CHECK(cv[112 * MPP_FACE_W + 100] == 0);
        lid[MPP_SH_EYES].lid = 128;   /* half: the upper half of the 6 pixel eye is hidden */
        CHECK(mpp_compose(&pk3, ids2, poses, lid, 100, &c, PAL) == 1);
        CHECK(cv[110 * MPP_FACE_W + 100] == 0 && cv[113 * MPP_FACE_W + 100] == PAL[5]);
    }

    /* Every rejection says which rule broke, with an English and a Spanish sentence. */
    {
        static uint8_t buf[4096], good[4096];
        uint8_t sh[64];
        const unsigned sl = put_shape(sh, MPP_ELLIPSE, 3, 0, 0, 100, 2, (int16_t[]){10, 10, 5, 5});
        const bp_t one[1] = {{MPP_SH_HEAD, 1, 10, 0, 40, 40, 0, 0, NULL, 0, sh, 1, sl}};
        const unsigned len = build(good, one, 1);
        mpp_pack_t pk;
        const unsigned E = MPP_HDR_BYTES, B = MPP_HDR_BYTES + MPP_ENTRY_BYTES;   /* the index entry, the part */
        CHECK(mpp_parse(good, len, &pk) == MPP_OK);
        static uint8_t sixteen_good[4096];
        uint8_t sixteen_poses[16 * 4] = {0};
        for (int i = 0; i < 16; i++) sixteen_poses[i * 4 + 1] = 1;
        const bp_t sixteen[1] = {{MPP_SH_HEAD, 1, 10, 0, 40, 40, 0, 0, sixteen_poses, 16, sh, 1, sl}};
        const unsigned sixteen_len = build(sixteen_good, sixteen, 1);
        CHECK(mpp_parse(sixteen_good, sixteen_len, &pk) == MPP_OK);
        CHECK(mpp_parse(NULL, 0, &pk) == MPP_E_SHORT && mpp_parse(good, 5, &pk) == MPP_E_SHORT);
#define BAD(code, stmt) do { memcpy(buf, good, len); stmt; CHECK(mpp_parse(buf, len, &pk) == (code)); } while (0)
        BAD(MPP_E_MAGIC, buf[0] = 'X');
        BAD(MPP_E_VERSION, buf[4] = 3);
        BAD(MPP_E_VERSION, buf[6] = MPP_KIT_MAX_VERSION + 1);   /* patch SF199: a kit newer than the unit knows is refused */
        memcpy(buf, good, len); buf[6] = MPP_KIT_MAX_VERSION; CHECK(mpp_parse(buf, len, &pk) == MPP_OK && pk.kit == MPP_KIT_MAX_VERSION);
        BAD(MPP_E_COUNT, buf[5] = 0);
        BAD(MPP_E_LENGTH, buf[8] = (uint8_t)(len + 1));
        BAD(MPP_E_LENGTH, buf[7] = 1);
        BAD(MPP_E_INDEX, buf[E] = 14);                 /* a shelf that does not exist */
        BAD(MPP_E_INDEX, buf[E + 1] = 0);              /* id 0 is "none" */
        BAD(MPP_E_INDEX, buf[E + 5] = 99);             /* runs past the pack */
        BAD(MPP_E_INDEX, buf[E + 2] = 4; buf[E + 3] = 0);   /* points into the header */
        BAD(MPP_E_PART, buf[B + 2] = 11);              /* anchor 11 */
        BAD(MPP_E_PART, buf[B + 4] = 0; buf[B + 5] = 0);   /* an empty box */
        BAD(MPP_E_PART, buf[B + 3] = 1);               /* a PAIR at the head's center anchor */
        BAD(MPP_E_POSE, buf[B + 1] = 17);              /* more than 16 poses */
        BAD(MPP_E_POSE, buf[B] = 201);                 /* more than 200 shapes */
        BAD(MPP_E_SHAPE, buf[B + 12] = 9);             /* unknown kind */
        BAD(MPP_E_SHAPE, buf[B + 13] = 17);            /* color 17 */
        BAD(MPP_E_SHAPE, buf[B + 14] = 0x20);          /* an unused flag */
        BAD(MPP_E_SHAPE, buf[B + 14] = MPP_FLAG_CLOSED);   /* CLOSED on an ellipse */
        BAD(MPP_E_SHAPE, buf[B + 16] = 0);             /* opacity 0 */
        BAD(MPP_E_SHAPE, buf[B + 16] = 101);           /* opacity 101 */
        BAD(MPP_E_SHAPE, buf[B + 17] = 3);             /* an ellipse with 3 points */
        BAD(MPP_E_SHAPE, buf[B + 19] = 0x7F);   /* a point at 32592 eighths */
        BAD(MPP_E_SHAPE, buf[B + 22] = 0xFF; buf[B + 23] = 0xFF);   /* a negative radius */
        {
            const uint8_t two = 2;
            (void)two;
            uint8_t sh2[64];
            unsigned l2 = put_shape(sh2, MPP_LINE, 3, 0, 0, 100, 2, (int16_t[]){0, 0, 5, 5});   /* a line with no stroke */
            const bp_t b1[1] = {{MPP_SH_HEAD, 1, 10, 0, 40, 40, 0, 0, NULL, 0, sh2, 1, l2}};
            CHECK(mpp_parse(buf, build(buf, b1, 1), &pk) == MPP_E_SHAPE);
            l2 = put_shape(sh2, MPP_POLYGON, 3, 0, 0, 100, 2, (int16_t[]){0, 0, 5, 5});          /* a polygon with 2 points */
            const bp_t b2[1] = {{MPP_SH_HEAD, 1, 10, 0, 40, 40, 0, 0, NULL, 0, sh2, 1, l2}};
            CHECK(mpp_parse(buf, build(buf, b2, 1), &pk) == MPP_E_SHAPE);
            l2 = put_shape(sh2, MPP_QPATH, 3, 0, 0, 100, 4, (int16_t[]){0, 0, 5, 5, 9, 9, 3, 3});   /* a path with an even point count */
            const bp_t b3[1] = {{MPP_SH_HEAD, 1, 10, 0, 40, 40, 0, 0, NULL, 0, sh2, 1, l2}};
            CHECK(mpp_parse(buf, build(buf, b3, 1), &pk) == MPP_E_SHAPE);
            const uint8_t badpose[4] = {0, 2, 0, 0};   /* a pose run past the one shape */
            const bp_t b4[1] = {{MPP_SH_HEAD, 1, 10, 0, 40, 40, 0, 0, badpose, 1, sh, 1, sl}};
            CHECK(mpp_parse(buf, build(buf, b4, 1), &pk) == MPP_E_POSE);
            const uint8_t junk[5] = {1, 2, 3, 4, 5};   /* no shapes, but 5 bytes after the header: a length the counts do not explain */
            const bp_t b5[1] = {{MPP_SH_HEAD, 1, 10, 0, 40, 40, 0, 0, NULL, 0, junk, 0, 5}};
            CHECK(mpp_parse(buf, build(buf, b5, 1), &pk) == MPP_E_PART);
            const bp_t b6[1] = {{MPP_SH_HEAD, 1, 10, 0, 40, 40, 0, 0, NULL, 0, junk, 0, 0}};   /* a part with no poses and no shapes is fine (draws nothing) */
            CHECK(mpp_parse(buf, build(buf, b6, 1), &pk) == MPP_OK);
            const bp_t dup[2] = {{MPP_SH_HEAD, 5, 10, 0, 40, 40, 0, 0, NULL, 0, sh, 1, sl}, {MPP_SH_HEAD, 5, 10, 0, 40, 40, 0, 0, NULL, 0, sh, 1, sl}};
            CHECK(mpp_parse(buf, build(buf, dup, 2), &pk) == MPP_E_DUP);
            const bp_t same_id_other_shelf[2] = {{MPP_SH_HEAD, 5, 10, 0, 40, 40, 0, 0, NULL, 0, sh, 1, sl}, {MPP_SH_NECK, 5, 10, 0, 40, 40, 0, 0, NULL, 0, sh, 1, sl}};
            CHECK(mpp_parse(buf, build(buf, same_id_other_shelf, 2), &pk) == MPP_OK);   /* ids are per shelf */
        }
        for (int e = 0; e < MPP_E_COUNT_ERRORS; e++) CHECK(MPP_ERR_EN[e][0] && MPP_ERR_ES[e][0]);
    }

    /* Size: 70 parts of six shapes (about 20 bytes each) and 3 poses fit far under the 64 KB cap. */
    {
        static uint8_t big[MPP_MAX_PACK], shapes[160];
        static bp_t parts[70];
        unsigned sl = 0;
        for (int k = 0; k < 6; k++) sl += put_shape(shapes + sl, MPP_POLYGON, (unsigned)k, 0, 0, 100, 4, (int16_t[]){0, 0, 10, 0, 10, 10, 0, 10});   /* 21 bytes each */
        static const uint8_t poses[12] = {0, 6, 0, 0, 0, 3, 3, 3, 0, 6, 0, 0};
        for (unsigned i = 0; i < 70; i++) parts[i] = (bp_t){i % 13, 1 + i / 13, 10, 0, 60, 60, 0, 0, poses, 3, shapes, 6, sl};
        const unsigned len = build(big, parts, 70);
        mpp_pack_t pk;
        CHECK(len == 12 + 70 * 8 + 70 * (12 + 12 + 6 * 22) && len < 15000);
        CHECK(mpp_parse(big, len, &pk) == MPP_OK && pk.nparts == 70);
    }

    if (failures) { printf("%d failure(s)\n", failures); return 1; }
    printf("parts core: all passed\n");
    return 0;
}
