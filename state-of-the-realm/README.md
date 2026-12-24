# State of the Realm

A campaign-mechanics submod for Medieval Kingdoms 1212 on Total War: ATTILA.

State of the Realm works on the campaign map rather than the battle map: economy, trade and, later, politics. Its aim is to keep the mid and late campaign interesting once the player starts steamrolling, by adding pressure that grows with the size of the empire. The full plan, version by version, is in [ROADMAP.md](ROADMAP.md).

It is built and tested on the Feral macOS port of ATTILA, but nothing in it is macOS-specific except where noted. Windows modders are welcome to adopt, adapt or ship any part of it.

## Status

**v1.0.18 — trade goods, building variety, great works, the goods model, slaves, population-driven growth, merchants, province estates, faction rankings, trade and prosperity, and decrees.** Builds on v0.1.

| Change | Effect in game |
| --- | --- |
| Gold is a trade good | A new Gold good: gold mines produce 20, 40, 60 and 80 units at tiers 1 to 4, valued at 28 per unit, twice silver's 14. MK1212's region gold, whose value is stuck at 1, is renamed Gold Dust. |
| Wool (new) | Every sheep farm (all 12 MK1212 kingdom farms, plus nomad and migrant herders) produces 20, 40 and 60 wool at tiers 2 to 4. |
| Horses (new) | A new stud-farm branch on every MK1212 kingdom farm: Horse Pasture, Stud Farm, Royal Stud. Produces 20, 40 and 60 horses and upgrades the horses of cavalry raised in the province. Gives half a sheep farm's food and a wheat field's wealth. |
| Silver Mining (new tree) | Copied from the gold mine, with the same technology requirements. Produces silver, and can only be built in settlements of copper, gold, iron and stone regions. |
| The mint | MK1212's "Silver" tree is renamed the Mint (Moneyer's Workshop, Mint, Assay House, Royal Mint) and moves to the Civic category. It keeps its commerce effects but no longer produces silver. Tier 3 needs silver and tier 4 needs gold. |
| Cotton, Flax, Incense (new) | A Wheat Field (tier II) can be turned over to a cash crop at tiers III and IV, producing 40 and 60. They keep only a little of a wheat field's food (flax 30%, cotton 15%, incense 10%) and earn half as much again in farm wealth. Cotton: North African, Arab, Crusader, Eastern, Moorish and Iberian farms. Flax: Western, Central European, Slavic, Italian, Arab and Iberian farms. Incense: Arab and African farms. |
| Paper (new) | A Paper Maker, Paper Mill and Great Paper Mill branch on the Western, Central European, Iberian, Italian, Arab, Eastern and Moorish workshop chains produces 20, 40 and 60. The Great Paper Mill needs Flax. |
| Local and Export variants (v0.3) | 12 resource chains and the workshop chains of 11 cultures get two more branches off their first tier. Local halves the goods for wealth that keeps the same total; Export halves the wealth for goods worth about 15% more, in whole tens, if they reach a buyer. Same requirements and technologies as the original. |
| Great works (v0.3) | Eight great works, each a tier V on a finished tier IV: Great Cathedral (or Church, Mosque, Synagogue, Fire Temple), Great University, Royal Arsenal, Royal Exchequer, Fondaco or Grand Bazaar, Royal Palace, Great Hospital and Royal Theatre. Each needs a good nothing below it needs and has a modest faction-wide effect. One great work built per faction in all, enforced by a campaign script; captured ones keep working for their new owner. |
| Timber for ports | Tier III and IV trading and military ports need Timber. |
| Beeswax for great Christian buildings | The final tier of 15 great Christian churches, cathedrals and monasteries needs Beeswax. Other faiths get a matching requirement when incense arrives. |
| More final-tier requirements | Weavers need Cotton. Universities, Great Madrasahs and their equivalents need Paper. Grand Mosques, Large Khanqahs and Grand Temples need Incense. Military Ports and Carpenters' Guilds need Timber, Blast Furnaces need Iron, and Large Mosaic Workshops need Glass. |
| Wool for carpet makers | The final tier of MK1212's 10 Carpet Makers needs Wool. |
| Horses for the royal barracks | The final tier of all 14 MK1212 Military Recruitment chains needs Horses. Armouries, engineers and mercenaries are unaffected. |
| Military orders | The Military Order Castle (and its Teutonic version) needs Horses. The Priory, Fort and Castle raise a garrison of order troops: 2, 3 and 4 units. Teutonic forts raise 1, 2 and 3 Ritterbruder. |

Every new building needs the same technologies as the building it was copied from. Wool and Horses have their own placeholder icons, drawn for State of the Realm. The AI has no build preferences for the new branches (stud farms, silver mines, cotton, flax, incense and paper) yet, so it may rarely build them and will rely more on trade.

Requirements are checked faction-wide by the game: producing the good anywhere in your empire, or importing it, satisfies them. The AI follows the same rule.

v0.2 changes the database. Start a new campaign to see it: some data, such as which buildings a settlement can build and the value of goods, is fixed when a campaign begins. Saves made with v0.1 still load.

**v0.1.0 — upstream bug fixes.** Fixes to MK1212's existing campaign scripts, found while investigating the mod. v0.1 on its own adds no new mechanics and no save-game changes.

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

**macOS (Feral port).** State of the Realm is applied by the launcher at install time, as a set of patches on top of MK1212's scripts. It needs the launcher fork documented in this repository's [main README](../README.md). Put `state_of_the_realm.py` and the `state_of_the_realm_files` folder beside `mk1212_mac_tool.py`, then rebuild:

```bash
python3 src/mk1212_mac_tool.py install
python3 src/mk1212_mac_tool.py launch
```

The original Workshop packs are never modified. Every patch checks that MK1212's file still looks as expected and refuses to apply otherwise, so a future MK1212 update can't be half-patched.

**Windows.** The `patches/` folder holds a plain diff per file against MK1212's scripts pack as of the 4 November 2026 Workshop update. Apply them to the extracted Lua and repack with your usual tool, or lift the individual changes into MK1212 itself. The v0.2 database changes are listed in full in `state_of_the_realm.py` (`ADDITIONS` and `GREAT_CHRISTIAN_BUILDINGS`) and can be made in RPFM: new rows go in new table files, and the Beeswax requirement is the resource column of `building_levels`.

## Credits

Medieval Kingdoms 1212 is the work of the MK1212 team. The macOS launcher is by ausxen. State of the Realm is by Robonios.

Bug reports and ideas are welcome as GitHub issues.
