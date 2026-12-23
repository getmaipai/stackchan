/* Host test for the mood core (patches M01, M02 and MC01): cc -std=c99 -Wall -Wextra -Werror -I<dir with the header>. */
#include <stdio.h>
#include <string.h>
#include "maipai_mood_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

static void test_days(void)
{
    CHECK(mm_day_from_civil(2020, 1, 1) == 0); /* day 0 means no clock, so the epoch itself reads as 0 */
    CHECK(mm_day_from_civil(2020, 1, 2) == 1);
    CHECK(mm_day_from_civil(2020, 3, 1) - mm_day_from_civil(2020, 2, 28) == 2); /* 2020 is a leap year */
    CHECK(mm_day_from_civil(2021, 1, 1) - mm_day_from_civil(2020, 12, 31) == 1);
    CHECK(mm_day_from_civil(2026, 11, 16) - mm_day_from_civil(2026, 11, 15) == 1);
    CHECK(mm_day_from_civil(2019, 6, 1) == 0);
}

static void test_pets(void)
{
    mm_t m;
    mm_init(&m);
    CHECK(m.care == 50 && m.level == MM_OK && !m.dirty);
    CHECK(mm_pet(&m, 1000) == 1 && m.care == 54 && m.dirty);
    CHECK(mm_pet(&m, 5000) == 0 && m.care == 54); /* too soon: not counted */
    CHECK(mm_pet(&m, 21000) == 1 && m.care == 58);
    CHECK(mm_pet(&m, 25000) == 0); /* the gap runs from the last pet, counted or not */
    CHECK(mm_pet(&m, 46000) == 1 && m.care == 62);
    CHECK(mm_pet(&m, 70000) == 1 && m.care == 66);
    CHECK(m.level == MM_OK);
    CHECK(mm_pet(&m, 100000) == 1 && m.care == 70 && m.level == MM_HIGH);
    /* a day of petting is capped */
    mm_init(&m);
    uint32_t t = 0;
    for (int i = 0; i < 40; i++) {
        t += 30000;
        mm_pet(&m, t);
    }
    CHECK(m.pets_today == MM_PETS_PER_DAY && m.care == 50 + MM_PETS_PER_DAY * MM_PET_POINTS);
    /* care never passes 100 */
    mm_init(&m);
    m.care = 98;
    CHECK(mm_pet(&m, 1) == 1 && m.care == 100);
}

static void test_days_pass(void)
{
    mm_t m;
    mm_init(&m);
    CHECK(mm_new_day(&m, 0) == 0 && m.day == 0); /* no clock: nothing */
    CHECK(mm_new_day(&m, 100) == 1 && m.day == 100 && m.care == 50);
    CHECK(mm_new_day(&m, 100) == 0);
    /* a day with a pet costs nothing; the next day without one costs 12 */
    mm_pet(&m, 1000);
    CHECK(m.care == 54);
    CHECK(mm_new_day(&m, 101) == 1 && m.care == 54 && m.pets_today == 0);
    CHECK(mm_new_day(&m, 102) == 1 && m.care == 42);
    /* three days away: the day that ended plus two whole days */
    CHECK(mm_new_day(&m, 105) == 1 && m.care == 6);
    /* it never goes below 0, and a long absence is capped at 14 days */
    CHECK(mm_new_day(&m, 400) == 1 && m.care == 0 && m.level == MM_LOW);
    mm_init(&m);
    m.care = 100;
    mm_new_day(&m, 10);
    mm_new_day(&m, 1000);
    CHECK(m.care == 0); /* 100 - 14 * 12 is below 0 */
    /* a clock that moves back changes the day and nothing else */
    mm_init(&m);
    m.care = 80;
    mm_new_day(&m, 50);
    CHECK(mm_new_day(&m, 40) == 1 && m.day == 40 && m.care == 80);
}

