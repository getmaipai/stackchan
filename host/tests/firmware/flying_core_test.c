/* Host test of maipai_flying_core.h (patch UX31, Flying): the lean moves the plane (roll sideways, a forward lean up), the speed is capped, rings come on a schedule and grow, a ring with the plane in its
 * hole scores, a miss costs a chance and the third ends the game, every event leaves a visible cue, the autopilot can play, standing still cannot, and the dirty rectangles cover what moved.
 * Placement: host-side test. Upstream: none. */
#include <stdio.h>
#include <string.h>
#include "maipai_flying_core.h"

#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); return 1; } } while (0)

static int covered(const fy_rect_t* rr, int cnt, int x, int y, int w, int h)   /* the box lies in one of the rectangles (clipped to the glass) */
{
    if (x < 0) { w += x; x = 0; }
    if (y < 0) { h += y; y = 0; }
    if (x + w > 320) w = 320 - x;
    if (y + h > 240) h = 240 - y;
    if (w <= 0 || h <= 0) return 1;
    for (int i = 0; i < cnt; i++) if (x >= rr[i].x && y >= rr[i].y && x + w <= rr[i].x + rr[i].w && y + h <= rr[i].y + rr[i].h) return 1;
    return 0;
}

int main(void)
{
    fy_t g;
    fy_init(&g, 4);
    CHECK(g.phase == FY_PLAY && fy_plane_x(&g) == FY_PX0 && fy_plane_y(&g) == FY_PY0 && g.rings == 0 && g.misses == 0);
    { /* flat holds the plane, a roll right moves it right, left moves it left, a forward lean moves it up the glass and a back lean down; a small lean moves it too; readings past full scale are clamped */
        fy_t a, b, c, d, e, f, h;
        fy_init(&a, 4); b = a; c = a; d = a; e = a; f = a; h = a;
        for (int i = 0; i < 12; i++) { fy_step(&a, 0, 0); fy_step(&b, 500, 0); fy_step(&c, -500, 0); fy_step(&d, 0, 500); fy_step(&e, 0, -500); fy_step(&h, 60, 0); }
        CHECK(fy_plane_x(&a) == FY_PX0 && fy_plane_y(&a) == FY_PY0);
        CHECK(fy_plane_x(&b) > FY_PX0 + 40 && fy_plane_y(&b) == FY_PY0);
        CHECK(fy_plane_x(&c) < FY_PX0 - 40 && fy_plane_y(&c) == FY_PY0);
        CHECK(fy_plane_y(&d) < FY_PY0 - 20 && fy_plane_x(&d) == FY_PX0);
        CHECK(fy_plane_y(&e) > FY_PY0 + 20 && fy_plane_x(&e) == FY_PX0);
        CHECK(fy_plane_x(&h) > FY_PX0 + 2);
        for (int i = 0; i < 60; i++) { fy_step(&f, 3000, 3000); }
        CHECK(fy_plane_x(&f) <= FY_PX0 + FY_RX && fy_plane_x(&f) >= FY_PX0 + FY_RX - 1 && fy_plane_y(&f) >= FY_PY0 - FY_RY - 1 && fy_plane_y(&f) <= FY_PY0 - FY_RY + 1);
    }
    { /* the speed is capped on both axes, also when the lean flips from one end to the other */
        fy_t a;
        fy_init(&a, 4);
        int worst = 0;
        for (int i = 0; i < 400 && a.phase == FY_PLAY; i++) {
            const int32_t bx = a.px, by = a.py;
            fy_step(&a, ((i / 9) % 2) ? 1000 : -1000, ((i / 11) % 2) ? 1000 : -1000);
            const int mx = (int)(a.px > bx ? a.px - bx : bx - a.px), my = (int)(a.py > by ? a.py - by : by - a.py);
            if (mx > worst) worst = mx;
            if (my > worst) worst = my;
        }
        CHECK(worst <= FY_SLIDE * 256 && worst >= (FY_SLIDE - 1) * 256);
    }
    { /* rings come on a schedule: the first about four ticks in, never more than three at once, each grows every tick up to full size, and a ring is gone a few ticks after it is decided */
        fy_t a;
        fy_init(&a, 7);
        int first = -1, spawns = 0, most = 0;
        for (int t = 1; t < 30 * 30 && a.phase == FY_PLAY; t++) {
            fy_t before = a;
            int r, p;
            fy_autopilot(&a, &r, &p);
            fy_step(&a, r, p);
            int alive = 0;
            for (int i = 0; i < FY_RINGS; i++) {
                if (a.state[i] != FY_R_FREE) alive++;
                if (a.state[i] != FY_R_FREE && before.state[i] != FY_R_FREE && a.age[i] == before.age[i] + 1) CHECK(fy_hw(&a, i) >= fy_hw(&before, i));
                if (a.state[i] != FY_R_FREE && before.state[i] == FY_R_FREE) {
                    spawns++;
                    if (first < 0) first = t;
                    CHECK(a.age[i] == 0 && fy_hw(&a, i) == FY_HW0 && fy_ring_cx(&a, i) == FY_VPX && fy_ring_cy(&a, i) == FY_VPY);
                    CHECK(a.ox[i] >= -80 && a.ox[i] <= 80 && a.oy[i] >= -35 && a.oy[i] <= 35);
                }
            }
            if (alive > most) most = alive;
        }
        CHECK(first >= 3 && first <= 6 && spawns >= 15 && most == FY_RINGS);
        fy_t b;
        fy_init(&b, 7);
        b.state[0] = FY_R_FLY; b.life[0] = 100; b.age[0] = 100; b.ox[0] = 50; b.oy[0] = -20;
        CHECK(fy_hw(&b, 0) == FY_HWMAX && fy_ring_cx(&b, 0) == FY_VPX + 50 && fy_ring_cy(&b, 0) == FY_VPY - 20);
        b.age[0] = 0;
        CHECK(fy_hw(&b, 0) == FY_HW0);
    }
    { /* a ring at full size with the plane in its hole scores, sets its event and its cue (the ring pulses) and goes after the cue; a miss costs a chance and the third ends the game */
        fy_t a;
        fy_init(&a, 4);
        a.since = -30000;
        a.state[0] = FY_R_FLY; a.life[0] = 90; a.age[0] = 89; a.ox[0] = 0; a.oy[0] = 13;   /* the plane rests at (160, 125): the ring's center is (160, 125) */
        fy_step(&a, 0, 0);
        CHECK(a.state[0] == FY_R_SCORED && a.rings == 1 && a.misses == 0 && (a.events & FY_E_RING) && a.cue_t[FY_CUE_RING] > 0);
        for (int i = 0; i < FY_CUE_TICKS + 1; i++) fy_step(&a, 0, 0);
        CHECK(a.state[0] == FY_R_FREE && a.cue_t[FY_CUE_RING] == 0);
        fy_t b;
        fy_init(&b, 4);
        b.since = -30000;
        for (int k = 0; k < 3; k++) {
            b.state[k] = FY_R_FLY; b.life[k] = 90; b.age[k] = 89; b.ox[k] = 70; b.oy[k] = -30;   /* far from the plane at rest */
            fy_step(&b, 0, 0);
            CHECK(b.state[k] == FY_R_MISSED && b.misses == k + 1 && (b.events & FY_E_MISS) && b.cue_t[FY_CUE_MISS] > 0 && b.rings == 0);
            if (k < 2) CHECK(b.phase == FY_PLAY && !(b.events & FY_E_HIT)); else CHECK(b.phase == FY_OVER && (b.events & FY_E_HIT) && b.cue_t[FY_CUE_HIT] > 0);
        }
        const fy_t frozen = b;
        fy_step(&b, 1000, 1000);
        CHECK(memcmp(&frozen, &b, sizeof(b)) == 0);   /* a finished game stays finished */
        fy_t c;   /* the edge of the hole counts, one px past it does not */
        fy_init(&c, 4);
        c.since = -30000;
        c.state[0] = FY_R_FLY; c.life[0] = 90; c.age[0] = 89; c.ox[0] = FY_HOLE; c.oy[0] = 13 - FY_HOLE;
        fy_step(&c, 0, 0);
        CHECK(c.rings == 1);
        fy_init(&c, 4);
        c.since = -30000;
        c.state[0] = FY_R_FLY; c.life[0] = 90; c.age[0] = 89; c.ox[0] = FY_HOLE + 1; c.oy[0] = 13;
        fy_step(&c, 0, 0);
        CHECK(c.rings == 0 && c.misses == 1);
    }
    { /* the same seed gives the same course; another seed another */
        fy_t a, b, c;
        fy_init(&a, 9); fy_init(&b, 9); fy_init(&c, 10);
        for (int i = 0; i < 300; i++) { fy_step(&a, (i % 40) * 25 - 500, 300); fy_step(&b, (i % 40) * 25 - 500, 300); fy_step(&c, (i % 40) * 25 - 500, 300); }
        CHECK(memcmp(&a, &b, sizeof(a)) == 0 && memcmp(&a, &c, sizeof(a)) != 0);
    }
    { /* the autopilot plays a long game; standing still does not last */
        int survived = 0, idle_dead = 0, idle_longest = 0, auto_total = 0, best = 0, idle_best = 0;
        for (uint32_t seed = 1; seed <= 20; seed++) {
            fy_t a, b;
            fy_init(&a, seed); fy_init(&b, seed);
            int r, p, t = 0;
            while (a.phase == FY_PLAY && t++ < 30 * 150) { fy_autopilot(&a, &r, &p); fy_step(&a, r, p); }
            if (a.phase == FY_PLAY) survived++;
            auto_total += fy_seconds(&a);
            if (a.rings > best) best = a.rings;
            t = 0;
            while (b.phase == FY_PLAY && t++ < 30 * 150) fy_step(&b, 0, 0);
            if (b.phase == FY_OVER) { idle_dead++; if (fy_seconds(&b) > idle_longest) idle_longest = fy_seconds(&b); if (b.rings > idle_best) idle_best = b.rings; }
        }
        printf("flying: the autopilot lasted 150 s on %d of 20 courses (%d s on average, up to %d rings); standing still ended %d of 20, the longest %d s (at most %d rings)\n", survived, auto_total / 20, best, idle_dead, idle_longest, idle_best);
        CHECK(survived >= 18 && idle_dead == 20 && idle_longest <= 60 && idle_best <= 8);
    }
    { /* the dirty rectangles cover the plane's old and new place and every ring strip that changed, at both sizes, and stay thin */
        long total = 0, worst = 0, steps = 0;
        int max_rects = 0;
        for (uint32_t seed = 1; seed <= 12; seed++) {
            fy_t s;
            fy_init(&s, seed);
            for (int t = 0; t < 30 * 90 && s.phase == FY_PLAY; t++) {
                fy_t n = s;
                int r, p;
                fy_autopilot(&n, &r, &p);
                fy_step(&n, r, p);
                fy_rect_t rr[FY_MAXRECT];
                const int cnt = fy_dirty(&s, &n, rr);
                CHECK(cnt <= FY_MAXRECT);
                if (cnt > max_rects) max_rects = cnt;
                const fy_t* st[2] = {&s, &n};
                for (int k = 0; k < 2; k++) {
                    if (s.px == n.px && s.py == n.py) break;
                    CHECK(covered(rr, cnt, fy_plane_x(st[k]) - 18, fy_plane_y(st[k]) - 12, 36, 21));
                }
                for (int i = 0; i < FY_RINGS; i++) {   /* a ring that grew: its strips at the new size are covered (they are the pixels that changed) */
                    if (n.state[i] == FY_R_FREE) continue;
                    for (int w = 0; w < 4; w++) {
                        int x, y, ww, hh;
                        fy_strip(fy_ring_cx(&n, i), fy_ring_cy(&n, i), fy_hw(&n, i), w, &x, &y, &ww, &hh);
                        CHECK(covered(rr, cnt, x, y, ww, hh) || (s.state[i] != FY_R_FREE && s.age[i] + 1 == n.age[i] && fy_hw(&s, i) == fy_hw(&n, i) && fy_ring_cx(&s, i) == fy_ring_cx(&n, i) && fy_ring_cy(&s, i) == fy_ring_cy(&n, i) && s.state[i] == n.state[i]));
                    }
                    if (s.state[i] != FY_R_FREE) for (int w = 0; w < 4; w++) {   /* and the strips it had */
                        int x, y, ww, hh;
                        fy_strip(fy_ring_cx(&s, i), fy_ring_cy(&s, i), fy_hw(&s, i), w, &x, &y, &ww, &hh);
                        CHECK(covered(rr, cnt, x, y, ww, hh) || (fy_hw(&s, i) == fy_hw(&n, i) && fy_ring_cx(&s, i) == fy_ring_cx(&n, i) && fy_ring_cy(&s, i) == fy_ring_cy(&n, i) && s.state[i] == n.state[i]));
                    }
                }
                long px = 0;
                for (int i = 0; i < cnt; i++) px += (long)rr[i].w * rr[i].h;
                total += px; steps++;
                if (px > worst) worst = px;
                s = n;
            }
        }
        printf("flying: dirty area per tick: mean %ld px, worst %ld px, at most %d rectangles (the screen is 76,800)\n", total / steps, worst, max_rects);
        CHECK(total / steps < 6500 && worst < 16000);
    }
    puts("flying_core_test: all passed");
    return 0;
}
