"""Regression coverage for Linux mount decoding and MMC capacity lookup."""
import importlib.util
from pathlib import Path

MODULE = Path(__file__).parents[1] / "service" / "device_probe.py"
SPEC = importlib.util.spec_from_file_location("device_probe_storage_edges", MODULE)
probe = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(probe)


def test_mount_parser_decodes_kernel_octal_escapes(monkeypatch):
    monkeypatch.setattr(
        probe, "read_text",
        lambda _path: r"/dev/mmcblk0p1 /mnt/my\\040card ext4 rw,relatime 0 0",
    )
    mounts = probe._mounts()
    assert mounts == [{
        "source": "/dev/mmcblk0p1",
        "mount_point": "/mnt/my card",
        "filesystem": "ext4",
        "options": "rw,relatime",
    }]


def test_mmc_partition_capacity_uses_parent_disk_and_512_byte_sectors(monkeypatch):
    seen = []
    def fake_read(path):
        seen.append(str(path))
        return "61071360" if str(path).endswith("/mmcblk0/size") else None
    monkeypatch.setattr(probe, "read_text", fake_read)
    assert probe._block_size_bytes("/dev/mmcblk0p1") == 61071360 * 512
    assert seen == ["/sys/class/block/mmcblk0/size"]


def test_non_mmc_sources_do_not_probe_sysfs(monkeypatch):
    monkeypatch.setattr(probe, "read_text", lambda _path: (_ for _ in ()).throw(AssertionError()))
    assert probe._block_size_bytes("/dev/sda1") is None


def test_whole_mmc_device_name_is_preserved(monkeypatch):
    seen = []
    monkeypatch.setattr(probe, "read_text", lambda path: seen.append(str(path)) or "100")
    assert probe._block_size_bytes("/dev/mmcblk1") == 51200
    assert seen == ["/sys/class/block/mmcblk1/size"]


def test_invalid_octal_escape_is_preserved(monkeypatch):
    monkeypatch.setattr(
        probe, "read_text",
        lambda _path: r"/dev/mmcblk0p1 /mnt/bad\\888 ext4 rw 0 0",
    )
    assert probe._mounts()[0]["mount_point"] == r"/mnt/bad\\888"
