/* Host test of the Paddle Ball how-to rule (patch UX39): shown only before the first point, until a finger has moved the paddle or 10 s have passed.
 * Placement: host (pure C). Built against maipai_paddleball_core.h with the UX39 hunk applied. */
#include <stdio.h>
#include <string.h>
#include "maipai_paddleball_core.h"

#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); return 1; } } while (0)

int main(void)
{
    pg_t g;
    pg_init(&g, 5);
    CHECK(pg_hint_visible(&g));                  /* a new game says how at once */
    for (int i = 0; i < PG_HINT_TICKS - 1; i++) pg_step(&g);
    CHECK(pg_hint_visible(&g));
    pg_step(&g);
    CHECK(!pg_hint_visible(&g));                 /* 10 s with no finger: the line goes by itself */

    pg_init(&g, 5);
    pg_drag(&g, 100);
    CHECK(g.moved == 1 && !pg_hint_visible(&g)); /* the first drag removes it */
    pg_init(&g, 5);
    CHECK(g.moved == 0);                         /* a new game starts with the line back */

    pg_init(&g, 5);
    g.sp = 1;
    CHECK(pg_hint_visible(&g));                  /* a point scored on its own does not take it away */
    pg_init(&g, 5);
    g.phase = PG_END;
    CHECK(!pg_hint_visible(&g));

    CHECK(strstr(pg_hint_text(0), "Drag") != NULL && strstr(pg_hint_text(0), "paddle") != NULL);
    CHECK(strstr(pg_hint_text(1), "Arrastra") != NULL && strstr(pg_hint_text(1), "paleta") != NULL);
    CHECK(strlen(pg_hint_text(0)) < 60 && strlen(pg_hint_text(1)) < 60);   /* two lines of the 240 px label at most */
    for (int es = 0; es < 2; es++)
        for (const char* c = pg_hint_text(es); *c; c++) CHECK((unsigned char)*c < 0x80);   /* plain characters: the font has no accents */
    printf("all passed\n");
    return 0;
}
