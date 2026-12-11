/* raycast_demo.c: a tiny first-person maze view through arcade_core.h. Placement: host-side feasibility spike.
 * A 16 x 16 map is raycast at 160 x (VIEW_H / 2) with 16.16 fixed point (no floats in the draw path), two generated 32 x 32 wall textures with distance
 * shading, floor and ceiling gradients, two billboard sprites with a depth test, a weapon sprite, a muzzle flash and a crosshair.
 * The low-res image is doubled 2 x 2 while each strip is written. Usage: raycast_demo OUTDIR [VIEW_H]. */
#include "arcade_core.h"

#define LW 160
#define FOV16 43254 /* 0.66 in 16.16 */
static int VH, VY, LH;
static const char *map_rows[16] = {
    "1111111111111111", "1000000010000001", "1011110010111101", "1010000000100001", "1010222222100111", "1000200002000001", "1110201102011101", "1000001002000001",
    "1011101001011101", "1000100000010001", "1010101111010101", "1010000000010101", "1011111011110101", "1000000000000001", "1022222000222201", "1111111111111111"};
static uint8_t map[16][16];
static uint16_t tex[2][32 * 32], spr_tex[2][32 * 32];
static uint16_t ceil_t[AC_H / 2], floor_t[AC_H / 2];
static int32_t camx[LW], step_t[LW], texpos_t[LW];
static uint8_t dstart[LW], dend[LW], texx_t[LW], texid_t[LW], k32_t[LW];
static uint16_t zbuf[LW];
static ac_sheet gun;
typedef struct { int32_t x, y; int kind; int sx, size, d8; } billboard;
static billboard bb[2];
static int nbb, gun_y, flash;

static void make_tex(void) {
    for (int y = 0; y < 32; y++) for (int x = 0; x < 32; x++) {
        uint32_t n = ac_hash((uint32_t)(x + 32 * y));
        int row = y >> 3, off = (row & 1) * 8, mortar = (y & 7) == 0 || ((x + off) & 15) == 0;   /* brick: 8 rows high, 16 wide, offset every other row */
        int v = (int)(n & 31) - 16, bid = ((x + off) >> 4) * 5 + row * 3;
        int shade = (int)(ac_hash((uint32_t)bid * 7 + 1) & 31) - 12;
        tex[0][y * 32 + x] = mortar ? ac_rgb(70 + v / 2, 62 + v / 2, 58 + v / 2) : ac_rgb(168 + shade + v, 78 + shade / 2 + v / 2, 56 + shade / 3);
        int panel = (x < 2 || y < 2 || x > 29 || y > 29 || x == 15 || x == 16), band = y >= 12 && y < 18;           /* panel: framed plates, a lit band, rivets */
        int rivet = ((x & 15) == 4 || (x & 15) == 11) && (y == 5 || y == 26);
        uint16_t c = ac_rgb(70 + v / 2, 92 + v / 2, 112 + v / 2);
        if (panel) c = ac_rgb(36, 44, 56); if (band) c = (x & 3) == 3 ? ac_rgb(20, 80, 70) : ac_rgb(40, 200, 150); if (rivet) c = ac_rgb(200, 205, 215);
        tex[1][y * 32 + x] = c;
    }
}
static void make_sprites(void) {
    ac_art_clear(spr_tex[0], 32, 32); ac_art_clear(spr_tex[1], 32, 32);
    uint16_t *d = spr_tex[0]; /* drone: a sphere with an eye and two antennae */
    ac_art_disc(d, 32, 32, 16, 18, 12, ac_rgb(210, 70, 40)); ac_art_disc(d, 32, 32, 13, 14, 6, ac_rgb(240, 120, 70)); ac_art_disc(d, 32, 32, 16, 20, 6, ac_rgb(25, 25, 35));
    ac_art_disc(d, 32, 32, 16, 20, 3, ac_rgb(255, 240, 90)); ac_art_rect(d, 32, 32, 7, 3, 2, 8, ac_rgb(180, 180, 190)); ac_art_rect(d, 32, 32, 23, 3, 2, 8, ac_rgb(180, 180, 190));
    ac_art_disc(d, 32, 32, 8, 3, 2, ac_rgb(255, 80, 80)); ac_art_disc(d, 32, 32, 24, 3, 2, ac_rgb(255, 80, 80));
    uint16_t *l = spr_tex[1]; /* lamp post */
    ac_art_rect(l, 32, 32, 14, 8, 4, 24, ac_rgb(90, 95, 110)); ac_art_rect(l, 32, 32, 9, 28, 14, 4, ac_rgb(60, 62, 75)); ac_art_disc(l, 32, 32, 16, 8, 7, ac_rgb(255, 235, 150)); ac_art_disc(l, 32, 32, 16, 8, 4, ac_rgb(255, 255, 230));
    static uint16_t gf[2][96 * 64]; const uint16_t *gp[2];
    for (int f = 0; f < 2; f++) {
        uint16_t *g = gf[f]; ac_art_clear(g, 96, 64);
        if (f == 1) { /* muzzle flash above the barrel */
            ac_art_disc(g, 96, 64, 48, 8, 14, ac_rgb(255, 150, 40)); ac_art_disc(g, 96, 64, 48, 8, 8, ac_rgb(255, 250, 200));
            for (int i = 0; i < 6; i++) { int a = i * 43 + 10; ac_art_rect(g, 96, 64, 48 - 3 + (int)(ac_cos(a) * 24 >> 16), 8 - 3 + (int)(ac_sin(a) * 18 >> 16), 6, 6, ac_rgb(255, 200, 60)); }
        }
        for (int y = 14; y < 64; y++) { int half = 7 + (y - 14) * 12 / 50; ac_art_rect(g, 96, 64, 48 - half, y, half * 2, 1, y < 30 ? ac_rgb(95, 100, 115) : ac_rgb(58, 62, 75)); }
        ac_art_rect(g, 96, 64, 42, 14, 12, 3, ac_rgb(170, 175, 190)); ac_art_rect(g, 96, 64, 44, 32, 8, 22, ac_rgb(255, 140, 40));
        ac_art_disc(g, 96, 64, 22, 62, 9, ac_rgb(235, 190, 150)); ac_art_disc(g, 96, 64, 74, 62, 9, ac_rgb(235, 190, 150));
        gp[f] = g;
    }
    gun = ac_sheet_build(gp, 2, 96, 64);
}

