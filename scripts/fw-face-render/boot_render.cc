// Host renderer for the robot screen kit and the three setup screens (patch UX36): the real LVGL (with its own lv_qrcode) and the unit's own drawing code (maipai_boot_ui.h, maipai_ui_kit.h,
// maipai_boot_ui_core.h) draw a screen into memory.
// Commands on stdin:
//   screen NAME LANG [key=value ...]   build the screen NAME (wifi_setup adopting connect_computer boot conn_wifi conn_home update update_done update_refused error wifi_list settings quick_settings reset
//                                      change_wifi wait_adopt) in LANG (en es fr de pt it); keys: ssid=stackchan-A1B2 pass=k7Qm2xVd9R (the hotspot password the QR carries; a placeholder) retry=1 step=0..6 name=Nova
//                                      finish=1 pct=62 sel=0 row1=.. row2=.. row3=.. quiet=0 (default quiet=1: the still frame of every animation, which is what the goldens show)
//   tick MS                            the screen's own clock: MS after it appeared (the motion core makes the frame; only its dirty rectangles are invalidated)
//   advance MS                         tick every 30 ms up to MS more, drawing each frame
//   anim NAME N|Nms [lang=xx]          play the animation NAME (see `anims`) at its own frame rate up to frame N (or time N ms) and leave that frame on screen; the first call builds the screen
//                                      with quiet=0 and drives the demo (the adopting steps every 2 s, the update percent); with diffbegin, every frame on the way is measured
//   adopt N | finish 0|1 | quiet 0|1   the adopting step changes to N (0 to 6: 5 waiting for approval, 6 check the dashboard); the connect screen's variant; quiet or night mode on or off
//   percent N | press N | release      the update percent; hold a touch target down (index) or let go
//   snap FILE.png                      the frame as a PNG
//   timeit N                           (PERF=1) redraw the whole screen N times (the entry frame): `timeit us_per_redraw U flushed_px F` (host microseconds, a relative cost)
//   timeit frame N                     (PERF=1) after `anim`: play N more frames of the animation (wrapping its loop) and print `timeit frame us_per_frame U frames N` (host CPU time a frame, relative only)
//   diffbegin / diffend NAME           frame cost of every `advance`, `tick` or `anim` frame: `cost NAME frames N changed_px M changed_px_max W tile_px T tile_px_max X flushed_px_mean F flushed_px_max G
//                                      mismatch_px K full_frames Q full_tile_px R` (flushed_* and mismatch_px only with PERF=1: mismatch_px counts pixels where the frame drawn from the dirty rectangles
//                                      differs from a full redraw; a frame that flushes the whole glass, the hello face, is counted in full_frames and full_tile_px and left out of the means and worst)
//   objcount                           `objects N labels L` (the LVGL objects of the screen: RAM on the unit)
//   widths                             every string in every language: `word KEY LANG PX WIDTH ROW fits|over ROWS COLROWS` (the pixel width at the size the screen draws it against the one row it has, and the
//                                      rows a narrow column breaks it into)
//   qrinfo                             `qr size N module_px M text_bytes B`: what lv_qrcode made for the current screen's join text
//   iconsheet FILE.png                 the 13 icons large with their names (the review sheet shows it at twice the size)
//   screens                            one line per screen: `screen NAME strings N string_bytes B objects_budget O anim A title KEY caption KEY|none center C` (the registry, for the sheet's cost rows)
//   anims                              one line per animation: `anim NAME fps F loop_ms L entry_ms E state_bytes B screen_state_bytes S`
// Build: see scripts/virtual-unit/build-screens.sh. Placement: host-side development tool; no firmware change. Upstream: none.
#include <lvgl.h>
#include <zlib.h>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>
#include "maipai_boot_ui.h"

static uint8_t s_buf[320 * 240 * 2];
static uint32_t g_ms = 1000;
static int g_anim = 0, g_anim_idx = -1;   // the animation `anim` is playing and the last frame index drawn
static long s_flushed_px = 0;
static uint16_t s_shadow[320 * 240];   // what the glass would show: every flushed area copied in (the render buffer holds only the last area in partial mode)
static uint32_t tick_cb() { return g_ms; }
static void flush_cb(lv_display_t* d, const lv_area_t* a, uint8_t* px)
{
    const int aw = a->x2 - a->x1 + 1;
    s_flushed_px += (long)aw * (a->y2 - a->y1 + 1);
    for (int y = a->y1; y <= a->y2; y++) memcpy(&s_shadow[y * 320 + a->x1], px + (size_t)(y - a->y1) * aw * 2, (size_t)aw * 2);
    lv_display_flush_ready(d);
}

