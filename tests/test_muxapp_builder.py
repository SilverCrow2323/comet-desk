from pathlib import Path
import stat
import zipfile

from tools.build_muxapp import validate_archive


def _archive(path: Path, entries: dict[str, bytes], executable=()):
    with zipfile.ZipFile(path, "w") as archive:
        for name, payload in entries.items():
            info = zipfile.ZipInfo(name)
            mode = stat.S_IFREG | (0o755 if name in executable else 0o644)
            info.external_attr = mode << 16
            archive.writestr(info, payload)


def _elf():
    data = bytearray(64)
    data[:4] = b"\x7fELF"
    data[4:6] = b"\x02\x01"
    data[18:20] = (183).to_bytes(2, "little")
    return bytes(data)


def _valid_entries():
    entries = {
        "CometDesk/mux_launch.sh": b"#!/bin/sh\n",
        "CometDesk/love/main.lua": b"function love.draw() end\n",
        "CometDesk/love/conf.lua": b"function love.conf(t) end\n",
        "CometDesk/love/device_probe.lua": b"return {}\n",
        "CometDesk/lib/love": _elf(),
        "CometDesk/lib/liblove-11.5.so": _elf(),
        "CometDesk/lib/libluajit-5.1.so.2": _elf(),
    }
    return entries


def test_accepts_complete_muxapp(tmp_path):
    path = tmp_path / "CometDesk.muxapp"
    _archive(path, _valid_entries(), executable={"CometDesk/mux_launch.sh"})
    assert validate_archive(path) == []


def test_rejects_path_traversal(tmp_path):
    path = tmp_path / "unsafe.muxapp"
    entries = _valid_entries()
    entries["CometDesk/../../outside"] = b"nope"
    _archive(path, entries, executable={"CometDesk/mux_launch.sh"})
    assert any("unsafe archive path" in error for error in validate_archive(path))


def test_rejects_missing_runtime(tmp_path):
    path = tmp_path / "incomplete.muxapp"
    entries = _valid_entries()
    del entries["CometDesk/lib/libluajit-5.1.so.2"]
    _archive(path, entries, executable={"CometDesk/mux_launch.sh"})
    assert any("runtime file missing" in error for error in validate_archive(path))


def test_rejects_non_executable_launcher(tmp_path):
    path = tmp_path / "not-executable.muxapp"
    _archive(path, _valid_entries())
    assert any("not executable" in error for error in validate_archive(path))


def test_fetch_runtime_uses_pinned_blob_and_checks_git_object_hash(monkeypatch, tmp_path):
    import hashlib
    from tools import build_muxapp as builder

    payload = bytearray(64)
    payload[:4] = b"\\x7fELF"
    payload[4:6] = b"\\x02\\x01"
    payload[18:20] = (183).to_bytes(2, "little")
    payload = bytes(payload)
    blob_sha = hashlib.sha1(f"blob {len(payload)}\\0".encode("ascii") + payload).hexdigest()
    monkeypatch.setattr(builder, "LOVE_BLOB_SHA1", blob_sha)
    requested = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _limit):
            return payload

    def fake_urlopen(request, timeout):
        requested.append(request.full_url)
        assert timeout == 90
        return Response()

    monkeypatch.setattr(builder.urllib.request, "urlopen", fake_urlopen)
    builder.fetch_runtime(tmp_path)

    assert requested[0] == builder.LOVE_RUNTIME_SOURCE_URL
    assert "e71832495b2bb4b4eac3172af12905a898408be7" in requested[0]
    assert len(requested) == len(builder.RUNTIME_FILES)
    assert (tmp_path / "lib/liblove-11.5.so").read_bytes() == payload


def test_fetch_runtime_rejects_changed_pinned_love_blob(monkeypatch, tmp_path):
    from tools import build_muxapp as builder

    payload = bytearray(64)
    payload[:4] = b"\\x7fELF"
    payload[4:6] = b"\\x02\\x01"
    payload[18:20] = (183).to_bytes(2, "little")
    monkeypatch.setattr(builder.urllib.request, "urlopen", lambda *_args, **_kwargs: type("Response", (), {"__enter__": lambda self: self, "__exit__": lambda self, *_: False, "read": lambda self, _limit: bytes(payload)})())

    import pytest
    with pytest.raises(RuntimeError, match="Git blob checksum"):
        builder.fetch_runtime(tmp_path)
