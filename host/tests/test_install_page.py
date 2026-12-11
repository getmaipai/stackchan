"""Route 2 of the install wizard: the /install page for another computer, the manifest the host makes from the verified release and the files it serves."""

import hashlib
import http.client
import io
import json
import os
import re
from html.parser import HTMLParser
from pathlib import Path

os.environ["TMPDIR"] = "/private/tmp"

import pytest

from maipai_body import fetch_assets, install_page
from maipai_bot_host import qr
from maipai_bot_host.settings_server import SettingsServer
from maipai_body.settings_sim import build
from tests.test_stackchan_updater import make_release

ROOT = Path(__file__).resolve().parents[2]
BROWSER_LINE = "This works in Chrome and Edge on a computer. Safari and Firefox cannot write to a robot over USB."
FILES = {
    "bootloader.bin": 0x0,
    "partition-table.bin": 0x8000,
    "ota_data_initial.bin": 0xD000,
    "stack-chan-maipai.bin": 0x20000,
}


FAKE = {
    "install-button.js": b'import("./chunk-one.js");export const x = 1;\n',
    "chunk-one.js": b"export const y = 2;\n",
    "LICENSE": b"Apache License\nVersion 2.0\n",
}
FAKE_URL = "https://example.invalid/esp-web-tools@1.0.0/"
UNFETCHED = "The installer files are not downloaded yet."
DOWNLOAD_BUTTON = "Download the installer files"


def _fake_pin(tmp_path, monkeypatch, *, fetched):
    """A pin of three small fake files, a download folder of its own, and (when fetched) the files in place. Nothing touches the network."""
    lines = ["package=esp-web-tools", "version=1.0.0", "license=Apache-2.0"]
    for name, data in FAKE.items():
        lines.append(f"{'license' if name == 'LICENSE' else 'file'} {hashlib.sha256(data).hexdigest()} {name} {FAKE_URL}{name}")
    pin_file = tmp_path / "fake.PIN"
    pin_file.write_text("\n".join(lines) + "\n")
    monkeypatch.setattr(fetch_assets, "default_pin_path", lambda: pin_file)
    monkeypatch.setenv("MAIPAI_DOWNLOAD_DIR", str(tmp_path / "dl"))
    folder = tmp_path / "dl" / "esp-web-tools"
    if fetched:
        folder.mkdir(parents=True)
        for name, data in FAKE.items():
            (folder / name).write_bytes(data)
    return folder


class _Net:
    def __init__(self, bodies=None):
        self.bodies, self.calls = dict(bodies or FAKE), []

    def __call__(self, url):
        self.calls.append(url)
        name = url.rsplit("/", 1)[1]
        if name not in self.bodies:
            raise OSError("HTTP Error 404: Not Found")
        return io.BytesIO(self.bodies[name])


@pytest.fixture
def world(tmp_path, monkeypatch):
    folder, public, _ = make_release(tmp_path)
    (tmp_path / "data").mkdir()
    backend, _ = build(tmp_path / "data")
    backend.update_source, backend.public_key = folder, public
    backend.phone_link = lambda: {"lan": True, "base": "http://192.0.2.10:8051", "token": "tok123"}
    _fake_pin(tmp_path, monkeypatch, fetched=True)
    return backend, folder, tmp_path


@pytest.fixture
def unfetched(tmp_path, monkeypatch):
    """A verified release, but the installer files are not downloaded yet."""
    folder, public, _ = make_release(tmp_path)
    (tmp_path / "data").mkdir()
    backend, _ = build(tmp_path / "data")
    backend.update_source, backend.public_key = folder, public
    backend.phone_link = lambda: {"lan": True, "base": "http://192.0.2.10:8051", "token": "tok123"}
    download = _fake_pin(tmp_path, monkeypatch, fetched=False)
    net = _Net()
    monkeypatch.setattr(install_page, "fetch_opener", net)
    return backend, download, net


def _get(backend, path, admin=True):
    return backend.route_get(path, "en", admin)


class _Refs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs, self.tags = [], []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        self.refs += [(tag, k, v) for k, v in attrs if k in ("src", "href", "manifest", "action")]