static void write_png(const char* path, const std::vector<uint8_t>& rgb)
{
    const int w = 320, h = 240;
    std::vector<uint8_t> raw;
    for (int y = 0; y < h; y++) { raw.push_back(0); raw.insert(raw.end(), rgb.begin() + (size_t)y * w * 3, rgb.begin() + (size_t)(y + 1) * w * 3); }
    uLongf cl = compressBound(raw.size());
    std::vector<uint8_t> comp(cl);
    compress(comp.data(), &cl, raw.data(), raw.size());
    FILE* f = fopen(path, "wb");
    if (!f) { printf("cannot write %s\n", path); return; }
    auto be32 = [&](uint32_t v) { uint8_t b[4] = {(uint8_t)(v >> 24), (uint8_t)(v >> 16), (uint8_t)(v >> 8), (uint8_t)v}; fwrite(b, 1, 4, f); };
    auto chunk = [&](const char* t, const uint8_t* d, uint32_t n) { be32(n); fwrite(t, 1, 4, f); if (n) fwrite(d, 1, n, f); uint32_t c = crc32(0, (const Bytef*)t, 4); if (n) c = crc32(c, d, n); be32(c); };
    const uint8_t sig[8] = {137, 80, 78, 71, 13, 10, 26, 10};
    fwrite(sig, 1, 8, f);
    uint8_t ihdr[13] = {0, 0, 1, 64, 0, 0, 0, 240, 8, 2, 0, 0, 0};
    chunk("IHDR", ihdr, 13); chunk("IDAT", comp.data(), (uint32_t)cl); chunk("IEND", nullptr, 0);
    fclose(f);
}

static std::vector<uint16_t> frame_now() { return std::vector<uint16_t>(s_shadow, s_shadow + 320 * 240); }
static void snap(const char* path)
{
    lv_refr_now(nullptr);
    std::vector<uint8_t> rgb;
    for (uint16_t v : frame_now()) {
        rgb.push_back((uint8_t)(((v >> 11) & 31) * 255 / 31)); rgb.push_back((uint8_t)(((v >> 5) & 63) * 255 / 63)); rgb.push_back((uint8_t)((v & 31) * 255 / 31));
    }
    write_png(path, rgb);
}

// ---- frame cost ----
static std::vector<uint16_t> s_prev;
static bool s_diffing = false, s_have_prev = false;
static long s_d_frames = 0, s_d_changed = 0, s_d_tiles = 0, s_d_tiles_max = 0, s_d_flushed = 0, s_d_flushed_max = 0, s_d_mismatch = 0, s_d_full = 0, s_d_full_px = 0, s_d_changed_max = 0;
static void diff_frame()
{
    const long before = s_flushed_px;
    lv_refr_now(nullptr);
    const long flushed = s_flushed_px - before;
    const std::vector<uint16_t> inc = frame_now();   // the frame drawn from the dirty rectangles alone
    // the picture comparison needs the whole frame drawn: force it in a second pass
    lv_obj_invalidate(lv_screen_active());
    lv_refr_now(nullptr);
    const std::vector<uint16_t> now = frame_now();
    if (s_have_prev) {
        long changed = 0, tiles = 0, mismatch = 0;
        bool tile[15][20] = {};
        for (int y = 0; y < 240; y++) for (int x = 0; x < 320; x++) {
            if (now[y * 320 + x] != s_prev[y * 320 + x]) { changed++; tile[y / 16][x / 16] = true; }
            if (inc[y * 320 + x] != now[y * 320 + x]) mismatch++;
        }
        for (int ty = 0; ty < 15; ty++) for (int tx = 0; tx < 20; tx++) if (tile[ty][tx]) tiles += 256;
        s_d_mismatch += mismatch;
        if (flushed >= 320 * 240) {   // a full-screen frame (the hello face): the one allowed one-off, counted apart from the frames the rule is about
            s_d_full++;
            if (tiles > s_d_full_px) s_d_full_px = tiles;
        } else {
            s_d_frames++; s_d_changed += changed; s_d_tiles += tiles;
            if (tiles > s_d_tiles_max) s_d_tiles_max = tiles;
            if (changed > s_d_changed_max) s_d_changed_max = changed;
            s_d_flushed += flushed;
            if (flushed > s_d_flushed_max) s_d_flushed_max = flushed;
        }
    }
    s_prev = now;
    s_have_prev = true;
}

