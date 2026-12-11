/* road_demo.c: pseudo-3D racing road through arcade_core.h. Placement: host-side feasibility spike.
 * Per frame: one setup pass over the road rows (segment curve, kerb and stripe phase, center), then 15 strips of 320 x 16.
 * The player's car is a 3-frame RLE sprite chosen by the lean value in permille; rivals, trees and signs are scaled RLE sprites.
 * All art is generated below. Usage: road_demo OUTDIR [VIEW_H]. */
#include "arcade_core.h"

#define D0 40        /* world distance of the bottom screen row from the camera */
#define SEG_SHIFT 7  /* 128 units a segment, 64 segments a lap */
#define LAP 8192
#define FAR_DIST 1500
#define CURVE_K 110
enum { TREE, PINE, SIGN, RIVAL };
typedef struct { int z, lat, kind, speed; } obj;          /* lat: 256 is the road edge */
typedef struct { int r, x, dw, dh, frame; const ac_sheet *sh; } vis;

static int VH, VY, HZ;
static int16_t hw_t[AC_H], dist_t[AC_H], cx_t[AC_H];
static uint8_t fl_t[AC_H];
static uint16_t sky_t[AC_H];
static int8_t curve_t[64];
static obj objs[128]; static int nobjs;
static vis vl[64]; static int nvis, max_vis;
static ac_sheet cars, props;
static ac_tilelayer hills; static uint16_t *hill_tiles; static uint8_t hill_map[64];
static int hill_x, player_frame, player_x;

