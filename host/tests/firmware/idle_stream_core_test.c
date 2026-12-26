/* Idle streaming for the name wake (patch IS01): the voice gate, the packet pack and the counters. Run by tests/test_firmware_fx_cores.py. */
#include "maipai_idle_stream_core.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

int main(void)
{
    int16_t quiet[64], loud[64];
    for (int i = 0; i < 64; i++) {
        quiet[i] = (i & 1) ? 30 : -30;
        loud[i]  = (i & 1) ? 3000 : -3000;
    }
    assert(isc_rms(quiet, 64) == 30);
    assert(isc_rms(loud, 64) == 3000);
    assert(isc_rms(quiet, 0) == 0);
    assert(isc_isqrt(0) == 0 && isc_isqrt(1) == 1 && isc_isqrt(99) == 9 && isc_isqrt(100) == 10);

    isc_gate_t g = {ISC_DEFAULT_GATE_RMS, 0, 0};
    assert(isc_gate_step(&g, 30) == 0 && g.held);        /* silence: dropped, kept */
    assert(isc_gate_step(&g, 30) == 0);
    assert(isc_gate_step(&g, 3000) == 2 && !g.held);     /* voice after silence: the kept chunk goes first */
    assert(isc_gate_step(&g, 30) == 1);                  /* hangover: three more chunks */
    assert(isc_gate_step(&g, 30) == 1);
    assert(isc_gate_step(&g, 30) == 1);
    assert(isc_gate_step(&g, 30) == 0);                  /* then silent again */
    assert(isc_gate_step(&g, 3000) == 2);
    assert(isc_gate_step(&g, 3000) == 1);                /* running voice: just this one */
    g.gate_rms = 0;                                      /* gate off: everything is sent */
    assert(isc_gate_step(&g, 0) == 1);

    uint8_t out[16];
    uint8_t pkt[4] = {1, 2, 3, 4};
    size_t used = isc_pack(out, sizeof(out), 0, pkt, 4);
    assert(used == 5 && out[0] == 4 && out[1] == 1 && out[4] == 4);
    used = isc_pack(out, sizeof(out), used, pkt, 4);
    assert(used == 10);
    assert(isc_pack(out, sizeof(out), used, pkt, 0) == used);   /* an empty packet is not sent */
    assert(isc_pack(out, 12, used, pkt, 4) == used);            /* a packet that does not fit is not cut */
    static uint8_t big[300];
    assert(isc_pack(out, sizeof(out), 0, big, 256) == 0);       /* over 255 bytes cannot carry a one byte length */

    isc_stats_t s;
    memset(&s, 0, sizeof(s));
    assert(isc_cpu_tenths(&s) == 0);
    s.enc_us = 6000;
    s.wall_us = 1000000;
    assert(isc_cpu_tenths(&s) == 6); /* 0.6 percent */
    assert(ISC_CHUNK_SAMPLES == 3840 && ISC_FRAME_SAMPLES * 1000 / 16000 == 60);
    puts("all passed");
    return 0;
}
