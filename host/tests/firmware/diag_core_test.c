/* Host test for the self-check list (component diag.checks). cc -std=gnu99 -Wall -Wextra -Werror -I<dir with the header>. */
#include <stdio.h>
#include "maipai_diag_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

static mdg_level_t ok_check(char *d, size_t n) { snprintf(d, n, "all good"); return MDG_OK; }
static mdg_level_t warn_check(char *d, size_t n) { snprintf(d, n, "weak signal"); return MDG_WARN; }
static mdg_level_t fail_check(char *d, size_t n) { snprintf(d, n, "no card, insert one and restart"); return MDG_FAIL; }
static mdg_level_t wild_check(char *d, size_t n) { (void)d; (void)n; return (mdg_level_t)9; }
static mdg_level_t long_check(char *d, size_t n)
{
    for (size_t i = 0; i + 1 < n; i++) d[i] = 'x';
    d[n - 1] = 'y'; /* a check that does not end its text */
    return MDG_OK;
}

int main(void)
{
    mdg_list_t l;
    mdg_result_t r[MDG_MAX_CHECKS];
    mdg_init(&l);
    CHECK(mdg_run(&l, 0, r, MDG_MAX_CHECKS) == 0 && mdg_worst(r, 0) == MDG_OK); /* an empty list is healthy */

    CHECK(mdg_add(&l, "net", "wifi", ok_check) == MDG_ADDED);
    CHECK(mdg_add(&l, "store", "card", warn_check) == MDG_ADDED);
    CHECK(mdg_add(&l, "net", "wifi", ok_check) == MDG_ERR_DUPLICATE); /* same owner and name */
    CHECK(mdg_add(&l, "link", "wifi", ok_check) == MDG_ADDED);        /* same name under another owner is fine */
    CHECK(mdg_add(&l, "", "x", ok_check) == MDG_ERR_BAD && mdg_add(&l, "a", "", ok_check) == MDG_ERR_BAD);
    CHECK(mdg_add(&l, "a", "b", NULL) == MDG_ERR_BAD && mdg_add(NULL, "a", "b", ok_check) == MDG_ERR_BAD);
    CHECK(l.count == 3);

    int n = mdg_run(&l, 0, r, MDG_MAX_CHECKS);
    CHECK(n == 3 && !strcmp(r[0].system, "net") && !strcmp(r[1].system, "store") && !strcmp(r[2].system, "link")); /* in the order added */
    CHECK(r[1].level == MDG_WARN && !strcmp(r[1].detail, "weak signal"));
    CHECK(mdg_worst(r, n) == MDG_WARN);

    CHECK(mdg_run(&l, 1, r, MDG_MAX_CHECKS) == MDG_ERR_BUSY); /* never during a turn */
    CHECK(mdg_run(&l, 0, r, 2) == 2);                          /* a short output buffer cuts the list, never overruns */

    CHECK(mdg_add(&l, "x", "fail", fail_check) == MDG_ADDED);
    n = mdg_run(&l, 0, r, MDG_MAX_CHECKS);
    CHECK(mdg_worst(r, n) == MDG_FAIL);

    CHECK(mdg_add(&l, "x", "wild", wild_check) == MDG_ADDED && mdg_add(&l, "x", "long", long_check) == MDG_ADDED);
    n = mdg_run(&l, 0, r, MDG_MAX_CHECKS);
    CHECK(r[n - 2].level == MDG_FAIL);                      /* an unknown level is a failure */
    CHECK(strlen(r[n - 1].detail) == MDG_DETAIL_MAX - 1);   /* detail is always ended */

    mdg_init(&l);
    char name[MDG_MAX_CHECKS + 1][8];
    for (int i = 0; i < MDG_MAX_CHECKS; i++) {
        snprintf(name[i], sizeof name[i], "c%d", i);
        CHECK(mdg_add(&l, "s", name[i], ok_check) == MDG_ADDED);
    }
    CHECK(mdg_add(&l, "s", "one-more", ok_check) == MDG_ERR_FULL);

    if (failures) {
        printf("%d failure(s)\n", failures);
        return 1;
    }
    printf("diag core: all checks passed\n");
    return 0;
}