static void car_art(uint16_t *f, uint16_t body, uint16_t roof, int shear) {
    uint16_t tmp[64 * 40], dark = ac_rgb(25, 25, 30), glass = ac_rgb(40, 60, 90), lamp = ac_rgb(255, 60, 40);
    ac_art_clear(tmp, 64, 40);
    ac_art_rect(tmp, 64, 40, 2, 24, 10, 16, dark); ac_art_rect(tmp, 64, 40, 52, 24, 10, 16, dark);       /* tyres */
    ac_art_rect(tmp, 64, 40, 4, 14, 56, 18, body); ac_art_rect(tmp, 64, 40, 8, 10, 48, 6, body);        /* body, shoulders */
    ac_art_rect(tmp, 64, 40, 14, 2, 36, 12, roof); ac_art_rect(tmp, 64, 40, 18, 4, 28, 8, glass);       /* cabin, rear glass */
    ac_art_rect(tmp, 64, 40, 6, 18, 12, 5, lamp); ac_art_rect(tmp, 64, 40, 46, 18, 12, 5, lamp);        /* tail lights */
    ac_art_rect(tmp, 64, 40, 4, 30, 56, 4, dark); ac_art_rect(tmp, 64, 40, 24, 22, 16, 5, ac_mix(body, 0xFFFF, 120));
    ac_art_clear(f, 64, 40);
    for (int y = 0; y < 40; y++) { int sh = shear * (40 - y) / 14 - shear * 2; for (int x = 0; x < 64; x++) if (x + sh >= 0 && x + sh < 64) f[y * 64 + x + sh] = tmp[y * 64 + x]; }
}
static void tree_art(uint16_t *f, int kind) { /* 48 x 80 */
    ac_art_clear(f, 48, 80);
    uint16_t trunk = ac_rgb(90, 58, 30), g1 = ac_rgb(30, 110, 45), g2 = ac_rgb(55, 150, 60), g3 = ac_rgb(20, 85, 40);
    if (kind == TREE) {
        ac_art_rect(f, 48, 80, 21, 46, 7, 34, trunk);
        ac_art_disc(f, 48, 80, 24, 26, 18, g1); ac_art_disc(f, 48, 80, 14, 34, 12, g1); ac_art_disc(f, 48, 80, 34, 34, 12, g1);
        ac_art_disc(f, 48, 80, 20, 22, 11, g2); ac_art_disc(f, 48, 80, 30, 28, 8, g2);
        for (int i = 0; i < 40; i++) { uint32_t h = ac_hash((uint32_t)i * 977 + 3); int x = (int)(h % 40) + 4, y = (int)((h >> 8) % 40) + 8; if (f[y * 48 + x] != AC_KEY) ac_art_rect(f, 48, 80, x, y, 2, 2, g3); }
    } else if (kind == PINE) {
        ac_art_rect(f, 48, 80, 22, 62, 5, 18, trunk);
        for (int t = 0; t < 4; t++) for (int y = 0; y < 22; y++) { int half = 3 + y * 2 / 3 + t * 2, yy = 2 + t * 14 + y; ac_art_rect(f, 48, 80, 24 - half, yy, half * 2, 1, (y & 3) == 3 ? g3 : (t & 1 ? g1 : g2)); }
    } else { /* road sign: post and board with a red band */
        ac_art_rect(f, 48, 80, 22, 30, 4, 50, ac_rgb(120, 120, 130));
        ac_art_rect(f, 48, 80, 6, 6, 36, 26, ac_rgb(235, 235, 235)); ac_art_rect(f, 48, 80, 6, 6, 36, 5, ac_rgb(200, 30, 30)); ac_art_rect(f, 48, 80, 6, 27, 36, 5, ac_rgb(200, 30, 30));
        ac_art_rect(f, 48, 80, 12, 14, 24, 8, ac_rgb(30, 30, 40));
    }
}
static void make_art(void) {
    static uint16_t cf[6][64 * 40], pf[3][48 * 80]; const uint16_t *cp[6], *pp[3];
    uint16_t red = ac_rgb(210, 40, 40), cab = ac_rgb(235, 235, 240);
    car_art(cf[0], red, cab, 0); car_art(cf[1], red, cab, -3); car_art(cf[2], red, cab, 3);
    car_art(cf[3], ac_rgb(40, 110, 220), ac_rgb(30, 60, 140), 0); car_art(cf[4], ac_rgb(240, 200, 40), ac_rgb(180, 140, 20), 0); car_art(cf[5], ac_rgb(60, 180, 90), ac_rgb(30, 110, 60), 0);
    for (int i = 0; i < 6; i++) cp[i] = cf[i];
    cars = ac_sheet_build(cp, 6, 64, 40);
    for (int i = 0; i < 3; i++) { tree_art(pf[i], i); pp[i] = pf[i]; }
    props = ac_sheet_build(pp, 3, 48, 80);
    /* hills: tile columns have a left and right edge height from {3, 7, 11}; the tile top row follows the edge line, the lower row is solid */
    int hts[3] = {3, 7, 11}, pair[3][3], ntiles = 0; uint16_t hc = ac_rgb(70, 100, 150), hc2 = ac_rgb(90, 125, 175);
    hill_tiles = (uint16_t *)malloc((size_t)10 * 256 * 2);
    for (int a = 0; a < 3; a++) for (int b = 0; b < 3; b++) {
        pair[a][b] = ntiles; uint16_t *tl = hill_tiles + ntiles * 256;
        for (int y = 0; y < 16; y++) for (int x = 0; x < 16; x++) { int top = 16 - (hts[a] * (15 - x) + hts[b] * x) / 15; tl[y * 16 + x] = y >= top ? (y == top ? hc2 : hc) : AC_KEY; }
        ntiles++;
    }
    for (int i = 0; i < 256; i++) hill_tiles[ntiles * 256 + i] = hc; /* tile 9: solid */
    uint32_t seed = 7; int cur = 1, h[33];
    for (int i = 0; i < 32; i++) { h[i] = cur; int step = (int)(ac_rand(&seed) % 3) - 1; cur += step; if (cur < 0) cur = 0; if (cur > 2) cur = 2; }
    h[32] = h[0];
    for (int i = 0; i < 32; i++) { hill_map[i] = (uint8_t)pair[h[i]][h[i + 1]]; hill_map[32 + i] = 9; }
    hills.tiles = hill_tiles; hills.tw = hills.th = 16; hills.map = hill_map; hills.mw = 32; hills.mh = 2; hills.keyed = 1;
}

