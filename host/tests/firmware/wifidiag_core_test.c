/* Host test for the Wi-Fi join-failure diagnosis core: cc -std=c99 -Wall -Wextra -Werror -I<dir with the header>. */
#include <stdio.h>
#include <string.h>

#include "maipai_wifidiag_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

/* Two or three lines; every line is one line on the panel (inside its cap) and never empty. */
static void check_view(const mwd_view_t* v)
{
    CHECK(v->nlines == 2 || v->nlines == 3);
    CHECK(strlen(v->line[0]) <= MWD_CAP_HEAD && v->line[0][0] != '\0');
    CHECK(strlen(v->line[1]) <= MWD_CAP_FIX && v->line[1][0] != '\0');
    if (v->nlines == 3) {
        CHECK(strlen(v->line[2]) <= MWD_CAP_SMALL && v->line[2][0] != '\0');
    }
    CHECK(v->bars >= 0 && v->bars <= 4);
}

static void put(mwd_net_t* slot, const char* ssid, int8_t rssi)
{
    memset(slot, 0, sizeof(*slot));
    strncpy(slot->ssid, ssid, MWD_SSID_LEN - 1);
    slot->rssi = rssi;
}

static void test_verdicts(void)
{
    mwd_net_t scan[3];
    mwd_result_t r;
    put(&scan[0], "alpha", -50);
    put(&scan[1], "home", -80);
    put(&scan[2], "", -30);
    mwd_diagnose("target", scan, 3, MWD_EN, &r);
    CHECK(r.verdict == MWD_NOT_SEEN && r.target_rssi == 0 && r.n == 1 && strcmp(r.top[0].ssid, "alpha") == 0);
    mwd_diagnose("home", scan, 3, MWD_EN, &r);
    CHECK(r.verdict == MWD_WEAK && r.target_rssi == -80 && strcmp(r.top[0].ssid, "alpha") == 0);
    scan[1].rssi = -75; /* the edge: -75 is not weak */
    mwd_diagnose("home", scan, 3, MWD_EN, &r);
    CHECK(r.verdict == MWD_OK);
    mwd_diagnose("home", NULL, 0, MWD_EN, &r);
    CHECK(r.verdict == MWD_NOT_SEEN && r.n == 0);
    put(&scan[0], "mesh", -85);
    put(&scan[1], "mesh", -60); /* the strongest repeat counts */
    put(&scan[2], "Mesh", -40); /* case-sensitive */
    mwd_diagnose("mesh", scan, 3, MWD_EN, &r);
    CHECK(r.verdict == MWD_OK && r.target_rssi == -60 && strcmp(r.top[0].ssid, "Mesh") == 0);
    put(&scan[0], "x", 0); /* rssi 0 is unknown: never the closest network */
    mwd_diagnose("nomatch", scan, 1, MWD_EN, &r);
    CHECK(r.n == 0);
}

