/* Host test for the optional kit face in a setup record (patch SF204). */
#include <stdio.h>
#include <string.h>
#include "maipai_prov_kit_core.h"
#include "maipai_kit_core.h"

static int failures;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); failures++; } } while (0)

static const char* IDS1 = "2,1,1,0,0,2,0,0,0,0,0,0,1";
static const char* PAL1 = "218e94,082429,186d73,fffbf7,294d8c,101021,ffffff,082c29,082429,ff8ea5,fffbf7,73b6bd,bddfde,ffdba5,104d52,f7efe7,9ccbce";
static const char* IDS2 = "11,0,7,0,0,0,0,0,0,0,0,0,1";
static const char* PAL2 = "080808,000400,101418,f7f3f7,080808,080808,ffffff,f7f3f7,f7f3f7,ff8ea5,fffbf7,5a6163,b5b6b5,212429,000400,f7efe7,949294";

static void bad(const char* recipe, const char* ids, const char* pal, int ver)
{
    mpk_kit_t parsed;
    const char* why = "";
    CHECK(mpk_parse(recipe, ids, pal, ver, &parsed, &why) == -1);
    CHECK(why != NULL && why[0] != '\0');
}

int main(void)
{
    mpk_kit_t parsed;
    const char* why = "";
    CHECK(mpk_parse("atlas-L1", IDS1, PAL1, 10, &parsed, &why) == 0);
    CHECK(strcmp(parsed.recipe, "atlas-L1") == 0);
    CHECK(parsed.ids[0] == 2 && parsed.ids[1] == 1 && parsed.ids[12] == 1);
    CHECK(parsed.pal[0] == mk_rgb565(0x218e94));
    CHECK(mpk_parse("oval", IDS2, PAL2, 10, &parsed, &why) == 0);
    CHECK(strcmp(parsed.recipe, "oval") == 0 && parsed.ids[0] == 11 && parsed.ids[12] == 1);
    CHECK(mpk_parse("oval", IDS2, PAL2, 11, &parsed, &why) == 0); /* kit version 11 is supported */
    CHECK(mpk_parse("oval", IDS2, PAL2, 12, &parsed, &why) == 0); /* and 12, the Big eyes pack (patch SF240) */

    bad("atlas-L1", "2,1,1,0,0,2,0,0,0,0,0,0", PAL1, 10); /* 12 ids */
    bad("atlas-L1", IDS1, "zz8e94,082429,186d73,fffbf7,294d8c,101021,ffffff,082c29,082429,ff8ea5,fffbf7,73b6bd,bddfde,ffdba5,104d52,f7efe7,9ccbce", 10);
    bad("atlas-L1", IDS1, PAL1, 16); /* kit versions newer than this reader (15, patch SF264) are refused */
    bad("atlas-L1", IDS1, PAL1, 0);
    bad("atlas-L1", "", PAL1, 10); /* kit_ids absent */
    bad("atlas-L1", IDS1, "", 10); /* kit_pal absent */
    bad("", IDS1, PAL1, 10); /* kit_recipe absent */
    bad("Atlas L1 and a very long name here", IDS1, PAL1, 10);
    bad("abcdefghijklmnopqrstuvwxy", IDS1, PAL1, 10); /* 25 chars */
    bad("atlas-L1", "256,1,1,0,0,2,0,0,0,0,0,0,1", PAL1, 10);
    bad("atlas-L1", "2,1,1,0,0,2,0,0,0,0,0,0,1,0", PAL1, 10); /* 14 ids */
    bad("atlas-L1", "2, 1,1,0,0,2,0,0,0,0,0,0,1", PAL1, 10);
    bad("atlas-L1", IDS1, "080808,000400,101418,f7f3f7,080808,080808,ffffff,f7f3f7,f7f3f7,ff8ea5,fffbf7,5a6163,b5b6b5,212429,000400,f7efe7", 10); /* 16 colors */
    bad("atlas-L1", IDS1, "080808,000400,101418,f7f3f7,080808,080808,ffffff,f7f3f7,f7f3f7,ff8ea5,fffbf7,5a6163,b5b6b5,212429,000400,f7efe7,949294,ffffff", 10); /* 18 colors */
    CHECK(mpk_parse("oval", IDS2, "080808,000400,101418,F7F3F7,080808,080808,ffffff,f7f3f7,f7f3f7,ff8ea5,fffbf7,5a6163,b5b6b5,212429,000400,f7efe7,949294", 10, &parsed, &why) == 0); /* uppercase hex is accepted */

    if (failures == 0) printf("provision kit core: ok\n");
    return failures != 0;
}
