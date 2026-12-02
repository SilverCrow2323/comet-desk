# Comet Desk Release Qualification

## Product boundary

Comet Desk is a read-only device-inspection and desktop/session-management utility packaged as a muOS .muxapp. The current verified device probe reads procfs/device-tree data and TF1/TF2 mount metadata; optional statvfs calls are read-only. The diagnostics export is user-triggered and stays in the LÖVE save directory.

The current roadmap does not authorize an installer or automatic system modification. Desktop setup, staging, rollback and session management remain separate phases.

## Automated acceptance

- Lua 5.1 syntax validation for all shipped Lua entry points.
- Lua diagnostic export tests, including sanitization, bounded UTF-8 output, write failure, non-finite and impossible storage counters.
- Python source compilation and host tests.
- .muxapp ZIP validation: exact root/layout, regular-file-only entries, path normalization, collision rejection, bounded compressed/expanded sizes and AArch64 runtime ELF checks.
- Reproducible runtime source pin and SHA verification.

## RG35XX H / H700 acceptance

Record the exact device and muOS build. Verify:

1. TF1 detection at /mnt/mmc and TF2 detection at /mnt/sdcard, including absent-card behavior.
2. Read-only statvfs results against system-reported capacity; unavailable values must remain unknown.
3. No shell execution, writes, mount/unmount or filesystem repair during probing.
4. Controller and keyboard navigation, menu scaling and return-to-muOS behavior.
5. Diagnostics export location, report size, UTF-8 integrity and absence of raw mount source paths.
6. Low-storage display and missing/permission-denied probe behavior.
7. Clean package installation, launch and removal.

## Release blockers

- Any storage write or mount operation appearing in the read-only probe.
- Impossible counters displayed as valid capacity.
- A package that fails archive, ELF or runtime-pin checks.
- Missing RG35XX H/muOS hardware evidence.
- A release note that implies desktop setup or session management is complete when those phases remain open.

## Target

The next package remains a development .muxapp artifact, not a stable release. Do not assign a new version or publish a release until the RG35XX H acceptance record is complete.
