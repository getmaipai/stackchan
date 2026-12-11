# Placement: host body (third-party files are downloaded and hash-checked, never copied into the repository: org rule docs/RELEASES-AND-DEPENDENCIES.md)
"""Download the pinned third-party files (today: ESP Web Tools for the ``/install`` page) and check every SHA-256 before a file is kept.

The pin is ``flasher/esp-web-tools.PIN`` (``maipai_body/_flasher/esp-web-tools.PIN`` in the wheel). Each file is downloaded to a temporary name in the
target folder, hashed while it arrives, and moved into place only when the hash matches. A mismatch deletes the temporary file and stops. A file that is
already in place and correct is skipped, so a second run downloads nothing. ``scripts/fetch-esp-web-tools.sh`` does the same job in bash.

Nothing here runs at import or at page load: the download happens only when ``fetch`` is called (the button on the ``/install`` page, or a person).
"""

from __future__ import annotations

import hashlib
import os
import re
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

PIN_NAME = "esp-web-tools.PIN"
FOLDER = "esp-web-tools"
MAX_FILE_BYTES = 8 * 1024 * 1024
TIMEOUT_SECONDS = 30
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_SHA = re.compile(r"^[0-9a-f]{64}$")
_SETTINGS = ("package", "version", "license")
_LINE_HELP = "Each file line reads: file <64-character sha256> <plain name> <https address> (license instead of file for the license text)."

Opener = Callable[[str], BinaryIO]


class FetchError(Exception):
    """A download or a pin file problem; ``str(error)`` says what went wrong and what to do."""


@dataclass(frozen=True)
class PinFile:
    kind: str  # "file" or "license"
    sha256: str
    name: str
    url: str


@dataclass(frozen=True)
class Pin:
    package: str
    version: str
    license: str
    files: list[PinFile] = field(default_factory=list)


@dataclass(frozen=True)
class FetchResult:
    downloaded: list[str]
    skipped: list[str]


def parse_pin(text: str, *, source: str) -> Pin:
    """Read a pin file. Every problem names the file and the line and says how to fix it."""
    settings: dict[str, str] = {}
    files: list[PinFile] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        where = f"{source} line {number}"
        key, eq, value = line.partition("=")
        if eq and key in _SETTINGS:
            if key in settings:
                raise FetchError(f"{where}: {key} is set twice. Fix the file so each of package, version and license appears once, then try again.")
            settings[key] = value.strip()
            continue
        parts = line.split()
        if len(parts) != 4 or parts[0] not in ("file", "license"):
            raise FetchError(f"{where}: this line is not understood. {_LINE_HELP} Fix the line, then try again.")
        kind, digest, name, url = parts
        if not _SHA.match(digest):
            raise FetchError(f"{where}: the checksum for {name} is not 64 lowercase hex characters. Fix the line, then try again.")
        if not _NAME.match(name):
            raise FetchError(f"{where}: {name!r} is not a plain file name (letters, digits, dot, dash, underscore). Fix the line, then try again.")
        if not url.startswith("https://"):
            raise FetchError(f"{where}: the address for {name} must start with https://. Fix the line, then try again.")
        if any(f.name == name for f in files):
            raise FetchError(f"{where}: {name} is listed twice. Fix the file by removing one of the lines, then try again.")
        files.append(PinFile(kind, digest, name, url))
    for key in _SETTINGS:
        if not settings.get(key):
            raise FetchError(f"{source}: the {key}= line is missing. Fix the file by adding it, then try again.")
    if not files:
        raise FetchError(f"{source}: no files are listed. Fix the file by restoring its file lines, then try again.")
    return Pin(settings["package"], settings["version"], settings["license"], files)


def default_pin_path() -> Path:
    """The pin in a checkout (``flasher/``), or the copy the wheel packs (``maipai_body/_flasher/``)."""
    here = Path(__file__).resolve()
    options = [here.parents[2] / "flasher" / PIN_NAME, here.parent / "_flasher" / PIN_NAME]
    return next((path for path in options if path.is_file()), options[0])


