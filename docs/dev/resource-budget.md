# Resource budget: what each feature costs and what can run together

Placement: unit firmware, development notes. This page holds measured numbers only; a row marked "not measured" has no number yet. Measured on the shipped image (the `nofont` kind, asset store on, decision 37) unless the row says otherwise. Internal RAM is the scarce one: the memory gate is internal free median at least 40,000 bytes, lowest at least 24,000, largest block median at least 24,000 and lowest at least 16,000 (console `SystemInfo: mem` lines).

## Baseline

| Measure | Value | Source |
|---|---|---|
| Static internal RAM (data plus bss), plain image | 33,452 + 48,224 bytes | `xtensa-esp32s3-elf-size -A` of the b99 and b104 ELFs |
| Static internal RAM, nofont image | 33,468 + 48,496 bytes (288 bytes more than plain) | same, b117 |
| Idle, free median | about 86,200 bytes | plain proofs b99, b104 (630 s) |
| Boot dip (lowest during start-up, every image) | 39,828 bytes | the same proofs |
| Largest internal block, idle | 31,744 to 40,960 bytes | bench trains b88 to b115 |
| Flash: stock assets that do not fit the store | plain 4,463,226 bytes against the 0x320000 limit; nofont fits | decision 37 |

## What each feature costs while it runs (internal RAM unless said)

| Feature | Cost | Source |
|---|---|---|
| A pack game running (Color Memory, Mole Pop, Tic-Tac-Toe, Rock Paper Scissors) | 0.3 to 1.7 KB of free | b87 batch1 (UX29 one draw callback; was 9 to 14 KB before it) |
| The eight new grid games running | 0 to 2 KB of free (idle 65,620; during 63,676 to 65,940) | b88 new-games |
| A face recipe active (hose, retro_pixel, cartoon) | total free 65.7 KB, largest block 32,024 | b111 |
| Face drawing cost per talk refresh (pixels) | Big eyes 9,432 to 10,699 | b111 and b115 |
| Asset store first use (scan) and each store write | 8 KB of internal stack for a moment (task ends); 4 KB more PSRAM block | SF120 and SF122 |
| Private-network client linked, switched off | 0 (same free as without it) | travel-2026-11-16.md |
| Private-network client running (old tree) | free 40,115 to 44,531, lowest 31,632, largest block 23,552 | travel-2026-11-16.md; to be measured again on the shipped image |
| Draw buffer of 20 lines instead of 10 (not shipped) | 12.8 KB of free, flat box 5.7 ms instead of 7.1 ms | b88 display-lines-20 |
| Draw buffer of 40 lines | fails the gate (total free 28.2 KB, lowest 17,900) | b88 display-lines-40 |

## Combined proof (not measured yet)

Each row is one run of at least 10 minutes on the shipped image with the console memory lines read for the gate. Fill the numbers in as the bench runs them.

| Run | Everything on | Internal free median | Lowest | Largest block (median, lowest) | Verdict |
|---|---|---|---|---|---|
| 1 | Wi-Fi, host link, quiet idle | not measured | | | |
| 2 | 1 + voice turn and listening | not measured | | | |
| 3 | 2 + face recipe active + pantry shelf and lines reader | not measured | | | |
| 4 | 3 + Mole Pop running | not measured | | | |
| 5 | 3 + Four in a Row running | not measured | | | |
| 6 | 3 + the heaviest pack game running | not measured | | | |
| 7 | 3 + private-network client joined (owner's one-time key) | not measured | | | |
| 8 | 7 + a game running | not measured | | | |
| 9 | roam: Wi-Fi A to B and back, client joined | not measured | | | |
| 10 | hub reachable over the tailnet from another network | not measured | | | |

## Headroom for new games and engine work

Not measured yet. The number comes from the lowest row that passes the gate: its lowest internal free minus 24,000 bytes is what one more feature may take, and its lowest largest block minus 16,000 bytes is the biggest single allocation it may make.
