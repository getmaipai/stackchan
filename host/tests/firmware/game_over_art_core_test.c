/* Host test for the themed game-over art (patch UX34, maipai_game_over_art_core.h). Usage: game_over_art_core_test ID:OUTCOMES ...
 * Each argument is a game the unit registers and the outcomes it can end on, as the audit table in docs/design/game-over-art.md says: won, lost, draw, over, timeup (comma separated) or "-" for a game
 * that never shows the game-over screen. Every declared outcome must have a picture, or the test names the game and the outcome and fails, so a game cannot ship with the generic trophy.
 * Plus the table's own rules: shape budget, shapes inside the emblem band, at most six colors, no picture for an outcome the game cannot reach, no two pictures alike, a picture that shows on
 * the dark backdrops, the size of the table in flash. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "maipai_game_over_art_core.h"

static int failures;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); failures++; } } while (0)

static int luma(uint32_t c) { return (int)((((c >> 16) & 255u) * 54u + ((c >> 8) & 255u) * 183u + (c & 255u) * 19u) / 256u); }

static const char* const OUTCOME_NAMES[] = {"", "won", "lost", "draw", "over", "timeup"};

static int outcome_of(const char* name)
{
    for (int o = MGOA_WON; o <= MGOA_TIMEUP; o++) {
        if (strcmp(OUTCOME_NAMES[o], name) == 0) return o;
    }
    return 0;
}

/* The mask a command line argument declares; -1 when a word is not an outcome. */
static int parse_outcomes(const char* s)
{
    int mask = 0;
    if (strcmp(s, "-") == 0) return 0;
    char buf[64];
    snprintf(buf, sizeof(buf), "%s", s);
    for (char* w = strtok(buf, ","); w != NULL; w = strtok(NULL, ",")) {
        const int o = outcome_of(w);
        if (o == 0) return -1;
        mask |= (int)MGOA_BIT(o);
    }
    return mask;
}

static void test_every_declared_outcome_has_a_picture(int argc, char** argv)
{
    CHECK(argc > 1);
    for (int i = 1; i < argc; i++) {
        char id[32];
        const char* colon = strchr(argv[i], ':');
        if (colon == NULL || (size_t)(colon - argv[i]) >= sizeof(id)) {
            printf("BAD ARGUMENT '%s': give ID:OUTCOMES\n", argv[i]);
            CHECK(0);
            continue;
        }
        snprintf(id, sizeof(id), "%.*s", (int)(colon - argv[i]), argv[i]);
        const int declared = parse_outcomes(colon + 1);
        if (declared < 0) {
            printf("BAD OUTCOMES in '%s': use won, lost, draw, over, timeup or -\n", argv[i]);
            CHECK(0);
            continue;
        }
        const int mask = mgoa_mask(id);
        if (mask < 0 && declared != 0) {
            printf("NO ART for the registered game '%s': add it to MGOA_GAMES and draw its pictures\n", id);
            CHECK(0);
            continue;
        }
        if (mask < 0) {
            printf("NO ENTRY for the registered game '%s': add it to MGOA_GAMES with an empty mask\n", id);
            CHECK(0);
            continue;
        }
        for (int o = MGOA_WON; o <= MGOA_TIMEUP; o++) {
            if ((declared & (int)MGOA_BIT(o)) && mgoa_find(id, o) == NULL) {
                printf("NO ART for the outcome %s of the registered game '%s': draw it in MGOA_ART\n", OUTCOME_NAMES[o], id);
                CHECK(0);
            }
        }
        if (mask != declared) {
            printf("MASK DIFFERS for '%s': the audit says %d, MGOA_GAMES says %d: change one so they agree\n", id, declared, mask);
            CHECK(0);
        }
    }
}