static void test_view_stages(void)
{
    mwd_net_t scan[2];
    mwd_result_t r;
    mwd_view_t v;
    put(&scan[0], "Neighbor-5G", -58);
    put(&scan[1], "Guest", -79);
    mwd_diagnose("Home", scan, 2, MWD_EN, &r);
    mwd_view(&r, MWD_PH_LOOKING, 0, "Home", MWD_EN, &v);
    CHECK(strcmp(v.line[0], "Looking for Home") == 0 && strcmp(v.line[1], "Not seen") == 0 && v.bars == 0);
    CHECK(v.nlines == 3 && strcmp(v.line[2], "Closest network: Neighbor-5G (strong)") == 0);
    check_view(&v);
    put(&scan[1], "Home", -82); /* weak */
    mwd_diagnose("Home", scan, 2, MWD_EN, &r);
    mwd_view(&r, MWD_PH_LOOKING, 0, "Home", MWD_EN, &v);
    CHECK(strcmp(v.line[1], "Weak") == 0 && v.bars == 1 && strcmp(v.line[2], "Move closer to the router") == 0);
    check_view(&v);
    put(&scan[1], "Home", -60); /* good: the unit joins by itself */
    mwd_diagnose("Home", scan, 2, MWD_EN, &r);
    mwd_view(&r, MWD_PH_CONNECTING, 0, "Home", MWD_EN, &v);
    CHECK(strcmp(v.line[0], "Connecting to Home") == 0 && strcmp(v.line[1], "Connecting...") == 0 && v.bars == 3);
    CHECK(v.nlines == 2 && v.tone == 2); /* blue, no fix line, never a bare "Good" */
    check_view(&v);
    mwd_view(&r, MWD_PH_CONNECTING, 1, "Home", MWD_EN, &v);
    CHECK(v.nlines == 2 && strcmp(v.line[1], "Connecting...") == 0);
    mwd_view(&r, MWD_PH_CONNECTING, 2, "Home", MWD_EN, &v);
    CHECK(strcmp(v.line[0], "Signal is good, can't join") == 0 && strcmp(v.line[1], "Wrong password?") == 0);
    CHECK(strcmp(v.line[2], "Home") == 0 && v.nlines == 3);
    check_view(&v);
    mwd_view(&r, MWD_PH_CONNECTING, 2, "Home", MWD_ES, &v);
    CHECK(strcmp(v.line[1], "Clave incorrecta?") == 0);
    check_view(&v);
    mwd_view(&r, MWD_PH_CONNECTED, 0, "Home", MWD_EN, &v);
    CHECK(strcmp(v.line[0], "Connected to Home") == 0 && v.bars == 4 && v.nlines == 2);
    check_view(&v);
}

static void test_bars_and_smoothing(void)
{
    mwd_smooth_t s;
    CHECK(mwd_bars(0) == 0 && mwd_bars(-90) == 1 && mwd_bars(-76) == 1 && mwd_bars(-75) == 2 && mwd_bars(-66) == 2);
    CHECK(mwd_bars(-65) == 3 && mwd_bars(-56) == 3 && mwd_bars(-55) == 4 && mwd_bars(-30) == 4);
    mwd_smooth_reset(&s);
    CHECK(mwd_smooth(&s, -60) == -60);
    CHECK(mwd_smooth(&s, -66) == -63); /* the mean of the last two reads */
    CHECK(mwd_smooth(&s, 0) == -63);   /* one miss keeps the value */
    CHECK(mwd_smooth(&s, 0) == 0);     /* two misses in a row: not seen */
    CHECK(mwd_smooth(&s, -70) == -70); /* seen again: the new value at once */
}

static void test_redraw_rule(void)
{
    mwd_net_t scan[2];
    mwd_result_t r;
    mwd_view_t a, b;
    put(&scan[0], "Neighbor-5G", -70);
    put(&scan[1], "Home", -80);
    mwd_diagnose("Home", scan, 2, MWD_EN, &r);
    mwd_view(&r, MWD_PH_LOOKING, 0, "Home", MWD_EN, &a);
    scan[1].rssi = -79; /* jitter that keeps the bars and the words: nothing to redraw */
    mwd_diagnose("Home", scan, 2, MWD_EN, &r);
    mwd_view(&r, MWD_PH_LOOKING, 0, "Home", MWD_EN, &b);
    CHECK(mwd_view_same(&a, &b));
    scan[1].rssi = -60; /* the bars and the word change */
    mwd_diagnose("Home", scan, 2, MWD_EN, &r);
    mwd_view(&r, MWD_PH_LOOKING, 0, "Home", MWD_EN, &b);
    CHECK(!mwd_view_same(&a, &b));
    mwd_diagnose("Nope", scan, 2, MWD_EN, &r); /* not seen: the closest network line names the strongest other one */
    mwd_view(&r, MWD_PH_LOOKING, 0, "Nope", MWD_EN, &a);
    scan[0].rssi = -50; /* it goes from fair to strong: the line changes, so the screen is redrawn */
    mwd_diagnose("Nope", scan, 2, MWD_EN, &r);
    mwd_view(&r, MWD_PH_LOOKING, 0, "Nope", MWD_EN, &b);
    CHECK(!mwd_view_same(&a, &b));
    mwd_view(&r, MWD_PH_CONNECTING, 0, "Nope", MWD_EN, &a);
    CHECK(!mwd_view_same(&a, &b));
}

