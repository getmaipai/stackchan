/* Host test of the robot screen kit data (patch UX36): exactly three setup screens, every screen has every string in all six languages, every screen declares a title and a caption (or says why it has
 * none: the registry), every string fits its budget, every color pair of the token table is readable, the helpers behave (the adopting ring steps, the QR module size, the Wi-Fi join text), and a
 * screen with a missing language, with neither a caption nor a reason, or with a fake id fails. Build: cc -std=c99 -Wall -Wextra -Werror -I<dir with maipai_boot_ui_core.h> boot_ui_core_test.c -lm */
#include <math.h>
#include <stdio.h>
#include "maipai_boot_ui_core.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

static const char* key_of(int id) { return (id >= 0 && id < MBU_S_COUNT) ? MBU_STR[id].key : "?"; }   /* a fake id has no key */

static double lin(int c8)
{
    const double c = c8 / 255.0;
    return c <= 0.03928 ? c / 12.92 : pow((c + 0.055) / 1.055, 2.4);
}
static double lum(uint32_t rgb) { return 0.2126 * lin((int)(rgb >> 16 & 255)) + 0.7152 * lin((int)(rgb >> 8 & 255)) + 0.0722 * lin((int)(rgb & 255)); }
static double contrast(uint32_t a, uint32_t b)
{
    double x = lum(a), y = lum(b);
    if (x < y) { const double t = x; x = y; y = t; }
    return (x + 0.05) / (y + 0.05);
}

