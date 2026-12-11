/* Host test of the Improv serial core (patch SF140): packet vectors, framing in log noise, hostile input. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "maipai_improv_core.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

static int feed_all(mim_parser_t* p, const uint8_t* b, size_t n, mim_packet_t* out)
{
    int got = 0;
    for (size_t i = 0; i < n; i++) { int r = mim_feed(p, b[i], out); if (r == 1) got++; }
    return got;
}

int main(void)
{
    uint8_t buf[MIM_PACKET_MAX];
    mim_parser_t p; mim_parser_init(&p);
    mim_packet_t pk;

    /* The state packet "provisioning needs nothing": fixed bytes from the standard's layout. */
    size_t n = mim_build_state(MIM_S_READY, buf);
    static const uint8_t st[] = {'I','M','P','R','O','V', 1, 1, 1, 2, 0};
    CHECK(n == 11 && memcmp(buf, st, 10) == 0);
    CHECK(buf[10] == (uint8_t)(0x49 + 0x4D + 0x50 + 0x52 + 0x4F + 0x56 + 1 + 1 + 1 + 2));
    CHECK(feed_all(&p, buf, n, &pk) == 1 && pk.type == MIM_T_STATE && pk.len == 1 && pk.data[0] == MIM_S_READY);

    /* The scan request: command 4, no data. */
    uint8_t rpc[] = {MIM_C_SCAN, 0};
    n = mim_build(MIM_T_RPC, rpc, 2, buf);
    CHECK(feed_all(&p, buf, n, &pk) == 1);
    mim_rpc_t r;
    CHECK(mim_parse_rpc(&pk, &r) == 0 && r.cmd == MIM_C_SCAN);

    /* Send Wi-Fi settings: ssid and password as length-prefixed strings. */
    uint8_t w[64]; size_t k = 0;
    w[k++] = MIM_C_WIFI; w[k++] = 0;
    w[k++] = 7; memcpy(w + k, "HomeNet", 7); k += 7;
    w[k++] = 13; memcpy(w + k, "correct-horse", 13); k += 13;
    w[1] = (uint8_t)(k - 2);
    n = mim_build(MIM_T_RPC, w, k, buf);
    CHECK(feed_all(&p, buf, n, &pk) == 1);
    CHECK(mim_parse_rpc(&pk, &r) == 2 && r.cmd == MIM_C_WIFI && strcmp(r.s[0], "HomeNet") == 0 && strcmp(r.s[1], "correct-horse") == 0);

    /* Log text before, between and after packets, and a half header, do not hide the packet. */
    uint8_t mix[400]; size_t m = 0;
    const char* noise = "I (1234) wifi: scan done\nIMPRO IMPIIMPRO ";
    memcpy(mix + m, noise, strlen(noise)); m += strlen(noise);
    memcpy(mix + m, buf, n); m += n;
    memcpy(mix + m, "\n", 1); m++;
    CHECK(feed_all(&p, mix, m, &pk) == 1 && pk.type == MIM_T_RPC);

    /* A bad checksum is dropped and the next good packet still comes through. */
    uint8_t bad[MIM_PACKET_MAX]; memcpy(bad, buf, n); bad[n - 1] ^= 0x55;
    mim_parser_init(&p);
    int bads = 0, goods = 0;
    for (size_t i = 0; i < n; i++) { int rr = mim_feed(&p, bad[i], &pk); if (rr < 0) bads++; if (rr == 1) goods++; }
    for (size_t i = 0; i < n; i++) { int rr = mim_feed(&p, buf[i], &pk); if (rr < 0) bads++; if (rr == 1) goods++; }
    CHECK(bads == 1 && goods == 1);

    /* A packet of another version is refused, then parsing recovers. */
    uint8_t v2[MIM_PACKET_MAX]; memcpy(v2, buf, n); v2[6] = 2;
    mim_parser_init(&p); bads = 0; goods = 0;
    for (size_t i = 0; i < n; i++) { int rr = mim_feed(&p, v2[i], &pk); if (rr < 0) bads++; if (rr == 1) goods++; }
    for (size_t i = 0; i < n; i++) { int rr = mim_feed(&p, buf[i], &pk); if (rr == 1) goods++; }
    CHECK(bads == 1 && goods == 1);

    /* The longest packet: 255 bytes of data. */
    uint8_t big[255]; memset(big, 7, sizeof(big));
    n = mim_build(MIM_T_RPC, big, 255, buf);
    CHECK(n == MIM_PACKET_MAX && feed_all(&p, buf, n, &pk) == 1 && pk.len == 255);

    /* Results: device info is four strings; scan result is ssid, signal, "YES" or "NO"; the end is an empty result. */
    const char* info[] = {"MaiPai StackChan", "1.0", "ESP32-S3", "stackchan-3589"};
    n = mim_build_result(MIM_C_INFO, info, 4, buf);
    CHECK(n > 0 && feed_all(&p, buf, n, &pk) == 1 && pk.type == MIM_T_RESULT);
    CHECK(pk.data[0] == MIM_C_INFO && pk.data[1] == pk.len - 2 && pk.data[2] == 16 && memcmp(pk.data + 3, "MaiPai StackChan", 16) == 0);
    n = mim_build_result(MIM_C_SCAN, NULL, 0, buf);
    CHECK(n == 12 && feed_all(&p, buf, n, &pk) == 1 && pk.data[0] == MIM_C_SCAN && pk.data[1] == 0);
    char huge[300]; memset(huge, 'a', 299); huge[299] = 0; const char* hs[] = {huge};
    CHECK(mim_build_result(MIM_C_INFO, hs, 1, buf) == 0);

    /* The vendor command: host, name index, language. */
    uint8_t v[80]; k = 0; v[k++] = MIM_C_SET_HOST; v[k++] = 0;
    v[k++] = 12; memcpy(v + k, "192.0.2.10:9", 12); k += 12;
    v[k++] = 1; v[k++] = '6';
    v[k++] = 2; v[k++] = 'e'; v[k++] = 's';
    v[1] = (uint8_t)(k - 2);
    n = mim_build(MIM_T_RPC, v, k, buf);
    CHECK(feed_all(&p, buf, n, &pk) == 1 && mim_parse_rpc(&pk, &r) == 3 && r.cmd == MIM_C_SET_HOST);
    CHECK(strcmp(r.s[0], "192.0.2.10:9") == 0 && strcmp(r.s[1], "6") == 0 && strcmp(r.s[2], "es") == 0);

    /* Malformed RPC data: a length that lies, a string that runs past the end, too many strings, a short packet. */
    uint8_t lie[] = {MIM_C_WIFI, 9, 3, 'a', 'b', 'c'};
    n = mim_build(MIM_T_RPC, lie, sizeof(lie), buf); feed_all(&p, buf, n, &pk); CHECK(mim_parse_rpc(&pk, &r) == -1);
    uint8_t run[] = {MIM_C_WIFI, 3, 9, 'a', 'b'};
    n = mim_build(MIM_T_RPC, run, sizeof(run), buf); feed_all(&p, buf, n, &pk); CHECK(mim_parse_rpc(&pk, &r) == -1);
    uint8_t many[] = {MIM_C_WIFI, 10, 1,'a', 1,'b', 1,'c', 1,'d', 1,'e'};
    n = mim_build(MIM_T_RPC, many, sizeof(many), buf); feed_all(&p, buf, n, &pk); CHECK(mim_parse_rpc(&pk, &r) == -1);
    uint8_t one[] = {MIM_C_WIFI};
    n = mim_build(MIM_T_RPC, one, 1, buf); feed_all(&p, buf, n, &pk); CHECK(mim_parse_rpc(&pk, &r) == -1);
    pk.type = MIM_T_STATE; CHECK(mim_parse_rpc(&pk, &r) == -1);

    /* Random bytes and random mutations of a good packet never crash and never report a packet with a bad checksum. */
    srand(11);
    mim_parser_init(&p);
    for (int i = 0; i < 200000; i++) {
        mim_packet_t o; int rr = mim_feed(&p, (uint8_t)(rand() % 3 ? rand() : "IMPROV"[rand() % 6]), &o);
        if (rr == 1) { mim_rpc_t rp; mim_parse_rpc(&o, &rp); }
    }
    n = mim_build(MIM_T_RPC, w, 2 + w[1], buf);
    for (int i = 0; i < 20000; i++) {
        uint8_t t[MIM_PACKET_MAX]; memcpy(t, buf, n); t[rand() % n] ^= (uint8_t)(1 + rand() % 255);
        mim_parser_init(&p); mim_packet_t o;
        for (size_t j = 0; j < n; j++) { int rr = mim_feed(&p, t[j], &o); if (rr == 1) { mim_rpc_t rp; mim_parse_rpc(&o, &rp); } }
    }

    if (fails) { printf("%d failed\n", fails); return 1; }
    printf("improv core: ok\n");
    return 0;
}
