#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "maipai_snap_core.h"

static int failures;
#define CHECK(cond) do { if (!(cond)) { printf("FAIL line %d: %s\n", __LINE__, #cond); failures++; } } while (0)

int main(void)
{
    uint8_t row[16 * 3], out[4 * 2 * 2], gray[4 * 2], rgb[4 * 2 * 2], yuyv[4 * 2 * 2];
    int i;
    CHECK(msnap_pieces(153600) == 134 && msnap_piece_len(133, 153600) == 384 && msnap_piece_len(134, 153600) == 0);
    CHECK(!msnap_ok_index(-1, 100) && msnap_ok_index(0, 100) && !msnap_ok_index(1, 100));
    for (i = 0; i < MSNAP_E_COUNT; ++i) CHECK(strlen(MSNAP_ERR_EN[i]) > 0);

    /* gray 4 by 2: white and black pixels come out as white and black RGB565 */
    for (i = 0; i < 8; ++i) gray[i] = (i % 2) ? 0x00 : 0xff;
    CHECK(msnap_to_rgb565(gray, sizeof(gray), 4, 2, MW_FMT_GREY, out, row) == 0);
    CHECK(out[0] == 0xff && out[1] == 0xff && out[2] == 0x00 && out[3] == 0x00);

    /* RGB565 little endian passes through (red = 0xF800 -> bytes 00 F8) */
    for (i = 0; i < 8; ++i) { rgb[i * 2] = 0x00; rgb[i * 2 + 1] = 0xf8; }
    CHECK(msnap_to_rgb565(rgb, sizeof(rgb), 4, 2, MW_FMT_RGB565, out, row) == 0);
    CHECK(out[0] == 0x00 && out[1] == 0xf8);

    /* YUYV mid gray (Y 128, U 128, V 128) is a neutral gray, equal channels */
    for (i = 0; i < 4 * 2 * 2; i += 4) { yuyv[i] = 128; yuyv[i + 1] = 128; yuyv[i + 2] = 128; yuyv[i + 3] = 128; }
    CHECK(msnap_to_rgb565(yuyv, sizeof(yuyv), 4, 2, MW_FMT_YUYV, out, row) == 0);
    {
        const int v = out[0] | (out[1] << 8);
        const int r = (v >> 11) & 31, g = (v >> 5) & 63, b = v & 31;
        CHECK(r >= 14 && r <= 17 && g >= 30 && g <= 34 && b >= 14 && b <= 17);
    }

    /* bad input is refused, never read past the buffer */
    CHECK(msnap_to_rgb565(gray, 3, 4, 2, MW_FMT_GREY, out, row) == -1);
    CHECK(msnap_to_rgb565(gray, sizeof(gray), 4, 2, 99, out, row) == -1);
    CHECK(msnap_to_rgb565(gray, sizeof(gray), 0, 2, MW_FMT_GREY, out, row) == -1);
    CHECK(msnap_to_rgb565(gray, sizeof(gray), 2000, 2000, MW_FMT_GREY, out, row) == -1);

    if (failures) return 1;
    puts("snap core: all passed");
    return 0;
}
