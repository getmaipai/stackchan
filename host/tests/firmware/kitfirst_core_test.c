#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "maipai_kitfirst_core.h"

static int fail(const char* what) { fprintf(stderr, "%s\n", what); return 1; }
static int eq8(const uint8_t* got, const char* hex)
{
    for (unsigned i = 0; i < 8; ++i) {
        unsigned v = 0;
        if (sscanf(hex + i * 2, "%2x", &v) != 1 || got[i] != v) return 0;
    }
    return 1;
}

int main(void)
{
    const char* ids = "1,2,3,4,5,6,7,8,9,10,11,12,13";
    const char* palette = "000000,111111,222222,333333,444444,555555,666666,777777,888888,999999,aaaaaa,bbbbbb,cccccc,dddddd,eeeeee,ffffff,123456";
    uint8_t oval[8], saved[8], hash[8] = {0,1,2,3,4,5,6,7};
    mkf1_recipe_hash("11,0,7,0,0,0,0,0,0,0,0,0,1", "080808,000400,101418,f6f2f6,080808,080808,ffffff,f6f2f6,f6f2f6,ff8da4,fffaf6,5a6162,b4b6b4,202429,000400,f6eee6,949194", 11, oval);
    if (!eq8(oval, "29f4453f34dec7e9")) return fail("saved recipe hash mismatch");
    mkf1_recipe_hash(ids, palette, 7, saved);
    if (!eq8(saved, "23d838c1ee02e539")) return fail("saved recipe hash mismatch");

    const uint8_t a[] = {1,2,3}, b[] = {4,5}, c[] = {6,7,8,9};
    const uint8_t* blobs[] = {a,b,c}; const size_t lens[] = {sizeof(a),sizeof(b),sizeof(c)};
    uint8_t item[64]; size_t used = 0; mkf1_frames_t parsed;
    if (!mkf1_build(item, sizeof(item), hash, blobs, lens, &used)) return fail("item build failed");
    if (used != MKF1_HEADER + sizeof(a) + sizeof(b) + sizeof(c)) return fail("item length mismatch");
    if (!mkf1_parse(item, used, hash, &parsed)) return fail("valid item parse failed");
    if (memcmp(parsed.blob[0], a, sizeof(a)) || memcmp(parsed.blob[1], b, sizeof(b)) || memcmp(parsed.blob[2], c, sizeof(c))) return fail("parsed frame bytes mismatch");
    uint8_t bad[64];
#define REJECT_AT(offset, value) do { memcpy(bad, item, used); bad[(offset)] = (uint8_t)(value); if (mkf1_parse(bad, used, hash, &parsed)) return fail("corrupt item field accepted"); } while (0)
    REJECT_AT(0, 'X');                         /* magic */
    REJECT_AT(4, item[4] + 1);                 /* total length */
    REJECT_AT(8, item[8] ^ 1);                 /* recipe hash */
    REJECT_AT(16, 0);                          /* neutral length */
    REJECT_AT(18, 0);                          /* blink length */
    REJECT_AT(20, 0);                          /* sleepy length */
    if (mkf1_parse(item, used - 1, hash, &parsed)) return fail("truncated item accepted");
    if (mkf1_build(item, 1, hash, blobs, lens, &used)) return fail("undersized output accepted");
    const uint8_t* too_big[] = {a,b,c}; const size_t big_lens[] = {65500, 20, 20};
    if (mkf1_build(item, sizeof(item), hash, too_big, big_lens, &used)) return fail("oversize frame lengths accepted");
    return 0;
}
