# Storage probe regression contract

The host-side Python reference probe reads `/proc/mounts` and Linux block metadata without invoking a shell or changing mounts.

The regression suite in `tests/test_storage_probe_edges.py` protects four contracts:

1. Kernel octal escapes in mount source/path fields are decoded before paths are compared or displayed.
2. A partition such as `/dev/mmcblk0p1` resolves to the parent disk's sysfs `size` entry (`mmcblk0`).
3. Linux block-device `size` is expressed in 512-byte sectors and is converted to bytes exactly once.
4. Non-MMC sources are not guessed to be MMC devices and do not trigger sysfs lookups.

These are host regression tests, not evidence from an RG35XX H. The LuaJIT on-device probe, actual muOS mount naming, controller UX, and device-side capacity values still require physical-device validation.

Run with:

```sh
python3 -m pytest -q tests/test_device_probe.py tests/test_storage_probe_edges.py
```