static void test_spanish_and_worst_case(void)
{
    mwd_net_t scan[3];
    mwd_result_t r;
    mwd_view_t v;
    const char* long1 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef"; /* 32 characters */
    const char* long2 = "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW";
    int lang, ph, i;
    put(&scan[0], long1, -58);
    put(&scan[1], long2, -50);
    put(&scan[2], "Guest", -79);
    for (lang = 0; lang < 2; lang++) {
        const char* targets[3] = {long1, "zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz", long2};
        for (i = 0; i < 3; i++) {
            mwd_diagnose(targets[i], scan, 3, (mwd_lang_t)lang, &r);
            for (ph = 0; ph < 3; ph++) {
                mwd_view(&r, (mwd_phase_t)ph, ph, targets[i], (mwd_lang_t)lang, &v);
                check_view(&v);
            }
        }
        mwd_diagnose("zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz", scan, 3, (mwd_lang_t)lang, &r);
        mwd_view(&r, MWD_PH_LOOKING, 0, "zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz", (mwd_lang_t)lang, &v);
        CHECK(strstr(v.line[0], "...") != NULL && strstr(v.line[2], "...") != NULL);
    }
    put(&scan[0], "casa", -80);
    mwd_diagnose("casa", scan, 1, MWD_ES, &r);
    mwd_view(&r, MWD_PH_LOOKING, 0, "casa", MWD_ES, &v);
    CHECK(strcmp(v.line[0], "Buscando casa") == 0 && strcmp(v.line[1], "Debil") == 0);
    mwd_view(&r, MWD_PH_CONNECTED, 0, "casa", MWD_ES, &v);
    CHECK(strcmp(v.line[0], "Conectado a casa") == 0 && strcmp(v.line[1], "Buena") == 0);
    {
        const char* c;
        mwd_diagnose("otra", scan, 1, MWD_ES, &r);
        mwd_view(&r, MWD_PH_LOOKING, 0, "otra", MWD_ES, &v);
        for (i = 0; i < v.nlines; i++) {
            for (c = v.line[i]; *c; c++) {
                CHECK((unsigned char)*c < 128); /* Spanish without accents */
            }
        }
    }
    /* A cut name never ends in a space before the dots. */
    put(&scan[0], "My Home Network With Spaces In It", -50);
    mwd_diagnose("xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx", scan, 1, MWD_EN, &r);
    mwd_view(&r, MWD_PH_LOOKING, 0, "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx", MWD_EN, &v);
    CHECK(strstr(v.line[2], " ...") == NULL);
}

static void test_small_table(void)
{
    mwd_net_t scan[3];
    mwd_net_t uniq[2];
    mwd_result_t r;
    put(&scan[0], "a", -50);
    put(&scan[1], "b", -60);
    put(&scan[2], "c", -70);
    mwd_diagnose_w("t", scan, 3, MWD_EN, &r, uniq, 2); /* a table of 2: the third name is ignored, no overflow */
    CHECK(r.n == 1 && strcmp(r.top[0].ssid, "a") == 0);
}

int main(void)
{
    test_verdicts();
    test_view_stages();
    test_bars_and_smoothing();
    test_redraw_rule();
    test_spanish_and_worst_case();
    test_small_table();
    if (failures != 0) {
        printf("%d failure(s)\n", failures);
        return 1;
    }
    printf("PASS\n");
    return 0;
}
