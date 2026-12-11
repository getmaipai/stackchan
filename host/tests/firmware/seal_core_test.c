/* Host test of the sealed tailnet key core (patch SF128): a known-answer vector from scripts/seal-vector.py, the failure cases, and the challenge state. */
#include <stdio.h>
#include <string.h>
#include "maipai_seal_core.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

static const uint8_t K[32] = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31};
static const uint8_t CH[16] = {0xa0, 0xa1, 0xa2, 0xa3, 0xa4, 0xa5, 0xa6, 0xa7, 0xa8, 0xa9, 0xaa, 0xab, 0xac, 0xad, 0xae, 0xaf};
static const char KEY[] = "tskey-auth-FAKETESTKEY0000000000";
static const char PEER[] = "100.64.0.7";
static const uint8_t MSG[] = {0x01, 0x20, 0xc4, 0xca, 0xd2, 0x27, 0xd1, 0xb2, 0xe0, 0xee, 0x6b, 0x3e, 0xc6, 0xf8, 0x27, 0x53, 0xcf, 0x8c, 0xb0, 0xf9, 0xa0, 0x77, 0xc8, 0x22, 0xdf, 0xfa, 0x6a, 0xbd, 0x9d, 0x3e, 0x9e, 0x59, 0x8f, 0x9e, 0x6b, 0x6a, 0xb3, 0x34, 0x4a, 0x77, 0xc2, 0xbf, 0x81, 0x86, 0x70, 0x01, 0x1b, 0x06, 0x75, 0xfa};