static void test_the_table_obeys_its_rules(void)
{
    for (int g = 0; g < MGOA_GAMES_N; g++) {
        const mgoa_game_t* gm = &MGOA_GAMES[g];
        CHECK(gm->id != NULL && strlen(gm->id) > 0 && strlen(gm->id) <= 11);
        CHECK(gm->family <= MGOA_ORACLE);
        CHECK((gm->mask & ~(MGOA_W | MGOA_L | MGOA_D | MGOA_O | MGOA_T)) == 0);
        for (int h = g + 1; h < MGOA_GAMES_N; h++) CHECK(strcmp(gm->id, MGOA_GAMES[h].id) != 0);
        for (int o = MGOA_WON; o <= MGOA_TIMEUP; o++) {
            const int has = mgoa_find(gm->id, o) != NULL, want = (gm->mask & (int)MGOA_BIT(o)) != 0;
            if (has != want) printf("'%s' %s: %s\n", gm->id, OUTCOME_NAMES[o], want ? "reachable but has no picture" : "has a picture but the game cannot reach it");
            CHECK(has == want);
        }
        /* a won game with no loss and so on is fine; a game that shows the screen reaches at least one outcome */
        CHECK(gm->mask != 0 || mgoa_find(gm->id, MGOA_OVER) == NULL);
    }
    for (unsigned i = 0; i < MGOA_ART_N; i++) {
        const mgoa_art_t* a = &MGOA_ART[i];
        CHECK(a->game < MGOA_GAMES_N && a->outcome >= MGOA_WON && a->outcome <= MGOA_TIMEUP);
        CHECK(a->n >= 3 && a->n <= MGOA_MAX_SHAPES);
        CHECK(a->colors >= 2 && a->colors <= MGOA_MAX_COLORS);
        int used[MGOA_MAX_COLORS] = {0}, count = 0, top = -1, bright = 0;
        for (int k = 0; k < MGOA_MAX_SHAPES; k++) {
            const mgoa_shape_t* s = &a->s[k];
            if (k >= a->n) {   /* the slots after n stay empty, so n is the real count */
                CHECK(s->kind == MGOA_NONE && s->color == 0 && s->p[0] == 0 && s->p[1] == 0 && s->p[2] == 0);
                continue;
            }
            CHECK(s->kind >= MGOA_RECT && s->kind <= MGOA_ARC);
            CHECK(s->color < MGOA_MAX_COLORS);
            if (s->color < MGOA_MAX_COLORS) {
                if (!used[s->color]) count++;
                used[s->color] = 1;
                if ((int)s->color > top) top = s->color;
                if (luma(a->pal[s->color]) >= 110) bright++;
            }
            int x0 = 0, y0 = 0, x1 = 0, y1 = 0;   /* the box the shape covers, in the band */
            if (s->kind == MGOA_RECT) {
                CHECK(s->p[2] > 0 && s->p[3] > 0);
                x0 = s->p[0]; y0 = s->p[1]; x1 = s->p[0] + s->p[2]; y1 = s->p[1] + s->p[3];
            } else if (s->kind == MGOA_DISC) {
                CHECK(s->p[2] > 0);
                x0 = s->p[0] - s->p[2]; y0 = s->p[1] - s->p[2]; x1 = s->p[0] + s->p[2]; y1 = s->p[1] + s->p[2];
            } else if (s->kind == MGOA_RING) {
                CHECK(s->p[2] > 0 && s->p[3] > 0 && s->p[3] <= s->p[2]);
                x0 = s->p[0] - s->p[2]; y0 = s->p[1] - s->p[2]; x1 = s->p[0] + s->p[2]; y1 = s->p[1] + s->p[2];
            } else if (s->kind == MGOA_LINE) {
                const int w = s->p[4], h = (w + 1) / 2;
                CHECK(w > 0 && w <= 20);
                x0 = (s->p[0] < s->p[2] ? s->p[0] : s->p[2]) - h; x1 = (s->p[0] > s->p[2] ? s->p[0] : s->p[2]) + h;
                y0 = (s->p[1] < s->p[3] ? s->p[1] : s->p[3]) - h; y1 = (s->p[1] > s->p[3] ? s->p[1] : s->p[3]) + h;
            } else {
                CHECK(s->p[2] > 0 && s->p[3] <= 180 && s->p[4] <= 180 && s->p[5] > 0 && s->p[5] <= s->p[2]);
                x0 = s->p[0] - s->p[2]; y0 = s->p[1] - s->p[2]; x1 = s->p[0] + s->p[2]; y1 = s->p[1] + s->p[2];
            }
            if (x0 < 0 || y0 < 0 || x1 > MGOA_BAND_W || y1 > MGOA_BAND_H) {
                printf("'%s' %s: shape %d lies outside the band (%d,%d to %d,%d)\n", MGOA_GAMES[a->game].id, OUTCOME_NAMES[a->outcome], k, x0, y0, x1, y1);
            }
            CHECK(x0 >= 0 && y0 >= 0 && x1 <= MGOA_BAND_W && y1 <= MGOA_BAND_H);
        }
        if (count != a->colors || top + 1 != a->colors) printf("'%s' %s: colors says %d, the shapes use %d (highest index %d)\n", MGOA_GAMES[a->game].id, OUTCOME_NAMES[a->outcome], a->colors, count, top);
        CHECK(count == a->colors && top + 1 == a->colors);   /* every palette entry below the count is used */
        for (int c = 0; c < a->colors; c++) CHECK(a->pal[c] <= 0xFFFFFFu);
        CHECK(bright >= 2);   /* the picture shows on the dark backdrops */
        for (unsigned j = i + 1; j < MGOA_ART_N; j++) {
            const mgoa_art_t* b = &MGOA_ART[j];
            CHECK(!(a->game == b->game && a->outcome == b->outcome));   /* one picture per game and outcome */
            if (a->game == b->game) CHECK(memcmp(a->pal, b->pal, sizeof(a->pal)) != 0 || memcmp(a->s, b->s, sizeof(a->s)) != 0);   /* two outcomes of a game never share a picture */
        }
    }
    CHECK(sizeof(MGOA_ART) + sizeof(MGOA_GAMES) <= 8192);   /* the table in flash: the budget of docs/design/game-over-art.md */
}

static void test_lookups(void)
{
    CHECK(mgoa_find(NULL, MGOA_WON) == NULL && mgoa_find("some-installed-pack", MGOA_WON) == NULL && mgoa_find("racing", MGOA_WON) == NULL && mgoa_find("racing", 0) == NULL && mgoa_find("racing", 6) == NULL);
    CHECK(mgoa_find("racing", MGOA_OVER) != NULL && mgoa_mask("racing") == (int)MGOA_O && mgoa_mask("some-installed-pack") == -1 && mgoa_mask(NULL) == -1 && mgoa_game("dice") >= 0 && mgoa_mask("dice") == 0);
    CHECK(mgoa_find("flyer", MGOA_OVER) != NULL && mgoa_find("molepop", MGOA_TIMEUP) != NULL && mgoa_find("fourrow", MGOA_DRAW) != NULL);
}

int main(int argc, char** argv)
{
    test_every_declared_outcome_has_a_picture(argc, argv);
    test_the_table_obeys_its_rules();
    test_lookups();
    if (failures) {
        printf("%d failures\n", failures);
        return 1;
    }
    printf("all passed (%u pictures, %u bytes)\n", (unsigned)MGOA_ART_N, (unsigned)(sizeof(MGOA_ART) + sizeof(MGOA_GAMES)));
    return 0;
}
