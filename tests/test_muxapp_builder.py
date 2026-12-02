from pathlib import Path
import sys
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import tools.build_muxapp as builder
from tools.build_muxapp import validate_archive


def _archive(path: Path, entries: dict[str, bytes], executable=(), special=()):
    with zipfile.ZipFile(path, "w") as archive:
        for name, payload in entries.items():
            info = zipfile.ZipInfo(name)
            mode = (stat.S_IFIFO if name in special else stat.S_IFREG) | (0o755 if name in executable else 0o644)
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
    assert any("archive path" in error for error in validate_archive(path))


def test_rejects_casefold_colliding_paths(tmp_path):
    path = tmp_path / "case-collision.muxapp"
    entries = _valid_entries()
    entries["CometDesk/LOVE/main.lua"] = b"shadow"
    _archive(path, entries, executable={"CometDesk/mux_launch.sh"})
    assert any("case-colliding" in error for error in validate_archive(path))


def test_rejects_ambiguous_raw_path_components(tmp_path):
    path = tmp_path / "ambiguous-path.muxapp"
    entries = _valid_entries()
    entries["CometDesk/love//alias.lua"] = b"ambiguous"
    _archive(path, entries, executable={"CometDesk/mux_launch.sh"})
    assert any("ambiguous archive path" in error for error in validate_archive(path))


def test_rejects_archive_entry_count_over_budget(tmp_path, monkeypatch):
    monkeypatch.setattr(builder, "MAX_ARCHIVE_ENTRIES", 7)
    path = tmp_path / "too-many-entries.muxapp"
    entries = _valid_entries()
    entries["CometDesk/data/extra.txt"] = b"extra"
    _archive(path, entries, executable={"CometDesk/mux_launch.sh"})
    assert any("exceeds 7 entries" in error for error in validate_archive(path))


def test_rejects_total_uncompressed_size_over_budget(tmp_path, monkeypatch):
    monkeypatch.setattr(builder, "MAX_ARCHIVE_UNCOMPRESSED_BYTES", 128)
    path = tmp_path / "expanded-too-large.muxapp"
    _archive(path, _valid_entries(), executable={"CometDesk/mux_launch.sh"})
    assert any("uncompressed bytes" in error for error in validate_archive(path))


def test_rejects_single_oversized_uncompressed_entry(tmp_path, monkeypatch):
    monkeypatch.setattr(builder, "MAX_ARCHIVE_ENTRY_BYTES", 32)
    path = tmp_path / "entry-too-large.muxapp"
    _archive(path, _valid_entries(), executable={"CometDesk/mux_launch.sh"})
    assert any("entry exceeds" in error for error in validate_archive(path))


def test_runtime_download_rejects_declared_oversize_before_writing(tmp_path, monkeypatch):
    class Response:
        headers = {"Content-Length": "17"}
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _size): raise AssertionError("oversized response must be rejected before reading")

    monkeypatch.setattr(builder, "MAX_RUNTIME_DOWNLOAD_BYTES", 16)
    monkeypatch.setattr(builder, "RUNTIME_FILES", {"lib/love": "lib/love"})
    monkeypatch.setattr(builder.urllib.request, "urlopen", lambda *_args, **_kwargs: Response())
    destination = tmp_path / "runtime"
    import pytest
    with pytest.raises(RuntimeError, match="outside the allowed range"):
        builder.fetch_runtime(destination)
    assert not (destination / "lib" / "love").exists()


def test_runtime_download_rejects_truncated_content_length(tmp_path, monkeypatch):
    class Response:
        headers = {"Content-Length": "80"}
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _size): return b"x" * 79

    monkeypatch.setattr(builder, "MAX_RUNTIME_DOWNLOAD_BYTES", 128)
    monkeypatch.setattr(builder, "RUNTIME_FILES", {"lib/love": "lib/love"})
    monkeypatch.setattr(builder.urllib.request, "urlopen", lambda *_args, **_kwargs: Response())
    import pytest
    with pytest.raises(RuntimeError, match="was truncated"):
        builder.fetch_runtime(tmp_path / "runtime")
    assert not (tmp_path / "runtime" / "lib" / "love").exists()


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



def test_rejects_special_file_entries(tmp_path):
    path = tmp_path / "special-file.muxapp"
    entries = _valid_entries()
    entries["CometDesk/runtime.pipe"] = b"not a regular file"
    _archive(path, entries, executable={"CometDesk/mux_launch.sh"}, special={"CometDesk/runtime.pipe"})
    assert any("special file type" in error for error in validate_archive(path))


def test_rejects_file_directory_prefix_collisions(tmp_path):
    path = tmp_path / "file-directory-collision.muxapp"
    entries = _valid_entries()
    entries["CometDesk/love"] = b"this file conflicts with the love/ directory"
    _archive(path, entries, executable={"CometDesk/mux_launch.sh"})
    assert any("collides with an existing directory path" in error for error in validate_archive(path))


def test_rejects_non_nfc_archive_paths(tmp_path):
    path = tmp_path / "non-nfc.muxapp"
    entries = _valid_entries()
    entries["CometDesk/love/e\u0301.lua"] = b"ambiguous Unicode spelling"
    _archive(path, entries, executable={"CometDesk/mux_launch.sh"})
    assert any("unsafe or ambiguous archive path" in error for error in validate_archive(path))