def _page(backend):
    status, ctype, body = _get(backend, "/install")
    assert status == 200 and ctype.startswith("text/html")
    return body.decode()


def test_the_manifest_lists_exactly_the_verified_files_with_their_offsets(world):
    backend, _, _ = world
    status, ctype, body = _get(backend, "/install/manifest.json")
    manifest = json.loads(body)
    assert status == 200 and ctype.startswith("application/json")
    assert manifest["version"] == "1.2.0" and manifest["name"]
    (build_entry,) = manifest["builds"]
    assert build_entry["chipFamily"] == "ESP32-S3"
    assert {p["path"].removeprefix("files/"): p["offset"] for p in build_entry["parts"]} == FILES
    assert all(set(p) == {"path", "offset"} for p in build_entry["parts"])  # the web component needs only these two
    assert all(p["path"].startswith("files/") for p in build_entry["parts"])  # relative to /install/manifest.json


def test_each_listed_file_is_served_unchanged(world):
    backend, folder, _ = world
    for name in FILES:
        status, ctype, body = _get(backend, f"/install/files/{name}")
        assert status == 200 and ctype == "application/octet-stream"
        assert body == (folder / name).read_bytes()


@pytest.mark.parametrize(
    "name",
    [
        "flash-manifest.json",  # in the folder, not in the verified list
        "stack-chan-maipai.bin.sig",
        "nothing.bin",
        "",
        "../flash-manifest.json",
        "..%2Fflash-manifest.json",
        "%2e%2e/flash-manifest.json",
        "..%252Fflash-manifest.json",
        "/etc/hosts",
        "%2Fetc%2Fhosts",
        "bootloader.bin/..",
        "bootloader.bin%00.txt",
        "..\\flash-manifest.json",
    ],
)
def test_a_file_that_is_not_in_the_manifest_returns_404(world, name):
    backend, _, _ = world
    status, _, body = _get(backend, f"/install/files/{name}")
    assert status == 404 and b"Open the list at /install/manifest.json" in body


def test_the_files_route_works_through_the_real_server_and_traversal_gets_404(world):
    backend, folder, _ = world
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    try:
        def fetch(path):
            conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
            conn.request("GET", path, headers={"Host": f"127.0.0.1:{server.port}"})
            reply = conn.getresponse()
            data = reply.read()
            conn.close()
            return reply.status, data

        assert fetch("/install/files/bootloader.bin") == (200, (folder / "bootloader.bin").read_bytes())
        assert fetch("/install/files/..%2fflash-manifest.json")[0] == 404
        assert fetch("/install/files/../flash-manifest.json")[0] == 404
        assert fetch("/install/manifest.json")[0] == 200
        assert b"esp-web-install-button" in fetch("/install")[1]
    finally:
        server.stop()


def test_the_page_has_the_button_the_browser_line_the_version_and_the_way_back(world):
    backend, _, _ = world
    page = _page(backend)
    refs = _Refs()
    refs.feed(page)
    assert BROWSER_LINE in page
    assert "1.2.0" in page
    button = [attrs for tag, attrs in refs.tags if tag == "esp-web-install-button"]
    assert len(button) == 1 and button[0]["manifest"] == "/install/manifest.json"
    assert ("a", "href", "/settings") in refs.refs  # back to the dashboard
    assert "Improv" in page and "Wi-Fi" in page  # the Wi-Fi note
    assert chr(0x2014) not in page  # no em dash


def test_the_wi_fi_note_says_what_to_do_when_the_page_asks(world):
    backend, _, _ = world
    page = _page(backend)
    text = re.sub(r"<[^>]+>", " ", page)
    assert "asks for Wi-Fi" in text and "Skip" in text  # what to do if ESP Web Tools shows the Wi-Fi step


