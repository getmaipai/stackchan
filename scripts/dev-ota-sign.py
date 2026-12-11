#!/usr/bin/env python3
"""Sign an app-only firmware image for a dev over-the-air update (docs/design/dev-ota.md).

Usage: host/.venv/bin/python scripts/dev-ota-sign.py APP.bin [--build N] [--board-id ID] [--out DIR] [--key PATH] [--home-dir DIR]
The host never holds a signing key: this script signs out of process with the dev key in ~/.config/maipai/dev-release/ (the same key
scripts/make-dev-release.sh makes), and the same signing steps as scripts/release.sh (detached Ed25519 image signature and the signed
56 byte update header). It writes <out>/ with the image, <name>.sig, <name>.hdr, <name>.hdr.sig, dev-key.pub.pem and dev-ota.json,
then verifies what it wrote the way the unit will.
Placement: repo release tool (host). Upstream: none."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "host"))
from maipai_body import asset_transport  # noqa: E402
from maipai_body.bodies.stackchan.firmware import update_header  # noqa: E402
from maipai_body.bodies.stackchan.firmware.flash_manifest import verify_detached  # noqa: E402
from maipai_body.bodies.stackchan.firmware.openssl_cli import openssl_cli  # noqa: E402

MAX_IMAGE = 16 * 1024 * 1024  # an app-only OTA image; larger needs a full release (scripts/release.sh)


def fail(message: str, code: int = 1) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(code)


def home_dir_default() -> Path:
    env = os.environ.get("MAIPAI_DEV_RELEASE_DIR")
    return Path(env).expanduser() if env else Path.home() / ".config" / "maipai" / "dev-release"


def next_build_number(home: Path) -> int:
    """The dev release counter: read <home>/build-number.txt, add 1, write it back atomically (scripts/make-dev-release.sh)."""
    counter = home / "build-number.txt"
    try:
        value = int((counter.read_text().strip() or "0"))
    except FileNotFoundError:
        value = 0
    except ValueError:
        fail(f"The build number file {counter} does not hold a number. Put the last dev build number in it, then run again.")
    number = value + 1
    home.mkdir(parents=True, exist_ok=True)
    # atomic replace through a temp file so a crash cannot leave a half-written counter
    with tempfile.NamedTemporaryFile(dir=str(home), prefix=".build-number-", delete=False) as tmp:
        tmp.write(f"{number}\n".encode())
        tmp_name = tmp.name
    os.chmod(tmp_name, 0o600)
    os.replace(tmp_name, str(counter))
    return number


def _write600(path: Path, data: bytes) -> None:
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Sign an app-only firmware image for a dev over-the-air update.")
    ap.add_argument("image", type=Path)
    ap.add_argument("--build", type=int, default=None)
    ap.add_argument("--board-id", default=asset_transport.BOARD_ID.decode("ascii"))
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--key", type=Path, default=None)
    ap.add_argument("--home-dir", type=Path, default=None)
    a = ap.parse_args(argv)

    home = (a.home_dir or home_dir_default()).expanduser().resolve()
    key = (a.key or home / "dev-release-key.pem").expanduser().resolve()

    if key.is_file() and ROOT in key.parents:
        fail(f"The key file {key} is inside the git repository. Keep signing keys out of the repo; use the dev key in {home}.", 2)
    if not key.parent.is_relative_to(home) and key != home:
        fail(f"The dev OTA signs only with the dev key in {home}. Use that key, never the release key.", 2)
    if not key.is_file():
        fail(f"There is no dev key yet. Run scripts/make-dev-release.sh once to make it.", 2)

    image = a.image.expanduser().resolve()
    if not image.is_file():
        fail(f"The app image {image} is not a file. Pass the path to the app-only image to sign.", 2)
    data = image.read_bytes()
    if len(data) > MAX_IMAGE:
        fail(f"The app image is {len(data)} bytes, more than the 16 MiB dev OTA limit. Make a full release (scripts/release.sh) instead.", 2)

    if a.build is not None:
        if not 1 <= a.build < 2**31:
            fail("The build number must be a whole number from 1 up to 2147483647 (it only ever goes up).", 2)
        build = a.build
    else:
        build = next_build_number(home)

    out = (a.out or home / "ota" / f"build-{build}").expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        out.mkdir(parents=False)
        os.chmod(str(out), 0o700)
    except FileExistsError:
        fail(f"The output folder {out} already exists. Pass --out with a new folder or a different --build number.", 2)

    name = image.name
    try:
        signature = subprocess.run(
            [openssl_cli(), "pkeyutl", "-sign", "-rawin", "-inkey", str(key), "-in", str(image)], check=True, capture_output=True
        ).stdout
        if len(signature) != update_header.SIGNATURE_LEN:
            fail("The image signature has the wrong size. The signing step failed; run again.", 3)
        public = subprocess.run([openssl_cli(), "pkey", "-in", str(key), "-pubout"], check=True, capture_output=True).stdout
        board = a.board_id.encode("ascii")
        package = update_header.sign_package(update_header.build_header(build, data, board), key)
    except (subprocess.CalledProcessError, ValueError, OSError) as error:
        detail = error.stderr.decode(errors="replace").strip() if isinstance(error, subprocess.CalledProcessError) and error.stderr else str(error)
        fail(f"Signing failed: {detail or 'the OpenSSL step failed. Check the dev key and run again.'}")

    try:
        _write600(out / name, data)
        _write600(out / f"{name}.sig", signature)
        _write600(out / f"{name}.hdr", package[: update_header.HEADER_LEN])
        _write600(out / f"{name}.hdr.sig", package[update_header.HEADER_LEN:])
        _write600(out / "dev-key.pub.pem", public)
        _write600(
            out / "dev-ota.json",
            (
                json.dumps(
                    {
                        "name": name,
                        "build": build,
                        "sha256": hashlib.sha256(data).hexdigest(),
                        "size": len(data),
                        "board_id": a.board_id,
                        "signed_with": "dev key",
                        "created": int(time.time()),
                    },
                    sort_keys=True,
                    indent=2,
                )
                + "\n"
            ).encode(),
        )
    except OSError as error:
        fail(f"The signed folder could not be written to {out}: {error}")

    pub = out / "dev-key.pub.pem"
    if not verify_detached((out / name).read_bytes(), (out / f"{name}.sig").read_bytes(), pub):
        fail("The image signature does not verify. The signed folder was written to " + str(out) + " but must not be used; delete it and run again.")
    verdict = update_header.verify_package(
        (out / f"{name}.hdr").read_bytes() + (out / f"{name}.hdr.sig").read_bytes(),
        (out / name).read_bytes(),
        pub,
        installed_build=None,
        board_id=board,
    )
    if not verdict.ok:
        fail(f"The update header does not verify: {verdict.reason} Delete {out} and run again.")

    print(f"dev-ota: build {build} ready in {out}")
    print(f"dev-ota: sha256 {hashlib.sha256(data).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