static int solid(int32_t x, int32_t y) { int mx = x >> 16, my = y >> 16; return mx < 0 || my < 0 || mx > 15 || my > 15 || map[my][mx]; }

static void setup(int32_t px, int32_t py, int a, ac_ops *o) {
    int32_t dx = ac_cos(a), dy = ac_sin(a);
    for (int x = 0; x < LW; x++) {
        int32_t rx = dx - (int32_t)(((int64_t)dy * camx[x]) >> 16), ry = dy + (int32_t)(((int64_t)dx * camx[x]) >> 16);
        int32_t ddx = rx ? (int32_t)(((int64_t)1 << 32) / (rx < 0 ? -rx : rx)) : 1 << 30, ddy = ry ? (int32_t)(((int64_t)1 << 32) / (ry < 0 ? -ry : ry)) : 1 << 30;
        int mx = px >> 16, my = py >> 16, sx_ = rx < 0 ? -1 : 1, sy_ = ry < 0 ? -1 : 1, side = 0;
        int32_t sdx = (int32_t)(((int64_t)(rx < 0 ? (px & 0xFFFF) : 65536 - (px & 0xFFFF)) * ddx) >> 16), sdy = (int32_t)(((int64_t)(ry < 0 ? (py & 0xFFFF) : 65536 - (py & 0xFFFF)) * ddy) >> 16);
        o->mults += 6; o->divs += 2;
        for (;;) {
            if (sdx < sdy) { sdx += ddx; mx += sx_; side = 0; } else { sdy += ddy; my += sy_; side = 1; }
            o->dda_steps++;
            if (mx < 0 || my < 0 || mx > 15 || my > 15 || map[my][mx]) break;
        }
        int32_t perp = side == 0 ? sdx - ddx : sdy - ddy;
        if (perp < 3000) perp = 3000;
        int lineh = (int)(((int64_t)LH << 16) / perp), start = LH / 2 - lineh / 2, end = LH / 2 + lineh / 2;
        int32_t stp = (int32_t)(((int64_t)32 << 16) / lineh);
        int32_t wx = side == 0 ? py + (int32_t)(((int64_t)perp * ry) >> 16) : px + (int32_t)(((int64_t)perp * rx) >> 16);
        int tx = ((wx & 0xFFFF) * 32) >> 16;
        if ((side == 0 && rx > 0) || (side == 1 && ry < 0)) tx = 31 - tx;
        int cl = start < 0 ? -start : 0;
        texpos_t[x] = cl * stp; step_t[x] = stp; texx_t[x] = (uint8_t)tx; texid_t[x] = (uint8_t)(((mx >= 0 && mx < 16 && my >= 0 && my < 16 ? map[my][mx] : 1) == 2) ? 1 : 0);
        dstart[x] = (uint8_t)(start < 0 ? 0 : start); dend[x] = (uint8_t)(end >= LH ? LH - 1 : end);
        int k = 32 - (int)(((int64_t)perp * 5) >> 18); if (k < 6) k = 6; if (side) k = k * 26 >> 5;
        k32_t[x] = (uint8_t)k; zbuf[x] = (uint16_t)(perp >> 8 > 65535 ? 65535 : perp >> 8);
        o->mults += 3; o->divs += 2; o->rows_math += 4;
    }
    nbb = 2;   /* sprites: transform to camera space, then size and column range */
    for (int i = 0; i < nbb; i++) {
        billboard *b = &bb[i];
        int32_t sx = b->x - px, sy = b->y - py;
        int32_t depth = (int32_t)(((int64_t)dx * sx + (int64_t)dy * sy) >> 16), lat = (int32_t)(((int64_t)-dy * sx + (int64_t)dx * sy) >> 16);
        o->mults += 4; b->size = 0;
        if (depth < 13000) continue;
        int32_t ratio = (int32_t)(((int64_t)lat << 16) / depth); o->divs++;
        int cam = (int)(((int64_t)ratio * 99320) >> 16); o->mults++;                      /* divide by the 0.66 field of view */
        b->sx = LW / 2 + (int)(((int64_t)cam * (LW / 2)) >> 16); o->mults++;
        b->size = (int)(((int64_t)LH << 16) / depth) / (b->kind == 0 ? 2 : 1); o->divs++;
        b->d8 = depth >> 8;
    }
}

