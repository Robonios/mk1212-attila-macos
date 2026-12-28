# Changelog

## 1.0.46 — 28 December 2026

- **Fixed: trade income after loading a save, which 1.0.45 did not restore.** The game hands a script each saved value only once. 1.0.45 asked for one of them a second time, got nothing, took every loaded save for a new campaign and left trade as it was. The trade the load left out is now made up as 1.0.45 intended.
- **Anything the trade modifier cannot make up is paid in.** If the game's trade figure still falls short of what it was before the save, the difference goes to the treasury at the start of the player's next turn. The income shown in the meantime is the lower one.

## 1.0.45 — 28 December 2026

- **Fixed: trade income after loading a save.** 1.0.44 brought back the food, wealth and squalor a load left out, but not trade, which could be most of the realm's income. The game fills its list of what each province sells only as a campaign loads, before the provinces' effects are in, and at each new round, and no script can make it do so in between. The realm's trade is now saved with the campaign. After a load, whatever is missing is made up on trade income until the player's next turn, when the game counts it in full itself. Saves from before this version use the trade figure the rankings kept for the turn.
- **The Townships of Abraham stand in Jerusalem's religious slot**, no longer in a slot of their own, and that last slot is farmland again. Existing campaigns move them over, along with any building work. Where another religious estate already has the slot, both stay. A realm of the Abrahamic faiths cannot turn them into another religious estate, just as it cannot pull them down.

## 1.0.44 — 27 December 2026

- **Fixed: a crash during another realm's turn, when it elected its ruler** (since 1.0.5). The elected man's traits are copied to his new character. The game records a trait from a man's first point in it, but gives it no level until he has enough points, and it crashes if asked for the level before then. State of the Realm no longer asks. Seen when Pisa elected a consul after the last had died.
- **Fixed: loading a save cost the player a turn's income.** After a load the game does not count the effects set on the player's provinces, such as estates and the food of their farms, until the player's next turn starts. The turn after each load was therefore reckoned without them, and could end in a food shortage, a loss or bankruptcy. They are now counted again as soon as the save has loaded.
- An elected ruler's traits now show on his new character. Most were given too few points to count. A trait whose first level needs two or more points is carried over at its first level, because the game has no safe way to say how high it was.

## 1.0.43 — 27 December 2026

- **Fixed: some saves crashed the game as they loaded** (since 1.0.29). A save holding the decrees of a realm whose government follows its faith, such as Sicily, had that government worked out while the save was read. The game has no world at that point, and asking it for a realm crashed it. The government is now read from the save, or found once the campaign is up. Nothing is wrong with the saves themselves: those that crashed now load.

## 1.0.42 — 27 December 2026

- **Cattle make more hides:** 20 at tier II, 30 at III and 40 at IV, as sheep make wool. They made 10, 20 and 30. Tier I is still the common Farm, with 5 grain and no hides. It applies to a save under way.

## 1.0.41 — 26 December 2026

- **A request to recruit a priest is met by a priest from any province.** The game drew up each request for one of the realm's regions, picked at random, and counted only a priest recruited there. It never said which region, so most requests ran out with the priest standing by. Twelve requests, one for each faith that can receive one, now name no region.
- **A request to build a church is met by a religious estate.** 0.8.14 and 1.0.4 meant to close these requests by script, but the game accepts that only for a script's own missions, so neither ever worked. The script now takes the request down and gives its reward: the bonus for two turns, +1 papal favour for a Catholic realm, and a message.
- A request already open when its priest was recruited under an earlier version stays open. It runs out at no cost.
- The goods log keeps 400 lines a turn. It kept 400 a session, and stopped on the third turn.

## 1.0.40 — 26 December 2026

- **Fixed: the game crashed at the end of the first turn** in a campaign begun with 1.0.38 or 1.0.39. The merchants of the Golden Horde and the Ilkhanate were entered in the starting file as owning the horde's camp buildings, a line copied with the army beside them. The game crashed when the Golden Horde planned its building. The other 54 merchants were right. A campaign begun with 1.0.38 or 1.0.39 keeps the fault in its saves, so start a new one.
- The launcher now compares each merchant's entry with those of the game's own agents, and leaves the merchants out if one differs.

## 1.0.39 — 26 December 2026

- **Every trade node gives 30 of its good a turn.** The sixteen inland nodes of 1.0.31 gave 20, against the rule set in 0.8.30. The merchant's plaque, the merchant list, the tooltips and the arrival messages say 30. It applies to a save under way from its next turn.

## 1.0.38 — 26 December 2026

- **Every playable realm on the map starts a new campaign with a merchant**, whoever plays it: 56 realms. He stands a short walk from the capital, or beside its armies for the Golden Horde and the Ilkhanate, with his realm's portrait, a name of its people and the Trader and Caravaneer skills. He is written into the campaign's starting file, so no event has to send him. A campaign already begun keeps the agents it has.
- **The player's realm is no longer sent a spy and a priest** by event at the start. Neither ever came; both are for later.
- The log counts, on the first turn, how many realms have their merchant.

## 1.0.37 — 26 December 2026

- **Fixed: a new campaign's scripts stopped about eight seconds into the first turn** (1.0.35 and 1.0.36). The event that brings a realm its agents was called with one value too many. The game read the wrong ones, no agent came, and its script reader stopped, so nothing of MK1212's or this submod's ran after it. The heretics' priest was called the same way.
- **Starting agents are not solved yet.** The game hands such events to the player's realm alone, and the log has yet to show when they arrive. Every realm's agents are to come from the campaign's starting file instead.

## 1.0.36 — 26 December 2026

- **A limit to guilds of one kind.** A realm can have at most 3 guilds of each kind for every 10 provinces or part of 10: 3 with up to 10 provinces, 6 with 11 to 20, 9 with 21 to 30. It holds for the player and the AI.
  - Guilds already standing stay and can still grow, even when a realm conquers more than its limit or loses land.
  - The build menu shades a guild at its limit and shows the count. The tooltips say how many the realm has and can have.
  - The Banking House and the Explorers' Guild keep their own rule: one to a realm.
- **Ivory from Ethiopia.** The provinces of Massawa and Lalibela can build Ivory Hunters, a special resource only they have: 5, 10, 15 and 20 ivory. Massawa's stand at tier I from the start. A save under way gets them once.
- **The West African trade node brings ivory** in place of salt: 30 a turn, and is now the Ivory of Mali.

## 1.0.35 — 26 December 2026

From the 1.0.34 test. Several things of 1.0.29 to 1.0.31 had not taken effect in the game. This release corrects the causes.

- **The player's first turn.** MK1212 adds its script listeners after a new campaign's first turn has started, so everything that waits for the start of a turn began at turn 2. The merchant, the spy and the priest, the houses' terms, the holy cities' traits and the bonuses from goods now come some eight seconds into the first turn.
- **Starting agents.** Those the first event doesn't bring are sent for again, to where the realm has an army. A horde's come to its camp from the first. The game's own `create_agent` ignores the place it is given, so it is no longer used. For the computer's realms this is still unproven: the goods log counts how many have each agent on turns 2 to 4.
- **Texts.** Where MK1212 and this submod had a text of the same name, the game took MK1212's. 108 of our texts never showed, among them the Merchant's name (he was still an Assassin). They now go into MK1212's own files.
- **Jerusalem.** The Townships of Abraham stand from the start, at the second tier (Quarters of the Faiths). A save under way gets them once. If pulled down they stay down.
- **Building tree.** A button at the left of the estates' header opens a view of all that can be built in the province: a tab for each kind of slot, and each building tier by tier. What stands is framed in gold, and what needs research is shaded. Click a building to see all it gives.
- **Genoa and Pisa.** The houses are shared out evenly in place of by lot, so every house has its men. The Election panel shows the man in office first, with his house and its terms.
- **Hordes.** The camps make their goods: until now the script asked for a horde's tents by a call the game doesn't answer, and no camp had made anything since 1.0.26. There is no limit to what the wagons hold.
- **Regions for subjects.** In Diplomacy, Trade Regions, a region offered for nothing to a vassal, a tributary or an ally can always be sent. MK1212 refused gifts worth less than 1,500, and a town just resettled is worth nothing.
- **Industry.** One workshop makes each good. The linen weaver and the carpenter close everywhere. The wool weaver closes in the lands that grow cotton, and the cotton mill in the others. The smithy closes where MK1212's own workshop makes manufactured goods: the Latin, Orthodox and Slavic lands. Workshops already standing work on.
- **Trade nodes.** The tokens on the map (1.0.34) are gone. A selected merchant still shows his three nearest nodes.

## 1.0.34 — 26 December 2026

- **Each trade node's good stands on the campaign map.** A round token with the good's icon, the one the Market shows, is at the foot of the arrow at every node open to all realms (31 nodes, 23 goods). The tokens are always there, not only while a merchant is selected. The four explorers' nodes have none, as they open only to a realm with an Explorers' Guild.
- The game can draw only its own arrow for a script, whatever kind of marker is asked for, so the tokens come from the campaign map's own list of effects, the one that puts mist on its lakes. The list, the effect and the picture are made at launch from the game's and MK1212's files. If one of them is not as expected, the map stays as it was and the goods log says why.
- Not yet seen in the game: the tokens' size, brightness and height above the ground.

## 1.0.33 — 26 December 2026

- **No faith is native to a province.** In 1.0.31 and 1.0.32 the traditions of a faith that was in a province in 1212 never fell below 1, and those of a new faith never rose above 8. Now every faith's traditions can fade to nothing and grow to 10, whatever the province was in 1212. Only the holy cities' traits are fixed.

## 1.0.32 — 26 December 2026

- **Traditions move at 75% of a province's people**, not 80%. The share is looked at every tenth turn.
- `scripts/marker-export.py` now finds the game's map markers, which are effect files named `ui_vfx_*`.

## 1.0.31 — 26 December 2026

Best tested in a new campaign: the starting agents and the opening trade only come with one. A save under way loads as it is.

- **Religious traditions follow the people.** Every ten turns, where one faith holds at least 80% of a province's people, its traditions there grow by a point, up to 8, and the other faiths' fade by one: down to 1 where they were at home in 1212, else to nothing. Below 80% nothing changes. Traditions of 9 and 10 from 1212 stay while their faith keeps the province. Changes show among the Province Effects and in the log.
- **Holy cities.** Their traits are not traditions and never fade. Jerusalem (+2 each for Catholic, Orthodox, Eastern, Sunni and Jewish influence), Kiev (+5 Orthodox) and Yazd (+3 Zoroastrian) now have one, and Constantinople's gives +10 Orthodox influence. Rome, Mecca, Alexandria, Santiago and Najaf keep the ones MK1212 gave them.
- **The Townships of Abraham**, an estate in a slot of its own in the province of Jerusalem: +1 Catholic, +1 Eastern Christian, +1 Orthodox, +2 Sunni and +3 Jewish influence at every tier; religious unrest -10%, -20%, -30% and -40%; and 100, 200, 300 and 400 wealth from culture. Only a realm outside the faiths of Abraham can pull it down.
- **Thirteen more goods.**
  - Made: hides (from cattle, sheep, pigs and studs), leather, carpets, ornaments, soap and ceramics.
  - Found only at trade nodes: amber, coral, pearls, tin, sulphur, whale oil and alum.
  - Each has a value, people or buildings that want it, a bonus when Fulfilled and an icon of its own.
- **The Craftsmen's Quarter**, a building chain beside the workshop, since the building browser has room for nine branches in one: the Tanner (hides), the Potter (timber), the Soap Boiler (olive oil; not in central Europe or the Rus' lands) and the Jeweller (silver). With 45 new pictures, put together at launch from MK1212's own art.
- **The East's workshops make carpets**, from wool. They made manufactured goods, from cotton, before.
- **Sixteen trade nodes inland**, giving 20 a turn where those at the map's edges give 30: wheat south of Kiev, slaves in the Crimea, amber by Gdansk, coral by Tunis, pearls in the Gulf, tin in Cornwall, sulphur on Etna, whale oil by Pamplona, timber in Lithuania, salt in Poitou, iron at Elba, copper in Sweden, silver at Kutna Hora, gold at Kremnica, alum at Phocaea and ivory south of Ghadames.
- **Four nodes moved within reach.** Ivory and slaves by the Horn of Africa, Socotra's incense and Malabar's pepper lay too far out at sea for any merchant. They are now on the coasts by Aden, Dhofar and Oman.
- **The nearest three nodes above a selected merchant**, with each good's icon, the distance and the direction.
- **A merchant, a spy and a priest for every playable realm** at the start of a new campaign, whoever plays it.
- **Merchants learn.** One idle earns a point of experience every other turn, one in a trading town a point a turn, one at a trade node two.
- **The AI sends its merchants to trade nodes**, two to a node at most.
- **Eight commandments a realm**, where there were six: four for all, two of its people and two of its faith. 32 are new, such as Restore the Themes, Convene the Veche, Dig the Qanats, Truce of God, Divine Liturgy and Processions of Ashura; the Jizya and the Madaris, and the pairs for the rarer faiths, can now be issued.
- **Prestige counts vassals, puppets and tributaries**: 8 for each and 5 for every region it holds, where a region of the realm's own gives 4.
- **The base game's mark of a town's one special good** is gone from the map and from the settlement panel.
- **Fixed:** ivory from trade nodes never reached the game's own trade, and the priest who joins a realm that turns to a heresy could fail to come.

## 1.0.30 — 26 December 2026

- **The AI expands close to home.** An AI realm can declare war only on realms near it: those it borders, those with a town within 60 map units of its own (about 430 km), and by sea those with a port within 110. For the realms that live by the sea, such as Venice, Genoa, Norway and England, a port within 200 counts. Croatia no longer strikes into the Donbas. As a realm's borders move, the wars open to it move with them.
  - These are left alone: the player, both as attacker and as target; hordes; the Papacy; the Emperor, his rival and Sicily among themselves; a crusade's target; rebels; and every war already begun or begun by MK1212's own scripts.
  - Each turn the log says how many wars between AI realms are near and how many are far.
- **Prestige in the Rankings.** A seventh measure adds up a realm's land, people, prosperity, trade, armies, great works, the Emperor's crown and its learning: 2 for each technology known. Once a realm has learned all its tree has to teach, its schools and scholars earn it more prestige every turn, so they keep their worth. In the Rankings, the tooltip on the Prestige row lists the parts.
- **Pictures for the workshops that had none.** The Wool Weaver, Linen Weaver, Cotton Spinner, Tailor and Joiner, with their later tiers, showed as blank cards because they asked for pictures by the wrong names. They now have 57 pictures of their own, for the Latin West, the East, the Orthodox and the Rus', put together at launch from MK1212's own building art: its houses, with dyed cloth on racks, vats or timber set before them. The glassworks and the smithy now show a glassworks and a smithy in place of the raw resource's picture.

## 1.0.29 — 26 December 2026

- **Each kind of government has decrees of its own.** 73 new ones, in six sets, each with 9 to 11 realm decrees and 3 or 4 of the ruler's:
  - *Military orders* (the Teutonic Order, the Hospitallers): Statutes of the Order, such as Responsions, Knightly Guests and the General Chapter; the Kulm Law and Forced Baptism for the Teutonic Order, the Great Infirmary and the Order's Galleys for the Hospitallers.
  - *Slave dynasties* (the Mamluks, the Ghurids): the Free Halqa, the Barracks Schools and Confiscations, beside those they share with the sultanates.
  - *Sultanates* (every other Muslim realm): Mazalim Courts, Iqta Grants, the Muhtasib, Khans on the Roads and more.
  - *The steppe*, which had none: the Great Yasa, the Yam and the Keshig for the Mongol khanates; Clan Pastures and the Fathers' Custom for the Cumans, Kipchaks and Turkmen; Shares of the Spoil and Leave to Plunder for all. They work for a horde as for a settled khanate.
  - *The empires of the Romans* (Nicaea, Epirus, Trebizond): Pronoia Grants, the Akritai, the Synkletos.
  - *The princes of the Rus'*: Russkaya Pravda, the Winter Circuit, the Boyar Duma.
  Each has its own pact with its nobles in place of the Charter of Liberties. In a save, decrees in force pass into the nearest of the new ones at no cost. Kingdoms and republics keep theirs. The Papacy, which nobody plays, uses a kingdom's.