static void test_levels(void)
{
    CHECK(mm_level_for(MM_OK, 69) == MM_OK && mm_level_for(MM_OK, 70) == MM_HIGH);
    CHECK(mm_level_for(MM_HIGH, 67) == MM_HIGH && mm_level_for(MM_HIGH, 66) == MM_OK);
    CHECK(mm_level_for(MM_OK, 30) == MM_OK && mm_level_for(MM_OK, 29) == MM_LOW);
    CHECK(mm_level_for(MM_LOW, 32) == MM_LOW && mm_level_for(MM_LOW, 33) == MM_OK);
    CHECK(mm_face(MM_HIGH) == 1 && mm_face(MM_OK) == 0 && mm_face(MM_LOW) == 2);
    CHECK(strcmp(mm_word(MM_HIGH), "high") == 0 && strcmp(mm_word(MM_LOW), "low") == 0);
}

static void test_record(void)
{
    mm_t m, n;
    uint8_t rec[MM_REC_BYTES];
    mm_init(&m);
    m.care = 77;
    m.pets_today = 5;
    m.day = 2500;
    mm_store(&m, rec);
    CHECK(mm_load(&n, rec, MM_REC_BYTES) == 1 && n.care == 77 && n.pets_today == 5 && n.day == 2500 && n.level == MM_HIGH);
    CHECK(!n.dirty && !n.has_pet);
    /* every kind of bad record gives the start state */
    for (int i = 0; i < MM_REC_BYTES; i++) {
        uint8_t bad[MM_REC_BYTES];
        memcpy(bad, rec, sizeof(bad));
        bad[i] ^= 0x10;
        CHECK(mm_load(&n, bad, MM_REC_BYTES) == 0 && n.care == MM_CARE_START && n.day == 0);
    }
    uint8_t big[MM_REC_BYTES];
    mm_init(&m);
    m.care = 101;
    mm_store(&m, big);
    CHECK(mm_load(&n, big, MM_REC_BYTES) == 0);
    CHECK(mm_load(&n, 0, MM_REC_BYTES) == 0 && n.care == MM_CARE_START);
}

static void test_days_without_care(void)
{
    mm_t m, n;
    uint8_t rec[MM_REC_BYTES];
    mm_init(&m);
    CHECK(m.days_no_care == 0);
    mm_new_day(&m, 100); /* the first clock reading counts nothing */
    CHECK(m.days_no_care == 0);
    mm_new_day(&m, 101); /* the day that ended had no pet */
    CHECK(m.days_no_care == 1);
    mm_new_day(&m, 104);
    CHECK(m.days_no_care == 4);
    /* the count is saved, and an older record (spare byte 0) reads as 0 days */
    mm_store(&m, rec);
    CHECK(mm_load(&n, rec, MM_REC_BYTES) == 1 && n.days_no_care == 4);
    /* a pet that is too soon to count leaves the count alone; the first counted pet clears it */
    mm_pet(&m, 1000);
    CHECK(m.days_no_care == 0);
    mm_new_day(&m, 105); /* a day with a pet adds nothing */
    CHECK(m.days_no_care == 0);
    mm_new_day(&m, 106);
    CHECK(m.days_no_care == 1);
    /* a very long absence stops at the cap and the record still loads */
    mm_new_day(&m, 5000);
    CHECK(m.days_no_care == MM_DAYS_MAX);
    mm_store(&m, rec);
    CHECK(mm_load(&n, rec, MM_REC_BYTES) == 1 && n.days_no_care == MM_DAYS_MAX);
}

