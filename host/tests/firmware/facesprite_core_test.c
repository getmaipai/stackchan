/* Host test for the sprite face core (patches SF255a and SF255b): the data decodes to exactly the exporter's masks (the reference dump the Python test writes),
 * every state has its eyes for both styles, the blink frames exist and close to a pill, a state change happens behind a blink, still mode holds the rest pose,
 * and the 12536 glass mapping bugs stay fixed (speaking and listening never show happy; content is neutral).
 * cc -std=gnu99 -Wall -Wextra -Werror -I<hal dir> facesprite_core_test.c -o t && ./t [dump-dir] */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "maipai_facesprite_core.h"

static int failures;
#define CHECK(cond)                                        \
    do {                                                   \
        if (!(cond)) {                                     \
            printf("FAIL line %d: %s\n", __LINE__, #cond); \
            failures++;                                    \
        }                                                  \
    } while (0)

static uint8_t buf[320 * 240 * 3];

int main(int argc, char** argv)
{
    /* the state numbers are the exporter's order */
    static const char* const want[MFS_N_STATES] = {"neutral", "happy", "sad", "angry", "doubt", "sleepy", "speaking", "thinking", "listening", "surprised",
                                                   "love", "dizzy", "sleeping", "lowbat", "offline", "muted", "quiet"};
    CHECK(MFS_STATE_COUNT == MFS_N_STATES);
    for (int i = 0; i < MFS_N_STATES && i < MFS_STATE_COUNT; i++) CHECK(strcmp(MFS_STATE_NAMES[i], want[i]) == 0);
    CHECK(MFS_BLINK_LEVELS == 3);
    CHECK(MFS_STYLE_COUNT == 2);

    /* every state has both eyes in both styles, every sprite decodes, sits on the screen, and is lit */
    for (int style = 0; style < MFS_STYLE_COUNT; style++) {
        for (int st = 0; st < MFS_N_STATES; st++)
            for (int k = 0; k < 2; k++) CHECK(mfs_find(style, st, 0, k) >= 0);
        for (int lv = 1; lv <= MFS_BLINK_LEVELS; lv++)
            for (int k = 0; k < 2; k++) CHECK(mfs_find(style, MFS_BLINK_STATE, lv, k) >= 0);
    }
    for (unsigned i = 0; i < MFS_SPRITE_COUNT; i++) {
        const mfs_sprite_t* s = &MFS_SPRITES[i];
        CHECK(s->x >= 0 && s->y >= 0 && s->x + s->w <= 320 && s->y + s->h <= 240);
        const int32_t n = mfs_decode((int)i, buf, sizeof(buf), MFS_FACE_RGB565);
        CHECK(n == (int32_t)s->w * s->h * 3);
        uint32_t lit = 0;
        for (int32_t j = 0; j < s->w * s->h; j++) lit += buf[s->w * s->h * 2 + j];
        CHECK(lit > 0);
        CHECK(((uint16_t*)(void*)buf)[0] == MFS_FACE_RGB565);
        if (argc > 1) {   /* the A8 plane, for the Python test to compare with the exporter's masks */
            char path[512];
            snprintf(path, sizeof(path), "%s/%u.a8", argv[1], i);
            FILE* f = fopen(path, "wb");
            if (f) { fwrite(buf + s->w * s->h * 2, 1, (size_t)(s->w * s->h), f); fclose(f); }
        }
    }
    /* a short buffer and a bad index are refused */
    CHECK(mfs_decode(0, buf, 10, 0) == -1);
    CHECK(mfs_decode(-1, buf, sizeof(buf), 0) == -1);
    CHECK(mfs_decode((int)MFS_SPRITE_COUNT, buf, sizeof(buf), 0) == -1);
    /* the per-layer buffers cover every sprite of their layer */
    for (int l = 0; l < MFS_LAYERS; l++) CHECK(mfs_layer_cap(l) > 0 && mfs_layer_cap(l) <= sizeof(buf));

    /* the deepest blink frame is a flat pill: far wider than tall, and much lower than the open eye */
    for (int style = 0; style < MFS_STYLE_COUNT; style++) {
        const mfs_sprite_t* open = &MFS_SPRITES[mfs_find(style, MFS_NEUTRAL, 0, 0)];
        const mfs_sprite_t* shut = &MFS_SPRITES[mfs_find(style, MFS_BLINK_STATE, MFS_BLINK_LEVELS, 0)];
        CHECK(shut->h * 4 < shut->w);
        CHECK(shut->h * 6 < open->h);
        CHECK(shut->h >= 8);           /* a pill with body (the eye squashed down), never a hairline */
        CHECK(shut->w >= open->w);     /* squashed, never narrower than the eye */
    }

    /* the mapping bugs found on the 12536 glass */
    CHECK(mfs_state_of(MBE_HAPPY, 0, 0, 1, 0, 0, 0) == MFS_SPEAKING);
    CHECK(mfs_state_of(MBE_HAPPY, 0, 1, 0, 0, 0, 0) == MFS_LISTENING);
    CHECK(mfs_state_of(MBE_CONTENT, 0, 0, 0, 0, 0, 0) == MFS_NEUTRAL);
    CHECK(mfs_state_of(MBE_EXCITED, 0, 0, 1, 0, 0, 0) == MFS_SPEAKING);
    CHECK(mfs_state_of(MBE_NEUTRAL, 1, 0, 0, 0, 0, 0) == MFS_THINKING);
    CHECK(mfs_state_of(MBE_SAD, 0, 0, 1, 0, 0, 0) == MFS_SAD);
    CHECK(mfs_state_of(MBE_SLEEPING, 0, 1, 0, 0, 0, 0) == MFS_SLEEPING);
    CHECK(mfs_state_of(MBE_HAPPY, 0, 0, 0, 0, 1, 0) == MFS_QUIET);
    CHECK(mfs_state_of(MBE_NEUTRAL, 0, 0, 0, 1, 0, 0) == MFS_OFFLINE);
    CHECK(mfs_state_of(MBE_NEUTRAL, 0, 0, 0, 0, 0, 1) == MFS_MUTED);
    /* every state is reachable by its own name (the lab capture sets each one) */
    for (int st = 0; st < MFS_N_STATES; st++) CHECK(mfs_word_state(want[st]) == st);
    CHECK(mfs_word_state("nonsense") == -1);

    /* still mode: the rest pose, the state's own sprites at their exported places */
    {
        mfs_t e;
        mfs_out_t o;
        mfs_init(&e, 0, 7);
        e.still = 1;
        mfs_set_state(&e, MFS_SAD);
        for (int i = 0; i < 300; i++) mfs_step(&e, 20, &o);
        CHECK(o.dx == 0 && o.dy == 0 && o.blink_level == 0);
        CHECK(o.sprite[0] == mfs_find(0, MFS_SAD, 0, 0) && o.sprite[1] == mfs_find(0, MFS_SAD, 0, 1) && o.sprite[2] == mfs_find(0, MFS_SAD, 0, 2));
    }
    /* a state change happens behind a blink: the old eyes close, the new eyes open, and nothing else is ever shown */
    {
        mfs_t e;
        mfs_out_t o;
        mfs_init(&e, 1, 11);
        for (int i = 0; i < 10; i++) mfs_step(&e, 20, &o);
        mfs_set_state(&e, MFS_ANGRY);
        int saw_blink = 0, saw_angry = 0, other = 0;
        for (int i = 0; i < 30; i++) {
            mfs_step(&e, 10, &o);
            if (o.blink_level > 0) saw_blink = 1;
            else if (o.sprite[0] == mfs_find(1, MFS_ANGRY, 0, 0)) saw_angry = 1;
            else if (o.sprite[0] != mfs_find(1, MFS_NEUTRAL, 0, 0)) other = 1;
        }
        CHECK(saw_blink && saw_angry && !other);
    }
    /* blinks come every 2.5 to 6 s, never last 400 ms, and the gaze stays inside the drift */
    {
        mfs_t e;
        mfs_out_t o;
        mfs_init(&e, 0, 3);
        int closed_ms = 0, longest = 0, maxdx = 0;
        for (int i = 0; i < 6000; i++) {   /* 120 s */
            mfs_step(&e, 20, &o);
            if (o.blink_level > 0) { closed_ms += 20; if (closed_ms > longest) longest = closed_ms; } else closed_ms = 0;
            if (abs(o.dx) > maxdx) maxdx = abs(o.dx);
        }
        CHECK(e.blinks >= 120 / 6 && e.blinks <= 120 * 2 / 2.5 + 2);
        CHECK(longest < 400);
        CHECK(maxdx <= MFS_STYLE_DRIFT[0] * 22 / 10 + 1);
    }
    /* the decor drifts with the eyes (patch SF258): it follows the gaze at 60 percent, a loving face drifts a little, a sleeping one not at all */
    for (int style = 0; style < MFS_STYLE_COUNT; style++) {
        mfs_t e;
        mfs_out_t o;
        int moved = 0, maxm = 0, maxe = 0;
        mfs_init(&e, style, 5);
        for (int i = 0; i < 3000; i++) {   /* 60 s of a neutral face */
            mfs_step(&e, 20, &o);
            if (o.mdx != 0 || o.mdy != 0) moved++;
            if (abs(o.mdx) > maxm) maxm = abs(o.mdx);
            if (abs(o.dx) > maxe) maxe = abs(o.dx);
            CHECK(abs(o.mdx) <= (abs(o.dx) * 60 + 99) / 100 + 1);
        }
        CHECK(moved > 200);
        CHECK(maxm >= 2 && maxm < maxe);
        mfs_init(&e, style, 6);
        mfs_set_state(&e, MFS_LOVE);
        int lovedx = 0;
        for (int i = 0; i < 3000; i++) { mfs_step(&e, 20, &o); if (e.shown == MFS_LOVE && o.dx != 0) lovedx++; }
        CHECK(lovedx > 100);
        mfs_init(&e, style, 7);
        mfs_set_state(&e, MFS_SLEEPING);
        int sleepdx = 0;
        for (int i = 0; i < 3000; i++) { mfs_step(&e, 20, &o); if (e.shown == MFS_SLEEPING && (o.dx != 0 || o.mdx != 0)) sleepdx++; }
        CHECK(sleepdx == 0);
    }
    if (failures) { printf("%d failures\n", failures); return 1; }
    /* patch SF258b: every state of both picture styles reads the shared drift: the face moves over 20 s, except asleep and dizzy */
    {
        int spr_moving = 0, spr_still = 0;
    for (int style = 0; style < 2; style++) {
        for (int st = 0; st < MFS_N_STATES; st++) {
            mfs_t m;
            mfs_init(&m, style, 91u + (uint32_t)st);
            mfs_set_state(&m, st);
            mfs_out_t o;
            int lo = 1000, hi = -1000, mlo = 1000, mhi = -1000;
            for (int i = 0; i < 1000; i++) {
                mfs_step(&m, 20, &o);
                if (i > 100) { if (o.dx < lo) lo = o.dx; if (o.dx > hi) hi = o.dx; if (o.mdx < mlo) mlo = o.mdx; if (o.mdx > mhi) mhi = o.mdx; }
            }
            const int moves = hi > lo || mhi > mlo;
            const int still_ok = st == MFS_SLEEPING || st == MFS_DIZZY;
            if (moves) spr_moving++; else spr_still++;
            if (!still_ok && !moves) printf("picture style %d state %d does not move\n", style, st);
            CHECK(moves || still_ok);
        }
    }
        printf("picture faces: %d states move, %d still\n", spr_moving, spr_still);
    }
    printf("facesprite core ok: %u sprites, %u bytes\n", (unsigned)MFS_SPRITE_COUNT, (unsigned)MFS_DATA_BYTES);
    return 0;
}
