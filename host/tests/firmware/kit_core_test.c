/* Host test for the face kit consumer's pure logic (patch SF171): cc -std=c99 -Wall -Wextra -Werror -I<dir with the headers>. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "maipai_kit_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

static const char* const PAL17 = "238c93,0f242d,1b6d73,fbf8f2,2d4f8f,171321,ffffff,0b2d2f,0a2729,ff8fa3,fffaf0,70b4b9,bddcdf,ffd9a0,134d51,f4efe4,9ccbce";
static const char* const IDS13 = "1,2,3,0,4,5,0,6,0,0,0,0,7";
static const char* const VALID1 = "218e94,082429,186d73,fffbf7,294d8c,101021,ffffff,082c29,082429,ff8ea5,fffbf7,73b6bd,bddfde,ffdba5,104d52,f7efe7,9ccbce";
static const char* const VALID2 = "080808,000400,101418,f7f3f7,080808,080808,ffffff,f7f3f7,f7f3f7,ff8ea5,fffbf7,5a6163,b5b6b5,212429,000400,f7efe7,949294";
static const char* const IDS_VALID1 = "2,1,1,0,0,2,0,0,0,0,0,0,1";
static const char* const IDS_VALID2 = "11,0,7,0,0,0,0,0,0,0,0,0,1";

static void check_palette_round_trip(const char* ids, const char* palette)
{
    mk_recipe_t first, second;
    const char* why = "";
    char expanded[120] = "";
    size_t used = 0;
    CHECK(mk_parse_recipe(ids, palette, &first, &why) == 0);
    for (unsigned i = 0; i < MPP_COLORS; ++i) {
        char color[7];
        mk_rgb565_to_hex(first.pal[i], color);
        const int n = snprintf(expanded + used, sizeof(expanded) - used, "%s%s", i ? "," : "", color);
        CHECK(n > 0 && (size_t)n < sizeof(expanded) - used);
        if (n > 0 && (size_t)n < sizeof(expanded) - used) used += (size_t)n;
    }
    CHECK(strcmp(expanded, palette) == 0);
    CHECK(mk_parse_recipe(ids, expanded, &second, &why) == 0);
    CHECK(memcmp(first.pal, second.pal, sizeof(first.pal)) == 0);
}

static void put_u16(uint8_t* p, unsigned v)
{
    p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8);
}

static void put_u32(uint8_t* p, unsigned v)
{
    p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); p[2] = (uint8_t)(v >> 16); p[3] = (uint8_t)(v >> 24);
}

static void put_i16(uint8_t* p, int v)
{
    put_u16(p, (unsigned)(uint16_t)(int16_t)v);
}

static unsigned make_blink_kit(uint8_t* out)
{
    const unsigned part_len = MPP_PART_HDR + 6u * 4u + 6u * 14u;
    const unsigned len = MPP_HDR_BYTES + MPP_ENTRY_BYTES + part_len;
    memset(out, 0, len);
    memcpy(out, "MPK2", 4); out[4] = MPP_VERSION; out[5] = 1; out[6] = 1;
    out[MPP_HDR_BYTES] = MPP_SH_EYES; out[MPP_HDR_BYTES + 1] = 1;
    put_u16(out + MPP_HDR_BYTES + 2, MPP_HDR_BYTES + MPP_ENTRY_BYTES);
    put_u16(out + MPP_HDR_BYTES + 4, part_len);
    put_u32(out + 8, len);
    uint8_t* part = out + MPP_HDR_BYTES + MPP_ENTRY_BYTES;
    part[0] = 6; part[1] = 6; part[2] = 0;
    put_u16(part + 4, 40); put_u16(part + 6, 20);
    uint8_t* poses = part + MPP_PART_HDR;
    for (unsigned i = 0; i < 6; i++) { poses[4 * i] = (uint8_t)i; poses[4 * i + 1] = 1; }
    uint8_t* shapes = poses + 6 * 4;
    for (unsigned i = 0; i < 5; i++) {
        uint8_t* e = shapes + i * 14;
        e[0] = MPP_ELLIPSE; e[1] = 3; e[4] = 100; e[5] = 2;
        put_i16(e + 6, 160); put_i16(e + 8, 80); put_i16(e + 10, 70); put_i16(e + 12, 50);
    }
    uint8_t* line = shapes + 5 * 14;
    line[0] = MPP_LINE; line[1] = 3; line[3] = 4; line[4] = 100; line[5] = 2;
    put_i16(line + 6, 64); put_i16(line + 8, 80); put_i16(line + 10, 256); put_i16(line + 12, 80);
    return len;
}

/* Patch SF241: a kit whose eyes get wider with the pose number (pose i draws an ellipse of radius 40 + 10 i), so the width on screen says which pose a frame drew. */
static unsigned make_width_kit(uint8_t* out)
{
    const unsigned part_len = MPP_PART_HDR + 6u * 4u + 6u * 14u;
    const unsigned len = MPP_HDR_BYTES + MPP_ENTRY_BYTES + part_len;
    memset(out, 0, len);
    memcpy(out, "MPK2", 4); out[4] = MPP_VERSION; out[5] = 1; out[6] = 1;
    out[MPP_HDR_BYTES] = MPP_SH_EYES; out[MPP_HDR_BYTES + 1] = 1;
    put_u16(out + MPP_HDR_BYTES + 2, MPP_HDR_BYTES + MPP_ENTRY_BYTES);
    put_u16(out + MPP_HDR_BYTES + 4, part_len);
    put_u32(out + 8, len);
    uint8_t* part = out + MPP_HDR_BYTES + MPP_ENTRY_BYTES;
    part[0] = 6; part[1] = 6; part[2] = 0;
    put_u16(part + 4, 40); put_u16(part + 6, 20);
    uint8_t* poses = part + MPP_PART_HDR;
    for (unsigned i = 0; i < 6; i++) { poses[4 * i] = (uint8_t)i; poses[4 * i + 1] = 1; }
    uint8_t* shapes = poses + 6 * 4;
    for (unsigned i = 0; i < 6; i++) {
        uint8_t* e = shapes + i * 14;
        e[0] = MPP_ELLIPSE; e[1] = 3; e[4] = 100; e[5] = 2;
        put_i16(e + 6, 160); put_i16(e + 8, 80); put_i16(e + 10, 40 + 10 * (int)i); put_i16(e + 12, 30);
    }
    return len;
}

