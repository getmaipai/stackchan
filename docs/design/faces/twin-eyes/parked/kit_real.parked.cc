#include <lvgl.h>
#include <stackchan/avatar/skins/default/default.h>
#include "maipai_kit_core.h"
#include "maipai_kitfallback_core.h"
#include "maipai_kitface.h"
#include "maipai_kitface_core.h"
#include "maipai_rle16_core.h"
#include "maipai_basekit_data.h"
#include "maipai_parts_core.h"
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <sstream>
#include <string>
#include <vector>

using stackchan::avatar::DefaultAvatar;
extern int64_t g_fake_us;
DefaultAvatar* kitreal_avatar = nullptr;
int kitreal_privacy = 0;
bool kitreal_ringing = false;
bool kitreal_clock_visible = false;
static unsigned s_frame_count = 0;

extern unsigned kitreal_count_objects(lv_obj_t* screen);
extern bool kitreal_image_offset(lv_obj_t* root, int* x, int* y);
extern std::string kitreal_parts_json(lv_obj_t* screen);

static std::string quoted(const char* value)
{
    std::string out = "\"";
    for (const char* p = value ? value : ""; *p; ++p) {
        if (*p == '\\' || *p == '"') out += '\\';
        if (*p == '\n') out += "\\n";
        else out += *p;
    }
    return out + '"';
}

static void answer(const std::string& json)
{
    std::printf("kitreal %s\n", json.c_str());
    std::fflush(stdout);
}

static int load_pack(const std::string& path, std::vector<uint8_t>& bytes)
{
    std::ifstream f(path, std::ios::binary);
    if (!f) return -1;
    bytes.assign(std::istreambuf_iterator<char>(f), {});
    return bytes.empty() ? -1 : 0;
}

static std::string frame_name(int id)
{
    return id >= 0 && id < MKF_FRAME_COUNT ? MK_ALL_FRAME_NAME[id] : "none";
}

// Composes the frames of one recipe from pack bytes the way the unit's compose worker does (maipai_kit.cc run_job_once) and returns why it could not (MKB_OK when it did).
// count is the number of frames stored; stored_version is the pack's own version byte.
static mkb_why_t compose_from(const uint8_t* bytes, size_t len, const mk_recipe_t& recipe, int* count, int* stored_version)
{
    *count = 0;
    *stored_version = static_cast<int>(mkb_stored_version(bytes, static_cast<unsigned>(len)));
    mpp_pack_t pack{};
    const int pr = mpp_parse(bytes, len, &pack);
    if (pr != MPP_OK) return mkb_from_parse(pr);
    maipai_kitface_compose_begin();
    mkb_why_t why = MKB_OK;
    for (int i = 0; i < MKF_FRAME_COUNT; ++i) {
        const int id = MKF_COMPOSE_ORDER[i];
        uint16_t* canvas = maipai_kitface_canvas();
        if (canvas == nullptr) { why = MKB_LOW_MEMORY; break; }
        if (mk_render_frame_tint(&pack, &recipe, id, canvas, nullptr) < 0) { why = MKB_MISSING_PART; break; }
        if (!maipai_kitface_frame_store(id)) { why = MKB_LOW_MEMORY; break; }
        ++*count;
    }
    if (why == MKB_OK) maipai_kitface_layers_build(&pack, &recipe);
    maipai_kitface_compose_end();
    return why;
}

void kitreal_frame_hook()
{
    // frame() advances g_fake_us before lv_timer_handler(), which runs the firmware timer.
}

