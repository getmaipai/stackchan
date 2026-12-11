/* Host test of the image kind word (patch SF126). */
#include <stdio.h>
#include <string.h>
#include "maipai_image_kind_core.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

int main(void)
{
    CHECK(strcmp(mik_kind(0, 1, 1), "core") == 0);       /* the plain image: no store */
    CHECK(strcmp(mik_kind(0, 0, 0), "core") == 0);       /* no store whatever else */
    CHECK(strcmp(mik_kind(1, 0, 1), "nofont") == 0);     /* the shipped image: store on, stock font out, pictures in */
    CHECK(strcmp(mik_kind(1, 0, 0), "lean") == 0);       /* font and pictures out */
    CHECK(strcmp(mik_kind(1, 1, 1), "nofont") == 0);     /* a store with every stock asset still in is not one of the three; the word stays nofont (the store only fits when something is out) */
    printf(fails ? "image_kind_core_test FAILED\n" : "image_kind_core_test ok\n");
    return fails ? 1 : 0;
}
