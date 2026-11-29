# Roadmap

## Phase 0 — Foundation
- [x] Create the standalone QWASAR project repository.
- [x] Establish the LÖVE/Lua UI shell.
- [x] Add controller and keyboard navigation.
- [x] Define safety and architecture boundaries.
- [ ] Validate the prototype on the RG35XX H.

## Phase 1 — Device intelligence
- [x] Add a read-only device probe (Lua on-device; Python reference probe for host tests).
- [x] Detect architecture, model hints, firmware metadata and TF1/TF2 mount candidates.
- [x] Show unknown values honestly; refine confidence scoring after physical-device evidence.
- [x] Read TF1/TF2 total and available space with read-only statvfs when supported.
- [x] Reject invalid statvfs block sizes and impossible free/available block counters; retain the documented `f_bsize` fallback when `f_frsize` is zero.
- [x] Report filesystem read-only state when available.
- [ ] Add a diagnostics report export.

## Phase 2 — Desktop setup
- [x] Select a detected TF1/TF2 target only when the mount, free space and writable state are positively known; selection is read-only and session-only.
- [x] Add a testable required-vs-available space preflight; keep it blocked while the desktop payload size is unknown.
- [ ] Stage payloads without changing the active system.
- [ ] Verify checksums and required files.
- [ ] Add rollback and interrupted-install recovery.
- [ ] Enable installation only after device-side tests.

## Phase 3 — Session manager
- [ ] Discover installed desktop sessions.
- [ ] Validate launch commands before displaying them.
- [ ] Start/stop sessions with clear status and logs.

## Phase 4 — Release engineering
- [x] Implement a minimal, reproducible .muxapp builder.
- [x] Validate archive layout, executable permissions and AArch64 runtime dependencies.
- [x] Add CI checks and per-run installable package artifacts.
- [ ] Test on real hardware before publishing a stable release.

## Release rule

A feature is not complete because its screen exists. It is complete when the underlying operation is implemented, validated, safely fails, and has been tested on the target device.

## Evening CI evidence — 2026-11-28

- Verified [workflow run #46165285877](https://github.com/SilverCrow2323/comet-desk/actions/runs/46165285877) on commit `d10f5a3`.
- Passed: Python source/package tooling validation, Lua 5.1 parsing and installable RG35XX H `.muxapp` artifact build.
- Not covered: booting the package on an RG35XX H, Debian guest/session startup, controller interaction, APT operations or Uplink networking. Keep those as explicit device/guest release gates.

## Evening hardening — 2026-11-28

- The diagnostic export suite rejects a symlinked destination file even when overwrite is requested. Python, Lua and `.muxapp` jobs all passed. RG35XX H boot, Debian guest/session, controller and Uplink behavior remain unverified on hardware.
- Workflow evidence: [#46181655174](https://github.com/SilverCrow2323/comet-desk/actions/runs/46181655174).


## Setup target preflight — 2026-11-29

- Added a controller-operable TF1/TF2 target selection screen backed by a pure Lua preflight module.
- Absent mounts, read-only filesystems, unknown write state and unknown space fail closed. No payload is staged and no installation action is exposed.
- Lua regression tests cover target selection and capacity decisions. Physical RG35XX H validation remains outstanding.
- Details: [Desktop setup target preflight](SETUP_TARGET_PREFLIGHT.md).


## Mount path encoding hardening — 2026-11-29

- Linux `/proc/mounts` octal escapes are decoded as bytes through the host filesystem codec, so UTF-8 names are reconstructed correctly and non-UTF-8 bytes remain lossless through surrogateescape.
- Octal values above `0xff` remain unchanged rather than being converted into unrelated Unicode characters.
- Host regression coverage includes space/backslash escapes, UTF-8 multi-byte names, non-UTF-8 bytes and out-of-range octal sequences. This remains a host test; it does not replace a live muOS mount probe.


## Package path-tree safety — 2026-11-29

- [x] Reject case-folded collisions in parent path components inside `.muxapp` archives.
- [x] Reject file/directory prefix conflicts and non-regular filesystem entries before accepting a package.
- [x] Add regression coverage and document the removable-media compatibility boundary.
- Evidence: [Project checks and device package #46272824350](https://github.com/SilverCrow2323/comet-desk/actions/runs/46272824350) passed Python, Lua and package-build jobs.
- Remaining gates: physical RG35XX H launch, controller mapping, Debian guest/session and Uplink validation.

## Storage-probe parser regression coverage — 2026-11-29

- [x] Add host regressions for Linux mount-field octal decoding, including escaped spaces and backslashes.
- [x] Verify block-device capacity is resolved from the parent mmcblk disk's 512-byte sector count, and malformed sysfs values remain unknown.
- Evidence: [Project checks and device package #46276894724](https://github.com/SilverCrow2323/comet-desk/actions/runs/46276894724) passed Python, Lua and MUX package jobs.
- These are host tests. Live mount topology, controller mapping, session startup and storage behavior still require physical RG35XX H / muOS validation.

## Storage-probe regression and package verification — 2026-11-29

- [x] Validate Python source and package tooling, including mount-field decoding and capacity-probe regressions.
- [x] Parse the LÖVE Lua sources and build the installable RG35XX H .muxapp artifact in CI.
- Evidence: [CI run #46277081075](https://github.com/SilverCrow2323/comet-desk/actions/runs/46277081075) passed all three jobs (Python, Lua and muxapp).
- Next gate: physical RG35XX H boot, storage probing on real mounts, controller/session lifecycle, Debian guest and Uplink integration. The CI artifact is not a hardware qualification.


## Statvfs arithmetic acceptance — 2026-11-29

- [x] Add host regressions for impossible `f_blocks` / `f_bfree` / `f_bavail` relationships; an invalid mount is omitted rather than reported with invented capacity.
- [x] Pin the documented `f_bsize` fallback when `f_frsize` is zero, including exact byte arithmetic.
- [x] Assert that an invalid filesystem measurement prevents the later block-device probe from being presented as a complete storage row.
- [ ] Verify the updated Python, Lua and `.muxapp` CI jobs on this PR head.
- Physical RG35XX H/muOS storage probing remains outstanding; host fixtures do not certify live TF1/TF2 mount behavior.