static void draw(ac_target *t, void *user) {
    (void)user;
    int lr0 = (t->y0 - VY) / 2, lr1 = lr0 + AC_STRIP_H / 2;
    for (int ly = lr0; ly < lr1; ly++) {
        uint16_t *out = ac_row(t, VY + ly * 2);
        if (ly < 0 || ly >= LH) continue;
        for (int x = 0; x < LW; x++) {
            uint16_t c;
            if (ly < dstart[x]) { c = ceil_t[ly]; t->ops->fill_px += 2; }
            else if (ly <= dend[x]) { c = ac_shade(tex[texid_t[x]][((texpos_t[x] >> 16) & 31) * 32 + texx_t[x]], k32_t[x]); texpos_t[x] += step_t[x]; t->ops->tex_px++; t->ops->shade_px++; }
            else { c = floor_t[ly]; t->ops->fill_px += 2; }
            out[x * 2] = c; out[x * 2 + 1] = c;
        }
        memcpy(out + AC_W, out, AC_W * 2); t->ops->fill_px += AC_W;                  /* the second destination row */
    }
    for (int i = 0; i < nbb; i++) {                                                  /* billboards: far to near by construction (drone first) */
        billboard *b = &bb[i];
        t->ops->clip_tests++;
        if (b->size < 2) continue;
        int x0 = b->sx - b->size / 2, y0 = LH / 2 - b->size / 2 + (b->kind == 0 ? -b->size / 4 : 0), stp = (32 << 16) / b->size;
        int ya = y0 < lr0 ? lr0 : y0, yb = y0 + b->size > lr1 ? lr1 : y0 + b->size;
        if (yb <= ya) continue;
        for (int x = x0 < 0 ? 0 : x0; x < x0 + b->size && x < LW; x++) {
            t->ops->mults++;
            if (b->d8 >= zbuf[x]) continue;                                             /* depth test against the wall in this column */
            int tx = ((x - x0) * stp) >> 16, tyf = (ya - y0) * stp;
            for (int ly = ya; ly < yb; ly++, tyf += stp) {
                uint16_t c = spr_tex[b->kind][((tyf >> 16) & 31) * 32 + tx]; t->ops->scaled_px++;
                if (c == AC_KEY) continue;
                c = ac_shade(c, 28);
                uint16_t *o2 = ac_row(t, VY + ly * 2);
                o2[x * 2] = o2[x * 2 + 1] = o2[AC_W + x * 2] = o2[AC_W + x * 2 + 1] = c;
            }
        }
    }
    int gx = 160 - 48, gy = VY + VH - 64 + gun_y;                                 /* weapon and flash at full resolution */
    ac_sprite_blit(t, &gun, flash ? 1 : 0, gx, flash ? gy - 6 : gy);
    int cy = VY + VH / 2;                                                           /* crosshair at the center */
    ac_fill_rect(t, 160 - 1, cy - 6, 2, 4, ac_rgb(255, 255, 255)); ac_fill_rect(t, 160 - 1, cy + 4, 2, 4, ac_rgb(255, 255, 255));
    ac_fill_rect(t, 160 - 7, cy - 1, 4, 2, ac_rgb(255, 255, 255)); ac_fill_rect(t, 160 + 3, cy - 1, 4, 2, ac_rgb(255, 255, 255));
}