def load_pin(path: Path | None = None) -> Pin:
    path = Path(path) if path is not None else default_pin_path()
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise FetchError(f"The pin file {path} could not be read ({type(error).__name__}). Restore it from the project repository, then try again.") from error
    return parse_pin(text, source=str(path))


def download_root() -> Path:
    """``MAIPAI_DOWNLOAD_DIR`` when set, else ``maipai_body/_download`` (git-ignored, not packed into the wheel)."""
    chosen = os.environ.get("MAIPAI_DOWNLOAD_DIR")
    return Path(chosen) if chosen else Path(__file__).resolve().parent / "_download"


def _file_sha256(path: Path) -> str | None:
    try:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(65536), b""):
                digest.update(block)
        return digest.hexdigest()
    except OSError:
        return None


def is_file_ok(item: PinFile, folder: Path) -> bool:
    return _file_sha256(folder / item.name) == item.sha256


def is_complete(pin: Pin, folder: Path) -> bool:
    """True only when every pinned file is in the folder and matches its SHA-256."""
    return all(is_file_ok(item, folder) for item in pin.files)


def _default_opener(url: str) -> BinaryIO:
    request = urllib.request.Request(url, headers={"User-Agent": "maipai-stackchan-host"})
    return urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS)  # noqa: S310 (https only, checked when the pin is read)


def _download(item: PinFile, folder: Path, opener: Opener) -> None:
    temp = folder / f".{item.name}.part"
    digest = hashlib.sha256()
    size = 0

    def network(error: Exception) -> FetchError:
        return FetchError(f"Could not download {item.name} from {item.url} ({error}). Check the internet connection, then try again.")

    try:
        try:
            source = opener(item.url)
        except (OSError, ValueError) as error:
            raise network(error) from error
        try:
            target = temp.open("wb")
        except OSError as error:
            source.close()
            raise FetchError(_write_message(folder, error)) from error
        with source, target:
            while True:
                try:
                    block = source.read(65536)
                except OSError as error:
                    raise network(error) from error
                if not block:
                    break
                size += len(block)
                if size > MAX_FILE_BYTES:
                    raise FetchError(
                        f"{item.name} from {item.url} is larger than {MAX_FILE_BYTES // (1024 * 1024)} MB, so it was stopped and deleted. "
                        "Check the pin file and the address, then try again."
                    )
                digest.update(block)
                try:
                    target.write(block)
                except OSError as error:
                    raise FetchError(_write_message(folder, error)) from error
        if digest.hexdigest() != item.sha256:
            raise FetchError(
                f"{item.name} from {item.url} does not match the pinned SHA-256 (expected {item.sha256[:12]}..., got {digest.hexdigest()[:12]}...). "
                "The file was deleted and not used. Try again; if it fails again the file at that address changed, so report it at the project page."
            )
        os.replace(temp, folder / item.name)
    finally:
        temp.unlink(missing_ok=True)


def _write_message(folder: Path, error: Exception) -> str:
    return (
        f"Could not write to {folder} ({error}). Free some disk space or set MAIPAI_DOWNLOAD_DIR to a folder you can write to, then try again."
    )


def fetch(pin: Pin, folder: Path, *, opener: Opener | None = None) -> FetchResult:
    """Download every pinned file that is not already in ``folder`` and correct. Nothing wrong is ever left in place."""
    folder = Path(folder)
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise FetchError(_write_message(folder, error)) from error
    take = opener or _default_opener
    downloaded: list[str] = []
    skipped: list[str] = []
    for item in pin.files:
        if is_file_ok(item, folder):
            skipped.append(item.name)
            continue
        (folder / item.name).unlink(missing_ok=True)  # a wrong file is never kept, even if the new download fails
        _download(item, folder, take)
        downloaded.append(item.name)
    return FetchResult(downloaded, skipped)
