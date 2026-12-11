/* Host test of the setup QR text core (patch SF138). */
#include <stdio.h>
#include <string.h>
#include "maipai_setupqr_core.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

int main(void)
{
    /* Which screen: adoption in progress wins; Wi-Fi ok means no setup screen at all. */
    CHECK(msq_screen(1, 1, 1, 1, 0) == MSQ_SCREEN_NONE && msq_screen(0, 1, 0, 0, 0) == MSQ_SCREEN_NONE);
    CHECK(msq_screen(1, 0, 1, 1, 0) == MSQ_SCREEN_WIFI);
    CHECK(msq_screen(1, 1, 1, 1, 1) == MSQ_SCREEN_ADOPTING && msq_screen(1, 0, 1, 1, 1) == MSQ_SCREEN_ADOPTING);
    CHECK(msq_screen(0, 0, 0, 0, 0) == MSQ_SCREEN_COMPUTER_START);
    CHECK(msq_screen(0, 0, 1, 0, 0) == MSQ_SCREEN_COMPUTER_FINISH);
    CHECK(msq_screen(0, 0, 1, 1, 0) == MSQ_SCREEN_COMPUTER_START);  /* a record that was applied makes the robot adopted in practice; the caller says adopted */
    /* Which services start: an adopted robot starts the whole hotspot; a robot that is not adopted starts none (patch SF149). */
    CHECK(msq_services(1) == (MSQ_SVC_AP | MSQ_SVC_DNS | MSQ_SVC_PORTAL | MSQ_SVC_IMPROV));
    CHECK(msq_services(0) == 0 && (msq_services(0) & MSQ_SVC_AP) == 0 && (msq_services(0) & MSQ_SVC_DNS) == 0);
    CHECK((msq_services(0) & MSQ_SVC_PORTAL) == 0 && (msq_services(0) & MSQ_SVC_IMPROV) == 0);
    /* The screen and the services agree: the Connect to computer screens never come with a hotspot. */
    for (int adopted = 0; adopted < 2; adopted++) for (int ver = 0; ver < 2; ver++) for (int done = 0; done < 2; done++) {
        int sc = msq_screen(adopted, 0, ver, done, 0);
        if (sc == MSQ_SCREEN_COMPUTER_START || sc == MSQ_SCREEN_COMPUTER_FINISH) CHECK(msq_services(adopted) == 0);
        if (sc == MSQ_SCREEN_WIFI) CHECK(msq_services(adopted) == MSQ_SVC_HOTSPOT);
    }
    /* The unplug cases (patch SF150). */
    /* marker set (record written, never applied), no valid app: Finish setup */
    CHECK(msq_boot_screen(0, 0, 0, 1, 0, 0) == MSQ_SCREEN_COMPUTER_FINISH);
    /* marker set, record applied and adoption in progress, but the app is damaged: Finish setup */
    CHECK(msq_boot_screen(0, 1, 0, 1, 1, 1) == MSQ_SCREEN_COMPUTER_FINISH);
    /* no marker and no record, no valid app: Start setup */
    CHECK(msq_boot_screen(0, 0, 0, 0, 0, 0) == MSQ_SCREEN_COMPUTER_START);
    /* marker set, app boots, record applied, host never connects: Adopting (until finish, or the 10 minute cap) */
    CHECK(msq_boot_screen(1, 1, 1, 1, 1, 1) == MSQ_SCREEN_ADOPTING && msq_boot_screen(1, 1, 0, 1, 1, 1) == MSQ_SCREEN_ADOPTING);
    /* finished (adopting cleared), Wi-Fi saved: the regular screen */
    CHECK(msq_boot_screen(1, 1, 1, 1, 1, 0) == MSQ_SCREEN_NONE);
    /* finished but Wi-Fi gone: the Wi-Fi screen */
    CHECK(msq_boot_screen(1, 1, 0, 1, 1, 0) == MSQ_SCREEN_WIFI);
    /* app boots, record written but not applied (the applier refused it), no Wi-Fi, not adopted: Finish setup */
    CHECK(msq_boot_screen(1, 0, 0, 1, 0, 0) == MSQ_SCREEN_COMPUTER_FINISH);
    /* fresh robot: Start setup */
    CHECK(msq_boot_screen(1, 0, 0, 0, 0, 0) == MSQ_SCREEN_COMPUTER_START);
    /* Is a computer on the USB port: the three states and the transitions (patch SF155). */
    {
        msq_usb_t u; msq_usb_init(&u);
        unsigned t = 0;
        CHECK(msq_usb_sample(&u, 0, t) == 0);                              /* (a) plug me in, nothing on the port */
        for (t = 100; t <= 5000; t += 100) CHECK(msq_usb_sample(&u, 0, t) == 0);   /* a charger sends no host signal: never (b) */
        /* a computer arrives: (b) only after the host signal has been steady for MSQ_USB_ON_MS */
        CHECK(msq_usb_sample(&u, 1, 5100) == 0);
        CHECK(msq_usb_sample(&u, 1, 5100 + MSQ_USB_ON_MS - 1) == 0);
        CHECK(msq_usb_sample(&u, 1, 5100 + MSQ_USB_ON_MS) == 1);           /* (b) waiting for adoption */
        /* a short gap does not flicker the screen */
        CHECK(msq_usb_sample(&u, 0, 7000) == 1 && msq_usb_sample(&u, 1, 7200) == 1);
        /* a start of connection that drops before the debounce never reaches (b) */
        msq_usb_t v; msq_usb_init(&v);
        CHECK(msq_usb_sample(&v, 1, 100) == 0 && msq_usb_sample(&v, 0, 600) == 0 && msq_usb_sample(&v, 1, 700) == 0 && msq_usb_sample(&v, 1, 1600) == 0 && msq_usb_sample(&v, 1, 1700) == 1);
        /* unplug in the middle: back to (a) after MSQ_USB_OFF_MS of silence, never earlier, and (b) again only after the full debounce */
        unsigned off = 20000;
        CHECK(msq_usb_sample(&u, 1, off - 10) == 1);
        CHECK(msq_usb_sample(&u, 0, off) == 1);
        CHECK(msq_usb_sample(&u, 0, off + MSQ_USB_OFF_MS - 1) == 1);
        CHECK(msq_usb_sample(&u, 0, off + MSQ_USB_OFF_MS) == 0);
        CHECK(msq_usb_sample(&u, 1, off + 2000) == 0 && msq_usb_sample(&u, 1, off + 2000 + MSQ_USB_ON_MS) == 1);
        /* the time counter wraps without a wrong switch */
        msq_usb_t w; msq_usb_init(&w);
        CHECK(msq_usb_sample(&w, 1, 0xFFFFFF00u) == 0 && msq_usb_sample(&w, 1, 0xFFFFFF00u + MSQ_USB_ON_MS) == 1);
    }
    /* First run never runs for an applied record or an adoption in progress (patch SF156). */
    CHECK(msq_first_run_allowed(0, 0, 0) == 1);                        /* a robot nobody has set up */
    CHECK(msq_first_run_allowed(1, 0, 0) == 0);                        /* answered before */
    CHECK(msq_first_run_allowed(0, 1, 0) == 0);                        /* record applied, finish flag absent (fr_done 0): never first run */
    CHECK(msq_first_run_allowed(0, 1, 1) == 0 && msq_first_run_allowed(0, 0, 1) == 0);   /* adopting, no host yet */
    CHECK(msq_boot_screen(1, 1, 1, 1, 1, 1) == MSQ_SCREEN_ADOPTING && msq_first_run_allowed(0, 1, 1) == 0);   /* record applied + adopting + no host: Adopting, never first run */
    /* The hub-link banner stays quiet while adopting; an adopted robot that lost approval gets the plain line. */
    for (int look = 1; look <= 3; look++) CHECK(msq_link_banner(1, look) == 0);
    CHECK(msq_link_banner(0, 3) == 2 && msq_link_banner(0, 1) == 1 && msq_link_banner(0, 2) == 1);
    if (fails) { printf("%d failed\n", fails); return 1; }
    printf("setupqr core: ok\n");
    return 0;
}
