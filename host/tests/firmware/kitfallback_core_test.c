/* Host test for the face kit fallback decision (patch SF240): cc -std=c99 -Wall -Wextra -Werror -I<dir with the headers>.
 * A boot look the stored kit cannot show is composed again from the kit in the app image; nothing else is. */
#include <stdio.h>
#include <string.h>
#include "maipai_kitfallback_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

int main(void)
{
    static const mkb_why_t CURABLE[] = {MKB_NO_KIT, MKB_UNUSABLE, MKB_UNREADABLE, MKB_TOO_NEW, MKB_BAD_PACK, MKB_MISSING_PART};
    static const mkb_why_t ALL[] = {MKB_OK, MKB_NO_KIT, MKB_UNUSABLE, MKB_UNREADABLE, MKB_TOO_NEW, MKB_BAD_PACK, MKB_MISSING_PART, MKB_LOW_MEMORY};

    /* the owner's robot: an older pack in the store, the new default recipe names parts it lacks -> the embedded kit is used */
    CHECK(mkb_use_embedded(1, 0, MKB_MISSING_PART) == 1);
    for (unsigned i = 0; i < sizeof(CURABLE) / sizeof(CURABLE[0]); ++i) CHECK(mkb_use_embedded(1, 0, CURABLE[i]) == 1);
    CHECK(mkb_use_embedded(1, 0, MKB_OK) == 0);          /* nothing failed */
    CHECK(mkb_use_embedded(1, 0, MKB_LOW_MEMORY) == 0);  /* another kit does not give back memory */
    for (unsigned i = 0; i < sizeof(ALL) / sizeof(ALL[0]); ++i) {
        CHECK(mkb_use_embedded(0, 0, ALL[i]) == 0);      /* a look the host sent: its failure is the answer */
        CHECK(mkb_use_embedded(1, 1, ALL[i]) == 0);      /* the fallback itself failing is reported, never retried again */
        CHECK(mkb_use_embedded(0, 1, ALL[i]) == 0);
    }

    /* the parse result of a real header: a version above the reader's is "too new", any other refusal is "damaged" */
    unsigned char hdr[16] = {'M', 'P', 'K', '2', MPP_VERSION, 1, 0, 0, 16, 0, 0, 0, 0, 0, 0, 0};
    hdr[6] = MPP_KIT_MAX_VERSION + 1;
    CHECK(mkb_from_parse(mpp_parse(hdr, sizeof(hdr), (mpp_pack_t[1]){{0}})) == MKB_TOO_NEW);
    hdr[0] = 'X';
    CHECK(mkb_from_parse(mpp_parse(hdr, sizeof(hdr), (mpp_pack_t[1]){{0}})) == MKB_BAD_PACK);
    CHECK(mkb_from_parse(MPP_OK) == MKB_OK && mkb_from_parse(MPP_E_VERSION) == MKB_TOO_NEW && mkb_from_parse(MPP_E_SHORT) == MKB_BAD_PACK);

    /* the stored kit's version, as status keeps it while the fallback shows (so the host sees its pack is newer) */
    unsigned char kit[8] = {'M', 'P', 'K', '2', 2, 1, 11, 0};
    CHECK(mkb_stored_version(kit, sizeof(kit)) == 11u);
    CHECK(mkb_stored_version(kit, 6) == 0u && mkb_stored_version(NULL, 8) == 0u);

    /* the plain sentence: fits the status error, names the reason and the next step, no dash that is not a hyphen */
    for (unsigned i = 0; i < sizeof(CURABLE) / sizeof(CURABLE[0]); ++i) {
        char note[160];
        mkb_note(CURABLE[i], note, sizeof(note));
        CHECK(strlen(note) > 40 && strlen(note) < sizeof(note) - 1);
        CHECK(strstr(note, mkb_reason(CURABLE[i])) != NULL);
        CHECK(strstr(note, "Install the newest face kit") != NULL);
        CHECK(strstr(note, "built-in face") != NULL);
        CHECK(strstr(note, "\xe2\x80\x94") == NULL);
    }

    if (failures) return 1;
    printf("ok\n");
    return 0;
}
