# Changelog

## 0.2.1 — 5 December 2026

- Gold and silver now have trade values; MK1212 left both at 0, shown in game as 1. Gold is twice silver.
- New trade good: Wool, produced by sheep farms (tiers 2 to 4).
- New trade good: Horses, produced by horse ranches (tiers 2 to 4).
- The final tier of MK1212's 10 Carpet Makers now requires Wool.

## 0.2.0 — 4 December 2026

First data release: trade goods.

- Gold is now a trade good. Gold mines produce 20 to 80 units by tier, valued at 28 per unit (silver is 14).
- The final tier of 15 great Christian churches, cathedrals and monasteries now requires Beeswax.
- The launcher applies database changes in the same fail-closed way as script fixes: MK1212's building table is rewritten in the cache only if it still matches the expected layout, and new rows ship in separate `sotr_*` table files.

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
