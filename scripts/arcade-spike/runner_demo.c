/* runner_demo.c: side-scrolling runner through arcade_core.h. Placement: host-side feasibility spike.
 * Three scrolling tile layers (mountains, bushes, ground) with parallax, a 4-frame RLE character sheet, RLE obstacles and a particle pool
 * (dust and sparks). All art is generated below. Usage: runner_demo OUTDIR [VIEW_H]. */
#include "arcade_core.h"

#define GROUND_H 48
static int VH, VY, GTOP;
static uint16_t tile_pool[3][64 * 256]; static int ntiles[3];
static uint8_t maps[3][4 * 32];
static ac_tilelayer layer[3]; /* 0 mountains, 1 bushes, 2 ground */
static ac_sheet hero, props; static ac_pool pool;
static uint16_t sky_t[AC_H]; static uint8_t sun_hw[40];
static int hh[33], bush_v[16];
static int scroll_px, hero_y, hero_frame;
typedef struct { int wx, kind; } obstacle;
static obstacle obs[8];

static int tile_find_or_add(int li, const uint16_t *t) {
    for (int i = 0; i < ntiles[li]; i++) if (!memcmp(tile_pool[li] + i * 256, t, 512)) return i;
    memcpy(tile_pool[li] + ntiles[li] * 256, t, 512);
    return ntiles[li]++;
}
static int mountain_h(int x) { int i = (x >> 4) & 31, f = x & 15; return (hh[i] * (16 - f) + hh[i + 1] * f) >> 4; }
static int bush_h(int x) { int p = (x >> 5) & 15, px = x & 31; return 6 + (px * (31 - px) * bush_v[p]) / 240; }
static void build_profile(int li, int mw, int mh, int (*pf)(int), uint16_t body, uint16_t edge) {
    for (int i = 0; i < mw; i++) for (int k = 0; k < mh; k++) {
        uint16_t t[256];
        for (int py = 0; py < 16; py++) for (int px = 0; px < 16; px++) {
            int fromb = mh * 16 - 1 - (k * 16 + py), h = pf(i * 16 + px);
            t[py * 16 + px] = fromb < h ? (fromb >= h - 2 ? edge : ac_mix(body, ac_rgb(10, 10, 30), fromb > 60 ? 0 : 90 - fromb * 3 / 2)) : AC_KEY;
        }
        maps[li][k * mw + i] = (uint8_t)tile_find_or_add(li, t);
    }
    layer[li].tiles = tile_pool[li]; layer[li].tw = layer[li].th = 16; layer[li].map = maps[li]; layer[li].mw = mw; layer[li].mh = mh; layer[li].keyed = 1;
}
static void build_ground(void) {
    const int mw = 16; uint16_t t[256];
    for (int i = 0; i < mw; i++) for (int k = 0; k < 3; k++) {
        int v = (int)(ac_hash((uint32_t)i * 31 + 5) % 3);
        for (int py = 0; py < 16; py++) for (int px = 0; px < 16; px++) {
            uint32_t n = ac_hash((uint32_t)(px + 16 * py + 256 * v + 4096 * k));
            uint16_t c;
            if (k == 0) { c = py < 5 ? ((n & 7) < 2 ? ac_rgb(60, 150, 55) : ac_rgb(100, 200, 75)) : ac_rgb(110, 75, 45); if (py < 2) c = ac_rgb(150, 230, 95); if (py >= 5 && (n & 15) == 0) c = ac_rgb(90, 60, 38); }
            else { int by = (py + 8 * k) & 15, off = (k & 1) * 8; c = (by == 0 || ((px + off + v * 5) & 15) == 0) ? ac_rgb(75, 50, 32) : ((n & 7) == 0 ? ac_rgb(135, 95, 60) : ac_rgb(115, 78, 48)); }
            t[py * 16 + px] = c;
        }
        maps[2][k * mw + i] = (uint8_t)tile_find_or_add(2, t);
    }
    layer[2].tiles = tile_pool[2]; layer[2].tw = layer[2].th = 16; layer[2].map = maps[2]; layer[2].mw = mw; layer[2].mh = 3; layer[2].keyed = 0;
}
static void stamp_line(uint16_t *f, int w, int h, int x0, int y0, int x1, int y1, int r, uint16_t c) {
    for (int i = 0; i <= 12; i++) ac_art_disc(f, w, h, x0 + (x1 - x0) * i / 12, y0 + (y1 - y0) * i / 12, r, c);
}
static void hero_art(uint16_t *f, int pose) { /* 40 x 48, running right */
    uint16_t skin = ac_rgb(240, 190, 150), hair = ac_rgb(60, 35, 25), shirt = ac_rgb(50, 120, 225), pants = ac_rgb(45, 50, 90), shoe = ac_rgb(230, 230, 235), scarf = ac_rgb(230, 60, 60);
    static const int foot_f[4][2] = {{32, 44}, {22, 40}, {10, 44}, {20, 46}}, foot_b[4][2] = {{10, 44}, {20, 46}, {32, 44}, {22, 40}}; /* x, y of the front and back foot */
    static const int hand_f[4][2] = {{34, 30}, {26, 34}, {14, 28}, {24, 34}}, hand_b[4][2] = {{14, 28}, {24, 34}, {34, 30}, {26, 34}};
    ac_art_clear(f, 40, 48);
    stamp_line(f, 40, 48, 20, 33, foot_b[pose][0], foot_b[pose][1], 3, ac_mix(pants, 0, 60));   /* back leg */
    ac_art_rect(f, 40, 48, foot_b[pose][0] - 3, foot_b[pose][1] - 1, 8, 4, shoe);
    stamp_line(f, 40, 48, 21, 20, hand_b[pose][0], hand_b[pose][1], 2, ac_mix(skin, 0, 50));  /* back arm */
    ac_art_rect(f, 40, 48, 14, 17, 14, 18, shirt); ac_art_rect(f, 40, 48, 14, 31, 14, 4, pants);
    stamp_line(f, 40, 48, 20, 33, foot_f[pose][0], foot_f[pose][1], 3, pants);                      /* front leg */
    ac_art_rect(f, 40, 48, foot_f[pose][0] - 3, foot_f[pose][1] - 1, 8, 4, shoe);
    stamp_line(f, 40, 48, 25, 20, hand_f[pose][0], hand_f[pose][1], 2, skin);  /* front arm swings the other way */
    ac_art_disc(f, 40, 48, 22, 10, 8, skin); ac_art_rect(f, 40, 48, 14, 1, 17, 6, hair); ac_art_rect(f, 40, 48, 14, 3, 5, 9, hair);
    ac_art_rect(f, 40, 48, 26, 9, 2, 2, hair);                                                       /* eye */
    ac_art_rect(f, 40, 48, 8 - pose, 15 + (pose & 1), 14, 4, scarf);                                 /* scarf tail streams behind */
}
static void props_art(uint16_t *f, int kind) { /* 40 x 36, standing on the bottom row */
    ac_art_clear(f, 40, 36);
    if (kind == 0) { /* crate */
        uint16_t w1 = ac_rgb(190, 130, 60), w2 = ac_rgb(140, 90, 40), w3 = ac_rgb(95, 60, 28);
        ac_art_rect(f, 40, 36, 4, 4, 32, 32, w1); ac_art_rect(f, 40, 36, 4, 4, 32, 3, w3); ac_art_rect(f, 40, 36, 4, 33, 32, 3, w3); ac_art_rect(f, 40, 36, 4, 4, 3, 32, w3); ac_art_rect(f, 40, 36, 33, 4, 3, 32, w3);
        for (int i = 0; i < 26; i++) { ac_art_rect(f, 40, 36, 7 + i, 7 + i, 3, 3, w2); ac_art_rect(f, 40, 36, 33 - i, 7 + i, 3, 3, w2); }
    } else if (kind == 1) { /* spikes */
        for (int s = 0; s < 4; s++) for (int y = 0; y < 22; y++) { int half = y / 3 + 1; ac_art_rect(f, 40, 36, 5 + s * 8 + 4 - half, 14 + y, half * 2, 1, y < 4 ? ac_rgb(250, 250, 255) : ac_rgb(170 - y * 3, 175 - y * 3, 190 - y * 3)); }
    } else { /* rock */
        ac_art_disc(f, 40, 36, 20, 22, 14, ac_rgb(120, 120, 135)); ac_art_rect(f, 40, 36, 4, 24, 32, 12, ac_rgb(120, 120, 135));
        ac_art_disc(f, 40, 36, 15, 18, 7, ac_rgb(150, 150, 165)); ac_art_rect(f, 40, 36, 22, 26, 10, 3, ac_rgb(90, 90, 105));
    }
}
static void make_art(void) {
    uint32_t seed = 5;
    int c = 2; for (int i = 0; i < 32; i++) { hh[i] = 20 + c * 14; c += (int)(ac_rand(&seed) % 3) - 1; if (c < 0) c = 0; if (c > 3) c = 3; } hh[32] = hh[0];
    for (int i = 0; i < 16; i++) bush_v[i] = 6 + (int)(ac_rand(&seed) % 3) * 5;
    build_profile(0, 32, 4, mountain_h, ac_rgb(78, 58, 120), ac_rgb(190, 130, 170));
    build_profile(1, 32, 2, bush_h, ac_rgb(36, 84, 78), ac_rgb(70, 140, 100));
    build_ground();
    static uint16_t hf[4][40 * 48], pf[3][40 * 36]; const uint16_t *hp[4], *pp[3];
    for (int i = 0; i < 4; i++) { hero_art(hf[i], i); hp[i] = hf[i]; }
    for (int i = 0; i < 3; i++) { props_art(pf[i], i); pp[i] = pf[i]; }
    hero = ac_sheet_build(hp, 4, 40, 48); props = ac_sheet_build(pp, 3, 40, 36);
    for (int y = 0; y < AC_H; y++) { int k = y * 256 / (VH > 0 ? VH : 1); sky_t[y] = k < 128 ? ac_mix(ac_rgb(35, 40, 110), ac_rgb(200, 90, 130), k * 2) : ac_mix(ac_rgb(200, 90, 130), ac_rgb(255, 190, 110), (k - 128) * 2); }
    for (int y = 0; y < 40; y++) { int d = y - 20; sun_hw[y] = (uint8_t)(d * d >= 400 ? 0 : (int)sqrt(400 - d * d)); }
}