int main(void)
{
    /* every screen draws in all six languages */
    for (int i = 0; i < MBU_SCR_COUNT; i++) {
        CHECK(MBU_SCREENS[i].name != NULL && MBU_SCREENS[i].name[0] != '\0');
        CHECK(mbu_screen_missing(MBU_STR, MBU_S_COUNT, &MBU_SCREENS[i]) == 0);
        CHECK(MBU_SCREENS[i].objects >= 1 && MBU_SCREENS[i].objects <= 12);   /* at most 12 objects a screen */
        for (int j = i + 1; j < MBU_SCR_COUNT; j++) CHECK(strcmp(MBU_SCREENS[i].name, MBU_SCREENS[j].name) != 0);
        CHECK(mbu_screen_by_name(MBU_SCREENS[i].name) == i);
    }
    CHECK(mbu_screen_by_name("no such screen") == -1);
    CHECK(MBU_SCR_COUNT == 17 && MBU_SCR_UPDATE_USB == MBU_SCR_COUNT - 1 && strcmp(MBU_SCREENS[MBU_SCR_UPDATE_USB].name, "update_usb") == 0);
    /* the title and caption rule: every registered screen declares a title string and a caption string or a reason it has none */
    for (int i = 0; i < MBU_SCR_COUNT; i++) {
        const int r = mbu_screen_registry_check(MBU_STR, MBU_S_COUNT, &MBU_SCREENS[i]);
        if (r != 0) printf("registry: %s fails with %d\n", MBU_SCREENS[i].name, r);
        CHECK(r == 0);
        CHECK(MBU_SCREENS[i].title != MBU_NONE && strlen(key_of(MBU_SCREENS[i].title)) > 0);
        CHECK(MBU_SCREENS[i].caption != MBU_NONE || (MBU_SCREENS[i].no_caption != NULL && strncmp(MBU_SCREENS[i].no_caption, "no caption: ", 12) == 0));
        CHECK(MBU_SCREENS[i].anim < MBU_ANIM_COUNT);
    }
    {   /* the oracle can fail: a screen that declares neither a caption nor a reason, no title, both, a fake id, an empty reason */
        const mbu_screen_t good = {"good", 2, {MBU_S_WL_TITLE, MBU_S_UPD_CAPTION}, MBU_S_WL_TITLE, MBU_S_UPD_CAPTION, NULL, 1, 2, 0};
        const mbu_screen_t reason = {"reason", 1, {MBU_S_WL_TITLE}, MBU_S_WL_TITLE, MBU_NONE, "no caption: the rows are the content", 0, 2, 0};
        const mbu_screen_t neither = {"neither", 1, {MBU_S_WL_TITLE}, MBU_S_WL_TITLE, MBU_NONE, NULL, 0, 2, 0};
        const mbu_screen_t no_title = {"no_title", 1, {MBU_S_UPD_CAPTION}, MBU_NONE, MBU_S_UPD_CAPTION, NULL, 0, 2, 0};
        const mbu_screen_t both = {"both", 2, {MBU_S_WL_TITLE, MBU_S_UPD_CAPTION}, MBU_S_WL_TITLE, MBU_S_UPD_CAPTION, "no caption: x", 0, 2, 0};
        const mbu_screen_t fake_id = {"fake_id", 2, {MBU_S_WL_TITLE, 200}, MBU_S_WL_TITLE, 200, NULL, 0, 2, 0};
        const mbu_screen_t not_own = {"not_own", 1, {MBU_S_WL_TITLE}, MBU_S_WL_TITLE, MBU_S_UPD_CAPTION, NULL, 0, 2, 0};
        const mbu_screen_t empty_reason = {"empty_reason", 1, {MBU_S_WL_TITLE}, MBU_S_WL_TITLE, MBU_NONE, "", 0, 2, 0};
        CHECK(mbu_screen_registry_check(MBU_STR, MBU_S_COUNT, &good) == 0);
        CHECK(mbu_screen_registry_check(MBU_STR, MBU_S_COUNT, &reason) == 0);
        CHECK(mbu_screen_registry_check(MBU_STR, MBU_S_COUNT, &neither) == 2);
        CHECK(mbu_screen_registry_check(MBU_STR, MBU_S_COUNT, &no_title) == 1);
        CHECK(mbu_screen_registry_check(MBU_STR, MBU_S_COUNT, &both) == 3);
        CHECK(mbu_screen_registry_check(MBU_STR, MBU_S_COUNT, &fake_id) == 4);
        CHECK(mbu_screen_registry_check(MBU_STR, MBU_S_COUNT, &not_own) == 4);
        CHECK(mbu_screen_registry_check(MBU_STR, MBU_S_COUNT, &empty_reason) == 5);
        CHECK(mbu_screen_registry_check(MBU_STR, MBU_S_COUNT, NULL) == 4);
        printf("registry checks done\n");
    }
    /* the keys: every screen's strings follow <screen>_title and <screen>_caption (the setup screens keep the keys of first-boot-screens.md) */
    CHECK(strcmp(key_of(MBU_SCREENS[MBU_SCR_BOOT].title), "BOOT_TITLE") == 0 && strcmp(key_of(MBU_SCREENS[MBU_SCR_BOOT].caption), "BOOT_CAPTION") == 0);
    CHECK(strcmp(key_of(MBU_SCREENS[MBU_SCR_UPDATE].title), "UPD_TITLE") == 0 && strcmp(key_of(MBU_SCREENS[MBU_SCR_UPDATE].caption), "UPD_CAPTION") == 0);
    CHECK(MBU_SCREENS[MBU_SCR_WIFI_LIST].caption == MBU_NONE && MBU_SCREENS[MBU_SCR_SETTINGS].caption == MBU_NONE);
    /* exactly three setup screens, in the owner's order; every other screen is a system screen */
    CHECK(MBU_SETUP_SCREENS == 3);
    CHECK(strcmp(MBU_SCREENS[0].name, "wifi_setup") == 0 && strcmp(MBU_SCREENS[1].name, "adopting") == 0 && strcmp(MBU_SCREENS[2].name, "connect_computer") == 0);
    /* UX36c: the waiting sub-state is the fourth screen of the setup flow (shown instead of connect_computer while a computer is on the USB port, the install not started): its own id after the system screens */
    CHECK(MBU_SCR_WAIT_ADOPT == MBU_SCR_COUNT - 2 && strcmp(MBU_SCREENS[MBU_SCR_WAIT_ADOPT].name, "wait_adopt") == 0 && mbu_screen_by_name("wait_adopt") == MBU_SCR_WAIT_ADOPT);
    CHECK(strcmp(key_of(MBU_SCREENS[MBU_SCR_WAIT_ADOPT].title), "WAIT_TITLE") == 0 && strcmp(key_of(MBU_SCREENS[MBU_SCR_WAIT_ADOPT].caption), "WAIT_LINE") == 0);
    CHECK(MBU_SCREENS[MBU_SCR_WAIT_ADOPT].anim == MBU_ANIM_WAIT_DOTS && MBU_SCREENS[MBU_SCR_WAIT_ADOPT].objects == 2);
    CHECK(strcmp(MBU_STR[MBU_S_WAIT_TITLE].t[0], "Waiting for adoption") == 0 && strcmp(MBU_STR[MBU_S_WAIT_LINE].t[0], "Open the dashboard on your computer and press Adopt") == 0);
    CHECK(MBU_SCREENS[MBU_SCR_WIFI_SETUP].objects == 3);   /* root, canvas and the lv_qrcode object */
    CHECK(MBU_SCREENS[MBU_SCR_CHANGE_WIFI].anim == MBU_ANIM_WIFI_PULSE && MBU_SCREENS[MBU_SCR_WIFI_SETUP].anim == MBU_ANIM_WIFI_PULSE);
    CHECK(mbu_screen_by_name("pairing") == -1 && mbu_screen_by_name("join") == -1 && mbu_screen_by_name("code") == -1 && mbu_screen_by_name("welcome") == -1);   /* the removed screens stay removed */
    /* every string of the revised table is there, and no string of a removed screen */
    CHECK(MBU_S_COUNT >= 40);
    for (int s = 0; s < MBU_S_COUNT; s++) {
        CHECK(strcmp(MBU_STR[s].key, "PAIR_TITLE") != 0 && strcmp(MBU_STR[s].key, "CODE_TITLE") != 0 && strcmp(MBU_STR[s].key, "JOIN_ALT") != 0 && strcmp(MBU_STR[s].key, "KEEP") != 0);
        CHECK(strcmp(MBU_STR[s].key, "ERR_PASS") != 0 && strcmp(MBU_STR[s].key, "ERR_HOST") != 0 && strcmp(MBU_STR[s].key, "ST_WAIT") != 0);
        CHECK(strcmp(MBU_STR[s].key, "UPD_WARN") != 0 && strcmp(MBU_STR[s].key, "BOOT_HINT") != 0);   /* renamed to the caption keys */
    }

    /* every string: text in all languages, one row, no em dash, a 16 px fallback listed when it is over 24 characters */
    int non_ascii[MBU_LANGS] = {0};
    for (int s = 0; s < MBU_S_COUNT; s++) {
        CHECK(MBU_STR[s].px == 20 || MBU_STR[s].px == 16);
        for (int l = 0; l < MBU_LANGS; l++) {
            const char* t = mbu_str(s, l);
            CHECK(t != NULL);
            if (t == NULL) { printf("missing %s lang %d\n", MBU_STR[s].key, l); continue; }
            const int n = mbu_utf8_len(t);
            CHECK(strstr(t, "\xE2\x80\x94") == NULL && strstr(t, "\xE2\x80\x93") == NULL);   /* no em or en dash */
            CHECK(strchr(t, '\n') == NULL);                                                 /* one row, never a line break */
            CHECK(n <= (strcmp(MBU_STR[s].key, "WAIT_LINE") == 0 ? 56 : 44));   /* the waiting caption is the owner's two 16 px rows (UX36c); every other string is at most 44 */
            if (n > 24 && MBU_STR[s].px != 16 && !MBU_STR[s].fallback16) { printf("over 24 characters without a listed 16 px fallback: %s lang %d (%d)\n", MBU_STR[s].key, l, n); fails++; }
            for (const char* p = t; *p; p++) if ((unsigned char)*p >= 0x80) non_ascii[l] = 1;
        }
    }
    CHECK(non_ascii[1] && non_ascii[2] && non_ascii[3] && non_ascii[4] && non_ascii[5]);      /* real accents in es, fr, de, pt, it */
    CHECK(strstr(mbu_str(MBU_S_HELLO, 0), "{name}") != NULL);
    CHECK(strcmp(mbu_str(MBU_S_WIFI_RETRY, 99), "Try again") == 0);                           /* an unknown language is English */
    CHECK(strcmp(mbu_str(MBU_S_WIFI_TITLE, 0), "Set up Wi-Fi") == 0 && strcmp(mbu_str(MBU_S_STEP_FACE, 0), "Getting my face...") == 0 && strcmp(mbu_str(MBU_S_HELLO, 0), "Hello, I'm {name}") == 0);
    CHECK(strcmp(mbu_str(MBU_S_ADOPT_TITLE, 0), "Setting me up") == 0 && strcmp(mbu_str(MBU_S_STEP_START, 0), "Getting started...") == 0);   /* the revised adopting screen */
    CHECK(strcmp(mbu_str(MBU_S_USB_FINISH_LINE, 0), "Open the dashboard on your computer") == 0 && strcmp(mbu_str(MBU_S_USB_START_LINE, 0), "Plug me into your computer") == 0);
    CHECK(mbu_str(MBU_S_COUNT, 0) == NULL && mbu_str(-1, 0) == NULL);

    /* a screen with a missing language fails, and so does a fake id */
    static const mbu_str_t fake[2] = {{"A", 20, 0, {"a", "b", "c", "d", "e", "f"}}, {"B", 20, 0, {"a", "b", "c", "d", "e", NULL}}};
    const mbu_screen_t ok_screen = {"ok", 1, {0}, 0, MBU_NONE, "no caption: test", 1, 3, 0};
    const mbu_screen_t gap_screen = {"gap", 2, {0, 1}, 0, 1, NULL, 1, 3, 0};   /* string 1 has no Italian */
    const mbu_screen_t fake_screen = {"fake", 1, {200}, 0, MBU_NONE, "no caption: test", 1, 3, 0};   /* no such string */
    CHECK(mbu_screen_missing(fake, 2, &ok_screen) == 0);
    CHECK(mbu_screen_missing(fake, 2, &gap_screen) == 1);
    CHECK(mbu_screen_missing(fake, 2, &fake_screen) == MBU_LANGS);

    /* every contrast pair of the token table is readable (QR: 7 to 1) */
    for (int i = 0; i < MBU_N_PAIRS; i++) {
        const double c = contrast(MBU_PAIRS[i].fg, MBU_PAIRS[i].bg);
        if (c * 10.0 < MBU_PAIRS[i].min_x10) { printf("contrast %s is %.2f\n", MBU_PAIRS[i].name, c); fails++; }
    }
    CHECK(contrast(MBU_C_TEXT, MBU_C_BASE) > 19.0 && contrast(MBU_C_TEXT, MBU_C_BASE) < 19.2);   /* the number of the design note */
    CHECK(contrast(MBU_C_TEXT, MBU_C_ACCENT) < 4.5);                                               /* white on the accent is the pair the design avoids */
    CHECK(MBU_CHIP_TINT(MBU_C_GOOD) == 0x21403Fu);

    /* subst and short names */
    char out[64];
    mbu_subst("Hello, I'm {name}", "Nova", out, sizeof(out));
    CHECK(strcmp(out, "Hello, I'm Nova") == 0);
    mbu_subst("{name} trouvé", "x", out, sizeof(out));
    CHECK(strcmp(out, "x trouvé") == 0);
    mbu_subst("Hello, I'm {name}", "abcdefghij", out, 10);
    CHECK(strlen(out) == 9);
    CHECK(mbu_short_name("studio-mac.local", 20, out, sizeof(out)) == 16 && strcmp(out, "studio-mac.local") == 0);   /* fits: unchanged */
    mbu_short_name("living-room-computer.local", 18, out, sizeof(out));
    CHECK(strcmp(out, "living-room...") == 0);                                                                       /* no dot fits: the last hyphen that leaves room */
    CHECK((int)strlen(out) <= 18);
    mbu_short_name("workshop-living-room-computer.family.local", 40, out, sizeof(out));
    CHECK(strcmp(out, "workshop-living-room-computer.family...") == 0);                                             /* a dot beats a hyphen */
    mbu_short_name("a.very-long-hostname.example.com", 20, out, sizeof(out));
    CHECK(strcmp(out, "a.very-long...") == 0);
    mbu_short_name("workshop.family.local", 14, out, sizeof(out));
    CHECK(strcmp(out, "workshop...") == 0);                                                                          /* the last dot that leaves room */
    mbu_short_name("Ñandú-ordenador-grande", 10, out, sizeof(out));
    CHECK(strlen(out) <= 10 && strcmp(out + strlen(out) - 3, "...") == 0);
    for (const unsigned char* p = (const unsigned char*)out; *p; p++) CHECK(*p < 0x80 || *p >= 0xC0 || p > (const unsigned char*)out);   /* never starts mid-letter */

    /* motion data: the dots cycle every 400 ms over 3 steps */
    CHECK(mbu_dots_active(0) == 0 && mbu_dots_active(399) == 0 && mbu_dots_active(400) == 1 && mbu_dots_active(800) == 2 && mbu_dots_active(1200) == 0);

    /* the adopting ring: four steps at 0, 33, 66 and 100 percent; the end is the check and the face and keeps the full ring */
    CHECK(mbu_adopt_percent(0) == 0 && mbu_adopt_percent(1) == 33 && mbu_adopt_percent(2) == 66 && mbu_adopt_percent(3) == 100 && mbu_adopt_percent(4) == 100);
    CHECK(mbu_adopt_percent(-5) == 0 && mbu_adopt_percent(99) == 66);   /* past the last step is the last step (6, 66 percent) */
    /* UX36d: steps 5 (waiting for the computer to approve) and 6 (check the dashboard) sit at 66 percent; MBU_ADOPT_STEPS stays 4 for the progress */
    CHECK(MBU_ADOPT_LAST == 6 && mbu_adopt_percent(5) == 66 && mbu_adopt_percent(6) == 66 && mbu_adopt_deg(5) == mbu_adopt_deg(2) && mbu_adopt_deg(6) == 237);
    CHECK(mbu_adopt_deg(0) == 0 && mbu_adopt_deg(1) == 118 && mbu_adopt_deg(2) == 237 && mbu_adopt_deg(3) == 360);
    CHECK(MBU_ADOPT_STEPS == 4);
    /* UX36d: the two captions of a host that has not approved: six languages (the loop above proves each is there, one row or two, no dash), the English approve line is over 24 characters and so listed with
     * its 16 px fallback (two 16 px rows, broken between words), the check line is short; both are in the adopting entry of the registry */
    CHECK(strcmp(MBU_STR[MBU_S_STEP_APPROVE].key, "STEP_APPROVE") == 0 && strcmp(MBU_STR[MBU_S_STEP_CHECK].key, "STEP_CHECK") == 0);
    CHECK(strcmp(mbu_str(MBU_S_STEP_APPROVE, 0), "Waiting for your computer to approve") == 0 && strcmp(mbu_str(MBU_S_STEP_CHECK, 0), "Check the dashboard") == 0);
    CHECK(mbu_utf8_len(mbu_str(MBU_S_STEP_APPROVE, 0)) > 24 && MBU_STR[MBU_S_STEP_APPROVE].fallback16 == 1 && mbu_utf8_len(mbu_str(MBU_S_STEP_CHECK, 0)) <= 24);
    CHECK(mbu_str_in(MBU_STR, MBU_S_COUNT, MBU_S_STEP_APPROVE, 5) != NULL && mbu_str_in(MBU_STR, MBU_S_COUNT, MBU_S_STEP_CHECK, 5) != NULL);
    {
        int in_adopting = 0;
        for (int i = 0; i < MBU_SCREENS[MBU_SCR_ADOPTING].n; i++) in_adopting += (MBU_SCREENS[MBU_SCR_ADOPTING].str[i] == MBU_S_STEP_APPROVE) + (MBU_SCREENS[MBU_SCR_ADOPTING].str[i] == MBU_S_STEP_CHECK);
        CHECK(in_adopting == 2);
    }

    /* the layout: title bar, caption row, and the boxes of the moving parts all inside the glass and clear of each other */
    CHECK(MBU_TITLE_BAR_H == 32 && MBU_TITLE_BASELINE == 24 && MBU_TITLE_X == 16 && MBU_CAP_Y == 200 && MBU_CAP_BOTTOM == 224 && MBU_CAP_H == 24);
    CHECK(MBU_QR_Y >= MBU_TITLE_BAR_H && MBU_QR_Y + MBU_QR_FRAME <= MBU_CAP_Y);
    CHECK(MBU_RING_CY - MBU_RING_D / 2 >= MBU_TITLE_BAR_H && MBU_RING_CY + MBU_RING_D / 2 <= MBU_CAP_Y - 8);
    CHECK(MBU_USB_X >= 0 && MBU_USB_X + MBU_USB_W <= MBU_W && MBU_USB_Y >= MBU_TITLE_BAR_H && MBU_USB_Y + MBU_USB_H <= 186);   /* a two-row caption starts at y 186 */
    CHECK(MBU_DISC_CY - 48 >= MBU_TITLE_BAR_H && MBU_DOTS_Y + 6 < MBU_CAP_Y);
    CHECK(MBU_BAR_X + MBU_BAR_W <= MBU_W - 16 && MBU_BAR_Y + MBU_BAR_H < MBU_CAP_Y);

    /* the QR: sizes by text length at error level medium (version 3 holds 42 bytes), module pixels that keep the white square inside the 152 px frame */
    CHECK(mbu_qr_size_for_len(1) == 21 && mbu_qr_size_for_len(14) == 21 && mbu_qr_size_for_len(15) == 25 && mbu_qr_size_for_len(26) == 25 && mbu_qr_size_for_len(27) == 29);
    CHECK(mbu_qr_size_for_len(42) == 29 && mbu_qr_size_for_len(43) == 33 && mbu_qr_size_for_len(62) == 33 && mbu_qr_size_for_len(63) == 37 && mbu_qr_size_for_len(213) == 57 && mbu_qr_size_for_len(214) == 0);
    CHECK(mbu_qr_module_px(21) == 4 && mbu_qr_module_px(25) == 4 && mbu_qr_module_px(29) == 4 && mbu_qr_module_px(33) == 3 && mbu_qr_module_px(37) == 3 && mbu_qr_module_px(57) == 2 && mbu_qr_module_px(0) == 0);
    for (int size = 21; size <= 57; size += 4) CHECK((size + 8) * mbu_qr_module_px(size) <= MBU_QR_FRAME);
    CHECK((29 + 8) * 4 == 148);              /* the placeholder join text (version 3) fills 148 of the 152 px frame */

    /* the Wi-Fi join text */
    char jt[128];
    CHECK(mbu_wifi_join_text("stackchan-A1B2", "k7Qm2xVd9R", jt, sizeof(jt)) == 42 && strcmp(jt, "WIFI:T:WPA;S:stackchan-A1B2;P:k7Qm2xVd9R;;") == 0);
    CHECK(mbu_qr_size_for_len((int)strlen(jt)) == 29);
    mbu_wifi_join_text("a;b", "p:w\\d,\"x", jt, sizeof(jt));
    CHECK(strcmp(jt, "WIFI:T:WPA;S:a\\;b;P:p\\:w\\\\d\\,\\\"x;;") == 0);   /* ; : \ , " in a name or password are escaped */
    CHECK(mbu_wifi_join_text("stackchan-A1B2", "k7Qm2xVd9R", jt, 10) == 9 && strlen(jt) == 9);   /* cut to the buffer, never past it */

    if (fails) { printf("%d failed\n", fails); return 1; }
    printf("all passed\n");
    return 0;
}
