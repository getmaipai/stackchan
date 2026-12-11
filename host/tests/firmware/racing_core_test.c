/* Host test of maipai_racing_core.h (patch UX30, Racing): the lean slides the car, the speed is capped, cars come on a schedule and speed up with the distance, a dodge scores, a touch ends the
 * game, every event leaves a visible cue, the autopilot can play, standing still cannot, and the dirty rectangles cover what moved. Placement: host-side test. Upstream: none. */
#include <stdio.h>
#include <string.h>
#include "maipai_racing_core.h"

#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); return 1; } } while (0)

int main(void)
{
    rc_t g;
    rc_init(&g, 4);
    CHECK(g.phase == RC_PLAY && rc_car_px(&g) == rc_lane_cx(1) && rc_meters(&g) == 0 && g.v16 == RC_V0 && g.passed == 0);
    { /* flat holds the car in the middle lane, a lean right slides it right, left slides it left, the pitch is ignored, and the car stays on the road */
        rc_t a, b, c, d;
        rc_init(&a, 4); b = a; c = a; d = a;
        for (int i = 0; i < 12; i++) { rc_step(&a, 0, 0); rc_step(&b, 500, 0); rc_step(&c, -500, 0); rc_step(&d, 0, 900); }
        CHECK(rc_car_px(&a) == rc_lane_cx(1));
        CHECK(rc_car_px(&b) > rc_lane_cx(1) + 15 && rc_car_px(&c) < rc_lane_cx(1) - 15);
        CHECK(rc_car_px(&d) == rc_car_px(&a));
        rc_t e, f, h;
        rc_init(&e, 4); f = e; h = e;
        for (int i = 0; i < 60; i++) { rc_step(&e, 1000, 0); rc_step(&f, -1000, 0); rc_step(&h, 60, 0); }
        CHECK(rc_car_px(&e) >= rc_lane_cx(2) - 1 && rc_car_px(&e) <= rc_lane_cx(2));   /* a full lean reaches the center of the outer lane and no further */
        CHECK(rc_car_px(&f) <= rc_lane_cx(0) + 1 && rc_car_px(&f) >= rc_lane_cx(0));
        CHECK(rc_car_px(&h) > rc_lane_cx(1));                                              /* a small lean moves it too */
        rc_t k;
        rc_init(&k, 4);
        rc_step(&k, 2500, 0);
        CHECK(rc_car_px(&k) <= rc_lane_cx(2));                                              /* a reading past full scale is clamped */
    }
    { /* the sideways speed is capped, also when the lean flips from one end to the other every few ticks */
        rc_t a;
        rc_init(&a, 4);
        int worst = 0;
        for (int i = 0; i < 400 && a.phase == RC_PLAY; i++) {
            const int32_t before = a.x;
            rc_step(&a, ((i / 7) % 2) ? 1000 : -1000, 0);
            const int mv = (int)(a.x > before ? a.x - before : before - a.x);
            if (mv > worst) worst = mv;
        }
        CHECK(worst <= RC_SLIDE * 256);
        CHECK(worst >= (RC_SLIDE - 1) * 256);   /* and it does reach the limit: the car is not sluggish */
    }
    { /* cars to dodge come on a schedule: the first about a second in, then 200 px or more of road apart, never twice in the same lane in a row, and the road speeds up with the distance */
        rc_t a;
        rc_init(&a, 7);
        int first_tick = -1, spawns = 0, last_lane = -2;
        int worst_gap = 100000;
        for (int t = 1; t < 30 * 40; t++) {
            rc_t before = a;
            rc_step(&a, 0, 0);
            int newest = -1;
            for (int i = 0; i < RC_CARS; i++) if (a.ol[i] >= 0 && (before.ol[i] < 0 || before.oy[i] > a.oy[i])) newest = i;
            if (newest >= 0) {
                if (first_tick < 0) first_tick = t;
                spawns++;
                CHECK(a.oy[newest] == -RC_CARH && a.ol[newest] != last_lane);
                last_lane = a.ol[newest];
                for (int i = 0; i < RC_CARS; i++) if (i != newest && a.ol[i] >= 0 && a.oy[i] + RC_CARH < worst_gap) worst_gap = a.oy[i] + RC_CARH;   /* where the car ahead is when a new one appears */
            }
            if (a.phase == RC_OVER) break;
        }
        CHECK(first_tick >= 20 && first_tick <= 45);
        CHECK(spawns >= 2);
        CHECK(worst_gap >= RC_GAP_MIN - 12 || worst_gap == 100000);
        rc_t b;
        rc_init(&b, 7);
        b.dist16 = 400u * 256u;
        rc_step(&b, 0, 0);
        CHECK(b.v16 > RC_V0 && b.v16 <= RC_VMAX);
        b.dist16 = 9000u * 256u;
        rc_step(&b, 0, 0);
        CHECK(b.v16 == RC_VMAX);
    }
    { /* a speed up (a whole px a tick more) sets its event, its cue and the edge flash */
        rc_t a;
        rc_init(&a, 4);
        int ups = 0;
        for (int t = 0; t < 30 * 90 && a.phase == RC_PLAY; t++) {
            int r, p;
            rc_autopilot(&a, &r, &p);
            rc_step(&a, r, p);
            if (a.events & RC_E_SPEEDUP) { ups++; CHECK(a.cue_t[RC_CUE_SPEEDUP] > 0 && rc_edge(&a) != RC_EDGE_NONE); }
        }
        CHECK(ups >= 2);
    }
    { /* a car that leaves the bottom is a dodge: it scores, sets its event and its cue; a car on the player's car ends the game */
        rc_t a;
        rc_init(&a, 4);
        a.ol[0] = 0; a.oy[0] = 238;   /* lane 0, the car in lane 1 */
        a.gap = 30000;
        rc_step(&a, 0, 0);
        CHECK(a.phase == RC_PLAY && a.passed == 1 && (a.events & RC_E_PASSED) && a.ol[0] == -1 && a.cue_t[RC_CUE_PASSED] > 0 && rc_edge(&a) == RC_EDGE_PASSED);
        rc_step(&a, 0, 0);
        CHECK(!(a.events & RC_E_PASSED));
        for (int i = 0; i < RC_CUE_TICKS + 1; i++) rc_step(&a, 0, 0);
        CHECK(a.cue_t[RC_CUE_PASSED] == 0 && rc_edge(&a) == RC_EDGE_NONE);   /* the flash ends */
        rc_t b;
        rc_init(&b, 4);
        b.gap = 30000;
        b.ol[1] = 1; b.oy[1] = RC_CAR_Y - RC_CARH + 20;   /* in the player's lane, overlapping by 20 rows after the move */
        rc_step(&b, 0, 0);
        CHECK(b.phase == RC_OVER && (b.events & RC_E_HIT) && b.cue_t[RC_CUE_HIT] > 0 && rc_edge(&b) == RC_EDGE_HIT);
        const rc_t frozen = b;
        rc_step(&b, 1000, 0);
        CHECK(memcmp(&frozen, &b, sizeof(b)) == 0);   /* a finished game stays finished */
        rc_t c;
        rc_init(&c, 4);
        c.gap = 30000;
        c.ol[0] = 0; c.oy[0] = RC_CAR_Y - RC_CARH + 20;   /* the same place in another lane: a near miss, no hit */
        rc_step(&c, 0, 0);
        CHECK(c.phase == RC_PLAY);
        rc_t d;
        rc_init(&d, 4);
        d.gap = 30000;
        d.ol[0] = 2; d.oy[0] = RC_CAR_Y - RC_CARH + 20;   /* the car slid toward it: one lane over touches at the lane's edge */
        for (int i = 0; i < 40; i++) { rc_step(&d, 1000, 0); if (d.phase == RC_OVER) break; d.oy[0] = RC_CAR_Y - RC_CARH + 20; }
        CHECK(d.phase == RC_OVER);
    }
    { /* the same seed gives the same course */
        rc_t a, b;
        rc_init(&a, 9); rc_init(&b, 9);
        for (int i = 0; i < 300; i++) { rc_step(&a, (i % 40) * 25 - 500, 0); rc_step(&b, (i % 40) * 25 - 500, 0); }
        CHECK(memcmp(&a, &b, sizeof(a)) == 0);
        rc_t c;
        rc_init(&c, 10);
        for (int i = 0; i < 300; i++) rc_step(&c, (i % 40) * 25 - 500, 0);
        CHECK(memcmp(&a, &c, sizeof(a)) != 0);
    }
    { /* the autopilot plays a long game; standing still does not last */
        int survived = 0, idle_dead = 0, idle_longest = 0, auto_total = 0, best = 0;
        for (uint32_t seed = 1; seed <= 20; seed++) {
            rc_t a, b;
            rc_init(&a, seed); rc_init(&b, seed);
            int r, p, t = 0;
            while (a.phase == RC_PLAY && t++ < 30 * 150) { rc_autopilot(&a, &r, &p); rc_step(&a, r, p); }
            if (a.phase == RC_PLAY) survived++;
            auto_total += rc_seconds(&a);
            if (rc_meters(&a) > best) best = rc_meters(&a);
            t = 0;
            while (b.phase == RC_PLAY && t++ < 30 * 150) rc_step(&b, 0, 0);
            if (b.phase == RC_OVER) { idle_dead++; if (rc_seconds(&b) > idle_longest) idle_longest = rc_seconds(&b); }
        }
        printf("racing: the autopilot lasted 150 s on %d of 20 courses (%d s on average, up to %d m); standing still ended %d of 20, the longest %d s\n", survived, auto_total / 20, best, idle_dead, idle_longest);
        CHECK(survived >= 18 && idle_dead == 20 && idle_longest <= 40);
    }
    { /* the dirty rectangles cover the car's old and new place and every car to dodge, and stay thin */
        long total = 0, worst = 0, steps = 0;
        int max_rects = 0;
        for (uint32_t seed = 1; seed <= 12; seed++) {
            rc_t s;
            rc_init(&s, seed);
            for (int t = 0; t < 30 * 90 && s.phase == RC_PLAY; t++) {
                rc_t n = s;
                int r, p;
                rc_autopilot(&n, &r, &p);
                rc_step(&n, r, p);
                rc_rect_t rr[RC_MAXRECT];
                const int cnt = rc_dirty(&s, &n, rr);
                CHECK(cnt <= RC_MAXRECT);
                if (cnt > max_rects) max_rects = cnt;
                const rc_t* st[2] = {&s, &n};
                for (int k = 0; k < 2 && s.x != n.x; k++) {   /* the car at both places: all four corners lie in one rectangle */
                    const int cx = rc_car_px(st[k]);
                    int hit = 0;
                    for (int i = 0; i < cnt; i++) hit |= cx - RC_CARW / 2 >= rr[i].x && RC_CAR_Y >= rr[i].y && cx + RC_CARW / 2 <= rr[i].x + rr[i].w && RC_CAR_Y + RC_CARH <= rr[i].y + rr[i].h;
                    CHECK(hit);
                }
                for (int i = 0; i < RC_CARS; i++) {   /* a car to dodge: its new top row and its old bottom row are covered */
                    if (n.ol[i] >= 0 && s.ol[i] >= 0 && n.oy[i] != s.oy[i] && n.oy[i] > s.oy[i] && n.oy[i] - s.oy[i] <= 12) {
                        const int x = rc_lane_cx(n.ol[i]);
                        int top = 0, bottom = 0;
                        for (int k = 0; k < cnt; k++) {
                            const int in_x = x - RC_CARW / 2 >= rr[k].x && x + RC_CARW / 2 <= rr[k].x + rr[k].w;
                            if (n.oy[i] >= 0 && n.oy[i] < 240) top |= in_x && n.oy[i] >= rr[k].y && n.oy[i] < rr[k].y + rr[k].h;
                            else top = 1;
                            if (s.oy[i] + RC_CARH - 1 < 0 || s.oy[i] + RC_CARH - 1 >= 240) bottom = 1; else bottom |= in_x && s.oy[i] + RC_CARH - 1 >= rr[k].y && s.oy[i] + RC_CARH - 1 < rr[k].y + rr[k].h;
                        }
                        CHECK(top && bottom);
                    }
                }
                {   /* the lane dashes, row by row: every row whose dash pixel changed lies in a rectangle that covers the dash's columns */
                    for (int y = 0; y < 240; y++) {
                        const int sa = rc_scroll(&s) % RC_DASH_P, sb = rc_scroll(&n) % RC_DASH_P;
                        const int da = ((y - sa) % RC_DASH_P + RC_DASH_P) % RC_DASH_P < RC_DASH_L, db = ((y - sb) % RC_DASH_P + RC_DASH_P) % RC_DASH_P < RC_DASH_L;
                        if (da == db) continue;
                        for (int line = 0; line < 2; line++) {
                            int hit = 0;
                            for (int i = 0; i < cnt; i++) hit |= rc_dash_x(line) >= rr[i].x && rc_dash_x(line) + RC_DASH_W <= rr[i].x + rr[i].w && y >= rr[i].y && y < rr[i].y + rr[i].h;
                            CHECK(hit);
                        }
                    }
                }
                long px = 0;
                for (int i = 0; i < cnt; i++) px += (long)rr[i].w * rr[i].h;
                total += px; steps++;
                if (px > worst) worst = px;
                s = n;
            }
        }
        printf("racing: dirty area per tick: mean %ld px, worst %ld px, at most %d rectangles (the screen is 76,800)\n", total / steps, worst, max_rects);
        CHECK(total / steps < 6500 && worst < 16000);
    }
    puts("racing_core_test: all passed");
    return 0;
}