def test_every_script_link_and_manifest_on_the_page_is_same_origin(world):
    backend, _, _ = world
    page = _page(backend)
    refs = _Refs()
    refs.feed(page)
    assert refs.refs  # the module script, the manifest and the way back
    for tag, attr, value in refs.refs:
        assert value.startswith("/") and not value.startswith("//") and "://" not in value, (tag, attr, value)
    attrs = re.findall(r'\s([a-z-]+)="([^"]*://[^"]*)"', page)
    assert attrs == [("xmlns", "http://www.w3.org/2000/svg")]  # the only address inside a tag is the SVG namespace of the QR (the typed address is visible text)
    assert "unpkg" not in page and "cdn" not in page.lower() and "@import" not in page
    scripts = [attrs for tag, attrs in refs.tags if tag == "script"]
    assert scripts and all(s.get("src", "").startswith("/install/vendor/") for s in scripts)
    assert len(scripts) == 1 and scripts[0].get("type") == "module"  # a fetched page has the component and no other script


def test_the_page_shows_the_host_address_as_a_qr(world):
    backend, _, _ = world
    page = _page(backend)
    expected = qr.svg("http://192.0.2.10:8051/install?token=tok123", label="Open this install page on a phone")
    assert expected in page


def test_without_the_phone_page_there_is_no_qr_and_the_page_says_how_to_turn_it_on(world):
    backend, _, _ = world
    backend.phone_link = lambda: {"lan": False}
    page = _page(backend)
    assert "<svg" not in page and "lan = true" in page and "esp-web-install-button" in page  # the install button still works on this computer


def test_a_tampered_file_shows_the_failure_and_no_button(world):
    backend, folder, _ = world
    (folder / "stack-chan-maipai.bin").write_bytes(b"X" * 1000)
    page = _page(backend)
    assert "stack-chan-maipai.bin does not match" in page and "Download the release again" in page
    assert "esp-web-install-button" not in page and "<button" not in page
    assert BROWSER_LINE in page and ("a", "href", "/settings") in _refs(page)
    assert _get(backend, "/install/manifest.json")[0] == 409
    assert _get(backend, "/install/files/bootloader.bin")[0] == 409  # nothing from an unverified release leaves


def test_an_unsigned_release_shows_the_failure_and_no_button(world, tmp_path):
    backend, _, base = world
    (base / "u").mkdir()
    unsigned, public, _ = make_release(base / "u", version="1.3.0", sign=False)
    backend.update_source, backend.public_key = unsigned, public
    page = _page(backend)
    assert "not signed" in page and "esp-web-install-button" not in page
    assert _get(backend, "/install/manifest.json")[0] == 409


def test_a_wrong_key_shows_the_failure_and_no_button(world):
    backend, _, base = world
    (base / "o").mkdir()
    _, other_public, _ = make_release(base / "o")
    backend.public_key = other_public
    page = _page(backend)
    assert "signature does not match" in page and "esp-web-install-button" not in page


def test_no_release_folder_says_so_and_offers_no_button(world):
    backend, _, _ = world
    backend.update_source = None
    page = _page(backend)
    assert "esp-web-install-button" not in page and "No release folder" in page and "robot.toml" in page
    assert _get(backend, "/install/manifest.json")[0] == 409


def test_the_install_routes_are_for_a_logged_in_dashboard_only(world):
    backend, _, _ = world
    for path in ("/install", "/install/manifest.json", "/install/files/bootloader.bin", "/install/vendor/install-button.js"):
        assert _get(backend, path, admin=False)[0] == 403


def _refs(page):
    refs = _Refs()
    refs.feed(page)
    return refs.refs


INSTALL_BUTTON_SHA256 = "6838875cf08da30226350e4a09c47613f08dc35173b5347231ab92b0b406f0e3"


def test_the_component_is_served_from_the_download_folder_and_only_when_it_matches_the_pin(world):
    backend, _, tmp_path = world
    status, ctype, body = _get(backend, "/install/vendor/install-button.js")
    assert status == 200 and ctype.startswith("text/javascript") and body == FAKE["install-button.js"]
    for chunk in re.findall(rb'import\("\./([A-Za-z0-9_.-]+\.js)"\)', body):
        assert _get(backend, f"/install/vendor/{chunk.decode()}")[0] == 200  # every chunk the component loads later is there
    (tmp_path / "dl" / "esp-web-tools" / "chunk-one.js").write_bytes(b"changed on disk")
    assert _get(backend, "/install/vendor/chunk-one.js")[0] == 404  # a file that does not match the pin is never served
    assert "esp-web-install-button" not in _page(backend)  # and the button hides until the files match again


