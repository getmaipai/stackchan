/* Host test of the final setup page strings (patch SF145): six languages, Wi-Fi only. */
#include <stdio.h>
#include <string.h>
#include "maipai_portal_core.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

int main(void)
{
    CHECK(MP_S_COUNT == 17 && MP_LANG_COUNT == 6);
    for (int lang = 0; lang < MP_LANG_COUNT; lang++) {
        for (int i = 0; i < MP_S_COUNT; i++) {
            CHECK(strlen(mp_str(lang, i)) > 2);
            CHECK(strstr(mp_str(lang, i), "\xe2\x80\x94") == NULL);                  /* no em dash */
            CHECK(strlen(mp_str(lang, i)) < 70);                                       /* short */
            if (lang) CHECK(strcmp(mp_str(lang, i), mp_str(0, i)) != 0 || i == MP_S_PASS);
        }
        char buf[2048];
        size_t n = mp_table_json(lang, buf, sizeof(buf));
        CHECK(n > 0 && buf[0] == '[' && buf[n - 1] == ']');
        int quotes = 0;
        for (size_t k = 0; k < n; k++) if (buf[k] == '"' && (k == 0 || buf[k - 1] != '\\')) quotes++;
        CHECK(quotes == 2 * MP_S_COUNT);
    }
    /* No host, key or hub words are left on the page. */
    for (int lang = 0; lang < MP_LANG_COUNT; lang++) for (int i = 0; i < MP_S_COUNT; i++) {
        CHECK(strstr(mp_str(lang, i), "tskey") == NULL && strstr(mp_str(lang, i), "100.64") == NULL && strstr(mp_str(lang, i), "192.0.2") == NULL);
    }
    CHECK(strcmp(mp_str(MP_LANG_EN, MP_S_WRONGPW), "Wrong password") == 0 && strcmp(mp_str(MP_LANG_EN, MP_S_NONET), "Can't find that network") == 0);
    CHECK(strcmp(mp_str(MP_LANG_EN, MP_S_OK), "Connected. You can close this page.") == 0);
    CHECK(strcmp(mp_str(9, 0), "") == 0 && strcmp(mp_str(0, 99), "") == 0 && strcmp(mp_str(-1, 0), "") == 0);
    CHECK(mp_lang_from_code("es") == MP_LANG_ES && mp_lang_from_code("fr") == MP_LANG_FR && mp_lang_from_code("de-DE") == MP_LANG_DE);
    CHECK(mp_lang_from_code("pt_BR") == MP_LANG_PT && mp_lang_from_code("IT") == MP_LANG_IT && mp_lang_from_code("en-US") == MP_LANG_EN);
    CHECK(mp_lang_from_code("zh-CN") == MP_LANG_EN && mp_lang_from_code("est") == MP_LANG_EN && mp_lang_from_code(NULL) == MP_LANG_EN && mp_lang_from_code("e") == MP_LANG_EN);
    /* The server's answers are slots the page can say. */
    mp_guard_t g; mp_guard_reset(&g);
    CHECK(mp_guard_check(&g, "111111", "000000") == MP_S_BADCODE);
    if (fails) { printf("%d failed\n", fails); return 1; }
    printf("portal final core: ok\n");
    return 0;
}
