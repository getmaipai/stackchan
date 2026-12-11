/* Host test of the first-frame link proof core (patch SF130): a known-answer vector from scripts/link-proof-vector.py and the refusals. */
#include <stdio.h>
#include <string.h>
#include "maipai_linkproof_core.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

static const uint8_t K[32] = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31};
static const uint8_t MAC[16] = {0xd9, 0x44, 0x2a, 0x1b, 0x1a, 0x18, 0x1b, 0x69, 0x99, 0xb0, 0x35, 0xc5, 0x13, 0xc9, 0xcf, 0xb8};

int main(void)
{
    uint8_t mac[MLP_MAC], other[MLP_MAC];
    CHECK(mlp_mac(K, "02:00:5e:00:53:01", "0123456789abcdef0123456789abcdef", mac) == 1);
    CHECK(memcmp(mac, MAC, MLP_MAC) == 0);   /* the host's bytes (python reference) are the unit's bytes */
    /* a different session id, device id or key gives a different proof */
    CHECK(mlp_mac(K, "02:00:5e:00:53:01", "0123456789abcdef0123456789abcdee", other) == 1 && memcmp(other, mac, MLP_MAC) != 0);
    CHECK(mlp_mac(K, "02:00:5e:00:53:02", "0123456789abcdef0123456789abcdef", other) == 1 && memcmp(other, mac, MLP_MAC) != 0);
    uint8_t k2[32];
    memcpy(k2, K, 32);
    k2[0] ^= 1;
    CHECK(mlp_mac(k2, "02:00:5e:00:53:01", "0123456789abcdef0123456789abcdef", other) == 1 && memcmp(other, mac, MLP_MAC) != 0);
    /* a session id that could not be fresh (short) or too long, an empty or long device id, and null inputs are refused and write nothing */
    memset(other, 0xAA, sizeof(other));
    CHECK(mlp_mac(K, "02:00:5e:00:53:01", "short", other) == 0 && other[0] == 0xAA);
    CHECK(mlp_mac(K, "02:00:5e:00:53:01", "", other) == 0);
    CHECK(mlp_mac(K, "", "0123456789abcdef0123456789abcdef", other) == 0);
    CHECK(mlp_mac(K, "0123456789012345678901234", "0123456789abcdef0123456789abcdef", other) == 0);
    CHECK(mlp_mac(K, NULL, "0123456789abcdef0123456789abcdef", other) == 0 && mlp_mac(K, "02:00:5e:00:53:01", NULL, other) == 0);
    /* characters that would break or extend the JSON frame are refused: quote, backslash, control character, space, a non-ASCII byte */
    CHECK(mlp_mac(K, "02:00:5e:00:53:01", "0123456789abcdef\"0123456789abcdef", other) == 0);
    CHECK(mlp_mac(K, "02:00:5e:00:53:01", "0123456789abcdef\\0123456789abcdef", other) == 0);
    CHECK(mlp_mac(K, "02:00:5e:00:53:01", "0123456789abcdef\n0123456789abcdef", other) == 0);
    CHECK(mlp_mac(K, "02:00:5e:00:53:01", "0123456789abcdef 0123456789abcdef", other) == 0);
    CHECK(mlp_mac(K, "02:00:5e:00:53:01", "0123456789abcdef\xc3" "\xa9" "0123456789abcdef", other) == 0);
    CHECK(mlp_mac(K, "02:00:5e:00:53:01", "0123456789abcdef-_.0123456789ABCDEF", other) == 1);
    {
        char longsid[80];
        memset(longsid, 'a', sizeof(longsid));
        longsid[MLP_SESSION_MAX + 1] = 0;
        CHECK(mlp_mac(K, "02:00:5e:00:53:01", longsid, other) == 0);
        longsid[MLP_SESSION_MAX] = 0;
        CHECK(mlp_mac(K, "02:00:5e:00:53:01", longsid, other) == 1);
    }
    printf(fails ? "link_proof_core_test FAILED\n" : "link_proof_core_test ok\n");
    return fails ? 1 : 0;
}
