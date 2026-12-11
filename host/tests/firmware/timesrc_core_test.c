/* Host test of the time source core (patch SF135): address checks, the error words and the sync offset. */
#include <stdio.h>
#include <string.h>
#include "maipai_timesrc_core.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

int main(void)
{
    /* host and the well-known servers and an IP are fine */
    const char* good[] = {"host", "HOST", "pool.ntp.org", "time.cloudflare.com", "time.google.com", "time.apple.com", "time.nist.gov",
                          "time.windows.com", "192.0.2.10", "ntp-1.example.com", "a", "2001:db8::1", "::1"};
    for (size_t i = 0; i < sizeof(good) / sizeof(good[0]); i++) CHECK(mts_validate(good[i]) == MTS_OK);
    CHECK(mts_is_host("host") && mts_is_host("Host") && !mts_is_host("hosts") && !mts_is_host("") && !mts_is_host(NULL));
    /* refused, each with its own word */
    CHECK(mts_validate("") == MTS_ERR_EMPTY && mts_validate(NULL) == MTS_ERR_EMPTY);
    char big[80];
    memset(big, 'a', 63); big[63] = '\0';
    CHECK(mts_validate(big) == MTS_OK); /* 63 characters: one label of 63, the longest allowed */
    memset(big, 'a', 64); big[64] = '\0';
    CHECK(mts_validate(big) == MTS_ERR_LONG);
    CHECK(mts_validate("bad host") == MTS_ERR_CHAR && mts_validate("a/b") == MTS_ERR_CHAR && mts_validate("a;b") == MTS_ERR_CHAR);
    CHECK(mts_validate("-a.com") == MTS_ERR_SHAPE && mts_validate("a-.com") == MTS_ERR_SHAPE && mts_validate("a..com") == MTS_ERR_SHAPE);
    CHECK(mts_validate(".a.com") == MTS_ERR_SHAPE && mts_validate("a.com.") == MTS_ERR_SHAPE);
    CHECK(mts_validate("a:b") == MTS_ERR_SHAPE && mts_validate("2001:db8::xyz") == MTS_ERR_SHAPE);
    CHECK(strcmp(mts_err_word(MTS_ERR_CHAR), "source_bad_character") == 0 && strcmp(mts_err_word(MTS_OK), "none") == 0);
    /* error words */
    CHECK(strcmp(mts_status_error(true, false, false, 9999, 9999), "none") == 0);        /* host: never an error */
    CHECK(strcmp(mts_status_error(false, false, false, 10, 0), "network_down") == 0);
    CHECK(strcmp(mts_status_error(false, true, false, 119, 0), "none") == 0);
    CHECK(strcmp(mts_status_error(false, true, false, 120, 0), "no_reply") == 0);
    CHECK(strcmp(mts_status_error(false, true, true, 9999, 3600), "none") == 0);
    CHECK(strcmp(mts_status_error(false, true, true, 9999, MTS_STALE_S + 1), "stale") == 0);
    /* offset */
    int64_t off = 77;
    CHECK(!mts_offset_ms(false, 0, 0, 0, &off) && off == 77);
    CHECK(mts_offset_ms(true, 1000000, 5000, 1005120, &off) && off == 120);
    CHECK(mts_offset_ms(true, 1000000, 5000, 1004900, &off) && off == -100);
    if (fails == 0) printf("all passed\n");
    return fails ? 1 : 0;
}
