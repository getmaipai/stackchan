#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "maipai_rle16_core.h"

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "CHECK failed at %s:%d: %s\n", __FILE__, __LINE__, #x); return 1; } } while (0)

int main(void)
{
    static uint16_t flat[160 * 120], art[320 * 240], decoded[320 * 240];
    size_t cap = RLE16_WORST_BYTES(320, 240);
    uint8_t* blob = (uint8_t*)malloc(cap);
    CHECK(blob != NULL);
    for (size_t i = 0; i < 160u * 120u; ++i) flat[i] = 0x1234;
    size_t n = rle16_encode(flat, 160, 120, blob, cap);
    CHECK(n > 0 && n < 2048);
    CHECK(rle16_width(blob) == 160 && rle16_height(blob) == 120);
    CHECK(rle16_decode(blob, n, decoded) == 0 && memcmp(flat, decoded, sizeof flat) == 0);
    CHECK(rle16_encode(flat, 160, 120, blob, n - 1) == 0);

    for (int y = 0; y < 240; ++y) {
        for (int x = 0; x < 320; ++x) {
            uint16_t color = 0x081f;
            if (x >= 35 && x < 285 && y >= 30 && y < 205) color = 0xf800;
            if (x >= 65 && x < 145 && y >= 75 && y < 150) color = 0x07e0;
            if (x >= 175 && x < 255 && y >= 75 && y < 150) color = 0x001f;
            int dx = x - 160, dy = y - 174;
            if (dx * dx + dy * dy <= 28 * 28) color = 0xffe0;
            art[y * 320 + x] = color;
        }
    }
    n = rle16_encode(art, 320, 240, blob, cap);
    CHECK(n > 0 && n < 20000);
    CHECK(rle16_decode(blob, n, decoded) == 0 && memcmp(art, decoded, sizeof art) == 0);
    printf("synthetic art bytes: %zu\n", n);

    {
        const int w = 32, h = 19;
        uint16_t noise[32 * 19], out[32 * 19];
        uint8_t worst[RLE16_WORST_BYTES(32, 19)];
        for (int i = 0; i < w * h; ++i) noise[i] = (uint16_t)i;
        size_t sz = rle16_encode(noise, w, h, worst, sizeof worst);
        CHECK(sz == RLE16_WORST_BYTES(w, h));
        CHECK(rle16_decode(worst, sz, out) == 0 && memcmp(noise, out, sizeof noise) == 0);
    }
    {
        uint16_t long_row[600], out[600];
        uint8_t encoded[RLE16_WORST_BYTES(600, 1)];
        for (int i = 0; i < 600; ++i) long_row[i] = 0xa55a;
        size_t sz = rle16_encode(long_row, 600, 1, encoded, sizeof encoded);
        CHECK(sz == 8u + 4u + 9u);
        CHECK(encoded[12] == 255 && encoded[15] == 255 && encoded[18] == 90);
        CHECK(rle16_decode(encoded, sz, out) == 0 && memcmp(long_row, out, sizeof out) == 0);
    }
    {
        uint16_t rows[12 * 6], whole[12 * 6], partial[12 * 6];
        uint8_t encoded[RLE16_WORST_BYTES(12, 6)];
        for (int i = 0; i < 72; ++i) rows[i] = (uint16_t)(i / 12 + 1);
        size_t sz = rle16_encode(rows, 12, 6, encoded, sizeof encoded);
        CHECK(rle16_decode(encoded, sz, whole) == 0);
        for (int i = 0; i < 72; ++i) partial[i] = 0xbeef;
        CHECK(rle16_decode_rows(encoded, sz, 2, 5, partial) == 0);
        for (int y = 0; y < 6; ++y) {
            for (int x = 0; x < 12; ++x) CHECK(partial[y * 12 + x] == ((y >= 2 && y < 5) ? whole[y * 12 + x] : 0xbeef));
        }
    }
    {
        uint16_t px[4] = {1, 2, 3, 4};
        uint8_t small[RLE16_WORST_BYTES(4, 1)], bad[RLE16_WORST_BYTES(4, 1)];
        size_t sz = rle16_encode(px, 4, 1, small, sizeof small);
        CHECK(sz > 0);
        for (size_t cut = 0; cut < sz; ++cut) CHECK(rle16_decode(small, cut, decoded) < 0);
        memcpy(bad, small, sz); bad[0] = 'X'; CHECK(rle16_decode(bad, sz, decoded) < 0);
        memcpy(bad, small, sz); rle16_put32(bad + 8, (uint32_t)sz + 5u); CHECK(rle16_decode(bad, sz, decoded) < 0);
        memcpy(bad, small, sz); bad[12] = 3; CHECK(rle16_decode(bad, sz, decoded) < 0);
        CHECK(rle16_decode(small, sz - 1, decoded) < 0);
    }
    free(blob);
    puts("rle16 core: all passed");
    return 0;
}