// ---- the icon sheet: the 13 icons at 52 px with their names, drawn by the kit like any screen ----
static void sheet_cb(lv_event_t* e)
{
    lv_layer_t* layer = lv_event_get_layer(e);
    lv_area_t cv;
    lv_obj_get_coords(static_cast<lv_obj_t*>(lv_event_get_target(e)), &cv);
    const mui::Pen p = {layer, cv.x1, cv.y1};
    mui::fill(p, 0, 0, 320, 240, 0, mui::kBase);
    for (int id = 0; id < mui::kIconCount; id++) {   // 5 columns, 3 rows
        const int x = (id % 5) * 64, y = 2 + (id / 5) * 78;
        mui::disc(p, x + 32, y + 28, 28, mui::kCard);
        const uint32_t col = id == mui::kIconCheck ? mui::kGood : id == mui::kIconCross ? mui::kBad : id == mui::kIconWarning ? mui::kWarn : mui::kAccent;
        mui::icon(p, id, x + 10, y + 6, 44, col);
        mui::text(p, mui::icon_name(id), mui::f16(), mui::kText2, x, y + 58, 64, mui::kCenter);
    }
}

static std::string val(const std::vector<std::string>& kv, const char* key, const char* dflt)
{
    const std::string k = std::string(key) + "=";
    for (const std::string& s : kv) if (s.compare(0, k.size(), k) == 0) return s.substr(k.size());
    return dflt;
}

// the screen each animation plays on and what the demo drives (the adopting steps every 2 s, the update percent)
static const char* anim_screen(int a)
{
    switch (a) {
        case MBU_ANIM_WIFI_PULSE: return "wifi_setup";
        case MBU_ANIM_ADOPT: return "adopting";
        case MBU_ANIM_USB_PLUG: return "connect_computer";
        case MBU_ANIM_BOOT_LOGO: return "boot";
        case MBU_ANIM_UPDATE_SHINE: return "update";
        case MBU_ANIM_DONE_CHECK: return "update_done";
        case MBU_ANIM_RESET_RING: return "reset";
        case MBU_ANIM_DOTS: return "conn_wifi";
        case MBU_ANIM_WAIT_DOTS: return "wait_adopt";
        default: return "boot";
    }
}
// one frame of the running animation at `ms`: the demo's own events (a step, a percent), then the tick
static void anim_frame(const mbui::Screen& scr, int anim, uint32_t ms, uint32_t t0)
{
    g_ms = t0 + ms;
    if (anim == MBU_ANIM_ADOPT) {
        const uint32_t m = ms % MUM_ADOPT_DEMO_MS;
        const int step = (int)(m / MUM_ADOPT_STEP_MS);
        if (step != scr.st->step) mbui::set_step(scr, step, ms - (m % MUM_ADOPT_STEP_MS));
    } else if (anim == MBU_ANIM_UPDATE_SHINE) {
        mum_in_t in; mum_upd_demo(ms, &in);
        mbui::set_percent(scr, in.pct);
    }
    mbui::tick(scr, ms);
    if (s_diffing) diff_frame(); else lv_refr_now(nullptr);
}