bool kitreal_command(const std::string& line, DefaultAvatar* avatar, lv_obj_t* screen, uint8_t* pixels, bool* kit_model_on, void (*write_png)(const char*, const uint8_t*))
{
    std::istringstream in(line);
    std::string root, command;
    in >> root >> command;
    if (root != "kitreal") return false;
    kitreal_avatar = avatar;
    if (command == "bootframe") {
        maipai_kitface_clear();
        g_fake_us += 100000;
        lv_timer_handler();
        maipai_kitface_compose_begin();
        maipai_kitface_compose_end();
        maipai_kitface_boot();
        s_frame_count = 0;
        answer("{\"ok\":true,\"frames\":0}");
        return true;
    }
    if (command == "boot") {
        // Patch SF240: the unit's boot look. The base recipe is composed from the pack in the store (a path, or "none" for an empty store); a failure the embedded kit can cure
        // composes the same recipe from the kit in the app image (MBK_KIT_DATA), with the unit's own decision (maipai_kitfallback_core.h).
        std::string path; in >> std::quoted(path);
        std::vector<uint8_t> stored;
        const bool has_store = path != "none" && !path.empty() && load_pack(path, stored) == 0;
        maipai_kitface_clear();   // as bootframe: the boot shows the const first frames until the composed neutral replaces them
        g_fake_us += 100000;
        lv_timer_handler();
        maipai_kitface_compose_begin();
        maipai_kitface_compose_end();
        maipai_kitface_boot();
        mk_recipe_t recipe{};
        std::memcpy(recipe.ids, MBK_DEFAULT_RECIPE.ids, 13);
        recipe.ids[MPP_SH_PROPS] = 1;
        std::memcpy(recipe.pal, MBK_DEFAULT_RECIPE.pal, sizeof(recipe.pal));
        int count = 0, stored_version = 0;
        mkb_why_t why = has_store ? compose_from(stored.data(), stored.size(), recipe, &count, &stored_version) : MKB_NO_KIT;
        std::string source = "default", used = has_store ? "stored" : "none", note;
        if (why != MKB_OK && mkb_use_embedded(1, 0, why)) {
            char text[160];
            mkb_note(why, text, sizeof(text));
            note = text;
            if (count > 0) maipai_kitface_clear();   // a half-composed set of stored frames goes; with none stored the const first frames stay
            source = "fallback";
            used = "embedded";
            int embedded_version = 0;
            why = compose_from(MBK_KIT_DATA, MBK_KIT_SIZE, recipe, &count, &embedded_version);
        }
        const bool ok = why == MKB_OK;
        if (ok) {
            if (kit_model_on) *kit_model_on = false;
            maipai_kitface_attach();
            s_frame_count = static_cast<unsigned>(count);
        }
        answer(std::string("{\"ok\":") + (ok ? "true" : "false") + ",\"source\":" + quoted(source.c_str()) + ",\"used\":" + quoted(used.c_str()) +
               ",\"why\":" + std::to_string(static_cast<int>(why)) + ",\"error\":" + quoted(ok ? note.c_str() : "") + ",\"frames\":" + std::to_string(count) +
               ",\"stored_version\":" + std::to_string(stored_version) + "}");
        return true;
    }
    if (command == "compose") {
        std::string path, ids, palette;
        in >> std::quoted(path) >> ids >> palette;
        std::vector<uint8_t> bytes;
        mpp_pack_t pack{};
        mk_recipe_t recipe{};
        const char* why = "";
        bool ok = !path.empty() && !ids.empty() && !palette.empty() && load_pack(path, bytes) == 0 &&
                  mk_parse_recipe(ids.c_str(), palette.c_str(), &recipe, &why) == 0 &&
                  mpp_parse(bytes.data(), bytes.size(), &pack) == MPP_OK;
        int count = 0;
        if (ok) {
            maipai_kitface_compose_begin();
            for (int i = 0; i < MKF_FRAME_COUNT; ++i) {
                const int id = MKF_COMPOSE_ORDER[i];
                uint16_t* canvas = maipai_kitface_canvas();
                if (canvas == nullptr || mk_render_frame_tint(&pack, &recipe, id, canvas, nullptr) < 0 || !maipai_kitface_frame_store(id)) { ok = false; break; }
                ++count;
            }
            if (ok) maipai_kitface_layers_build(&pack, &recipe);   // patch SF228b: the layer view of the resting faces (the canvas is still held)
            maipai_kitface_compose_end();
            if (ok) {
                if (kit_model_on) *kit_model_on = false;
                maipai_kitface_attach();
                s_frame_count = static_cast<unsigned>(count);
            }
        }
        answer(std::string("{\"ok\":") + (ok ? "true" : "false") + ",\"frames\":" + std::to_string(count) +
               ",\"bytes\":" + std::to_string(maipai_kitface_frames_bytes()) + "}");
        return true;
    }
    if (command == "motion") { int n; if (in >> n) maipai_kitface_set_motion(n); return true; }
    if (command == "level") { int n; if (in >> n) maipai_kitface_set_speech_level(n); return true; }   // patch SF238: a loudness level 0 to 100, as the audio tap feeds it
    if (command == "parts") {   // the layer objects now: x, y, scale (256 = 1.0) and hidden, in stacking order
        answer(kitreal_parts_json(screen));
        return true;
    }
    if (command == "emotion") { int n; if (in >> n) maipai_kitface_set_emotion(n); return true; }
    if (command == "faceopt") {   // patch SF250: the face options: variant (0 tall eyes, 1 Big eyes), mouth, brows, night palette
        int variant, mouth, brows, night, color = 0, glow = 1;
        if (in >> variant >> mouth >> brows >> night) {
            in >> color >> glow;   // optional: the face color (0 the pack's, 1 pale cyan) and the glow (1 on)
            maipai_kitface_set_variant(variant); maipai_kitface_set_mouth(mouth != 0); maipai_kitface_set_brows(brows != 0); maipai_kitface_set_night(night != 0);
            maipai_kitface_set_color(color); maipai_kitface_set_glow(glow != 0);
        }
        return true;
    }
    if (command == "gaze") {   // patch SF250: the host's gaze (self.face.gaze): x, y from -100 to 100, held for ms
        int x, y; unsigned hold;
        if (in >> x >> y >> hold) maipai_kitface_set_gaze(x, y, hold);
        return true;
    }
    if (command == "named") { std::string name; unsigned hold; if (in >> name >> hold) maipai_kitface_show_named(name.c_str(), hold); return true; }
    if (command == "speaking" || command == "listening" || command == "thinking" || command == "error") {
        int on; if (!(in >> on)) return true;
        if (command == "speaking") maipai_kitface_set_speaking(on != 0);
        else if (command == "listening") maipai_kitface_set_listening(on != 0);
        else if (command == "thinking") maipai_kitface_set_thinking(on != 0);
        else maipai_kitface_set_error(on != 0);
        return true;
    }
    if (command == "privacy") { in >> kitreal_privacy; return true; }
    if (command == "timer" || command == "clock") {
        int on; if (in >> on) { if (command == "timer") kitreal_ringing = on != 0; else kitreal_clock_visible = on != 0; }
        return true;
    }
    if (command == "force") {
        std::string name; unsigned hold;
        if (in >> name >> hold) maipai_kitface_force(mkf_frame_by_name(name.c_str()), hold);
        return true;
    }
    if (command == "clear") {
        maipai_kitface_clear();
        s_frame_count = 0;
        g_fake_us += 100000;
        lv_timer_handler();
        kitreal_frame_hook();
        return true;
    }
    if (command == "status") {
        const int shown = maipai_kitface_shown_frame(), want = maipai_kitface_want_frame();
        int x = 0, y = 0; kitreal_image_offset(screen, &x, &y);
        const std::string pose = frame_name(shown), wanted = frame_name(want);
        int mouth_pm = 0, lid_tenths = 1000, mouth_on = 0;
        maipai_kitface_motion_debug(&mouth_pm, &lid_tenths, &mouth_on);
        char layer_json[640] = "";
        maipai_kitface_layers_json(layer_json, sizeof(layer_json));
        const std::string layers = layer_json;
        answer("{\"shown\":" + std::to_string(shown) + ",\"pose\":" + quoted(pose.c_str()) +
               ",\"want\":" + std::to_string(want) + ",\"want_name\":" + quoted(wanted.c_str()) +
               ",\"emotion\":" + std::to_string(maipai_kitface_emotion()) + ",\"blinks\":" + std::to_string(maipai_kitface_blinks()) +
               ",\"blinks_due\":" + std::to_string(maipai_kitface_blinks_due()) + ",\"blink_why\":" + quoted(maipai_kitface_blink_why()) +
               ",\"frames_ready\":" + std::to_string(s_frame_count) + ",\"bytes\":" + std::to_string(maipai_kitface_frames_bytes()) +
               ",\"layers_on\":" + (maipai_kitface_layers_shown() ? "true" : "false") + ",\"mouth_open\":" + std::to_string(mouth_pm) + ",\"lid\":" + std::to_string(lid_tenths) + ",\"mouth_sprite_open\":" + std::to_string(mouth_on) + ",\"offset\":[" + std::to_string(x) + "," + std::to_string(y) + "],\"hidden\":" + (shown < 0 ? "true" : "false") + layers + "}");
        return true;
    }
    if (command == "objects") {
        const unsigned count = kitreal_count_objects(screen);
        const unsigned children = avatar && avatar->getPanel() ? lv_obj_get_child_count(avatar->getPanel()->get()) : 0;
        answer("{\"objects\":" + std::to_string(count) + ",\"avatar_children\":" + std::to_string(children) + "}");
        return true;
    }
    if (command == "snap") {
        std::string path; in >> std::quoted(path);
        if (!path.empty() && pixels != nullptr) write_png(path.c_str(), pixels);
        return true;
    }
    return false;
}
