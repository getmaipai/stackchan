#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>
#include "maipai_kit_core.h"

int main(int argc, char** argv)
{
    if (argc != 5) return 2;
    std::ifstream in(argv[1], std::ios::binary);
    std::vector<uint8_t> bytes((std::istreambuf_iterator<char>(in)), {});
    if (!in && bytes.empty()) return 3;
    mk_recipe_t recipe{};
    const char* why = "";
    if (mk_parse_recipe(argv[2], argv[3], &recipe, &why) != 0) return 4;
    mpp_pack_t pack{};
    if (mpp_parse(bytes.data(), bytes.size(), &pack) != MPP_OK) return 5;
    const int frame = std::atoi(argv[4]);
    std::vector<uint16_t> pixels(MPP_FACE_W * MPP_FACE_H);
    if (mk_render_frame_all(&pack, &recipe, frame, pixels.data()) < 0) return 6;
    std::ofstream out(".runs/vu-kit-frame.rgb565", std::ios::binary);
    out.write(reinterpret_cast<const char*>(pixels.data()), pixels.size() * sizeof(uint16_t));
    return out ? 0 : 7;
}
