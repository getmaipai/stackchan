"""The ESP Web Tools files are downloaded and hash-checked, never copied into the repository (docs/dev/install-page.md)."""

import hashlib
import io
import re
from pathlib import Path

import pytest

from maipai_body import fetch_assets

ROOT = Path(__file__).resolve().parents[2]
URL = "https://example.invalid/pkg@1.0.0/"
BODIES = {"install-button.js": b"export const a = 1;\n", "chunk-one.js": b"export const b = 2;\n" * 50, "LICENSE": b"Apache License\nVersion 2.0\n"}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def pin_text(bodies=BODIES, version="1.0.0") -> str:
    lines = ["# a comment line", "", "package=esp-web-tools", f"version={version}", "license=Apache-2.0"]
    for name, data in bodies.items():
        kind = "license" if name == "LICENSE" else "file"
        lines.append(f"{kind} {sha(data)} {name} {URL}{name}")
    return "\n".join(lines) + "\n"


class Net:
    """An injectable opener: answers from a dict, counts the calls."""

    def __init__(self, bodies=BODIES):
        self.bodies, self.calls = dict(bodies), []

    def __call__(self, url):
        self.calls.append(url)
        name = url.rsplit("/", 1)[1]
        if name not in self.bodies:
            raise OSError("HTTP Error 404: Not Found")
        return io.BytesIO(self.bodies[name])


@pytest.fixture
def pin():
    return fetch_assets.parse_pin(pin_text(), source="test.PIN")


def test_a_good_download_verifies_and_lands(tmp_path, pin):
    net = Net()
    result = fetch_assets.fetch(pin, tmp_path / "out", opener=net)
    assert sorted(result.downloaded) == sorted(BODIES) and result.skipped == []
    for name, data in BODIES.items():
        assert (tmp_path / "out" / name).read_bytes() == data
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == sorted(BODIES)  # no temp file is left
    assert fetch_assets.is_complete(pin, tmp_path / "out")


def test_a_changed_byte_is_refused_and_nothing_is_left(tmp_path, pin):
    bad = dict(BODIES)
    bad["chunk-one.js"] = bad["chunk-one.js"][:-2] + b"X\n"
    with pytest.raises(fetch_assets.FetchError) as caught:
        fetch_assets.fetch(pin, tmp_path / "out", opener=Net(bad))
    message = str(caught.value)
    assert "chunk-one.js" in message and "does not match" in message and "deleted" in message and "try again" in message.lower()
    assert not (tmp_path / "out" / "chunk-one.js").exists()
    assert not [p for p in (tmp_path / "out").iterdir() if p.name.endswith(".part")]
    assert not fetch_assets.is_complete(pin, tmp_path / "out")


def test_a_wrong_file_already_in_place_is_deleted_when_the_new_download_is_wrong_too(tmp_path, pin):
    out = tmp_path / "out"
    out.mkdir()
    (out / "chunk-one.js").write_bytes(b"old and wrong")
    with pytest.raises(fetch_assets.FetchError):
        fetch_assets.fetch(pin, out, opener=Net({**BODIES, "chunk-one.js": b"still wrong"}))
    assert not (out / "chunk-one.js").exists()


def test_a_second_run_downloads_nothing(tmp_path, pin):
    fetch_assets.fetch(pin, tmp_path / "out", opener=Net())
    net = Net()
    result = fetch_assets.fetch(pin, tmp_path / "out", opener=net)
    assert net.calls == [] and result.downloaded == [] and sorted(result.skipped) == sorted(BODIES)


def test_only_the_missing_or_wrong_file_is_downloaded_again(tmp_path, pin):
    out = tmp_path / "out"
    fetch_assets.fetch(pin, out, opener=Net())
    (out / "install-button.js").write_bytes(b"changed on disk")
    (out / "LICENSE").unlink()
    net = Net()
    result = fetch_assets.fetch(pin, out, opener=net)
    assert sorted(result.downloaded) == ["LICENSE", "install-button.js"] and result.skipped == ["chunk-one.js"]
    assert fetch_assets.is_complete(pin, out)


def test_a_failed_connection_says_what_to_check(tmp_path, pin):
    def broken(url):
        raise OSError("Network is unreachable")

    with pytest.raises(fetch_assets.FetchError) as caught:
        fetch_assets.fetch(pin, tmp_path / "out", opener=broken)
    message = str(caught.value)
    assert "Network is unreachable" in message and "internet connection" in message and "try again" in message.lower()


