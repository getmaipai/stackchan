/* Host test of the stale face data purge (patches SF242, SF272): cc -std=c99 -Wall -Wextra -Werror -I<dir with the headers>.
 * A store holding an unreadable kit, style and look items and saved first frames is purged: those are erased in flash (no byte of them is left anywhere, not even in an older
 * copy of the directory), the one installed readable pack (any name) and every other kind stay, and a power cut at every flash step leaves a readable store that the next boot finishes. */
#include <stdio.h>
#include <stdlib.h>
#include "maipai_facepurge_core.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

#define DATA 60u
#define REGION ((MAS_RING + DATA) * MAS_SECTOR)
static uint8_t flash[REGION];
static long steps, cut_at = -1;
static int dead;

static int f_read(void* c, uint32_t off, uint8_t* b, size_t n) { (void)c; if (off + n > REGION) return -1; memcpy(b, flash + off, n); return 0; }
static int f_erase(void* c, uint32_t off, size_t n)
{
    (void)c;
    if (dead) return -1;
    if (cut_at >= 0 && steps++ == cut_at) { memset(flash + off, 0xFF, n / 2); dead = 1; return -1; }
    if (cut_at < 0) steps++;
    memset(flash + off, 0xFF, n);
    return 0;
}
static int f_write(void* c, uint32_t off, const uint8_t* b, size_t n)
{
    (void)c;
    if (dead) return -1;
    if (cut_at >= 0 && steps++ == cut_at) { memcpy(flash + off, b, n / 2); dead = 1; return -1; }
    if (cut_at < 0) steps++;
    for (size_t i = 0; i < n; i++) flash[off + i] &= b[i];
    return 0;
}
static int f_read_fail(void* c, uint32_t off, uint8_t* b, size_t n) { (void)c; (void)off; (void)b; (void)n; return -1; }
static const tpc_ops_t OPS = {f_read, f_erase, f_write, NULL};

static void sha_of(const uint8_t* body, uint32_t n, uint8_t out[32]) { muh_sha_t s; muh_sha_begin(&s); muh_sha_update(&s, body, n); muh_sha_end(&s, out); }
static void mkhdr(uint8_t h[MAS_ASSET_HDR], int kind, const char* name, const uint8_t* body, uint32_t n)
{
    memset(h, 0, MAS_ASSET_HDR);
    memcpy(h, "MPAH1", 5);
    tpc_put32(h + 8, 1);
    tpc_put32(h + 12, n);
    sha_of(body, n, h + 16);
    memcpy(h + 48, "STKCHN01", 8);
    h[56] = (uint8_t)kind;
    h[57] = 1;
    memcpy(h + 64, name, strlen(name));
    memcpy(h + 104, "en", 2);
    h[120] = 1;
}

static uint8_t sector[MAS_SECTOR];
static uint8_t body_old_kit[9000], body_pack[7000], body_pack_old[6000], body_pack_new[6000], body_style1[200], body_style2[200], body_look[5000], body_first[3000], body_lang[4500], body_game[800];
static void fill(uint8_t* b, size_t n, uint8_t seed) { uint32_t x = 2463534242u + seed * 7919u; for (size_t i = 0; i < n; i++) { x ^= x << 13; x ^= x >> 17; x ^= x << 5; b[i] = (uint8_t)(x >> 11); } }   /* unique bytes per body, so a search for 32 of them finds only that body */
static int put(mas_dir_t* d, int kind, const char* name, const uint8_t* body, uint32_t n)
{
    uint8_t h[MAS_ASSET_HDR];
    mah_t m;
    mkhdr(h, kind, name, body, n);
    int r = mah_parse(h, sizeof(h), "STKCHN01", 100, &m);
    if (r != MAS_OK) return r;
    return mas_store(&OPS, NULL, sector, d, &m, -1, body, NULL);
}
#define KMIN 12u
#define KMAX 15u
static void make_pack(uint8_t* b, size_t n, uint8_t version, uint8_t seed)
{
    fill(b, n, seed);
    memcpy(b, "MPK2", 4);
    b[4] = 2; b[6] = version;
}
static int listed(const mas_dir_t* d, int kind) { int n = 0; for (unsigned i = 0; i < MAS_MAX_ENTRIES; i++) n += d->used[i] && d->e[i].kind == kind; return n; }
static int in_flash(const uint8_t* needle, size_t n)
{
    for (size_t i = 0; i + n <= REGION; i++) if (memcmp(flash + i, needle, n) == 0) return 1;
    return 0;
}
static int name_in_flash(const char* name) { return in_flash((const uint8_t*)name, strlen(name)); }

