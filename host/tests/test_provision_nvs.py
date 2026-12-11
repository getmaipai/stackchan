"""The installer's record checks (scripts/provision-nvs.py) and the firmware's (maipai_prov_core.h) must agree.

The same cases go through both; a record the installer accepts must be one the robot applies, and the reverse."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
from pathlib import Path

import pytest
from firmware_order_cores import cores_dir

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("provision_nvs", ROOT / "scripts" / "provision-nvs.py")
prov = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prov)

needs_cc = pytest.mark.skipif(shutil.which("cc") is None, reason="no C compiler on this machine")

HARNESS = r"""
#include <stdio.h>
#include <stdlib.h>
#include "maipai_prov_core.h"
/* args: nets ssid0 pass0 [ssid1 pass1 [ssid2 pass2]] then host name lang hub tskey (name -1 = none, lang "" = none) */
int main(int argc, char** argv)
{
    mpv_rec_t r; mpv_init(&r); r.ver = 1;
    int n = atoi(argv[1]); r.nets = n;
    for (int i = 0; i < n && i < 3; i++) { snprintf(r.ssid[i], sizeof(r.ssid[i]), "%s", argv[2 + 2 * i]); snprintf(r.pass[i], sizeof(r.pass[i]), "%s", argv[3 + 2 * i]); }
    int k = 2 + 2 * n;
    snprintf(r.host, sizeof(r.host), "%s", argv[k]);
    r.name = atoi(argv[k + 1]);
    r.lang = argv[k + 2][0] ? mpv_lang(argv[k + 2]) : -1;
    if (argv[k + 2][0] && r.lang < 0) r.lang = 9;
    snprintf(r.hub, sizeof(r.hub), "%s", argv[k + 3]);
    snprintf(r.tskey, sizeof(r.tskey), "%s", argv[k + 4]);
    char url[100], err[200];
    int rc = mpv_check(&r, url, sizeof(url), err, sizeof(err));
    printf("%s %s\n", rc == MPV_OK ? "OK" : "BAD", url);
    return 0;
}
"""

# (nets, host, name, lang, hub, tskey)
CASES = [
    ([("HomeNet", "correct-horse")], "192.0.2.10", None, None, "", ""),
    ([("HomeNet", "correct-horse")], "", 6, "es", "", ""),
    ([("HomeNet", "")], "home.example.com:9000", 0, "en", "", ""),
    ([("HomeNet", "short")], "", None, None, "", ""),
    ([("HomeNet", "x" * 64)], "", None, None, "", ""),
    ([("", "correct-horse")], "", None, None, "", ""),
    ([("A", "12345678"), ("B", ""), ("C", "abcdefgh")], "ws://192.0.2.10:8765", None, None, "", ""),
    ([("HomeNet", "correct-horse")], "http://x", None, None, "", ""),
    ([("HomeNet", "correct-horse")], "h:99999", None, None, "", ""),
    ([("HomeNet", "correct-horse")], "h:0", None, None, "", ""),
    ([("HomeNet", "correct-horse")], "a b", None, None, "", ""),
    ([("HomeNet", "correct-horse")], "", 7, None, "", ""),
    ([("HomeNet", "correct-horse")], "", None, "fr", "", ""),
    ([("HomeNet", "correct-horse")], "", None, None, "100.64.0.1", ""),
    ([("HomeNet", "correct-horse")], "", None, None, "100.64.0.1", "tskey-abc"),
]


@needs_cc
def test_installer_and_firmware_agree(tmp_path, tmp_path_factory):
    src = tmp_path / "h.c"
    src.write_text(HARNESS)
    exe = tmp_path / "h"
    build = subprocess.run(["cc", "-std=gnu99", "-Wall", f"-I{cores_dir(tmp_path_factory)}", str(src), "-o", str(exe)], capture_output=True, text=True)
    assert build.returncode == 0, build.stderr[-1500:]
    for nets, host, name, lang, hub, tskey in CASES:
        args = [str(exe), str(len(nets))]
        for s, p in nets:
            args += [s, p]
        args += [host, str(-1 if name is None else name), lang or "", hub, tskey]
        out = subprocess.run(args, capture_output=True, text=True, timeout=20).stdout.split()
        try:
            prov.validate(nets, host, name, lang, hub, tskey)
            mine = "OK"
        except prov.RecordError:
            mine = "BAD"
        assert out[0] == mine, (nets, host, name, lang, hub, tskey, out)
        if mine == "OK" and host:
            assert out[1] == prov.host_url(host)


def test_csv_has_the_record_keys():
    text = prov.csv_text([("HomeNet", "correct-horse")], "ws://192.0.2.10:8765", 6, "en", "", "")
    keys = [line.split(",")[0] for line in text.splitlines()]
    assert keys == ["key", "mp_prov", "ver", "ssid0", "pass0", "host", "name", "lang"]


def test_a_comma_in_a_value_is_refused():
    with pytest.raises(prov.RecordError):
        prov.csv_text([("Home,Net", "correct-horse")], "", None, None, "", "")


def test_a_name_over_32_bytes_is_refused_by_the_installer():
    # The firmware reads a name into 33 bytes, so a longer one never reaches its check; the installer is where it is stopped.
    with pytest.raises(prov.RecordError):
        prov.validate([("N" * 33, "correct-horse")], "", None, None, "", "")


def _spec(**over):
    spec = {
        "wifi": [{"ssid": "HomeNet", "password": "correct-horse"}],
        "host": "192.0.2.10:8765",
        "name": 6,
        "lang": "en",
        "pairkey_hex": "00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff",
        "route": 0,
        "finish": True,
    }
    spec.update(over)
    return spec


def _maker():
    s = importlib.util.spec_from_file_location("make_prov", ROOT / "scripts" / "make-provisioning-image.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def test_maker_is_deterministic_and_checks_every_field():
    m = _maker()
    assert m.build(_spec()) == m.build(_spec())
    keys = [line.split(",")[0] for line in m.build(_spec()).splitlines()]
    assert keys == ["key", "mp_prov", "ver", "ssid0", "pass0", "host", "name", "lang", "pairkey", "mode", "finish"]
    for bad in (
        _spec(pairkey_hex="00" * 31),
        _spec(pairkey_hex="zz" * 32),
        _spec(route=9),
        _spec(face={"style": "big eyes"}),
        _spec(finish=True, route=None, name=None),
        _spec(unknown=1),
        _spec(name="6"),
        _spec(token="bad token"),
    ):
        with pytest.raises(m.prov.RecordError):
            m.build(bad)


def test_maker_prints_no_secret(tmp_path, capsys):
    m = _maker()
    spec = tmp_path / "s.json"
    import json

    spec.write_text(json.dumps(_spec(wifi=[{"ssid": "HomeNet", "password": "sekret-pass-1"}], tskey="tskey-abcdefghijkl", hub="100.64.0.1")))
    rc = m.main([str(spec), "--out", str(tmp_path / "n.bin"), "--python", "/nonexistent-python"])
    seen = capsys.readouterr()
    text = seen.out + seen.err
    assert rc == 4  # no ESP-IDF python here: the failure message must still hold no value
    for secret in ("sekret-pass-1", "tskey-abcdefghijkl", "00112233445566778899", "192.0.2.10", "HomeNet"):
        assert secret not in text
    assert not list(tmp_path.glob("*.csv"))  # the CSV with the secrets is not left behind


CSV_HARNESS = r"""
#include <stdio.h>
#include <stdlib.h>
#include "maipai_prov_core.h"
/* Reads the generator's CSV the way maipai_provision.cc reads the NVS record, then runs the check. */
int main(int argc, char** argv)
{
    (void)argc;
    FILE* f = fopen(argv[1], "r");
    char line[400];
    mpv_rec_t r; mpv_init(&r);
    while (fgets(line, sizeof(line), f)) {
        line[strcspn(line, "\n")] = 0;
        char* k = strtok(line, ","); char* t = strtok(NULL, ","); char* e = strtok(NULL, ","); char* v = strtok(NULL, "");
        if (!k || !t || !e || strcmp(t, "data")) continue;
        if (!strcmp(k, "ver")) r.ver = (uint8_t)atoi(v);
        else if (!strncmp(k, "ssid", 4)) { int i = k[4] - '0'; snprintf(r.ssid[i], sizeof(r.ssid[i]), "%s", v); if (i + 1 > r.nets) r.nets = i + 1; }
        else if (!strncmp(k, "pass", 4)) { int i = k[4] - '0'; snprintf(r.pass[i], sizeof(r.pass[i]), "%s", v); }
        else if (!strcmp(k, "host")) snprintf(r.host, sizeof(r.host), "%s", v);
        else if (!strcmp(k, "name")) r.name = atoi(v);
        else if (!strcmp(k, "lang")) r.lang = mpv_lang(v);
        else if (!strcmp(k, "pairkey")) r.has_key = strlen(v) == 64 ? 1 : 2;
        else if (!strcmp(k, "mode")) r.mode = atoi(v);
        else if (!strcmp(k, "finish")) r.finish = (uint8_t)atoi(v);
        else if (!strcmp(k, "hub")) snprintf(r.hub, sizeof(r.hub), "%s", v);
        else if (!strcmp(k, "tskey")) snprintf(r.tskey, sizeof(r.tskey), "%s", v);
    }
    char url[100], err[200];
    int rc = mpv_check(&r, url, sizeof(url), err, sizeof(err));
    printf("%s %s\n", rc == MPV_OK ? "OK" : "BAD", rc == MPV_OK ? url : err);
    return 0;
}
"""


@needs_cc
def test_generator_output_passes_the_firmware_core(tmp_path, tmp_path_factory):
    m = _maker()
    src = tmp_path / "c.c"
    src.write_text(CSV_HARNESS)
    exe = tmp_path / "c"
    build = subprocess.run(["cc", "-std=gnu99", "-Wall", f"-I{cores_dir(tmp_path_factory)}", str(src), "-o", str(exe)], capture_output=True, text=True)
    assert build.returncode == 0, build.stderr[-1500:]
    for spec in (_spec(), _spec(finish=False, route=3, hub="100.64.0.1", tskey="tskey-abcdefghijkl"), _spec(host="", finish=False, route=None)):
        csv = tmp_path / "r.csv"
        csv.write_text(m.build(spec))
        out = subprocess.run([str(exe), str(csv)], capture_output=True, text=True, timeout=20).stdout
        assert out.startswith("OK"), out
