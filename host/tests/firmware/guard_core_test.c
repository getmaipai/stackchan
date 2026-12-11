/* Host test of maipai_guard_core.h (patch SF293): the memory emergency rule never loops and never fires with a screen open. */
#include <stdio.h>
#include <string.h>
#include "maipai_guard_core.h"

static int fails = 0;
#define CHECK(cond, what) do { if (!(cond)) { printf("FAIL: %s\n", what); fails++; } } while (0)

int main(void)
{
    mgd_watch_t w = {0};
    mgd_hist_t h;
    memset(&h, 0, sizeof(h));

    /* A screen open: never an emergency, however low. */
    for (uint32_t t = 100; t < 120; t++) CHECK(mgd_step(&w, &h, 56, true, t) == MGD_NONE, "no emergency while a screen is open");
    CHECK(w.low_s == 0, "the count stays at zero while a screen is open");

    /* Above the floor: nothing. */
    CHECK(mgd_step(&w, &h, MGD_FLOOR_BYTES, false, 200) == MGD_NONE, "exactly at the floor is fine");

    /* Under the floor for 3 seconds in a row: restart on the third. */
    CHECK(mgd_step(&w, &h, 5000, false, 300) == MGD_NONE, "1 second low");
    CHECK(mgd_step(&w, &h, 5000, false, 301) == MGD_NONE, "2 seconds low");
    CHECK(mgd_step(&w, &h, 5000, false, 302) == MGD_RESTART, "3 seconds low restarts");

    /* A dip that recovers resets the count. */
    memset(&w, 0, sizeof(w));
    mgd_step(&w, &h, 5000, false, 400);
    mgd_step(&w, &h, 5000, false, 401);
    CHECK(mgd_step(&w, &h, 9000, false, 402) == MGD_NONE && w.low_s == 0, "recovery clears the count");
    CHECK(mgd_step(&w, &h, 5000, false, 403) == MGD_NONE, "the count starts again");

    /* Opening a screen mid-count clears it too. */
    mgd_step(&w, &h, 5000, false, 404);
    CHECK(mgd_step(&w, &h, 5000, true, 405) == MGD_NONE && w.low_s == 0, "a screen opening clears the count");

    /* Never loops: two restarts inside 30 minutes, then refuse; the window frees a slot later. */
    memset(&h, 0, sizeof(h));
    memset(&w, 0, sizeof(w));
    mgd_note_restart(&h, 1000);
    CHECK(mgd_recent(&h, 1001) == 1, "one restart on record");
    mgd_note_restart(&h, 1200);
    CHECK(mgd_recent(&h, 1201) == 2, "two restarts on record");
    for (int i = 0; i < 2; i++) mgd_step(&w, &h, 100, false, 1300 + (uint32_t)i);
    CHECK(mgd_step(&w, &h, 100, false, 1302) == MGD_REFUSE, "the third emergency inside the window is refused");
    CHECK(mgd_step(&w, &h, 100, false, 1303) == MGD_REFUSE, "and stays refused while low");
    memset(&w, 0, sizeof(w));
    for (int i = 0; i < 2; i++) mgd_step(&w, &h, 100, false, 1000 + MGD_WINDOW_S + (uint32_t)i);
    CHECK(mgd_step(&w, &h, 100, false, 1000 + MGD_WINDOW_S + 2) == MGD_RESTART, "the oldest restart left the window: one more is allowed");

    /* The history keeps only the newest entries. */
    memset(&h, 0, sizeof(h));
    mgd_note_restart(&h, 10);
    mgd_note_restart(&h, 20);
    mgd_note_restart(&h, 30);
    CHECK(h.at_s[0] == 20 && h.at_s[1] == 30, "the oldest entry is dropped");
    memset(&h, 0, sizeof(h));
    mgd_note_restart(&h, 0);
    CHECK(h.at_s[MGD_MAX_RESTARTS - 1] == 1, "a restart at second 0 is still recorded");

    /* A clock that went backwards (history from a later boot) does not count as recent. */
    memset(&h, 0, sizeof(h));
    h.at_s[0] = 5000;
    CHECK(mgd_recent(&h, 100) == 0, "an entry from the future is ignored");

    CHECK(strcmp(mgd_basename("/a/b/lv_obj_pos.c"), "lv_obj_pos.c") == 0, "basename strips folders");
    CHECK(strcmp(mgd_basename("plain.c"), "plain.c") == 0, "basename keeps a bare name");
    CHECK(strcmp(mgd_basename("C:\\x\\y.c"), "y.c") == 0, "basename handles a backslash");

    if (fails == 0) printf("all passed\n");
    return fails == 0 ? 0 : 1;
}
