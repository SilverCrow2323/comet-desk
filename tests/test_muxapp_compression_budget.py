import zipfile

import tools.build_muxapp as builder


def test_rejects_extreme_archive_compression_ratio(tmp_path, monkeypatch):
    monkeypatch.setattr(builder, "MAX_ARCHIVE_COMPRESSION_RATIO", 2)
    archive_path = tmp_path / "compression-bomb.muxapp"
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("CometDesk/data/repetitive.bin", b"A" * 8192)

    errors = builder.validate_archive(archive_path)
    assert any("compression ratio exceeds 2" in error for error in errors)
