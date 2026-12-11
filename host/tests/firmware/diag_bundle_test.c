/* Host test for the support bundle (component diag.bundle). cc -std=gnu99 -Wall -Wextra -Werror -I<dir with the headers>. */
#include <stdio.h>
#include "maipai_diag_bundle.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

static void res(mdg_result_t *r, const char *sys, const char *name, mdg_level_t lv, const char *detail)
{
    r->system = sys;
    r->name = name;
    r->level = lv;
    snprintf(r->detail, sizeof r->detail, "%s", detail);
}

int main(void)
{
    mdg_result_t r[3];
    char out[512];
    res(&r[0], "net", "wifi", MDG_OK, "joined");
    res(&r[1], "store", "card", MDG_WARN, "line one\nline two");
    res(&r[2], "audio", "mic", MDG_FAIL, "no signal, restart");
    int n = mdb_build(out, sizeof out, "12519", 3600, r, 3);
    CHECK(n == (int)strlen(out) && out[n - 1] == '\n');
    CHECK(strstr(out, "build 12519\nuptime 3600 s\nFAIL overall\n") == out);
    CHECK(strstr(out, "net.wifi ok joined\n") != NULL);
    CHECK(strstr(out, "store.card warn line one line two\n") != NULL); /* a newline in a check's text does not split the line */
    CHECK(strstr(out, "audio.mic FAIL no signal, restart\n") != NULL);

    n = mdb_build(out, sizeof out, NULL, 5, r, 0);
    CHECK(strstr(out, "build unknown\n") == out && strstr(out, "ok overall\n") != NULL); /* an empty list is healthy */

    CHECK(mdb_build(NULL, 512, "x", 0, r, 1) == MDB_ERR_BAD && mdb_build(out, 10, "x", 0, r, 1) == MDB_ERR_BAD);
    CHECK(mdb_build(out, sizeof out, "x", 0, NULL, 2) == MDB_ERR_BAD);

    char small[100];
    n = mdb_build(small, sizeof small, "12519", 1, r, 3); /* a small page is cut on a whole line and marked, never overrun */
    CHECK(n < (int)sizeof small && n == (int)strlen(small) && strstr(small, "[cut]\n") != NULL);

    if (failures) {
        printf("%d failure(s)\n", failures);
        return 1;
    }
    printf("diag bundle: all checks passed\n");
    return 0;
}
