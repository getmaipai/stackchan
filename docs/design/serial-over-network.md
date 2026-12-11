# Serial port over the network (Stage 4 step 29, 2026-11-23)

Placement: host tooling (dev only). Verdict: REBUILD small; esptool and pyserial already open `rfc2217://` and `socket://` addresses, so the scripts only had to accept them. Status: software side done and tested against a loopback fake. No always-on computer has been bought, so a full first flash with the robot in another room is not yet tried.

## Use

A small computer next to the robot shares its USB serial port, for example with `esp_rfc2217_server.py -p 2217 /dev/ttyACM0` (ships with esptool). From the host:

```
python3 scripts/fw-coredump.py --port rfc2217://192.0.2.10:2217 --save dump.bin
MAIPAI_SERIAL_PORT=rfc2217://192.0.2.10:2217 python3 scripts/fw-serial.py serve
python3 host/scripts/stackchan_flash_nonvs.py --port rfc2217://192.0.2.10:2217 --image IMAGE --backup BACKUP.bin
```

`socket://HOST:PORT` works the same for a plain TCP serial server. A malformed address is refused with a sentence that shows the right form (`scripts/serial_net.py`).

## What never goes over the network

The bootloader and the partition table are written only over the USB cable. `stackchan_flash_nonvs.py` reads the flash first; with a network port it refuses to run when either file differs from what is on the robot, and says to use the cable. When both match, it writes only the app, the OTA data and the assets. NVS is never written, as before.

## Notes

- The USB lock (`fw-coredump.py`) is a local file, so it is not checked for a network port.
- The serial share carries the robot's reset lines. Resets over the network are as risky as over the cable (`docs/design/stuck-boot-risks.md`); prefer the wireless dev path and use this for logs, raw dumps and recovery.
- The share has no password. Keep it on the home network and never forward its port.

## Tests

`host/tests/test_serial_over_network.py`: address checks, a loopback TCP fake for `fw-serial.py`, an rfc2217 port built without connecting, a fake esptool for `fw-coredump.py`, and the refusal and the allowed case for the flash script.
