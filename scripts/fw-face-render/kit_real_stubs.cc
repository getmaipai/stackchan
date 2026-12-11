#include <lvgl.h>
#include <stackchan/stackchan.h>
#include <stackchan/avatar/skins/default/default.h>
#include "maipai_timers.h"
#include <string>
#include <cstdio>

extern stackchan::avatar::DefaultAvatar* kitreal_avatar;
extern int kitreal_privacy;
extern bool kitreal_ringing;
extern bool kitreal_clock_visible;

stackchan::StackChan& GetStackChan()
{
    static stackchan::StackChan channel;
    channel.setAvatar(kitreal_avatar);
    return channel;
}

void maipai_heap_mark(const char*) {}   // the heap marks of the build worker (maipai_heapmark.h) are not kept in the simulator
int maipai_privacy_bits() { return kitreal_privacy; }
bool maipai_timers_ringing() { return kitreal_ringing; }
bool maipai_face_clock_visible() { return kitreal_clock_visible; }

static unsigned count_tree(lv_obj_t* root)
{
    unsigned count = 1;
    for (int i = 0; i < lv_obj_get_child_count(root); ++i) count += count_tree(lv_obj_get_child(root, i));
    return count;
}

unsigned kitreal_count_objects(lv_obj_t* screen) { return screen == nullptr ? 0 : count_tree(screen); }

bool kitreal_image_offset(lv_obj_t* root, int* x, int* y)
{
    if (root == nullptr) return false;
    if (lv_obj_check_type(root, &lv_image_class)) {
        *x = lv_obj_get_x(root);
        *y = lv_obj_get_y(root);
        return true;
    }
    for (int i = 0; i < lv_obj_get_child_count(root); ++i)
        if (kitreal_image_offset(lv_obj_get_child(root, i), x, y)) return true;
    return false;
}

// The layer objects of the kit root (the one lvgl object with nine children: the whole-frame image, then the eight layers), for the parts command.
static lv_obj_t* find_kit_root(lv_obj_t* o)
{
    if (o == nullptr) return nullptr;
    if (lv_obj_get_child_count(o) == 9 && lv_obj_check_type(lv_obj_get_child(o, 0), &lv_image_class)) return o;
    for (uint32_t i = 0; i < lv_obj_get_child_count(o); ++i)
        if (lv_obj_t* r = find_kit_root(lv_obj_get_child(o, i))) return r;
    return nullptr;
}

std::string kitreal_parts_json(lv_obj_t* screen)
{
    lv_obj_t* root = find_kit_root(screen);
    std::string out = "{\"parts\":[";
    if (root != nullptr) {
        for (uint32_t i = 1; i < lv_obj_get_child_count(root); ++i) {
            lv_obj_t* c = lv_obj_get_child(root, i);
            char buf[160];
            snprintf(buf, sizeof(buf), "%s[%d,%d,%d,%d,%d]", i > 1 ? "," : "", (int)lv_obj_get_x(c), (int)lv_obj_get_y(c), (int)lv_image_get_scale_x(c), (int)lv_image_get_scale_y(c),
                     lv_obj_has_flag(c, LV_OBJ_FLAG_HIDDEN) ? 1 : 0);
            out += buf;
        }
    }
    return out + "]}";
}
