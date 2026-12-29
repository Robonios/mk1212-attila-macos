# MK1212 Campaign Submod — Roadmap

Dec 5, 2026 · @Robert

## Scope

This submod changes campaign mechanics only: economy, trade, and to a lesser extent politics. It does not touch the battle map, unit rosters, art, or the shape of the campaign map.

That boundary is deliberate. MK1212 already has strong contributors on battle, aesthetics and map expansion, and the campaign map itself — settlements, regions, geography — is finished work. The gap is in what the player *does* on that map once the opening phase is over.

It also matches what the macOS toolchain allows. New art assets are closed, so the submod ships with placeholder art that reuses existing icons and models; the hope is that community artists on Windows follow up with proper visuals. Script and database work is fully open.

| In scope | Out of scope |
| --- | --- |
| Population mechanics | Unit models, textures, UI art |
| Trade goods and their effects | Campaign map geometry, new settlements |
| Province-level economy | Battle mechanics and AI |
| Recruitment gating | Unit rosters and balance |
| Political mechanics (later) | Faction visual identity |

## The design problem

Total War campaigns lose tension once the player starts steamrolling. By the mid game the army is unbeatable, the treasury is deep, and campaign management collapses into repeating the same build queue across more and more provinces. The battles stay good; the map stops asking anything of the player.

The root cause is that almost every campaign system is a one-way ratchet. Territory, income, buildings and population only go up, and nothing scales against them. A larger empire is strictly easier to run than a small one, which is the opposite of how empires actually work.

The fix this submod pursues is **pressure that grows with the empire**. Every mechanic below is judged against one test: does it make a large empire harder to manage than a small one?

Three properties follow from that test, and they shape every design decision in this document:

1. **Stocks that decay.** A resource you must keep replenishing creates ongoing decisions. A resource that only accumulates creates one decision, once.
2. **Costs that scale with size.** Demand proportional to settlement count means conquest brings a bill as well as income.
3. **Trade-offs with no dominant answer.** A slider with a correct setting is not a decision. A slider whose best setting changes with circumstances is.

Every version below is meant to satisfy at least one of these properties. That is what holds an otherwise wide set of ideas together as one submod.

## Design principles

Five rules, each learned from what the investigation found the engine will and will not do.

1. **Engine trade makes money; the submod's goods model decides effects.** Script cannot read how much of any good moves between factions. So every goods mechanic that depends on quantity (consumption, global effects, merchant allocation, off-map imports) runs in one script-side model. The engine's trade stays the income layer.
2. **Engine-native first.** Where the engine already does something, use it: resource requirements on buildings, faction-wide effect scopes, area triggers, stance events. The AI then respects the mechanic for free. Script is for what the engine cannot express.
3. **Copy MK1212's own structures.** New state mirrors the population tables and the raiding tracker: region-keyed tables, saved and loaded, ticked on turn events. Matching their shape is what survives upstream rewrites, which have broken three of the fork's anchors so far.
4. **One panel framework, built once.** The export slider, class taxes, estates, guilds and governance all need a custom panel that writes to script state. That framework is built once, on the HRE panel pattern, declared rather than discovered at runtime.
5. **Placeholder art.** No new models, icons or UI art. Icons are free-form paths, so every new resource and building points at an existing file until a community artist replaces it.

## Roadmap at a glance

| Version | What it covers | State |
| --- | --- | --- |
| v0.1 | Fixes to MK1212's scripts | Built |
| v0.2 | Trade goods | Built |
| v0.3 | Building variety and great works | Built |
| v0.4 | The goods model | Built, then redesigned on 18 December 2026 |
| v0.5 | Slavery as a population class | Built |
| v0.6 | Population and town wealth | Built; town wealth became prosperity. Settlement tiers 5 and 6 are paused |
| v0.7 | Merchants and off-map trade | Built, except merchant families |
| v0.8 | The province layer | Built, except the export slider |
| v0.9 | Class taxation and revolts | On hold |
| v1.0 | Governance | Built, except council parties and members' decrees within the Holy Roman Empire |
| v1.1 | Religion and local traditions | Built, except paid missions and rogue preachers |
| v1.2 | AI behaviour and regional events | AI expansion built; the rest left to the MK1212 team |
| v1.3 | Religious flavour | Built |

The order runs from most certain to least. Data-only releases come first because they are low risk and the AI follows them without any script. The goods model precedes slavery and merchants, which depend on it. The panel framework is built once at v0.8 and reused by every version after it. Three later releases follow v1.0: religion and local traditions (v1.1), AI behaviour and regional events (v1.2), then religious flavour: patron saints, orders and schools (v1.3). This is a working draft: versions will be reordered and split as discussion continues.

**Where it stands (26 December 2026).** v1.0 to v1.3 are built, but for these. Agreed on 26 December:

1. v1.1: traditions that grow and fade, and the holy cities (built in 1.0.31); funded missions are paused; heretics have a priest on conversion (1.0.29)
2. v1.2: the AI expands close to home (built in 1.0.30). More active personalities for Sweden, Ireland and Scotland, and unification events, are left to the MK1212 team
3. New goods, inland trade nodes and province commandments by culture and faith (built in 1.0.31).
4. Prestige in the rankings, and pictures for the workshops that had none (built in 1.0.30)
5. Left for now: a lock on upgrades after a sack, supply from overseas provinces, a penalty for cut-off provinces, rogue preachers
6. To come back to with a campaign inside the Holy Roman Empire: members' decrees that weaken the Emperor
7. On hold: council parties, merchant families, class taxes and revolts, the export slider, settlement tiers 5 and 6, more historical events, coalitions, overextension

## Release status

