# Desktop setup target preflight

The Setup page now exposes the two detected muOS storage candidates: TF1 at
`/mnt/mmc` and TF2 at `/mnt/sdcard`. It reads the live probe
snapshot and never creates a folder, changes a mount, writes a file or starts
an installer.

## Selection rules

A target is selectable only when all of the following are true:

- the mount is reported as `MOUNTED` by the read-only device probe;
- `statvfs` reports free space;
- the filesystem is positively reported as writable.

A missing mount, unknown free space, read-only mount or unknown write state is
shown as blocked. Unknown is not treated as writable.

## Capacity preflight

`love/desktop_setup.lua` exposes `preflight(candidate, required_bytes)`.
It returns `SPACE OK` only when a positive payload size is supplied and the
available bytes meet or exceed it. The current repository has no verified
desktop payload manifest, so the UI deliberately displays
`PAYLOAD SIZE UNKNOWN` and does not offer staging or installation.

## Controls

Use the D-pad or arrow keys to switch between TF1 and TF2, A/Enter to select
an eligible target, and B/Escape to return. Selection is session-only and does
not persist a destination.

## Verification boundary

`tests/test_desktop_setup.lua` covers mount discovery, read-only and
unknown write states, target selection, missing payload size, insufficient
space and sufficient space. CI parses the LÖVE sources and runs the pure Lua
regressions. No RG35XX H device test is claimed.
