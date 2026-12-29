# State of the Realm

A campaign submod for Medieval Kingdoms 1212 AD (MK1212), the Total War: ATTILA mod.

Total War campaigns go slack once you start winning. By the middle of a campaign your armies are unbeatable, your treasury is full, and you repeat the same build queue in one province after another. State of the Realm gives a growing empire more to manage: goods your people want, provinces that differ from each other, nobles who expect something in return, and neighbours who trade as well as fight.

It changes the campaign map only. Battles, unit rosters, models, and the map itself stay as the MK1212 team made them.

## Status

**Version 1.0.46**, 28 December 2026. In testing.

- It has been played on one Mac, by its author. The latest campaign is at turn 36.
- It has not been run on Windows or in multiplayer.
- A version that other people can install is being tested. See [Installing](#installing).

[CHANGELOG.md](CHANGELOG.md) lists every version. [ROADMAP.md](ROADMAP.md) holds the design, what is planned, and what has been left out.

## What it adds

### Trade and prosperity

- **27 new trade goods** beside MK1212's own, from wool, hides, and paper to ivory, amber, and pearls. Workshops need inputs: cloth needs wool or cotton, leather needs hides.
- **Demand by class.** Peasants, burghers, and nobles each want their own goods. A Market panel shows what your realm makes, needs, buys, and sells, and what each good is worth.
- **Prosperity.** Each province has one of six levels, from Destitute to Opulent. Buildings and trade raise it, while high taxes and sackings lower it.
- **Customs.** Five settings weigh income from trade against public order.
- **Merchants**, a new role for one of the game's agents. Every playable realm starts with one. They work 35 trade nodes, at the edges of the map and inland, that bring in goods such as West African ivory, Cornish tin, and Baltic amber.
- **Slaves** as a sixth population class, which shrinks unless you maintain it.

### Provinces

- **Estates.** Farms, mines, and monasteries move out of the town and into the province, in ten slots, the last three of which open as the town grows. Enemy raids damage them.
- **Twelve kinds of guild**, with a limit on how many of one kind a realm can hold.
- **Great works.** A cathedral, a university, an arsenal, and others. Each realm can build one.
- **Eight commandments** for each realm, chosen by its people and its faith. 32 are new.

### Government

- **More than 100 decrees**, in sets for kingdoms, republics, military orders, slave dynasties, sultanates, the steppe, the empires of the Romans, and the princes of the Rus'.
- **Elections** in 11 realms, among them Venice, Genoa, Novgorod, the Teutonic Order, and the Mamluks.
- **The steppe succession.** When a khan dies, the men of his line contest the throne with bribes and murder.
- **Rarer, larger civil wars.** Nobles break away once a third of them are disloyal, rather than one at a time.
- **15 free companies**, from the Brabançons to the Stradioti, hired as whole armies in their own lands and years.
- **Loans** from your Banking House and your Jewish communities.
- **Rankings** that chart every realm's land, people, trade, armies, and prestige over time.

### Faith

- **Three patron saints** for each of 43 Christian realms, the four Sunni schools of law, and branches for the other faiths.
- **Monastic and Sufi orders** for the religious estates.
- **Local traditions** that grow and fade with the people of a province. The holy cities keep theirs.

### Hordes

- **Wagons.** Hordes live from a store of goods, filled by their herds, by raiding, and by tribute from their subjects.

### Computer realms

- They declare war close to home, so Croatia no longer strikes into the Donbas.
- They use merchants, estates, decrees, loans, and free companies too.

## Fixes to MK1212's own scripts

State of the Realm began as a set of bug fixes. These are still applied:

| What players saw | Cause | Patch |
| --- | --- | --- |
| Rebellions never reduce population | The rebellion handler calls a function that doesn't exist | [mechanics_population.diff](patches/mechanics_population.diff) |
| Armies with several units of one class replenish too easily | The manpower needed is overwritten for each unit, where it should be added up | [mechanics_population.diff](patches/mechanics_population.diff) |
| Releasing a buffer state can hand over the wrong region | The region is read after a delay, by which time another may be selected | [mechanics_buffer_states.diff](patches/mechanics_buffer_states.diff) |
| Some crusade defence armies are never removed | Entries are deleted while the list is counted forwards | [mechanics_pope_crusades.diff](patches/mechanics_pope_crusades.diff) |
| On macOS, Windows program files are written into the game folder | The change-capital helper is for Windows only | [mk1212_change_capital.diff](patches/mk1212_change_capital.diff) |

Three more are no longer needed, because the MK1212 update of 16 December 2026 fixes them: rulers who never die of old age, buffer states whose spear units don't exist, and a debug log that grows without limit.

## Before you start a campaign

- **Start a new campaign.** Some changes, such as starting merchants and what a town can build, are fixed when a campaign begins.
- **Keep it installed.** A campaign started with State of the Realm doesn't load without it.
- **Take care with other submods.** It changes MK1212's starting file, building tables, and main campaign script, so it conflicts with any submod that changes the same ones.

## Installing

**This is being tested, and hasn't been played yet.** `build_pack.py` turns State of the Realm into an ordinary mod pack, `state_of_the_realm.pack`. It makes the pack on your own machine, from the MK1212 files you subscribe to. It never alters them, and it stops if one of them isn't what it expects.

You need Python 3.9 or newer, and MK1212 from the Steam Workshop. To build the pack and put it in the game's data folder, run this in the `state-of-the-realm` folder:

```bash
python3 build_pack.py
```

To take the pack out again, add `--remove`. Build it again whenever MK1212 or State of the Realm updates.

**On macOS**, ATTILA doesn't run scripts from mod packs, so you also need [ausxen's MK1212 macOS Launcher](https://github.com/ausxen/MK1212_macOS), version 0.8.4 or newer. It finds the pack by itself. Tick `state_of_the_realm.pack` in its list of submods, keep it at the top, and launch.

**On Windows**, nothing has been tested. If you mod on Windows and want to help, open an issue.

### For developers

| Path | What it is |
| --- | --- |
| `state_of_the_realm.py` | The whole submod: database changes, scripts, texts, and interface layouts |
| `state_of_the_realm_files/` | Icons for the new goods |
| `build_pack.py` | Builds the mod pack |
| `launcher-hook.diff` | How the author's own set-up ran it until now: changes to ausxen's launcher, against its commit `c897ffe` |
| `patches/` | The script changes as plain diffs, for reading or for use in MK1212 itself |

The MK1212 team is welcome to take any part of this into the mod.

## Credits

Medieval Kingdoms 1212 AD is the work of the MK1212 team, and State of the Realm depends on it entirely. The macOS launcher is by ausxen.

State of the Realm is designed and tested by Robonios. The code is written with Claude, Anthropic's AI model.

This is an independent project. It is not affiliated with or endorsed by the MK1212 team, Creative Assembly, SEGA, or Feral Interactive.

Bug reports and ideas are welcome as GitHub issues.