def test_rejects_unicode_format_controls_in_archive_paths(tmp_path):
    path = tmp_path / "bidi-control.muxapp"
    entries = _valid_entries()
    entries["CometDesk/love/\u202e.lua"] = b"bidi control"
    _archive(path, entries, executable={"CometDesk/mux_launch.sh"})
    assert any("unsafe or ambiguous archive path" in error for error in validate_archive(path))


def test_rejects_required_file_with_wrong_case_without_crashing(tmp_path):
    path = tmp_path / "wrong-case-required.muxapp"
    entries = _valid_entries()
    del entries["CometDesk/love/main.lua"]
    entries["CometDesk/love/Main.lua"] = b"function love.draw() end\\n"
    _archive(path, entries, executable={"CometDesk/mux_launch.sh"})
    errors = validate_archive(path)
    assert any("required path has incorrect case" in error for error in errors)


def test_rejects_runtime_file_with_wrong_case_without_key_error(tmp_path):
    path = tmp_path / "wrong-case-runtime.muxapp"
    entries = _valid_entries()
    del entries["CometDesk/lib/liblove-11.5.so"]
    entries["CometDesk/lib/LIBLOVE-11.5.so"] = _elf()
    _archive(path, entries, executable={"CometDesk/mux_launch.sh"})
    errors = validate_archive(path)
    assert any("runtime path has incorrect case" in error for error in errors)

def test_rejects_archive_over_compressed_file_budget(tmp_path, monkeypatch):
    path = tmp_path / "oversized-compressed.muxapp"
    _archive(path, _valid_entries(), executable={"CometDesk/mux_launch.sh"})
    monkeypatch.setattr(builder, "MAX_ARCHIVE_COMPRESSED_BYTES", path.stat().st_size - 1)
    errors = validate_archive(path)
    assert errors == [f"archive exceeds {builder.MAX_ARCHIVE_COMPRESSED_BYTES} compressed bytes"]


def test_rejects_symlinked_archive_file(tmp_path):
    target = tmp_path / "target.muxapp"
    _archive(target, _valid_entries(), executable={"CometDesk/mux_launch.sh"})
    link = tmp_path / "linked.muxapp"
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        import pytest
        pytest.skip("symlink creation is not supported on this runner")
    assert validate_archive(link) == [
        "archive must be a regular file, not a symlink or special file"
    ]



def test_rejects_archive_paths_over_portable_byte_and_depth_limits(tmp_path):
    path = tmp_path / "overlong-path.muxapp"
    entries = _valid_entries()
    entries["CometDesk/data/" + "x" * 230 + ".bin"] = b"x"
    _archive(path, entries, executable={"CometDesk/mux_launch.sh"})
    errors = validate_archive(path)
    assert any("archive path exceeds the 240-byte or 32-component limit" in error for error in errors)


def test_rejects_zip_compression_not_supported_by_target_extractor(tmp_path):
    import zipfile
    path = tmp_path / "bzip2.muxapp"
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_BZIP2) as archive:
        for name, payload in _valid_entries().items():
            info = zipfile.ZipInfo(name)
            info.compress_type = zipfile.ZIP_BZIP2
            if name == "CometDesk/mux_launch.sh":
                info.external_attr = (0o100755 << 16)
            archive.writestr(info, payload)
    errors = validate_archive(path)
    assert any("unsupported ZIP compression method" in error for error in errors)



def test_rejects_archive_paths_over_component_depth_limit(tmp_path):
    path = tmp_path / "deep-path.muxapp"
    entries = _valid_entries()
    entries["CometDesk/" + "/".join(["d"] * 32 + ["file.bin"])] = b"x"
    _archive(path, entries, executable={"CometDesk/mux_launch.sh"})
    errors = validate_archive(path)
    assert any("archive path exceeds the 240-byte or 32-component limit" in error for error in errors)



def _make_required_project(root: Path):
    (root / "mux_launch.sh").write_text("#!/bin/sh\\n", encoding="utf-8")
    love = root / "love"
    love.mkdir()
    (love / "main.lua").write_text("function love.draw() end\\n", encoding="utf-8")
    (love / "conf.lua").write_text("function love.conf(t) end\\n", encoding="utf-8")
    (love / "device_probe.lua").write_text("return {}\\n", encoding="utf-8")


def test_build_rejects_symlinked_required_source_file(tmp_path, monkeypatch):
    import pytest
    monkeypatch.setattr(builder, "ROOT", tmp_path)
    _make_required_project(tmp_path)
    outside = tmp_path / "outside.lua"
    outside.write_text("return 'outside'\\n", encoding="utf-8")
    target = tmp_path / "love" / "main.lua"
    target.unlink()
    try:
        target.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not supported on this runner")

    with pytest.raises(RuntimeError, match="must not traverse symlinks"):
        builder.build(tmp_path / "dist" / "CometDesk.muxapp")


def test_build_rejects_symlinked_required_parent_directory(tmp_path, monkeypatch):
    import pytest
    monkeypatch.setattr(builder, "ROOT", tmp_path)
    (tmp_path / "mux_launch.sh").write_text("#!/bin/sh\\n", encoding="utf-8")
    outside = tmp_path / "outside-love"
    outside.mkdir()
    (outside / "main.lua").write_text("function love.draw() end\\n", encoding="utf-8")
    (outside / "conf.lua").write_text("function love.conf(t) end\\n", encoding="utf-8")
    (outside / "device_probe.lua").write_text("return {}\\n", encoding="utf-8")
    try:
        (tmp_path / "love").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not supported on this runner")

    with pytest.raises(RuntimeError, match="must not traverse symlinks"):
        builder.build(tmp_path / "dist" / "CometDesk.muxapp")
