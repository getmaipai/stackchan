/* Host test of the robot-side Wi-Fi scan list (patch SF158) with canned scan results, including hostile ones. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "maipai_wifiscan_core.h"
#include "maipai_improv_core.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

static mws_net_t net(const char* ssid, int rssi, int ch, int auth)
{
    mws_net_t n; memset(&n, 0, sizeof(n));
    strncpy(n.ssid, ssid, 32); n.rssi = (int8_t)rssi; n.channel = (uint8_t)ch; n.auth = (uint8_t)auth;
    return n;
}

int main(void)
{
    mws_net_t out[MWS_MAX];
    /* A normal result: strongest first, hidden and 5 GHz dropped, a duplicate name keeps its strongest entry. */
    mws_net_t raw[] = {
        net("Cafe", -70, 6, 3), net("HomeNet", -45, 1, 4), net("", -30, 11, 3), net("Mesh", -60, 36, 3),
        net("HomeNet", -52, 11, 4), net("Open", -80, 13, 0), net("Guest", -66, 6, 9),
    };
    int n = mws_build(raw, (int)(sizeof(raw) / sizeof(raw[0])), out);
    CHECK(n == 4);                                              /* Cafe, HomeNet, Open, Guest */
    CHECK(strcmp(out[0].ssid, "HomeNet") == 0 && out[0].rssi == -45 && out[0].channel == 1);
    CHECK(strcmp(out[1].ssid, "Guest") == 0 || strcmp(out[1].ssid, "Cafe") == 0);
    for (int i = 1; i < n; i++) CHECK(out[i - 1].rssi >= out[i].rssi);
    for (int i = 0; i < n; i++) CHECK(out[i].ssid[0] != 0 && out[i].channel >= 1 && out[i].channel <= 14);
    CHECK(mws_build(raw, 0, out) == 0);
    /* More than 20 networks: the 20 strongest are kept, in order. */
    mws_net_t many[60];
    for (int i = 0; i < 60; i++) { char nm[16]; snprintf(nm, sizeof(nm), "net%02d", i); many[i] = net(nm, -90 + i, 1 + i % 13, 3); }
    n = mws_build(many, 60, out);
    CHECK(n == MWS_MAX && out[0].rssi == -31 && out[MWS_MAX - 1].rssi == -50);
    for (int i = 1; i < n; i++) CHECK(out[i - 1].rssi > out[i].rssi);
    /* All hidden or all 5 GHz: an empty list, not an error. */
    mws_net_t hid[3] = {net("", -40, 1, 3), net("", -50, 6, 3), net("x", -50, 149, 3)};
    CHECK(mws_build(hid, 3, out) == 0);
    /* The auth words. */
    CHECK(strcmp(mws_auth_name(0), "open") == 0 && strcmp(mws_auth_name(3), "wpa2") == 0 && strcmp(mws_auth_name(6), "wpa3") == 0);
    CHECK(strcmp(mws_auth_name(7), "wpa2_wpa3") == 0 && strcmp(mws_auth_name(5), "enterprise") == 0 && strcmp(mws_auth_name(99), "other") == 0);
    CHECK(mws_secure(0) == 0 && mws_secure(9) == 0 && mws_secure(3) == 1 && mws_secure(1) == 1);
    /* Random hostile records never overrun or break the order. */
    srand(5);
    for (int round = 0; round < 3000; round++) {
        mws_net_t rr[70]; int m = rand() % 70;
        for (int i = 0; i < m; i++) {
            memset(&rr[i], 0, sizeof(rr[i]));
            int l = rand() % 33; for (int k = 0; k < l; k++) rr[i].ssid[k] = (char)(rand() % 4 ? 'a' + rand() % 3 : 1 + rand() % 120);
            rr[i].rssi = (int8_t)(rand() % 256); rr[i].channel = (uint8_t)(rand() % 20); rr[i].auth = (uint8_t)(rand() % 14);
        }
        int k = mws_build(rr, m, out);
        CHECK(k >= 0 && k <= MWS_MAX);
        for (int i = 1; i < k; i++) CHECK(out[i - 1].rssi >= out[i].rssi);
        for (int i = 0; i < k; i++) for (int j = i + 1; j < k; j++) CHECK(strcmp(out[i].ssid, out[j].ssid) != 0);
    }
    /* The vendor scan request and a result carrying ssid, rssi, auth and channel fit one Improv packet each. */
    uint8_t buf[MIM_PACKET_MAX];
    mim_parser_t p; mim_parser_init(&p); mim_packet_t pk;
    uint8_t rpc[] = {MIM_C_SCAN_EX, 0};
    size_t len = mim_build(MIM_T_RPC, rpc, 2, buf);
    int got = 0; mim_rpc_t r;
    for (size_t i = 0; i < len; i++) if (mim_feed(&p, buf[i], &pk) == 1) got = 1;
    CHECK(got == 1 && mim_parse_rpc(&pk, &r) == 0 && r.cmd == 0xF1);
    const char* strs[] = {"HomeNet", "-45", mws_auth_name(4), "1"};
    len = mim_build_result(MIM_C_SCAN_EX, strs, 4, buf);
    CHECK(len > 0 && len < MIM_PACKET_MAX);
    mim_parser_init(&p); got = 0;
    for (size_t i = 0; i < len; i++) if (mim_feed(&p, buf[i], &pk) == 1) got = 1;
    CHECK(got == 1 && pk.type == MIM_T_RESULT && pk.data[0] == 0xF1);
    char longname[40]; memset(longname, 'n', 32); longname[32] = 0;
    const char* big[] = {longname, "-100", "enterprise", "14"};
    CHECK(mim_build_result(MIM_C_SCAN_EX, big, 4, buf) > 0);
    if (fails) { printf("%d failed\n", fails); return 1; }
    printf("wifiscan core: ok\n");
    return 0;
}
