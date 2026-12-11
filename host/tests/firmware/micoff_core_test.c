/* Host test for the microphone-off read-back rule (patch PB02). cc -std=gnu99 -Wall -Wextra -Werror -I<dir with the header>. */
#include <stdio.h>
#include "maipai_micoff_core.h"

int main(void)
{
    int failures = 0;
    /* what the unit read back on 2026-11-25 after the power-down write: 47:3f, 48 to 4c: ff. This is a powered-down chip. */
    if (!mmo_reg_is_off(0x47, 0x3f)) failures++;
    for (int reg = 0x48; reg <= 0x4c; reg++)
        if (!mmo_reg_is_off(reg, 0xff)) failures++;
    /* datasheet masks: 0x47 and 0x49 need bits 5:0, 0x48 and 0x4a bits 4:0 (reserved bits may read anything), 0x4b and 0x4c all eight bits */
    if (!mmo_reg_is_off(0x49, 0x3f) || !mmo_reg_is_off(0x48, 0x1f) || !mmo_reg_is_off(0x4a, 0x1f)) failures++;
    if (!mmo_reg_is_off(0x47, 0xff) || !mmo_reg_is_off(0x48, 0x1f | 0xe0)) failures++;
    for (int bit = 0; bit < 6; bit++) {
        if (mmo_reg_is_off(0x47, 0x3f & ~(1 << bit)) || mmo_reg_is_off(0x49, 0x3f & ~(1 << bit))) failures++;
    }
    for (int bit = 0; bit < 5; bit++) {
        if (mmo_reg_is_off(0x48, 0x1f & ~(1 << bit)) || mmo_reg_is_off(0x4a, 0x1f & ~(1 << bit))) failures++;
    }
    /* the real power-down registers keep the strict rule: every bit set, anything less is not off */
    for (int reg = 0x4b; reg <= 0x4c; reg++) {
        if (mmo_reg_is_off(reg, 0x3f)) failures++;
        for (int bit = 0; bit < 8; bit++)
            if (mmo_reg_is_off(reg, 0xff & ~(1 << bit))) failures++;
    }
    /* a chip that was never powered down reads 0 */
    for (int reg = 0x47; reg <= 0x4c; reg++)
        if (mmo_reg_is_off(reg, 0x00)) failures++;
    if (failures) return 1;
    printf("micoff core ok\n");
    return 0;
}