static void test_rule(void)
{
    mm_t m;
    mm_rule_t r, saved;
    uint8_t b[MM_RULE_BYTES];
    mm_rule_init(&r);
    CHECK(r.on == 1 && r.sad_after_days == 7 && r.below_plain == 0);
    /* the start rule: low care alone stays plain, sad comes after 7 days with no pet */
    mm_init(&m);
    mm_new_day(&m, 100);
    mm_new_day(&m, 103); /* 3 days, care 50 - 36 = 14: low */
    CHECK(m.level == MM_LOW && m.days_no_care == 3);
    CHECK(mm_ruled_level(&m, &r) == MM_OK);
    mm_new_day(&m, 106);
    CHECK(m.days_no_care == 6 && mm_ruled_level(&m, &r) == MM_OK);
    mm_new_day(&m, 107);
    CHECK(m.days_no_care == 7 && mm_ruled_level(&m, &r) == MM_LOW);
    /* the first pet clears the sad face even though care is still low */
    CHECK(mm_pet(&m, 1000) == 1 && m.level == MM_LOW);
    CHECK(mm_ruled_level(&m, &r) == MM_OK);
    /* a pushed rule moves the day: 3 days is sad at 3 */
    mm_init(&m);
    mm_new_day(&m, 100);
    mm_new_day(&m, 103);
    CHECK(mm_rule_set(&r, -1, 3, -1) == 1 && r.sad_after_days == 3 && r.on == 1);
    CHECK(mm_ruled_level(&m, &r) == MM_LOW);
    /* below_plain lets low care show early */
    CHECK(mm_rule_set(&r, -1, 30, 1) == 1);
    CHECK(mm_ruled_level(&m, &r) == MM_LOW);
    CHECK(mm_rule_set(&r, -1, 0, 0) == 1 && r.sad_after_days == 30);
    CHECK(mm_ruled_level(&m, &r) == MM_OK);
    /* a well cared for unit is happy under any rule that is on; off is always plain */
    mm_init(&m);
    m.care = 90;
    mm_refresh_level(&m);
    CHECK(mm_ruled_level(&m, &r) == MM_HIGH);
    CHECK(mm_rule_set(&r, 0, 0, -1) == 1);
    CHECK(mm_ruled_level(&m, &r) == MM_OK);
    m.days_no_care = 200;
    CHECK(mm_ruled_level(&m, &r) == MM_OK);
    /* a bad value changes nothing */
    mm_rule_init(&r);
    CHECK(mm_rule_set(&r, 0, 61, 1) == 0 && r.on == 1 && r.sad_after_days == 7 && r.below_plain == 0);
    CHECK(mm_rule_set(&r, 2, 5, 0) == 0 && mm_rule_set(&r, 1, -1, 0) == 0 && mm_rule_set(&r, 1, 5, 2) == 0);
    CHECK(r.sad_after_days == 7);
    /* the saved rule comes back; a damaged one gives the start rule */
    CHECK(mm_rule_set(&r, 1, 21, 1) == 1);
    mm_rule_store(&r, b);
    CHECK(mm_rule_load(&saved, b, MM_RULE_BYTES) == 1 && saved.on == 1 && saved.sad_after_days == 21 && saved.below_plain == 1);
    b[2] = 0;
    CHECK(mm_rule_load(&saved, b, MM_RULE_BYTES) == 0 && saved.sad_after_days == 7 && saved.below_plain == 0);
    b[2] = 21;
    b[0] = 0;
    CHECK(mm_rule_load(&saved, b, MM_RULE_BYTES) == 0);
    CHECK(mm_rule_load(&saved, 0, MM_RULE_BYTES) == 0 && saved.on == 1);
}

