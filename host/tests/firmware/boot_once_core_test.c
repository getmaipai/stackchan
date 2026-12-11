/* Host test for the once-at-first-standby rule (patch PB01). cc -std=gnu99 -Wall -Wextra -Werror -I<dir with the header>. */
#include <stdio.h>
#include "maipai_boot_once_core.h"

int main(void)
{
    int failures = 0;
    /* runs exactly once, and only when the voice app is ready: never before, never twice */
    if (mpb_due(0, 0) != 0) failures++;
    if (mpb_due(0, 1) != 1) failures++;
    if (mpb_due(1, 1) != 0) failures++;
    if (mpb_due(1, 0) != 0) failures++;
    /* the update task's loop: the step fires on the first ready tick and on no other */
    int done = 0, fired = 0;
    for (int tick = 0; tick < 100; tick++) {
        int ready = tick >= 40;
        if (mpb_due(done, ready)) {
            done = 1;
            fired++;
        }
    }
    if (fired != 1) failures++;
    if (failures) return 1;
    printf("boot once ok\n");
    return 0;
}
