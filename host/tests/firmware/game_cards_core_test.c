/* Host test for the Games wall cards (patch UX32, maipai_game_cards_core.h). Usage: game_cards_core_test ID...  Every id on the command line is a game the unit registers; each must have a card
 * (the seven data packs included), so a blank card cannot ship. Plus the card table's own rules: shape budget, shapes inside the picture box, six roles, dark tile background, distinct colors. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "maipai_game_cards_core.h"

static int failures;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); failures++; } } while (0)

static int luma(uint32_t c) { return (int)((((c >> 16) & 255u) * 54u + ((c >> 8) & 255u) * 183u + (c & 255u) * 19u) / 256u); }
static int inside(int v, int lo, int hi) { return v >= lo && v <= hi; }

static void test_every_registered_game_has_a_picture(int argc, char** argv)
{
    CHECK(argc > 1);
    for (int i = 1; i < argc; i++) {
        const int ok = mgc_card(argv[i]) != NULL;
        if (!ok) printf("NO CARD for the registered game '%s': add it to MGC_CARDS\n", argv[i]);
        CHECK(ok);
    }
    CHECK(mgc_card("some-installed-pack") == NULL && mgc_pack_card() != NULL && mgc_card(NULL) == NULL);
    CHECK(strcmp(mgc_pack_card()->id, "pack") == 0 && mgc_pack_card()->n >= 3);
}

static void test_the_table_obeys_the_budget(void)
{
    for (unsigned i = 0; i < MGC_COUNT; i++) {
        const mgc_card_t* c = &MGC_CARDS[i];
        CHECK(c->id != NULL && strlen(c->id) <= 11);
        CHECK(c->n >= 3 && c->n <= MGC_MAX_SHAPES);
        CHECK(luma(c->accent) * (26 + 16) / 100 < 90 && c->accent != 0u);   /* the tile background stays dark for light words (the wall's own rule) */
        CHECK(c->family <= MGC_TILT);
        if (c->family == MGC_TILT) CHECK((c->accent & 255u) > ((c->accent >> 16) & 255u) && (c->accent & 255u) > ((c->accent >> 8) & 255u));   /* the tilt family is blue */
        for (unsigned j = i + 1; j < MGC_COUNT; j++) {
            CHECK(strcmp(c->id, MGC_CARDS[j].id) != 0);
            if (strcmp(MGC_CARDS[j].id, "pack") != 0) CHECK(c->accent != MGC_CARDS[j].accent);   /* a child tells the games apart by color too */
        }
        for (int k = 0; k < c->n; k++) {
            const mgc_shape_t* s = &c->s[k];
            CHECK(s->role < MGC_ROLES && s->kind <= MGC_LINE);
            if (s->kind == MGC_RECT) {
                CHECK(s->p[2] > 0 && s->p[3] > 0 && inside(s->p[0], 0, MGC_BOX_W) && inside(s->p[1], 0, MGC_BOX_H) && s->p[0] + s->p[2] <= MGC_BOX_W && s->p[1] + s->p[3] <= MGC_BOX_H);
            } else if (s->kind == MGC_DISC || s->kind == MGC_RING) {
                CHECK(s->p[2] > 0 && s->p[0] >= 0 && s->p[1] >= 0 && s->p[0] + s->p[2] <= MGC_BOX_W && s->p[1] + s->p[2] <= MGC_BOX_H);
                if (s->kind == MGC_RING) CHECK(s->p[3] > 0 && s->p[3] * 2 < s->p[2]);
            } else {
                const int w = s->p[4];
                CHECK(w > 0 && w <= 6);
                CHECK(inside(s->p[0], 0, MGC_BOX_W) && inside(s->p[2], 0, MGC_BOX_W) && inside(s->p[1], 0, MGC_BOX_H) && inside(s->p[3], 0, MGC_BOX_H));
                CHECK(s->p[0] - w / 2 >= -1 && s->p[2] + w / 2 <= MGC_BOX_W + 1);   /* a thick vertical or horizontal line may touch the border but not leave it */
            }
        }
        int slanted = 0;
        for (int k = 0; k < c->n; k++) slanted += c->s[k].kind == MGC_LINE && c->s[k].p[0] != c->s[k].p[2] && c->s[k].p[1] != c->s[k].p[3];
        CHECK(slanted <= 4);   /* the screen keeps 64 point slots for the lines of four tiles */
    }
}

static void test_the_accent_fallthrough(void)
{
    CHECK(mgc_accent("maze") == 0x3A5FC0 && mgc_accent("fourrow") == 0x3A6FE0 && mgc_accent("memory") == 0x5B6CF0 && mgc_accent("dice") == 0xD8505A && mgc_accent("unknown") == 0u && mgc_accent(NULL) == 0u);
}

int main(int argc, char** argv)
{
    test_every_registered_game_has_a_picture(argc, argv);
    test_the_table_obeys_the_budget();
    test_the_accent_fallthrough();
    if (failures) {
        printf("%d failures\n", failures);
        return 1;
    }
    printf("all passed\n");
    return 0;
}