/* The eye area drawn in a frame (pixels that are not the backdrop, above the shade band): the eyes grow with the pose number, so it names the pose. */
static int eye_area_of_frame(const mpp_pack_t* pack, const mk_recipe_t* recipe, int frame)
{
    static uint16_t canvas[MPP_FACE_W * MPP_FACE_H];
    if (mk_render_frame_all(pack, recipe, frame, canvas) < 0) return -1;
    int n = 0;
    for (int i = 0; i < MK_BAND_Y * MPP_FACE_W; i++) if (canvas[i] != recipe->pal[0]) n++;
    return n;
}

int main(void)
{
    {   /* patch SF226: the reason pointer is optional (SF213 passed NULL and panicked at boot) */
        mk_recipe_t r;
        CHECK(mk_parse_recipe("2,1,1,0,0,2,0,0,0,0,0,0,1", "218e94,082429,186d73,fffbf7,294d8c,101021,ffffff,082c29,082429,ff8ea5,fffbf7,73b6bd,bddfde,ffdba5,104d52,f7efe7,9ccbce", &r, NULL) == 0);
        CHECK(mk_parse_recipe("2,1,1", "zz", &r, NULL) == -1);
    }
    mk_recipe_t r;
    const char* why = "";
    CHECK(mk_parse_recipe(IDS13, PAL17, &r, &why) == 0 && why[0] == '\0');
    CHECK(r.ids[MPP_SH_EYES] == 1 && r.ids[MPP_SH_HAT] == 6 && r.ids[MPP_SH_HEAD] == 7 && r.ids[MPP_SH_PROPS] == 1 && r.ids[MPP_SH_NOSE] == 0);
    CHECK(r.pal[0] == mk_rgb565(0x238c93) && r.pal[16] == mk_rgb565(0x9ccbce) && r.pal[3] == mk_rgb565(0xfbf8f2));
    CHECK(mk_rgb565(0xffffff) == 0xFFFF && mk_rgb565(0) == 0 && mk_rgb565(0xff0000) == 0xF800);
    check_palette_round_trip(IDS_VALID1, VALID1);
    check_palette_round_trip(IDS_VALID2, VALID2);
    { char color[7]; mk_rgb565_to_hex(0x2472, color); CHECK(strcmp(color, "218e94") == 0); }
    CHECK(strcmp(mk_source_name(MK_SOURCE_NONE), "none") == 0 && strcmp(mk_source_name(MK_SOURCE_SAVED), "saved") == 0);
    CHECK(strcmp(mk_source_name(MK_SOURCE_DEFAULT), "default") == 0 && strcmp(mk_source_name(MK_SOURCE_SET), "set") == 0);
    CHECK(strcmp(mk_source_name(MK_SOURCE_FALLBACK), "fallback") == 0 && strcmp(mk_source_name((mk_source_t)(MK_SOURCE_FALLBACK + 1)), "none") == 0);   /* patch SF240 */
    CHECK(mk_recipe_name_ok("atlas-L1") && !mk_recipe_name_ok("") && !mk_recipe_name_ok("bad name"));
    /* every refusal names what is wrong and what to send */
    CHECK(mk_parse_recipe("1,2,3", PAL17, &r, &why) == -1 && strstr(why, "13 part ids") != NULL);
    CHECK(mk_parse_recipe("1,2,3,4,5,6,7,8,9,10,11,12,13,14", PAL17, &r, &why) == -1 && strstr(why, "more than 13") != NULL);
    CHECK(mk_parse_recipe("1,2,3,4,5,6,7,8,9,10,11,12,256", PAL17, &r, &why) == -1 && strstr(why, "0 to 255") != NULL);
    CHECK(mk_parse_recipe("1,2,3,4,5,6,7,8,9,10,11,12,x", PAL17, &r, &why) == -1 && strstr(why, "0 to 255") != NULL);
    CHECK(mk_parse_recipe(IDS13, "238c93", &r, &why) == -1 && strstr(why, "17 colors") != NULL);
    CHECK(mk_parse_recipe(IDS13, "zz8c93,0f242d,1b6d73,fbf8f2,2d4f8f,171321,ffffff,0b2d2f,0a2729,ff8fa3,fffaf0,70b4b9,bddcdf,ffd9a0,134d51,f4efe4,9ccbce", &r, &why) == -1 && strstr(why, "six hex") != NULL);
    CHECK(mk_parse_recipe(IDS13, "238c9,0f242d,1b6d73,fbf8f2,2d4f8f,171321,ffffff,0b2d2f,0a2729,ff8fa3,fffaf0,70b4b9,bddcdf,ffd9a0,134d51,f4efe4,9ccbce", &r, &why) == -1 && strstr(why, "six hex") != NULL);
    CHECK(mk_parse_recipe(IDS13, "238c93,0f242d,1b6d73,fbf8f2,2d4f8f,171321,ffffff,0b2d2f,0a2729,ff8fa3,fffaf0,70b4b9,bddcdf,ffd9a0,134d51,f4efe4,9ccbce,000000", &r, &why) == -1 && strstr(why, "more than 17") != NULL);
    /* the plain head (id 1) and no head draw at full size; an object head (id 2 and up) draws the layers after it at 92 percent */
    CHECK(mk_group_pct(&r) == 92);                                  /* IDS13 has head part 7 */
    r.ids[MPP_SH_HEAD] = 1; CHECK(mk_group_pct(&r) == 100);
    r.ids[MPP_SH_HEAD] = 0; CHECK(mk_group_pct(&r) == 100);
    r.ids[MPP_SH_HEAD] = 2; CHECK(mk_group_pct(&r) == MK_HEADED_PCT);
    /* boot-loop safety: a recipe that began composing and never finished is dropped; a crash boot does not compose; only a clean boot composes */
    CHECK(mk_boot_decision(0, 0, 0) == MK_BOOT_NOTHING && mk_boot_decision(0, 1, 1) == MK_BOOT_NOTHING);
    CHECK(mk_boot_decision(1, 0, 0) == MK_BOOT_COMPOSE);
    CHECK(mk_boot_decision(1, 0, 1) == MK_BOOT_SKIP_CRASH);
    CHECK(mk_boot_decision(1, 1, 0) == MK_BOOT_DROP_PENDING && mk_boot_decision(1, 1, 1) == MK_BOOT_DROP_PENDING);
    /* frame names are owned by the kit renderer. */
    CHECK(strcmp(MK_FRAME_NAME[0], "neutral") == 0 && strcmp(MK_FRAME_NAME[1], "happy") == 0);
    /* poses: each state is a kit pose; speaking keeps neutral eyes and takes the happy mouth */
    uint8_t poses[MPP_SHELVES];
    mk_poses(0, poses); CHECK(poses[MPP_SH_EYES] == 0 && poses[MPP_SH_MOUTH] == 0 && poses[MPP_SH_BROWS] == 0);
    mk_poses(1, poses); CHECK(poses[MPP_SH_EYES] == 1 && poses[MPP_SH_MOUTH] == 1);
    mk_poses(2, poses); CHECK(poses[MPP_SH_EYES] == 2 && poses[MPP_SH_MOUTH] == 2);
    mk_poses(3, poses); CHECK(poses[MPP_SH_EYES] == 4 && poses[MPP_SH_MOUTH] == 4);
    mk_poses(4, poses); CHECK(poses[MPP_SH_EYES] == 0 && poses[MPP_SH_MOUTH] == 1 && poses[MPP_SH_HAT] == 0);
    static const uint8_t expected[12][MPP_SHELVES] = {
        {0},
        {1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1},
        {2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2},
        {4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4},   /* 3 sleepy */
        {0, 0, 6}, {6, 3, 12},                          /* 4 speaking, 5 listening */
        {3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3},   /* 6 surprised */
        {0, 7, 5}, {5},
        {4, 4, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 5},
        {7, 2, 5, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 6},
        {5}
    };
    /* Patch SF241: a row belongs to the frame of its name (the unit's frame order, not the playground order). */
    {
        static const struct { const char* name; int frame; uint8_t eyes, brows, mouth, props; } named[] = {
            {"neutral", 0, 0, 0, 0, 0}, {"happy", 1, 1, 1, 1, 1}, {"thinking", 2, 2, 2, 2, 2}, {"sleepy", 3, 4, 4, 4, 4}, {"speaking", 4, 0, 0, 6, 0},
            {"listening", 5, 6, 3, 12, 0}, {"surprised", 6, 3, 3, 3, 3}, {"muted", 7, 0, 7, 5, 0}, {"camera_off", 8, 5, 0, 0, 0}, {"quiet", 9, 4, 4, 4, 5},
            {"error", 10, 7, 2, 5, 6}, {"blink", 11, 5, 0, 0, 0},
        };
        for (unsigned i = 0; i < sizeof(named) / sizeof(named[0]); i++) {
            const int frame = mem_frame_by_name(named[i].name);
            CHECK(frame == named[i].frame);
            CHECK(strcmp(MK_ALL_FRAME_NAME[frame], named[i].name) == 0);
            mk_frame_poses(frame, poses);
            CHECK(poses[MPP_SH_EYES] == named[i].eyes && poses[MPP_SH_BROWS] == named[i].brows && poses[MPP_SH_MOUTH] == named[i].mouth && poses[MPP_SH_PROPS] == named[i].props);
        }
        mk_frame_poses(mem_frame_by_name("sleepy"), poses);     for (int s = 0; s < MPP_SHELVES; s++) CHECK(poses[s] == 4);
        mk_frame_poses(mem_frame_by_name("surprised"), poses);  for (int s = 0; s < MPP_SHELVES; s++) CHECK(poses[s] == 3);
    }
    CHECK(MK_ALL_FRAMES == 12 + MEM_COUNT);
    /* Patch SF241: shown by name, each frame draws its own pose. The eyes of pose i are wider than those of pose i - 1: sleepy is pose 4, surprised pose 3, speaking and
     * neutral pose 0, listening pose 6 (the kit has none, so pose 0), happy pose 1 and thinking pose 2. */
    {
        uint8_t bytes[MPP_HDR_BYTES + MPP_ENTRY_BYTES + MPP_PART_HDR + 6 * 4 + 6 * 14];
        mpp_pack_t pack;
        mk_recipe_t recipe;
        const char* why2 = "";
        const unsigned n = make_width_kit(bytes);
        CHECK(mpp_parse(bytes, n, &pack) == MPP_OK);
        CHECK(mk_parse_recipe("1,0,0,0,0,0,0,0,0,0,0,0,0", PAL17, &recipe, &why2) == 0);
        #define AREA(name) eye_area_of_frame(&pack, &recipe, mem_frame_by_name(name))
        const int a0 = AREA("neutral");
        CHECK(a0 > 0);
        CHECK(AREA("speaking") == a0 && AREA("listening") == a0);              /* poses 0 and 6 (the kit has no pose 6: pose 0) */
        CHECK(AREA("happy") > a0 && AREA("thinking") > AREA("happy"));         /* poses 1 and 2 */
        CHECK(AREA("surprised") > AREA("thinking"));                           /* pose 3 */
        CHECK(AREA("sleepy") > AREA("surprised"));                             /* pose 4: wider than pose 3, so the two cannot be swapped */
    }
    for (int i = 0; i < 12; i++) {
        CHECK(MK_ALL_FRAME_NAME[i] != NULL && MK_ALL_FRAME_NAME[i][0] != '\0');
        mk_frame_poses(i, poses);
        CHECK(memcmp(poses, expected[i], MPP_SHELVES) == 0);
    }
    for (int i = 12; i < MK_ALL_FRAMES; ++i) {
        CHECK(MK_ALL_FRAME_NAME[i] != NULL && MK_ALL_FRAME_NAME[i][0] != '\0');
        mk_frame_poses(i, poses);
    }
    mk_frame_poses(15, poses); CHECK(poses[MPP_SH_EYES] == 13 && poses[MPP_SH_BROWS] == 6 && poses[MPP_SH_MOUTH] == 15 && poses[MPP_SH_PROPS] == 7);
    mk_frame_poses(mem_frame_by_name("crying_tear2"), poses); CHECK(poses[MPP_SH_PROPS] == 14);
    mk_frame_poses(-1, poses); CHECK(memcmp(poses, expected[0], MPP_SHELVES) == 0);
    mk_frame_poses(MK_ALL_FRAMES, poses); CHECK(memcmp(poses, expected[0], MPP_SHELVES) == 0);
    /* The twelve-frame renderer changes the closed-eye frame only inside the eyes. */
    {
        uint8_t bytes[MPP_HDR_BYTES + MPP_ENTRY_BYTES + MPP_PART_HDR + 6 * 4 + 6 * 14];
        mpp_pack_t pack;
        mk_recipe_t recipe;
        const char* why = "";
        static uint16_t neutral[MPP_FACE_W * MPP_FACE_H], blink[MPP_FACE_W * MPP_FACE_H];
        const unsigned n = make_blink_kit(bytes);
        CHECK(mpp_parse(bytes, n, &pack) == MPP_OK);
        CHECK(mk_parse_recipe("1,0,0,0,0,0,0,0,0,0,0,0,0", PAL17, &recipe, &why) == 0);
        CHECK(mk_render_frame_all(&pack, &recipe, 0, neutral) == 1);
        CHECK(mk_render_frame_all(&pack, &recipe, 11, blink) == 1);
        unsigned changed = 0;
        for (unsigned i = 0; i < MPP_FACE_W * MPP_FACE_H; i++) {
            if (neutral[i] == blink[i]) continue;
            const unsigned x = i % MPP_FACE_W, y = i / MPP_FACE_W;
            CHECK(x >= 50 && x < 150 && y >= 70 && y < 150);
            changed++;
        }
        CHECK(changed > 0);
    }
    /* Patch SF192: the per-eye pose table, the tint parser and the tinted angry frame. */
    {
        uint8_t a[MPP_SHELVES], b[MPP_SHELVES];
        for (int f = -1; f <= MK_ALL_FRAMES; f++) {   /* no emotion names a second pose except winking: every other frame is the same on both sides */
            mk_frame_poses(f, a);
            mk_frame_poses_b(f, b);
            if (f == mem_frame_by_name("winking")) continue;
            CHECK(memcmp(a, b, MPP_SHELVES) == 0);
        }
        const int wink = mem_frame_by_name("winking");
        CHECK(wink > 0);
        mk_frame_poses(wink, a); mk_frame_poses_b(wink, b);
        CHECK(a[MPP_SH_EYES] == 1 && b[MPP_SH_EYES] == 5 && a[MPP_SH_BROWS] == b[MPP_SH_BROWS] && a[MPP_SH_MOUTH] == b[MPP_SH_MOUTH]);
        mk_frame_poses(mem_frame_by_name("confused"), a); mk_frame_poses_b(mem_frame_by_name("confused"), b);
        CHECK(a[MPP_SH_BROWS] == 8 && b[MPP_SH_BROWS] == 8);   /* confused keeps its pose 8 brows on both sides */
        for (int i = 0; i < MEM_COUNT; i++) CHECK(MEM_FRAMES[i].brow_dy == 0 && MEM_FRAMES[i].brow_tilt == 0);   /* no emotion moves a brow alone yet */

        mk_tint_t t;
        const char* why = "";
        CHECK(mk_parse_tint("sig=ff7043,white=ffb199", &t, &why) == 0 && t.slot_set == ((1u << 12) | (1u << 3)) && t.rgb[12] == mk_rgb565(0xff7043) && t.rgb[3] == mk_rgb565(0xffb199));
        CHECK(mk_parse_tint("circ=ABCDEF", &t, &why) == 0 && t.slot_set == (1u << 16) && t.rgb[16] == mk_rgb565(0xabcdef));
        CHECK(mk_parse_tint("", &t, &why) == -1 && strstr(why, "empty") != NULL && strstr(why, "sig=ff7043") != NULL);
        CHECK(mk_parse_tint(NULL, &t, &why) == -1);
        CHECK(mk_parse_tint("sky=ff7043", &t, &why) == -1 && strstr(why, "slot name") != NULL);
        CHECK(mk_parse_tint("Sig=ff7043", &t, &why) == -1 && strstr(why, "lower case") != NULL);   /* slot names are case sensitive */
        CHECK(mk_parse_tint("sig=ff70", &t, &why) == -1 && strstr(why, "six hex digits") != NULL);
        CHECK(mk_parse_tint("sig=ff7043zz", &t, &why) == -1);
        CHECK(mk_parse_tint("sig=gg7043", &t, &why) == -1);
        CHECK(mk_parse_tint("sig=ff7043,sig=ffffff", &t, &why) == -1 && strstr(why, "twice") != NULL);
        CHECK(mk_parse_tint("sig", &t, &why) == -1 && mk_parse_tint("sig=ff7043,", &t, &why) == -1 && mk_parse_tint("=ff7043", &t, &why) == -1);
        CHECK(mk_frame_variant(mem_frame_by_name("angry")) == 1 && mk_frame_variant(0) == 0 && mk_frame_variant(mem_frame_by_name("sad")) == 0 && mk_frame_variant(-1) == 0);
        mk_variant_defaults(1, &t);
        CHECK(t.slot_set == ((1u << 12) | (1u << 3)) && t.rgb[12] == mk_rgb565(0xff7043) && t.rgb[3] == mk_rgb565(0xffb199));

        uint8_t bytes[MPP_HDR_BYTES + MPP_ENTRY_BYTES + MPP_PART_HDR + 6 * 4 + 6 * 14];
        mpp_pack_t pack;
        mk_recipe_t recipe;
        static uint16_t plain[MPP_FACE_W * MPP_FACE_H], tinted[MPP_FACE_W * MPP_FACE_H], other[MPP_FACE_W * MPP_FACE_H], again[MPP_FACE_W * MPP_FACE_H];
        const unsigned n = make_blink_kit(bytes);
        CHECK(mpp_parse(bytes, n, &pack) == MPP_OK);
        CHECK(mk_parse_recipe("1,0,0,0,0,0,0,0,0,0,0,0,0", PAL17, &recipe, &why) == 0);
        const int angry = mem_frame_by_name("angry");
        CHECK(mk_render_frame_all(&pack, &recipe, angry, plain) == 1);
        CHECK(mk_render_frame_tint(&pack, &recipe, angry, again, NULL) == 1 && memcmp(plain, again, sizeof(plain)) == 0);   /* no tint: the recipe palette unchanged */
        CHECK(mk_parse_tint("sig=ff7043,white=ffb199", &t, &why) == 0);
        CHECK(mk_render_frame_tint(&pack, &recipe, angry, tinted, &t) == 1);
        unsigned differs = 0, bad = 0;
        for (unsigned i = 0; i < MPP_FACE_W * MPP_FACE_H; i++) {
            if (plain[i] == tinted[i]) continue;
            differs++;
            if (!(plain[i] == recipe.pal[3] && tinted[i] == t.rgb[3])) bad++;   /* only pixels drawn in the white slot change, and to the tint's white */
        }
        CHECK(differs > 0 && bad == 0);
        mk_parse_tint("sig=ff7043", &t, &why);   /* a slot this face does not draw with changes nothing */
        CHECK(mk_render_frame_tint(&pack, &recipe, angry, again, &t) == 1 && memcmp(plain, again, sizeof(plain)) == 0);
        mk_parse_tint("white=ffb199", &t, &why);   /* a frame that is not angry ignores the tint */
        CHECK(mk_render_frame_all(&pack, &recipe, 0, other) == 1 && mk_render_frame_tint(&pack, &recipe, 0, again, &t) == 1 && memcmp(other, again, sizeof(other)) == 0);
        mk_parse_tint("bg=000000", &t, &why);   /* the backdrop takes the tint too */
        CHECK(mk_render_frame_tint(&pack, &recipe, angry, again, &t) == 1 && again[0] == mk_rgb565(0) && plain[0] != again[0]);
    }
    if (failures) { printf("%d failure(s)\n", failures); return 1; }
    printf("kit core: all passed\n");
    return 0;
}