int main(void)
{
    uint8_t made[MSL_MSG_MAX];
    const size_t n = strlen(KEY);
    CHECK(msl_seal(K, CH, KEY, n, PEER, 1, 0, made) == sizeof(MSG));
    CHECK(memcmp(made, MSG, sizeof(MSG)) == 0);   /* the host's bytes (python reference) are the unit's bytes */
    char out[MSL_KEY_MAX + 1];
    CHECK(msl_open(K, CH, MSG, sizeof(MSG), PEER, 1, 0, out, sizeof(out)) == MSL_OK && strcmp(out, KEY) == 0);
    /* the settings that travel with the key are inside the tag: a changed peer, enabled or now is refused */
    CHECK(msl_open(K, CH, MSG, sizeof(MSG), "100.64.0.8", 1, 0, out, sizeof(out)) == MSL_BAD_SEAL && out[0] == 0);
    CHECK(msl_open(K, CH, MSG, sizeof(MSG), "", 1, 0, out, sizeof(out)) == MSL_BAD_SEAL);
    CHECK(msl_open(K, CH, MSG, sizeof(MSG), PEER, 0, 0, out, sizeof(out)) == MSL_BAD_SEAL);
    CHECK(msl_open(K, CH, MSG, sizeof(MSG), PEER, 1, 1, out, sizeof(out)) == MSL_BAD_SEAL);
    CHECK(msl_open(K, CH, MSG, sizeof(MSG), "100.64.0.7123456789", 1, 0, out, sizeof(out)) == MSL_BAD_SEAL);   /* a peer too long to be an address */
    /* every single flipped bit is refused (tag) and nothing is left in the output */
    for (size_t i = 0; i < sizeof(MSG); i++) {
        uint8_t bad[sizeof(MSG)];
        memcpy(bad, MSG, sizeof(MSG));
        bad[i] ^= 0x01;
        CHECK(msl_open(K, CH, bad, sizeof(bad), PEER, 1, 0, out, sizeof(out)) == MSL_BAD_SEAL && out[0] == 0);
    }
    /* wrong challenge (a replayed seal against a new challenge) and wrong key K */
    uint8_t other[16];
    memcpy(other, CH, 16);
    other[0] ^= 0xff;
    CHECK(msl_open(K, other, MSG, sizeof(MSG), PEER, 1, 0, out, sizeof(out)) == MSL_BAD_SEAL);
    uint8_t k2[32];
    memcpy(k2, K, 32);
    k2[31] ^= 1;
    CHECK(msl_open(k2, CH, MSG, sizeof(MSG), PEER, 1, 0, out, sizeof(out)) == MSL_BAD_SEAL);
    /* shape: short, truncated by one, wrong version, wrong length byte, a buffer too small */
    CHECK(msl_open(K, CH, MSG, 10, PEER, 1, 0, out, sizeof(out)) == MSL_BAD_SEAL);
    CHECK(msl_open(K, CH, MSG, sizeof(MSG) - 1, PEER, 1, 0, out, sizeof(out)) == MSL_BAD_SEAL);
    { uint8_t v[sizeof(MSG)]; memcpy(v, MSG, sizeof(MSG)); v[0] = 2; CHECK(msl_open(K, CH, v, sizeof(v), PEER, 1, 0, out, sizeof(out)) == MSL_BAD_SEAL); }
    { uint8_t v[sizeof(MSG)]; memcpy(v, MSG, sizeof(MSG)); v[1] = (uint8_t)(n - 1); CHECK(msl_open(K, CH, v, sizeof(v), PEER, 1, 0, out, sizeof(out)) == MSL_BAD_SEAL); }
    CHECK(msl_open(K, CH, MSG, sizeof(MSG), PEER, 1, 0, out, 8) == MSL_BAD_SEAL);
    /* a key the host should not seal is not sealed; a sealed non-key (valid tag, not tskey-) opens as bad key */
    CHECK(msl_seal(K, CH, "hunter2hunter2hunter2hunter2", 28, PEER, 1, 0, made) == 0);
    {
        uint8_t enc[32], mac[32], m2[MSL_MSG_MAX], aux[MSL_AUX_MAX];
        const char plain[] = "notakey-0123456789abcdefghij";
        const size_t pn = strlen(plain);
        const size_t an = msl_aux(PEER, 1, 0, aux);
        msl_keys(K, CH, enc, mac);
        m2[0] = 1;
        m2[1] = (uint8_t)pn;
        msl_stream_xor(enc, (const uint8_t*)plain, pn, m2 + 2);
        msl_tag(mac, CH, m2 + 2, pn, aux, an, m2 + 2 + pn);
        CHECK(msl_open(K, CH, m2, 2 + pn + MSL_TAG, PEER, 1, 0, out, sizeof(out)) == MSL_BAD_KEY && out[0] == 0);
    }
    /* the longest and shortest allowed keys round trip, with and without a peer */
    {
        char longkey[MSL_KEY_MAX + 1];
        memcpy(longkey, "tskey-", 6);
        for (int i = 6; i < MSL_KEY_MAX; i++) longkey[i] = (char)('a' + i % 26);
        longkey[MSL_KEY_MAX] = 0;
        uint8_t m3[MSL_MSG_MAX];
        const size_t ln = msl_seal(K, CH, longkey, MSL_KEY_MAX, "", 0, 1, m3);
        CHECK(ln == 2 + MSL_KEY_MAX + MSL_TAG && msl_open(K, CH, m3, ln, "", 0, 1, out, sizeof(out)) == MSL_OK && strcmp(out, longkey) == 0);
        char shortkey[MSL_KEY_MIN + 1];
        memcpy(shortkey, "tskey-FAKETESTKEY-12", MSL_KEY_MIN);
        shortkey[MSL_KEY_MIN] = 0;
        const size_t sn = msl_seal(K, CH, shortkey, MSL_KEY_MIN, "100.100.100.100", 1, 0, m3);
        CHECK(sn == 2 + MSL_KEY_MIN + MSL_TAG && msl_open(K, CH, m3, sn, "100.100.100.100", 1, 0, out, sizeof(out)) == MSL_OK && strcmp(out, shortkey) == 0);
    }
    /* the challenge state: single use, 120 s, a lockout of 300 s after 5 bad seals, a live challenge handed out again */
    {
        msl_state_t s;
        memset(&s, 0, sizeof(s));
        uint8_t a[16], b[16], r1[16], r2[16];
        memset(r1, 0x11, 16);
        memset(r2, 0x22, 16);
        int64_t t = 1000000;
        CHECK(msl_take(&s, t, a) == MSL_S_NO_CHALLENGE);
        CHECK(msl_new_challenge(&s, t, r1, a) == MSL_S_OK && memcmp(a, r1, 16) == 0);
        CHECK(msl_new_challenge(&s, t + 1000, r2, b) == MSL_S_OK && memcmp(b, r1, 16) == 0);   /* a retry gets the same live challenge */
        CHECK(msl_take(&s, t + 2000, b) == MSL_S_OK && memcmp(b, r1, 16) == 0);                  /* used */
        CHECK(msl_take(&s, t + 3000, b) == MSL_S_NO_CHALLENGE);                                  /* replay: a second use finds nothing */
        CHECK(msl_new_challenge(&s, t + 4000, r2, a) == MSL_S_OK && memcmp(a, r2, 16) == 0);    /* a new one after use */
        CHECK(msl_take(&s, t + 4000 + MSL_TTL_US + 1, b) == MSL_S_EXPIRED);                      /* expired, and consumed */
        CHECK(msl_take(&s, t + 4000 + MSL_TTL_US + 2, b) == MSL_S_NO_CHALLENGE);
        CHECK(msl_new_challenge(&s, t + 4000 + MSL_TTL_US + 3, r1, a) == MSL_S_OK);               /* an expired one is replaced */
        /* five bad seals lock the tool for 300 s, then it works again */
        int64_t now = t + 500000000ll;
        for (int i = 0; i < MSL_MAX_BAD; i++) {
            CHECK(msl_new_challenge(&s, now, r1, a) == MSL_S_OK);
            CHECK(msl_take(&s, now, b) == MSL_S_OK);
            msl_result(&s, now, 0);
            now += 1000;
        }
        CHECK(msl_new_challenge(&s, now, r1, a) == MSL_S_LOCKED_OUT && msl_take(&s, now, b) == MSL_S_LOCKED_OUT);
        CHECK(msl_new_challenge(&s, now + MSL_LOCK_US - 1000000, r1, a) == MSL_S_LOCKED_OUT);
        CHECK(msl_new_challenge(&s, now + MSL_LOCK_US + 1, r1, a) == MSL_S_OK);                  /* the lockout ended by itself */
        CHECK(msl_take(&s, now + MSL_LOCK_US + 2, b) == MSL_S_OK);
        msl_result(&s, now + MSL_LOCK_US + 2, 1);                                                /* a good seal clears the count */
        CHECK(s.bad == 0 && s.locked_until_us == 0);
        for (int i = 0; i < MSL_MAX_BAD - 1; i++) msl_result(&s, now, 0);
        msl_result(&s, now, 1);
        CHECK(s.bad == 0);                                                                       /* four bad then a good one: no lockout */
    }
    printf(fails ? "seal_core_test FAILED\n" : "seal_core_test ok\n");
    return fails ? 1 : 0;
}
