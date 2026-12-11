#include <stdio.h>
#include <string.h>
#include "maipai_capture_core.h"

static int failures;
#define CHECK(cond) do { if (!(cond)) { printf("FAIL line %d: %s\n", __LINE__, #cond); failures++; } } while (0)

int main(void)
{
    int i;
    CHECK(mcap_pieces() == 134);
    CHECK(mcap_pieces() * MCAP_PIECE >= MCAP_BYTES);
    CHECK(mcap_piece_len(133) == MCAP_BYTES - 133 * MCAP_PIECE);
    CHECK(mcap_piece_len(133) == 384);
    CHECK(!mcap_ok_index(134));
    CHECK(!mcap_ok_index(-1));
    CHECK(MCAP_E_BLINK == 4 && MCAP_E_COUNT == 5);
    CHECK(strlen(MCAP_ERR_EN[MCAP_E_BLINK]) > 0);
    CHECK(strlen(MCAP_ERR_ES[MCAP_E_BLINK]) > 0);
    CHECK(strstr(MCAP_ERR_EN[MCAP_E_BLINK], "showing %s, blink reason %s") != NULL);
    CHECK(strstr(MCAP_ERR_EN[MCAP_E_BLINK], "wait for a face that can blink") != NULL);
    CHECK(strstr(MCAP_ERR_ES[MCAP_E_BLINK], "motivo del parpadeo: %s") != NULL);
    for (i = 0; i < MCAP_E_COUNT; ++i) {
        CHECK(MCAP_ERR_EN[i] != NULL && strlen(MCAP_ERR_EN[i]) > 0);
        CHECK(MCAP_ERR_ES[i] != NULL && strlen(MCAP_ERR_ES[i]) > 0);
    }
    if (failures) return 1;
    puts("capture core: all passed");
    return 0;
}
