#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "maipai_logring_core.h"

static int failures;
#define CHECK(cond) do { if (!(cond)) { printf("FAIL line %d: %s\n", __LINE__, #cond); failures++; } } while (0)

static int has(const char* hay, const char* needle) { return strstr(hay, needle) != NULL; }

int main(void)
{
    uint8_t buf[64];
    mlr_t r;
    char out[512];
    size_t n;

    mlr_init(&r, buf, sizeof(buf));
    /* empty ring: a valid empty answer */
    n = mlr_chunk_json(&r, 0, 5, out, sizeof(out));
    CHECK(n > 0 && n == strlen(out));
    CHECK(has(out, "\"ok\":true") && has(out, "\"text\":\"\"}") && has(out, "\"end\":0"));

    /* lines come back whole and in order; a colour code and a carriage return are removed */
    mlr_append(&r, "\x1b[0;32mI (1) a: one\x1b[0m\r\n", 25);
    mlr_append(&r, "W (2) b: two\n", 13);
    mlr_append(&r, "E (3) c: \"three\"\n", 17);
    n = mlr_chunk_json(&r, 0, 2, out, sizeof(out));
    CHECK(has(out, "W (2) b: two\\nE (3) c: \\\"three\\\"\\n"));
    CHECK(!has(out, "I (1)"));
    n = mlr_chunk_json(&r, 0, 50, out, sizeof(out));
    CHECK(has(out, "I (1) a: one\\nW (2)"));
    CHECK(!has(out, "\\u001b") && !has(out, "\\r"));
    CHECK(has(out, "\"lost\":0"));

    /* the ring wraps: old text is gone, lost says so, and the oldest partial line is dropped */
    {
        int i;
        for (i = 0; i < 20; ++i) mlr_append(&r, "line-xx-0123456789\n", 19);
        CHECK(r.total > r.size);
        n = mlr_chunk_json(&r, 0, 0, out, sizeof(out));

        CHECK(has(out, "\"text\":\"line-xx-0123456789"));  /* starts on a whole line */
        n = mlr_chunk_json(&r, 3, 0, out, sizeof(out));
        CHECK(has(out, "\"lost\":1"));
        n = mlr_chunk_json(&r, 0, 2, out, sizeof(out));
        CHECK(has(out, "line-xx-0123456789\\nline-xx-0123456789\\n\"}"));
    }

    /* reading in pieces: the pieces join to the whole text and never overflow a small answer buffer */
    {
        char small[170];
        uint32_t from = mlr_line_start(&r, 0), guard = 0;
        size_t joined = 0;
        while (from < r.total && guard++ < 100) {
            const char* p;
            unsigned long nx = 0;
            n = mlr_chunk_json(&r, from, 0, small, sizeof(small));
            CHECK(n < sizeof(small) && n == strlen(small));
            p = strstr(small, "\"next\":");
            CHECK(p != NULL);
            nx = strtoul(p + 7, NULL, 10);
            CHECK(nx > from);
            joined += nx - from;
            from = (uint32_t)nx;
        }
        CHECK(from == r.total);
        CHECK(joined > 0);
    }

    /* control bytes are escaped, a too-small buffer gets an empty string, never an overflow */
    mlr_init(&r, buf, sizeof(buf));
    mlr_append(&r, "a\001b\n", 4);
    n = mlr_chunk_json(&r, 0, 1, out, sizeof(out));
    CHECK(has(out, "a?b\\n"));
    out[0] = 'x';
    CHECK(mlr_chunk_json(&r, 0, 1, out, 20) == 0 && out[0] == '\0');

    /* a ring with no buffer ignores writes */
    mlr_init(&r, NULL, 0);
    mlr_append(&r, "x\n", 2);
    CHECK(r.total == 0);

    if (failures) return 1;
    puts("logring core: all passed");
    return 0;
}
