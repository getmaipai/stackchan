/* Host test for the kit face layers (patch SF228b): the background plus the seven layers laid in order equal the whole frame, byte for byte.
 * cc -std=gnu99 -Wall -Wextra -Werror -I<dir with the headers>. The pack is the test fixture kit (host/tests/golden/face-kit/kit.mpk2, read relative to this file). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "maipai_kitlayer_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

static uint8_t pack_bytes[MPP_MAX_PACK];
static uint16_t full[MPP_FACE_W * MPP_FACE_H], laid[MPP_FACE_W * MPP_FACE_H];
static uint8_t sprite[MPP_FACE_W * MPP_FACE_H * 3];

static unsigned read_pack(const char* source_file)
{
    char path[1024];
    snprintf(path, sizeof(path), "%s", source_file);
    char* slash = strrchr(path, '/');
    if (slash == NULL) snprintf(path, sizeof(path), "../golden/face-kit/kit.mpk2");
    else snprintf(slash + 1, sizeof(path) - (size_t)(slash + 1 - path), "../golden/face-kit/kit.mpk2");
    FILE* f = fopen(path, "rb");
    if (f == NULL) { printf("FAIL: the fixture kit %s is missing. Restore host/tests/golden/face-kit/kit.mpk2.\n", path); return 0; }
    const unsigned n = (unsigned)fread(pack_bytes, 1, sizeof(pack_bytes), f);
    fclose(f);
    return n;
}

#include "kitlayer_recipes.h"   /* generated from recipes.json: python3 -c over recipes, friends and calm, ids plus the palette565 or the named palette */

static uint16_t scratch_px[MPP_FACE_W * MPP_FACE_H];
static uint8_t scratch_alpha[MPP_FACE_W * MPP_FACE_H];