static void draw(ac_target *t, void *user) {
    (void)user;
    int sx0 = scroll_px;
    for (int y = t->y0; y < t->y0 + t->h; y++) {
        int r = y - VY;
        if (r < 0 || r >= VH) continue;
        ac_hspan(t, y, 0, AC_W, sky_t[r]);
        int sy = r - (GTOP - 150);
        if (sy >= 0 && sy < 40 && sun_hw[sy]) ac_hspan(t, y, 240 - sun_hw[sy], 240 + sun_hw[sy], ac_rgb(255, 225, 140));
    }
    ac_tilelayer_draw(t, &layer[0], (sx0 * 32) >> 8, VY + GTOP - 64);
    ac_tilelayer_draw(t, &layer[1], (sx0 * 96) >> 8, VY + GTOP - 32);
    ac_tilelayer_draw(t, &layer[2], sx0, VY + GTOP);
    for (int i = 0; i < 8; i++) { int sx = obs[i].wx - sx0; if (sx > -40 && sx < AC_W) ac_sprite_blit(t, &props, obs[i].kind, sx, VY + GTOP - 32); }
    ac_sprite_blit(t, &hero, hero_frame, 56, VY + hero_y);
    ac_pool_draw(t, &pool);
}

int main(int argc, char **argv) {
    ac_out out; ac_out_open(&out, argc, argv, "runner");
    VH = out.view_h; VY = out.view_y0; GTOP = VH - GROUND_H;
    make_art();
    static uint16_t frame[AC_W * AC_H], strip[AC_W * AC_STRIP_H];
    for (int i = 0; i < AC_W * AC_H; i++) frame[i] = ac_rgb(12, 12, 16);
    int kinds[8] = {0, 1, 2, 0, 1, 0, 2, 1}, wx = 200;
    for (int i = 0; i < 8; i++) { obs[i].wx = wx; obs[i].kind = kinds[i]; wx += 230 + (i % 3) * 60; }
    uint32_t seed = 99; int ground_y = GTOP - 44, vy = 0, air = 0, tick = 0, fr = 0, speed = 5;
    hero_y = ground_y;
    ac_dirty dirty; 
    for (; fr < 12; ) {
        ac_ops setup_ops, strip_ops[AC_NSTRIPS]; memset(&setup_ops, 0, sizeof setup_ops); memset(strip_ops, 0, sizeof strip_ops);
        /* game tick at 30 Hz */
        scroll_px += speed;
        int next = -1000;
        for (int i = 0; i < 8; i++) { int sx = obs[i].wx - scroll_px; if (sx + 40 > 40 && (next == -1000 || sx < next)) next = sx; }
        if (!air && next < 112 && next > 60) { air = 1; vy = -12; for (int k = 0; k < 6; k++) ac_pool_spawn(&pool, 70, GTOP - 2, -(300 + (int)(ac_rand(&seed) % 300)), -(60 + (int)(ac_rand(&seed) % 120)), 8, ac_rgb(225, 200, 160), 2); }
        if (air) { hero_y += vy; vy += 1; if (hero_y >= ground_y) { hero_y = ground_y; air = 0; for (int k = 0; k < 16; k++) ac_pool_spawn(&pool, 76, GTOP - 4, ((int)(ac_rand(&seed) % 1400)) - 500, -(200 + (int)(ac_rand(&seed) % 700)), 12 + (int)(ac_rand(&seed) % 8), (k & 1) ? ac_rgb(255, 210, 60) : ac_rgb(255, 120, 30), 4); } }
        else for (int k = 0; k < 2; k++) ac_pool_spawn(&pool, 58, GTOP - 3, -(200 + (int)(ac_rand(&seed) % 300)), -(30 + (int)(ac_rand(&seed) % 90)), 9 + (int)(ac_rand(&seed) % 5), ac_rgb(220, 195, 155), 2);
        ac_pool_step(&pool, 14, &setup_ops);
        hero_frame = air ? 1 : (tick >> 1) & 3;
        setup_ops.mults += 3; setup_ops.rows_math += 8;   /* parallax scroll values, obstacle placement */
        tick++;
        if (tick < 10 || (tick - 10) % 4) continue;       /* draw every fourth tick so the pictures show real motion; the counters are per drawn frame */
        dirty.n = 0; ac_dirty_add(&dirty, (ac_rect){0, VY, AC_W, VH}); ac_dirty_add(&dirty, (ac_rect){8, VY + 8, 80, 24});
        ac_render_strips(frame, strip, draw, NULL, VY, VH, strip_ops);
        if (ac_dirty_px(&dirty) != (uint32_t)(AC_W * VH)) { fprintf(stderr, "dirty list sent %u pixels, expected %d: the HUD rectangle should merge into the view\n", ac_dirty_px(&dirty), AC_W * VH); return 1; }
        ac_out_frame(&out, fr++, frame, &setup_ops, strip_ops);
    }
    ac_out_meta(&out, "tables_bytes", VH + 40 + 8 * (int)sizeof(obstacle) + (int)sizeof(ac_pool) + 3 * 128 + 33 * 4 + 16 * 4);
    ac_out_meta(&out, "tex_bytes", (ntiles[0] + ntiles[1] + ntiles[2]) * 512 + 3 * 128 + 2 * 3 * 4);
    ac_out_meta(&out, "sheet_bytes", (long)ac_sheet_bytes(&hero) + (long)ac_sheet_bytes(&props));
    ac_out_close(&out);
    printf("%s: 12 frames in %s (tiles %d %d %d)\n", out.name, out.dir, ntiles[0], ntiles[1], ntiles[2]);
    return 0;
}