def test_the_real_pin_still_names_the_install_button_hash():
    pin = fetch_assets.load_pin(ROOT / "flasher" / "esp-web-tools.PIN")
    assert {f.name: f.sha256 for f in pin.files}["install-button.js"] == INSTALL_BUTTON_SHA256  # the file of the npm package esp-web-tools 10.5.2 (dist/web)


@pytest.mark.parametrize("name", ["../install_page.py", "..%2Finstall_page.py", "nothing.js", "", "LICENSE", "%2e%2e/%2e%2e/README.md", "install-button.js/..", "install-button.js%00.png"])
def test_other_vendor_names_return_404(world, name):
    backend, _, _ = world
    assert _get(backend, f"/install/vendor/{name}")[0] == 404


def test_the_third_party_list_names_the_component_as_downloaded_not_copied():
    text = (ROOT / "THIRD-PARTY.md").read_text()
    row = next(line for line in text.splitlines() if line.startswith("| ESP Web Tools"))
    assert "10.5.2" in row and "Apache-2.0" in row
    assert "downloaded at setup, pinned and hash-checked, not copied into this repository" in row
    assert "flasher/esp-web-tools.PIN" in row and "flasher/vendor/esp-web-tools" not in row


def test_the_page_module_looks_in_the_download_folder_first(tmp_path, monkeypatch):
    monkeypatch.setenv("MAIPAI_DOWNLOAD_DIR", str(tmp_path / "dl"))
    assert install_page.vendor_dir() == tmp_path / "dl" / "esp-web-tools"
    monkeypatch.delenv("MAIPAI_DOWNLOAD_DIR")
    assert install_page.vendor_dir() == Path(install_page.__file__).resolve().parent / "_download" / "esp-web-tools"