static void make_world(void) {
    HZ = VH * 5 / 12;
    for (int r = HZ; r < VH; r++) {
        int k = r - HZ + 1, span = VH - HZ;
        hw_t[r] = (int16_t)(130 * k / span); dist_t[r] = (int16_t)(D0 * span / k);
    }
    for (int r = 0; r < HZ; r++) sky_t[r] = ac_mix(ac_rgb(25, 70, 170), ac_rgb(190, 225, 250), r * 256 / HZ);
    int8_t c[16] = {0, 0, 0, 3, 5, 5, 3, 0, 0, -4, -6, -6, -3, 0, 2, 0};
    for (int i = 0; i < 64; i++) curve_t[i] = c[i & 15];
    int n = 0; uint32_t seed = 11;
    for (int z = 0; z < LAP; z += 96) {
        int side = (z / 96) & 1 ? 1 : -1, kind = (int)(ac_rand(&seed) % 3) == 0 ? PINE : TREE, lat = 330 + (int)(ac_rand(&seed) % 280);
        if (z % 960 == 0) { kind = SIGN; lat = 300; }
        objs[n].z = z + (int)(ac_rand(&seed) % 40); objs[n].lat = side * lat; objs[n].kind = kind; objs[n++].speed = 0;
    }
    int rz[3] = {180, 300, 430}, rl[3] = {-150, 120, -30};
    for (int i = 0; i < 3; i++) { objs[n].z = rz[i]; objs[n].lat = rl[i]; objs[n].kind = RIVAL; objs[n++].speed = 14; }
    nobjs = n;
}

static void setup(int cam_z, int lat, ac_ops *o) {
    int32_t dx = 0, x = 0;
    for (int r = VH - 1; r >= HZ; r--) {
        int z = cam_z + dist_t[r], f = 0;
        dx += curve_t[(z >> SEG_SHIFT) & 63] * CURVE_K; x += dx;
        cx_t[r] = (int16_t)(160 - ((lat * hw_t[r]) >> 8) + (x >> 16));
        o->mults++; o->rows_math++;
        if (dist_t[r] > 700) f = 0x80;                                  /* far: no stripes (they would shimmer) */
        else f = ((z >> 6) & 1) | (((z >> 4) & 1) << 1) | (((z >> 7) & 1) << 2) | (((z >> 5) & 1) << 3);
        fl_t[r] = (uint8_t)f;
    }
    nvis = 0;
    for (int i = 0; i < nobjs; i++) {
        int dist = (objs[i].z - cam_z) & (LAP - 1); o->rows_math++;
        if (dist < D0 + 4 || dist > FAR_DIST) continue;
        int s16 = (D0 << 16) / dist, r = HZ - 1 + ((s16 * (VH - HZ)) >> 16);
        o->divs++; o->mults++;
        const ac_sheet *sh = objs[i].kind == RIVAL ? &cars : &props;
        int k256 = objs[i].kind == RIVAL ? 256 : objs[i].kind == SIGN ? 520 : 700;
        int dw = ((sh->w * k256) * (s16 >> 4)) >> 20, dh = ((sh->h * k256) * (s16 >> 4)) >> 20;
        o->mults += 4;
        if (dw < 2 || r >= VH) continue;
        vis v; v.r = r; v.sh = sh; v.dw = dw; v.dh = dh;
        v.x = cx_t[r] + ((objs[i].lat * hw_t[r]) >> 8) - dw / 2; o->mults++;
        v.frame = objs[i].kind == RIVAL ? 3 + (i % 3) : objs[i].kind;
        if (nvis + 1 > max_vis) max_vis = nvis + 1;
        int j = nvis++; while (j > 0 && vl[j - 1].r > v.r) { vl[j] = vl[j - 1]; j--; } vl[j] = v;   /* far to near */
    }
}

