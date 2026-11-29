import importlib.util
from pathlib import Path
from types import SimpleNamespace

MODULE = Path(__file__).parents[1] / "service" / "device_probe.py"
SPEC = importlib.util.spec_from_file_location("device_probe", MODULE)
probe = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(probe)


def test_reference_profile_has_rg35xx_h_baseline():
    assert probe.REFERENCE["device"] == "Anbernic RG35XX H"
    assert probe.REFERENCE["soc"] == "Allwinner H700"
    assert probe.REFERENCE["display"] == {"width": 640, "height": 480}
    assert probe.REFERENCE["tf1_nominal_bytes"] == 64_000_000_000


def test_memory_parser_keeps_unknown_as_none(monkeypatch):
    monkeypatch.setattr(probe, "read_text", lambda _path: "MemFree: 12 kB")
    assert probe.parse_meminfo() == {"total_bytes": None}


def test_memory_parser_reads_memtotal(monkeypatch):
    monkeypatch.setattr(
        probe, "read_text", lambda _path: "MemTotal:       1024000 kB\nMemFree: 1 kB"
    )
    assert probe.parse_meminfo()["total_bytes"] == 1024000 * 1024


def test_device_tree_identity_is_not_guessed(monkeypatch):
    monkeypatch.setattr(probe, "read_text", lambda _path: None)
    monkeypatch.setattr(probe.platform, "machine", lambda: "aarch64")
    result = probe.device_identity()
    assert result["rg35xx_h_match"] is False
    assert result["h700_match"] is False
    assert result["confidence"] == "architecture-only"


def test_storage_is_empty_when_candidate_mounts_absent(monkeypatch):
    monkeypatch.setattr(probe, "_mounts", lambda: [])
    assert probe.storage_inventory() == []



def test_filesystem_stats_uses_block_size_fallback(monkeypatch):
    monkeypatch.setattr(
        probe.os,
        "statvfs",
        lambda _path: SimpleNamespace(
            f_frsize=0, f_bsize=4096, f_blocks=10, f_bfree=4, f_bavail=3
        ),
    )
    assert probe._filesystem_stats("/mnt/mmc") == {
        "total_bytes": 40960,
        "used_bytes": 24576,
        "available_bytes": 12288,
    }


def test_filesystem_stats_rejects_zero_block_size(monkeypatch):
    monkeypatch.setattr(
        probe.os,
        "statvfs",
        lambda _path: SimpleNamespace(
            f_frsize=0, f_bsize=0, f_blocks=10, f_bfree=4, f_bavail=3
        ),
    )
    assert probe._filesystem_stats("/mnt/mmc") is None


def test_filesystem_stats_rejects_inconsistent_counters(monkeypatch):
    monkeypatch.setattr(
        probe.os,
        "statvfs",
        lambda _path: SimpleNamespace(
            f_frsize=4096, f_bsize=4096, f_blocks=10, f_bfree=8, f_bavail=9
        ),
    )
    assert probe._filesystem_stats("/mnt/mmc") is None


def test_probe_is_read_only_and_includes_live_storage(monkeypatch):
    monkeypatch.setattr(probe, "device_identity", lambda: {"model": None})
    monkeypatch.setattr(probe, "parse_meminfo", lambda: {"total_bytes": 1024})
    monkeypatch.setattr(probe, "firmware_info", lambda: {"release": None})
    monkeypatch.setattr(probe, "storage_inventory", lambda: [])
    result = probe.probe()
    assert result["read_only"] is True
    assert result["storage"] == []
    assert result["memory"]["total_bytes"] == 1024



def test_mount_field_decodes_octal_escapes():
    assert probe._unescape_mount_field(r"/mnt/My\040Card") == "/mnt/My Card"
    assert probe._unescape_mount_field(r"/mnt/My\134Card") == r"/mnt/My\Card"


def test_block_device_capacity_uses_parent_disk_sector_count(monkeypatch):
    def fake_read_text(path):
        path = Path(path)
        if path.parent.name == "mmcblk0" and path.name == "size":
            return "2048"
        return None

    monkeypatch.setattr(probe, "read_text", fake_read_text)
    assert probe._block_size_bytes("/dev/mmcblk0p1") == 2048 * 512
    assert probe._block_size_bytes("/dev/mmcblk0") == 2048 * 512


def test_block_device_capacity_rejects_non_numeric_sysfs_value(monkeypatch):
    monkeypatch.setattr(probe, "read_text", lambda _path: "2048 sectors")
    assert probe._block_size_bytes("/dev/mmcblk0p1") is None
