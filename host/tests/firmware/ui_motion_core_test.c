/* Host test of the motion core (patch UX36, docs/design/unit-ui-motion.md): the easing functions have their endpoints and never decrease, the timeline behaves, every animation's frames at its own rate
 * return dirty rectangles that lie inside the animation's allowed region (and each frame and the mean stay under the rule's 16,000 and 6,500 px), the quiet flag returns the still frame at any time, the
 * same time gives the same frame, a changed frame always has a dirty rectangle and an unchanged one has none, and the moving parts keep their promises (one Wi-Fi arc at a time, the plug only grows, the
 * click is 2 px, the shine stays on the filled bar, the ring moves a few degrees a frame). Build: cc -std=c99 -Wall -Wextra -Werror -I<dir with the two headers> ui_motion_core_test.c -lm */
#include <stdio.h>
#include <stdlib.h>
#include "maipai_ui_motion_core.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

static long area_of(const mum_dirty_t* d)
{
    long a = 0;
    for (int i = 0; i < d->n; i++) a += mum_rect_px(d->r[i]);
    if (d->full) a += (long)MBU_W * MBU_H;
    return a;
}

int main(void)
{
    /* easing: endpoints 0 and 1000, never decreasing, never leaving 0 to 1000; ease-out is fast at first, the smooth step is slow at both ends */
    CHECK(mum_ease_out(0) == 0 && mum_ease_out(1000) == 1000 && mum_ease_inout(0) == 0 && mum_ease_inout(1000) == 1000);
    CHECK(mum_ease_out(-50) == 0 && mum_ease_out(5000) == 1000 && mum_ease_inout(-50) == 0 && mum_ease_inout(5000) == 1000);
    int last_o = -1, last_i = -1;
    for (int t = 0; t <= 1000; t++) {
        const int o = mum_ease_out(t), i = mum_ease_inout(t);
        CHECK(o >= last_o && i >= last_i && o >= 0 && o <= 1000 && i >= 0 && i <= 1000);
        last_o = o;
        last_i = i;
    }
    CHECK(mum_ease_out(500) == 875);                                   /* 1 - 0.5^3 */
    CHECK(mum_ease_inout(500) == 500 && mum_ease_inout(100) < 100 && mum_ease_inout(900) > 900);
    CHECK(mum_ease_out(100) > 100 && mum_ease_out(100) == 271);       /* never linear */
    CHECK(mum_lerp(10, 110, 0) == 10 && mum_lerp(10, 110, 1000) == 110 && mum_lerp(110, 10, 500) == 60 && mum_lerp(0, 100, 5000) == 100);
    CHECK(mum_q(0, 4) == 0 && mum_q(1000, 4) == 4 && mum_q(500, 4) == 2);

    /* the timeline */
    const mum_tl_t once = {100, 400, 0}, loop = {0, 500, 1000};
    CHECK(mum_tl_at(&once, 0) == 0 && mum_tl_at(&once, 100) == 0 && mum_tl_at(&once, 300) == 500 && mum_tl_at(&once, 500) == 1000 && mum_tl_at(&once, 99999) == 1000);
    CHECK(mum_tl_at(&loop, 250) == 500 && mum_tl_at(&loop, 600) == 1000 && mum_tl_at(&loop, 1250) == 500 && mum_tl_at(&loop, 1000) == 0);
    CHECK(mum_tl_at(NULL, 5) == 0);
    CHECK(mum_progress(0, 0) == 1000 && mum_progress(100, 400) == 250);

    /* the sine table and the ring box */
    CHECK(mum_sin(0) == 0 && mum_sin(30) == 500 && mum_sin(90) == 1000 && mum_sin(180) == 0 && mum_sin(270) == -1000 && mum_cos(0) == 1000 && mum_cos(60) == 500 && mum_sin(-30) == -500);
    {
        const mum_rect_t whole = mum_ring_span_box(160, 116, 128, 0, 360), ring = mum_ring_box();
        CHECK(mum_rect_inside(whole, ring));
        CHECK(whole.w >= 128 && whole.h >= 128);                      /* the centre line of the stroke plus the pad covers the ring */
        const mum_rect_t q = mum_ring_span_box(160, 116, 128, 0, 90);   /* 12 to 3 o'clock: the upper right quarter */
        CHECK(q.x <= 160 && q.x + q.w >= 160 + 59 && q.y <= 116 - 59 && q.y + q.h >= 116);
        const mum_rect_t a = mum_ring_span_box(160, 116, 128, 100, 40), b = mum_ring_span_box(160, 116, 128, 40, 100);
        CHECK(a.x == b.x && a.y == b.y && a.w == b.w && a.h == b.h);   /* the order of the two angles does not matter */
    }

    /* every animation, at its own rate, over two loops */
    for (int anim = 1; anim < MBU_ANIM_COUNT; anim++) {
        const mum_anim_t* A = &MUM_ANIMS[anim];
        CHECK(A->id == anim && A->name != NULL && A->fps > 0 && A->fps <= MUM_FPS_MAX && A->loop_ms >= 1000 && A->state_bytes > 0 && A->state_bytes <= 16);
        CHECK(sizeof(mum_state_t) <= 16);
        const int frames = (int)((long)A->loop_ms * A->fps / 1000);
        mum_state_t prev, cur, again;
        mum_dirty_t d, d2;
        long sum = 0, worst = 0;
        int changed_frames = 0, full_frames = 0, painted_frames = 0;
        memset(&prev, 0, sizeof(prev));
        for (int i = 0; i < 2 * frames; i++) {
            const uint32_t ms = mum_frame_ms(anim, i);
            mum_anim_frame(anim, ms, 0, i == 0 ? NULL : &prev, &cur, &d);
            /* same time, same frame (the caller passes the time; nothing else matters) */
            mum_anim_frame(anim, ms, 0, i == 0 ? NULL : &prev, &again, &d2);
            CHECK(memcmp(&cur, &again, sizeof(cur)) == 0 && d.n == d2.n && d.full == d2.full && memcmp(d.r, d2.r, sizeof(d.r[0]) * d.n) == 0);
            if (i > 0) {
                const int same = memcmp(&prev, &cur, A->state_bytes) == 0;
                if (same) CHECK(d.n == 0 && d.full == 0);              /* nothing moved: nothing is invalidated */
                else { if (!(d.n > 0 || d.full)) printf("no dirty rectangle for a changed frame: %s frame %d\n", A->name, i); CHECK(d.n > 0 || d.full); }   /* something moved: it is invalidated */
                if (!same) changed_frames++;
                CHECK(d.n <= MUM_MAX_RECTS);
                if (!mum_dirty_in_region(anim, &d)) printf("outside the region: %s frame %d\n", A->name, i);
                CHECK(mum_dirty_in_region(anim, &d));                  /* every rectangle lies inside the allowed region */
                for (int k = 0; k < d.n; k++) CHECK(d.r[k].x >= 0 && d.r[k].y >= 0 && d.r[k].x + d.r[k].w <= MBU_W && d.r[k].y + d.r[k].h <= MBU_H && d.r[k].w > 0 && d.r[k].h > 0);
                if (d.full) full_frames++;
                else { const long a = area_of(&d); sum += a; if (a > worst) worst = a; if (a > 0) painted_frames++; }
            }
            prev = cur;
        }
        /* the rule: at most 16,000 px worst, 6,500 px mean per frame (rectangle areas, a bit more than the changed pixels) */
        if (worst > MUM_RULE_WORST_PX || sum / (2 * frames - 1) > MUM_RULE_MEAN_PX) printf("rule: %s worst %ld mean %ld\n", A->name, worst, sum / (2 * frames - 1));
        CHECK(worst <= MUM_RULE_WORST_PX && sum / (2 * frames - 1) <= MUM_RULE_MEAN_PX);
        CHECK(changed_frames > 0);                                      /* it does move */
        CHECK(full_frames <= (anim == MBU_ANIM_ADOPT ? 4 : 0));         /* only the adopting demo's face is a full frame: the hello, and the demo starting over (twice a loop) */
        (void)painted_frames;

        /* quiet: the still frame at any time, no dirty rectangle against itself, no loop */
        mum_state_t still0, still1, still2;
        mum_dirty_t dq;
        mum_anim_frame(anim, 0, 1, NULL, &still0, &dq);
        mum_anim_frame(anim, 777, 1, &still0, &still1, &dq);
        if (anim != MBU_ANIM_ADOPT && anim != MBU_ANIM_UPDATE_SHINE) {
            CHECK(memcmp(&still0, &still1, A->state_bytes) == 0 && dq.n == 0 && !dq.full);
            mum_anim_frame(anim, 123456, 1, &still1, &still2, &dq);
            CHECK(memcmp(&still1, &still2, A->state_bytes) == 0 && dq.n == 0);
        }
    }

    /* quiet, per animation: the still is the last frame of the entry */
    {
        mum_state_t a, b;
        mum_dirty_t d;
        mum_anim_frame(MBU_ANIM_WIFI_PULSE, 9999, 1, NULL, &a, &d);
        CHECK(a.wifi.name == 4 && a.wifi.arc[0] == 3 && a.wifi.arc[1] == 3 && a.wifi.arc[2] == 3);
        mum_anim_frame(MBU_ANIM_USB_PLUG, 9999, 1, NULL, &a, &d);
        CHECK(a.usb.scale == 1000 && a.usb.gap == 0 && a.usb.bounce == 0 && a.usb.vis == 4 && a.usb.glow == 3);   /* plug seated, port lit */
        mum_anim_frame(MBU_ANIM_BOOT_LOGO, 0, 1, NULL, &a, &d);
        CHECK(a.boot.mark == MUM_BOOT_UNITS);
        mum_anim_frame(MBU_ANIM_DONE_CHECK, 0, 1, NULL, &a, &d);
        CHECK(a.done.check == MUM_CHECK_UNITS);
        mum_anim_frame(MBU_ANIM_UPDATE_SHINE, 100, 1, NULL, &a, &d);
        CHECK(a.upd.on == 0);
        mum_anim_frame(MBU_ANIM_RESET_RING, 700, 1, NULL, &a, &d);
        CHECK(a.reset.a0 == 0);
        /* adopting, quiet: every step's still is its caption at full level and its arc, whatever the time; step 4 is the face */
        for (int step = 0; step <= MBU_ADOPT_LAST; step++) {
            mum_in_t in;
            memset(&in, 0, sizeof(in));
            in.step = step;
            in.from_step = step - 1;
            in.from_deg = step > 0 ? mbu_adopt_deg(step - 1) : 0;
            for (uint32_t since = 0; since < 3000; since += 777) {
                in.since = since;
                in.ms = since + 40000;
                mum_adopt_frame(&in, 1, NULL, &a.adopt, &d);
                mum_adopt_frame(&in, 1, NULL, &b.adopt, &d);
                CHECK(a.adopt.deg == mbu_adopt_deg(step) && memcmp(&a.adopt, &b.adopt, sizeof(a.adopt)) == 0);
                CHECK(step != MBU_ADOPT_STEPS ? (a.adopt.cap == step && a.adopt.cap_lvl == 4 && a.adopt.face == 0 && a.adopt.check == 0) : (a.adopt.face == 1 && a.adopt.check == MUM_CHECK_UNITS));
            }
        }
    }

    /* Wi-Fi: one arc lit at a time, the name fades in once and stays */
    {
        int name_last = 0;
        for (uint32_t ms = 0; ms < 2 * MUM_WIFI_LOOP_MS; ms += 100) {
            mum_state_t s;
            mum_dirty_t d;
            mum_anim_frame(MBU_ANIM_WIFI_PULSE, ms, 0, NULL, &s, &d);
            int lit = 0;
            for (int k = 0; k < 3; k++) {
                CHECK(s.wifi.arc[k] >= 1 && s.wifi.arc[k] <= 4);
                if (s.wifi.arc[k] > 1) lit++;
            }
            CHECK(lit <= 1);
            CHECK(s.wifi.name >= name_last && s.wifi.name <= 4);
            name_last = s.wifi.name;
            if (ms >= MUM_WIFI_FADE_MS) CHECK(s.wifi.name == 4);
        }
        /* the arcs pulse outward: arc 0 first, then 1, then 2 */
        mum_state_t s;
        mum_dirty_t d;
        mum_anim_frame(MBU_ANIM_WIFI_PULSE, 300, 0, NULL, &s, &d);
        CHECK(s.wifi.arc[0] == 4 && s.wifi.arc[1] == 1 && s.wifi.arc[2] == 1);
        mum_anim_frame(MBU_ANIM_WIFI_PULSE, 900, 0, NULL, &s, &d);
        CHECK(s.wifi.arc[1] == 4 && s.wifi.arc[0] == 1);
        mum_anim_frame(MBU_ANIM_WIFI_PULSE, 1500, 0, NULL, &s, &d);
        CHECK(s.wifi.arc[2] == 4 && s.wifi.arc[1] == 1);
    }

    /* the plug: it only grows (scale up, gap down) while entering, clicks once with a 2 px bounce, holds, fades and starts again */
    {
        int scale_last = 0, gap_last = 100, bounces = 0, glow_max = 0;
        mum_state_t s;
        mum_dirty_t d;
        for (uint32_t ms = 0; ms < MUM_USB_ENTER_MS; ms += MUM_FRAME_MS) {
            mum_anim_frame(MBU_ANIM_USB_PLUG, ms, 0, NULL, &s, &d);
            CHECK(s.usb.scale >= scale_last && s.usb.gap <= gap_last && s.usb.scale >= MUM_USB_SCALE0 && s.usb.scale <= 1000 && s.usb.bounce == 0);
            scale_last = s.usb.scale;
            gap_last = s.usb.gap;
        }
        CHECK(scale_last > 900);                                       /* nearly full size by the end of the entry */
        for (uint32_t ms = 0; ms < MUM_USB_LOOP_MS; ms += 10) {
            mum_anim_frame(MBU_ANIM_USB_PLUG, ms, 0, NULL, &s, &d);
            CHECK(s.usb.bounce == 0 || s.usb.bounce == 2);   /* the one allowed bounce is 2 px */
            if (s.usb.bounce) { bounces++; CHECK(ms >= MUM_USB_ENTER_MS && ms < MUM_USB_ENTER_MS + MUM_USB_CLICK_MS); }
            if (s.usb.glow > glow_max) glow_max = s.usb.glow;
            CHECK(s.usb.glow == 0 || s.usb.vis > 0);
            CHECK(s.usb.vis > 0 ? mum_rect_inside(mum_usb_box_of(&s.usb), mum_usb_region()) : 1);
            CHECK(mum_rect_inside(mum_usb_port_box(), mum_usb_region()));
        }
        CHECK(bounces > 0 && bounces <= 11 && glow_max == 4);           /* the click lasts 200 ms */
        mum_anim_frame(MBU_ANIM_USB_PLUG, 1500, 0, NULL, &s, &d);       /* held: seated and lit */
        CHECK(s.usb.scale == 1000 && s.usb.gap == 0 && s.usb.vis == 4 && s.usb.glow >= 3);
        mum_anim_frame(MBU_ANIM_USB_PLUG, 2200, 0, NULL, &s, &d);       /* between loops: no plug, the port waits */
        CHECK(s.usb.vis == 0 && s.usb.glow == 0);
        mum_anim_frame(MBU_ANIM_USB_PLUG, 2400, 0, NULL, &s, &d);       /* the loop starts again small and far */
        CHECK(s.usb.scale == MUM_USB_SCALE0 && s.usb.gap == MUM_USB_GAP0);
        /* the transform: the tip stays at the port, smaller plugs are drawn shorter */
        mum_usb_t full = {1000, 0, 0, 4, 0}, small = {550, 28, 0, 4, 0};
        CHECK(mum_usb_sx(&full, MUM_USB_AX) == MUM_USB_AX && mum_usb_sy(&full, MUM_USB_AY) == MUM_USB_AY);
        CHECK(mum_usb_sx(&small, MUM_USB_AX) == MUM_USB_AX - 28 && mum_usb_sx(&small, MUM_USB_CABLE_X0) > mum_usb_sx(&full, MUM_USB_CABLE_X0));
        CHECK(mum_rect_px(mum_usb_box_of(&small)) < mum_rect_px(mum_usb_box_of(&full)));
    }

    /* the ring of the adopting screen eases a few degrees a frame, the check draws and the face comes after the hold */
    {
        for (int step = 1; step <= 3; step++) {
            mum_in_t in;
            memset(&in, 0, sizeof(in));
            in.step = step;
            in.from_step = step - 1;
            in.from_deg = mbu_adopt_deg(step - 1);
            int last = in.from_deg, biggest = 0;
            for (uint32_t since = 0; since <= 1200; since += MUM_FRAME_MS) {
                mum_adopt_t a;
                mum_dirty_t d;
                in.since = since;
                in.ms = since;
                mum_adopt_frame(&in, 0, NULL, &a, &d);
                CHECK(a.deg >= last);
                if (a.deg - last > biggest) biggest = a.deg - last;
                last = a.deg;
                CHECK(a.cap_lvl <= 4 && (a.cap == step || a.cap == step - 1));
            }
            CHECK(last == mbu_adopt_deg(step));                        /* the arc arrives */
            CHECK(biggest <= 45);                                      /* a few degrees a frame: at most 45 degrees, 47 px of arc on a 128 px ring */
        }
        mum_in_t in;
        memset(&in, 0, sizeof(in));
        in.step = 4;
        in.from_step = 3;
        in.from_deg = 360;
        mum_adopt_t a;
        mum_dirty_t d;
        in.since = 0;
        mum_adopt_frame(&in, 0, NULL, &a, &d);
        CHECK(a.check == 0 && a.face == 0);
        in.since = MUM_CHECK_MS;
        mum_adopt_frame(&in, 0, NULL, &a, &d);
        CHECK(a.check == MUM_CHECK_UNITS && a.face == 0);
        in.since = MUM_CHECK_MS + MUM_ADOPT_HOLD_MS;
        mum_adopt_frame(&in, 0, NULL, &a, &d);
        CHECK(a.face == 1 && d.full == 1);
        /* UX36d: steps 5 and 6 (the host has not approved): the ring is at 66 percent (237 degrees), never a check and never the face, in quiet mode and playing, from any step before; the caption
         * fades from the old one to the step's own; the dots keep turning (the dots box is the only other repaint once the ring has arrived) */
        for (int step = 5; step <= 6; step++) {
            const int from = step == 5 ? 3 : 5;
            in.step = step;
            in.from_step = from;
            in.from_deg = mbu_adopt_deg(from);
            int last = in.from_deg, saw_old = 0, saw_new = 0;
            for (uint32_t since = 0; since <= 2000; since += MUM_FRAME_MS) {
                in.since = since;
                in.ms = 100000 + since;
                mum_adopt_frame(&in, 0, NULL, &a, &d);
                CHECK(a.check == 0 && a.face == 0 && d.full == 0);
                CHECK(a.cap_lvl <= 4 && (a.cap == step || a.cap == from));
                saw_old += a.cap == from;
                saw_new += a.cap == step;
                CHECK(a.deg <= last && a.deg >= 237);   /* moves only toward 237: down from 360 for step 5, still for step 6 */
                last = a.deg;
            }
            CHECK(last == 237 && a.cap == step && a.cap_lvl == 4 && saw_old > 0 && saw_new > 0);
            mum_adopt_t b;
            in.since = 3000;
            in.ms = 100000;
            mum_adopt_frame(&in, 0, NULL, &a, &d);
            in.ms = 100000 + MBU_DOTS_MS;
            mum_adopt_frame(&in, 0, &a, &b, &d);
            CHECK(a.dots != b.dots && b.check == 0 && b.face == 0 && d.n >= 1 && d.n <= 2);   /* the dots turn: the dots box */
        }
        /* the check's two segments: a third of the stroke is the short one */
        const int pts[6] = {9, 25, 20, 36, 40, 12};
        int ex, ey, second;
        mum_check_end(0, pts, &ex, &ey, &second);
        CHECK(ex == 9 && ey == 25 && !second);
        mum_check_end(MUM_CHECK_UNITS, pts, &ex, &ey, &second);
        CHECK(ex == 40 && ey == 12 && second);
        mum_check_end(MUM_CHECK_UNITS / 3, pts, &ex, &ey, &second);
        CHECK(ex > 9 && ex <= 20 && !second);
    }

    /* the update bar: the shine stays on the filled part and is off on an empty bar */
    {
        for (int pct = 0; pct <= 100; pct += 20)
            for (uint32_t ms = 0; ms < MUM_UPD_LOOP_MS; ms += MUM_FRAME_MS) {
                mum_in_t in;
                mum_upd_t u;
                mum_dirty_t d;
                memset(&in, 0, sizeof(in));
                in.ms = ms;
                in.pct = pct;
                mum_upd_frame(&in, 0, NULL, &u, &d);
                if (u.on) {
                    const mum_rect_t box = mum_upd_slice_box(u.x, mum_upd_fill_w(pct));
                    CHECK(box.w > 0 ? mum_rect_inside(box, mum_upd_bar_box()) : 1);
                    CHECK(u.x + MUM_UPD_SLICE_W >= 0 && u.x <= mum_upd_fill_w(pct));
                }
                if (pct == 0) CHECK(!u.on);
            }
    }

    /* reset: a quarter arc turns once around the ring each loop */
    {
        int last = -1;
        for (uint32_t ms = 0; ms < MUM_RESET_LOOP_MS; ms += MUM_FRAME_MS) {
            mum_state_t s;
            mum_dirty_t d;
            mum_anim_frame(MBU_ANIM_RESET_RING, ms, 0, NULL, &s, &d);
            CHECK(s.reset.a0 >= last && s.reset.a0 >= 0 && s.reset.a0 < 360);
            last = s.reset.a0;
        }
        CHECK(last > 300);
    }

    /* the registry and the motion table agree: every animation a screen names exists and has a region */
    for (int i = 0; i < MBU_SCR_COUNT; i++) {
        const int anim = MBU_SCREENS[i].anim;
        CHECK(anim >= 0 && anim < MBU_ANIM_COUNT);
        mum_rect_t reg[3];
        CHECK((anim == MBU_ANIM_NONE) == (mum_regions(anim, reg) == 0));
    }
    CHECK(mum_anim_by_name("usb_plug") == MBU_ANIM_USB_PLUG && mum_anim_by_name("nothing") == 0);

    if (fails) { printf("%d failed\n", fails); return 1; }
    printf("all passed\n");
    return 0;
}
