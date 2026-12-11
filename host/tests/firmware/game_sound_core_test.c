/* Host test of the sound-critical picks (patch SF124): full quiet plays a game silently unless the game cannot be played without sound. */
#include <stdio.h>
#include "maipai_game_sound_core.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

int main(void)
{
    const char* critical[] = {"doit", "qa_riddle", "qa_trivia", "qa_twenty"};
    for (unsigned i = 0; i < sizeof(critical) / sizeof(critical[0]); i++) CHECK(mgq_sound_critical(critical[i]));
    const char* by_sight[] = {"memory", "molepop", "tictactoe", "rps", "askorb", "dice", "fourrow", "match", "hangman", "mines", "slide", "snake", "hilo", "reversi", "dicepoker",
                              "fleethunt", "paddleball", "flyer", "balance", "maze", "an_installed_pack", "", "bop", "doits"};
    for (unsigned i = 0; i < sizeof(by_sight) / sizeof(by_sight[0]); i++) CHECK(!mgq_sound_critical(by_sight[i]));
    CHECK(!mgq_sound_critical(NULL));
    printf(fails ? "game_sound_core_test FAILED\n" : "game_sound_core_test ok\n");
    return fails ? 1 : 0;
}