int main(int argc, char **argv) {
    ac_out out; ac_out_open(&out, argc, argv, "raycast");
    VH = out.view_h; VY = out.view_y0; LH = VH / 2;
    ac_init_trig(); make_tex(); make_sprites();
    for (int y = 0; y < 16; y++) for (int x = 0; x < 16; x++) map[y][x] = (uint8_t)(map_rows[y][x] - '0');
    for (int x = 0; x < LW; x++) camx[x] = (int32_t)((2 * x + 1 - LW) * FOV16 / LW);
    for (int y = 0; y < LH; y++) {
        int e = y < LH / 2 ? LH / 2 - y : y - LH / 2;                                   /* distance from the horizon, in rows */
        ceil_t[y] = ac_mix(ac_rgb(16, 18, 30), ac_rgb(52, 58, 84), e * 256 / (LH / 2));
        floor_t[y] = ac_mix(ac_rgb(30, 26, 24), ac_rgb(96, 84, 70), e * 256 / (LH / 2));
    }
    static uint16_t frame[AC_W * AC_H], strip[AC_W * AC_STRIP_H];
    for (int i = 0; i < AC_W * AC_H; i++) frame[i] = ac_rgb(12, 12, 16);
    int32_t px = (int32_t)(1.5 * 65536), py = (int32_t)(13.5 * 65536); int a = 22, phase = 0;
    bb[0].x = (int32_t)(7.0 * 65536); bb[0].y = (int32_t)(13.4 * 65536); bb[0].kind = 0;
    bb[1].x = (int32_t)(4.0 * 65536); bb[1].y = (int32_t)(13.8 * 65536); bb[1].kind = 1;
    for (int fr = 0; fr < 12; fr++) {
        for (int k = 0; k < 3; k++) {                                                  /* three 30 Hz ticks of movement between drawn frames */
            if (fr < 3) a -= 3;
            if (fr >= 3 && fr < 9) { int32_t nx = px + (ac_cos(a) >> 3), ny = py + (ac_sin(a) >> 3); if (!solid(nx, py)) px = nx; if (!solid(px, ny)) py = ny; phase += 14; }
            if (fr >= 9) a -= 4;
        }
        gun_y = fr >= 3 && fr < 9 ? (int)((ac_sin(phase * 2) * 4) >> 16) + 4 : 4; flash = fr == 6 || fr == 7;
        bb[0].y = (int32_t)((13.4 + 0.15 * sin(fr * 0.8)) * 65536);
        ac_ops setup_ops, strip_ops[AC_NSTRIPS]; memset(&setup_ops, 0, sizeof setup_ops); memset(strip_ops, 0, sizeof strip_ops);
        setup(px, py, a, &setup_ops);
        ac_render_strips(frame, strip, draw, NULL, VY, VH, strip_ops);
        ac_out_frame(&out, fr, frame, &setup_ops, strip_ops);
    }
    long tables = LW * (4 + 4 + 4 + 1 + 1 + 1 + 1 + 1 + 2) + LH * 4 + 256 + 1024 + 256;   /* column state, camera table, row colors, trig, map */
    ac_out_meta(&out, "tables_bytes", tables);
    ac_out_meta(&out, "tex_bytes", 4 * 32 * 32 * 2);
    ac_out_meta(&out, "sheet_bytes", (long)ac_sheet_bytes(&gun));
    ac_out_close(&out);
    printf("%s: 12 frames in %s\n", out.name, out.dir);
    return 0;
}
