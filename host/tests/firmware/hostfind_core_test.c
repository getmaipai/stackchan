/* Host test of the host discovery core (patch SF136) with canned mDNS packets, including hostile ones. */
#include <stdio.h>
#include <string.h>
#include "maipai_hostfind_core.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

typedef struct { uint8_t b[1500]; size_t n; int rr; } pkt_t;
static void p8(pkt_t* p, int v) { p->b[p->n++] = (uint8_t)v; }
static void p16(pkt_t* p, int v) { p8(p, v >> 8); p8(p, v); }
static void pname(pkt_t* p, const char* nm)
{
    while (*nm) {
        const char* d = strchr(nm, '.'); size_t l = d ? (size_t)(d - nm) : strlen(nm);
        p8(p, (int)l); memcpy(p->b + p->n, nm, l); p->n += l; nm += l; if (*nm == '.') nm++;
    }
    p8(p, 0);
}
static void start(pkt_t* p, int flags) { memset(p, 0, sizeof(*p)); p->n = 12; p->b[2] = (uint8_t)(flags >> 8); p->b[3] = (uint8_t)flags; }
static void rec(pkt_t* p, const char* nm, int type, const uint8_t* rd, int rdl)
{
    pname(p, nm); p16(p, type); p16(p, 0x8001); p8(p, 0); p8(p, 0); p8(p, 0); p8(p, 120); p16(p, rdl); memcpy(p->b + p->n, rd, rdl); p->n += rdl; p->rr++;
}
static void fin(pkt_t* p) { p->b[7] = (uint8_t)p->rr; }
static void ptr(pkt_t* p, const char* inst) { pkt_t t; start(&t, 0); pname(&t, inst); rec(p, MHF_SERVICE, 12, t.b + 12, (int)(t.n - 12)); }
static void srv(pkt_t* p, const char* inst, int port, const char* tgt)
{
    pkt_t t; start(&t, 0); p16(&t, 0); p16(&t, 0); p16(&t, port); pname(&t, tgt); rec(p, inst, 33, t.b + 12, (int)(t.n - 12));
}
static void txt(pkt_t* p, const char* inst, const char* kv1, const char* kv2)
{
    uint8_t d[64]; int n = 0;
    d[n++] = (uint8_t)strlen(kv1); memcpy(d + n, kv1, strlen(kv1)); n += (int)strlen(kv1);
    if (kv2) { d[n++] = (uint8_t)strlen(kv2); memcpy(d + n, kv2, strlen(kv2)); n += (int)strlen(kv2); }
    rec(p, inst, 16, d, n);
}
static void a(pkt_t* p, const char* nm, int x1, int x2, int x3, int x4) { uint8_t d[4] = {(uint8_t)x1, (uint8_t)x2, (uint8_t)x3, (uint8_t)x4}; rec(p, nm, 1, d, 4); }