def test_a_file_larger_than_the_limit_is_refused(tmp_path, pin, monkeypatch):
    monkeypatch.setattr(fetch_assets, "MAX_FILE_BYTES", 10)
    with pytest.raises(fetch_assets.FetchError) as caught:
        fetch_assets.fetch(pin, tmp_path / "out", opener=Net())
    assert "larger than" in str(caught.value) and not list((tmp_path / "out").iterdir())


def test_an_unwritable_folder_says_where_to_put_the_files(tmp_path, pin):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    with pytest.raises(fetch_assets.FetchError) as caught:
        fetch_assets.fetch(pin, blocker / "sub", opener=Net())
    assert "MAIPAI_DOWNLOAD_DIR" in str(caught.value)


def test_the_pin_parses_every_field(pin):
    assert pin.package == "esp-web-tools" and pin.version == "1.0.0" and pin.license == "Apache-2.0"
    assert [f.name for f in pin.files] == ["install-button.js", "chunk-one.js", "LICENSE"]
    assert pin.files[0].url == URL + "install-button.js" and pin.files[0].sha256 == sha(BODIES["install-button.js"])
    assert pin.files[2].kind == "license"


@pytest.mark.parametrize(
    "mutate, words",
    [
        (lambda t: t.replace("package=esp-web-tools\n", ""), "package"),
        (lambda t: t.replace("version=1.0.0\n", ""), "version"),
        (lambda t: t.replace("license=Apache-2.0\n", ""), "license"),
        (lambda t: t.replace("file ", "file xyz ", 1), "line"),
        (lambda t: re.sub(r"(file )[0-9a-f]{64}", r"\1" + "0" * 63, t, count=1), "64"),
        (lambda t: t.replace("https://", "http://", 1), "https"),
        (lambda t: t.replace(" install-button.js https", " ../install-button.js https", 1), "plain"),
        (lambda t: t.replace("file ", "mystery ", 1), "line"),
        (lambda t: "\n".join(line for line in t.splitlines() if not line.startswith(("file ", "license "))), "no files"),
        (lambda t: t + t.splitlines()[-2] + "\n", "twice"),
        (lambda t: t.replace("version=1.0.0", "version=1.0.0\nversion=1.0.1"), "twice"),
    ],
)
def test_pin_parse_errors_are_plain(mutate, words):
    with pytest.raises(fetch_assets.FetchError) as caught:
        fetch_assets.parse_pin(mutate(pin_text()), source="test.PIN")
    message = str(caught.value)
    assert "test.PIN" in message and words in message and "Fix" in message and chr(0x2014) not in message


def test_a_missing_pin_file_says_what_to_do(tmp_path):
    with pytest.raises(fetch_assets.FetchError) as caught:
        fetch_assets.load_pin(tmp_path / "nothing.PIN")
    assert "nothing.PIN" in str(caught.value) and "Restore" in str(caught.value)


def test_the_real_pin_names_the_package_hashes_and_license():
    pin = fetch_assets.load_pin(ROOT / "flasher" / "esp-web-tools.PIN")
    assert pin.package == "esp-web-tools" and pin.version == "10.5.2" and pin.license == "Apache-2.0"
    names = {f.name for f in pin.files}
    assert "install-button.js" in names and "LICENSE" in names
    assert all(re.fullmatch(r"[0-9a-f]{64}", f.sha256) and f.url.startswith("https://") for f in pin.files)
    assert [f for f in pin.files if f.kind == "license"] and all("10.5.2" in f.url for f in pin.files)


def test_the_real_pin_covers_every_chunk_the_component_loads(tmp_path):
    """Every file the PIN lists and nothing less: the component imports its chunks by name from the same folder."""
    pin = fetch_assets.load_pin(ROOT / "flasher" / "esp-web-tools.PIN")
    assert len([f for f in pin.files if f.kind == "file"]) == 24


def test_the_default_destination_follows_the_download_folder_setting(tmp_path, monkeypatch):
    monkeypatch.setenv("MAIPAI_DOWNLOAD_DIR", str(tmp_path / "dl"))
    assert fetch_assets.download_root() == tmp_path / "dl"
    monkeypatch.delenv("MAIPAI_DOWNLOAD_DIR")
    assert fetch_assets.download_root().name == "_download" and fetch_assets.download_root().parent.name == "maipai_body"
