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
- [x] Add a bounded, user-triggered diagnostics report export to the LÖVE app save directory.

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
- [x] Bound each pinned runtime download and reject invalid Content-Length, oversized and truncated responses before writing package files.
- [x] Add CI checks and per-run installable package artifacts.
- [ ] Test on real hardware before publishing a stable release.

## Release rule

A feature is not complete because its screen exists. It is complete when the underlying operation is implemented, validated, safely fails, and has been tested on the target device.


## 2026-11-30 — package archive validation

- [x] Bound the number of entries accepted by the `.muxapp` validator.
- [x] Reject raw path ambiguity, control/reserved characters and case-folded collisions before accepting a package.
- [x] Add regression fixtures for case-colliding and repeated-separator paths.
- [ ] Build and install the package on a physical RG35XX H running muOS Andromeda; host archive checks are not device validation.


## 2026-11-30 — reproducible runtime source pin

- [x] Replace the missing Dolphin Rt:Core source commit in the LÖVE 11.5 runtime URL with the verified repository commit `e71832495b2bb4b4eac3172af12905a898408be7`.
- [x] Confirm the referenced `liblove-11.5.so` Git blob SHA-1 matches the builder's pinned `f28fbe1f41b32708a4d80ed58a92f12cdfd8f0da`.
- [ ] Re-run the complete `.muxapp` builder in CI and then install/test on the RG35XX H; the source pin check is not a hardware test.


## 2026-11-30 — bounded `.muxapp` expansion

- [x] Reject archives whose declared total uncompressed size exceeds 256 MiB.
- [x] Reject individual archive entries larger than 128 MiB before reading runtime payloads.
- [x] Add regression tests with lowered test-only limits to exercise both rejection paths without large fixtures.
- [ ] Rebuild and install on an RG35XX H with muOS Andromeda; host ZIP validation is not physical-device proof.


## 2026-12-01 — diagnostics export and unknown-state parity

- [x] Add a user-triggered plain-text report export under the LÖVE application save directory; do not write to arbitrary paths.
- [x] Include device, firmware and TF1/TF2 capacity data while omitting raw mount source paths and credentials.
- [x] Sanitize line/control characters in report values and preserve unavailable read-only state as unknown.
- [x] Add a Lua 5.1 host test for report contents, sanitization and write failure handling.
- [ ] Verify report retrieval and UI input on the RG35XX H running muOS Andromeda.

## 2026-12-01 — archive entry-type and path-tree safety

- [x] Reject encrypted `.muxapp` entries and ZIP special-file types; only regular files and directory entries are accepted.
- [x] Reject file/directory prefix collisions (a file cannot also be used as a parent of another archive entry).
- [x] Add host regressions for FIFO metadata and a file colliding with the `love/` directory tree.
- [ ] Keep actual RG35XX H install, controller and muOS runtime checks as separate physical-device gates.


## 2026-12-01 — Unicode archive-path normalization

- [x] Reject non-NFC archive path spellings to avoid visually equivalent but byte-distinct package entries.
- [x] Reject Unicode format and surrogate control categories, including bidirectional formatting controls.
- [x] Add host regressions for decomposed Unicode and a bidi-control path.
- [ ] Keep RG35XX H installation and controller/UI parity as separate physical-device gates.


## 2026-12-01 — bounded diagnostics payload

- [x] Cap each exported diagnostic field at 256 UTF-8 bytes without cutting a multibyte character.
- [x] Add a regression for a 10,000-character probe value and an 8 KiB report-size ceiling.
- [x] Keep exports app-local, user-triggered and free of raw probe source paths.
- [ ] Verify the generated report on an RG35XX H running muOS Andromeda; host Lua tests do not prove device mount detection.

## 2026-12-01 — diagnostics numeric integrity

- [x] Render NaN and positive/negative infinity from storage probes as Unknown instead of emitting misleading numeric counters.
- [x] Add Lua 5.1 host regressions for all three non-finite cases.
- [ ] Keep real statvfs behavior, muOS integration and RG35XX H display validation as separate device gates.


## 2026-12-02 — archive entry ceiling regression

- [x] Add an isolated regression proving the `.muxapp` validator rejects packages over the configured entry-count budget before inspecting their contents.
- [x] Keep the test budget monkeypatched to seven entries so the test is deterministic and does not create oversized fixtures.
- [ ] Rebuild and install on RG35XX H with muOS Andromeda; host archive validation is not device evidence.


## 2026-12-02 — exact package member spelling

- [x] Keep a case-folded lookup for collision detection but require exact Linux package paths for mandatory launcher, LÖVE files and AArch64 runtime libraries.
- [x] Avoid an uncaught ZIP lookup error when a required runtime member differs only by case.
- [x] Add regressions for mis-cased required source and runtime members.
- [ ] Keep the physical muOS install, controller mapping and frontend integration checks as separate RG35XX H acceptance gates.


## 2026-12-02 — Comet Desk archive input boundary

- [x] Inspect archive inputs with lstat and reject symlinks and special files before opening ZIP data.
- [x] Bound the compressed package file itself to 320 MiB in addition to existing entry-count and expanded-size budgets.
- [x] Add host regressions for oversized archive files and symlinked archive inputs.
- [ ] Keep successful host validation separate from installation and launcher checks on RG35XX H/muOS hardware.


## 2026-12-02 — portable archive extraction contract

- [x] Bound each archive member path to 240 UTF-8 bytes and 32 components before accepting the package tree.
- [x] Restrict ZIP members to stored/deflate compression methods supported by the target packaging contract; reject BZIP2/LZMA rather than deferring failure to the device extractor.
- [x] Add host regressions for overlong/deep paths and unsupported compression methods.
- [ ] Rebuild and install on RG35XX H with muOS Andromeda; CI archive validation does not prove target extractor behavior.


## 2026-12-02 — Comet Desk source-tree symlink preflight

- [x] Inspect each required project input with lstat before copying it into the package staging tree.
- [x] Reject symlinked source files and symlinked parent directories so the builder cannot silently package bytes outside the checked-out project tree.
- [x] Add host regressions for both a linked required file and a linked required parent directory.
- [ ] Rebuild and install on RG35XX H/muOS; host source-tree validation is not device qualification.
