/* SPDX-License-Identifier: MIT
 * Draws one face from a kit pack with the firmware's own parts core (maipai_parts_core.h, patch SF168) and writes a PPM.
 * usage: face_kit_render PACK OUT.ppm GROUP_PCT POSES(14 numbers, comma separated) IDS PALETTE
 * The header is not in this repo: face_kit_render.py takes it from the SF168 patch (or MAIPAI_PARTS_CORE). */
#include <stdio.h>
#include <stdlib.h>
#include "maipai_parts_core.h"

static int parse_list(const char* s, unsigned* out, int max)
{
    int n = 0;
    while (*s && n < max) {
        out[n++] = (unsigned)strtoul(s, (char**)&s, 10);
        if (*s == ',') s++;
    }
    return n;
}

int main(int argc, char** argv)
{
    if (argc != 7) { fprintf(stderr, "usage: face_kit_render PACK OUT.ppm GROUP_PCT POSES IDS PALETTE\n"); return 2; }
    FILE* f = fopen(argv[1], "rb");
    if (!f) { fprintf(stderr, "cannot open the pack %s\n", argv[1]); return 2; }
    static uint8_t pack[70000];
    const size_t len = fread(pack, 1, sizeof pack, f);
    fclose(f);
    mpp_pack_t pk;
    const int rc = mpp_parse(pack, (uint32_t)len, &pk);
    if (rc != MPP_OK) { fprintf(stderr, "pack refused: %s\n", MPP_ERR_EN[rc]); return 3; }
    unsigned idsu[14] = {0}, posesu[14] = {0}, pal32[17] = {0};
    if (parse_list(argv[4], posesu, 14) != 14 || parse_list(argv[5], idsu, 14) != 14 || parse_list(argv[6], pal32, 17) != 17) { fprintf(stderr, "poses and ids need 14 numbers and the palette 17\n"); return 2; }
    uint8_t ids[14], poses[14];
    uint16_t pal[17];
    for (int i = 0; i < 14; i++) { ids[i] = (uint8_t)idsu[i]; poses[i] = (uint8_t)posesu[i]; }
    for (int i = 0; i < 17; i++) pal[i] = (uint16_t)pal32[i];
    static uint16_t px[MPP_FACE_W * MPP_FACE_H];
    for (int i = 0; i < MPP_FACE_W * MPP_FACE_H; i++) px[i] = pal[1];
    mpp_canvas_t cv = {px, MPP_FACE_W, MPP_FACE_W, MPP_FACE_H};
    const int n = mpp_compose(&pk, ids, poses, NULL, atoi(argv[3]), &cv, pal);
    if (n < 0) { fprintf(stderr, "compose failed: %s\n", MPP_ERR_EN[MPP_E_MISSING]); return 4; }
    FILE* o = fopen(argv[2], "wb");
    fprintf(o, "P6\n%d %d\n255\n", MPP_FACE_W, MPP_FACE_H);
    for (int i = 0; i < MPP_FACE_W * MPP_FACE_H; i++) {
        const uint16_t v = px[i];
        const unsigned r = (v >> 11) & 31, g = (v >> 5) & 63, b = v & 31;
        fputc((int)((r << 3) | (r >> 2)), o);
        fputc((int)((g << 2) | (g >> 4)), o);
        fputc((int)((b << 3) | (b >> 2)), o);
    }
    fclose(o);
    return 0;
}