- **Gifts to the nobles.** Every government can buy loyalty outright: +2 for every noble for 10 turns, for 500 florins a noble (at least 3,000), and not again until it ends.
- **The AI issues decrees.** Each AI realm looks at its affairs once in twelve turns, from turn 6, and holds up to two realm decrees: a council or land for its nobles if they are close to defecting, a levy at war, a tax when its treasury is low, justice, trade or farms otherwise.
- **The parties of Genoa and Pisa.** As Venice has its houses, each noble belongs to a party, and the Consul's party sets the terms while he governs:
  - *Genoa*: the Doria and Spinola (ships cheaper to raise and keep), the Fieschi and Grimaldi (trade income +10%, papal favour +1 on election), each keeping the others out of favour; the Popolo (industry +10%, public order +1, every noble's loyalty -1).
  - *Pisa*: the Gherardesca (farms +10%, recruitment -10%, the others out of favour); the Visconti (sea trade +10%, upkeep -5%, the realms on the Tyrrhenian grow unfriendly); the Anziani (industry +10%, corruption -5%, every noble's loyalty -1).
- **Tribute for hordes.** Realms a horde has made its vassals send it a tenth of every good they make, at least 1 of each, as far as the wagons have use and room for it. They go short of what they send. It works both ways: a realm subject to an AI horde pays too, and its Market says how much.
- **A priest for heretics.** A realm that turns Cathar, Bogomil, Arian, Manichaean or to a Catholic heresy is joined by a priest of its new faith, by the game's own event.
- **Caravan Master is a trait** on the merchant's own character sheet, given when he wins the title.

## 1.0.28 — 25 December 2026

- **The hordes' wagons count in whole numbers.** Use was reckoned from the people in the camps, by class, at the towns' rates per head, which gave tenths. Now an army uses 1 of each good its camps can make for every 10 of its units, rounded up, and 1 of every other good a turn. Each tent's card says how many it makes a turn:

  | Tents | A turn |
  |---|---|
  | Main tent, any tier | 1 horse |
  | Herd I | 1 horse, 1 wool |
  | Horse Breeders II, III, IV | 2, 3, 4 horses |
  | Herders II, III, IV | 2, 3, 4 wool |
  | Hunters II, III, IV | 2, 3, 4 furs |
  | Gatherers I, II, III, IV | salt and timber 1, 2, 2, 3; iron 1, 1, 2, 3 |
  | Artisans' Yurts | 2 fine clothing |

- **Each good has a use of its own.** Silk and gold keep the nobles loyal (+1 each). Furs cut losses to attrition by 25%, silver cuts upkeep by 5%, fine clothing raises standing with every realm by 10, spices raise the research rate by 10%, and wine or honey raises battle morale by 3. Grain is no longer a staple, since no camp grows it: it is taken or bought, and speeds replenishment by 3%. Furs join the goods the camps make.
- **No horses, no cavalry.** While the player's horde has not the horses its armies use, it cannot recruit cavalry. Camel riders and elephants are not affected, nor are the AI's hordes.
- **Towns taken give goods worth having.** A town sacked gives 4 turns of what its province makes and 3 of each good its people have; razed, 6 turns and 6 of each. Razing never gives less than sacking.
- **Captives.** A town sacked or razed gives up all its slaves, and a tenth of its people (a fifth if it is razed). Three in four are sold at once for the goods the wagons are shortest of, 1 for every 200, as far as there is room. The rest work in the camps: from 5%, 10%, 20% and 35% of the camps' people they add 5%, 10%, 15% and 20% to herding and industry wealth, and one in twenty is lost each turn. If the horde settles, they become its realm's slaves. In settled realms, slaves work the farms and herds only, as before.
- **What a raid takes is shown.** Select a horde's general in another realm's land, and a plaque over his details says what a raid there takes, or would take. A raid takes half of what the province's estates make, and 1 of each good its people have.
- **A horde can give a sacked town to a subject.** MK1212's gift button, on the window of a town taken, works with Occupy, which a horde has no use for. For a horde it now goes with Sack: press it, choose a subject or an ally, and *Sack and grant*. Other hordes are not listed. Settled realms keep MK1212's own.
- **The Merchant is called a Merchant everywhere:** over his details, in the recruitment window, and in the event that brings one. MK1212 names its Assassin again for each realm.
- **A horde's merchant** buys up to three kinds of goods a turn in a town (4 of a good made there, 2 of one its people only have), or 10 of a trade node's goods.
- **The Volga's wax and honey** is further south, and where two trade nodes' reaches overlap, a merchant works the nearer. Its marker stood within the Fur road's reach, which won.
- **No Loans button for a horde**, which nobody lends to.

A save from an earlier version has its wagons counted again once: the camps' own goods as a new horde has them, and five for one of the rest.

## 1.0.27 — 25 December 2026

- **Hunters.** A horde's herd has a third branch at tier II, for furs (50%, 100%, 150% of what the camp uses). Its food lies between the horse breeders' and the herders' (65, 85, 110). Its army's general sees further on the campaign map (+10%, +20%, +30%), is as much harder to ambush, and has the game's Reconnaissance in battle: friendly units near him spot the enemy 10%, 30% or 50% further away for 30 seconds. MK1212 keeps that ability and gives it to nobody.
- **Gatherers.** A line of tents of their own, in four tiers, for salt, timber and iron, with a little industrial wealth.
- **Timber in the wagons**, as a sixth staple: while it lasts, the camps' buildings cost 10% less.
- **Each good from a tent.** The furs and salt that every camp made by itself in 1.0.26, the herders' furs and the smiths' iron are gone: furs come from the hunters, salt, timber and iron from the gatherers. Any camp still has half the horses and wool it uses from its own beasts.
- **Gifts bought and given in one turn count.** When merchants brought just enough silk, gold or furs for the turn, the horde used them up and its nobles' loyalty did not move, because only what was left for the next turn counted. A good used in full now counts for that turn, staples too.

## 1.0.26 — 25 December 2026

- **The hordes' herds in two.** A horde's herd (tier I) grows into one of two branches at tier II, as the game's own Huns' does:
  - *Herders*, for food (90, 120, 150), wool, and a few furs;
  - *Horse Breeders*, for horses and faster cavalry (battle speed +5%, +10%, +15%), with less food (50, 60, 75). At tier IV, cavalry recruited in that army starts with +1 experience.
- **Hordes have merchants.** They are recruited from an army with a market tent, and each tent raises the limit by one. In a foreign town at peace with the horde, a merchant buys up to three kinds of goods a turn for the wagons: those they are shortest of, up to three turns' use of each. He finds what the province makes and its people have; in a realm's capital, all that the realm makes. At a trade node he fills the wagons with its goods. The plaque over his details says what he buys.
- **What the camps make for themselves.** Horse breeders give horses, herders wool and furs, smiths a little iron, and the Artisans' Yurts fine clothing. Any camp has half the horses and wool it uses, a fifth of its furs from its hunts, and a quarter of its salt from the steppe's lakes. Each tent's card says what it adds. Grain, silk, gold, silver, spices, wine and honey still have to be taken or bought.
- **The hordes' top cavalry tents can be built.** They needed horses from trade, which a horde cannot have.

## 1.0.25 — 24 December 2026

- **The hordes' herds are back.** When the towns' farms became the provinces' estates (0.8.6), the hordes' herding tents were closed with them: they could not be built or upgraded, and those standing were marked as not available to the faction. The steppe's, the Moors' and the western hordes' herds open again, with every upgrade MK1212 gives them, for the player and the AI.
- **The wagons show each good's icon.**
- **A new campaign's hordes set out with their wagons loaded.** They stood empty until the second turn.
- The hordes' tents no longer promise Prosperity, which belongs to a province and did nothing in a camp.

## 1.0.24 — 24 December 2026

- **An election and a new general no longer block each other.** When a Doge or a khan dies at the head of an army, the game asks at once who will lead it. The Election panel opened a second later and held all input for itself, under the game's window, so neither could be answered. Now:
  - the Election panel, and the Kurultai's, hold no input: whatever else is open can always be clicked;
  - they wait while the game asks for a new general, what to do with a captured town, or about a battle, and open once that is answered;
  - if the game asks while one is open, it gives way and comes back after. The election's result does the same.
- **The estates step aside.** The province's estates and their button were drawn over an Election panel opened on the map. They hide while it is open.
- **A campaign begun as a horde hands over its farms.** At a new campaign's start, every farm, resource building and monastery in the world's towns becomes an estate of its province. That began at the player's home region, which a horde without a town does not have, so it stopped there: no province in the world had an estate, and raids found none to rob. It now works for a horde. A campaign already begun as a horde is put right the first time it is loaded, up to turn 20.

## 1.0.23 — 24 December 2026

- **A horde loses nothing for want of goods.** Each staple still gives its bonus while it lasts, and gifts still keep the chiefs loyal, but going without no longer costs replenishment or integrity. Goods are scarce as the campaign begins, and the penalties of 1.0.22 fell hardest then.

## 1.0.22 — 24 December 2026

- **The hordes' wagons.** The goods of the world passed the hordes by: a realm without land had no needs, no shortages and no bonuses. The Ulus of Jochi and the Ulus of Tolui, any other realm that becomes a horde, and the player if he leads one, now carry a store of goods, by the same rules.
  - *Used every turn,* by the size of the armies. Five staples each give a bonus while they last: grain (replenishment +3%), salt (integrity +1), iron (recruitment costs -10%), horses (armies' movement range +5%) and wool (horde growth +1). Without them the armies lose replenishment (-2% to -6%) and integrity (-1 to -3); grain counts double.
  - *Gifts for the chiefs:* silk, fine clothing, furs, gold, silver, spices, wine and honey. One kind held gives the nobles' loyalty +1, three +2, six +3. A Muslim khan keeps no wine.
  - *Herds* give horses and wool, more with the camps' herding tents.
  - *Raiding* gives the half of the estates' goods that a raided province loses, a tenth of what its people use, and a turn's goods of each estate damaged, every turn.
  - *Sacking or looting* a town gives four turns of what its province makes and its people use; razing it, six; occupying it, nothing.
  - *Room:* the wagons hold 11 to 20 turns of each good, by the camps' main tents. The horde takes only what it can use. A new horde sets out with eight turns of the staples.
  - *Settling:* what is left meets whatever need the new realm's trade does not, until it is gone.
  - *The Market button* opens the wagons' window while the player's realm is a horde.

## 1.0.21 — 24 December 2026

- **Decrees cost far less control.** The game adds *Control: due to recent events* to the family's control at every turn's start, not once, so a realm decree's -4 for 10 turns took 40 points. The costs are now given in all, and are:
  - a realm decree or a law: control -10, over 10 turns (it took 40);
  - a ruler's decree: control -5, over 5 turns (it took 20);
  - revoking either: control -5, over 5 turns (it took 10);
  - the Charter of Liberties and the Concord of the houses: control -20, over 10 turns, and nothing after (they took 4 a turn for good). Breaking them: control -30, over 10 turns (it took 60);
  - the Oath of Office: control -10, over 5 turns, and nothing after (it took 3 a turn while it held).
- **Iron Hand and the Night Watch** give control +1 a turn (they gave 3 a turn).
- **The ruler's influence cost works.** It never reached him: a realm's bundle gives characters only effects of a realm-wide scope. Hidden traits do it now, as they do a khan's grace period. A realm decree or a law costs influence -20, over 10 turns; a ruler's decree -10, over 5; the Royal Council, the Great Council and their like -1 a turn. A new ruler bears what is still being paid.
- **In a save,** decrees in force take the new terms at once, and a charter or concord already granted stops costing control.
- **In the log:** the player's ruler's influence, each turn, and what the decrees take of it.

## 1.0.20 — 24 December 2026

- **Five claimants at most.** When a khan dies, the five closest grown men of his line claim the throne: his sons first, then his brothers, his grandsons and nephews, his uncles, and his cousins; support decides between equals. They are fixed at his death. No one else of the line can be murdered, and no one takes a dead claimant's place unless all five are dead.
- **The rivals stop at two.** They send no more murderers once two claimants are left. The player still can. In trials where the player uses the bowstring both turns, a line of eight grown men is left with 5.8 on average (it was 4.7).
- **A new khan's grace period,** of 10 turns, for the player and AI realms: every noble's loyalty +1, and the khan's influence +5 a turn. If the nobles chose him, the family's control also grows by 2 a turn, and *Raised on the White Felt* still gives loyalty +2, so +3 in all. A khan who defied the nobles gains no control.
- **Influence carried over.** The scripts seat an elected ruler as a new character, and that character began with no influence, as did the acting ruler's when he returned to the council. Both now have what they had, from their realm's next turn. This also holds for the republics, the military orders, the Mamluks and the Ghurids.
- **In the log:** the player's elected ruler's or khan's influence, each turn.

## 1.0.19 — 24 December 2026

- **The steppe succession, reworked.**
  - *The regent.* The game never leaves a realm without a ruler: when a khan dies it seats a man of its own choice at once. He is now only regent, with no advantage in the vote. He may claim the throne himself if he is of the khans' line.
  - *Two turns.* The player rules through the regent and backs one claimant. The nobles choose at the start of the third turn (it was the second).
  - *Every man of the line.* Every man of the line aged 16 or more may claim the throne: sons, grandsons, brothers, nephews, uncles and cousins, not sons alone. Each bears the trait *Of the Khans' Line*.
  - *Support* grows with rank, influence and years, and now with the command of an army; loyalty to the last khan no longer counts.
  - *Bribes* cost money alone, as before. The man you bribe for is the man you back.
  - *Murder, two ways,* one a turn. The Bowstring sheds no royal blood: 55 chances in 100, at no cost. The Blade: 85 in 100, but the nobles' loyalty is 2 lower for 10 turns for each, and only to the man it was done for, if he becomes khan. A man who escapes gains half as much support again, and is disloyal (-5) to that man if he becomes khan.
  - *The rivals murder too.* Each other claimant has 35 chances in 100, at the start of the second turn and before the choice, of sending men at a rival, your man included. AI realms the same, though there the regent is spared. In trials with five claimants, about two died in each succession.
  - *The choice.* Accept the man the nobles choose, or defy them and seat your own. If you end the turn undecided, their choice stands (you kept the throne before). In AI realms a passed-over claimant defies one time in three.
- **Many Wives.** Steppe realms have a bundle with +50% to the chance of legitimate and of illegitimate children. The game gives a man no illegitimate child once he has any other, so State of the Realm adds natural sons: each turn, 3 chances in 100 for the khan and 1 for each kinsman of 34 or more, that he acknowledges a grown son, until the line has eight grown men.
- **A regent for a boy.** With no man of the line of age, the game seats a regent for the boy, often his mother, and 1.0.18 made her khan: in the Venice campaign of 24 December, Tolui's widow Sorkhaghatani, for Mongke, aged 3. She is now regent until one of the line's boys is 16, and he takes the throne. Saves in which she was made khan are put right at that realm's next turn.
- **Coming of age.** Where the game held the throne for a boy, it hands it to him at 16 even if the nobles have since chosen a khan. The khan is now put back, and the young man takes his place among the claimants.

## 1.0.18 — 24 December 2026

- **The republics' own laws.** Venice, Genoa, Pisa, Milan, Bologna, Florence, Novgorod and the Swiss confederation no longer issue a kingdom's decrees. The Decrees button opens *Laws of the Republic*: eight laws, up to three at once, and four decrees of the ruler, one at a time, at the same cost in power as a kingdom's.
  - *Every republic:* Written Statutes (public order +2, corruption -10%), Forced Loans (tax +10%, nobles' loyalty -2, public order -1), Citizen Militia (recruitment -20%, wealth from industry -10%), Free Fairs (prosperity from trade +50%, tax -5%) and Sumptuary Laws.
  - *Its council* (nobles' loyalty +2, the ruler's influence -1 a turn): the Great Council in Venice, a foreign podestà in the communes, the Veche in Novgorod, the Landsgemeinde in Schwyz.
  - *At sea* (Venice, Genoa, Pisa): the Arsenal (ships' recruitment -30%, upkeep -15%, tax -4%) and State Convoys (wealth from sea trade +15%, ships' upkeep +20%).
  - *Inland* (Milan, Bologna, Florence, Novgorod, Schwyz): Guild Charters (wealth from industry +10%, nobles' loyalty -1), and the Contado, the Tribute Lands or the Common Pastures (wealth from farms +10%, nobles' loyalty -1).
  - *The ruler's:* Oath of Office (nobles' loyalty +3, control -3), the Night Watch (control +3, public order -1, tax -4%), Public Feasts, or Ascension Day in Venice (public order +2, nobles' loyalty +1, tax -6%), and Embassies (income from trade agreements +15%).
  - A *Concord of the houses* stands in place of the Charter of Liberties, on the same terms.
  - In a save, a kingdom's decrees in force pass into the nearest law at no cost, and the rest end. A message says so.
- **The steppe succession.** For the Cumans, the Ulus of Jochi (and the Golden Horde), the Ulus of Tolui, Crimea, the Nogai, the Timurids and the Qoyunlu. When a khan dies his heir sits on the throne, and every other son of his of 16 or more claims it; if there is none, his brothers do. At the start of the realm's next turn but one the nobles choose, 21 voices by lot in proportion to each man's influence, rank, years and loyalty. The man on the throne has the advantage.
  - *Until then* the player can bribe the nobles for one man (support +50%, up to three times, tax -10% for 5 turns each) or have a rival murdered: 7 chances in 10, and each attempt costs the nobles' loyalty 2 for 10 turns. A man who escapes gains support and does not forgive (loyalty -5).
  - *If they choose the man on the throne*, he is raised on the white felt: nobles' loyalty +2 for 10 turns.
  - *If they choose another*, the player yields the throne to him, with the same +2, or keeps it: the slighted man has loyalty -5 and the nobles who backed him -3, for 10 turns or until he is dead. A third of the nobles disloyal can rise. AI khans yield two times in three.
  - It is shown in the Election panel, under a *Kurultai* button beside the Power bar. While the khan lives it shows his sons, who can be bribed for already.
  - Each khan is given a trait, *Lord of the Steppe*. The game tells a script whether a man has a father and what traits that father has, but not who he is, so this is how his sons are known.
- **Lands of steppe rebels.** MK1212 wipes out the rebels of the Cumans, the Ulus of Jochi and the Ulus of Tolui as soon as they rise, since they crashed the game. It means to return their lands to the realm, but the condition it tests can never be true, so the lands were left in ruins. They now go back.
- **Elections.** Where the game leaves a realm without a ruler for a moment while the elected man is seated, the seating is finished at the realm's next turn; his old character had stayed beside the new one.

## 1.0.17 — 24 December 2026

- **The plain church line is gone for realms with saints.** MK1212's own churches, mosques, temples and synagogues from tier II, and the settlement's monasteries, khanqahs and masons, are shut through the game's list of levels nobody may build, so they leave the build and Convert menus. The Building Browser of a realm with saints shows its saints and the military orders alone. Realms without saints of their own build a plain church as before. A plain church or mosque already standing grows into the next tier of any branch open to its realm, or converts to one at its own tier.
- **A new campaign starts with each realm's own churches.** The 49 churches and mosques from tier II that stand on the first turn are the realm's own: Venice starts with the Basilica of St Mark at tier III. The change is made in the campaign's starting file, so it needs a new campaign.
- **The great works of faith weighed again.** None gives more public order or religious influence than MK1212's great cathedral (12 and 14), except those dedicated to order or faith, which keep the 1 they already lead by at tier IV. Every one now brings 150 wealth from industry, and those dedicated to a trade twice their tier IV's own (St Mark: 300 from maritime commerce).
- **The religious estates.** Monasteries, khanqahs and the other faiths' sites give no public order; the farming orders (Cistercians, Badawiyya, Ni'matullahi, Village Council, Spring of Laima, Atash Dadgah) give 1. The orders known for order have another gift: the Deacon's House and the Ovoo Cairn faith, the Village Elders and the 'Azzaba less corruption, the Mevlevi wealth from culture, the Ni'matullahi growth, the Synagogue alms. A learned house gives +1% research at tiers II and III and +2% at tier IV, and a realm's houses no more than +5% together.
- **Free companies.** The game gives an army no movement on the turn it is raised, so a hired company could not step aside; the army that hires it does instead, a few paces. If neither can, the company steps aside at the start of the next turn. An army inside a settlement or besieging one cannot hire, and the window says why. A company recruits no one: its army's Recruitment and Mercenaries buttons are greyed, and units would cost it a hundred times their price, for the AI too.
- **Next no longer closes the window.** A text takes the pointer over the whole line it is drawn on, 500 wide whatever the text, so the word Close lay over the Next button. Texts are now drawn on lines no longer than they need, and a button's words let the pointer through to the button.
- **Copied buildings recruit again.** MK1212 names the units each building level can raise, and State of the Realm's copies of a building were not named: a great palace lost the realm's knights, a great arsenal its ships, and the saints' churches the Carroccio. All 355 copies now raise what their originals do.
- **Region trading** counts State of the Realm's buildings at their price; it had counted them as nothing.

## 1.0.16 — 24 December 2026

- **Provincial estates no longer lost from a long campaign's save.** The game keeps no text longer than 65,535 characters in a save, and by about turn 60 the world's estates came to more, so a load brought back only a few of them. Long texts are now saved in parts and read back whole; the count saved and the count read are both logged. Saves of earlier versions still load. Estates already lost from a save do not come back.
- **Income, food and upkeep right after a load.** The game works a realm's figures out again when its tax rate is set or an army is given or loses an effect, but not when effects are set on the realm or its regions, nor after a load. State of the Realm now has them worked out again after a load, at the start of the turn, and after a decree or a dismissed company, with the taxes untouched.
- **Saints and great works of one realm only.** Each realm's saints, their great work and the Sunni realms' great madrasas have a name and picture for that realm and its rebels alone, as MK1212 does for Ireland's monasteries, so no other realm sees them in the build menu, the Convert menu or the Building Browser.
- **Free companies.** A hired company steps a few paces off from the army that hired it. A company can be dismissed at any time, on a second click; the fee is not returned. One whose own units are all gone (disbanded by hand, for example) is no longer under contract, and its lone general goes with it. The window shows the game's own upkeep for a hired company, its general's guard included; the unit cards of every company; and the other companies of the time, the nearest first, without Hire buttons that could not be used. MK1212 leaves 47 of the companies' later units without a model or a card; they are given those of the same unit of a realm, or of one armed the same way.
- **The Jewish communities' network is shown.** The Loans window counts the communities in the realm and in the world and says how much more each earns, and each Jewish quarter's description says how it earns by the others.
- **Windows.** MK1212's text line is 500 wide and the game breaks a longer text there: long lines came out as two, run together. Text is now measured and drawn on lines wide enough for it, and rows have room for every line. The Doge's portrait is made of our own pieces, clear of the Election panel, without the darkened screen and the leftover text behind it. Loans and Rankings have icons of their own in the top bar.

## 1.0.15 — 23 December 2026

- **Saints.** Each of the 43 Christian realms one can play has three saints of its own on its church line (tier II to IV), each with one effect that grows by tier (public order, faith, growth, learning, probity, health, charity, markets, seafarers, crafts, valour, veterans or bulwark). One saint of each realm rises to a great work at tier V. A realm with saints no longer starts the plain church, and other realms of its faith cannot start its saints (by script, at each realm's turn).
- **Schools and faiths.** The Sunni mosque splits at tier II into the four schools of law; each of the 11 Sunni realms one can play has a great madrasa of its own on one of them (the Marinids: Bou Inania of Fez). The Shia, Ibadi, Cathar, Bogomil, Tengri, Baltic, Zoroastrian and synagogue lines split into three branches each, one with a great work. MK1212's own lines can no longer be started; buildings already standing keep upgrading.
- **Religious great works.** Public order +4 and conversion +4 in their province, conversion +1 in every region of the realm, with their branch's own effect; one great work to a realm, as before.
- **Orders of the religious estates.** The province's religious estate grows at tier II into one of its faith's orders: the Benedictines, Cistercians or Franciscans; the Coenobitic, Idiorhythmic and Eremitic, and the Pachomian, Macarian and Antonian monasteries; the Cathar and Bogomil houses; the nine Sufi orders, the Shia orders and the Ibadi councils. Tengri, Baltic, Zoroastrian and Jewish realms found estates of their own faith, which grow into its three. A monastery or khanqah already standing at tier II or more can be converted to an order. The learned orders add research across the realm.
- **The Jewish Quarter.** At tier III it splits into the Moneylenders (MK1212's own line: interest on the treasury and unrest in every province; one to a realm), the Charter of protection (commerce wealth; a little unrest and squalor in its own province) and the Jewellers (more commerce, more unrest and squalor). Unrest at tiers I and II falls on the quarter's own province, and conversion on its own region. Every quarter earns 5% more for each quarter in its realm (at most 50%) and 2% more for every five in the world (at most 20%).
- **Loans of the crown.** A Loans button after Rankings in the top bar opens the loans: from the realm's Banking House (up to 1 to 3 turns of the realm's wealth by its tier, at 2% to 1% a turn) and from its Jewish communities (once one is of tier III or IV). Two loans from each; a term of 5 to 20 turns; equal instalments at the start of each turn; repaid early, only the rest of the sum. Each loan costs public order -1 in every province; a missed instalment is owed with a tenth more, costs public order -1 more and stops new loans until paid. AI realms at war and short of money borrow too.

## 1.0.14 — 23 December 2026

- **Free companies are hired by an army.** The Free Companies button is now in the army panel, beside the game's Mercenaries button (after MK1212's Crusaders button while that one shows): a copy of the Crusaders button in MK1212's interface layout, with the base game's levy icon. Like the Crusaders button, it shows only when it applies: when the selected army stands in the lands of a company on offer, when the selected army is one of your companies, or while a company leaving an enemy's pay is offered to you. It is no longer in the Faction panel.
- **No region need be held.** An army standing in a company's lands, in your own region or an enemy's, can hire it, and it musters beside that army: an army campaigning in enemy country can hire companies there. AI realms hire the same way, by one of their armies in the lands.
- **Decrees for the republics.** The republics, the Swiss, the military orders and the slave dynasties issue decrees as the hereditary realms do; their Family tab has both buttons, Decrees and Election. The Papacy, the khanates and the steppe confederations have none.

## 1.0.13 — 23 December 2026

- **Free companies.** Fifteen mercenary companies of the period, each a whole army of 10 to 14 of MK1212's own mercenary units, on offer in their own lands and years: the Brabançons, the Routiers of Gascony, the Cuman Horde, the Genoese Crossbowmen, the Turkoman Bands and the Zenata Riders from 1212; the Gallowglass from 1259; the Almogavars from 1282; the Catalan Company from 1303; the Great Company from 1342; the White Company from 1361; the Company of St George from 1377; the Swiss from 1400; the Hussite Brotherhoods from 1420; the Stradioti from 1470. Each unit is taken at its time's tier (early before 1300, high before 1400, late after).
  - *Hiring.* A realm that holds a region in a company's lands can hire it from the new **Companies** button beside the Decrees (or Election) button, in the Faction panel's Family tab. The fee is two turns of the company's upkeep; it musters at the realm's settlement in its lands nearest the capital, for a contract of 10 turns, renewable in its last 3 for the fee again. The game charges its upkeep. There is no limit on companies but the lands and the money.
  - *Unpaid.* A realm whose treasury is below zero at the start of its turn has not paid. An AI realm's companies leave at once; a player's leave at the end of that turn, unless he promises one a city to sack within two turns, the loot all its own. A company that leaves is offered, where it stands and for the same fee, to its old employer's enemies until that employer's next turn; unsold, it disbands, and is on offer again from the turn after. Companies never turn rebel, and do not desert an empty treasury (MK1212's own effect for its pretenders' armies).
  - *The AI.* An AI realm at war may hire a company on offer in its lands (10% a turn, with three fees in its treasury), once the company has been on offer for 2 turns; at a contract's end it renews half the time, while at war and with the money. AI enemies buy a company leaving its employer when they have one and a half fees.

## 1.0.12 — 23 December 2026

- **No sede vacante.** When the Doge dies, the heir the game names acts in his place until the Great Council votes. The Election panel now shows him under MK1212's painting as *Acting Doge*, with his house below, where it showed an empty banner and "The seat is vacant". The panel's text and the decrees window's first line name him too, in every elective realm. The houses' terms still wait for the vote.
- **The Case fatte per soldo pay by the realm's size.** At their man's election they pay 2,000 florins for each region the realm holds, at least 10,000 (it was 10,000 whatever the realm's size). Each candidate's tooltip gives the sum the realm would receive now.
- **Bought offices.** The +5% corruption while a Doge of the Case fatte per soldo reigns is gone. Instead, each election of one of theirs adds 4% corruption that outlasts his reign, and each election of a Doge of the Case Vecchie or the Case Nuove takes 1% away, from none to at most 30%. A realm bundle, *Bought Offices*, shows the level; candidates' tooltips show what their election would do to it.

## 1.0.11 — 23 December 2026

- **The Election panel's portrait, cleaned up.** The copy of the College panel drew its outer frame and bar with a 4×4 clear image where the layout declares 662×390 and 282×19, so the game drew whatever lay beside that image in its image sheet: the jumble of icons left of the portrait (22 December). Each is now a clear image of the size the layout declares. The 3D figure drew nothing inside the Faction panel; in its place stands MK1212's own painting of Venice's ruler (the one its campaign menu shows: the Doge before the Venetian banner), over the College's banner. While the seat is vacant only the banner shows.
- **A man of every house at each election.** In a realm with houses, each house that has a noble puts up at least one man: its best man of age, or, if it has none, its eldest son of 16 or more. The other places go by support, as before.
- **The Province Effects row.** State of the Realm now looks for the game's row by the game's own name for it (`effects_row`), never by walking the interface, hides those of its own icons it can tell by name (not prosperity or the estates' wealth), and writes what the row holds to `sotr_goods_log.txt` once a session, so that its icons can be told apart. Where none of its icons is named in the row, the row is left as the game laid it.
- **The game's own figures at a save, a load and a turn.** At a save, at a load and at the start of the player's turn (after State of the Realm's work), `sotr_goods_log.txt` has the realm's figures as the game reports them to scripts (treasury, food shortage, losing money, trade value) and each province's public order, wealth growth, wealth change and squalor: whether the game's own figures change when a save loads.

## 1.0.10 — 22 December 2026

- **A loaded save keeps the turn's own figures.** Until now, loading a save worked the goods out again at once, from the world as it stood when the game was saved (part way through the round), and set the results on the realm straight away: the goods kept for each realm's own use (region bundles that take them out of the game's trade), the player's goods bundles, the estates' wealth and every province's prosperity level. The game counted those changes in its income forecast, and the next turn's start put the round's own figures back, so the income was off for the first turn after every load. All of these effects are in the save already, as the round left them. A load now changes none of them and only works out the figures the panels show; the goods kept Fulfilled stay as the round left them, and the panels show the goods kept for own use as the save's bundles keep them.

## 1.0.9 — 22 December 2026

- **The Doge's portrait.** The Election panel shows the Doge as MK1212's College of Cardinals shows the Pope: his figure in the Doge's cap before the Venetian flag, his name on the plate above him and his house below, standing to the left of the panel. It is a copy of the College's own panel with the figure and pose MK1212's campaign menu shows for Venice (`ui/new/sotr_doge_panel`, made at launch); only its portrait, flag and plate are shown. While the seat is vacant the plate says so and the figure is hidden, as the College hides the Pope's while the See is vacant. The portrait's tooltip gives his house's terms.
- **The houses of Venice.** Every Venetian noble belongs to one of three houses of the Great Council, drawn once from his character number (40, 35 and 25 in a hundred) and kept; an elected man's new character keeps his house. While a Doge reigns, his house's terms hold, and they end at his death:
  - *Case Vecchie* (the Longhi): wealth +10% from all sources; the nobles of the other two houses out of favour (loyalty −1). This is a trait, *Out of Favour*, made as the base game makes *Spurned*. Attila's scripts can add a trait but cannot take one away, so its ten levels alternate: when the reign ends each of these nobles moves a level on, to *Back in Favour*, which does nothing. A noble can fall out of favour and back five times.
  - *Case Nuove* (the Curti): sea trade wealth +10%; land armies' upkeep −10%; the realms that hold a coast on the Adriatic, Ionian or Aegean grow unfriendly. Attila has no effect for relations with one realm, so their AI is pushed towards an unfriendly stance to Venice, as MK1212's College pushes its goodwill (not the Papacy, allies, realms at war with Venice or players).
  - *Case fatte per soldo*: 10,000 florins to the treasury when one of theirs is elected; corruption +5%. (1.0.12: 2,000 florins for each region, at least 10,000, and bought offices in place of the +5%.)
  Each house's terms are a bundle on the realm while its Doge reigns (*Doge of the Case Vecchie* and so on). The Doge reigning when you load a save under 1.0.9 brings in his house's terms at once, without the florins.
- The candidates' cards show each man's house (*House:*), the acting Doge's post on his card's top line, and the house's terms in the tooltip; the result lists each man's house, and the decrees window's rows begin with it.

## 1.0.8 — 22 December 2026

- **The crash in an AI realm's election.** The game crashed in the Ghurids' turn (Venice campaign, 22 December): the first AI election that seated a man other than the acting ruler. Right after the acting ruler was removed, State of the Realm asked the realm for its leader; for that moment the Ghurids had none, the game returned an empty character, and reading it crashed the game, past anything a script can catch. MK1212's College asks `has_faction_leader()` before every `faction_leader()`; State of the Realm now does too, wherever it reads a ruler (the elections and the 1.0.0 decrees). If a realm has no ruler right after the acting one is removed, the seating stops there and the game names the ruler (the new character is its heir). Each step of a seating, and AI realms' vacancies, are written to `sotr_goods_log.txt` before they are taken.

## 1.0.7 — 22 December 2026

- **The Election panel in front of the Faction panel.** 1.0.6 put the Election panel at the top of the interface, as MK1212 puts the College's panels over the campaign map. Opened from the Election button, it was drawn behind the Faction panel, and its hold on input only dimmed the screen. While the Faction panel is open the Election panel now goes inside it, as the decrees window does, with no hold on input; opened by itself on the map it stays at the top with the College's hold. It closes with the Faction panel, moves into the Faction panel when that opens, and releases its hold when it closes. Where it opens, its place and its number of entries are written to `sotr_goods_log.txt`.

## 1.0.6 — 22 December 2026

From the first Venice campaign with 1.0.5:

- **The Election panel, as the College of Cardinals shows a conclave.** 1.0.5's election window was the decrees window's list, with lines that ran into each other. The Election panel is now built as MK1212 builds its Conclave and crusade panels, from the College's own layouts: a title plaque (Election of the Doge), the Doge or the vacancy on the header parchment with the rules beneath, and a scrolling list with a card for each candidate (the College's cardinal card: the realm's flag; Name, Post, Age and Influence; the expected votes on its top line) and a tick at its right. Tick a man and Canvass (Confirm) to canvass for him; Close (Decline) closes it. After the vote the panel shows each man's votes, most first, with the elected marked. It opens by itself on the vacancy turn and after the vote, and from the Election button beside the Power bar, whose tooltip also gives the nobles and their oaths of fealty. It never opens over one of the College's own panels.
- **The vote waits for the vacancy turn.** A Doge who dies between turns (the game's old men die at the start of a turn) left no turn to canvass in: the vote came at once, and the message saying it would come next turn arrived after it. The realm now has that whole turn, with the panel open, and the vote comes at the start of the next. A ruler who dies during the realm's own turn (in battle) is still followed by the vote at the next turn's start.

## 1.0.5 — 21 December 2026

v1.0 Governance, step 3: elective succession.

- **Elective succession.** The republics (Venice, Genoa, Pisa, Milan, Bologna, Florence, Novgorod), the military orders (the Teutonic Order, the Hospitallers) and the slave dynasties (the Mamluks, the Ghurids) elect their ruler for life. When he dies the seat falls vacant: the heir the game names acts for a turn, and at the start of the realm's next turn the electors vote among its four most eminent nobles (men of 25 and over). Venice's Doge is elected by the Great Council's 41 electors; a republic's Consul by its Council (25); Novgorod's Posadnik by the Veche (31); a Grand Master by his order's Chapter (13); a Sultan by the emirs (12).
- **Who stands, and who wins.** A man's support grows with his influence, rank, years and loyalty, each realm weighing them its own way: Venice favours its elders, the orders and sultanates their soldiers. Each elector votes by lot in proportion to each man's support, so the favourite usually but not always wins.
- **The Election window.** In an elective realm the button beside the Power bar in the Faction panel's Family tab reads Election. It shows the ruler, the men who would stand at his death and the votes each can expect. Canvassing the electors for a man raises his support by half, up to three times in an election, for tax -10% for 5 turns each time (Gifts to the Electors). Canvassing can start before the ruler dies and ends with the election.
- **Seating the elected.** The game lets a script make a new character heir but not an existing one, so the elected is seated as MK1212's College of Cardinals seats a Pope: a new character with his name and age, and a portrait of the realm's own nobles (or a neighbour's: Pisa's for Florence, Kiev's for Novgorod, Jerusalem's for the Hospitallers, the Ayyubids' for the Mamluks), is made heir and the acting ruler removed, then the elected man's own character. His traits are given to the new character and his rank restored with experience, where the game allows; the acting ruler returns to the council the same way. A man elected from command of an army leaves it for the seat. If the game will not seat him, nobody is removed and the acting ruler keeps the seat. Every election is written to `sotr_goods_log.txt`.
- **Women and children are not nobles.** The game keeps wives in the family as generals; they and boys under 16 no longer count among the nobles for the oaths of fealty and the charter of liberties.
- Florence is counted a republic: it no longer issues a hereditary realm's decrees.

## 1.0.4 — 21 December 2026

v1.0 Governance, step 2, and changes from the 1.0.3 test (Sicily):

- **The civil war threshold.** In the game a noble at loyalty 2 or less may defect (in MK1212, 15% a turn at 2, 35% at 1, and surely at 0), and one defection starts a civil war, so civil wars came often and small. While fewer than a third of a realm's nobles are disloyal (loyalty 2 or less, the oaths not counted), their oaths of fealty hold: every noble gains the loyalty that keeps the least loyal at 3 or more (up to +5), shown among the realm's effects as Oaths of Fealty. Once a third are disloyal, the oaths break, and the disloyal are left to the game's own chances together; the oaths hold again once fewer than a quarter are disloyal. Messages tell the player when one more disloyal noble would break the oaths, when they break, and when they hold again, and the decrees window in the Faction panel counts the nobles, the disloyal and the oaths. Every realm has them, the AI's as well. The charter of liberties counts loyalty without the oaths.
- **The request to recruit a priest.** The game had not counted a priest recruited for the Pope's request (or another faith's), and the request ran out. A priest the realm did not have when the request came now marks it done, when he appears or at the start of the next turn.
- **Papal favour in the log.** Every change in the player's papal favour is written to `sotr_goods_log.txt` with MK1212's reason (for example `relations_decay`, while the Papal States are hostile), and the favour at the start of each turn when it changed some other way.
- **Furs no longer wanted in thousands.** Demand following supply (1.0.1) had raised furs to 2.41 per 1,000 nobles, four or five times any other luxury and more than the south could ever buy: Sicily needed 182. No nobles' good is now wanted at more than 1.5 times the typical one (about 0.79 per 1,000 nobles), and a save past that is brought down at once. Plentiful furs grow cheaper instead. Horses come down a little too (0.85 to 0.79).
- **No wine for Muslim realms.** A realm's surplus is shared among its trading partners that lack the good, and a Muslim partner counted as lacking wine. It no longer takes a share.

## 1.0.3 — 21 December 2026

From the 1.0.2 test (Sicily):

- **The customs table, set out in rows.** Under the customs slider, each setting is a column and each effect a row, labelled once at the left: the share of each trade the crown takes (5% to 40%), the crown's trade income (-50% to +50%), public order in every province (+2 to -2), and the prosperity last turn's trade would have brought at that setting. The current setting's column is in the heading style. A line under the table gives the setting in force, its share and the prosperity trade brings this turn. In 1.0.2 each column carried its own labels and ran into its neighbours.
- **A loaded save no longer moves the world's prices a second time.** The round of the world's goods (prices, their histories and demand following supply) was not saved, so loading a save ran that round's world pass again. It is now saved with the campaign.
- **The world's charts, tidied.** The axis figures have a column of their own beside each chart; the supply-and-demand heading is shorter, with the detail in its tooltip; and a one-line note under each chart replaces the paragraph that ran over the chart's foot.
- **Far trees larger than the game's own (launcher).** Some of MK1212's tree and shrub billboards are larger than the game's own textures of the same name (spruce at 1024x512 over 512x512, for example). The Mac game appears to read them at the game's own size, and the far trees on battle maps came out as dark, striped rectangles. For the battle map's vegetation, the launcher now brings such a texture to the game's own size when it builds: by its own smaller mip level where one is that size, otherwise by averaging its texels to that size. Other textures larger than the game's own are left as they are and listed in `launcher_report.txt`, until they are seen to need the same.

## 1.0.2 — 20 December 2026

Changes to 1.0.1 before its test:

- **Venice's purse in place of its city guard.** At a new campaign's start, Venice's treasury holds 5,000 more. 1.0.1's city guard is gone.
- **The land tax by the setting.** The land tax takes 1% of each province's prosperity a turn at Minimal, 3% at Low, 5% at Normal, 7% at High and 10% at Very high, never below Poor. The setting is read from the realm's tax rate as the game gives it (about 50, 75, 100, 125 and 150, moved a little by modifiers).
- **What each customs setting does, under the slider.** Under each setting's name: the crown's trade income (-50% to +50%), public order in every province (+2 to -2), and the prosperity last turn's trade would have brought the provinces at that setting. The lower the customs, the larger the merchants' share of each trade, and the more prosperity it brings.
- **Market Charters back to +50%,** and its prosperity listed among the decree's effects in the faction summary, beside its tax: "Prosperity from trade: +50% in every province". Sumptuary Laws likewise lists "Nobles' goods needed: -25%". Both are State of the Realm's own effects, applied by its script.

## 1.0.1 — 20 December 2026

From the first campaign with 1.0.0 (Sicily, to 1218):

- **Purple and blue textures (launcher).** MK1212 ships about 180 textures in another compression format than the game's own: tree billboards, shrubs, stones and the campaign skybox. The Mac game reads each texture in the game's own format, so the extra transparency data in MK1212's copies came out as white (solid parts, such as trunks) and blue or purple (see-through parts, such as leaves). The launcher now re-encodes each such texture in the game's own format, keeping its colours, when it builds. It also writes a short report of what it changed to `~/attila-diag/sotr-check/launcher_report.txt` when that folder exists.
- **Land tax in step with the tax rate.** The share of prosperity the land tax takes now follows the realm's tax rate as the game reads it, after its modifiers: about 0.5% a turn at Minimal, 1.5% at Low, 3% at Normal, 5% at High and 8% at Very high. 1.0.0 sorted the rate into five levels at the wrong points, so Minimal and Low both took 2%. The Market panel shows the rate and the share.
- **Customs on a slider, with five settings.** The customs setting is a slider in the land tax slider's own art: Minimal, Low, Normal, High and Very high. Minimal is new: 5% of every trade, the crown's trade income -50%, +2 public order. The others are as before (Low 10%, -25%, +1; Normal 20%; High 30%, +25%, -1; Very high 40%, +50%, -2). A save from 1.0.0 keeps each realm's setting. The AI's merchant realms keep Low; the rest start at Normal.
- **Market Charters doubled, and shown.** The decree now doubles the prosperity trade brings every province (it added half as much again). Its part shows in each province's prosperity tooltip, in the Market panel and on the decree's own row.
- **Decrees dated by the game's calendar.** "In force since Winter 1218" in place of "since turn 14": MK1212's two turns a year, Summer and Winter, from 1212 (four, Spring to Winter, with a four-turns-a-year submod).
- **The decrees window in pages.** Rows are taller, with room for three lines, so nothing runs into the next line. The decrees go on pages with a page slider at the parchment's right edge and Previous and Next buttons, ready for more decrees.
- **The world on the Prices tab.** Under the list of goods, three charts of the world, all goods together: prosperity per province (the world's average and median against your realm's average), people (the world's and your realm's), and prices (every good against its base, averaged), each with the world's supply and demand of all goods at base prices.
- **Demand catches up with plentiful goods.** Each good's demand rate was set at launch from the start's production, so a good the world came to make far more of (salt, furs, honey) stayed wanted as little as in 1212 and sold at the floor price. Each round, where the world makes more of a people's good than its people want, the rate rises a quarter of the way towards the rate at which they would want it all, by at most 25% a round. It never falls. Staples (grain, wool, timber) are left alone.
- **Verona is coastal,** as MK1212 draws its province on the Adriatic: two coastal estate slots. An estate in a slot of another kind moves to a free slot of its own kind when a campaign loads.
- **Venice's city guard.** At a new campaign's start, the Doge's city gets the guard a tier II garrison would give it: six companies of militia and crossbowmen, stationed in the city. An AI Venice cannot march them out. The game gives scripts no way to raise a building, so the guard comes as a force.
- **Caravan Master slower, and shown.** The titles come after 6, 15 and 30 turns at trade nodes (was 3, 6 and 10). The title shows on a plaque above the selected merchant's card.
- **The Explorers' Guild speeds agents too:** +2% to +5% movement for the realm's agents, as for its armies and fleets.
- **Damaged estates can be demolished** without repairing them first; the damage goes with the tier pulled down.
- **Research for every tier.** Each estate tier now needs a technology the tiers before it did not, in each tech tree. Roads & Tolls IV took City Charters in the west, which tier III already needed, so both opened together; IV now needs Banking Houses. An option's tooltip names the research done.
- **The Bricklayer is closed.** The plaza still offered the Brickmaker (the Italian Bricklayers' first tier), though the Masons' Guild estate does its work. The Bricklayers' and Architecture Guilds are now closed to construction for every realm by the game's own building restriction, and taken out of any other upgrade table a pack carries.

## 1.0.0 — 20 December 2026

Decrees: the first step of v1.0, Governance. Hereditary realms only (feudal monarchies and sultanates). Republics, military orders, the Papacy, slave dynasties and the steppe peoples get their own later.

- **Where.** The Faction panel's Family tab has a Decrees button beside the Power bar. It opens the decrees window over the family tree.
- **Realm decrees** stay in force under every ruler until revoked, up to three at once:
  - Royal Justice: +2 public order everywhere, corruption -10%.
  - Scutage: +8% tax, nobles -2 loyalty, replenishment -2%.
  - Feudal Levy: recruitment costs -20%, -1 public order, -5% tax.
  - Market Charters: prosperity from trade +50% in every province, -5% tax.
  - Sumptuary Laws: the people need a quarter less of the nobles' goods, -1 public order, nobles -1 loyalty.
  - Royal Demesne: +10% wealth from farms, nobles -1 loyalty.
  - Grants of Fiefs: nobles +2 loyalty, -6% tax.
  - Royal Council: nobles +2 loyalty, the ruler's influence -1 a turn.
- **The ruler's decree** is issued in his own name and ends with him, at no cost, one at a time:
  - Royal Progress: nobles +2 loyalty.
  - Iron Hand: +3 control, -1 public order, -4% tax.
  - Largesse: +2 public order, nobles +1 loyalty, -6% tax.
- **Decrees cost power.** Enacting a realm decree costs control -4 and the ruler's influence -2 a turn for 10 turns; a ruler's decree, control -2 and influence -1 a turn. The costs of several decrees add up, so a realm raises its power before enacting. Royal Justice, Market Charters and Royal Progress also cost the crown's outlay: tax -25% for 5 turns. The game ignores a script's taking gold from the treasury, so no decree costs gold outright. Revoking a decree costs control -2 for 5 turns.
- **Charter of Liberties.** When a quarter of the nobles are close to defecting (loyalty 3 or less), the ruler can grant a charter: every noble +3 loyalty, and the dynasty's control -4, for good. Only a successor can revoke it: control -6, nobles -4 loyalty and tax -20% for 10 turns. The game does not let scripts read the power level, so the charter lowers control rather than halving high power's penalties.
- **Every effect is a bundle the game applies,** so its tooltips, the Power bar and the forecast show them. The exceptions are Market Charters' prosperity and Sumptuary Laws' needs, which are State of the Realm's own. The player's realm only: the AI issues no decrees yet.

## 0.8.31 — 20 December 2026

The game's own trade sells what the Market panel sells:

- **Own use out of the game's trade.** The game's trade exports all of a good that a realm makes, while State of the Realm keeps what the realm needs and sells the rest. Each realm's own use of a good (its need in whole units, plus the slaves it keeps from trade nodes) now comes off the game's count of what it makes, in the provinces that make most of it. The game's Trade & Finance screen then sells the same units as the Market panel: 60 gold made, 2 needed, 58 sold. Buying is unchanged: a realm can still buy more than it needs.
- **One unit always stays in the game's count.** A realm that makes no more than it needs keeps one unit there, so its buildings that require the good still count it. The game may sell that one unit where State of the Realm sells none.
- **Node slaves land in full again.** 0.8.30 landed only the slaves that were sold. The half that is kept now comes off with the rest of the realm's own use.
- **The good's tooltip** in the Market panel shows what the game's screen counts as made and how much is taken out. The ledger has a "kept" column.
- **Florins set again,** once, from the game's own trade income, which is now smaller.

## 0.8.30 — 20 December 2026

Trade as the game trades, and Caravan Masters, after the test of 0.8.29 (no crash to round 15):

- **Trade nodes.** Every node yields 30 of its good a turn (some yielded 20 or 25). The merchant list and the merchant's plaque show what that merchant brings; 0.8.29 showed the realm's total of the good on every node, so two gold nodes giving 20 and 30 each read "Gold 50 a turn".
- **Two nodes of one good add up in the game's own trade.** The goods a node lands at the capital are set in tens (10 to 120) and ones (1 to 9), so the game's Trade & Finance screen sees the exact amount up to 129. 0.8.29 took the nearest of nine fixed amounts (5 to 60).
- **Caravan Master.** Each merchant's turns at trade nodes are counted and saved. After 3, 6 and 10 turns he is Caravan Master I, II and III, and brings 10%, 20% and 30% more of a node's goods. The turns need not run together or be at one node, and he keeps the title wherever he goes. The player gets a message when one of his merchants reaches a title; the merchant list shows each title, and each merchant's tooltip shows his turns and what the next title needs. The game gives scripts no way to give a merchant experience, so the title is State of the Realm's own.
- **Needs in whole units.** A realm's need of each good is rounded up to a whole unit (1.6 becomes 2). Prices still follow what the people and buildings want.
- **The whole surplus is sold.** A realm sells everything it makes beyond its need, as the game's own trade does: trade missions in its capital have first call, up to what their realms lack, and the rest goes in equal shares to every trading partner that does not make a surplus of the good itself. 0.8.28 sold only what partners lacked, so a realm making 50 gold and needing 2 sold 6.5 while the game's screen showed all 50 exported. The Exports and Imports lines' tooltips list what goes to and comes from each partner. A good the realm does not need counts as Fulfilled only if made at home, not because partners send it.
- **Florins set again.** Trade is larger now, so a campaign from before 0.8.30 has its florins set again from the game's own trade income on its first turn (logged as "florins: set again").
- **Slaves from trade nodes.** What the realm's buildings need is kept; of the rest, half join the realm's slaves and half are sold. The game's own trade sees the half that is sold, so both screens agree. The Market panel counts the kept half as Needed, so made less needed is what is sold.
- **The ledger** (`sotr_goods_ledger.txt`) has a column for the need in whole units.

## 0.8.29 — 19 December 2026

The crashes found, after the test of 0.8.28 (a crash in the build menu, 22:48):

- **The game's own string functions.** The game replaces Lua's `string.find` and `string.sub` with versions of its own. Its `find` is a plain search that takes two or three values; given a fourth (Lua's "plain" flag, `true`), it reads that value as the text, which breaks the game's script reader for the rest of the session. Its `sub` takes no negative start: given one, it reads the memory before the text.
- **The crash ten seconds into round 6 or 7.** State of the Realm's check for the Pope's building missions (0.8.14 on) called `string.find` with that fourth value on every mission issued. The reader broke, and the next question about the mission's faction crashed the game: ten seconds into round 6 or 7, when the campaign director issues its first mission. The check now reads the mission's name with `string.match`.
- **The crash in the build menu (22:48).** A long option name cut to two lines was checked for its "..." with `string.sub(name, -3)`, and the game's `sub` read memory it may not. The check now uses `string.match`.
- **Also:** the town's level read from a building's name uses `string.match` (the game's `find` ignored the patterns, so this fallback never worked in play); the last character of a text too long for its place is cut with `string.gsub`; the reader check counts any text not coming back as a broken reader (a broken reader hands back whatever is at hand, not an empty text, so 0.8.28's check could not see it).
- **Checks before release** now run State of the Realm against stand-ins for the game's `find` and `sub`, which flag any call the game's versions cannot take.

## 0.8.28 — 19 December 2026

After checking 0.8.27's crash fix again:

- **The crash ten seconds into a turn, read again.** 0.8.27's explanation was wrong. Read against the game program, the game takes every value a script hands it, and the object an event's context stands for, through one reader per script session. A value of the wrong type (nothing where a text, a number or true/false is expected) does not stop the script: the game notes it and the reader stays broken for the rest of the session. From then on texts arrive empty and numbers as 0, and the next time any script asks an event for its faction the game gets nothing and crashes. The crash comes late, at the first such question after the bad call: here, the mission the game issued ten seconds into the turn. Nothing clears an event's context, so 0.8.27's stand-in contexts are removed.
- **Calls checked before they reach the game.** Every call to the game's script interface and to the interface's components is checked first. A call given nothing, or a value of the wrong kind where the game is strict (true or false for showing and hiding, numbers for places and sizes, text for texts, and the effect, timer, message, treasury and mission calls), is stopped and written to `sotr_trace.txt` as a `GUARD:` line with the file and line it came from. This covers MK1212's calls as well as ours.
- **The reader watched.** After each listener (except the mouse's events), a hidden text is set and read back. If it comes back empty, the reader has broken: the trace names the listener that ran last (`READER BROKEN after the listener ...`) and the 40 before it, and every listener is skipped from then on, so the game does not crash. The Market, Rankings and Province buttons then stop responding; load your last save.
- **Exports shared evenly.** A realm's spare goods go in equal shares to the trading partners that want them; a partner wanting less than its share takes what it wants and the rest is shared among the others. A buyer offered more than it wants takes a little more from sellers with lower customs. Trade missions still have first call, shared evenly when several realms hold one in the same capital (before, the first realm in alphabetical order took everything).
- **Charts:** the price history and the rankings run diagonally from one turn's point to the next.

## 0.8.27 — 19 December 2026

After the test of 0.8.26 (a crash ten seconds into round 7):

- **The crash ten seconds into a turn, found.** It is the same crash as 19 December 00:25 and 19:03, all ten seconds or so into round 6 or 7. Read against the game program itself (the same build as the crash reports), the call that fails is the Lua method "faction" on a mission event's context ("mission, mission manager, faction of mission manager, campaign model"), while the game's campaign director is launching a mission. The context's own object is empty: the game clears an event's context once that event is over, and one listener can set off another event, so a listener after it can be handed a context the game has already cleared. 0.8.17 and 0.8.23 guarded the wrong thing (MK1212's kept selected character): 0.8.23's guard was in place and cleared nothing, and the crash came back the same.
- **The fix.** State of the Realm's own mission handlers no longer read the event's faction; they read only the mission (missions are the player's). Every mission event, and every turn start and end, now reaches its listeners, MK1212's and ours, through a stand-in context that holds the mission and the faction read once, at the start of the event, before any listener can set off another. A listener that reads them later gets those, never a cleared context. Anything else is asked of the real context as before.
- **A trace of events.** `sotr_trace.txt` now records each mission event, each of the player's turn starts and ends, dilemmas, incidents, battles, research and MK1212's timers as they start and end, and MK1212's mission handlers by name, so if the game crashes again its last lines name the event and the handler.
- **Market:** the Prices list shows each good's icon again, beside its colour.

## 0.8.26 — 19 December 2026

- **Raiders damage the Lighthouse & Coastal Watch second last.** Raiders now damage every other estate first, then the Lighthouse & Coastal Watch, then the Watchtowers. Where a province has no Watchtowers, the Lighthouse & Coastal Watch goes last. Its description and the Raided tooltip say so.

## 0.8.25 — 19 December 2026

- **Raiders damage the Watchtowers last.** Each turn raiders stay in a province, two of its standing estates are damaged at random; the Watchtowers are now damaged only once nothing else standing is left. The Watchtowers' description and the Raided tooltip say so.

## 0.8.24 — 19 December 2026

From the test of 0.8.22:

- **Raiding income, whose.** The Watchtowers' and Lighthouses' cut now reads "Raiding income of enemy armies in this province: -5%", where it read "Raiding income: -5%" as if it were the owner's.
- **Gold of Mali within reach.** It stood 45 south of Dimmidi, in desert no merchant could cross: one got no closer than 26, and a merchant trades within 20. It now stands 25 south of Dimmidi, 14 from where that merchant stopped.
- **The Explorers' Guild's sea nodes within reach.** A merchant cannot go to sea, and 0.8.20 put these nodes 45 to 100 out. Each now lies 12 to 15 off its port, so a merchant in the port reaches it: Silk of the Indies off Hormuz, Guinea coast pepper off Mogador, Caribbean sugar off Lisbon and New World silver off A Coruña.
- **Rankings: lines, not dots.** Each realm's line ends in a small mark (its tooltip gives the value) in place of the large dot, and the key shows a short line in the realm's colour. With a single turn sampled, each realm's value is a level line across the chart.
- **Market charts in colour.** Each good has a colour, shown as a short line beside its name in the list. Its price and the world's supply are drawn as lines in that colour, the world's demand as a grey line, each turn a small mark with its tooltip, in place of the bullet points, dotted joins and o and x marks. The palette has eleven colours, so goods far apart in the list share one; one good's chart is shown at a time.
- **Occupy, sack and raze.** The hooks that take slaves and prosperity from a province when it is occupied, sacked or razed looked for MK1212's handlers among Lua's globals, as 0.8.17's guard did, and never ran. They now find them in MK1212's own script environment.

## 0.8.23 — 19 December 2026

After the test of 0.8.22 (a crash at the start of round 6, nine seconds into the player's turn):

- **The crash at the start of a turn.** The crash report matches the crashes of 18 and 19 December frame for frame: MK1212 reading the last character you selected after the game had removed that character (a general killed or an army merged or disbanded during the end of turn, for example). MK1212 keeps that character and reads it from its population, crusade and nickname handlers: when the pointer passes over a unit card or the recruitment list, on some timers and shortcuts, and when a panel closes. 0.8.17 meant to guard those reads, but the guard never ran. It looked for MK1212's handlers among Lua's globals, while MK1212 keeps its functions in its own script environment, so it found none: every log since says "0 of MK1212's population and crusade panel handlers guarded". It also asked the kept character whether it was empty, which a removed character need not answer truly.
- **The fix.** The guard now finds the handlers where MK1212 keeps them (12 of them: selection, population, crusade and nickname). When you select a character, its number is noted before MK1212 keeps it. Before any of those handlers runs, the character is fetched again from the game by that number; if the game no longer has it, the kept character is cleared and anything that would read it is skipped. The log names how many handlers are guarded and records each time a removed character is cleared.

## 0.8.22 — 19 December 2026

- **The slots that open with the town, by kind.** Level II opens a farmland slot in every province; level III a coastal slot on a coast or an island, a farmland slot inland; level IV an infrastructure slot in every province. 0.8.16 to 0.8.21 shut the eighth, ninth and tenth slots whatever their kind, which in most provinces meant three farmland slots. A province still has ten slots of the same kinds as before: the ones that wait are its last farmland slot, its last coastal slot (inland, the farmland slot before the last) and its second infrastructure slot. They are drawn last on the strip, in the order they open. Every slot keeps its kind, so a campaign under way carries on: an estate already standing in one of these slots stays, and its card moves to the end of the strip.

## 0.8.21 — 19 December 2026

After the first test of 0.8.20 (a crash on turn 1 of a new campaign, about 15 seconds after the first settlement was selected):

- **The crash.** The macOS crash report matches the crash of 17 December afternoon frame for frame. Its fault (`+0x214f348`) is where the repository's README found, in September, that walking the game's interface from the mod's Lua crashes the game. 0.8.9 took those walks out and the crashes stopped. 0.8.16 brought one back to find the Province Effects row, 0.8.17 made it read the text of every component it passed, and the merchant plaque kept a second one in case the character details weren't found by name. The goods log shows the Province Effects walk running a second before the crash and seeing only 1 component, where 0.8.16's walks saw over 2,200. Both walks are gone: State of the Realm now reaches the interface only by name.
- **What that changes.** The Province Effects row is left as the game draws it (no walk ever found it). The merchant plaque shows over the character details, found by name as in every test so far, and is not shown if they aren't found.

## 0.8.20 — 19 December 2026

- **The Explorers' Guild opens trade nodes.** One Explorers' Guild per realm, as with the Banking House. Its trade nodes are open only to the merchants of a realm with a guild of that tier; other realms' merchants find no trade there, and their map markers do not show them.
  - Tier II: **Silk of the Indies**, 25 silk, in the Arabian Sea.
  - Tier III: **Guinea coast pepper**, 25 spices, in the Atlantic off West Africa.
  - Tier IV: **New World silver**, 30 silver, and **Caribbean sugar**, 30 sugar, in the open Atlantic west of Galicia and Lisbon. Tier IV needs the last research of a civic tree: New World Expeditions in the western tree, or the last civic technology of the others (Discovery of Coffee, Imperial Restoration, Imperial Autocracy, Chingissid Legacy).
- **Gold of Mali.** The Atlantic gold node is now inland, on the Sahara gold road south of Dimmidi (20 gold), clear of the Saharan salt node south of Marrakesh.
- A node placed from a town's position (Gold of Mali, the two Atlantic nodes) takes that town's position from the game, so it lands at the same distance from it whatever the map's numbering.

## 0.8.19 — 19 December 2026

- **One Banking House per realm.** A realm with a Banking House built, being built or damaged in one of its provinces is not offered another, and the AI follows the same rule. Its realm-wide effects (prosperity in every province, interest on the treasury and usury's unrest) always apply while it stands. A realm that captures a second bank keeps it; the higher tier sets the realm's effects.

## 0.8.18 — 19 December 2026

The estate changes from the review sheet of 19 December, the Banking House, and the settlement's Bricklayers' and Architecture Guilds handed to the Masons' Guild. 0.8.17 has not been tested in game yet; this release includes it.

- **Banking House, a new Guild.** Tiers: Money Changers, Counting House, Banking House and Great Banking House. Wealth 100, 200, 300 and 400 from banking services. The realm's best Banking House also gives:
  - +2, +4, +6 or +8 prosperity a turn in every province of the realm;
  - +1%, +2%, +3% or +4% interest on the treasury at the end of the turn;
  - up to -1, -2, -3 or -4 public order in every province from the presence of Christians and Muslims (Catholic, Orthodox, Eastern, Bogomilist and Cathar Christianity; Sunni, Shia and Ibadi Islam). Jews, pagans and Zoroastrians are unaffected.

  These three come from one bundle on the realm, set by its best Banking House, so several banks do not stack them. Research follows the Merchants' Guild.
- **Bricklayers' and Architecture Guilds leave the settlement.** The settlement's civic branch no longer offers them (no building upgrades into them, for every culture). The Masons' Guild estate does their work. One standing at a new campaign's start is handed to the province as a Masons' Guild of the same tier (1 to 3).
- **Guilds.** Every Guild gives prosperity: +1 to +4 a turn by tier (the Merchants' Guild +2 to +8). Every Guild gives wealth:
  - Merchants: 100 to 400 from commerce;
  - Masons, Engineers, Armourers and Woodsmen: 25 to 100 from industry;
  - Horse Breeders: 25 to 100 from animal husbandry;
  - Scholars and Theologians: 25 to 100 from culture;
  - Thieves: 50 to 200 from other sources;
  - Explorers: 50 to 200 from maritime commerce;
  - Shipwrights: 25 to 100 from maritime commerce.

  Other changes by Guild:
  - **Merchants:** +1, +1, +1, +2 active merchants and +0 to +2 recruit experience for merchants. These were the Thieves' Guild's.
  - **Masons:** construction cost -10% to -40% in the province and -2% to -15% in adjacent provinces (it was -1% to -4% across the whole realm).
  - **Scholars:** research rate +3% to +12%.
  - **Theologians:** +1 to +4 religious influence of the state religion.
  - **Thieves:** +1 active spy at every tier, in place of the merchant effects.
  - **Shipwrights:** +1 to +3 experience for ship recruits from tier II.
- **Farms.** Royal Reserve 5, 10, 15, 20 furs. Rice Paddies 10, 20, 30, 40 rice. Date Groves 10, 20, 30, 40 dates, with wealth 100 at tier III and 200 at tier IV (was 250 and 350).
- **Monastery:** 10, 15, 20, 25 honey and 5, 10, 15 wax from tier II; prosperity +2 at tier I. **Khanqah:** prosperity +1 to +4; tier IV is the Dargah (Ribat is MK1212's garrison building).
- **Infrastructure.**
  - **Roads & Tolls:** prosperity +1, +2, +3, +4. The sheet said +2 for Toll Houses, which is what it already gave; taken as +4.
  - **Dikes & Drainage:** +1 fertility at tiers III and IV.
  - **Watchtowers:** raiding income -10%, -20%, -25%, -30% for enemy armies raiding the province; replenishment and public order only at tiers III (+1) and IV (+2).
- **Coast.**
  - **Fishery:** food from fishing 20, 40, 60, 80, and 5, 10, 15, 20 in adjacent provinces; no public order loss at tier I; prosperity +1 at tier I; 10 salt at tiers III and IV; wealth 300 and 400 at tiers III and IV.
  - **Lighthouse & Coastal Watch:** maritime commerce +2% to +8%; raiding income -5% to -20% for enemy armies raiding the province; no public order at tier II.
- **Text.** An estate's wealth reads as the game words a building's ("Wealth: 200 from industry"), not "a turn". Mulberry Groves make silk ("Resource production: 20 silk"; the game's own text said textiles).

## 0.8.17 — 19 December 2026

Fixes and changes from the first test of 0.8.16 (Sicily, seven turns, 19 December).

- **The crash on hovering a unit card.** Both crash reports (18 and 19 December) stop in the same place: MK1212's population panel reading its last selected character after the game had emptied it. MK1212 keeps that character (`LAST_CHARACTER_SELECTED`) and reads it when the pointer passes over a unit card or the recruitment list, on some timers and shortcuts, and in the crusade panel. Before those handlers run, the character is now found again by its number; if it is gone, the handler is skipped. The log records each time this happens.
- **Seven estate slots: the town's level read three ways.** 0.8.16 still read no town level in play, so no slot was shut; the reason is not yet known (the same reading works in the tests and in the new-campaign hand-over). The settlement's main building is now known by the game's own list of settlement buildings (352 of them, every culture's, read from MK1212's tables), then by its name; the slots are read from the region, then from the settlement, then from the region's owner's list; if none shows a main building, each is asked for by name. The level is read once a turn per province. If it still cannot be read, the log says which buildings it saw and any error.
- **Estates on the Province strip** read "Estates: +200 wealth" over "+4 prosperity a turn". Wealth is the buildings' wealth, as the game shows a building's; the prosperity they add each turn is on its own line. The tooltip lists each estate's wealth and prosperity.
- **Goods from a trade node on the turn your merchant arrives.** The game sends no event when a character stops moving, so 0.8.16 saw an arrival only when the merchant was deselected, and the Market showed the goods a turn late. While one of your merchants is selected, his position is read each second; when he reaches a node, the Market is worked out again at once and the node's slaves join the realm's slaves that turn.
- **Royal Reserve:** tier I makes 5 furs (was 10).
- **The Province Effects row.** If the row is not found, the log now records what stands under the "Province Effects" heading, for the next fix.

## 0.8.16 — 18 December 2026

Fixes and changes from the first test of 0.8.15 (Sicily, six turns, 18 December).

- **The rankings draw again.** The game's Lua has no `math.huge`, and 0.8.15's rankings stopped at it, so the panel opened empty. The chart's scale no longer uses `math.log10` either.
- **Seven estate slots to start.** A province opens with seven estate slots; the eighth opens at level II of its settlement, the ninth at level III and the tenth at level IV. 0.8.14 and 0.8.15 asked the settlement for its slots, which answers nothing in the game, so no slot was ever shut; the town's level is now read from the region's slots, as the new-campaign hand-over reads them. An estate already standing in a shut slot stays.
- **A Guild is capped at its town's level.** A Guild estate cannot be built or raised above the tier of the settlement's main building; its card shows "Town level II" (or the level it needs). This holds for the AI too. A Guild already above it stays.
- **Customs work through the game's own trade income.** The crown's money from trade is the trade income Trade & Finance and the top bar show. The customs setting changes it through the game's own trade-income effect, the one its technologies use: Low -25%, Normal as the game pays, High +25%, Very high +50%. The setting still sets public order and the merchants' share. 0.8.15 tried to make the game pay a computed figure each turn; the script can read only a realm's trade value, not what the game pays, so the steering could not be checked (its check failed on turn 3 of the test) and is gone; its bundles come off on the first turn.
- **The Market's trade section** shows goods, not florins: the goods exported and imported (with amounts in the tooltip) and the trading partners. The customs section gives the crown's trade income change and the merchants' share as prosperity a turn; each customs tab's tooltip shows what that setting would give. The plaque at the top reads "Customs: Normal". Florin figures did not match the game's own and are no longer shown.
- **Trade nodes bring their whole yield.** A merchant at a node brings in its goods every turn while he stays (shared with any other of your merchants there), whatever the realm needs: they land at the capital as the realm's own, and what the realm does not use is sold to its trading partners. 0.8.15 bought only what the realm and its partners lacked, so 30 gold came in as 9 and 30 slaves as none. Slaves from a node join the realm's slaves (10 a unit).
- **Sub-Saharan gold.** The node south of Ghadames and Germa is renamed from "Gold of the Sudan". Its message no longer speaks of half the world price or buying nothing.
- **Merchants.** A merchant at sea is listed as "At sea off" the nearest province, with how far the nearest node is, and "no trade". A selected merchant shows a plaque over the character details at the bottom left: the goods he brings in at a node (with the good's icon), his trade mission or contract, or how far the nearest node is.
- **Growth is the game's own again.** Buildings give growth as in MK1212; population drives recruitment and demand only. The growth-from-population bundles come off a province at a time. Prosperity's growth and the staples' shortage penalty stay.
- **Estates' wealth as wealth a turn.** The Province strip shows "Estates: +410 wealth a turn" in place of a percentage, with each estate's share in the tooltip. A new campaign puts the estates' wealth in place as the hand-over ends, so the first turn's forecast counts it; a loaded game does the same for your provinces.
- **Prosperity, explained.** Its tooltip says what it is: the wealth a province has stored up, from 1212 and since, apart from its estates' wealth each turn. Estate and building effects say "Prosperity: +2 a turn" where they said "Town wealth".
- **No prosperity marker beside public order.** 0.8.15's marker found the wrong public order number and floated over the building cards. Prosperity shows on the Province strip and as its own Province Effects icon.
- **The Province Effects row.** The row is found from one of State of the Realm's own icons, by a walk through the interface (0.8.13 to 0.8.15 looked for it by name and found only an empty, hidden row). There, State of the Realm's icons are hidden except the province's prosperity and its estates' wealth; the game's and MK1212's own icons stay, drawn closer together if needed. The log records the way down to the row, or the icons it saw if it found none.
- **A message when an estate is finished,** at the start of your turn and placed at its settlement, as the game announces a finished building: its name, tier and effects.
- **The ledger.** A staple your people need always has its row (Timber showed only in the bottom line on turn 1). Goods from trade nodes, slaves among them, appear as goods made. Grain stands in for rice: where a realm cannot get rice at all, its people's want of rice is a want of grain, so grain is no longer sold abroad while the food staple runs short. The bottom line reads "Wanted but neither produced nor imported", in the ledger's own type.
- **Text.** The build menu's title is "Infrastructure slot" (and so on); estate names use "&" ("Roads & Tolls", "Dikes & Drainage", "Lighthouse & Coastal Watch"); two lines of a card's name and its cost fit in the menu.

## 0.8.15 — 18 December 2026

Trade and prosperity, rebuilt as agreed on 18 December. State of the Realm no longer moves money itself: every gain and loss is an effect the game applies, so the game's forecast, Trade & Finance and the province panel agree with what happens.

- **Prosperity replaces town wealth.** Each province stores a number that places it in one of six levels: Destitute (below 50: -10% wealth, -2 growth), Poor (50: no effects), Modest (200: +5% wealth), Prosperous (600: +10%, +1 growth), Rich (1,200: +20%, +2) and Opulent (2,400: +30%, +3). Buildings and estates add to it each turn as town wealth did; the merchants' share of trade adds a point for every 100 florins; the land tax takes 1% (Minimal) to 7% (Very high) of it each turn, never below Poor. Sacking takes 80%, occupying 10%, razing all; a turn of raiding takes 5%. Only sacking and raids reach Destitute.
- **Starting prosperity.** Rich: Baghdad, Cairo, Alexandria, Damascus. Prosperous: Venice, Genoa, Rome, Sicily (Palermo is not on the map; Syracuse is Sicily's region), Seville. Modest: Paris, London, Antwerp (the region whose key is Cologne's), Tournai (Flanders, for Bruges and Ghent), Milan, Pisa (Tuscany, for Florence), Constantinople, Marrakesh, Córdoba, Tunis, Urgench (Gurganj). Samarkand is not on the map. Everywhere else starts Poor (100). A 0.8.14 campaign keeps each town's wealth as its prosperity where that is higher.
- **Demand by class.** Every province's peasants (with slaves), burghers (with tribesmen and foreigners) and nobles want their goods from the first turn: peasants grain, rice, salt, wool and timber; burghers cloth, wine, honey, olive oil, dates, sugar, paper, glassware, manufactured goods and beeswax; nobles silk, fine clothing, spices, saffron, incense, furs, gold, silver, ivory and horses. Iron, glass, stone, copper, flax, hemp and cotton are wanted by buildings only. A province wants more the richer it is (0.5 to 2 times), and a class reaches one step up when prosperous. The rates are set from the campaign's own start: staples about level, everyday goods a little short, luxuries two and a half times short. Prices move demand (a good at twice its base value is wanted half as much; Rich and Opulent provinces feel half that); staples ignore price.
- **Each good's state.** For each good, a realm's balance is what it makes less what it needs. A surplus is sold to its trading partners, a shortfall bought from them; a realm never buys and sells the same good. A good is Fulfilled (its bonus applies), Partial or No access. Once Fulfilled it stays so until supply falls below 95% of the need. Only staples cost something when short: grain (with rice), wool and timber, -1 public order in every province when short and -2 public order, -1 growth with none.
- **Customs** replace the trade tax: Low (10%, +1 public order), Normal (20%), High (30%, -1) and Very high (40%, -2), taxed on every trade at each realm's border, out and in. What is left after both realms' customs is the merchants' share, half to each realm's provinces (the exporter's to those that made the goods, the importer's to those whose need they filled). The AI sets its customs by character and circumstance: merchant realms (Venice, Genoa, Pisa, Flanders, and realms with large trade bonuses) low, realms at war high, at war and short of money higher still.
- **The crown's customs are the realm's trade income.** The game's own trade-income effect, the one its ports, markets and technologies use, is set on every realm each turn so that the game pays the realm's customs, with its ports', markets', technologies' and faction trait's trade bonuses on top (the game's own tables, read at launch), and nothing of its own trade besides. The game's base trade income is measured each turn from what it paid and the effect in force. Florins are set once at launch so that the world's customs at Normal start near the game's own world trade income. If the game's payment twice misses what the effect asked for by more than 30%, the game's own trade income is kept for every realm and the log says so.
- **Estates' wealth is the region's own.** It is added to the region's wealth as a share of it (a game effect the game taxes and shows in the forecast), and the script's land-tax payment on estates ends.
- **Gone:** coinage, inflation and deflation; the old trade tax's crown and merchant shares, land tax on trade and tariffs; payments by script; the "great surplus" and "Enough"; shortage penalties for goods other than staples; the luxuries penalty. Old saves have these bundles taken off on their first turn.
- **The Market panel is a ledger:** each good made, needed, bought or sold, its state and its price, under its class. On the left: the four customs settings (they take effect at once, in the forecast), this turn's trade and customs, the crown's trade income next turn, the merchants' share, the realm's provinces by prosperity level and last turn's gains and losses, staples short, merchants, supply lines and the Fulfilled goods' bonuses.
- **Prosperity on screen:** on the Province strip's gold tab, and beside public order on the province details, with its effects and last turn's gains and losses in the tooltip. The rankings' Towns line is now Prosperity.
- **Checks logged in play.** Check 1 (the trade line): each of your turns, what the game paid against what was expected. Check 2 (a set amount shown in the forecast): not needed, since customs ride on the game's own trade line. Check 3: how many regions' people by class and which land tax call were read. Check 4: where prosperity was placed beside public order, or that it was not found.

## 0.8.14 — 18 December 2026

After the test of 18 December afternoon (the Duchy of Lesser Poland, a new campaign):

- **The Province strip drawn whole.** Its parchment, name plate, selection frame, card frames and the building box's picture frame were 0.8.12 layouts that the game tiles at the image's own size: the parchment broke with a torn edge in the middle of the slots, the name plate repeated and was cut square, the selection frame lost its bottom edge, and the box's frame became four panes. They are now built as the settlement panel builds the same images: the parchment keeps its torn ends with the corner piece over its right end, the plate keeps its ends, and the frames keep their corners.
- **Empty slots in their kind's colour** again: a thin coloured outline over the parchment with the game's "+", as 0.8.11 drew them. The pale squares are gone.
- **Damage as the game shows it.** A damaged estate keeps its kind's frame; the game's cracked overlay lies over the picture and its red bar stands at the right, as on the settlement's damaged buildings. The building box shows the same.
- **The town wealth tab** is in the light capitals of the settlement's own gold tab, centred. The dark text sat low and ran into the tab's lower edge.
- **The last two slots open with the town.** The ninth (farmland or coast) opens at level II of the province's settlement, the tenth at level III. A shut slot is greyed, with a lock and the level it needs, and nothing can be built there, by the player or the AI, until then. An estate already standing in one stays.
- **The build menu** shows each choice's cost and time only. A choice the treasury cannot pay is shaded, as the game's own build menu shades it ("too costly" is gone). The menu is at least as wide as its title ("Royal Reserve I" was cut short over a single card).
- **The Pope's missions to build a religious building count a religious estate.** A religious estate finished, or raised a tier, while such a mission stands marks it done. A mission for a major building needs a tier III estate, a legendary one tier IV.
- **Province Effects.** 0.8.13's tidy never found the row in game: it looked only under the province panel's name. It now looks three ways (the row's holder, the province panel, and one of our own icons on the selected province) and the first passes of each session write what each way found to the goods log.
- **Rankings.** The button opened nothing in game and wrote nothing to the log. An error opening the screen is now written to the log; the first opens of a session say what was drawn and where; a second click straight after opening no longer closes it; and the screen is placed on the interface's own size when the root's size is not plausible.
- **Market:** the State column's icon no longer covers the start of "Surplus".
- The mock that checks each release now draws a 0.8.12 layout as the game does (the image repeated at its own size), and reproduces the faults of the 18 December screenshots before checking the fixes.

## 0.8.13 — 18 December 2026

After the test of 18 December midday (eleven points on the look of the new screens, the trade nodes and the furs):

- **The cause of most of the visual faults.** The game draws one of State of the Realm's images at the size its layout declares; resizing it from the script does nothing. Every frame, parchment, tab, rule and graph line 0.8.12 drew at a size of its own came out at its default size: the see-through build menu, the short rules under the market's headings, the misplaced tax tab, the rankings frame too small for its contents, the missing graph lines. Each of these pieces is now a layout of its own at every size it is drawn (266 of them, made at launch), set up as the game's own layouts set up the same image: its own size, tiled or stretched, and the margins that keep its corners and ends whole. Text never wraps by itself either: every text is now measured in the game's own type and broken into lines, or shortened, to fit its place.
- **Icons that show.** The goods' and effects' icons were white squares: the game draws an image from a layout only out of a skin folder. They are now copied into State of the Realm's own skin folder at launch, from MK1212's pack, State of the Realm's own files, or the game's own packs (the launcher now gives State of the Realm read-only access to the game's packs for this).
- **The province build menu** is a solid panel above the strip, in the game's frame and parchment, with a title. Each choice is a card with its name and its cost and time beneath it (or "Needs research", or "too costly"); a choice you cannot take is veiled, not see-through. Demolish, Cancel, Call off and Repair are cards in the same menu.
- **The building box** sits just above the game's own province panel at the bottom left, so neither covers the other. It is as tall as its contents need, its descriptions are wrapped to its width, and effects that do not fit are counted at the bottom.
- **The town wealth tab** on the strip is drawn at its full width, with the text inside it.
- **The market panel:** icons for every good and state; the gold tab sits behind the chosen tax level only; the rules sit centred under their headings; the left page is laid out to its height, so no section runs past the bottom (a long list ends with "and N more"); good names fit their column ("Manufactures" where "Manufactured Goods" would not); the State column is wide enough for its words; the column headings are in smaller type so they do not run together. A town's small use of a good shows as a decimal rather than 0.
- **The rankings screen** is rebuilt from the pieces of MK1212's large panels: the double frame, the name plate, the bars and parchments, at the sizes they are drawn. The realms' flags sit in three rows across the top; the chosen realm's leader portrait (from MK1212's own table of which party leads which realm) and its places on the left; the measures' tabs, a graph with real lines in each realm's colour, its key and the leading realms on the right. A fallen realm's flag is greyed and its line falls to nothing and stays flat.
- **The Rankings button** is now part of the game's button bar, a second copy of the Decisions button beside the Market button, so it is the same size, in line, with its icon centred.
- **Goods from trade nodes enter the game.** What a merchant buys at a node now lands at the realm's capital as the game's own production of that good, so the game's Trade & Finance screen shows it and buildings that need it can be built. It goes when the merchant leaves.
- **Merchants buy only what someone needs.** A merchant at a node buys what his realm lacks of its good and what the realm's trading partners lack (to sell on), up to his share of the node's goods. A realm with all the furs it needs, whose partners have their own, buys none: the market panel says "no buyers", and the merchant is better moved. A good the realm did not know becomes known when he buys it, and its towns start to want it.
- **Towns buy a little of everything.** A town now buys its full share of staples at 200 town wealth (was 250), everyday goods at 400 (500), fine goods at 800 (1,000) and luxuries at 1,500 (2,000), and even a poor town buys a small share of each (5%, 3% and 2%). A town of about 300 town wealth bought no furs at all before.
- Saves from 0.8.12 load; merchants' goods at the capital are kept in the save.
- **The Province Effects row at the bottom left** no longer fills with State of the Realm's icons. Each kind and tier of estate, the goods from trade nodes, trade and town wealth and the growth from population put an effect on the province, and the game drew an icon for each, so a built-up province's row ran off the screen. Those icons are hidden from the row (State of the Realm's own panels list the same effects); the game's and MK1212's own icons stay, in one row, centred where the game centres it. 0.8.4 to 0.8.8 looked for the row under the wrong names; it is now found by its own name in the province panel, with no search through the rest of the interface. Should the remaining icons ever not fit, even drawn closer together, the row is hidden rather than left to run off the screen. The goods log notes what the first few tidies found.

## 0.8.12 — 18 December 2026

After the test of 18 December morning (a crash, and eleven points on the province strip, town wealth and the market):

- **The crash.** The crash report shows the game failing inside `faction:trade_value()`, called by State of the Realm's goods ledger during another faction's turn (Toulouse's). The script kept each faction's game object from the start of the round and asked it for its trade value later; by then the game had dropped the faction behind it. Every call now asks the game for the faction afresh, and the stored objects are cleared once the round's world pass is done.
- **The strip opens in colour.** 0.8.11 lowered the strip's drawing priority so the settlement's build menu could open over it; the redrawn cards kept the game's default priority, which greyed the strip until the Province button redrew it. The priority change is gone. The strip now steps aside when a settlement slot or the building browser is clicked, and comes back when the menu closes.
- **The settlement's look, piece by piece.** The strip is rebuilt from the parts of MK1212's settlement panel, read from the game's layouts: the same tooltip frame, stone bars and parchment, the title plate ("Estates of" the province), and a gold tab for the town's wealth. The cards are the settlement's cards: the same frame, tinted by kind of estate, the same picture size and the same silver numerals, at the settlement's size. Text is measured before it is placed, so it no longer runs over the cards.
- **The building box at the bottom left.** Selecting an estate opens a box in the place and style of the settlement's building overview: its name, the province, a large picture with its tier, its description, its state, and its effects, each with the game's own effect icon.
- **Converting estates.** An estate can be converted into another of the same tier, as a settlement building can, from the convert icon on its card: a Pig Farm II into Grain, Cattle, Sheep, a Horse Stud, Timber or a Royal estate, for example.
- **Demolition takes a turn, one tier at a time.** Demolishing an estate takes one turn and takes it down one tier; a tier I estate goes down to an empty slot. A demolition can be called off before the turn ends.
- **Goods on the turn after the order, as in the settlement.** Estates now finish at the end of their owner's turn, so they are in place when the next turn starts, and the game's own Trade and Finance screen counts their goods from that turn.
- **Town wealth counts in the game's income.** A town's stored wealth now raises its region's wealth: "Wealth: +X% from the town's wealth" in the province's effects, one percentage point for every 20 the town holds, up to 300%. The game counts it in the settlement's income and taxes it at your tax rate. The script no longer pays town wealth into the treasury itself. The line under the settlement panel's slots is gone; the town's wealth and its bonus are on the strip's gold tab.
- **The Pig Farm's religion.** A Pig Farm took 2 from the state religion. It now takes 1 from Judaism and 1 from each Islamic religion (Sunni, Shia, Ibadi). Any negative religious effect now names its religion rather than being counted against the state religion.
- **Sounds.** The game's own construction sounds play: build, upgrade, convert, cancel, demolish, repair, and the panel opening and closing. The names come from the campaign sound bank in the sound pack.
- **The market panel, restyled.** Headings in the game's heading style with its rules, each good with its resource icon, icons for the state of each good (traded, surplus, shortage), and the game's gold tab behind the chosen tax level.
- **Faction rankings (new).** A Rankings button beside the College of Cardinals and HRE buttons opens a screen laid out like the campaign selection screen: the faction leader's portrait and places on the left, and on the right a graph of the realms over time. Six measures: territory, population, armies, treasury, trade and towns. Choose the realms to compare by their flags (up to eight); fallen realms are greyed out and their lines flatline. A table of the leading realms sits under the graph. The history is sampled every turn and saved with the game; past 60 samples the oldest half is thinned.
- **The Fur road** (the northernmost off-map node) moves south-west out of the Urals, to where an army can reach it.
- Saves from 0.8.11 load; orders in progress carry on. The rankings start from the turn the save is loaded.
- Checked against MK1212's Workshop update of 18 December 2026, which changed only unit tables in the compbuild pack (new Sicilian and Neapolitan units, Nicaean unit renames, Trebizond garrisons). Nothing State of the Realm reads or changes was affected; the launcher rebuilt cleanly.

## 0.8.11 — 17 December 2026

After the evening's feedback on the look of the province system (not yet tested in the game):

- **The Province panel is now a strip above the settlement panel**, of the settlement panel's own size and skin: the game's stone bar and parchment, the province's name on a plate, and the ten estates as cards of the settlement's size in two rows of five, each with the tier numerals the settlement's cards carry. It opens with the settlement panel and follows the settlement selected; the Province button hides and shows it. Clicking a card opens the choices above it, as the settlement's build menu does: picture cards with the cost, the effects and any missing research in their tooltips; clicking a choice builds it. The left part shows the province (coastal or inland, what its estates pay, the town's wealth) and the chosen estate with its cancel and demolish actions. The strip is drawn under the settlement panel's own menus, so the settlement's build menu opens over it. The full-screen panel, its "Back to the settlement" link and its effect lists are gone; the effects are in the cards' tooltips, as the settlement's are.
- **Town wealth on the settlement panel.** The town's wealth and its growth a turn are written on the settlement panel itself, under its building slots, with the breakdown (settlement buildings, estates, land tax) in the tooltip.
- The pieces of the game's own skin (the bar, the parchment, the plate, the numerals) are used where the game keeps them, so a Byzantine or Islamic faction's skin applies to the strip as to the game's panels.
- Sounds: the names of the game's construction sounds are in `event_data.dat` in the game's sound pack, not in the program; still to come.

## 0.8.10 — 17 December 2026

After the test of 17 December evening (no crash; five points on the province estates):

- **Goods on the turn they finish.** An estate finished at the start of a round now produces from that round, as a settlement building does. Province construction moves on once a round, before any faction's goods or trade are counted, so an estate that finishes counts in that round's market for every faction. An order placed this turn still takes its full time.
- **Farms grow like the settlement's farms.** A tier I Farm (Farmstead) grows into Grain, Cattle, Sheep, Pigs or a Horse Stud at tier II, and a tier II Grain estate into Grain, Flax, Hemp, Cotton, Rice or Dates at tier III, as MK1212's agriculture buildings branch. The panel shows the choices as picture cards under "Grow into:", each with its cost and time or "Needs research". The Farm keeps producing while it grows. The AI takes the same branches.
- **Île-de-France is coastal.** The Paris province reaches the Channel through Brittany and now has two coastal slots in place of two of its five farmland slots.
- **Construction sounds (not yet).** The panel is ready to play the game's build and demolish sounds, but the sound names are inside the game program, which this script can't read. They will be added once the names are known.
- Saves from 0.8.9 load; orders in progress carry on.

## 0.8.9 — 17 December 2026

After the test of 17 December afternoon (a crash on turn 10, during the player's turn):

- **The crash, again.** The crash report shows the same place in the game's interface code as the crashes of turn 2 and of 0.8.2. The repository's README found the same place in September: reading the interface from the mod's Lua crashed the game there (`+0x214f348`; these crashes are at `+0x214f548`). The trace shows State of the Realm's own timers did nothing in the 24 seconds before this crash, but some interface work was not traced. This version takes out more of it and traces the rest:
  - the search for the Province Effects icons is gone (0.8.4 to 0.8.8 never found them, and it ran on every settlement selected); the estates' icons stay in that list;
  - the Province panel's tab label and the settlement panel's help button are found by name, with no walk through the panel;
  - the trade-node markers are removed once, through the call that placed them (0.7.9 to 0.8.8 removed each twice, through both calls);
  - the trace now records every point where the script touches the interface: panels opened and closed, characters and settlements selected, clicks, the top bar's icon tidy-up, markers placed and removed, and tooltips set.
- **Town wealth in the Province panel.** The estates' town wealth was counted (the realm's towns grew +38, +55, +64 and +72 a turn as estates finished) but shown only as a realm total in the market panel. The Province panel now shows the town's own wealth and what it gains each turn, split between settlement buildings, estates and the land tax.

## 0.8.8 — 17 December 2026

After the test of 17 December (the game crashed at the end of turn 2):

- **The crash.** The macOS crash report shows the game failing while redrawing its interface, at the same point as the 0.8.2 crash. Two things State of the Realm did to the interface are gone or guarded. 0.8.6's search for the Province Effects icons walked the whole interface, hidden parts included, and re-laid out every effect list it found; it now looks at that one list by name, as the top bar's icons are handled. The Province button's placement touched the settlement panel while the game was taking it down at the end of the turn (the goods log shows "attempt to perform arithmetic on local 'ox'" eleven seconds before the crash); it now leaves a panel that answers no position alone, and finds the help button once. Between the end of your turn and the start of the next, the Province panel does no interface work at all. A new file, `sotr_trace.txt`, records each step State of the Realm takes, so the last lines will show where any further crash happened.
- **Plain Province panel.** One flat sheet across the panel in place of the parchment pages: no torn edges and no fold down the middle.
- **Research.** Each estate tier needs the research its settlement building needs: Olive Groves III needs the technology that unlocks the settlement's tier III olive building. MK1212 lists one technology per tech tree, and any one of them unlocks the tier, as in the settlement. Estates with no settlement building of their own follow a similar one: roads the market, dikes the farms, watchtowers the garrison, the lighthouse the trading port, and each guild its trade's building. A locked choice shows "Needs research" and its tooltip names the technology; the AI follows the same rule.
- **Fishery copies the Fishing Docks**: food from fishing, food from fishing in adjacent provinces, wealth from maritime commerce, town wealth, peasantry growth, squalor and public order, tier for tier (Fishing Huts at half the docks' level).
- **Town wealth from estates.** Each estate adds the town wealth its settlement building adds ("Town wealth: +2 a turn" for a Fishery); roads and the lighthouse add a little.
- **The game's own words.** Every effect in the panel and its tooltips uses the game's wording: "Food: +60 from fishing", "Wealth: +10% from maritime commerce" (the lighthouse's "sea trade wealth"), "Religious influence: +6 state religion", "Resource production: 40 olive oil".
- **Trade income capped.** A realm's trade now brings in at most twice the engine's own trade income for it. On turn 2 Sicily sold 43% of the world's market exports, so the world factor alone still paid it about seven times the engine's trade income (+11,754 on a 14,568 treasury).
- Cancelling and demolishing estates are logged.

## 0.8.7 — 17 December 2026

A second check of 0.8.6, and the trade charges. Start a new campaign for this version: saves from earlier versions are no longer supported.

- **Fix: trade charges now apply.** The same rule that kept estates free (the game ignores a negative treasury change) meant the trade model never took back the engine's trade income when it was larger than the crown's share and tariffs, and never charged a negative land tax on trade. The engine's trade income taken back, the crown's share and tariffs, and the land tax on the merchants' trade now make one change to the treasury each turn, for every realm. A charge never takes more than half of what is in the treasury in one turn, and nothing from an empty treasury. The goods log shows the change, what was applied and the treasury after it; the market panel shows the net change.
- **Fix: trade paid several times the engine's own trade income.** The conversion between the market's prices and the engine's trade income was set once, on the first round of a campaign, when the world's market had hardly started: sales of 333 against 64,522 of engine trade gave a factor of 194. As trade grew, Sicily's crown was paid about ten times the engine's trade income. The factor now follows the world's ratio every round.
- **Fix: raids.** 0.8.6 read the armies' stance as text; the game gives it as a number. Raids are now read from MK1212's own list of generals in raiding stance (kept for its population losses, and updated the moment a stance changes), with the armies' stances as a second check. The goods log lists your provinces being raided each turn.
- **Province panel:** the game's parchment is made for about 650 wide, so the panel uses two sheets that meet in the gap between the fourth and fifth columns of cards, rather than one stretched sheet. The build choices sit six to a row, and "Back to the settlement" is at the bottom of the right page.
- The AI spends at most 60% of what it holds above its reserve on estates each turn, now that estates cost it real money.
- Removed: the 0.8.4 turn-start payment for old orders, and the script restriction that greyed farms out of the settlement menus (the menus no longer offer them at all).

## 0.8.6 — 17 December 2026

After the test of 17 December:

- **Fix: estates now cost money.** The game ignores any treasury change of zero or less (MK1212's College of Cardinals script documents this), so no estate charge since 0.8.0 ever left the treasury. Charges now go through the same wrap-round method MK1212 uses for the College: a building, upgrade or repair is paid the moment you click it, and the goods log records the treasury after each one. The turn-start payment from 0.8.4 is gone; orders that a 0.8.4 or 0.8.5 save left unpaid are charged at your next turn. Cancelling refunds what was paid.
- **Fix: the new-campaign hand-over removes buildings completely.** The game's dismantle takes a building down one tier per call, so 0.8.4 left Syracuse's Salt Deposit II standing as a Salt Deposit I. The hand-over now dismantles each slot again, up to five more times, until it is empty.
- **Farms, resource buildings and monasteries are gone from the settlement build menus**, rather than shown greyed out. Their chains are taken out of every culture's build list and nothing upgrades into them; the Catholic church and military-order branches stay in the settlement. Buildings already standing in a campaign under way stay where they are, and can no longer be upgraded.
- **The Province panel uses the whole window**: one parchment across both pages, the ten estates as large picture cards in two rows of five, each in a hollow frame of its kind's colour. An empty slot is a faint card with a "+", as on the settlement panel, in place of the solid coloured blocks.
- **Build choices are picture cards**, like the game's own construction menu: each choice shows its building's art with its name, cost and turns beneath, and its full effects in the tooltip. Farms show their tier II picture, as MK1212's farms share one picture at tier I. A built estate shows its upgrade as a card; a damaged one shows its repair.
- **Estate goods count in the game's own Trade and Finance screen.** Each estate's effect bundle now carries the same production effect the matching settlement building has, so the region produces the good in the game's own economy as well as in the State of the Realm ledger.
- **Monasteries and khanqahs strengthen the realm's faith**: +2 religious conversion a turn per tier (+3 for a tier IV khanqah) and up to +2 public order. The panel lists the conversion as "conversion to the realm's faith a turn".
- **The estates' bundles are hidden from the Province Effects icons** at the bottom left of the map. 0.8.4's search skipped hidden parts of the interface and found nothing; the game's effect lists are now searched directly and each entry is matched by its name or its tooltip. The goods log lists what it found the first few times.
- **Raiding damages estates.** An army in raiding stance in a province, the owner's own included, halves what the province's estates make and damages up to two estates at the start of each of the owner's turns. A damaged estate makes and gives nothing until it is repaired, for a quarter of its tier's cost, paid at once. The AI repairs before it builds.
- The new-campaign hand-over and the settlement menus also cover the farms of the settled migrant cultures and the game's own Attila farms.

## 0.8.5 — 17 December 2026

- The Province button now has one place: in the settlement panel's header, just left of its "?" button, whatever the number of rows of slots. It was placed once from the slot area while the panel was still laying itself out, so it landed on the slots or below them; it is now placed again a moment after the panel opens. If the "?" button cannot be found, the button goes to the header's top right, and the goods log lists the panel's pieces so the place can be refined.

## 0.8.4 — 17 December 2026

After the test of 16 December:

- **Fix: free money.** Ordering an estate took no money (the game ignores a treasury charge made from a click during the turn) while cancelling refunded the full cost. Orders are now paid at the start of the player's next turn, and the goods log records the treasury before and after. Cancelling an order not yet paid costs and refunds nothing; cancelling one already paid refunds it. Orders in saves from 0.8.0 to 0.8.3 count as unpaid. The AI still pays at once, as it builds at the start of its own turn.
- **Fix: clicks reaching the wrong choice** (picking Pig Farm built Roads and Tolls). The texts under the cards were wider than they look and lay over the choices on the right page; they no longer take clicks (the cards do), and every redraw gives the panel's pieces new names.
- **Pictures:** the cards were white because the game would not draw MK1212's art from where MK1212 keeps it. The 126 pictures (card size and large) are now copied into our own skin folder at launch, the way the market's table styling is drawn.
- **Look:** larger cards spread across the left page; each framed in the colour the settlement panel uses for that kind of building (green farmland, blue coast, purple religious, gold special resource, red guild, slate infrastructure), the selected card in gold; short names under the cards (the full name in the tooltip); the right page's title names the selected estate (it showed "dy_faction_name"), with its large picture beneath.
- **The estates' effects no longer crowd the settlement's own effect list** at the bottom left of the map; they are hidden there and shown in the Province panel.
- **New-campaign hand-over switched back on**, with the slot keys the game uses (region:slot number, read in 0.8.3): one building is tried first and checked a second later, then the rest are handed over and checked; any building still standing keeps its place and its estate is taken back. Campaigns already under way are untouched.

## 0.8.3 — 16 December 2026

- Fix: a new campaign crashed after 0.8.2's hand-over began. The game's dismantle call takes a slot's key (a text), and 0.8.2 passed it the slot itself: the first building was removed, then the game's lists stopped answering (the goods log shows "attempt to perform arithmetic on a function value") and the game crashed. The hand-over is switched off; on turn 1 of a new campaign the goods log now records the capital's building slots and what each answers to, so the right slot key can be used in the next version.

## 0.8.2 — 16 December 2026

- A new campaign hands every settlement's farms, resource buildings and monasteries (and khanqahs) over to its province on turn 1, for every faction: each becomes an estate of the same tier in a free slot of its kind (farms to farmland, mines and crops to the special resource, monasteries to the religious slot), and the settlement building is demolished, leaving its slot empty. Where a province has no free slot of that kind, the better building is kept as the estate. It runs once per campaign, at the start only; saves of campaigns already under way are not touched.
- The goods log records which call the game offers for demolishing buildings and how many buildings were handed over; if the game offers none, nothing is demolished or moved.

## 0.8.1 — 16 December 2026

- The Province panel redrawn as in the mockup: the ten estates are picture cards on the left page, four to a row, each with its building's picture (MK1212's own building art), its name and tier, and its slot or building progress below; an empty slot shows a "+" and its kind. The selected card is framed in gold. The right page shows the selected estate's large picture, its effects and its choices (build, upgrade, cancel, demolish). 0.8.0 drew everything as text on the right page and left the left page empty.
- Scripts cannot set a picture on the interface, so each picture is a small interface layout of our own pointing at MK1212's building art (126 pictures at two sizes), built at launch like the market table's styling. If they cannot be made, the panel falls back to text.

## 0.8.0 — 16 December 2026

The province layer begins: province estates, as agreed on 16 December.

- **A Province panel.** A new button above the settlement panel opens the province's estates, the other side of the coin to the settlement's ten slots: ten estate slots per province (MK1212 has one settlement per province). Pick a slot to see what stands there and what can be built; build, upgrade, cancel (with a refund) or demolish. "Back to the settlement" returns to the settlement.
- **Slots:** one religious, one guild, two infrastructure and one special resource in every province; two coastal slots on a coast or a large lake (the Caspian and the Aral count), three on an island (Ireland, Sicily, Sardinia, Corsica, the Balearics, Cyprus, Crete, Rhodes, Zealand), none inland; the rest farmland (five inland, three on a coast, two on an island).
- **Four tiers** for every estate, built over turns and paid for from the treasury like any building.
- **Farmland:** grain fields, cattle pasture, sheepfold (wool), pig farm (not for Muslim realms), stud farm (horses), woodland (timber) and the royal reserve (furs and public order), plus flax, hemp, cotton, rice and date groves where the province's climate allows.
- **Special resource:** the province's own mine or quarry where the game gives it one (iron, gold, silver, copper, glass sands, stone, salt, beeswax, furs, great forest), or a crop of its climate: vineyards, olive groves, mulberry groves (silk), sugar cane, saffron or incense.
- **Religious:** a monastery for Christian realms (honey, and beeswax at tier IV) or a khanqah for Muslim ones; both now convert the province to the realm's own religion.
- **Infrastructure:** roads and tolls (roads, bridges and ferries, toll houses), dikes and drainage (irrigation, dikes, drained marshland), and watchtowers and outposts.
- **Coastal:** a fishery, or a lighthouse and coastal watch; both make a little salt (5 a turn). No saltworks or shipwright's yard.
- **Guilds:** one per province: merchants, masons, engineers, armourers, horse breeders, woodsmen, scholars, theologians, thieves, explorers, or shipwrights (coastal provinces only). Each gives a local bonus and a small realm-wide one.
- **How estates work:** each tier's effects (food, public order, conversion and the rest) are an effect bundle on the province, copied from the settlement building it replaces where there is one, so a grain field gives what MK1212's farm gave. Its goods join the market; its wealth is taxed at the land tax and paid to the treasury; MK1212's population script adds the growth of the building it stands for.
- **Farms, resource buildings and monasteries leave the settlement build menu** (460 building levels), for the player and the AI. Buildings already standing stay and keep working; the freed slots are for everything else. Settlements' religious lines keep the church and, for Catholics, the military orders.
- **The AI builds estates too**, from its own treasury: two farms first, then one of each other kind, then the rest of its farmland, then upgrades.
- Existing saves start with empty estates.
- Not yet: raiding damage to estates, guild balance (too many of one guild), the export slider, more commandments and faction rankings, all still planned for v0.8.

## 0.7.11 — 16 December 2026

- A merchant reaching a trade node now shows at once. When he stops moving there (checked a moment after his icon moves, or when a character is selected or deselected, since the game has no arrival event), a "Trade node reached" message names the node and its goods, and the market is worked out again on the spot: the goods, the trade figures and the top bar's trade income change the same turn, not at the next.
- Goods bought at a trade node are now part of the realm's stock: what the realm does not need is sold on to its trading partners, so a node earns trade income as well as goods (before, node goods only met the realm's own needs).
- The top bar's trade income now includes the land tax on the merchants' trade and on town wealth (0.7.9 paid both but did not show them there).

## 0.7.10 — 16 December 2026

- The merchant's sixth action, Acquire Business, as in Medieval II: against a rival agent, buys out his business and removes him from the game; meant for rival merchants holding a trade node or a trade mission. Unlocked by Trader (and Man of Means, for merchants recruited earlier). The game cannot limit an agent action to one kind of agent, so it works on any agent.
- A new trade node at sea: the Atlantic gold coast, off the coast south of Marrakesh (gold 20).
- Trade-node markers: the game offers a few kinds of marker and no custom icons (no anchor). For one test, the nodes cycle through the kinds the game may accept (move_to, select, look_at, objective, pointer); the goods log lists which node shows which, so the best can be kept for all.

## 0.7.9 — 16 December 2026

- Fix: town wealth and the merchants' share of trade were never taxed. Both were set on each region as a flat amount of wealth through an effect bundle, which the game shows in the province's effect list but does not count: a region's wealth breakdown sums its buildings only (Baghdad: the five building types add up exactly to its 5,286). Both are now taxed at the land tax and paid to the treasury directly (lowest 15%, low 25%, normal 35%, high 45%, highest 55%); the market panel shows what each pays. The merchants' share is taxed net of what the regions pay for imports, so a realm that imports more than it exports pays the difference. The old bundles are removed.
- Towns only want goods their realm knows, as discussed on 16 December: grain, salt and timber always; anything else only if the realm makes it or a trading partner does. A good that does not reach a realm's economy is neither short nor in surplus, so England is not short of rice nor a realm without olive groves or partners short of olive oil. Goods buildings need are unchanged.
- Trade nodes moved after the test of 16 December: Saharan salt and the two Sahara nodes to the edge of the fog south of Marrakesh and Germa; the Abyssinian ivory node, which sat on a mountain, to the Nile at the southern edge (Ivory of the Blue Nile); the two Zanj nodes off the Horn of Africa's coast (beyond its tip, and in the Gulf of Aden); the Fur road and Volga wax nodes to the foot of the Urals east of Bilyar.
- The trade-node markers show only while one of your merchants is selected, so the map's edges are not lined with arrows the rest of the time.

## 0.7.8 — 16 December 2026

- Trade nodes as in Empire: one good each, more of them, at the edges of the map (first guesses, to be moved after testing). Within 20 map units a merchant buys the node's good each turn, shared with any other merchants there, at half the world price: Gold of the Sudan (gold 30) and Saharan salt (salt 30) in the Sahara; the Fezzan slave road (slaves 30); Nubian gold (gold 20) beyond Dongola; Ivory of Abyssinia (ivory 25) at the southern edge; Zanj coast ivory (25), Zanj slaves (25) and Socotra incense (25) at sea round the Horn of Africa; Malabar pepper (spices 30) and Gujarat cotton (cotton 25) at the eastern edge of the Arabian Sea; the Silk Road (silk 30) at the eastern edge beyond Merv; Steppe horses (25) beyond the Volga; the Fur road (furs 30) and Volga wax and honey (wax 20) beyond Bilyar.
- Fix: the map markers were placed in the wrong coordinates. The game's markers use display coordinates, about half as far again from the map's corner as the logical ones the script reads, which put the Sudan marker near Mersa Matruh, the Nubian one on the coast of Oman and the eastern ones off the map. The markers are now placed through a fit from nearby towns' two positions (logged).
- Selecting a character logs its position in the goods log, so a node can be moved to a spot by selecting an army or agent there.
- Market panel: the goods ledger shows every good, in pages (click the line at the bottom); every merchant is listed, including those at sea, with how far each is from the nearest trade node; the trading-partner list is gone (the diplomacy screen has it); surplus bonuses use the freed room.
- The top-bar icon tidy-up no longer runs every two seconds; it runs when panels open or close and at the start of each turn. It was the submod's only repeating task, and a suspect for clicks going unanswered.

## 0.7.7 — 16 December 2026

- Towns buy goods with their town wealth, as agreed on 16 December. A town's demand for each class of goods grows with its stock of town wealth and reaches the full basket at 250 (staples), 500 (everyday goods), 1,000 (fine goods) and 2,000 (luxuries); with less it buys proportionally less, and it always buys at least a quarter of its staples. New campaigns start with towns at nothing, so demand starts low and grows as towns develop, instead of every good being short from turn 1. In the Ghurid test save (about 40 town wealth a town after three turns) towns now buy about a quarter of their staples, a twelfth of their everyday goods and a fiftieth of their luxuries. The Town wealth tooltip in the market panel explains it.
- The crown's trade income is unchanged, as decided.

## 0.7.6 — 16 December 2026

- Trade nodes moved to places merchants can reach (0.7.4's eastern points were off the map, and the Indian Ocean point was on land). A merchant counts within 25 map units: Sudan caravan route, in the desert just south of Germa (Germa itself counts); Nubian road, up the Nile just beyond Dongola (Dongola counts); Silk Road, on the road between Merv and Herat (both towns count); Fur road, in the forests just beyond Bilyar (Bilyar counts); Indian Ocean, in the Arabian Sea south of Hormuz (where the test merchant sailed; Hormuz harbour does not count).

## 0.7.5 — 16 December 2026

- Brought up to MK1212's Workshop update of 16 December 2026 (11 of 13 packs changed).
  - MK1212 now gives every subculture its own spy and assassin trees, each with two roots, so the merged Spy tree is rebuilt per subculture: the spy's intelligence half on the left (Surveillance, Local Agents, Subterfuge, Smuggler, Eyes & Ears, Black Market), a sabotage column in the middle (Arsonist, Sabotage, Sapping, Papal Intrigue) and the assassin's half on the right (Assassin, Thugs, Determined, Terror, Assault Unit, Opportunism). Gone from the Spy: Determined, Tracking and Misdirection (spy), and the assassin's Provision, Fear, Training, Coercion, Practice and Bodyguard. The assassin's skills unlock Assassinate, Exploit Corruption, Harass Army, Assault Unit and Guerrilla Activity for the spy.
  - MK1212 fixed three things the launcher used to patch: governors' temporary immortality, the buffer-state spear units and the HRE debug log path. Those patches are retired.
  - The goods turn now hooks MK1212's faction-turn start directly (it used to follow the retired immortality fix).

## 0.7.4 — 16 December 2026

- Trade nodes at the edges of the map, in place of 0.7.2's frontier towns. A merchant within reach of a node (25 map units) trades with the lands beyond it; the nodes are marked on the map where the game's script allows it (the goods log says whether it did). The points are first guesses, to be moved after testing: Sudan caravan route, far south in the Sahara (gold 40, slaves 30, ivory 20); Nubian road, up the Nile beyond Dongola (ivory 30, gold 20, slaves 20); Silk Road, at the eastern edge beyond Merv (silk 40, spices 10, horses 10); Fur road, on the steppe beyond Saqsin (furs 40, slaves 15, wax 15); Indian Ocean, at sea beyond Hormuz (spices 40, incense 15, silk 10).
- The merchant's own skill tree, modelled on the Priest's. Starting skills: Trader (unlocks Supply Trade, Organise Markets and Trade Mission; then +1 zeal) and Caravaneer (+10% / +20% movement). Root: Man of Means (+1 / +2 zeal; also unlocks the three actions, for merchants recruited before this version). Commerce branch: Black Market, Guild Ties (-5% / -10% civic building cost in the province), Banker (+5% / +10% wealth in the province). Dealing branch: Bribery (unlocks Bribe Deserters; then +20% critical chance), Cornering the Market (unlocks Disrupt Commerce; then +20% critical chance), Smuggler. Connections branch: Eyes & Ears, Silver Tongue (+1 / +2 authority), Bodyguard. Top: Merchant Prince (+10% / +20% commerce wealth in the province). Fear, Practice and Determined are gone from his tree.
- Fix: the merchant could not deploy in his own province ("you must unlock Organise Markets"): the game needs a skill to unlock every deployed action.
- Fix: the merchant cap stayed at 1 whatever the markets and ports. The agents table's cap is a ceiling, not a starting number; it is back to MK1212's 10, so each market, bazaar and trade-port level raises the cap. Their tooltips now say Merchants, not Assassins/Champions.
- Bribe Deserters, critical success: one unit loses 40% and the rest of the army a few men (two identical outcomes on one result, as in 0.7.2, are not something the base game ever does, and are a suspect for the crash).
- Date groves no longer depend on fertility, like camel herds: flat food 60 / 80 and farm wealth 250 / 350 at tiers III / IV.

## 0.7.3 — 16 December 2026

- Fix: the game crashed on launch from 0.7.0 on. 0.7.0 deleted the Assassin's actions from the agent actions table, but the base game's own tables still point at those records (which skill effect unlocks which action), and a pointer to a missing record stops the game loading. The champion's old actions now stay in the table, locked: nothing in the merchant's tree unlocks them, so he still has only his own five.
- The merged Spy tree now unlocks the spy's actions with six effects of its own, given by the assassin skills (Training, Knife Work, Thugs, Assassin, Coercion, Opportunism), instead of pointing the base game's unlock effects at other actions. Their tooltips read "Enables: …" as before.

## 0.7.2 — 16 December 2026

- Off-map trade. A merchant at or beyond the caravan towns at the edge of the map trades with the lands beyond it. Each frontier's goods a turn are shared among all the merchants there (any realm's), are bought whatever the realm already has (so they can make a surplus), and cost half the world price. The market panel shows each merchant's frontier and what he is buying.

  | Frontier | Where the merchant stands | Goods a turn |
  | --- | --- | --- |
  | Saharan caravans | South of Marrakesh, Ghadames or Germa | Gold 40, slaves 30, ivory 20 |
  | Nubian road | South of Dongola or Lalibela | Ivory 30, gold 20, slaves 20 |
  | Silk Road | East of Urgench, Merv or Herat | Silk 40, spices 10, horses 10 |
  | Fur road | North or east of Bilyar or Suwar | Furs 40, slaves 15, wax 15 |
  | Indian Ocean trade | In Hormuz or Aden | Spices 40, incense 15, silk 10 |

  "At or beyond" means within 40 map units sideways of the town and no nearer the middle of the map than it, so standing in the town counts. Slaves bought add to the realm's slave stock as other slave imports do.
- Ivory, a new luxury good no region makes; it comes only from the two African frontiers. A surplus: -5% / -10% religious building cost.
- Bribe Deserters never takes a whole unit: one unit loses 40% of its men; on a critical success, two units do (the engine may pick the same unit twice).
- The goods log records the frontier towns' positions when a session starts and, each turn, where each of the player's merchants stands and the nearest frontier town, so the frontiers can be tuned after a test.

## 0.7.1 — 16 December 2026

- One tree for the Spy, holding the spy's and the assassin's skills, as asked. A spy reaches rank 10 at most, so there are not enough points for both halves: the player and the AI must make each spy more of a spy or more of an assassin. Spy craft on the left (Local Agents, Smuggler, Black Market; Sabotage, Sapping; Tracking; Misdirection), the assassin's trade on the right (Thugs and Knife Work for Harass Army and Assault Unit; Assassin and Coercion for Assassinate and Extort; Training and Bodyguard; Opportunism for Exploit Corruption), from one shared root (Eyes & Ears). The spy's three starting skills (Arsonist, Subterfuge, Surveillance) are unchanged.
  - Assassinate, Extort and Exploit Corruption are unlocked by the assassin's skills. Harass Army, Assault Unit and Military Training come over from the Assassin, unlocked the same way.
  - Fix to 0.7.0: the other Assassin actions it gave the Spy (Call to Arms, Sabotage Army, Oppress, Trap, Guerrilla Activity, Raid Settlement) were ones MK1212's trees never unlocked; 0.7.0's copies were open to every spy. They are gone.
  - The assassin's "Misdirection" is renamed Knife Work, so the tree does not show two Misdirections.
- The Merchant's own actions, one of each kind. None needs a skill.
  - Passive, Supply Trade: armies in his region replenish faster, also in foreign lands; +4% commerce wealth in the province. It replaces Military Supply, which MK1212's trees never unlocked (0.7.0's merchant had no action he could use).
  - Own province, Organise Markets: +10% commerce wealth while he stays.
  - Foreign province, Trade Mission: chosen once in a capital, it holds while he stays. In a trading partner's capital it is a trade mission; elsewhere a caravan contract through a partner you both trade with. For the player, a merchant who stands in a capital without it does nothing (the panel says "choose Trade Mission"), if the game lets the script see the choice; the goods log says which on the first turn. AI merchants count by where they stand.
  - Army, Bribe Deserters: one unit of the target army loses half its men, all of them on a critical success.
  - Settlement, Disrupt Commerce: -25% commerce wealth in the target's province for a turn; -40% for two turns on a critical success.
- The Merchant's skill tree (the Assassin's old set): Determined at the root, then Practice and Fear, Black Market and Smuggler, Eyes & Ears and Bodyguard.
- Merchants are recruited at trade ports and spice ports as well as markets and bazaars, and each level raises the cap.

## 0.7.0 — 16 December 2026

- The merchant, the first part of v0.7. Attila has three field agents and no varieties of them (its database has no agent subtypes), and MK1212 uses all three: the Assassin (champion), the Priest (dignitary) and the Spy. As agreed, the Spy takes over the Assassin's work and the champion becomes the Merchant:
  - The Spy gains the Assassin's Military Training, Call to Arms, Assault Unit, Harass Army, Sabotage Army, Oppress, Trap, Guerrilla Activity and Raid Settlement (Sabotage Building and Sabotage Walls it already had); it keeps its own Assassinate.
  - The Merchant moves half as far again as the champion did (5,250), keeps only Military Supply, and is recruited at markets and bazaars only (no longer at courts, taverns or brothels). A realm can have one merchant, plus one for every market or bazaar level it holds.
  - A merchant standing in a trading partner's capital is a trade mission: your realm buys that partner's spare goods before any other realm does.
  - A merchant standing in the capital of a realm you do not trade with opens a caravan contract through a partner you both trade with: the two realms trade as partners in the goods model while he stays. At war, or with no partner in common, he does nothing.
  - The market panel lists your merchants and what each is doing; the goods log counts missions and contracts each turn.
- Not yet: off-map trade nodes for merchants (next), merchant families (v1.0).

## 0.6.5 — 16 December 2026

- Fix: town wealth fell every turn. The engine's tax-level call answers a number where Normal is about 100 (61 to 65 for Burgundy at the second-lowest setting), which 0.6.3 read as the highest tax (-16 a town). It is now read in bands: up to 45 lowest, up to 80 low, up to 120 normal, up to 160 high, above that highest. The goods log records the player's reading when it changes.
- Growth from population now applies from the first turn (on loading, for the player), not from turn 2. The region's population tooltip shows how it works: "+N people a turn: +G growth (one point per P people)". The growth bundle's description says the same.
- Sanitation buildings (Leprosarium, Physician, Clinic, Hospital and their equivalents in every culture) raise the growth of nobles, burghers and peasants by +0.05% a tier, shown on the building with MK1212's own population-growth lines.
- The mint needs copper at tier II, silver at tier III and gold at tier IV.
- Production brought into line with MK1212 (20, 30, 40 at tiers II to IV for farms and workshops): wool, horses, the cash crops (cotton, flax, hemp, incense, rice, saffron, dates, at their usual shares) and the new workshop branches (Fine Clothing 10, 15, 20). They made 20, 40, 60 before. Buildings on map resources (mines, quarries, vineyards, silk, salt and so on) keep the engine's 20 to 80, since few regions have them.
- Jewish communities add +2, +4, +6, +8 town wealth a turn (tiers I to IV).
- Great works (tier V) add tier-V town wealth (+5 for civic works such as the Royal Theatre, +10 for those making a trade good) and feed 20 more people than the tier IV they replace (the Royal Theatre: -80 food instead of -60).

## 0.6.4 — 16 December 2026

- Industry for every culture, as agreed on 16 December. Every culture's workshop chain (major and minor settlements) gains the same branches off its first tier, so any realm can process any input it makes or imports; raw goods stay where the map's resources and farms are. Each branch needs its input good from tier III.

  | Branch (tiers II to IV) | Makes | Needs |
  | --- | --- | --- |
  | Wool Weaver, Cloth Hall, Drapers' Guild | Cloth | Wool |
  | Linen Weaver, Linen Workshop, Linen Weavers' Guild | Cloth | Flax |
  | Cotton Spinner, Cotton Mill, Fustian Workshop | Cloth | Cotton |
  | Tailor, Silk Tailor, Clothiers' Guild | Fine Clothing (new) | Silk |
  | Glassblower, Glassworks, Glassmakers' Guild | Glass | Timber |
  | Smithy, Metalworks, Smiths' Guild | Manufactured Goods | Iron (not for western, central, Iberian and Italian realms, whose own workshops already work iron) |
  | Joiner, Carpentry Workshop, Carpenters' Guild | Manufactured Goods | Timber (not for Slavic realms, whose workshops are already carpenters) |
  | Paper Maker, Paper Mill, Great Paper Mill | Paper | Flax (now for every culture, before for seven) |

  Branches produce 20, 40 and 60 a turn (Fine Clothing 10, 20, 30), keep the wealth and art of the culture's own workshop, and add town wealth like any building that makes a trade good. 462 new building levels in all.
- Fine Clothing, a new luxury: needed by towns like the other luxuries, base value 22, surplus +5% / +10% commerce wealth, -1% commerce wealth while short.
- Glassware is no longer a good towns need. Nothing in MK1212 produced it, so every realm was short of it; glass is now made by glassworks anywhere. (Cloth had no producer either, outside the Charlemagne campaign; the weavers fix that.)
- The Local and Export variants of resource and workshop chains can no longer be started. Variants already built stay and can still be upgraded, so saves load as before.

## 0.6.3 — 16 December 2026

- Fix: town wealth followed the trade tax; it now follows the land tax (the finance screen's tax slider), as intended: lowest +1, low -2, normal -4, high -8, highest -16 a town each turn. The script interface is probed for the realm's tax level on the first turn; the goods log records which call answered and the values it gives ("town wealth: land tax ..."). If none answers, every realm counts as Normal until we find the call. Moving the tax slider is also logged once, with what the game reports about it.
- Sacking: the engine works out sack and loot income from the settlement's wealth, so town wealth (counted as the region's wealth) already adds to it; sacking then also takes half the town's stored wealth.

## 0.6.2 — 16 December 2026

- Town wealth reworked, as agreed on 16 December. The whole stock now counts as the region's wealth each turn ("Wealth: N from the town's wealth"), taxed at the realm's tax rate like any other wealth, and there is no cap. It grows each turn by what the region's buildings add:
  - the settlement +1 to +4 by tier;
  - a building that produces a trade good +2, +4, +6, +8 (tiers I to IV);
  - farms and herds that produce no trade good +1 to +4;
  - the civic line +1 to +4;
  - markets, bazaars and trade ports +4, +8, +12 (tiers II to IV);
  - fishing ports +1 to +4; military ports +1 at every tier.
  - Each building shows its share as "Town wealth: +N a turn".
- The trade tax changes every town's wealth each turn: Minimal +1, Low -2, Normal -4, High -8, Very High -16. A town's wealth never falls below zero.
- A town under siege, raided or blockaded does not grow. Occupying takes 10%, sacking half, razing all (unchanged).
- The merchants' share of trade no longer feeds town wealth directly; it stays as trade wealth.
- The market panel shows the realm's town wealth and its change this turn. Towns start with none; stocks from 0.6.1 are dropped.
- Roadmap: settlement tiers 5 and 6 (and the upgrade lock after a sack) are paused and moved to the end for discussion.

## 0.6.1 — 15 December 2026

- Town wealth, as in Empire and Shogun 2. Each region keeps a stock of wealth in the save: it grows each turn by its settlement's tier times 20, plus a tenth of the merchants' share of the goods the region sold abroad, up to 4,000 per tier, and pays 2% of itself each turn as "Town wealth" (a flat wealth effect, "Wealth: N from the town's wealth", one icon per region). Occupying a town takes 10% of its stock, sacking 50%, razing all; the goods log records each loss. Rich trading towns become prizes in war. All figures are first guesses, to be tuned in play.
- Not yet: slower growth of town wealth under high taxes. The engine's tax level is not yet known to be readable by scripts; it comes with class taxation (v0.9).

## 0.6.0 — 15 December 2026

- Population drives growth, the first part of v0.6 (the write-back route). The engine's growth from buildings (371 building levels, plus their State of the Realm copies) is set to zero. Instead, each turn every region gets "Growth from population": the people its classes add that turn (MK1212's class sizes times its class growth rates, which buildings and research already set) converted into growth points.
  - The conversion is one factor per campaign, worked out on the first turn so that the world as a whole grows as fast as its buildings made it grow before, and kept in the save. The goods log records it ("growth: calibrated once").
  - A region whose people shrink (siege, famine, plague, raids) now loses growth; the bundle runs from -20 to +40 points a region.
  - Food, technologies and the engine's other growth sources are left as they are. Buildings no longer show "+N growth" in their tooltips; they affect growth through MK1212's population rates.

## 0.5.2 — 15 December 2026

- Fix: realms got their starting slaves only on turn 2. They are now given on the first load of a campaign (or of an older save), before the first turn.
- Replenishing slave soldiers takes slaves: each time MK1212 checks an army's replenishment, the men a ghulam or mamluk unit has regained since the last check are taken from the realm's slaves (at MK1212's manpower scale, the region the army stands in first). An army cannot replenish while the realm lacks the slaves to bring its slave units back to full strength, using MK1212's own "no replenishment" effect. Player only, as with MK1212's manpower.
- Slave markets show "Slaves: +N a turn, spread over the realm's regions" in their building tooltip, and tier III and IV sugar plantations show their slave rate.
- Still to test in play: internal supply lines (0.4.24), which need a siege, raid or blockade on your land.

## 0.5.1 — 15 December 2026

- Slave soldiers, completing v0.5. The 40 ghulam and mamluk units in MK1212's rosters (Abbasid, Ayyubid, Ghurid, Khwarazmian, Persian and Rum; not mercenaries) are recruited from the realm's slaves instead of MK1212's classes. As with MK1212's own manpower, this binds the player only.
  - A unit can be recruited while the realm holds at least its manpower cost in slaves (70 to 160, MK1212's own figures); recruiting takes that many, from the region it is raised in first, then from the rest of the realm. Below that, the unit is unavailable until the slaves are there.
  - The recruitment card's tooltip shows the cost in slaves and what the realm has.
  - Every realm starts with ten turns of what its slave markets bring, so realms with slave markets can field slave soldiers from the start. Realms without them must buy slaves or build markets first.
  - These units no longer draw on MK1212's burgher manpower, and their replenishment no longer depends on it.

## 0.5.0 — 15 December 2026

- Slaves as a population class, the first part of v0.5. MK1212's five classes live in fixed five-slot tables (a building's sixth slot is its population cap), so slaves are kept beside them, per region, in the save, and added to every total MK1212 reports: the region's population (and so its size bundles, density and squalor), the realm's total, and the region's population tooltip ("Total population: N (slaves S, x%)").
  - They do not grow on their own. Slave markets bring 100 a turn per tier, pooled and spread evenly over all the realm's regions. Buying the slaves good brings 10 per unit; selling it takes 10 away. They decline by 0.05% a turn; sugar plantations add +0.05% (tier III) or +0.10% (tier IV) in their region.
  - Effects follow the slaves' share of a region's people, not their number: at 5%, 10%, 20% and 35%, +5%, +10%, +15% and +20% farm and herding wealth ("Slave labour" in the province's effects); at 35% also -2 public order.
  - Occupying, sacking and razing take 5%, 20% and all of a region's slaves, as MK1212 does for the other classes.
  - The market panel shows the realm's slaves and where they come from; the goods log does the same each turn. Every faction is affected, AI included; slave markets are in the African, Arab, eastern, Moorish and nomad cultures.
  - Not yet: units recruited only from slaves (Ghurid slave soldiers, Mamluks), which needs MK1212's recruitment checks to know about a sixth class.

## 0.4.24 — 15 December 2026

- Internal supply lines, the last item of v0.4. A province's goods reach the realm only while its link holds: while its settlement is under siege, while an enemy army raids in the region, or while its port is blockaded, the province's production is lost to the realm (and so to its surpluses, exports and coinage) until the link is restored. Its own need still counts. Every faction is affected, AI included.
  - Sieges use the check MK1212's own scripts use. Raids are read from each army's stance; port blockades only where the game tells scripts so. On the first turn the goods log records which of these checks the game supports ("supply lines probe").
  - The market panel shows a "Supply lines" section while any link is cut, naming the province, the reason and the goods lost; the goods log does the same each turn.
  - The engine's own resource requirements for buildings are not affected until the province is lost, and no route is drawn on the map.

## 0.4.23 — 15 December 2026

- The trade tax now shows in the top bar's projected income as soon as it is changed. The engine's projection counts its own trade income, which the script replaces each turn, so the top bar overstated income by the difference (about 1,000 a turn for Sicily). A bundle on the engine's own trade-income modifier (hidden from the top bar's icons) now brings the engine's figure to about the crown's share at the chosen tax level, estimated from last turn's trade; it is reset whenever the level changes and every turn. The script still settles the exact difference each turn. Player's realm only.
- Each region now shows a single "Trade wealth" effect instead of several (25, 50, 100 and so on, which added up). The amount is the nearest step of a ladder from 25 to 20,000, at most about 12% off. Bundles from older saves are cleared on the first turn.
- Shortage and trade-tax icons are hidden from the top bar every two seconds, since the game rebuilds that list from time to time and some shortage icons reappeared between turns.
- Coinage after 10 turns of the Sicily test campaign: the world's middle realm at 1.00, 72 realms balanced, 7 in high inflation, 6 in high deflation.

## 0.4.22 — 13 December 2026

- Fix: a new campaign started with 31 of 82 realms in high inflation (Sicily at 12 times the middle realm). Every realm's coin was set at its long-run level from the first turn, and realms with no coin at all made up the middle, so any realm that exported looked flooded with coin. The coin stock is now the coin above or below a realm's ordinary circulation: every realm starts at zero, balanced, and moves from there turn by turn. The price level is 1 + stock / ten turns of the realm's goods, which settles at 1 + (coin struck + trade balance) / goods per turn: a realm that takes in a full turn's worth of goods in coin every turn reaches high inflation; one that loses half a turn's worth reaches high deflation. Existing coin stocks are dropped (saved under a new name), so a 0.4.21 save starts balanced too.
- Market panel: changing the trade tax now shows straight away what last turn's trade would have given at that level ("Next turn, about X to the crown"), since the tax itself only applies from the next turn. Last turn's trade is kept in the save, so the Trade section no longer goes blank after loading.
- Market panel: the goods table moved right so its first letters clear the parchment's edge; Exported and Imported have more room.

## 0.4.21 — 12 December 2026

- Deficits, as agreed on 11 December. Every good has a state for each realm, measured against the realm's own need (its buildings and towns) after imports: Short, Enough, Surplus (20 spare) or Great surplus (100 spare). A shortage costs:
  - essentials, +10%: iron (heavy unit cost), cloth (land unit cost), timber (ship cost), stone (building cost), beeswax (garrison and religious building upkeep);
  - mid-value goods, +5%: salt (army upkeep), horses (cavalry cost), hemp (navy upkeep), copper (farm and industry building cost), manufactured goods (civic building cost), glass (religious building cost), honey (agent cost); paper, -5% research;
  - luxuries: -1% commerce wealth for each missing luxury (spices, silk, furs, saffron, incense, sugar, glassware), at most -5%.
  - Raw fibres (wool, flax, cotton feed cloth), foods other than grain, slaves, gold and silver carry no penalty. Grain's growth penalty waits for growth from the population classes (v0.6). Every faction is affected, AI included.
  - Surplus bonuses are now measured the same way, so the towns' need counts against a surplus; before, only buildings' use did.
- Coinage, inflation and deflation (moved from v1.0 into v0.4). Each realm keeps a stock of coin in the save: struck from the gold, silver and copper it has (more with mints), plus what it sells abroad, less what it buys, a tenth wearing away each turn. Against the value of its goods that gives a price level, compared with the world's middle realm: twice or more is high inflation (+10% building and recruitment costs), half or less is high deflation (-10% commerce wealth). A great surplus of gold or silver no longer brings corruption; it feeds the coinage instead. The goods log records the world's spread each turn.
- Market panel: the Bonus column is now State (Short, Enough, Surplus, Great), its tooltip giving the bonus and the penalty; the summary adds Coinage and Shortages sections; goods the realm is short of appear in the table even if it makes and uses none.
- Market panel: row shading on alternate rows, faint column lines and a rule under the headings, from three small interface layouts of our own (copies of MK1212's bullet layout showing plain images of our own). If the game refuses them, the table is drawn as before and the goods log says so.

## 0.4.20 — 12 December 2026

- Fix: the Prices tab stopped answering clicks after a few goods were chosen, until a good near the top was clicked. Choosing a good (or a trade tax level) redrew the tab inside the click itself, destroying the text that had just been clicked; the redraw now runs a moment after the click.
- Market panel, Goods tab: the columns are now Made, Used (buildings and towns), Exported, Imported, Price, versus base and Bonus, so what the realm makes and what it sells abroad are side by side. Column headings have tooltips and a ruled line beneath them.
- Market panel, Prices tab: under the chart's title, what the realm makes, uses, exports and imports of the chosen good.
- Market panel: each section of the trade summary (trade tax, trade this turn, trading partners, surplus bonuses) has a ruled line under its heading and more space above it.
- Date groves are now available to eastern realms (Persian and Ghurid buildings), not only Arab, Moorish and African ones.
- At start-up the goods log records which drawing functions the engine offers scripts, for the next styling pass (row shading and column lines).
- The goods ledger no longer calls market income "watch-only".

## 0.4.19 — 12 December 2026

- Fix: the Decisions button showed the trade glyph and the market button the Decisions tooltip. The copied button kept the ids of Decisions' images, states and tooltip key, which the game shares by id. The copy now gets ids of its own (checked to be unused in the layout) and its own tooltip key; the Decisions entry is unchanged.
- First trade turn in play (Persian Empire, Normal): exports sold 159,401, crown 47,820, merchants 111,581, imports bought 137,355, tariffs 41,206; trade income 89,026 against the engine's 218,491. Trade wealth applied per region (76 regions). World calibration factor 32.

## 0.4.18 — 12 December 2026

- Fix: 0.4.17 never reached the game. The launcher reuses its last build until its revision changes, and that revision was already "0.4.17" from the launcher fix of 11 December, so the build carrying 0.4.16's scripts was reused. The revision now includes a fingerprint of State of the Realm's code, so any change to it rebuilds.
- Fix: the market button sat on top of the Decisions button (the button bar does not arrange its buttons, and the copy kept Decisions' place) and showed the Decisions tooltip. At start-up it now moves into a free slot to the right (a hidden HRE or Pope button's place, else after the last visible button), the goods log records the bar's layout, and its own tooltip is set on every hover.

## 0.4.17 — 11 December 2026

- The trade tax, and our market in place of the engine's trade income, for every faction. Each turn the engine's trade income is taken back from the treasury and the market's is paid instead:
  - Each realm offers what is left after its own need (its buildings and towns) and buys what it lacks from its trading partners, lowest-taxed sellers first.
  - Trade tax, chosen in the market panel (Goods tab): Minimal 10%, Low 20%, Normal 30%, High 40%, Very High 50%. The crown takes that share of each sale and the same rate as a tariff on imports. Lower taxes trade more (120%, 110%, 100%, 85%, 65% of normal volume) and come first with buyers. AI factions trade at Normal.
  - The merchants' share of each sale becomes "Wealth: from trade goods" in the regions that made the goods (a new flat wealth effect through the engine's general wealth bucket, as MK1212's banking does, built from bundles of 25 to 6,400); the import bill is taken from the regions' wealth, shared by how much their towns need. If the engine has no script call for a single region, the same amounts go realm-wide; the goods log says which.
  - Market values are put on the engine's scale once per campaign: the world's engine trade income against the world's market sales gives one conversion factor, kept in the save.
  - The goods log and the market panel show each turn's exports sold, the crown's and merchants' shares, imports bought, tariffs, the engine trade income replaced, and the change to the treasury.
- Market panel: the Bonus column and long good names no longer run past their columns; a good's tooltip shows what the realm exported and imported.

## Launcher — 11 December 2026

- Fix: the launcher refused to start with 0.4.16 ("cannot disable unexpected database path: ui\\campaign ui\\layout"). Its check for files State of the Realm replaces knew only database tables and files with extensions; MK1212's interface layout has neither. Files outside db/ are now disabled the same way as other files, by changing the last letter of their name. Profile revision bumped, so the next launch rebuilds.
- Roadmap: the trade tax as agreed, the merchants' share as "Wealth from trade goods", town wealth, and the trade tax as a burgher tax once taxes are split by class.

## 0.4.16 — 11 December 2026

- The market button is now a real button in MK1212's button bar, beside Decisions, with the base game's trade glyph (the same family as the Finance and Diplomacy glyphs). It is a copy of the Decisions button's entry in MK1212's interface layout (ui/campaign ui/layout), under its own name, and the bar's button count goes from 7 to 8; the launcher checks every byte it changes and refuses if MK1212's layout differs. If the layout's button is missing, the separate button of 0.4.12 to 0.4.15 is used instead.
- Market panel redesign, second pass: the two title plaques show the realm and its market income; the goods table has the parchment's own heading and divider, and goods are grouped by class (staples, everyday goods, fine goods, luxuries); the summary has its parchment title and sections for income, trading partners and surplus bonuses, with bullet points in two columns; the price chart joins its points and marks every fifth turn.
- Top bar: the visible effect icons move into the places of the hidden surplus icons, closing the gap.

## 0.4.15 — 10 December 2026

- Prices tab rebuilt as a chart over time, after Rome: Total War's faction overview. Pick a good from the list on the right; the left shows its price over the last 20 turns (dots, with the base value marked and the floor and ceiling on the scale), world supply (o) and demand (x) on a second chart below, and the main producers. Hovering a point shows its turn and value.
- World supply and demand are now kept per good for the last 20 turns in the save, beside prices.
- Tabs: the labels are found inside the panel by what they say and renamed Goods and Prices; the two Objectives tabs are hidden. The panel's structure is written to the goods log.
- The goods table and the summary start further from the parchment's edge.
- The market button moves further right, clear of the bar's end ornament.
- Top bar: hidden surplus icons are shrunk to nothing and the list is laid out again, to close the gap they left.

## 0.4.14 — 10 December 2026

- Fix: 0.4.13 crashed shortly after loading. The search for surplus icons walked the whole interface a second after loading, while the game was still building it. It now looks up only the top bar's effect list by name, three seconds after loading and after each turn starts, and hides the surplus icons in it; nothing else is touched. The traits list in the faction summary keeps them.

## 0.4.13 — 10 December 2026

- Market panel redesign, first pass. Text is plain parchment text (MK1212's HRE parchment style) instead of framed labels. The goods table sits on the parchment and lists only goods the realm makes or uses. The summary (income, partners, surplus bonuses) has a parchment of its own on the left; the price charts a full-width parchment. The tabs are labelled Goods and Prices in every state; the HRE layout's other tabs are hidden.
- The market button moves to the right-hand end of the row of buttons beside Decisions; it was hidden behind the faction emblem.
- Fix: surplus icons were found in the top bar but not hidden; the match is now a plain comparison, and the log says what it saw if one is missed.

## 0.4.12 — 10 December 2026

- Fix: 0.4.11 crashed the game a second after loading a save, while creating the market panel and its button. The button is no longer placed inside the game's own button bar (the engine lays that bar out itself); it sits on its own beside the Decisions button. The panel is no longer built while a save loads: it is built the first time the button is clicked. Each step is written to the goods log before it runs, so a failure shows where it happened.
- The search for surplus icons to hide now runs a second after loading, not during it.

## 0.4.11 — 10 December 2026

- The market panel is now a full panel, built from a second copy of MK1212's HRE panel layout under its own name. MK1212's HRE panel and button are untouched: opening the market closes the HRE panel and the other way round, and MK1212's HRE script only reacts while its own panel is open.
- Goods tab: the realm's goods (made, used by buildings, surplus, price, against base, change since last turn, bonus, with tooltips), and on the parchment the market income, engine trade income, trading partners and active surplus bonuses.
- Prices tab: a small chart for every good with its last 20 prices; half a bar is the base value, a full bar the price ceiling. Drawn when the tab is opened.
- Price history now keeps 20 turns.
- Roadmap: trade income, taxation and imports as agreed (a five-point trade tax, imports paid from regional wealth, our market replacing the engine's export income).

## 0.4.10 — 9 December 2026

- Fix: nothing State of the Realm set to run on loading a save ever ran. MK1212 adds its scripts' listeners during the game's first tick, after that event has fired, so the 0.4.8 on-load bonuses and the 0.4.9 market button never appeared. Start-up work now runs from a half-second timer, as MK1212's own panels do.
- Surplus bonuses belong in the market panel: their icons are hidden from the top bar and from the faction summary's traits list (they still apply). The panel's Bonus column says what each bonus does on hover. The goods log records how many icons were hidden and where, so this can be checked.

## 0.4.9 — 9 December 2026

- The market panel, first version. A small round button beside MK1212's Decisions button opens it (it uses the decision-map button's look for now). It lists every good the realm makes or uses: made, used by buildings, surplus, price, price against base, change since last turn, and whether the surplus bonus is active. Hovering a good's name shows world supply and demand, what the realm's towns use, imports, the last ten prices, and what its surplus bonus does. The footer shows trading partners, what the market would pay this turn (still not paid), and the engine's trade value.
- Price history: the last ten prices of every good are kept in the save, from this version on.
- The panel closes on clicking the map, opening Decisions or another panel, or ending the turn. Where the button was placed is written to the goods log, so its position can be adjusted.

## 0.4.8 — 9 December 2026

- Surplus bonuses now appear as soon as a save loads. Until now they were worked out only at the start of a turn, so after loading nothing showed until a turn had ended. On loading, the goods model runs once without moving prices, applies the player's bonuses and writes the ledger.
- The goods log lists the player's active surplus bonuses each turn (for example "surplus bonuses: spices (great), wine"), and any bonus the game refused, with the reason. A refused bonus is tried again the next turn.
- Profile revision bumped, so the next launch rebuilds.

## 0.4.7 — 8 December 2026

- Global effects per good, for the goods already in the game. A faction with a surplus of a good (what it makes beyond what its own buildings use) gets a faction-wide bonus: the small one from 20 units, the large one from 100. Gold and silver add corruption at a great surplus, slaves a point of public order. As agreed: grain and rice growth; dates and furs desert and snow attrition; salt siege holdout; olive oil subsistence wealth; wine and sugar public order; honey agent cost; spices commerce wealth; silk culture wealth; incense the penalty from other religions; gold and silver wealth from all buildings; timber cheaper farm, industrial and port buildings; stone cheaper settlement, civic and religious buildings; iron melee infantry upkeep; copper, cotton and manufactured goods industry wealth; glass state religion; horses cavalry cost; hemp naval upkeep; slaves farming and herding wealth; wool commerce wealth; paper research. They show as "Surplus: Wine" or "Great surplus: Wine" among the faction's effects.
- Waiting: saffron (noble growth needs population classes), flax and wax (the engine has no upkeep effect for sanitation or religious buildings alone), and grain and rice use plain growth until population classes exist.
- The ledger marks each good's bonus.

## Launcher — 8 December 2026

- Blue-and-white textures, the likely cause: MK1212's models name their textures by path, and 48,794 of those paths match a real texture only when capital letters are ignored (for example a model asking for VariantMeshes/_VariantModels/... where the pack holds variantmeshes/_variantmodels/...; the Ghurid elephant armour is among them). Windows finds a file whatever its capitals; the Mac game evidently does not, and draws its missing-texture pattern. The launcher now corrects those letters inside its copy of each pack: same bytes and length, only the capitals change, and only where the texture exists. The count of corrected paths is listed by `scripts/sotr-diagnose.py`. Profile revision v7.
- Correction: the pack-order theory for the blue textures was wrong. MK1212's own packs are not strictly in that order either, and the renamed files sit where they were. The in-order renaming stays, as it is harmless.
- The repaired textures were checked against MK1212's originals and render the same, so repairing them is not the cause of the blue either.
- Fix: repaired uncompressed textures declared their whole size where the header expects one row's width (for example 524,288 bytes for a 128-pixel-wide image instead of 512). The row width is now written correctly. Profile revision v6, so the next launch rebuilds.
- New read-only script, `scripts/texture-refs.py`: lists the texture paths inside MK1212's models and whether each exists exactly, only with different capital letters, or nowhere, across MK1212's packs and the base game.

## 0.4.6 — 8 December 2026

- Demand for every good. Every settlement consumes a basket each turn by its tier (I to IV), as agreed: staples 5/10/15/20 (grain) and 4/8/12/16 (salt, timber, rice); everyday goods 3/6/9/12 (manufactured goods, wool, flax, cotton, hemp, oil, honey, dates, wine, iron, copper, stone, wax, cloth); fine goods 2/4/6/8 (sugar, glass, paper, horses, slaves); luxuries 1/2/3/4 (spices, silk, furs, saffron, incense, gold, silver). Muslim realms do not drink wine.
- No calibration: the numbers apply as written, so goods the map makes too little of (salt and timber today) sit at the price cap until the province layer adds supply. A calibration step is built in but switched off.
- Still watch-only. The ledger shows what the market would pay and, beside it, the engine's trade value for the player.
- New read-only script, `scripts/texture-check.py`: checks that the launcher's pack copies keep their index in order and copies a few repaired textures, with MK1212's originals, for inspection.

## 0.4.5 — 7 December 2026

- The goods model watches and records only. In play under 0.4.4 the price payout cost the player between 1,555 and 5,309 a turn: the model knows demand only from buildings that need a good and from settlements' staples, so goods with no modelled use (manufactured goods, spices, slaves, furs, oil, stone) fell to the price floor. The surplus rule also hid up to 100 buildings for shortfalls the engine was covering, because imports and other factions' production are not yet counted reliably. Both stay off until demand and imports are modelled for every good; the ledger still marks deficits and now lists each good's main producers, so the counts can be checked.
- New read-only script, `scripts/texture-scan.py`: lists the texture formats in every pack the launcher uses, to find textures the Mac renderer cannot read.

## Launcher — 7 December 2026

- Missing mip levels are now made, not dropped. Since the 5 December Workshop update, 457 MK1212 textures (DXT1, DXT3 and DXT5) ship without their smaller mip levels, which the Mac renderer needs; the launcher could not create them, so it disabled those textures and the game showed its own stock textures on MK1212's models instead (striped elephants and camels on the campaign map, blue specks among battle-map trees and decals). The launcher now makes each missing level from the one above: it decodes the blocks, averages each 2x2 group of texels and encodes the result again. 15 textures whose size cannot be promoted safely are still replaced by stock ones. The profile revision moves to v4, so the launcher rebuilds its cache on the next launch; the first launch takes a few minutes longer.

## 0.4.4 — 7 December 2026

- Correction to 0.4.3: the engine does not move resource values in play. Gold and grain show exactly their base values on the trade screen and nothing changed over 11 turns, so the 0.4.3 reading (that the engine already prices by supply and demand) was wrong. The script's world-price payout is switched back on and is the game's only moving price.
- Base values recalibrated, grain 4 to gold 28: rice and timber 5; olive oil, hemp, honey, salt, stone, wool, flax and dates 6; wine and wax 8; copper, iron, cotton, slaves, manufactured goods and sugar 10; cloth, glass and horses 12; paper and silver 14; furs and silk 16; incense and spices 18; saffron 24; gold 28.

## 0.4.3 — 7 December 2026

- Great-work limit: a turn's income was taken for the refund of a cancelled great work, so the limit lapsed the turn after a great work was ordered. The treasury baseline is now taken again at the start of each turn and after a load, and only a rise matching the great work's cost within 5% counts as a refund.
- Goods model: it never ran in play. It skipped every faction because it asked the engine whether a faction was dead, which Attila's scripting does not offer. It now counts every faction that holds regions, and logs each round's world pass.
- The script's own price payout is switched off. The engine already prices goods by supply and demand (each good has a base price and a price elasticity in the commodities table), which is why silver, base 14, shows about 24 on the trade screen. Paying a second, script-made price difference on top would count it twice. The script's prices stay in the ledger for comparison; consumption, imports and the surplus rule are unchanged.
- Cloth and Glassware, left over from the Charlemagne campaign with no price row, showed a value of 1. Both now have a base price of 12.
- Flax can be grown on Eastern (Persian), Moorish and African farms, so their paper mills, and through them their universities, are no longer stuck.

## 0.4.2 — 6 December 2026

- Settlements' grain, salt and timber now count only toward world demand, moving prices, and no longer against the faction's own balance. Timber and salt are still rare on the map, and many factions start without grain or timber, so counting them would have left most factions in permanent deficit and hidden their buildings. They will count against the faction once the province layer spreads these goods. The ledger shows settlements' needs in a column of their own.

## 0.4.1 — 6 December 2026

- Settlements no longer consume wine: Muslim factions do not drink it and can grow little of it, so a wine staple would have weighed on them unfairly. Settlements consume grain, salt and timber, 5 each per tier. Wine is used only by buildings that need it, such as finished monasteries.

## 0.4.0 — 6 December 2026

The goods model, first release.

- Production: each turn the script totals what every faction makes of every good, from its buildings. The amounts come from the game's own tables, written into the script when the launcher builds (720 producing building levels).
- Consumption: a building that requires a good uses it, 20 a turn at tier III and 40 at tier IV and above; a great work uses 40 of its own good and 40 of the good its tier IV needs. Every settlement uses 5 grain, salt, timber and wine per tier.
- Imports: a faction short of a good is credited a share of its trading partners' surpluses.
- Prices: one world price per good, set by world demand over world supply, between half and double its base value, moving at most 10% a turn. Each faction gains or loses the difference between price and base value on its surplus, paid into the treasury each turn.
- Surplus rule: while the player is short of a good after imports, the buildings that need it are hidden. Great works and goods share one record of hidden buildings, so neither undoes the other.
- A ledger of the player's goods and the world's prices is written each turn to `~/attila-diag/sotr-check/sotr_goods_ledger.txt`, with a log beside it.

## 0.3.13 — 6 December 2026

- Four new crops, each a branch off the farm's Wheat Field like cotton and flax (tiers III and IV):
  - Hemp (trade value 6): Western, Central European, Slavic and Italian farms; 40 and 60.
  - Rice (6): Iberian, Arab, Eastern and Moorish farms; 20 and 30, keeping three quarters of the field's food.
  - Saffron (24): Iberian, Arab and Eastern farms; 10 and 15.
  - Dates (8): African, Arab and Moorish farms; 20 and 30, keeping 60% of the field's food.

## 0.3.12 — 6 December 2026

- Finished monasteries (Catholic, Irish, Orthodox, Eastern, Bogomil and Cathar) need wine instead of wax, for the daily Mass. They make wax themselves, and will be its only source once the wax chain is retired, so a wax requirement would have locked them.

## 0.3.11 — 6 December 2026

- New good: Honey (trade value 6). Christian monasteries now keep bees instead of making wine or wax at every tier: 10 honey at their first producing tier, 20 at the next, and 20 honey plus 10 wax at the top. Wax stays scarce, since only finished monasteries make it. This replaces the 0.3.10 wax amounts.
- The Local and Export branches have names of their own in place of the prefixes, by chain (tiers II, III, IV): for example Glass has Bottle Blower, Cup and Bottle Works, Tableware Guild (Local) and Glass Engraver, Crystal Glass Workshop, Master Glassmakers' Guild (Export). Glass's and Timber's own branches are renamed too: Glazier, Window Glass Works, Glaziers' Guild; and Timber Yard, Builders' Yard, Builders' Timber Guild, with firewood (Firewood Cutter, Charcoal Burner, Woodmongers' Guild) as Timber's Local branch.

## 0.3.10 — 6 December 2026

- Christian monasteries (Catholic, Irish, Orthodox, Eastern, Bogomil and Cathar) make a little wax instead of wine: 10, 15 and 20 by tier, where they made 20, 35 and 50 wine. Wine no longer comes from any Christian land whatever its climate.
- Pig farms (Western, Central European, Slavic and Orthodox cultures, and ATTILA's own pig farm) give -1 conversion to Sunni, Shia and Ibadi Islam and to Judaism in their region, at tiers II to IV.

## 0.3.9 — 6 December 2026

- AI build preferences: every new building now has a value for the construction AI, copied from the building it was made from (for a building inside a scored range, the score at its tier). This covers the Local and Export variants, the crops, paper mills and silver mines (278 levels), and 114 great works: 620 rows in all. Great works score 25% above their tier IV and carry the engine's per-faction limit of one, so the AI should not queue a second copy. Six great works on ATTILA buildings that MK1212's AI has no value for are left without one.

## 0.3.8 — 6 December 2026

- Great-work limit: in 0.3.7 the refund check ran too early or not at all, so cancelling left the limit in place. The script now remembers the treasury after paying (lowered whenever money is spent) and checks for the refund on every click, every mouse-over and at the end of the player's turn.

## 0.3.7 — 5 December 2026

- Great-work limit: cancelling a great work now lifts the limit again. The game fires no event on cancelling, so the script records what the great work cost when it was ordered and lifts the limit when that sum is refunded after a click. Merely clicking the queued great work changes nothing. The recorded cost is kept in the save.
- Great works cost twice the upkeep of the tier IV building they replace (the Great Fire Temple of Zoroaster: 800 instead of 400).

## 0.3.6 — 5 December 2026

- Great-work limit: the 0.3.5 log showed the game reports each construction order but not which building was ordered, so the limit never applied. The script now notes which great work the player clicks in the construction panel and matches it to the order that follows. When a save loads it also checks once whether the game accepts the call that hides buildings, and logs the result.
- Carpet makers (Arab, African, Crusader, Eastern and Moorish) now need Cotton at tier IV as well as tier III, in every variant; tier IV needed Wool, and a building level can need only one good.

## 0.3.5 — 5 December 2026

- Great-work limit: in testing, the one-great-work limit did not apply, and the log went to the game folder, which is hard to reach. The script now writes `sotr_great_works_log.txt` to `~/attila-diag/sotr-check/` when that folder exists, logs each step (script loaded, which construction events fire and what they report, each restriction call and its error), listens to a second construction event, reads the building and faction from more places on the event, and looks for the restriction call on the game interface as well as on the campaign manager.

## 0.3.4 — 5 December 2026

- New religious great work: the Great Fire Temple of Zoroaster, on top of the Zoroastrian fire temple's final tier (MK1212's own and Attila's), needing Glass like the other religious great works: +2 public order and +2 Zoroastrian conversion in its province, +1 across the faction.

## 0.3.3 — 5 December 2026

- Great works: a faction may now build one great work in all, not one of each kind. Starting one hides every other great work from that faction at once, so two can no longer be started side by side; the AI is held to the same limit from the turn its great work stands. If a faction loses the great work it built, it may build another. Captured great works still work for their new owner and do not count. The script writes a short log, `sotr_great_works_log.txt`, in the game folder.
- Fixed great-work effects that a building cannot hold twice (the game keeps one entry per effect on a building). Faction-wide effects now use their own twin effects, so they apply and show: Royal Arsenal ships 15% cheaper in its province and 5% across the faction; Royal Palace 5% less corruption and +1 public order across the faction; Royal Exchequer +3% commerce across the faction; the religious great works +1 conversion across the faction; Royal Theatre +1 public order across the faction.
- Requirements now hold up the chain. A good needed from tier III on is needed at every higher tier of that branch too, so a building cannot skip it by being converted from a sibling branch. The Water-Powered Bellows (tier III before the Blast Furnace) now needs Iron, the Mosaic Workshop Glass, the Carpentry Workshop Timber and the Paper Mill Flax, as their tier IV does.
- Correction to 0.3.0: the Local and Export variants add 204 building levels, not 314.

## 0.3.2 — 5 December 2026

Great works.

- Eight great works, each an optional tier V on top of a finished tier IV, at three times its cost and at least 10 turns to build, each needing a good nothing below it needs:

  | Great work | Builds on | Good | Local effect (its province) | Faction-wide effect |
  | --- | --- | --- | --- | --- |
  | Great Cathedral, Great Church, Great Mosque, Grand Synagogue | The main church, mosque or synagogue | Glass | +2 public order, +2 religious conversion | +1 religious conversion |
  | Great University, Great Madrasah | University or Great Madrasah | Beeswax | Half as much again in culture wealth | +8% research |
  | Royal Arsenal | Military Port | Iron | Ships 20% cheaper, +1 naval recruitment | Ships 5% cheaper |
  | Royal Exchequer | Royal Mint | Copper | +10% commerce wealth | +3% commerce wealth, 3% less corruption |
  | Fondaco, Grand Bazaar | The top market or bazaar | Spices | Half as much again in trade wealth | +5% tariffs |
  | Royal Palace | The top palace or noble estate | Silk | +4 public order | 5% less corruption |
  | Great Hospital, Great Bimaristan | Hospital or Bimaristan | Sugar | +4 sanitation | +2% replenishment in your own territory |
  | Royal Theatre (Western and Italian) | Grand Theater | Wine | +4 public order, half as much again in culture wealth | +1 public order |

- One built per faction: a campaign script hides each kind of great work from a faction once it holds the one it built, for players and AI alike. If that one is lost, the faction may build it again. Great works taken by conquest keep working for their new owner and do not count against its own build.
- Tier III and IV trading and military ports now need Timber.
- Fixed: Italian universities are a tier later than other cultures'; the Paper requirement moves from the Italian School to the University.

## 0.3.1 — 5 December 2026

- Export branches now produce goods in whole tens (for example 90, 100 or 120 rather than 93 or 124). Rounding moves each Export building's premium over the original to between 10% and 22%, around the 15% target; Local branches are unchanged.

## 0.3.0 — 5 December 2026

First building-variety release.

- Chain variants: 12 resource chains (copper, furs, beeswax and candles, iron, glass, stone, olives, wine, salt, silk, timber, sugar) and the workshop chains of 11 MK1212 cultures get two new branches off their first tier, beside the existing one: **Local** (for example Local Lumber Camp) and **Export**. Both keep the original's technologies and resource requirements. 314 new building levels in all.
- Balance: a building's output counts its wealth plus its goods at their trade value. Local halves the goods and raises wealth so the total matches the original: reliable, no extra profit. Export halves the wealth and raises goods so the total is 15% above the original: goods pay only while exported, and trade routes can be cut at either end. At tier III a Lumber Camp makes 810 (450 wealth, 60 timber at 6); Local makes 810 (630 wealth, 30 timber); Export makes 933 (225 wealth, 118 timber).
- The roadmap copy in this repository is synced with the live roadmap: release status, the balance rule, coastal estates (v0.8) and a new v1.3 on religious flavour.
- Great works (one per faction) follow in 0.3.2: limiting a building to one per faction needs a campaign script.

## 0.2.10 — 5 December 2026

- Every new building now needs the same technologies as the building it was copied from: stud farms as sheep farms, cash crops as wheat fields, paper mills as the workshop at the same tier, silver mines as gold mines.
- Cash crops are grown for money, not food. Flax keeps 30% of a wheat field's food, cotton 15% and incense 10%, and each earns half as much again as a wheat field's farm wealth.
- Fixed: silver mining was offered in glass regions such as Venice. MK1212 shows the lead resource as Glass, so silver mining is now limited to copper, gold, iron and stone regions.
- Tested against the MK1212 Workshop update of 5 December 2026.

## 0.2.9 — 5 December 2026

- Fixed: the cotton, flax and incense farms from 0.2.8 never appeared in game, though the data was in place. They were further branches on the farm's first tier. They now branch off the Wheat Field instead: a wheat field can be turned over to a cash crop at tier III (Cotton Farm, Flax Farm, Incense Garden; 40 a turn) and tier IV (Cotton Plantation, Great Flax Farm, Great Incense Garden; 60 a turn).
- Iberian farms can now grow cotton and flax, as al-Andalus and Valencia did.

## 0.2.8 — 5 December 2026

Second wave of trade goods.

- New goods: Cotton, Flax, Incense and Paper, each with its own icon and trade value (10, 8, 18 and 14).
- New farm branches, copied from the wheat field with half its food: Cotton Field, Cotton Farm, Cotton Plantation (North African, Arab, Crusader, Eastern and Moorish farms); Flax Field, Flax Farm, Great Flax Farm (Western, Central European, Slavic, Italian and Arab farms); Frankincense Grove, Incense Garden, Great Incense Garden (Arab and African farms). They produce 20, 40 and 60.
- New workshop branch: Paper Maker, Paper Mill, Great Paper Mill on the Western, Central European, Iberian, Italian, Arab, Eastern and Moorish workshop chains. Produces 20, 40 and 60 paper; the Great Paper Mill needs Flax.
- New requirements: Weavers need Cotton; Universities, Great Madrasahs and their equivalents need Paper; Grand Mosques, Large Khanqahs and Grand Temples need Incense; Military Ports and Carpenters' Guilds need Timber; Blast Furnaces need Iron; Large Mosaic Workshops need Glass.

## 0.2.7 — 5 December 2026

- Gold is now a new trade good, produced by gold mines and valued at 28. MK1212's own gold is a region specialty whose trade value stayed at 1 through every database change, while new goods such as wool take their value from the database. That region specialty remains, renamed Gold Dust. The Royal Mint now needs the new Gold.
- Silver mines need the same technologies as gold mines at tiers 3 and 4.
- MK1212's Teutonic forts now raise 1, 2 and 3 Ritterbruder at tiers II to IV. They mixed in a Swordbrethren unit most factions cannot field, so only one Ritterbruder ever appeared.

## 0.2.6 — 5 December 2026

- Fixed: gold still had a trade value of 1. MK1212 never registered gold as a trade good for the main campaign, so the game ignored its price. It is now registered, like every other good.
- Fixed: the Silver Mining tree never appeared in the building browser. It had no building category; it is now under Resource.
- The Mint moves from the Resource category to Civic.
- The Military Order Castle (the last tier of the Catholic Military Order branch, and its Teutonic version) now requires Horses.
- The Military Order Priory, Fort and Castle now raise a garrison of order troops, growing with the tier: sergeant spearmen and crossbowmen, then dismounted knights, then mounted sergeants. Iberian factions get their own orders' crossbowmen and knights.

## 0.2.5 — 5 December 2026

- Fixed: the database changes in 0.2.1 to 0.2.4 were only partly applied. The launcher hid MK1212's original table files by renaming them, but they stayed inside their table folders, and the game reads every file there whatever its name. MK1212's original rows loaded beside the changed ones: the mint kept producing silver, and gold kept MK1212's resource values and stayed at a trade value of 1. Replaced files are now moved out of the database tree entirely.
- Fixed: the Silver Mining tree's slot rows used text ids; they now use numeric ids like every other row in that table.
- Launcher hook: needs the updated `launcher-hook.diff`.

## 0.2.4 — 5 December 2026

- The final tier of every MK1212 Military Recruitment chain (14 in all) now requires Horses.
- Stud farms now earn a wheat field's wealth instead of three quarters of a sheep farm's.

## 0.2.3 — 5 December 2026

- Fixed: gold still showed a trade value of 1. Gold and silver now carry the resources-table values every other traded good has.
- Silver split from the mint. MK1212's "Silver" tree becomes the Mint: renamed, no silver production, tier 3 needs silver and tier 4 needs gold. It can be built everywhere again.
- New Silver Mining tree, copied from gold's, produces silver and can only be built in lead, copper, gold and iron regions. This replaces 0.2.2's regional limit on the mint.
- Horses: stud farms now give half a sheep farm's food and three quarters of its wealth, plus the vanilla cavalry horse upgrades for the province.

## 0.2.2 — 5 December 2026

- Fixed: gold showed a trade value of 1. All database changes now go into MK1212's own tables; rows in separate files were not all read by the game.
- Fixed: sheep farms produced no wool. MK1212 uses its own sheep farm for each of its 12 kingdom cultures; wool now comes from all of them, and from nomad and migrant herders.
- New: a stud-farm branch on every MK1212 kingdom farm produces Horses. MK1212's kingdoms had no horse farm.
- New: Wool and Horses have their own placeholder icons.
- Silver can now only be built in lead, copper, gold and iron regions.
- The Silver Smelter now requires silver, and the Royal Mint requires gold.
- Reverted 0.2.1's change to gold and silver in the resources table, which did not set their trade value.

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