static void draw(ac_target *t, void *user) {
    (void)user;
    uint16_t grass[2] = {ac_rgb(36, 150, 56), ac_rgb(28, 124, 46)}, kerb[2] = {ac_rgb(210, 36, 36), ac_rgb(238, 238, 238)}, road[2] = {ac_rgb(98, 98, 108), ac_rgb(88, 88, 98)}, line = ac_rgb(240, 240, 240);
    for (int y = t->y0; y < t->y0 + t->h; y++) {
        int r = y - VY;
        if (r < 0 || r >= VH) continue;
        if (r < HZ) ac_hspan(t, y, 0, AC_W, sky_t[r]);
    }
    ac_tilelayer_draw(t, &hills, hill_x, VY + HZ - 32);
    for (int y = t->y0; y < t->y0 + t->h; y++) {
        int r = y - VY;
        if (r < HZ || r >= VH) continue;
        int fl = fl_t[r], cx = cx_t[r], hw = hw_t[r], kw = (hw >> 3) + 1, far = fl & 0x80;
        uint16_t g = far ? ac_rgb(32, 137, 51) : grass[fl & 1], kc = far ? ac_rgb(224, 137, 137) : kerb[(fl >> 1) & 1], rc = far ? ac_rgb(93, 93, 103) : road[(fl >> 2) & 1];
        ac_hspan(t, y, 0, cx - hw - kw, g); ac_hspan(t, y, cx - hw - kw, cx - hw, kc);
        int lw = (hw >> 5) + 1, l1 = cx - hw / 3, l2 = cx + hw / 3;
        if (!far && ((fl >> 3) & 1)) {
            ac_hspan(t, y, cx - hw, l1 - lw, rc); ac_hspan(t, y, l1 - lw, l1 + lw, line); ac_hspan(t, y, l1 + lw, l2 - lw, rc);
            ac_hspan(t, y, l2 - lw, l2 + lw, line); ac_hspan(t, y, l2 + lw, cx + hw, rc);
        } else ac_hspan(t, y, cx - hw, cx + hw, rc);
        ac_hspan(t, y, cx + hw, cx + hw + kw, kc); ac_hspan(t, y, cx + hw + kw, AC_W, g);
    }
    for (int i = 0; i < nvis; i++) ac_sprite_scaled(t, vl[i].sh, vl[i].frame, vl[i].x, VY + vl[i].r - vl[i].dh + 1, vl[i].dw, vl[i].dh);
    ac_sprite_blit(t, &cars, player_frame, player_x - 32, VY + VH - 48);
}

int main(int argc, char **argv) {
    ac_out out; ac_out_open(&out, argc, argv, "road");
    VH = out.view_h; VY = out.view_y0;
    make_world(); make_art(); ac_init_trig();
    static uint16_t frame[AC_W * AC_H], strip[AC_W * AC_STRIP_H];
    for (int i = 0; i < AC_W * AC_H; i++) frame[i] = ac_rgb(12, 12, 16);   /* the static HUD area, drawn once and never sent again */
    int cam_z = 0, lat = 0, tick = 0;
    for (int fr = 0; fr < 12; fr++) {
        for (int k = 0; k < 3; k++, tick++) {   /* three 30 Hz ticks of game logic between drawn frames */
            int lean = (int)(650.0 * sin(tick * 0.09 + 0.5));   /* the Racing game's input: lean in permille, from a scripted wobble */
            int seg = ((cam_z + D0) >> SEG_SHIFT) & 63;
            lat += lean * 14 / 1000 - curve_t[seg] * 2 - lat / 12; if (lat > 230) lat = 230; if (lat < -230) lat = -230;
            cam_z += 20; hill_x += curve_t[seg] * 2;
            for (int i = 0; i < nobjs; i++) objs[i].z += objs[i].speed;
            player_frame = lean > 250 ? 2 : lean < -250 ? 1 : 0; player_x = 160 + lean * 12 / 1000;
        }
        ac_ops setup_ops, strip_ops[AC_NSTRIPS]; memset(&setup_ops, 0, sizeof setup_ops); memset(strip_ops, 0, sizeof strip_ops);
        setup(cam_z, lat, &setup_ops);
        ac_render_strips(frame, strip, draw, NULL, VY, VH, strip_ops);
        ac_out_frame(&out, fr, frame, &setup_ops, strip_ops);
    }
    ac_out_meta(&out, "tables_bytes", VH * 2 * 4 + VH + 64 + nobjs * (int)sizeof(obj) + max_vis * (int)sizeof(vis));
    ac_out_meta(&out, "tex_bytes", 10 * 256 * 2 + 64);
    ac_out_meta(&out, "sheet_bytes", (long)ac_sheet_bytes(&cars) + (long)ac_sheet_bytes(&props));
    ac_out_close(&out);
    printf("%s: 12 frames in %s\n", out.name, out.dir);
    return 0;
}
