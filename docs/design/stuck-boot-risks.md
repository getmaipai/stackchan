# Stuck boots and the risks left (2026-11-21)

Plain list for the day the owner is at the robot. Nothing here is a plan to flash by cable; updates go over the air.

1. **What happened.** After two USB writes (the SF185 and SF206 images) the robot did not start until it was unplugged. The chip could not read its flash: the boot ROM saw GPIO45 high, which picks a 1.8 V flash supply, and the flash did not answer. GPIO45 is also the camera's pixel clock line.
2. **Not proven.** The camera cause is a hypothesis. A read of the strap pins in download mode showed GPIO45 high, but nobody has measured GPIO45 on a running robot or watched it after a restart.
3. **SF186 (camera held in reset before a planned restart) and SF207 (`self.system.park_camera`)** are on the robot since build 12230 but have never been tested against a stuck boot: nobody has called the park tool, read GPIO45 in its answer, and then reset the chip with esptool. The camera reset line (AW9523 port 1 bit 0) is an assumption from the board code, not from a schematic.
4. **Over-the-air updates avoid the USB reset.** Seven updates (builds 12190 to 12260) restarted by software and booted every time. A watchdog or panic reset is not covered by SF186, and nobody has pushed one.
5. **Recovery.** If the robot does not boot: unplug USB and any battery for 10 seconds and plug it back in (this fixed both stuck boots). Do not rewrite the bootloader. Do not write the app by USB without reading `otadata` first: after the first update the app runs from `ota_1` or `ota_0` alternately (see docs/dev/dev-test-release.md). The core dump partition (`0xFF0000`) can only be read with esptool, which resets the chip: wait until the owner is present.
