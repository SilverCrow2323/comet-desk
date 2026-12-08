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
- [x] Report filesystem read-only state when available.
- [ ] Add a diagnostics report export.

## Phase 2 — Desktop setup
- [ ] Select and validate a target storage location.
- [ ] Calculate required and available space.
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
- [ ] Test installation and operation on real RG35XX H hardware before publishing a stable release.

## Release evidence
- PR #7 head `829915f9df7dc38ac576e7d30efc045bce03f412` passed Lua validation, Python tests and MUXAPP packaging in [workflow run #929](https://github.com/SilverCrow2323/comet-desk/actions/runs/47624262439).
- The run produced a CI artifact; it is not a published GitHub release.
- Physical installation, controller/display validation, storage-path verification and recovery testing remain open.

## Release rule

A feature is not complete because its screen exists. It is complete when the underlying operation is implemented, validated, safely fails, and has been tested on the target device.
