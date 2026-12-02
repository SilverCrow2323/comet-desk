# MUX App Archive Resource Policy

The Comet Desk package validator now limits three independent dimensions before reading archive payloads:

- entry count;
- total and per-entry uncompressed byte budgets;
- per-entry compression ratio (maximum 1000:1).

The ratio guard complements, rather than replaces, the absolute expanded-size limits. A package that is small on disk but expands disproportionately is rejected during metadata inspection, before runtime ELF payloads are read.

The host regression lowers the ratio threshold and uses a highly repetitive fixture to prove rejection. The normal RG35XX H package build remains a separate CI gate; neither gate proves installation or runtime behavior on a physical muOS device.
