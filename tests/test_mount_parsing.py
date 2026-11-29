import importlib.util
import os
from pathlib import Path

MODULE = Path(__file__).parents[1] / "service" / "device_probe.py"
SPEC = importlib.util.spec_from_file_location("device_probe_mount_tests", MODULE)
probe = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(probe)


def test_mount_fields_decode_linux_space_and_backslash_escapes():
    assert probe._unescape_mount_field(r"/mnt/My\040Card") == "/mnt/My Card"
    assert probe._unescape_mount_field(r"/dev/disk\134image") == "/dev/disk\\image"


def test_invalid_octal_escape_is_preserved_instead_of_becoming_invalid_unicode():
    assert probe._unescape_mount_field(r"/mnt/card\777") == r"/mnt/card\777"


def test_storage_inventory_reads_block_capacity_once_per_mount(monkeypatch):
    monkeypatch.setattr(
        probe,
        "_mounts",
        lambda: [{
            "source": "/dev/mmcblk0p1",
            "mount_point": "/mnt/mmc",
            "filesystem": "ext4",
            "options": "ro,relatime",
        }],
    )
    monkeypatch.setattr(
        probe,
        "_filesystem_stats",
        lambda _path: {
            "total_bytes": 60,
            "used_bytes": 10,
            "available_bytes": 45,
        },
    )
    calls = []
    monkeypatch.setattr(
        probe,
        "_block_size_bytes",
        lambda source: calls.append(source) or 64,
    )

    result = probe.storage_inventory()

    assert calls == ["/dev/mmcblk0p1"]
    assert result[0]["block_device_capacity_bytes"] == 64
    assert result[0]["capacity_note"] == (
        "Block-device and filesystem capacity are reported separately."
    )
    assert result[0]["read_only"] is True


def test_mount_fields_decode_utf8_bytes_as_one_filesystem_path():
    expected = os.fsdecode(b"/mnt/caf\xc3\xa9")
    assert probe._unescape_mount_field(r"/mnt/caf\303\251") == expected


def test_mount_fields_preserve_non_utf8_bytes_and_out_of_range_escapes():
    non_utf8 = os.fsdecode(b"/mnt/card\xff")
    assert probe._unescape_mount_field(non_utf8) == non_utf8
    assert probe._unescape_mount_field(r"/mnt/card\400") == r"/mnt/card\400"


def test_filesystem_stats_rejects_impossible_block_accounting(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(
        probe.os,
        "statvfs",
        lambda _path: SimpleNamespace(
            f_frsize=4096,
            f_bsize=4096,
            f_blocks=10,
            f_bfree=11,
            f_bavail=12,
        ),
    )
    assert probe._filesystem_stats("/mnt/mmc") is None


def test_filesystem_stats_uses_block_size_when_fragment_size_is_zero(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(
        probe.os,
        "statvfs",
        lambda _path: SimpleNamespace(
            f_frsize=0,
            f_bsize=4096,
            f_blocks=100,
            f_bfree=40,
            f_bavail=30,
        ),
    )
    assert probe._filesystem_stats("/mnt/mmc") == {
        "total_bytes": 409600,
        "used_bytes": 245760,
        "available_bytes": 122880,
    }


def test_storage_inventory_omits_mounts_with_impossible_capacity_stats(monkeypatch):
    monkeypatch.setattr(
        probe,
        "_mounts",
        lambda: [{
            "source": "/dev/mmcblk0p1",
            "mount_point": "/mnt/mmc",
            "filesystem": "ext4",
            "options": "rw,relatime",
        }],
    )
    monkeypatch.setattr(probe, "_filesystem_stats", lambda _path: None)
    monkeypatch.setattr(
        probe,
        "_block_size_bytes",
        lambda _source: (_ for _ in ()).throw(AssertionError("invalid mount must be skipped")),
    )
    assert probe.storage_inventory() == []
