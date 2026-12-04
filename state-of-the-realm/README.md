# State of the Realm

A campaign-mechanics submod for Medieval Kingdoms 1212 on Total War: ATTILA.

State of the Realm works on the campaign map rather than the battle map: economy, trade and, later, politics. Its aim is to keep the mid and late campaign interesting once the player starts steamrolling, by adding pressure that grows with the size of the empire. The full plan, version by version, is in [ROADMAP.md](ROADMAP.md).

It is built and tested on the Feral macOS port of ATTILA, but nothing in it is macOS-specific except where noted. Windows modders are welcome to adopt, adapt or ship any part of it.

## Status

**v0.1.0 — upstream bug fixes.** Fixes to MK1212's existing campaign scripts, found while investigating the mod. No new mechanics yet, and no save-game changes: you can add or remove it mid-campaign.

| Fix | What players saw | Patch |
| --- | --- | --- |
| Governor immortality leak | Leaders who once governed a transferred region never die of old age (for example a 167-year-old sultan) | [mk1212_common.diff](patches/mk1212_common.diff) |
| Undefined `toupper` in the rebellion handler | Rebellions never reduce population, and the error can stop later rebellion listeners | [mechanics_population.diff](patches/mechanics_population.diff) |
| Replenishment manpower overwritten, not summed | Armies with several units of one class pass the manpower check too easily | [mechanics_population.diff](patches/mechanics_population.diff) |
| 11 buffer-state spear units that do not exist | 24 regions cannot be released as buffer states: the vassal army never spawns | [mechanics_lists.diff](patches/mechanics_lists.diff) |
| Buffer-state timer reads the selected region late | Clicking another settlement within the release delay can transfer the wrong region | [mechanics_buffer_states.diff](patches/mechanics_buffer_states.diff) |
| Crusade purge removes entries while counting forwards | Some crusade defence armies are never cleaned up | [mechanics_pope_crusades.diff](patches/mechanics_pope_crusades.diff) |
| Debug log written to a hard-coded Windows path | A file that grows without limit in the game folder (154 MB observed on macOS) | [mechanics_hre.diff](patches/mechanics_hre.diff) |
| Change-capital Windows helper (macOS only) | On macOS, writes Windows executables into the game folder and tries to run them | [mk1212_change_capital.diff](patches/mk1212_change_capital.diff) |

### Notes on the fixes

- **Immortality.** The cleanup called `cm:get_character_by_cqi`, which ATTILA's campaign manager does not have, so immortality was never switched off. The fix uses the accessor MK1212 uses elsewhere, saves pending clears with the game, drains them every faction turn, and runs a one-off sweep that releases characters already stuck in existing saves. The Papal States and crusade defence armies, which are immortal by design, are left alone.
- **Spear units.** The replacements are existing units from each faction's own roster (Khwarazmian *piyadegan*, Danish *bondir* spears, Swiss spearmen, Trier *burgerwehr* spearmen). Sweden borrows the Norwegian *bondir* spears until a Swedish roster exists. The MK1212 team may prefer different units.
- **Debug log.** Logging is off unless the global `SOTR_DEBUG_LOG` is set, and then writes to `mk1212_debug_log.txt` in the game folder.

## Installing

**macOS (Feral port).** State of the Realm is applied by the launcher at install time, as a set of patches on top of MK1212's scripts. It needs the launcher fork documented in this repository's [main README](../README.md). Put `state_of_the_realm.py` beside `mk1212_mac_tool.py` and apply the two-line hook from [launcher-hook.diff](launcher-hook.diff), then rebuild:

```bash
python3 src/mk1212_mac_tool.py install
python3 src/mk1212_mac_tool.py launch
```

The original Workshop packs are never modified. Every patch checks that MK1212's file still looks as expected and refuses to apply otherwise, so a future MK1212 update can't be half-patched.

**Windows.** The `patches/` folder holds a plain diff per file against MK1212's scripts pack as of the 4 November 2026 Workshop update. Apply them to the extracted Lua and repack with your usual tool, or lift the individual changes into MK1212 itself.

## Credits

Medieval Kingdoms 1212 is the work of the MK1212 team. The macOS launcher is by ausxen. State of the Realm is by Robonios.

Bug reports and ideas are welcome as GitHub issues.
