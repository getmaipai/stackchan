/* Host test of the setup state core (patch SF141). */
#include <stdio.h>
#include <string.h>
#include "maipai_setupstate_core.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

int main(void)
{
    char b[80];
    CHECK(strcmp(mss_name(MSS_HOTSPOT_READY), "adopted_needs_wifi") == 0 && strcmp(mss_name(MSS_UNADOPTED_NO_USB), "unadopted_no_usb") == 0 && strcmp(mss_name(MSS_UNADOPTED_USB), "unadopted_usb_connected") == 0 && strcmp(mss_name(MSS_ADOPTED_ONLINE), "adopted_online") == 0 && strcmp(mss_name(MSS_PAIRED), "paired") == 0);
    CHECK(strcmp(mss_name(99), "none") == 0 && strcmp(mss_name(-1), "none") == 0);
    CHECK(mss_reason_from_wifi(202) == MSS_R_WRONG_PASSWORD && mss_reason_from_wifi(15) == MSS_R_WRONG_PASSWORD);
    CHECK(mss_reason_from_wifi(201) == MSS_R_NETWORK_NOT_FOUND && mss_reason_from_wifi(8) == MSS_R_OTHER && mss_reason_from_wifi(0) == MSS_R_OTHER);
    CHECK(strcmp(mss_reason_name(MSS_R_WRONG_PASSWORD), "wrong_password") == 0 && strcmp(mss_reason_name(7), "other") == 0);
    mss_line(MSS_HOTSPOT_READY, 0, NULL, 0, b, sizeof(b)); CHECK(strcmp(b, "Waiting for setup") == 0);
    mss_line(MSS_UNADOPTED_NO_USB, 0, NULL, 0, b, sizeof(b)); CHECK(strcmp(b, "Plug me into your computer") == 0);
    mss_line(MSS_UNADOPTED_USB, 0, NULL, 0, b, sizeof(b)); CHECK(strcmp(b, "Connected to your computer") == 0);
    mss_line(MSS_JOINING_WIFI, 0, "HomeNet", 0, b, sizeof(b)); CHECK(strcmp(b, "Joining HomeNet...") == 0);
    mss_line(MSS_WIFI_FAILED, MSS_R_WRONG_PASSWORD, NULL, 0, b, sizeof(b)); CHECK(strstr(b, "Wrong password") && strstr(b, "Try again"));
    mss_line(MSS_WIFI_FAILED, MSS_R_NETWORK_NOT_FOUND, NULL, 1, b, sizeof(b)); CHECK(strstr(b, "Red no encontrada"));
    mss_line(MSS_HOST_FOUND, 0, "office-pc", 0, b, sizeof(b)); CHECK(strcmp(b, "Found office-pc") == 0);
    /* Every state has a line in both languages, plain ASCII, and a failure or a miss says what to do. */
    for (int l = 0; l < 2; l++) for (int s = MSS_HOTSPOT_READY; s < MSS_COUNT; s++) {
        size_t n = mss_line(s, MSS_R_OTHER, "x", l, b, sizeof(b));
        CHECK(n > 0 && n == strlen(b));
        for (const char* p = b; *p; p++) CHECK((unsigned char)*p >= 0x20 && (unsigned char)*p < 0x7F);
    }
    mss_line(MSS_WIFI_FAILED, MSS_R_OTHER, NULL, 0, b, sizeof(b)); CHECK(strstr(b, "Try again"));
    mss_line(MSS_HOST_MISSING, 0, NULL, 0, b, sizeof(b)); CHECK(strstr(b, "Type its address"));
    /* A long name is cut, a tiny buffer is never overrun. */
    char longn[100]; memset(longn, 'n', 99); longn[99] = 0;
    mss_line(MSS_JOINING_WIFI, 0, longn, 0, b, sizeof(b)); CHECK(strlen(b) < 40);
    for (size_t cap = 1; cap < 12; cap++) { char t[16]; memset(t, 'Q', sizeof(t)); mss_line(MSS_HOST_MISSING, 0, NULL, 0, t, cap); CHECK(strlen(t) < cap); CHECK(t[cap] == 'Q' || cap >= 15); }
    CHECK(strcmp(mss_name(MSS_ADOPT_APPROVE), "adopting_waiting_approval") == 0);
    mss_line(MSS_ADOPT_APPROVE, 0, NULL, 0, b, sizeof(b)); CHECK(strcmp(b, "Waiting for your computer to approve") == 0);
    CHECK(mss_line(MSS_NONE, 0, NULL, 0, b, sizeof(b)) == 0 && b[0] == 0);
    CHECK(mss_line(MSS_PAIRED, 0, NULL, 0, NULL, 10) == 0);
    if (fails) { printf("%d failed\n", fails); return 1; }
    printf("setupstate core: ok\n");
    return 0;
}