int main(int argc, char** argv)
{
    (void)argc; (void)argv;
    /* the layer table and the pure rules */
    {
        CHECK(MKL_LAYERS == 10 && MKL_BG == 0 && MKL_EYE_L < MKL_EYE_R && MKL_EYE_R < MKL_FRONT && MKL_FRONT < MKL_BROW_L && MKL_PROPS < MKL_EYE_L);   /* the stacking order */
        CHECK(MKL_BG < MKL_TOP && MKL_TOP < MKL_PROPS && MKL_PROPS < MKL_CHEEKS && MKL_CHEEKS < MKL_EYE_L && mkl_shelf(MKL_TOP) == MPP_SH_TOP && mkl_shelf(MKL_CHEEKS) == MPP_SH_CHEEKS);   /* patch SF258b: hair and cheeks under the eyes, in the playground's order */
        CHECK(mkl_shelf(MKL_FRONT) == MPP_SH_GLASSES && mkl_shelf(MKL_BG) == -1 && mkl_shelf(MKL_LAYERS) == -1);
        mkl_boxes_t bx;
        memset(&bx, 0, sizeof(bx));
        bx.b[MKL_MOUTH].w = 100; bx.b[MKL_MOUTH].h = 50;
        CHECK(mkl_sprite_bytes(&bx, MKL_MOUTH) == 15000 && mkl_sprite_bytes(&bx, MKL_EYE_L) == 0 && mkl_sprite_bytes(&bx, MKL_BG) == 0 && mkl_sprite_bytes(&bx, MKL_LAYERS) == 0);
        int pose, pose_b;
        mkl_poses(11, MKL_EYE_L, &pose, &pose_b); CHECK(pose == 5);
        mkl_poses(11, MKL_FRONT, &pose, &pose_b); CHECK(pose == 0 && pose_b == 0);   /* the front layer is static */
        mkl_poses(0, MKL_MOUTH, &pose, &pose_b); CHECK(pose == 0 && pose_b == 0);
        CHECK(mkl_key(5, 1) == (5u | (1u << 8)));
        CHECK(mkl_frame_layerable(0) && mkl_frame_layerable(11) && !mkl_frame_layerable(1) && !mkl_frame_layerable(-1) && !mkl_frame_layerable(MK_ALL_FRAMES));
        /* Patch SF238: the states 1 to 4 may be tried (the pixel check decides); a palette variant (angry), a lone brow shift and a bad frame may not */
        CHECK(mkl_frame_candidate(0) && mkl_frame_candidate(1) && mkl_frame_candidate(4) && mkl_frame_candidate(11) && !mkl_frame_candidate(-1) && !mkl_frame_candidate(MK_ALL_FRAMES));
        CHECK(!mkl_frame_candidate(mem_frame_by_name("angry")));
    }
    /* Patch SF228d: the unit's first check buffer was 320 * 240 bytes, but one props window over all poses is 250 by 213 pixels (159,750 bytes) and the Atlas
     * glasses are 214 by 86. The scratch must be the largest sprite of the recipe, whatever its size. */
    {
        mkl_boxes_t at;
        memset(&at, 0, sizeof(at));
        at.b[MKL_PROPS].w = 250; at.b[MKL_PROPS].h = 213;
        at.b[MKL_EYE_L].w = 74; at.b[MKL_EYE_L].h = 68; at.b[MKL_EYE_R].w = 74; at.b[MKL_EYE_R].h = 68;
        at.b[MKL_FRONT].w = 214; at.b[MKL_FRONT].h = 86;
        at.b[MKL_BROW_L].w = 64; at.b[MKL_BROW_L].h = 46; at.b[MKL_MOUTH].w = 92; at.b[MKL_MOUTH].h = 66;
        CHECK(mkl_sprite_bytes(&at, MKL_EYE_L) == 74u * 68u * 3u && mkl_sprite_bytes(&at, MKL_FRONT) == 214u * 86u * 3u);
        CHECK(mkl_scratch_bytes(&at) == 250u * 213u * 3u && mkl_scratch_bytes(&at) > (unsigned)(MPP_FACE_W * MPP_FACE_H));   /* the old fixed buffer was too small */
        mkl_boxes_t none;
        memset(&none, 0, sizeof(none));
        CHECK(mkl_scratch_bytes(&none) > 0);
    }
    const unsigned n = read_pack(__FILE__);
    mpp_pack_t pk;
    CHECK(n > 0 && mpp_parse(pack_bytes, n, &pk) == MPP_OK);
    if (failures) return 1;

    /* every recipe of the fixture (Oval, Atlas with its glasses, the others): the tight windows, then the background plus the layers equal the whole frame */
    int base_equal = 0, frames_overlap = 0, neutral_overlap = 0;
    int recipes = 0, with_front = 0, with_brows = 0, with_props = 0, frames_checked = 0, frames_whole = 0;
    unsigned worst_bytes = 0;
    const char* worst_name = "";
    for (unsigned ri = 0; ri < sizeof(KL_RECIPES) / sizeof(KL_RECIPES[0]); ri++) {
        mk_recipe_t r;
        memset(&r, 0, sizeof(r));
        memcpy(r.ids, KL_RECIPES[ri].ids, MPP_SHELVES);
        memcpy(r.pal, KL_RECIPES[ri].pal, sizeof(r.pal));
        mkl_boxes_t bx;
        if (mkl_fit(&pk, &r, &bx, scratch_px, scratch_alpha) < 0) { printf("FAIL recipe %s: the fixture kit lacks one of its parts\n", KL_RECIPES[ri].name); failures++; continue; }
        recipes++;
        unsigned total = 0;
        for (int l = 0; l < MKL_LAYERS; l++) {
            const mkl_box_t b = bx.b[l];
            CHECK(b.w >= 0 && b.h >= 0 && b.x >= 0 && b.y >= 0 && b.x + b.w <= MPP_FACE_W && b.y + b.h <= MPP_FACE_H);
            total += mkl_sprite_bytes(&bx, l);
        }
        if (total > worst_bytes) { worst_bytes = total; worst_name = KL_RECIPES[ri].name; }
        with_front += bx.b[MKL_FRONT].w > 0;
        with_brows += bx.b[MKL_BROW_L].w > 0 && bx.b[MKL_BROW_R].w > 0;
        with_props += bx.b[MKL_PROPS].w > 0;
        CHECK((r.ids[MPP_SH_GLASSES] != 0) == (bx.b[MKL_FRONT].w > 0));   /* glasses in the recipe: a front layer, and none without */
        int shown = 0;
        const int strict = strcmp(KL_RECIPES[ri].name, "atlas") == 0 || strcmp(KL_RECIPES[ri].name, "calm-oval") == 0 || strcmp(KL_RECIPES[ri].name, "iris") == 0;
        for (int frame = 0; frame < MK_ALL_FRAMES; frame++) {
            if (!mkl_frame_layerable(frame)) { frames_whole++; continue; }
            const int diff = mkl_diff_frame(&pk, &r, &bx, frame, full, laid, sprite);
            CHECK(diff >= 0);
            if (diff == 0) { frames_checked++; shown++; if (frame <= 11) base_equal++; continue; }
            frames_overlap++;   /* a shelf drawn after a layer overlaps it (hat over the mouth, cheeks under the mood marks): the unit shows this frame whole */
            if (strict) { printf("FAIL recipe %s frame %d (%s): the layers differ from the whole frame in %d pixels\n", KL_RECIPES[ri].name, frame, MK_ALL_FRAME_NAME[frame], diff); failures++; }
            else if (frame == 0) {   /* patch SF258b: a recipe that shows whole at rest cannot drift; only these known ones may (a hat, band, phones, goggles, facial hair or the glow overlap a layer) */
                static const char* const kKnownWhole[] = {"sample-cap-kite", "sample-acorn-band", "sample-hex-phones", "sample-jelly-goggles", "sample-gentleman", "calm-glow"};
                int known = 0;
                for (unsigned k = 0; k < sizeof(kKnownWhole) / sizeof(kKnownWhole[0]); k++) known |= strcmp(kKnownWhole[k], KL_RECIPES[ri].name) == 0;
                if (!known) { printf("FAIL recipe %s shows whole at rest, so it cannot drift: layer the shelf that overlaps (diff %d pixels) or list it as known\n", KL_RECIPES[ri].name, diff); failures++; }
                neutral_overlap++;
            }
        }
        CHECK(!strict || shown >= 3);
    }
    /* Patch SF261: a live face (Big eyes, tall eyes, sprite faces) lays the background of mkl_render_bg_x(live), the hair and cheeks, then one front sprite of the glasses, nose
     * and facial hair, then the moving parts. At rest that equals the whole frame for every recipe whose decor is split, and a recipe with a hat, neck piece or phones keeps
     * its glasses in the background (a live face used to lose its glasses). Also the front sprite is none exactly when the recipe has none of the three. */
    {
        int live_split = 0, live_front = 0, live_bg_glasses = 0;
        static uint16_t canvas[MPP_FACE_W * MPP_FACE_H], whole[MPP_FACE_W * MPP_FACE_H];
        for (unsigned ri = 0; ri < sizeof(KL_RECIPES) / sizeof(KL_RECIPES[0]); ri++) {
            mk_recipe_t r;
            memset(&r, 0, sizeof(r));
            memcpy(r.ids, KL_RECIPES[ri].ids, MPP_SHELVES);
            memcpy(r.pal, KL_RECIPES[ri].pal, sizeof(r.pal));
            mkl_boxes_t bx;
            if (mkl_fit(&pk, &r, &bx, scratch_px, scratch_alpha) < 0) continue;
            mkl_box_t fb;
            CHECK(mkl_fit_front(&pk, &r, &fb, scratch_px, scratch_alpha) >= 0);
            const int has3 = r.ids[MPP_SH_GLASSES] != 0 || r.ids[MPP_SH_NOSE] != 0 || r.ids[MPP_SH_FACIAL] != 0;
            if (!mkl_split_decor(&r)) {
                CHECK(fb.w == 0 && fb.h == 0);   /* a hat, neck piece or phones over them: they stay in the background */
                CHECK(mkl_render_bg_x(&pk, &r, canvas, 1) >= 0 && mk_render_frame_all(&pk, &r, 0, whole) >= 0);
                if (r.ids[MPP_SH_GLASSES] != 0) {
                    uint16_t* no_glasses = (uint16_t*)malloc(sizeof(canvas));
                    mk_recipe_t g = r;
                    g.ids[MPP_SH_GLASSES] = 0;
                    CHECK(no_glasses != NULL && mkl_render_bg_x(&pk, &g, no_glasses, 1) >= 0);
                    CHECK(memcmp(canvas, no_glasses, sizeof(canvas)) != 0);   /* the glasses are in the live background */
                    live_bg_glasses++;
                    free(no_glasses);
                }
                continue;
            }
            live_split++;
            CHECK((fb.w > 0) == has3);
            if (!has3) continue;
            live_front++;
            CHECK(mkl_render_bg_x(&pk, &r, canvas, 1) >= 0);
            mkl_boxes_t lb = bx;   /* every moving layer at the neutral frame, the front sprite from mkl_fit_front */
            lb.b[MKL_FRONT] = fb;
            static const int ORDER[] = {MKL_TOP, MKL_PROPS, MKL_CHEEKS, MKL_EYE_L, MKL_EYE_R, MKL_FRONT, MKL_BROW_L, MKL_BROW_R, MKL_MOUTH};
            for (unsigned k = 0; k < sizeof(ORDER) / sizeof(ORDER[0]); k++) {
                const int l = ORDER[k];
                if (lb.b[l].w <= 0) continue;
                if (l == MKL_FRONT) { CHECK(mkl_render_front(&pk, &r, &fb, sprite) > 0); }
                else { int pose, pose_b; mkl_poses(0, l, &pose, &pose_b); CHECK(mkl_render_sprite(&pk, &r, &lb, l, pose, pose_b, sprite) >= 0); }
                mkl_lay(canvas, &lb, l, sprite);
            }
            CHECK(mk_render_frame_all(&pk, &r, 0, whole) >= 0);
            int diff = 0;
            for (int i = 0; i < MPP_FACE_W * MPP_FACE_H; i++) diff += canvas[i] != whole[i];
            if (diff != 0) { printf("FAIL recipe %s: the live layers differ from the whole frame in %d pixels at rest\n", KL_RECIPES[ri].name, diff); failures++; }
        }
        CHECK(live_split > 20 && live_front >= 10 && live_bg_glasses >= 1);
        printf("live front sprite: %d recipes split, %d with glasses, nose or facial hair equal the whole frame, %d keep glasses in the background\n", live_split, live_front, live_bg_glasses);
    }
    /* Atlas through the check with a buffer of exactly mkl_scratch_bytes (plus a canary): nothing is written past it, and the frame still checks equal. */
    {
        mk_recipe_t r;
        memset(&r, 0, sizeof(r));
        for (unsigned ri = 0; ri < sizeof(KL_RECIPES) / sizeof(KL_RECIPES[0]); ri++) {
            if (strcmp(KL_RECIPES[ri].name, "atlas") != 0) continue;
            memcpy(r.ids, KL_RECIPES[ri].ids, MPP_SHELVES);
            memcpy(r.pal, KL_RECIPES[ri].pal, sizeof(r.pal));
        }
        mkl_boxes_t bx;
        CHECK(mkl_fit(&pk, &r, &bx, scratch_px, scratch_alpha) == 0);
        const unsigned need = mkl_scratch_bytes(&bx);
        CHECK(need > (unsigned)(MPP_FACE_W * MPP_FACE_H) && bx.b[MKL_FRONT].w > 0 && bx.b[MKL_EYE_L].w > 0);   /* the Atlas props window alone outgrows 320 * 240 bytes */
        uint8_t* exact = (uint8_t*)malloc(need + 64u);
        CHECK(exact != NULL);
        if (exact != NULL) {
            memset(exact, 0xA5, need + 64u);
            CHECK(mkl_diff_frame(&pk, &r, &bx, 0, full, laid, exact) == 0);
            for (unsigned i = need; i < need + 64u; i++) CHECK(exact[i] == 0xA5);
            free(exact);
        }
    }
    CHECK(recipes == (int)(sizeof(KL_RECIPES) / sizeof(KL_RECIPES[0])));
    CHECK(with_front > 0 && with_brows > 0 && with_props > 0);   /* the fixture exercises glasses, brows and props */
    CHECK(base_equal > 100);   /* most recipes layer at rest and on blink */
    CHECK(worst_bytes <= MKL_SPRITE_BUDGET * 2u);                /* each layer holds at most two sprites (neutral and blink poses) */
    CHECK(mkl_render_sprite(&pk, &(mk_recipe_t){{0}, {0}}, &(mkl_boxes_t){{{0, 0, 0, 0}}}, MKL_EYE_L, 0, 0, NULL) == 0);
    if (failures == 0) printf("kitlayer ok: %d recipes (%d with glasses, %d with brows), %d frames equal, %d overlap (%d recipes at neutral), %d frames shown whole, largest sprite set %u bytes (%s)\n", recipes, with_front, with_brows, frames_checked, frames_overlap, neutral_overlap, frames_whole, worst_bytes, worst_name);
    return failures ? 1 : 0;
}
