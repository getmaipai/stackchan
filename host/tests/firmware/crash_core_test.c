/* Host test of maipai_crash_core.h (patch SF200): the crash summary JSON never overflows its buffer, is always a whole object,
 * and drops the backtrace first. Placement: host-side test. Upstream: none. */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "maipai_crash_core.h"

#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); return 1; } } while (0)

static int balanced(const char* s)
{
    size_t n = strlen(s);
    return n >= 2 && s[0] == '{' && s[n - 1] == '}';
}

int main(void)
{
    uint32_t bt[16];
    for (int i = 0; i < 16; i++) bt[i] = 0x42000000u + (uint32_t)i * 0x111u;
    char out[MCRASH_BUF];

    { /* no backtrace words */
        size_t n = mcrash_build(out, sizeof(out), "PANIC", "main", 1, 0x4200abcd, 28, 0x10, bt, 0, 0, "0123456789abcdef0000");
        CHECK(n == strlen(out) && balanced(out));
        CHECK(strstr(out, "\"reason\":\"PANIC\"") && strstr(out, "\"task\":\"main\"") && strstr(out, "\"pc\":\"4200abcd\""));
        CHECK(strstr(out, "\"cause\":28") && strstr(out, "\"sha\":\"0123456789abcdef\"") && strstr(out, "\"bt\":[]"));
        CHECK(strstr(out, "\"bt_n\":0"));
    }
    { /* one word */
        mcrash_build(out, sizeof(out), "TASK_WDT", "IDLE0", 1, 1, 2, 3, bt, 1, 1, "ab");
        CHECK(balanced(out) && strstr(out, "\"bt\":[\"42000000\"]") && strstr(out, "\"bt_bad\":1"));
    }
    { /* sixteen words, and more than sixteen are cut to sixteen */
        size_t n = mcrash_build(out, sizeof(out), "PANIC", "t", 1, 1, 2, 3, bt, 16, 0, "ab");
        CHECK(n < 600 && balanced(out) && strstr(out, "\"42000000\""));
        char last[16];
        snprintf(last, sizeof(last), "\"%x\"]}", (unsigned)bt[15]);
        CHECK(strstr(out, last) != NULL);
        n = mcrash_build(out, sizeof(out), "PANIC", "t", 1, 1, 2, 3, bt, 99, 0, "ab");
        CHECK(strstr(out, "\"bt_n\":16") && strstr(out, last));
    }
    { /* a plain reset reason with no dump */
        mcrash_build(out, sizeof(out), "BROWNOUT", "", 0, 0, 0, 0, NULL, 0, 0, NULL);
        CHECK(balanced(out) && strstr(out, "\"dump\":0") && strstr(out, "\"reason\":\"BROWNOUT\"") && strstr(out, "\"bt\":[]"));
    }
    { /* hostile names cannot break the JSON */
        mcrash_build(out, sizeof(out), "PA\"NIC", "a\\b\"c\n", 1, 1, 2, 3, bt, 0, 0, "x\"y");
        CHECK(balanced(out) && strstr(out, "PA_NIC") && strstr(out, "a_b_c_") && strstr(out, "x_y"));
    }
    { /* every buffer size from 0 up: never past the end, always NUL-terminated, a whole object from 3 bytes, backtrace trimmed first */
        for (size_t cap = 0; cap <= 330; cap++) {
            char* b = (char*)malloc(cap + 8);
            memset(b, 0x5a, cap + 8);
            size_t n = mcrash_build(b, cap, "PANIC", "main", 1, 0x4200abcd, 28, 0x10, bt, 16, 0, "0123456789abcdef");
            for (size_t k = cap; k < cap + 8; k++) CHECK((unsigned char)b[k] == 0x5a);   /* guard bytes untouched */
            if (cap == 0) { CHECK(n == 0); free(b); continue; }
            CHECK(strlen(b) < cap && n == strlen(b));
            if (cap >= 3) CHECK(balanced(b));
            if (cap >= 3 && cap < 12) CHECK(strcmp(b, "{}") == 0);
            free(b);
        }
        char tiny[80];
        mcrash_build(tiny, sizeof(tiny), "PANIC", "main", 1, 0x4200abcd, 28, 0x10, bt, 16, 0, "0123456789abcdef");
        CHECK(balanced(tiny) && strstr(tiny, "\"reason\":\"PANIC\""));
        char mid[260];
        mcrash_build(mid, sizeof(mid), "PANIC", "main", 1, 0x4200abcd, 28, 0x10, bt, 16, 0, "0123456789abcdef");
        CHECK(strstr(mid, "\"pc\":\"4200abcd\"") && strstr(mid, "\"bt\":[") != NULL);   /* head kept, the backtrace is what shrinks */
    }
    printf("ok\n");
    return 0;
}
