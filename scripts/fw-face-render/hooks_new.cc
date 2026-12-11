// The renderer hooks: the emotion names (the order of Emotion in the avatar) and the commands that set the shell's state. The kit face draws; the drawn look table is gone (patch SF239).
#include "render_hooks.h"
#include <cstdio>
#include <cstdint>
#include <string>
using namespace stackchan::avatar;
void render_hook_init(DefaultAvatar*, lv_obj_t*) {}
void render_hook_frame(DefaultAvatar*) {}
Emotion render_hook_emotion(const std::string& n)
{
    static const char* names[] = {"neutral", "happy", "angry", "sad", "doubt", "sleepy", "surprised", "tired", "closing", "sleeping", "love", "content",
                                  "joy", "excited", "shocked", "curious", "worried"};
    const int count = 17;   // the names above, in the order of the Emotion enum
    for (int i = 0; i < count; i++) if (n == names[i]) return static_cast<Emotion>(i);
    return Emotion::Neutral;
}
bool render_hook_cmd(DefaultAvatar* av, const std::string& c, std::istringstream& in)
{
    if (c == "eyepose") {  // eyepose DEG LID: both eyes at a tilt (the right eye mirrors the left) and a lid percent, as the emotions ask
        int deg, lid; in >> deg >> lid;
        av->leftEye().setRotation(deg * 10); av->rightEye().setRotation(-deg * 10);
        av->leftEye().setWeight(lid); av->rightEye().setWeight(lid);
        return true;
    }
    if (c == "face") {  // face NAME: the dance faces as the display's SetEmotion makes them: an emotion plus a grin (the accents are the kit's)
        std::string n; in >> n;
        int grin = 0;
        Emotion e = Emotion::Happy;
        if (n == "laughing" || n == "joy") grin = 85;
        else if (n == "excited") { e = Emotion::Surprised; grin = 60; }
        else if (n == "surprised") e = Emotion::Surprised;
        else if (n == "love") e = Emotion::Love;
        else if (n == "content") e = Emotion::Content;
        av->setEmotion(e);
        av->mouth().setWeight(grin);
        return true;
    }
    if (c == "gaze") { int x, y; in >> x >> y; av->leftEye().setPosition(uitk::Vector2i(x, y)); av->rightEye().setPosition(uitk::Vector2i(x, y)); return true; }  // gaze X Y: eyes look (patch MD02)
    if (c == "think") { std::string n; in >> n; av->setThinking(n == "on"); return true; }
    if (c == "colour") { int r, g, b, br = 0, bg = 0, bb = 0; in >> r >> g >> b; if (in >> br >> bg >> bb) {} av->setColors(lv_color_make(r, g, b), lv_color_make(br, bg, bb)); return true; }
    return false;
}
