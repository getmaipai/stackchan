# Identity and pairing

System `ident`, layer 1 (Foundation). Owner: firmware track. State on StackChan: built.

Who the robot is (serial, name, install record) and who it trusts (the pairing record). Link reads the key; no other system writes the pairing record.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L1_FOUNDATION` |
| Loads | always |
| Memory and CPU budget | internal 1 KB, dma 0 KB, psram 0 KB, flash 20 KB, cpu 0% (cap) |
| Capabilities | none |

Never:

- show or log a key
- let another system write the pairing record

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Pairing record and trusted host (`ident.pairing`) | service | built | `self.link.forget` | `paired`, `unpaired` | `host/tests/firmware/pairx_core_test.c`, `host/tests/test_pairing_expect.py`, `host/tests/test_pair_truth.py`, `host/tests/test_ident_pairing_owner.py` |
| Install record (`ident.install`) | service | built | none | none | `host/tests/firmware/prov_core_test.c`, `host/tests/firmware/improv_core_test.c`, `host/tests/test_provision_nvs.py`, `host/tests/test_vu_provisioning.py` |
| Serial and robot name (`ident.name`) | service | built | none | none | `host/tests/test_first_run_name.py` |
| Host install records (`ident.install_host`) | adapter | built | none | none | `host/tests/test_install_flash.py`, `host/tests/test_prov_kit_record.py` |

Design notes: `docs/design/provisioning.md`, `docs/design/foundation/50-adoption-and-pairing.md`, `docs/design/foundation/ARCHITECTURE.md`.