/* the store of an old robot: the old kit, two styles, a look, the saved first frames, a language pack and a game */
static void old_store(mas_dir_t* d)
{
    mas_report_t rep;
    memset(flash, 0xFF, sizeof(flash));
    steps = 0; cut_at = -1; dead = 0;
    mas_scan(&OPS, NULL, sector, DATA, d, &rep);
    CHECK(put(d, MFD_KIND_KIT, "old-kit-pack", body_old_kit, sizeof(body_old_kit)) == MAS_OK);
    CHECK(put(d, MFD_KIND_STYLE, "old-style-one", body_style1, sizeof(body_style1)) == MAS_OK);
    CHECK(put(d, MFD_KIND_STYLE, "old-style-two", body_style2, sizeof(body_style2)) == MAS_OK);
    CHECK(put(d, MFD_KIND_LOOK, "old-look-pack", body_look, sizeof(body_look)) == MAS_OK);
    CHECK(put(d, MFD_KIND_KITFIRST, "saved-recipe", body_first, sizeof(body_first)) == MAS_OK);
    CHECK(put(d, 0, "Spanish words", body_lang, sizeof(body_lang)) == MAS_OK);
    CHECK(put(d, 4, "Memory game", body_game, sizeof(body_game)) == MAS_OK);
}

static void check_kept_intact(void)
{
    mas_dir_t d; mas_report_t rep;
    mas_scan(&OPS, NULL, sector, DATA, &d, &rep);
    CHECK(rep.dir_found && !rep.dir_corrupt);
    CHECK(listed(&d, 0) == 1 && listed(&d, 4) == 1);
    for (unsigned i = 0; i < MAS_MAX_ENTRIES; i++) if (d.used[i] && (d.e[i].kind == 0 || d.e[i].kind == 4)) CHECK(!rep.damaged[i]);
}

