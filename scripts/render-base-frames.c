/* Render the default kit's first frames with the firmware renderer. */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include "maipai_kit_core.h"
#include "maipai_kitface_core.h"
#include "maipai_rle16_core.h"

static int read_file(const char *path, uint8_t **data, size_t *len)
{
    FILE *f = fopen(path, "rb");
    long size;
    if (f == NULL || fseek(f, 0, SEEK_END) != 0 || (size = ftell(f)) <= 0 || fseek(f, 0, SEEK_SET) != 0) return -1;
    *data = (uint8_t *)malloc((size_t)size);
    if (*data == NULL || fread(*data, 1, (size_t)size, f) != (size_t)size) return -1;
    fclose(f);
    *len = (size_t)size;
    return 0;
}

int main(int argc, char **argv)
{
    if (argc != 7) {
        fprintf(stderr, "usage: render-base-frames PACK IDS PALETTE OUTPUT_NEUTRAL OUTPUT_BLINK OUTPUT_SLEEPY\n");
        return 2;
    }
    uint8_t *bytes = NULL;
    size_t size = 0;
    if (read_file(argv[1], &bytes, &size) != 0) { fprintf(stderr, "cannot read pack\n"); return 2; }
    mpp_pack_t pack;
    mk_recipe_t recipe;
    const char *why = "";
    uint16_t *canvas = (uint16_t *)malloc(MPP_FACE_W * MPP_FACE_H * sizeof(uint16_t));
    uint8_t *encoded = (uint8_t *)malloc(RLE16_WORST_BYTES(MPP_FACE_W, MPP_FACE_H));
    if (canvas == NULL || encoded == NULL || mk_parse_recipe(argv[2], argv[3], &recipe, &why) != 0 || mpp_parse(bytes, size, &pack) != MPP_OK) {
        fprintf(stderr, "cannot parse pack or recipe: %s\n", why); return 2;
    }
    const int frames[3] = {MKF_NEUTRAL, MKF_BLINK, MKF_SLEEPY};
    for (int i = 0; i < 3; ++i) {
        if (mk_render_frame_all(&pack, &recipe, frames[i], canvas) < 0) { fprintf(stderr, "firmware renderer rejected frame %d\n", frames[i]); return 2; }
        size_t n = rle16_encode(canvas, MPP_FACE_W, MPP_FACE_H, encoded, RLE16_WORST_BYTES(MPP_FACE_W, MPP_FACE_H));
        FILE *out = fopen(argv[4 + i], "wb");
        if (n == 0 || out == NULL || fwrite(encoded, 1, n, out) != n) {
            fprintf(stderr, "cannot write rendered frame\n"); return 2;
        }
        fclose(out);
    }
    free(encoded); free(canvas); free(bytes);
    return 0;
}