int main()
{
    lv_init();
    lv_tick_set_cb(tick_cb);
    lv_display_t* d = lv_display_create(320, 240);
    lv_display_set_buffers(d, s_buf, nullptr, sizeof(s_buf), getenv("PERF") ? LV_DISPLAY_RENDER_MODE_PARTIAL : LV_DISPLAY_RENDER_MODE_FULL);
    lv_display_set_flush_cb(d, flush_cb);
    lv_display_set_color_format(d, LV_COLOR_FORMAT_RGB565);
    lv_obj_set_style_bg_color(lv_screen_active(), lv_color_black(), 0);
    mbui::Screen scr = {};
    uint32_t t0 = 0;
    std::string anim_lang = "en";
    std::string line;
    while (std::getline(std::cin, line)) {
        std::istringstream in(line);
        std::string c;
        in >> c;
        if (c == "screen") {
            std::string name, lang;
            in >> name >> lang;
            std::vector<std::string> kv;
            for (std::string k; in >> k;) kv.push_back(k);
            const int id = mbu_screen_by_name(name.c_str());
            if (id < 0) { printf("no screen %s\n", name.c_str()); continue; }
            static const char* const langs[6] = {"en", "es", "fr", "de", "pt", "it"};
            int li = 0;
            for (int i = 0; i < 6; i++) if (lang == langs[i]) li = i;
            if (scr.root != nullptr) { lv_obj_delete(scr.root); scr = {}; }
            static std::string ssid, pass, join, rname, r1, r2, r3;
            ssid = val(kv, "ssid", "stackchan-A1B2"); pass = val(kv, "pass", "k7Qm2xVd9R"); rname = val(kv, "name", "Nova");
            r1 = val(kv, "row1", "Maple House"); r2 = val(kv, "row2", "Garden Guest"); r3 = val(kv, "row3", "Attic-5G");
            char jt[128];
            mbu_wifi_join_text(ssid.c_str(), pass.c_str(), jt, sizeof(jt));
            join = jt;
            mbui::Params prm;
            prm.ssid = ssid.c_str(); prm.join = join.c_str(); prm.name = rname.c_str();
            prm.retry = val(kv, "retry", "0") == "1"; prm.finish = val(kv, "finish", "0") == "1"; prm.quiet = val(kv, "quiet", "1") == "1";
            prm.step = atoi(val(kv, "step", "0").c_str());
            prm.percent = atoi(val(kv, "pct", "0").c_str());
            prm.row_selected = atoi(val(kv, "sel", "0").c_str());
            prm.rows[0] = r1.c_str(); prm.rows[1] = r2.c_str(); prm.rows[2] = r3.c_str();
            scr = mbui::build(lv_screen_active(), id, li, prm);
            t0 = g_ms;
            g_anim = 0; g_anim_idx = -1;
            lv_refr_now(nullptr);
        } else if (c == "tick") {
            int ms; in >> ms;
            g_ms = t0 + (uint32_t)ms;
            mbui::tick(scr, (uint32_t)ms);
            if (s_diffing) diff_frame(); else lv_refr_now(nullptr);
        } else if (c == "advance") {
            int ms; in >> ms;
            const uint32_t from = g_ms - t0;
            for (uint32_t t = 30; t <= (uint32_t)ms; t += 30) {
                g_ms = t0 + from + t;
                mbui::tick(scr, from + t);
                if (s_diffing) diff_frame(); else lv_refr_now(nullptr);
            }
        } else if (c == "anim") {
            std::string name, at;
            in >> name >> at;
            std::string lang = "en";
            for (std::string k; in >> k;) if (k.compare(0, 5, "lang=") == 0) lang = k.substr(5);
            const int a = mum_anim_by_name(name.c_str());
            if (a == 0) { printf("no animation %s\n", name.c_str()); continue; }
            const int fps = MUM_ANIMS[a].fps;
            const bool is_ms = at.size() > 2 && at.compare(at.size() - 2, 2, "ms") == 0;
            const uint32_t target_ms = is_ms ? (uint32_t)atoi(at.c_str()) : mum_frame_ms(a, atoi(at.c_str()));
            const int target_idx = is_ms ? (int)((uint64_t)target_ms * fps / 1000) : atoi(at.c_str());
            if (g_anim != a || target_idx < g_anim_idx || scr.root == nullptr) {
                static const char* const langs[6] = {"en", "es", "fr", "de", "pt", "it"};
                int li = 0;
                for (int i = 0; i < 6; i++) if (lang == langs[i]) li = i;
                if (scr.root != nullptr) { lv_obj_delete(scr.root); scr = {}; }
                static std::string join, ssid = "stackchan-A1B2", rname = "Nova", r1 = "Maple House", r2 = "Garden Guest", r3 = "Attic-5G";
                char jt[128];
                mbu_wifi_join_text(ssid.c_str(), "k7Qm2xVd9R", jt, sizeof(jt));
                join = jt;
                mbui::Params prm;
                prm.ssid = ssid.c_str(); prm.join = join.c_str(); prm.name = rname.c_str(); prm.quiet = false;
                prm.rows[0] = r1.c_str(); prm.rows[1] = r2.c_str(); prm.rows[2] = r3.c_str();
                scr = mbui::build(lv_screen_active(), mbu_screen_by_name(anim_screen(a)), li, prm);
                t0 = g_ms; g_anim = a; g_anim_idx = 0;
                lv_refr_now(nullptr);
                if (s_diffing) diff_frame();
            }
            for (int i = g_anim_idx + 1; i <= target_idx; i++) { anim_frame(scr, a, mum_frame_ms(a, i), t0); g_anim_idx = i; }
            if (is_ms && mum_frame_ms(a, target_idx) != target_ms) anim_frame(scr, a, target_ms, t0);
        } else if (c == "finish") {
            int f; in >> f;
            mbui::set_finish(scr, f != 0, g_ms - t0);
            if (s_diffing) diff_frame(); else lv_refr_now(nullptr);
        } else if (c == "quiet") {
            int q; in >> q;
            mbui::set_quiet(scr, q != 0, g_ms - t0);
            if (s_diffing) diff_frame(); else lv_refr_now(nullptr);
        } else if (c == "anims") {
            for (int i = 1; i < MBU_ANIM_COUNT; i++)
                printf("anim %s fps %d loop_ms %d entry_ms %d state_bytes %d screen_state_bytes %d screen %s\n", MUM_ANIMS[i].name, MUM_ANIMS[i].fps, MUM_ANIMS[i].loop_ms, MUM_ANIMS[i].entry_ms, MUM_ANIMS[i].state_bytes, (int)sizeof(mbui::State), anim_screen(i));
        } else if (c == "adopt") {
            int n; in >> n;
            mbui::set_step(scr, n, g_ms - t0);
            if (s_diffing) diff_frame(); else lv_refr_now(nullptr);
        } else if (c == "percent") {
            int p; in >> p;
            mbui::set_percent(scr, p);
            if (s_diffing) diff_frame(); else lv_refr_now(nullptr);
        } else if (c == "press") {
            int n; in >> n;
            mbui::set_pressed(scr, n);
            if (s_diffing) diff_frame(); else lv_refr_now(nullptr);
        } else if (c == "release") {
            mbui::set_pressed(scr, -1);
            if (s_diffing) diff_frame(); else lv_refr_now(nullptr);
        } else if (c == "snap") {
            std::string f; in >> f;
            snap(f.c_str());
        } else if (c == "timeit") {
            std::string w; in >> w;
            if (w == "frame") {
                int n = 100; in >> n;
                const int a = g_anim;
                if (a == 0) { printf("timeit frame needs `anim` first\n"); continue; }
                const int loop_frames = (int)((uint64_t)MUM_ANIMS[a].loop_ms * MUM_ANIMS[a].fps / 1000);
                s_flushed_px = 0;
                const auto t_start = std::chrono::steady_clock::now();
                for (int i = 0; i < n; i++) {
                    g_anim_idx = (g_anim_idx + 1) % (loop_frames > 0 ? loop_frames : 1);
                    anim_frame(scr, a, mum_frame_ms(a, g_anim_idx), t0);
                }
                const double us = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - t_start).count() / n;
                printf("timeit frame us_per_frame %.1f frames %d flushed_px_per_frame %ld\n", us, n, s_flushed_px / (n > 0 ? n : 1));
                continue;
            }
            int n = w.empty() ? 100 : atoi(w.c_str());
            lv_refr_now(nullptr);
            s_flushed_px = 0;
            const auto a = std::chrono::steady_clock::now();
            for (int i = 0; i < n; i++) { lv_obj_invalidate(scr.root); lv_refr_now(nullptr); }
            const double us = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - a).count() / n;
            printf("timeit us_per_redraw %.1f flushed_px %ld\n", us, s_flushed_px / (n > 0 ? n : 1));
        } else if (c == "diffbegin") {
            s_diffing = true; s_have_prev = false; s_d_frames = s_d_changed = s_d_tiles = s_d_tiles_max = s_d_flushed = s_d_flushed_max = s_d_mismatch = s_d_full = s_d_full_px = s_d_changed_max = 0;
            diff_frame();
        } else if (c == "diffend") {
            std::string name; in >> name;
            const long n = s_d_frames ? s_d_frames : 1;
            printf("cost %s frames %ld changed_px %ld changed_px_max %ld tile_px %ld tile_px_max %ld flushed_px_mean %ld flushed_px_max %ld mismatch_px %ld full_frames %ld full_tile_px %ld\n", name.c_str(), s_d_frames, s_d_changed / n, s_d_changed_max, s_d_tiles / n, s_d_tiles_max, s_d_flushed / n, s_d_flushed_max, s_d_mismatch, s_d_full, s_d_full_px);
            s_diffing = false;
        } else if (c == "objcount") {
            int objs = 1, labels = 0;
            std::vector<lv_obj_t*> stack = {scr.root};
            while (!stack.empty()) {
                lv_obj_t* o = stack.back(); stack.pop_back();
                const uint32_t n = lv_obj_get_child_count(o);
                for (uint32_t i = 0; i < n; i++) { lv_obj_t* ch = lv_obj_get_child(o, (int32_t)i); objs++; if (lv_obj_check_type(ch, &lv_label_class)) labels++; stack.push_back(ch); }
            }
            printf("objects %d labels %d\n", objs, labels);
        } else if (c == "widths") {
            static const char* const langs[6] = {"en", "es", "fr", "de", "pt", "it"};
            // the narrow columns some strings live in (the Wi-Fi setup column, the quick settings tiles): the rows the string needs there
            auto col_of = [](int id) { return id == MBU_S_WIFI_RETRY ? MBU_WIFI_COL_W : (id >= MBU_S_QS_WIFI && id <= MBU_S_QS_UPDATE) ? 78 : 0; };
            for (int s = 0; s < MBU_S_COUNT; s++) {
                for (int l = 0; l < MBU_LANGS; l++) {
                    char buf[96];
                    mbu_subst(mbu_str(s, l), "Nova", buf, sizeof(buf));
                    const int w20 = mui::text_w(buf, mui::f20()), w16 = mui::text_w(buf, mui::f16());
                    const int px = MBU_STR[s].px;
                    const int row = 288;
                    const int w = px == 20 ? (w20 <= row ? w20 : w16) : w16;
                    const int shown = px == 20 ? (w20 <= row ? 20 : 16) : 16;
                    int rows = 1;
                    if (w > row) { const mui::Lines L = mui::wrap(buf, mui::f16(), row); rows = L.fits ? L.n : 9; }
                    int colrows = 0;
                    if (col_of(s) > 0) {
                        mui::Lines L = mui::wrap(buf, shown == 20 ? mui::f20() : mui::f16(), col_of(s));
                        if (!L.fits && shown == 20) L = mui::wrap(buf, mui::f16(), col_of(s));
                        colrows = L.fits ? L.n : 9;
                    }
                    printf("word %s %s %d %d %d %s %d %d\n", MBU_STR[s].key, langs[l], shown, w, row, rows <= 2 ? "fits" : "over", rows, colrows);
                }
            }
        } else if (c == "iconsheet") {
            std::string f; in >> f;
            if (scr.root != nullptr) { lv_obj_delete(scr.root); scr = {}; }
            lv_obj_t* o = lv_obj_create(lv_screen_active());
            lv_obj_remove_style_all(o);
            lv_obj_set_size(o, 320, 240);
            lv_obj_set_pos(o, 0, 0);
            lv_obj_add_event_cb(o, sheet_cb, LV_EVENT_DRAW_MAIN, nullptr);
            snap(f.c_str());
            lv_obj_delete(o);
        } else if (c == "screens") {
            for (int i = 0; i < MBU_SCR_COUNT; i++) {
                int bytes = 0;
                for (int j = 0; j < MBU_SCREENS[i].n; j++) for (int l = 0; l < MBU_LANGS; l++) bytes += (int)strlen(MBU_STR[MBU_SCREENS[i].str[j]].t[l]) + 1;
                const mbu_screen_t& sc = MBU_SCREENS[i];
                printf("screen %s strings %d string_bytes %d objects_budget %d anim %s title %s caption %s center %d\n", sc.name, sc.n, bytes, sc.objects, MUM_ANIMS[sc.anim].name, MBU_STR[sc.title].key,
                       sc.caption == MBU_NONE ? "none" : MBU_STR[sc.caption].key, sc.center);
            }
        } else if (c == "qrinfo") {
            const int sz = scr.st ? scr.st->qr_size : 0;
            printf("qr size %d module_px %d text_bytes %d object %s\n", sz, sz ? mbu_qr_module_px(sz) : 0, scr.st ? (int)strlen(scr.st->join) : 0, scr.qr ? "lv_qrcode" : "none");
        }
        fflush(stdout);
    }
    _exit(0);
}
