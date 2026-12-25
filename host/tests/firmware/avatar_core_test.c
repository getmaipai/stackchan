/* Host test for the camera frames core (patch SF44). cc -std=gnu99 -Wall -Wextra -Werror -I<dir with the header>. */
#include <stdio.h>
#include <string.h>
#include "maipai_avatar_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

int main(void)
{
    char out[160];
    /* the address: same host, the avatar port and path */
    CHECK(mav_url("ws://192.0.2.7:8765/xiaozhi/v1/", out, sizeof(out)) && !strcmp(out, "ws://192.0.2.7:8766/stackChan/ws?deviceType=StackChan"));
    CHECK(mav_url("ws://home.example.com/xiaozhi/v1/", out, sizeof(out)) && !strcmp(out, "ws://home.example.com:8766/stackChan/ws?deviceType=StackChan"));
    CHECK(mav_url("ws://[2001:db8::7]:8765/x", out, sizeof(out)) && !strcmp(out, "ws://[2001:db8::7]:8766/stackChan/ws?deviceType=StackChan"));
    CHECK(mav_url("ws://192.0.2.7", out, sizeof(out)) && !strcmp(out, "ws://192.0.2.7:8766/stackChan/ws?deviceType=StackChan"));
    /* refused: no scheme, a TLS address, no host, a user part, a space, null, a buffer that is too small */
    CHECK(!mav_url("192.0.2.7:8765", out, sizeof(out)) && out[0] == 0);
    CHECK(!mav_url("wss://192.0.2.7:18775/x", out, sizeof(out)) && out[0] == 0);
    CHECK(!mav_url("ws:///x", out, sizeof(out)));
    CHECK(!mav_url("ws://user@192.0.2.7:8765/x", out, sizeof(out)));
    CHECK(!mav_url("ws://192.0.2.7 :8765/x", out, sizeof(out)));
    CHECK(!mav_url("ws://[2001:db8::7/x", out, sizeof(out)));
    CHECK(!mav_url(NULL, out, sizeof(out)) && !mav_url("ws://a/x", NULL, 10) && !mav_url("ws://a/x", out, 0));
    CHECK(!mav_url("ws://192.0.2.7:8765/x", out, 20));
    /* patch AV01: the port the host enrolled is the one to call; no usable port means the standard one */
    CHECK(mav_port("http://192.0.2.7:62924") == 62924 && mav_port("ws://home.example.com:62924/stackChan/ws") == 62924);
    CHECK(mav_port("http://[2001:db8::7]:62924/") == 62924 && mav_port("http://192.0.2.7:1") == 1);
    CHECK(mav_port(NULL) == 0 && mav_port("") == 0 && mav_port("http://192.0.2.7") == 0 && mav_port("https://192.0.2.7:62924") == 0);
    CHECK(mav_port("http://192.0.2.7:0") == 0 && mav_port("http://192.0.2.7:65536") == 0 && mav_port("http://192.0.2.7:629245") == 0);
    CHECK(mav_port("http://192.0.2.7:62x") == 0 && mav_port("http://192.0.2.7:") == 0 && mav_port("http://[2001:db8::7") == 0);
    CHECK(mav_url_at("ws://192.0.2.7:62923/xiaozhi/v1/", 62924, out, sizeof(out)) && !strcmp(out, "ws://192.0.2.7:62924/stackChan/ws?deviceType=StackChan"));
    CHECK(mav_url_at("ws://192.0.2.7:8765/xiaozhi/v1/", 0, out, sizeof(out)) && !strcmp(out, "ws://192.0.2.7:8766/stackChan/ws?deviceType=StackChan"));
    CHECK(mav_url_at("ws://192.0.2.7:8765/x", 70000, out, sizeof(out)) && !strcmp(out, "ws://192.0.2.7:8766/stackChan/ws?deviceType=StackChan"));
    CHECK(!mav_url_at("ws://192.0.2.7:8765/x", 62924, out, 20) && out[0] == 0);
    /* the gate: each privacy rule on its own stops the stream, in a fixed order; memory has hysteresis */
    CHECK(mav_gate(0, 0, 0, 0, 0, 30000, 0, 0) == MAV_OK);
    CHECK(mav_gate(1, 0, 0, 0, 0, 30000, 0, 0) == MAV_VISION_OFF);
    CHECK(mav_gate(0, 1, 0, 0, 0, 30000, 0, 0) == MAV_MUTED);
    CHECK(mav_gate(0, 0, 1, 0, 0, 30000, 0, 0) == MAV_LOCKED);
    CHECK(mav_gate(0, 0, 0, 1, 0, 30000, 0, 0) == MAV_QUIET);
    CHECK(mav_gate(0, 0, 0, 0, 1, 30000, 0, 0) == MAV_ASLEEP);
    CHECK(mav_gate(1, 1, 1, 1, 1, 30000, 1, 1) == MAV_VISION_OFF);
    CHECK(mav_gate(0, 0, 0, 0, 0, 19999, 0, 0) == MAV_MEMORY);   /* not started: needs 20,000 */
    CHECK(mav_gate(0, 0, 0, 0, 0, 19999, 1, 0) == MAV_OK);       /* running: stops only under 16,000 */
    CHECK(mav_gate(0, 0, 0, 0, 0, 15999, 1, 0) == MAV_MEMORY);
    CHECK(mav_gate(0, 0, 0, 0, 0, 30000, 1, 1) == MAV_BUSY);
    /* every privacy rule beats memory and a busy camera: no frame is ever taken under a rule */
    for (int mask = 1; mask < 32; mask++) {
        CHECK(mav_gate(mask & 1, (mask >> 1) & 1, (mask >> 2) & 1, (mask >> 3) & 1, (mask >> 4) & 1, 0, 0, 1) != MAV_OK);
        CHECK(mav_gate(mask & 1, (mask >> 1) & 1, (mask >> 2) & 1, (mask >> 3) & 1, (mask >> 4) & 1, 30000, 1, 0) != MAV_OK);
    }
    /* the counters */
    mav_t m;
    memset(&m, 0, sizeof(m));
    CHECK(mav_age_ms(&m, 100) == -1);
    mav_note(&m, MAV_OK, 5);
    mav_note(&m, MAV_MUTED, 6);
    mav_note(&m, MAV_MUTED, 7);
    mav_note(&m, MAV_ASLEEP, 7);
    mav_note(&m, 99, 8);
    mav_note(&m, -1, 8);
    CHECK(m.sent == 1 && m.skipped[MAV_MUTED] == 2 && m.skipped[MAV_ASLEEP] == 1 && m.last_sent_ms == 5);
    CHECK(mav_age_ms(&m, 350) == 345);
    /* the retry wait: 5 s, doubling, never over 60 s */
    CHECK(mav_retry_ms(0) == 5000 && mav_retry_ms(1) == 10000 && mav_retry_ms(2) == 20000 && mav_retry_ms(3) == 40000);
    CHECK(mav_retry_ms(4) == 60000 && mav_retry_ms(50) == 60000 && mav_retry_ms(0xFFFFFFFFu) == 60000);
    /* the packet header: type, then the length in four bytes big endian (what the host's decode_frame reads) */
    uint8_t h[5];
    mav_header(MAV_TYPE_JPEG, 0x00012345u, h);
    CHECK(h[0] == 0x02 && h[1] == 0x00 && h[2] == 0x01 && h[3] == 0x23 && h[4] == 0x45);
    mav_header(0x05, 0, h);
    CHECK(h[0] == 0x05 && h[1] == 0 && h[2] == 0 && h[3] == 0 && h[4] == 0);
    /* why codes: one name per early return, all different, so a status read names the gate */
    CHECK(!strcmp(mav_why_name(MAV_WHY_NOT_STARTED), "not_started") && !strcmp(mav_why_name(MAV_WHY_NO_ADDRESS), "no_address"));
    CHECK(!strcmp(mav_why_name(MAV_WHY_NO_TOKEN), "no_token") && !strcmp(mav_why_name(MAV_WHY_TASK_FAILED), "task_failed"));
    CHECK(!strcmp(mav_why_name(MAV_WHY_ENCRYPTED_LINK), "encrypted_link") && !strcmp(mav_why_name(MAV_WHY_CONNECTED), "connected"));
    CHECK(!strcmp(mav_why_name(-1), "unknown") && !strcmp(mav_why_name(MAV_WHY_COUNT), "unknown"));
    for (int a2 = 0; a2 < MAV_WHY_COUNT; a2++)
        for (int b2 = a2 + 1; b2 < MAV_WHY_COUNT; b2++) CHECK(strcmp(mav_why_name(a2), mav_why_name(b2)) != 0);
    /* the start rule (field report, build 12531): the service is created once, and only when the voice app is ready; before that it stays not_started */
    CHECK(mav_start_due(0, 1) == 1 && mav_start_due(0, 0) == 0 && mav_start_due(1, 1) == 0 && mav_start_due(1, 0) == 0);
    /* what stops the socket, in order */
    CHECK(mav_endpoint_why(0, 0, 0, 0, 0) == MAV_WHY_NO_ADDRESS && mav_endpoint_why(1, 0, 0, 1, 30000) == MAV_WHY_NO_TOKEN);
    CHECK(mav_endpoint_why(1, 1, 1, 1, 30000) == MAV_WHY_ENCRYPTED_LINK && mav_endpoint_why(1, 1, 0, 0, 30000) == MAV_WHY_ADDRESS_NOT_PLAIN);
    CHECK(mav_endpoint_why(1, 1, 0, 1, 19999) == MAV_WHY_MEMORY && mav_endpoint_why(1, 1, 0, 1, 20000) == MAV_WHY_CONNECTED);
    if (failures) return 1;
    printf("avatar core ok\n");
    return 0;
}