def test_no_copy_of_the_component_is_tracked_in_the_repository():
    import subprocess

    listed = subprocess.run(["git", "ls-files", "flasher/vendor", "host/maipai_body/_download"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert not [path for path in listed if "esp-web-tools" in path or "_download" in path]


# The installer files are not downloaded yet: the page says so, offers one button, and loads nothing.


def test_not_downloaded_shows_the_plain_line_and_the_button_and_no_script_src(unfetched):
    backend, _, net = unfetched
    page = _page(backend)
    assert UNFETCHED in page and DOWNLOAD_BUTTON in page
    assert "esp-web-install-button" not in page and "Install</button>" not in page
    refs = _Refs()
    refs.feed(page)
    assert not [attrs for tag, attrs in refs.tags if tag == "script" and "src" in attrs]  # no script file, no CDN
    assert BROWSER_LINE in page and ("a", "href", "/settings") in refs.refs
    assert net.calls == []  # opening the page downloads nothing


def test_not_downloaded_page_has_no_external_address_in_any_tag_or_script(unfetched):
    backend, _, _ = unfetched
    page = _page(backend)
    refs = _Refs()
    refs.feed(page)
    for tag, attr, value in refs.refs:
        assert value.startswith("/") and not value.startswith("//") and "://" not in value, (tag, attr, value)
    inline = re.findall(r"<script[^>]*>(.*?)</script>", page, flags=re.S)
    assert inline and all("://" not in code and "http" not in code.lower() for code in inline)
    assert "/install/fetch" in "".join(inline) and "unpkg" not in page and "cdn" not in page.lower()
    assert chr(0x2014) not in page


def test_not_downloaded_the_component_routes_answer_404_and_the_manifest_still_works(unfetched):
    backend, _, _ = unfetched
    assert _get(backend, "/install/vendor/install-button.js")[0] == 404
    assert _get(backend, "/install/manifest.json")[0] == 200  # the release is fine; only the installer files are missing


def test_not_downloaded_with_a_bad_release_shows_both_problems_and_no_install_button(unfetched):
    backend, _, _ = unfetched
    backend.update_source = None
    page = _page(backend)
    assert "No release folder" in page and UNFETCHED in page and "esp-web-install-button" not in page


def test_a_download_with_the_button_press_makes_the_install_button_show(unfetched):
    backend, folder, net = unfetched
    status, payload = backend.route_post("/install/fetch", {}, True)
    assert status == 200 and payload["ok"] is True and sorted(payload["downloaded"]) == sorted(FAKE)
    assert len(net.calls) == 3 and all(call.startswith("https://") for call in net.calls)
    page = _page(backend)
    assert "esp-web-install-button" in page and UNFETCHED not in page and DOWNLOAD_BUTTON not in page
    assert '<script type="module" src="/install/vendor/install-button.js">' in page
    assert _get(backend, "/install/vendor/install-button.js")[0] == 200
    status, payload = backend.route_post("/install/fetch", {}, True)
    assert status == 200 and payload["downloaded"] == [] and len(net.calls) == 3  # pressing again downloads nothing


def test_the_install_button_needs_the_files_and_the_release_together(unfetched):
    backend, folder, _ = unfetched
    backend.route_post("/install/fetch", {}, True)
    assert "esp-web-install-button" in _page(backend)
    (folder / "chunk-one.js").unlink()  # files gone: no button
    assert "esp-web-install-button" not in _page(backend) and UNFETCHED in _page(backend)
    backend.route_post("/install/fetch", {}, True)
    backend.update_source = None  # release gone: no button
    assert "esp-web-install-button" not in _page(backend)


def test_a_changed_download_is_refused_with_a_plain_error_and_the_page_stays_not_downloaded(unfetched, monkeypatch):
    backend, folder, _ = unfetched
    monkeypatch.setattr(install_page, "fetch_opener", _Net({**FAKE, "chunk-one.js": b"tampered"}))
    status, payload = backend.route_post("/install/fetch", {}, True)
    assert status == 502 and payload["ok"] is False
    assert "chunk-one.js" in payload["error"] and "does not match" in payload["error"] and "try again" in payload["error"].lower()
    assert not (folder / "chunk-one.js").exists()
    assert UNFETCHED in _page(backend) and "esp-web-install-button" not in _page(backend)


def test_no_internet_says_to_check_the_connection(unfetched, monkeypatch):
    backend, _, _ = unfetched

    def offline(url):
        raise OSError("Network is unreachable")

    monkeypatch.setattr(install_page, "fetch_opener", offline)
    status, payload = backend.route_post("/install/fetch", {}, True)
    assert status == 502 and "internet connection" in payload["error"] and "try again" in payload["error"].lower()


def test_the_fetch_route_needs_the_local_administrator(unfetched):
    backend, folder, net = unfetched
    status, payload = backend.route_post("/install/fetch", {}, False)
    assert status == 403 and payload["error"] and net.calls == [] and not folder.exists()
    assert backend.route_get("/install/fetch", "en", True)[0] == 404  # a GET never downloads


def test_a_second_press_while_one_download_runs_is_told_to_wait(unfetched):
    backend, _, net = unfetched
    assert install_page._FETCH_LOCK.acquire(blocking=False)
    try:
        status, payload = backend.route_post("/install/fetch", {}, True)
    finally:
        install_page._FETCH_LOCK.release()
    assert status == 409 and "already running" in payload["error"] and net.calls == []


def test_the_fetch_route_works_through_the_real_server(unfetched):
    backend, folder, _ = unfetched
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    try:
        def post(path, headers=None):
            conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
            head = {"Host": f"127.0.0.1:{server.port}", "Content-Type": "application/json"}
            conn.request("POST", path, body=b"{}", headers={**head, **(headers or {})})
            reply = conn.getresponse()
            data = reply.read()
            conn.close()
            return reply.status, data

        assert post("/install/fetch", {"Origin": "http://evil.example"})[0] == 403  # another page cannot start a download
        assert not folder.exists()
        status, data = post("/install/fetch")
        assert status == 200 and json.loads(data)["ok"] is True and (folder / "install-button.js").is_file()
    finally:
        server.stop()