/* Patch MC01: a conversation is care. */
static void test_talk(void)
{
    /* a record that is too short is refused before a byte of it is read */
    {
        mm_t short_m;
        const uint8_t three[3] = {MM_MAGIC, MM_VERSION, 50};
        CHECK(mm_load(&short_m, three, 3) == 0 && mm_load(&short_m, three, 0) == 0);
    }
    mm_t m;
    mm_init(&m);
    /* a spoken line with no listening before it (an alarm, an announcement) is not a conversation */
    CHECK(mm_heard_step(&m, 0, 1, 1000) == 0);
    /* listening, a thinking gap, then the answer: one conversation, seen once */
    CHECK(mm_heard_step(&m, 1, 0, 2000) == 0);
    CHECK(mm_heard_step(&m, 0, 0, 3000) == 0);
    CHECK(mm_heard_step(&m, 0, 1, 4000) == 1);
    CHECK(mm_heard_step(&m, 0, 1, 5000) == 0);
    /* an answer long after the listening ended does not belong to it */
    CHECK(mm_heard_step(&m, 1, 0, 10000) == 0);
    CHECK(mm_heard_step(&m, 0, 1, 10000 + MM_HEARD_WINDOW_MS + 1000) == 0);

    mm_init(&m);
    CHECK(mm_talk(&m, 1000) == 1 && m.care == MM_CARE_START + MM_TALK_POINTS && m.talks_today == 1 && m.dirty);
    CHECK(m.last_kind == MM_CARE_TALK);
    CHECK(mm_talk(&m, 1000 + MM_TALK_GAP_MS - 1) == 0 && m.talks_today == 1); /* too soon after the last one */
    uint32_t t = 1000;
    for (int i = 1; i < MM_TALKS_PER_DAY; i++) {
        t += MM_TALK_GAP_MS;
        CHECK(mm_talk(&m, t) == 1);
    }
    CHECK(m.talks_today == MM_TALKS_PER_DAY);
    CHECK(mm_talk(&m, t + MM_TALK_GAP_MS) == 0 && m.talks_today == MM_TALKS_PER_DAY); /* the day's cap */
    CHECK(mm_pet(&m, t + 2 * MM_TALK_GAP_MS) == 1 && m.last_kind == MM_CARE_PET);  /* pets have their own cap */

    /* the owner's case: a week with no pet shows the sad face, and one conversation clears it */
    mm_rule_t r;
    mm_rule_init(&r);
    CHECK(r.talk == 1);
    mm_init(&m);
    mm_new_day(&m, 3000);
    mm_new_day(&m, 3008);
    CHECK(m.days_no_care >= 7 && mm_ruled_level(&m, &r) == MM_LOW);
    CHECK(mm_talk(&m, 5000) == 1 && m.days_no_care == 0 && mm_ruled_level(&m, &r) != MM_LOW);
    /* a day with a conversation and no pet is not a day without care */
    mm_new_day(&m, 3009);
    CHECK(m.days_no_care == 0 && m.talks_today == 0);
    mm_new_day(&m, 3010);
    CHECK(m.days_no_care == 1);

    /* the record keeps the conversations and the kind, and still reads a record from before this patch */
    uint8_t rec[MM_REC_BYTES];
    mm_t n;
    mm_init(&m);
    mm_new_day(&m, 4000);
    mm_talk(&m, 1000);
    mm_store(&m, rec);
    CHECK(mm_load(&n, rec, MM_REC_BYTES) == 1 && n.talks_today == 1 && n.last_kind == MM_CARE_TALK && n.day == 4000);
    CHECK(mm_load(&n, rec, MM_REC_BYTES_V1) == 0);
    uint8_t old[MM_REC_BYTES_V1] = {MM_MAGIC, 1, 77, 5, 0xC4, 0x09, 3, 0};
    old[7] = mm_checksum(old, MM_REC_BYTES_V1);
    CHECK(mm_load(&n, old, MM_REC_BYTES_V1) == 1 && n.care == 77 && n.pets_today == 5 && n.day == 2500 && n.days_no_care == 3);
    CHECK(n.talks_today == 0 && n.last_kind == MM_CARE_NONE);
    CHECK(strcmp(mm_kind_word(MM_CARE_TALK), "talk") == 0 && strcmp(mm_kind_word(MM_CARE_PET), "pet") == 0 &&
          strcmp(mm_kind_word(MM_CARE_NONE), "none") == 0);

    /* the rule: talk is saved, a rule from before this patch is read with talk on, and a bad value is refused */
    uint8_t b[MM_RULE_BYTES];
    CHECK(mm_rule_set_talk(&r, 0) == 1 && r.talk == 0);
    CHECK(mm_rule_set_talk(&r, -1) == 1 && r.talk == 0);
    CHECK(mm_rule_set_talk(&r, 2) == 0 && r.talk == 0);
    mm_rule_store(&r, b);
    mm_rule_t saved;
    CHECK(mm_rule_load(&saved, b, MM_RULE_BYTES) == 1 && saved.talk == 0);
    CHECK(mm_rule_load(&saved, b, MM_RULE_BYTES_V1) == 1 && saved.talk == 1);
    b[4] = 2;
    CHECK(mm_rule_load(&saved, b, MM_RULE_BYTES) == 0);
}

int main(void)
{
    test_days();
    test_pets();
    test_days_pass();
    test_levels();
    test_record();
    test_days_without_care();
    test_rule();
    test_talk();
    if (failures) {
        printf("%d failure(s)\n", failures);
        return 1;
    }
    printf("mood core: all passed\n");
    return 0;
}
