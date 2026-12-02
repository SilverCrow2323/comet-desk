#!/usr/bin/env python3
"""Build a self-contained AArch64 muOS .muxapp for Comet Desk."""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import stat
import tempfile
import urllib.error
import urllib.request
import zipfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
VOID_DESK_RUNTIME_COMMIT = "0fd1447bcf9f31a5e812f78b9e2afed4db01cce7"
RUNTIME_FILES = {
    "lib/love": "lib/love",
    "lib/liblove-11.5.so": "lib/liblove-11.5.so",
    "lib/libluajit-5.1.so.2": "lib/libluajit-5.1.so.2",
}
REQUIRED = (
    "mux_launch.sh", "love/main.lua", "love/conf.lua", "love/device_probe.lua",
)
AARCH64_MACHINE = 183
MAX_ARCHIVE_ENTRIES = 4096
MAX_ARCHIVE_UNCOMPRESSED_BYTES = 256 * 1024 * 1024
MAX_ARCHIVE_ENTRY_BYTES = 128 * 1024 * 1024
MAX_ARCHIVE_COMPRESSION_RATIO = 1000
MAX_ARCHIVE_PATH_BYTES = 240
MAX_ARCHIVE_PATH_COMPONENTS = 32
SUPPORTED_ARCHIVE_COMPRESSION = frozenset({zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED})
MAX_ARCHIVE_COMPRESSED_BYTES = 320 * 1024 * 1024
MAX_RUNTIME_DOWNLOAD_BYTES = 64 * 1024 * 1024
LOVE_BLOB_SHA1 = "f28fbe1f41b32708a4d80ed58a92f12cdfd8f0da"
LOVE_RUNTIME_SOURCE_URL = "https://raw.githubusercontent.com/SilverCrow2323/dolphin-rt-core/e71832495b2bb4b4eac3172af12905a898408be7/Core_History/Dolphin%20RtCore%20for%20MuOS%20v11.5.00%20Triptych/Flavour%20III%20%7C%20'Frontendone'%20%5B%20Full%20L%C3%96VE%20Frontend%20GUI%20%5D/DolphinUI/lib/liblove-11.5.so"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()


def fetch_runtime(destination: Path) -> None:
    base = (
        "https://raw.githubusercontent.com/SilverCrow2323/"
        f"Void-Desk-Project/{VOID_DESK_RUNTIME_COMMIT}/"
    )
    destination.mkdir(parents=True, exist_ok=True)
    for relative, source in RUNTIME_FILES.items():
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        url = LOVE_RUNTIME_SOURCE_URL if relative == "lib/liblove-11.5.so" else base + source
        request = urllib.request.Request(url, headers={"User-Agent": "CometDesk-builder"})
        with urllib.request.urlopen(request, timeout=90) as response:
            declared_length = response.headers.get("Content-Length")
            if declared_length is not None:
                try:
                    declared_length = int(declared_length)
                except (TypeError, ValueError) as exc:
                    raise RuntimeError(f"runtime response has an invalid Content-Length: {relative}") from exc
                if declared_length < 64 or declared_length > MAX_RUNTIME_DOWNLOAD_BYTES:
                    raise RuntimeError(f"runtime response length is outside the allowed range: {relative}")
            payload = response.read(MAX_RUNTIME_DOWNLOAD_BYTES + 1)
        if len(payload) > MAX_RUNTIME_DOWNLOAD_BYTES:
            raise RuntimeError(f"runtime download exceeds {MAX_RUNTIME_DOWNLOAD_BYTES} bytes: {relative}")
        if declared_length is not None and len(payload) != declared_length:
            raise RuntimeError(f"runtime download was truncated: {relative}")
        if len(payload) < 64:
            raise RuntimeError(f"runtime file is unexpectedly small: {relative}")
        if relative == "lib/liblove-11.5.so" and git_blob_sha(payload) != LOVE_BLOB_SHA1:
            raise RuntimeError("pinned LÖVE shared library failed its Git blob checksum")
        if payload[:4] != b"\x7fELF" or payload[4] != 2 or payload[5] != 1:
            raise RuntimeError(f"{relative} is not a 64-bit little-endian ELF")
        machine = int.from_bytes(payload[18:20], "little")
        if machine != AARCH64_MACHINE:
            raise RuntimeError(f"{relative} is not an AArch64 binary (ELF machine {machine})")
        target.write_bytes(payload)
        target.chmod(0o755 if relative == "lib/love" else 0o644)