v0.1, v0.2 and the first v0.3 releases have shipped. Every release is in the [GitHub repository](https://github.com/Robonios/mk1212-attila-macos/tree/main/state-of-the-realm), with a changelog.

| Version | Date | State | What it holds |
| --- | --- | --- | --- |
| 1.0.46 | 28 Dec 2026 | In testing | Trade income after a load (seen to work in play, 28 December) |
| 1.0.45 | 28 Dec 2026 | Superseded | The Townships of Abraham in the religious slot |
| 1.0.44 | 27 Dec 2026 | Superseded | Elections no longer crash; food and wealth from the provinces count after a load |
| 1.0.43 | 27 Dec 2026 | Superseded | Saves with decrees load again |
| 1.0.42 | 27 Dec 2026 | Superseded | Cattle make up to 40 hides; includes 1.0.41 |
| 1.0.41 | 26 Dec 2026 | Superseded | Requests to recruit a priest or build a church can be met; includes 1.0.40 |
| 1.0.40 | 26 Dec 2026 | Superseded | The crash at the end of a new campaign's first turn fixed; includes 1.0.39 |
| 1.0.39 | 26 Dec 2026 | Superseded | Every trade node gives 30 a turn; includes 1.0.38 |
| 1.0.38 | 26 Dec 2026 | Superseded | Every playable realm starts with a merchant; starting spies and priests later |
| 1.0.37 | 26 Dec 2026 | Superseded | A new campaign's scripts no longer stop on the first turn; includes 1.0.36 |
| 1.0.36 | 26 Dec 2026 | Superseded | A limit to guilds of one kind, and ivory from Ethiopia and West Africa; includes 1.0.35 |
| 1.0.35 | 26 Dec 2026 | Superseded | The first turn put right, the building tree of the estates, one workshop to a good, hordes without a limit, regions given to subjects; includes 1.0.33 |
| 1.0.34 | 26 Dec 2026 | Superseded | Each trade node's good on the campaign map (taken out in 1.0.35); includes 1.0.33 |
| 1.0.33 | 26 Dec 2026 | Superseded | No faith is native to a province; includes 1.0.32 |
| 1.0.32 | 26 Dec 2026 | Superseded | Traditions move at 75%; includes 1.0.31 |
| 1.0.31 | 26 Dec 2026 | Superseded | Traditions that follow the people, holy cities and the Townships of Abraham, thirteen goods and the Craftsmen's Quarter, inland trade nodes, starting agents, eight commandments; includes 1.0.30 |
| 1.0.30 | 26 Dec 2026 | Superseded | The AI expands close to home, prestige in the rankings, and pictures for the workshops that had none; includes 1.0.29 |
| 1.0.29 | 26 Dec 2026 | Superseded | Decrees for each kind of government, gifts to the nobles, the parties of Genoa and Pisa, and tribute for hordes; includes 1.0.28 |
| 1.0.28 | 25 Dec 2026 | Superseded | The hordes' wagons in whole numbers, a use for every good, captives, and towns given to subjects; includes 1.0.27 |
| 1.0.27 | 25 Dec 2026 | Superseded | The hordes' hunters and gatherers, and timber in the wagons; includes 1.0.26 |
| 1.0.26 | 25 Dec 2026 | Superseded | The hordes' horse breeders and herders, their merchants, and what their camps make; includes 1.0.25 |
| 1.0.25 | 24 Dec 2026 | Superseded | The hordes' herds open again; icons in the wagons, loaded from the first turn; includes 1.0.24 |
| 1.0.24 | 24 Dec 2026 | Superseded | An election waits for the game's own windows, and holds no input; a horde's new campaign gets its estates; includes 1.0.23 |
| 1.0.23 | 24 Dec 2026 | Superseded | A horde loses nothing for want of goods; includes 1.0.22 |
| 1.0.22 | 24 Dec 2026 | Superseded | The hordes' wagons: a store of goods filled by herds, raiding and sacking, and used up each turn by the armies; includes 1.0.21 |
| 1.0.21 | 24 Dec 2026 | Superseded | The decrees' control costs cut to a quarter, the lasting ones paid once; their influence cost made to work; includes 1.0.20 |
| 1.0.20 | 24 Dec 2026 | Superseded | Five claimants to a khan's throne at most, the closest of his line; a new khan's grace period (influence, loyalty, control); an elected ruler's influence carried over; includes 1.0.19 |
| 1.0.19 | 24 Dec 2026 | Superseded | The steppe succession reworked: a regent, two turns, every grown man of the khans' line a claimant, the bowstring and the blade, rivals who murder too; larger families and natural sons; includes 1.0.18 |
| 1.0.18 | 24 Dec 2026 | In testing (Venice) | v1.0 Governance, step 4: the steppe succession (a khan's sons all claim his throne and the nobles choose; bribes, murder, and a throne yielded or kept against them); the republics' own laws in place of a kingdom's decrees; includes 1.0.17 |
| 1.0.17 | 24 Dec 2026 | Superseded | From the first play of 1.0.16: MK1212's plain churches, mosques and settlement monasteries gone from every menu; a new campaign's churches each realm's own; the great works of faith and the religious estates weighed again; the hiring army steps aside for a company, and a company recruits no one; copied buildings recruit what their originals do |
| 1.0.16 | 24 Dec 2026 | Played (Sicily, Venice) | Fixes from the first play of 1.0.15: the estates of a long campaign saved whole; income, food and upkeep worked out again after a load; each realm's saints and great works its own; free companies beside the hiring army, dismissed at will, with unit cards; the windows' text and the Doge's portrait |
| 1.0.15 | 23 Dec 2026 | Played (Sicily, Venice) | v1.3 Religious flavour, built early: three saints for each Christian realm one can play, the Sunni schools of law and the other faiths' branches, each with a great work; the orders of the religious estates; the Jewish Quarter's three branches and its network; loans of the crown from the Banking House and the Jewish communities |
| 1.0.14 | 23 Dec 2026 | Superseded (not played) | Free companies hired by an army standing in their lands (own or enemy), from a button beside Mercenaries in the army panel; decrees for the republics and other elective realms beside their Election; includes 0.8.17 to 1.0.13 |
| 1.0.13 | 23 Dec 2026 | Superseded (not played) | v1.0 Governance, step 6: free companies (15 companies of MK1212's mercenary units, hired in their own lands and years; leaving an employer who cannot pay, to be bought by his enemies; a promised sack); includes 0.8.17 to 1.0.12 |
| 1.0.12 | 23 Dec 2026 | Superseded (not played) | No sede vacante: the acting Doge shown in the Election panel; the Case fatte per soldo pay 2,000 florins a region (at least 10,000); bought offices: +4% corruption for each of their elections, -1% for each of the other houses', 0 to 30%; includes 0.8.17 to 1.0.11 |
| 1.0.11 | 23 Dec 2026 | Superseded (not played) | The Election panel's portrait cleaned up; a man of every house at each election; the Province Effects row looked at by name; the game's figures logged at a save, a load and a turn |
| 1.0.10 | 22 Dec 2026 | Superseded (played, Venice: the portrait drew a jumble beside it) | A loaded save keeps the turn's own figures: no effect set again on load (the income was off for the first turn after a load); includes 0.8.17 to 1.0.9 |
| 1.0.9 | 22 Dec 2026 | Superseded | The Doge's portrait in the Election panel, as the College shows the Pope's; the three houses of Venice and their terms while their Doge reigns; includes 0.8.17 to 1.0.8 |
| 1.0.8 | 22 Dec 2026 | Superseded | The crash in an AI realm's election (an empty ruler read right after the acting one was removed): every ruler read guarded, as MK1212's College guards it; each step of a seating logged; includes 0.8.17 to 1.0.7 |
| 1.0.7 | 22 Dec 2026 | Superseded (played, Venice: the Election panel shown; crash in the Ghurids' election) | The Election panel drawn in front of the Faction panel (inside it, as the decrees window; at the top of the interface only over the map); includes 0.8.17 to 1.0.6 |
| 1.0.6 | 22 Dec 2026 | Superseded (played, Venice: the panel hidden behind the Faction panel) | From the first Venice campaign: the Election panel built as the College of Cardinals' Conclave panel (its layouts; a card per candidate with the realm's flag, Name, Post, Age, Influence and the expected votes; tick and Canvass; the result with each man's votes), opening by itself on the vacancy turn and after the vote; the vote waits for the vacancy turn; includes 0.8.17 to 1.0.5 |
| 1.0.5 | 21 Dec 2026 | Superseded (played, Venice) | v1.0 Governance, step 3: elective succession for the republics, military orders and slave dynasties (the seat falls vacant at the ruler's death; at the start of the next turn the electors vote among the four most eminent nobles; the player canvasses from the Election window; the elected seated as the College of Cardinals seats a Pope, his traits and rank carried over where the game allows); women and children no longer counted among the nobles; includes 0.8.17 to 1.0.4 |
| 1.0.4 | 21 Dec 2026 | Superseded (not played) | v1.0 Governance, step 2: the civil war threshold (the nobles' oaths of fealty hold each noble clear of defection until a third are disloyal; then they break, and the disloyal may rise together). From the 1.0.3 test: the request to recruit a priest marked done by a new priest; every change in papal favour logged with its reason; no nobles' good wanted at more than 1.5 times the typical one (furs); no wine for Muslim realms; includes 0.8.17 to 1.0.3 |
| 1.0.3 | 21 Dec 2026 | Superseded (played, Sicily) | From the 1.0.2 test: the customs table set out in rows (each effect labelled once, each setting a column); a loaded save no longer moves the world's prices a second time; the world's charts tidied; far trees larger than the game's own brought to its size by the launcher; includes 0.8.17 to 1.0.2 |
| 1.0.2 | 20 Dec 2026 | Superseded (played, Sicily) | Changes to 1.0.1 before its test: Venice's purse (5,000 more at the start) in place of its city guard; the land tax 1, 3, 5, 7 or 10% of prosperity by the setting; each customs setting's trade income, public order and prosperity under the slider; Market Charters back to +50%, its prosperity listed among the decree's effects; includes 0.8.17 to 1.0.1 |
| 1.0.1 | 20 Dec 2026 | Superseded (not played) | From the first 1.0.0 campaign: MK1212's textures in another format re-encoded by the launcher (the purple and blue trees, shrubs and stones); land tax in step with the tax rate; customs as a five-step slider; Market Charters doubled and shown; decrees dated by the game's calendar, in pages; the world's charts on the Prices tab; demand catches up with plentiful goods; Verona coastal; Venice's city guard; Caravan Master slower and shown; the Explorers' Guild speeds agents; damaged estates demolished; research for every estate tier; the Bricklayer closed; includes 0.8.17 to 1.0.0 |
| 1.0.0 | 20 Dec 2026 | Superseded | v1.0 Governance, step 1: decrees for hereditary realms, from the Faction panel's Family tab: eight realm decrees (up to three at once), three ruler's decrees (one at a time), the Charter of Liberties; each costs power (control and the ruler's influence); includes 0.8.17 to 0.8.31 |
| 0.8.31 | 20 Dec 2026 | Superseded | The game's own trade sells what the Market panel sells: each realm's own use of a good comes off the game's count of what it makes (one unit always stays); node slaves land in full; includes 0.8.17 to 0.8.30 |
| 0.8.30 | 20 Dec 2026 | Superseded | Trade as the game trades: every node 30, each merchant's own yield shown, two nodes of a good add up in the game's trade; Caravan Master I to III (+10% to +30% at nodes); needs in whole units; the whole surplus sold in equal shares; node slaves half kept, half sold; includes 0.8.17 to 0.8.29 |
| 0.8.29 | 19 Dec 2026 | Superseded (played to round 15, no crash) | The crashes found: the game's own string.find (no fourth value) and string.sub (no negative start); the mission check and the build menu's names no longer call them so; includes 0.8.17 to 0.8.28 |
| 0.8.28 | 19 Dec 2026 | Superseded | The crash ten seconds into a turn read again: a value of the wrong type breaks the game's script reader for the session and the next event that asks for its faction crashes; calls checked before they reach the game (MK1212's too); the reader watched after each listener, listeners skipped if it breaks; exports shared evenly; diagonal chart lines; includes 0.8.17 to 0.8.27 |
| 0.8.27 | 19 Dec 2026 | Superseded | The crash ten seconds into a turn: a mission event's context read after the game had cleared it; events reach listeners through a stand-in read once at the start; an event trace; the Prices list's icons; includes 0.8.17 to 0.8.26 |
| 0.8.26 | 19 Dec 2026 | Superseded | Raiders damage the Lighthouse & Coastal Watch second last, the Watchtowers last; includes 0.8.17 to 0.8.25 |
| 0.8.25 | 19 Dec 2026 | Superseded | Raiders damage the Watchtowers last; includes 0.8.17 to 0.8.24 |
| 0.8.24 | 19 Dec 2026 | Superseded | Raiding income worded as the raiders'; Gold of Mali and the Explorers' Guild's sea nodes within a merchant's reach; rankings and market charts as coloured lines; the occupy, sack and raze hooks run; includes 0.8.17 to 0.8.23 |
| 0.8.23 | 19 Dec 2026 | Superseded | The crash at the start of a turn: MK1212's kept selected character fetched again before it is read (0.8.17's guard never ran); includes 0.8.17 to 0.8.22 |
| 0.8.22 | 19 Dec 2026 | Superseded | The slots that open with the town, by kind: farmland at level II, coastal (farmland inland) at III, infrastructure at IV; includes 0.8.17 to 0.8.21 |
| 0.8.21 | 19 Dec 2026 | Superseded | The crash of 0.8.20's first test: no walks through the game's interface (Province Effects row, merchant plaque); includes 0.8.17 to 0.8.20 |
| 0.8.20 | 19 Dec 2026 | Superseded | The Explorers' Guild opens trade nodes (Indian Ocean, West Africa, two in the Atlantic for the New World), one per realm; Gold of Mali inland; includes 0.8.17 to 0.8.19 |
| 0.8.19 | 19 Dec 2026 | Superseded | One Banking House per realm; includes 0.8.17 and 0.8.18 |
| 0.8.18 | 19 Dec 2026 | Superseded | The estate review of 19 December: the Banking House (realm-wide prosperity, interest and usury's unrest from the best bank); wealth and prosperity for every Guild; Bricklayers' and Architecture Guilds leave the settlement for the Masons' Guild; Watchtowers and Lighthouses cut raiding income; farm, monastery, khanqah, fishery and road values; includes 0.8.17 |
| 0.8.17 | 19 Dec 2026 | Superseded | From the first 0.8.16 test: the unit-card crash guarded; the town's level read by the game's own list of settlement buildings, so slots open with the town; estates' wealth and prosperity on the strip; trade-node goods on the turn of arrival; Royal Reserve tier I 5 furs |
| 0.8.16 | 18 Dec 2026 | Superseded | From the first 0.8.15 test: rankings fixed; seven estate slots, opening with the town; Guilds capped at the town's level; customs as a percentage of the game's own trade income; trade nodes bring their whole yield; the game's own growth again; estates' wealth a turn; a message when an estate is finished; the selected merchant's plaque; the Province Effects row found and tidied |
| 0.8.15 | 18 Dec 2026 | Superseded | Trade and prosperity as agreed: prosperity in six levels replaces town wealth; demand by class from the first turn; Fulfilled, Partial and No access; customs at both borders (four settings) paid as the game's own trade income; the merchants' share to prosperity; estates' wealth as the region's own; coinage and payments by script gone; the Market as a ledger |
| 0.8.14 | 18 Dec 2026 | Superseded | Province strip and building box drawn whole (pieces built as the settlement panel builds them); empty slots outlined in their kind's colour; the game's damage look; slots 9 and 10 open at town levels II and III; religious estates meet the Pope's building missions; Province Effects and Rankings searched for and logged; no "too costly" |
| 0.8.13 | 18 Dec 2026 | Superseded | Every image piece made at the size it is drawn (Resize does nothing in the game); icons copied into our skin folder; solid province build menu; building box above the province panel; market laid out to fit; rankings rebuilt with real graph lines; Rankings button in the bar; node goods produced at the capital; merchants buy only what is needed; towns buy a little of every class; State of the Realm's icons out of the Province Effects row |
| 0.8.12 | 18 Dec 2026 | Superseded | Crash fix (stale faction handle in the goods ledger); strip rebuilt from the settlement panel's parts, in colour from the start; building box at the bottom left; estate conversion; one-turn, one-tier demolition; estates finish at turn end; town wealth as a percentage wealth bonus; Pig Farm religion; sounds; market restyle; faction rankings |
| 0.8.11 | 17 Dec 2026 | Superseded | Province panel as a strip of the settlement panel's size and skin above it, opening with it; build menu over the cards; town wealth written on the settlement panel |
| 0.8.10 | 17 Dec 2026 | Superseded | Estate goods count on the turn they finish; farm branches as in the settlement (Grain, Cattle, Sheep, Pigs, Horses; Flax, Hemp, Cotton, Rice, Dates); Île-de-France coastal |
| 0.8.9 | 17 Dec 2026 | Superseded | Less interface work (no effect-list search, no panel walks, markers removed once), full trace of interface work; town wealth shown per province |
| 0.8.8 | 17 Dec 2026 | Superseded | Crash guards and trace file; plain Province panel; research requirements on estates; Fishery copies the Fishing Docks; town wealth from estates; the game's own effect wording; trade capped at twice the engine's |
| 0.8.7 | 17 Dec 2026 | Superseded | Trade charges applied (capped at half the treasury a turn); trade factor follows the world every round; raids read from MK1212's raid list; panel parchment and spacing |
| 0.8.6 | 17 Dec 2026 | Superseded | Estates charged correctly; complete hand-over; moved buildings gone from settlement menus; full-width panel with picture build cards; estate goods in Trade and Finance; raids damage estates |
| 0.8.5 | 17 Dec 2026 | Superseded | Province button in a fixed place, beside the settlement panel's help button |
| 0.8.4 | 17 Dec 2026 | Superseded | Free-money fix (orders paid at turn start); click fix; card pictures and category frames; estate effects off the settlement list; new-campaign hand-over back on |
| 0.8.3 | 16 Dec 2026 | Superseded | Crash fix: new-campaign hand-over switched off until the slot keys are known; slots recorded in the log |
| 0.8.2 | 16 Dec 2026 | Withdrawn | New campaigns hand settlement farms, resource buildings and monasteries to the province as estates on turn 1 |
| 0.8.1 | 16 Dec 2026 | Superseded | Province panel as picture cards with MK1212's building art, as in the mockup |
| 0.8.0 | 16 Dec 2026 | Superseded | Province estates: the Province panel, ten estate slots per province in four tiers; farms, resources and monasteries moved out of settlements; guilds; AI builds estates |
| 0.7.11 | 16 Dec 2026 | Superseded | Arrival message and immediate recount at trade nodes; node goods sold on; land tax shown in the top bar |
| 0.7.10 | 16 Dec 2026 | Superseded | Acquire Business; Atlantic gold node; marker kinds on trial |
| 0.7.9 | 16 Dec 2026 | Superseded | Town wealth and merchants' trade taxed into the treasury; demand only for known goods; nodes moved; markers only with a merchant selected |
| 0.7.8 | 16 Dec 2026 | Superseded | One-good trade nodes at the map edges; markers fixed; full goods ledger and merchant list; no 2-second UI loop |
| 0.7.7 | 16 Dec 2026 | Superseded | Town demand follows town wealth |
| 0.7.6 | 16 Dec 2026 | Superseded | Trade nodes moved to reachable points |
| 0.7.5 | 16 Dec 2026 | Superseded | Up to MK1212's 16 December update: per-subculture merged Spy trees; three patches MK1212 fixed itself retired |
| 0.7.4 | 16 Dec 2026 | Superseded | Trade nodes at the map edges; the merchant's skill tree; merchant cap and own-province fixes; dates without fertility |
| 0.7.3 | 16 Dec 2026 | Superseded | Fix: launch crash (deleted agent actions the base game points at) |
| 0.7.2 | 16 Dec 2026 | Superseded | Off-map trade at five frontiers; ivory; bribes never take a whole unit |
| 0.7.1 | 16 Dec 2026 | Superseded | One Spy tree for spy and assassin skills; the merchant's own five actions and skill tree; merchants at trade ports |
| 0.7.0 | 16 Dec 2026 | Superseded | The merchant (the champion, reworked), trade missions and caravan contracts; the Spy takes the Assassin's actions |
| 0.6.5 | 16 Dec 2026 | In testing | Town wealth tax fix; growth from turn 1 and explained; sanitation growth; mint copper, silver, gold; production balanced to MK1212; Jewish communities and great works add town wealth |
| 0.6.4 | 16 Dec 2026 | In testing | Industry for every culture: weavers, tailors, glassworks, smithies, carpenters and paper mills everywhere; Fine Clothing; Local and Export variants closed |
| 0.6.3 | 16 Dec 2026 | In testing | Town wealth follows the land tax, not the trade tax |
| 0.6.2 | 16 Dec 2026 | In testing | Town wealth reworked: grows from buildings and the trade tax, no cap, counted whole as wealth |
| 0.6.1 | 15 Dec 2026 | Superseded | Town wealth: a stock per region, paid out each turn, lost to sacks |
| 0.6.0 | 15 Dec 2026 | In testing | Population drives growth: building growth replaced by growth from each region's people |
| 0.5.2 | 15 Dec 2026 | In testing | Starting slaves on the first turn; replenishing slave soldiers takes slaves; slave markets show their output |
| 0.5.1 | 15 Dec 2026 | Tested | Slave soldiers: ghulams and mamluks recruited from the realm's slaves |
| 0.5.0 | 15 Dec 2026 | In testing | Slaves as a sixth population class: slave markets, trade, decay, share-based effects |
| 0.4.24 | 15 Dec 2026 | Not yet tested in play | Internal supply lines: sieges, raids and blockades cut a province's goods from the realm |
| 0.4.23 | 15 Dec 2026 | In testing | Trade tax shown in the top bar's income; one trade-wealth effect per region; shortage icons kept hidden |
| 0.4.22 | 13 Dec 2026 | Tested | Coinage starts balanced for every realm; trade tax preview in the panel; goods table spacing |
| 0.4.21 | 12 Dec 2026 | In testing | Deficit penalties (need-based states for every good); coinage, inflation and deflation; row shading and column lines in the goods table |
| 0.4.12–0.4.20 | 10–12 Dec 2026 | In testing | Market panel in MK1212's button bar; trade tax (five levels) and import cost; our market replaces the engine's trade income; Made, Used, Exported and Imported columns; eastern date groves |
| 0.4.8–0.4.11 | 9–10 Dec 2026 | In testing | Surplus bonuses applied on load and hidden from the top bar and traits list; the market panel (Goods and Prices tabs) built from a copy of the HRE panel layout; start-up work moved to a timer, since MK1212 adds listeners after the first tick |
| 0.4.0 | 6 Dec 2026 | In testing | Goods model: production from buildings, consumption by buildings and settlements (grain, salt and timber; not wine, since 0.4.1; since 0.4.2 settlements move world prices only, and count against the faction's balance once the province layer spreads timber and salt), estimated imports, world prices paid to the treasury, buildings hidden while the player is short of their good; turn ledger |
| 0.3.9–0.3.13 | 6 Dec 2026 | In testing | AI build preferences for every new building; honey from monasteries (wax only at the top tier); pig farms slow conversion to Islam and Judaism; names of their own for each chain's branches; finished monasteries need wine; hemp, rice, saffron and dates |
| 0.3.8 | 6 Dec 2026 | Shipped | Great-work limit confirmed in game: ordering one hides the rest in every province; cancelling lifts the limit, detected from the refund |
| 0.3.7 | 5 Dec 2026 | Shipped | Great works cost twice the upkeep of the tier IV they replace |
| 0.3.6 | 5 Dec 2026 | Shipped | Great-work orders read from the construction-panel click; carpet makers need cotton at tiers III and IV |
| 0.3.4–0.3.5 | 5 Dec 2026 | Shipped | Great Fire Temple of Zoroaster; great-works log written to attila-diag |
| 0.3.3 | 5 Dec 2026 | Shipped | One great work per faction in all; faction-wide effects fixed; a good required from tier III is required at every higher tier |
| 0.3.2 | 5 Dec 2026 | Shipped | Eight great works, one built per faction; timber for tier III and IV ports |
| 0.3.1 | 5 Dec 2026 | Shipped | Export goods in whole tens (90, 100, 110) |
| 0.3.0 | 5 Dec 2026 | Shipped | Local and Export variants on 12 resource chains and the workshop chains of 11 cultures (314 levels) |
| 0.2.10 | 5 Dec 2026 | Shipped | Technologies on every new building; cash-crop balance; silver mining off glass regions |
| 0.2.9 | 5 Dec 2026 | Shipped | Cash crops branch off the wheat field; Iberian cotton and flax |
| 0.2.8 | 5 Dec 2026 | Shipped | Cotton, flax, incense and paper; requirements on weavers, universities, great temples, ports and workshops |
| 0.2.7 | 5 Dec 2026 | Shipped | Gold as a new trade good; silver-mine technologies; Teutonic garrisons |
| 0.2.6 | 5 Dec 2026 | Shipped | Mint under Civic; silver mining in the browser; military order garrisons and horses |
| 0.2.5 | 5 Dec 2026 | Shipped | Launcher: replaced tables no longer load beside the edited ones |
| 0.2.0 to 0.2.4 | 4 to 5 Dec 2026 | Shipped | Gold, wool, horses, silver mining, the mint; beeswax, wool and horse requirements |
| 0.1.0 | 4 Dec 2026 | Shipped | Eight fixes to MK1212's campaign scripts |

Next, in order: the trade and prosperity redesign agreed on 18 December 2026 (see its section below), then tune the province estates and rankings after testing, then the rest of v0.8: raiding damage, guild balance and commandments. The export slider is paused (18 December 2026). The merchant, trade missions and caravan contracts since 0.7.0; the merged Spy tree and the merchant's actions since 0.7.1. Off-map trade at five frontiers since 0.7.2. Still to test in play: internal supply lines (0.4.24). Every release is checked against the current MK1212 Workshop packs; the last check was the update of 18 December 2026.

## v0.1 — Upstream fixes

Ships first because it is small, proven and builds credibility with the MK1212 team before anything larger lands. Sent upstream as tested patches rather than shipped as a submod. All feasible.

| Bug | Effect in game | Fix |
| --- | --- | --- |
| Governor immortality leak in `Transfer_Region_To_Faction` | Leaders who governed a transferred region can become permanently immortal (the 167-year-old sultan) | Persist the pending set and drain it on faction turn start, instead of a 0.1-second callback |
| Undefined `toupper` in the rebellion handler | Rebellion population loss never applies; later listeners may not run | Replace with `math.floor` |
| 11 of 93 buffer-state spear mappings name units that do not exist | 24 regions cannot be released as buffer states | Repoint to existing units; make the `att_rom_cohors` fallback check the unit exists, not just the mapping |
| `OnTimeTrigger_Buffer` reads the selected region at fire time | Wrong region can be released | Capture the region when the player confirms |
| Mercenary pool-to-group junction table missing | 108 MK mercenary pools have no units attached (to confirm in game) | Ship the junction rows |
| Replenishment cost assigned, not summed | Manpower check too lenient for armies with several same-class units | `+=` instead of `=` |
| Crusade purge nils entries inside a `#`-bounded loop | Some crusade forces may not be purged | Iterate backwards |
| Debug log written to a hard-coded Windows path | A 154 MB oddly named file grows in the game folder on macOS | Use a relative path or disable on non-Windows |
| Are\_Regions\_Religion checks the owner's state religion, not the region's | The Reconquista completes the moment Catholic factions own all 15 regions, whatever the population believes | Rename to match its behaviour, or test majority\_religion() if influence was intended |

## v0.2 — Trade goods expansion

The first real submod release, and almost entirely data. It makes trade essential by tying the top of building chains to goods the faction must produce or import. The engine enforces resource requirements natively, so the AI is pushed to trade without any script.

**Precedent.** The sugar plantation's tier 3 and 4 require slaves, produced by slave markets. Requirements are one column on `building_levels`, production is one effect row per resource, and MK1212 has used the pattern five times. 211 building levels already require a resource; none requires two.

### New and promoted goods

A proposed list, grounded in medieval trade and still to be trimmed. Goods split by where they come from: **raw goods** are extracted or grown in the province, **manufactured goods** need a workshop in a settlement. More goods, from more places, also keeps internal consumption (v0.4) from turning into constant scarcity.

**Raw goods** (province; settlement resource buildings until the province estates of v0.8 arrive, then moved there)

| Good | Feeds |
| --- | --- |
| Wool | Cloth |
| Linen / flax | Cloth, paper |
| Cotton | Fustian |
| Hemp | Shipyards |
| Horses | Top-tier cavalry stables |
| Rice | Food |
| Dates | Food |
| Saffron | Luxury, dyes |
| Honey | Food, mead |
| Whale oil and whalebone | Lighting, soap, luxury; Atlantic coasts only, from coastal estates (v0.8) |
| Furs | Luxury goods (exists) |
| Stone | Masons' guild, large buildings (exists) |
| Marble | Great works, luxury; separate from stone |
| Tin | Bronze, metalware |
| Alum | Dye mordant; required by dyers and cloth |
| Sulphur (brimstone) | Gunpowder, medicine |
| Mercury | Mining, gilding |
| Pitch and tar | Shipyards |
| Amber | Ornaments |
| Coral | Ornaments; from coastal estates (v0.8) |
| Pearls | Ornaments; from coastal estates (v0.8) |

**Manufactured goods** (settlement workshops). The current catch-all "manufactured goods" is split into distinct goods, each with its own effect and inputs.

| Good | Inputs |
| --- | --- |
| Cloth | Wool, linen, alum |
| Fustian | Cotton |
| Metalware and utensils | Iron, tin, copper |
| Ornaments | Gold, amber, coral, gems |
| Carpets | Wool, dyes |
| Paper | Linen |
| Lustreware | None |
| Soap | Olive oil |

Where each good can be produced is set per culture and per region type when it is built, against the game's own provinces; these tables list goods and what they feed only. Fish is food rather than a trade good, from the coastal estates of v0.8, so stockfish and herring are not separate goods.

**Off-map goods** (v0.7 trade nodes): incense, ivory, porcelain, musk, dyewoods, West African gold, and late New World goods such as tobacco and cacao.

Already in the game and kept: grain, olive oil, wine, sugar, salt, spices, silk, glass, iron, copper, lead, timber, dyes, gems, gold, silver, slaves, beeswax and candles. Arms and armour stay buildings rather than goods.

New goods are produced by buildings, as MK1212 does for grain, silver and slaves. That avoids editing the compressed startpos.

### Requirements on final tiers

Indicative chains, to be planned in full:

- Textile manufacturing tier 3 and 4 require cotton.
- Luxury goods tier 3 and 4 require fur.
- Great cathedrals and top-tier religious buildings require beeswax or candles.
- Metalware tier 3 and 4 require iron.

### Broader chains

Some chains are too narrow: a large trading port produces no fish at all. Add small secondary outputs to chains where they make sense, so a port still yields some fish and a farm region some by-product.

**Unique good per region, the long-term aim:** most regions eventually produce something distinctive, geographically grounded (no spices in Norway, but Norway produces something). Scoped after the startpos question is settled.

**Hides and leather (asked for 25 December 2026; built in 1.0.31, for provinces; a horde's hides count as furs):** two new goods.

- *Hides*, a raw good that every animal building makes, in varying quantities: cattle the most, then sheep and goats, then pigs, and horses the least. The provinces' farm estates and the hordes' herding tents alike.
- *Leather*, a manufactured good that needs hides, as cloth needs wool: tanneries and leatherworkers, for shoes, harness, saddles and armour.

The game's own leather resource (`res_rom_leather`) is the one MK1212 names Furs, made by trappers. It stays Furs, so both goods are new.

**Requirement scope:** faction-wide. A requirement is met by producing the good anywhere in the empire or importing it, which is what makes requirements push factions to trade.

### Silver and the royal mint

MK1212's "Silver" tree is really a mint, buildable everywhere, and it also produced silver, so silver was everywhere. Since 0.2.3 the two are separate. The mint (Moneyer's Workshop, Mint, Assay House, Royal Mint) keeps its commerce effects but produces nothing; its tier 3 requires silver and its tier 4 requires gold. A new Silver Mining tree, copied from gold's, produces silver and can only be built in settlements of copper, gold, iron and stone regions, since medieval silver was mined alongside those metals. MK1212 relabels some goods: its lead resource is Glass, its dyes are Copper and its marble is Stone.

## v0.3 — Building variety and great works

Late-game settlements converge on one formula per faction (every Ghurid city full of carpet artisans). This version gives the same chain several variants, each trading base wealth against export value, so the right build depends on the faction and the stage of the campaign. Mostly data: new chains, levels and effect junctions, all tables already parsed.

### Chain variants

Each production chain gets two or three variants alongside the current one:

| Variant | Base wealth (local industry) | Export goods produced |
| --- | --- | --- |
| Domestic workshop | High | Low |
| Balanced (current) | Medium | Medium |
| Export manufactory | Low | High |

The pattern applies across chains: manufactured goods, silk, candles, wood, stone, wine. Venice, which already gets tariff bonuses and is not built to conquer, should lean to export manufactories. A landlocked conqueror late in the game, trading with few partners, should lean domestic. Early and late campaign optimums differ, which keeps the choice alive.

**As built (0.3.0).** The domestic and export variants were first called **Local** and **Export** in game; since 0.3.11 each branch has names of its own (for example Glass: Bottle Blower, Cup and Bottle Works, Tableware Guild for everyday glass; Glazier, Window Glass Works, Glaziers' Guild for window glass; Glass Engraver, Crystal Glass Workshop, Master Glassmakers' Guild for fine glassware), and branch off each chain's first tier beside the existing branch. They cover 12 resource chains (copper, furs, beeswax and candles, iron, glass, stone, olives, wine, salt, silk, timber, sugar) and the workshop chains of 11 cultures. Each copy keeps its original's technologies and resource requirements: a Local Blast Furnace still needs iron and the Blast Furnace technology.

**Balance rule.** A building's output is its wealth plus its goods at their trade value. Local halves the goods and raises wealth until the total equals the original's: reliable, no extra profit. Export halves the wealth and raises goods until the total is 15% above the original's. The premium pays for vulnerability: goods earn only while exported, and a partner's blockade or a raided route cuts them off from the far end. The 15% is one setting, tuned in play. Since 0.3.1 Export goods are rounded to whole tens, which puts each building's premium between 10% and 22%.

| Tier III building | Original | Local | Export |
| --- | --- | --- | --- |
| Lumber Camp (timber at 6) | 450 wealth + 60 timber = 810 | 630 + 30 timber = 810 | 225 + 120 timber = 945 |
| Silk weaver (silk at 16) | 150 wealth + 60 silk = 1,110 | 630 + 30 silk = 1,110 | 75 + 80 silk = 1,355 |
| Workshop (manufactured goods at 10) | 450 wealth + 30 goods = 750 | 600 + 15 goods = 750 | 225 + 60 goods = 825 |

The rule counts one point of trade value as one point of wealth; the game taxes wealth and pays trade by its own rules, so the trade screen's export totals decide the final premium.

### Great works

An extra top option at the end of a chain, limited to one per faction, expensive and slow to build. It is one of the few things late-game money is genuinely for.

| Great work | Chain | Faction-wide effect (indicative) |
| --- | --- | --- |
| Great cathedral or mosque | Religious | Conversion and public order; requires candles |
| University | Scholarly | Research rate; better governor skills |
| Great harbour or arsenal | Port | Trade income and port capacity |
| Royal mint | Silver or gold | Income at lower corruption than a silver mint |
| Grand bazaar or fondaco | Market | Export value of all goods; pairs with merchants |
| Royal palace | Civic | Administrative capacity; feeds governance later |

**Feasibility:** the engine's count limit is one per settlement, not per faction. One per faction needs a small script on `BuildingCompleted` that destroys a duplicate and refunds it. Open, but no listener in the mod uses building completion yet.

Built in 0.3.2 and 0.3.3: eight great works (Great Cathedral, Church, Mosque or Synagogue; Great University or Madrasah; Royal Arsenal; Royal Exchequer; Fondaco or Grand Bazaar; Royal Palace; Great Hospital or Bimaristan; Royal Theatre), each a tier V on a finished tier IV needing a good nothing below it needs. Each faction builds one great work in all, through `a script run at each faction's turn star`t, which hides every great work once the faction has started or holds its own; captured great works keep working for their new owner. Royal Stud and Great Armoury are held for later. The limit is enforced since 0.3.8: the script reads which great work the player ordered from the construction-panel click, hides every other one with the engine's per-faction building restriction, and lifts the limit again when it sees the refund of a cancelled great work. AI build preferences for every new building follow in 0.3.9.

## v0.4 — The goods model

*Its trade, deficits and coinage are superseded by the trade and prosperity redesign of 18 December 2026; the goods themselves stay.*

The script-side layer that gives goods consumption and consequence. It is the foundation for slavery, merchants and the export slider, so it comes before them. Feasible, but simulated: script can see which regions have a resource (`resource_exists`) and who trades with whom (`is_trading_with`), never quantities.

### The trade model (agreed 7 December 2026)

**The engine's trade stays as the base.** Attila pays three kinds of trade income: exports through trade agreements, capped by port capacity; tariffs on each agreement, pegged to the partners' combined wealth (1.3 times their combined GDP, building up 2.5% a turn and decaying by 0.9), which is why a faction with no goods still earns; and 10% of the value of goods produced but not exported. A faction never imports a good it produces; that rule is in the engine and stays. The engine's trade settings also hold Empire-era price variables (demand multiplier, background supply, price-change thresholds), but resource values do not appear to move in play.

**Our layer sits on top and sets what goods are worth.**

- One world price per good, from world demand over world supply, between half and double its base value, moving at most 10% a turn.
- Supply is what every faction's buildings produce. Demand is buildings that need the good, plus settlements' staples (grain, salt, timber) as a market signal.
- Each faction earns or loses the difference between price and base value on its surplus, paid to the treasury each turn. Flooding the map with a good lowers what it is worth to everyone; growing cities and workshops raise it again.
- Imports work as in Empire, not Attila: a faction that uses more of a good than it makes is credited imports from its trading partners' surpluses, even if it produces some itself.
- Surplus, not access, unlocks buildings: a building's own use counts (20 at tier III, 40 at tier IV, 40 of each of a great work's two goods), and while a faction is short after imports, buildings needing the good are hidden.

**Built in 0.4.0 to 0.4.2:** all of the above, with the surplus rule for the player only and settlements' staples counting toward world demand only.

**Still to come:**

- The surplus rule for the AI, once the ledger shows the numbers are fair.
- Tuning, in order: building use and staple rates; the price cap and step; then, only if our payout proves small beside engine trade income, raising the engine's 10% share for unsold goods so that producing for home use pays more.
- Settlements' staples count against each faction's own balance once the province layer (v0.8) spreads timber, salt and grain.
- Global effects per good (0.4.3), internal supply lines (below), and merchants and the export slider (v0.7, v0.8), which steer how much of a surplus is exported or kept.

### Trade income, taxation and imports (agreed 10 December 2026)

The base game is inconsistent: building wealth reaches the treasury only through the tax rate, but export income goes to the crown in full, plus tariffs. The market panel and our own market will correct this.

- **Our market replaces the engine's export income entirely** (longer term). The script takes the engine's export income back each turn and pays our market income instead, so prices, supply and demand decide what trade earns.
- **Trade tax (agreed 11 December 2026):** a five-point setting in the market panel, like the land-tax slider: Minimal 10%, Low 20%, Normal 30%, High 40%, Very High 50% (medieval tolls rarely passed half). The crown keeps that share of each sale's value. The rate also sets volume and ranking: lower taxes let more of the surplus be traded (Minimal 120%, Low 110%, Normal 100%, High 85%, Very High 65% of normal volume), and when buyers want less than sellers offer, they buy from the lowest-taxed sellers first (merchant agents, v0.7, will add to this ranking). Crown income peaks at High; Very High backfires. Imports run the other way: the rate is also a tariff on what the realm imports. No effect on public order or growth for now.
- **The merchants' share (the burghers' profit)** stays in the economy as "Wealth from trade goods", a new wealth effect in the regions that produced the goods, shown as its own line beside commerce (as MK1212 did with banking, through the engine's general wealth bucket). It adds a flat amount, built from a few bundle sizes (25 up to 1,600) so the amount lands almost exactly; the land tax then collects its share. Applying it to regions by script is to be confirmed in game.
- **Imports cost the economy, not the crown:** the import bill is taken from regional wealth (a commerce-wealth penalty sized to the bill). The crown still collects a tariff on imports, so imports are a modest gain for the treasury and a drain on the economy. For now all goods are treated alike; later goods may be split into goods the state needs (iron for recruitment, for example) and goods it does not, with part of the state's share paid by the treasury.
- **Importing and exporting the same good** needs prices that differ by place. Our market has one world price, so a faction sells its surplus and buys only for shortfalls until regional prices (by trade zone or partner) are added.
- Engine levers: the only trade-income effect is the tariff rate (`att_effect_economy_trade_tariff_mod`); the engine never imports a good a faction produces and charges nothing for imports. Both are handled in the script.

### The market panel

A full panel built from a second copy of MK1212's HRE panel layout, under its own name. MK1212's HRE panel and button are untouched; opening one closes the other, and MK1212's HRE script reacts only while its own panel is open. Opened by a button beside Decisions.

- **Goods tab:** the realm's goods (made, used by buildings, surplus, price, price against base, change since last turn, bonus); on the parchment, market income, engine trade income, trading partners and active surplus bonuses.
- **Prices tab:** a chart for every good of its last 20 prices.
- **To come:** the trade tax setting and the income breakdown (exports, crown's share, import bill, tariffs); a partners tab with what flows each way; then retiring the trade screen once the panel covers it.

### Internal consumption

Every settlement consumes each good the empire produces, scaled by its tier: a tier 4 settlement consumes 4 units, a tier 1 settlement 1. Export capacity is production minus consumption. A large empire with one wheat field now has a grain deficit, and conquest brings a bill as well as income.

Production is estimated from building presence and level, since the engine's production values have no script accessor.

### Demand from buildings

Top-tier buildings with requirements (v0.2) also consume their input: a tier 4 textile workshop eats cotton. Requirements stay binary in the engine; consumption quantity lives in the model.

### Global effects per good

Each good held domestically (not exported) gives a faction-wide effect, scaled through pre-authored bands of effect bundles, following the spice port pattern. 496 faction-scoped effects exist to draw on.

| Good | Global effect when retained (indicative) |
| --- | --- |
| Silk | Wealth from cultural buildings |
| Grain | Population growth |
| Wine | Happiness; religious tension past a threshold |
| Olive oil | Wealth from subsistence |
| Slaves | Agriculture and husbandry wealth; unhappiness past a threshold |
| Gold | Income; corruption past a threshold |

The threshold shape is deliberate: a good that is purely good is a number to maximise, not a decision.

**Full list (agreed 7 December 2026, open points marked).** Each good held in surplus gives a faction-wide bonus at two levels, a small and a large surplus; a few carry a drawback past a threshold. Population-class growth (peasants, burghers, nobles, tribesmen) runs through MK1212's population script and is checked before it is built; if it cannot be changed cleanly, those goods use plain growth until v0.6.

| Good | Small surplus | Large surplus | Past a threshold |
| --- | --- | --- | --- |
| Grain | Peasant growth +0.01% | +0.05% |  |
| Rice | Peasant growth +0.01% | +0.03% |  |
| Dates | Desert attrition −25% | −50% |  |
| Salt | Siege holdout +1 turn | +2 turns |  |
| Olive oil | Wealth from subsistence +5% | +10% |  |
| Wine | Public order +1 | +2 | Religious tension in Muslim-majority regions |
| Honey | Agent recruitment cost −5% | −10% |  |
| Sugar | Public order in cities +1 | +2 |  |
| Spices | Wealth from all commerce +5% | +10% |  |
| Saffron | Noble growth +0.01% | +0.05% |  |
| Silk | Wealth from culture buildings +5% | +10% |  |
| Wax | Religious building upkeep −5% | −10% |  |
| Incense | Penalty from other religions −10% | −20% |  |
| Furs | Snow attrition −25% | −50% |  |
| Gold | Wealth from all sources +10% |  | Corruption +2% |
| Silver | Wealth from all sources +5% |  | Corruption +1% |
| Timber | Construction cost −10% for farm, industrial and port buildings (open: the engine sets costs by building type, not tier) | −20% |  |
| Stone and marble | Construction cost −10% for settlement, civic and religious buildings (open, as timber) | −20% |  |
| Iron | Heavy unit upkeep −5% | −10% |  |
| Copper | Wealth from industry +5% | +10% |  |
| Glass | State religion conversion +1 | +2 |  |
| Horses | Noble unit cost −5%; tribesmen growth +0.01% | Noble unit cost −10%; +0.05% |  |
| Hemp | Ship upkeep −5% | −10% |  |
| Slaves | Farming and herding wealth +10% | +20% | Public order −1 faction-wide |
| Wool | Wealth from local commerce +5% | +10% |  |
| Cotton | Wealth from industry +5% | +10% |  |
| Flax | Sanitation building upkeep −5% | −10% |  |
| Paper | Research rate +5% | +10% |  |
| Manufactured goods (until the split) | Wealth from industry +5% | +10% |  |
| Cloth (later) | Burgher growth +0.01% | +0.05% |  |
| Fustian (later) | Burgher growth +0.01% | +0.03% |  |
| Carpets (later) | Cheaper diplomatic gifts for the same gain in relations (open: no engine effect, script only if gifts can be detected); otherwise diplomatic standing +5 | +10 (if standing) |  |
| Metalware (later) | Military unit cost −5% | −10% |  |
| Soap (later) | Sanitation +1 | +2 |  |
| Lustreware (later) | Wealth from culture buildings +5% | +10% |  |
| Ornaments (later) | Noble growth +0.01% | +0.05% |  |
| Tin (later) | Missile and siege unit cost −5% | −10% |  |
| Alum (later) | Wealth from industry +5% | +10% |  |
| Sulphur (later) | Sanitation +1 | +2 |  |
| Mercury (later) | Wealth from mining +5% | +10% |  |
| Pitch and tar (later) | Ship recruitment cost −5% | −10% |  |
| Whale oil (later) | Wealth from maritime commerce +5% (raw material for soap, so no sanitation of its own) | +10% |  |
| Amber (later) | Political action cost −5% personal influence (open) | −10% |  |
| Coral (later) | Personal influence +1 a turn for female members of the ruling dynasty (script, through a hidden trait; open) | +2 |  |
| Pearls (later) | Wealth from culture buildings +5% | +10% |  |
| Ivory (off-map) | Personal influence +1 a turn for male members of the ruling dynasty (script, through a hidden trait; open) | +2 |  |
| Musk (off-map) | Diplomatic standing +5 with all factions (tunable) | +10 |  |
| Porcelain (off-map) | Wealth from culture buildings +5% | +10% |  |
| Dyewoods (off-map) | Wealth from industry +5% | +10% |  |

Manufactured goods are not lost at tiers III and IV: the workshops keep producing them until the split, when each chain's output becomes its own good (carpet makers carpets, weavers cloth or fustian, iron works metalware, and so on). The paper mill branch already makes paper in their place.

### Deficits (agreed 11 December 2026)

Every good has four states for a realm, measured against the realm's own need (what its towns and buildings use), after imports: **deficit** (production plus imports fall short of need), **sufficient** (need covered), **surplus** (need covered plus 20 spare) and **great surplus** (plus 100). There is no "great deficit": most realms lack most goods at the start. A partner who supplies a shortfall lifts the penalty, so trade matters; a small realm needs little, so it is not punished for lacking luxuries its towns barely use.

Penalties are noticeable but not crippling, and scale inversely with base value:

- **Cheap essentials, around +10% to the cost they feed:** iron (heavy unit recruitment), cloth (unit recruitment), timber (ship recruitment), stone (building cost), wax and candles (maintenance of the buildings that have it, such as garrisons and religious buildings), grain (growth: a small fall in class population growth, once growth comes from the population classes).
- **Mid-value goods:** around +5% to their relevant cost.
- **Luxuries:** a token -1% to -2% commerce wealth (less variety in the markets), with the luxuries' total capped; later, with the class system, luxury shortfalls fall on the nobles' happiness instead.

Every penalty is checked against the engine's effects before it is built.

**Built in 0.4.21:** iron +10% heavy unit cost; cloth +10% land unit cost; timber +10% ship cost; stone +10% building cost; beeswax +10% garrison and religious building upkeep; salt +5% army upkeep; horses +5% cavalry cost; hemp +5% navy upkeep; copper +5% farm and industry building cost; manufactured goods +5% civic building cost; glass +5% religious building cost; paper -5% research; honey +5% agent cost; each missing luxury (spices, silk, furs, saffron, incense, sugar, glassware) -1% commerce wealth, at most -5%. Raw fibres, foods other than grain, slaves, gold and silver carry no penalty; grain waits for growth from the population classes. Surplus is now measured the same way, against need after imports, so the towns' need counts.

### Coinage, inflation and deflation (removed 18 December 2026)

Taken off the roadmap on 18 December 2026, and to come out of the game with the trade rework. It laid a second layer of numbers over a trade system that first has to be simple and correct; it may return later, built on the new trade model. What 0.4.21 built is described in the changelog.

### Dynamic prices

Modelled on Empire: Total War. Every good keeps a base value, but its price moves with supply and demand, locally and across the map. Scarce goods are worth more; as supply grows or demand falls, the price drops, though never to nothing. The goods model already produces both sides: internal consumption is demand, and production is supply.

**Feasibility:** to check. Base values are fixed in the database, so prices would move through effect bundles that raise or lower the income from each good, recalculated each turn from the goods model's supply and demand. Built in 0.4.0 another way: there is no per-good value modifier, so the script pays each faction the difference between world price and base value on its surplus through the treasury, each turn.

### Monoculture vulnerability

No separate penalty needed. An economy of only farms produces a surplus of one good and deficits in everything else, and the deficits carry the cost.

### Internal supply lines

Today, a good produced in an overseas province counts for the whole empire with no link at all. As England holding Mallorca, the olives arrive in Colchester with no route between them. Empire Total War modelled this as an internal route from the colony to the capital: it paid no tariffs, but enemies could raid it.

In the goods model, every producing province is linked to the capital. The link is cut while the province is besieged, its port blockaded, or an enemy army raids on the way, and the good's global effect is lost until the link is restored. Losing a province's goods begins with the siege, not the capture.

**Feasibility:** the effect side is open, since the goods model owns those effects. Two limits: the engine's own resource requirements for buildings stay met until the province is actually lost, and no visible route can be drawn on the map.

**Built in 0.4.24:** sieges, raids (from the army's stance) and port blockades (where the game reports them) cut a province's production from the realm; the market panel names the province, the reason and the goods lost. Overseas provinces are not yet treated differently from others.

## v0.5 — Slavery as a population class

Slaves become a sixth population class alongside nobility, burghers, peasantry, tribesmen and foreigners. Unlike the others they cannot grow on their own: they arrive by purchase or plantation and decay by default, making them the first stock in the game that must be maintained. Built for the Ghurids (the Slave Kings, with Turkish slave soldiers) and Makuria (wealth from slavery trait). Feasible: the five classes are script-side tables, saved and loaded, so a sixth follows the same shape.

| Source | Effect | Scope |
| --- | --- | --- |
| Slave trader tier 1 to 4 | +100 / +200 / +300 / +400 slaves per turn | Pooled, then spread evenly across all provinces |
| Baseline decay | −0.05% per turn | Global |
| Sugar plantation tier 3 | +0.05% per turn | Province |
| Sugar plantation tier 4 | +0.10% per turn | Province |
| Exporting slaves (goods model) | Removes slaves from the domestic pool | Faction |

- **Even distribution** stops one trade hub hoarding the empire's slaves.
- **Density effects** work in two layers. Slaves count in the province total like every class, so they feed density and squalor through MK1212's existing mechanic. On top of that, the slave-specific effects key off the slaves' share of the population, not their number: agriculture and husbandry wealth rise with the share, and extra unhappiness appears only when the share is very high. Using the share rather than the count stops the same people being penalised twice. 14 agriculture and 7 husbandry effects exist.
- **Recruitment:** some units (Ghurid slave soldiers, Mamluks) recruit only from slaves, using MK1212's existing unit-to-class table.
- **Export coupling:** selling slaves earns money now but leaves a small population, forfeiting farm wealth and recruits.

**Built in 0.5.0:** slaves kept beside MK1212's five classes (whose tables have a fixed five slots), counted in every population total; slave markets 100 a turn per tier (MK1212 has three tiers), pooled and spread evenly; the slaves good moves 10 people per unit; decay and sugar plantations as above; share bands at 5%, 10%, 20% and 35% (+5% to +20% farm and herding wealth, -2 public order at 35%). **Built in 0.5.1:** the 40 ghulam and mamluk units are recruited from the realm's slaves (player only, as MK1212's manpower), at MK1212's own manpower cost; available while the realm holds that many; every realm starts with ten turns of its slave markets' output.

**AI manpower, considered and left as is:** MK1212 makes only the player pay recruitment manpower, deliberately, to slow the player's steamroll. The AI's rosters already stay varied through money limits, so slave-gated units follow the same rule.

## v0.6 — Population and settlement tiers

The deepest change in the roadmap: population becomes the number that drives settlement growth, instead of running alongside the engine's growth stat unconnected. Today MK1212 added population as a layer but never integrated it. High value, highest risk, so it waits until the earlier versions have proven the toolchain.

### Population drives growth

About 440 data rows carry engine growth (412 building junctions, 27 technology junctions, 47 effects). Two routes:

- **Write-back (preferred):** each turn, script converts a region's population growth into an engine growth effect bundle. Less work; must be checked against the engine's own recalculation.
- **Full replacement:** zero the 440 rows and reimplement growth in script. Cleaner, much larger, and fragile against upstream changes.

Buildings and research that affect growth then affect it through population.

**Built in 0.6.0 (write-back):** building growth (371 levels) set to zero; each region gets growth points from the people its classes add each turn, through one factor per campaign calibrated so the world grows as fast as before; -20 to +40 a region. Food and technology growth are left to the engine for now.

### Town wealth

*Becomes prosperity in the trade and prosperity redesign of 18 December 2026.*

Empire and Shogun 2 kept a stock of wealth in each settlement that grew over time; the engine still carries its text, but it is switched off in Attila, so it would be scripted. Each region holds a stock that grows slowly from buildings, technology and part of the merchants' share of trade, grows more slowly under high taxes, and pays out each turn as wealth (the flat wealth effect above). Looting or sacking a settlement wipes part of it (the game reports both to scripts), so rich trading towns become prizes in war. To be tuned once trade income is settled.

**Built in 0.6.1, reworked in 0.6.2 (agreed 16 December 2026):** the whole stock counts as the region's wealth each turn, taxed like any other, with no cap. It grows each turn by what the region's buildings add: the settlement +1 to +4 by tier; a building producing a trade good +2/+4/+6/+8; farms and herds producing none +1 to +4; the civic line +1 to +4; markets, bazaars and trade ports +4/+8/+12 (tiers II to IV); fishing ports +1 to +4; military ports +1. The land tax (the tax slider, since 0.6.3) adds or takes per town, lowest to highest: +1, -2, -4, -8, -16. No growth while under siege, raided or blockaded. Occupy -10%, sack -50%, raze all. Buildings show "Town wealth: +N a turn". Jewish communities +2/+4/+6/+8 and great works their tier-V amounts (+5 civic) since 0.6.5.

**Reworked in 0.8.12 (18 December 2026):** a flat wealth amount added to a region is shown but not counted by the game, so the stock now works as a percentage: each town's region gets "Wealth: +X% from the town's wealth", one point for every 20 stored, up to 300%, which the game counts in the settlement's income and taxes. The script no longer pays the stock into the treasury.

## v0.7 — Merchants and off-map trade

Brings back the Medieval 2 merchant, rebuilt for Attila, where goods come from buildings rather than map resources. Merchants are a reskinned dignitary subtype (new agent types are closed), and every merchant mechanic runs through the goods model. Feasible.

### The agent

**Found and agreed 16 December 2026:** Attila has no agent subtypes, so a merchant cannot sit beside the three agents MK1212 uses. The Spy takes over the Assassin's (champion's) actions, and the champion becomes the Merchant. **Built in 0.7.0:** movement 5,250 (half as far again), recruited at markets and bazaars, one plus one per market or bazaar level; trade missions and caravan contracts read from where merchants stand. **Built in 0.7.1:** recruited at trade ports too; his own actions (Supply Trade, Organise Markets, Trade Mission, Bribe Deserters, Disrupt Commerce) and skill tree; the Spy's tree merges the spy's and assassin's skills, so each spy must specialise.

- **Fast:** movement range is one effect (`att_effect_agent_movement_range_mod`), carried today only by ancillaries. Merchants get a large native bonus; speed is their whole advantage.
- **Capped by buildings:** merchant buildings raise the faction cap. MK1212 has barely touched agent caps, so this is clear ground.

### Caravan contracts

Engine trade needs a physical route between capitals; it cannot be forced. Merchants open a simulated route instead. Example: Castile trades with Antioch by sea, and Antioch borders the Abbasids, who have no Mediterranean port. A Castilian merchant reaching the Abbasid capital creates a contract carried through Antioch's territory, paid as income and modelled imports. War with Antioch, or losing the merchant, breaks it.

### Swaying allocation

The engine spreads an exporter's goods across partners, which only matters to importers once goods carry effects (v0.4). A merchant stationed in an exporter's capital raises your faction's share of that exporter's goods in the model.

### Off-map trade nodes

Inspired by Empire's trade nodes. Edge-of-map points (the African coast, the Indian Ocean, later the Americas) where a merchant arriving opens access to exotic goods: ivory, gold, New World imports and others to be listed. The New World Trade Companies technology, currently just a trade bonus, unlocks further nodes late in the game.

Feasible with documented bindings: `add_circle_area_trigger` plus the `AreaEntered` event detects arrival, `add_marker` shows the node, `add_exclusion_zone` can reserve it. Markers are visual only, so interaction happens on arrival or through a panel.

### Merchant families

Merchants belong to families whose success feeds republic politics (see v1.0). Depends on the governance layer.

## v0.8 — The province layer

Things that belong to a province's character rather than a building slot: farmland, guilds, and the damage an enemy can do to them before a siege. This is where the shared panel framework is built, so the export slider lands here too.

### Province estates

In Empire, Napoleon and Shogun, farms and resource sites sat in the province, outside the main settlement. True off-settlement buildings are not possible in Attila (see Not feasible), but the gameplay is: farms become a province-level investment bought through the panel and applied as effect bundles. That frees settlement slots for the new chain variants, and gives raiding something to damage.

Raw goods (v0.2) move into estates here: wool, flax, cotton, horses, ores, stone and the rest are grown or mined in the province, while manufactured goods stay in settlement workshops. This makes provinces more varied and breaks the copy-and-paste settlement build.


**Province Effects icons (18 December 2026, in 0.8.13 and 0.8.14).** State of the Realm's own effects on a province (estates, goods from trade nodes, trade and town wealth, growth) are hidden from the game's Province Effects row at the bottom left, where they ran off the screen; the game's and MK1212's own icons stay in one centred row. 0.8.13's tidy never found the row in game; 0.8.14 looks for it three ways and logs what it finds, so the next test either shows the row tidied or names the pieces to look for.
### Coastal estates

Every coastal province gets a coastal estate beside its farm estate, whether or not its settlements have a port: fisheries for food, and in the right waters whaling, coral or pearls. Navarre shows why: Pamplona is inland, yet the Basque coast at San Sebastián, Zarautz and Irun hunted whales. Settlement ports keep their role for trade and the navy; the coastal estate is the province's fishing coast.

| Coastal estate | Output | Waters |
| --- | --- | --- |
| Fishery | Food | Every coastal province |
| Whaling station | Whale oil and whalebone | Atlantic coasts (the Basque coast, Normandy, Flanders) |
| Coral fishery | Coral | Western Mediterranean (Sicily, Sardinia, the Maghreb coast) |
| Pearl fishery | Pearls | Persian Gulf and Red Sea |

Like every estate it is raidable: an enemy army in the province damages it, and a blockade of the province's coast stops it. **Feasibility:** as for farm estates, with a fixed list of which provinces are coastal and which waters they border, kept in the script. Whether an estate's effect bundle can produce a trade good, rather than only food and wealth, is to check; if not, coral, pearls and whale oil come from a small coastal building in the settlement instead.

### Special resource per province

Every province keeps its two farm slots and gains a third: a special resource slot, shown in the province view rather than the settlement. It holds one building, so a province makes one special good, chosen once.

- **Metals and stone stay fixed by geology.** Iron, copper, gold, silver and stone come from the land, as now; mines move out of the settlement into this slot. Timber belongs here too: not a mine, but logging is a special-slot option in forested regions.
- **Agricultural specials are a choice by zone.** Each region belongs to a crop zone offering two or three options, as Empire's regions did. Indicative zones: Mediterranean (wine, olives or silk), Atlantic and northern (flax, wool or honey), Iberia and the Maghreb (wine, olives or sugar), the Levant and Egypt (cotton, sugar or incense). A province grows olives or wine, never both. The zone list is drafted region by region and reviewed on the map.
- **Location-specific goods go,** except metals and stone. Many provinces can then turn to the same crop, which is what gives the dynamic prices of v0.4 something to work on.
- **Wax chain retired.** Once monasteries are province estates (v1.3) and keep bees, the settlement wax chain is removed; wax comes from finished monasteries.
- **Salt from the coast.** Coastal settlements and coastal estates make a little salt; with internal consumption there is no large surplus. Inland salt stays only where a deep salt mine is historical, and may go later.

**Feasibility:** in Attila the resource slot is already a building slot whose chains are set by data per region, so the choice of two or three is a slot template per zone. Whether MK1212 places mines in the main settlement or the minor towns is to check; the slot must sit where the province view shows it.

### Raiding damage

An enemy army in raiding stance in your province applies a stacking "estates ravaged" penalty to food and income, recovering after it leaves. A heavily defended city can then be worn down by attrition before a siege. MK1212's raiding tracker (`ForceAdoptsStance`, saved and loaded) is the best-built mechanism in the mod and the template for this.

### Guilds

A Medieval 2 favourite. One guild per province, part of its character rather than a building slot. Vital early, when a faction holds one or two provinces; still meaningful late through balance.

- **Effects:** each guild gives a local bonus and a small faction-wide one, largely through agent recruitment slots, starting experience and cost reductions, which are all existing effects.
- **Built in 1.0.36:** at most 3 guilds of a kind for every 10 provinces or part of 10.
- **Balance:** too many of one guild type causes trouble. Over-powerful merchant guilds win lower tariffs, so trade income stops being optimal; others raise corruption or block certain actions. The optimum is a mix.

| Guild | Effect (indicative) |
| --- | --- |
| Merchants | Trading edge over rivals buying from the same partner; tariff balance |
| Masons | Building cost and speed; tiers 3 and 4 require stone |
| Engineers | Artillery recruitment; road development |
| Armourers and weaponsmiths | Cheaper armoury buildings, upgrades and heavy units (the buildings already exist) |
| Horse breeders | Cavalry |
| Woodsmen | Archery |
| Scholars | Research |
| Theologians | Priest capacity and starting experience |
| Spies (thieves) | Spy capacity and starting experience |
| Assassins | Champion capacity and starting experience |
| Explorers | Army movement by land and sea; more merchants, and so more off-map trade nodes |
| Shipwrights | Ports and fleets |
| Gunpowder (late) | Cannon and musket units; uses sulphur |
| Military orders (option) | Catholic factions; whether orders become guilds or stay in the religious tree is to be agreed with the MK1212 team |

### Export slider

**Paused (18 December 2026).** It may be more control than the economy needs; it will be revisited after town wealth and the estates settle.

A five-grade slider per good (like the tax slider) setting how much is exported versus retained. Retained goods drive global effects (v0.4); exported goods drive income. No setting is right in general: early income matters more, later effects, and war changes it again.

### More commandments

**Built in 1.0.31:** eight a realm, four for all, two by people and two by faith.

Attila's province commandments need a governor, and in practice only two get used: growth and recruitment capacity. A wider set gives real choices, and the AI uses commandments natively. Candidates: religious tolerance or persecution, trade privileges, conversion edicts that cost money and public order, levies, market charters. Confirmed open, and the cheapest item on the roadmap. The engine calls them edicts; each new one is four data rows plus text, with no script. MK1212 has already added 10 to vanilla's 34, including its own religious tolerance and levy edicts.

### Faction rankings

**Built in 0.8.12.** A Rankings button next to the College of Cardinals opens a screen like the campaign selection screen: the leader's portrait on the left, a graph of the chosen realms over time on the right, across territory, population, armies, treasury, trade and towns. Fallen realms are greyed out and flatline.

The Rome, Medieval 2 and Empire rankings panel: how every faction compares on territory, population, wealth and military size, and how that has changed over time, so the rise and fall of powers is visible. A good first use of the panel framework, since it only reads state. Feasible: script can read regions, treasury and forces per faction, and MK1212 tracks population for every region; a saved history table every few turns gives the trend.

## Trade and prosperity, redesigned (agreed 18 December 2026)

**Changed in 0.8.16.** The crown's customs are no longer paid as a computed figure through the game's trade line: the script can read a realm's trade value but not what the game pays, so the steering could not be checked. The crown's money from trade is the game's own trade income, which the customs setting changes by -25% (Low), 0 (Normal), +25% (High) or +50% (Very high). Trade nodes bring their whole yield. Growth is the game's own again.

**Built in 0.8.15.** Where the build settled what the agreement left open: the merchants' share gives a point of prosperity for every 100 florins, not 10 (florins are on the game's own money scale, and a point for every 10 made every trading city Opulent many times over in the trial runs); the land tax never takes a province below Poor (only sacking and raids reach Destitute); staples cost -1 public order when short and -2 public order and -1 growth with none; foreigners count as burghers; beeswax is a burghers' good and furs a nobles' good; customs are paid by setting the game's own trade-income effect (check 2 was not needed).

The next work, before v0.9. It replaces the v0.4 goods and trade model (its trade tax, merchants' share, land tax on trade, tariffs, deficits and coinage) and the v0.6 town wealth.

**The rule over everything.** State of the Realm never moves money itself. Every gain or loss is an effect the game applies (a wealth bonus, public order, growth), so the game's own forecast, Trade & Finance and province panel always agree with what happens. The treasury gap of the 18 December test came from breaking this rule: the script removed the game's trade income and paid its own after the forecast, and paid estates outside the game's accounts.

### Prosperity

Each province has a stored prosperity, a plain number, which places it in one of six levels.

| Level | Stored | Effects | Demand multiplier |
|---|---|---|---|
| Destitute | 0 to 49 | -10% wealth, less growth | 0.5 |
| Poor | 50 to 199 | none | 1.0 |
| Modest | 200 to 599 | +5% wealth | 1.25 |
| Prosperous | 600 to 1,199 | +10% wealth, more growth | 1.5 |
| Rich | 1,200 to 2,399 | +20% wealth, more growth | 1.75 |
| Opulent | 2,400 and up | +30% wealth, most growth | 2.0 |

- **Destitute** is the only level with penalties. No province starts there.
- **Gains each turn:** each building and estate adds its own amount, as town wealth does now, and the merchants' share of trade adds to the provinces it reaches (about 1 point for every 10 florins, to tune).
- **Losses each turn, by the land tax:** Minimal 1%, Low 2%, Normal 3%, High 5%, Very high 7% of the stored prosperity. A share rather than a fixed amount, so a province settles where its gains equal its losses: a province gaining 30 a turn settles near 3,000 (Opulent) on Minimal, 1,500 (Rich) on Low, 1,000 (Prosperous) on Normal, 600 (Prosperous, just) on High and 430 (Modest) on Very high. Specialised provinces settle at different levels: trade towns high, military towns lower.
- **Sacking** takes 80% of the stored prosperity: a Rich province of 1,500 drops to 300 (Modest), a second sack to 60 (Poor), a third to Destitute. Raids take a smaller share (to tune).
- **Shown** as one icon beside public order on the province panel: the level and the number, with a tooltip listing its effects and this turn's gains and losses.
- **Starting levels.** Everywhere starts Poor (100) except:
  - **Rich (1,500):** Baghdad, Cairo, Alexandria, Damascus.
  - **Prosperous (800):** Venice, Genoa, Rome, Palermo, Seville, Samarkand.
  - **Modest (300):** Paris, London, Cologne, Bruges, Ghent, Milan, Florence, Pisa, Constantinople (sacked in 1204), Marrakesh, Córdoba, Tunis, Gurganj.

  Each is matched to MK1212's regions when built; a city not on the map is left out.

### Demand

Every province has peasants, burghers and nobles from the first turn, so every kind of good is wanted from the start. Slaves count as peasants, tribesmen as burghers.

| Peasants (and slaves) | Burghers (and tribesmen) | Nobility |
|---|---|---|
| Grain or rice, salt, wool, timber | Cloth, wine, honey, olive oil, leather, dates, sugar, paper, glass, manufactured goods | Fine cloth (silk), fine clothing, spices, saffron, incense, furs, gold, silver, gems, ivory, horses |

Iron, lead, marble, dye, flax, hemp and cotton are wanted by buildings, not people. More goods come later.

- **A province's demand for a good** = the people of each class that wants it × the good's rate × the prosperity multiplier × the price factor.
- **Crossovers:** each class reaches one step up when prosperous, never two. Peasants in a Prosperous or richer province want a little of the burghers' goods; burghers in a Rich or Opulent province want a little of the nobles'. Peasants never want silk.
- **The rates** are set at launch from the campaign's own start (world production of each good against the world's population of the classes that want it): staples about level, everyday goods a little short, luxuries two to three times short.
- **The price factor:** the base price divided by the world price. Silk at 25% above base is wanted at 0.8 of the amount; at double, half. Rich and Opulent provinces feel half the effect (0.9 and 0.75). Staples ignore price. When late-game demand outruns supply, prices rise and only the richest provinces keep buying; as the others drop out, demand falls and stops prices rising for ever.
- **Buildings** add their own need for their inputs (a smithy, iron; a tailor, cloth).
- Later details: rice in place of grain where rice is grown, a substitute for wine in Muslim realms, and less need for timber in hot climates.

### Supply, imports and exports

- **For each good, each turn:** balance = what the realm makes - what it needs. Above zero is a surplus, offered for export; below zero is a shortfall, filled from trading partners that have the good on offer. A realm never imports and exports the same good.
- **States:** No access (none made or imported), Partial (part of the demand met), Fulfilled (all of it met; any surplus is exported). There is no "Enough".
- **Fulfilled** is the only state with a bonus (each good's own, as the surplus bonuses now). Once Fulfilled, a good stays so until supply falls below 95% of demand, so the bonus does not flicker.
- **Shortages cost something only for staples,** which anyone can make: grain (or rice), wool and timber. A small penalty at Partial and a full one at No access: public order and growth in the provinces that go without.
- **Buildings that need a good** follow the game's own rule (it must be made or imported); the script no longer hides buildings for deficits.

### Prices

One world price per good, from world supply against world demand. It sets what a good is worth (and so what trade earns) and moves demand through the price factor. An isolated realm's unmet wants do not raise it: nobody will sell to it, whatever it would pay.

### Customs, the crown and the merchants

- **One rate, both directions.** Each realm taxes goods as they cross its border, out and in, at its trade tax setting. A trade therefore pays the exporter's customs and then the importer's; at most 40% each, so the merchants always keep at least 20% and trade never stops.

  | Trade tax | Customs | Public order |
  |---|---|---|
  | Low | 10% | +1 |
  | Normal | 20% | none |
  | High | 30% | -1 |
  | Very high | 40% | -2 |

  The prosperity effect needs no line of its own: the lower the customs, the larger the merchants' share and the faster prosperity grows.
- **The merchants' share** (the value less both realms' customs) is split half to each realm: the exporter's half to the provinces that made the goods (not the port they left through), the importer's half to the provinces whose demand they filled. Both ends of a trade grow richer.
- **Example:** 300 florins of goods, both realms on Normal: the exporting crown takes 60, the importing crown 60, and the merchants' 180 goes 90 to each realm's provinces.
- **Port and technology trade bonuses are new money,** an efficiency, paid to the crown on top of its customs. They do not come from the merchants, do not count toward the 40% cap and do not touch public order or prosperity. With +15% from ports and technologies on Low, a realm takes 25% of its trade and keeps Low's public order and fast prosperity growth.
- **The AI** chooses its trade tax by character and circumstance: merchant realms low, realms at war high.

### How the money is paid

- The crown's customs, and its port and technology bonuses, are paid each turn as a game effect, so the forecast shows them.
- The game's own trade income is switched off with the game's own trade effect (`att_effect_economy_trade_tariff_mod`), so nothing is paid twice.
- Estates add wealth to their region as game effects; the game taxes it at the realm's rate and shows it in the province panel's Wealth Breakdown and the forecast. The script's land tax payment on estates ends.

### Hordes (agreed 24 December 2026)

A horde has no provinces and does not trade, so it lives by a store of goods in its wagons. **Built in 1.0.22:** staples used every turn, gifts for the chiefs, herds, raiding, sacking and razing, room by the camps' size, and the store passing to the realm a horde founds. **Decided (24 December 2026):** goods only give a horde bonuses; going without them costs it nothing (1.0.23). The changelog has the figures. **Built in 1.0.26 and 1.0.27:** horse breeders, herders and hunters; gatherers; merchants from the market tents, who buy for the wagons. **Built in 1.0.28:** whole numbers, a use of its own for every good, no cavalry without horses, captives, and a sacked town given to a subject. **Decided (25 December 2026):** hordes do not trade with each other, and their merchants do not buy in other hordes' camps. **Built in 1.0.29:** tribute, with subject realms sending a tenth of what they make each turn, as the princes of the Rus' did to the Golden Horde.

### What stays and what goes

- **Stays:** the estates; the merchants and trade nodes (a node's good is added to the realm's production at the capital); the Market panel, which becomes a ledger: each good made, needed, imported or exported, its state and its price.
- **Goes:** coinage, inflation and deflation; the old trade tax tabs' crown and merchant shares, land tax on trade and tariffs; "Enough"; hiding buildings for deficits; every payment made by script.

### To check before building

1. The game's trade effect can switch its own trade income off entirely, port and technology bonuses included.
2. An effect that pays a set amount each turn shows in the forecast.
3. MK1212's population by class can be read for every province, and every realm's land tax setting.
4. The prosperity icon can sit beside public order on the province panel.

## Requests to schedule (19 December 2026)

- **The West African node's goods.** Built in 1.0.36, as ivory. It brought salt; when the goods menu grows (ivory, pearls, coral and the like), it should bring one of those instead.
- **Caravan Master as a character trait.** Built in 1.0.29.
- **Prosperity on the map (looked into).** The map's overviews (wealth, fertility, food, religion) are drawn by the game from its own data, and a script cannot add one. Prosperity stays on the Province strip and in the rankings.

## Noted from testing (20 December 2026)

- **Ivory.** Built in 1.0.36. The Ethiopian region names ivory as its trade good, but ivory cannot yet be traded there: it comes only from the trade nodes. A region that names it should make it.
- **The AI and agents.** The AI rarely recruits agents of any kind; in the Sicily test the player had the only merchants. Possibly MK1212's own AI settings. Belongs with v1.2, AI behaviour.
- **The priest mission (1.0.4).** The Pope's request to recruit a priest was not recognised when one was recruited. MK1212's mission data asks for any priest (the agent type `dignitary`), as the base game does, and its scripts leave new priests alone, so the cause lies in the game itself. From 1.0.4 State of the Realm marks the request done when a priest the realm did not have appears, and logs every change in the player's papal favour with MK1212's reason.
- **Trade across partners.** State of the Realm sells a surplus in equal shares to every partner without one, and its tooltips show each partner's share. The partner figures in the game's own Trade & Finance screen come from the game's trade, which spreads value by its own rules; a script cannot direct it.
- **Leather as a good of its own.** Now planned with hides, under Broader chains in v0.2.
- **Blank construction pictures.** Built in 1.0.30. The blank cards were State of the Realm's own workshops, among the Water Mill's choices, which asked for pictures by the wrong names. MK1212's own pictures are all present and all different. The Brickmaker's picture is present too, and that building has been closed to construction since 1.0.1.

## v0.9 — Class taxation and revolts

**On hold (19 December 2026).** The game taxes a province's wealth, not its classes, so per-class rates and per-class revolts would mean rewiring how the game raises tax, and would take State of the Realm further from MK1212 than the core submod should go. The next work is v1.0, governance.

Separate tax rates per population class, after Empire Total War, set through the panel framework. Feasible: per-class growth already exists in MK1212's tables, so tax rates become another growth factor plus an income bundle.

- **Rates shape growth:** lower tax on a class raises its growth; higher tax raises income and lowers its growth.
- **Factions play differently.** The Swiss, already weak in nobles and noble units, can tax nobility hard at little cost. A faction built on noble cavalry keeps noble tax low. Slaves can be untaxed by rule while nobility is taxed.
- **Linked classes:** a change to one class can move another, e.g. lighter noble tax raising noble growth and, through noble estates, slave numbers.

### Trade tax on the burghers

Once taxes are split by class (nobles, burghers, peasants; slaves and tribesmen untaxed), the trade tax becomes a tax on the burghers: a high rate lowers their happiness and growth, a low rate raises them. Until then the trade tax affects only trade volume and wealth.

### Class revolts

Revolts differ by class, as in Empire. A noble revolt, a burgher revolt and a peasant revolt spawn different armies and lead to different outcomes. Feasible: `create_force` spawns armies from unit lists, and MK1212 already uses it seven times.

## v1.0 — Governance

Every faction runs the same politics today: a ruling family, rival nobles, candidates. A republic, a Mamluk sultanate, a caliphate, the Swiss Confederacy, a French monarchy and a holy order all play identically, and late-game discontent always ends in a small civil war crushed in a turn. This version adds a faction-specific governance layer on top of the engine's politics.

Feasible on the HRE panel pattern, MK1212's best-proven template: persistent state, a custom panel, turn-end ticks, effects through bundles. The engine's family tree, loyalty and civil war stay underneath and cannot be replaced.

**Revised 19 December 2026.** Step 1, decrees for hereditary realms, is built in 1.0.0 (20 December 2026), step 2, the civil war threshold, in 1.0.4, and step 3, elective succession, in 1.0.5 (both 21 December 2026); the rest is not built yet.

### What the game already does

- **Power** combines dominion (the ruling family's share of influence) and control (intrigues and events). It has nine levels, and the engine applies one bundle per level. The lowest gives loyalty -2, tax -16%, army integrity -4, public order +4 and growth +8; the middle gives loyalty +2; the highest gives loyalty -2, tax +4%, integrity +4, public order -4 and growth -8. MK1212's six republics (Venice, Genoa, Pisa, Milan, Bologna, Schwyz) have their own reversed table: low power brings up to +25% wealth from commerce and industry.
- **Loyalty** is per character and moves with power, offices, heirship, marriage, adoption and success in the field. At 0 the character defects, and one defection starts a civil war.
- **MK1212** adds the Holy Roman Empire (imperial authority, decrees, reforms, elections), the Papacy (favour, the College of Cardinals, crusades), a Decisions panel and war weariness.
- **Script can** read loyalty and influence, see a new ruler take power, apply bundles to a realm or its armies, add traits, move control through the game's own "Control: due to recent events" effect, trigger dilemmas, raise armies, hand regions to another faction, and put an elected character on the throne as the College of Cardinals does (a new character with the winner's name and age is made heir, then the old ruler and the winner's original character are removed; traits and skills are lost).
- **Script cannot** choose the heir, set loyalty or power directly, read the power level, start a civil war directly, or move a character across the map.

### Government families

Each family shares one structure; each government type within it has its own decrees, and later releases can set them further apart.

| Family | Types | Succession |
| --- | --- | --- |
| Hereditary | Feudal monarchies, sultanates | The engine's own, as now |
| Elective | Merchant republics, military orders, slave dynasties (Mamluks, Ghurids) | The nobles elect a successor from a limited pool of the realm's nobles, governors and generals, and the player sways the electors; the College of Cardinals is the template |
| Steppe | Khanates | The five closest grown men of the khans' line, bastards included, are candidates, and the nobles decide after two turns under a regent; the player backs one man, bribes for him and has rivals murdered, and the rivals do the same. If he seats his own man against the nobles' choice, the man they chose and his backers turn disloyal |

Not yet placed in a family: the Swiss Confederacy.

**Elective succession, built in 1.0.5.** Venice (the Doge, the Great Council's 41 electors), Genoa, Pisa, Milan, Bologna and Florence (a Consul and the Council's 25), Novgorod (the Posadnik and the Veche's 31), the Teutonic Order and the Hospitallers (a Grand Master and the Chapter's 13), the Mamluks and the Ghurids (a Sultan and the emirs' 12). At the ruler's death the seat falls vacant; the game's heir acts for a turn; at the start of the next the electors vote by lot among the four most eminent nobles, in proportion to each man's support (influence, rank, years and loyalty, weighed by the kind of realm). The player canvasses from the Election panel (support +50%, up to three times an election; tax -10% for 5 turns each), built from 1.0.6 as the College's Conclave panel; a ruler who dies between turns leaves the realm its next turn to canvass, and the vote comes at the start of the turn after. The elected is seated as the College seats a Pope, his traits and rank carried over where the game allows; the acting ruler returns to the council. Not built: the electors' own politics (parties, the ruling family's share of the council), patronage of the families as a money sink, and the election's effect on the losers' loyalty.

### Decrees

- **Realm decrees** last until revoked; **ruler decrees** end with the ruler's life.
- A decree costs something, not always money: gold, control, the ruler's influence, the nobles' loyalty, or a lasting limit.
- Either the player or the nobility can revoke one. When the nobles are strong, an event demands that the ruler revoke a decree or grant a charter.
- **Charters.** When civil war is close, the ruler can grant one, as with Magna Carta: loyalty for every noble, and a permanent realm decree that lowers how much power the dynasty can wield. Script cannot read the power level, so the charter lowers control and softens what high power gives rather than setting a hard cap. Revoking it after the granting ruler dies is possible and very costly.
- **HRE members** get these decrees as well as the HRE's own. Later, a member's decrees that strengthen its own dynasty could weaken imperial authority.
- **Decided (20 December 2026):** decrees are paid in power. Enacting one lowers control and the ruler's influence for 10 turns, so a realm has reason to raise its power before it enacts, instead of sitting in the middle tiers. Some also cost the crown's outlay as lower tax for 5 turns: the game ignores a script's taking gold from the treasury.
- **Where (decided 20 December 2026):** in the Faction panel's Family tab, beside the Power bar.

### Civil wars

A civil war needs a share of the nobles (30% to 40%) to be disloyal together, not one. While fewer are disloyal, a realm-wide loyalty buffer keeps any single noble from reaching zero; once the share is reached, the buffer lifts and several defect at once, and the regions their governors hold go with them. Civil wars become rarer and larger. Before that point, discontent goes into faction-appropriate events, decisions and dilemmas: concessions, bribes, exile, purges and charters.

**Built in 1.0.4.** The game lets a noble at loyalty 2 or less defect (MK1212: 15% a turn at 2, 35% at 1, surely at 0). While fewer than a third of a realm's nobles are at 2 or less (the oaths not counted), the Oaths of Fealty bundle gives every noble the loyalty that keeps the least loyal at 3 (+1 to +5, set at the start of the realm's turn). At a third the bundle comes off and the disloyal are left to the game's chances together; it returns once fewer than a quarter are disloyal. The player is warned one noble short of the threshold, and told when the oaths break and when they hold again. Not built: governors' regions going over with them (the game's own civil war decides what the rebels take).

### Money sinks

Late-game money stops mattering, so governance gives it uses:

- **Loyalty, by government type:** a fief or iqta (a noble takes an estate's income in return for loyalty), patronage of the families in a republic, bribes to electors, gifts to the khan's nobles.
- **Decrees:** some cost gold; others cost control, influence or loyalty.
- **Loans from the realm's Banking House:** a Treasury section in the Market panel; one loan at a time, its size set by the bank's tier, repaid automatically over ten turns with interest that falls as the tier rises; early repayment saves interest; a missed payment costs control and the nobles' loyalty. **Built in 1.0.15 (agreed 23 December 2026), as:** a Loans button in the top bar; loans from the Banking House (up to 1, 1.5, 2 or 3 turns of the realm's wealth by its tier, at 2%, 1.5%, 1.25% or 1% a turn) and from the Jewish communities (half a turn for each of tier III or IV, up to 2, at 2.5% less 0.1% for each community, not below 1.5%); two from each; a term of 5 to 20 turns; public order -1 in every province for each loan; a missed instalment owed with a tenth more, public order -1 more, no new loans until paid; AI realms at war and short of money borrow.
- **Mercenary companies**, below.
- Gifts to the Church are left to MK1212's College of Cardinals update.

### Suggested order

1. Decrees, realm and ruler, for hereditary realms first, charters included
2. The civil war threshold
3. Elective succession
4. Steppe succession
5. Money sinks and loans
6. Mercenary companies

### Mercenary companies

Distinct from today's single mercenary units drawn from the foreigner pool. A company is a ready-made army of 8 to 14 units, hired as a whole under contract and expensive to keep, after the free companies of the period: the Catalan Company, the White Company, the Great Company and others. Companies appear in regions over time and may turn on an employer who stops paying. Feasible: `create_force` spawns a whole army from a unit list, and MK1212 already uses it seven times.

**Built in 1.0.13 (agreed 23 December 2026).** Player and AI realms hire. A company that is not paid (the treasury below zero at the start of the employer's turn) leaves on that first turn and is offered to the employer's enemies for the same fee; unsold, it disbands and is on offer again the following turn. A player may instead promise it a city to sack within two turns, the loot all its own. Companies never become rebels and do not suffer bankruptcy attrition. No limit per realm, but a company can be hired only in its own lands; the lands of each company are to be reviewed with the first companies in play. **Changed in 1.0.14:** no region need be held; an army standing in a company's lands, the realm's own or an enemy's, hires it, from a button beside Mercenaries in the army panel, and it musters beside that army.

## v1.1 — Religion and local traditions

Religion in each province is a points total: local traditions, buildings, agents, edicts, research and global effects each add influence, and each religion's share of the total sets the province's makeup. A tier 4 cathedral gives about 10; Rome carries a fixed local tradition of 10.

The problem is that local traditions are permanent. Castile completes the Reconquista and still cannot make southern Iberia fully Catholic, because Sunni local traditions keep producing influence forever. A Zoroastrian Ghurid empire holds provinces for 200 years without ever creating a single Zoroastrian tradition. In Medieval 2, conversion over time was fully dynamic.

### Earned traditions

**Built in 1.0.31**, a step every ten turns, with 75% of the people as the measure (80% until 1.0.32).

- **Traditions grow.** A religion that holds the majority of a province for a sustained period earns a local tradition there, growing in graded steps.
- **Traditions fade.** A tradition whose religion has lost its majority slowly declines.
- **Holy sites stay fixed.** Palestine (Jerusalem), Mecca, Rome, Constantinople and Alexandria (Coptic) keep permanent traditions. The list is open for discussion.

### Missions, not a conversion button

Surplus money can fund a mission in a province, which strengthens a priest stationed there or works at half strength without one. Priests stay central; money supplements them rather than replacing them.

**Feasibility:** open. Local traditions are a database table (region, religion, points), so removing or reducing them everywhere except holy sites is plain data. That table is static, so earned traditions that grow over time are applied by script as province-scoped conversion bundles in graded steps. MK1212's Sunni Islam uses the vanilla key att\_rel\_semitic\_paganism, which any new rows must respect.

### Heretics and rogue preachers

From Medieval 2: in religiously divided provinces, rogue preachers can appear and push influence toward minority or unorthodox faiths. Religions that are in the game but almost never seen (Christian and Islamic heresies, Greco-Roman paganism, Manichaeism, Zoroastrianism) get a way to surface, and new ones such as the Druze or Karaite Judaism become possible. Priests gain a further role: confronting and trying heretics.

**Feasibility:** new religions are data, as MK1212 did for Cathars and Bogomils. Preachers are agents spawned by script for a rebel faction, since new agent types are closed; whether such an agent spreads its own religion, and how priests act against it, is to be confirmed.

## v1.2 — AI behaviour and regional events

### Contiguous expansion

The AI expands opportunistically into regions nowhere near its home: Croatia striking into the Donbas, scattered patchworks across Iberia and North Africa. The AI keeps its current attitude to the player; this only changes where it chooses to expand. **Built in 1.0.30.**

- **War declaration control:** each turn, script stops an AI faction declaring war on factions it does not border by land or nearby sea. Naval powers can still expand overseas. MK1212 already calls `force_diplomacy` 52 times, and its own challenge mode already uses it to lock factions in or out of war. Region adjacency is readable from script; connection to the capital has no binding, so a short search outward from the capital across owned regions works it out, cached once per turn.
- **Disconnected regions cost more:** an upkeep or public order penalty for regions not connected to the capital, applied to everyone, discourages patchwork empires.

Not airtight: a war with a neighbour that owns distant regions can still pull the AI far from home.

### Passive factions

Sweden, Ireland and Scotland rarely act. Which personality a faction starts with lives in the campaign's starting file, which State of the Realm can read and change since 1.0.17. Script can also set a faction's personality directly on turn 1 (force\_change\_cai\_faction\_personality, which MK1212 already uses five times), and aggression, expansion stance and capture behaviour are all personality data. Giving these factions a more active personality is open. Goals then give them something to pursue.

### Regional unification events

The Reconquista pattern repeated elsewhere: a Kalmar Union for the Scandinavian crowns, Rus' unification, Irish high kingship, Scottish independence, an Italian league. A territorial condition triggers a historic payoff, and passive factions gain a reason to move. The MK1212 team is already working in this area, so this comes last and should be coordinated with them. The Reconquista is a confirmed template: its script only detects completion and flips a mission, while the rewards are mission payload data. Roughly 60 lines of script and four data rows per event.

## Decrees for republics

Built in 1.0.18: a republic such as Venice has laws of its own in place of a kingdom's decrees (its council, the statutes, the Arsenal and the convoys or the guilds and the contado, forced loans, the militia, free fairs), decrees of its ruler, and a concord of its houses in place of a charter. The changelog has their terms. **Built in 1.0.29:** decrees of their own for the military orders, the slave dynasties, the sultanates, the steppe, the empires of the Romans and the princes of the Rus', and gifts to the nobles in every government. The Papacy uses a kingdom's. The AI issues decrees too.

## v1.3 — Religious flavour

**Built in 1.0.15 (agreed 23 December 2026).** The design agreed in chat replaces the tables below: three saints for each of the 43 Christian realms one can play, with no dates and no heartlands; one effect each from a menu of thirteen (public order, faith, growth, learning, probity, health, charity, markets, seafarers, crafts, valour, veterans, bulwark), growing by tier; one great work a realm. The Sunni schools on the mosque line, the Sufi orders (Qadiriyya, Suhrawardiyya, Rifa'iyya, Yasawiyya, Kubrawiyya, Shadhiliyya, Mevlevi, Badawiyya, Bektashi) on the khanqah estate; Shia, Ibadi, monastic and minor-faith branches in the settlement and in the estates; the Jewish Quarter as a civic chain with three branches. Monasteries and khanqahs are estates (since 0.8), so their orders grow there.

The last planned release turns each faith's generic tree into choices with a history: which saint a church is dedicated to, which order runs a monastery, which school teaches in a madrasa, which god a temple serves. Options differ by faction and region, and some only appear as history produces them. Effects stay small: they flavour a build, never decide it.

### Patron saints (Catholic and Orthodox)

Each faction gets two or three patron saints, each with a slight bonus. A saint is either a dedication of a church branch or a dedication of the province (see the last subsection).

| Faction | Saint | Bonus |
| --- | --- | --- |
| England | St Anselm | Civic research rate |
| England | St George | Public order |
| England | St Crispin | Morale for units recruited in the province |
| Castile and León | Santiago (St James) | Morale against Muslim factions |
| France | St Denis | Public order in the capital's province |
| Hungary | St Stephen | Administration: lower corruption |
| Bohemia | St Wenceslas | Morale for units recruited in the province |
| Venice | St Mark | Sea trade income |
| Serbia | St Sava (from his death in 1236) | Religious conversion |

Saints canonised during the campaign arrive when they were canonised: St Stanislaus for Poland in 1253, St Louis for France in 1297.

### Monastic orders and nunneries (Catholic)

A monastery branch asks which order runs it, and the choices grow with time.

| Order | Available | Bonus |
| --- | --- | --- |
| Benedictines | From 1212 | Research rate |
| Cistercians | From 1212 | Farm wealth (they ran granges) |
| Carthusians | From 1212 | Public order |
| Franciscans | Early (rule approved 1223) | Public order in large settlements, lower squalor |
| Dominicans | Early (founded 1216) | Conversion; resistance to heresy |
| Augustinian Friars | From 1244 | Research rate in cities |
| Carmelites | From the 1240s in the West | Public order |
| Jesuits | From 1540, if the campaign reaches it | Research and conversion |

Nunneries mirror them: Poor Clares (founded 1212), Cistercian nuns and, in the Low Countries and the Rhineland, Beguine houses, with growth and public-order bonuses.

### Islam: schools of law, Shia branches and Sufi orders

The madrasa asks which of the four Sunni schools of law it teaches; regions lean to the school they historically followed.

| School | Heartland in 1212 | Bonus |
| --- | --- | --- |
| Hanafi | Anatolia, Iraq, Central Asia | Administration: lower corruption |
| Maliki | Maghreb and al-Andalus | Public order |
| Shafi'i | Egypt and Syria (the Ayyubids) | Research rate |
| Hanbali | Pockets in Baghdad and Damascus | Religious conversion |

Shia factions choose among Twelver (Imami), Ismaili (Nizari, until Alamut falls in 1256) and Zaydi (Yemen) institutions. The Khanqah branch, already Sufi in spirit, chooses a Sufi order: Qadiriyya and Suhrawardiyya from the start, then Shadhiliyya (mid-13th century), Mevlevi (after Rumi's death in 1273) and Naqshbandi (14th century). Dynasties differ in what they can choose, so the Abbasids, Ayyubids and Almohads each get their own set.

### Other faiths

- **Baltic pagans:** temples to Perkūnas, or to Dievas, Žemyna or the Prussian gods Patrimpas and Pikuolis, each with its own bonus.
- **Orthodox:** patron saints as for Catholics, for example St Demetrios and St George for the Byzantine successor states, and St Nino for Georgia.
- **Tengrism, Judaism and Zoroastrianism:** a smaller set each, scoped once the main faiths are done.

### Branch or province

Two ways to deliver these, decided when the release is designed in detail. Orders and schools fit as **branches of the religious tree**, since they are institutions you build; the Khanqah branch is the model. Patron saints fit better as a **province dedication**, chosen once per province in the v0.8 panel and applied as an effect bundle, so a saint shapes a whole province rather than one building. Emergent options unlock by date or by technology.

**Feasibility:** branches are data, as in v0.2 and v0.3. Options limited to one faction need a per-faction restriction, which Attila's scripting supports: the per-faction building restriction call, proven by the great-work limit in 0.3.8. Province dedications are script plus the v0.8 panel.

### Monasteries move to the province

Monasteries and nunneries belong in the countryside, so the abbey line leaves the settlement and becomes a province estate (v0.8), where the order chosen above runs it. The settlement keeps two religious lines: the cathedral line, and the military orders, which need a town's centralisation. A province can then hold both, so conversion power in a province rises well above the base game's.

**Balance:** to keep religion a live problem, unrest from a non-state religion rises in step. Factions convert faster, but a province that is not yet converted is harder to hold. The size of both changes is set together, in play.

## Extras (after v1.3)

Lower-priority additions after v1.2, to be ordered as the earlier versions land.

- **Research after the tree is complete.** By around 1450 everything is researched and research buildings lose their purpose. Options: research feeds great works or administrative capacity; research is lent or traded to other factions as a diplomatic currency (after Empire); a long chain of late technologies. Extra governors were considered and judged weak, since governors matter most early. Unresolved.
- **More historical events.** Variety on top of what MK1212 already has; candidates to be listed.
- **Coalitions.** Partly covered by the Imperium diplomatic penalty; a stronger version may fit v1.0.
- **Overextension.** Pressure from every province beyond a capacity threshold. May overlap with Imperium; to be checked.

## Paused: settlement tiers 5 and 6

Paused on 16 December 2026: the other updates may be enough once calibrated. To be discussed at the end of the roadmap.

### Settlement tiers 5 and 6 (to discuss)

The 4-tier cap is a data convention, not an engine limit: 47 chains already ship five levels. Tiers 5 and 6 (hamlet to great city, as in earlier Medieval titles) add `building_levels` rows that reuse tier 4 art. They give a longer sense of progress and can be tied to research slots and population thresholds.

**Caveat:** a tier 5 city looks identical to tier 4 on the campaign and battle maps until an artist adds visuals.

### Population loss after a sack (to discuss)

Sacking already removes 20% of each class. The original idea (falling below a tier's threshold demotes the settlement) cannot be done directly; see Not feasible. Workable versions:

- **Upgrade lock (preferred):** a settlement below its tier's threshold cannot upgrade anything and suffers an effect bundle until population recovers.
- **Destroy and rebuild:** destroy the top building and let the player rebuild at the lower level. Harsh, and costs construction time.

## Design decisions

Questions settled during planning, recorded so contributors know why things are built this way.

- **Slaves count toward province population.** They feed density, squalor and recruitment like every class. Slave-specific effects key off their share of the population to avoid double penalties.
- **AI recruitment manpower stays player-only**, as MK1212 designed it. Considered for slave-gated units and rejected: the AI is already limited by money.
- **Building resource requirements are faction-wide**, met by production or import.
- **Population drives growth by write-back**, not full replacement: script converts population growth into an engine growth bundle each turn, leaving upstream's \~440 growth rows untouched.
- **New goods are building-produced**, not placed on the map, so the compressed startpos is never edited. Raw goods move to province estates in v0.8.
- **Manufactured goods are split** into distinct goods (cloth, fustian, metalware, ornaments, carpets, paper, lustreware, soap).
- **Industry is open to every culture** (agreed 16 December 2026, built in 0.6.4): any realm can build any workshop branch and run it on imported inputs; only raw goods are tied to the map. The Local and Export variants are closed to new building.
- **Engine trade makes money; the goods model decides effects** (see Design principles).
- **Distribution is GitHub, not Steam Workshop.** Campaigns started with the submod will not load without it.

## Not feasible

Short notes on what cannot be built, so the ideas are not lost.

1. **New art** (unit models, icons, UI art, settlement visuals): needs CA's assembly kit, unavailable on macOS. Placeholders reuse existing files.
2. **New agent types or agent actions:** the engine's 7 types and 48 actions are hardcoded in UI and AI. Merchants are a reskinned dignitary.
3. **Real trade routes between unconnected factions:** `force_make_trade_agreement` is documented as doing nothing when no route exists. Caravan contracts are simulated instead.
4. **Reading goods quantities:** no script accessor for production, exports or stockpiles. The goods model estimates them from buildings.
5. **Stepping a building down one tier:** no binding exists; only destroy or raze. Sack consequences use an upgrade lock instead.
6. **Buildings outside the settlement:** Attila has no province-level slots. Estates approximate it with effect bundles.
7. **Replacing the engine's politics** (family tree, loyalty, civil war): engine-side. Governance is a layer on top.
8. **One building per faction in data:** the engine limit is per settlement. Enforced by script instead.
9. **Changing a region's map resource:** lives in a compressed startpos with no decoder yet. New goods are building-produced, as MK1212 does.
