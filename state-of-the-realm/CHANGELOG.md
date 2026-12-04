# Changelog

## 0.1.0 — 4 December 2026

First release: fixes to MK1212's existing campaign scripts.

- Fixed governors becoming permanently immortal after region transfers, and released characters already stuck immortal in existing saves.
- Fixed rebellion population loss, which called an undefined `toupper`.
- Fixed army replenishment manpower being overwritten per unit rather than summed per class.
- Repointed 11 buffer-state spear mappings that named units which do not exist, restoring buffer-state release in 24 regions.
- Fixed the buffer-state release timer transferring whichever region is selected when it fires.
- Fixed the crusade defence-force purge skipping entries.
- Moved the HRE debug log off a hard-coded Windows path and turned it off by default.
- macOS: stopped the change-capital feature writing and running Windows executables.

Tested against the MK1212 scripts pack from the 4 November 2026 Workshop update.
