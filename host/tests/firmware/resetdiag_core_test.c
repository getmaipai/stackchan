/* Host test for reset-reason diagnostics. cc -std=gnu99 -Wall -Wextra -Werror -I<dir with the header>. */
#include <stdio.h>
#include <string.h>
#include "maipai_resetdiag_core.h"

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
    static const char *const names[] = {
        "poweron", "external", "software", "panic", "int_wdt", "task_wdt", "wdt", "deepsleep",
        "brownout", "sdio", "usb", "jtag", "efuse", "power_glitch", "cpu_lockup"
    };
    static const int first_levels[] = {0, 0, 0, 2, 2, 2, 2, 0, 2, 0, 0, 0, 1, 2, 2};
    static const int later_levels[] = {1, 0, 0, 2, 2, 2, 2, 0, 2, 0, 0, 0, 1, 2, 2};

    for (int code = 1; code <= 15; ++code) {
        CHECK(strcmp(mrd_name(code), names[code - 1]) == 0);
        CHECK(mrd_level(code, 1) == first_levels[code - 1]);
        CHECK(mrd_level(code, 14) == later_levels[code - 1]);
    }
    CHECK(strcmp(mrd_name(0), "other") == 0 && strcmp(mrd_name(99), "other") == 0);
    CHECK(mrd_level(0, 1) == 1 && mrd_level(99, 14) == 1);
    CHECK(mrd_level(1, 0) == 0 && mrd_level(1, 1) == 0 && mrd_level(1, 2) == 1);

    char detail[160];
    mrd_detail(detail, sizeof(detail), 1, 14);
    CHECK(strstr(detail, "poweron") != NULL && strstr(detail, "14") != NULL && strstr(detail, "power was lost") != NULL);
    mrd_detail(detail, sizeof(detail), 7, 9);
    CHECK(strstr(detail, "wdt") != NULL && strstr(detail, "9") != NULL);
    CHECK(strstr(detail, "self.system.crash_info") != NULL);
    mrd_detail(detail, sizeof(detail), 99, 0);
    CHECK(strstr(detail, "other") != NULL && strstr(detail, "0") != NULL);
    mrd_detail(detail, sizeof(detail), 3, 4000000000UL);
    CHECK(strstr(detail, "software") != NULL && strstr(detail, "4000000000") != NULL);

    char short_detail[16];
    memset(short_detail, 'x', sizeof(short_detail));
    mrd_detail(short_detail, sizeof(short_detail), 7, 123456789UL);
    CHECK(short_detail[sizeof(short_detail) - 1] == '\0');
    CHECK(strlen(short_detail) == sizeof(short_detail) - 1);
    mrd_detail(short_detail, 0, 7, 1);

    /* Patch Z02: the breadcrumb note names the last hook as "code@seconds"; none is empty; a short buffer stays terminated. */
    char note[24];
    mrd_note_text(note, sizeof(note), 0ul);
    CHECK(note[0] == '\0');
    mrd_note_text(note, sizeof(note), (13357ul << 8) | 17ul); /* 1335.7 s, event 17 */
    CHECK(strcmp(note, "17@1335.7s") == 0);
    mrd_note_text(note, sizeof(note), (5ul << 8) | 2ul);
    CHECK(strcmp(note, "2@0.5s") == 0);
    char tiny[4];
    memset(tiny, 'x', sizeof(tiny));
    mrd_note_text(tiny, sizeof(tiny), (13357ul << 8) | 17ul);
    CHECK(tiny[sizeof(tiny) - 1] == '\0');
    mrd_note_text(tiny, 0, 1ul);

    if (failures) {
        printf("%d failure(s)\n", failures);
        return 1;
    }
    printf("resetdiag core: all checks passed\n");
    return 0;
}
