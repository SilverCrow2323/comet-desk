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
    return {
        "CometDesk/mux_launch.sh": b"#!/bin/sh\n",
        "CometDesk/love/main.lua": b"function love.draw() end\n",
        "CometDesk/love/conf.lua": b"function love.conf(t) end\n",
        "CometDesk/love/device_probe.lua": b"return {}\n",
        "CometDesk/lib/love": _elf(),
        "CometDesk/lib/liblove-11.5.so": _elf(),
        "CometDesk/lib/libluajit-5.1.so.2": _elf(),
    }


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


def test_rejects_casefolded_duplicate_paths(tmp_path):
    path = tmp_path / "duplicate.muxapp"
    entries = _valid_entries()
    with zipfile.ZipFile(path, "w") as archive:
        for name, payload in entries.items():
            info = zipfile.ZipInfo(name)
            info.external_attr = (stat.S_IFREG | (0o755 if name.endswith("mux_launch.sh") else 0o644)) << 16
            archive.writestr(info, payload)
        info = zipfile.ZipInfo("CometDesk/LOVE/main.lua")
        info.external_attr = (stat.S_IFREG | 0o644) << 16
        archive.writestr(info, b"duplicate")
    assert any("duplicate or case-colliding" in error for error in validate_archive(path))


def test_rejects_case_collision_in_parent_directory_component(tmp_path):
    path = tmp_path / "parent-case.muxapp"
    entries = _valid_entries()
    entries["CometDesk/LOVE/extra.lua"] = b"return {}"
    _archive(path, entries, executable={"CometDesk/mux_launch.sh"})
    assert any(
        "case-colliding archive path component" in error
        for error in validate_archive(path)
    )


def test_rejects_file_directory_prefix_collision(tmp_path):
    path = tmp_path / "file-directory.muxapp"
    entries = _valid_entries()
    entries["CometDesk/data"] = b"not-a-directory"
    entries["CometDesk/data/child.txt"] = b"child"
    _archive(path, entries, executable={"CometDesk/mux_launch.sh"})
    assert any("file/directory path collision" in error for error in validate_archive(path))


def test_rejects_special_files_in_muxapp_archive(tmp_path):
    path = tmp_path / "special-file.muxapp"
    with zipfile.ZipFile(path, "w") as archive:
        for name, payload in _valid_entries().items():
            info = zipfile.ZipInfo(name)
            mode = stat.S_IFREG | (0o755 if name.endswith("mux_launch.sh") else 0o644)
            info.external_attr = mode << 16
            archive.writestr(info, payload)
        info = zipfile.ZipInfo("CometDesk/data/device-node")
        info.external_attr = (stat.S_IFCHR | 0o600) << 16
        archive.writestr(info, b"")
    assert any(
        "special filesystem entry is not allowed" in error
        for error in validate_archive(path)
    )


def test_rejects_expanded_size_budget_before_runtime_read(tmp_path):
    path = tmp_path / "expanded.muxapp"
    _archive(path, _valid_entries(), executable={"CometDesk/mux_launch.sh"})
    assert any(
        "expanded-size limit" in error
        for error in validate_archive(path, max_expanded_bytes=32)
    )


def test_rejects_member_size_budget(tmp_path):
    path = tmp_path / "member-size.muxapp"
    _archive(path, _valid_entries(), executable={"CometDesk/mux_launch.sh"})
    assert any(
        "member exceeds" in error
        for error in validate_archive(path, max_member_bytes=8)
    )


def test_rejects_entry_count_budget(tmp_path):
    path = tmp_path / "member-count.muxapp"
    _archive(path, _valid_entries(), executable={"CometDesk/mux_launch.sh"})
    assert validate_archive(path, max_members=1) == [
        "archive exceeds the configured entry-count limit"
    ]
