/* Host test of the captive-portal core (patch SF137): the DNS answer and the probe list, with canned queries. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "maipai_captive_core.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

static const uint8_t IP[4] = {192, 168, 4, 1};

/* A query for example.com with the given type; extra = bytes appended after the question (EDNS and so on). */
static size_t query(uint8_t* b, int type, const uint8_t* extra, size_t xn, int arcount)
{
    static const uint8_t head[12] = {0x12, 0x34, 0x01, 0x00, 0, 1, 0, 0, 0, 0, 0, 0};
    memcpy(b, head, 12);
    b[11] = (uint8_t)arcount;
    size_t n = 12;
    const char* nm = "\7example\3com";
    memcpy(b + n, nm, 13); n += 13;
    b[n++] = (uint8_t)(type >> 8); b[n++] = (uint8_t)type; b[n++] = 0; b[n++] = 1;
    if (xn) { memcpy(b + n, extra, xn); n += xn; }
    return n;
}

int main(void)
{
    uint8_t q[600], a[MCP_DNS_MAX];
    size_t n = query(q, 1, NULL, 0, 0);
    size_t r = mcp_dns_answer(q, n, IP, a, sizeof(a));
    CHECK(r == n + 16);
    CHECK(a[0] == 0x12 && a[1] == 0x34);
    CHECK((a[2] & 0x80) && (a[2] & 0x01) && a[3] == 0x80);
    CHECK(a[7] == 1 && a[6] == 0 && a[11] == 0);
    CHECK(memcmp(a + r - 4, IP, 4) == 0);
    CHECK(a[r - 6] == 0 && a[r - 5] == 4);   /* data length 4 */
    CHECK(a[n] == 0xC0 && a[n + 1] == 0x0C); /* name points at the question */

    /* The answer is not placed after the EDNS record: the extra record is dropped. */
    static const uint8_t opt[] = {0, 0, 41, 0x10, 0, 0, 0, 0, 0, 0, 0};
    n = query(q, 1, opt, sizeof(opt), 1);
    r = mcp_dns_answer(q, n, IP, a, sizeof(a));
    CHECK(r == 12 + 17 + 16 && a[11] == 0 && a[7] == 1);

    /* AAAA, HTTPS, MX: no answer, no error, so the phone falls back to IPv4. */
    int types[] = {28, 65, 15, 255};
    for (size_t i = 0; i < sizeof(types) / sizeof(types[0]); i++) {
        n = query(q, types[i], opt, sizeof(opt), 1);
        r = mcp_dns_answer(q, n, IP, a, sizeof(a));
        CHECK(r == 12 + 17);
        CHECK(a[7] == 0 && (a[3] & 0x0F) == 0 && (a[2] & 0x80));
    }

    /* Not a query to answer: a response, an update, two questions, no question, truncated, compressed question. */
    n = query(q, 1, NULL, 0, 0); q[2] |= 0x80; CHECK(mcp_dns_answer(q, n, IP, a, sizeof(a)) == 0);
    n = query(q, 1, NULL, 0, 0); q[2] = 0x28; CHECK(mcp_dns_answer(q, n, IP, a, sizeof(a)) == 0);
    n = query(q, 1, NULL, 0, 0); q[5] = 2; CHECK(mcp_dns_answer(q, n, IP, a, sizeof(a)) == 0);
    n = query(q, 1, NULL, 0, 0); q[5] = 0; CHECK(mcp_dns_answer(q, n, IP, a, sizeof(a)) == 0);
    n = query(q, 1, NULL, 0, 0); q[12] = 0xC0; CHECK(mcp_dns_answer(q, n, IP, a, sizeof(a)) == 0);
    n = query(q, 1, NULL, 0, 0);
    for (size_t k = 0; k < n; k++) CHECK(mcp_dns_answer(q, k, IP, a, sizeof(a)) == 0);
    CHECK(mcp_dns_answer(q, n, IP, a, 20) == 0); /* the output is too small */

    /* Random packets never read outside the input and never overrun the output. */
    srand(7);
    for (int i = 0; i < 5000; i++) {
        size_t m = (size_t)(rand() % 200);
        uint8_t* p = malloc(m ? m : 1);
        for (size_t k = 0; k < m; k++) p[k] = (uint8_t)rand();
        if (m > 5 && i % 2) { p[2] &= 0x7F; p[4] = 0; p[5] = 1; }
        size_t rr = mcp_dns_answer(p, m, IP, a, sizeof(a));
        CHECK(rr == 0 || rr <= sizeof(a));
        free(p);
    }

    /* The probes of the phones and PCs. */
    CHECK(mcp_is_probe("/hotspot-detect.html") && mcp_is_probe("/library/test/success.html"));
    CHECK(mcp_is_probe("/generate_204") && mcp_is_probe("/gen_204"));
    CHECK(mcp_is_probe("/connecttest.txt") && mcp_is_probe("/ncsi.txt") && mcp_is_probe("/success.txt"));
    CHECK(!mcp_is_probe("/") && !mcp_is_probe("/submit") && !mcp_is_probe("") && !mcp_is_probe(NULL));

    if (fails) { printf("%d failed\n", fails); return 1; }
    printf("captive core: ok\n");
    return 0;
}