def zip_timestamp():
    epoch = max(int(os.environ.get("SOURCE_DATE_EPOCH", "315532800")), 315532800)
    return datetime.fromtimestamp(epoch, tz=timezone.utc).timetuple()[:6]


def validate_archive(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        metadata = path.lstat()
    except OSError as exc:
        return [f"cannot inspect archive file: {exc}"]
    if not stat.S_ISREG(metadata.st_mode):
        return ["archive must be a regular file, not a symlink or special file"]
    if metadata.st_size > MAX_ARCHIVE_COMPRESSED_BYTES:
        return [f"archive exceeds {MAX_ARCHIVE_COMPRESSED_BYTES} compressed bytes"]
    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            if not infos:
                return ["archive is empty"]
            if len(infos) > MAX_ARCHIVE_ENTRIES:
                errors.append(f"archive exceeds {MAX_ARCHIVE_ENTRIES} entries")
                return errors
            expanded_size = sum(item.file_size for item in infos)
            if expanded_size > MAX_ARCHIVE_UNCOMPRESSED_BYTES:
                return [f"archive exceeds {MAX_ARCHIVE_UNCOMPRESSED_BYTES} uncompressed bytes"]
            oversized = next((item for item in infos if item.file_size > MAX_ARCHIVE_ENTRY_BYTES), None)
            if oversized is not None:
                return [f"archive entry exceeds {MAX_ARCHIVE_ENTRY_BYTES} uncompressed bytes: {oversized.filename}"]
            top = set()
            seen = set()
            entry_names = {}
            entry_types = {}
            for item in infos:
                name = item.filename
                is_dir = item.is_dir()
                raw_name = name[:-1] if is_dir and name.endswith("/") else name
                parts = raw_name.split("/")
                try:
                    path_bytes = len(raw_name.encode("utf-8"))
                except UnicodeEncodeError:
                    errors.append(f"archive path is not valid UTF-8: {name!r}")
                    continue
                if path_bytes > MAX_ARCHIVE_PATH_BYTES or len(parts) > MAX_ARCHIVE_PATH_COMPONENTS:
                    errors.append(f"archive path exceeds the {MAX_ARCHIVE_PATH_BYTES}-byte or {MAX_ARCHIVE_PATH_COMPONENTS}-component limit: {name!r}")
                    continue
                if item.compress_type not in SUPPORTED_ARCHIVE_COMPRESSION:
                    errors.append(f"unsupported ZIP compression method: {name}")
                    continue
                if (
                    not raw_name
                    or name.startswith("/")
                    or "\\" in name
                    or ":" in name
                    or any(part in {"", ".", ".."} for part in parts)
                    or any(unicodedata.category(character) in {"Cc", "Cf", "Cs"} for character in name)
                    or name != unicodedata.normalize("NFC", name)
                ):
                    errors.append(f"unsafe or ambiguous archive path: {name!r}")
                    continue
                folded = raw_name.casefold()
                if folded in seen:
                    errors.append(f"duplicate or case-colliding archive entry: {name}")
                    continue
                if item.file_size and (
                    item.compress_size == 0
                    or item.file_size > item.compress_size * MAX_ARCHIVE_COMPRESSION_RATIO
                ):
                    errors.append(
                        f"archive compression ratio exceeds {MAX_ARCHIVE_COMPRESSION_RATIO}: {name}"
                    )
                    continue
                if item.flag_bits & 0x1:
                    errors.append(f"encrypted archive entry is not allowed: {name}")
                    continue
                mode = (item.external_attr >> 16) & 0xFFFF
                file_type = stat.S_IFMT(mode)
                if stat.S_ISLNK(mode) or file_type not in (0, stat.S_IFREG, stat.S_IFDIR):
                    errors.append(f"special file type is not allowed: {name}")
                    continue
                if (is_dir and file_type == stat.S_IFREG) or (not is_dir and file_type == stat.S_IFDIR):
                    errors.append(f"archive entry type does not match its path: {name}")
                    continue
                ancestors = ["/".join(parts[:index]).casefold() for index in range(1, len(parts))]
                if any(entry_types.get(parent) is False for parent in ancestors):
                    errors.append(f"archive file is used as a parent directory: {name}")
                    continue
                if not is_dir and any(existing.startswith(folded + "/") for existing in entry_types):
                    errors.append(f"archive file collides with an existing directory path: {name}")
                    continue
                seen.add(folded)
                entry_names[folded] = name
                entry_types[folded] = is_dir
                top.add(parts[0])
            if top != {"CometDesk"}:
                errors.append("archive must contain exactly one CometDesk/ root")
            for required in REQUIRED:
                expected = "CometDesk/" + required
                actual = entry_names.get(expected.casefold())
                if actual is None:
                    errors.append(f"required file missing: {required}")
                elif actual != expected:
                    errors.append(f"required path has incorrect case: expected {expected}")
            for required in RUNTIME_FILES:
                expected = "CometDesk/" + required
                actual = entry_names.get(expected.casefold())
                if actual is None:
                    errors.append(f"runtime file missing: {required}")
                    continue
                if actual != expected:
                    errors.append(f"runtime path has incorrect case: expected {required}")
                    continue
                data = archive.read(actual)
                if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
                    errors.append(f"invalid AArch64 ELF: {required}")
                elif int.from_bytes(data[18:20], "little") != AARCH64_MACHINE:
                    errors.append(f"wrong ELF machine: {required}")
            launcher = next((item for item in infos if item.filename == "CometDesk/mux_launch.sh"), None)
            if launcher and not (((launcher.external_attr >> 16) & 0o111) != 0):
                errors.append("mux_launch.sh is not executable in the archive")
    except (OSError, zipfile.BadZipFile) as exc:
        errors.append(f"cannot read archive: {exc}")
    return errors


def _required_project_file(relative: str) -> Path:
    """Resolve a required source only through regular, non-symlink project components."""
    path = PurePosixPath(relative)
    if path.is_absolute() or not path.parts or any(part in {"", ".", ".."} for part in path.parts):
        raise RuntimeError(f"required project path is not a safe relative path: {relative}")
    current = ROOT
    try:
        root_mode = current.lstat().st_mode
    except OSError as exc:
        raise RuntimeError(f"project root cannot be inspected: {exc}") from exc
    if not stat.S_ISDIR(root_mode):
        raise RuntimeError("project root must be a regular directory")
    for index, part in enumerate(path.parts):
        current = current / part
        try:
            mode = current.lstat().st_mode
        except OSError as exc:
            raise RuntimeError(f"required project file missing or unreadable: {relative}") from exc
        if stat.S_ISLNK(mode):
            raise RuntimeError(f"required project path must not traverse symlinks: {relative}")
        if index < len(path.parts) - 1:
            if not stat.S_ISDIR(mode):
                raise RuntimeError(f"required project path parent is not a directory: {relative}")
        elif not stat.S_ISREG(mode):
            raise RuntimeError(f"required project source must be a regular file: {relative}")
    return current


def build(output: Path) -> Path:
    sources = {relative: _required_project_file(relative) for relative in REQUIRED}
    output = output.resolve()
    with tempfile.TemporaryDirectory(prefix="comet-muxapp-") as temp:
        staging = Path(temp)
        package = staging / "CometDesk"
        package.mkdir()
        for relative in REQUIRED:
            target = package / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(sources[relative], target)
            if relative == "mux_launch.sh":
                target.chmod(0o755)
        fetch_runtime(package)
        (package / "data").mkdir(exist_ok=True)
        output.parent.mkdir(parents=True, exist_ok=True)
        timestamp = zip_timestamp()
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=7) as archive:
            for path in sorted(package.rglob("*")):
                if not path.is_file():
                    continue
                name = path.relative_to(staging).as_posix()
                info = zipfile.ZipInfo(name, date_time=timestamp)
                mode = stat.S_IMODE(path.stat().st_mode)
                info.external_attr = (stat.S_IFREG | mode) << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, path.read_bytes())
    errors = validate_archive(output)
    if errors:
        output.unlink(missing_ok=True)
        raise RuntimeError("; ".join(errors))
    digest = sha256_file(output)
    output.with_suffix(output.suffix + ".sha256").write_text(
        f"{digest}  {output.name}\n", encoding="ascii"
    )
    print(f"[muxapp] OK: {output} ({output.stat().st_size / 1048576:.1f} MiB)")
    print(f"[muxapp] SHA-256: {digest}")
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist" / "CometDesk-dev.muxapp")
    args = parser.parse_args()
    try:
        build(args.output)
    except (OSError, RuntimeError, urllib.error.URLError) as exc:
        print(f"[muxapp] ERROR: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