int main(void)
{
    /* the query */
    uint8_t q[128];
    size_t qn = mhf_build_query(q, sizeof(q));
    CHECK(qn == 46 && q[5] == 1 && q[12] == 17 && memcmp(q + 13, "_maipai-stackchan", 17) == 0 && q[44] == 0 && q[45] == 1);
    CHECK(mhf_build_query(q, 20) == 0);
    mhf_set_t s0; memset(&s0, 0, sizeof(s0));
    mhf_feed(&s0, q, qn); /* a query is ignored */
    CHECK(s0.n == 0);

    /* one host: PTR, SRV, TXT, two A (one outside the robot's subnet) */
    pkt_t p; mhf_set_t s;
    start(&p, 0x8400);
    ptr(&p, "Studio._maipai-stackchan._tcp.local"); srv(&p, "Studio._maipai-stackchan._tcp.local", 8765, "Studio.local");
    txt(&p, "Studio._maipai-stackchan._tcp.local", "v=1", "path=/");
    a(&p, "Studio.local", 10, 0, 0, 5); a(&p, "Studio.local", 192, 168, 7, 20);
    fin(&p);
    memset(&s, 0, sizeof(s)); mhf_feed(&s, p.b, p.n);
    CHECK(mhf_complete(&s, (192u << 24) | (168u << 16) | (7u << 8) | 99u) == 1);
    CHECK(mhf_usable(&s) == 1 && s.host[0].port == 8765 && s.host[0].ip == ((192u << 24) | (168u << 16) | (7u << 8) | 20u));
    CHECK(strcmp(s.host[0].name, "studio") == 0);
    char url[MHF_URL_MAX]; CHECK(mhf_url(&s.host[0], url, sizeof(url)) && strcmp(url, "ws://192.168.7.20:8765") == 0);
    CHECK(!mhf_url(&s.host[0], url, 10));
    /* no address in the robot's subnet: the first one */
    memset(&s, 0, sizeof(s)); mhf_feed(&s, p.b, p.n);
    mhf_complete(&s, (172u << 24) | (16u << 16) | 1u); CHECK(s.host[0].ip == ((10u << 24) | 5u));

    /* answers split over two packets (PTR first, the rest later), a public and a link-local address are dropped */
    pkt_t p1, p2; mhf_set_t t; memset(&t, 0, sizeof(t));
    start(&p1, 0x8400); ptr(&p1, "Mac._maipai-stackchan._tcp.local"); fin(&p1); mhf_feed(&t, p1.b, p1.n);
    CHECK(mhf_complete(&t, 0) == 0);
    start(&p2, 0x8400); srv(&p2, "Mac._maipai-stackchan._tcp.local", 9000, "Mac.local"); txt(&p2, "Mac._maipai-stackchan._tcp.local", "path=/", "v=1");
    a(&p2, "Mac.local", 8, 8, 8, 8); a(&p2, "Mac.local", 169, 254, 1, 1); a(&p2, "Mac.local", 172, 20, 3, 4); fin(&p2); mhf_feed(&t, p2.b, p2.n);
    CHECK(mhf_complete(&t, 0) == 1 && t.host[0].ip == ((172u << 24) | (20u << 16) | (3u << 8) | 4u) && t.host[0].naddrs == 1);

    /* two hosts, and the same host repeated adds nothing */
    start(&p, 0x8400);
    ptr(&p, "One._maipai-stackchan._tcp.local"); srv(&p, "One._maipai-stackchan._tcp.local", 8765, "One.local"); txt(&p, "One._maipai-stackchan._tcp.local", "v=1", NULL); a(&p, "One.local", 10, 1, 1, 1);
    ptr(&p, "Two._maipai-stackchan._tcp.local"); srv(&p, "Two._maipai-stackchan._tcp.local", 8765, "Two.local"); txt(&p, "Two._maipai-stackchan._tcp.local", "v=1", NULL); a(&p, "Two.local", 10, 1, 1, 2);
    ptr(&p, "One._maipai-stackchan._tcp.local"); fin(&p);
    memset(&s, 0, sizeof(s)); mhf_feed(&s, p.b, p.n); mhf_complete(&s, 0);
    CHECK(mhf_usable(&s) == 2);
    CHECK(mhf_decide(0, 2) == MHF_MANY && mhf_decide(0, 1) == MHF_USE_ONE && mhf_decide(0, 0) == MHF_NONE && mhf_decide(1, 2) == MHF_KEEP_TYPED);

    /* refused: wrong version, no SRV, loopback only, another service, port 0 */
    start(&p, 0x8400); ptr(&p, "Old._maipai-stackchan._tcp.local"); srv(&p, "Old._maipai-stackchan._tcp.local", 8765, "Old.local"); txt(&p, "Old._maipai-stackchan._tcp.local", "v=2", NULL); a(&p, "Old.local", 10, 0, 0, 1); fin(&p);
    memset(&s, 0, sizeof(s)); mhf_feed(&s, p.b, p.n); mhf_complete(&s, 0); CHECK(mhf_usable(&s) == 0);
    start(&p, 0x8400); ptr(&p, "NoSrv._maipai-stackchan._tcp.local"); txt(&p, "NoSrv._maipai-stackchan._tcp.local", "v=1", NULL); a(&p, "NoSrv.local", 10, 0, 0, 1); fin(&p);
    memset(&s, 0, sizeof(s)); mhf_feed(&s, p.b, p.n); mhf_complete(&s, 0); CHECK(mhf_usable(&s) == 0);
    start(&p, 0x8400); ptr(&p, "Lo._maipai-stackchan._tcp.local"); srv(&p, "Lo._maipai-stackchan._tcp.local", 8765, "Lo.local"); txt(&p, "Lo._maipai-stackchan._tcp.local", "v=1", NULL); a(&p, "Lo.local", 127, 0, 0, 1); fin(&p);
    memset(&s, 0, sizeof(s)); mhf_feed(&s, p.b, p.n); mhf_complete(&s, 0); CHECK(mhf_usable(&s) == 0);
    start(&p, 0x8400); srv(&p, "Printer._ipp._tcp.local", 631, "Printer.local"); txt(&p, "Printer._ipp._tcp.local", "v=1", NULL); a(&p, "Printer.local", 10, 0, 0, 9); fin(&p);
    memset(&s, 0, sizeof(s)); mhf_feed(&s, p.b, p.n); CHECK(s.n == 0);
    start(&p, 0x8400); srv(&p, "Z._maipai-stackchan._tcp.local", 0, "Z.local"); txt(&p, "Z._maipai-stackchan._tcp.local", "v=1", NULL); a(&p, "Z.local", 10, 0, 0, 9); fin(&p);
    memset(&s, 0, sizeof(s)); mhf_feed(&s, p.b, p.n); mhf_complete(&s, 0); CHECK(mhf_usable(&s) == 0);

    /* hostile bytes never crash: truncations of a good packet, a compression loop, absurd counts, random noise */
    start(&p, 0x8400); ptr(&p, "Studio._maipai-stackchan._tcp.local"); srv(&p, "Studio._maipai-stackchan._tcp.local", 8765, "Studio.local");
    txt(&p, "Studio._maipai-stackchan._tcp.local", "v=1", NULL); a(&p, "Studio.local", 10, 0, 0, 5); fin(&p);
    for (size_t k = 0; k <= p.n; k++) { memset(&s, 0, sizeof(s)); mhf_feed(&s, p.b, k); mhf_complete(&s, 0); mhf_usable(&s); }
    uint8_t loop[40]; memset(loop, 0, sizeof(loop)); loop[2] = 0x84; loop[7] = 1; loop[12] = 0xC0; loop[13] = 12; /* name points at itself */
    memset(&s, 0, sizeof(s)); mhf_feed(&s, loop, 40); CHECK(s.n == 0);
    uint8_t big[64]; memset(big, 0xFF, sizeof(big)); big[2] = 0x84; memset(&s, 0, sizeof(s)); mhf_feed(&s, big, sizeof(big)); CHECK(s.n == 0);
    uint32_t x = 12345;
    for (int r = 0; r < 3000; r++) {
        uint8_t n2[200]; for (int i = 0; i < 200; i++) { x = x * 1664525u + 1013904223u; n2[i] = (uint8_t)(x >> 24); } n2[2] |= 0x80;
        memset(&s, 0, sizeof(s)); mhf_feed(&s, n2, 12 + (size_t)(x % 188)); mhf_complete(&s, 0); mhf_usable(&s);
    }
    /* more than four hosts: the extras are ignored */
    start(&p, 0x8400); char nm[64];
    for (int i = 0; i < 6; i++) { snprintf(nm, sizeof(nm), "H%d._maipai-stackchan._tcp.local", i); ptr(&p, nm); }
    fin(&p); memset(&s, 0, sizeof(s)); mhf_feed(&s, p.b, p.n); CHECK(s.n == MHF_MAX_HOSTS);

    if (fails) { printf("hostfind_core_test: %d failures\n", fails); return 1; }
    printf("hostfind_core_test: ok\n");
    return 0;
}
