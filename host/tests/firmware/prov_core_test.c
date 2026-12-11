/* Host test of the provisioning record core (patch SF139). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "maipai_prov_core.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

static void good(mpv_rec_t* r)
{
    mpv_init(r);
    r->ver = 1; r->nets = 1;
    strcpy(r->ssid[0], "HomeNet"); strcpy(r->pass[0], "correct-horse");
    strcpy(r->host, "192.0.2.10");
}

static int run(const mpv_rec_t* r, char* url, char* err)
{
    return mpv_check(r, url, 96, err, 200);
}

int main(void)
{
    mpv_rec_t r; char url[96], err[200];
    good(&r);
    CHECK(run(&r, url, err) == MPV_OK && strcmp(url, "ws://192.0.2.10:8765") == 0);
    strcpy(r.host, "home.example.com:9000"); CHECK(run(&r, url, err) == MPV_OK && strcmp(url, "ws://home.example.com:9000") == 0);
    strcpy(r.host, "ws://192.0.2.10:8765"); CHECK(run(&r, url, err) == MPV_OK && strcmp(url, "ws://192.0.2.10:8765") == 0);
    r.host[0] = 0; CHECK(run(&r, url, err) == MPV_OK && url[0] == 0);          /* the host is found by itself later */
    strcpy(r.host, "http://x"); CHECK(run(&r, url, err) == MPV_BAD && strstr(err, "not an address"));
    strcpy(r.host, "h:99999"); CHECK(run(&r, url, err) == MPV_BAD && strstr(err, "out of range"));
    strcpy(r.host, "h:0"); CHECK(run(&r, url, err) == MPV_BAD);
    strcpy(r.host, "bad host"); CHECK(run(&r, url, err) == MPV_BAD);

    good(&r); r.ver = 0; CHECK(run(&r, url, err) == MPV_NONE);
    good(&r); r.done = 1; CHECK(run(&r, url, err) == MPV_DONE);
    good(&r); r.ver = 2; CHECK(run(&r, url, err) == MPV_BAD && strstr(err, "version 2"));
    good(&r); r.nets = 0; CHECK(run(&r, url, err) == MPV_BAD && strstr(err, "at least one"));
    good(&r); r.nets = 4; CHECK(run(&r, url, err) == MPV_BAD);
    good(&r); r.ssid[0][0] = 0; CHECK(run(&r, url, err) == MPV_BAD && strstr(err, "network 1"));
    good(&r); strcpy(r.pass[0], "short"); CHECK(run(&r, url, err) == MPV_BAD && strstr(err, "8 to 63"));
    good(&r); r.pass[0][0] = 0; CHECK(run(&r, url, err) == MPV_OK);            /* an open network */
    good(&r); r.nets = 3; strcpy(r.ssid[1], "Two"); strcpy(r.ssid[2], "Three"); CHECK(run(&r, url, err) == MPV_OK);
    r.ssid[2][0] = 0; CHECK(run(&r, url, err) == MPV_BAD && strstr(err, "network 3"));
    good(&r); r.name = 7; CHECK(run(&r, url, err) == MPV_BAD && strstr(err, "seven names"));
    good(&r); r.name = 6; r.lang = 1; CHECK(run(&r, url, err) == MPV_OK);
    good(&r); r.lang = 5; CHECK(run(&r, url, err) == MPV_BAD);
    good(&r); strcpy(r.hub, "100.64.0.1"); CHECK(run(&r, url, err) == MPV_BAD && strstr(err, "not both"));
    strcpy(r.tskey, "tskey-abc"); CHECK(run(&r, url, err) == MPV_OK);
    /* Install-time fields: the pairing key, the brain route, finish. */
    good(&r); r.has_key = 1; r.mode = 0;
    CHECK(run(&r, url, err) == MPV_OK);
    r.has_key = 2; CHECK(run(&r, url, err) == MPV_BAD && strstr(err, "32 bytes"));
    r.has_key = 1; r.mode = 4; CHECK(run(&r, url, err) == MPV_BAD && strstr(err, "0 to 3"));
    r.mode = 3; r.finish = 1; CHECK(run(&r, url, err) == MPV_BAD && strstr(err, "first-run"));
    r.name = 6; r.lang = 0; CHECK(run(&r, url, err) == MPV_OK);
    r.finish = 2; CHECK(run(&r, url, err) == MPV_BAD);
    r.finish = 0; strcpy(r.token, "abc-DEF_1.2"); CHECK(run(&r, url, err) == MPV_OK);
    strcpy(r.token, "bad token"); CHECK(run(&r, url, err) == MPV_BAD && strstr(err, "token"));
    CHECK(mpv_lang("en") == 0 && mpv_lang("ES") == 1 && mpv_lang("fr") == -1 && mpv_lang("") == -1 && mpv_lang(NULL) == -1);
    /* Every message is plain ASCII, says what to do, and fits the buffer it was given. */
    good(&r); strcpy(r.host, "http://x");
    for (size_t cap = 1; cap < 60; cap++) { char e[64]; memset(e, 'Q', sizeof(e)); mpv_check(&r, url, 96, e, cap); CHECK(strlen(e) < cap); }
    /* Random records never crash. */
    srand(3);
    for (int i = 0; i < 4000; i++) {
        mpv_init(&r); r.ver = (uint8_t)(rand() % 3); r.nets = rand() % 6 - 1; r.done = (uint8_t)(rand() % 5 == 0);
        for (int n = 0; n < MPV_MAX_NETS; n++) {
            for (int k = 0; k < 32; k++) r.ssid[n][k] = (char)(rand() % 3 ? 'a' + rand() % 26 : rand() % 256);
            r.ssid[n][32] = 0;
            for (int k = 0; k < 64; k++) r.pass[n][k] = (char)('a' + rand() % 26);
            r.pass[n][rand() % 66 > 64 ? 64 : rand() % 64] = 0; r.pass[n][64] = 0;
        }
        for (int k = 0; k < MPV_HOST_MAX - 1; k++) r.host[k] = (char)(rand() % 2 ? 'a' + rand() % 26 : ":./0123456789-_"[rand() % 15]);
        r.host[rand() % MPV_HOST_MAX] = 0; r.host[MPV_HOST_MAX - 1] = 0;
        r.name = rand() % 10 - 2; r.lang = rand() % 5 - 2;
        mpv_check(&r, url, sizeof(url), err, sizeof(err));
    }
    if (fails) { printf("%d failed\n", fails); return 1; }
    printf("prov core: ok\n");
    return 0;
}