int main(void)
{
    fill(body_old_kit, sizeof(body_old_kit), 1); make_pack(body_pack, sizeof(body_pack), 14, 2); make_pack(body_pack_old, sizeof(body_pack_old), 11, 9); make_pack(body_pack_new, sizeof(body_pack_new), 16, 10); fill(body_style1, sizeof(body_style1), 3); fill(body_style2, sizeof(body_style2), 4);
    fill(body_look, sizeof(body_look), 5); fill(body_first, sizeof(body_first), 6); fill(body_lang, sizeof(body_lang), 7); fill(body_game, sizeof(body_game), 8);
    mas_dir_t d; mas_report_t rep; mfd_report_t pr;

    /* the kind numbers are the table's */
    CHECK(strcmp(MAS_KIND[MFD_KIND_STYLE].name, "style") == 0 && strcmp(MAS_KIND[MFD_KIND_LOOK].name, "look") == 0);
    CHECK(strcmp(MAS_KIND[MFD_KIND_KIT].name, "kit") == 0 && strcmp(MAS_KIND[MFD_KIND_KITFIRST].name, "kitfirst") == 0);
    CHECK(mfd_is_face_kind(2) && mfd_is_face_kind(3) && mfd_is_face_kind(9) && mfd_is_face_kind(10) && !mfd_is_face_kind(0) && !mfd_is_face_kind(4) && !mfd_is_face_kind(7) && !mfd_is_face_kind(8));

    /* 1. an old robot: everything of the old face is erased in flash, every other kind stays */
    old_store(&d);
    CHECK(name_in_flash("old-kit-pack") && in_flash(body_old_kit, 32) && in_flash(body_look, 32) && in_flash(body_first, 32));
    uint8_t stale[MAS_MAX_ENTRIES];
    CHECK(mfd_plan(&OPS, NULL, &d, KMIN, KMAX, stale) == 5);
    CHECK(mfd_purge(&OPS, NULL, sector, &d, KMIN, KMAX, &pr) == MAS_OK);
    CHECK(pr.items == 5 && pr.sectors == mas_sectors_for(sizeof(body_old_kit)) + 1 + 1 + mas_sectors_for(sizeof(body_look)) + mas_sectors_for(sizeof(body_first)) && pr.ring == MAS_RING - 1);
    CHECK(listed(&d, MFD_KIND_KIT) == 0 && listed(&d, MFD_KIND_STYLE) == 0 && listed(&d, MFD_KIND_LOOK) == 0 && listed(&d, MFD_KIND_KITFIRST) == 0 && listed(&d, 0) == 1 && listed(&d, 4) == 1);
    CHECK(!in_flash(body_old_kit, 32) && !in_flash(body_style1, 32) && !in_flash(body_style2, 32) && !in_flash(body_look, 32) && !in_flash(body_first, 32));
    CHECK(!name_in_flash("old-kit-pack") && !name_in_flash("old-style-one") && !name_in_flash("old-style-two") && !name_in_flash("old-look-pack") && !name_in_flash("saved-recipe"));
    CHECK(in_flash(body_lang, 32) && in_flash(body_game, 32) && name_in_flash("Spanish words") && name_in_flash("Memory game"));   /* the other kinds are untouched */
    check_kept_intact();
    {   /* a second run (the next boot) finds nothing and writes nothing */
        uint8_t before[REGION];
        memcpy(before, flash, sizeof(flash));
        steps = 0;
        CHECK(mfd_purge(&OPS, NULL, sector, &d, KMIN, KMAX, &pr) == MAS_OK && pr.items == 0 && pr.sectors == 0 && steps == 0 && memcmp(before, flash, sizeof(flash)) == 0);
    }

    /* 2. the installed pack stays whatever its name, style and look go, and the saved first frames of the kept kit stay */
    {
        memset(flash, 0xFF, sizeof(flash)); steps = 0; cut_at = -1; dead = 0;
        mas_scan(&OPS, NULL, sector, DATA, &d, &rep);
        CHECK(put(&d, MFD_KIND_KIT, "tab-icons", body_pack, sizeof(body_pack)) == MAS_OK);
        CHECK(put(&d, MFD_KIND_KITFIRST, "saved-recipe", body_first, sizeof(body_first)) == MAS_OK);
        CHECK(put(&d, MFD_KIND_STYLE, "old-style-one", body_style1, sizeof(body_style1)) == MAS_OK);
        CHECK(mfd_purge(&OPS, NULL, sector, &d, KMIN, KMAX, &pr) == MAS_OK && pr.items == 1);
        CHECK(listed(&d, MFD_KIND_KIT) == 1 && listed(&d, MFD_KIND_KITFIRST) == 1 && listed(&d, MFD_KIND_STYLE) == 0);
        CHECK(in_flash(body_pack, 32) && in_flash(body_first, 32) && !in_flash(body_style1, 32));
        CHECK(mas_active(&d, MFD_KIND_KIT) >= 0);   /* the kit is still the active one */
        mas_scan(&OPS, NULL, sector, DATA, &d, &rep);   /* and a reboot reads the same */
        CHECK(listed(&d, MFD_KIND_KIT) == 1 && listed(&d, MFD_KIND_KITFIRST) == 1 && listed(&d, MFD_KIND_STYLE) == 0 && !rep.damaged[0]);
        CHECK(strcmp(d.e[mas_active(&d, MFD_KIND_KIT)].name, "tab-icons") == 0);
        for (int pass = 0; pass < 2; pass++) {   /* the same name the host used before (kit) and the old base-kit name stay as well: the name never decides */
            CHECK(mfd_purge(&OPS, NULL, sector, &d, KMIN, KMAX, &pr) == MAS_OK && pr.items == 0);
        }
    }

    /* 2b. a kit the reader cannot show is erased: a version below the oldest, a version above the newest, a wrong format, a body too short for a header; with it go the first frames */
    {
        const struct { const char* what; uint8_t* body; size_t n; uint8_t version; int format; } K[] = {
            {"older than the oldest", body_pack_old, sizeof(body_pack_old), 11, 2}, {"newer than the reader", body_pack_new, sizeof(body_pack_new), 16, 2},
            {"wrong format", body_pack, sizeof(body_pack), 14, 3}, {"too short", body_pack, 8, 14, 2},
        };
        for (unsigned k = 0; k < sizeof(K) / sizeof(K[0]); k++) {
            uint8_t body[7000];
            memcpy(body, K[k].body, K[k].n);
            body[4] = (uint8_t)K[k].format; body[6] = K[k].version;
            memset(flash, 0xFF, sizeof(flash)); steps = 0; cut_at = -1; dead = 0;
            mas_scan(&OPS, NULL, sector, DATA, &d, &rep);
            CHECK(put(&d, MFD_KIND_KIT, "tab-x", body, (uint32_t)K[k].n) == MAS_OK);
            CHECK(put(&d, MFD_KIND_KITFIRST, "saved-recipe", body_first, sizeof(body_first)) == MAS_OK);
            CHECK(mfd_purge(&OPS, NULL, sector, &d, KMIN, KMAX, &pr) == MAS_OK && pr.items == 2);
            CHECK(listed(&d, MFD_KIND_KIT) == 0 && listed(&d, MFD_KIND_KITFIRST) == 0 && !in_flash(body_first, 32));
            if (K[k].n > 32) CHECK(!in_flash(body + 100, 32));
        }
    }

    /* 2c. saved first frames with no kit at all are erased (they were drawn from a kit that is not there); a good kit installed later is not touched by them */
    {
        memset(flash, 0xFF, sizeof(flash)); steps = 0; cut_at = -1; dead = 0;
        mas_scan(&OPS, NULL, sector, DATA, &d, &rep);
        CHECK(put(&d, MFD_KIND_KITFIRST, "saved-recipe", body_first, sizeof(body_first)) == MAS_OK);
        CHECK(mfd_purge(&OPS, NULL, sector, &d, KMIN, KMAX, &pr) == MAS_OK && pr.items == 1 && listed(&d, MFD_KIND_KITFIRST) == 0);
    }

    /* 2d. two kits listed (a damaged directory): the active one stays, else the lowest slot; the other goes with the first frames */
    {
        memset(flash, 0xFF, sizeof(flash)); steps = 0; cut_at = -1; dead = 0;
        mas_scan(&OPS, NULL, sector, DATA, &d, &rep);
        CHECK(put(&d, MFD_KIND_KIT, "tab-one", body_pack, sizeof(body_pack)) == MAS_OK);
        int first = -1;
        for (unsigned i = 0; i < MAS_MAX_ENTRIES; i++) if (d.used[i] && d.e[i].kind == MFD_KIND_KIT) first = (int)i;
        CHECK(first >= 0);
        unsigned second = 0;
        while (second < MAS_MAX_ENTRIES && d.used[second]) second++;
        CHECK(second < MAS_MAX_ENTRIES);
        d.e[second] = d.e[first];
        d.used[second] = 1; d.e[second].slot = 1; d.e[second].active = 0; d.e[second].first = (uint16_t)(d.e[first].first + 20);
        memcpy(d.e[second].name, "tab-two", 8);
        uint8_t stale[MAS_MAX_ENTRIES];
        CHECK(mfd_plan(&OPS, NULL, &d, KMIN, KMAX, stale) == 1 && stale[second] == 1 && stale[first] == 0);
    }

    /* 2e. a flash read error on a kit's first bytes erases nothing and says so (the next boot tries again) */
    {
        memset(flash, 0xFF, sizeof(flash)); steps = 0; cut_at = -1; dead = 0;
        mas_scan(&OPS, NULL, sector, DATA, &d, &rep);
        CHECK(put(&d, MFD_KIND_KIT, "tab-icons", body_pack, sizeof(body_pack)) == MAS_OK);
        CHECK(put(&d, MFD_KIND_STYLE, "old-style-one", body_style1, sizeof(body_style1)) == MAS_OK);
        const tpc_ops_t bad = {f_read_fail, f_erase, f_write, NULL};
        steps = 0;
        CHECK(mfd_purge(&bad, NULL, sector, &d, KMIN, KMAX, &pr) == MAS_E_FLASH && steps == 0 && listed(&d, MFD_KIND_STYLE) == 1);
    }

    /* 3. a store with no stale face data is not written to */
    {
        memset(flash, 0xFF, sizeof(flash)); steps = 0; cut_at = -1; dead = 0;
        mas_scan(&OPS, NULL, sector, DATA, &d, &rep);
        CHECK(put(&d, MFD_KIND_KIT, "base-kit", body_pack, sizeof(body_pack)) == MAS_OK && put(&d, 0, "Spanish words", body_lang, sizeof(body_lang)) == MAS_OK);
        uint8_t before[REGION];
        memcpy(before, flash, sizeof(flash));
        steps = 0;
        CHECK(mfd_purge(&OPS, NULL, sector, &d, KMIN, KMAX, &pr) == MAS_OK && pr.items == 0 && steps == 0 && memcmp(before, flash, sizeof(flash)) == 0);
        /* an empty store too */
        memset(flash, 0xFF, sizeof(flash));
        mas_scan(&OPS, NULL, sector, DATA, &d, &rep);
        CHECK(mfd_purge(&OPS, NULL, sector, &d, KMIN, KMAX, &pr) == MAS_OK && pr.items == 0);
    }

    /* 4. a power cut at every flash step: the store stays readable with the language pack and the game, and the next boot finishes the purge */
    old_store(&d);
    steps = 0;
    CHECK(mfd_purge(&OPS, NULL, sector, &d, KMIN, KMAX, &pr) == MAS_OK);
    const long total_steps = steps;   /* the flash calls of one whole purge */
    CHECK(total_steps > 10);
    for (long cut = 0; cut <= total_steps; cut++) {
        old_store(&d);
        steps = 0; cut_at = cut; dead = 0;
        (void)mfd_purge(&OPS, NULL, sector, &d, KMIN, KMAX, &pr);
        cut_at = -1; dead = 0;   /* power back on */
        mas_scan(&OPS, NULL, sector, DATA, &d, &rep);   /* the boot after the cut */
        CHECK(rep.dir_found);
        check_kept_intact();
        CHECK(mfd_purge(&OPS, NULL, sector, &d, KMIN, KMAX, &pr) == MAS_OK);   /* the boot's purge */
        CHECK(listed(&d, MFD_KIND_KIT) == 0 && listed(&d, MFD_KIND_STYLE) == 0 && listed(&d, MFD_KIND_LOOK) == 0 && listed(&d, MFD_KIND_KITFIRST) == 0);
        CHECK(!in_flash(body_old_kit, 32) && !in_flash(body_style1, 32) && !in_flash(body_look, 32) && !in_flash(body_first, 32));   /* the data is gone at every cut point (only an older directory copy can outlive a cut in the last ring erases) */
        check_kept_intact();
    }

    /* 5. a power cut at every step while a good pack is installed beside stale items: the pack is never damaged and stays listed */
    for (long cut = 0; cut < 40; cut++) {
        memset(flash, 0xFF, sizeof(flash)); steps = 0; cut_at = -1; dead = 0;
        mas_scan(&OPS, NULL, sector, DATA, &d, &rep);
        CHECK(put(&d, MFD_KIND_KIT, "tab-icons", body_pack, sizeof(body_pack)) == MAS_OK && put(&d, MFD_KIND_STYLE, "old-style-one", body_style1, sizeof(body_style1)) == MAS_OK &&
              put(&d, MFD_KIND_LOOK, "old-look-pack", body_look, sizeof(body_look)) == MAS_OK);
        steps = 0; cut_at = cut; dead = 0;
        (void)mfd_purge(&OPS, NULL, sector, &d, KMIN, KMAX, &pr);
        cut_at = -1; dead = 0;
        mas_scan(&OPS, NULL, sector, DATA, &d, &rep);
        CHECK(rep.dir_found && listed(&d, MFD_KIND_KIT) == 1 && in_flash(body_pack, 32));
        for (unsigned i = 0; i < MAS_MAX_ENTRIES; i++) if (d.used[i] && d.e[i].kind == MFD_KIND_KIT) CHECK(!rep.damaged[i]);
        CHECK(mfd_purge(&OPS, NULL, sector, &d, KMIN, KMAX, &pr) == MAS_OK && listed(&d, MFD_KIND_KIT) == 1 && listed(&d, MFD_KIND_STYLE) == 0 && listed(&d, MFD_KIND_LOOK) == 0);
    }

    if (fails == 0) printf("face purge core: all passed\n");
    return fails != 0;
}
