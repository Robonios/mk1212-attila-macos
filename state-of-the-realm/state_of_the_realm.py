"""State of the Realm: a campaign-mechanics submod for Medieval Kingdoms 1212.

Version 0.1 applies bug fixes to MK1212's campaign Lua at install time.
Version 0.2 adds database changes: new and promoted trade goods, and resource
requirements on the final tier of key buildings.

Every patch is an exact byte substitution with a required match count.
If MK1212 changes a file so an anchor no longer matches, the patch refuses
to apply rather than editing a file it does not recognise. Nothing here
touches the original Workshop packs; patched copies go into the launcher's
profile cache like every other repair.
"""
from __future__ import annotations

import re
import struct
from dataclasses import dataclass

SOTR_NAME = "State of the Realm"
SOTR_VERSION = "1.0.14"


class PatchError(RuntimeError):
    pass


@dataclass(frozen=True)
class Edit:
    old: bytes
    new: bytes
    count: int = 1  # exact number of occurrences required


@dataclass(frozen=True)
class Patch:
    key: str
    path: str  # pack-relative path, compared case-insensitively
    description: str
    edits: tuple[Edit, ...]
    category: str = "fix"  # "fix" (portable) or "macos" (launcher safety)


# --- v0.1.1 Governor immortality leak --------------------------------------
# Transfer_Region_To_Faction makes the governor immortal for the transfer and
# clears it from a 0.1s callback. The callback calls cm:get_character_by_cqi,
# which is not part of Attila's campaign manager and is used nowhere else in
# MK1212, so it errors and immortality is never cleared. Fix: use the model
# accessor MK1212 uses elsewhere, persist the pending set across save/load,
# drain it every faction turn, and run a one-off sweep to release characters
# already stuck immortal in existing saves (Papal States and crusade defence
# forces, which are immortal by design, are skipped).

_IMMORTALITY_RUNTIME = b'''-- State of the Realm v0.1: release governors left immortal by region transfers.
SOTR_IMMORTALITY_SWEEP_DONE = SOTR_IMMORTALITY_SWEEP_DONE or false;

local function sotr_is_protected_immortal(faction_name, cqi)
  if faction_name == "mk_fact_papacy" then return true end
  if CRUSADE_DEFENSIVE_FORCES then
    for i = 1, #CRUSADE_DEFENSIVE_FORCES do
      if tostring(CRUSADE_DEFENSIVE_FORCES[i]) == tostring(cqi) then return true end
    end
  end
  return false
end

local function sotr_immortality_sweep()
  local faction_list = cm:model():world():faction_list()
  for i = 0, faction_list:num_items() - 1 do
    local faction = faction_list:item_at(i)
    local characters = faction:character_list()
    for j = 0, characters:num_items() - 1 do
      local cqi = characters:item_at(j):command_queue_index()
      if not sotr_is_protected_immortal(faction:name(), cqi) then
        pcall(function() cm:set_character_immortality("character_cqi:"..cqi, false) end)
      end
    end
  end
  SOTR_IMMORTALITY_SWEEP_DONE = true
end

function SotR_Drain_Pending_Immortality()
  for cqi, _ in pairs(__PENDING_IMMORTALITY_CLEAR) do
    pcall(__clear_temp_immortality, cqi)
    __PENDING_IMMORTALITY_CLEAR[cqi] = nil
  end
  if not SOTR_IMMORTALITY_SWEEP_DONE then
    pcall(sotr_immortality_sweep)
  end
end

cm:register_saving_game_callback(
  function(context)
    local keys = {}
    for cqi, _ in pairs(__PENDING_IMMORTALITY_CLEAR) do table.insert(keys, tostring(cqi)) end
    cm:save_value("SOTR_PENDING_IMMORTALITY", table.concat(keys, ","), context)
    cm:save_value("SOTR_IMMORTALITY_SWEEP_DONE", SOTR_IMMORTALITY_SWEEP_DONE == true, context)
  end
)

cm:register_loading_game_callback(
  function(context)
    local saved = cm:load_value("SOTR_PENDING_IMMORTALITY", "", context)
    for cqi in string.gmatch(saved, "[^,]+") do
      local number = tonumber(cqi)
      if number then __PENDING_IMMORTALITY_CLEAR[number] = true end
    end
    SOTR_IMMORTALITY_SWEEP_DONE = cm:load_value("SOTR_IMMORTALITY_SWEEP_DONE", false, context)
  end
)

function Add_MK1212_Common_Listeners()'''

PATCHES: tuple[Patch, ...] = (
    Patch(
        key="immortality-leak",
        path="campaigns/main_attila/common/mk1212_common.lua",
        description="governors stranded immortal after region transfers: fixed the cleanup call, "
                    "persisted pending clears, drained them each faction turn, one-off sweep for existing saves",
        edits=(
            Edit(b"local char = cm:get_character_by_cqi(cqi)",
                 b"local char = cm:model():character_for_command_queue_index(cqi)"),
            Edit(b"function Add_MK1212_Common_Listeners()", _IMMORTALITY_RUNTIME),
            Edit(b"\tFACTION_TURN = context:faction():name();",
                 b"\tFACTION_TURN = context:faction():name(); SotR_Drain_Pending_Immortality();"),
        ),
    ),
    # --- v0.1.2 Undefined toupper in the rebellion handler ------------------
    Patch(
        key="rebellion-toupper",
        path="campaigns/main_attila/mechanics/population/mechanics_population.lua",
        description="rebellion population loss called undefined toupper(); now math.floor()",
        edits=(Edit(b"= toupper(", b"= math.floor(", count=2),),
    ),
    # --- v0.1.3 Replenishment manpower cost overwritten, not summed ---------
    Patch(
        key="replenishment-sum",
        path="campaigns/main_attila/mechanics/population/mechanics_population.lua",
        description="army replenishment manpower check now sums every unit of a class, not just the last",
        edits=(Edit(b"replenishment_costs[unit_class] = unit_cost - unit_strength;",
                    b"replenishment_costs[unit_class] = replenishment_costs[unit_class] + (unit_cost - unit_strength);"),),
    ),
    # --- v0.1.4 Buffer-state spear units that do not exist ------------------
    Patch(
        key="buffer-spear-units",
        path="campaigns/main_attila/mechanics/mechanics_lists.lua",
        description="11 buffer-state spear mappings pointed at units that do not exist; repointed to existing units",
        edits=tuple(
            Edit(f'["{faction}"] = "{old}"'.encode(), f'["{faction}"] = "{new}"'.encode())
            for faction, old, new in (
                ("mk_fact_aq_qoyunlu", "mk_khw_t1_muttawiah", "mk_khw_t1_piyadegan"),
                ("mk_fact_hazaraspids", "mk_khw_t1_muttawiah", "mk_khw_t1_piyadegan"),
                ("mk_fact_ildegizids", "mk_khw_t1_muttawiah", "mk_khw_t1_piyadegan"),
                ("mk_fact_khwarazm", "mk_khw_t1_muttawiah", "mk_khw_t1_piyadegan"),
                ("mk_fact_qara_qoyunlu", "mk_khw_t1_muttawiah", "mk_khw_t1_piyadegan"),
                ("mk_fact_salghurids", "mk_khw_t1_muttawiah", "mk_khw_t1_piyadegan"),
                ("mk_fact_shirvan", "mk_khw_t1_muttawiah", "mk_khw_t1_piyadegan"),
                ("mk_fact_denmark", "mk_dan_t1_landevaern_spearmen", "mk_dan_t1_bondir_spears"),
                ("mk_fact_schwyz", "mk_swi_t1_zaehringer_swordsmen", "mk_swi_t1_spearmen"),
                ("mk_fact_sweden", "mk_swi_t1_zaehringer_swordsmen", "mk_nor_t1_bondir_spears"),
                ("mk_fact_trier", "mk_tri_t1_trier_spearmen", "mk_tri_t1_burgerwehr_spearmen"),
            )
        ),
    ),
    # --- v0.1.5 Buffer-state timer releases the wrong region ----------------
    Patch(
        key="buffer-timer-region",
        path="campaigns/main_attila/mechanics/mechanics_buffer_states.lua",
        description="buffer-state release now transfers the region confirmed, not whichever is selected when the timer fires",
        edits=(
            Edit(b'cm:add_time_trigger("region_transfer", 0.1);',
                 b'SOTR_BUFFER_REGION_PENDING = REGION_SELECTED; cm:add_time_trigger("region_transfer", 0.1);'),
            Edit(b"Transfer_Region_To_Faction(REGION_SELECTED, REGIONS_LIBERATION_FACTIONS[REGION_SELECTED]);",
                 b"local sotr_region = SOTR_BUFFER_REGION_PENDING or REGION_SELECTED; SOTR_BUFFER_REGION_PENDING = nil; "
                 b"Transfer_Region_To_Faction(sotr_region, REGIONS_LIBERATION_FACTIONS[sotr_region]);"),
        ),
    ),
    # --- v0.1.6 Crusade purge skips entries ---------------------------------
    Patch(
        key="crusade-purge-loop",
        path="campaigns/main_attila/mechanics/pope/mechanics_pope_crusades.lua",
        description="crusade defence-force purge iterated forwards while removing entries; now iterates backwards",
        edits=(Edit(b"for i = 1, #CRUSADE_DEFENSIVE_FORCES do", b"for i = #CRUSADE_DEFENSIVE_FORCES, 1, -1 do"),),
    ),
    # --- v0.1.7 Debug log to a hard-coded Windows path ----------------------
    Patch(
        key="debug-log-path",
        path="campaigns/main_attila/mechanics/hre/mechanics_hre.lua",
        description="DebugLog wrote to a hard-coded Windows user path (a growing stray file on macOS); "
                    "now off unless SOTR_DEBUG_LOG is set, writing to mk1212_debug_log.txt",
        edits=(Edit(b'local logFilePath = "C:\\\\Users\\\\mitch\\\\AppData\\\\Roaming\\\\The Creative Assembly\\\\Attila\\\\logs\\\\mitch_debug_log.txt"',
                    b'if not SOTR_DEBUG_LOG then return end local logFilePath = "mk1212_debug_log.txt"'),),
    ),
    # --- macOS safety: change-capital Windows helper ------------------------
    Patch(
        key="change-capital-dropper",
        path="campaigns/main_attila/mk1212_change_capital.lua",
        description="change-capital wrote and executed a Windows helper (faction_capital_change.exe); disabled on macOS",
        category="macos",
        edits=(
            Edit(b"if not exe_exists or not exe_config_exists then",
                 b"if false and (not exe_exists or not exe_config_exists) then -- macOS: never write the Windows helper"),
            Edit(b"os.execute(command);", b"-- macOS: the Windows helper cannot run; os.execute(command) removed"),
        ),
    ),
)


def patches_for(relative_path: str) -> list[Patch]:
    folded = relative_path.replace("\\", "/").casefold()
    return [patch for patch in PATCHES if patch.path.casefold() == folded]


GOODS_PLACEHOLDER = b"--[[SOTR_GOODS_DATA]]"
GOODS_LUA_DATA = b""  # filled by pack_changes, which the launcher runs before the scripts


def apply(relative_path: str, data: bytes) -> tuple[bytes, list[str]]:
    """Apply every State of the Realm patch for this file, all-or-nothing per patch."""
    notes: list[str] = []
    for patch in patches_for(relative_path):
        for edit in patch.edits:
            found = data.count(edit.old)
            if found != edit.count:
                raise PatchError(
                    f"{SOTR_NAME} {SOTR_VERSION}: patch '{patch.key}' expected {edit.count} match(es) in "
                    f"{relative_path}, found {found}; MK1212 has changed this file, refusing to edit it"
                )
        for edit in patch.edits:
            data = data.replace(edit.old, edit.new)
        if GOODS_PLACEHOLDER in data:
            if not GOODS_LUA_DATA:
                raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: goods data was not built before the scripts")
            data = data.replace(GOODS_PLACEHOLDER, GOODS_LUA_DATA)
        notes.append(f"{SOTR_NAME} {SOTR_VERSION} [{patch.key}]: {patch.description}")
    return data, notes


# ===========================================================================
# Database layer (v0.2)
# ===========================================================================
# Total War db tables are binary. Each file starts with an optional GUID
# marker, an optional version marker, a flag byte and a row count, followed by
# rows laid out exactly by the table's schema. Field codes used here:
#   S string (u16 length + UTF-8)   O optional string (bool + S)
#   I int32   F float32   B bool    W UTF-16 string (localisation only)
# Several files in one db\<table>_tables folder are merged by the game, so new
# rows ship as new files ("sotr_*"); edits to existing rows rewrite MK1212's
# own file in the launcher's cache and refuse to run if MK1212 has changed it.

class _Reader:
    def __init__(self, data: bytes, offset: int = 0):
        self.data, self.o = data, offset

    def take(self, fmt: str):
        value = struct.unpack_from(fmt, self.data, self.o)[0]
        self.o += struct.calcsize(fmt)
        return value

    def string(self) -> str:
        n = self.take("<H"); value = self.data[self.o:self.o + n].decode("utf-8"); self.o += n
        return value

    def wide(self) -> str:
        n = self.take("<H"); value = self.data[self.o:self.o + 2 * n].decode("utf-16le"); self.o += 2 * n
        return value

    def field(self, code: str):
        if code == "S": return self.string()
        if code == "O": return self.string() if self.take("<B") else None
        if code == "I": return self.take("<i")
        if code == "F": return self.take("<f")
        if code == "B": return bool(self.take("<B"))
        raise ValueError(code)


def _encode(code: str, value) -> bytes:
    if code == "S":
        raw = value.encode("utf-8"); return struct.pack("<H", len(raw)) + raw
    if code == "W":
        return struct.pack("<H", len(value)) + value.encode("utf-16le")
    if code == "O": return b"\x00" if value is None else b"\x01" + _encode("S", value)
    if code == "I": return struct.pack("<i", value)
    if code == "F": return struct.pack("<f", value)
    if code == "B": return b"\x01" if value else b"\x00"
    raise ValueError(code)


def _table_header(data: bytes) -> tuple[bytes, int, int]:
    """Return (header bytes before the row count, row count, offset of first row)."""
    r = _Reader(data)
    if data[:4] == b"\xfd\xfe\xfc\xff":
        r.o = 4; r.wide()
    if data[r.o:r.o + 4] == b"\xfc\xfd\xfe\xff":
        r.o += 8
    r.o += 1
    head = data[:r.o]
    count = r.take("<I")
    return head, count, r.o


def read_table(data: bytes, schema: str) -> list[list]:
    _, count, start = _table_header(data)
    r = _Reader(data, start)
    rows = [[r.field(code) for code in schema] for _ in range(count)]
    if r.o != len(data):
        raise PatchError(f"{SOTR_NAME}: table layout not recognised ({r.o} of {len(data)} bytes read)")
    return rows


def write_table(template: bytes, schema: str, rows: list[list]) -> bytes:
    head, _, _ = _table_header(template)
    body = b"".join(_encode(code, value) for row in rows for code, value in zip(schema, row))
    return head + struct.pack("<I", len(rows)) + body


def read_loc(data: bytes) -> dict[str, str]:
    if data[:5] != b"\xff\xfeLOC":
        raise PatchError(f"{SOTR_NAME}: not a localisation file")
    r = _Reader(data, 6)
    r.take("<I"); count = r.take("<I")
    entries = {}
    for _ in range(count):
        key = r.wide(); text = r.wide(); r.take("<B")
        entries[key] = text
    if r.o != len(data):
        raise PatchError(f"{SOTR_NAME}: localisation layout not recognised")
    return entries


def write_loc(entries: dict[str, str]) -> bytes:
    out = b"\xff\xfeLOC\x00" + struct.pack("<II", 1, len(entries))
    for key, text in entries.items():
        out += _encode("W", key) + _encode("W", text) + b"\x01"
    return out


# Schemas, decoded from MK1212's own tables and checked by exact byte count.
SCHEMAS = {
    "agents": "SIIBOSOIIB",
    "agent_actions": "SSSSSSSSSSSOOOOSSFFFO",
    "agent_culture_details": "SSOIOIOOO",
    "effect_bundles": "SSSSS",
    "effect_bundles_to_effects_junctions": "SSSFO",
    "cai_construction_system_building_values": "O" * 10 + "I" * 18 + "O",
    "building_levels": "SSIII" "IS" "IIIIIBBB" "O" "B" "O" "I" "BOS" "BIIB" "BO",
    "resources": "SOSISIB",
    "resources_to_campaign_junctions": "SS",
    "commodities": "SFF",
    "effects": "SOIO",
    "effect_bonus_value_resource_junction": "SSS",
    "building_effects_junction": "SSSFFF",
    "building_upgrades_junction": "SS",
    "building_level_required_technology_junctions": "SS",
    "building_downgrade_junctions": "SS",
    "building_culture_variants": "SOOOOOOOOBOOB",
    "building_set_to_building_junctions": "OOSO",
    "campaign_settlement_display_building_ids": "OOOSIOOSS",
    "slot_template_to_building_superchain_junctions": "SSS",
    "building_chains": "SSOBO",
    "building_chain_to_slots": "SS",
    "building_chain_availability_sets": "SS",
    "building_superchains": "SI",
    "armed_citizenry_unit_groups": "S",
    "armed_citizenry_units_to_unit_groups_junctions": "IIISS",
    "building_level_armed_citizenry_junctions": "SIIS",
    "building_level_required_technology_junctions": "SS",
    "effect_bonus_value_basic_junction": "SS",
    "effect_bonus_value_religion_junction": "SSS",
    "effect_bonus_value_ids_unit_sets": "SSS",
    "character_skill_nodes": "OSSOFSFOI",
    "character_skill_node_links": "SISIIFF",
    "character_skill_level_to_effects_junctions": "SSSIF",
    "character_skills": "SSSSOIBBBF",
    "character_skill_level_details": "OOSISOI",
    "technology_effects_junction": "SSSF",
}
LEVEL_RESOURCE, LEVEL_ID = 17, 18
BUILDING_LEVELS = ("db/building_levels_tables/building_levels", SCHEMAS["building_levels"])


def table_path(table: str, relative_paths: set[str]) -> str:
    """MK1212's own file for a table (the one not added by us)."""
    candidates = sorted(p for p in relative_paths
                        if p.startswith(f"db/{table}_tables/") and "sotr_" not in p)
    if not candidates:
        raise PatchError(f"{SOTR_NAME}: MK1212 has no {table} table")
    return candidates[0]


# --- Goods ------------------------------------------------------------------
BEESWAX, SILVER = "res_att_gems", "res_mk_silver"
# Gold is a new good. MK1212's own gold (res_att_gold) is a region specialty
# whose trade value stays at 1 whatever the database says, while new goods such
# as wool take their value from it. Mines now produce this good instead, and
# the region specialty is renamed Gold Dust.
OLD_GOLD = "res_att_gold"
GOLD, WOOL, HORSES = "res_sotr_gold", "res_sotr_wool", "res_sotr_horses"
GOLD_EFFECT = "sotr_effect_region_resource_gold_production"
WOOL_EFFECT = "sotr_effect_region_resource_wool_production"
HORSES_EFFECT = "sotr_effect_region_resource_horses_production"
PIPS = "data\\UI\\Campaign UI\\Pips\\"
KINGDOMS = ("afr", "ara", "cen", "cru", "eas", "ibe", "ita", "moo", "nom", "ort", "sla", "wes")

NEW_RESOURCES = [
    [GOLD, "chests", "settlement_castle", 80, PIPS + "region_specialty_gold.png", 600, True],
    [WOOL, "bales", "settlement_castle", 40, PIPS + "resource_wool.png", 600, True],
    [HORSES, "hundreds", "settlement_castle", 60, PIPS + "resource_horses.png", 600, True],
]
# Trade values. Gold is twice silver.
COMMODITIES = [[GOLD, 28.0, 1.0], [WOOL, 8.0, 1.0], [HORSES, 12.0, 1.0],
               # Charlemagne-era goods MK1212 still uses with no price row, so priced at 1
               ["res_cha_cloth", 12.0, 1.0], ["res_rom_glass", 12.0, 1.0]]  # silver is 14

# --- Final-tier requirements -------------------------------------------------
GREAT_CHRISTIAN_BUILDINGS = (
    "att_bld_eos_religion_east_church_major_4",
    "att_bld_eos_religion_east_church_major_faction_4",
    "att_bld_religion_catholic_major_church_4",
    "att_bld_religion_orthodox_major_church_4",
    "att_bld_religion_orthodox_major_ikon_4",
    "mk_bld_religion_bogomilism_major_church_4",
    "mk_bld_religion_cathar_major_church_4",
    "mk_bld_religion_eastern_major_church_3",
    "mk_bld_religion_eastern_major_ikon_3",
)
# Finished monasteries need wine, for the daily Mass, not wax: they make the wax
# themselves, and will be its only source once the wax chain is retired.
MONASTERY_TOPS = (
    "att_bld_religion_catholic_irish_major_monestary_4",
    "att_bld_religion_catholic_major_monestary_4",
    "att_bld_religion_orthodox_major_monestary_4",
    "mk_bld_religion_bogomilism_major_monastery_4",
    "mk_bld_religion_cathar_major_monastery_4",
    "mk_bld_religion_eastern_major_monastery_3",
)
CARPET_MAKERS = tuple(f"mk_bld_{k}kingdoms_industry_{size}_4"
                      for k in ("afr", "ara", "cru", "eas", "moo") for size in ("major", "minor"))
# Final tier of every MK1212 "Military Recruitment" chain (not armouries, engineers or mercenaries).
ROYAL_BARRACKS = tuple(f"mk_bld_{k}kingdoms_military_barracks_3" for k in KINGDOMS if k != "cru") + (
    "mk_bld_cenmigs_barracks_4", "mk_bld_moomigs_barracks_4", "mk_bld_nommigs_military_cavalry_3")
# The Catholic Military Order branch: Priory, Fort, Castle (tiers II to IV of
# the church chain), in major and minor settlements, plus the Teutonic version.
ORDER_LEVELS = {size: [f"att_bld_religion_catholic_{size}_order_{n}" for n in (1, 2, 3)] for size in ("major", "minor")}
ORDER_CASTLES = tuple(levels[-1] for levels in ORDER_LEVELS.values()) + tuple(
    f"att_bld_religion_catholic_{size}_order_to_3" for size in ("major", "minor"))
REQUIREMENTS = ([(key, BEESWAX, "beeswax-churches") for key in GREAT_CHRISTIAN_BUILDINGS]
                + [(key, "res_rom_wine", "wine-monasteries") for key in MONASTERY_TOPS]
                + [(key, HORSES, "horses-barracks") for key in ROYAL_BARRACKS]
                + [(key, HORSES, "horses-order-castles") for key in ORDER_CASTLES]
                + [(key, "res_sotr_cotton", "cotton-carpets") for key in CARPET_MAKERS]  # tier III needs cotton too
                + [("mk_bld_all_resources_silver_2", "res_att_dye", "copper-mint"),   # 0.6.5: copper, silver, gold
                   ("mk_bld_all_resources_silver_3", SILVER, "silver-mint"),
                   ("mk_bld_all_resources_silver_4", GOLD, "silver-mint")])

# --- Silver: a mining tree separate from the mint -----------------------------
# MK1212's "Silver" tree is really a mint: every settlement can build it, and it
# also produced silver, so silver was everywhere. It stays a mint (renamed, no
# production) and a new silver-mining tree, copied from gold's, produces silver
# only in settlements of lead, copper, gold and iron regions.
MINT_LEVELS = [f"mk_bld_all_resources_silver_{n}" for n in (1, 2, 3, 4)]
MINT_CHAIN = "mk_bch_resources_silver"
MINT_NAMES = {1: "Moneyer's Workshop", 2: "Mint", 3: "Assay House", 4: "Royal Mint"}
SILVER_PRODUCTION_EFFECT = "mk_effect_region_resource_silver_production"
SILVER_CHAIN, SILVER_SUPERCHAIN = "sotr_bch_resources_silver", "sotr_sch_resources_silver"
GOLD_MINE = ["att_bld_all_resources_gold_1"] + [f"att_bld_all_resources_gold_mine_{n}" for n in (2, 3, 4)]
SILVER_MINE = ["sotr_bld_all_resources_silver_1"] + [f"sotr_bld_all_resources_silver_mine_{n}" for n in (2, 3, 4)]
SILVER_MINE_NAMES = ("Silver Deposit", "Silver Mine", "Silver Workings", "Great Silver Mine")
SILVER_MINE_TEXTS = (
    "Where copper, iron and gold are dug, silver is rarely far behind.",
    "Silver ore is crushed, washed and roasted at the pithead.",
    "Deep galleries follow the richest veins into the mountain.",
    "A great mine draws miners, smelters and merchants from across the realm.",
)
# MK1212 relabels goods: its "dyes" regions are copper, "marble" is stone and
# "lead" is glass (0.2.3 to 0.2.9 wrongly offered silver mining in glass regions
# such as Venice).
SILVER_TEMPLATES = sorted(f"att_{size}_{metal}" for size in ("major", "minor")
                          for metal in ("dyes", "gold", "iron", "marble"))
# Trade value gate: the trade screen shows a good at 1 unless these two
# resources-table values are set, as they are for every other traded good.
RESOURCE_VALUE, RESOURCE_SECOND = 3, 5
RESOURCE_VALUES = (("res_mk_silver", (0, 0), (40, 600)),)


# --- Production -------------------------------------------------------------
def _production(levels, effect, amounts):
    return [[level, effect, "building_to_building_own", float(amount), float(amount) / 4, 0.0]
            for level, amount in zip(levels, amounts)]


WOOL_PRODUCERS = ([[f"mk_bld_{k}kingdoms_agriculture_sheep_{n}" for n in (2, 3, 4)] for k in KINGDOMS]
                  + [[f"att_bld_nomad_herders_sheep_{n}" for n in (2, 3, 4)],
                     [f"att_bld_barbmigs_herding_sheep_{n}" for n in (2, 3, 4)],
                     [f"att_bld_all_livestock_sheep_{n}" for n in (2, 3, 4)]])
HORSE_LEVELS = [[f"sotr_bld_{k}kingdoms_agriculture_horses_{n}" for n in (2, 3, 4)] for k in KINGDOMS]
PRODUCTION = (_production(["att_bld_all_resources_gold_1", "att_bld_all_resources_gold_mine_2",
                           "att_bld_all_resources_gold_mine_3", "att_bld_all_resources_gold_mine_4"],
                          GOLD_EFFECT, (20, 40, 60, 80))
              + [row for levels in WOOL_PRODUCERS for row in _production(levels, WOOL_EFFECT, (20, 30, 40))]
              + [row for levels in HORSE_LEVELS for row in _production(levels, HORSES_EFFECT, (20, 30, 40))])

PRODUCTION += _production(SILVER_MINE, SILVER_PRODUCTION_EFFECT, (20, 40, 60, 80))

HORSE_NAMES = {2: "Horse Pasture", 3: "Stud Farm", 4: "Royal Stud"}
LOCALISATION = {
    f"effects_description_{GOLD_EFFECT}": "Resource production: %n gold",
    f"effects_description_{WOOL_EFFECT}": "Resource production: %n wool",
    f"effects_description_{HORSES_EFFECT}": "Resource production: %n horses",
    f"resources_onscreen_text_{GOLD}": "Gold",
    f"resources_description_{GOLD}": "Gold buys armies, cathedrals and crowns.",
    f"resources_long_description_{GOLD}": "Mined gold, the most valuable of the metals traded in the medieval world. "
        "Worth twice its weight in silver, it is struck into coin by the royal mint and worked by goldsmiths.",
    f"resources_onscreen_text_{WOOL}": "Wool",
    f"resources_description_{WOOL}": "The fleece of the flock clothes half of Christendom.",
    f"resources_long_description_{WOOL}": "Wool was the great raw material of medieval industry. England, Castile and the "
        "Low Countries grew rich on it, and the looms of Flanders, Florence and the East depended on a steady supply.",
    f"resources_onscreen_text_{HORSES}": "Horses",
    f"resources_description_{HORSES}": "A good horse is worth more than a good sword.",
    f"resources_long_description_{HORSES}": "Warhorses were bred and traded across the medieval world, from the "
        "Andalusian studs and the Arabian deserts to the Persian plateau and the steppe.",
}
for levels in HORSE_LEVELS:
    for level in levels:
        LOCALISATION[f"building_culture_variants_name_{level}"] = HORSE_NAMES[int(level[-1])]
for level, name, text in zip(SILVER_MINE, SILVER_MINE_NAMES, SILVER_MINE_TEXTS):
    for culture in ("att_cult_roman", "att_cult_barbarian", "att_cult_eastern", "att_cult_nomadic"):
        LOCALISATION[f"building_culture_variants_name_{level}{culture}"] = name
    LOCALISATION[f"building_short_description_texts_short_description_{level}"] = text
LOCALISATION.update({
    f"building_chains_encyclopedia_name_{SILVER_CHAIN}": "Silver Mining",
    f"building_chains_chain_tooltip_{SILVER_CHAIN}": "Silver Production",
    f"building_chains_encyclopedia_description_{SILVER_CHAIN}": "Silver is mined where lead, copper, gold and "
        "iron are worked. The mint needs it to strike coin.",
})
# Renamed in MK1212's own text files (keys MK1212 already defines).
LOC_OVERRIDES = {
    "text/db/character_skills.loc": {
        "character_skills_localised_name_mk_skill_assassin_misdirection": "Knife Work",
        "character_skills_localised_description_mk_skill_assassin_misdirection": "A knife in a crowded camp, and one company fewer by morning.",
    },
    "text/db/resources.loc": {
        f"resources_onscreen_text_{OLD_GOLD}": "Gold Dust",
    },
    "text/db/effects.loc": {   # 0.8.18: the Mulberry Groves make silk (MK1212's good), not "textiles"
        "effects_description_att_effect_region_resource_silk_production": "Resource production: %n silk",
    },
    "text/db/building_chains.loc": {
        "building_chains_encyclopedia_name_mk_bch_resources_silver": "Mint",
        "building_chains_chain_tooltip_mk_bch_resources_silver": "Minting",
    },
    "text/db/building_culture_variants.loc": {
        f"building_culture_variants_name_mk_bld_all_resources_silver_{n}{culture}": name
        for n, name in MINT_NAMES.items()
        for culture in ("att_cult_roman", "att_cult_barbarian", "att_cult_eastern", "att_cult_nomadic")
    },
}

EXTRA_FILES = {  # new art, shipped beside the tables
    "ui/campaign ui/pips/resource_wool.png": "resource_wool.png",
    "ui/campaign ui/pips/resource_horses.png": "resource_horses.png",
}


# --- Table editors ------------------------------------------------------------
class _Tables:
    """MK1212's tables for one pack, edited in memory and written back once."""

    def __init__(self, relative_paths, read):
        self.paths, self.read, self.rows, self.raw, self.notes = relative_paths, read, {}, {}, {}

    def get(self, table):
        if table not in self.rows:
            path = table_path(table, self.paths)
            self.raw[table] = self.read(path)
            self.rows[table] = read_table(self.raw[table], SCHEMAS[table])
        return self.rows[table]

    def note(self, table, text):
        self.notes.setdefault(table, []).append(f"{SOTR_NAME} {SOTR_VERSION}: {text}")

    def append(self, table, new_rows, key_columns=(0,), label=""):
        rows = self.get(table)
        existing = {tuple(r[c] for c in key_columns) for r in rows}
        for row in new_rows:
            key = tuple(row[c] for c in key_columns)
            if key in existing:
                raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: {table} already has {key}; "
                                 "MK1212 now defines something State of the Realm adds, refusing to duplicate it")
            existing.add(key)
        rows.extend(new_rows)
        self.note(table, f"added {len(new_rows)} row(s){' for ' + label if label else ''}")

    def edits(self):
        out = []
        for table, rows in self.rows.items():
            if table not in self.notes:
                continue
            rebuilt = write_table(self.raw[table], SCHEMAS[table], rows)
            if read_table(rebuilt, SCHEMAS[table]) != rows:
                raise PatchError(f"{SOTR_NAME}: {table} did not round-trip")
            out.append((table_path(table, self.paths), rebuilt, "; ".join(self.notes[table])))
        return out


def _requirements(t: _Tables):
    by_key = {row[0]: row for row in t.get("building_levels")}
    counts = {}
    for key, resource, label in REQUIREMENTS:
        row = by_key.get(key)
        if row is None:
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: building level {key} no longer exists in MK1212")
        if row[LEVEL_RESOURCE] not in (None, resource):
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: {key} already requires {row[LEVEL_RESOURCE]}; "
                             "refusing to replace it")
        row[LEVEL_RESOURCE] = resource
        counts[label] = counts.get(label, 0) + 1
    for label, n in counts.items():
        t.note("building_levels", f"[{label}] final-tier requirement on {n} building levels")


def _resource_values(t: _Tables):
    by_key = {row[0]: row for row in t.get("resources")}
    for key, expected, new in RESOURCE_VALUES:
        row = by_key.get(key)
        if row is None:
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: resource {key} no longer exists in MK1212")
        current = (row[RESOURCE_VALUE], row[RESOURCE_SECOND])
        if current not in (expected, new):
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: {key} now has values {current}; refusing to edit it")
        row[RESOURCE_VALUE], row[RESOURCE_SECOND] = new
    t.note("resources", "[trade-values] gold and silver given the resource values every traded good has")


def _mint(t: _Tables):
    rows = t.get("building_effects_junction")
    keep = [r for r in rows if not (r[0] in MINT_LEVELS and r[1] == SILVER_PRODUCTION_EFFECT)]
    if len(rows) - len(keep) != len(MINT_LEVELS):
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: MK1212's silver tree no longer produces silver as expected")
    rows[:] = keep
    t.note("building_effects_junction", "[mint] the mint (MK1212's silver tree) no longer produces silver")


COPY_SOURCE = {}  # new building level -> the MK1212 level it was copied from


def _copy_levels(t: _Tables, mapping: dict, chain=None, effects=None, label="", copy_sets=True):
    """Copy building levels and every row that defines them, renaming keys.

    ``effects(new_key, effect_row)`` may return a changed row or None to drop it.
    """
    levels = {row[0]: row for row in t.get("building_levels")}
    next_id = max(row[LEVEL_ID] for row in levels.values()) + 1
    new_levels = []
    for old, new in mapping.items():
        COPY_SOURCE[new] = COPY_SOURCE.get(old, old)
        if old not in levels:
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: {old} no longer exists in MK1212")
        clone = list(levels[old]); clone[0] = new; clone[LEVEL_ID] = next_id; next_id += 1
        if chain:
            clone[1] = chain
        new_levels.append(clone)
    rename = lambda key: mapping.get(key, key)
    ups = [[rename(a), rename(b)] for a, b in t.get("building_upgrades_junction") if a in mapping or b in mapping]
    downs = [[rename(a), rename(b)] for a, b in t.get("building_downgrade_junctions") if a in mapping or b in mapping]
    variants = [[mapping[r[0]], *r[1:]] for r in t.get("building_culture_variants") if r[0] in mapping]
    sets = [[r[0], mapping[r[1]], *r[2:]] for r in t.get("building_set_to_building_junctions")
            if copy_sets and r[1] in mapping]
    displays = []
    for r in t.get("campaign_settlement_display_building_ids"):
        if r[0] in mapping:
            clone = list(r); clone[0] = clone[3] = mapping[r[0]]; displays.append(clone)
    fx = []
    for r in t.get("building_effects_junction"):
        if r[0] in mapping:
            row = [mapping[r[0]], *r[1:]]
            row = effects(row) if effects else row
            if row:
                fx.append(row)
    if not variants:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: no culture variants found to copy for {label}")
    t.append("building_levels", new_levels, label=label)
    t.append("building_upgrades_junction", ups, (0, 1), label)
    t.append("building_downgrade_junctions", downs, (0, 1), label)
    t.append("building_culture_variants", variants, (0, 1, 2, 7, 8), label)
    if sets:
        t.append("building_set_to_building_junctions", sets, (0, 1, 2), label)
    if displays:
        t.append("campaign_settlement_display_building_ids", displays, tuple(range(9)), label)
    t.append("building_effects_junction", fx, (0, 1, 2), label)
    techs = [[mapping[level], tech] for level, tech in t.get("building_level_required_technology_junctions")
             if level in mapping]
    if techs:
        t.append("building_level_required_technology_junctions", techs, (0, 1), f"{label} technologies")
    return variants


def _silver_mining(t: _Tables):
    mapping = dict(zip(GOLD_MINE, SILVER_MINE))
    wealth = {"att_effect_economy_gdp_industry", "att_effect_economy_gdp_trade_local"}

    def effects(row):
        if row[1] in wealth:  # silver is worth half as much as gold
            row[3], row[4] = row[3] / 2, row[4] / 2
        return row

    variants = _copy_levels(t, mapping, chain=SILVER_CHAIN, effects=effects, label="silver mining")
    for row in variants:  # silver art and the new texts
        n = int(row[0][-1])
        row[6] = f"mk_bld_resources_silver_0{n}"
        row[10] = row[11] = row[0]
    t.append("building_superchains", [[SILVER_SUPERCHAIN, 1]], label="silver mining")
    t.append("building_chains", [[SILVER_CHAIN, "", "money", True, SILVER_SUPERCHAIN]], label="silver mining")
    t.append("building_chain_to_slots", [[SILVER_CHAIN, "settlement_sho_generic"]], (0, 1))
    t.append("building_chain_availability_sets", [[SILVER_CHAIN, "att_bas_resources"]], (0, 1))
    # The id column holds numbers stored as text; the game reads them as numbers.
    slots = t.get("slot_template_to_building_superchain_junctions")
    first_id = max(int(r[1]) for r in slots if r[1].isdigit()) + 1
    t.append("slot_template_to_building_superchain_junctions",
             [[SILVER_SUPERCHAIN, str(first_id + i), template] for i, template in enumerate(SILVER_TEMPLATES)],
             (0, 2), "silver mining regions")


def _horse_branch(t: _Tables):
    """A stud-farm branch on each MK1212 kingdom farm, copied from its sheep branch."""
    levels = {row[0]: row for row in t.get("building_levels")}
    next_id = max(row[LEVEL_ID] for row in levels.values()) + 1
    new_levels, ups, downs, variants, sets, displays = [], [], [], [], [], []
    sheep_to_horse = {}
    for kingdom, horse_keys in zip(KINGDOMS, HORSE_LEVELS):
        for n, horse in zip((2, 3, 4), horse_keys):
            sheep_to_horse[f"mk_bld_{kingdom}kingdoms_agriculture_sheep_{n}"] = horse
    for sheep, horse in sheep_to_horse.items():
        row = levels.get(sheep)
        if row is None:
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: {sheep} no longer exists in MK1212")
        clone = list(row); clone[0] = horse; clone[LEVEL_ID] = next_id; next_id += 1
        new_levels.append(clone)
    rename = lambda key: sheep_to_horse.get(key, key)
    for a, b in t.get("building_upgrades_junction"):
        if a in sheep_to_horse or b in sheep_to_horse:
            ups.append([rename(a), rename(b)])
    for a, b in t.get("building_downgrade_junctions"):
        if a in sheep_to_horse or b in sheep_to_horse:
            downs.append([rename(a), rename(b)])
    for row in t.get("building_culture_variants"):
        if row[0] in sheep_to_horse:
            n = row[0][-1]
            clone = list(row); clone[0] = sheep_to_horse[row[0]]
            clone[6] = f"att_bld_roman_east_livestock_horses_{n}"      # vanilla horse-breeder art
            clone[10] = clone[11] = f"att_bld_all_livestock_horses_{n}"  # vanilla horse descriptions
            variants.append(clone)
    for row in t.get("building_set_to_building_junctions"):
        if row[1] in sheep_to_horse:
            clone = list(row); clone[1] = sheep_to_horse[row[1]]; sets.append(clone)
    for row in t.get("campaign_settlement_display_building_ids"):
        if row[0] in sheep_to_horse:
            clone = list(row); clone[0] = clone[3] = sheep_to_horse[row[0]]; displays.append(clone)
    effects = []
    for r in t.get("building_effects_junction"):
        if r[0] not in sheep_to_horse:
            continue
        row = [sheep_to_horse[r[0]], *r[1:]]
        if row[1].startswith("att_effect_food_production"):
            row[3], row[4] = row[3] / 2, row[4] / 2   # horses eat as much as they give
        elif row[1].startswith("att_effect_economy_gdp"):
            continue                                   # wealth comes from the wheat field below
        effects.append(row)
    grain_wealth = {}
    for r in t.get("building_effects_junction"):
        if "_agriculture_grain_" in r[0] and r[1].startswith("att_effect_economy_gdp"):
            grain_wealth.setdefault(r[0], []).append(r)
    for sheep, horse in sheep_to_horse.items():  # the same wealth as a wheat field of that tier
        grain = sheep.replace("_sheep_", "_grain_")
        matched = grain_wealth.get(grain, [])
        if not matched:
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: no wheat field {grain} to take horse-farm wealth from")
        effects.extend([horse, *r[1:]] for r in matched)
    for horse in sheep_to_horse.values():  # better mounts for cavalry raised in the province
        n = int(horse[-1])
        effects.append([horse, f"att_effect_unit_equipment_cavalry_horse_bonus_{'i' * (n - 1)}",
                        "province_to_province_own", 5.0 * (n - 1), 5.0 * (n - 1), 0.0])
    expected = len(sheep_to_horse)
    if len(variants) < expected or len(ups) != expected or len(downs) != expected:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: MK1212's sheep farms are no longer laid out as expected")
    t.append("building_levels", new_levels, label="horse branch")
    t.append("building_upgrades_junction", ups, (0, 1), "horse branch")
    t.append("building_downgrade_junctions", downs, (0, 1), "horse branch")
    t.append("building_culture_variants", variants, (0, 1, 2, 7), "horse branch")
    t.append("building_set_to_building_junctions", sets, (0, 1, 2), "horse branch")
    t.append("campaign_settlement_display_building_ids", displays, (0,), "horse branch")
    t.append("building_effects_junction", effects, (0, 1, 2), "horse branch")
    techs = [[sheep_to_horse[level], tech] for level, tech in t.get("building_level_required_technology_junctions")
             if level in sheep_to_horse]
    t.append("building_level_required_technology_junctions", techs, (0, 1), "horse branch technologies")


# --- Military Order garrisons -----------------------------------------------
# Garrison groups of the orders' own units. A faction gets only the units it is
# allowed to field, so each group pairs a Templar or Hospitaller unit (most
# Catholic factions) with the Iberian orders' equivalent (Castile and Aragon).
ORDER_GROUPS = {
    "sotr_order_spear_sergeants": ["mk_mio_t1_hospitaller_sergeant_spearmen"],
    "sotr_order_crossbow_sergeants": ["mk_mio_t1_templar_crossbowmen_sergeants", "mk_cas_t1_order_crossbows"],
    "sotr_order_knights_dismounted": ["mk_mio_t1_templar_knights_dismounted"],
    "sotr_order_mounted_sergeants": ["mk_mio_t1_hospitaller_mounted_sergeants", "mk_cas_t1_order_knights"],
}
# Priory (tier II), Fort (tier III), Castle (tier IV)
ORDER_GARRISON = [
    ["sotr_order_spear_sergeants", "sotr_order_crossbow_sergeants"],
    ["sotr_order_spear_sergeants", "sotr_order_crossbow_sergeants", "sotr_order_knights_dismounted"],
    ["sotr_order_spear_sergeants", "sotr_order_crossbow_sergeants", "sotr_order_knights_dismounted",
     "sotr_order_mounted_sergeants"],
]


def _order_garrisons(t: _Tables):
    garrisons = t.get("building_level_armed_citizenry_junctions")
    for levels in ORDER_LEVELS.values():
        if any(r[0] in levels for r in garrisons):
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: MK1212's military order buildings now have a garrison; "
                             "refusing to add another")
    t.append("armed_citizenry_unit_groups", [[g] for g in ORDER_GROUPS], label="military order garrisons")
    links = t.get("armed_citizenry_units_to_unit_groups_junctions")
    next_id = max(r[0] for r in links) + 1
    rows = []
    for group, units in ORDER_GROUPS.items():
        for unit in units:
            rows.append([next_id, 0, 0, unit, group]); next_id += 1
    t.append("armed_citizenry_units_to_unit_groups_junctions", rows, (3, 4), "military order garrisons")
    next_id = max(r[1] for r in garrisons) + 1
    rows = []
    for levels in ORDER_LEVELS.values():
        for level, groups in zip(levels, ORDER_GARRISON):
            for group in groups:
                rows.append([level, next_id, 0, group]); next_id += 1
    t.append("building_level_armed_citizenry_junctions", rows, (1,), "military order garrisons")


TEUTONIC_FORTS = [f"att_bld_religion_catholic_{size}_order_to_{n}" for size in ("major", "minor") for n in (1, 2, 3)]
RITTERBRUDER, SWORDBRETHREN = "mk_teu_t1_ritterbruder_garrison", "mk_teu_t1_swordbrethren_garrison"


def _teutonic_garrisons(t: _Tables):
    """MK1212's Teutonic forts mix in a Swordbrethren group that most factions
    cannot field, so they only ever raise one Ritterbruder. Make it 1, 2 and 3."""
    rows = [r for r in t.get("building_level_armed_citizenry_junctions") if r[0] in TEUTONIC_FORTS]
    for n in (1, 2, 3):
        for size in ("major", "minor"):
            level = f"att_bld_religion_catholic_{size}_order_to_{n}"
            groups = sorted(r[3] for r in rows if r[0] == level)
            if len(groups) != n or set(groups) - {RITTERBRUDER, SWORDBRETHREN}:
                raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: {level} no longer has the garrison expected")
    for r in rows:
        r[3] = RITTERBRUDER
    t.note("building_level_armed_citizenry_junctions", "[teutonic-garrisons] Teutonic forts raise 1, 2 and 3 Ritterbruder")


def _building_sets(t: _Tables):
    """The building browser's categories: silver mining under Resource, the mint under Civic."""
    sets = t.get("building_set_to_building_junctions")
    mint = [r for r in sets if r[0] == MINT_CHAIN and r[2] == "att_building_set_resource"]
    if len(mint) != 1:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: the mint is no longer in the Resource category")
    mint[0][2] = "att_building_set_civic"
    t.note("building_set_to_building_junctions", "[mint] moved from the Resource category to Civic")
    t.append("building_set_to_building_junctions", [[SILVER_CHAIN, None, "att_building_set_resource", None]],
             (0, 1, 2), "silver mining")


# --- Goods, second wave: cotton, flax, incense and paper ----------------------
# Each new good comes from a new branch on an existing MK1212 chain, copied from
# a sibling branch, so it appears wherever that chain does: crops on the farms
# of the cultures that grew them, paper mills on the workshop chains.
WAVE2 = {
    # good: (name, unit, resource values, trade value, description, long description)
    "cotton": ("Cotton", "bales", (50, 600), 10.0, "Light cloth for hot lands, and the fustian of Lombardy.",
               "Cotton was grown across Egypt, Syria, Anatolia and the Maghreb. Its cloth clothed the Islamic world, "
               "and its fibre, woven with linen into fustian, made the fortune of the Lombard towns."),
    "flax": ("Flax", "bales", (40, 600), 8.0, "Linen for shirts and sails, and rags for paper.",
             "Flax was retted and spun into linen from Flanders to the Baltic and along the Nile. Worn linen, "
             "beaten to pulp, was the raw material of medieval paper."),
    "incense": ("Incense", "sacks", (70, 600), 18.0, "Frankincense and myrrh, burned before God in every faith.",
                "Frankincense and myrrh came from the trees of southern Arabia and the Horn of Africa. Mosques, "
                "synagogues and churches alike burned them, and the caravans that carried them grew rich."),
    "paper": ("Paper", "reams", (50, 600), 14.0, "The memory of courts, counting houses and schools.",
              "Paper reached the Islamic world from Samarkand and spread through Baghdad, Damascus and al-Andalus. "
              "By the thirteenth century the mills of Xàtiva and Fabriano made it for Christian Europe."),
    "honey": ("Honey", "jars", (40, 600), 6.0, "The sweetness of the cloister, before sugar reached the North.",
              "Honey sweetened the medieval table wherever sugar was too dear, and fermented into mead. Monasteries "
              "kept bees for both honey and the wax of their altar candles."),
    "hemp": ("Hemp", "bales", (40, 600), 6.0, "Rope, sailcloth and sacking.",
             "Hemp was grown across Europe for its tough fibre. Every ship needed miles of hemp rope, and the "
             "ropewalks of the ports bought all the countryside could grow."),
    "rice": ("Rice", "sacks", (40, 600), 6.0, "A grain of the irrigated south.",
             "Rice came west with the Arabs, to the irrigated huertas of Valencia and Murcia, the Nile and the "
             "rivers of Iraq and Persia. Christian Europe bought it as a costly import for the sick and the rich."),
    "saffron": ("Saffron", "pouches", (80, 600), 24.0, "Worth more than its weight in silver.",
                "Saffron, the dried stigmas of a crocus, was picked by hand, flower by flower. Grown in Persia, "
                "al-Andalus and later Aragon and Tuscany, it coloured and flavoured the food of the rich and "
                "dyed cloth gold."),
    "dates": ("Dates", "baskets", (50, 600), 8.0, "Food of the oasis and the caravan.",
              "The date palm fed the oases of the Sahara, Arabia and Iraq. Dried dates kept for months and "
              "travelled with every caravan."),
}
WAVE2_KEY = {good: f"res_sotr_{good}" for good in WAVE2}
WAVE2_EFFECT = {good: f"sotr_effect_region_resource_{good}_production" for good in WAVE2}
WAVE2_PIP = {good: f"resource_{good}.png" for good in WAVE2}
GRAIN_PRODUCTION = "mk_effect_region_resource_grain_production"
INDUSTRY_PRODUCTION = "mk_effect_region_resource_industry_production"

# Crop branches off the farm's Wheat Field (tier II): a wheat field can be
# turned over to a cash crop at tiers III and IV. (0.2.8 put them on the farm's
# first tier as further branches, where the game did not show them.)
CROPS = {
    "cotton": (("afr", "ara", "cru", "eas", "moo", "ibe"), ("Cotton Farm", "Cotton Plantation"),
               "Cotton, picked and ginned for the weavers."),
    "flax": (("wes", "cen", "sla", "ita", "ara", "ibe", "eas", "moo", "afr"), ("Flax Farm", "Great Flax Farm"),
             "Flax, retted and spun into linen."),
    "incense": (("ara", "afr"), ("Incense Garden", "Great Incense Garden"),
                "Frankincense and myrrh, tapped from the trees."),
    "hemp": (("wes", "cen", "sla", "ita"), ("Hemp Field", "Great Hemp Field"),
             "Hemp, retted and broken for rope and sailcloth."),
    "rice": (("ibe", "ara", "eas", "moo"), ("Rice Paddy", "Irrigated Rice Fields"),
             "Rice, grown in flooded, irrigated fields."),
    "saffron": (("ibe", "ara", "eas"), ("Saffron Field", "Great Saffron Field"),
                "Saffron, picked by hand from the crocus."),
    "dates": (("afr", "ara", "moo", "eas"), ("Date Grove", "Great Date Palm Grove"),
              "Dates, from the palm groves of the oases."),
}
# Paper-mill branch on the workshop chains (copied from the workshop itself).
PAPER_CULTURES = ("wes", "cen", "ibe", "ita", "ara", "eas", "moo", "afr", "cru", "ort", "sla")   # all since 0.6.4
PAPER_NAMES = ("Paper Maker", "Paper Mill", "Great Paper Mill")
PAPER_TEXT = "Paper, made from linen rags."
PAPER_ICONS = ("mk_bld_cenkingdoms_civic_print_1", "mk_bld_cenkingdoms_civic_print_2", "mk_bld_cenkingdoms_civic_print_3")

WEAVERS = [f"mk_bld_{k}kingdoms_industry_{size}_3" for k in ("afr", "ara", "cru", "eas", "moo") for size in ("major", "minor")]
# Italian civic branches run one tier longer: their University is school_4.
SCHOOLS = ([f"mk_bld_{k}kingdoms_civic_{size}_school_{4 if k == 'ita' else 3}"
            for k in ("afr", "cen", "cru", "ibe", "ita", "nom", "ort", "sla", "wes")
            for size in ("major", "minor")] + ["mk_bld_ortkingdoms_civic_major_school_3_arm"]
           + [f"mk_bld_{k}kingdoms_civic_{size}_madrasa_3" for k in ("ara", "eas", "moo") for size in ("major", "minor")])
GREAT_TEMPLES = ([f"mk_bld_religion_{faith}_{size}_{branch}4" for faith in ("sunni", "shia", "ibadi")
                  for size in ("major", "minor") for branch in ("", "khanqah_")]
                 + [f"mk_bld_religion_jewish_{size}_synagogue_4" for size in ("major", "minor")])
TIMBER, IRON, GLASS = "res_rom_timber", "res_rom_iron", "res_rom_lead"   # MK1212 shows res_rom_lead as Glass
WAVE2_REQUIREMENTS = (
    [(key, WAVE2_KEY["cotton"], "cotton-weavers") for key in WEAVERS]
    + [(key, WAVE2_KEY["paper"], "paper-universities") for key in SCHOOLS]
    + [(key, WAVE2_KEY["incense"], "incense-great-temples") for key in GREAT_TEMPLES]
    + [(key, TIMBER, "timber-military-ports") for key in (
        "att_bld_all_resources_port_military_4", "att_bld_barbarian_port_military_4",
        "att_bld_eastern_sassanid_port_military_4", "att_bld_roman_east_port_military_4",
        "att_bld_roman_west_port_military_4")]
    + [(f"mk_bld_{k}kingdoms_industry_{size}_{n}", IRON, "iron-blast-furnaces")
       for k in ("cen", "ibe", "ita", "wes") for size in ("major", "minor") for n in (3, 4)]
    + [(f"mk_bld_ortkingdoms_industry_{size}_{n}", GLASS, "glass-mosaics") for size in ("major", "minor") for n in (3, 4)]
    + [(f"mk_bld_slakingdoms_industry_{size}_{n}", TIMBER, "timber-carpenters") for size in ("major", "minor")
       for n in (3, 4)]
)


def _wave2_levels(good, culture, size=None):
    if good == "paper":
        return [f"sotr_bld_{culture}kingdoms_industry_{size}_paper_{n}" for n in (2, 3, 4)]
    return [f"sotr_bld_{culture}kingdoms_agriculture_{good}_{n}" for n in (3, 4)]


# Cash crops are grown for money, not food: share of a wheat field's food kept,
# and its farm wealth raised by half.
CROP_FOOD = {"flax": 0.3, "cotton": 0.15, "incense": 0.1, "hemp": 0.3, "rice": 0.75, "saffron": 0.1, "dates": 0.6}
# Share of the standard crop output (20 per tier above I): saffron is precious
# and picked by hand; rice and dates are mostly eaten where they grow.
CROP_AMOUNT = {"saffron": 0.25, "rice": 0.5, "dates": 0.5}
# Food crops (rice, dates) keep most of the food, so their wealth rises less.
DATES_FOOD = {3: 60, 4: 80}      # flat food (camel herds 90/110: dates feed fewer)
DATES_WEALTH = {3: 250, 4: 350}  # flat farm wealth (camel herds 350/450)
CROP_WEALTH = {"flax": 1.5, "cotton": 1.5, "incense": 1.5, "hemp": 1.5, "rice": 1.1, "saffron": 1.5, "dates": 1.2}


def _wave2_branch(t: _Tables, good, mapping, drop_effect, halve_food, names, text, icons=None):
    production = {}
    for old, new in mapping.items():
        amount = CROP_AMOUNT.get(good, 1.0)
        production[new] = [new, WAVE2_EFFECT[good], "building_to_building_own",
                           *[float(round(v * amount)) for v in (10 * int(new[-1]), 2.5 * int(new[-1]), 0)]]   # 0.6.5: MK1212's scale

    def effects(row):
        if row[1] == drop_effect:
            return None
        if good == "dates":   # 0.7.4: oasis palms, like camel herds, do not depend on fertility
            n = int(row[0][-1]) if row[0][-1].isdigit() else 3
            if row[1] == "att_effect_food_production_fertility":
                return None
            if row[1] == "att_effect_food_production_farming_grain":
                row[3], row[4] = float(DATES_FOOD[n]), float(DATES_FOOD[n] // 2)
                return row
            if row[1] == "att_effect_economy_gdp_fertility_agriculture":
                row[1], row[3], row[4] = "att_effect_economy_gdp_agriculture_farming", float(DATES_WEALTH[n]), float(DATES_WEALTH[n] // 2)
                return row
        if halve_food and row[1].startswith("att_effect_food_production"):
            row[3], row[4] = round(row[3] * CROP_FOOD[good]), round(row[4] * CROP_FOOD[good])
        elif halve_food and row[1].startswith("att_effect_economy_gdp"):
            row[3], row[4] = float(round(row[3] * CROP_WEALTH[good])), float(round(row[4] * CROP_WEALTH[good]))
        return row

    variants = _copy_levels(t, mapping, effects=effects, label=f"{good} branch", copy_sets=False)
    for row in t.get("building_levels"):
        if row[0] in production:
            row[LEVEL_RESOURCE] = None   # set below, not inherited from the building copied
    for row in variants:
        n = int(row[0][-1])
        if icons:
            row[6] = icons[n - 2]
        row[10] = row[11] = row[0]
    t.append("building_effects_junction", list(production.values()), (0, 1, 2), f"{good} production")
    for new in mapping.values():
        n = int(new[-1])
        LOCALISATION[f"building_culture_variants_name_{new}"] = names[n - 5 + len(names)]
        LOCALISATION[f"building_short_description_texts_short_description_{new}"] = text


def _wave2(t: _Tables):
    goods = list(WAVE2)
    t.append("resources", [[WAVE2_KEY[g], WAVE2[g][1], "settlement_castle", WAVE2[g][2][0], PIPS + WAVE2_PIP[g],
                            WAVE2[g][2][1], True] for g in goods], label="cotton, flax, incense and paper")
    t.append("resources_to_campaign_junctions", [["main_attila", WAVE2_KEY[g]] for g in goods], (0, 1),
             "cotton, flax, incense and paper")
    t.append("commodities", [[WAVE2_KEY[g], WAVE2[g][3], 1.0] for g in goods], label="cotton, flax, incense and paper")
    t.append("effects", [[WAVE2_EFFECT[g], "resource_positive.png", 1, "resource_negative.png"] for g in goods])
    t.append("effect_bonus_value_resource_junction", [[WAVE2_EFFECT[g], "production", WAVE2_KEY[g]] for g in goods])
    for g in goods:
        name, _, _, _, desc, long_desc = WAVE2[g]
        LOCALISATION[f"resources_onscreen_text_{WAVE2_KEY[g]}"] = name
        LOCALISATION[f"resources_description_{WAVE2_KEY[g]}"] = desc
        LOCALISATION[f"resources_long_description_{WAVE2_KEY[g]}"] = long_desc
        LOCALISATION[f"effects_description_{WAVE2_EFFECT[g]}"] = f"Resource production: %n {name.lower()}"
    for good, (cultures, names, text) in CROPS.items():
        for k in cultures:
            mapping = dict(zip([f"mk_bld_{k}kingdoms_agriculture_grain_{n}" for n in (3, 4)],
                               _wave2_levels(good, k)))
            _wave2_branch(t, good, mapping, GRAIN_PRODUCTION, True, names, text)
    mills = []
    for k in PAPER_CULTURES:
        for size in ("major", "minor"):
            mapping = dict(zip([f"mk_bld_{k}kingdoms_industry_{size}_{n}" for n in (2, 3, 4)],
                               _wave2_levels("paper", k, size)))
            _wave2_branch(t, "paper", mapping, INDUSTRY_PRODUCTION, False, PAPER_NAMES, PAPER_TEXT, PAPER_ICONS)
            mills += [mapping[f"mk_bld_{k}kingdoms_industry_{size}_{n}"] for n in (3, 4)]
    # Requirements, MK1212's buildings and the new paper mills (linen rags).
    by_key = {row[0]: row for row in t.get("building_levels")}
    counts = {}
    for key, resource, label in WAVE2_REQUIREMENTS + [(m, WAVE2_KEY["flax"], "flax-paper-mills") for m in mills]:
        row = by_key.get(key)
        if row is None:
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: building level {key} no longer exists in MK1212")
        if row[LEVEL_RESOURCE] not in (None, resource):
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: {key} already requires {row[LEVEL_RESOURCE]}; refusing to replace it")
        row[LEVEL_RESOURCE] = resource
        counts[label] = counts.get(label, 0) + 1
    for label, n in counts.items():
        t.note("building_levels", f"[{label}] final-tier requirement on {n} building levels")


for _good in WAVE2:
    EXTRA_FILES[f"ui/campaign ui/pips/{WAVE2_PIP[_good]}"] = WAVE2_PIP[_good]


# --- v0.6.4: industry for every culture (agreed 16 December 2026) -----------------
# Every culture's workshop chain gains the same branches off its first tier, so
# any realm can process any input: England can weave imported cotton, Sweden
# can make glass. Each branch needs its input good from tier III (faction-wide,
# made or imported); raw goods stay where the map's resources and farms are.
# The branches are copied from the culture's own workshop levels (II to IV),
# keeping their wealth and art, with their output changed.
INDUSTRY_CULTURES = ("afr", "ara", "cen", "cru", "eas", "ibe", "ita", "moo", "ort", "sla", "wes")
FINE_CLOTHING = "res_sotr_fine_clothing"
FINE_CLOTHING_EFFECT = "sotr_effect_region_resource_fine_clothing_production"
CLOTH, SILK, INDUSTRY_GOOD = "res_cha_cloth", "res_rom_textiles", "res_att_industry"
GOOD_PRODUCTION_EFFECT = {CLOTH: "cha_effect_region_resource_cloth_production", GLASS: "att_effect_region_resource_lead_production",
                          INDUSTRY_GOOD: INDUSTRY_PRODUCTION, FINE_CLOTHING: FINE_CLOTHING_EFFECT}
INDUSTRY_BRANCHES = {
    # branch: (output, input from tier III, amount factor, names II-IV, text, icon source levels II-IV, cultures left out)
    "woolweaver": (CLOTH, WOOL, 1.0, ("Wool Weaver", "Cloth Hall", "Drapers' Guild"), "Woollen cloth, woven from wool.",
                   tuple(f"mk_bld_arakingdoms_industry_major_{n}" for n in (2, 3, 4)), ()),
    "linenweaver": (CLOTH, WAVE2_KEY["flax"], 1.0, ("Linen Weaver", "Linen Workshop", "Linen Weavers' Guild"),
                    "Linen cloth, woven from flax.", tuple(f"mk_bld_arakingdoms_industry_major_{n}" for n in (2, 3, 4)), ()),
    "cottonmill": (CLOTH, WAVE2_KEY["cotton"], 1.0, ("Cotton Spinner", "Cotton Mill", "Fustian Workshop"),
                   "Cotton cloth and fustian, woven from cotton.",
                   tuple(f"mk_bld_arakingdoms_industry_major_{n}" for n in (2, 3, 4)), ()),
    "tailor": (FINE_CLOTHING, SILK, 0.5, ("Tailor", "Silk Tailor", "Clothiers' Guild"),
               "Fine clothing for courts and the rich, cut from silk.",
               tuple(f"att_bld_all_resources_silk_{n}" for n in (2, 3, 4)), ()),
    "glassworks": (GLASS, TIMBER, 1.0, ("Glassblower", "Glassworks", "Glassmakers' Guild"),
                   "Glass, blown in wood-fired furnaces.", tuple(f"att_bld_all_resources_lead_{n}" for n in (2, 3, 4)), ()),
    "smithy": (INDUSTRY_GOOD, IRON, 1.0, ("Smithy", "Metalworks", "Smiths' Guild"),
               "Tools, locks and nails, worked from iron.",
               tuple(f"att_bld_all_resources_iron_blacksmith_{n}" for n in (2, 3, 4)), ("cen", "ibe", "ita", "wes")),
    "carpenter": (INDUSTRY_GOOD, TIMBER, 1.0, ("Joiner", "Carpentry Workshop", "Carpenters' Guild"),
                  "Furniture, barrels and carts, made from timber.",
                  tuple(f"mk_bld_slakingdoms_industry_major_{n}" for n in (2, 3, 4)), ("sla",)),
}


def _industry_branch_levels(branch, culture, size):
    return [f"sotr_bld_{culture}kingdoms_industry_{size}_{branch}_{n}" for n in (2, 3, 4)]


def _industry_for_all(t: _Tables):
    t.append("resources", [[FINE_CLOTHING, "bolts", "settlement_castle", 80, PIPS + "resource_fine_clothing.png", 600, True]],
             label="fine clothing")
    t.append("resources_to_campaign_junctions", [["main_attila", FINE_CLOTHING]], (0, 1), "fine clothing")
    t.append("commodities", [[FINE_CLOTHING, 22.0, 1.0]], label="fine clothing")
    t.append("effects", [[FINE_CLOTHING_EFFECT, "resource_positive.png", 1, "resource_negative.png"]], label="fine clothing")
    t.append("effect_bonus_value_resource_junction", [[FINE_CLOTHING_EFFECT, "production", FINE_CLOTHING]], label="fine clothing")
    LOCALISATION[f"resources_onscreen_text_{FINE_CLOTHING}"] = "Fine Clothing"
    LOCALISATION[f"resources_description_{FINE_CLOTHING}"] = "Silk robes and gowns for the court."
    LOCALISATION[f"resources_long_description_{FINE_CLOTHING}"] = (
        "Silk was cut and sewn into the robes, gowns and vestments of kings, prelates and merchants. "
        "Tailors of Paris, Florence, Constantinople and Baghdad made it, and the rich paid dearly to be seen in it.")
    LOCALISATION[f"effects_description_{FINE_CLOTHING_EFFECT}"] = "Resource production: %n fine clothing"
    known = {r[0] for r in t.get("effects")}
    for good, effect in GOOD_PRODUCTION_EFFECT.items():
        if effect not in known:
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: production effect {effect} for {good} no longer exists")
    levels = {r[0]: r for r in t.get("building_levels")}
    made, requirements = 0, 0
    for branch, (output, needs, factor, names, text, icons, left_out) in INDUSTRY_BRANCHES.items():
        for k in INDUSTRY_CULTURES:
            if k in left_out:
                continue
            for size in ("major", "minor"):
                sources = [f"mk_bld_{k}kingdoms_industry_{size}_{n}" for n in (2, 3, 4)]
                mapping = dict(zip(sources, _industry_branch_levels(branch, k, size)))
                production = []
                for new in mapping.values():
                    n = int(new[-1])
                    amount = float(round(10 * n * factor))   # 20, 30, 40: MK1212's workshop scale
                    production.append([new, GOOD_PRODUCTION_EFFECT[output], "building_to_building_own", amount, amount / 4, 0.0])
                variants = _copy_levels(t, mapping, effects=lambda row: None if row[1] == INDUSTRY_PRODUCTION else row,
                                        label=f"{branch} branch", copy_sets=False)
                for row in variants:   # culture variants: icon and art names
                    n = int(row[0][-1])
                    if icons[n - 2] in levels:
                        row[6] = icons[n - 2]
                    row[10] = row[11] = row[0]
                new_keys = set(mapping.values())
                for row in t.get("building_levels"):
                    if row[0] in new_keys:
                        n = int(row[0][-1])
                        row[LEVEL_RESOURCE] = needs if n >= 3 else None
                        requirements += 1 if n >= 3 else 0
                t.append("building_effects_junction", production, (0, 1, 2), f"{branch} production")
                for new in mapping.values():
                    n = int(new[-1])
                    LOCALISATION[f"building_culture_variants_name_{new}"] = names[n - 2]
                    LOCALISATION[f"building_short_description_texts_short_description_{new}"] = text
                made += 3
    t.note("building_levels", f"[industry] {made} workshop branch levels for every culture; {requirements} need their input")


def _variants_closed(t: _Tables):
    """Local and Export variants can no longer be started (0.6.4); built ones stay, so saves still load."""
    rows = t.get("building_upgrades_junction")
    def variant(key):
        return key.startswith("sotr_bld_") and key.endswith(("_local", "_export"))
    keep = [row for row in rows if not (variant(row[1]) and not variant(row[0]))]
    closed = len(rows) - len(keep)
    if closed == 0:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: no Local or Export branch found to close")
    rows[:] = keep
    t.note("building_upgrades_junction", f"[variants] {closed} ways into the Local and Export branches closed")


EXTRA_FILES["ui/campaign ui/pips/resource_fine_clothing.png"] = "resource_fine_clothing.png"
EXTRA_FILES["ui/campaign ui/pips/resource_ivory.png"] = "resource_ivory.png"
IVORY = "res_sotr_ivory"
# 0.7.11: the message when a merchant reaches a trade node (kept in step with SOTR_NODES).
NODE_MESSAGES = {   # 0.8.30: 30 at every node
    "sudan_gold": ("Sub-Saharan gold", "30 gold"), "taghaza_salt": ("Saharan salt", "30 salt"),
    "mali_gold": ("Gold of Mali", "30 gold"), "fezzan_slaves": ("Fezzan slave road", "30 slaves"),
    "indies_silk": ("Silk of the Indies", "30 silk"), "guinea_pepper": ("Guinea coast pepper", "30 spices"),
    "caribbean_sugar": ("Caribbean sugar", "30 sugar"), "new_world_silver": ("New World silver", "30 silver"),
    "nubia_gold": ("Nubian gold", "30 gold"), "abyssinia_ivory": ("Ivory of the Blue Nile", "30 ivory"),
    "zanj_ivory": ("Zanj coast ivory", "30 ivory"), "zanj_slaves": ("Zanj slaves", "30 slaves"),
    "socotra_incense": ("Socotra incense", "30 incense"), "malabar_spices": ("Malabar pepper", "30 spices"),
    "gujarat_cotton": ("Gujarat cotton", "30 cotton"), "silk_road": ("Silk Road", "30 silk"),
    "steppe_horses": ("Steppe horses", "30 horses"), "fur_road": ("Fur road", "30 furs"),
    "volga_wax": ("Volga wax and honey", "30 beeswax"),
}
LOCALISATION["message_event_text_text_sotr_node_title"] = "Trade node reached"
for _k, (_name, _goods) in NODE_MESSAGES.items():
    LOCALISATION[f"message_event_text_text_sotr_node_{_k}"] = _name
    LOCALISATION[f"message_event_text_text_sotr_node_{_k}_secondary"] = (
        f"Your merchant has reached {_name}. While he stays, the realm takes in {_goods} a turn (shared with any "
        "other merchant at the node), and more once he is a Caravan Master. The goods land at your capital as your own, "
        "so they count in the game's own trade and for your buildings; what the realm does not use is sold to your "
        "trading partners. Of the slaves your buildings do not need, half join your realm's slaves and half are sold.")
# 0.8.30: Caravan Master, after 3, 6 and 10 turns at trade nodes; 1.0.1: after 6, 15 and 30
LOCALISATION["message_event_text_text_sotr_caravan_title"] = "Caravan Master"
for _lvl, (_cname, _turns, _pct) in enumerate((("Caravan Master I", 6, 10), ("Caravan Master II", 15, 20),
                                               ("Caravan Master III", 30, 30)), 1):
    LOCALISATION[f"message_event_text_text_sotr_caravan_{_lvl}"] = _cname
    LOCALISATION[f"message_event_text_text_sotr_caravan_{_lvl}_secondary"] = (
        f"One of your merchants has spent {_turns} turns at trade nodes and is now {_cname}: at a node he brings "
        f"{_pct}% more of its goods each turn. The turns need not run together or be at one node, and he keeps "
        "the title wherever he goes. His title shows above his card when he is selected, and in the Market panel's merchant list.")


def _ivory(t: _Tables):
    """0.7.2: ivory, a good no region makes; it comes only from the frontier."""
    t.append("resources", [[IVORY, "tusks", "settlement_castle", 80, PIPS + "resource_ivory.png", 600, True]], label="ivory")
    t.append("resources_to_campaign_junctions", [["main_attila", IVORY]], (0, 1), "ivory")
    t.append("commodities", [[IVORY, 20.0, 1.0]], label="ivory")
    LOCALISATION[f"resources_onscreen_text_{IVORY}"] = "Ivory"
    LOCALISATION[f"resources_description_{IVORY}"] = "Tusks from beyond the Sahara and the Nile."
    LOCALISATION[f"resources_long_description_{IVORY}"] = (
        "Ivory is not found in any region on the map. Merchants buy it from the caravans of the Sudan and the "
        "Nubian road, at the southern edge of the map.")


# --- v0.3: chain variants ----------------------------------------------------
# Each production chain gets two more branches off its first tier, beside the
# current (balanced) one: a Local branch that sells at home (more wealth, fewer
# goods) and an Export branch built for foreign buyers (more goods, less local
# wealth). The copies keep the original's requirements and technologies.
VARIANT_RESOURCE_CHAINS = (
    "att_bch_resources_dyes", "att_bch_resources_furs", "att_bch_resources_gems", "att_bch_resources_iron",
    "att_bch_resources_lead", "att_bch_resources_marble", "att_bch_resources_olives", "att_bch_resources_orchards",
    "att_bch_resources_salt", "att_bch_resources_silk", "att_bch_resources_wood", "mk_bch_resources_sugar",
)
VARIANT_INDUSTRY_CHAINS = tuple(f"mk_bch_{k}kingdoms_industry_{size}" for k in KINGDOMS if k not in ("nom",)
                                for size in ("major", "minor"))
# Balance: a building's output = its wealth + its goods at their trade value.
# Local halves the goods and raises wealth so the total matches the original.
# Export halves the wealth and raises goods so the total is EXPORT_PREMIUM above
# it: goods only pay while exported, and trade routes can be cut at either end.
EXPORT_PREMIUM = 1.15
VARIANTS = {
    # variant: (fixed side, its factor, name prefix, short description)
    "local": ("goods", 0.5, "Local", "Sells mostly at home: steady wealth here, fewer goods for trade."),
    "export": ("wealth", 0.5, "Export", "Built for foreign buyers: more goods for trade, less wealth here."),
}


# Names of their own for each chain's three branches (tiers II, III, IV): Local
# for everyday goods sold at home, the original (middle) branch, and Export for
# fine goods. A middle entry renames MK1212's own branch; None keeps its names.
_CARPETS = {"local": ("Mat Weaver", "Rug Workshop", "Rug Market"), "middle": None,
            "export": ("Fine Knotter", "Silk Carpet Workshop", "Court Carpet Atelier")}
_IRONWORKS = {"local": ("Nail Mill", "Wire Drawing Mill", "Ironmongery"), "middle": None,
              "export": ("Hammer Mill", "Plate Mill", "Armour Workshops")}
BRANCH_NAMES = {
    "att_bch_resources_lead": {  # Glass
        "local": ("Bottle Blower", "Cup and Bottle Works", "Tableware Guild"),
        "middle": ("Glazier", "Window Glass Works", "Glaziers' Guild"),
        "export": ("Glass Engraver", "Crystal Glass Workshop", "Master Glassmakers' Guild")},
    "att_bch_resources_orchards": {  # Wine
        "local": ("Vinegar Maker", "Common Wine Cellar", "Taverners' Guild"), "middle": None,
        "export": ("Wine Estate", "Fine Wine Cellars", "Wine Merchants' Guild")},
    "att_bch_resources_wood": {  # Timber
        "local": ("Firewood Cutter", "Charcoal Burner", "Woodmongers' Guild"),
        "middle": ("Timber Yard", "Builders' Yard", "Builders' Timber Guild"),
        "export": ("Wood Carver", "Joinery Workshop", "Master Carvers' Guild")},
    "att_bch_resources_iron": {
        "local": ("Nailsmith", "Toolsmith", "Ironmongers' Guild"), "middle": None,
        "export": ("Bladesmith", "Armourer", "Armourers' Guild")},
    "att_bch_resources_dyes": {  # Copper
        "local": ("Shallow Copper Pit", "Coppersmith", "Cauldron Makers' Guild"), "middle": None,
        "export": ("Brass Founder", "Bell Foundry", "Brassworkers' Guild")},
    "att_bch_resources_marble": {  # Stone
        "local": ("Rubble Pit", "Lime Kiln", "Builders' Guild"), "middle": None,
        "export": ("Marble Quarry", "Stone Carver", "Sculptors' Workshop")},
    "att_bch_resources_gems": {  # Wax
        "local": ("Honey Gatherer", "Mead Brewer", "Meadery"), "middle": None,
        "export": ("Wax Bleacher", "Church Candle Workshop", "Wax Merchants' Guild")},
    "att_bch_resources_furs": {
        "local": ("Hide Trapper", "Tanner", "Leatherworkers' Guild"), "middle": None,
        "export": ("Sable Trapper", "Furrier", "Furriers' Guild")},
    "att_bch_resources_olives": {
        "local": ("Olive Grove", "Lamp Oil Press", "Soap Boilers"), "middle": None,
        "export": ("Old Olive Grove", "Cold Press", "Oil Merchants' Guild")},
    "att_bch_resources_salt": {
        "local": ("Salt Pans", "Brine Boilery", "Salters' Guild"), "middle": None,
        "export": ("Deep Salt Galleries", "White Salt Refinery", "Salt Road Merchants")},
    "att_bch_resources_silk": {
        "local": ("Thread Spinner", "Plain Silk Weaver", "Drapers' Guild"), "middle": None,
        "export": ("Silk Dyer", "Brocade Workshop", "Samite Weavers' Guild")},
    "mk_bch_resources_sugar": {
        "local": ("Cane Patch", "Syrup Boilery", "Confectioners"), "middle": None,
        "export": ("Sugar Estate", "Sugar Press", "Loaf Sugar Refinery")},
    **{f"mk_bch_{k}kingdoms_industry_{size}": _CARPETS for k in ("afr", "ara", "cru", "eas", "moo")
       for size in ("major", "minor")},
    **{f"mk_bch_{k}kingdoms_industry_{size}": _IRONWORKS for k in ("wes", "cen", "ibe", "ita")
       for size in ("major", "minor")},
    **{f"mk_bch_ortkingdoms_industry_{size}": {  # Mosaics
        "local": ("Potter", "Tile Works", "Ceramics Guild"), "middle": None,
        "export": ("Enameller", "Cloisonné Workshop", "Enamellers' Guild")} for size in ("major", "minor")},
    **{f"mk_bch_slakingdoms_industry_{size}": {  # Carpentry
        "local": ("Cooper", "Wheelwright", "Coopers' Guild"), "middle": None,
        "export": ("Woodpainter", "Iconostasis Workshop", "Master Woodworkers' Guild")} for size in ("major", "minor")},
}


def _is_wealth(effect):
    return effect.startswith("att_effect_economy_gdp") and "_mod_" not in effect


def _chain_variants(t: _Tables):
    levels = t.get("building_levels")
    production = {r[0]: r[2] for r in t.get("effect_bonus_value_resource_junction") if r[1] == "production"}
    price = {r[0]: r[1] for r in t.get("commodities")}
    by_level = {}
    for r in t.get("building_effects_junction"):
        by_level.setdefault(r[0], []).append(r)
    names = read_loc(t.read("text/db/building_culture_variants.loc"))
    prefix = "building_culture_variants_name_"
    made = 0
    for chain in VARIANT_RESOURCE_CHAINS + VARIANT_INDUSTRY_CHAINS:
        tiers = {}
        for r in levels:
            if r[1] == chain and not r[0].startswith("sotr_"):
                tiers.setdefault(r[2], []).append(r[0])
        if sorted(tiers) != [0, 1, 2, 3] or any(len(v) != 1 for v in tiers.values()):
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: {chain} is no longer a single four-tier chain")
        sources = [tiers[n][0] for n in (1, 2, 3)]
        for variant, (fixed, factor, label, text) in VARIANTS.items():
            mapping = {old: "sotr_bld_" + old.split("_bld_", 1)[1] + "_" + variant for old in sources}
            scale = {}   # new level -> (wealth factor, goods factor)
            for old, new in mapping.items():
                rows = by_level.get(old, [])
                wealth = sum(r[3] for r in rows if _is_wealth(r[1]))
                goods = sum(r[3] * price.get(production[r[1]], 0) for r in rows if r[1] in production)
                if wealth <= 0 or goods <= 0:
                    raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: {old} no longer has both wealth and goods")
                total = wealth + goods
                if fixed == "goods":
                    scale[new] = ((total - factor * goods) / wealth, factor)
                else:
                    scale[new] = (factor, (EXPORT_PREMIUM * total - factor * wealth) / goods)

            def effects(row, scale=scale):
                w, g = scale[row[0]]
                if row[1] in production:
                    amount = row[3] * g
                    if g > 1:   # Export: whole tens (90, 100, 110), as players read them
                        amount = max(10.0, round(amount / 10) * 10)
                    row[3], row[4] = float(round(amount)), float(round(amount * row[4] / row[3])) if row[3] else 0.0
                elif _is_wealth(row[1]):
                    row[3], row[4] = round(row[3] * w, 1), round(row[4] * w, 1)
                return row

            variants = _copy_levels(t, mapping, effects=effects, label=f"{variant} variants")
            for row in variants:
                row[10] = row[11] = row[0]
            own = BRANCH_NAMES.get(chain, {}).get(variant)
            if chain not in BRANCH_NAMES:
                raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: no branch names for {chain}")
            for tier, (old, new) in enumerate(mapping.items()):
                LOCALISATION[f"building_short_description_texts_short_description_{new}"] = text
                for key, value in names.items():
                    if key.startswith(prefix + old):
                        suffix = key[len(prefix + old):]
                        if suffix == "" or suffix.startswith(("att_", "mk_")):
                            LOCALISATION[prefix + new + suffix] = own[tier] if own else f"{label} {value}"
        middle = BRANCH_NAMES[chain].get("middle")
        if middle:
            overrides = LOC_OVERRIDES["text/db/building_culture_variants.loc"]
            for tier, old in enumerate(sources):
                for key in names:
                    if key.startswith(prefix + old):
                        suffix = key[len(prefix + old):]
                        if suffix == "" or suffix.startswith(("att_", "mk_")):
                            overrides[key] = middle[tier]
            made += len(mapping)
    t.note("building_levels", f"[chain-variants] {made} levels: Local and Export branches on "
           f"{len(VARIANT_RESOURCE_CHAINS) + len(VARIANT_INDUSTRY_CHAINS)} chains")


# --- v0.3.2: great works -------------------------------------------------------
# A great work is an optional tier V on top of a finished tier IV. Each needs a
# good that nothing below it needs. Each faction may build each kind once (a
# campaign script hides the option once it holds the one it built; it may build
# again if that one is lost). Captured great works keep working for their new
# owner, so great works can be collected by conquest.
GW_COST, GW_TURNS, GW_UPKEEP = 3, 10, 2
WINE, SILK, SPICES, SUGAR, COPPER, WAX = ("res_rom_wine", "res_rom_textiles", "res_att_spices", "res_mk_sugar",
                                          "res_att_dye", "res_att_gems")   # MK1212: dye = Copper, gems = Beeswax
_CIVIC = lambda branch, cultures: [f"mk_bld_{k}kingdoms_civic_{size}_{branch}_{4 if k == 'ita' else 3}"
                                   for k in cultures for size in ("major", "minor")]
GREAT_WORKS = {
    # kind: (good, {base level: great-work name}, short description)
    "temple": (GLASS, {
        **{b: "Great Cathedral" for b in ("att_bld_religion_catholic_major_church_4",)},
        **{b: "Great Church" for b in ("att_bld_religion_orthodox_major_church_4", "mk_bld_religion_eastern_major_church_3",
                                       "att_bld_eos_religion_east_church_major_4",
                                       "att_bld_eos_religion_east_church_major_faction_4",
                                       "mk_bld_religion_bogomilism_major_church_4", "mk_bld_religion_cathar_major_church_4")},
        **{f"mk_bld_religion_{faith}_{size}_4": "Great Mosque" for faith in ("sunni", "shia", "ibadi")
           for size in ("major", "minor")},
        **{f"mk_bld_religion_jewish_{size}_synagogue_4": "Grand Synagogue" for size in ("major", "minor")},
        **{b: "Great Fire Temple of Zoroaster" for b in (
            "mk_bld_religion_zoro_temple_major_4", "mk_bld_religion_zoro_temple_minor_4",
            "att_bld_religion_zoroastrian_major_fire_4", "att_bld_religion_zoroastrian_major_fire_4_faction")},
    }, "A great work of faith: its glass and its lamps are known across the realm."),
    "university": (WAX, {b: ("Great Madrasah" if "madrasa" in b else "Great University") for b in SCHOOLS},
                   "Scholars come from every land; their candles burn through the night."),
    "arsenal": (IRON, {b: "Royal Arsenal" for b in (
        "att_bld_all_resources_port_military_4", "att_bld_barbarian_port_military_4",
        "att_bld_eastern_sassanid_port_military_4", "att_bld_roman_east_port_military_4",
        "att_bld_roman_west_port_military_4")}, "The realm's shipyard, with iron for anchors, nails and fittings."),
    "mint": (COPPER, {"mk_bld_all_resources_silver_4": "Royal Exchequer"},
             "The crown's own mint and treasury, striking copper coin for every market."),
    "bazaar": (SPICES, {**{b: "Fondaco" for b in _CIVIC("market", ("wes", "cen", "ibe", "ita", "cru"))},
                        **{b: "Grand Bazaar" for b in _CIVIC("market", ("afr", "ort", "sla", "nom"))},
                        **{b: "Grand Bazaar" for b in _CIVIC("bazaar", ("ara", "eas", "moo"))}},
               "Merchants from across the known world trade spices under one roof."),
    "palace": (SILK, {b: "Royal Palace" for b in _CIVIC("palace", ("afr", "eas", "ort", "sla", "ita"))
                      + _CIVIC("estate", ("ara", "cen", "cru", "ibe", "wes", "moo"))
                      + _CIVIC("arm_estate", ("ort",)) + _CIVIC("sic_estate", ("ita",))},
               "The seat of the crown, hung with silk."),
    "hospital": (SUGAR, {**{f"mk_bld_{k}kingdoms_water_{size}_4": "Great Bimaristan" for k in ("afr", "ara", "eas", "moo")
                            for size in ("major", "minor")},
                         **{f"mk_bld_{k}kingdoms_water_{size}_4": "Great Hospital" for k in ("cen", "ibe", "ita", "wes")
                            for size in ("major", "minor")}},
                 "Physicians and apothecaries serve the sick and the wounded."),
    "theatre": (WINE, {b: "Royal Theatre" for b in _CIVIC("theater", ("wes",)) + _CIVIC("opera", ("ita",))},
                "Players perform before the court and the city."),
}
PORT_TIMBER = [f"att_bld_{c}_port_{kind}_{n}" for c in ("all_resources", "barbarian", "eastern_sassanid", "roman_east",
                                                         "roman_west") for kind in ("military", "trade") for n in (3, 4)
               if not (kind == "military" and n == 4)]


def _gw_key(kind, base):
    return f"sotr_gw_{kind}_" + base.split("_bld_", 1)[1]


GREAT_WORK_LEVELS = {_gw_key(kind, base): kind for kind, (_, bases, _) in GREAT_WORKS.items() for base in bases}


def _bump(rows, key, effect, scope, delta):
    for r in rows:
        if r[1] == effect and r[2] == scope:
            r[3], r[4], r[5] = r[3] + delta, r[4] + delta, (r[5] + delta if r[5] else r[5])
            return
    rows.append([key, effect, scope, float(delta), float(delta), 0.0])


def _scale(rows, prefix, factor):
    for r in rows:
        if r[1].startswith(prefix) and r[2] == "building_to_building_own":
            r[3], r[4] = round(r[3] * factor, 1), round(r[4] * factor, 1)


GW_CLONES = set()   # effects that need a faction-wide twin (a building can hold each effect only once)


def _fw(effect):
    return effect + "_sotr_fw"


def _local(rows, key, effect, scope, delta):
    """Add to the building's own row for this effect, whatever its scope, or add one."""
    for r in rows:
        if r[1] == effect:
            r[3], r[4] = r[3] + delta, r[4] + delta
            return
    rows.append([key, effect, scope, float(delta), float(delta), 0.0])


def _wide(rows, key, effect, scope, delta):
    """A faction-wide effect: the same effect twice on one building is not allowed,
    so a twin effect key is used when the building already has this one."""
    if any(r[1] == effect for r in rows):
        GW_CLONES.add(effect)
        effect = _fw(effect)
    rows.append([key, effect, scope, float(delta), float(delta), 0.0])


def _gw_effects(kind, key, rows):
    po, corruption, naval = "att_effect_public_order_base", "att_effect_building_corruption", \
        "att_effect_force_navy_campaign_recruitment_cost_naval"
    if kind == "temple":
        _local(rows, key, po, "province_to_province_own", 2)
        for r in list(rows):
            if r[1].startswith("att_effect_religion_conversion_") and r[2] == "region_to_region_own":
                r[3], r[4] = r[3] + 2, r[4] + 2
                _wide(rows, key, r[1], "region_to_region_own_factionwide", 1)
    elif kind == "university":
        _scale(rows, "att_effect_economy_gdp_culture", 1.5)
        _local(rows, key, "att_effect_technology_research_points", "faction_to_faction_own", 8)
    elif kind == "arsenal":
        _local(rows, key, naval, "province_to_province_own", -15)
        _wide(rows, key, naval, "province_to_province_own_factionwide", -5)
        _local(rows, key, "att_effect_force_navy_campaign_recruitment_points", "building_to_sea_region_own", 1)
    elif kind == "mint":
        _local(rows, key, "att_effect_economy_gdp_mod_commerce_all", "province_to_region_own", 10)
        _wide(rows, key, "att_effect_economy_gdp_mod_commerce_all", "province_to_region_own_factionwide", 3)
        _local(rows, key, corruption, "province_to_province_own_factionwide", -3)
    elif kind == "bazaar":
        _scale(rows, "att_effect_economy_gdp_trade", 1.5)
        _local(rows, key, "att_effect_economy_trade_tariff_mod", "faction_to_faction_own", 5)
    elif kind == "palace":
        _local(rows, key, po, "province_to_province_own", 4)
        _wide(rows, key, corruption, "province_to_province_own_factionwide", -5)
        _wide(rows, key, po, "province_to_province_own_factionwide", 1)
    elif kind == "hospital":
        _local(rows, key, "att_effect_sanitation_buildings", "region_to_region_own", 4)
        _local(rows, key, "att_effect_force_all_campaign_replenishment_rate", "faction_to_region_own", 2)
    elif kind == "theatre":
        _local(rows, key, po, "province_to_province_own", 4)
        _scale(rows, "att_effect_economy_gdp_culture", 1.5)
        _wide(rows, key, po, "province_to_province_own_factionwide", 1)
    for r in rows:   # 0.6.5: a great work feeds more people than the tier IV it replaces
        if r[1] == "att_effect_food_consumption":
            r[3], r[4] = r[3] + 20, r[4] + 10
    seen = set()
    for r in rows:
        if r[1] in seen:
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: {key} would hold {r[1]} twice")
        seen.add(r[1])
    return rows


EFFECT_TWIN_TABLES = {   # table: column holding the effect key
    "effects": 0, "effect_bonus_value_basic_junction": 0, "effect_bonus_value_religion_junction": 0,
    "effect_bonus_value_ids_unit_sets": 1,
}


def _clone_effects(t: _Tables):
    texts = read_loc(t.read("text/db/effects.loc"))
    for effect in sorted(GW_CLONES):
        twin = _fw(effect)
        found = False
        for table, col in EFFECT_TWIN_TABLES.items():
            rows = [list(r) for r in t.get(table) if r[col] == effect]
            for r in rows:
                r[col] = twin
            if rows:
                found = True
                t.append(table, rows, tuple(range(len(SCHEMAS[table]))), "faction-wide twins")
        if not found:
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: no definition found for {effect}")
        description = texts.get(f"effects_description_{effect}")
        if description:
            LOCALISATION[f"effects_description_{twin}"] = description


def _great_works(t: _Tables):
    levels = {r[0]: r for r in t.get("building_levels")}
    ups, downs = t.get("building_upgrades_junction"), t.get("building_downgrade_junctions")
    names = read_loc(t.read("text/db/building_culture_variants.loc"))
    prefix = "building_culture_variants_name_"
    fx_by = {}
    for r in t.get("building_effects_junction"):
        fx_by.setdefault(r[0], []).append(r)
    made = 0
    for kind, (good, bases, text) in GREAT_WORKS.items():
        for base, name in bases.items():
            if base not in levels:
                raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: {base} no longer exists in MK1212")
            if any(a == base for a, _ in ups):
                raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: {base} is no longer the top of its chain")
            key = _gw_key(kind, base)
            fx_rows = [[key, *r[1:]] for r in fx_by.get(base, [])]
            variants = _copy_levels(t, {base: key}, effects=lambda row: None, label=f"{kind} great works")
            # _copy_levels links copies like siblings; a great work is the next tier instead.
            ups[:] = [u for u in ups if key not in u] + [[base, key]]
            downs[:] = [d for d in downs if key not in d] + [[key, base]]
            row = next(r for r in t.get("building_levels") if r[0] == key)
            row[2] = levels[base][2] + 1
            row[3] = max(GW_TURNS, levels[base][3] + 4)
            row[4] = levels[base][4] * GW_COST
            row[5] = levels[base][5] * GW_UPKEEP
            row[LEVEL_RESOURCE] = good
            t.append("building_effects_junction", _gw_effects(kind, key, fx_rows), (0, 1, 2), f"{kind} great works")
            for v in variants:
                v[10] = v[11] = key
            LOCALISATION[f"building_short_description_texts_short_description_{key}"] = text
            found = False
            for loc_key in names:
                if loc_key.startswith(prefix + base):
                    suffix = loc_key[len(prefix + base):]
                    if suffix == "" or suffix.startswith(("att_", "mk_")):
                        LOCALISATION[prefix + key + suffix] = name
                        found = True
            if not found:
                LOCALISATION[prefix + key] = name
            made += 1
    _clone_effects(t)
    t.note("building_levels", f"[great-works] {made} great-work levels of {len(GREAT_WORKS)} kinds")
    by_key = {r[0]: r for r in t.get("building_levels")}
    for key in PORT_TIMBER:
        row = by_key.get(key)
        if row is None:
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: building level {key} no longer exists in MK1212")
        if row[LEVEL_RESOURCE] not in (None, TIMBER):
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: {key} already requires {row[LEVEL_RESOURCE]}")
        row[LEVEL_RESOURCE] = TIMBER
    t.note("building_levels", f"[timber-ports] tier III and IV trade and military ports need timber ({len(PORT_TIMBER)} levels)")



# --- 0.8.13: pieces at the sizes they are drawn ----------------------------------
# The game draws one of our images at the size its layout declares; Resize does
# nothing to it (0.8.12's menus, rankings and rules all came out at the size the
# layout gave them). So each stretched piece is a layout of its own at every size
# it is drawn, set up as the game's own layouts set that image up: the image's
# own size, tiled or stretched, and the margins that keep its corners and ends
# whole (read from the game's layouts, 18 December 2026).
PIECES = {  # piece: (image, the image's own size, tiled, margins (top, left, bottom, right), colour)
    "frame": ("tooltip_frame.png", (64, 64), 1, (27, 27, 27, 27), None),
    "dframe": ("tooltip_double_frame.png", (662, 390), 1, (69, 33, 23, 33), None),
    "plate": ("tooltip_frame_title.png", (219, 50), 1, (0, 52, 0, 52), None),
    "tab": ("tab_small_selected.png", (219, 39), 1, (0, 50, 0, 50), None),
    "tab2": ("tab_small_active.png", (219, 39), 1, (0, 50, 0, 50), None),
    "hbar": ("panel_h_bar_unmerged_2.png", (282, 19), 1, (0, 0, 0, 0), None),
    "ptile": ("panel_tile_parchment_basic_tile.png", (260, 260), 1, (0, 0, 0, 0), None),
    "radar": ("radar_frame.png", (193, 202), 0, (17, 17, 17, 17), None),
    "rule": ("panel_tile_parchment_hbar.png", (98, 19), 1, (0, 20, 0, 20), None),
    "sframe": ("settlement_frame.png", (88, 87), 1, (15, 15, 15, 15), None),
    "sel": ("unit_card_frame_selected.png", (128, 128), 1, (14, 14, 14, 14), None),
    # 0.8.14
    "parch": ("panel_tile_parchment_basic_no_line.png", (629, 531), 1, (0, 150, 0, 150), None),
    "parchc": ("panel_tile_parchment_basic_no_line_corner.png", (159, 531), 1, (0, 0, 0, 0), None),
    "plate2": ("tooltip_frame_title.png", (219, 50), 1, (16, 60, 16, 68), None),
    "bframe": ("building_type_frame.png", (108, 76), 1, (18, 18, 18, 18), (236, 220, 190, 255)),
    "dmg": ("damaged_building .png", (66, 66), 0, (0, 0, 0, 0), (196, 184, 172, 170)),   # see-through, as the game's damaged cards
    "redbar": ("red_bar.png", (5, 24), 0, (0, 0, 0, 0), (255, 0, 0, 255)),
    "hbarf": ("fe_frame_glow.png", (65, 64), 1, (3, 3, 3, 3), None),
    # 1.0.1: the finance screen's tax slider, for customs and the decrees' pages
    "sldframe": ("fe_frame_dark.png", (65, 64), 1, (3, 3, 3, 3), None),
    "sldtrack": ("red_yellow_bar.png", (98, 8), 0, (0, 0, 0, 0), None),
    "sldknob": ("slider_switch_normal.png", (22, 22), 0, (0, 0, 0, 0), None),
}
SHAPE_PIECES = {  # our own plain colours (a small image of our own, stretched): piece: rgba
    "veil": (24, 18, 14, 165), "veil2": (24, 18, 14, 110), "carddark": (38, 31, 25, 255),
    "emptybig": (232, 222, 196, 110), "band": (135, 111, 69, 60), "axis": (73, 31, 24, 220), "grid": (73, 31, 24, 70),
    "clear": (0, 0, 0, 0),   # 1.0.1: an unseen click target
}
GRAPH_COLOURS = ((214, 52, 40, 255), (40, 96, 200, 255), (232, 176, 32, 255), (40, 150, 70, 255),
                 (140, 60, 170, 255), (30, 160, 170, 255), (210, 110, 30, 255), (90, 90, 90, 255),
                 # 0.8.24: four more, so the market's goods have eleven colours (grey is demand's)
                 (120, 70, 40, 255), (200, 60, 140, 255), (110, 150, 30, 255), (20, 60, 120, 255))
for _k, _rgba in enumerate(GRAPH_COLOURS):
    SHAPE_PIECES[f"seg{_k + 1}"] = _rgba
GRAPH_RUNS = (512, 256, 128, 64, 32, 16, 8, 4, 2, 1)
MENU_SIZES = [(24 + c * 124, 52 + r * 132 + 12) for c in range(1, 7) for r in range(1, 4)]
BOX_HEIGHTS = (380, 420, 460, 500, 540, 580, 620, 660, 700, 740, 780, 820)
TAX_TAB_WIDTHS = tuple(range(80, 181, 10))
SLIDER_WIDTHS = tuple(range(280, 561, 20))   # 1.0.1: the customs slider, by the panel's width
DEC_PAGES_MAX = 4                            # 1.0.1: the decrees' pages, at most
SIZES = {
    "frame": [(864, 296)] + MENU_SIZES,
    "ptile": [(w - 16, h - 52) for w, h in MENU_SIZES] + [(288, h - 12) for h in BOX_HEIGHTS] + [(300, 560), (852, 560), (914, 630)],
    "hbar": [(w - 16, 19) for w, h in MENU_SIZES] + [(1174, 19)],
    "tab": [(340, 39), (136, 34), (160, 34)] + [(w, 34) for w in TAX_TAB_WIDTHS],
    "tab2": [(136, 34)],
    "radar": [(300, h) for h in BOX_HEIGHTS],
    "rule": [(264, 19), (240, 19), (600, 19), (300, 19), (360, 19), (874, 19)],
    "sframe": [(200, 318), (94, 62)],
    "sel": [(38, 38), (124, 92)],
    "parch": [(848, 190)],
    "parchc": [(161, 190)],
    "plate2": [(360, 50)],
    "bframe": [(236, 156)],
    "dmg": [(92, 60), (220, 140)],
    "redbar": [(7, 30)],
    "hbarf": [(7, 30)],
    "dframe": [(1240, 840), (980, 820)],   # 1.0.0: the decrees
    "plate": [(420, 50)],
    "veil": [(92, 60), (30, 30), (186, 297)],
    "veil2": [(92, 60), (220, 140)],
    "carddark": [(92, 60), (186, 297)],
    "emptybig": [(220, 140)],
    "band": [(252, 21), (400, 21), (874, 42), (874, 62)],
    "sldframe": [(w + 12, 20) for w in SLIDER_WIDTHS] + [(12, 614)],
    "sldtrack": [(w, 8) for w in SLIDER_WIDTHS],
    "sldknob": [(24, 24)],
    "clear": [(w // 4, 28) for w in SLIDER_WIDTHS] + [(22, 614 // n) for n in range(1, DEC_PAGES_MAX + 1)],
    "axis": [(520, 2), (2, 260)],
    "grid": [(520, 1)],
}
for _k in range(1, len(GRAPH_COLOURS) + 1):
    SIZES[f"seg{_k}"] = [(n, 3) for n in GRAPH_RUNS] + [(3, n) for n in GRAPH_RUNS]


def _z_keys():
    keys = []
    for piece, sizes in SIZES.items():
        for w, h in dict.fromkeys(sizes):
            keys.append(f"{piece}_{w}x{h}")
    return keys


_Z_LUA = ("\n-- 0.8.13: the pieces made at launch, at the sizes they are drawn\nSOTR_Z = {"
          + ",".join(f'["{k}"]=true' for k in _z_keys()) + "}\n")


PROSPERITY_LUA = r'''-- ===========================================================================
-- State of the Realm 0.8.15: trade and prosperity (agreed 18 December 2026)
-- ===========================================================================
-- The rule over everything: the script never moves money itself. Every gain
-- or loss is an effect the game applies (a wealth bonus, public order,
-- growth, the game's own trade income), so the game's forecast, Trade &
-- Finance and the province panel agree with what happens.
--
-- Prosperity: each province keeps a stored number (saved) that places it in
-- one of six levels. Buildings, estates and the merchants' share of trade add
-- to it each turn; the land tax takes a share of it; sacking takes 80%.
-- Demand: every province's peasants, burghers and nobles want their goods
-- from the first turn, more in richer provinces, less when prices are high.
-- Trade: each realm sells its surplus and buys its shortfall from its trading
-- partners. Customs are taxed at both borders at each realm's own rate; the
-- crown's customs ride on the game's own trade income line, and the merchants'
-- share becomes prosperity at both ends.

function sotr_addv(t, k, n) t[k] = (t[k] or 0) + n end

SOTR_PROSP = SOTR_PROSP or {}            -- region -> stored prosperity (saved)
SOTR_PROSP_ON = {}                       -- region -> level bundle applied this session
SOTR_PROSP_LAST = SOTR_PROSP_LAST or {}  -- region -> last turn's gains and losses (not saved)
SOTR_RATE = SOTR_RATE or {}              -- good -> demand per 1,000 people of its class (saved; set at launch)
SOTR_MONEY_SCALE = SOTR_MONEY_SCALE or nil   -- florins per unit of goods value (saved; set at launch)
SOTR_CUSTOMS = SOTR_CUSTOMS or {}        -- faction -> customs setting 1..5 (saved; 1..4 before 1.0.1)
SOTR_CUSTOMS_NORMAL = 3                  -- 1.0.1: Normal is the third of five
SOTR_FULFILLED = SOTR_FULFILLED or {}    -- faction -> set of goods (and staples) Fulfilled last round (saved)
SOTR_TMOD = SOTR_TMOD or {}              -- faction -> the trade income modifier we apply, in percent (saved)
SOTR_TBASE = SOTR_TBASE or {}            -- faction -> the game's own trade income before modifiers (saved)
SOTR_TPRED = {}                          -- faction -> the trade income we expect the game to pay next
SOTR_TMOD_FRESH = {}                     -- faction -> its modifier bundles are known this session
SOTR_TLINE_OFF = SOTR_TLINE_OFF or nil   -- true if the game's trade line did not follow the modifier (saved)
SOTR_TLINE_MISSES = 0
SOTR_TPARTNERS = {}                      -- faction -> trading partners when its trade income was last checked
SOTR_EST_WON = SOTR_EST_WON or {}        -- region -> estates' wealth share applied (saved)
SOTR_CHECKS = {}                         -- the launch checks, for the log and the Market panel

-- ---------------------------------------------------------------------------
-- Levels and small helpers
-- ---------------------------------------------------------------------------
function sotr_prosp_level(v)
  local idx = 1
  for i, l in ipairs(SOTR_PROSP_LEVELS) do if (v or 0) >= l.from then idx = i end end
  return idx
end

function sotr_prosp_of(rname)
  local v = SOTR_PROSP[rname]
  if v == nil then
    v = (SOTR_PROSP_START or {})[rname] or SOTR_PROSP_POOR
    SOTR_PROSP[rname] = v
  end
  return v
end

function sotr_round5(v) return math.floor(v / 5 + 0.5) * 5 end
function sotr_ceil5(v) return math.ceil(v / 5 - 1e-9) * 5 end

-- 1.0.1: 1 Minimal, 2 Low, 3 Normal, 4 High, 5 Very high (0.8.15 to 1.0.0
-- had four, Low to Very high; their saves move up one on loading). 0.8.14
-- saves had five trade tax settings, Minimal to Very high, as now.
function sotr_trade_level(n)
  local v = SOTR_CUSTOMS[n]
  if v == nil and SOTR_TRADE_TAX and SOTR_TRADE_TAX[n] then
    v = ({1, 2, 3, 4, 5})[SOTR_TRADE_TAX[n]] or SOTR_CUSTOMS_NORMAL
    SOTR_CUSTOMS[n] = v
  end
  return v or SOTR_CUSTOMS_NORMAL
end

function sotr_customs_rate(n) return SOTR_CUSTOMS_RATE[sotr_trade_level(n)] or 0.2 end

function sotr_price(good) return SOTR_PRICE[good] or SOTR_GOODS_BASE[good] or 0 end

-- A province's people by the three classes that buy goods: peasants (with
-- slaves), burghers (with tribesmen and foreigners), nobles.
function sotr_people_of(rname)
  local p = POPULATION_REGIONS_POPULATIONS and POPULATION_REGIONS_POPULATIONS[rname]
  if type(p) ~= "table" then return nil end
  local function n(i) return math.max(0, tonumber(p[i]) or 0) end
  local slaves = math.max(0, (SOTR_SLAVES or {})[rname] or 0)
  return {n(3) + slaves, n(2) + n(4) + n(5), n(1)}
end

-- How much of a good a province's people want, for one point of the rate:
-- class sizes, the class one step down reaching up when prosperous, the
-- prosperity multiplier, and the price factor (staples ignore price; Rich and
-- Opulent provinces feel half of it).
function sotr_price_factor(good, lvl)
  if SOTR_PEOPLE_GOODS[good] == 1 then return 1 end
  local base = SOTR_GOODS_BASE[good] or 1
  local pf = math.max(0.25, math.min(2, base / math.max(0.01, sotr_price(good))))
  if lvl >= SOTR_PROSP_HALF then pf = (1 + pf) / 2 end
  return pf
end

function sotr_people_weights(rname, muslim)
  local people = sotr_people_of(rname)
  if not people then return nil end
  local lvl = sotr_prosp_level(sotr_prosp_of(rname))
  local L = SOTR_PROSP_LEVELS[lvl]
  local w = {}
  for good, cls in pairs(SOTR_PEOPLE_GOODS) do
    if not (muslim and SOTR_GOODS_BASKET[good] and SOTR_GOODS_BASKET[good].halal == 0) then
      local k = 0
      for c = 1, 3 do
        local share = 0
        if cls == c then share = 1
        elseif cls == c + 1 and SOTR_CROSS_FROM[c] and lvl >= SOTR_CROSS_FROM[c] then share = SOTR_CROSS end
        if share > 0 then k = k + people[c] * share end
      end
      if k > 0 then w[good] = k / 1000 * L.mult * sotr_price_factor(good, lvl) end
    end
  end
  return w, people
end

-- ---------------------------------------------------------------------------
-- One realm's goods: what its buildings and estates make and use, and its
-- people's weights per good (the rates turn them into need).
-- ---------------------------------------------------------------------------
function sotr_goods_faction(f)
  local d = {prod = {}, use = {}, people = {}, need = {}, imp = {}, exp = {}, bal = {}, rprod = {}, rneed = {}, rw = {},
             cut = {}, regions = {}, flows_in = {}, flows_out = {}, node_imp = {}, merch_r = {}, pop = 0, nopop = 0,
             tariff_bld = 0}
  d.staples = d.people   -- 0.8.14's name for the people's need, read by the Prices tab
  local okr, religion = pcall(function() return f:state_religion() end)
  d.muslim = okr and SOTR_GOODS_MUSLIM[religion] ~= nil
  local regions = f:region_list()
  for i = 0, regions:num_items() - 1 do
    local region = regions:item_at(i)
    local rname = region:name()
    table.insert(d.regions, rname)
    local rp, ru = {}, {}
    d.rprod[rname], d.rneed[rname] = rp, ru
    local why = SOTR_SUPPLY_CUTS and SOTR_SUPPLY_CUTS[rname]
    local function made(good, n)
      if why then
        d.cut[rname] = d.cut[rname] or {why = why, goods = {}}
        sotr_addv(d.cut[rname].goods, good, n)
      else
        sotr_addv(d.prod, good, n); sotr_addv(rp, good, n)
      end
    end
    local ok, buildings = pcall(function() return region:garrison_residence():buildings() end)
    if ok and buildings then
      for j = 0, buildings:num_items() - 1 do
        local key = buildings:item_at(j):name()
        for good, n in pairs(SOTR_GOODS_PROD[key] or {}) do made(good, n) end
        for good, n in pairs(SOTR_GOODS_USE[key] or {}) do sotr_addv(d.use, good, n); sotr_addv(ru, good, n) end
        d.tariff_bld = d.tariff_bld + ((SOTR_TARIFF_BLD or {})[key] or 0)
      end
    end
    local oke, eg = pcall(function() return sotr_est_goods and sotr_est_goods(rname) end)
    if oke and eg then for good, n in pairs(eg) do made(good, n) end end
    for bundle in string.gmatch((SOTR_EST_ON or {})[rname] or "", "[^,]+") do
      d.tariff_bld = d.tariff_bld + ((SOTR_TARIFF_ESTB or {})[bundle] or 0)
    end
    local w, people = sotr_people_weights(rname, d.muslim)
    if w then
      d.rw[rname] = w
      d.pop = d.pop + people[1] + people[2] + people[3]
    else
      d.rw[rname] = {}
      d.nopop = d.nopop + 1
    end
  end
  return d
end

-- The realm's bonus on its customs from ports, markets, technologies and its
-- faction trait, in percent: the same trade-income effects the game's own
-- trade uses, read from the game's tables.
function sotr_tariff_bonus(f, n, d)
  local b = (d and d.tariff_bld or 0) + ((SOTR_TARIFF_FACTION or {})[n] or 0)
  for tech, v in pairs(SOTR_TARIFF_TECH or {}) do
    local ok, has = pcall(function() return f:has_technology(tech) end)
    if ok and has == true then b = b + v end
  end
  return b
end

-- ---------------------------------------------------------------------------
-- The rates, set once at launch from the campaign's own start: world
-- production of each good against the world's people who want it. Staples
-- come out about level, everyday goods a little short, luxuries two to three
-- times short. A good nobody makes yet takes the middle rate of its class.
-- ---------------------------------------------------------------------------
function sotr_rates_calibrate(factions, names)
  local missing = false
  for good, _ in pairs(SOTR_PEOPLE_GOODS) do if not SOTR_RATE[good] then missing = true end end
  if not missing then return end
  local made, weight = {}, {}
  for _, n in ipairs(names) do
    local d = factions[n]
    for good, q in pairs(d.prod) do sotr_addv(made, good, q) end
    for _, w in pairs(d.rw) do for good, k in pairs(w) do sotr_addv(weight, good, k) end end
  end
  local by_class, lines = {{}, {}, {}}, {}
  for good, cls in pairs(SOTR_PEOPLE_GOODS) do
    if not SOTR_RATE[good] and (made[good] or 0) > 0 and (weight[good] or 0) > 0 then
      SOTR_RATE[good] = SOTR_FILL_TARGET[cls] * made[good] / weight[good]
      table.insert(lines, string.format("%s %.4g", (string.gsub(good, "^res_%a+_", "")), SOTR_RATE[good]))
    end
    if SOTR_RATE[good] then table.insert(by_class[cls], SOTR_RATE[good]) end
  end
  local fallback = {}
  for good, cls in pairs(SOTR_PEOPLE_GOODS) do
    if not SOTR_RATE[good] then
      local list = by_class[cls]
      table.sort(list)
      local mid = list[math.max(1, math.floor((#list + 1) / 2))]
      if mid then
        SOTR_RATE[good] = mid
        table.insert(fallback, (string.gsub(good, "^res_%a+_", "")))
      end
    end
  end
  table.sort(lines); table.sort(fallback)
  sotr_goods_log("demand rates set at launch (per 1,000 people): " .. table.concat(lines, ", ")
    .. (#fallback > 0 and ("; nobody makes " .. table.concat(fallback, ", ") .. " yet: the middle rate of its class") or ""))
end

-- 1.0.1: demand catches up with supply. The rates were set at launch from the
-- start's production, so a good the world came to make far more of (salt,
-- furs, honey) stayed wanted as little as in 1212 and sold at the floor
-- price. Each round's own pass, where the world makes more of a people's good
-- than its people want, the good's rate rises a quarter of the way towards
-- the rate at which they would want all of it (at most +25% a round); it
-- never falls. Staples are left alone: the people's need of bread, cloth
-- and firewood does not grow with the harvest.
SOTR_RATE_FOLLOW, SOTR_RATE_FOLLOW_MAX = 0.25, 1.25
function sotr_rates_follow(factions, names)
  local made, weight = {}, {}
  for _, n in ipairs(names) do
    local d = factions[n]
    for good, q in pairs(d.prod) do sotr_addv(made, good, q) end
    for _, w in pairs(d.rw) do for good, k in pairs(w) do sotr_addv(weight, good, k) end end
  end
  local staple = {}
  for _, spec in pairs(SOTR_STAPLES or {}) do for _, g in ipairs(spec.goods or {}) do staple[g] = true end end
  local moved = {}
  for good, _ in pairs(SOTR_PEOPLE_GOODS) do
    local now = SOTR_RATE[good]
    if now and now > 0 and not staple[good] and (made[good] or 0) > 0 and (weight[good] or 0) > 0 then
      local want = made[good] / weight[good]
      if want > now * 1.02 then
        local f = math.min(SOTR_RATE_FOLLOW_MAX, (want / now) ^ SOTR_RATE_FOLLOW)
        SOTR_RATE[good] = now * f
        table.insert(moved, string.format("%s %+d%%", (string.gsub(good, "^res_%a+_", "")), math.floor((f - 1) * 100 + 0.5)))
      end
    end
  end
  table.sort(moved)
  if #moved > 0 then sotr_goods_log("demand follows supply: " .. table.concat(moved, ", ")) end
  return #moved
end

-- 1.0.4: a luxury's demand follows supply only so far. No nobles' good is
-- wanted at more than one and a half times the typical (median) nobles' good:
-- furs, made in thousands in the north, had come to be wanted at four or five
-- times any other luxury, more than the south could ever buy. A plentiful
-- luxury grows cheap instead. A save past the cap is brought down at once.
SOTR_RATE_LUX_CAP = 1.5
function sotr_rates_cap()
  local lux = {}
  for good, cls in pairs(SOTR_PEOPLE_GOODS) do
    if cls == 3 and (SOTR_RATE[good] or 0) > 0 then table.insert(lux, SOTR_RATE[good]) end
  end
  if #lux < 3 then return 0 end
  table.sort(lux)
  local cap = SOTR_RATE_LUX_CAP * lux[math.floor((#lux + 1) / 2)]
  local capped = {}
  for good, cls in pairs(SOTR_PEOPLE_GOODS) do
    if cls == 3 and (SOTR_RATE[good] or 0) > cap * 1.0001 then
      table.insert(capped, string.format("%s %.3g to %.3g", (string.gsub(good, "^res_%a+_", "")), SOTR_RATE[good], cap))
      SOTR_RATE[good] = cap
    end
  end
  table.sort(capped)
  if #capped > 0 then sotr_goods_log("luxuries' demand capped at 1.5 times the typical luxury: " .. table.concat(capped, ", ")) end
  return #capped
end

-- ---------------------------------------------------------------------------
-- Frontier trade nodes (0.7.4): a merchant at a node brings its good to the
-- capital, as the realm's own production, up to what the realm and its
-- partners lack.
-- ---------------------------------------------------------------------------
-- 0.8.16: a merchant at a node brings in the node's whole yield each turn
-- (shared with any other merchant there), whatever the realm needs: it lands
-- at the capital as the realm's own goods, and what the realm does not use is
-- sold to its trading partners like any other surplus. Slaves join the
-- realm's slaves (10 a unit). 0.8.15 bought only what the realm and its
-- partners lacked, so 30 gold or 30 slaves could come in as 9 or none.
function sotr_node_trade(factions, visits, partners)
  local per = {}
  for _, v in ipairs(visits) do per[v.node.key] = (per[v.node.key] or 0) + 1 end
  for _, v in ipairs(visits) do
    local d = factions[v.faction]
    if d then
      d.node_cap = d.node_cap or {}
      local cap_region = nil
      pcall(function() cap_region = d.obj:home_region():name() end)
      -- 0.8.30: a Caravan Master brings 10%, 20% or 30% more of his share
      local lvl = sotr_caravan_level(v.info and v.info.cqi)
      local more = 1 + SOTR_CARAVAN_BONUS * lvl
      local own = {}
      for good, amount in pairs(v.node.goods) do
        if SOTR_GOODS_BASE[good] then
          local cap = amount / per[v.node.key] * more
          local take = cap   -- shared without rounding, so two merchants take the node's yield exactly
          own[good] = take
          d.node_cap[good] = (d.node_cap[good] or 0) + cap
          if take > 0 then
            sotr_addv(d.node_imp, good, take)
            sotr_addv(d.prod, good, take)
            if cap_region and d.rprod[cap_region] then sotr_addv(d.rprod[cap_region], good, take) end
          end
        end
      end
      if v.info then v.info.yield = own end
    end
  end
end

-- ---------------------------------------------------------------------------
-- Trade: each realm's surplus is offered to its partners; each realm's
-- shortfall is filled from them, a trade mission's partner first, then
-- shared out by what each partner has on offer (lower customs a little
-- preferred). A realm never imports and exports the same good.
-- ---------------------------------------------------------------------------
function sotr_trade_allocate(factions, names, partners, missions)
  local spare, want = {}, {}
  local SL = "res_att_slaves"
  for _, n in ipairs(names) do
    local d = factions[n]
    spare[n], want[n] = {}, {}
    for good, _ in pairs(SOTR_GOODS_BASE) do
      local b = (d.prod[good] or 0) - (d.need[good] or 0)
      d.bal[good] = b
      if b > 0.01 then spare[n][good] = b elseif b < -0.01 then want[n][good] = -b end
    end
    -- 0.8.30: of the slaves a trade node brings that the realm's buildings do
    -- not need, half join the realm's slaves and half are sold
    d.slaves_kept, d.slaves_node_out = 0, 0
    local from_node = math.min(spare[n][SL] or 0, (d.node_imp or {})[SL] or 0)
    if from_node > 0 then
      d.slaves_kept = from_node / 2
      spare[n][SL] = spare[n][SL] - d.slaves_kept
    end
  end
  local merged = {}
  local function flow(s, b, good, q)
    if q <= 1e-6 then return end
    spare[s][good] = spare[s][good] - q
    if want[b][good] then want[b][good] = math.max(0, want[b][good] - q) end
    sotr_addv(factions[s].exp, good, q)
    sotr_addv(factions[b].imp, good, q)
    local k = s .. "|" .. b .. "|" .. good
    if merged[k] then merged[k][3] = merged[k][3] + q
    else
      merged[k] = {b, good, q}
      table.insert(factions[s].flows_out, merged[k])
      table.insert(factions[b].flows_in, {s, good, 0, k})
    end
  end
  -- 0.8.30: a realm sells its whole surplus, as the game's own trade does.
  -- Trade missions in its capital have first call, up to what their realms
  -- lack (shared evenly among them); the rest goes in equal shares to every
  -- trading partner that does not make a surplus of the good itself. 0.8.28
  -- sold only what partners lacked, so a realm making 50 gold and needing 2
  -- sold 6.5 while the game's screen showed all 50 exported.
  local function takers_of(sname, good)
    local out, seen = {}, {}
    for _, b in ipairs(partners[sname] or {}) do
      local db = factions[b]
      -- 1.0.4: not a good the buyer's faith forbids (wine to a Muslim realm)
      local forbidden = db and db.muslim and SOTR_GOODS_BASKET[good] and SOTR_GOODS_BASKET[good].halal == 0
      if b ~= sname and db and not seen[b] and not forbidden and (db.bal[good] or 0) <= 0.01 then
        seen[b] = true
        table.insert(out, b)
      end
    end
    table.sort(out)
    return out
  end
  local mission_buyers = {}
  for _, n in ipairs(names) do
    for _, p in ipairs((missions or {})[n] or {}) do
      if spare[p] then
        mission_buyers[p] = mission_buyers[p] or {}
        table.insert(mission_buyers[p], n)
      end
    end
  end
  for _, sname in ipairs(names) do
    local holders = mission_buyers[sname]
    if holders then
      for good, sp in pairs(spare[sname]) do
        if sp > 0.01 then
          local open = {}
          for _, b in ipairs(takers_of(sname, good)) do open[b] = true end
          local list, seen = {}, {}
          for _, b in ipairs(holders) do
            local w = want[b] and want[b][good] or 0
            if open[b] and not seen[b] and w > 0.01 then seen[b] = true; table.insert(list, {b, w}) end
          end
          table.sort(list, function(x, y) if x[2] ~= y[2] then return x[2] < y[2] end return x[1] < y[1] end)
          local left, k = sp, #list
          for i, t in ipairs(list) do
            local q = math.min(t[2], left / (k - i + 1))
            left = left - q
            flow(sname, t[1], good, q)
          end
        end
      end
    end
  end
  for _, sname in ipairs(names) do
    for good, sp in pairs(spare[sname]) do
      if sp > 1e-6 then
        local takers = takers_of(sname, good)
        if #takers > 0 then
          local each = sp / #takers
          for _, b in ipairs(takers) do flow(sname, b, good, each) end
        end
      end
    end
  end
  -- the buyer's side of each merged flow, its amount final
  for _, n in ipairs(names) do
    for _, fl in ipairs(factions[n].flows_in) do fl[3] = merged[fl[4]][3] end
  end
  -- 0.8.30: the node's slaves among those sold (the realm's own sold first)
  for _, n in ipairs(names) do
    local d = factions[n]
    local ni = (d.node_imp or {})[SL] or 0
    if ni > 0 then
      local own = math.max(0, (d.prod[SL] or 0) - ni - (d.need[SL] or 0))
      d.slaves_node_out = math.max(0, math.min(ni, (d.exp[SL] or 0) - own))
    end
  end
end

-- The money of every flow: each realm's customs at its own border, the
-- merchants' share (what is left) split half to each realm's provinces: the
-- exporter's to the provinces that made the good, the importer's to the
-- provinces whose need it filled.
function sotr_trade_money(factions, names)
  local scale = SOTR_MONEY_SCALE or 0
  for _, n in ipairs(names) do
    local d = factions[n]
    d.vexp, d.vimp, d.merch_exp, d.merch_imp, d.merch_r = 0, 0, 0, 0, {}
  end
  for _, s in ipairs(names) do
    local ds = factions[s]
    local rs = sotr_customs_rate(s)
    for _, fl in ipairs(ds.flows_out) do
      local b, good, q = fl[1], fl[2], fl[3]
      local db = factions[b]
      if db then
        local rb = sotr_customs_rate(b)
        local v = q * sotr_price(good) * scale
        fl.v, fl.share = v, math.max(0, 1 - rs - rb)
        ds.vexp = ds.vexp + v
        db.vimp = db.vimp + v
        local half = v * math.max(0, 1 - rs - rb) / 2
        ds.merch_exp = ds.merch_exp + half
        db.merch_imp = db.merch_imp + half
        local made = ds.prod[good] or 0
        if made > 0 then
          for r, rp in pairs(ds.rprod) do
            if (rp[good] or 0) > 0 then sotr_addv(ds.merch_r, r, half * rp[good] / made) end
          end
        end
        local need = ((db.need_raw or db.need)[good]) or 0   -- 0.8.30: the provinces' own need, not the whole units
        if need > 1e-9 then
          for r, rn in pairs(db.rneed) do
            if (rn[good] or 0) > 0 then sotr_addv(db.merch_r, r, half * rn[good] / need) end
          end
        elseif #(db.regions or {}) > 0 then
          -- 0.8.30: a good bought though not needed (each partner takes an
          -- equal share): over the buyer's provinces evenly
          for _, r in ipairs(db.regions) do sotr_addv(db.merch_r, r, half / #db.regions) end
        end
      end
    end
  end
  for _, n in ipairs(names) do
    local d = factions[n]
    d.rate_used = sotr_customs_rate(n)
    d.customs = d.rate_used * (d.vexp + d.vimp)
  end
end

-- Each good's state for a realm: Fulfilled (all its need met; any surplus
-- exported), Partial, or No access. Once Fulfilled it stays so until supply
-- falls below 95% of the need. Staples are also judged together for their
-- penalties (grain and rice as one).
function sotr_goods_states(n, d)
  local was = SOTR_FULFILLED[n] or {}
  local now = {}
  d.state, d.staple = {}, {}
  local function judge(need, have, key, made)
    if need <= 0.01 then
      -- 0.8.30: partners now send their surplus whether or not it is needed;
      -- a good the realm does not need is Fulfilled only if made at home
      if (made or have) > 0.01 then now[key] = true; return "fulfilled" end
      return nil
    end
    local ratio = have / need
    if ratio >= 0.999 or (was[key] and ratio >= SOTR_KEEP_FULFILLED) then now[key] = true; return "fulfilled" end
    if have > 0.01 then return "partial" end
    return "none"
  end
  for good, _ in pairs(SOTR_GOODS_BASE) do
    d.state[good] = judge(d.need[good] or 0, (d.prod[good] or 0) + (d.imp[good] or 0), good, d.prod[good] or 0)
  end
  for key, spec in pairs(SOTR_STAPLES) do
    local need, have, made = 0, 0, 0
    for _, good in ipairs(spec.goods) do
      need = need + (d.need[good] or 0)
      have = have + (d.prod[good] or 0) + (d.imp[good] or 0)
      made = made + (d.prod[good] or 0)
    end
    d.staple[key] = judge(need, have, "staple:" .. key, made)
  end
  SOTR_FULFILLED[n] = now
end

-- Florins: the conversion from goods at market prices to the game's money,
-- set once (saved) so that the world's customs at Normal start near the
-- game's own world trade income.
function sotr_money_calibrate(factions, names)
  if SOTR_MONEY_SCALE then return end
  local engine, value = 0, 0
  local okl, me = pcall(function() return cm:get_local_faction() end)
  for _, n in ipairs(names) do
    local d = factions[n]
    local okt, v = pcall(function() return d.obj:trade_value() end)
    v = okt and tonumber(v) or 0
    local m = SOTR_TMOD[n]
    if m == nil and okl and n == me and SOTR_TRADE_LAST then m = SOTR_TRADE_LAST.mod end
    if m and m ~= 0 then
      local x = 1 + ((d.tariff or 0) + m) / 100
      if x > 0.1 then v = v / x * (1 + (d.tariff or 0) / 100) else v = 0 end
    end
    engine = engine + v
    for _, fl in ipairs(d.flows_out) do value = value + fl[3] * sotr_price(fl[2]) end
  end
  SOTR_MONEY_TRIES = (SOTR_MONEY_TRIES or 0) + 1
  if engine > 0 and value > 0 then
    SOTR_MONEY_SCALE = math.max(0.5, math.min(200, engine / (value * 2 * SOTR_CUSTOMS_RATE[SOTR_CUSTOMS_NORMAL])))
    sotr_goods_log(string.format("florins set at launch: the game's world trade income %d against world trade of %d at market prices; one unit of value is %.2f florins",
      math.floor(engine), math.floor(value), SOTR_MONEY_SCALE))
  elseif SOTR_MONEY_TRIES >= 3 then
    SOTR_MONEY_SCALE = SOTR_MONEY_FALLBACK
    sotr_goods_log(string.format("florins: no trade to measure after %d rounds (game's trade %d, market %d); %.1f florins a unit",
      SOTR_MONEY_TRIES, math.floor(engine), math.floor(value), SOTR_MONEY_SCALE))
  else
    sotr_goods_log(string.format("florins: not set yet (game's world trade income %d, world trade at market prices %d); the game's own trade income stands this round",
      math.floor(engine), math.floor(value)))
  end
end

-- ---------------------------------------------------------------------------
-- The world pass, once a round (and on load, prices held).
-- ---------------------------------------------------------------------------
function sotr_goods_world(hold_prices)
  local world = cm:model():world()
  local list = world:faction_list()
  local okc, cuts = pcall(sotr_supply_cuts, list)
  SOTR_SUPPLY_CUTS = okc and cuts or {}
  local ncut = 0
  for _ in pairs(SOTR_SUPPLY_CUTS) do ncut = ncut + 1 end
  if ncut > 0 then sotr_goods_log(string.format("supply lines: %d regions cut off this round", ncut)) end
  local factions, names, supply, demand = {}, {}, {}, {}
  local pop_regions, nopop_regions = 0, 0
  -- 1.0.10: on load the figures only; the goods kept Fulfilled stay as the round left them
  local fulfilled_round = nil
  if hold_prices then
    fulfilled_round = {}
    for k, v in pairs(SOTR_FULFILLED) do fulfilled_round[k] = v end
  end
  for i = 0, list:num_items() - 1 do
    local f = list:item_at(i)
    local ok, alive = pcall(function() return f:region_list():num_items() > 0 end)
    if ok and alive then
      local okd, d = pcall(sotr_goods_faction, f)
      if okd and d then
        d.obj = f
        factions[f:name()] = d
        table.insert(names, f:name())
        pop_regions = pop_regions + #d.regions - d.nopop
        nopop_regions = nopop_regions + d.nopop
      else
        sotr_goods_log("goods of " .. tostring(f:name()) .. " failed: " .. tostring(d))
      end
    end
  end
  table.sort(names)
  if not SOTR_CHECKS.people then
    SOTR_CHECKS.people = string.format("people by class read for %d regions%s", pop_regions,
      nopop_regions > 0 and string.format(", not for %d (no demand there)", nopop_regions) or "")
    sotr_goods_log("check 3: " .. SOTR_CHECKS.people)
  end
  for _, n in ipairs(names) do
    local d = factions[n]
    local okb, b = pcall(sotr_tariff_bonus, d.obj, n, d)
    d.tariff = okb and b or 0
  end
  local okr, rerr = pcall(sotr_rates_calibrate, factions, names)
  if not okr then sotr_goods_log("demand rates failed: " .. tostring(rerr)) end
  if not hold_prices then   -- 1.0.1: in the round's own pass
    local okf, ferr = pcall(sotr_rates_follow, factions, names)
    if not okf then sotr_goods_log("demand following supply failed: " .. tostring(ferr)) end
  end
  local okc, cerr = pcall(sotr_rates_cap)   -- 1.0.4
  if not okc then sotr_goods_log("luxuries' cap failed: " .. tostring(cerr)) end
  -- the people's need, then buildings' and people's together
  for _, n in ipairs(names) do
    local d = factions[n]
    -- 1.0.0: Sumptuary Laws: the realm needs a quarter less of the nobles' goods
    local sump = sotr_dec_has and sotr_dec_has(n, "sumptuary")
    for r, w in pairs(d.rw) do
      for good, k in pairs(w) do
        local q = k * (SOTR_RATE[good] or 0)
        if sump and SOTR_PEOPLE_GOODS and SOTR_PEOPLE_GOODS[good] == 3 then q = q * 0.75 end
        if q > 0 then sotr_addv(d.people, good, q); sotr_addv(d.rneed[r], good, q) end
      end
    end
    for good, q in pairs(d.use) do sotr_addv(d.need, good, q) end
    for good, q in pairs(d.people) do sotr_addv(d.need, good, q) end
  end
  -- partners: the game's own trade agreements, and caravan contracts
  local partners = {}
  for _, n in ipairs(names) do partners[n] = {} end
  for i = 1, #names do
    for k = i + 1, #names do
      local a, b = factions[names[i]].obj, factions[names[k]].obj
      local ok, yes = pcall(function() return a:is_trading_with(b) end)
      if ok and yes then
        table.insert(partners[names[i]], names[k]); table.insert(partners[names[k]], names[i])
      end
    end
  end
  -- 0.8.30: merchants' turns at trade nodes count in the round's own pass
  SOTR_CARAVAN_COUNTING = not hold_prices
  pcall(function() SOTR_CARAVAN_TURN = cm:model():turn_number() end)
  local okm, missions, visits = pcall(sotr_merchants_scan, factions, partners, names)
  SOTR_CARAVAN_COUNTING = false
  if not okm then sotr_goods_log("merchants failed: " .. tostring(missions)); missions, visits = {}, {} end
  local okn, node_err = pcall(sotr_node_trade, factions, visits or {}, partners)
  if not okn then sotr_goods_log("frontier trade failed: " .. tostring(node_err)) end
  for _, n in ipairs(names) do
    for good, q in pairs(factions[n].prod) do sotr_addv(supply, good, q) end
  end
  -- which goods reach a realm at all: its own, a partner's, a node's
  for _, n in ipairs(names) do
    local d = factions[n]
    d.access = {}
    for good, q in pairs(d.prod) do if q > 0 then d.access[good] = true end end
    for _, p in ipairs(partners[n]) do
      for good, q in pairs(factions[p].prod) do if q > 0 then d.access[good] = true end end
    end
    d.partners = #partners[n]
    d.partner_list = partners[n]
  end
  -- 0.8.16: a staple's goods stand in for each other (grain for rice): what
  -- a realm's people want of one it cannot get at all is wanted of one of the
  -- group it can get. 0.8.15 counted the rice nobody makes against the food
  -- staple while the realm's grain was sold abroad.
  for _, n in ipairs(names) do
    local d = factions[n]
    for _, spec in pairs(SOTR_STAPLES) do
      if #spec.goods > 1 then
        local to = nil
        for _, g in ipairs(spec.goods) do if not to and d.access[g] then to = g end end
        if to then
          for _, g in ipairs(spec.goods) do
            local q = d.people[g] or 0
            if g ~= to and not d.access[g] and q > 0 then
              d.people[g] = 0
              d.need[g] = math.max(0, (d.need[g] or 0) - q)
              sotr_addv(d.people, to, q)
              sotr_addv(d.need, to, q)
              for _, rn in pairs(d.rneed) do
                if (rn[g] or 0) > 0 then sotr_addv(rn, to, rn[g]); rn[g] = 0 end
              end
            end
          end
        end
      end
    end
  end
  -- 0.8.30: a realm's need of a good in whole units, rounded up (the least
  -- of a good is one unit); the world's demand, for prices, stays what the
  -- people and buildings want
  for _, n in ipairs(names) do
    local d = factions[n]
    d.need_raw = {}
    for good, q in pairs(d.need) do
      d.need_raw[good] = q
      d.need[good] = q > 1e-6 and math.ceil(q - 1e-6) or 0
    end
  end
  local oka, aerr = pcall(sotr_trade_allocate, factions, names, partners, missions)
  if not oka then sotr_goods_log("trade failed: " .. tostring(aerr)) end
  if not hold_prices then
    local okk, kerr = pcall(sotr_keep_apply, factions, names)   -- 0.8.31
    if not okk then sotr_goods_log("own use failed: " .. tostring(kerr)) end
  else
    -- 1.0.10: on load the save's own-use bundles stay as the round set them,
    -- and the panels show what they keep
    for _, n in ipairs(names) do
      local d = factions[n]
      d.keep = {}
      for r, _ in pairs(d.rprod or {}) do
        for good, q in pairs(SOTR_KEEP_ON[r] or {}) do d.keep[good] = (d.keep[good] or 0) + q end
      end
    end
  end
  local okc2, cerr = pcall(sotr_money_calibrate, factions, names)
  if not okc2 then sotr_goods_log("florins failed: " .. tostring(cerr)) end
  local okt, terr = pcall(sotr_trade_money, factions, names)
  if not okt then sotr_goods_log("trade money failed: " .. tostring(terr)) end
  for _, n in ipairs(names) do pcall(sotr_goods_states, n, factions[n]) end
  -- prices: world supply against the need of the realms the good can reach
  -- (an isolated realm's wants do not raise them)
  for _, n in ipairs(names) do
    local d = factions[n]
    for good, q in pairs(d.need_raw or d.need) do if d.access[good] then sotr_addv(demand, good, q) end end
  end
  for good, base in pairs(SOTR_GOODS_BASE) do
    local s, dm = supply[good] or 0, demand[good] or 0
    local ratio = 1
    if s > 0 and dm > 0 then ratio = math.max(SOTR_PRICE_FLOOR, math.min(SOTR_PRICE_CEILING, dm / s))
    elseif s > 0 then ratio = SOTR_PRICE_FLOOR
    elseif dm > 0 then ratio = SOTR_PRICE_CEILING end
    local target, current = base * ratio, SOTR_PRICE[good] or base
    local step = current * SOTR_PRICE_STEP
    if hold_prices then
    elseif target > current + step then current = current + step
    elseif target < current - step then current = current - step
    else current = target end
    SOTR_PRICE[good] = current
  end
  -- the handles are dropped once the pass is done (0.8.12: a handle kept
  -- into a later faction's turn can point at nothing)
  for _, fd in pairs(factions) do fd.obj = nil end
  SOTR_GOODS, SOTR_GOODS_SUPPLY, SOTR_GOODS_DEMAND = factions, supply, demand
  if fulfilled_round then SOTR_FULFILLED = fulfilled_round end   -- 1.0.10
  if not hold_prices then pcall(sotr_market_push_history) end
  local links, flows, value = 0, 0, 0
  for _, l in pairs(partners) do links = links + #l end
  for _, n in ipairs(names) do flows = flows + #factions[n].flows_out; value = value + (factions[n].vexp or 0) end
  sotr_goods_log(string.format("world pass%s: %d realms with regions, %d trading links, %d trades worth %d florins",
    hold_prices and " (on load, prices held)" or "", #names, links / 2, flows, math.floor(value)))
end

-- ---------------------------------------------------------------------------
-- Bundles a realm carries for its goods: each Fulfilled good's bonus, the
-- staples' shortage penalties, and its customs' public order.
-- ---------------------------------------------------------------------------
SOTR_GOODS_APPLIED = {}   -- faction -> bundle -> on (this session)
-- 1.0.10: dry: what would be set, for the log, and nothing set (on load: the
-- save carries the round's bundles; the realm's next turn sets them afresh)
function sotr_goods_apply_bundles(fname, d, dry)
  local on = SOTR_GOODS_APPLIED[fname]
  local fresh = on == nil
  if dry then on, fresh = {}, false end
  local failed, first_error = 0, nil
  if fresh and not dry then
    on = {}
    SOTR_GOODS_APPLIED[fname] = on
    -- 0.8.14's bundles a save can carry: great surpluses, shortages, luxuries, coinage
    local old = {}
    for _, keys in pairs(SOTR_GOODS_BUNDLES or {}) do table.insert(old, keys[2]) end
    for _, key in pairs(SOTR_GOODS_DEFICIT or {}) do table.insert(old, key) end
    for _, key in ipairs(SOTR_LUXURY_BUNDLES or {}) do table.insert(old, key) end
    for _, key in pairs(SOTR_COIN_BUNDLES or {}) do table.insert(old, key) end
    for _, key in ipairs(old) do pcall(function() cm:remove_effect_bundle(key, fname) end) end
  end
  local function set(key, want)
    if not key then return end
    if dry then on[key] = want; return end
    if not fresh and (on[key] or false) == want then return end
    if want then
      local ok, err = pcall(function() cm:apply_effect_bundle(key, fname, 0) end)
      if not ok then failed = failed + 1; first_error = first_error or (key .. ": " .. tostring(err)); want = false end
    else
      pcall(function() cm:remove_effect_bundle(key, fname) end)
    end
    on[key] = want
  end
  local bonuses, short = {}, {}
  for good, keys in pairs(SOTR_GOODS_BUNDLES or {}) do
    local yes = d.state and d.state[good] == "fulfilled"
    set(keys[1], yes)
    if on[keys[1]] then table.insert(bonuses, (string.gsub(good, "^res_%a+_", ""))) end
  end
  for key, spec in pairs(SOTR_STAPLES) do
    local st = d.staple and d.staple[key]
    set(spec.partial, st == "partial")
    set(spec.none, st == "none")
    if st == "partial" or st == "none" then table.insert(short, spec.name .. " (" .. (st == "none" and "no access" or "partial") .. ")") end
  end
  local level = sotr_trade_level(fname)
  for i = 1, #SOTR_CUSTOMS_NAMES do set(SOTR_CUSTOMS_BUNDLE[i], i == level) end
  table.sort(bonuses); table.sort(short)
  local text = string.format("bonuses of Fulfilled goods: %s; staples short: %s; customs %s (%+d public order)",
    #bonuses > 0 and table.concat(bonuses, ", ") or "none", #short > 0 and table.concat(short, ", ") or "none",
    SOTR_CUSTOMS_NAMES[level], SOTR_CUSTOMS_ORDER[level] or 0)
  if failed > 0 then text = text .. string.format("; %d failed (%s)", failed, first_error) end
  return text
end

-- ---------------------------------------------------------------------------
-- The crown's customs (0.8.16). The crown's trade money is the game's own
-- trade income, as Trade & Finance and the top bar show it; the customs
-- setting raises or lowers it through the game's own trade-income effect
-- (the one its technologies use), carried in the customs bundle: Low -25%,
-- Normal as the game pays, High +25%, Very high +50%. 0.8.15 tried to make
-- the game pay a computed figure by steering that effect each turn; the
-- script can read only the realm's trade value, not what the game pays, so
-- the steering could not be checked and was dropped (its bundles are taken
-- off once, below).
-- ---------------------------------------------------------------------------
function sotr_tmod_ckey(v) return "sotr_bundle_tmod_c" .. (v < 0 and "n" or "p") .. math.abs(v) end
function sotr_tmod_fkey(v) return "sotr_bundle_tmod_f" .. v end

-- 0.8.15's steering bundles (and 0.8.14's trade tax adjustment) off, once a session
function sotr_tmod_clear(fname)
  if SOTR_TMOD_FRESH[fname] then return end
  SOTR_TMOD_FRESH[fname] = true
  if SOTR_TMOD[fname] == nil and fname ~= cm:get_local_faction() then return end
  for _, v in ipairs(SOTR_TMOD_COARSE or {}) do pcall(function() cm:remove_effect_bundle(sotr_tmod_ckey(v), fname) end) end
  for _, v in ipairs(SOTR_TMOD_FINE or {}) do pcall(function() cm:remove_effect_bundle(sotr_tmod_fkey(v), fname) end) end
  if fname == cm:get_local_faction() and SOTR_TRADE_MOD_MIN then
    for v = SOTR_TRADE_MOD_MIN, SOTR_TRADE_MOD_MAX, 5 do
      if v ~= 0 then
        pcall(function() cm:remove_effect_bundle("sotr_bundle_trade_mod_" .. (v < 0 and "n" or "p") .. math.abs(v), fname) end)
      end
    end
  end
  SOTR_TMOD[fname] = nil
end

-- The prosperity a turn's merchants' share would bring at customs level L
-- (the realm's own rate changed, its partners' left as they are).
function sotr_merch_at(fname, L)
  local all = SOTR_GOODS or {}
  local d = all[fname]
  if not d then return 0 end
  local now = d.rate_used or sotr_customs_rate(fname)
  local r = SOTR_CUSTOMS_RATE[L] or now
  local share = 0
  for _, fl in ipairs(d.flows_out or {}) do
    if fl.v then share = share + fl.v * math.max(0, (fl.share or 0) + now - r) / 2 end
  end
  for n, od in pairs(all) do
    if n ~= fname then
      for _, fl in ipairs(od.flows_out or {}) do
        if fl[1] == fname and fl.v then share = share + fl.v * math.max(0, (fl.share or 0) + now - r) / 2 end
      end
    end
  end
  return share * SOTR_PROSP_PER_FLORIN
end

function sotr_trade_line(fname, d, keep_base)
  if not d then return nil end
  pcall(sotr_tmod_clear, fname)
  local level = sotr_trade_level(fname)
  local line = {level = level, rate = sotr_customs_rate(fname), tariff = (SOTR_CUSTOMS_TARIFF or {})[level] or 0,
                merch = ((d.merch_exp or 0) + (d.merch_imp or 0)) * SOTR_PROSP_PER_FLORIN}
  d.line = line
  return line
end

-- ---------------------------------------------------------------------------
-- The AI's customs, by character and circumstance: merchant realms low,
-- realms at war high, at war and short of money higher still.
-- ---------------------------------------------------------------------------
function sotr_customs_ai(faction, d)
  local n = faction:name()
  local war = false
  local okw, w = pcall(function() return faction:at_war() end)
  if SOTR_AT_WAR_ROUTE == nil then
    SOTR_AT_WAR_ROUTE = okw and type(w) == "boolean"
    sotr_goods_log("customs of the AI: war read " .. (SOTR_AT_WAR_ROUTE and "through at_war" or "nowhere (counted as at peace)"))
  end
  if okw and w == true then war = true end
  local okt, t = pcall(function() return faction:treasury() end)
  t = okt and tonumber(t) or 0
  local merchant = (SOTR_MERCHANT_REALMS or {})[n] or ((d and d.tariff or 0) >= 25)
  local level = merchant and 2 or SOTR_CUSTOMS_NORMAL   -- 1.0.1: Low, or Normal
  if war then level = level + 1 end
  if war and t < SOTR_CUSTOMS_POOR then level = level + 1 end
  level = math.max(1, math.min(#SOTR_CUSTOMS_NAMES, level))
  SOTR_CUSTOMS[n] = level
  return level
end

-- ---------------------------------------------------------------------------
-- Prosperity, at each realm's turn.
-- ---------------------------------------------------------------------------
function sotr_prosp_buildings(region)
  local g = 0
  local ok, b = pcall(function() return region:garrison_residence():buildings() end)
  if ok and b then
    for j = 0, b:num_items() - 1 do g = g + ((SOTR_TOWN_GROWTH or {})[b:item_at(j):name()] or 0) end
  end
  return g
end

-- The level's bundle on the region, again each turn (occupation can strip
-- region bundles).
function sotr_prosp_apply(rname, call)
  call = call or (sotr_region_call_global and sotr_region_call_global())
  if not call then return end
  local lvl = sotr_prosp_level(sotr_prosp_of(rname))
  local want = SOTR_PROSP_LEVELS[lvl].bundle
  local have = SOTR_PROSP_ON[rname]
  if have == nil then
    for _, l in ipairs(SOTR_PROSP_LEVELS) do
      if l.bundle and l.bundle ~= want then pcall(call.remove, call.obj, l.bundle, rname) end
    end
  elseif have ~= want and have ~= "" then
    pcall(call.remove, call.obj, have, rname)
  end
  if want then pcall(call.apply, call.obj, want, rname, 0) end
  SOTR_PROSP_ON[rname] = want or ""
end

-- Once a session: 0.8.14's town wealth bundles come off the regions that
-- carried them.
function sotr_prosp_cleanup_old(call)
  if SOTR_PROSP_CLEANED or not call then return end
  SOTR_PROSP_CLEANED = true
  local n = 0
  for r, v in pairs(SOTR_TOWN_PCT_ON or {}) do
    if v and v ~= 0 then pcall(call.remove, call.obj, "sotr_bundle_town_pct_" .. v, r); n = n + 1 end
  end
  for r, v in pairs(SOTR_TOWN_WEALTH_ON or {}) do
    if v and v ~= 0 then pcall(call.remove, call.obj, "sotr_bundle_town_wealth_" .. v, r); n = n + 1 end
  end
  SOTR_TOWN_PCT_ON, SOTR_TOWN_WEALTH_ON = {}, {}
  if n > 0 then sotr_goods_log(string.format("prosperity: 0.8.14's town wealth bundles taken off %d regions", n)) end
end

function sotr_prosperity_turn(faction, d)
  local fname = faction:name()
  local call = sotr_region_call_global and sotr_region_call_global()
  pcall(sotr_prosp_cleanup_old, call)
  local tax, raw = 3, nil
  pcall(function() tax, raw = sotr_land_tax_level(faction) end)
  local rate = sotr_tax_loss(raw)   -- 1.0.2: by the setting
  local rl = faction:region_list()
  local sum = {before = 0, built = 0, est = 0, trade = 0, loss = 0, raid = 0, after = 0, n = 0, charter = 0}
  for k = 0, rl:num_items() - 1 do
    local region = rl:item_at(k)
    local rname = region:name()
    local before = sotr_prosp_of(rname)
    local built = sotr_prosp_buildings(region)
    local est = 0
    if type(SotR_Estates_Town) == "function" then
      local oke, e = pcall(SotR_Estates_Town, rname)
      if oke and tonumber(e) then est = e end
    end
    if SOTR_SUPPLY_CUTS and SOTR_SUPPLY_CUTS[rname] then built, est = 0, 0 end
    local trade = ((d and d.merch_r) or {})[rname] or 0
    trade = trade * SOTR_PROSP_PER_FLORIN
    -- 1.0.0: Market Charters, half as much again (1.0.1 doubled it); its part kept to show
    local charter = 0
    if sotr_dec_has and sotr_dec_has(fname, "charters") then charter = trade * 0.5; trade = trade + charter end
    -- the land tax takes its share, never below Poor (only sacking and raids go lower)
    local loss = before * rate
    if before - loss < SOTR_PROSP_FLOOR then loss = math.max(0, before - SOTR_PROSP_FLOOR) end
    local after = before - loss + built + est + trade
    local raid = 0
    if SOTR_EST_RAIDED and SOTR_EST_RAIDED[rname] then raid = after * SOTR_PROSP_RAID; after = after - raid end
    after = math.max(0, after)
    SOTR_PROSP[rname] = after
    SOTR_PROSP_LAST[rname] = {before = before, built = built, est = est, trade = trade, loss = loss, raid = raid,
                              after = after, tax = tax, rate = rate, raw = raw, charter = charter}
    sum.charter = sum.charter + charter
    pcall(sotr_prosp_apply, rname, call)
    for k2, v in pairs({before = before, built = built, est = est, trade = trade, loss = loss, raid = raid, after = after}) do
      sum[k2] = sum[k2] + v
    end
    sum.n = sum.n + 1
  end
  sum.tax, sum.rate, sum.raw = tax, rate, raw
  if d then d.prosp = sum end
  return sum
end

-- Occupying, sacking and razing (through MK1212's occupation handlers).
function sotr_prosp_occupied(region_name, how)
  local f = (SOTR_PROSP_RULES or {})[how]
  if not f or not region_name then return end
  local before = sotr_prosp_of(region_name)
  SOTR_PROSP[region_name] = before * f
  pcall(sotr_prosp_apply, region_name)
  sotr_goods_log(string.format("prosperity: %s %s, %d to %d", region_name, how == "sack" and "sacked" or (how == "raze" and "razed" or "occupied"),
    math.floor(before), math.floor(SOTR_PROSP[region_name])))
end

-- A province's prosperity as the panels show it.
function sotr_prosp_tip(rname)
  local v = sotr_prosp_of(rname)
  local lvl = sotr_prosp_level(v)
  local L = SOTR_PROSP_LEVELS[lvl]
  local fx = {}
  if L.wealth ~= 0 then table.insert(fx, string.format("%+d%% wealth", L.wealth)) end
  if L.growth ~= 0 then table.insert(fx, string.format("%+d growth", L.growth)) end
  local lines = {string.format("Prosperity: %s (%d)", L.name, math.floor(v)),
    -- 0.8.16: what it is, against the estates' wealth (a new player took one for the other)
    "The wealth the province has stored up: what it had in 1212, and what its buildings, estates and trade add each turn. Its estates' own wealth is counted apart, each turn, in the province's income."}
  table.insert(lines, (#fx > 0 and table.concat(fx, ", ") or "No effects") .. string.format("; its people want %s as much as a Poor province's.",
    L.mult == 1 and "just" or (tostring(L.mult) .. " times")))
  local last = SOTR_PROSP_LAST[rname]
  if last then
    table.insert(lines, string.format("Last turn: buildings %+d, estates %+d, trade %+d%s, land tax %+d (%d%%)%s.",
      math.floor(last.built + 0.5), math.floor(last.est + 0.5), math.floor(last.trade + 0.5),
      (last.charter or 0) >= 0.5 and string.format(" (Market Charters %+d)", math.floor(last.charter + 0.5)) or "",
      -math.floor(last.loss + 0.5), math.floor(last.rate * 100 + 0.5),
      last.raid > 0 and string.format(", raids %+d", -math.floor(last.raid + 0.5)) or ""))
  end
  local nxt = SOTR_PROSP_LEVELS[lvl + 1]
  if nxt then table.insert(lines, string.format("%s from %d.", nxt.name, nxt.from)) end
  if lvl > 1 then
    table.insert(lines, "The land tax takes 1% of it each turn at Minimal, 3% at Low, 5% at Normal, 7% at High and 10% at Very high, never below Poor. Sacking takes 80%.")
  end
  return table.concat(lines, "\n")
end

-- ---------------------------------------------------------------------------
-- The estates' wealth (0.8.15): added to the region's wealth as a share of
-- it, a game effect the game taxes and shows in the province's Wealth
-- Breakdown and the forecast. No payment by script.
-- ---------------------------------------------------------------------------
function sotr_region_base_wealth(region)
  local w = 0
  local ok, b = pcall(function() return region:garrison_residence():buildings() end)
  if ok and b then
    for j = 0, b:num_items() - 1 do w = w + ((SOTR_BLD_GDP or {})[b:item_at(j):name()] or 0) end
  end
  return w
end

function sotr_est_wealth_step(pct)
  if pct < 0.5 then return 0 end
  local best, err = 0, nil
  for _, v in ipairs(SOTR_ESTW_STEPS) do
    local e = math.abs(pct - v)
    if not err or e < err then best, err = v, e end
  end
  return best
end

function sotr_est_wealth_apply(region, wealth)
  local rname = region:name()
  local call = sotr_region_call_global and sotr_region_call_global()
  local base = sotr_region_base_wealth(region)
  local pct = 0
  if wealth > 0 then pct = sotr_est_wealth_step(100 * wealth / math.max(SOTR_ESTW_MIN_BASE, base)) end
  local had = SOTR_EST_WON[rname] or 0
  if call then
    if had ~= 0 and had ~= pct then pcall(call.remove, call.obj, "sotr_bundle_estwealth_" .. had, rname) end
    if pct ~= 0 then pcall(call.apply, call.obj, "sotr_bundle_estwealth_" .. pct, rname, 0) end
  end
  SOTR_EST_WON[rname] = pct ~= 0 and pct or nil
  return pct, base
end

-- ---------------------------------------------------------------------------
-- The goods turn, at the start of every realm's turn.
-- ---------------------------------------------------------------------------
function SotR_Goods_Turn(faction)
  pcall(SotR_Trace, "goods turn: " .. tostring(faction:name()))
  local okr, round = pcall(function() return cm:model():turn_number() end)
  if okr and round ~= SOTR_GOODS_ROUND then
    SOTR_GOODS_ROUND = round
    local ok, err = pcall(sotr_goods_world)
    if not ok then sotr_goods_log("world pass failed: " .. tostring(err)) end
  end
  local fname = faction:name()
  local d = SOTR_GOODS[fname]
  local okh, human = pcall(function() return faction:is_human() end)
  human = okh and human
  SOTR_EL_ACTIVE = fname   -- 1.0.6: the realm whose turn it is
  pcall(sotr_favour_hook)   -- 1.0.4
  local okw, cwerr = pcall(sotr_cw_turn, fname, human)   -- 1.0.4: the nobles' oaths, every realm
  if not okw then sotr_goods_log("oaths failed for " .. fname .. ": " .. tostring(cwerr)) end
  local oke, elerr = pcall(sotr_el_turn, fname, human)   -- 1.0.5: an election, where the seat is vacant
  if not oke then sotr_goods_log("election failed for " .. fname .. ": " .. tostring(elerr)) end
  local okhs, hserr = pcall(sotr_house_turn, fname, human)   -- 1.0.9: the houses of Venice
  if not okhs then sotr_goods_log("houses failed for " .. fname .. ": " .. tostring(hserr)) end
  local okco, coerr = pcall(sotr_co_turn, faction, fname, human)   -- 1.0.13: free companies
  if not okco then sotr_goods_log("companies failed for " .. fname .. ": " .. tostring(coerr)) end
  if not human and fname ~= "rebels" then pcall(sotr_customs_ai, faction, d) end
  local okp, prosp = pcall(sotr_prosperity_turn, faction, d)
  if not okp then sotr_goods_log("prosperity failed for " .. fname .. ": " .. tostring(prosp)) end
  if not d then
    if human then sotr_goods_log("no goods data for " .. fname .. " this round") end
    return
  end
  local okb, bonus_text = pcall(sotr_goods_apply_bundles, fname, d)
  if not okb then bonus_text = "bundles failed: " .. tostring(bonus_text) end
  local okn, node_err = pcall(sotr_node_apply, fname, d)
  if not okn then sotr_goods_log("node goods failed for " .. fname .. ": " .. tostring(node_err)) end
  local okt, line = pcall(sotr_trade_line, fname, d)
  if not okt then sotr_goods_log("trade line failed for " .. fname .. ": " .. tostring(line)); line = nil end
  local oks, slaves_info = pcall(sotr_slaves_turn, faction, d)
  local okg, growth_total, growth_changed = pcall(sotr_growth_turn, faction)
  if not okg then sotr_goods_log("growth failed for " .. fname .. ": " .. tostring(growth_total)) end
  if not oks then sotr_goods_log("slaves failed for " .. fname .. ": " .. tostring(slaves_info)) end
  if not human then return end
  pcall(sotr_caravan_news, fname)   -- 0.8.30
  pcall(sotr_dec_turn_start, fname)  -- 1.0.0
  pcall(sotr_favour_turn, fname)     -- 1.0.4
  pcall(sotr_block, fname, "goods", {}, true)   -- 0.8.14 and before could hide buildings for deficits
  sotr_goods_log(string.format("round %s %s: %s", tostring(round), fname, tostring(bonus_text)))
  if line then
    local okv, tv = pcall(function() return faction:trade_value() end)
    sotr_goods_log(string.format("trade: customs %s (%d%%, the game's trade income %+d%%); exports %d, imports %d florins; merchants' share %d (exports) and %d (imports), %+d prosperity; the game's trade value %s",
      SOTR_CUSTOMS_NAMES[line.level], math.floor(line.rate * 100 + 0.5), line.tariff, math.floor(d.vexp or 0), math.floor(d.vimp or 0),
      math.floor(d.merch_exp or 0), math.floor(d.merch_imp or 0), math.floor(line.merch + 0.5), okv and tostring(tv) or "-"))
  end
  if okp and prosp then
    sotr_goods_log(string.format("prosperity: %d in %d provinces (land tax rate %s, -%.1f%% a turn); buildings %+d, estates %+d, trade %+d (Market Charters %+d), land tax %+d, raids %+d",
      math.floor(prosp.after), prosp.n, tostring(prosp.raw), prosp.rate * 100, math.floor(prosp.built),
      math.floor(prosp.est), math.floor(prosp.trade), math.floor(prosp.charter or 0), -math.floor(prosp.loss), -math.floor(prosp.raid)))
  end
  if oks and type(slaves_info) == "table" then
    sotr_goods_log(string.format("slaves: %d in the realm; %d slave markets bring %d a turn; trade %+d",
      slaves_info.total, slaves_info.markets, slaves_info.inflow, math.floor(slaves_info.traded)))
  end
  if okg and growth_total and growth_changed and growth_changed > 0 then
    sotr_goods_log(string.format("growth: %d provinces' growth-from-population bundles taken off (the game's own growth stands)", growth_changed))
  end
  local cut_lines = {}
  for r, c in pairs(d.cut or {}) do
    local lost = {}
    for good, n in pairs(c.goods) do table.insert(lost, string.format("%s %d", (string.gsub(good, "^res_%a+_", "")), n)) end
    table.sort(lost)
    table.insert(cut_lines, string.format("%s (%s: %s)", r, c.why, table.concat(lost, ", ")))
  end
  if #cut_lines > 0 then sotr_goods_log("supply lines cut: " .. table.concat(cut_lines, "; ")) end
  pcall(function() cm:add_time_trigger("sotr_hide_bundles", 0.3) end)
  pcall(sotr_goods_ledger2, fname, d, round)
  pcall(sotr_figures_log, "turn start, after State of the Realm's work")   -- 1.0.11
end

-- On loading a save: the goods worked out at once, prices held, for the
-- panels. 1.0.10: no effect is set again: the save carries the round's own
-- (setting them from the world as it was saved, part way through the round,
-- moved the game's forecast until the next turn put them back).
function SotR_Goods_Load()
  local ok, err = pcall(sotr_goods_world, true)
  if not ok then sotr_goods_log("world pass on load failed: " .. tostring(err)); return end
  local okl, me = pcall(function() return cm:get_local_faction() end)
  if not okl or type(me) ~= "string" then sotr_goods_log("on load: no local faction"); return end
  local d = SOTR_GOODS[me]
  if not d then sotr_goods_log("on load: no goods data for " .. me); return end
  pcall(sotr_figures_log, "loaded")   -- 1.0.11
  local okb, bonus_text = pcall(sotr_goods_apply_bundles, me, d, true)
  sotr_goods_log("on load " .. me .. ": the round's bundles kept as saved (now: " .. tostring(okb and bonus_text or ("failed: " .. tostring(bonus_text))) .. ")")
  pcall(function() sotr_growth_turn(cm:model():world():faction_by_key(me)) end)
  local okt, line = pcall(sotr_trade_line, me, d, true)
  if okt and line then
    sotr_goods_log(string.format("on load: customs %s, the game's trade income %+d%%", SOTR_CUSTOMS_NAMES[line.level], line.tariff))
  end
  -- 0.8.14's town wealth bundles off at once (they would show in this turn's
  -- forecast). 1.0.10: the estates' wealth and the provinces' prosperity
  -- levels are not set again: the save has them as the round set them.
  pcall(sotr_prosp_cleanup_old, sotr_region_call_global and sotr_region_call_global())
  local okr, round = pcall(function() return cm:model():turn_number() end)
  pcall(sotr_goods_ledger2, me, d, okr and round or "?")
end

-- The player's ledger, written each turn (sotr_goods_ledger.txt).
function sotr_goods_ledger2(fname, d, round)
  local goods = {}
  for good, _ in pairs(SOTR_GOODS_BASE) do
    if (d.prod[good] or 0) > 0 or (d.need[good] or 0) > 0 or (d.imp[good] or 0) > 0 then table.insert(goods, good) end
  end
  table.sort(goods)
  local lines = {string.format("Round %s, %s: %d trading partners; customs %s; exports %d, imports %d florins; merchants' share %d",
      tostring(round), fname, d.partners or 0, SOTR_CUSTOMS_NAMES[sotr_trade_level(fname)], math.floor(d.vexp or 0),
      math.floor(d.vimp or 0), math.floor((d.merch_exp or 0) + (d.merch_imp or 0))),
    string.format("%-18s %7s %7s %7s %7s %7s %7s %7s %10s %6s %6s", "good", "made", "people", "build", "need", "import", "export", "kept", "state", "price", "base")}
  for _, good in ipairs(goods) do
    table.insert(lines, string.format("%-18s %7.1f %7.1f %7.1f %7.1f %7.1f %7.1f %7.1f %10s %6.1f %6.1f", good, d.prod[good] or 0, d.people[good] or 0,
      d.use[good] or 0, d.need[good] or 0, d.imp[good] or 0, d.exp[good] or 0, (d.keep and d.keep[good]) or 0, tostring(d.state and d.state[good] or "-"), sotr_price(good),
      SOTR_GOODS_BASE[good] or 0))
  end
  table.insert(lines, "")
  table.insert(lines, "World supply and demand (demand of the realms a good can reach)")
  local all = {}
  for good, _ in pairs(SOTR_GOODS_BASE) do table.insert(all, good) end
  table.sort(all)
  for _, good in ipairs(all) do
    table.insert(lines, string.format("%-18s supply %8.1f demand %8.1f price %6.1f (base %4.1f) rate %s", good,
      SOTR_GOODS_SUPPLY[good] or 0, SOTR_GOODS_DEMAND[good] or 0, sotr_price(good), SOTR_GOODS_BASE[good] or 0,
      SOTR_RATE[good] and string.format("%.4g", SOTR_RATE[good]) or "-"))
  end
  if SOTR_GOODS_WRITE then SOTR_GOODS_WRITE("sotr_goods_ledger.txt", table.concat(lines, "\n") .. "\n") end
end

-- ---------------------------------------------------------------------------
-- Saving and loading. 0.8.14's values are read once, to carry a campaign
-- over: its trade tax becomes customs, its towns' wealth starting prosperity.
-- ---------------------------------------------------------------------------
function sotr_pack_numbers(map, digits)
  local out = {}
  for k, v in pairs(map or {}) do
    if type(v) == "number" then out[k] = digits and math.floor(v * 10 ^ digits + 0.5) / 10 ^ digits or math.floor(v + 0.5) end
  end
  return out
end

function sotr_set_list(map)
  local out = {}
  for k, set in pairs(map or {}) do
    local list = {}
    for g, _ in pairs(set) do table.insert(list, g) end
    table.sort(list)
    out[k] = table.concat(list, ",")   -- the pack itself uses ";" and "="
  end
  return out
end

cm:register_saving_game_callback(
  function(context)
    cm:save_value("SOTR_PRICE", SOTR_PACK(SOTR_PRICE), context)
    cm:save_value("SOTR_PRICE_HIST", SOTR_PACK(SOTR_PRICE_HIST), context)
    cm:save_value("SOTR_SUPPLY_HIST", SOTR_PACK(SOTR_SUPPLY_HIST), context)
    cm:save_value("SOTR_DEMAND_HIST", SOTR_PACK(SOTR_DEMAND_HIST), context)
    cm:save_value("SOTR_WORLD_HIST", SOTR_PACK(SOTR_WORLD_HIST), context)
    local slaves = {}
    for k, v in pairs(SOTR_SLAVES) do if v >= 1 then slaves[k] = math.floor(v + 0.5) end end
    cm:save_value("SOTR_SLAVES", SOTR_PACK(slaves), context)
    local gon = {}
    for k, v in pairs(SOTR_GROWTH_ON) do if v ~= 0 then gon[k] = v end end
    cm:save_value("SOTR_GROWTH_ON", SOTR_PACK(gon), context)
    if SOTR_GROWTH_SCALE then cm:save_value("SOTR_GROWTH_SCALE", tostring(SOTR_GROWTH_SCALE), context) end
    cm:save_value("SOTR_SLAVES_SEEDED", SOTR_PACK(SOTR_SLAVES_SEEDED), context)
    -- 0.8.15
    cm:save_value("SOTR_PROSP", SOTR_PACK(sotr_pack_numbers(SOTR_PROSP, 1)), context)
    cm:save_value("SOTR_RATE", SOTR_PACK(sotr_pack_numbers(SOTR_RATE, 6)), context)
    if SOTR_MONEY_SCALE then cm:save_value("SOTR_MONEY_SCALE", tostring(SOTR_MONEY_SCALE), context) end
    cm:save_value("SOTR_MONEY_BASIS", "0.8.31", context)
    -- 0.8.31: the realms' own use taken out of the game's trade, by province
    local ko = {}
    for r, goods in pairs(SOTR_KEEP_ON or {}) do
      local g = {}
      for good, q in pairs(goods) do table.insert(g, good .. ":" .. q) end
      table.sort(g)
      if #g > 0 then table.insert(ko, r .. "=" .. table.concat(g, ",")) end
    end
    table.sort(ko)
    cm:save_value("SOTR_KEEP_ON", table.concat(ko, ";"), context)
    -- 0.8.30: merchants' turns at trade nodes (those not seen for 20 rounds dropped)
    local cv, turn = {}, nil
    pcall(function() turn = cm:model():turn_number() end)
    for cqi, rec in pairs(SOTR_CARAVAN or {}) do
      if not turn or (rec.s or rec.t or 0) >= turn - 20 then
        table.insert(cv, string.format("%d=%d:%d:%d", cqi, rec.n or 0, rec.t or -1, rec.s or rec.t or -1))
      end
    end
    cm:save_value("SOTR_CARAVAN", table.concat(cv, ";"), context)
    cm:save_value("SOTR_CUSTOMS", SOTR_PACK(SOTR_CUSTOMS), context)
    cm:save_value("SOTR_CUSTOMS_V", 5, context)   -- 1.0.1: five settings
    -- 1.0.3: the round whose world pass has run, so a loaded save does not run
    -- it again (it moved prices, the charts' histories and demand twice)
    cm:save_value("SOTR_GOODS_ROUND", SOTR_GOODS_ROUND or -1, context)
    cm:save_value("SOTR_FULFILLED", SOTR_PACK(sotr_set_list(SOTR_FULFILLED)), context)
    cm:save_value("SOTR_TMOD", SOTR_PACK(SOTR_TMOD), context)
    cm:save_value("SOTR_TBASE", SOTR_PACK(sotr_pack_numbers(SOTR_TBASE)), context)
    cm:save_value("SOTR_EST_WON", SOTR_PACK(SOTR_EST_WON), context)
    if SOTR_TLINE_OFF then cm:save_value("SOTR_TLINE_OFF", "1", context) end
    cm:save_value("SOTR_ECONOMY", "0.8.15", context)
  end
)

cm:register_loading_game_callback(
  function(context)
    SOTR_UNPACK(cm:load_value("SOTR_PRICE", "", context), SOTR_PRICE, true)
    SOTR_UNPACK(cm:load_value("SOTR_PRICE_HIST", "", context), SOTR_PRICE_HIST, false)
    SOTR_UNPACK(cm:load_value("SOTR_SUPPLY_HIST", "", context), SOTR_SUPPLY_HIST, false)
    SOTR_UNPACK(cm:load_value("SOTR_DEMAND_HIST", "", context), SOTR_DEMAND_HIST, false)
    SOTR_UNPACK(cm:load_value("SOTR_WORLD_HIST", "", context), SOTR_WORLD_HIST, false)
    SOTR_UNPACK(cm:load_value("SOTR_SLAVES", "", context), SOTR_SLAVES, true)
    SOTR_UNPACK(cm:load_value("SOTR_GROWTH_ON", "", context), SOTR_GROWTH_ON, true)
    local gs = tonumber(cm:load_value("SOTR_GROWTH_SCALE", "", context))
    if gs then SOTR_GROWTH_SCALE = gs end
    SOTR_UNPACK(cm:load_value("SOTR_SLAVES_SEEDED", "", context), SOTR_SLAVES_SEEDED, true)
    local economy = cm:load_value("SOTR_ECONOMY", "", context)
    SOTR_UNPACK(cm:load_value("SOTR_PROSP", "", context), SOTR_PROSP, true)
    SOTR_UNPACK(cm:load_value("SOTR_RATE", "", context), SOTR_RATE, true)
    local ms = tonumber(cm:load_value("SOTR_MONEY_SCALE", "", context))
    -- 0.8.30: realms sell their whole surplus now, so a campaign from before
    -- has its florins set again from the game's own trade income
    if ms and cm:load_value("SOTR_MONEY_BASIS", "", context) == "0.8.31" then SOTR_MONEY_SCALE = ms
    else
      SOTR_MONEY_SCALE, SOTR_MONEY_TRIES = nil, 0
      if ms then sotr_goods_log("florins: set again for 0.8.31's trade (were " .. tostring(ms) .. " a unit)") end
    end
    SOTR_KEEP_ON = {}
    for entry in string.gmatch(cm:load_value("SOTR_KEEP_ON", "", context) or "", "[^;]+") do
      local r, list = string.match(entry, "^([^=]+)=(.*)$")
      if r then
        for gq in string.gmatch(list, "[^,]+") do
          local good, q = string.match(gq, "^([^:]+):(%d+)$")
          if good then
            SOTR_KEEP_ON[r] = SOTR_KEEP_ON[r] or {}
            SOTR_KEEP_ON[r][good] = tonumber(q)
          end
        end
      end
    end
    SOTR_CARAVAN = {}
    for entry in string.gmatch(cm:load_value("SOTR_CARAVAN", "", context) or "", "[^;]+") do
      local q, cn, ct, cs = string.match(entry, "^(%d+)=(%d+):(%-?%d+):(%-?%d+)$")
      if q then SOTR_CARAVAN[tonumber(q)] = {n = tonumber(cn), t = tonumber(ct), s = tonumber(cs)} end
    end
    SOTR_UNPACK(cm:load_value("SOTR_CUSTOMS", "", context), SOTR_CUSTOMS, true)
    SOTR_GOODS_ROUND = tonumber(cm:load_value("SOTR_GOODS_ROUND", -1, context)) or -1   -- 1.0.3
    -- 1.0.1: a save of four settings (Low to Very high) moves up one
    if (tonumber(cm:load_value("SOTR_CUSTOMS_V", 0, context)) or 0) < 5 then
      local moved = 0
      for k, v in pairs(SOTR_CUSTOMS) do
        local n = tonumber(v)
        if n then SOTR_CUSTOMS[k] = math.max(1, math.min(5, n + 1)); moved = moved + 1 end
      end
      if moved > 0 then pcall(sotr_goods_log, string.format("customs: %d realms' settings moved to the five settings of 1.0.1", moved)) end
    end
    local fl = {}
    SOTR_UNPACK(cm:load_value("SOTR_FULFILLED", "", context), fl, false)
    for k, v in pairs(fl) do
      SOTR_FULFILLED[k] = {}
      for g in string.gmatch(tostring(v), "[^,]+") do SOTR_FULFILLED[k][g] = true end
    end
    SOTR_UNPACK(cm:load_value("SOTR_TMOD", "", context), SOTR_TMOD, true)
    SOTR_UNPACK(cm:load_value("SOTR_TBASE", "", context), SOTR_TBASE, true)
    SOTR_UNPACK(cm:load_value("SOTR_EST_WON", "", context), SOTR_EST_WON, true)
    if cm:load_value("SOTR_TLINE_OFF", "", context) == "1" then SOTR_TLINE_OFF = true end
    if economy == "" then
      -- a 0.8.14 campaign: its trade tax, its towns' wealth bundles (to take
      -- off), the trade tax adjustment in force, and its towns' wealth as
      -- starting prosperity where that is more than the starting level
      SOTR_TRADE_TAX = SOTR_TRADE_TAX or {}
      SOTR_UNPACK(cm:load_value("SOTR_TRADE_TAX", "", context), SOTR_TRADE_TAX, true)
      SOTR_TOWN_WEALTH, SOTR_TOWN_WEALTH_ON, SOTR_TOWN_PCT_ON = {}, {}, {}
      SOTR_UNPACK(cm:load_value("SOTR_TOWN_WEALTH2", "", context), SOTR_TOWN_WEALTH, true)
      SOTR_UNPACK(cm:load_value("SOTR_TOWN_WEALTH_ON2", "", context), SOTR_TOWN_WEALTH_ON, true)
      SOTR_UNPACK(cm:load_value("SOTR_TOWN_PCT_ON", "", context), SOTR_TOWN_PCT_ON, true)
      local last = {}
      for v in string.gmatch(cm:load_value("SOTR_TRADE_LAST", "", context) or "", "[^,]+") do table.insert(last, tonumber(v)) end
      if #last >= 8 then SOTR_TRADE_LAST = {mod = last[8] or 0} end
      local moved = 0
      for r, stock in pairs(SOTR_TOWN_WEALTH) do
        local start = (SOTR_PROSP_START or {})[r] or SOTR_PROSP_POOR
        SOTR_PROSP[r] = math.max(start, tonumber(stock) or 0)
        moved = moved + 1
      end
      SOTR_PROSP_CARRIED = moved
      -- the old model's prices meant a different demand: the new one starts,
      -- as a new campaign does, from the goods' base values
      for good, base in pairs(SOTR_GOODS_BASE or {}) do SOTR_PRICE[good] = base end
    end
  end
)
'''


MARKET_LUA = r'''-- State of the Realm: the market panel. It is a second copy of MK1212's HRE
-- panel layout under its own name; MK1212's HRE panel is untouched. Opening
-- one closes the other, and MK1212's HRE script only reacts while its own
-- panel is open, so clicks in this one never reach it.
SOTR_PRICE_HIST = SOTR_PRICE_HIST or {}   -- good -> "p1,p2,..." last prices (saved)
SOTR_SUPPLY_HIST = SOTR_SUPPLY_HIST or {} -- good -> last world supplies (saved)
SOTR_DEMAND_HIST = SOTR_DEMAND_HIST or {} -- good -> last world demands (saved)
SOTR_WORLD_HIST = SOTR_WORLD_HIST or {}   -- 1.0.1: world figure -> its last values (saved)
SOTR_MARKET_GOOD = nil                    -- the good shown on the Prices tab
SOTR_HIST_LEN = 20
SOTR_MARKET_OPEN = false
SOTR_GOODS_SHORT = {res_att_industry = "Manufactures", res_sotr_fine_clothing = "Fine cloth"}
-- 0.8.15: the ledger: made, needed, bought or sold, its state and its price
SOTR_MARKET_COLS = {{"good", 0, 150}, {"made", 150, 52}, {"needed", 202, 60}, {"trade", 262, 86}, {"state", 348, 112},
                    {"price", 460, 50}, {"vsbase", 510, 60}}
SOTR_MARKET_PENDING = nil                 -- a redraw asked for by a click, run just after it

function sotr_market_log(text) pcall(sotr_goods_log, "market panel: " .. text) end

-- ---------------------------------------------------------------------------
-- 0.8.14's trade tax (Minimal to Very high), read from an older save: it
-- becomes customs (0.8.15).
SOTR_TRADE_TAX = SOTR_TRADE_TAX or {}
SOTR_REGION_CALL = nil                      -- how bundles reach a region, found once

-- Finds the script call that applies an effect bundle to one region.
local function sotr_region_call()
  if SOTR_REGION_CALL ~= nil then return SOTR_REGION_CALL end
  SOTR_REGION_CALL = false
  local candidates = {{"cm", cm}}
  pcall(function() table.insert(candidates, {"game_interface", scripting.game_interface}) end)
  for _, c in ipairs(candidates) do
    local okf, f = pcall(function() return c[2].apply_effect_bundle_to_region end)
    local okr, r = pcall(function() return c[2].remove_effect_bundle_from_region end)
    if okf and type(f) == "function" and okr and type(r) == "function" then
      SOTR_REGION_CALL = {name = c[1], obj = c[2], apply = f, remove = r}
      break
    end
  end
  sotr_goods_log("region bundles: " .. (SOTR_REGION_CALL and ("applied through " .. SOTR_REGION_CALL.name)
    or "no per-region call in this engine"))
  return SOTR_REGION_CALL
end
sotr_region_call_global = sotr_region_call

local function sotr_hist_push(store, good, value, fmt)
  local list = {}
  for v in string.gmatch(store[good] or "", "[^,]+") do table.insert(list, v) end
  table.insert(list, string.format(fmt, value))
  while #list > SOTR_HIST_LEN do table.remove(list, 1) end
  store[good] = table.concat(list, ",")
end

function sotr_market_push_history()
  for good, price in pairs(SOTR_PRICE) do
    sotr_hist_push(SOTR_PRICE_HIST, good, price, "%.1f")
    sotr_hist_push(SOTR_SUPPLY_HIST, good, (SOTR_GOODS_SUPPLY or {})[good] or 0, "%d")
    sotr_hist_push(SOTR_DEMAND_HIST, good, (SOTR_GOODS_DEMAND or {})[good] or 0, "%d")
  end
  local okw, w = pcall(sotr_world_stats)   -- 1.0.1
  if okw and type(w) == "table" then
    for k, v in pairs(w) do sotr_hist_push(SOTR_WORLD_HIST, k, v, "%.1f") end
  end
end

-- 1.0.1: the world's figures for its charts: prosperity per province (the
-- world's average and median, the player's realm's average), people, and
-- prices (each good against its base, averaged: 100 is every good at base),
-- with the world's supply and demand of all goods valued at base prices.
function sotr_world_stats()
  local me = nil
  pcall(function() me = cm:get_local_faction() end)
  local all, mine, mine_n, pop_w, pop_m = {}, 0, 0, 0, 0
  for fname, d in pairs(SOTR_GOODS or {}) do
    for _, r in ipairs(d.regions or {}) do
      local v = sotr_prosp_of(r)
      table.insert(all, v)
      local p = sotr_people_of(r)
      local n = p and (p[1] + p[2] + p[3]) or 0
      pop_w = pop_w + n
      if fname == me then mine = mine + v; mine_n = mine_n + 1; pop_m = pop_m + n end
    end
  end
  if #all == 0 then return nil end
  table.sort(all)
  local sum = 0
  for _, v in ipairs(all) do sum = sum + v end
  local mid = #all % 2 == 1 and all[(#all + 1) / 2] or (all[#all / 2] + all[#all / 2 + 1]) / 2
  local idx, k, sup, dem = 0, 0, 0, 0
  for good, base in pairs(SOTR_GOODS_BASE or {}) do
    if base > 0 then
      idx = idx + (SOTR_PRICE[good] or base) / base; k = k + 1
      sup = sup + ((SOTR_GOODS_SUPPLY or {})[good] or 0) * base
      dem = dem + ((SOTR_GOODS_DEMAND or {})[good] or 0) * base
    end
  end
  return {prosp_avg = sum / #all, prosp_med = mid, prosp_mine = mine_n > 0 and mine / mine_n or 0,
    pop_world = pop_w / 1000, pop_mine = pop_m / 1000, price_idx = k > 0 and idx / k * 100 or 100,
    sup_val = sup / 1000, dem_val = dem / 1000}
end

local function sotr_hist(store, good)
  local list = {}
  for v in string.gmatch(store[good] or "", "[^,]+") do table.insert(list, tonumber(v)) end
  return list
end

local function sotr_market_history(good) return sotr_hist(SOTR_PRICE_HIST, good) end

local function sotr_move(c, x, y) c:SetMoveable(true); c:MoveTo(x, y); c:SetMoveable(false) end

local function sotr_market_text(parent, id, text, x, y, w, tip)
  parent:CreateComponent(id, "UI/campaign ui/city_info_bar_horde")
  local c = UIComponent(parent:Find(id))
  for _, part in ipairs({"mon_frame", "mon_24", "diplomatic_relations_fill"}) do
    pcall(function() UIComponent(c:Find(part)):SetVisible(false) end)
  end
  sotr_move(c, x, y)
  c:Resize(w, 22)
  UIComponent(c:Find("dy_name")):SetStateText(text)
  if tip then c:SetTooltipText(tip) else c:SetInteractive(false) end
  return c
end

-- Plain dark text, as on MK1212's HRE parchment (no frame around it).
local function sotr_plain(parent, id, text, x, y, w, tip)
  parent:CreateComponent(id, "UI/new/tx_votes")
  local c = UIComponent(parent:Find(id))
  sotr_move(c, x, y)
  pcall(function() c:Resize(w, 22) end)
  c:SetStateText(text)
  if tip then c:SetTooltipText(tip) else pcall(function() c:SetInteractive(false) end) end
  return c
end

-- A parchment background (MK1212's decision-map parchment), its contents hidden.
local function sotr_parchment(parent, id, x, y, w, h)
  parent:CreateComponent(id, "UI/new/map_parchment_650")
  local c = UIComponent(parent:Find(id))
  for _, part in ipairs({"panel_clip", "tx_title", "sortable_list_factions"}) do
    pcall(function() UIComponent(c:Find(part)):SetVisible(false) end)
  end
  pcall(function() c:Resize(w, h) end)
  pcall(function() UIComponent(c:Find("panel")):Resize(w, h) end)
  sotr_move(c, x, y)
  pcall(function() sotr_move(UIComponent(c:Find("panel")), x, y) end)
  return c
end

-- A list item: MK1212's bullet point with its text.
local function sotr_bullet(parent, id, text, x, y, w, tip)
  parent:CreateComponent(id, "UI/new/template_bullet_point")
  local c = UIComponent(parent:Find(id))
  sotr_move(c, x, y)
  pcall(function() c:Resize(w, 22) end)
  c:SetStateText(text)
  if tip then pcall(function() c:SetTooltipText(tip) end) end
  return c
end

-- Table styling (0.4.21): a plain shape from one of our own layouts (a row
-- band, a column line, a rule), drawn behind the text. If the layouts are
-- missing, the table is drawn without them.
SOTR_STYLE_OK = true
local function sotr_shape(parent, id, layout, x, y)
  if not SOTR_STYLE_OK then return end
  local ok, err = pcall(function()
    parent:CreateComponent(id, "UI/new/" .. layout)
    local c = UIComponent(parent:Find(id))
    sotr_move(c, x, y)
    pcall(function() c:SetStateText("") end)
    pcall(function() c:SetInteractive(false) end)
  end)
  if not ok then
    SOTR_STYLE_OK = false
    sotr_market_log("table styling off: " .. tostring(err))
  end
end

-- A good's class (0.8.15): 1 peasants', 2 burghers', 3 nobles', 4 buildings' only.
local function sotr_class(good)
  return (SOTR_PEOPLE_GOODS and SOTR_PEOPLE_GOODS[good]) or 4
end

-- A chart point: MK1212's bullet point, its text emptied.
local function sotr_dot(parent, id, x, y, tip)
  parent:CreateComponent(id, "UI/new/template_bullet_point")
  local c = UIComponent(parent:Find(id))
  pcall(function() c:SetStateText("") end)
  sotr_move(c, x - 6, y - 6)
  if tip then pcall(function() c:SetTooltipText(tip) end) end
  return c
end

-- Sets a tab button's label in every state, so it shows whichever state it is in.
local function sotr_tab_label(tab, text)
  local current = tab:CurrentState()
  for _, st in ipairs({"active", "hover", "down", "down_off", "selected", "selected_hover", "selected_down",
                       "selected_down_off", "inactive", "selected_inactive"}) do
    pcall(function() tab:SetState(st); tab:SetStateText(text) end)
  end
  pcall(function() tab:SetState(current) end)
end

-- One bar of a chart: the relations fill of the same text piece, stretched.
local function sotr_market_bar(parent, id, x, y, w, h)
  parent:CreateComponent(id, "UI/campaign ui/city_info_bar_horde")
  local c = UIComponent(parent:Find(id))
  for _, part in ipairs({"mon_frame", "mon_24", "dy_name"}) do
    pcall(function() UIComponent(c:Find(part)):SetVisible(false) end)
  end
  sotr_move(c, x, y)
  pcall(function() c:Resize(w, h) end)
  c:SetInteractive(false)
  pcall(function()
    local fill = UIComponent(c:Find("diplomatic_relations_fill"))
    fill:SetVisible(true)
    sotr_move(fill, x, y)
    fill:Resize(w, h)
    fill:SetInteractive(false)
  end)
  return c
end

local function sotr_faction_title(name)
  local ok, text = pcall(function() return Get_DFN_Localisation(name) end)
  if ok and type(text) == "string" and text ~= "" then return text end
  return (string.gsub(string.gsub(name, "^mk_fact_", ""), "_", " "))
end

local function sotr_market_parts()
  local panel = UIComponent(cm:ui_root():Find("SotR_Market_Panel"))
  return panel, UIComponent(panel:Find("parchment"))
end

-- The panel is built on the first click, never while a save loads.
function sotr_market_create()
  local root = cm:ui_root()
  if root:Find("SotR_Market_Panel") then return end
  sotr_market_log("building the panel from the HRE layout")
  root:CreateComponent("SotR_Market_Panel", "UI/new/hre_panel")
  sotr_market_log("panel layout created")
  local panel, parchment = sotr_market_parts()
  local vote = UIComponent(panel:Find("button_vote"))
  local vx, vy = vote:Position()
  pcall(function() sotr_move(UIComponent(panel:Find("button_close")), vx - 175, vy) end)
  vote:SetVisible(false)
  pcall(function() UIComponent(panel:Find("button_back_candidate")):SetVisible(false) end)
  for i = 0, parchment:ChildCount() - 1 do pcall(function() UIComponent(parchment:Find(i)):SetVisible(false) end) end
  pcall(function() UIComponent(panel:Find("policies_panel")):SetVisible(false) end)
  pcall(function() UIComponent(panel:Find("dy_heading_text")):SetStateText("Market") end)
  -- The tab labels are texts somewhere inside our copy; find them by what they
  -- say (only this panel is searched, never the rest of the interface).
  local seen, changed = {}, {}
  local relabel = {Details = "Goods", Decrees = "Prices"}
  local function scan(c, depth, path)
    for i = 0, c:ChildCount() - 1 do
      local child = UIComponent(c:Find(i))
      local id = tostring(child:Id())
      local okt, text = pcall(function() return child:GetStateText() end)
      text = okt and tostring(text or "") or ""
      if #seen < 80 then table.insert(seen, path .. id .. (text ~= "" and ("[" .. text .. "]") or "")) end
      if relabel[text] then
        child:SetStateText(relabel[text]); table.insert(changed, id .. " " .. text .. "->" .. relabel[text])
      elseif text == "Objectives" then
        table.insert(changed, id .. " kept as a heading")
      end
      if depth > 0 and id ~= "parchment" and id ~= "policies_panel" then scan(child, depth - 1, path .. id .. "/") end
    end
  end
  pcall(scan, panel, 4, "")
  sotr_market_log("structure: " .. table.concat(seen, " "))
  sotr_market_log("labels: " .. (#changed > 0 and table.concat(changed, ", ") or "none found"))
  local info_child = UIComponent(UIComponent(panel:Find("hre_info")):Find("tab_child"))
  local prices_child = UIComponent(UIComponent(panel:Find("hre_policies")):Find("tab_child"))
  local qx0, qy0 = parchment:Position()
  local qw0, qh0 = parchment:Bounds()
  local px0, py0 = panel:Position()
  local ok_l, err_l = pcall(sotr_parchment, info_child, "SotR_Market_Left", px0 + 40, qy0, qx0 - px0 - 60, qh0)
  if not ok_l then sotr_market_log("left parchment failed: " .. tostring(err_l)) end
  local pw0 = panel:Bounds()
  local ok_p, err_p = pcall(sotr_parchment, prices_child, "SotR_Market_Left2", px0 + 40, qy0, qx0 - px0 - 60, qh0)
  if not ok_p then sotr_market_log("prices parchment failed: " .. tostring(err_p)) end
  pcall(sotr_parchment, prices_child, "SotR_Market_Right2", qx0 - 30, qy0, qw0 + 30, qh0)
  info_child:CreateComponent("SotR_Market_Summary", "UI/campaign ui/script_dummy")
  parchment:CreateComponent("SotR_Market_Goods", "UI/campaign ui/script_dummy")
  prices_child:CreateComponent("SotR_Market_Prices", "UI/campaign ui/script_dummy")
  panel:SetVisible(false)
  local px, py = panel:Position()
  local pw, ph = panel:Bounds()
  local qx, qy = parchment:Position()
  local qw, qh = parchment:Bounds()
  sotr_market_log(string.format("panel ready; panel %d,%d %dx%d; parchment %d,%d %dx%d; vote button %d,%d",
    px, py, pw, ph, qx, qy, qw, qh, vx, vy))
end

-- The button sits on the interface root, beside MK1212's Decisions button,
-- not inside the game's own button bar, which the engine lays out itself.
SOTR_MARKET_TIP = "Market||The realm's goods, customs, trade and prosperity, and the world's prices."
SOTR_RANK_TIP = "Rankings||How the realms compare: territory, population, armies, treasury, trade and town wealth, over the campaign."

function sotr_market_button()
  local root = cm:ui_root()
  local own = root:Find("SotR_Market_Button")
  if own then
    own = UIComponent(own)
    pcall(function() own:SetTooltipText(SOTR_MARKET_TIP) end)
    -- The bar does not arrange its buttons; each keeps its own place, and the
    -- copy started in Decisions' place. Move it into a free slot: a hidden
    -- button's place (HRE or Pope) that no visible button uses, else after the
    -- last visible button.
    -- 0.8.13: the Rankings button is a second copy in the bar, also starting
    -- in Decisions' place: the Market takes the first free place, the
    -- Rankings the next, each at the bar's own spacing.
    local okg, group = pcall(function() return UIComponent(own:Parent()) end)
    if okg and group then
      local seen, visible, hidden = {}, {}, {}
      local ours = {SotR_Market_Button = true, SotR_Rank_Button = true}
      local rank = nil
      local ox, oy = own:Position()
      local ow = own:Bounds()
      for i = 0, group:ChildCount() - 1 do
        local c = UIComponent(group:Find(i))
        local id = tostring(c:Id())
        local x, y = c:Position()
        table.insert(seen, string.format("%s%s@%d,%d", id, c:Visible() and "" or "(hidden)", x, y))
        if id == "SotR_Rank_Button" then rank = c end
        if not ours[id] then
          if c:Visible() then table.insert(visible, x) else table.insert(hidden, x) end
        end
      end
      local used = {}
      for _, v in ipairs(visible) do table.insert(used, v) end
      local function taken(x)
        for _, v in ipairs(used) do if math.abs(v - x) < ow / 2 then return true end end
        return false
      end
      local first, step = nil, nil
      table.sort(visible)
      for _, v in ipairs(visible) do if not first or v < first then first = v end end
      for k = 2, #visible do
        local gap = visible[k] - visible[k - 1]
        if gap > 0 and (not step or gap < step) then step = gap end
      end
      step = step or ow
      table.sort(hidden)
      local function next_free()
        for _, x in ipairs(hidden) do
          if not taken(x) and first and x > first then return x end
        end
        local right = nil
        for _, v in ipairs(used) do if not right or v > right then right = v end end
        return (right or ox) + step
      end
      local target = next_free()
      table.insert(used, target)
      sotr_move(own, target, oy)
      local rank_note = "no rankings button in the bar"
      if rank then
        local rx = next_free()
        table.insert(used, rx)
        sotr_move(rank, rx, oy)
        pcall(function() rank:SetTooltipText(SOTR_RANK_TIP) end)
        rank_note = "rankings button at " .. rx
      end
      sotr_market_log("button bar: " .. table.concat(seen, " ") .. "; market button moved to " .. target .. "," .. oy .. "; " .. rank_note)
    end
    return
  end
  sotr_market_log("creating the button")
  root:CreateComponent("SotR_Market_Button", "UI/new/button_small_decision_map")
  local button = UIComponent(root:Find("SotR_Market_Button"))
  local note = "no Decisions button found"
  local decisions = root:Find("button_decisions")
  if decisions then
    local d = UIComponent(decisions)
    local dx, dy = d:Position()
    local dw, dh = d:Bounds()
    local right = dx + dw
    local holder = UIComponent(d:Parent())
    for i = 0, holder:ChildCount() - 1 do
      local child = UIComponent(holder:Find(i))
      local cx, cy = child:Position()
      local cw, ch = child:Bounds()
      if child:Visible() and math.abs(cy - dy) < dh / 2 and cw < dw * 2 and cx + cw > right then right = cx + cw end
    end
    button:Resize(dw, dh)
    sotr_move(button, right + 44, dy)
    note = string.format("Decisions button at %d,%d size %dx%d; row ends at %d; market button at %d,%d", dx, dy, dw, dh, right, right + 44, dy)
  else
    local rw = root:Bounds()
    sotr_move(button, rw - 60, 120)
  end
  button:SetTooltipText(SOTR_MARKET_TIP)
  sotr_market_log("no button in the layout; a separate button instead; " .. note)
end

-- A good's tooltip: the world's supply and demand, the realm's need by who
-- needs it, its trade, its price history and its Fulfilled bonus.
function sotr_market_tooltip(good, d)
  local h = {}
  for _, v in ipairs(sotr_market_history(good)) do table.insert(h, string.format("%.1f", v)) end
  local lines = {SOTR_GOODS_NAMES[good] or good,
    string.format("World supply %d, world demand %d (of the realms it can reach)", math.floor(SOTR_GOODS_SUPPLY[good] or 0),
      math.floor(SOTR_GOODS_DEMAND[good] or 0)),
    string.format("Base value %.1f, price now %.1f", SOTR_GOODS_BASE[good] or 0, SOTR_PRICE[good] or SOTR_GOODS_BASE[good] or 0)}
  if d then
    local cls = SOTR_PEOPLE_GOODS[good]
    local who = cls and SOTR_PEOPLE_CLASS_NAMES[cls] or "Wanted by buildings only"
    table.insert(lines, string.format("%s. Your people need %s, your buildings %s: %d in whole units", who, sotr_qty(d.people[good]),
      sotr_qty(d.use[good]), math.floor((d.need[good] or 0) + 0.5)))   -- 0.8.30
    if (d.imp[good] or 0) > 0 then table.insert(lines, string.format("Imported %.0f from your trading partners", d.imp[good]))
    elseif (d.exp[good] or 0) > 0 then table.insert(lines, string.format("Exported %.0f to your trading partners", d.exp[good])) end
    if (d.node_imp[good] or 0) > 0 then table.insert(lines, string.format("%.0f of what you make came from a trade node", d.node_imp[good])) end
    -- 0.8.31
    if (d.keep and d.keep[good] or 0) > 0 then
      table.insert(lines, string.format("The game's own Trade & Finance screen counts %d made: the %d the realm keeps for its own use are taken out there, so the game sells what this panel sells",
        math.floor((d.prod[good] or 0) + 0.5) - d.keep[good], d.keep[good]))
    end
  end
  table.insert(lines, "Prices, oldest first: " .. (#h > 0 and table.concat(h, ", ") or "none yet"))
  if SOTR_FULFILLED_TEXT and SOTR_FULFILLED_TEXT[good] then table.insert(lines, "When Fulfilled: " .. SOTR_FULFILLED_TEXT[good]) end
  return table.concat(lines, "\n")
end

local function sotr_pct(a, b) return string.format("%+d%%", math.floor((a / b - 1) * 100 + 0.5)) end

SOTR_STATE_NAMES = {fulfilled = "Fulfilled", partial = "Partial", none = "No access"}

-- The ledger's numbers: whole above ten, one decimal below.
function sotr_qty(v)
  v = v or 0
  if v > 0 and v < 9.95 and math.floor(v) ~= v then return string.format("%.1f", v) end
  return tostring(math.floor(v + 0.5))
end

-- Goods tab: the realm's ledger on the right parchment (each good made,
-- needed, imported or exported, its state and its price), the realm's trade,
-- customs and prosperity on the left.
local function sotr_market_fill_goods(panel, parchment, faction_name, d)
  local view = UIComponent(panel:Find("SotR_Market_Goods"))
  local side = UIComponent(panel:Find("SotR_Market_Summary"))
  view:DestroyChildren(); side:DestroyChildren()
  local qx, qy = parchment:Position()
  local qw, qh = parchment:Bounds()
  local px = panel:Position()
  local x0, y = qx + 40, qy + 30
  -- the plaques at the top left: the realm and its customs next turn
  pcall(function() UIComponent(panel:Find("tx_emperor")):SetStateText(sotr_faction_title(faction_name)) end)
  pcall(function() UIComponent(panel:Find("tx_pretender")):SetStateText(
    "Customs: " .. (SOTR_CUSTOMS_NAMES[sotr_trade_level(faction_name)] or "Normal")) end)
  pcall(function()
    local title = UIComponent(parchment:Find("dy_faction_name"))
    title:SetVisible(true); title:SetStateText("Goods of the Realm")
    local bar = parchment:Find("hbar")
    if bar then
      bar = UIComponent(bar); bar:SetVisible(true)
      local _, by = bar:Position()
      local _, bh = bar:Bounds()
      y = math.max(y, by + bh + 12)
    else
      local _, ty = title:Position()
      y = math.max(y, ty + 50)
    end
  end)
  if not d then
    sotr_plain(view, "SotR_Mkt_none", "The market opens at the start of your next turn.", x0, y, 600)
    return
  end
  local heads = {good = "Good", made = "Made", needed = "Needed", trade = "Trade", state = "State", price = "Price", vsbase = "vs base"}
  local head_tips = {made = "Made by the realm's buildings and estates this turn (and brought in at trade nodes).",
                     needed = "Needed by the realm's people (by class, more in prosperous provinces, less when the price is high) and by its buildings.",
                     trade = "Bought from trading partners (in) or sold to them (out) this turn. A realm never buys and sells the same good.",
                     state = "Fulfilled: all the need met (the good's bonus applies). Partial: part of it. No access: none made and none bought.",
                     price = "The world price, from world supply against the demand of the realms it can reach.",
                     vsbase = "The price against the good's base value."}
  for _, col in ipairs(SOTR_MARKET_COLS) do
    sotr_ui_text(view, "SotR_Mkt_head_" .. col[1], "small", heads[col[1]], x0 + col[2] + (col[1] == "good" and 18 or 0), y + 3,
      col[3] - 4 - (col[1] == "good" and 18 or 0), nil, head_tips[col[1]])
  end
  if SOTR_STYLE_OK then sotr_shape(view, "SotR_Mkt_head_rule", "sotr_table_rule", x0 - 2, y + 23) end
  if not SOTR_STYLE_OK then sotr_plain(view, "SotR_Mkt_head_rule", string.rep("_", 72), x0, y + 8, 600) end
  y = y + 30
  -- every good the realm makes or needs; a good made nowhere in the world is
  -- named once at the bottom instead
  -- 0.8.16: a staple the realm needs always has its row (Timber at the
  -- start, made nowhere yet, was only named at the bottom)
  local staple_good = {}
  for _, spec in pairs(SOTR_STAPLES or {}) do for _, g in ipairs(spec.goods) do staple_good[g] = true end end
  local goods, nowhere = {}, {}
  for good, _ in pairs(SOTR_GOODS_BASE) do
    local need, made = d.need[good] or 0, d.prod[good] or 0
    if made > 0 or (d.imp[good] or 0) > 0 or (d.exp[good] or 0) > 0 then table.insert(goods, good)
    elseif need > 0.01 then
      if (SOTR_GOODS_SUPPLY[good] or 0) > 0 or staple_good[good] then table.insert(goods, good) else table.insert(nowhere, good) end
    end
  end
  table.sort(goods, function(a, b)
    local ca, cb = sotr_class(a), sotr_class(b)
    if ca ~= cb then return ca < cb end
    return (SOTR_GOODS_NAMES[a] or a) < (SOTR_GOODS_NAMES[b] or b)
  end)
  table.sort(nowhere, function(a, b) return (SOTR_GOODS_NAMES[a] or a) < (SOTR_GOODS_NAMES[b] or b) end)
  local bottom = qy + qh - 36
  local page_of, pages = {}, 1
  do
    local yy, cls = y, nil
    for _, good in ipairs(goods) do
      local c = sotr_class(good)
      local need = (c ~= cls and 24 or 0) + 21
      if yy + need > bottom - 24 then pages = pages + 1; yy = y; cls = nil; need = 45 end
      cls = c; yy = yy + need; page_of[good] = pages
    end
  end
  SOTR_MKT_PAGE_COUNT = pages
  if (SOTR_MKT_PAGE or 1) > pages then SOTR_MKT_PAGE = 1 end
  SOTR_MKT_PAGE = SOTR_MKT_PAGE or 1
  local shown, active, class = 0, {}, nil
  for _, good in ipairs(goods) do
    local st = d.state and d.state[good]
    if st == "fulfilled" and SOTR_FULFILLED_TEXT and SOTR_FULFILLED_TEXT[good] then table.insert(active, good) end
    local c = sotr_class(good)
    if page_of[good] ~= SOTR_MKT_PAGE then
    elseif c ~= class and y + 44 <= bottom then
      class = c
      local title = SOTR_PEOPLE_CLASS_NAMES[c] or SOTR_PEOPLE_CLASS_NAMES[4]
      if not sotr_est_text(view, "SotR_Mkt_class_" .. c, "head", title, x0, y + 3, 300) then
        sotr_plain(view, "SotR_Mkt_class_" .. c, string.upper(title), x0, y + 4, 300)
      end
      y = y + 24
    end
    if page_of[good] == SOTR_MKT_PAGE and y + 21 <= bottom then
      shown = shown + 1
      if shown % 2 == 0 then sotr_shape(view, "SotR_Mkt_band_" .. good, "sotr_row_band", x0 - 2, y - 1) end
      for k, col in ipairs(SOTR_MARKET_COLS) do
        if k > 1 then sotr_shape(view, "SotR_Mkt_vl_" .. k .. "_" .. good, "sotr_col_line", x0 + col[2] - 5, y - 1) end
      end
      local price, base = SOTR_PRICE[good] or SOTR_GOODS_BASE[good], SOTR_GOODS_BASE[good]
      local imp, exp = d.imp[good] or 0, d.exp[good] or 0
      local trade = "-"
      if imp >= 0.05 then trade = sotr_qty(imp) .. " in" elseif exp >= 0.05 then trade = sotr_qty(exp) .. " out" end
      -- 0.8.30: the slaves a trade node brings that the realm keeps count as
      -- needed here, so that made less needed is what is sold
      local kept = good == "res_att_slaves" and (d.slaves_kept or 0) or 0
      local cells = {
        good = SOTR_GOODS_NAMES[good] or good,
        made = sotr_qty(d.prod[good]),
        needed = ((d.need[good] or 0) + kept) > 0.01 and sotr_qty((d.need[good] or 0) + kept) or "-",
        trade = trade,
        state = st and SOTR_STATE_NAMES[st] or "-",
        price = string.format("%.1f", price),
        vsbase = sotr_pct(price, base),
      }
      for _, col in ipairs(SOTR_MARKET_COLS) do
        local tip = nil
        if col[1] == "good" then tip = sotr_market_tooltip(good, d)
        elseif col[1] == "state" then tip = sotr_market_state_tip(good, st, d)
        elseif col[1] == "needed" and kept > 0.01 then
          tip = string.format("Your buildings need %s of the slaves; of those your trade nodes bring beyond that, half join your realm's slaves (%s) and half are sold.",
            sotr_qty(d.need[good]), sotr_qty(kept))
        elseif col[1] == "needed" and (d.need[good] or 0) > 0 then
          tip = string.format("Your people need %s, your buildings %s: %d in whole units (the least of a good is one).", sotr_qty(d.people[good]),
            sotr_qty(d.use[good]), math.floor(d.need[good] + 0.5))
        end
        local inset = (col[1] == "good" and 18 or 0) + ((col[1] == "state" and st) and 27 or 0)
        local text = cells[col[1]]
        if col[1] == "good" and sotr_ui_width(nil, text) > col[3] - inset - 4 and SOTR_GOODS_SHORT[good] then text = SOTR_GOODS_SHORT[good] end
        sotr_ui_text(view, "SotR_Mkt_" .. col[1] .. "_" .. good, nil, text, x0 + inset + col[2], y, col[3] - inset - 4, nil, tip)
        if col[1] == "good" then pcall(sotr_shape, view, "SotR_Mkt_icon_" .. good, "sotr_res_" .. good, x0 + col[2] - 6, y) end
        if col[1] == "state" then
          local ic = st == "fulfilled" and "resource_positive" or (st == "none" and "resource_negative" or nil)
          if ic then pcall(sotr_shape, view, "SotR_Mkt_sicon_" .. good, "sotr_fxi_" .. ic, x0 + col[2] - 1, y - 2) end
        end
      end
      y = y + 21
    end
  end
  if pages > 1 then
    sotr_plain(view, "SotR_Mkt_more", string.format("Page %d of %d: click here for %s", SOTR_MKT_PAGE, pages,
      SOTR_MKT_PAGE < pages and "the next goods" or "the first goods"), x0, y + 6, 420, "Shows the realm's other goods.")
    y = y + 24
  end
  if #nowhere > 0 and SOTR_MKT_PAGE == pages and y + 30 <= bottom then
    local names = {}
    for _, g in ipairs(nowhere) do table.insert(names, SOTR_GOODS_NAMES[g] or g) end
    -- 0.8.16: in the ledger's own type, and in fewer words
    sotr_ui_para(view, "SotR_Mkt_nowhere", nil, "Wanted but neither produced nor imported: " .. table.concat(names, ", ") .. ".", x0, y + 8, 560, 20,
      math.max(1, math.floor((bottom - y - 8) / 20)), nil, "Your people want these goods, but no realm in the world makes them yet, so no one can sell them to you.")
  end

  -- the left parchment: trade, customs, prosperity (0.8.13: every line fits
  -- its width, and a section that would run past the bottom is cut short)
  pcall(function()
    local t = UIComponent(UIComponent(panel:Find("SotR_Market_Left")):Find("tx_title"))
    t:SetVisible(true); t:SetStateText("Trade of the Realm")
  end)
  local sx, sy, sw, n = px + 110, qy + 70, qx - px - 180, 0
  local bottom2 = qy + qh - 34
  local half = math.floor(sw / 2)
  local LH = 21
  local function room(lines) return sy + lines * LH <= bottom2 end
  local function head(text)
    if n > 0 then sy = sy + 8 end
    n = n + 1
    sotr_ui_text(side, "SotR_Mkt_side_" .. n, "head", text, sx, sy, sw, "center")
    n = n + 1
    sotr_ui_piece(side, "SotR_Mkt_side_" .. n, "rule", sx + math.floor((sw - 300) / 2), sy + 19, 300, 19)
    sy = sy + 40
  end
  local function line(text, tip)
    n = n + 1
    sotr_ui_text(side, "SotR_Mkt_side_" .. n, nil, text, sx + 12, sy, sw - 12, nil, tip)
    sy = sy + LH
  end
  local function section(title, lines, more_tip)
    if not room(3) then return false end
    head(title)
    for i, l in ipairs(lines) do
      local left = #lines - i + 1
      if not room(left > 1 and 2 or 1) and left > 1 then
        line(string.format("and %d more", left), more_tip)
        break
      end
      line(l[1], l[2])
    end
    return true
  end
  local function item(text, tip, col, good)
    n = n + 1
    local x = sx + 12 + (col or 0) * half
    if good then
      pcall(function() sotr_shape(side, "SotR_Mkt_side_" .. n, "sotr_res_" .. good, x, sy) end)
      n = n + 1
      sotr_ui_text(side, "SotR_Mkt_side_" .. n, nil, text, x + 26, sy, half - 40, nil, tip)
    else
      sotr_ui_text(side, "SotR_Mkt_side_" .. n, nil, text, x, sy, half - 16, nil, tip)
    end
  end
  -- customs: 1.0.1: five settings on a slider, as the land tax's (0.8.16:
  -- the crown's money is the game's own trade income, raised or lowered by
  -- the setting; the merchants' share, and so prosperity, falls as it rises)
  local level = sotr_trade_level(faction_name)
  head("Customs")
  local tax_tip = "Customs are taken on every trade at your borders, on what you sell and on what you buy; your partner takes its own on the same trade. The crown's money from trade is the game's own trade income (Trade & Finance), which the setting raises or lowers. What the customs leave is the merchants' share: it adds to the prosperity of the provinces that made or needed the goods. Low customs please the people; high ones anger them. Takes effect at once; the top bar's forecast may show it from your next turn."
  local count = #SOTR_CUSTOMS_NAMES
  local cell = math.floor(sw / count)
  local function tariff_text(i)
    local t = (SOTR_CUSTOMS_TARIFF or {})[i] or 0
    return t == 0 and "trade income as the game pays it" or string.format("trade income %+d%%", t)
  end
  -- 1.0.3: the slider over a table: the rows named once at the left (customs
  -- taken, the crown's trade income, public order, prosperity from trade), a
  -- column for each setting under its place on the bar. The bar and the
  -- settings' names take clicks. (1.0.2 wrote the words in every column, and
  -- in the game's own font they ran into one another.)
  local LW = 120
  local tw = SOTR_SLIDER_WIDTHS[1]
  for _, w in ipairs(SOTR_SLIDER_WIDTHS) do if w * 5 <= (sw - LW) * 4 then tw = w end end
  local seg = math.floor(tw / (count - 1))
  local tx = sx + LW + math.floor(seg / 2)
  local function tick(i) return tx + (i - 1) * seg end
  local tips = {}
  for i = 1, count do
    local okm, pros = pcall(sotr_merch_at, faction_name, i)
    tips[i] = string.format("%s customs: %d%% of every trade at your borders; %s; %+d public order; merchants' share about %+d prosperity a turn.||%s",
      SOTR_CUSTOMS_NAMES[i], math.floor(SOTR_CUSTOMS_RATE[i] * 100 + 0.5), tariff_text(i), SOTR_CUSTOMS_ORDER[i] or 0,
      math.floor((okm and pros or 0) + 0.5), tax_tip)
  end
  local ty = sy + 2
  sotr_ui_piece(side, "SotR_Tax_frame", "sldframe", tx - 6, ty, tw + 12, 20)
  sotr_ui_piece(side, "SotR_Tax_track", "sldtrack", tx, ty + 6, tw, 8)
  for i = 1, count do
    sotr_ui_piece(side, "SotR_TaxH_" .. i, "clear", tick(i) - math.floor(seg / 2), ty - 4, seg, 28, tips[i])
  end
  sotr_ui_piece(side, "SotR_Tax_knob", "sldknob", tick(level) - 12, ty - 2, 24, 24, tips[level])
  sy = sy + 28
  sotr_ui_text(side, "SotR_Tax_rowh", "small", "Setting", sx, sy + 2, LW - 6, nil, tax_tip)
  for i = 1, count do
    sotr_ui_text(side, "SotR_Tax_" .. i, nil, SOTR_CUSTOMS_NAMES[i], tick(i) - math.floor(seg / 2), sy, seg, "center", tips[i])
  end
  sy = sy + 24
  local rate_tip = "Customs||Each realm takes its customs on every trade at its borders, on what it sells and on what it buys; your partner takes its own on the same trade."
  local income_tip = "Trade income||The crown's money from trade is the game's own trade income (Trade & Finance): each setting raises or lowers it by the percentage shown."
  local order_tip = "Public order||In every province of the realm: low customs please the people, high ones anger them."
  local prosp_tip_c = "Prosperity from trade||What is left of each trade after both realms' customs, yours and your partner's, is the merchants' share; half of it goes to each side's provinces as prosperity: from your exports to the provinces that made the goods, from your imports to the provinces whose need they filled. So the lower your customs, the more prosperity trade brings. The figure under each setting is what last turn's trade would have brought at that setting, your partners' customs as they are."
  local rows = {
    {"Customs", rate_tip, function(i) return string.format("%d%%", math.floor(SOTR_CUSTOMS_RATE[i] * 100 + 0.5)) end},
    {"Trade income", income_tip, function(i) return string.format("%+d%%", (SOTR_CUSTOMS_TARIFF or {})[i] or 0) end},
    {"Public order", order_tip, function(i) return string.format("%+d", SOTR_CUSTOMS_ORDER[i] or 0) end},
    {"Prosperity", prosp_tip_c, function(i)
      local okm, pros = pcall(sotr_merch_at, faction_name, i)
      return string.format("%+d", math.floor((okm and pros or 0) + 0.5))
    end},
  }
  for r, row in ipairs(rows) do
    sotr_ui_text(side, "SotR_Tax_row" .. r, "small", row[1], sx, sy, LW - 6, nil, row[2])
    for i = 1, count do
      sotr_ui_text(side, "SotR_Tax_v" .. r .. "_" .. i, i == level and "head" or "small", row[3](i), tick(i) - math.floor(seg / 2),
        sy - (i == level and 2 or 0), seg, "center", row[2])
    end
    sy = sy + 19
  end
  sy = sy + 4
  local merch = (d.merch_exp or 0) + (d.merch_imp or 0)
  line(string.format("Now: %s, %d%% of each trade;  prosperity from trade %+d a turn", SOTR_CUSTOMS_NAMES[level],
    math.floor(SOTR_CUSTOMS_RATE[level] * 100 + 0.5), math.floor(merch * SOTR_PROSP_PER_FLORIN + 0.5)), prosp_tip_c)
  -- the realm's trade this turn, in goods (0.8.16: the florins, which did not
  -- match the game's own figures, are no longer shown)
  local function goods_list(map)
    local list = {}
    for good, q in pairs(map or {}) do if q >= 0.05 then table.insert(list, {SOTR_GOODS_NAMES[good] or good, q}) end end
    table.sort(list, function(a, b) return a[2] > b[2] end)
    local words = {}
    for _, e in ipairs(list) do table.insert(words, e[1] .. " " .. sotr_qty(e[2])) end
    return #list, table.concat(words, ", ")
  end
  local trade_lines = {}
  local ne, we = goods_list(d.exp)
  local ni, wi = goods_list(d.imp)
  -- 0.8.30: what goes to each partner, and what comes from each
  local function by_partner(flows)
    local by = {}
    for _, fl in ipairs(flows or {}) do
      if (fl[3] or 0) >= 0.05 then
        by[fl[1]] = by[fl[1]] or {}
        by[fl[1]][fl[2]] = (by[fl[1]][fl[2]] or 0) + fl[3]
      end
    end
    local out = {}
    for p, map in pairs(by) do
      local _, words = goods_list(map)
      table.insert(out, sotr_faction_title(p) .. ": " .. words)
    end
    table.sort(out)
    return #out > 0 and (string.char(10) .. string.char(10) .. table.concat(out, string.char(10))) or ""
  end
  table.insert(trade_lines, {ne > 0 and string.format("Exports: %d good%s", ne, ne == 1 and "" or "s") or "Exports: none",
    ne > 0 and ("Sold to your trading partners this turn: " .. we .. ". The whole surplus is sold: trade missions in your capital first, up to what their realms lack, then equal shares to every partner that does not make a surplus of the good itself." .. by_partner(d.flows_out))
      or "Nothing sold to your trading partners this turn."})
  table.insert(trade_lines, {ni > 0 and string.format("Imports: %d good%s", ni, ni == 1 and "" or "s") or "Imports: none",
    ni > 0 and ("Bought from your trading partners this turn: " .. wi .. "." .. by_partner(d.flows_in)) or "Nothing bought from your trading partners this turn."})
  table.insert(trade_lines, {string.format("%d trading partner%s", d.partners or 0, (d.partners or 0) == 1 and "" or "s"),
    "Realms you have a trade agreement with (and caravan contracts your merchants hold)."})
  section("Trade this turn", trade_lines)
  -- prosperity across the realm
  local counts, total = {}, 0
  local okr, rl = pcall(function() return cm:model():world():faction_by_key(faction_name):region_list() end)
  if okr and rl then
    for i = 0, rl:num_items() - 1 do
      local rn = rl:item_at(i):name()
      local v = sotr_prosp_of(rn)
      local lvl = sotr_prosp_level(v)
      counts[lvl] = (counts[lvl] or 0) + 1
      total = total + v
    end
  end
  local parts = {}
  for i = #SOTR_PROSP_LEVELS, 1, -1 do
    if counts[i] then table.insert(parts, string.format("%s %d", SOTR_PROSP_LEVELS[i].name, counts[i])) end
  end
  local prosp_tip = "Each province's prosperity grows with its buildings and estates and with the merchants' share of trade. The land tax takes 1% of it each turn at Minimal, 3% at Low, 5% at Normal, 7% at High and 10% at Very high, never below Poor. Destitute (below 50, only after a sack): -10% wealth, less growth. Poor (50): no effects. Modest (200): +5% wealth. Prosperous (600): +10% wealth, +1 growth. Rich (1,200): +20% wealth, +2 growth. Opulent (2,400): +30% wealth, +3 growth. The richer a province, the more goods its people want. Sacking takes 80%."
  local p_lines = {{#parts > 0 and table.concat(parts, ",  ") or "No provinces", prosp_tip}}
  local pr = d.prosp
  if pr then
    table.insert(p_lines, {string.format("Last turn: buildings %+d, estates %+d, trade %+d", math.floor(pr.built + 0.5), math.floor(pr.est + 0.5),
      math.floor(pr.trade + 0.5)), prosp_tip})
    if (pr.charter or 0) >= 0.5 then   -- 1.0.1
      table.insert(p_lines, {string.format("Of the trade, Market Charters %+d", math.floor(pr.charter + 0.5)),
        "Market Charters||The decree adds half again to the prosperity trade brings every province: this much of last turn's trade came from it."})
    end
    table.insert(p_lines, {string.format("Land tax %+d (%s: %d%% a turn)%s", -math.floor(pr.loss + 0.5), SOTR_TAX_NAMES[pr.tax] or "Normal",
      math.floor(pr.rate * 100 + 0.5), pr.raid > 0 and string.format(",  raids %+d", -math.floor(pr.raid + 0.5)) or ""),
      "Land tax||The land tax takes 1% of each province's prosperity a turn at Minimal, 3% at Low, 5% at Normal, 7% at High and 10% at Very high. The setting is read from the realm's tax rate as the game gives it"
        .. (pr.raw and string.format(" (now %d: about 50, 75, 100, 125 and 150 for the five settings, moved a little by technologies, traits and decrees)", math.floor(pr.raw + 0.5)) or "")
        .. ". It never takes a province below Poor."})
  end
  section(string.format("Prosperity: %d", math.floor(total + 0.5)), p_lines, prosp_tip)
  -- staples short
  local s_lines = {}
  for key, spec in pairs(SOTR_STAPLES) do
    local st = d.staple and d.staple[key]
    if st == "partial" or st == "none" then
      local pen = SOTR_STAPLE_PENALTY[st]
      table.insert(s_lines, {string.format("%s: %s;  %+d public order%s", spec.name, st == "none" and "no access" or "partial",
        pen[1], pen[2] ~= 0 and string.format(", %+d growth", pen[2]) or ""), (SOTR_STAPLE_TEXT or {})[key]})
    end
  end
  table.sort(s_lines, function(a, b) return a[1] < b[1] end)
  if #s_lines > 0 then section("Staples short", s_lines) end
  local sl = SOTR_SLAVES_LAST and SOTR_SLAVES_LAST[faction_name]
  if sl and (sl.total > 0 or sl.markets > 0) then
    local slave_tip = "Slaves are a sixth class beside MK1212's five. They do not grow on their own: slave markets bring them in (100 a turn per tier), spread evenly over the realm's regions; buying the slaves good brings 10 per unit, selling takes 10 away; they decline by 0.05% a turn, less on sugar plantations. They want what peasants want. Where they are 5%, 10%, 20% or 35% of a region's people, farm and herding wealth rises by 5% to 20%; at 35% public order falls by 2."
    section(string.format("Slaves: %d", sl.total), {{string.format("%d slave markets bring %d a turn; trade %s%d", sl.markets, sl.inflow,
      sl.traded >= 0 and "+" or "", math.floor(sl.traded)), slave_tip}})
  end
  if d.merchants and #d.merchants > 0 then
    local merchant_tip = "Merchants are your champions, recruited at markets, bazaars and trade ports. A merchant set to Trade Mission in a trading partner's capital holds a trade mission: your realm has first call on that partner's surplus, up to what it lacks, shared evenly with any other realm holding one there (the rest of a realm's surplus goes in equal shares to its partners that do not make a surplus of the good). A merchant in the capital of a realm you do not trade with opens a caravan contract through a partner you both trade with. At war, or with no partner in common, he does nothing. Trade nodes, marked on the map at its edges, each trade 30 of one good a turn from the lands beyond, shared among the merchants there; the goods land at the capital as the realm's own, and what the realm does not use is sold to its trading partners. Of the slaves the realm's buildings do not need, half join the realm's slaves and half are sold. After 6, 15 and 30 turns at trade nodes a merchant is Caravan Master I, II and III and brings 10%, 20% and 30% more. A merchant elsewhere shows how far he is from the nearest node."
    local lines = {}
    for _, m in ipairs(d.merchants) do
      local where = m.target and (sotr_region_title(m.region) .. " (" .. sotr_faction_title(m.target) .. ")") or nil
      local text
      if m.kind == "node" then
        -- 0.8.30: what this merchant brings (0.8.29 showed the realm's total of the good)
        local nd = SOTR_NODE_BY_KEY[m.node]
        local got = {}
        for good, amount in pairs(nd and nd.goods or {}) do
          local k = math.floor(((m.yield or {})[good] or amount) + 0.5)
          table.insert(got, string.format("%s %d a turn", SOTR_GOODS_NAMES[good] or good, k))
        end
        table.sort(got)
        text = (nd and nd.name or m.node) .. ": " .. table.concat(got, ", ")
      elseif m.kind == "mission" then text = where .. ": trade mission"
      elseif m.kind == "contract" then text = where .. ": caravan contract through " .. sotr_faction_title(m.via)
      elseif m.kind == "no_route" then text = where .. ": no partner in common"
      elseif m.kind == "war" then text = where .. ": at war"
      elseif m.kind == "no_stance" then text = where .. ": choose Trade Mission"
      else
        -- 0.8.16: where he is, and that he is not at a node (0.8.15's "At sea
        -- or in the wilds: 54 from Gold of the Sudan" read as if he traded there)
        local nd = m.near and SOTR_NODE_BY_KEY[m.near]
        local here = m.region and sotr_region_title(m.region)
          or (m.off and ("At sea off " .. sotr_region_title(m.off)) or "At sea or in the wilds")
        text = here .. (nd and string.format(": no trade; %s is %d further", nd.name,
          math.max(1, math.floor((m.dist or 0) - (nd.reach or SOTR_NODE_REACH) + 0.5))) or ": no trade")
      end
      -- 0.8.30: his title, and his turns at nodes in his own tooltip
      if (m.caravan or 0) > 0 then text = text .. " (" .. SOTR_CARAVAN_NAMES[m.caravan] .. ")" end
      table.insert(lines, {text, merchant_tip .. string.char(10) .. string.char(10) .. "This merchant: " .. sotr_caravan_words(m.caravan, m.caravan_turns)})
    end
    section(string.format("Merchants (%d)", #d.merchants), lines, merchant_tip)
  end
  local cut_list = {}
  for r, info in pairs(d.cut or {}) do table.insert(cut_list, {sotr_region_title(r), info}) end
  table.sort(cut_list, function(a, b) return a[1] < b[1] end)
  local supply_tip = "A province's goods reach the realm only while its link holds. The link is cut while its settlement is under siege, an enemy army raids the region, or its port is blockaded; its production is lost to the realm, and its prosperity does not grow from its buildings, until the link is restored."
  if #cut_list > 0 then
    local lines = {}
    for _, cl in ipairs(cut_list) do
      local lost = {}
      for good, k in pairs(cl[2].goods) do table.insert(lost, string.format("%s %d", SOTR_GOODS_NAMES[good] or good, k)) end
      table.sort(lost)
      table.insert(lines, {string.format("%s, %s: %s lost", cl[1], cl[2].why, #lost > 0 and table.concat(lost, ", ") or "nothing"), supply_tip})
    end
    section(string.format("Supply lines: %d cut", #cut_list), lines, supply_tip)
  end
  -- the Fulfilled goods' bonuses: their icons, two to a line
  table.sort(active, function(a, b) return (SOTR_GOODS_NAMES[a] or a) < (SOTR_GOODS_NAMES[b] or b) end)
  if #active > 0 and room(3) then
    head(string.format("Bonuses of Fulfilled goods (%d)", #active))
    for i, good in ipairs(active) do
      if (i - 1) % 2 == 0 and not room(1) then break end
      if (i - 1) % 2 == 0 and not room(2) and i + 1 < #active then
        line(string.format("and %d more: see the State column", #active - i + 1))
        break
      end
      item(SOTR_GOODS_NAMES[good] or good, SOTR_FULFILLED_TEXT[good], (i - 1) % 2, good)
      if i % 2 == 0 or i == #active then sy = sy + LH end
    end
  end
end

-- What a good's state means for the realm, for the State column's tooltip.
function sotr_market_state_tip(good, st, d)
  local lines = {}
  local need, have = 0, 0
  if d then need, have = d.need[good] or 0, (d.prod[good] or 0) + (d.imp[good] or 0) end
  if st == "fulfilled" then
    table.insert(lines, need > 0 and string.format("Fulfilled: %s of %s needed is had (made and bought).", sotr_qty(have), sotr_qty(need))
      or "Fulfilled: made, and not needed at home; the surplus is sold abroad.")
    table.insert(lines, "It stays Fulfilled until supply falls below 95% of the need.")
  elseif st == "partial" then
    table.insert(lines, string.format("Partial: %s of %s needed (%d%%).", sotr_qty(have), sotr_qty(need), math.floor(have / math.max(need, 0.01) * 100)))
  elseif st == "none" then
    table.insert(lines, "No access: none made at home and none bought from your trading partners.")
  else
    table.insert(lines, "Not needed by the realm.")
  end
  if SOTR_FULFILLED_TEXT and SOTR_FULFILLED_TEXT[good] then
    table.insert(lines, (st == "fulfilled" and "Bonus, active: " or "Bonus when Fulfilled: ") .. SOTR_FULFILLED_TEXT[good])
  end
  for key, spec in pairs(SOTR_STAPLES or {}) do
    for _, g in ipairs(spec.goods) do
      if g == good then table.insert(lines, "A staple: " .. ((SOTR_STAPLE_TEXT or {})[key] or "")) end
    end
  end
  return table.concat(lines, "\n")
end

-- 0.8.24: a run of a chart's line, horizontal or vertical, from the pieces of
-- its colour (as the rankings draw theirs)
SOTR_GRAPH_RUNS = {512, 256, 128, 64, 32, 16, 8, 4, 2, 1}
function sotr_graph_run(parent, idbase, colour, x, y, len, vertical)
  local k, at = 0, 0
  len = math.floor(len + 0.5)
  for _, p in ipairs(SOTR_GRAPH_RUNS) do
    while len - at >= p do
      k = k + 1
      if vertical then
        sotr_ui_art(parent, idbase .. "_" .. k, "sotr_z_seg" .. colour .. "_3x" .. p, x, y + at)
      else
        sotr_ui_art(parent, idbase .. "_" .. k, "sotr_z_seg" .. colour .. "_" .. p .. "x3", x + at, y)
      end
      at = at + p
    end
  end
end

-- 0.8.28: from one point to the next, a line that runs diagonally: a fine
-- staircase, a step for each three pixels it climbs or falls (at most maxn
-- steps), each step a short run across and a short run up or down
function sotr_graph_seg(parent, idbase, colour, x0, y0, x1, y1, maxn)
  local dx, dy = x1 - x0, y1 - y0
  local n = math.floor(math.min(math.abs(dx), math.abs(dy)) / 3)
  maxn = maxn or 10
  if n < 1 then n = 1 elseif n > maxn then n = maxn end
  local px, py = x0, y0
  for i = 1, n do
    local nx = x0 + math.floor(dx * i / n + 0.5)
    local ny = y0 + math.floor(dy * i / n + 0.5)
    if nx > px then sotr_graph_run(parent, idbase .. "h" .. i, colour, px, py - 1, nx - px, false) end
    if ny ~= py then sotr_graph_run(parent, idbase .. "v" .. i, colour, nx - 1, math.min(ny, py) - 1, math.abs(ny - py) + 3, true) end
    px, py = nx, ny
  end
end

-- 0.8.24: a line through a chart's points, each point a small mark with its tooltip
function sotr_graph_line(parent, idbase, colour, points)
  local prev_x, prev_y = nil, nil
  for k, p in ipairs(points) do
    if prev_x then sotr_graph_seg(parent, idbase .. "s" .. k, colour, prev_x, prev_y, p.x, p.y, 10) end   -- 0.8.28
    prev_x, prev_y = p.x, p.y
  end
  for k, p in ipairs(points) do
    sotr_ui_art(parent, idbase .. "p" .. k, "sotr_k_pip" .. colour, p.x - 2, p.y - 2, p.tip)
  end
end

-- 0.8.24: each good's colour on the market's charts: the goods in the order of
-- the market's list, through eleven colours (grey is kept for demand)
SOTR_GOOD_PALETTE = {1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 12}
SOTR_GOOD_COLOUR = nil
function sotr_good_colour(good)
  if not SOTR_GOOD_COLOUR then
    SOTR_GOOD_COLOUR = {}
    local goods = {}
    for g, _ in pairs(SOTR_GOODS_BASE or {}) do table.insert(goods, g) end
    table.sort(goods, function(a, b) return (SOTR_GOODS_NAMES[a] or a) < (SOTR_GOODS_NAMES[b] or b) end)
    for i, g in ipairs(goods) do SOTR_GOOD_COLOUR[g] = SOTR_GOOD_PALETTE[(i - 1) % #SOTR_GOOD_PALETTE + 1] end
  end
  return SOTR_GOOD_COLOUR[good] or 1
end

-- Prices tab, like Rome's faction overview: a chart over time for one good,
-- chosen from the list on the right. Price on top (the good's colour, base
-- value marked), world supply (the good's colour) and demand (grey) below,
-- then the main producers.
local function sotr_market_fill_prices(panel, parchment, d)
  local view = UIComponent(panel:Find("SotR_Market_Prices"))
  view:DestroyChildren()
  local qx, qy = parchment:Position()
  local qw, qh = parchment:Bounds()
  local px = panel:Position()
  local goods = {}
  for good, _ in pairs(SOTR_GOODS_BASE) do table.insert(goods, good) end
  table.sort(goods, function(a, b) return (SOTR_GOODS_NAMES[a] or a) < (SOTR_GOODS_NAMES[b] or b) end)
  local world = SOTR_WORLD_CHARTS[SOTR_MARKET_GOOD or ""]   -- 1.0.1: one of the world's charts
  if not world and (not SOTR_MARKET_GOOD or not SOTR_GOODS_BASE[SOTR_MARKET_GOOD]) then
    local best, value = goods[1], -1
    for _, good in ipairs(goods) do
      local v = d and (d.prod[good] or 0) * (SOTR_PRICE[good] or SOTR_GOODS_BASE[good]) or 0
      if v > value then best, value = good, v end
    end
    SOTR_MARKET_GOOD = best
  end
  local good = SOTR_MARKET_GOOD
  local name = SOTR_GOODS_NAMES[good] or good
  local base = SOTR_GOODS_BASE[good] or 1
  local price = SOTR_PRICE[good] or base

  -- the list of goods, on the right parchment
  local lx, ly, col_w = qx + 40, qy + 30, math.floor((qw - 70) / 2)
  sotr_plain(view, "SotR_Pr_listhead", "Choose a good:", lx, ly, col_w * 2)
  local per_col = math.ceil(#goods / 2)
  for i, g in ipairs(goods) do
    local col, row = math.floor((i - 1) / per_col), (i - 1) % per_col
    local own = d and ((d.prod[g] or 0) ~= 0 or (d.use[g] or 0) ~= 0)
    local label = string.format("%s%s %s  %.1f", g == good and "> " or "", SOTR_GOODS_NAMES[g] or g, own and "*" or "",
                                SOTR_PRICE[g] or SOTR_GOODS_BASE[g])
    -- 0.8.27: the good's icon, as in the Goods tab, then its name; its colour before them
    pcall(sotr_shape, view, "SotR_PickI_" .. g, "sotr_res_" .. g, lx + col * col_w - 2, ly + 34 + row * 24)
    sotr_plain(view, "SotR_Pick_" .. g, label, lx + col * col_w + 22, ly + 34 + row * 24, col_w - 32, sotr_market_tooltip(g, d))
    sotr_graph_run(view, "SotR_PickC_" .. g, sotr_good_colour(g), lx + col * col_w - 14, ly + 34 + row * 24 + 10, 8, false)   -- 0.8.24
  end
  sotr_plain(view, "SotR_Pr_listkey", "* the realm's own goods", lx, ly + 44 + per_col * 24, col_w * 2)
  -- 1.0.1: the world's charts, all goods together
  local wy = ly + 44 + per_col * 24 + 30
  sotr_plain(view, "SotR_Pr_worldhead", "The world, all goods together:", lx, wy, col_w * 2)
  local wcol = math.floor(col_w * 2 / 3)
  for i, key in ipairs(SOTR_WORLD_ORDER) do
    local spec = SOTR_WORLD_CHARTS[key]
    sotr_plain(view, "SotR_Pick_" .. key, (key == good and "> " or "") .. spec.name, lx + (i - 1) * wcol, wy + 26, wcol - 10,
      spec.name .. "||" .. spec.tip)
  end
  if world then return sotr_market_fill_world(view, panel, parchment, d, good) end

  -- the charts, on the left parchment
  local x0 = px + 150
  local w = qx - px - 230
  local hist = sotr_market_history(good)
  local n = #hist
  local step = w / math.max(1, SOTR_HIST_LEN - 1)
  local function xat(k) return math.floor(x0 + (SOTR_HIST_LEN - n + k - 1) * step + 0.5) end
  sotr_plain(view, "SotR_Pr_title", string.format("%s: price %.1f, base %.1f (%s)", name, price, base, sotr_pct(price, base)),
    px + 100, qy + 30, w + 50)
  if d then
    sotr_plain(view, "SotR_Pr_own", string.format("Your realm: makes %d, uses %d, exports %d, imports %d",
      math.floor(d.prod[good] or 0), math.floor((d.use[good] or 0) + (d.staples[good] or 0)),
      math.floor((d.exp or {})[good] or 0), math.floor((d.imp or {})[good] or 0)), px + 100, qy + 56, w + 50)
  end

  -- price chart: from the floor (half base) to the ceiling (twice base)
  local top1, h1 = qy + 90, 220
  local low, high = base * SOTR_PRICE_FLOOR, base * SOTR_PRICE_CEILING
  local function yp(v) return math.floor(top1 + h1 - (math.max(low, math.min(high, v)) - low) / (high - low) * h1 + 0.5) end
  sotr_plain(view, "SotR_Pr_y1", string.format("%.1f", high), px + 90, yp(high) - 11, 55)
  sotr_plain(view, "SotR_Pr_y2", string.format("%.1f", base), px + 90, yp(base) - 11, 55)
  sotr_plain(view, "SotR_Pr_y3", string.format("%.1f", low), px + 90, yp(low) - 11, 55)
  sotr_plain(view, "SotR_Pr_baseline", string.rep("-  ", math.floor(w / 14)), x0, yp(base) - 11, w + 20)
  if n == 0 then
    sotr_plain(view, "SotR_Pr_none", "No price history yet: it builds up turn by turn.", x0, top1 + h1 / 2 - 30, w)
  end
  local colour = sotr_good_colour(good)   -- 0.8.24: a line in the good's colour
  local pts = {}
  for k, v in ipairs(hist) do pts[k] = {x = xat(k), y = yp(v), tip = string.format("%d turns ago: %.1f", n - k, v)} end
  sotr_graph_line(view, "SotR_Pr_", colour, pts)

  -- supply and demand chart
  local sup, dem = sotr_hist(SOTR_SUPPLY_HIST, good), sotr_hist(SOTR_DEMAND_HIST, good)
  local top2, h2 = top1 + h1 + 70, 200
  local most = 1
  for _, v in ipairs(sup) do if v > most then most = v end end
  for _, v in ipairs(dem) do if v > most then most = v end end
  local function yq(v) return math.floor(top2 + h2 - v / most * h2 + 0.5) end
  sotr_plain(view, "SotR_Pr_sdhead", string.format("World supply (coloured) and demand (grey): now %d and %d",
    (SOTR_GOODS_SUPPLY or {})[good] or 0, (SOTR_GOODS_DEMAND or {})[good] or 0), px + 100, top2 - 40, w + 50)
  sotr_plain(view, "SotR_Pr_q1", tostring(most), px + 90, yq(most) - 11, 55)
  sotr_plain(view, "SotR_Pr_q2", "0", px + 90, yq(0) - 11, 55)
  local ns, nd = #sup, #dem
  local spts, dpts = {}, {}   -- 0.8.24: lines, supply in the good's colour, demand grey
  for k, v in ipairs(sup) do
    spts[k] = {x = math.floor(x0 + (SOTR_HIST_LEN - ns + k - 1) * step + 0.5), y = yq(v), tip = string.format("%d turns ago: supply %d", ns - k, v)}
  end
  for k, v in ipairs(dem) do
    dpts[k] = {x = math.floor(x0 + (SOTR_HIST_LEN - nd + k - 1) * step + 0.5), y = yq(v), tip = string.format("%d turns ago: demand %d", nd - k, v)}
  end
  sotr_graph_line(view, "SotR_Pr_d", 8, dpts)
  sotr_graph_line(view, "SotR_Pr_s", colour, spts)
  sotr_plain(view, "SotR_Pr_axis", string.rep("_", math.floor(w / 9)), x0 - 4, top2 + h2 - 6, w + 20)
  for t = 0, SOTR_HIST_LEN - 1, 5 do
    local label = t == 0 and "now" or (t .. " turns ago")
    sotr_plain(view, "SotR_Pr_tick" .. t, label, math.floor(x0 + (SOTR_HIST_LEN - 1 - t) * step) - 20, top2 + h2 + 14, 110)
  end

  -- main producers
  local producers = {}
  for fname, fd in pairs(SOTR_GOODS) do
    if (fd.prod[good] or 0) > 0 then table.insert(producers, {fname, fd.prod[good]}) end
  end
  table.sort(producers, function(a, b) return a[2] > b[2] end)
  local top = {}
  for i = 1, math.min(4, #producers) do table.insert(top, sotr_faction_title(producers[i][1]) .. " " .. producers[i][2]) end
  sotr_plain(view, "SotR_Pr_prod", "Main producers: " .. (#top > 0 and table.concat(top, ", ") or "none"),
    px + 100, top2 + h2 + 40, w + 50)
end

-- 1.0.1: the world's charts on the Prices tab
SOTR_WORLD_ORDER = {"world_prosp", "world_pop", "world_prices"}
SOTR_WORLD_CHARTS = {
  world_prosp = {name = "Prosperity", note = "The richer a province, the more goods its people want: the world's demand follows prosperity.", tip = "The prosperity of the world's provinces against your own: the world's average and median, and your realm's average. The richer a province, the more goods its people want, so the world's demand (below) follows it."},
  world_pop = {name = "People", note = "The more people, the more goods are wanted.", tip = "The people of the world and of your realm, in thousands: the more people, the more goods are wanted."},
  world_prices = {name = "Prices", note = "Each good's price against its base, averaged over all goods.", tip = "The prices of all goods together: each good's price against its base, averaged (100 is every good at its base), with the world's supply and demand of all goods valued at base prices."},
}

local function sotr_world_fmt(v)
  if v >= 1000 then return string.format("%.2f million", v / 1000) end
  return string.format("%d thousand", math.floor(v + 0.5))
end

-- one chart: series {key, colour, name}, from lo to hi; the x axis as the goods' charts have it
local function sotr_world_chart(view, idb, x0, w, top, h, series, lo, hi, fmt)
  local step = w / math.max(1, SOTR_HIST_LEN - 1)
  local function yv(v) return math.floor(top + h - (math.max(lo, math.min(hi, v)) - lo) / math.max(1e-9, hi - lo) * h + 0.5) end
  for _, sr in ipairs(series) do
    local hist = {}
    for v in string.gmatch(SOTR_WORLD_HIST[sr[1]] or "", "[^,]+") do table.insert(hist, tonumber(v) or 0) end
    local n = #hist
    local pts = {}
    for k, v in ipairs(hist) do
      pts[k] = {x = math.floor(x0 + (SOTR_HIST_LEN - n + k - 1) * step + 0.5), y = yv(v),
        tip = string.format("%s, %s: %s", sr[3], n - k == 0 and "this turn" or ((n - k) .. " turns ago"), fmt(v))}
    end
    sotr_graph_line(view, idb .. sr[1] .. "_", sr[2], pts)
  end
  return yv
end

local function sotr_world_range(keys, floor0)
  local lo, hi = floor0 and 0 or nil, nil
  for _, key in ipairs(keys) do
    for v in string.gmatch(SOTR_WORLD_HIST[key] or "", "[^,]+") do
      v = tonumber(v) or 0
      if not hi or v > hi then hi = v end
      if not lo or v < lo then lo = v end
    end
  end
  lo, hi = lo or 0, hi or 1
  if hi <= lo then hi = lo + 1 end
  local pad = (hi - lo) * 0.1
  return math.max(0, lo - (floor0 and 0 or pad)), hi + pad
end

function sotr_market_fill_world(view, panel, parchment, d, key)
  local qx, qy = parchment:Position()
  local px = panel:Position()
  local x0 = px + 150
  local w = qx - px - 230
  local spec = SOTR_WORLD_CHARTS[key]
  local now = sotr_world_stats() or {}
  local int = function(v) return tostring(math.floor(v + 0.5)) end
  local top1, h1 = qy + 90, 220
  local top2, h2 = top1 + h1 + 70, 200
  local function axis(idb, top, h, lo, hi, fmt)
    sotr_plain(view, idb .. "y1", fmt(hi), px + 90, top - 11, 55)
    sotr_plain(view, idb .. "y2", fmt(lo), px + 90, top + h - 11, 55)
  end
  local short = function(v) if v >= 1000 then return string.format("%.1fm", v / 1000) end return int(v) .. "k" end
  if key == "world_prosp" then
    sotr_plain(view, "SotR_Pr_title", string.format("Prosperity per province: the world's average %s, median %s; your realm's %s",
      int(now.prosp_avg or 0), int(now.prosp_med or 0), int(now.prosp_mine or 0)), px + 100, qy + 30, w + 50)
    sotr_plain(view, "SotR_Pr_own", "Red: the world's average.  Grey: the world's median.  Blue: your realm's average.", px + 100, qy + 56, w + 50)
    local lo, hi = sotr_world_range({"prosp_avg", "prosp_med", "prosp_mine"}, true)
    axis("SotR_Pr_a", top1, h1, lo, hi, int)
    sotr_world_chart(view, "SotR_Pr_w", x0, w, top1, h1, {{"prosp_med", 8, "The world's median"}, {"prosp_avg", 1, "The world's average"},
      {"prosp_mine", 2, "Your realm's average"}}, lo, hi, int)
  elseif key == "world_pop" then
    sotr_plain(view, "SotR_Pr_title", string.format("People: the world %s, your realm %s", sotr_world_fmt(now.pop_world or 0),
      sotr_world_fmt(now.pop_mine or 0)), px + 100, qy + 30, w + 50)
    sotr_plain(view, "SotR_Pr_own", "Red: the world's people (above).  Blue: your realm's (below).", px + 100, qy + 56, w + 50)
    local lo, hi = sotr_world_range({"pop_world"}, false)
    axis("SotR_Pr_a", top1, h1, lo, hi, short)
    sotr_world_chart(view, "SotR_Pr_w", x0, w, top1, h1, {{"pop_world", 1, "The world's people"}}, lo, hi, sotr_world_fmt)
    local lo2, hi2 = sotr_world_range({"pop_mine"}, false)
    sotr_plain(view, "SotR_Pr_sdhead", "Your realm's people", px + 100, top2 - 40, w + 50)
    axis("SotR_Pr_b", top2, h2, lo2, hi2, short)
    sotr_world_chart(view, "SotR_Pr_v", x0, w, top2, h2, {{"pop_mine", 2, "Your realm's people"}}, lo2, hi2, sotr_world_fmt)
  else
    sotr_plain(view, "SotR_Pr_title", string.format("Prices of all goods together: %s (100 is every good at its base)",
      int(now.price_idx or 100)), px + 100, qy + 30, w + 50)
    sotr_plain(view, "SotR_Pr_own", "Above 100, goods are dearer than their base on the whole; below, cheaper.", px + 100, qy + 56, w + 50)
    local lo, hi = 50, 200
    axis("SotR_Pr_a", top1, h1, lo, hi, int)
    local yv = sotr_world_chart(view, "SotR_Pr_w", x0, w, top1, h1, {{"price_idx", 3, "Prices"}}, lo, hi, int)
    sotr_plain(view, "SotR_Pr_baseline", string.rep("-  ", math.floor(w / 14)), x0, yv(100) - 11, w + 20)
  end
  if key ~= "world_pop" then
    -- the world's supply and demand of all goods, valued at base prices
    local lo2, hi2 = sotr_world_range({"sup_val", "dem_val"}, true)
    sotr_plain(view, "SotR_Pr_sdhead", string.format("World supply (green) and demand (grey), at base prices: %s and %s",
      short(now.sup_val or 0), short(now.dem_val or 0)), px + 100, top2 - 40, w + 50,
      "The world's supply and demand||All goods together, each valued at its base price, in thousands.")
    axis("SotR_Pr_b", top2, h2, lo2, hi2, short)
    sotr_world_chart(view, "SotR_Pr_v", x0, w, top2, h2, {{"dem_val", 8, "Demand"}, {"sup_val", 4, "Supply"}}, lo2, hi2,
      function(v) return short(v) end)
  end
  local n = 0
  for _ in string.gmatch(SOTR_WORLD_HIST.prosp_avg or "", "[^,]+") do n = n + 1 end
  if n == 0 then
    sotr_plain(view, "SotR_Pr_none", "No history yet: it builds up turn by turn.", x0, top1 + h1 / 2 - 30, w)
  end
  sotr_plain(view, "SotR_Pr_axis", string.rep("_", math.floor(w / 9)), x0 - 4, top2 + h2 - 6, w + 20)
  local step = w / math.max(1, SOTR_HIST_LEN - 1)
  for t = 0, SOTR_HIST_LEN - 1, 5 do
    local label = t == 0 and "now" or (t .. " turns ago")
    sotr_plain(view, "SotR_Pr_tick" .. t, label, math.floor(x0 + (SOTR_HIST_LEN - 1 - t) * step) - 20, top2 + h2 + 14, 110)
  end
  sotr_plain(view, "SotR_Pr_prod", spec.note, px + 100, top2 + h2 + 44, w + 50, spec.name .. "||" .. spec.tip)
end

function sotr_market_refresh()
  local panel, parchment = sotr_market_parts()
  local faction_name = cm:get_local_faction()
  local d = SOTR_GOODS[faction_name]
  local ok, err = pcall(sotr_market_fill_goods, panel, parchment, faction_name, d)
  if not ok then sotr_market_log("goods tab failed: " .. tostring(err)) end
  pcall(function() UIComponent(panel:Find("SotR_Market_Prices")):DestroyChildren() end)
  SOTR_MARKET_PRICES_DRAWN = false
end

-- The price charts are many pieces, so they are drawn when their tab is opened.
function sotr_market_draw_prices()
  if SOTR_MARKET_PRICES_DRAWN then return end
  SOTR_MARKET_PRICES_DRAWN = true
  local panel, parchment = sotr_market_parts()
  local ok, err = pcall(sotr_market_fill_prices, panel, parchment, SOTR_GOODS[cm:get_local_faction()])
  if not ok then sotr_market_log("prices tab failed: " .. tostring(err)) end
end

function sotr_market_close()
  local p = cm:ui_root():Find("SotR_Market_Panel")
  if p then UIComponent(p):SetVisible(false) end
  local b = cm:ui_root():Find("SotR_Market_Button")
  if b then pcall(function() UIComponent(b):SetState("active") end) end
  SOTR_MARKET_OPEN = false
end

function sotr_market_open()
  local ok, err = pcall(sotr_market_create)
  if not ok then sotr_market_log("create failed: " .. tostring(err)) return end
  if hre_panel_open == true and mkHRE then pcall(function() mkHRE:CloseHREPanel(false) end) end
  if DECISION_PANEL_OPEN == true then pcall(CloseDecisionsPanel, false) end
  local panel = sotr_market_parts()
  panel:SetVisible(true)
  SOTR_MARKET_OPEN = true
  local ok2, err2 = pcall(sotr_market_refresh)
  if not ok2 then sotr_market_log("refresh failed: " .. tostring(err2)) end
end

function SotR_Market_Clicked(context)
  local s = context.string
  if type(s) == "string" and string.sub(s, 1, 5) == "SotR_" then pcall(SotR_Trace, "click " .. s) end
  if s == "SotR_Market_Button" then
    if SOTR_MARKET_OPEN then sotr_market_close() else sotr_market_open() end
  elseif s == "Summary" or s == "tab_summary" then
    pcall(function() cm:add_time_trigger("sotr_hide_bundles", 0.1) end)
  elseif SOTR_MARKET_OPEN then
    if s == "root" or s == "button_hre" or s == "button_decisions" then
      sotr_market_close()
    elseif s == "hre_policies" then
      sotr_market_draw_prices()
    elseif string.match(s, "^SotR_Tax_%d+$") or string.match(s, "^SotR_TaxH_%d+$") then
      local level = tonumber(string.match(s, "(%d+)$"))   -- 1.0.1: the slider's bar and its names
      if level and SOTR_CUSTOMS_RATE[level] then
        local me = cm:get_local_faction()
        SOTR_CUSTOMS[me] = level
        -- the customs' public order and the crown's trade income change at
        -- once, so the forecast shows them (the game has not paid since the
        -- turn began, so its base trade income is not read again)
        local d = SOTR_GOODS and SOTR_GOODS[me]
        if d then
          pcall(sotr_goods_apply_bundles, me, d)
          pcall(sotr_trade_line, me, d, true)
        end
        sotr_market_log("customs set to " .. SOTR_CUSTOMS_NAMES[level] .. (d and d.line and d.line.target
          and string.format("; about %d to the crown next turn", math.floor(d.line.target + 0.5)) or ""))
        SOTR_MARKET_PENDING = "refresh"
        pcall(function() cm:add_time_trigger("sotr_market_redraw", 0.05) end)
      end
    elseif s == "SotR_Mkt_more" then
      SOTR_MKT_PAGE = (SOTR_MKT_PAGE or 1) + 1
      if SOTR_MKT_PAGE_COUNT and SOTR_MKT_PAGE > SOTR_MKT_PAGE_COUNT then SOTR_MKT_PAGE = 1 end
      SOTR_MARKET_PENDING = "refresh"
      pcall(function() cm:add_time_trigger("sotr_market_redraw", 0.05) end)
    elseif string.sub(s, 1, 10) == "SotR_Pick_" then
      SOTR_MARKET_GOOD = string.sub(s, 11)
      SOTR_MARKET_PRICES_DRAWN = false
      SOTR_MARKET_PENDING = "prices"
      pcall(function() cm:add_time_trigger("sotr_market_redraw", 0.05) end)
    elseif s == "button_close" then
      local ok, grand = pcall(function() return UIComponent(UIComponent(UIComponent(context.component):Parent()):Parent()):Id() end)
      if ok and grand == "SotR_Market_Panel" then sotr_market_close() end
    end
  end
end

-- 0.8.16: what a selected merchant is doing, on a plaque over the character
-- details at the bottom left: the goods he brings in at a trade node (with
-- the good's icon), his trade mission or caravan contract, or how far the
-- nearest node is. The details panel is found by name, else as the largest
-- panel standing at the bottom left of the screen; the plaque sits on its
-- top edge. Nothing is shown if neither is found (the log says what was seen).
SOTR_MTAG_CQI = nil
SOTR_MTAG_LOGGED = 0
SOTR_MPOLL_ARMED = false   -- 0.8.17: the selected merchant's position is checked each second
SOTR_MPOLL_POS = nil
SOTR_LAST_CHAR_CQI = nil   -- 0.8.17: the last selected character's number (see below)
SOTR_LAST_CHAR_LOGGED = 0

-- 0.8.17: MK1212 keeps the last selected character (LAST_CHARACTER_SELECTED)
-- and its population and crusade panels read it when the pointer passes over
-- a unit card or the recruitment list, and on some timers and shortcuts. The
-- game can empty a kept character (a general who died, a force merged or
-- disbanded), and reading one crashed the game (18 and 19 December: the same
-- place in both crash reports). The character is found again by its number
-- before those handlers read it; if it is gone, they are skipped.
-- 0.8.23: 0.8.17's guard never ran (it looked for MK1212's handlers in _G;
-- MK1212 keeps them in its own script environment, as this script does) and
-- it trusted the kept character's own is_null_interface(). Now the kept
-- character is always fetched again by its number before it is read; if the
-- game no longer has it, it is cleared. True when there is a character to read.
function SotR_Fresh_Last_Character()
  if LAST_CHARACTER_SELECTED == nil or not SOTR_LAST_CHAR_CQI then return LAST_CHARACTER_SELECTED ~= nil end
  local fresh = nil
  pcall(function()
    local f = cm:model():character_for_command_queue_index(SOTR_LAST_CHAR_CQI)
    if f and not f:is_null_interface() then fresh = f end
  end)
  LAST_CHARACTER_SELECTED = fresh
  if not fresh and SOTR_LAST_CHAR_LOGGED < 8 then
    SOTR_LAST_CHAR_LOGGED = SOTR_LAST_CHAR_LOGGED + 1
    pcall(sotr_market_log, "the kept selected character (" .. tostring(SOTR_LAST_CHAR_CQI)
      .. ") is no longer in the game: cleared before MK1212 read it")
  end
  return fresh ~= nil
end

-- the components, timers and shortcuts on which MK1212's handlers read it
function sotr_lcs_needs(context)
  local ok, s = pcall(function() return context.string end)
  s = ok and s or nil
  return type(s) == "string" and (string.find(s, "LandUnit") ~= nil or string.find(s, "_recruitable") ~= nil
    or string.find(s, "_crusader") ~= nil or s == "button_replace_general" or s == "button_join_crusade"
    or s == "Unit_Cards" or s == "Check_Disbanded_Units" or s == "Update_Force_CQI" or s == "auto_merge_units"
    or s == "Character_Nickname" or string.find(s, "Crusade") ~= nil)
end

-- 0.8.28: the crash of 19 December, read again against the game program.
-- The game takes every value a script hands it, and the object an event's
-- context stands for, through one reader per script session. A value of the
-- wrong type (nothing where text, a number or true/false is expected) does not
-- stop the script: the game notes it and the reader stays broken for the rest
-- of the session. Texts then arrive empty and numbers as 0, and the next time
-- a script asks an event for its faction the game gets nothing and crashes.
-- (0.8.27 took it for a context cleared by another event: the game reads the
-- context afresh on every call and nothing clears it.)

-- Every call to the game's script interface and to the interface's components
-- is checked first: one given nothing, or not called on the object, is
-- stopped and logged with where it came from.
SOTR_GUARD = {wrapped = setmetatable({}, {__mode = "k"}), blocked = 0, sites = {}, lines = 0}
function sotr_guard_report(what, n, i, why)
  SOTR_GUARD.blocked = SOTR_GUARD.blocked + 1
  local where = "?"
  pcall(function()
    local info = debug.getinfo(3, "Sl")
    if info then where = tostring(info.short_src) .. ":" .. tostring(info.currentline) end
  end)
  local key = what .. "@" .. where
  local seen = SOTR_GUARD.sites[key] or 0
  SOTR_GUARD.sites[key] = seen + 1
  if seen < 2 and SOTR_GUARD.lines < 200 then
    SOTR_GUARD.lines = SOTR_GUARD.lines + 1
    pcall(SotR_Trace, string.format("GUARD: stopped %s (%s; argument %d of %d) at %s", what, why, i, n, where))
  end
end

-- the kinds of value a few calls take, where the game is strict about them
-- (s: text or a number, n: a number, b: true or false), as MK1212 calls them
SOTR_GUARD_SIG = {["ui:SetStateText"] = "s", ["ui:SetTooltipText"] = "s", ["ui:SetState"] = "s",
  ["ui:CreateComponent"] = "ss", ["ui:MoveTo"] = "nn", ["ui:Resize"] = "nn", ["ui:SetOpacity"] = "n",
  ["ui:SetVisible"] = "b", ["ui:SetInteractive"] = "b", ["ui:SetMoveable"] = "b",
  ["game:add_time_trigger"] = "sn", ["game:show_message_event"] = "ssssbn", ["game:show_message_event_located"] = "ssssnnbn",
  ["game:apply_effect_bundle"] = "ssn", ["game:remove_effect_bundle"] = "ss", ["game:apply_effect_bundle_to_region"] = "ssn",
  ["game:remove_effect_bundle_from_region"] = "ss", ["game:treasury_mod"] = "sn", ["game:override_mission_succeeded_status"] = "ssb"}
SOTR_GUARD_KIND = {s = "text", n = "a number", b = "true or false"}

function sotr_guard_fn(what, f)
  local sig = nil
  if SOTR_GUARD_SIG[what] then
    sig = {}
    for i = 1, string.len(SOTR_GUARD_SIG[what]) do sig[i] = string.sub(SOTR_GUARD_SIG[what], i, i) end
  end
  local w = function(self, ...)
    local n = select("#", ...)
    if type(self) ~= "userdata" then sotr_guard_report(what, n, 0, "not called on the object"); return nil end
    for i = 1, n do
      if (select(i, ...)) == nil then sotr_guard_report(what, n, i, "given nothing"); return nil end
    end
    if sig then
      for i, c in ipairs(sig) do
        if i > n then sotr_guard_report(what, n, i, "too few values"); return nil end
        local tv = type((select(i, ...)))
        if not ((c == "s" and (tv == "string" or tv == "number")) or (c == "n" and tv == "number") or (c == "b" and tv == "boolean")) then
          sotr_guard_report(what, n, i, "given " .. tv .. " for " .. SOTR_GUARD_KIND[c]); return nil
        end
      end
    end
    return f(self, ...)
  end
  SOTR_GUARD.wrapped[w] = true
  return w
end

-- the methods of an object's kind, wrapped where they are kept (once each)
function sotr_guard_class(obj, label)
  if type(obj) ~= "userdata" then return 0, "not an object (" .. type(obj) .. ")" end
  local okm, mt = pcall(getmetatable, obj)
  if not okm or type(mt) ~= "table" then return 0, "no metatable" end
  local t, n = rawget(mt, "__index"), 0
  if type(t) ~= "table" then return 0, "its methods are not kept in a table (" .. type(t) .. ")" end
  -- only the kind's own table (never a shared one: the globals, a library)
  if t == _G or t == getfenv(1) or rawget(t, "pairs") or rawget(t, "string") or rawget(t, "print") then
    return 0, "its methods table is a shared one"
  end
  local names = {}
  for k, f in pairs(t) do
    if type(k) == "string" and type(f) == "function" and not SOTR_GUARD.wrapped[f] then table.insert(names, k) end
  end
  for _, k in ipairs(names) do rawset(t, k, sotr_guard_fn(label .. ":" .. k, rawget(t, k))); n = n + 1 end
  return n, "checked"
end

SOTR_UIC_RAW = nil
function sotr_guard_install()
  local env = getfenv(1)
  local out = {}
  local scripting_t = rawget(env, "scripting") or rawget(_G, "scripting")
  local gi = type(scripting_t) == "table" and rawget(scripting_t, "game_interface") or nil
  local okg, ng, wg = pcall(sotr_guard_class, gi, "game")
  table.insert(out, "game interface " .. (okg and (ng .. " " .. tostring(wg)) or ("failed: " .. tostring(ng))))
  local okr, root = pcall(function() return cm:ui_root() end)
  local oku, nu, wu = pcall(sotr_guard_class, okr and root or nil, "ui")
  table.insert(out, "interface " .. (oku and (nu .. " " .. tostring(wu)) or ("failed: " .. tostring(nu))))
  -- UIComponent itself, given anything but a component's address, returns nothing
  local uic = rawget(env, "UIComponent") or rawget(_G, "UIComponent")
  if type(uic) == "function" and not SOTR_GUARD.wrapped[uic] then
    SOTR_UIC_RAW = uic
    local w = function(a, ...)
      if type(a) ~= "userdata" then sotr_guard_report("UIComponent", 1, 1, a == nil and "given nothing" or ("given " .. type(a))); return nil end
      return uic(a, ...)
    end
    SOTR_GUARD.wrapped[w] = true
    if rawget(env, "UIComponent") == uic then rawset(env, "UIComponent", w) end
    if rawget(_G, "UIComponent") == uic then rawset(_G, "UIComponent", w) end
    table.insert(out, "UIComponent checked")
  end
  return table.concat(out, "; ")
end

-- A hidden text, set and read back: when the reader has broken, the text the
-- game receives is empty and so is what comes back.
SOTR_PROBE = {on = false, n = 0, c = nil, why = "not set up"}
function sotr_probe_comp()
  if SOTR_PROBE.c then return SOTR_PROBE.c end
  local root = cm:ui_root()
  local found = root:Find("SotR_Probe")
  if not found then
    root:CreateComponent("SotR_Probe", "UI/new/tx_votes")
    found = root:Find("SotR_Probe")
  end
  local c = UIComponent(found)
  c:SetVisible(false)
  SOTR_PROBE.c = c
  return c
end

-- true: the reader works; false: broken; nil: cannot tell
function sotr_reader_ok()
  if not SOTR_PROBE.on then return nil end
  local ok, res = pcall(function()
    local c = sotr_probe_comp()
    c:SetStateText("p")
    local got = c:GetStateText()
    if got == "p" then return true end
    c:SetStateText("q")
    local got2 = c:GetStateText()
    if got2 == "q" then return true end
    -- 0.8.29: a broken reader hands back whatever is at hand (not only an empty text)
    if got ~= "p" and got2 ~= "q" then return false end
    return nil
  end)
  if not ok then SOTR_PROBE.c = nil; return nil end
  return res
end

function sotr_probe_setup()
  SOTR_PROBE.on = true
  SOTR_PROBE.c = nil
  local a = sotr_reader_ok()
  local b = sotr_reader_ok()
  SOTR_PROBE.on = (a == true and b == true)
  if SOTR_PROBE.on then SOTR_PROBE.why = "on"
  elseif a == false and b == false then
    SOTR_PROBE.why = "off: the reader is already broken (the test text comes back empty)"
    pcall(SotR_Trace, "READER BROKEN at start-up: the test text comes back empty; the last listeners run: " .. sotr_recent_text())
  else SOTR_PROBE.why = "off (the test text did not come back: " .. tostring(a) .. ", " .. tostring(b) .. ")" end
  return SOTR_PROBE.why
end

SOTR_READER_BROKEN = nil       -- where the reader was found broken, this session
SOTR_RECENT = {n = 0}         -- the last 40 listeners run (a ring)
function sotr_recent_add(text)
  local r = SOTR_RECENT
  r.n = r.n + 1
  r[(r.n - 1) % 40 + 1] = text
end
function sotr_recent_text()
  local r, out = SOTR_RECENT, {}
  for k = math.max(1, r.n - 39), r.n do out[#out + 1] = r[(k - 1) % 40 + 1] end
  return table.concat(out, " | ")
end

function sotr_reader_check(when, what)
  if SOTR_READER_BROKEN then return false end
  if sotr_reader_ok() ~= false then return true end
  local where = tostring(when) .. " " .. tostring(what)
  SOTR_READER_BROKEN = where
  pcall(SotR_Trace, "READER BROKEN " .. where .. ": the game's script reader no longer reads what scripts give it. Listeners are skipped from now on so the game does not crash; load your last save.")
  pcall(SotR_Trace, "READER BROKEN: the last listeners run, oldest first: " .. sotr_recent_text())
  pcall(sotr_goods_log, "THE GAME'S SCRIPT READER BROKE " .. where .. "; listeners skipped from now on (see sotr_trace.txt); load your last save")
  return false
end

-- the listeners MK1212's event handler keeps: each checked after it runs (not
-- the mouse's events, which come many a second)
SOTR_LW = setmetatable({}, {__mode = "k"})
SOTR_LW_ERRORS = 0
function sotr_listener_wrap(cb, name, ev)
  if type(cb) ~= "function" or SOTR_LW[cb] then return cb end
  local label = tostring(ev) .. ": " .. tostring(name)
  local each = string.sub(tostring(ev), 1, 9) ~= "Component"
  local w = function(context, ...)
    if SOTR_READER_BROKEN then return end
    sotr_recent_add(label)
    local ok, err = pcall(cb, context, ...)
    if each and SOTR_PROBE.on then sotr_reader_check("after the listener", label) end
    if not ok then
      if SOTR_LW_ERRORS < 40 then
        SOTR_LW_ERRORS = SOTR_LW_ERRORS + 1
        pcall(SotR_Trace, "listener error, " .. label .. ": " .. tostring(err))
      end
      error(err, 0)
    end
  end
  SOTR_LW[w] = true
  return w
end

function sotr_listeners_guard()
  local env = getfenv(1)
  local eh = rawget(env, "__event_handler") or rawget(_G, "__event_handler")
  local cls = rawget(env, "event_handler") or rawget(_G, "event_handler")
  local n, hooked = 0, false
  if type(eh) == "table" and type(eh.listeners) == "table" then
    for _, l in ipairs(eh.listeners) do
      if type(l) == "table" and type(l.callback) == "function" and not SOTR_LW[l.callback] then
        l.callback = sotr_listener_wrap(l.callback, l.name, l.event)
        n = n + 1
      end
    end
  end
  if type(cls) == "table" and type(rawget(cls, "add_listener")) == "function" then
    local orig = rawget(cls, "add_listener")
    if SOTR_LW[orig] then hooked = true
    else
      local hook = function(self, name, ev, cond, cb, persistent)
        return orig(self, name, ev, cond, sotr_listener_wrap(cb, name, ev), persistent)
      end
      SOTR_LW[hook] = true
      rawset(cls, "add_listener", hook)
      hooked = true
    end
  end
  return n, hooked
end

-- the events traced as they start and end (none of these is drawn every frame)
SOTR_EVT_TRACE = {MissionIssued = true, MissionSucceeded = true, MissionFailed = true, MissionCancelled = true,
  MissionNearingExpiry = true, MissionStatusEvent = true, FactionTurnStart = true, FactionTurnEnd = true,
  FactionBeginTurnPhaseNormal = true, FactionRoundStart = true, FactionAboutToEndTurn = true,
  DilemmaChoiceMadeEvent = true, IncidentOccuredEvent = true, DillemaOrIncidentStarted = true, DilemmaIssuedEvent = true,
  ResearchCompleted = true, PendingBattle = true, BattleCompleted = true, CharacterBecomesFactionLeader = true,
  FactionLeaderDeclaresWar = true, FactionLeaderSignsPeaceTreaty = true, GarrisonOccupiedEvent = true,
  SettlementOccupied = true, ShortcutTriggered = true, TimeTrigger = true, UnitDisbanded = true,
  CharacterPerformsOccupationDecisionOccupy = true, CharacterPerformsOccupationDecisionSack = true,
  CharacterPerformsOccupationDecisionLoot = true, CharacterPerformsOccupationDecisionRaze = true,
  FactionReligionConverted = true, FactionVassalized = true, FactionUnvassalized = true}
SOTR_EVT_WRAPPED = setmetatable({}, {__mode = "k"})
SOTR_EVT_DEPTH = 0
SOTR_EVT_WHERE = nil
SOTR_EVT_TT_LINES = 0

-- the table the game calls each event's functions from
function sotr_events_table()
  local env = getfenv(1)
  local tries = {{"_G.events", rawget(_G, "events")}, {"env.events", env.events}}
  pcall(function() tries[#tries + 1] = {"package lua_scripts.events", package.loaded["lua_scripts.events"]} end)
  pcall(function() tries[#tries + 1] = {"package lua_scripts/events", package.loaded["lua_scripts/events"]} end)
  for _, t in ipairs(tries) do
    if type(t[2]) == "table" and type(t[2].MissionIssued) == "table" and type(t[2].FactionTurnStart) == "table" then
      return t[2], t[1]
    end
  end
  return nil, nil
end

-- 0.8.28: every function the game calls for an event: skipped once the
-- reader has broken, the reader checked before and after (not for the mouse's
-- events), and the traced events written as they start and end
function sotr_evt_wrap(ev, f)
  local traced = SOTR_EVT_TRACE[ev] == true
  local mission_ev = string.sub(ev, 1, 7) == "Mission"
  local each = string.sub(ev, 1, 9) ~= "Component"
  local w = function(context, ...)
    if SOTR_READER_BROKEN then return end
    if each and SOTR_PROBE.on and not sotr_reader_check("before the event", ev) then return end
    if each then sotr_recent_add("event " .. ev) end
    local trace = traced
    if ev == "TimeTrigger" then
      local okn, nm = pcall(function() return context.string end)
      trace = not (okn and type(nm) == "string" and (string.sub(nm, 1, 4) == "sotr" or string.sub(nm, 1, 4) == "SotR"))
      if trace and SOTR_EVT_TT_LINES < 300 then
        SOTR_EVT_TT_LINES = SOTR_EVT_TT_LINES + 1
        pcall(SotR_Trace, "event TimeTrigger " .. tostring(okn and nm or "?"))
      end
      trace = false
    elseif traced and not mission_ev then
      local okh, human = pcall(function() return context:faction():is_human() end)
      trace = okh and human == true
    end
    SOTR_EVT_DEPTH = SOTR_EVT_DEPTH + 1
    if trace then
      local what = ""
      if mission_ev then
        pcall(function() what = " " .. tostring(context:mission():mission_record_key()) end)
      end
      pcall(SotR_Trace, string.format("event %s in (%d)%s", ev, SOTR_EVT_DEPTH, what))
    end
    local ok, err = pcall(f, context, ...)
    SOTR_EVT_DEPTH = SOTR_EVT_DEPTH - 1
    if trace then pcall(SotR_Trace, "event " .. ev .. " out") end
    if each and SOTR_PROBE.on then sotr_reader_check("after the event", ev) end
    if not ok then
      if SOTR_LW_ERRORS < 40 then
        SOTR_LW_ERRORS = SOTR_LW_ERRORS + 1
        pcall(SotR_Trace, "event error, " .. ev .. ": " .. tostring(err))
      end
      error(err, 0)
    end
  end
  SOTR_EVT_WRAPPED[w] = true
  return w
end

-- wraps the functions the game calls for every event (once each); run at
-- start-up and at each of the player's turns, for listeners attached since
function sotr_events_guard(why)
  local events, where = sotr_events_table()
  SOTR_EVT_WHERE = where
  if not events then return 0, "the game's event table not found" end
  local n = 0
  for ev, list in pairs(events) do
    if type(ev) == "string" and type(list) == "table" and list ~= events then
      for i = 1, #list do
        local f = list[i]
        if type(f) == "function" and not SOTR_EVT_WRAPPED[f] then
          list[i] = sotr_evt_wrap(ev, f)
          n = n + 1
        end
      end
    end
  end
  -- MK1212's mission handlers, by name, so the trace says which one ran
  local env = getfenv(1)
  for _, name in ipairs({"MissionIssued_Crusades", "MissionIssued_HRE_Factions", "MissionIssued_England", "MissionIssued_Byzantium",
                         "MissionSucceeded_Check_Mission", "MissionSucceeded_England", "MissionSucceeded_France",
                         "MissionFailed_Check_Mission", "MissionFailed_Crusades", "MissionFailed_England", "MissionFailed_France",
                         "MissionFailed_Jerusalem"}) do
    local orig = env[name]
    if type(orig) == "function" and not SOTR_EVT_WRAPPED[orig] then
      local w = function(context, ...)
        pcall(SotR_Trace, "handler " .. name)
        return orig(context, ...)
      end
      SOTR_EVT_WRAPPED[w] = true
      env[name] = w
    end
  end
  return n, where
end

SOTR_LCS_ENV = nil
function sotr_last_char_guard()
  if SOTR_LAST_CHAR_GUARDED then return 0, "" end
  SOTR_LAST_CHAR_GUARDED = true
  -- MK1212's scripts and this one share one environment (this script is part
  -- of mk1212_common.lua); MK1212's listeners call these functions by name in it
  local env = getfenv(1)
  SOTR_LCS_ENV = (env == _G) and "_G" or "MK1212's script environment"
  local n, missing = 0, {}
  local function wrap(name, make)
    local orig = env[name]
    if type(orig) ~= "function" then missing[#missing + 1] = name return end
    env[name] = make(orig)
    n = n + 1
  end
  -- on selection: the character's number, before MK1212 keeps the character
  for _, name in ipairs({"CharacterSelected_Global", "CharacterSelected_Pope_UI"}) do
    wrap(name, function(orig)
      return function(context, ...)
        pcall(function() SOTR_LAST_CHAR_CQI = context:character():command_queue_index() end)
        return orig(context, ...)
      end
    end)
  end
  -- every handler that reads the kept character later
  for _, name in ipairs({"Check_Last_Character_Force", "OnComponentMouseOn_Population_UI", "OnComponentLClickUp_Population_UI",
                         "TimeTrigger_Population_UI", "ShortcutTriggered_Population_UI", "OnComponentMouseOn_Pope_UI",
                         "OnComponentLClickUp_Pope_UI", "TimeTrigger_Pope_UI", "UnitDisbanded_Pope_UI", "TimeTrigger_Nicknames"}) do
    wrap(name, function(orig)
      return function(context, ...)
        if LAST_CHARACTER_SELECTED ~= nil and not SotR_Fresh_Last_Character() then
          -- gone: what would read it is skipped; anything else runs, its errors caught
          if context == nil or sotr_lcs_needs(context) then return end
          pcall(orig, context, ...)
          return
        end
        return orig(context, ...)
      end
    end)
  end
  return n, table.concat(missing, ", ")
end

-- 0.8.17: the game sends no event when a character stops moving, so a
-- merchant's arrival at a trade node was seen only when he was deselected
-- (the goods seemed to come a turn late). While one of your merchants is
-- selected, his position is read each second.
function sotr_mpoll_arm()
  if SOTR_MPOLL_ARMED then return end
  SOTR_MPOLL_ARMED = true
  pcall(function() cm:add_time_trigger("SotRMPoll", 1.0) end)
end

function sotr_mpoll()
  SOTR_MPOLL_ARMED = false
  local cqi = SOTR_MTAG_CQI
  if not cqi then SOTR_MPOLL_POS = nil return end
  local pos = nil
  pcall(function()
    local c = cm:model():character_for_command_queue_index(cqi)
    if c and not c:is_null_interface() then pos = c:logical_position_x() .. "," .. c:logical_position_y() end
  end)
  if not pos then return end
  if SOTR_MPOLL_POS and pos ~= SOTR_MPOLL_POS then
    SOTR_MPOLL_POS = pos
    local ok, err = pcall(sotr_node_arrivals)
    if not ok then pcall(sotr_market_log, "node check failed: " .. tostring(err)) end
    pcall(sotr_mtag_draw)
  end
  SOTR_MPOLL_POS = pos
  sotr_mpoll_arm()
end
SOTR_MTAG_NAMES = {"CharacterInfoPopup", "character_info_panel", "character_details_panel", "info_panel_holder"}

function sotr_mtag_hide()
  SOTR_MTAG_CQI = nil
  local m = cm:ui_root():Find("SotR_Merch_Tag")
  if m then UIComponent(m):SetVisible(false) end
end

function sotr_mtag_rect(c)
  local ok, x, y = pcall(function() return c:Position() end)
  local okb, w, h = pcall(function() return c:Bounds() end)
  if ok and okb and type(x) == "number" and type(y) == "number" and type(w) == "number" and type(h) == "number" then
    return x, y, w, h
  end
end

function sotr_mtag_anchor(root)
  for _, id in ipairs(SOTR_MTAG_NAMES) do
    local okf, f = pcall(function() return root:Find(id) end)
    if okf and f then
      local c = UIComponent(f)
      local okv, vis = pcall(function() return c:Visible() end)
      local x, y, w, h = sotr_mtag_rect(c)
      if okv and vis and x and x < 200 and y > 300 and w >= 150 and h >= 100 then return x, y, w, h, id end
    end
  end
  return nil   -- 0.8.21: no walk through the interface
end

-- What the merchant with this command queue index is doing now.
function sotr_mtag_info(cqi)
  local me = cm:get_local_faction()
  local ch = nil
  local list = cm:model():world():faction_by_key(me):character_list()
  for i = 0, list:num_items() - 1 do
    local c = list:item_at(i)
    if c:command_queue_index() == cqi then ch = c break end
  end
  if not ch or not ch:character_type("champion") then return nil end
  local px, py = ch:logical_position_x(), ch:logical_position_y()
  local d = SOTR_GOODS and SOTR_GOODS[me]
  local nd = sotr_node_at(px, py, me)
  if nd then
    -- 0.8.30: what he brings himself, with his title (0.8.29 showed the realm's total of the good)
    local mine = nil
    for _, m in ipairs(d and d.merchants or {}) do if m.cqi == cqi and m.kind == "node" and m.node == nd.key then mine = m end end
    local lvl, turns = sotr_caravan_level(cqi)
    local parts, icon = {}, nil
    for good, amount in pairs(nd.goods) do
      icon = icon or good
      local got = mine and mine.yield and mine.yield[good] or amount * (1 + SOTR_CARAVAN_BONUS * lvl)
      table.insert(parts, string.format("%s %d a turn", SOTR_GOODS_NAMES[good] or good, math.floor(got + 0.5)))
    end
    table.sort(parts)
    return {icon = icon, text = nd.name .. ": " .. table.concat(parts, ", "),
      tip = nd.name .. "||While he stays here, the realm takes in the node's goods every turn (30 a turn, shared with any other merchant here). They land at your capital as your own; what the realm does not use is sold to your trading partners. Of the slaves your buildings do not need, half join the realm's slaves and half are sold."
        .. string.char(10) .. string.char(10) .. sotr_caravan_words(lvl, turns)}
  end
  for _, m in ipairs(d and d.merchants or {}) do
    if m.cqi == cqi and m.target then
      local where = sotr_region_title(m.region) .. " (" .. sotr_faction_title(m.target) .. ")"
      local words = {mission = "trade mission", contract = "caravan contract", war = "at war: no trade",
                     no_route = "no partner in common", no_stance = "choose Trade Mission"}
      if words[m.kind] then
        return {text = where .. ": " .. words[m.kind],
          tip = "Merchant||In a trading partner's capital, set to Trade Mission, he holds a trade mission: your realm buys that partner's spare goods before anyone else. In the capital of a realm you do not trade with, he opens a caravan contract through a partner you both trade with."}
      end
    end
  end
  local near, dist = sotr_node_nearest(px, py, me)
  local nn = near and SOTR_NODE_BY_KEY[near]
  return {text = nn and string.format("No trade here: %s is %d further", nn.name,
      math.max(1, math.floor((dist or 0) - (nn.reach or SOTR_NODE_REACH) + 0.5))) or "No trade here",
    tip = "Merchant||Send him to a trading partner's capital (set to Trade Mission), or to a trade node at the edge of the map, marked while he is selected."}
end

function sotr_mtag_draw()
  local cqi = SOTR_MTAG_CQI
  local root = cm:ui_root()
  local m = root:Find("SotR_Merch_Tag")
  if not cqi then if m then UIComponent(m):SetVisible(false) end return end
  local okinfo, info = pcall(sotr_mtag_info, cqi)
  if not okinfo or not info then if m then UIComponent(m):SetVisible(false) end return end
  local clvl, cturns = sotr_caravan_level(cqi)   -- 1.0.1: his title, shown above the plaque
  local x, y, w, h, via = sotr_mtag_anchor(root)
  if not x then
    if m then UIComponent(m):SetVisible(false) end
    if SOTR_MTAG_LOGGED < 3 then
      SOTR_MTAG_LOGGED = SOTR_MTAG_LOGGED + 1
      sotr_market_log("merchant plaque: no character details found at the bottom left; not shown (" .. info.text .. ")")
    end
    return
  end
  if not m then
    root:CreateComponent("SotR_Merch_Tag", "UI/campaign ui/script_dummy")
    m = root:Find("SotR_Merch_Tag")
  end
  m = UIComponent(m)
  m:DestroyChildren()
  local px, py = x + math.max(0, math.floor((w - 360) / 2)), y - 46
  sotr_ui_piece(m, "SotR_Merch_Tag_p", "plate2", px, py, 360, 50, info.tip)
  local tx = px + 22
  if info.icon then
    pcall(sotr_shape, m, "SotR_Merch_Tag_i", "sotr_res_" .. info.icon, px + 18, py + 13)
    tx = px + 46
  end
  local text = sotr_ui_fit("light", info.text, px + 340 - tx)
  sotr_ui_text(m, "SotR_Merch_Tag_t", "light", text, tx, py + 15, px + 340 - tx, nil, info.tip)
  if (clvl or 0) > 0 then
    local ctip = SOTR_CARAVAN_NAMES[clvl] .. "||" .. sotr_caravan_words(clvl, cturns)
    sotr_ui_piece(m, "SotR_Merch_Tag_c", "plate2", px, py - 42, 360, 50, ctip)
    sotr_ui_text(m, "SotR_Merch_Tag_ct", "light", string.format("%s: +%d%% of a node's goods", SOTR_CARAVAN_NAMES[clvl],
      math.floor(clvl * SOTR_CARAVAN_BONUS * 100 + 0.5)), px + 22, py - 27, 316, "center", ctip)
  end
  m:SetVisible(true)
  if SOTR_MTAG_LOGGED < 3 then
    SOTR_MTAG_LOGGED = SOTR_MTAG_LOGGED + 1
    sotr_market_log(string.format("merchant plaque at %d,%d over %s (%d,%d %dx%d): %s", px, py, tostring(via), x, y, w, h, info.text))
  end
end

function SotR_Merch_Tag_Add_Listeners()
  local events = {
    {"CharacterSelected", function(context)
      pcall(function() SOTR_LAST_CHAR_CQI = context:character():command_queue_index() end)
      pcall(function()
        local c = context:character()
        if c:character_type("champion") and c:faction():name() == cm:get_local_faction() then
          SOTR_MTAG_CQI = c:command_queue_index()
          SOTR_MPOLL_POS = nil
          cm:add_time_trigger("sotr_mtag", 0.4)
          sotr_mpoll_arm()
        else
          sotr_mtag_hide()
        end
      end)
    end},
    {"CharacterDeselected", function(context) pcall(sotr_mtag_hide) end},
    {"SettlementSelected", function(context) pcall(sotr_mtag_hide) end},
    -- selecting a character opens the units panel at once: the plaque is
    -- drawn again then; any other panel hides it
    {"PanelOpenedCampaign", function(context)
      if context.string == "units_panel" then
        if SOTR_MTAG_CQI then pcall(function() cm:add_time_trigger("sotr_mtag", 0.3) end) end
      else
        pcall(sotr_mtag_hide)
      end
    end},
    {"PanelClosedCampaign", function(context)
      if context.string == "units_panel" then pcall(sotr_mtag_hide) end
    end},
    {"FactionTurnEnd", function(context) pcall(sotr_mtag_hide) end},
    {"TimeTrigger", function(context)
      if context.string == "SotRMPoll" then pcall(sotr_mpoll) return end
      if context.string == "sotr_mtag" or (context.string == "sotr_node_check" and SOTR_MTAG_CQI) then
        local ok, err = pcall(sotr_mtag_draw)
        if not ok then pcall(sotr_market_log, "merchant plaque failed: " .. tostring(err)) end
      end
    end},
  }
  for _, e in ipairs(events) do
    pcall(function() cm:add_listener("SotR_MTag_" .. e[1], e[1], true, e[2], true) end)
  end
end


function SotR_Market_Add_Listeners()
  local events = {
    {"ComponentLClickUp", function(context) pcall(SotR_Market_Clicked, context) end},
    {"PanelOpenedCampaign", function(context)
      pcall(SotR_Trace, "panel opened: " .. tostring(context.string))
      pcall(sotr_market_close)
      pcall(function() cm:add_time_trigger("sotr_hide_bundles", 0.1) end)
    end},
    {"SettlementSelected", function(context) pcall(SotR_Trace, "settlement selected"); pcall(sotr_node_markers_hide) end},
    {"MapIconMoved", function(context) pcall(function() cm:add_time_trigger("sotr_node_check", 0.5) end) end},
    {"CharacterDeselected", function(context) pcall(function() cm:add_time_trigger("sotr_node_check", 0.3) end) end},
    {"PanelClosedCampaign", function(context)
      pcall(SotR_Trace, "panel closed: " .. tostring(context.string))
      pcall(function() cm:add_time_trigger("sotr_hide_bundles", 0.1) end)
    end},
    {"FactionTurnStart", function(context)
      local ok, human = pcall(function() return context:faction():is_human() end)
      if ok and human then pcall(function() cm:add_time_trigger("sotr_hide_bundles", 1.0) end) end
    end},
    {"CharacterSelected", function(context)
      pcall(SotR_Trace, "character selected")
      pcall(function() cm:add_time_trigger("sotr_node_check", 0.3) end)
      -- 0.7.9: trade nodes are marked while one of the player's merchants is selected
      pcall(function()
        local c = context:character()
        if c:character_type("champion") and c:faction():name() == cm:get_local_faction() then
          sotr_node_anchors(); sotr_node_markers()
        else
          sotr_node_markers_hide()
        end
      end)
      -- 0.7.8: where the selected character stands, for placing trade nodes
      pcall(function()
        local c = context:character()
        local dx, dy = "?", "?"
        pcall(function() dx, dy = c:display_position_x(), c:display_position_y() end)
        sotr_market_log(string.format("selected character at logical %d,%d (display %s,%s)",
          c:logical_position_x(), c:logical_position_y(), tostring(dx), tostring(dy)))
      end)
    end},
    {"FactionTurnEnd", function(context)
      local ok, human = pcall(function() return context:faction():is_human() end)
      if ok and human then pcall(sotr_market_close) end
    end},
    {"TimeTrigger", function(context) pcall(SotR_Market_Timer, context) end},
    {"ComponentMouseOn", function(context)
      if context.string == "SotR_Market_Button" then
        pcall(function() UIComponent(context.component):SetTooltipText(SOTR_MARKET_TIP) end)
      elseif string.find(context.string, "_recruitable") then
        local unit = string.gsub(context.string, "_recruitable", "")
        local cost = SOTR_SLAVE_UNITS and SOTR_SLAVE_UNITS[unit]
        if cost then
          pcall(SotR_Trace, "tooltip of " .. tostring(context.string))
          pcall(function()
            local c = UIComponent(context.component)
            local old = string.gsub(c:GetTooltipText(), "\n\nRecruited from slaves:.*$", "")
            local have = sotr_slaves_realm(cm:model():world():faction_by_key(cm:get_local_faction()))
            c:SetTooltipText(old .. string.format("\n\nRecruited from slaves: costs %d; the realm has %d.", cost, math.floor(have)))
          end)
        end
      end
    end},
    {"GovernorshipTaxRateChanged", function(context)
      if SOTR_TAX_EVENT_LOGGED then return end
      SOTR_TAX_EVENT_LOGGED = true
      local found = {}
      for _, m in ipairs({"tax_level", "tax_rate", "faction", "garrison_residence", "region", "province"}) do
        local ok, v = pcall(function() return context[m](context) end)
        if ok and v ~= nil then table.insert(found, m .. "=" .. tostring(v)) end
      end
      pcall(sotr_goods_log, "tax slider moved; the event carries: " .. table.concat(found, ", "))
    end},
    {"UnitTrained", function(context)
      pcall(sotr_slave_unit_trained, context:unit())
    end},
  }
  for _, e in ipairs(events) do
    local ok, err = pcall(function() cm:add_listener("SotR_Market_" .. e[1], e[1], true, e[2], true) end)
    if not ok then sotr_market_log("listener " .. e[1] .. " failed: " .. tostring(err)) end
  end
  pcall(SotR_Merch_Tag_Add_Listeners)   -- 0.8.16
  -- MK1212 adds these listeners during the first tick, after that event has
  -- fired, so the start-up work runs from a short timer instead.
  local ok, err = pcall(function() cm:add_time_trigger("sotr_init", 0.5) end)
  if not ok then sotr_market_log("timer failed: " .. tostring(err)) end
end

-- One-off: which drawing functions the engine offers scripts (for styling).
function sotr_ui_probe()
  local root = cm:ui_root()
  local found, missing = {}, {}
  for _, name in ipairs({"SetImage", "SetImagePath", "GetImagePath", "SetOpacity", "SetAlpha", "SetColour", "SetColor",
                         "SetTextColour", "SetCanResizeHeight", "SetCanResizeWidth", "CopyComponent", "Width", "Height",
                         "SetDockingPoint", "SetDockOffset", "ImageCount", "SetImageRotation", "ShaderTechniqueSet",
                         "SetStateColour", "TextDimensions", "Highlight", "SetTooltipText", "LockPriority", "PropagatePriority"}) do
    local ok, v = pcall(function() return root[name] end)
    if ok and v ~= nil then table.insert(found, name) else table.insert(missing, name) end
  end
  sotr_market_log("ui probe: has " .. table.concat(found, ",") .. "; lacks " .. table.concat(missing, ","))
end

function SotR_Market_Timer(context)
  if string.sub(tostring(context.string), 1, 5) == "sotr_" then pcall(SotR_Trace, "timer " .. tostring(context.string)) end
  if context.string == "sotr_init" then
    if SOTR_INIT_DONE then return end
    SOTR_INIT_DONE = true
    pcall(sotr_gw_self_test)
    local ok, err = pcall(SotR_Goods_Load)
    if not ok then sotr_market_log("goods on load failed: " .. tostring(err)) end
    local ok2, err2 = pcall(sotr_market_button)
    if not ok2 then sotr_market_log("button failed: " .. tostring(err2)) end
    pcall(function() cm:add_time_trigger("sotr_hide_bundles", 3.0) end)
    pcall(function() cm:add_time_trigger("sotr_hide_loop", 5.0) end)
    local okh, errh = pcall(sotr_slaves_hook)
    if not okh then sotr_market_log("slaves hook failed: " .. tostring(errh)) end
    pcall(sotr_ui_probe)
  elseif context.string == "sotr_hide_bundles" then
    pcall(sotr_hide_bundles, "panel")
  elseif context.string == "sotr_hide_loop" then
    -- the game rebuilds the top bar's list from time to time (0.4.23)
    -- 0.7.8: no longer repeated every 2 seconds (a suspect for clicks going
    -- unanswered); the icons are hidden again when panels open or close and
    -- at the start of each turn instead.
    pcall(sotr_hide_bundles, "loop")
  elseif context.string == "sotr_node_check" then
    local ok, err = pcall(sotr_node_arrivals)
    if not ok then sotr_goods_log("trade node check failed: " .. tostring(err)) end
  elseif context.string == "sotr_market_redraw" then
    -- clicks redraw here, a moment later: destroying the component that was
    -- just clicked inside its own click event leaves the list deaf to clicks
    local pending = SOTR_MARKET_PENDING
    SOTR_MARKET_PENDING = nil
    if not SOTR_MARKET_OPEN then return end
    if pending == "refresh" then pcall(sotr_market_refresh)
    elseif pending == "prices" then pcall(sotr_market_draw_prices) end
  end
end

-- The game shows every faction bonus in the top bar's effect list; the surplus
-- bonuses belong in the market panel, so their icons there are hidden. Only
-- that list is touched, found by name: no walk through the whole interface.
SOTR_HIDE_LOGGED = 0

function sotr_hide_bundles(why)
  local root = cm:ui_root()
  local list = root:Find("global_effect_list")
  if not list then
    if SOTR_HIDE_LOGGED < 6 then SOTR_HIDE_LOGGED = SOTR_HIDE_LOGGED + 1; sotr_market_log("no top-bar effect list yet (" .. why .. ")") end
    return
  end
  list = UIComponent(list)
  local hidden, seen = 0, 0
  local slots, keep = {}, {}
  for i = 0, list:ChildCount() - 1 do
    local child = UIComponent(list:Find(i))
    local id = tostring(child:Id())
    seen = seen + 1
    local cx, cy = child:Position()
    table.insert(slots, {cx, cy})
    if string.sub(id, 1, 18) == "sotr_bundle_goods_" or string.sub(id, 1, 22) == "sotr_bundle_trade_mod_"
       or string.sub(id, 1, 17) == "sotr_bundle_tmod_" then
      if child:Visible() then child:SetVisible(false) end
      hidden = hidden + 1
    elseif child:Visible() then
      table.insert(keep, {child, cx})
    end
  end
  -- the list keeps the hidden icons' places, so move the others into the first ones
  table.sort(slots, function(a, b) return a[1] < b[1] end)
  table.sort(keep, function(a, b) return a[2] < b[2] end)
  local moved = 0
  for k, entry in ipairs(keep) do
    local slot = slots[k]
    local cx, cy = entry[1]:Position()
    if slot and (cx ~= slot[1] or cy ~= slot[2]) then
      pcall(function() sotr_move(entry[1], slot[1], slot[2]) end)
      moved = moved + 1
    end
  end
  local w0, w1 = #slots, moved
  pcall(SotR_Trace, string.format("top bar tidied: %d icons, %d hidden, %d moved", seen, hidden, moved))
  if SOTR_HIDE_LOGGED < 6 then
    SOTR_HIDE_LOGGED = SOTR_HIDE_LOGGED + 1
    sotr_market_log(string.format("top bar (%s): %d icons, %d surplus icons hidden, %d moved into the freed places", why, seen, hidden, moved))
  end
end
'''



ESTATES_LUA = r'''
-- ---------------------------------------------------------------------------
-- State of the Realm 0.8.0: province estates. Each province (one settlement in
-- MK1212) has ten estate slots beside the settlement's ten: religious, guild,
-- two of infrastructure, a special resource, coastal slots on a coast and
-- farmland. Estates are kept here, not by the engine: each tier is an effect
-- bundle on the region, its goods join the goods model, its wealth reaches the
-- treasury at the land-tax share, and MK1212's population script counts the
-- growth of the building each tier stands for.
SOTR_EST = SOTR_EST or {}         -- region -> slot -> {c = chain, t = tier built, b = tier building, n = turns left, p = paid}
SOTR_EST_ON = SOTR_EST_ON or {}   -- region -> "bundle,bundle" applied (saved)
SOTR_EST_INCOME = {}              -- faction -> {wealth} last turn (not saved)
SOTR_BANK_CACHE = {}              -- 0.8.18: faction -> {turn, tier} of its best Banking House
SOTR_BANK_APPLIED = {}            -- 0.8.18: faction -> the realm bundle's tier this session (not saved)
SOTR_EST_OPEN = false
SOTR_EST_REGION = nil             -- the province shown in the panel
SOTR_EST_SEL = nil                -- the slot selected in the panel
SOTR_EST_PENDING = false
SOTR_EST_SLOT_NAMES = {religious = "Religious", guild = "Guild", infra = "Infrastructure", special = "Special resource",
                       coastal = "Coastal", farm = "Farmland"}
SOTR_EST_ROMAN = {"I", "II", "III", "IV"}

function sotr_est_log(text) pcall(sotr_goods_log, "estates: " .. text) end

-- The province's slots in order: the fixed five, its coastal slots, then farmland.
function sotr_est_layout(region_name)
  local info = SOTR_EST_REGIONS[region_name] or {z = "W", c = 0}
  local list = {}
  for _, s in ipairs(SOTR_EST_FIXED) do table.insert(list, s) end
  for i = 1, (info.c or 0) do table.insert(list, "coastal") end
  while #list < SOTR_EST_TOTAL do table.insert(list, "farm") end
  return list
end

-- 1.0.1: when a province's slots change (Verona became coastal), an estate in
-- a slot of another kind moves to a free slot of its own kind, if there is one.
function sotr_est_fit_layouts()
  local moves = {}
  for r, slots in pairs(SOTR_EST) do
    local layout = sotr_est_layout(r)
    local taken = {}
    for idx, _ in pairs(slots) do taken[idx] = true end
    for idx, s in pairs(slots) do
      local c = SOTR_EST_CHAINS[s.c]
      local want = c and c.slot
      if want and layout[idx] and layout[idx] ~= want then
        for j, kind in ipairs(layout) do
          if kind == want and not taken[j] then
            taken[j] = true; taken[idx] = nil
            table.insert(moves, {r, idx, j})
            break
          end
        end
      end
    end
  end
  for _, m in ipairs(moves) do
    local slots = SOTR_EST[m[1]]
    slots[m[3]], slots[m[2]] = slots[m[2]], nil
  end
  if #moves > 0 then sotr_est_log(string.format("%d estates moved to slots of their own kind", #moves)) end
  return #moves
end

function sotr_est_muslim(faction)
  local ok, rel = pcall(function() return faction:state_religion() end)
  return ok and SOTR_GOODS_MUSLIM ~= nil and SOTR_GOODS_MUSLIM[rel] ~= nil
end

-- 0.8.19 and 0.8.20: one Banking House and one Explorers' Guild per realm.
-- True when the realm already has one (built, being built or damaged) in
-- another of its provinces.
SOTR_ONE_PER_REALM = {guild_banking = true, guild_explorers = true}
function sotr_chain_elsewhere(faction, region_name, chain)
  if not faction then return false end
  local found = false
  pcall(function()
    local regions = faction:region_list()
    for i = 0, regions:num_items() - 1 do
      local r = regions:item_at(i):name()
      if r ~= region_name then
        for _, s in pairs(SOTR_EST[r] or {}) do
          if s.c == chain or s.nc == chain then found = true end
        end
      end
    end
  end)
  return found
end
function sotr_bank_elsewhere(faction, region_name)
  return SOTR_BANK ~= nil and sotr_chain_elsewhere(faction, region_name, SOTR_BANK.chain)
end

function sotr_est_allowed(key, region_name, faction, slot_type)
  local c = SOTR_EST_CHAINS[key]
  if not c or c.slot ~= slot_type then return false end
  if SOTR_ONE_PER_REALM[key] and sotr_chain_elsewhere(faction, region_name, key) then return false end   -- 0.8.19, 0.8.20
  local info = SOTR_EST_REGIONS[region_name] or {z = "W", c = 0}
  if c.coastal and (info.c or 0) == 0 then return false end
  if c.muslim ~= nil and faction and c.muslim ~= sotr_est_muslim(faction) then return false end
  if c.zones or c.res then
    if not ((c.zones and c.zones[info.z]) or (c.res and info.r and c.res[info.r])) then return false end
  end
  return true
end

-- The active tiers of a region's estates: {chain, tier} pairs.
-- 0.8.6: money out of a treasury. cm:treasury_mod ignores any amount of 0 or
-- less (MK1212 found this in the game's code, for its College of Cardinals),
-- so every charge since 0.8.0 was silently skipped. The treasury is a 32-bit
-- whole number that wraps round, so positive amounts adding up to 2^32 minus
-- the cost leave it exactly the cost lower; MK1212's own function does this
-- and is used when it is there, else the same steps here.
function sotr_treasury_add(faction_name, amount)
  amount = math.floor(amount or 0)
  if amount > 0 then return pcall(function() cm:treasury_mod(faction_name, amount) end) end
  if amount == 0 then return true end
  local cost = -amount
  if cost >= 1073741824 then return false end
  if type(Charge_Treasury_Pope_College) == "function" then
    return pcall(Charge_Treasury_Pope_College, faction_name, cost)
  end
  return pcall(function()
    local blocks = math.floor(cost / 65536)
    local remainder = cost - (blocks * 65536)
    cm:treasury_mod(faction_name, 1073741824)
    cm:treasury_mod(faction_name, 1073741824)
    cm:treasury_mod(faction_name, 1073741824)
    cm:treasury_mod(faction_name, 65536 * (16383 - blocks))
    cm:treasury_mod(faction_name, 65536 - remainder)
  end)
end

-- 0.8.6: a change of the treasury by the realm's economy (trade, land tax).
-- Gains are paid in full. A charge never takes more than half of what is in
-- the treasury in one turn, and nothing from an empty one, so no realm is
-- bankrupted by a single turn's trade. Returns the change made.
SOTR_CHARGE_CAP = 0.5
function sotr_treasury_charge(faction_name, amount)
  amount = math.floor(amount or 0)
  if amount >= 0 then
    if amount > 0 then sotr_treasury_add(faction_name, amount) end
    return amount
  end
  local have = sotr_est_treasury(faction_name)
  local cost = math.min(-amount, math.floor(math.max(0, have) * SOTR_CHARGE_CAP))
  if cost <= 0 then return 0 end
  if sotr_treasury_add(faction_name, -cost) then return -cost end
  return 0
end

-- 0.8.6: raiding. An army in raiding stance in a province (anyone's, the
-- owner's own included) halves what its estates make while it stays, and each
-- turn it is there it damages up to two of them; a damaged estate makes and
-- gives nothing until it is repaired (a quarter of its tier's cost, at once).
SOTR_EST_RAIDED = {}        -- region -> raiding faction, this round (not saved)
SOTR_EST_RAID_ROUND = -1
SOTR_EST_RAID_DAMAGE = 2
-- 0.8.25 and 0.8.26: the order raiders damage estates in, lowest first: every
-- other estate, then the Lighthouse & Coastal Watch, then the Watchtowers
SOTR_EST_RAID_LAST = {lighthouse = 1, watch = 2}
SOTR_EST_RAID_OUTPUT = 0.5

SOTR_EST_RAID_FORCES = {}

local function sotr_est_is_raid(stance)
  if stance == 3 then return true end    -- the game's raiding stance (MK1212's population script reads it so)
  return type(stance) == "string" and string.find(string.upper(stance), "RAID") ~= nil
end

-- Which regions are being raided now. MK1212 already keeps a list of every
-- general in raiding stance and the region he raids (for its population
-- losses), updated the moment a stance changes; that list is read every time.
-- Each round the armies' own stances are read as well, in case.
function sotr_est_scan_raids(force)
  local okr, round = pcall(function() return cm:model():turn_number() end)
  if force or not (okr and round == SOTR_EST_RAID_ROUND) then
    SOTR_EST_RAID_ROUND = okr and round or -1
    SOTR_EST_RAID_FORCES = {}
    local factions = cm:model():world():faction_list()
    for i = 0, factions:num_items() - 1 do
      local f = factions:item_at(i)
      pcall(function()
        local forces = f:military_force_list()
        for k = 0, forces:num_items() - 1 do
          local mf = forces:item_at(k)
          local okst, stance = pcall(function() return mf:active_stance() end)
          if okst and sotr_est_is_raid(stance) then
            local okg, rn = pcall(function()
              local ch = mf:general_character()
              if ch:has_region() then return ch:region():name() end
            end)
            if okg and rn then SOTR_EST_RAID_FORCES[rn] = f:name() end
          end
        end
      end)
    end
  end
  SOTR_EST_RAIDED = {}
  for rn, fn in pairs(SOTR_EST_RAID_FORCES) do SOTR_EST_RAIDED[rn] = fn end
  if type(POPULATION_REGIONS_CHARACTERS_RAIDING) == "table" then
    for cqi, rn in pairs(POPULATION_REGIONS_CHARACTERS_RAIDING) do
      local ok, fn = pcall(function()
        local ch = cm:model():character_for_command_queue_index(tonumber(cqi))
        if ch and not ch:is_null_interface() and ch:has_region() and ch:region():name() == rn then return ch:faction():name() end
      end)
      if ok and fn then SOTR_EST_RAIDED[rn] = fn end
    end
  end
end

function sotr_est_repair_cost(s)
  local c = SOTR_EST_CHAINS[s.c]
  if not c or (s.t or 0) == 0 then return 0 end
  return math.floor((c.cost[s.t] or 0) / 40 + 0.5) * 10
end

function sotr_est_active(region_name)
  local out = {}
  for _, s in pairs(SOTR_EST[region_name] or {}) do
    if (s.t or 0) > 0 and SOTR_EST_CHAINS[s.c] and (s.x or 0) == 0 then table.insert(out, {s.c, s.t}) end
  end
  return out
end

-- Goods a region's estates make in a turn.
function sotr_est_goods(region_name)
  local out = nil
  local factor = SOTR_EST_RAIDED[region_name] and SOTR_EST_RAID_OUTPUT or 1
  for _, a in ipairs(sotr_est_active(region_name)) do
    for good, n in pairs(SOTR_EST_CHAINS[a[1]].goods[a[2]] or {}) do
      out = out or {}
      out[good] = (out[good] or 0) + math.floor(n * factor)
    end
  end
  return out
end

-- The settlement buildings whose population growth the estates stand for
-- (read by MK1212's population script).
function SotR_Estates_Sources(region_name)
  local out = {}
  for _, a in ipairs(sotr_est_active(region_name)) do
    local src = SOTR_EST_CHAINS[a[1]].src
    if src and src[a[2]] then table.insert(out, src[a[2]]) end
  end
  return out
end

-- Effect bundles: one per chain and tier, with a copy for two to five of them.
function sotr_est_bundles(region_name)
  local count = {}
  for _, a in ipairs(sotr_est_active(region_name)) do
    local k = a[1] .. "_" .. a[2]
    count[k] = (count[k] or 0) + 1
  end
  local want = {}
  for k, n in pairs(count) do
    want["sotr_bundle_estate_" .. k .. (n > 1 and ("x" .. math.min(n, 5)) or "")] = true
  end
  return want
end

function sotr_est_apply(region_name)
  local call = sotr_region_call_global and sotr_region_call_global()
  if not call then return end
  local want = sotr_est_bundles(region_name)
  local have = {}
  for b in string.gmatch(SOTR_EST_ON[region_name] or "", "[^,]+") do have[b] = true end
  for b, _ in pairs(have) do
    if not want[b] then pcall(call.remove, call.obj, b, region_name) end
  end
  local list = {}
  for b, _ in pairs(want) do
    pcall(call.apply, call.obj, b, region_name, 0)   -- again each turn: occupation can strip region bundles
    table.insert(list, b)
  end
  table.sort(list)
  SOTR_EST_ON[region_name] = table.concat(list, ",")
end

function sotr_est_treasury(faction_name)
  local ok, v = pcall(function() return cm:model():world():faction_by_key(faction_name):treasury() end)
  return ok and tonumber(v) or 0
end

-- Starts building tier `tier` of chain `key` in slot `idx`; pays for it at
-- once (0.8.6: through the wrap-round charge; 0.8.0 to 0.8.5 never took the
-- money, because the game ignores a negative treasury change).
function sotr_est_start(region_name, idx, key, tier, faction_name)
  local c = SOTR_EST_CHAINS[key]
  if not c or not c.cost[tier] then return false end
  if not sotr_est_town_ok(region_name, key, tier) then return false end   -- 0.8.16
  if sotr_est_slot_shut and sotr_est_slot_shut(region_name, idx) then return false end   -- 0.8.14
  local cost = c.cost[tier]
  if sotr_est_treasury(faction_name) < cost then return false end
  local ok = sotr_treasury_add(faction_name, -cost)
  if not ok then return false end
  SOTR_EST[region_name] = SOTR_EST[region_name] or {}
  local s = SOTR_EST[region_name][idx]
  if not s then
    s = {c = key, t = 0}
    SOTR_EST[region_name][idx] = s
  elseif s.c ~= key then
    -- 0.8.10: a branch (a Farm becoming Cattle Pasture II): the Farm stands
    -- and works until the branch is finished; 0.8.12: a conversion (the same
    -- tier) likewise
    if (s.t or 0) > 0 then s.nc = key else s.c = key end
  end
  s.dm = nil
  s.b, s.n = tier, c.turns[tier] or 1
  s.p, s.f = cost, faction_name
  local okr, round = pcall(function() return cm:model():turn_number() end)
  s.r = okr and round or 0
  return true
end

-- 0.8.10: the choices for the next tier of a built estate: its own next tier,
-- or, where the chain branches (a Farm, Wheat Fields), each branch's.
function sotr_est_next(key, tier)
  local branches = SOTR_EST_TREE and SOTR_EST_TREE[key .. ":" .. tier]
  if branches then return branches end
  return {key}
end

-- 0.8.10: the settlement panel's construction and demolition sounds are the
-- engine's own and their names are not in the mod's files; once known they go
-- here (cm:play_sound plays a sound by name, as MK1212's cutscenes do).
-- 0.8.12: the names, found in the game's sound banks (campaign_ui.bnk)
SOTR_EST_SOUNDS = {build = "campaign_ui_building_construct", upgrade = "campaign_ui_building_upgrade",
                   cancel = "campaign_ui_cancel_construction", demolish = "campaign_ui_dismantle",
                   repair = "campaign_ui_repair", open = "campaign_ui_panel_settlement_open", close = "campaign_ui_panel_close"}
function sotr_est_sound(kind)
  local name = SOTR_EST_SOUNDS[kind]
  if name then pcall(function() cm:play_sound(name) end) end
end

-- The estate's name at a tier (a Farm is "Farm" until it branches).
function sotr_est_cname(c, tier, short)
  local stage = c and c.sname and c.sname[tier]
  if stage and stage ~= "" then return stage end
  return short and (c.short or c.name) or c.name
end

-- 0.8.12: building moves on at the end of each realm's own turn, as the
-- game's own construction does: an order of one turn placed this turn is
-- finished when the turn ends, so its goods and effects (and the game's own
-- Trade & Finance screen, which the game works out between turns) count from
-- the next turn. Demolition takes one turn and takes the estate down one tier
-- (tier I to an empty slot), as the settlement's does. 0.8.10 and 0.8.11
-- moved building on at the start of the next round, after the game had worked
-- out its trade for the turn, so the game's screen showed the goods a turn late.
SOTR_EST_ROUND_DONE = SOTR_EST_ROUND_DONE or -1
SOTR_EST_DONE = {}   -- faction -> estates finished at the end of its last turn (for the log)

function SotR_Estates_Round() end   -- 0.8.10 and 0.8.11; kept for older callers

function sotr_est_finish_line(c, s, rname)
  return sotr_est_cname(c, s.t) .. " " .. SOTR_EST_ROMAN[s.t] .. " (" .. (c.tiers[s.t] or "") .. ") in " .. sotr_region_title(rname)
end

function SotR_Estates_TurnEnd(faction)
  local fname = faction:name()
  local done = {}
  SOTR_EST_DONE_AT[fname] = {}
  local regions = faction:region_list()
  for i = 0, regions:num_items() - 1 do
    local rname = regions:item_at(i):name()
    local slots = SOTR_EST[rname]
    local changed = false
    for idx, s in pairs(slots or {}) do
      if (s.dm or 0) > 0 then
        s.dm = nil
        s.x = 0   -- 1.0.1: a damaged estate's damage goes with the tier pulled down
        s.t = (s.t or 1) - 1
        if s.t <= 0 then slots[idx] = nil end
        changed = true
        table.insert(done, "demolished " .. ((SOTR_EST_CHAINS[s.c] or {}).name or s.c) .. " in " .. sotr_region_title(rname))
      elseif (s.b or 0) > 0 then
        s.n = (s.n or 1) - 1
        if s.n <= 0 then
          if s.nc then s.c, s.nc = s.nc, nil end
          s.t, s.b, s.n, s.p = s.b, 0, 0, 0
          changed = true
          local c = SOTR_EST_CHAINS[s.c]
          if c then
            table.insert(done, sotr_est_finish_line(c, s, rname))
            SOTR_EST_DONE_AT[fname] = SOTR_EST_DONE_AT[fname] or {}
            table.insert(SOTR_EST_DONE_AT[fname], {rname, s.c, s.t})
          end
        end
      end
    end
    if changed then pcall(sotr_est_apply, rname) end
  end
  SOTR_EST_DONE[fname] = done
  pcall(SotR_Trace, "estates: " .. fname .. "'s building moved on at the end of its turn")
end

function sotr_est_repair(region_name, idx, faction_name)
  local s = (SOTR_EST[region_name] or {})[idx]
  if not s or (s.x or 0) == 0 then return false end
  local cost = sotr_est_repair_cost(s)
  if sotr_est_treasury(faction_name) < cost then return false end
  if not sotr_treasury_add(faction_name, -cost) then return false end
  s.x = 0
  pcall(sotr_est_apply, region_name)
  return true
end

function sotr_est_cancel(region_name, idx, faction_name)
  local s = (SOTR_EST[region_name] or {})[idx]
  if not s then return end
  if (s.dm or 0) > 0 then s.dm = nil; return end   -- 0.8.12: a demolition called off
  if (s.b or 0) == 0 then return end
  if (s.p or 0) > 0 then sotr_treasury_add(faction_name, s.p) end
  s.b, s.n, s.p, s.nc = 0, 0, 0, nil
  if (s.t or 0) == 0 then SOTR_EST[region_name][idx] = nil end
end

-- 0.8.12: demolishing takes the turn and takes the estate down one tier, as
-- the settlement's demolition does; until the turn ends the estate works and
-- the order can be called off.
function sotr_est_demolish(region_name, idx)
  local s = (SOTR_EST[region_name] or {})[idx]
  if not s or (s.t or 0) == 0 or (s.b or 0) > 0 then return false end
  s.dm = 1
  return true
end

-- 0.8.12: conversion. A built estate can be rebuilt as another estate of its
-- slot at the same tier (a Pig Farm II as a Sheep Farm II, a Fishery as a
-- Lighthouse), paying that estate's cost; the old one works until the new
-- one is finished. A branch of the farm tree is open from the tier it grows
-- at (Cattle from II, Flax from III).
function sotr_est_branch_tier(key)
  if not (SOTR_EST_CHAINS[key] or {}).bo then return 1 end
  local low = nil
  for parent, list in pairs(SOTR_EST_TREE or {}) do
    local tier = tonumber(string.match(parent, ":(%d+)$"))
    for _, k in ipairs(list) do
      if k == key and tier and (not low or tier + 1 < low) then low = tier + 1 end
    end
  end
  return low or 99
end

function sotr_est_conversions(region_name, faction, idx)
  local s = (SOTR_EST[region_name] or {})[idx]
  local kind = sotr_est_layout(region_name)[idx]
  local out = {}
  if not s or (s.t or 0) == 0 or (s.b or 0) > 0 or (s.x or 0) > 0 then return out end
  for _, key in ipairs(SOTR_EST_ORDER) do
    local c = SOTR_EST_CHAINS[key]
    if key ~= s.c and c and c.cost[s.t] and sotr_est_branch_tier(key) <= s.t and sotr_est_allowed(key, region_name, faction, kind) then
      table.insert(out, key)
    end
  end
  return out
end

-- The AI builds estates for itself: an empty slot first, else an upgrade.
SOTR_EST_AI_ORDER = {"farm", "religious", "infra", "special", "coastal", "guild"}

function sotr_est_options(region_name, faction, slot_type)
  local out = {}
  for _, key in ipairs(SOTR_EST_ORDER) do
    -- 0.8.10: a branch (Cattle Pasture, Flax Fields...) grows out of a Farm; it is not built from nothing
    if not SOTR_EST_CHAINS[key].bo and sotr_est_allowed(key, region_name, faction, slot_type) then table.insert(out, key) end
  end
  return out
end

function sotr_est_random(n)
  if n <= 1 then return 1 end
  local ok, r = pcall(function() return cm:random_number(n) end)
  r = ok and tonumber(r) or 1
  return math.max(1, math.min(n, r))
end

function sotr_est_ai_plan(region_name, faction)
  local layout = sotr_est_layout(region_name)
  local slots = SOTR_EST[region_name] or {}
  for idx, s in pairs(slots) do
    if (s.x or 0) > 0 then return {idx = idx, key = s.c, tier = s.t, repair = true} end
  end
  local farms = 0
  for idx, kind in ipairs(layout) do if kind == "farm" and slots[idx] then farms = farms + 1 end end
  -- two farms first, then one of each other kind, then the rest of the farmland
  local order = {}
  for _, want in ipairs(SOTR_EST_AI_ORDER) do
    if want ~= "farm" or farms < 2 then table.insert(order, want) end
  end
  table.insert(order, "farm")
  for _, want in ipairs(order) do
    for idx, kind in ipairs(layout) do
      if kind == want and not slots[idx] and not (sotr_est_slot_shut and sotr_est_slot_shut(region_name, idx)) then
        local options = {}
        for _, k in ipairs(sotr_est_options(region_name, faction, kind)) do
          if sotr_est_tech_ok(faction, k, 1) then table.insert(options, k) end
        end
        if #options > 0 then
          local key = options[sotr_est_random(#options)]
          if kind == "farm" and farms == 0 and SOTR_EST_CHAINS["grain"] then key = "grain" end
          return {idx = idx, key = key, tier = 1}
        end
      end
    end
  end
  local best = nil
  for idx, s in pairs(slots) do
    if (s.b or 0) == 0 and (s.t or 0) > 0 and s.t < SOTR_EST_TIERS then
      local choices = {}
      for _, k in ipairs(sotr_est_next(s.c, s.t)) do
        if sotr_est_allowed(k, region_name, faction, layout[idx]) and sotr_est_tech_ok(faction, k, s.t + 1)
           and sotr_est_town_ok(region_name, k, s.t + 1) then table.insert(choices, k) end
      end
      if #choices > 0 and (not best or s.t < best.tier - 1) then
        best = {idx = idx, key = choices[sotr_est_random(#choices)], tier = s.t + 1}
      end
    end
  end
  return best
end

function sotr_est_ai(faction)
  local fname = faction:name()
  local regions = faction:region_list()
  local n = regions:num_items()
  if n == 0 then return end
  local budget = math.floor((sotr_est_treasury(fname) - (2000 + 400 * n)) * 0.6)
  local acts, limit = 0, math.max(1, math.floor(n / 3))
  for attempt = 1, limit + 2 do
    if budget <= 0 or acts >= limit then break end
    local region = regions:item_at(sotr_est_random(n) - 1)
    local plan = sotr_est_ai_plan(region:name(), faction)
    if plan and plan.repair then
      local cost = sotr_est_repair_cost(SOTR_EST[region:name()][plan.idx])
      if cost <= budget and sotr_est_repair(region:name(), plan.idx, fname) then
        budget = budget - cost
        acts = acts + 1
      end
    elseif plan then
      local cost = SOTR_EST_CHAINS[plan.key].cost[plan.tier]
      if cost <= budget and sotr_est_start(region:name(), plan.idx, plan.key, plan.tier, fname) then
        budget = budget - cost
        acts = acts + 1
      end
    end
  end
end

-- 0.8.16: the wealth a province's estates make a turn (half while raided).
function sotr_est_region_wealth(rname)
  local factor = SOTR_EST_RAIDED[rname] and SOTR_EST_RAID_OUTPUT or 1
  local here = 0
  for _, s in pairs(SOTR_EST[rname] or {}) do
    local c = SOTR_EST_CHAINS[s.c]
    if c and (s.t or 0) > 0 and (s.x or 0) == 0 then here = here + math.floor((c.wealth[s.t] or 0) * factor) end
  end
  return here
end

-- 0.8.16: every realm's estates' wealth put in place at once (a new
-- campaign's hand-over), so the first turn's forecast counts it.
function sotr_est_wealth_all()
  local n = 0
  local factions = cm:model():world():faction_list()
  for f = 0, factions:num_items() - 1 do
    local regions = factions:item_at(f):region_list()
    for i = 0, regions:num_items() - 1 do
      local region = regions:item_at(i)
      local ok, pct = pcall(sotr_est_wealth_apply, region, sotr_est_region_wealth(region:name()))
      if ok and pct and pct > 0 then n = n + 1 end
    end
  end
  return n
end

-- 0.8.16: a start-of-turn message for each estate the player finished,
-- placed at its settlement, as the game announces a finished building.
SOTR_EST_DONE_AT = {}   -- faction -> {{region, chain, tier}} finished at the end of its last turn
function sotr_est_done_events(fname)
  local list = SOTR_EST_DONE_AT[fname] or {}
  SOTR_EST_DONE_AT[fname] = {}
  local shown = 0
  for _, e in ipairs(list) do
    if shown < 6 then
      local ok, err = pcall(function()
        local st = cm:model():world():region_manager():region_by_key(e[1]):settlement()
        local key = "message_event_text_text_sotr_est_done_" .. e[2] .. "_" .. e[3]
        cm:show_message_event_located(fname, "message_event_text_text_sotr_est_done_title", key, key .. "_secondary",
          st:logical_position_x(), st:logical_position_y(), true, 936)
      end)
      if ok then shown = shown + 1 else sotr_est_log("estate message failed: " .. tostring(err)) end
    end
  end
  return shown
end

-- Each faction's turn: building moves on, bundles are set, wealth is paid.
function SotR_Estates_Turn(faction)
  local fname = faction:name()
  pcall(SotR_Trace, "estates turn: " .. fname)
  if fname == "rebels" then return end
  local okh, human = pcall(function() return faction:is_human() end)
  human = okh and human
  if human then SOTR_EST_UI_LIVE = true end
  local okscan, scan_err = pcall(sotr_est_scan_raids)
  if not okscan then sotr_est_log("raid check failed: " .. tostring(scan_err)) end
  local regions = faction:region_list()
  local wealth, done, damaged, raided, shares = 0, SOTR_EST_DONE[fname] or {}, {}, {}, {}
  for i = 0, regions:num_items() - 1 do
    local rname = regions:item_at(i):name()
    if SOTR_EST_RAIDED[rname] then
      table.insert(raided, sotr_region_title(rname) .. " (by " .. tostring(SOTR_EST_RAIDED[rname]) .. ")")
      local groups, standing = {[0] = {}, [1] = {}, [2] = {}}, 0
      for idx, s in pairs(SOTR_EST[rname] or {}) do
        if (s.t or 0) > 0 and (s.x or 0) == 0 then
          table.insert(groups[SOTR_EST_RAID_LAST[s.c] or 0], idx)
          standing = standing + 1
        end
      end
      for g = 0, 2 do table.sort(groups[g]) end
      for k = 1, math.min(SOTR_EST_RAID_DAMAGE, standing) do
        local pick
        for g = 0, 2 do
          if #groups[g] > 0 then pick = table.remove(groups[g], sotr_est_random(#groups[g])) break end
        end
        local s = SOTR_EST[rname][pick]
        s.x = 1
        local c = SOTR_EST_CHAINS[s.c]
        table.insert(damaged, (c and c.name or s.c) .. " in " .. sotr_region_title(rname))
      end
    end
    local here = sotr_est_region_wealth(rname)
    wealth = wealth + here
    pcall(sotr_est_apply, rname)
    -- 0.8.15: the estates' wealth joins the region's own as a game effect
    -- (a share of the region's wealth), taxed by the game and shown in its
    -- forecast; 0.8.0 to 0.8.14 paid the land tax's share of it by script
    local okw, pct, base = pcall(sotr_est_wealth_apply, regions:item_at(i), here)
    if okw and pct and pct > 0 then table.insert(shares, string.format("%s %d (+%d%% of %d)", sotr_region_title(rname), here, pct, base)) end
  end
  SOTR_EST_INCOME[fname] = {wealth = wealth}
  local okb, berr = pcall(sotr_bank_apply, faction)   -- 0.8.18
  if not okb then sotr_est_log("Banking House check failed for " .. fname .. ": " .. tostring(berr)) end
  if human then
    sotr_est_log(string.format("%s: estates make %d wealth, added to their regions' wealth%s%s%s", fname, wealth,
      #shares > 0 and (": " .. table.concat(shares, ", ")) or "", #done > 0 and ("; finished: " .. table.concat(done, ", ")) or "",
      #damaged > 0 and ("; damaged by raiders: " .. table.concat(damaged, ", ")) or ""))
    if #raided > 0 then sotr_est_log(fname .. ": provinces being raided (estates make half): " .. table.concat(raided, ", ")) end
    local okm, shown = pcall(sotr_est_done_events, fname)
    if okm and shown and shown > 0 then sotr_est_log(string.format("%s: %d estate message%s shown", fname, shown, shown == 1 and "" or "s")) end
    if SOTR_EST_OPEN then SOTR_EST_PENDING = true; pcall(function() cm:add_time_trigger("sotr_est_redraw", 0.2) end) end
  else
    local ok, err = pcall(sotr_est_ai, faction)
    if not ok then sotr_est_log("AI building failed for " .. fname .. ": " .. tostring(err)) end
  end
end

function SotR_Estates_Load()
  local okl, local_name = pcall(function() return cm:get_local_faction() end)
  if not okl then return end
  local count = 0
  for _, slots in pairs(SOTR_EST) do for _ in pairs(slots) do count = count + 1 end end
  sotr_est_log(string.format("on load: %d estates in %d chains; %d settlement levels moved to the province",
    count, #SOTR_EST_ORDER, (function() local n = 0 for _ in pairs(SOTR_EST_MOVED) do n = n + 1 end return n end)()))
  local okm, nm, how = pcall(sotr_est_close_masons)   -- 1.0.1
  sotr_est_log("the Bricklayers' and Architecture Guilds closed to construction: " .. (okm and (tostring(nm) .. " levels, through " .. tostring(how)) or ("failed: " .. tostring(nm))))
end

-- 1.0.1: the settlement's Bricklayers' and Architecture Guilds (the Masons'
-- Guild estate does their work) are closed to construction for every realm by
-- the game's own building restriction, as great works are, so no table still
-- offering an upgrade into them (the plaza offered the Brickmaker) can open
-- them. Buildings already standing are not touched.
function sotr_est_close_masons()
  local keys = {}
  for k, _ in pairs(SOTR_EST_MOVED or {}) do
    if string.match(k, "_civic_%a+_architect_%d") or string.match(k, "_civic_%a+_bricklayer_%d") then table.insert(keys, k) end
  end
  table.sort(keys)
  local targets = {}
  pcall(function() local g = cm:get_game_interface(); if g then table.insert(targets, {"game interface", g}) end end)
  table.insert(targets, {"cm", cm})
  for _, tg in ipairs(targets) do
    local okf, fn = pcall(function() return tg[2].add_event_restricted_building_record end)
    if okf and type(fn) == "function" then
      local done = 0
      for _, k in ipairs(keys) do
        if pcall(fn, tg[2], k) then done = done + 1 end
      end
      if done > 0 then return done, tg[1] end
    end
  end
  return 0, "nothing (no restriction call)"
end

-- 0.8.2: at the start of a new campaign, every farm, resource building and
-- monastery standing in a settlement is handed over to its province as an
-- estate of the same tier, and the settlement building is demolished, so the
-- settlement's slots are free. Runs once, on turn 1 only (saved).
SOTR_EST_CONVERTED = SOTR_EST_CONVERTED or nil
function sotr_est_slot_building(slot)
  local ok, name = pcall(function()
    if not slot:has_building() then return nil end
    return slot:building():name()
  end)
  return ok and name or nil
end

-- 0.8.3: the game's dismantle call takes a slot's key (a text), not the slot;
-- 0.8.2 passed the slot itself, which broke the game's state and crashed it.

-- 0.8.4: the new-campaign hand-over, with the slot keys the game uses
-- ("<region>:<slot number>", read from the game in 0.8.3). The slots are read
-- first; then each building is dismantled by its slot's key; the slot objects
-- are not touched after that. One building goes first: a second later the
-- script checks it is gone before handing over the rest, and any building
-- still standing then takes its estate back.
SOTR_EST_HANDOVER = true
SOTR_EST_PENDING_CHECK = {}

function sotr_est_handover_plan(region)
  local rname = region:name()
  local okl, list = pcall(function() return region:slot_list() end)
  if not okl or not list then okl, list = pcall(function() return region:settlement():slot_list() end) end
  if not okl or not list then return {} end
  local found = {}
  for i = 0, list:num_items() - 1 do
    local slot = list:item_at(i)
    local name = sotr_est_slot_building(slot)
    local okk, key = pcall(function() return slot:name() end)
    if name and SOTR_EST_CONVERT[name] and okk and type(key) == "string" then
      table.insert(found, {region = rname, key = key, building = name, conv = SOTR_EST_CONVERT[name]})
    end
  end
  return found
end

function sotr_est_handover_one(item, stats)
  local rname = item.region
  local layout = sotr_est_layout(rname)
  SOTR_EST[rname] = SOTR_EST[rname] or {}
  local slots = SOTR_EST[rname]
  local c = SOTR_EST_CHAINS[item.conv.c]
  local target = nil
  for idx, kind in ipairs(layout) do
    if kind == c.slot and not slots[idx] then target = idx break end
  end
  if not target then
    for idx, kind in ipairs(layout) do
      local s = slots[idx]
      if kind == c.slot and s and (s.t or 0) < item.conv.t then target = idx break end
    end
  end
  local ok, err = pcall(function() cm:instantly_dismantle_building(item.key) end)
  if not ok then
    stats.failed = stats.failed + 1
    if stats.failed <= 3 then sotr_est_log("could not dismantle " .. item.building .. " in " .. item.key .. ": " .. tostring(err)) end
    return
  end
  stats.demolished = stats.demolished + 1
  item.last = item.building
  if target then
    item.target, item.prev = target, slots[target]
    slots[target] = {c = item.conv.c, t = item.conv.t, b = 0, n = 0, p = 0, d = 0}
    stats.moved = stats.moved + 1
  else
    stats.lost = stats.lost + 1
  end
  table.insert(SOTR_EST_PENDING_CHECK, item)
end

function sotr_est_handover_all_factions(skip_key)
  local stats = {moved = 0, demolished = 0, failed = 0, lost = 0}
  local factions = cm:model():world():faction_list()
  for f = 0, factions:num_items() - 1 do
    local faction = factions:item_at(f)
    if faction:name() ~= "rebels" then
      local regions = faction:region_list()
      local plans = {}
      for i = 0, regions:num_items() - 1 do
        local okp, found = pcall(sotr_est_handover_plan, regions:item_at(i))
        if okp then for _, item in ipairs(found) do table.insert(plans, item) end end
      end
      for _, item in ipairs(plans) do
        if item.key ~= skip_key then
          local ok, err = pcall(sotr_est_handover_one, item, stats)
          if not ok then sotr_est_log("hand-over failed for " .. tostring(item.key) .. ": " .. tostring(err)) end
        end
      end
    end
  end
  for r, _ in pairs(SOTR_EST) do pcall(sotr_est_apply, r) end
  local okw, nw = pcall(sotr_est_wealth_all)
  if okw then sotr_est_log(string.format("new campaign: estates' wealth in place in %d provinces", nw)) end
  sotr_est_log(string.format("new campaign: %d settlement buildings dismantled, %d handed to their provinces as estates, %d with no free estate slot, %d could not be dismantled",
    stats.demolished, stats.moved, stats.lost, stats.failed))
  pcall(function() cm:add_time_trigger("sotr_est_verify", 1.0) end)
end

-- After the calls. The game's dismantle takes a building down one tier at a
-- time (0.8.4 left Syracuse's Salt Deposit II as a Salt Deposit I), so any
-- slot that still holds a farm, resource building or monastery is dismantled
-- again, up to five rounds, until it is empty. Only a building that does not
-- move at all keeps its place, and its estate is taken back.
SOTR_EST_HANDOVER_ROUND = 0

function sotr_est_handover_standing()
  local standing, seen = {}, {}
  for _, item in ipairs(SOTR_EST_PENDING_CHECK) do
    if not seen[item.region] then
      seen[item.region] = true
      local region = cm:model():world():region_manager():region_by_key(item.region)
      for _, still in ipairs(sotr_est_handover_plan(region)) do standing[still.key] = still.building end
    end
  end
  return standing
end

function sotr_est_handover_verify()
  local standing = sotr_est_handover_standing()
  local again = {}
  for _, item in ipairs(SOTR_EST_PENDING_CHECK) do
    if standing[item.key] and standing[item.key] ~= item.last then
      item.last = standing[item.key]
      table.insert(again, item)
    elseif standing[item.key] then
      item.stuck = true
    end
  end
  if #again > 0 and SOTR_EST_HANDOVER_ROUND < 5 then
    SOTR_EST_HANDOVER_ROUND = SOTR_EST_HANDOVER_ROUND + 1
    for _, item in ipairs(again) do pcall(function() cm:instantly_dismantle_building(item.key) end) end
    sotr_est_log(string.format("hand-over round %d: %d settlement buildings still had a lower tier standing; dismantling again",
      SOTR_EST_HANDOVER_ROUND, #again))
    pcall(function() cm:add_time_trigger("sotr_est_verify", 1.0) end)
    return 0, #again
  end
  local undone, left = 0, 0
  for _, item in ipairs(SOTR_EST_PENDING_CHECK) do
    if standing[item.key] then
      left = left + 1
      if item.stuck and standing[item.key] == item.building then
        undone = undone + 1
        if item.target then SOTR_EST[item.region][item.target] = item.prev end
        pcall(sotr_est_apply, item.region)
      end
    end
  end
  local total = #SOTR_EST_PENDING_CHECK
  SOTR_EST_PENDING_CHECK = {}
  if undone > 0 then pcall(sotr_est_wealth_all) end
  sotr_est_log(string.format("hand-over check: %d of %d settlement buildings fully gone; %d still standing (%d never moved, their estates taken back)",
    total - left, total, left, undone))
  return total - left, left
end

SOTR_EST_TRIAL = nil

function sotr_est_handover_start()
  -- the trial: the first building of the player's capital
  local okl, local_name = pcall(function() return cm:get_local_faction() end)
  local faction = cm:model():world():faction_by_key(local_name)
  local plan = sotr_est_handover_plan(faction:home_region())
  if #plan == 0 then
    for i = 0, faction:region_list():num_items() - 1 do
      plan = sotr_est_handover_plan(faction:region_list():item_at(i))
      if #plan > 0 then break end
    end
  end
  if #plan == 0 then
    sotr_est_log("new campaign: no settlement farm to try the hand-over on; handing over everywhere")
    sotr_est_handover_all_factions(nil)
    return
  end
  local stats = {moved = 0, demolished = 0, failed = 0, lost = 0}
  SOTR_EST_TRIAL = plan[1]
  sotr_est_log("new campaign: trying the hand-over on " .. plan[1].building .. " in slot " .. plan[1].key)
  sotr_est_handover_one(plan[1], stats)
  if stats.failed > 0 then SOTR_EST_TRIAL = nil; return end
  pcall(sotr_est_apply, plan[1].region)
  pcall(function() cm:add_time_trigger("sotr_est_trial", 1.0) end)
end

function sotr_est_handover_trial_done()
  local trial = SOTR_EST_TRIAL
  SOTR_EST_TRIAL = nil
  if not trial then return end
  local standing = sotr_est_handover_standing()
  if standing[trial.key] == trial.building then
    sotr_est_log("new campaign: the trial building did not move; the hand-over is called off")
    local undone = SOTR_EST_PENDING_CHECK[1]
    if undone and undone.target then SOTR_EST[undone.region][undone.target] = undone.prev; pcall(sotr_est_apply, undone.region) end
    SOTR_EST_PENDING_CHECK = {}
    return
  end
  trial.last = trial.building
  sotr_est_handover_all_factions(trial.key)
end


function sotr_est_probe_slots()
  local okl, local_name = pcall(function() return cm:get_local_faction() end)
  if not okl then return end
  local faction = cm:model():world():faction_by_key(local_name)
  local region = faction:home_region()
  local lists = {}
  pcall(function() table.insert(lists, {"region", region:slot_list()}) end)
  pcall(function() table.insert(lists, {"settlement", region:settlement():slot_list()}) end)
  for _, pair in ipairs(lists) do
    local list = pair[2]
    local okn, n = pcall(function() return list:num_items() end)
    sotr_est_log(string.format("slots of %s via %s: %s", region:name(), pair[1], tostring(okn and n or "?")))
    if okn and type(n) == "number" then
      for i = 0, math.min(n, 12) - 1 do
        local slot = list:item_at(i)
        local parts = {}
        for _, m in ipairs({"name", "key", "slot_key", "type", "template_key", "ui_key", "has_building"}) do
          local ok, v = pcall(function() return slot[m](slot) end)
          table.insert(parts, m .. "=" .. (ok and tostring(v) or "-"))
        end
        local okb, b = pcall(function() return slot:has_building() and slot:building():name() or "" end)
        table.insert(parts, "building=" .. (okb and tostring(b) or "-"))
        sotr_est_log("  slot " .. i .. ": " .. table.concat(parts, " "))
      end
    end
  end
end

function sotr_est_convert_all()
  if SOTR_EST_CONVERTED then return end
  local okt, turn = pcall(function() return cm:model():turn_number() end)
  SOTR_EST_CONVERTED = 1
  if not okt or turn > 1 then
    sotr_est_log("campaign already under way (turn " .. tostring(turn) .. "): settlement buildings stay where they are")
    return
  end
  if not SOTR_EST_HANDOVER then
    pcall(sotr_est_probe_slots)
    SOTR_EST_CONVERTED = nil
    return
  end
  local ok, err = pcall(sotr_est_handover_start)
  if not ok then sotr_est_log("new-campaign hand-over failed: " .. tostring(err)) end
  local okv, errv = pcall(sotr_venice_purse)   -- 1.0.2
  if not okv then sotr_est_log("Venice's purse failed: " .. tostring(errv)) end
end

-- 1.0.2: Venice so often fell early to Hungary and Croatia that, at a new
-- campaign's start, the Doge's treasury holds 5,000 more, to raise and pay
-- for its defence (1.0.1 raised a city guard instead).
SOTR_VENICE = {faction = "mk_fact_venice", purse = 5000}
function sotr_venice_purse()
  local okf, f = pcall(function() return cm:model():world():faction_by_key(SOTR_VENICE.faction) end)
  local alive = false
  pcall(function() alive = f and f:region_list():num_items() > 0 end)
  if not okf or not alive then sotr_est_log("Venice's purse: no Venice in this campaign") return end
  local before = 0
  pcall(function() before = f:treasury() end)
  sotr_treasury_add(SOTR_VENICE.faction, SOTR_VENICE.purse)
  local after = before
  pcall(function() after = cm:model():world():faction_by_key(SOTR_VENICE.faction):treasury() end)
  sotr_est_log(string.format("Venice's purse: %d added to its treasury (%d to %d)", SOTR_VENICE.purse, before, after))
end

cm:register_saving_game_callback(
  function(context)
    local out = {}
    for r, slots in pairs(SOTR_EST) do
      local parts = {}
      for i, s in pairs(slots) do
        if s.c then table.insert(parts, string.format("%d:%s:%d:%d:%d:%d:%d:%s:%d:%d:%s:%d", i, s.c, s.t or 0, s.b or 0, s.n or 0, s.p or 0,
          s.d or 0, s.f or "-", s.x or 0, s.r or 0, s.nc or "-", s.dm or 0)) end
      end
      if #parts > 0 then out[r] = table.concat(parts, ",") end
    end
    cm:save_value("SOTR_ESTATES", sotr_gw_pack(out), context)
    cm:save_value("SOTR_ESTATES_ON", sotr_gw_pack(SOTR_EST_ON), context)
    cm:save_value("SOTR_ESTATES_CONVERTED", SOTR_EST_CONVERTED and 1 or 0, context)
    cm:save_value("SOTR_ESTATES_ROUND", SOTR_EST_ROUND_DONE or -1, context)
  end
)

cm:register_loading_game_callback(
  function(context)
    local raw = {}
    sotr_gw_unpack(cm:load_value("SOTR_ESTATES", "", context), raw, false)
    for r, text in pairs(raw) do
      local slots = {}
      for item in string.gmatch(text, "[^,]+") do
        local f = {}
        for v in string.gmatch(item, "[^:]+") do table.insert(f, v) end
        if #f >= 6 and SOTR_EST_CHAINS[f[2]] then
          -- saves before 0.8.4 never really paid for their orders: nothing to refund
          slots[tonumber(f[1])] = {c = f[2], t = tonumber(f[3]), b = tonumber(f[4]), n = tonumber(f[5]), p = f[8] and tonumber(f[6]) or 0,
                                   d = tonumber(f[7] or 0) or 0, f = (f[8] and f[8] ~= "-") and f[8] or nil,
                                   x = tonumber(f[9] or 0) or 0, r = tonumber(f[10] or 0) or 0,
                                   nc = (f[11] and f[11] ~= "-" and SOTR_EST_CHAINS[f[11]]) and f[11] or nil,
                                   dm = (tonumber(f[12] or 0) or 0) > 0 and 1 or nil}
        end
      end
      SOTR_EST[r] = slots
    end
    sotr_gw_unpack(cm:load_value("SOTR_ESTATES_ON", "", context), SOTR_EST_ON, false)
    if tonumber(cm:load_value("SOTR_ESTATES_CONVERTED", 0, context)) == 1 then SOTR_EST_CONVERTED = 1 end
    pcall(sotr_est_fit_layouts)   -- 1.0.1
    SOTR_EST_ROUND_DONE = tonumber(cm:load_value("SOTR_ESTATES_ROUND", -1, context)) or -1
  end
)

function sotr_est_goods_text(goods)
  local parts = {}
  for good, n in pairs(goods or {}) do
    table.insert(parts, n .. " " .. ((SOTR_GOODS_NAMES and SOTR_GOODS_NAMES[good]) or good))
  end
  table.sort(parts)
  return table.concat(parts, ", ")
end

-- 0.8.8: each effect in the game's own words, one to a line.
function sotr_est_tier_text(c, tier)
  local lines = {}
  for part in string.gmatch(c.fx[tier] or "", "[^;]+") do
    table.insert(lines, (string.gsub(part, "^%s+", "")))
  end
  return table.concat(lines, "\n")
end

-- 0.8.8: research. A tier listing technologies needs any one of them (one per
-- tech tree, as MK1212 lists them for the settlement building).
function sotr_est_tech_ok(faction, key, tier)
  local c = SOTR_EST_CHAINS[key]
  local list = c and c.tech and c.tech[tier]
  if not list or #list == 0 then return true end
  for _, tech in ipairs(list) do
    local ok, has = pcall(function() return faction:has_technology(tech) end)
    if ok and has then return true end
  end
  return false
end

-- 1.0.1: the research a tier needs that the realm has done, in words (nil: none needed)
function sotr_est_tech_done(faction, key, tier)
  local c = SOTR_EST_CHAINS[key]
  local list = c and c.tech and c.tech[tier]
  if not list or #list == 0 then return nil end
  local names, seen = {}, {}
  for _, tech in ipairs(list) do
    local ok, has = pcall(function() return faction:has_technology(tech) end)
    if ok and has then
      local name = (SOTR_EST_TECH_NAMES or {})[tech] or tech
      if not seen[name] then seen[name] = true; table.insert(names, name) end
    end
  end
  if #names == 0 then return nil end
  return "Research: " .. table.concat(names, ", ") .. " (done)"
end

function sotr_est_tech_text(key, tier)
  local c = SOTR_EST_CHAINS[key]
  local list = c and c.tech and c.tech[tier] or {}
  local names, seen = {}, {}
  for _, tech in ipairs(list) do
    local name = (SOTR_EST_TECH_NAMES or {})[tech] or tech
    if not seen[name] then seen[name] = true; table.insert(names, name) end
  end
  return "Requires research: " .. table.concat(names, ", ") .. " (one of these, from your tech tree)"
end

-- 0.8.8: the town wealth the province's estates add each turn (as the same
-- buildings do in the settlement).
function SotR_Estates_Town(region_name)
  local g = 0
  for _, a in ipairs(sotr_est_active(region_name)) do
    local c = SOTR_EST_CHAINS[a[1]]
    g = g + ((c and c.town and c.town[a[2]]) or 0)
  end
  local okb, b = pcall(sotr_bank_town, region_name)   -- 0.8.18: the realm's best Banking House
  if okb and tonumber(b) then g = g + b end
  return g
end

-- 0.8.18: the tier of a realm's best Banking House (0: none), once a turn.
function sotr_bank_tier(fname)
  if not SOTR_BANK or not fname then return 0 end
  return sotr_chain_tier(fname, SOTR_BANK.chain)
end

-- 0.8.20: the best standing tier of one estate in a realm (0: none), once a turn.
SOTR_CHAIN_CACHE = {}
function sotr_chain_tier(fname, chain)
  if not fname then return 0 end
  local turn = -1
  pcall(function() turn = cm:model():turn_number() end)
  local key = fname .. "|" .. chain
  local c = SOTR_CHAIN_CACHE[key]
  if c and c.turn == turn then return c.tier end
  local best = 0
  pcall(function()
    local regions = cm:model():world():faction_by_key(fname):region_list()
    for i = 0, regions:num_items() - 1 do
      for _, a in ipairs(sotr_est_active(regions:item_at(i):name())) do
        if a[1] == chain and a[2] > best then best = a[2] end
      end
    end
  end)
  SOTR_CHAIN_CACHE[key] = {turn = turn, tier = best}
  return best
end

-- The prosperity a turn the realm's best Banking House adds to one of its provinces.
function sotr_bank_town(region_name)
  if not SOTR_BANK then return 0 end
  local owner = nil
  pcall(function() owner = cm:model():world():region_manager():region_by_key(region_name):owning_faction():name() end)
  if not owner or owner == "rebels" then return 0 end
  local tier = sotr_bank_tier(owner)
  return (tier > 0 and SOTR_BANK.town[tier]) or 0
end

-- 1.0.1: the realm's agents move further with its Explorers' Guild (one per
-- realm): the bundle for its tier on the realm.
SOTR_EXPL_APPLIED = {}   -- faction -> the bundle's tier this session (not saved)
function sotr_explorers_apply(faction)
  if not SOTR_EXPL_AGENTS then return end
  local fname = faction:name()
  local tier = sotr_chain_tier(fname, "guild_explorers")
  local had = SOTR_EXPL_APPLIED[fname]
  if had == tier then return end
  for n, key in ipairs(SOTR_EXPL_AGENTS) do
    if n == tier then
      pcall(function() cm:apply_effect_bundle(key, fname, 0) end)
    elseif had == nil or had == n then
      pcall(function() cm:remove_effect_bundle(key, fname) end)
    end
  end
  SOTR_EXPL_APPLIED[fname] = tier
end

-- The realm's bundle for its best Banking House: interest on the treasury and
-- usury's unrest in every province (one bundle, whatever the number of banks).
function sotr_bank_apply(faction)
  if not SOTR_BANK then return end
  local fname = faction:name()
  SOTR_CHAIN_CACHE[fname .. "|" .. SOTR_BANK.chain] = nil
  SOTR_CHAIN_CACHE[fname .. "|guild_explorers"] = nil   -- 0.8.20: a guild finished this turn opens its nodes now
  local oke, erre = pcall(sotr_explorers_apply, faction)   -- 1.0.1
  if not oke then sotr_est_log("Explorers' Guild check failed for " .. fname .. ": " .. tostring(erre)) end
  local tier = sotr_bank_tier(fname)
  local had = SOTR_BANK_APPLIED[fname]
  if had == tier then return end
  for n, key in ipairs(SOTR_BANK.bundles) do
    if n == tier then
      pcall(function() cm:apply_effect_bundle(key, fname, 0) end)
    elseif had == nil or had == n then
      pcall(function() cm:remove_effect_bundle(key, fname) end)
    end
  end
  SOTR_BANK_APPLIED[fname] = tier
  local okh, human = pcall(function() return faction:is_human() end)
  if okh and human then
    sotr_est_log(string.format("%s: Banking House %s", fname, tier > 0 and ("tier " .. tier .. " sets the realm's interest, prosperity and usury") or "none"))
  end
end

-- 0.8.1 to 0.8.6: the province's slots and choices are picture cards: small
-- interface layouts of our own showing copies of MK1212's building art. Each
-- redraw gives its pieces new names (the game can keep a destroyed piece
-- answering clicks for a moment), and the card texts take no clicks.
SOTR_EST_ART_OK = true
SOTR_EST_GEN = 0

function sotr_est_id(base) return base .. "#" .. SOTR_EST_GEN end

function sotr_est_art(parent, id, layout, x, y, tip, w, h)
  if not layout then return nil end
  if sotr_ui_art then return sotr_ui_art(parent, id, layout, x, y, tip) end
  local ok, c = pcall(function()
    parent:CreateComponent(id, "UI/new/" .. layout)
    local c = UIComponent(parent:Find(id))
    sotr_move(c, x, y)
    pcall(function() c:SetStateText("") end)
    if tip then
      pcall(function() c:SetInteractive(true) end)
      pcall(function() c:SetTooltipText(tip) end)
    else
      pcall(function() c:SetInteractive(false) end)
    end
    return c
  end)
  if not ok then
    SOTR_EST_ART_OK = false
    sotr_est_log("estate pictures off: " .. tostring(c))
    return nil
  end
  return c
end

function sotr_est_label(parent, id, text, x, y, w, tip)
  parent:CreateComponent(id, "UI/new/tx_votes")
  local c = UIComponent(parent:Find(id))
  sotr_move(c, x, y)
  pcall(function() c:Resize(w, 22) end)
  c:SetStateText(text)
  if tip then pcall(function() c:SetTooltipText(tip) end) else pcall(function() c:SetInteractive(false) end) end
  return c
end

function sotr_est_icon(key, tier, big)
  local icons = SOTR_EST_ICONS and SOTR_EST_ICONS[key]
  local icon = icons and icons[math.max(1, math.min(4, tier or 1))]
  if not icon then return nil end
  return (big and "sotr_estbig_" or "sotr_est_") .. icon
end

-- ---------------------------------------------------------------------------
-- The Province strip (0.8.12): drawn as the settlement panel is, from the
-- game's own pieces: its frame, the bars above and below the parchment, the
-- parchment, the name plate and the gold tab, and the ten estates as the
-- settlement's building cards (a frame tinted for the kind of slot, the inner
-- frame, the picture, the silver tier numeral at its own size, the upgrade
-- hammer, and a turns token while one is being built). It rests above the
-- settlement panel and opens with it. Clicking an estate opens its menu above
-- the card, as the settlement's does (build, upgrade, convert, demolish,
-- repair, cancel), and shows the estate in the building box at the bottom
-- left of the screen, where the game shows a settlement building.
SOTR_EST_CARD_W, SOTR_EST_CARD_H = 108, 76
SOTR_EST_PITCH_X, SOTR_EST_PITCH_Y = 112, 80
SOTR_EST_W, SOTR_EST_HEAD, SOTR_EST_PARCH, SOTR_EST_FOOT = 864, 65, 190, 41
SOTR_EST_H = SOTR_EST_HEAD + SOTR_EST_PARCH + SOTR_EST_FOOT
SOTR_EST_GAP = 37   -- from the strip's frame to the settlement panel's header (its name plate sits between)
SOTR_EST_BOX_W, SOTR_EST_BOX_H = 300, 620
if SOTR_EST_AUTO == nil then SOTR_EST_AUTO = true end
SOTR_EST_GEN = SOTR_EST_GEN or 0
SOTR_EST_OPT_IDS = {}

function sotr_est_close()
  local root = cm:ui_root()
  for _, id in ipairs({"SotR_Est_Strip", "SotR_Est_Box"}) do
    local p = root:Find(id)
    if p then UIComponent(p):SetVisible(false) end
  end
  SOTR_EST_OPEN = false
end

-- Where the strip goes: above the settlement panel's header and name plate.
-- nil when the panel is not open or answers no position (it is being taken down).
function sotr_est_anchor()
  local root = cm:ui_root()
  local outer = root:Find("settlement_panel")
  if not outer or not UIComponent(outer):Visible() then return nil end
  local head = root:Find("main_settlement_panel_header")
  local c = UIComponent(head or outer)
  local okp, hx, hy = pcall(function() return c:Position() end)
  local okb, hw, hh = pcall(function() return c:Bounds() end)
  if not okp or not okb or type(hx) ~= "number" or type(hy) ~= "number" or type(hw) ~= "number" then return nil end
  return {x = hx + math.floor((hw - SOTR_EST_W) / 2), y = hy - SOTR_EST_GAP - SOTR_EST_H, hx = hx, hy = hy, hw = hw, hh = hh,
          outer = UIComponent(outer)}
end

function sotr_est_open(region_name)
  if not region_name or region_name == "" then return end
  if not sotr_est_anchor() then return end
  local ok, err = pcall(sotr_est_create)
  if not ok then sotr_est_log("create failed: " .. tostring(err)) return end
  pcall(sotr_market_close)
  if SOTR_EST_REGION ~= region_name then SOTR_EST_SEL = nil end
  SOTR_EST_REGION = region_name
  UIComponent(cm:ui_root():Find("SotR_Est_Strip")):SetVisible(true)
  SOTR_EST_OPEN = true
  local ok2, err2 = pcall(sotr_est_draw)
  if not ok2 then sotr_est_log("draw failed: " .. tostring(err2)) end
end

function sotr_est_create()
  local root = cm:ui_root()
  if root:Find("SotR_Est_Strip") then return end
  root:CreateComponent("SotR_Est_Strip", "UI/campaign ui/script_dummy")
  local strip = UIComponent(root:Find("SotR_Est_Strip"))
  for _, id in ipairs({"SotR_Est_Skin", "SotR_Est_Side", "SotR_Est_View"}) do strip:CreateComponent(id, "UI/campaign ui/script_dummy") end
  strip:SetVisible(false)
  root:CreateComponent("SotR_Est_Box", "UI/campaign ui/script_dummy")
  UIComponent(root:Find("SotR_Est_Box")):SetVisible(false)
  sotr_est_log("strip built")
end

-- The interface kit (0.8.13). The game draws one of our images at the size
-- its layout declares: Resize does nothing to it. So every frame, parchment,
-- tab, rule and bar is a layout of its own at the size it is drawn
-- ("sotr_z_<piece>_<w>x<h>", made at launch; SOTR_Z lists them). Text never
-- wraps by itself either: sotr_ui_wrap breaks it into lines measured in the
-- game's own type, and sotr_ui_fit shortens a line that would overrun.
SOTR_UI_MISSING = {}
SOTR_UI_CACHE, SOTR_UI_CACHE_N = {}, 0
SOTR_UI_MEASURE = {}
SOTR_UI_PER = {head = 10.2, sect = 11.6, para = 10.2, ital = 6.6, light = 6.6, small = 5.6, plain = 6.6}
function sotr_ui_log(text) pcall(sotr_goods_log, "interface: " .. text) end

function sotr_z(piece, w, h)
  local key = piece .. "_" .. math.floor(w + 0.5) .. "x" .. math.floor(h + 0.5)
  if SOTR_Z and SOTR_Z[key] then return "sotr_z_" .. key end
  if not SOTR_UI_MISSING[key] then
    SOTR_UI_MISSING[key] = true
    sotr_ui_log("no piece " .. key)
  end
  return nil
end

-- An image layout, drawn at its own size. tip makes it a click target.
function sotr_ui_art(parent, id, layout, x, y, tip, opacity)
  if not layout then return nil end
  local ok, c = pcall(function()
    parent:CreateComponent(id, "UI/new/" .. layout)
    local c = UIComponent(parent:Find(id))
    sotr_move(c, x, y)
    pcall(function() c:SetStateText("") end)
    if tip then
      pcall(function() c:SetInteractive(true) end)
      pcall(function() c:SetTooltipText(tip) end)
    else
      pcall(function() c:SetInteractive(false) end)
    end
    if opacity then pcall(function() c:SetOpacity(opacity) end) end
    return c
  end)
  if not ok then
    if not SOTR_UI_MISSING[layout] then
      SOTR_UI_MISSING[layout] = true
      sotr_ui_log("layout " .. layout .. " failed: " .. tostring(c))
    end
    return nil
  end
  return c
end

function sotr_ui_piece(parent, id, piece, x, y, w, h, tip, opacity)
  return sotr_ui_art(parent, id, sotr_z(piece, w, h), x, y, tip, opacity)
end

-- The width a text takes in one of the text styles (nil: plain parchment text).
function sotr_ui_width(style, text)
  text = tostring(text or "")
  if text == "" then return 0 end
  local key = (style or "plain") .. "\0" .. text
  local hit = SOTR_UI_CACHE[key]
  if hit then return hit end
  local w = nil
  if MOCK_MEASURE then
    w = MOCK_MEASURE(style or "plain", text)
  else
    local m = SOTR_UI_MEASURE[style or "plain"]
    if m == nil then
      local okm, mc = pcall(function()
        local root = cm:ui_root()
        local mid = "SotR_UI_Measure_" .. (style or "plain")
        local found = root:Find(mid)
        if not found then
          root:CreateComponent(mid, (style and SOTR_EST_TX_OK) and ("UI/new/sotr_tx_" .. style) or "UI/new/tx_votes")
          found = root:Find(mid)
        end
        local c = UIComponent(found)
        pcall(function() c:SetInteractive(false) end)
        sotr_move(c, -4000, -4000)
        return c
      end)
      m = okm and mc or false
      SOTR_UI_MEASURE[style or "plain"] = m
    end
    if m then
      local ok, tw = pcall(function() m:SetStateText(text); return m:TextDimensions() end)
      if ok and type(tw) == "number" and tw > 0 then w = tw end
    end
  end
  if not w then w = string.len(text) * (SOTR_UI_PER[style or "plain"] or 6.6) end
  if SOTR_UI_CACHE_N > 4000 then SOTR_UI_CACHE, SOTR_UI_CACHE_N = {}, 0 end
  SOTR_UI_CACHE[key] = w
  SOTR_UI_CACHE_N = SOTR_UI_CACHE_N + 1
  return w
end

-- Drops the last character of a UTF-8 string.
SOTR_UTF8_LAST = "[%z" .. string.char(1) .. "-" .. string.char(127) .. string.char(192) .. "-" .. string.char(255)
  .. "][" .. string.char(128) .. "-" .. string.char(191) .. "]*$"   -- 0.8.29: a UTF-8 character at the end
local function sotr_ui_chop(s)
  -- 0.8.29: one UTF-8 character off the end, by string.gsub (not string.sub)
  local out = string.gsub(s, SOTR_UTF8_LAST, "")
  if out == s or out == "" then return string.len(s) > 1 and string.gsub(s, ".$", "") or s end
  return out
end

-- One line that fits the width, shortened with an ellipsis if need be.
function sotr_ui_fit(style, text, w)
  text = tostring(text or "")
  if sotr_ui_width(style, text) <= w then return text end
  local s = text
  while string.len(s) > 1 and sotr_ui_width(style, s .. "...") > w do s = sotr_ui_chop(s) end
  return (string.gsub(s, "%s+$", "")) .. "..."
end

-- A text broken into lines that fit the width (newlines start new lines).
function sotr_ui_wrap(style, text, w)
  local lines = {}
  for para in string.gmatch(tostring(text or "") .. "\n", "([^\n]*)\n") do
    local line = ""
    for word in string.gmatch(para, "%S+") do
      local try = (line == "") and word or (line .. " " .. word)
      if line ~= "" and sotr_ui_width(style, try) > w then
        table.insert(lines, line)
        line = word
      else
        line = try
      end
    end
    table.insert(lines, line)
  end
  return lines
end

-- One line of text in a style: head (dark capitals on parchment), sect
-- (light capitals on a plate), para (light capitals), ital (italic on
-- parchment), light (light text on a dark ground), small; or nil for the
-- plain parchment text. align: "left", "center" or "right" within x..x+w.
-- The text is shortened if it would run past w.
SOTR_EST_TX_OK = true
function sotr_ui_text(parent, id, style, text, x, y, w, align, tip)
  text = sotr_ui_fit(style, text, w)
  local layout = (style and SOTR_EST_TX_OK) and ("UI/new/sotr_tx_" .. style) or "UI/new/tx_votes"
  local ok, c = pcall(function()
    parent:CreateComponent(id, layout)
    return UIComponent(parent:Find(id))
  end)
  if not ok or not c then
    if layout ~= "UI/new/tx_votes" then
      SOTR_EST_TX_OK = false
      sotr_ui_log("text styles off: " .. tostring(c))
      return sotr_ui_text(parent, id, nil, text, x, y, w, align, tip)
    end
    return nil
  end
  local tw = math.min(w, sotr_ui_width(style, text))
  local nx = x
  if align == "center" then nx = x + math.floor((w - tw) / 2)
  elseif align == "right" then nx = x + w - math.ceil(tw) end
  sotr_move(c, nx, y)
  pcall(function() c:Resize(math.max(8, x + w - nx), 24) end)
  c:SetStateText(text)
  if MOCK_MEASURE then rawset(c, "maxw", x + w - nx); rawset(c, "style", style or "plain") end
  if tip then pcall(function() c:SetTooltipText(tip) end) else pcall(function() c:SetInteractive(false) end) end
  return c
end

-- A wrapped text: one line component each, lh apart, at most maxl lines (the
-- last shortened). Returns the y below the last line and the lines used.
function sotr_ui_para(parent, idbase, style, text, x, y, w, lh, maxl, align, tip)
  local lines = sotr_ui_wrap(style, text, w)
  local n = #lines
  if maxl and n > maxl then
    n = maxl
    lines[n] = sotr_ui_fit(style, lines[n] .. " " .. (lines[n + 1] or ""), w)
    if sotr_ui_width(style, lines[n]) <= w and not string.match(lines[n], "%.%.%.$") then   -- 0.8.29: no string.sub(s, -3)
      lines[n] = sotr_ui_fit(style, lines[n] .. " ...", w)
    end
  end
  for i = 1, n do
    sotr_ui_text(parent, idbase .. "_" .. i, style, lines[i], x, y + (i - 1) * lh, w, align, tip)
  end
  return y + n * lh, n
end

-- The 0.8.12 call, kept for the market and the older parts: one line, fitted.
function sotr_est_text(parent, id, style, text, x, y, w, tip, align, h)
  return sotr_ui_text(parent, id, style, text, x, y, w, align, tip)
end

-- How many lines a text takes at a width in a style.
function sotr_est_lines(text, w, per, style)
  return #sotr_ui_wrap(style, text, w)
end

function sotr_est_status(s)
  if not s then return "" end
  if (s.x or 0) > 0 then return "Damaged by raiders" end
  if (s.dm or 0) > 0 then return "Demolishing: finished at the end of the turn" end
  if (s.b or 0) > 0 then
    local nc = s.nc and SOTR_EST_CHAINS[s.nc]
    local c = nc or SOTR_EST_CHAINS[s.c]
    local name = c and (sotr_est_cname(c, s.b) .. " " .. SOTR_EST_ROMAN[s.b]) or SOTR_EST_ROMAN[s.b]
    local verb = ((s.t or 0) == 0) and "Building" or ((s.b == s.t) and "Converting to" or "Upgrading to")
    return string.format("%s %s: %d turn%s left", verb, name, s.n or 1, (s.n or 1) == 1 and "" or "s")
  end
  return ""
end

-- Can the estate in a slot be upgraded now (for the card's hammer)?
function sotr_est_can_upgrade(rname, owner, idx, s, money)
  if not s or (s.t or 0) == 0 or (s.b or 0) > 0 or (s.x or 0) > 0 or (s.dm or 0) > 0 or s.t >= SOTR_EST_TIERS then return false end
  local kind = sotr_est_layout(rname)[idx]
  for _, key in ipairs(sotr_est_next(s.c, s.t)) do
    local nc = SOTR_EST_CHAINS[key]
    if nc and nc.cost[s.t + 1] and money >= nc.cost[s.t + 1] and sotr_est_allowed(key, rname, owner, kind)
       and sotr_est_tech_ok(owner, key, s.t + 1) and sotr_est_town_ok(rname, key, s.t + 1) then
      return true
    end
  end
  return false
end

-- One card as the settlement draws its building cards. o: {kind, icon, tier,
-- tip, busy, token (turns), upgrade, damaged, empty, selected, convert,
-- locked, special}. The pieces are named with the card's id, so a click on
-- any of them is a click on the card. Everything is drawn solid: a busy or
-- locked card gets a dark veil over its picture, never transparency.
function sotr_est_draw_card(layer, id, x, y, o)
  if o.selected then sotr_ui_piece(layer, sotr_est_id("SotR_Est_G" .. id), "sel", x - 8, y - 8, 124, 92) end
  if o.empty then
    -- 0.8.14: an empty slot is outlined in its kind's colour over the
    -- parchment, with the game's "+" (as 0.8.11 drew it); a slot the town
    -- has not opened yet is outlined in grey, shaded, with a lock and the
    -- town's level that opens it
    sotr_ui_art(layer, sotr_est_id("SotR_Est_F" .. id), "sotr_est_eframe_" .. (o.shut and "off" or (o.kind or "plain")), x, y, o.tip)
    if o.shut then
      sotr_ui_art(layer, sotr_est_id("SotR_Est_V" .. id), "sotr_est_shutfill", x + 2, y + 2, o.tip)
      sotr_ui_art(layer, sotr_est_id("SotR_Est_Z" .. id), "sotr_k_lock", x + 44, y + 16, o.tip)
      sotr_ui_text(layer, sotr_est_id("SotR_Est_U" .. id), "small", "Town level " .. (SOTR_EST_ROMAN[o.shut] or tostring(o.shut)),
        x + 4, y + 44, 100, "center", o.tip)
    else
      sotr_ui_art(layer, sotr_est_id("SotR_Est_Z" .. id), "sotr_k_plus", x + 31, y + 15, o.tip)
    end
    return
  end
  -- 0.8.14: a damaged estate keeps its kind's frame, as the game's damaged
  -- buildings do; the damage is drawn over the picture (below)
  local frame = o.locked and "off" or (o.kind or "plain")
  sotr_ui_art(layer, sotr_est_id("SotR_Est_F" .. id), "sotr_k_cframe_" .. frame, x, y, o.tip)
  if o.special then
    -- an action (demolish, cancel, repair): the game's action art on a dark card
    sotr_ui_piece(layer, sotr_est_id("SotR_Est_P" .. id), "carddark", x + 8, y + 8, 92, 60, o.tip)
    sotr_ui_art(layer, sotr_est_id("SotR_Est_Z" .. id), "sotr_k_" .. o.special, x + 29, y + 16, o.tip)
    sotr_ui_piece(layer, sotr_est_id("SotR_Est_S" .. id), "sframe", x + 7, y + 7, 94, 62)
    return
  end
  sotr_ui_art(layer, sotr_est_id("SotR_Est_P" .. id), o.icon and ("sotr_estc_" .. o.icon) or "sotr_k_empty", x + 8, y + 8, o.tip)
  if o.busy or o.locked then
    sotr_ui_piece(layer, sotr_est_id("SotR_Est_V" .. id), o.locked and "veil" or "veil2", x + 8, y + 8, 92, 60, o.tip)
  end
  -- damage as the settlement panel shows it: the game's cracked, darkened
  -- overlay across the picture and its red bar at the right
  if o.damaged then
    sotr_ui_piece(layer, sotr_est_id("SotR_Est_D" .. id), "dmg", x + 8, y + 8, 92, 60, o.tip)
  end
  sotr_ui_piece(layer, sotr_est_id("SotR_Est_S" .. id), "sframe", x + 7, y + 7, 94, 62)
  if o.damaged then
    sotr_ui_piece(layer, sotr_est_id("SotR_Est_Hb" .. id), "redbar", x + 87, y + 20, 7, 30, o.tip)
    sotr_ui_piece(layer, sotr_est_id("SotR_Est_Hf" .. id), "hbarf", x + 87, y + 20, 7, 30, o.tip)
  end
  if o.token then
    sotr_ui_art(layer, sotr_est_id("SotR_Est_T" .. id), "sotr_k_token", x + 39, y + 23, o.tip)
    sotr_ui_text(layer, sotr_est_id("SotR_Est_U" .. id), "head", tostring(o.token), x + 39, y + 28, 30, "center")
  end
  if o.tier and o.tier >= 1 and o.tier <= 5 then
    sotr_ui_art(layer, sotr_est_id("SotR_Est_N" .. id), "sotr_k_num" .. o.tier, x + 12, y + (o.tier >= 4 and 40 or 41))
  end
  if o.upgrade then sotr_ui_art(layer, sotr_est_id("SotR_Est_H" .. id), "sotr_k_upg", x + 84, y + 4) end
  if o.convert then sotr_ui_art(layer, sotr_est_id("SotR_Est_C" .. id), "sotr_k_convsm", x + 74, y + 8) end
end

-- 0.8.16: a province opens with seven estate slots; three more open as its
-- settlement grows. An estate already standing in a shut slot is never taken
-- away. 0.8.22: by kind (0.8.16 to 0.8.21 shut the eighth, ninth and tenth
-- slots, whatever their kind): level II opens a farmland slot, level III a
-- coastal slot (inland, a farmland slot), level IV an infrastructure slot.
-- Slots keep their kinds, so the ones that wait are the last farmland slot,
-- the last coastal slot (inland, the farmland slot before the last) and the
-- second infrastructure slot. They are drawn last, in the order they open.
SOTR_EST_LOCKS_BY = {}   -- region -> {slot = level that opens it}
function sotr_est_locks(region_name)
  local l = SOTR_EST_LOCKS_BY[region_name]
  if l then return l end
  local farms, coast, infra = {}, {}, {}
  for i, k in ipairs(sotr_est_layout(region_name)) do
    if k == "farm" then farms[#farms + 1] = i
    elseif k == "coastal" then coast[#coast + 1] = i
    elseif k == "infra" then infra[#infra + 1] = i end
  end
  l = {}
  if #farms > 0 then l[farms[#farms]] = 2 end
  if #coast > 0 then l[coast[#coast]] = 3 elseif #farms > 1 then l[farms[#farms - 1]] = 3 end
  if #infra > 1 then l[infra[#infra]] = 4 end
  SOTR_EST_LOCKS_BY[region_name] = l
  return l
end

-- Where each slot is drawn on the strip (1 to 10): the slots open from the
-- start in their order, then the ones that open with the town, II, III, IV.
function sotr_est_places(region_name)
  local locks, layout = sotr_est_locks(region_name), sotr_est_layout(region_name)
  local place, n = {}, 0
  for i = 1, #layout do
    if not locks[i] then n = n + 1; place[i] = n end
  end
  for lvl = 2, 4 do
    for i = 1, #layout do
      if locks[i] == lvl then n = n + 1; place[i] = n end
    end
  end
  return place
end

-- 0.8.16: a Guild estate is never of a higher tier than the settlement's main
-- building (nil level: not known, so no cap). An estate above it already
-- stays; it cannot be raised further until the town grows.
function sotr_est_town_ok(region_name, key, tier)
  local c = SOTR_EST_CHAINS[key]
  if not c or c.slot ~= "guild" then return true end
  local lvl = sotr_est_town_level(region_name)
  return not lvl or tier <= lvl
end
SOTR_EST_LEVEL_LOGGED = {}
SOTR_EST_LEVEL_CACHE = {}   -- 0.8.17: region -> {turn, level}

-- The level of the province's settlement: its main building's tier. 0.8.17:
-- the main building is known by the game's own list of settlement buildings
-- (SOTR_EST_MAIN, every culture's, read from its tables), then by its name's
-- ending; if the region's slots show none, each main building is asked for
-- by name. 0.8.14 to 0.8.16 read only the name's ending and found no level
-- in play, so no slot was ever shut. nil when it cannot be read (then nothing
-- is locked). Read once a turn per province.
function sotr_est_town_level(region_name)
  local turn = -1
  pcall(function() turn = cm:model():turn_number() end)
  local cached = SOTR_EST_LEVEL_CACHE[region_name]
  if cached and cached.turn == turn then return cached.lvl end
  local seen, errs, how, best = {}, {}, nil, nil
  local function note_err(where, e) if #errs < 3 then errs[#errs + 1] = where .. ": " .. tostring(e) end end
  local function level_of(name)
    local n = SOTR_EST_MAIN and SOTR_EST_MAIN[name]
    if type(name) ~= "string" then return n end
    -- 0.8.29: string.match (the game's own find takes no patterns)
    if n == nil and (string.match(name, "_castle_%d+$") or string.match(name, "_town_%d+$") or string.match(name, "_city_walled_%d+$")
        or string.match(name, "churchland_%d+$") or string.match(name, "_city_major_%d+$") or string.match(name, "_city_minor_generic_%d+$")) then
      n = tonumber(string.match(name, "_(%d+)$"))
    end
    if n == nil and string.match(name, "_ruins?$") and (string.match(name, "castle") or string.match(name, "town") or string.match(name, "city")) then n = 0 end
    return n
  end
  -- the region, as the hand-over finds it (by key, else in its owner's list)
  local regions = {}
  local okr, r1 = pcall(function() return cm:model():world():region_manager():region_by_key(region_name) end)
  if okr and r1 then table.insert(regions, {"by key", r1}) else note_err("region", r1) end
  pcall(function()
    local owner = r1:owning_faction()
    local list = owner:region_list()
    for i = 0, list:num_items() - 1 do
      local r = list:item_at(i)
      if r:name() == region_name then table.insert(regions, {"in its owner's list", r}) break end
    end
  end)
  for _, rr in ipairs(regions) do
    if best then break end
    local region = rr[2]
    local lists = {}
    local okl, l1 = pcall(function() return region:slot_list() end)
    if okl and l1 then table.insert(lists, {"slots", l1}) else note_err("slot_list", l1) end
    local oks, l2 = pcall(function() return region:settlement():slot_list() end)
    if oks and l2 then table.insert(lists, {"settlement slots", l2}) end
    for _, ll in ipairs(lists) do
      if best then break end
      local okn, n = pcall(function() return ll[2]:num_items() end)
      if not okn then note_err("num_items", n) n = 0 end
      for i = 0, (tonumber(n) or 0) - 1 do
        local oki, slot = pcall(function() return ll[2]:item_at(i) end)
        local name = oki and sotr_est_slot_building(slot) or nil
        if not oki then note_err("item_at", slot) end
        if name then
          if #seen < 4 then seen[#seen + 1] = name end
          local lvl = level_of(name)
          if lvl and (not best or lvl > best) then best = lvl; how = rr[1] .. ", " .. ll[1] end
        end
      end
    end
    if best == nil and SOTR_EST_MAIN then
      for key, n in pairs(SOTR_EST_MAIN) do
        local oke, yes = pcall(function() return region:building_exists(key) end)
        if oke and yes == true and (not best or n > best) then best = n; how = "building_exists(" .. key .. ")" end
      end
    end
  end
  SOTR_EST_LEVEL_CACHE[region_name] = {turn = turn, lvl = best}
  if SOTR_EST_LEVEL_LOGGED[region_name] ~= tostring(best) then
    SOTR_EST_LEVEL_LOGGED[region_name] = tostring(best)
    sotr_est_log(string.format("%s: the town is at level %s%s%s", tostring(region_name), tostring(best),
      how and (", read from " .. how) or "",
      best == nil and ("; buildings seen: " .. (#seen > 0 and table.concat(seen, ", ") or "none")
        .. (#errs > 0 and ("; errors: " .. table.concat(errs, "; ")) or "")) or ""))
  end
  return best
end

-- The level that opens a slot, if the slot is still shut (nil: open).
function sotr_est_slot_shut(region_name, idx)
  local need = sotr_est_locks(region_name)[idx]
  if not need then return nil end
  if SOTR_EST[region_name] and SOTR_EST[region_name][idx] then return nil end
  local lvl = sotr_est_town_level(region_name)
  if lvl and lvl < need then return need end
  return nil
end

function sotr_est_icon_of(key, tier)
  local icons = SOTR_EST_ICONS[key] or {}
  return icons[math.max(1, math.min(SOTR_EST_TIERS, tier or 1))]
end

-- The card's tooltip: the estate, its tier and what it gives.
function sotr_est_card_tip(rname, idx, kind, s)
  local c = s and SOTR_EST_CHAINS[s.c]
  if not c then
    return SOTR_EST_SLOT_NAMES[kind] .. " slot||Empty. Click to see what can be built here."
  end
  local tier = (s.t or 0) > 0 and s.t or s.b
  local tip = sotr_est_cname(c, tier) .. " " .. SOTR_EST_ROMAN[tier] .. ": " .. (c.tiers[tier] or "")
  local body = {}
  if (s.t or 0) > 0 then table.insert(body, sotr_est_tier_text(c, s.t)) end
  local st = sotr_est_status(s)
  if st ~= "" then table.insert(body, st) end
  return tip .. "||" .. table.concat(body, "\n\n")
end

function sotr_est_draw()
  SOTR_EST_GEN = SOTR_EST_GEN + 1
  local a = sotr_est_anchor()
  if not a then sotr_est_close() return end
  local root = cm:ui_root()
  local strip = UIComponent(root:Find("SotR_Est_Strip"))
  local skin = UIComponent(strip:Find("SotR_Est_Skin"))
  local side = UIComponent(strip:Find("SotR_Est_Side"))
  local view = UIComponent(strip:Find("SotR_Est_View"))
  skin:DestroyChildren(); side:DestroyChildren(); view:DestroyChildren()
  SOTR_EST_OPT_IDS = {}
  local rname = SOTR_EST_REGION
  local region = cm:model():world():region_manager():region_by_key(rname)
  local owner = region:owning_faction()
  local oname = owner:name()
  local me = cm:get_local_faction()
  local mine = oname == me
  pcall(sotr_est_scan_raids)
  local X, Y = a.x, a.y
  local PY = Y + SOTR_EST_HEAD
  local layout = sotr_est_layout(rname)
  local slots = SOTR_EST[rname] or {}
  local sel = SOTR_EST_SEL and layout[SOTR_EST_SEL] and SOTR_EST_SEL or nil
  local money = sotr_est_treasury(me)
  local inc = SOTR_EST_INCOME[oname]
  -- the skin, as the settlement panel's (0.8.14: every piece built as the
  -- settlement panel builds the same image: the parchment keeps its torn
  -- left edge and the corner piece its right one, the plate keeps its ends;
  -- 0.8.12's copies tiled the images and broke them where they repeated)
  sotr_ui_piece(skin, sotr_est_id("SotR_Est_k1"), "frame", X, Y, SOTR_EST_W, SOTR_EST_H)
  sotr_ui_piece(skin, sotr_est_id("SotR_Est_k2"), "parch", X + 8, PY, SOTR_EST_W - 16, SOTR_EST_PARCH)
  sotr_ui_piece(skin, sotr_est_id("SotR_Est_k3"), "parchc", X + SOTR_EST_W - 8 - 161, PY, 161, SOTR_EST_PARCH)
  sotr_ui_art(skin, sotr_est_id("SotR_Est_k4"), "sotr_k_hbar2", X + 8, PY - 10)
  sotr_ui_art(skin, sotr_est_id("SotR_Est_k5"), "sotr_k_hbar2", X + 8, PY + SOTR_EST_PARCH - 9)
  sotr_ui_piece(skin, sotr_est_id("SotR_Est_k6"), "plate2", X + 252, Y - 18, 360, 50)
  sotr_ui_text(skin, sotr_est_id("SotR_Est_title"), "sect", "Estates of " .. sotr_region_title(rname), X + 272, Y - 4, 320, "center")
  -- the gold tab: the province's prosperity (0.8.15; town wealth before)
  local pv = math.floor(sotr_prosp_of(rname) + 0.5)
  local PL = SOTR_PROSP_LEVELS[sotr_prosp_level(pv)]
  local town_tip = "Prosperity: " .. PL.name .. "||" .. sotr_prosp_tip(rname)
  sotr_ui_piece(skin, sotr_est_id("SotR_Est_k7"), "tab", X + 262, Y + 22, 340, 39, town_tip)
  -- in the light capitals the settlement's own gold tab uses, centred in the tab
  local town_text = string.format("Prosperity: %s  %d", PL.name, pv)
  if sotr_ui_width("para", town_text) > 290 then town_text = string.format("%s  %d", PL.name, pv) end
  sotr_ui_text(skin, sotr_est_id("SotR_Est_town"), "para", town_text, X + 287, Y + 30, 290, "center", town_tip)
  local info = SOTR_EST_REGIONS[rname] or {c = 0}
  local kind_text = (info.c or 0) >= 3 and "Island province" or ((info.c or 0) > 0 and "Coastal province" or "Inland province")
  if SOTR_EST_RAIDED[rname] then kind_text = kind_text .. ", raided" end
  sotr_est_text(skin, sotr_est_id("SotR_Est_kind"), "light", kind_text, X + 28, Y + 30, 226,
    SOTR_EST_RAIDED[rname] and "Raided||The estates make half while raiders stay in the province, and two are damaged each turn (the Lighthouse & Coastal Watch and then the Watchtowers last)."
      or "The province's estates||Farms, mines, crops, guilds, roads, the coast and the province's monastery: ten estates of four tiers each, beside the settlement's own buildings.")
  if mine then
    -- 0.8.15: the estates' wealth joins the region's, as a share of it
    -- 0.8.16: as wealth a turn ("Estates: +135% wealth" said little to a new player)
    -- 0.8.17: their wealth (a building's wealth, not "a turn") and the
    -- prosperity they add each turn, on two lines
    local here = sotr_est_region_wealth(rname)
    local okp, pros = pcall(SotR_Estates_Town, rname)
    pros = (okp and tonumber(pros)) or 0
    local parts = {}
    for _, a in ipairs(sotr_est_active(rname)) do
      local c = SOTR_EST_CHAINS[a[1]]
      local w = (c and c.wealth and c.wealth[a[2]]) or 0
      local p = (c and c.town and c.town[a[2]]) or 0
      if w > 0 or p > 0 then
        local bits = {}
        if w > 0 then table.insert(bits, string.format("wealth +%d", w)) end
        if p > 0 then table.insert(bits, string.format("prosperity +%d a turn", p)) end
        table.insert(parts, string.format("%s %s: %s", sotr_est_cname(c, a[2]), SOTR_EST_ROMAN[a[2]], table.concat(bits, ", ")))
      end
    end
    local okbt, bt = pcall(sotr_bank_town, rname)   -- 0.8.18
    if okbt and tonumber(bt) and bt > 0 then
      table.insert(parts, string.format("The realm's Banking House: prosperity +%d a turn", bt))
    end
    local tip = string.format("Estates||This province's estates add %d to its wealth%s, counted with the rest of its wealth: taxed at your tax rate and shown in your income each turn. They also add %d to its prosperity each turn.%s%s",
      here, SOTR_EST_RAIDED[rname] and " (half, while raiders are in the province)" or "", math.floor(pros + 0.5),
      #parts > 0 and ("\n\n" .. table.concat(parts, "\n")) or "",
      inc and string.format("\n\nAll your estates: wealth +%d.", inc.wealth or 0) or "")
    local line1 = here > 0 and string.format("Estates: +%d wealth", here) or "Estates: no wealth yet"
    local line2 = pros > 0 and string.format("+%d prosperity a turn", math.floor(pros + 0.5)) or nil
    if line2 then
      sotr_est_text(skin, sotr_est_id("SotR_Est_pay"), "light", line1, X + 612, Y + 21, 224, tip, "right")
      sotr_est_text(skin, sotr_est_id("SotR_Est_pay2"), "light", line2, X + 612, Y + 39, 224, tip, "right")
    else
      sotr_est_text(skin, sotr_est_id("SotR_Est_pay"), "light", line1, X + 612, Y + 30, 224, tip, "right")
    end
  elseif not mine then
    sotr_est_text(skin, sotr_est_id("SotR_Est_pay"), "light", "Held by " .. sotr_faction_title(oname), X + 612, Y + 30, 224, nil, "right")
  end
  -- the ten estates
  local cx0, cy0 = X + math.floor((SOTR_EST_W - (5 * SOTR_EST_PITCH_X - 4)) / 2), PY + 16
  local cards = {}
  local place = sotr_est_places(rname)   -- 0.8.22
  for idx, kind in ipairs(layout) do
    local p = (place[idx] or idx) - 1
    local col, row = p % 5, math.floor(p / 5)
    local x, y = cx0 + col * SOTR_EST_PITCH_X, cy0 + row * SOTR_EST_PITCH_Y
    cards[idx] = {x = x, y = y}
    local s = slots[idx]
    local c = s and SOTR_EST_CHAINS[s.c]
    local tip = sotr_est_card_tip(rname, idx, kind, s)
    if not c then
      local shut = sotr_est_slot_shut(rname, idx)
      if shut then
        tip = SOTR_EST_SLOT_NAMES[kind] .. " slot||Opens when " .. sotr_region_title(rname) .. " grows to level "
          .. (SOTR_EST_ROMAN[shut] or tostring(shut)) .. ". Three slots open as the town grows: farmland at level II, a coastal slot (farmland inland) at level III and infrastructure at level IV."
      end
      sotr_est_draw_card(side, tostring(idx), x, y, {empty = true, kind = kind, shut = shut, tip = tip, selected = sel == idx})
    else
      local tier = (s.t or 0) > 0 and s.t or s.b
      local busy = (s.b or 0) > 0 or (s.dm or 0) > 0
      local shown = s.nc and (s.b or 0) > 0 and s.nc or s.c
      sotr_est_draw_card(side, tostring(idx), x, y, {kind = kind, tip = tip, selected = sel == idx,
        icon = sotr_est_icon_of(s.c, tier), tier = tier, busy = busy, token = busy and ((s.dm or 0) > 0 and 1 or (s.n or 1)) or nil,
        damaged = (s.x or 0) > 0, upgrade = mine and sotr_est_can_upgrade(rname, owner, idx, s, money)})
    end
  end
  pcall(sotr_est_draw_box, rname, region, owner, mine, sel, layout, slots)
  if not sel or not mine then return end
  if not slots[sel] and sotr_est_slot_shut(rname, sel) then return end   -- 0.8.14: nothing to build yet
  -- the menu above the strip, as the settlement's build menu opens above its
  -- panel: a solid frame and parchment, a title, and a card for each choice
  -- with its name and its cost and time (or why it cannot be built) beneath
  local kind = layout[sel]
  local s = slots[sel]
  local options = {}
  local title
  local function card_option(id, key, tier, tip, convert, verb)
    local o = SOTR_EST_CHAINS[key]
    local locked = not sotr_est_tech_ok(owner, key, tier)
    local town_short = not sotr_est_town_ok(rname, key, tier)   -- 0.8.16: a Guild above the town's level
    local cost = o.cost[tier] or 0
    local turns = o.turns[tier] or 1
    tip = tip .. string.format("\n\nCost %d, %d turn%s.", cost, turns, turns == 1 and "" or "s")
    -- 0.8.14: the cost and time only; the card is shaded when the treasury
    -- cannot pay, as the game's build menu shades it
    local sub = string.format("%d  -  %d turn%s", cost, turns, turns == 1 and "" or "s")
    if town_short then
      tip = tip .. "\n" .. string.format("A Guild cannot be of a higher tier than the settlement: this needs a level %s settlement.", SOTR_EST_ROMAN[tier])
      sub = "Town level " .. SOTR_EST_ROMAN[tier]
      locked = true
    elseif locked then
      tip = tip .. "\n" .. sotr_est_tech_text(key, tier)
      sub = "Needs research"
    elseif money < cost then
      tip = tip .. "\nNot enough money in the treasury."
    end
    if not locked and not town_short then   -- 1.0.1: the research it needs, done
      local okd, done = pcall(sotr_est_tech_done, owner, key, tier)
      if okd and done then tip = tip .. string.char(10) .. done end
    end
    table.insert(options, {id = id, icon = sotr_est_icon_of(key, tier), tier = tier, kind = kind, tip = tip,
      locked = locked or money < cost, convert = convert, label = (verb or "") .. sotr_est_cname(o, tier) .. " " .. SOTR_EST_ROMAN[tier],
      sub = sub})
  end
  if not s then
    title = SOTR_EST_SLOT_NAMES[kind] .. " slot"   -- 0.8.16: "Infrastructure slot", not "Build in the infrastructure slot"
    -- MK1212's farms share one picture at tier I and branch at tier II, so a
    -- choice whose tier I picture another choice also has shows its tier II picture
    local keys = sotr_est_options(rname, owner, kind)
    local shared = {}
    for _, key in ipairs(keys) do
      local i1 = (SOTR_EST_ICONS[key] or {})[1]
      if i1 then shared[i1] = (shared[i1] or 0) + 1 end
    end
    for _, key in ipairs(keys) do
      local o = SOTR_EST_CHAINS[key]
      local later
      local branches = SOTR_EST_TREE and SOTR_EST_TREE[key .. ":1"]
      if branches then
        local names = {}
        for _, b in ipairs(branches) do
          if sotr_est_allowed(b, rname, owner, kind) then table.insert(names, sotr_est_cname(SOTR_EST_CHAINS[b], 2)) end
        end
        later = "\n\nAt tier II it becomes one of: " .. table.concat(names, ", ") .. "."
      else
        later = "\n\nAt tier IV (" .. o.tiers[4] .. "):\n" .. sotr_est_tier_text(o, 4)
      end
      card_option("SotR_Est_O_" .. key, key, 1, sotr_est_cname(o, 1) .. " I: " .. o.tiers[1] .. "||" .. o.text .. "\n\n" .. sotr_est_tier_text(o, 1) .. later)
      local i1 = (SOTR_EST_ICONS[key] or {})[1]
      if i1 and (shared[i1] or 0) > 1 then options[#options].icon = sotr_est_icon_of(key, 2) end
    end
  else
    local tier = (s.t or 0) > 0 and s.t or s.b
    title = sotr_est_cname(SOTR_EST_CHAINS[s.c], tier) .. " " .. SOTR_EST_ROMAN[tier]
    if (s.dm or 0) > 0 then
      table.insert(options, {id = "SotR_Est_K", special = "dismantle", label = "Call off", sub = "the demolition",
        tip = "Call off the demolition||The estate stays as it is."})
    elseif (s.b or 0) > 0 then
      table.insert(options, {id = "SotR_Est_K", special = "dismantle", label = "Cancel", sub = string.format("refund %d", s.p or 0),
        tip = string.format("Cancel construction||Stop building and get the %d back.", s.p or 0)})
    elseif (s.x or 0) > 0 then
      local cost = sotr_est_repair_cost(s)
      -- 1.0.1: a damaged estate can be pulled down without repairing it first
      local down = s.t > 1 and (sotr_est_cname(SOTR_EST_CHAINS[s.c], s.t - 1) .. " " .. SOTR_EST_ROMAN[s.t - 1]) or "an empty slot"
      table.insert(options, {id = "SotR_Est_X", special = "dismantle", label = "Demolish", sub = "to " .. down,
        tip = "Demolish||Takes the damaged estate down to " .. down .. " at the end of the turn, without repairing it: the damage goes with the tier pulled down. Nothing is refunded."})
      table.insert(options, {id = "SotR_Est_R", special = "repair", locked = money < cost, label = "Repair",
        sub = tostring(cost),
        tip = string.format("Repair||Raiders damaged this estate; it makes and gives nothing until it is repaired.\n\nCost %d.", cost)})
    else
      local down = s.t > 1 and (sotr_est_cname(SOTR_EST_CHAINS[s.c], s.t - 1) .. " " .. SOTR_EST_ROMAN[s.t - 1]) or "an empty slot"
      table.insert(options, {id = "SotR_Est_X", special = "dismantle", label = "Demolish", sub = "to " .. down,
        tip = "Demolish||Takes the estate down to " .. down .. " at the end of the turn. Nothing is refunded; the estate works until then."})
      if s.t < SOTR_EST_TIERS then
        local t = s.t + 1
        local nexts = sotr_est_next(s.c, s.t)
        for _, key in ipairs(nexts) do
          local nc = SOTR_EST_CHAINS[key]
          if nc and nc.cost[t] and sotr_est_allowed(key, rname, owner, kind) then
            local same = key == s.c and #nexts == 1
            card_option(same and "SotR_Est_U" or ("SotR_Est_B_" .. key), key, t,
              (same and "Upgrade to " or "Grow into ") .. sotr_est_cname(nc, t) .. " " .. SOTR_EST_ROMAN[t] .. ": " .. nc.tiers[t] .. "||" .. nc.text .. "\n\n" .. sotr_est_tier_text(nc, t))
          end
        end
      end
      for _, key in ipairs(sotr_est_conversions(rname, owner, sel)) do
        local nc = SOTR_EST_CHAINS[key]
        card_option("SotR_Est_V_" .. key, key, s.t,
          "Convert to " .. sotr_est_cname(nc, s.t) .. " " .. SOTR_EST_ROMAN[s.t] .. ": " .. nc.tiers[s.t] .. "||" .. nc.text .. "\n\n" .. sotr_est_tier_text(nc, s.t)
            .. "\n\nThe " .. sotr_est_cname(SOTR_EST_CHAINS[s.c], s.t) .. " works until the new estate is finished.", true)
      end
    end
  end
  if #options == 0 then return end
  pcall(sotr_est_draw_menu, view, root, X, Y, title, options)
end

-- The menu panel: up to six cards a row, as many rows as the room above the
-- strip allows (at most three). Each size of panel is a piece of its own.
SOTR_EST_MENU_CELL_W, SOTR_EST_MENU_CELL_H = 124, 132   -- card 76, name 2 x 16, cost 16
SOTR_EST_MENU_TOP = 72   -- keep clear of the game's top bar
function sotr_est_menu_size(cols, rows)
  return 24 + cols * SOTR_EST_MENU_CELL_W, 52 + rows * SOTR_EST_MENU_CELL_H + 12
end

function sotr_est_draw_menu(view, root, X, Y, title, options)
  local n = #options
  local room = Y - 26 - SOTR_EST_MENU_TOP
  local max_rows = 3
  while max_rows > 1 and select(2, sotr_est_menu_size(6, max_rows)) > room do max_rows = max_rows - 1 end
  local cols = math.min(6, n)
  local rows = math.ceil(n / cols)
  if rows > max_rows then rows = max_rows end
  -- fewer columns when the cards would leave a short last row
  while cols > 1 and math.ceil(n / (cols - 1)) <= rows do cols = cols - 1 end
  local shown = math.min(n, cols * rows)
  -- 0.8.14: the panel at least as wide as its title ("Royal Reserve I" was
  -- cut short over a single card); the cards sit in the middle
  local used = cols
  while cols < 6 and select(1, sotr_est_menu_size(cols, rows)) - 32 < sotr_ui_width("sect", title) do cols = cols + 1 end
  local pad = math.floor((cols - used) * SOTR_EST_MENU_CELL_W / 2)
  local pw, ph = sotr_est_menu_size(cols, rows)
  local px = X + math.floor((SOTR_EST_W - pw) / 2)
  local py = math.max(SOTR_EST_MENU_TOP, Y - 26 - ph)
  sotr_ui_piece(view, sotr_est_id("SotR_Est_m1"), "frame", px, py, pw, ph)
  sotr_ui_piece(view, sotr_est_id("SotR_Est_m2"), "ptile", px + 8, py + 44, pw - 16, ph - 52)
  sotr_ui_piece(view, sotr_est_id("SotR_Est_m3"), "hbar", px + 8, py + 34, pw - 16, 19)
  sotr_ui_text(view, sotr_est_id("SotR_Est_mt"), "sect", title, px + 16, py + 10, pw - 32, "center")
  for k = 1, shown do
    local o = options[k]
    local col, row = (k - 1) % used, math.floor((k - 1) / used)
    local cx, cy = px + 12 + pad + col * SOTR_EST_MENU_CELL_W, py + 52 + 10 + row * SOTR_EST_MENU_CELL_H
    SOTR_EST_OPT_IDS[k] = o.id
    sotr_est_draw_card(view, "Q" .. k, cx + 8, cy, o)
    local pic = view:Find(sotr_est_id("SotR_Est_PQ" .. k))
    if pic then pcall(function() UIComponent(pic):SetTooltipText(o.tip) end) end
    -- the name on up to two lines, then the cost and time (or why not)
    local cw = SOTR_EST_MENU_CELL_W - 4
    -- 0.8.16: two lines of name and the cost fit above the frame's lower edge
    local ny = sotr_ui_para(view, sotr_est_id("SotR_Est_LQ" .. k), nil, o.label or "", cx + 2, cy + 77, cw, 15, 2, "center", o.tip)
    if o.sub and o.sub ~= "" then
      sotr_ui_text(view, sotr_est_id("SotR_Est_MQ" .. k), "small", o.sub, cx + 2, ny + 1, cw, "center", o.tip)
    end
  end
  if shown < n then
    sotr_ui_text(view, sotr_est_id("SotR_Est_more"), "small", string.format("and %d more: pick an estate with fewer choices", n - shown),
      px + 16, py + ph - 20, pw - 32, "center")
  end
end

-- Where the building box goes: just above the game's own province panel at
-- the bottom left (Public order, Food, Income, Province effects), at its left
-- edge, so neither covers the other.
function sotr_est_box_anchor(root)
  local okb, sw, sh = pcall(function() return root:Bounds() end)
  if not okb or type(sh) ~= "number" then sw, sh = 1920, 1080 end
  for _, name in ipairs({"province_info", "info_panel_holder"}) do
    local ok, x, y, w, h = pcall(function()
      local c = root:Find(name)
      if not c then return nil end
      c = UIComponent(c)
      if not c:Visible() then return nil end
      local cx, cy = c:Position()
      local cw, ch = c:Bounds()
      return cx, cy, cw, ch
    end)
    if ok and type(x) == "number" and type(y) == "number" and y > 200 then
      return math.max(4, x), y - 6, sw, sh
    end
  end
  return 8, sh - 300, sw, sh
end

-- 0.8.13: the game's "Province Effects" row at the bottom left draws one icon
-- for every effect bundle on the region, and State of the Realm puts several
-- on a province (one for each kind and tier of estate, goods from trade nodes,
-- trade and town wealth, growth), each of which its own panels already show.
-- Those icons are hidden from the row, and the game's and MK1212's own icons
-- are set in one row, in their order, centred where the game centres it. The
-- game names each icon after its bundle, as in the top bar's effect list. The
-- row is found by name under the province panel: no walk through the
-- interface and no re-layout. Should the kept icons still not fit, even drawn
-- closer together, the row is hidden rather than left to run off the screen.
SOTR_FX_LOGGED = 0
SOTR_FX_HID_ROW = false

function sotr_fx_rect(c)
  local ok, x, y = pcall(function() return c:Position() end)
  local okb, w, h = pcall(function() return c:Bounds() end)
  if ok and okb and type(x) == "number" and type(y) == "number" and type(w) == "number" and type(h) == "number" then
    return x, y, w, h
  end
end

-- 0.8.14: 0.8.13 found nothing in the game (it never logged a pass), so the
-- row is now looked for three ways, and the first passes of each session say
-- what each way found: the row's own holder (only the province panel has
-- one), the province panel, and one of our own icons on the selected
-- province, found by its bundle's name (its list is the row). A list is only
-- taken when it sits at the bottom left, where the province panel is.
SOTR_FX_PROBES = 0

-- 0.8.16: the Province Effects row. 0.8.13 to 0.8.15 looked for the row by
-- name (effects_row, province_info) and found only a hidden, empty row, so
-- nothing was tidied. The row is now found from one of our own icons: the
-- game names each icon after its bundle, so a walk through the interface
-- finds an icon named sotr_bundle_... standing at the bottom left, and its
-- holder is the row. The way down to it (each step's name) is kept for the
-- session, never the component itself (a panel the game rebuilds would leave
-- a kept handle pointing at nothing). Our icons are hidden there except the
-- province's prosperity and its estates' wealth; the game's and MK1212's own
-- icons stay, set closer together if they would not fit.
SOTR_FX_PATH = nil      -- names from the root down to the row, this session
SOTR_FX_SAMPLED = false
SOTR_FX_HEADING = nil   -- 0.8.17: the walk's index of the "Province Effects" heading

function sotr_fx_keep(id)
  return string.sub(id, 1, 23) == "sotr_bundle_prosperity_" or string.sub(id, 1, 22) == "sotr_bundle_estwealth_"
end

function sotr_fx_at_bottom_left(c)
  local x, y = sotr_fx_rect(c)
  return x and y and y > 600 and x < 700
end

-- Follows the kept names down from the root.
function sotr_fx_follow(root, path)
  local c = root
  for _, id in ipairs(path) do
    local okf, f = pcall(function() return c:Find(id) end)
    if not okf or not f then return nil end
    c = UIComponent(f)
  end
  return c
end

-- 0.8.21: no walk through the interface. Walking it from Lua crashed the game
-- (+0x214f348: September, 17 December, 19 December); only names are followed.

function sotr_fx_list(root)
  local notes = {}
  if SOTR_FX_PATH then
    local c = sotr_fx_follow(root, SOTR_FX_PATH)
    if c and sotr_fx_at_bottom_left(c) then return c, "its names, kept from before", nil, notes end
    SOTR_FX_PATH = nil
  end
  -- 1.0.11: the game's row by its own name, as the top bar's list is found
  local okr, row = pcall(function() return root:Find("effects_row") end)
  if okr and row then
    local c = UIComponent(row)
    local x, y, w, h = sotr_fx_rect(c)
    local okn, n = pcall(function() return c:ChildCount() end)
    if sotr_fx_at_bottom_left(c) then return c, "its name (effects_row)", nil, notes end
    table.insert(notes, string.format("effects_row at %s,%s %sx%s, %s icons: not at the bottom left", tostring(x), tostring(y),
      tostring(w), tostring(h), tostring(okn and n or "?")))
  else
    table.insert(notes, "no effects_row")
  end
  return nil, nil, nil, notes
end

-- 1.0.11: what an icon of the row says of itself (its name, size and tooltip
-- where the game gives it), and the row's holders, once a session
SOTR_FX_DESCRIBED = false
function sotr_fx_describe(l)
  if SOTR_FX_DESCRIBED then return end
  SOTR_FX_DESCRIBED = true
  local up, c = {}, l
  for _ = 1, 8 do
    local okp, p = pcall(function() return c:Parent() end)
    if not okp or not p then break end
    c = UIComponent(p)
    local okid, id = pcall(function() return c:Id() end)
    table.insert(up, okid and tostring(id) or "?")
  end
  local icons = {}
  local okn, n = pcall(function() return l:ChildCount() end)
  for i = 0, math.min(29, (okn and n or 0) - 1) do
    pcall(function()
      local k = UIComponent(l:Find(i))
      local id = tostring(k:Id())
      local x, y, w, h = sotr_fx_rect(k)
      local okt, tip = pcall(function() return k:GetTooltipText() end)
      local oks, st = pcall(function() return k:GetStateText() end)
      local text = (okt and type(tip) == "string" and tip ~= "") and tip or ((oks and type(st) == "string") and st or "")
      text = string.gsub(text, "[%c|]", " ")
      table.insert(icons, string.format("%s %sx%s%s%s", id, tostring(w), tostring(h), k:Visible() and "" or " (hidden)",
        text ~= "" and (" [" .. string.sub(text, 1, 40) .. "]") or ""))
    end)
  end
  sotr_est_log(string.format("province effects row: in %s; %d icons: %s", table.concat(up, " < "), okn and n or -1, table.concat(icons, "; ")))
end

function sotr_est_tidy_effects(why)
  local root = cm:ui_root()
  local l, route, _, notes = sotr_fx_list(root)
  if SOTR_FX_PROBES < 1 then
    SOTR_FX_PROBES = SOTR_FX_PROBES + 1
    sotr_est_log("province effects (" .. tostring(why) .. "): " .. (route and ("row found by " .. route) or "no row found")
      .. (#notes > 0 and ("; " .. table.concat(notes, "; ")) or ""))
  end
  if not l then return end
  pcall(sotr_fx_describe, l)   -- 1.0.11
  local ours, kept, ids, iw = 0, {}, {}, nil
  for i = 0, l:ChildCount() - 1 do
    local c = UIComponent(l:Find(i))
    local id = tostring(c:Id())
    if #ids < 20 then ids[#ids + 1] = id end
    if string.sub(id, 1, 5) == "sotr_" and not sotr_fx_keep(id) then
      if c:Visible() then c:SetVisible(false) end
      ours = ours + 1
    elseif id ~= "template_effect" and c:Visible() then
      local cx, cy, cw = sotr_fx_rect(c)
      if cx then
        kept[#kept + 1] = {c = c, x = cx, y = cy}
        iw = iw or cw
      end
    end
  end
  -- one row, centred where the game centred it; the icons are set closer
  -- together when they would not fit the panel (never hidden)
  local lx, _, lw = sotr_fx_rect(l)
  local avail = 300
  local okp, pp = pcall(function() return UIComponent(UIComponent(l:Parent()):Parent()) end)
  if okp and pp then
    local _, _, pw = sotr_fx_rect(pp)
    if pw and pw >= 160 and pw <= 520 then avail = pw - 28 end
  end
  iw = (iw and iw > 4 and iw < 80) and iw or 24
  local k, pitch = #kept, iw + 2
  if ours == 0 then   -- 1.0.11: none of ours named in the row: the game's row left as the game laid it
    if SOTR_FX_LOGGED < 6 then
      SOTR_FX_LOGGED = SOTR_FX_LOGGED + 1
      sotr_est_log(string.format("province effects (%s): none of State of the Realm's icons named in the row; %d icons left as they are; icons: %s",
        tostring(why), k, table.concat(ids, " ")))
    end
    return
  end
  if k > 1 and (k - 1) * pitch + iw > avail then pitch = math.max(math.floor(iw * 0.6), math.floor((avail - iw) / (k - 1))) end
  local cx0 = (lx and lw and lw > 0) and (lx + lw / 2) or (lx or 0) + avail / 2
  table.sort(kept, function(a, b) return a.x < b.x end)
  local x0 = math.floor(cx0 - ((k - 1) * pitch + iw) / 2 + 0.5)
  local moved = 0
  for j, e in ipairs(kept) do
    local tx = x0 + (j - 1) * pitch
    if tx ~= e.x then
      pcall(function() sotr_move(e.c, tx, e.y) end)
      moved = moved + 1
    end
  end
  pcall(SotR_Trace, string.format("province effects tidied: %d ours hidden, %d kept, %d moved", ours, k, moved))
  if SOTR_FX_LOGGED < 6 then
    SOTR_FX_LOGGED = SOTR_FX_LOGGED + 1
    sotr_est_log(string.format("province effects (%s): %d of State of the Realm's icons hidden, %d kept (%d moved), pitch %d (room %d); icons: %s",
      tostring(why), ours, k, moved, pitch, math.floor(avail), table.concat(ids, " ")))
  end
end

SOTR_EST_BOX_HEIGHTS = {380, 420, 460, 500, 540, 580, 620, 660, 700, 740, 780, 820}

-- The building box (0.8.12, laid out again in 0.8.13): the chosen estate as
-- the game shows a settlement building: its name, the picture in its frame
-- with the tier numeral, the estate's kind between the game's red rules, its
-- description in italics, and each effect with its icon. Every text is
-- wrapped to the box; effects that do not fit are counted at the bottom.
function sotr_est_draw_box(rname, region, owner, mine, sel, layout, slots)
  local root = cm:ui_root()
  local box = UIComponent(root:Find("SotR_Est_Box"))
  box:DestroyChildren()
  if not sel then box:SetVisible(false) return end
  local s = slots[sel]
  local kind = layout[sel]
  local c = s and SOTR_EST_CHAINS[s.c]
  local bx, bottom = sotr_est_box_anchor(root)
  local W = SOTR_EST_BOX_W
  local x0, w0 = bx + 18, W - 36
  -- the height the box needs, then the smallest of its sizes that holds it
  -- (or the largest the room above the province panel allows)
  local tier0 = s and (((s.t or 0) > 0) and s.t or s.b) or 0
  local need = 18 + 26 + 24 + 156 + 4 + 18 + 22 + 24 + 16
  local shut0 = (not c) and sotr_est_slot_shut(rname, sel)
  local desc0 = c and c.text or ("An empty " .. string.lower(SOTR_EST_SLOT_NAMES[kind]) .. " slot." .. (mine and " Choose an estate in the menu above the strip." or ""))
  if shut0 then
    desc0 = "This slot opens when " .. sotr_region_title(rname) .. " grows to level " .. (SOTR_EST_ROMAN[shut0] or tostring(shut0)) .. "."
  end
  need = need + math.min(3, #sotr_ui_wrap("ital", desc0, w0)) * 17
  local st0 = sotr_est_status(s)
  if st0 ~= "" then need = need + math.min(2, #sotr_ui_wrap(nil, st0, w0)) * 17 + 4 end
  if c and (s.t or 0) > 0 then
    for part in string.gmatch(c.fx[s.t] or "", "[^;]+") do
      need = need + math.max(24, #sotr_ui_wrap(nil, (string.gsub(part, "^%s+", "")), w0 - 30) * 16 + 4)
    end
  end
  local H = nil
  for _, h in ipairs(SOTR_EST_BOX_HEIGHTS) do
    if bottom - h >= SOTR_EST_MENU_TOP and (not H or H < need) then H = h end
  end
  H = H or SOTR_EST_BOX_HEIGHTS[1]
  local by = math.max(4, bottom - H)
  local gen = SOTR_EST_GEN
  local function id(n) return "SotR_Est_b" .. n .. "#" .. gen end
  sotr_ui_piece(box, id("bg"), "ptile", bx + 6, by + 6, W - 12, H - 12)
  sotr_ui_piece(box, id("fr"), "radar", bx, by, W, H)
  local y = by + 18
  local tier = tier0
  local title = c and (sotr_est_cname(c, tier) .. " " .. SOTR_EST_ROMAN[tier]) or (SOTR_EST_SLOT_NAMES[kind] .. " slot")
  sotr_ui_text(box, id("t"), "head", title, x0, y, w0, "center")
  y = y + 26
  sotr_ui_text(box, id("loc"), "ital", "Province of " .. sotr_region_title(rname), x0, y, w0, "center")
  y = y + 24
  -- the picture in its frame
  local fw, fh = 236, 156
  local fx = bx + math.floor((W - fw) / 2)
  -- 0.8.14: the frame built as the game's building box builds it (0.8.13's
  -- tiled the card frame into four panes)
  sotr_ui_piece(box, id("pf"), "bframe", fx, y, fw, fh)
  local icon = c and sotr_est_icon_of(s.c, tier)
  if icon then
    sotr_ui_art(box, id("pic"), "sotr_estd_" .. icon, fx + 8, y + 8)
    if (s.b or 0) > 0 or (s.dm or 0) > 0 then sotr_ui_piece(box, id("veil"), "veil2", fx + 8, y + 8, 220, 140) end
    if (s.x or 0) > 0 then sotr_ui_piece(box, id("dmg"), "dmg", fx + 8, y + 8, 220, 140) end
    if tier >= 1 then sotr_ui_art(box, id("num"), "sotr_k_num" .. tier, fx + 16, y + fh - 34) end
  else
    sotr_ui_piece(box, id("pic"), "emptybig", fx + 8, y + 8, 220, 140)
    if shut0 then
      sotr_ui_art(box, id("plus"), "sotr_k_lockbig", fx + math.floor(fw / 2) - 25, y + math.floor(fh / 2) - 25)
    else
      sotr_ui_art(box, id("plus"), "sotr_k_plus", fx + math.floor(fw / 2) - 23, y + math.floor(fh / 2) - 23)
    end
  end
  y = y + fh + 4
  -- the estate's kind between the red rules
  local kind_name = (c and c.tiers[tier]) or SOTR_EST_SLOT_NAMES[kind]
  sotr_ui_piece(box, id("r1"), "rule", x0, y, w0, 19)
  y = y + 18
  sotr_ui_text(box, id("k"), nil, kind_name, x0, y, w0, "center")
  y = y + 20
  y = sotr_ui_para(box, id("d"), "ital", desc0, x0, y, w0, 17, 3, "center")
  sotr_ui_piece(box, id("r2"), "rule", x0, y + 2, w0, 19)
  y = y + 24
  -- status (building, demolishing, damaged, raided)
  local st = sotr_est_status(s)
  if st ~= "" then
    y = sotr_ui_para(box, id("st"), nil, st, x0, y, w0, 17, 2, "center")
    y = y + 4
  end
  -- the effects, each with its icon
  if c and (s.t or 0) > 0 then
    local icons = {}
    for i in string.gmatch((c.fxi and c.fxi[s.t]) or "", "[^;]+") do table.insert(icons, i) end
    local parts = {}
    for part in string.gmatch(c.fx[s.t] or "", "[^;]+") do table.insert(parts, (string.gsub(part, "^%s+", ""))) end
    local limit = by + H - 16
    for k, text in ipairs(parts) do
      local lines = sotr_ui_wrap(nil, text, w0 - 30)
      local need = math.max(24, #lines * 16 + 4)
      local last = k == #parts
      if y + need > limit - (last and 0 or 18) then
        sotr_ui_text(box, id("more"), "small", string.format("and %d more: see the card's tooltip", #parts - k + 1),
          x0, limit - 16, w0, "center")
        break
      end
      local ic = icons[k] or "wealth_positive.png"
      sotr_ui_art(box, id("i" .. k), "sotr_fxi_" .. string.gsub(ic, "%.png$", ""), x0, y)
      for li, line in ipairs(lines) do
        sotr_ui_text(box, id("e" .. k .. "_" .. li), nil, line, x0 + 30, y + 3 + (li - 1) * 16, w0 - 30)
      end
      y = y + need
    end
  end
  box:SetVisible(true)
end

function sotr_est_button()
  local root = cm:ui_root()
  local outer = root:Find("settlement_panel")
  local inner = root:Find("main_settlement_panel")
  local b = root:Find("SotR_Est_Button")
  if not outer or not UIComponent(outer):Visible() or not inner or not UIComponent(inner):Visible() then
    if b then UIComponent(b):SetVisible(false) end
    return
  end
  outer = UIComponent(outer)
  -- 0.8.8: a panel that answers no position is being taken down: leave it alone
  local okp, ox0, oy0 = pcall(function() return outer:Position() end)
  if not okp or type(ox0) ~= "number" or type(oy0) ~= "number" then
    if b then pcall(function() UIComponent(b):SetVisible(false) end) end
    return
  end
  if not b then
    root:CreateComponent("SotR_Est_Button", "UI/new/button_small_decision_map")
    b = root:Find("SotR_Est_Button")
    if not b then return end
  end
  b = UIComponent(b)
  local bw, bh = b:Bounds()
  local help = sotr_est_find_help(outer)
  local x, y, how
  if help then
    x, y = help.x - bw - 10, help.y + math.floor((help.h - bh) / 2)
    how = "beside " .. help.id
  else
    local ox, oy = outer:Position()
    local ow = outer:Bounds()
    x, y = ox + ow - bw - 70, oy + 12
    how = "at the panel's top right"
  end
  sotr_move(b, x, y)
  b:SetVisible(true)
  pcall(function() b:SetTooltipText(SOTR_EST_TIP) end)
  pcall(SotR_Trace, "province button placed")
  if SOTR_EST_BUTTON_LOGGED ~= how then
    SOTR_EST_BUTTON_LOGGED = how
    sotr_est_log(string.format("province button at %d,%d, %s", x, y, how))
  end
  -- the strip opens with the panel
  if SOTR_EST_AUTO and REGION_SELECTED and REGION_SELECTED ~= "" and not SOTR_EST_STEPPED_ASIDE then
    if not SOTR_EST_OPEN or SOTR_EST_REGION ~= REGION_SELECTED then
      sotr_est_open(REGION_SELECTED)
    else
      local okd, errd = pcall(sotr_est_draw)   -- the panel may have moved
      if not okd then sotr_est_log("draw failed: " .. tostring(errd)) end
    end
  end
end

function SotR_Estates_Clicked(context)
  if type(context.string) == "string" and string.sub(context.string, 1, 5) == "SotR_" then pcall(SotR_Trace, "click " .. context.string) end
  local s = string.gsub(tostring(context.string or ""), "#%d+$", "")
  -- 0.8.12: the strip steps aside while the settlement's own build menu is
  -- open (it opens upward, over the strip), and comes back after
  if string.match(s, "^building_slot_%d+$") or s == "button_building_browser" then
    if SOTR_EST_OPEN then SOTR_EST_STEPPED_ASIDE = "build menu"; sotr_est_close() end
    return
  elseif SOTR_EST_STEPPED_ASIDE == "build menu" and string.sub(s, 1, 9) ~= "SotR_Est_" then
    SOTR_EST_STEPPED_ASIDE = nil
    if SOTR_EST_AUTO then pcall(function() cm:add_time_trigger("sotr_est_button", 0.3) end) end
  end
  if s == "SotR_Est_Button" then
    SOTR_EST_STEPPED_ASIDE = nil
    if SOTR_EST_OPEN then
      SOTR_EST_AUTO = false
      sotr_est_close()
    else
      SOTR_EST_AUTO = true
      sotr_est_open(REGION_SELECTED)
    end
    return
  end
  if not SOTR_EST_OPEN then return end
  if string.sub(s, 1, 9) ~= "SotR_Est_" then return end
  local rname = SOTR_EST_REGION
  local me = cm:get_local_faction()
  local acted = false
  local owner_ok, owner = pcall(function() return cm:model():world():region_manager():region_by_key(rname):owning_faction() end)
  if not owner_ok then owner = nil end
  local mine = owner and owner:name() == me
  local sel = SOTR_EST_SEL
  -- a piece of a menu card stands for the card
  local k = string.match(s, "^SotR_Est_[A-Z]Q(%d+)$")
  if k and SOTR_EST_OPT_IDS[tonumber(k)] then s = SOTR_EST_OPT_IDS[tonumber(k)] end
  local idx = string.match(s, "^SotR_Est_[A-Z](%d+)$")
  if idx then
    idx = tonumber(idx)
    if SOTR_EST_SEL == idx then SOTR_EST_SEL = nil else SOTR_EST_SEL = idx end
    acted = true
  elseif mine and sel then
    local slot = (SOTR_EST[rname] or {})[sel]
    local kind = sotr_est_layout(rname)[sel]
    local function start(key, tier, sound, what)
      if sotr_est_allowed(key, rname, owner, kind) and sotr_est_tech_ok(owner, key, tier) and sotr_est_start(rname, sel, key, tier, me) then
        sotr_est_log(string.format("%s %s %s in %s; treasury now %d", what, key, SOTR_EST_ROMAN[tier], rname, sotr_est_treasury(me)))
        pcall(sotr_est_sound, sound)
      end
    end
    if string.sub(s, 1, 11) == "SotR_Est_O_" then
      if not slot then start(string.sub(s, 12), 1, "build", "started") end
    elseif s == "SotR_Est_U" then
      if slot and (slot.b or 0) == 0 and (slot.dm or 0) == 0 and slot.t < SOTR_EST_TIERS then start(slot.c, slot.t + 1, "upgrade", "upgrading") end
    elseif string.sub(s, 1, 11) == "SotR_Est_B_" then
      local key = string.sub(s, 12)
      if slot and (slot.b or 0) == 0 and (slot.dm or 0) == 0 and (slot.t or 0) > 0 and slot.t < SOTR_EST_TIERS then
        for _, k2 in ipairs(sotr_est_next(slot.c, slot.t)) do
          if k2 == key then start(key, slot.t + 1, "upgrade", "growing into"); break end
        end
      end
    elseif string.sub(s, 1, 11) == "SotR_Est_V_" then
      local key = string.sub(s, 12)
      if slot then
        for _, k2 in ipairs(sotr_est_conversions(rname, owner, sel)) do
          if k2 == key then start(key, slot.t, "build", "converting to"); break end
        end
      end
    elseif s == "SotR_Est_R" then
      if sotr_est_repair(rname, sel, me) then
        sotr_est_log(string.format("repaired an estate in %s; treasury now %d", rname, sotr_est_treasury(me)))
        pcall(sotr_est_sound, "repair")
      end
    elseif s == "SotR_Est_K" then
      sotr_est_cancel(rname, sel, me)
      sotr_est_log(string.format("cancelled in %s; treasury now %d", rname, sotr_est_treasury(me)))
      pcall(sotr_est_sound, "cancel")
    elseif s == "SotR_Est_X" then
      if sotr_est_demolish(rname, sel) then
        sotr_est_log("demolishing an estate in " .. rname .. " (at the end of the turn)")
        pcall(sotr_est_sound, "demolish")
      end
    end
    acted = true
  end
  if acted then
    SOTR_EST_PENDING = true
    pcall(function() cm:add_time_trigger("sotr_est_redraw", 0.05) end)
  end
end

-- 0.8.16: no prosperity marker beside public order. 0.8.15's marker found a
-- public order number inside the settlement panel, not the province details
-- at the bottom left, and floated over the building cards. A province's
-- prosperity shows on the Province strip's gold tab and as its own icon
-- among the Province Effects (its tooltip gives the level and effects).
-- Any marker a session made is hidden.
function sotr_prosp_marker_hide()
  local m = cm:ui_root():Find("SotR_Prosp_Mark")
  if m then UIComponent(m):SetVisible(false) end
end

function sotr_prosp_marker(why)
  pcall(sotr_prosp_marker_hide)
end

function SotR_Estates_Timer(context)
  if string.sub(tostring(context.string), 1, 9) == "sotr_est_" then pcall(SotR_Trace, "timer " .. tostring(context.string)) end
  if context.string == "sotr_est_redraw" then
    if not SOTR_EST_PENDING or not SOTR_EST_UI_LIVE then return end
    SOTR_EST_PENDING = false
    if SOTR_EST_OPEN then
      local ok, err = pcall(sotr_est_draw)
      if not ok then sotr_est_log("draw failed: " .. tostring(err)) end
    end
    -- an estate built, cancelled or pulled down changes the province's bundles
    pcall(function() cm:add_time_trigger("sotr_est_fx", 0.4) end)
  elseif context.string == "sotr_est_fx" then
    if not SOTR_EST_UI_LIVE then return end
    local ok, err = pcall(sotr_est_tidy_effects, "timer")
    if not ok then sotr_est_log("province effects could not be tidied: " .. tostring(err)) end
    local okm, errm = pcall(sotr_prosp_marker, "timer")
    if not okm then sotr_est_log("prosperity beside public order failed: " .. tostring(errm)) end
  elseif context.string == "sotr_est_trial" then
    local ok, err = pcall(sotr_est_handover_trial_done)
    if not ok then sotr_est_log("hand-over trial check failed: " .. tostring(err)) end
  elseif context.string == "sotr_est_verify" then
    local ok, err = pcall(sotr_est_handover_verify)
    if not ok then sotr_est_log("hand-over check failed: " .. tostring(err)) end
  elseif context.string == "sotr_est_button" then
    if not SOTR_EST_UI_LIVE then return end
    local ok, err = pcall(sotr_est_button)
    if not ok then sotr_est_log("button failed: " .. tostring(err)) end
    local okf, errf = pcall(sotr_est_tidy_effects, "panel")
    if not okf then sotr_est_log("province effects could not be tidied: " .. tostring(errf)) end
    pcall(sotr_prosp_marker, "panel")
  elseif context.string == "sotr_init" then
    -- 0.8.28: calls checked, the reader watched, listeners and events wrapped
    local okc0, gtext = pcall(sotr_guard_install)
    local okp0, ptext = pcall(sotr_probe_setup)
    local okl0, nl0, hk0 = pcall(sotr_listeners_guard)
    local okg, ng, wg = pcall(sotr_events_guard, "start")
    local line = "reader guard: " .. (okc0 and tostring(gtext) or ("failed: " .. tostring(gtext)))
      .. "; the reader check " .. (okp0 and tostring(ptext) or ("failed: " .. tostring(ptext)))
      .. "; " .. (okl0 and (tostring(nl0) .. " listeners wrapped" .. (hk0 and ", new ones too" or ", new ones not")) or ("listeners failed: " .. tostring(nl0)))
      .. "; " .. (okg and (tostring(ng) .. " of the game's event functions wrapped (" .. tostring(wg) .. ")") or ("events failed: " .. tostring(ng)))
    sotr_est_log(line)
    pcall(SotR_Trace, line)
    local okc, errc = pcall(sotr_est_convert_all)
    if not okc then sotr_est_log("new-campaign hand-over failed: " .. tostring(errc)) end
    local ok, err = pcall(SotR_Estates_Load)
    if not ok then sotr_est_log("load failed: " .. tostring(err)) end
  end
end

-- 0.8.14: a mission to build a religious building (the Pope's "build a
-- monument to the Lord in these lands", and the like) counts a religious
-- estate. While such a mission stands, a religious estate finished or raised
-- a tier marks the mission done, as MK1212 marks its own script missions.
SOTR_EST_MISSIONS = SOTR_EST_MISSIONS or {}   -- faction -> {mission key = religious tiers when issued}

function sotr_est_mission_need(key)
  key = string.lower(tostring(key or ""))
  -- 0.8.29: string.match, not string.find: the game's own find takes no
  -- fourth value, and given one it broke the game's reader (the crash of
  -- 18 and 19 December, ten seconds into round 6 or 7)
  if not string.match(key, "construct") then return nil end
  if not (string.match(key, "relig") or string.match(key, "church") or string.match(key, "temple")
          or string.match(key, "mosque") or string.match(key, "monaster")) then return nil end
  if string.match(key, "legendary") then return 4 end
  if string.match(key, "major") then return 3 end
  return 1
end

-- The realm's religious estate tiers at or above a tier (a new estate or an
-- upgrade adds one).
function sotr_est_religious_tiers(faction_name, need)
  local n = 0
  pcall(function()
    local regions = cm:model():world():faction_by_key(faction_name):region_list()
    for i = 0, regions:num_items() - 1 do
      local rname = regions:item_at(i):name()
      local layout = sotr_est_layout(rname)
      for idx, s in pairs(SOTR_EST[rname] or {}) do
        local c = SOTR_EST_CHAINS[s.c]
        if c and (c.slot == "religious" or layout[idx] == "religious") and (s.t or 0) >= need then n = n + (s.t - need + 1) end
      end
    end
  end)
  return n
end

-- 1.0.4: the end of one of the player's missions, in the log
function sotr_mission_ended(context, how)
  local fname = cm:get_local_faction()
  local okf, who = pcall(function() return context:faction():name() end)
  if okf and who and who ~= fname then return end
  local key = context:mission():mission_record_key()
  local l = SOTR_AGENT_MISSIONS[fname]
  if l then l[key] = nil end
  if string.match(string.lower(tostring(key)), "relig") then
    sotr_goods_log(string.format("missions: %s: %s %s", fname, tostring(key), how))
  end
end

function sotr_est_missions_check(faction_name, why)
  local list = SOTR_EST_MISSIONS[faction_name]
  if not list then return end
  for key, base in pairs(list) do
    local need = sotr_est_mission_need(key)
    local now = need and sotr_est_religious_tiers(faction_name, need) or 0
    if need and now > base then
      local ok, err = pcall(function() cm:override_mission_succeeded_status(faction_name, key, true) end)
      sotr_est_log(string.format("%s: mission %s %s by a religious estate (%s)", faction_name, key,
        ok and "marked done" or ("could not be marked done: " .. tostring(err)), tostring(why)))
      list[key] = nil
    end
  end
end

cm:register_saving_game_callback(function(context)
  local out = {}
  for f, list in pairs(SOTR_EST_MISSIONS) do
    for key, base in pairs(list) do table.insert(out, f .. "|" .. key .. "|" .. tostring(base)) end
  end
  cm:save_value("SOTR_EST_MISSIONS", table.concat(out, ";"), context)
end)
cm:register_loading_game_callback(function(context)
  SOTR_EST_MISSIONS = {}
  for entry in string.gmatch(cm:load_value("SOTR_EST_MISSIONS", "", context) or "", "[^;]+") do
    local f, key, base = string.match(entry, "^([^|]+)|([^|]+)|(%-?%d+)$")
    if f then
      SOTR_EST_MISSIONS[f] = SOTR_EST_MISSIONS[f] or {}
      SOTR_EST_MISSIONS[f][key] = tonumber(base) or 0
    end
  end
end)

function SotR_Estates_Add_Listeners()
  local function place()
    pcall(function() cm:add_time_trigger("sotr_est_button", 0.1) end)
    pcall(function() cm:add_time_trigger("sotr_est_button", 0.6) end)
    pcall(function() cm:add_time_trigger("sotr_est_button", 1.5) end)
  end
  local events = {
    {"ComponentLClickUp", function(context) pcall(SotR_Estates_Clicked, context) end},
    {"TimeTrigger", function(context) pcall(SotR_Estates_Timer, context) end},
    {"PanelOpenedCampaign", function(context)
      if context.string == "settlement_panel" then
        place()
      else
        pcall(sotr_prosp_marker_hide)
        if SOTR_EST_OPEN then
          -- another panel over the map: the strip steps aside until it closes
          SOTR_EST_STEPPED_ASIDE = context.string
          pcall(sotr_est_close)
        end
      end
    end},
    {"PanelClosedCampaign", function(context)
      if context.string == "settlement_panel" then
        SOTR_EST_STEPPED_ASIDE = nil
        pcall(sotr_est_close)
        pcall(sotr_prosp_marker_hide)
        pcall(function() local b = cm:ui_root():Find("SotR_Est_Button"); if b then UIComponent(b):SetVisible(false) end end)
      elseif SOTR_EST_STEPPED_ASIDE == context.string then
        SOTR_EST_STEPPED_ASIDE = nil
        if SOTR_EST_AUTO then pcall(function() cm:add_time_trigger("sotr_est_button", 0.2) end) end
      end
    end},
    {"SettlementSelected", function(context)
      pcall(function() cm:add_time_trigger("sotr_est_button", 0.1) end)
      pcall(function() cm:add_time_trigger("sotr_est_button", 0.6) end)
      -- the game fills the province panel's effect icons over a moment
      pcall(function() cm:add_time_trigger("sotr_est_fx", 0.3) end)
      pcall(function() cm:add_time_trigger("sotr_est_fx", 1.2) end)
      if SOTR_EST_OPEN then
        pcall(function()
          SOTR_EST_REGION = context:garrison_residence():region():name()
          SOTR_EST_SEL = nil
          SOTR_EST_PENDING = true
          cm:add_time_trigger("sotr_est_redraw", 0.1)
        end)
      end
    end},
    {"ComponentMouseOn", function(context)
      if context.string == "SotR_Est_Button" then pcall(function() UIComponent(context.component):SetTooltipText(SOTR_EST_TIP) end) end
    end},
    {"FactionTurnStart", function(context)
      -- the player's bundles are set again as his turn starts; a province
      -- still selected redraws its effect icons
      local ok, human = pcall(function() return context:faction():is_human() end)
      if ok and human then
        pcall(function() cm:add_time_trigger("sotr_est_fx", 1.0) end)
        pcall(function() cm:add_time_trigger("sotr_est_fx", 2.5) end)
        pcall(function() sotr_est_missions_check(context:faction():name(), "turn start") end)
        pcall(function() sotr_agent_missions_check(context:faction():name(), "turn start") end)   -- 1.0.4
      end
    end},
    {"MissionIssued", function(context)
      -- 0.8.27: the mission only; missions are the player's (the event's faction is not read)
      pcall(SotR_Trace, "handler SotR mission issued")
      local ok, key = pcall(function() return context:mission():mission_record_key() end)
      local fname = cm:get_local_faction()
      local need = ok and sotr_est_mission_need(key)
      if need then
        SOTR_EST_MISSIONS[fname] = SOTR_EST_MISSIONS[fname] or {}
        SOTR_EST_MISSIONS[fname][key] = sotr_est_religious_tiers(fname, need)
        sotr_est_log(string.format("%s: mission %s issued; a religious estate of tier %d or more will count (%d now)",
          fname, key, need, SOTR_EST_MISSIONS[fname][key]))
      end
      -- 1.0.4: the request to recruit a priest
      local kind = ok and sotr_agent_mission(key)
      if kind then
        local had = sotr_agent_cqis(fname, kind)
        SOTR_AGENT_MISSIONS[fname] = SOTR_AGENT_MISSIONS[fname] or {}
        SOTR_AGENT_MISSIONS[fname][key] = had
        local n = 0
        for _ in pairs(had) do n = n + 1 end
        sotr_goods_log(string.format("missions: %s: %s issued; a priest recruited from now counts (%d now)", fname, key, n))
      end
    end},
    {"CharacterCreated", function(context)
      -- 1.0.4: a new priest of the player's may meet the request to recruit one
      local ok, f = pcall(function() return context:character():faction():name() end)
      if ok and f == cm:get_local_faction() and SOTR_AGENT_MISSIONS[f] then
        pcall(function() cm:add_time_trigger("sotr_agent_check", 0.5) end)
      end
    end},
    {"MissionSucceeded", function(context)
      pcall(function() local l = SOTR_EST_MISSIONS[cm:get_local_faction()]; if l then l[context:mission():mission_record_key()] = nil end end)   -- 0.8.27
      pcall(sotr_mission_ended, context, "succeeded")   -- 1.0.4
    end},
    {"MissionFailed", function(context)
      pcall(function() local l = SOTR_EST_MISSIONS[cm:get_local_faction()]; if l then l[context:mission():mission_record_key()] = nil end end)   -- 0.8.27
      pcall(sotr_mission_ended, context, "failed")   -- 1.0.4
    end},
    {"MissionCancelled", function(context)
      pcall(function() local l = SOTR_EST_MISSIONS[cm:get_local_faction()]; if l then l[context:mission():mission_record_key()] = nil end end)   -- 0.8.27
      pcall(sotr_mission_ended, context, "cancelled")   -- 1.0.4
    end},
    {"FactionTurnEnd", function(context)
      -- 0.8.12: every realm's building moves on at the end of its turn
      local okf, faction = pcall(function() return context:faction() end)
      if okf and faction then
        local ok, err = pcall(SotR_Estates_TurnEnd, faction)
        if not ok then sotr_est_log("building could not move on: " .. tostring(err)) end
        pcall(function() sotr_est_missions_check(faction:name(), "turn end") end)
      end
      local ok, human = pcall(function() return context:faction():is_human() end)
      if ok and human then
        pcall(SotR_Trace, "the player's turn ends")
        pcall(sotr_est_close)
        pcall(sotr_prosp_marker_hide)
        SOTR_EST_UI_LIVE = false
        pcall(function() local b = cm:ui_root():Find("SotR_Est_Button"); if b then UIComponent(b):SetVisible(false) end end)
      end
    end},
  }
  for _, e in ipairs(events) do
    local ok, err = pcall(function() cm:add_listener("SotR_Estates_" .. e[1], e[1], true, e[2], true) end)
    if not ok then sotr_est_log("listener " .. e[1] .. " failed: " .. tostring(err)) end
  end
  local okr, errr = pcall(SotR_Rank_Add_Listeners)
  if not okr then sotr_est_log("rankings listeners failed: " .. tostring(errr)) end
  local okd, errd = pcall(SotR_Decrees_Add_Listeners)   -- 1.0.0
  if not okd then sotr_est_log("decrees listeners failed: " .. tostring(errd)) end
  local okco, errco = pcall(SotR_Companies_Add_Listeners)   -- 1.0.13
  if not okco then sotr_est_log("companies listeners failed: " .. tostring(errco)) end
end

-- ===========================================================================
-- State of the Realm 1.0.0: decrees (v1.0 Governance, step 1)
-- ===========================================================================
-- Hereditary realms (feudal monarchies and sultanates) issue decrees from the
-- Faction panel's Family tab, beside the Power bar. Realm decrees last until
-- revoked; ruler decrees end with the ruler. Up to 3 realm decrees and 1 ruler
-- decree at once. Enacting one spends power: control (the game's own "Control:
-- due to recent events") and the ruler's influence each turn, for 10 turns;
-- some cost the crown's outlay too: tax -25% for 5 turns (the game ignores a
-- script's taking gold from the treasury, so no decree costs gold outright).
-- Revoking one costs control for 5 turns. When a
-- quarter of the nobles are close to defecting, the ruler can grant a charter
-- of liberties. The game lets scripts neither read the power level nor set
-- control or influence, so every effect and cost is a bundle the game applies
-- (its tooltips and the Power bar show them), except Market Charters'
-- prosperity and Sumptuary Laws' needs, which are this script's own. The
-- player's realm only, for now: the AI issues none.
SOTR_DEC = SOTR_DEC or {}   -- faction -> {realm = {key = turn}, ruler = {key = turn}, rcqi, charter = {turn, cqi}, costs = {bundle = last turn}} (saved)
SOTR_DEC_REALM_MAX, SOTR_DEC_RULER_MAX = 3, 1
SOTR_DEC_COST_TURNS, SOTR_DEC_REVOKE_TURNS, SOTR_DEC_GOLD_TURNS = 10, 5, 5
SOTR_DEC_GOLD_TAX = 25   -- the outlay: tax -25% for 5 turns
SOTR_DEC_DISLOYAL = 3            -- a noble at this loyalty or less is close to defecting
SOTR_DEC_CHARTER_SHARE = 0.25    -- the share of the nobles close to defecting that opens the charter
SOTR_DEC_CHARTER_NOBLES = 4      -- and the least number of nobles for it
SOTR_DEC_SLOTS = 6
SOTR_DEC_W, SOTR_DEC_H = 980, 820
SOTR_DEC_OPEN = false      -- the decrees window is open
SOTR_DEC_CLAN = false      -- the Faction panel is open
SOTR_DEC_GEN = 0
SOTR_DEC_LOGGED = {}
SOTR_DEC_ROW = 64          -- 1.0.1: a decree's row, three lines (was 44)
SOTR_DEC_ROOM = 618        -- 1.0.1: the parchment's room for rows
SOTR_DEC_PAGE = 1          -- 1.0.1: the page shown

-- 1.0.1: a turn as the game's calendar names it. MK1212's campaign starts in
-- 1212 and has two turns a year, Summer and Winter (its submods four:
-- Spring, Summer, Autumn, Winter); its own Pope_Turns_Per_Year says which.
SOTR_SEASONS = {[2] = {"Summer", "Winter"}, [4] = {"Spring", "Summer", "Autumn", "Winter"}}
function sotr_turn_date(turn)
  turn = math.max(1, math.floor(tonumber(turn) or 1))
  local tpy = 2
  local ok, v = pcall(function() return Pope_Turns_Per_Year() end)
  if ok and tonumber(v) and tonumber(v) >= 1 and tonumber(v) <= 24 then tpy = math.floor(tonumber(v)) end
  local year = 1212 + math.floor((turn - 1) / tpy)
  local k = (turn - 1) % tpy + 1
  local names = SOTR_SEASONS[tpy]
  if names then return names[k] .. " " .. year end
  if tpy == 1 then return tostring(year) end
  return string.format("%d (turn %d of %d)", year, k, tpy)
end

-- Not hereditary: republics, military orders, the Papacy, slave dynasties,
-- khanates and steppe confederations (their own decrees come later).
SOTR_DEC_OTHER = {
  mk_fact_venice = "a republic", mk_fact_genoa = "a republic", mk_fact_pisa = "a republic", mk_fact_milan = "a republic",
  mk_fact_bologna = "a republic", mk_fact_schwyz = "a confederation", mk_fact_novgorod = "a republic",
  mk_fact_florence = "a republic",
  mk_fact_teutonicorder = "a military order", mk_fact_hospitaller = "a military order", mk_fact_papacy = "the Papacy",
  mk_fact_mamluks = "a slave dynasty", mk_fact_ghurids = "a slave dynasty",
  mk_fact_goldenhorde = "a khanate", mk_fact_goldenhordecb = "a khanate", mk_fact_ilkhanate = "a khanate",
  mk_fact_ilkhanatecb = "a khanate", mk_fact_cumans = "a steppe confederation", mk_fact_qara_qoyunlu = "a steppe confederation",
}

SOTR_DEC_DEFS = {
  {key = "justice", kind = "realm", name = "Royal Justice", gold = true,
   does = "+2 public order everywhere; corruption -10%",
   why = "The crown's judges ride circuit through the provinces, and the king's peace is kept in every one."},
  {key = "scutage", kind = "realm", name = "Scutage",
   does = "+8% tax; nobles -2 loyalty; replenishment -2%",
   why = "Shield money: the nobles pay the crown instead of serving in its host. The treasury fills, the lords grumble, and fewer men answer the summons."},
  {key = "levy", kind = "realm", name = "Feudal Levy",
   does = "Recruitment costs -20%; -1 public order; -5% tax",
   why = "Every lord owes the crown a quota of armed men at short notice. Armies are cheap to raise; the countryside resents the summons, and the crown forgoes some dues."},
  {key = "charters", kind = "realm", name = "Market Charters", gold = true,
   does = "Prosperity from trade +50% in every province; -5% tax",
   why = "Towns hold markets and fairs by royal charter, and merchants trade under the crown's protection. Trade enriches the provinces; the crown takes less from them."},
  {key = "sumptuary", kind = "realm", name = "Sumptuary Laws",
   does = "Nobles' goods needed -25%; -1 public order; nobles -1 loyalty",
   why = "Laws set what each rank may wear and eat, and keep the nobility's silks, spices and furs from the commons. The realm needs a quarter less of the nobles' goods (the Market panel's need for them); nobles and commons alike chafe."},
  {key = "demesne", kind = "realm", name = "Royal Demesne",
   does = "+10% wealth from farms; nobles -1 loyalty",
   why = "The crown takes its own estates in hand, and its stewards farm them for the royal purse. The lands yield more; the lords who held them lose out."},
  {key = "fiefs", kind = "realm", name = "Grants of Fiefs",
   does = "Nobles +2 loyalty; -6% tax",
   why = "The crown grants land to its nobles in return for their service. They are bound to it more closely, and the land's dues go to them."},
  {key = "council", kind = "realm", name = "Royal Council",
   does = "Nobles +2 loyalty; the ruler's influence -1 a turn",
   why = "The great lords sit in the ruler's council and are heard on the affairs of the realm. They are content; the ruler shares his influence with them."},
  {key = "progress", kind = "ruler", name = "Royal Progress", gold = true,
   does = "Nobles +2 loyalty while the ruler lives",
   why = "The ruler travels the realm with his court, holding audience in his nobles' halls. While he lives, they remember the honour."},
  {key = "ironhand", kind = "ruler", name = "Iron Hand",
   does = "+3 control; -1 public order; -4% tax",
   why = "Informers, guards and swift punishment: the ruler keeps a tight grip on the realm. Control grows, the people fear him, and the guard is paid from the dues."},
  {key = "largesse", kind = "ruler", name = "Largesse",
   does = "+2 public order; nobles +1 loyalty; -6% tax",
   why = "Feasts, tournaments and gifts: the ruler is open-handed with nobles and people alike, at the treasury's expense."},
}
SOTR_DEC_POWER = {   -- the power a decree spends when enacted: control, the ruler's influence a turn
  realm = {control = 4, influence = 2}, ruler = {control = 2, influence = 1},
}

function sotr_dec_log(text) pcall(sotr_goods_log, "decrees: " .. text) end

function sotr_dec_hereditary(fname)
  if type(fname) ~= "string" or fname == "" then return false end
  if string.match(fname, "separatist") or string.match(fname, "rebel") then return false end
  local base = string.gsub(fname, "_lvl%d+$", "")
  return SOTR_DEC_OTHER[base] == nil
end

-- 1.0.14: the realms that issue decrees: the hereditary ones, the elective
-- ones (republics, military orders, slave dynasties) and the confederation;
-- not the Papacy, the khanates or the steppe confederations
function sotr_dec_allowed(fname)
  if sotr_dec_hereditary(fname) then return true end
  if type(fname) ~= "string" or string.match(fname, "separatist") or string.match(fname, "rebel") then return false end
  if sotr_el_realm(fname) then return true end
  local base = string.gsub(fname, "_lvl%d+$", "")
  local kind = SOTR_DEC_OTHER[base]
  return kind == "a republic" or kind == "a confederation"
end

function sotr_dec_state(fname)
  local st = SOTR_DEC[fname]
  if not st then
    st = {realm = {}, ruler = {}, costs = {}}
    SOTR_DEC[fname] = st
  end
  st.realm, st.ruler, st.costs = st.realm or {}, st.ruler or {}, st.costs or {}
  return st
end

function sotr_dec_def(key)
  for _, d in ipairs(SOTR_DEC_DEFS) do if d.key == key then return d end end
  return nil
end

function sotr_dec_has(fname, key)
  local st = SOTR_DEC[fname]
  if not st then return false end
  return ((st.realm or {})[key] ~= nil) or ((st.ruler or {})[key] ~= nil)
end

function sotr_dec_count(map)
  local n = 0
  for _ in pairs(map or {}) do n = n + 1 end
  return n
end

function sotr_dec_turn()
  local ok, t = pcall(function() return cm:model():turn_number() end)
  return (ok and type(t) == "number") and t or 0
end

function sotr_dec_faction(fname)
  local ok, f = pcall(function() return cm:model():world():faction_by_key(fname) end)
  if ok and f then return f end
  return nil
end

-- 1.0.8: a realm's ruler, or nil: has_faction_leader() first, as MK1212's
-- College asks it, and never an empty character (reading one crashes the
-- game, past any pcall).
function sotr_el_lead(fname)
  local f = sotr_dec_faction(fname)
  if not f then return nil end
  local okn, null = pcall(function() return f:is_null_interface() end)
  if okn and null then return nil end
  local okh, has = pcall(function() return f:has_faction_leader() end)
  if not okh or has ~= true then return nil end
  local okl, lead = pcall(function() return f:faction_leader() end)
  if not okl or not lead then return nil end
  local okc, cnull = pcall(function() return lead:is_null_interface() end)
  if okc and cnull then return nil end
  return lead
end

function sotr_dec_leader(fname)
  local lead = sotr_el_lead(fname)   -- 1.0.8
  if not lead then return nil end
  local ok, q = pcall(function() return lead:command_queue_index() end)
  return (ok and type(q) == "number") and q or nil
end

-- The realm's nobles (its generals and politicians, the ruler not counted), and
-- how many of them are close to defecting.
function sotr_dec_nobles(fname)
  local f = sotr_dec_faction(fname)
  local n, low, dis = 0, 0, 0
  pcall(function()
    local list = f:character_list()
    for i = 0, list:num_items() - 1 do
      local c = list:item_at(i)
      local okg, gen = pcall(function() return c:character_type("general") end)
      local okl, lead = pcall(function() return c:is_faction_leader() end)
      if okg and gen and not (okl and lead) and sotr_noble_ok(c) then
        n = n + 1
        local oky, loy = pcall(function() return c:loyalty() end)
        -- 1.0.4: counted without the oaths of fealty
        if oky and type(loy) == "number" then
          loy = loy - sotr_cw_oath(fname)
          if loy <= SOTR_DEC_DISLOYAL then low = low + 1 end
          if loy <= SOTR_CW_DISLOYAL then dis = dis + 1 end
        end
      end
    end
  end)
  return n, low, dis
end

-- ---------------------------------------------------------------------------
-- 1.0.4: the civil war threshold (v1.0 Governance, step 2). In the game a
-- noble at loyalty 2 or less may defect (MK1212: 15% a turn at 2, 35% at 1,
-- surely at 0), and one defection starts a civil war, so civil wars come
-- often and small. While fewer than a third of a realm's nobles are disloyal
-- (loyalty 2 or less, the oaths not counted), their oaths of fealty hold:
-- every noble gains the loyalty that keeps the least loyal at 3 (up to +5),
-- out of the game's reach. Once a third are disloyal, the oaths break, and the
-- disloyal are left to the game's own chances together; the oaths hold again
-- once fewer than a quarter are disloyal. Every realm, the AI's as well. The
-- oaths are set at the start of the realm's turn, from loyalty as it stands.
-- ---------------------------------------------------------------------------
SOTR_CW = SOTR_CW or {}     -- faction -> {b = the oaths' loyalty now, broken = true, warned = true} (saved)
SOTR_CW_SHARE = 1 / 3       -- the share of disloyal nobles that breaks the oaths
SOTR_CW_RESTORE = 0.25      -- and the share below which they hold again
SOTR_CW_DISLOYAL = 2        -- disloyal: at this loyalty or less, the oaths not counted (the game's own reach)
SOTR_CW_SAFE = 3            -- the oaths keep the least loyal noble at this
SOTR_CW_MAX = 5             -- the oaths' bundles: loyalty +1 to +5
SOTR_CW_MIN = 2             -- the oaths never break over fewer disloyal nobles than this

function sotr_cw_oath(fname)
  local st = SOTR_CW[fname]
  return (st and st.b) or 0
end

-- How many disloyal nobles break the oaths, and below how many they hold again.
function sotr_cw_need(n)
  return math.max(SOTR_CW_MIN, math.ceil(n * SOTR_CW_SHARE - 1e-9))
end
function sotr_cw_restore(n)
  return math.max(1, math.ceil(n * SOTR_CW_RESTORE - 1e-9))
end

-- The nobles' loyalty without the oaths (the ruler not counted).
function sotr_cw_loyalties(fname)
  local f = sotr_dec_faction(fname)
  local b = sotr_cw_oath(fname)
  local list = {}
  pcall(function()
    local chars = f:character_list()
    for i = 0, chars:num_items() - 1 do
      local c = chars:item_at(i)
      local okg, gen = pcall(function() return c:character_type("general") end)
      local okl, lead = pcall(function() return c:is_faction_leader() end)
      if okg and gen and not (okl and lead) and sotr_noble_ok(c) then
        local oky, loy = pcall(function() return c:loyalty() end)
        if oky and type(loy) == "number" then table.insert(list, loy - b) end
      end
    end
  end)
  return list
end

function sotr_cw_set(fname, b)
  local st = SOTR_CW[fname] or {b = 0}
  SOTR_CW[fname] = st
  if (st.b or 0) == b then return end
  for i = 1, SOTR_CW_MAX do
    if i ~= b then pcall(function() cm:remove_effect_bundle("sotr_bundle_oaths_" .. i, fname) end) end
  end
  if b > 0 then pcall(function() cm:apply_effect_bundle("sotr_bundle_oaths_" .. b, fname, 0) end) end
  st.b = b
end

function sotr_cw_message(fname, which)
  pcall(function()
    cm:show_message_event(fname, "message_event_text_text_sotr_cw_title", "message_event_text_text_sotr_cw_" .. which,
      "message_event_text_text_sotr_cw_" .. which .. "_secondary", true, 936)
  end)
end

function sotr_cw_turn(fname, human)
  if type(fname) ~= "string" or fname == "" or string.match(fname, "separatist") or string.match(fname, "rebel") then return end
  local list = sotr_cw_loyalties(fname)
  local st = SOTR_CW[fname] or {b = 0}
  SOTR_CW[fname] = st
  local n = #list
  if n == 0 then
    sotr_cw_set(fname, 0)
    st.broken, st.warned = nil, nil
    return
  end
  local dis, low, hist = 0, 99, {}
  for _, u in ipairs(list) do
    if u <= SOTR_CW_DISLOYAL then dis = dis + 1 end
    if u < low then low = u end
    hist[u] = (hist[u] or 0) + 1
  end
  local need, back = sotr_cw_need(n), sotr_cw_restore(n)
  local was_broken = st.broken
  if not st.broken and dis >= need then
    st.broken = true
  elseif st.broken and dis < back then
    st.broken = nil
  end
  local b = 0
  if not st.broken then b = math.max(0, math.min(SOTR_CW_MAX, SOTR_CW_SAFE - low)) end
  sotr_cw_set(fname, b)
  if not human then return end
  local h = {}
  for u = -SOTR_CW_MAX, 10 do if hist[u] then table.insert(h, tostring(u) .. ":" .. hist[u]) end end
  sotr_goods_log(string.format("civil war: %d nobles, %d disloyal (the oaths break at %d, hold again below %d); the oaths %s; loyalty without the oaths %s",
    n, dis, need, back, st.broken and "broken" or ("+" .. b), table.concat(h, " ")))
  if st.broken and not was_broken then
    sotr_cw_message(fname, "broken")
    st.warned = nil
  elseif was_broken and not st.broken then
    sotr_cw_message(fname, "restored")
  elseif not st.broken then
    if dis >= need - 1 and dis > 0 then
      if not st.warned then sotr_cw_message(fname, "warning"); st.warned = true end
    else
      st.warned = nil
    end
  end
end

-- saved: faction:b:broken:warned;...
cm:register_saving_game_callback(function(context)
  local out = {}
  for fname, st in pairs(SOTR_CW) do
    table.insert(out, string.format("%s:%d:%d:%d", fname, st.b or 0, st.broken and 1 or 0, st.warned and 1 or 0))
  end
  table.sort(out)
  cm:save_value("SOTR_CW", table.concat(out, ";"), context)
end)
cm:register_loading_game_callback(function(context)
  SOTR_CW = {}
  for entry in string.gmatch(cm:load_value("SOTR_CW", "", context) or "", "[^;]+") do
    local f, b, br, w = string.match(entry, "^([^:]+):(%d+):(%d):(%d)$")
    if f then SOTR_CW[f] = {b = tonumber(b) or 0, broken = (br == "1") or nil, warned = (w == "1") or nil} end
  end
  pcall(sotr_favour_hook)
end)

-- ---------------------------------------------------------------------------
-- 1.0.4: the religious request to recruit a priest (att_religious_*_
-- recruit_agent_1). The game did not count a priest recruited for it, and the
-- request ran out. A priest the realm did not have when the request came
-- marks it done, when he appears or at the start of the turn.
-- ---------------------------------------------------------------------------
SOTR_AGENT_MISSIONS = SOTR_AGENT_MISSIONS or {}   -- faction -> mission key -> {cqi = true} at the request (saved)

function sotr_agent_mission(key)
  key = string.lower(tostring(key or ""))
  if string.match(key, "^att_religious_") and string.match(key, "recruit_agent") then return "dignitary" end
  return nil
end

function sotr_agent_cqis(fname, kind)
  local out = {}
  pcall(function()
    local list = cm:model():world():faction_by_key(fname):character_list()
    for i = 0, list:num_items() - 1 do
      local c = list:item_at(i)
      local okt, is = pcall(function() return c:character_type(kind) end)
      local okq, q = pcall(function() return c:command_queue_index() end)
      if okt and is and okq and q then out[tostring(q)] = true end
    end
  end)
  return out
end

function sotr_agent_missions_check(fname, why)
  local list = SOTR_AGENT_MISSIONS[fname]
  if not list then return end
  for key, had in pairs(list) do
    local kind = sotr_agent_mission(key)
    if kind then
      local new = nil
      for q, _ in pairs(sotr_agent_cqis(fname, kind)) do
        if not had[q] then new = q; break end
      end
      if new then
        local ok, err = pcall(function() cm:override_mission_succeeded_status(fname, key, true) end)
        sotr_goods_log(string.format("missions: %s: %s %s by the new priest %s (%s)", fname, key,
          ok and "marked done" or ("could not be marked done: " .. tostring(err)), new, tostring(why)))
        list[key] = nil
      end
    else
      list[key] = nil
    end
  end
end

cm:register_saving_game_callback(function(context)
  local out = {}
  for f, list in pairs(SOTR_AGENT_MISSIONS) do
    for key, had in pairs(list) do
      local q = {}
      for c, _ in pairs(had) do table.insert(q, c) end
      table.sort(q)
      table.insert(out, f .. "|" .. key .. "|" .. table.concat(q, ","))
    end
  end
  cm:save_value("SOTR_AGENT_MISSIONS", table.concat(out, ";"), context)
end)
cm:register_loading_game_callback(function(context)
  SOTR_AGENT_MISSIONS = {}
  for entry in string.gmatch(cm:load_value("SOTR_AGENT_MISSIONS", "", context) or "", "[^;]+") do
    local f, key, qs = string.match(entry, "^([^|]+)|([^|]+)|(.*)$")
    if f then
      SOTR_AGENT_MISSIONS[f] = SOTR_AGENT_MISSIONS[f] or {}
      local had = {}
      for q in string.gmatch(qs or "", "[^,]+") do had[q] = true end
      SOTR_AGENT_MISSIONS[f][key] = had
    end
  end
end)

-- ---------------------------------------------------------------------------
-- 1.0.4: every change in the player's papal favour, with MK1212's reason, and
-- the favour at the start of each of his turns, in the log: MK1212 keeps no
-- record of it outside its test builds.
-- ---------------------------------------------------------------------------
SOTR_FAVOUR_HOOKED = false
SOTR_FAVOUR_LAST = nil
function sotr_favour_hook()
  if SOTR_FAVOUR_HOOKED then return end
  if type(Add_Pope_Favour) ~= "function" or type(Subtract_Pope_Favour) ~= "function" then return end
  SOTR_FAVOUR_HOOKED = true
  local add, sub = Add_Pope_Favour, Subtract_Pope_Favour
  local function note(sign, faction_name, amount, reason)
    pcall(function()
      if faction_name == cm:get_local_faction() then
        local now = FACTION_POPE_FAVOUR and FACTION_POPE_FAVOUR[faction_name]
        sotr_goods_log(string.format("papal favour: %s%s (%s), now %s", sign, tostring(amount), tostring(reason), tostring(now)))
        SOTR_FAVOUR_LAST = now
      end
    end)
  end
  Add_Pope_Favour = function(faction_name, amount, reason)
    add(faction_name, amount, reason)
    note("+", faction_name, amount, reason)
  end
  Subtract_Pope_Favour = function(faction_name, amount, reason)
    sub(faction_name, amount, reason)
    note("-", faction_name, amount, reason)
  end
end

function sotr_favour_turn(fname)
  local now = FACTION_POPE_FAVOUR and FACTION_POPE_FAVOUR[fname]
  if now == nil then return end
  if now ~= SOTR_FAVOUR_LAST then
    sotr_goods_log(string.format("papal favour at the start of the turn: %s%s", tostring(now),
      SOTR_FAVOUR_LAST and (" (was " .. tostring(SOTR_FAVOUR_LAST) .. ")") or ""))
  end
  SOTR_FAVOUR_LAST = now
end

-- 1.0.5: a noble: neither a woman (the game keeps wives in the family as
-- generals) nor a child.
function sotr_noble_ok(c)
  local okm, male = pcall(function() return c:is_male() end)
  if okm and male == false then return false end
  local oka, age = pcall(function() return c:age() end)
  if oka and type(age) == "number" and age < 16 then return false end
  return true
end

-- ---------------------------------------------------------------------------
-- 1.0.5: elective succession (v1.0 Governance, step 3). A republic, a
-- military order or a slave dynasty elects its ruler for life. When he dies
-- the seat falls vacant: the heir the game names acts for a turn, and at the
-- start of the realm's next turn the electors vote among its most eminent
-- nobles (influence, rank, seniority, loyalty; each kind of realm weighs them
-- its own way), each elector by lot in proportion to a man's support. The
-- player can canvass for a man (support +50%, up to three times; tax -10% for
-- 5 turns each). The winner is seated as MK1212's College of Cardinals seats a
-- Pope: a new character with his name and age is made heir and the acting
-- ruler removed, then the winner's own character; his traits and rank are
-- given to the new one where the game allows, and the acting ruler returns to
-- the council the same way. If the game will not seat him, the acting ruler
-- stays.
-- ---------------------------------------------------------------------------
SOTR_EL_KINDS = {
  venice = {title = "Doge", council = "the Great Council", of = "the Great Council's", electors = 41, w = {infl = 2, rank = 1, sen = 1.5, loy = 0.5}},
  republic = {title = "Consul", council = "the Council", of = "the Council's", electors = 25, w = {infl = 2, rank = 1, sen = 1, loy = 0.5}},
  novgorod = {title = "Posadnik", council = "the Veche", of = "the Veche's", electors = 31, w = {infl = 2, rank = 1, sen = 1, loy = 0.5}},
  order = {title = "Grand Master", council = "the Chapter", of = "the Chapter's", electors = 13, w = {infl = 1, rank = 2, sen = 1, loy = 0.5}},
  sultanate = {title = "Sultan", council = "the emirs", of = "the emirs'", electors = 12, w = {infl = 1, rank = 2.5, sen = 0.5, loy = 0.5}},
}
SOTR_EL_REALMS = {
  mk_fact_venice = "venice", mk_fact_genoa = "republic", mk_fact_pisa = "republic", mk_fact_milan = "republic",
  mk_fact_bologna = "republic", mk_fact_florence = "republic", mk_fact_novgorod = "novgorod",
  mk_fact_teutonicorder = "order", mk_fact_hospitaller = "order", mk_fact_mamluks = "sultanate", mk_fact_ghurids = "sultanate",
}
SOTR_EL_CANDIDATES = 4      -- men who stand
SOTR_EL_MIN_AGE = 25        -- the youngest who may
SOTR_EL_SWAY_MAX = 3        -- canvassing: up to three times for a man in an election
SOTR_EL_SWAY_STEP = 0.5     -- each time: his support +50%
SOTR_EL_TAX = 10            -- and its cost: tax -10% for 5 turns (bundle sotr_decree_cost_elect_*)
SOTR_EL_COST_TURNS = 5
SOTR_EL = SOTR_EL or {}     -- faction -> {vac = turn, acting = cqi, seated = cqi, sway = {cqi = times}, last = {...}} (saved)
SOTR_EL_SEATING = false
SOTR_EL_ART = SOTR_EL_ART or {}       -- faction -> its generals' portrait sets (from the database)
SOTR_EL_TRAITS = SOTR_EL_TRAITS or {} -- the traits a character can carry (from the database)
SOTR_EL_XP = SOTR_EL_XP or {}         -- experience for ranks 2 to 10

function sotr_el_log(fname, text) pcall(sotr_goods_log, "elections: " .. tostring(fname) .. ": " .. text) end

function sotr_el_base(fname) return (string.gsub(tostring(fname or ""), "_lvl%d+$", "")) end

function sotr_el_realm(fname)
  local k = SOTR_EL_REALMS[sotr_el_base(fname)]
  if not k then return nil, nil end
  return SOTR_EL_KINDS[k], k
end

function sotr_el_name(c)
  local L = NAMES_TO_LOCALISATION or {}
  local okf, f = pcall(function() return c:get_forename() end)
  local oks, s = pcall(function() return c:get_surname() end)
  local a = okf and L[f] or nil
  local b = (oks and s and s ~= "") and L[s] or nil
  if a and b then return a .. " " .. b end
  return a or b or "a noble"
end

function sotr_el_num(fn)
  local ok, v = pcall(fn)
  return (ok and type(v) == "number") and v or 0
end

-- The men who stand: the realm's eminent nobles, by their support.
function sotr_el_candidates(fname, include_leader)
  local spec = sotr_el_realm(fname)
  local f = sotr_dec_faction(fname)
  if not spec or not f then return {} end
  local sway = (SOTR_EL[fname] or {}).sway or {}
  local oath = sotr_cw_oath(fname)
  local all, mi, mr = {}, 0, 0
  local houses, young = sotr_house_on(fname), {}   -- 1.0.11
  pcall(function()
    local list = f:character_list()
    for i = 0, list:num_items() - 1 do
      local c = list:item_at(i)
      local okg, gen = pcall(function() return c:character_type("general") end)
      local okl, lead = pcall(function() return c:is_faction_leader() end)
      lead = okl and lead == true
      if okg and gen and sotr_noble_ok(c) and (include_leader or not lead) then
        local e = {c = c, lead = lead, cqi = sotr_el_num(function() return c:command_queue_index() end),
          age = sotr_el_num(function() return c:age() end), rank = sotr_el_num(function() return c:rank() end),
          infl = sotr_el_num(function() return c:gravitas() end), loy = sotr_el_num(function() return c:loyalty() end) - oath}
        local oka, army = pcall(function() return c:has_military_force() end)
        e.army = oka and army == true
        e.post = lead and ("Acting " .. spec.title) or (e.army and "General" or "At court")   -- 1.0.6
        if e.age >= SOTR_EL_MIN_AGE then
          e.name = sotr_el_name(c)
          table.insert(all, e)
          if e.infl > mi then mi = e.infl end
          if e.rank > mr then mr = e.rank end
        elseif houses then   -- 1.0.11: a house's sons, should it have no man of age
          e.name = sotr_el_name(c)
          e.young = true
          table.insert(young, e)
        end
      end
    end
  end)
  local w = spec.w
  for _, e in ipairs(young) do table.insert(all, e) end   -- 1.0.11: weighed as the others
  for _, e in ipairs(all) do
    local sen = math.max(0, math.min(1, (e.age - 40) / 30))
    e.base = 1 + w.infl * (mi > 0 and e.infl / mi or 0) + w.rank * (mr > 0 and e.rank / mr or 0) + w.sen * sen
      + w.loy * math.max(0, math.min(10, e.loy)) / 10
    e.sway = sway[tostring(e.cqi)] or 0
    e.w = e.base * (1 + SOTR_EL_SWAY_STEP * e.sway)
  end
  table.sort(all, function(a, b) if a.w ~= b.w then return a.w > b.w end return a.cqi < b.cqi end)
  local out, sum = {}, 0
  if houses then
    -- 1.0.11: each house with a noble puts up at least one man (its best of
    -- age, else its eldest son), the rest by support
    local taken = {}
    for h = 1, #SOTR_HOUSES do
      local pick = nil
      for _, e in ipairs(all) do
        if not e.young and sotr_house_of(e.cqi) == h then pick = e; break end
      end
      if not pick then
        for _, e in ipairs(all) do
          if e.young and sotr_house_of(e.cqi) == h and (not pick or e.age > pick.age) then pick = e end
        end
      end
      if pick then table.insert(out, pick); taken[pick] = true end
    end
    for _, e in ipairs(all) do
      if #out >= SOTR_EL_CANDIDATES then break end
      if not taken[e] and not e.young then table.insert(out, e); taken[e] = true end
    end
    table.sort(out, function(a, b) if a.w ~= b.w then return a.w > b.w end return a.cqi < b.cqi end)
    for _, e in ipairs(out) do sum = sum + e.w end
  else
    for i = 1, math.min(SOTR_EL_CANDIDATES, #all) do out[i] = all[i]; sum = sum + all[i].w end
  end
  for _, e in ipairs(out) do
    e.share = sum > 0 and e.w / sum or 0
    e.expect = math.floor(spec.electors * e.share + 0.5)
  end
  return out
end

-- Each elector by lot, in proportion to each man's support; the most votes win
-- (a tie: the more support).
function sotr_el_ballot(fname, cands)
  local spec = sotr_el_realm(fname)
  local sum = 0
  for _, e in ipairs(cands) do e.votes = 0; sum = sum + e.w end
  if sum <= 0 or #cands == 0 then return nil end
  for _ = 1, spec.electors do
    local ok, r = pcall(function() return cm:random_number(1000) end)
    if not ok or type(r) ~= "number" then r = 500 end
    local x, acc = (r - 0.5) / 1000 * sum, 0
    for _, e in ipairs(cands) do
      acc = acc + e.w
      if x <= acc then e.votes = e.votes + 1; break end
    end
  end
  local best = nil
  for _, e in ipairs(cands) do
    if not best or e.votes > best.votes or (e.votes == best.votes and e.w > best.w) then best = e end
  end
  return best
end

-- What a man takes to his new character: name, age, rank and traits.
function sotr_el_snapshot(c)
  local info = {traits = {}, ntraits = 0}
  pcall(function() info.fore = c:get_forename() end)
  pcall(function() info.sur = c:get_surname() end)
  info.age = sotr_el_num(function() return c:age() end)
  info.rank = sotr_el_num(function() return c:rank() end)
  info.cqi = sotr_el_num(function() return c:command_queue_index() end)
  info.name = sotr_el_name(c)
  for _, key in ipairs(SOTR_EL_TRAITS) do
    local ok, lvl = pcall(function() return c:trait_level(key) end)
    if ok and type(lvl) == "number" and lvl > 0 then info.traits[key] = lvl; info.ntraits = info.ntraits + 1 end
  end
  return info
end

function sotr_el_restore(q, info)
  local s = "character_cqi:" .. tostring(q)
  local given = 0
  for key, lvl in pairs(info.traits or {}) do
    local all = true
    for _ = 1, math.min(lvl, 5) do
      if not pcall(function() cm:force_add_trait(s, key, false) end) then all = false end
    end
    if all then given = given + 1 end
  end
  local xp = ((info.rank or 1) >= 2) and SOTR_EL_XP[info.rank - 1] or nil
  local rank = "rank 1"
  if xp then
    local okx = pcall(function() cm:add_agent_experience(s, xp) end)
    rank = okx and string.format("%d experience for rank %d", xp, info.rank) or "experience refused"
  end
  return string.format("%d of %d traits given, %s", given, info.ntraits or 0, rank)
end

function sotr_el_chars(fname)
  local out = {}
  pcall(function()
    local list = sotr_dec_faction(fname):character_list()
    for i = 0, list:num_items() - 1 do
      local c = list:item_at(i)
      local ok, q = pcall(function() return c:command_queue_index() end)
      if ok and q then out[tostring(q)] = c end
    end
  end)
  return out
end

-- A new character in the realm's family with a man's name and age (the heir,
-- or not), as MK1212's College seats a Pope.
function sotr_el_spawn(fname, info, heir)
  local arts = SOTR_EL_ART[sotr_el_base(fname)] or {}
  if #arts == 0 then return nil, "no portraits for the realm's nobles" end
  local okr, r = pcall(function() return cm:random_number(#arts) end)
  local art = arts[(okr and type(r) == "number" and r >= 1 and r <= #arts) and r or 1]
  local before = sotr_el_chars(fname)
  local ok, err = pcall(function()
    cm:spawn_character_into_family_tree(fname, info.fore or "", info.sur or "", "", "", math.max(16, info.age or 50), true, "", "",
      false, art, heir, false)
  end)
  if not ok then return nil, "spawn refused: " .. tostring(err) end
  for q, c in pairs(sotr_el_chars(fname)) do
    if not before[q] then return c, art end
  end
  return nil, "the new character did not appear"
end

function sotr_el_kill(q)
  local s = "character_cqi:" .. tostring(q)
  pcall(function() cm:set_character_immortality(s, false) end)
  return (pcall(function() cm:kill_character(s, false, false) end))
end

function sotr_el_leader(fname)
  return sotr_dec_leader(fname)   -- 1.0.8: nil when the realm has no ruler
end

-- The elected takes the seat. Returns whether he sits on it.
function sotr_el_seat(fname, win, acting)
  local w, a = sotr_el_snapshot(win.c), sotr_el_snapshot(acting)
  local st = SOTR_EL[fname]
  SOTR_EL_SEATING = true
  sotr_el_log(fname, string.format("seating %s in place of %s: a new character, the heir", w.name, a.name))   -- 1.0.8
  local copy, art = sotr_el_spawn(fname, w, true)
  if not copy then
    SOTR_EL_SEATING = false
    sotr_el_log(fname, "the elected " .. w.name .. " could not be seated (" .. tostring(art) .. "); " .. a.name .. " stays")
    return false
  end
  local cq = sotr_el_num(function() return copy:command_queue_index() end)
  st.seated = cq
  pcall(sotr_house_copy, w.cqi, cq)   -- 1.0.9: his house goes with him
  sotr_el_log(fname, string.format("seating %s: the new character %d made; the acting ruler %d removed", w.name, cq, a.cqi))   -- 1.0.8
  local killed = sotr_el_kill(a.cqi)
  local lead = sotr_el_leader(fname)
  if killed and lead == nil then
    -- 1.0.8: no ruler for the moment (the Ghurids, 22 December): nothing more is
    -- done; the game names the ruler, most likely the new character, its heir
    SOTR_EL_SEATING = false
    sotr_el_log(fname, string.format("the elected %s: the acting ruler %s removed, and the realm has no ruler for the moment; the game will name him (the new character is the heir)",
      w.name, a.name))
    return false
  end
  if not killed or lead ~= cq then
    -- not seated: the new character goes, and the realm keeps its ruler
    sotr_el_kill(cq)
    local back = ""
    if killed then
      local c2 = sotr_el_spawn(fname, a, false)
      back = c2 and ("; " .. a.name .. " back in the council") or ""
      if c2 then pcall(sotr_house_copy, a.cqi, sotr_el_num(function() return c2:command_queue_index() end)) end   -- 1.0.9
    end
    SOTR_EL_SEATING = false
    sotr_el_log(fname, string.format("the elected %s was not seated (the acting ruler %s, the leader now %s)%s", w.name,
      killed and "removed" or "could not be removed", tostring(lead), back))
    return false
  end
  sotr_el_log(fname, string.format("seating %s: he rules; his traits and rank given, his own character %d removed", w.name, w.cqi))   -- 1.0.8
  local got = sotr_el_restore(cq, w)
  sotr_el_kill(w.cqi)
  local back, why = sotr_el_spawn(fname, a, false)
  if back then pcall(sotr_house_copy, a.cqi, sotr_el_num(function() return back:command_queue_index() end)) end   -- 1.0.9
  local got2 = back and sotr_el_restore(sotr_el_num(function() return back:command_queue_index() end), a) or tostring(why)
  SOTR_EL_SEATING = false
  sotr_el_log(fname, string.format("%s seated as %s (portrait %s; %s); %s returns to the council (%s)", w.name,
    sotr_el_realm(fname).title, tostring(art), got, a.name, got2))
  return true
end

function sotr_el_message(fname, kind, which, primary)
  pcall(function()
    cm:show_message_event(fname, "message_event_text_text_sotr_el_" .. kind .. "_title",
      primary or ("message_event_text_text_sotr_el_" .. kind .. "_" .. which),
      "message_event_text_text_sotr_el_" .. kind .. "_" .. which .. "_secondary", true, 936)
  end)
end

-- The ruler has died: the seat falls vacant (not when the script seats a man).
function sotr_el_vacancy(context)
  local c = context:character()
  local fname = c:faction():name()
  local spec, kind = sotr_el_realm(fname)
  if not spec or sotr_dec_turn() <= 1 then return end
  local st = SOTR_EL[fname] or {}
  SOTR_EL[fname] = st
  st.sway = st.sway or {}
  local q = sotr_el_num(function() return c:command_queue_index() end)
  if SOTR_EL_SEATING or (st.seated and st.seated == q) then return end
  local first = not st.vac
  if first then
    st.vac = sotr_dec_turn()
    pcall(sotr_house_end, fname, "the " .. spec.title .. " has died")   -- 1.0.9
    -- 1.0.6: a ruler who dies between turns (the game's old men die at the
    -- turn's start) leaves the realm its whole next turn to canvass: that turn
    -- start is passed over, and the vote comes at the one after
    st.wait = (SOTR_EL_ACTIVE == fname) and 0 or 1
  end
  st.acting = q
  local okh, human = pcall(function() return c:faction():is_human() end)
  if not (okh and human) and first then   -- 1.0.8: AI realms too, in the log
    sotr_el_log(fname, string.format("the seat is vacant; %s acts (the vote waits %d turn start)", sotr_el_name(c), st.wait or 0))
  end
  if okh and human then
    sotr_el_log(fname, string.format("the seat is vacant; %s acts until %s votes", sotr_el_name(c), spec.council))
    if first then sotr_el_message(fname, kind, "vacant") end
  end
end

-- At the start of the realm's next turn: the vote, and the elected seated.
function sotr_el_turn(fname, human)
  local spec, kind = sotr_el_realm(fname)
  local st = SOTR_EL[fname]
  if not spec or not st or not st.vac then return end
  local turn = sotr_dec_turn()
  if (st.wait or 0) > 0 then
    -- 1.0.6: the vacancy turn, to canvass in; the Election panel opens
    st.wait = st.wait - 1
    if human then pcall(function() cm:add_time_trigger("sotr_el_open", 1.5) end) end
    return
  end
  if turn <= st.vac then return end
  st.vac = nil
  local acting = sotr_el_lead(fname)   -- 1.0.8
  local cands = sotr_el_candidates(fname, true)
  local win = acting and sotr_el_ballot(fname, cands)
  if not win then st.sway = {}; return end
  local aq = sotr_el_num(function() return acting:command_queue_index() end)
  local acting_name = sotr_el_name(acting)
  local tally = {}
  for _, e in ipairs(cands) do table.insert(tally, string.format("%s %d", e.name, e.votes)) end
  local seated = win.cqi == aq or sotr_el_seat(fname, win, acting)
  local okhs, hserr = true, nil
  if seated then okhs, hserr = pcall(sotr_house_sync, fname, true) end   -- 1.0.9: the elected's house's terms
  if not okhs then sotr_el_log(fname, "the houses failed: " .. tostring(hserr)) end
  st.last = {turn = turn, votes = win.votes, of = spec.electors, ok = seated and 1 or 0, name = win.name}
  -- 1.0.6: the result, for the Election panel
  local rows = {}
  local houses = sotr_house_on(fname)   -- 1.0.9: Venice's cards and lines show the house
  for _, e in ipairs(cands) do
    table.insert(rows, {name = e.name, post = (houses and sotr_house_label(e.cqi)) or e.post or "", votes = e.votes or 0, won = (e == win)})
  end
  table.sort(rows, function(a, b)
    if a.votes ~= b.votes then return a.votes > b.votes end
    return a.won and not b.won
  end)
  st.result = {rows = rows, name = win.name, votes = win.votes, of = spec.electors, seated = seated, confirmed = (win.cqi == aq),
    acting = acting_name, house = houses and sotr_house_label(win.cqi) or nil}
  if human then pcall(function() cm:add_time_trigger("sotr_el_result", 1.5) end) end
  st.sway = {}
  sotr_el_log(fname, string.format("%s votes: %s; %s %s", spec.council, table.concat(tally, ", "), win.name,
    seated and (win.cqi == aq and "confirmed" or "elected") or "elected but not seated"))
  if human then
    if seated then
      local fore = nil
      local nl = sotr_el_lead(fname)   -- 1.0.8
      if nl then pcall(function() fore = nl:get_forename() end) end
      sotr_el_message(fname, kind, "elected", fore)
    else
      sotr_el_message(fname, kind, "failed")
    end
  end
end

function sotr_el_canvass(fname, cqi)
  local spec = sotr_el_realm(fname)
  if not spec then return false end
  local st = SOTR_EL[fname] or {}
  SOTR_EL[fname] = st
  st.sway = st.sway or {}
  local k = tostring(cqi)
  local n = st.sway[k] or 0
  if n >= SOTR_EL_SWAY_MAX then return false end
  st.sway[k] = n + 1
  sotr_dec_cost(fname, "elect", SOTR_EL_COST_TURNS)
  sotr_el_log(fname, string.format("canvassed for %s (%d of %d)", k, n + 1, SOTR_EL_SWAY_MAX))
  return true
end

-- ---------------------------------------------------------------------------
-- 1.0.6: the Election panel, as MK1212's College of Cardinals shows a
-- conclave (mechanics_pope_ui.lua): the College's own layouts, in a holder of
-- State of the Realm's so that neither touches the other's panel. A card for
-- each candidate with a tick; Canvass (Confirm) for the ticked man, Close
-- (Decline). After the vote: each man's votes, most first, and OK.
-- ---------------------------------------------------------------------------
SOTR_EL_PANEL = nil      -- "canvass" or "result" while open
SOTR_EL_ROWS = {}        -- tick row -> the candidate's cqi
SOTR_EL_TICKED = nil
SOTR_EL_ACTIVE = nil     -- the realm whose turn it is
-- Where a card's labels and values go, as the College places them (x from the
-- card's left edge, width): the values move right of their labels. Influence
-- is a longer label than the College's Nature (about 75 pixels from 328), so
-- its value starts at 412; both values are short and end before the tick at 448.
SOTR_EL_ROW_FIELDS = {
  {"tx_cardinal_age", 328}, {"tx_cardinal_level", 328},
  {"dy_cardinal_name", 152, 172}, {"dy_cardinal_faction", 152, 172},
  {"dy_cardinal_age", 388, 56}, {"dy_cardinal_level", 412, 34},
  {"dy_cardinal_rank"}, {"tx_cardinal_name"}, {"tx_cardinal_faction"}
}

function sotr_el_ui(parent, id)
  local ok, f = pcall(function() return parent:Find(id) end)
  if ok and f then return UIComponent(f) end
  return nil
end
function sotr_el_ui_text(parent, id, text)
  local u = sotr_el_ui(parent, id)
  if u then u:SetStateText(text) end
  return u
end
function sotr_el_ui_show(parent, id, vis)
  local u = sotr_el_ui(parent, id)
  if u then u:SetVisible(vis) end
  return u
end

-- 1.0.7: two holders: in the Faction panel while it is open (so the panel is
-- drawn in front of it, as the decrees window is), else at the top of the
-- interface (as the College's panels, over the map).
SOTR_EL_HOLDERS = {"sotr_election_holder_clan", "sotr_election_holder"}
SOTR_EL_HOST = nil      -- "clan" or "root" while open

function sotr_el_close()
  for _, hid in ipairs(SOTR_EL_HOLDERS) do
    pcall(function()
      local h = cm:ui_root():Find(hid)
      if h then
        h = UIComponent(h)
        local p = h:Find("sotr_election_panel")
        if p then pcall(function() UIComponent(p):UnLockPriority() end) end
        h:DestroyChildren()
      end
    end)
  end
  SOTR_EL_PANEL, SOTR_EL_TICKED, SOTR_EL_ROWS, SOTR_EL_HOST = nil, nil, {}, nil
end

-- A value cut to fit before the Age and Influence labels (the College's rule).
function sotr_el_fit(text)
  text = tostring(text or "")
  if string.len(text) <= 20 then return text end
  return string.sub(text, 1, 17) .. "..."
end

function sotr_el_flag(fname)
  local key = "mk_fact_unknown"
  if type(Get_Flag_Key_Pope_UI) == "function" then
    local ok, k = pcall(Get_Flag_Key_Pope_UI, sotr_el_base(fname))
    if ok and type(k) == "string" and k ~= "" then key = k end
  end
  return "UI/new/faction_flags/" .. key .. "_flag_big"
end

function sotr_el_cap(text)
  text = tostring(text or "")
  return string.upper(string.sub(text, 1, 1)) .. string.sub(text, 2)
end

-- One candidate's card, as the College's Add_Cardinal_Row_Pope_UI lays it out.
function sotr_el_card(list_box, rid, fname, name, post, age, infl, top, tip, plabel)
  list_box:CreateComponent(rid, "UI/new/cardinal_template")
  local row = UIComponent(list_box:Find(rid))
  local rx, ry = row:Position()
  row:SetInteractive(true)
  for _, fld in ipairs(SOTR_EL_ROW_FIELDS) do
    local u = sotr_el_ui(row, fld[1])
    if u then
      if fld[2] then
        local _, fy = u:Position()
        u:SetMoveable(true)
        u:MoveTo(rx + fld[2], fy)
        u:SetMoveable(false)
      end
      if fld[3] then
        local _, fh = u:Bounds()
        u:Resize(fld[3], fh)
      end
      u:SetInteractive(false)
    end
  end
  sotr_el_ui_text(row, "tx_cardinal_name", "Name:")
  sotr_el_ui_text(row, "dy_cardinal_name", sotr_el_fit(name))
  sotr_el_ui_text(row, "tx_cardinal_faction", plabel or "Post:")
  sotr_el_ui_text(row, "dy_cardinal_faction", sotr_el_fit(post))
  sotr_el_ui_text(row, "tx_cardinal_age", "Age:")
  sotr_el_ui_text(row, "dy_cardinal_age", tostring(age))
  sotr_el_ui_text(row, "tx_cardinal_level", "Influence:")
  sotr_el_ui_text(row, "dy_cardinal_level", tostring(infl))
  sotr_el_ui_text(row, "dy_cardinal_rank", top)
  if tip then pcall(function() row:SetTooltipText(tip) end) end
  pcall(function()
    row:CreateComponent("faction_logo", sotr_el_flag(fname))
    local logo = UIComponent(row:Find("faction_logo"))
    logo:Resize(64, 64)
    logo:SetMoveable(true)
    logo:MoveTo(rx, ry + 22)
    logo:SetMoveable(false)
    logo:SetInteractive(false)
  end)
  return row
end

function sotr_el_tick(i)
  for _, hid in ipairs(SOTR_EL_HOLDERS) do
    local h = sotr_el_ui(cm:ui_root(), hid)
    local t = h and sotr_el_ui(h, "sotr_el_tick_" .. tostring(i)) or nil
    if t then return t end
  end
  return nil
end

-- The ticked row: the ticks are toggles, so their state is read; the last
-- clicked breaks a tie (as the College reads its ticks).
function sotr_el_ticked()
  local sel = nil
  for i, _ in pairs(SOTR_EL_ROWS) do
    local t = sotr_el_tick(i)
    if t then
      local ok, state = pcall(function() return tostring(t:CurrentState()) end)
      if ok and string.find(state, "selected") and (sel == nil or i == SOTR_EL_TICKED) then sel = i end
    end
  end
  return sel or SOTR_EL_TICKED
end

function sotr_el_in_panel(component)
  local ok, inside = pcall(function()
    local u = UIComponent(component)
    for _ = 1, 20 do
      local uid = u:Id()
      if uid == "sotr_election_holder" or uid == "sotr_election_holder_clan" then return true end
      local p = u:Parent()
      if not p then return false end
      u = UIComponent(p)
    end
    return false
  end)
  return ok and inside
end

function sotr_el_build(me, spec, mode)
  sotr_el_close()
  local root = cm:ui_root()
  local host, hid, where = root, "sotr_election_holder", "root"
  if SOTR_DEC_CLAN then
    local clan, in_clan = sotr_dec_host()
    if in_clan then host, hid, where = clan, "sotr_election_holder_clan", "clan" end
  end
  if not host:Find(hid) then host:CreateComponent(hid, "UI/campaign ui/script_dummy") end
  local holder = UIComponent(host:Find(hid))
  holder:SetVisible(true)
  holder:DestroyChildren()
  local fig, fig_note = nil, ""
  local fig_layout = SOTR_EL_FIGURES[sotr_el_base(me)]
  if fig_layout then   -- 1.0.9: the Doge's portrait, as the College shows the Pope's
    local okf, made = pcall(sotr_el_figure_make, holder, fig_layout)
    if okf then fig = made else fig_note = "; the portrait failed: " .. tostring(made) end
  end
  holder:CreateComponent("sotr_election_panel", "ui/new/pope_election_panel")
  local panel = UIComponent(holder:Find("sotr_election_panel"))
  -- left over from the recruitment panel the College's layout was copied from
  sotr_el_ui_show(panel, "button_hire", false)
  sotr_el_ui_show(panel, "button_confirm", false)
  -- the text box holds two and a half lines; the College makes it 20 taller for three
  local tp = sotr_el_ui(panel, "textpanel")
  if tp then
    local w, h = tp:Bounds()
    tp:Resize(w, h + 20)
  end
  sotr_el_ui_text(panel, "tx_title", "Election of the " .. spec.title)
  local st = SOTR_EL[me] or {}
  local list_box = sotr_el_ui(panel, "list_box")
  list_box:DestroyChildren()
  SOTR_EL_ROWS, SOTR_EL_TICKED = {}, nil
  local lead = sotr_el_lead(me)   -- 1.0.8
  local lname = lead and sotr_el_name(lead) or "-"
  local council = sotr_el_cap(spec.council)
  if mode == "result" and st.result then
    local r = st.result
    local text
    if r.seated and r.confirmed then
      sotr_el_ui_text(panel, "dy_pope_name", string.format("%s confirmed as %s", r.name, spec.title))
      text = string.format("%s has confirmed %s as %s, with %d of %d votes. He reigns for life; at his death %s will vote again.",
        council, r.name, spec.title, r.votes or 0, r.of or spec.electors, spec.council)
    elseif r.seated then
      sotr_el_ui_text(panel, "dy_pope_name", string.format("%s elected %s", r.name, spec.title) .. (r.house and (", of the " .. r.house) or ""))
      text = string.format("%s has elected %s %s, with %d of %d votes. He keeps his name and age, his traits and rank are carried over where the game allows, and %s returns to the council.",
        council, r.name, spec.title, r.votes or 0, r.of or spec.electors, r.acting or "the acting ruler")
    else
      sotr_el_ui_text(panel, "dy_pope_name", "The election could not be carried out")
      text = string.format("%s elected %s, with %d of %d votes, but the game would not seat him: %s keeps the seat.",
        council, r.name, r.votes or 0, r.of or spec.electors, r.acting or "the acting ruler")
    end
    sotr_el_ui_text(panel, "textpanel", text)
    sotr_el_ui_text(panel, "tx_preferati", "The votes")
    for i, e in ipairs(r.rows or {}) do
      local id = "sotr_el_result_" .. tostring(i)
      list_box:CreateComponent(id, "UI/new/tx_votes")
      UIComponent(list_box:Find(id)):SetStateText(string.format("%s (%s): %d %s%s", e.name, e.post, e.votes,
        e.votes == 1 and "vote" or "votes", e.won and (r.seated and " - elected" or " - elected, not seated") or ""))
    end
    list_box:Layout()
  else
    mode = "canvass"
    local vacant = st.vac ~= nil
    local cands = sotr_el_candidates(me, vacant)
    local rules = string.format("each by lot, in proportion to a man's support. Tick a man and Canvass: support +50%%, up to %d times (tax -%d%%, %d turns).",
      SOTR_EL_SWAY_MAX, SOTR_EL_TAX, SOTR_EL_COST_TURNS)
    if vacant then
      local age = lead and sotr_el_num(function() return lead:age() end) or 0   -- 1.0.12: the acting ruler, shown
      sotr_el_ui_text(panel, "dy_pope_name", lead and string.format("Acting %s %s, %d", spec.title, lname, age) or "The seat is vacant")
      sotr_el_ui_text(panel, "textpanel", string.format("The %s is dead; %s acts for him. %s %d electors vote at the start of your next turn, %s",
        spec.title, lname, sotr_el_cap(spec.of), spec.electors, rules))
    else
      local age = lead and sotr_el_num(function() return lead:age() end) or 0
      sotr_el_ui_text(panel, "dy_pope_name", string.format("%s %s, %d", spec.title, lname, age))
      sotr_el_ui_text(panel, "textpanel", string.format("He reigns for life. At his death %s %d electors choose among these %d, %s",
        spec.of, spec.electors, #cands, rules))
    end
    sotr_el_ui_text(panel, "tx_preferati", "Candidates")
    local rows, meta = {}, {}   -- the cards, and what each is for (a game component takes no fields of ours)
    for i, e in ipairs(cands) do
      local top = string.format("Expected %d of %d votes (%d%%)", e.expect, spec.electors, math.floor(e.share * 100 + 0.5))
      if e.sway > 0 then top = top .. string.format(", canvassed %d of %d", e.sway, SOTR_EL_SWAY_MAX) end
      local tip = string.format("%s||%s; rank %d, loyalty %d. Support grows with a man's influence, rank, years and loyalty, as %s weighs them%s.%s",
        e.name, e.post, e.rank, math.max(0, e.loy), spec.council,
        e.sway > 0 and string.format(", and by half for each time he is canvassed (%d of %d)", e.sway, SOTR_EL_SWAY_MAX) or "",
        e.army and " If elected he leaves his army for the seat." or "")
      local hs = sotr_house_on(me) and sotr_house_of(e.cqi) or nil   -- 1.0.9: his house
      if hs then
        local H = SOTR_HOUSES[hs]
        if e.lead then top = e.post .. ". " .. top end
        tip = tip .. string.format(" Of %s%s: if elected, %s.", H.of, H.party and (", " .. H.party) or "", sotr_house_offer(me, hs))
      end
      rows[i] = sotr_el_card(list_box, "sotr_el_row_" .. tostring(i), me, e.name, hs and SOTR_HOUSES[hs].name or e.post, e.age, e.infl,
        top, tip, hs and "House:" or nil)
      meta[i] = {cqi = e.cqi, max = e.sway >= SOTR_EL_SWAY_MAX, name = e.name}
    end
    list_box:Layout()
    for i, row in ipairs(rows) do
      if not meta[i].max then
        local rx, ry = row:Position()
        list_box:CreateComponent("sotr_el_tick_" .. tostring(i), "UI/new/basic_toggle_accept")
        local tick = UIComponent(list_box:Find("sotr_el_tick_" .. tostring(i)))
        tick:SetMoveable(true)
        tick:MoveTo(rx + 448, ry + 30)
        tick:SetMoveable(false)
        tick:SetTooltipText(string.format("Tick to canvass for %s, then Canvass.", meta[i].name))
        tick:SetState("active")
        SOTR_EL_ROWS[i] = meta[i].cqi
      end
    end
  end
  -- canvassing: Canvass and Close; the result: only OK
  sotr_el_ui_show(panel, "button_set", true)
  local ad = sotr_el_ui_show(panel, "accept_decline", mode == "canvass")
  local ok = sotr_el_ui_show(panel, "accept", mode ~= "canvass")
  if ad then
    local a = sotr_el_ui_show(ad, "button_accept", mode == "canvass")
    local d = sotr_el_ui_show(ad, "button_decline", mode == "canvass")
    if a then a:SetTooltipText(string.format("Canvass||Gifts to %s electors for the ticked man: his support +50%%, up to %d times in an election. Gifts to the Electors: tax -%d%% for %d turns.",
      spec.of, SOTR_EL_SWAY_MAX, SOTR_EL_TAX, SOTR_EL_COST_TURNS)) end
    if d then d:SetTooltipText("Close") end
  end
  if ok then
    local a = sotr_el_ui_show(ok, "button_accept", mode ~= "canvass")
    if a then a:SetTooltipText("Close") end
  end
  -- on the map, a hold on input as the College's panels have; in the Faction
  -- panel none, as the decrees window has none (the hold put it behind)
  if where == "root" then panel:LockPriority(60) end
  SOTR_EL_PANEL, SOTR_EL_HOST = mode, where
  if fig then
    local okp, note = pcall(sotr_el_figure_place, fig, panel, me, spec, mode, st)
    fig_note = "; " .. (okp and tostring(note) or ("the portrait failed: " .. tostring(note)))
  end
  local px, py = panel:Position()
  local pw, ph = panel:Bounds()
  local n = 0
  pcall(function() n = sotr_el_ui(panel, "list_box"):ChildCount() end)
  sotr_el_log(me, string.format("the Election panel (%s) shown %s at %d,%d, %dx%d, %d entries%s",
    mode, where == "clan" and "in the Faction panel" or "over the map", px, py, pw, ph, n, fig_note))
end

-- Opens the panel; not while one of the College's own panels is open.
function sotr_el_open(mode)
  local me = cm:get_local_faction()
  local spec = sotr_el_realm(me)
  if not spec then return false end
  if POPE_ELECTION_PANEL_OPEN == true or CRUSADE_PANEL_OPEN == true then
    sotr_el_log(me, "the Election panel waits: one of the College's panels is open")
    return false
  end
  pcall(function()
    local p = sotr_dec_host():Find("SotR_Dec_Panel")
    if p then UIComponent(p):SetVisible(false) end
  end)
  SOTR_DEC_OPEN = false
  local ok, err = pcall(sotr_el_build, me, spec, mode or "canvass")
  if not ok then
    sotr_el_log(me, "the Election panel failed: " .. tostring(err))
    sotr_el_close()
    return false
  end
  return true
end

function SotR_El_Clicked(context)
  if not SOTR_EL_PANEL or POPE_ELECTION_PANEL_OPEN == true or CRUSADE_PANEL_OPEN == true then return end
  local id = tostring(context.string or "")
  local row = tonumber(string.match(id, "^sotr_el_tick_(%d+)$") or "")
  if row then
    SOTR_EL_TICKED = row
    for i, _ in pairs(SOTR_EL_ROWS) do
      if i ~= row then
        local t = sotr_el_tick(i)
        if t then pcall(function() t:SetState("active") end) end
      end
    end
    return
  end
  if (id == "button_accept" or id == "button_decline") and sotr_el_in_panel(context.component) then
    local me = cm:get_local_faction()
    if SOTR_EL_PANEL == "result" or id == "button_decline" then
      pcall(function() cm:add_time_trigger("sotr_el_close", 0.1) end)
      return
    end
    local sel = sotr_el_ticked()
    if sel and SOTR_EL_ROWS[sel] then
      sotr_el_canvass(me, SOTR_EL_ROWS[sel])
      pcall(function() cm:add_time_trigger("sotr_el_redraw", 0.1) end)
    else
      sotr_el_log(me, "Canvass clicked with nobody ticked")
    end
  end
end

-- The decrees window's rows for an elective realm: the candidates.
function sotr_el_items(me, spec, header, row)
  local st = SOTR_EL[me] or {}
  local vacant = st.vac ~= nil
  local cands = sotr_el_candidates(me, vacant)
  header(string.format("Candidates: the realm's %d most eminent nobles", #cands),
    string.format("Candidates||The %d nobles with the most support stand, of %d and over. Support grows with a man's influence, rank, years and loyalty, as %s weighs them. Each of its %d electors votes by lot, in proportion to each man's support: the expected votes are an average, not a promise. The elected keeps his name and age; his traits and rank are carried over where the game allows.",
      SOTR_EL_CANDIDATES, SOTR_EL_MIN_AGE, spec.council, spec.electors))
  if #cands == 0 then
    row("V_none", "No candidate", "No noble of the realm is old enough to stand.", "", nil, "-", false, nil, "No candidate")
  end
  for _, e in ipairs(cands) do
    local status = e.lead and ("Acting " .. spec.title) or nil
    local does = string.format("Age %d, rank %d, influence %d, loyalty %d", e.age, e.rank, e.infl, math.max(0, e.loy))
    if sotr_house_on(me) then does = sotr_house_label(e.cqi) .. "; a" .. string.sub(does, 2) end   -- 1.0.9
    local cost = string.format("Expected votes: %d of %d (%d%%)", e.expect, spec.electors, math.floor(e.share * 100 + 0.5))
    if e.sway > 0 then cost = cost .. string.format(";  canvassed %d of %d times", e.sway, SOTR_EL_SWAY_MAX) end
    local can = e.sway < SOTR_EL_SWAY_MAX
    local tip = e.name .. "||" .. does .. ". " .. cost .. "."
    local btip = "Canvass||" .. (can and string.format("Gifts to %s's electors for %s: his support grows by half (up to %d times in an election). The crown's outlay: tax -%d%% for %d turns.",
      spec.council, e.name, SOTR_EL_SWAY_MAX, SOTR_EL_TAX, SOTR_EL_COST_TURNS) or "He has been canvassed for as often as he can be in this election.")
    local note = e.army and "If elected he leaves his army for the seat" or nil
    row("V_" .. e.cqi, e.name, does, cost, status, "Canvass", can, tip, btip, note)
  end
end

-- The window's first line for an elective realm.
function sotr_el_line(me, spec)
  local st = SOTR_EL[me] or {}
  local f = sotr_dec_faction(me)
  local lead = sotr_el_lead(me)   -- 1.0.8
  if st.vac then
    return string.format("%s acts as %s until %s votes, at the start of your next turn.",   -- 1.0.12
      lead and sotr_el_name(lead) or "The heir", spec.title, spec.council)
  end
  local age = lead and sotr_el_num(function() return lead:age() end) or 0
  return string.format("%s %s, %d. At his death %s's %d electors choose his successor from these men.",
    spec.title, lead and sotr_el_name(lead) or "-", age, spec.council, spec.electors)
end

-- ---------------------------------------------------------------------------
-- 1.0.9: the houses of Venice. Every Venetian noble belongs to one of three
-- houses of the Great Council, and while a Doge reigns his house's terms hold:
--   Case Vecchie (the Longhi): wealth +10% from all sources; the nobles of the
--     other two houses out of favour (a trait, loyalty -1, a level on again at
--     the reign's end: SOTR_HOUSE_TRAIT_LEVELS);
--   Case Nuove (the Curti): sea trade wealth +10%; land armies' upkeep -10%;
--     the realms holding coasts on the Adriatic, Ionian and Aegean grow
--     unfriendly. Attila has no effect for relations with one realm, so their
--     AI is pushed towards an unfriendly stance to Venice, as MK1212's College
--     pushes its goodwill;
--   Case fatte per soldo: when one of theirs is elected, 2,000 florins for each
--     region the realm holds (at least 10,000), and corruption +4% from bought
--     offices that outlasts his reign (1.0.12; each election of a Doge of the
--     other houses takes 1% away; 0 to 30%, the bundle sotr_house_graft_N).
-- A noble's house is drawn once from his character number and kept; a seated
-- man's new character keeps his house. The terms end at the Doge's death, and
-- the vote brings in the next Doge's.
-- ---------------------------------------------------------------------------
SOTR_HOUSES = {
  {key = "vecchie", name = "Case Vecchie", of = "the Case Vecchie", party = "the Longhi", share = 40, bundle = "sotr_house_vecchie",
   graft = -1, terms = "wealth +10% from all sources; the nobles of the other two houses out of favour (loyalty -1)"},
  {key = "nuove", name = "Case Nuove", of = "the Case Nuove", party = "the Curti", share = 35, bundle = "sotr_house_nuove",
   graft = -1, terms = "sea trade wealth +10%; land armies' upkeep -10%; the realms on the Adriatic, Ionian and Aegean grow unfriendly"},
  {key = "soldo", name = "Case fatte per soldo", of = "the Case fatte per soldo", share = 25, bundle = "sotr_house_soldo", gift = 2000, gift_min = 10000,
   graft = 4, terms = nil},
}
SOTR_HOUSE_REALMS = {mk_fact_venice = true}
SOTR_HOUSE = SOTR_HOUSE or {}              -- a noble's character number (text) -> his house, 1 to 3 (saved)
SOTR_HOUSE_REIGN = SOTR_HOUSE_REIGN or {}  -- faction -> {h = house, q = the Doge's number, snub = {number = true}, sea = {faction = true}} (saved)
SOTR_HOUSE_TRAIT = "sotr_trait_house_out_of_favour"
SOTR_HOUSE_TRAIT_OK = SOTR_HOUSE_TRAIT_OK or false   -- set by the launcher's database data once the trait is there
-- Attila's scripts can add a trait but not take one away, so the trait's levels
-- alternate: odd levels Out of Favour (loyalty -1), even levels Back in Favour
-- (nothing); each step is one level on, out of favour and back in five times.
SOTR_HOUSE_TRAIT_LEVELS = 10
SOTR_HOUSE_FAVOUR = SOTR_HOUSE_FAVOUR or {}   -- a noble's number (text) -> the steps he has had (saved)
SOTR_HOUSE_GRAFT = SOTR_HOUSE_GRAFT or {}     -- 1.0.12: faction -> corruption from bought offices, 0 to 30 (saved)
SOTR_HOUSE_GRAFT_MAX = 30

-- 1.0.12: the realm's regions, and the Case fatte per soldo's payment
function sotr_house_regions(fname)
  local n = 0
  pcall(function() n = cm:model():world():faction_by_key(fname):region_list():num_items() end)
  return n
end

-- florins as the game writes them: 14,000
function sotr_house_florins(n)
  local out, k = tostring(math.floor((n or 0) + 0.5)), 1
  while k > 0 do out, k = string.gsub(out, "^(-?%d+)(%d%d%d)", "%1,%2") end
  return out
end

function sotr_house_gift(fname, H)
  if not H or not H.gift then return 0 end
  return math.max(H.gift_min or 0, H.gift * sotr_house_regions(fname))
end

-- what a man's election brings, now
function sotr_house_elect_terms(fname, h)
  local H = SOTR_HOUSES[h]
  if not H then return "" end
  local g = SOTR_HOUSE_GRAFT[fname] or 0
  local parts = {}
  if H.gift then
    table.insert(parts, string.format("%s florins to the treasury (%s for each of the realm's %d regions, at least %s)",
      sotr_house_florins(sotr_house_gift(fname, H)), sotr_house_florins(H.gift), sotr_house_regions(fname), sotr_house_florins(H.gift_min)))
  end
  if (H.graft or 0) > 0 then
    table.insert(parts, string.format("corruption +%d%% from bought offices, which outlasts his reign (now %d%%)", H.graft, g))
  elseif (H.graft or 0) < 0 and g > 0 then
    table.insert(parts, string.format("corruption from bought offices %d%% (now %d%%)", H.graft, g))
  end
  return table.concat(parts, ", and ")
end

-- what his reign brings
function sotr_house_reign_terms(fname, h)
  local H = SOTR_HOUSES[h]
  if not H then return "" end
  if H.terms then return "while he reigns: " .. H.terms end
  return string.format("his house paid for his election, and the offices it bought outlast his reign (corruption from bought offices now %d%%)",
    SOTR_HOUSE_GRAFT[fname] or 0)
end

-- a candidate's whole offer, if elected: his election's, then his reign's
function sotr_house_offer(fname, h)
  local e = sotr_house_elect_terms(fname, h)
  local H = SOTR_HOUSES[h]
  if not H or not H.terms then return e end
  return (e ~= "" and (e .. "; ") or "") .. H.terms
end

-- the bought offices moved by an election: the realm bundle of that level
function sotr_house_graft(fname, delta)
  local old = SOTR_HOUSE_GRAFT[fname] or 0
  local new = math.max(0, math.min(SOTR_HOUSE_GRAFT_MAX, old + (delta or 0)))
  if new == old then return string.format("corruption from bought offices stays %d%%", old) end
  if old > 0 then pcall(function() cm:remove_effect_bundle("sotr_house_graft_" .. old, fname) end) end
  local ok = true
  if new > 0 then ok = pcall(function() cm:apply_effect_bundle("sotr_house_graft_" .. new, fname, 0) end) end
  SOTR_HOUSE_GRAFT[fname] = new > 0 and new or nil
  return string.format("corruption from bought offices %d%% to %d%%%s", old, new, ok and "" or " (the bundle refused)")
end
SOTR_HOUSE_STANCE = "CAI_STRATEGIC_STANCE_UNFRIENDLY"
-- the coastal regions on the Adriatic, the Ionian and the Aegean (MK1212's map)
SOTR_HOUSE_SEA_REGIONS = {
  "att_reg_venetia_aquileia", "att_reg_venetia_ravenna", "att_reg_venetia_verona", "att_reg_dalmatia_salona",
  "att_reg_macedonia_dyrrhachium", "att_reg_magna_graecia_tarentum",
  "att_reg_magna_graecia_rhegium", "att_reg_magna_graecia_syracusae", "att_reg_macedonia_corinthus",
  "att_reg_macedonia_thessalonica", "att_reg_thracia_trimontium", "att_reg_thracia_constantinopolis", "att_reg_asia_cyzicus",
  "att_reg_asia_ephesus", "att_reg_mediterraneus_orientalis_gortyna", "att_reg_mediterraneus_orientalis_rhodes",
}

function sotr_house_log(fname, text) pcall(sotr_goods_log, "houses: " .. tostring(fname) .. ": " .. text) end

-- 1.0.11: the player's realm and provinces as the game reports them to
-- scripts, at a save, a load and the turn's start (before and after State of
-- the Realm's work): whether the game's own figures move when a save loads.
function sotr_figures_log(why)
  local me = cm:get_local_faction()
  local f = sotr_dec_faction(me)
  if not f then return end
  local function get(fn)
    local ok, v = pcall(fn)
    if not ok or v == nil then return "?" end
    if type(v) == "number" then return tostring(math.floor(v * 100 + 0.5) / 100) end
    return tostring(v)
  end
  local parts = {"treasury " .. get(function() return f:treasury() end), "food shortage " .. get(function() return f:has_food_shortage() end),
    "losing money " .. get(function() return f:losing_money() end), "trade value " .. get(function() return f:trade_value() end)}
  local regs = {}
  pcall(function()
    local rl = f:region_list()
    for i = 0, rl:num_items() - 1 do
      local r = rl:item_at(i)
      table.insert(regs, string.format("%s %s/%s/%s/%s", (string.gsub(r:name(), "^att_reg_", "")), get(function() return r:public_order() end),
        get(function() return r:town_wealth_growth() end), get(function() return r:region_wealth_change_percent() end),
        get(function() return r:squalor() end)))
    end
  end)
  table.sort(regs)
  pcall(sotr_goods_log, "figures (" .. why .. "): " .. table.concat(parts, ", ") .. "; provinces (order/wealth growth/wealth change/squalor): "
    .. table.concat(regs, ", "))
end
cm:register_saving_game_callback(function(context) pcall(sotr_figures_log, "saving") end)

function sotr_house_on(fname) return SOTR_HOUSE_REALMS[sotr_el_base(fname)] == true end

-- A noble's house: drawn once from his number (so in the same proportions,
-- 40, 35 and 25 in a hundred, and the same on every machine), then kept.
function sotr_house_of(q)
  q = tonumber(q)
  if not q then return nil end
  local k = tostring(q)
  local h = SOTR_HOUSE[k]
  if not h then
    local r = (q * 7919 + 13) % 100
    local acc = 0
    h = #SOTR_HOUSES
    for i, H in ipairs(SOTR_HOUSES) do
      acc = acc + H.share
      if r < acc then h = i; break end
    end
    SOTR_HOUSE[k] = h
  end
  return h
end

function sotr_house_label(q)
  local h = sotr_house_of(q)
  return h and SOTR_HOUSES[h].name or nil
end

-- A seated man's new character, or the acting ruler's return to the council: the same house.
function sotr_house_copy(from, to)
  local h = sotr_house_of(from)
  if h and tonumber(to) then SOTR_HOUSE[tostring(tonumber(to))] = h end
end

-- The realm's living nobles: {c, q, k}.
function sotr_house_nobles(fname)
  local out = {}
  pcall(function()
    local list = sotr_dec_faction(fname):character_list()
    for i = 0, list:num_items() - 1 do
      local c = list:item_at(i)
      local okg, gen = pcall(function() return c:character_type("general") end)
      if okg and gen and sotr_noble_ok(c) then
        local q = sotr_el_num(function() return c:command_queue_index() end)
        if q > 0 then table.insert(out, {c = c, q = q, k = tostring(q)}) end
      end
    end
  end)
  return out
end

-- One step of the trait: out of favour (an odd number of steps) or back in
-- favour (even). Given only when the launcher has put the trait in the
-- database (SOTR_HOUSE_TRAIT_OK): the game is never asked for a trait it does
-- not have. on: out of favour (only from even), else back (only from odd).
function sotr_house_trait(q, on)
  if SOTR_HOUSE_TRAIT_OK ~= true then return false end
  local k = tostring(q)
  local steps = SOTR_HOUSE_FAVOUR[k] or 0
  if on and (steps % 2 == 1 or steps >= SOTR_HOUSE_TRAIT_LEVELS - 1) then return false end
  if not on and steps % 2 == 0 then return false end
  local ok = pcall(function() cm:force_add_trait("character_cqi:" .. k, SOTR_HOUSE_TRAIT, false) end)
  if ok then SOTR_HOUSE_FAVOUR[k] = steps + 1 end
  return ok
end

-- What the game says the trait's level is (for the log).
function sotr_house_trait_level(c)
  local ok, l = pcall(function() return c:trait_level(SOTR_HOUSE_TRAIT) end)
  return (ok and type(l) == "number") and l or -1
end

-- The realms that hold a coast on the three seas (not the realm itself, its
-- allies, its enemies at war, the Papacy whose stance MK1212's College keeps,
-- rebels or players).
function sotr_house_sea_realms(fname)
  local want, me = {}, sotr_dec_faction(fname)
  local papacy = (type(PAPAL_STATES_KEY) == "string" and PAPAL_STATES_KEY) or "mk_fact_papacy"
  for _, key in ipairs(SOTR_HOUSE_SEA_REGIONS) do
    pcall(function()
      local region = cm:model():world():region_manager():region_by_key(key)
      if not region then return end
      local okn, null = pcall(function() return region:is_null_interface() end)
      if okn and null then return end
      local oka, abandoned = pcall(function() return region:is_abandoned() end)
      if oka and abandoned then return end
      local of = region:owning_faction()
      if not of then return end
      local okf, fnull = pcall(function() return of:is_null_interface() end)
      if okf and fnull then return end
      local name = of:name()
      if name == fname or name == papacy or name == "rebels" or string.find(name, "separatist") then return end
      if sotr_el_base(name) == sotr_el_base(fname) then return end
      local okh, human = pcall(function() return of:is_human() end)
      if okh and human then return end
      if me then
        local okw, war = pcall(function() return of:at_war_with(me) end)
        if okw and war then return end
        local okl, ally = pcall(function() return of:allied_with(me) end)
        if okl and ally then return end
      end
      want[name] = true
    end)
  end
  return want
end

function sotr_house_seas(fname, r, on)
  local want = on and sotr_house_sea_realms(fname) or {}
  local added, cleared = {}, {}
  for f, _ in pairs(r.sea) do
    if not want[f] then
      pcall(function() cm:cai_strategic_stance_manager_clear_all_promotions_between_factions(f, fname) end)
      r.sea[f] = nil
      table.insert(cleared, f)
    end
  end
  for f, _ in pairs(want) do
    if not r.sea[f] then
      local ok = pcall(function() cm:cai_strategic_stance_manager_promote_specified_stance_towards_target_faction(f, fname, SOTR_HOUSE_STANCE) end)
      if ok then r.sea[f] = true; table.insert(added, f) end
    end
  end
  table.sort(added)
  table.sort(cleared)
  return added, cleared
end

-- What the reign's house does each turn: the out of favour, and the seas.
function sotr_house_upkeep(fname, r)
  local H = SOTR_HOUSES[r.h]
  if not H then return "" end
  local notes = {}
  local alive = {}
  local nobles = sotr_house_nobles(fname)
  for _, n in ipairs(nobles) do alive[n.k] = true end
  if H.key == "vecchie" then
    local given = 0
    for _, n in ipairs(nobles) do
      if n.q ~= r.q and sotr_house_of(n.q) ~= r.h and not r.snub[n.k] then
        if (SOTR_HOUSE_FAVOUR[n.k] or 0) % 2 == 1 then r.snub[n.k] = true   -- out of favour already
        elseif sotr_house_trait(n.q, true) then r.snub[n.k] = true; given = given + 1 end
      end
    end
    if given > 0 then table.insert(notes, string.format("%d nobles of the other houses out of favour", given)) end
    if not r.seen and next(r.snub) then
      -- the turn after: the levels the game gives them (odd: out of favour)
      local levels = {}
      for _, n in ipairs(nobles) do
        if r.snub[n.k] then table.insert(levels, string.format("%s %d", sotr_el_name(n.c), sotr_house_trait_level(n.c))) end
      end
      table.sort(levels)
      if given == 0 then r.seen = true; table.insert(notes, "out of favour, the trait's levels: " .. table.concat(levels, ", ")) end
    end
    if SOTR_HOUSE_TRAIT_OK ~= true then table.insert(notes, "the out of favour trait is not in the database: no loyalty penalty") end
  end
  for k, _ in pairs(r.snub) do if not alive[k] then r.snub[k] = nil end end
  if H.key == "nuove" then
    local added, cleared = sotr_house_seas(fname, r, true)
    if #added > 0 then table.insert(notes, "unfriendly now: " .. table.concat(added, ", ")) end
    if #cleared > 0 then table.insert(notes, "no longer pushed: " .. table.concat(cleared, ", ")) end
  end
  return table.concat(notes, "; ")
end

function sotr_house_end(fname, why)
  local r = SOTR_HOUSE_REIGN[fname]
  if not r then return end
  for _, H in ipairs(SOTR_HOUSES) do pcall(function() cm:remove_effect_bundle(H.bundle, fname) end) end
  local n, levels = 0, {}
  local alive = {}
  for _, nb in ipairs(sotr_house_nobles(fname)) do alive[nb.k] = nb end
  for k, _ in pairs(r.snub or {}) do
    local lv = alive[k] and sotr_house_trait_level(alive[k].c) or -1
    if alive[k] and sotr_house_trait(k, false) then
      n = n + 1
      table.insert(levels, string.format("%s %d", sotr_el_name(alive[k].c), lv))
    end
  end
  table.sort(levels)
  local _, cleared = sotr_house_seas(fname, r, false)
  SOTR_HOUSE_REIGN[fname] = nil
  local H = SOTR_HOUSES[r.h]
  sotr_house_log(fname, string.format("%s: the terms of %s end (%d nobles back in favour, %d realms no longer pushed)%s", tostring(why),
    H and H.of or "the house", n, #cleared, #levels > 0 and ("; the trait's levels before: " .. table.concat(levels, ", ")) or ""))
end

function sotr_house_start(fname, lead, q, h, elected)
  local H = SOTR_HOUSES[h]
  if not H then return end
  local r = {h = h, q = q, snub = {}, sea = {}}
  SOTR_HOUSE_REIGN[fname] = r
  for _, other in ipairs(SOTR_HOUSES) do
    if other.bundle ~= H.bundle then pcall(function() cm:remove_effect_bundle(other.bundle, fname) end) end
  end
  local okb = pcall(function() cm:apply_effect_bundle(H.bundle, fname, 0) end)
  local notes = {okb and ("bundle " .. H.bundle) or ("bundle " .. H.bundle .. " refused")}
  if elected and H.gift then
    local gift = sotr_house_gift(fname, H)   -- 1.0.12: by the realm's regions
    local okg = pcall(function() cm:treasury_mod(fname, gift) end)
    table.insert(notes, okg and string.format("%s florins to the treasury (%d regions)", sotr_house_florins(gift), sotr_house_regions(fname)) or "the florins refused")
  end
  if elected and H.graft then table.insert(notes, sotr_house_graft(fname, H.graft)) end   -- 1.0.12
  local more = sotr_house_upkeep(fname, r)
  if more ~= "" then table.insert(notes, more) end
  sotr_house_log(fname, string.format("%s %s of %s %s: %s (%s)", sotr_el_realm(fname).title, sotr_el_name(lead), H.of,
    elected and "elected" or "reigns", H.terms or sotr_house_reign_terms(fname, h), table.concat(notes, "; ")))
end

-- The reign's house as it should be now: none while the seat is vacant, else
-- the ruling Doge's (elected: when the vote has just seated him).
function sotr_house_sync(fname, elected)
  if not sotr_house_on(fname) then return end
  local st = SOTR_EL[fname] or {}
  local lead = (not st.vac) and sotr_el_lead(fname) or nil
  local r = SOTR_HOUSE_REIGN[fname]
  if not lead then
    if r then sotr_house_end(fname, st.vac and "the seat is vacant" or "the realm has no ruler") end
    return
  end
  local q = sotr_el_num(function() return lead:command_queue_index() end)
  local h = sotr_house_of(q)
  if r and r.q == q and r.h == h then return end
  if r then sotr_house_end(fname, "a new " .. sotr_el_realm(fname).title) end
  sotr_house_start(fname, lead, q, h, elected)
end

-- At the start of the realm's turn, after any vote: the terms, and the houses
-- of nobles no longer living forgotten.
function sotr_house_turn(fname, human)
  if not sotr_house_on(fname) then return end
  sotr_house_sync(fname, false)
  local r = SOTR_HOUSE_REIGN[fname]
  if r then
    local note = sotr_house_upkeep(fname, r)
    if note ~= "" then sotr_house_log(fname, note) end
  end
  local alive = {}
  for f, _ in pairs(SOTR_HOUSE_REALMS) do
    for _, n in ipairs(sotr_house_nobles(f)) do alive[n.k] = true; sotr_house_of(n.q) end
  end
  for k, _ in pairs(SOTR_HOUSE) do if not alive[k] then SOTR_HOUSE[k] = nil end end
  for k, _ in pairs(SOTR_HOUSE_FAVOUR) do if not alive[k] then SOTR_HOUSE_FAVOUR[k] = nil end end
end

-- saved: SOTR_HOUSE "number:house,..."; SOTR_HOUSE_REIGN "faction~h=house~q=number~n=number,...~s=faction,...;..."
cm:register_saving_game_callback(function(context)
  local hs = {}
  for k, h in pairs(SOTR_HOUSE) do table.insert(hs, k .. ":" .. tostring(h)) end
  table.sort(hs)
  cm:save_value("SOTR_HOUSE", table.concat(hs, ","), context)
  local fv = {}
  for k, n in pairs(SOTR_HOUSE_FAVOUR) do table.insert(fv, k .. ":" .. tostring(n)) end
  table.sort(fv)
  cm:save_value("SOTR_HOUSE_FAVOUR", table.concat(fv, ","), context)
  local out = {}
  for fname, r in pairs(SOTR_HOUSE_REIGN) do
    local sn, se = {}, {}
    for k, _ in pairs(r.snub or {}) do table.insert(sn, k) end
    for f, _ in pairs(r.sea or {}) do table.insert(se, f) end
    table.sort(sn)
    table.sort(se)
    table.insert(out, string.format("%s~h=%d~q=%d~n=%s~s=%s", fname, r.h or 0, r.q or 0, table.concat(sn, ","), table.concat(se, ",")))
  end
  table.sort(out)
  cm:save_value("SOTR_HOUSE_REIGN", table.concat(out, ";"), context)
  local gr = {}   -- 1.0.12
  for f, n in pairs(SOTR_HOUSE_GRAFT) do table.insert(gr, f .. ":" .. tostring(n)) end
  table.sort(gr)
  cm:save_value("SOTR_HOUSE_GRAFT", table.concat(gr, ","), context)
end)
cm:register_loading_game_callback(function(context)
  SOTR_HOUSE, SOTR_HOUSE_REIGN, SOTR_HOUSE_FAVOUR = {}, {}, {}
  SOTR_HOUSE_GRAFT = {}   -- 1.0.12: the bundle itself stays as saved
  for f, n in string.gmatch(cm:load_value("SOTR_HOUSE_GRAFT", "", context) or "", "([%w_]+):(%d+)") do
    if tonumber(n) > 0 then SOTR_HOUSE_GRAFT[f] = tonumber(n) end
  end
  for k, h in string.gmatch(cm:load_value("SOTR_HOUSE", "", context) or "", "(%d+):(%d)") do SOTR_HOUSE[k] = tonumber(h) end
  for k, n in string.gmatch(cm:load_value("SOTR_HOUSE_FAVOUR", "", context) or "", "(%d+):(%d+)") do SOTR_HOUSE_FAVOUR[k] = tonumber(n) end
  for entry in string.gmatch(cm:load_value("SOTR_HOUSE_REIGN", "", context) or "", "[^;]+") do
    local fname = string.match(entry, "^([^~]+)")
    if fname then
      local r = {snub = {}, sea = {}}
      for k, v in string.gmatch(entry, "~(%a)=([^~]*)") do
        if k == "h" then r.h = tonumber(v)
        elseif k == "q" then r.q = tonumber(v)
        elseif k == "n" then for q in string.gmatch(v, "%d+") do r.snub[q] = true end
        elseif k == "s" then for f in string.gmatch(v, "[^,]+") do r.sea[f] = true end
        end
      end
      if r.h and SOTR_HOUSES[r.h] then SOTR_HOUSE_REIGN[fname] = r end
    end
  end
end)

-- ---------------------------------------------------------------------------
-- 1.0.13: free companies (v1.0 Governance, money sinks). A company is a whole
-- army of MK1212's mercenary units, on offer in its own lands and years (the
-- launcher's data: SOTR_CO_DEFS). A realm that holds a region in its lands may
-- hire it: the fee is two turns of its upkeep; it musters at the realm's
-- settlement in its lands nearest the capital, for a contract of 10 turns,
-- renewable in its last 3; the game charges its upkeep. It does not desert an
-- empty treasury (MK1212's pretenders' effect, in its force bundle): it
-- leaves. A realm whose treasury is below zero at the start of its turn has
-- not paid: an AI realm's companies leave at once, a player's at the end of
-- that turn unless he promises one a city to sack within two turns (the loot
-- all its own). A company that leaves is offered, where it stands and for the
-- same fee, to its old employer's enemies until that employer's next turn;
-- unsold it disbands, on offer again from the turn after. It never turns
-- rebel. AI realms at war hire too. No limit but the lands and the money.
-- ---------------------------------------------------------------------------
SOTR_CO_TERM = 10          -- a contract's turns
SOTR_CO_RENEW = 3          -- renewable in its last turns
SOTR_CO_FEE_TURNS = 2      -- the fee, in turns of its upkeep
SOTR_CO_REST = 4           -- turns away after a contract ends
SOTR_CO_REFORM = 10        -- turns before a destroyed company forms again
SOTR_CO_PROMISE = 2        -- turns to sack a city, once promised
SOTR_CO_AI_CHANCE = 10     -- an AI realm at war: its chance (%) a turn to hire a company on offer in its lands
SOTR_CO_FIRST_LOOK = 2     -- turns a company is on offer before an AI realm may hire it
SOTR_CO_AI_SPARE = 3       -- ... with this many fees in its treasury
SOTR_CO_AI_BUY = 1.5       -- an AI enemy buys a company leaving its employer with this many fees in its treasury
SOTR_CO_DEFS = SOTR_CO_DEFS or {}               -- the launcher's data: the companies
SOTR_CO_UPKEEP = SOTR_CO_UPKEEP or {}           -- the launcher's data: MK1212's mercenary units' upkeep
SOTR_CO_UNIT_NAMES = SOTR_CO_UNIT_NAMES or {}   -- the launcher's data: their names
SOTR_CO_FNAMES = SOTR_CO_FNAMES or {}           -- the launcher's data: the realms' names
SOTR_CO_RNAMES = SOTR_CO_RNAMES or {}           -- the launcher's data: the regions' names
SOTR_CO_DATA = SOTR_CO_DATA or false            -- set by the launcher's data
SOTR_CO = SOTR_CO or {}           -- company key -> its state (saved)
SOTR_CO_SNAP = SOTR_CO_SNAP or {} -- faction -> its treasury before a settlement's fate is chosen
SOTR_CO_TOLD = SOTR_CO_TOLD or {} -- messages given
SOTR_DEC_VIEW = SOTR_DEC_VIEW or "decrees"   -- the decrees window shows the decrees or the companies
SOTR_CO_SEL = SOTR_CO_SEL or nil   -- 1.0.14: the player's selected army: {q = its general, f = realm}
SOTR_CO_BUTTON = "SotR_Companies_Button"   -- 1.0.14: in the army panel, beside Mercenaries (the launcher's layout)
SOTR_CO_LOGGED = SOTR_CO_LOGGED or {}

function sotr_co_log(text) pcall(sotr_goods_log, "companies: " .. tostring(text)) end

function sotr_co_now()
  local ok, t = pcall(function() return cm:model():turn_number() end)
  return (ok and tonumber(t)) or 1
end

-- a turn's year, as sotr_turn_date reckons it
function sotr_turn_year(turn)
  turn = math.max(1, math.floor(tonumber(turn) or 1))
  local tpy = 2
  local ok, v = pcall(function() return Pope_Turns_Per_Year() end)
  if ok and tonumber(v) and tonumber(v) >= 1 and tonumber(v) <= 24 then tpy = math.floor(tonumber(v)) end
  return 1212 + math.floor((turn - 1) / tpy)
end

function sotr_co_def(key)
  for _, d in ipairs(SOTR_CO_DEFS) do if d.key == key then return d end end
  return nil
end

function sotr_co_fname(f) return SOTR_CO_FNAMES[tostring(f)] or tostring(f) end
function sotr_co_rname(r) return SOTR_CO_RNAMES[tostring(r)] or tostring(r) end

function sotr_co_unit_name(k)
  if SOTR_CO_UNIT_NAMES[k] then return SOTR_CO_UNIT_NAMES[k] end
  local base = string.match(tostring(k), "^mk_merc_%a+_t%d_(.+)$") or tostring(k)
  local words = {}
  for w in string.gmatch(base, "[^_]+") do table.insert(words, string.upper(string.sub(w, 1, 1)) .. string.sub(w, 2)) end
  return table.concat(words, " ")
end

-- a region of the company's lands (Attila's provinces, by the regions' keys)?
function sotr_co_in_lands(d, rkey)
  rkey = tostring(rkey or "")
  for _, land in ipairs(d.lands or {}) do
    local p = "att_reg_" .. land .. "_"
    if string.sub(rkey, 1, string.len(p)) == p then return true end
  end
  return false
end

-- its units in a year: each of its time's tier, else the nearest tier there is
function sotr_co_units(d, year)
  local tier = ((year or 1212) < 1300 and 1) or ((year or 1212) < 1400 and 2) or 3
  local order = ({{1, 2, 3}, {2, 1, 3}, {3, 2, 1}})[tier]
  local out = {}
  for _, u in ipairs(d.units or {}) do
    local key = nil
    for _, t in ipairs(order) do
      local k = "mk_merc_" .. u[1] .. "_t" .. t .. "_" .. u[2]
      if SOTR_CO_UPKEEP[k] then key = k; break end
    end
    if key then for _ = 1, u[3] do table.insert(out, key) end end
  end
  return out
end

function sotr_co_upkeep(units)
  local n = 0
  for _, k in ipairs(units or {}) do n = n + (SOTR_CO_UPKEEP[k] or 0) end
  return n
end

function sotr_co_fee(units) return SOTR_CO_FEE_TURNS * sotr_co_upkeep(units) end

-- "3 Goedendag, 2 Crossbowmen": the units counted by kind, as they come
function sotr_co_summary(units)
  local count, order = {}, {}
  for _, k in ipairs(units or {}) do
    if not count[k] then count[k] = 0; table.insert(order, k) end
    count[k] = count[k] + 1
  end
  local parts = {}
  for _, k in ipairs(order) do table.insert(parts, count[k] .. " " .. sotr_co_unit_name(k)) end
  return string.format("%d units: %s", #(units or {}), table.concat(parts, ", "))
end

function sotr_co_active(d, turn)
  local y = sotr_turn_year(turn)
  return y >= (d.from or 0) and y <= (d.to or 9999)
end

-- on offer now: in its years, and neither hired, adrift nor away
function sotr_co_on_offer(d, turn)
  if not sotr_co_active(d, turn) then return false end
  local c = SOTR_CO[d.key]
  if not c or c.st == "offer" then return true end
  if c.st == "away" then return turn >= (c.back or 0) end
  return false
end

function sotr_co_at(r)
  local okk, key = pcall(function() return r:name() end)
  local x, y = nil, nil
  pcall(function() local st = r:settlement(); x, y = st:logical_position_x(), st:logical_position_y() end)
  if okk and x then return {key = key, x = x, y = y} end
  return nil
end

-- the realm's settlement in the company's lands nearest its capital, and how
-- many of its regions are in them
function sotr_co_muster(f, d)
  local best, bd, n = nil, nil, 0
  local home = nil
  pcall(function() home = sotr_co_at(f:home_region()) end)
  local ok, rl = pcall(function() return f:region_list() end)
  if not ok or not rl then return nil, 0 end
  for i = 0, rl:num_items() - 1 do
    local r = rl:item_at(i)
    local okk, key = pcall(function() return r:name() end)
    if okk and sotr_co_in_lands(d, key) then
      n = n + 1
      local at = sotr_co_at(r)
      if at then
        local dist = home and ((at.x - home.x) * (at.x - home.x) + (at.y - home.y) * (at.y - home.y)) or 0
        if not bd or dist < bd then best, bd = at, dist end
      end
    end
  end
  return best, n
end

function sotr_co_home(f)
  local at = nil
  pcall(function() at = sotr_co_at(f:home_region()) end)
  if at then return at end
  pcall(function() at = sotr_co_at(f:region_list():item_at(0)) end)
  return at
end

function sotr_co_treasury(fname)
  local tr = 0
  pcall(function() tr = tonumber(sotr_dec_faction(fname):treasury()) or 0 end)
  return tr
end

function sotr_co_at_war(f)
  local ok, w = pcall(function() return f:at_war() end)
  return ok and w == true
end

function sotr_co_message(fname, kind)
  pcall(function()
    cm:show_message_event(fname, "message_event_text_text_sotr_co_title", "message_event_text_text_sotr_co_" .. kind,
      "message_event_text_text_sotr_co_" .. kind .. "_secondary", true, 936)
  end)
end

function sotr_co_kill(q)
  return (pcall(function() cm:kill_character("character_cqi:" .. tostring(q), true, false) end))
end

-- the company's army in its employer's forces, by the force's number or its general's
function sotr_co_find(c)
  local f = sotr_dec_faction(c.emp)
  if not f then return nil end
  local ok, mfl = pcall(function() return f:military_force_list() end)
  if not ok or not mfl then return nil end
  for i = 0, mfl:num_items() - 1 do
    local mf = mfl:item_at(i)
    local okq, fq = pcall(function() return mf:command_queue_index() end)
    local gen = nil
    pcall(function() if mf:has_general() then gen = mf:general_character() end end)
    local gq = nil
    if gen then pcall(function() gq = gen:command_queue_index() end) end
    if (c.fq and okq and fq == c.fq) or (c.gq and gq and gq == c.gq) then
      if okq then c.fq = fq end
      if gq then c.gq = gq end
      return mf, gen
    end
  end
  return nil
end

-- 1.0.14: an army where it stands: {key = region, x, y, q = its general}, or nil at sea
function sotr_co_army_at(gen)
  local at = {}
  local ok = pcall(function()
    at.q = gen:command_queue_index()
    at.x, at.y = gen:logical_position_x(), gen:logical_position_y()
    if gen:has_region() then at.key = gen:region():name() end
  end)
  if not ok or not at.key or not at.x then return nil end
  return at
end

-- the realm's general by his number, now
function sotr_co_char(fname, q)
  local f = sotr_dec_faction(fname)
  if not f or not q then return nil end
  local found = nil
  pcall(function()
    local cl = f:character_list()
    for i = 0, cl:num_items() - 1 do
      local c = cl:item_at(i)
      if c:command_queue_index() == q then found = c; break end
    end
  end)
  return found
end

-- the player's selected army where it stands now
function sotr_co_sel_at(me)
  local sel = SOTR_CO_SEL
  if not sel or sel.f ~= me then return nil end
  local gen = sotr_co_char(me, sel.q)
  return gen and sotr_co_army_at(gen) or nil
end

-- the companies on offer where an army stands
function sotr_co_here(at, turn)
  local out = {}
  if not at or not at.key then return out end
  for _, d in ipairs(SOTR_CO_DEFS) do
    if sotr_co_on_offer(d, turn) and sotr_co_in_lands(d, at.key) then table.insert(out, d) end
  end
  return out
end

-- a realm hires a company on offer where one of its armies stands (army: its
-- place), or buys one that has left an enemy
function sotr_co_hire(fname, key, how, army)
  local d = sotr_co_def(key)
  local f = sotr_dec_faction(fname)
  if not d or not f then return false, "no such company or realm" end
  local turn = sotr_co_now()
  local c = SOTR_CO[key] or {}
  local units, at, fee
  if c.st == "adrift" then
    if not (c.offer and c.offer[fname]) then return false, "it is not offered to this realm" end
    units, fee = c.units or {}, c.fee or 0
    if c.reg and c.x and c.y then at = {key = c.reg, x = c.x, y = c.y} else at = sotr_co_muster(f, d) or sotr_co_home(f) end
  else
    if not sotr_co_on_offer(d, turn) then return false, "it is not on offer" end
    if not army or not army.key or not sotr_co_in_lands(d, army.key) then return false, "no army of the realm stands in its lands" end
    at = {key = army.key, x = army.x, y = army.y}   -- 1.0.14: it musters beside the army
    units = sotr_co_units(d, sotr_turn_year(turn))
    fee = sotr_co_fee(units)
  end
  if not at then return false, "nowhere to muster" end
  if #units == 0 then return false, "it has no units" end
  if sotr_co_treasury(fname) < fee then return false, "the treasury cannot pay the fee" end
  local before = SOTR_CO[key]
  local s = {st = "hired", emp = fname, since = turn, till = turn + SOTR_CO_TERM, fee = fee, units = units, at = at.key}
  SOTR_CO[key] = s
  local okc, cerr = pcall(function()
    cm:create_force(fname, table.concat(units, ","), at.key, at.x, at.y, "sotr_co_" .. key .. "_" .. turn, true, function(cqi)
      local now = SOTR_CO[key]
      if now and now.st == "hired" and now.emp == fname and not now.gq then
        now.gq = cqi
        local okb = pcall(function() cm:apply_effect_bundle_to_characters_force("sotr_co_" .. key, cqi, -1, true) end)
        sotr_co_log(string.format("%s: %s mustered at %s (its general %s; %s)", fname, d.name, sotr_co_rname(now.at), tostring(cqi),
          okb and "its bundle on" or "its bundle refused"))
      end
    end)
  end)
  if not okc then
    SOTR_CO[key] = before
    return false, "the army was refused: " .. tostring(cerr)
  end
  sotr_treasury_add(fname, -fee)   -- the game ignores a negative treasury_mod
  sotr_co_log(string.format("%s %s %s for %s florins: %d units at %s, a contract to turn %d", fname, how or "hired", d.name,
    sotr_house_florins(fee), #units, sotr_co_rname(at.key), s.till))
  return true
end

-- the company leaves its employer, unpaid: offered to his enemies where it stands
function sotr_co_leave(key, why)
  local c = SOTR_CO[key]
  if not c or c.st ~= "hired" then return false end
  local d = sotr_co_def(key) or {name = key}
  local turn = sotr_co_now()
  local emp = c.emp
  local mf, gen = sotr_co_find(c)
  local units, x, y, reg = c.units or {}, nil, nil, nil
  if mf then
    local cur = {}
    pcall(function()
      local ul = mf:unit_list()
      for i = 0, ul:num_items() - 1 do
        local k = ul:item_at(i):unit_key()
        if SOTR_CO_UPKEEP[k] then table.insert(cur, k) end   -- its own units, not those its employer added
      end
    end)
    if #cur > 0 then units = cur end
    if gen then
      pcall(function() x, y = gen:logical_position_x(), gen:logical_position_y() end)
      pcall(function() if gen:has_region() then reg = gen:region():name() end end)
    end
  end
  if c.gq then sotr_co_kill(c.gq) end
  local offer, names = {}, {}
  local ef = sotr_dec_faction(emp)
  pcall(function()
    local fl = cm:model():world():faction_list()
    for i = 0, fl:num_items() - 1 do
      local o = fl:item_at(i)
      local on = o:name()
      if on ~= emp and on ~= "rebels" and not string.match(on, "separatist") and not string.match(on, "rebel") then
        local okw, war = pcall(function() return o:at_war_with(ef) end)
        local oka, alive = pcall(function() return o:region_list():num_items() > 0 end)
        if okw and war and oka and alive then offer[on] = true; table.insert(names, on) end
      end
    end
  end)
  table.sort(names)
  if #names == 0 then
    SOTR_CO[key] = {st = "away", back = turn + 1}
  else
    SOTR_CO[key] = {st = "adrift", from = emp, t = turn, units = units, fee = c.fee, x = x, y = y, reg = reg, offer = offer}
  end
  sotr_co_log(string.format("%s: %s leaves, %s (%d units%s); %s", tostring(emp), d.name, tostring(why), #units,
    reg and (" in " .. sotr_co_rname(reg)) or "", #names > 0 and ("offered to " .. table.concat(names, ", ")) or "no enemy to buy it: it disbands"))
  local okh, human = pcall(function() return ef:is_human() end)
  if okh and human then sotr_co_message(emp, "left") end
  return true
end

-- the contract ended, or the company was lost: it goes away for a while
function sotr_co_end(key, why, rest)
  local c = SOTR_CO[key]
  if not c then return end
  if c.st == "hired" then
    sotr_co_find(c)
    if c.gq then sotr_co_kill(c.gq) end
  end
  SOTR_CO[key] = {st = "away", back = sotr_co_now() + (rest or SOTR_CO_REST)}
  sotr_co_log(string.format("%s: %s %s; on offer again from turn %d", tostring(c.emp), (sotr_co_def(key) or {name = key}).name,
    tostring(why), SOTR_CO[key].back))
end

function sotr_co_renew(fname, key)
  local c, d = SOTR_CO[key], sotr_co_def(key)
  local turn = sotr_co_now()
  if not c or not d or c.st ~= "hired" or c.emp ~= fname then return false end
  if turn < (c.till or 0) - SOTR_CO_RENEW or c.unpaid or c.promise then return false end
  if sotr_co_treasury(fname) < (c.fee or 0) then return false end
  sotr_treasury_add(fname, -(c.fee or 0))
  c.till = math.max(c.till or turn, turn) + SOTR_CO_TERM
  sotr_co_log(string.format("%s renews %s for %s florins, to turn %d", fname, d.name, sotr_house_florins(c.fee or 0), c.till))
  return true
end

-- at the start of each realm's turn
function sotr_co_turn(faction, fname, human)
  if not SOTR_CO_DATA or fname == "rebels" then return end
  local turn = sotr_co_now()
  local tr = 0
  pcall(function() tr = tonumber(faction:treasury()) or 0 end)
  -- companies that left an employer, unsold for a round: they disband
  for key, c in pairs(SOTR_CO) do
    if c.st == "adrift" and (turn > (c.t or 0) + 1 or (turn == (c.t or 0) + 1 and fname == c.from)) then
      SOTR_CO[key] = {st = "away", back = turn + 1}
      sotr_co_log(string.format("%s: unsold, it disbands; on offer again from turn %d", (sotr_co_def(key) or {name = key}).name, turn + 1))
    end
  end
  -- its own companies
  for _, d in ipairs(SOTR_CO_DEFS) do
    local c = SOTR_CO[d.key]
    if c and c.st == "hired" and c.emp == fname then
      local mf = sotr_co_find(c)
      if not c.gq and not c.fq then
        if (c.since or 0) < turn then
          sotr_treasury_add(fname, c.fee or 0)
          SOTR_CO[d.key] = {st = "offer"}
          sotr_co_log(string.format("%s: %s never mustered: its fee, %s florins, given back", fname, d.name, sotr_house_florins(c.fee or 0)))
        end
      elseif not mf then
        sotr_co_end(d.key, "was destroyed or disbanded", SOTR_CO_REFORM)
        if human then sotr_co_message(fname, "lost") end
      elseif tr < 0 then
        if not human then
          sotr_co_leave(d.key, "unpaid")
        elseif c.promise then
          if turn >= c.promise then sotr_co_leave(d.key, "the promised sack did not come") end
        elseif not c.unpaid then
          c.unpaid = turn
          sotr_co_log(string.format("%s: %s is unpaid (treasury %s): it leaves at the end of the turn unless promised a sack",
            fname, d.name, sotr_house_florins(tr)))
          sotr_co_message(fname, "unpaid")
        end
      else
        c.unpaid = nil
        if c.promise and turn >= c.promise then c.promise = nil end   -- paid again
        if turn >= (c.till or 0) then
          if not human and sotr_co_at_war(faction) and tr >= 2 * (c.fee or 0) and sotr_est_random(2) == 1 then   -- half the time
            sotr_treasury_add(fname, -(c.fee or 0))
            c.till = turn + SOTR_CO_TERM
            sotr_co_log(string.format("%s renews %s for %s florins, to turn %d", fname, d.name, sotr_house_florins(c.fee or 0), c.till))
          else
            sotr_co_end(d.key, "its contract ended")
            if human then sotr_co_message(fname, "ended") end
          end
        end
      end
    end
  end
  -- companies leaving an enemy, offered to this realm
  for _, d in ipairs(SOTR_CO_DEFS) do
    local c = SOTR_CO[d.key]
    if c and c.st == "adrift" and c.offer and c.offer[fname] then
      if human then
        local told = d.key .. "~" .. fname .. "~" .. tostring(c.t)
        if not SOTR_CO_TOLD[told] then SOTR_CO_TOLD[told] = true; sotr_co_message(fname, "offered") end
      elseif tr >= SOTR_CO_AI_BUY * (c.fee or 0) then
        sotr_co_hire(fname, d.key, "buys")
      end
    end
  end
  -- an AI realm at war: now and then a company on offer where one of its
  -- armies stands (1.0.14), once it has been on offer for SOTR_CO_FIRST_LOOK
  -- turns (the players' first look)
  if not human and sotr_co_at_war(faction) and sotr_est_random(100) <= SOTR_CO_AI_CHANCE then
    local year = sotr_turn_year(turn)
    local armies = {}
    pcall(function()
      local mfl = faction:military_force_list()
      for i = 0, mfl:num_items() - 1 do
        local mf = mfl:item_at(i)
        local okg, gen = pcall(function() if mf:has_general() and mf:is_army() then return mf:general_character() end end)
        local at = okg and gen and sotr_co_army_at(gen)
        if at then table.insert(armies, at) end
      end
    end)
    local done = false
    for _, at in ipairs(armies) do
      for _, d in ipairs(sotr_co_here(at, turn)) do
        local cs = SOTR_CO[d.key]
        if turn >= ((cs and cs.back) or 1) + SOTR_CO_FIRST_LOOK then
          local fee = sotr_co_fee(sotr_co_units(d, year))
          if fee > 0 and tr >= SOTR_CO_AI_SPARE * fee and sotr_co_hire(fname, d.key, "hires", at) then done = true; break end
        end
      end
      if done then break end
    end
  end
end

-- the end of a player's turn: unpaid companies not promised a sack leave
function sotr_co_turn_end(fname)
  for _, d in ipairs(SOTR_CO_DEFS) do
    local c = SOTR_CO[d.key]
    if c and c.st == "hired" and c.emp == fname and c.unpaid and not c.promise then sotr_co_leave(d.key, "unpaid at the end of the turn") end
  end
end

function sotr_co_snap(fname)
  SOTR_CO_SNAP[fname] = sotr_co_treasury(fname)
end

-- a company promised a sack has its sack: the loot taken back from the treasury
function sotr_co_sacked(context, what)
  local ch = context:character()
  local okq, q = pcall(function() return ch:command_queue_index() end)
  local okf, fname = pcall(function() return ch:faction():name() end)
  if not okq or not okf then return end
  local okm, fq = pcall(function() return ch:military_force():command_queue_index() end)
  for _, d in ipairs(SOTR_CO_DEFS) do
    local c = SOTR_CO[d.key]
    if c and c.st == "hired" and c.emp == fname and c.promise and (c.gq == q or (okm and c.fq and c.fq == fq)) then
      local snap = SOTR_CO_SNAP[fname]
      local loot = snap and math.floor(sotr_co_treasury(fname) - snap) or nil
      if loot and loot > 0 then sotr_treasury_add(fname, -loot) end
      c.promise, c.unpaid = nil, nil
      sotr_co_log(string.format("%s: %s %s a settlement as promised; the loot (%s) its own; it stays", fname, d.name, tostring(what),
        (loot and loot > 0) and (sotr_house_florins(loot) .. " florins") or "not counted"))
      sotr_co_message(fname, "sacked")
    end
  end
  SOTR_CO_SNAP[fname] = nil
end

-- the window's buttons
function sotr_co_click(me, kind, key)
  local c, d = SOTR_CO[key], sotr_co_def(key)
  if not d then return false end
  if kind == "Q" or kind == "B" then
    local ok, why = sotr_co_hire(me, key, kind == "B" and "buys" or "hires", sotr_co_sel_at(me))   -- 1.0.14: beside the selected army
    if not ok then sotr_co_log(string.format("%s could not hire %s: %s", me, d.name, tostring(why))) end
    return ok
  elseif kind == "K" then
    return sotr_co_renew(me, key)
  elseif kind == "S" and c and c.st == "hired" and c.emp == me and c.unpaid and not c.promise then
    c.promise = sotr_co_now() + SOTR_CO_PROMISE
    c.unpaid = nil
    sotr_co_log(string.format("%s promises %s a city to sack by turn %d", me, d.name, c.promise))
    return true
  end
  return false
end

-- the window's two lines under the title
function sotr_co_lines(p, id, me, X, Y, W)
  local n, up = 0, 0
  for _, d in ipairs(SOTR_CO_DEFS) do
    local c = SOTR_CO[d.key]
    if c and c.st == "hired" and c.emp == me then n = n + 1; up = up + sotr_co_upkeep(c.units) end
  end
  local tip = string.format("Free Companies||A company serves whole, under a contract of %d turns, renewable in its last %d. Hiring it costs %d turns of its upkeep; the game then charges its upkeep with your other armies'. An army standing in a company's lands, your own or an enemy's, can hire it, and it musters beside the army. A realm whose treasury is below zero at the start of its turn has not paid: its companies leave it, and its enemies may buy them where they stand. A company does not desert an empty treasury.",
    SOTR_CO_TERM, SOTR_CO_RENEW, SOTR_CO_FEE_TURNS)
  sotr_ui_text(p, id("s1"), "light", string.format("Contracts of %d turns, renewable in the last %d. The fee: %d turns of a company's upkeep.",
    SOTR_CO_TERM, SOTR_CO_RENEW, SOTR_CO_FEE_TURNS), X + 44, Y + 68, W - 88, nil, tip)
  sotr_ui_text(p, id("s2"), "light", string.format("Treasury: %s florins.   Your companies: %d, upkeep about %s florins a turn.",
    sotr_house_florins(sotr_co_treasury(me)), n, sotr_house_florins(up)), X + 44, Y + 92, W - 88, nil, tip)
end

-- the window's rows
function sotr_co_items(me, header, row)
  local turn = sotr_co_now()
  local f = sotr_dec_faction(me)
  local tr = sotr_co_treasury(me)
  local year = sotr_turn_year(turn)
  local nl = string.char(10)
  if not SOTR_CO_DATA or #SOTR_CO_DEFS == 0 then
    header("No companies: build again with the launcher", "Free Companies||The companies are made by the launcher from MK1212's tables; their data is missing.")
    return
  end
  local army = sotr_co_sel_at(me)   -- 1.0.14: hired by the selected army, where it stands
  local mine, offered, here, away = {}, {}, {}, {}
  for _, d in ipairs(SOTR_CO_DEFS) do
    local c = SOTR_CO[d.key] or {}
    if c.st == "hired" and c.emp == me then table.insert(mine, d)
    elseif c.st == "adrift" and c.offer and c.offer[me] then table.insert(offered, d)
    elseif army and sotr_co_on_offer(d, turn) and sotr_co_in_lands(d, army.key) then table.insert(here, d)
    elseif sotr_co_active(d, turn) then table.insert(away, d) end
  end
  local function tip_of(d, units)
    return d.name .. "||" .. (d.about or "") .. nl .. nl .. sotr_co_summary(units) .. "." .. nl .. "Its lands: " .. (d.lands_text or "") .. "."
  end
  if #mine > 0 then
    header("Your companies", string.format("Your companies||Each serves to the end of its contract, and can be renewed in its last %d turns for its fee again. A realm that cannot pay loses it.", SOTR_CO_RENEW))
    for _, d in ipairs(mine) do
      local c = SOTR_CO[d.key]
      local units = c.units or {}
      local cost = string.format("Upkeep about %s florins a turn; renewal %s florins", sotr_house_florins(sotr_co_upkeep(units)), sotr_house_florins(c.fee or 0))
      local status, note
      if c.promise then
        status = "Promised a sack"
        note = string.format("Its army must sack a settlement by %s; the loot is all its own", sotr_turn_date(c.promise))
      elseif c.unpaid then
        status = "Unpaid"
        note = "It leaves at the end of this turn, unless promised a city to sack"
      else
        local left = (c.till or turn) - turn
        status = string.format("%d %s left", left, left == 1 and "turn" or "turns")
      end
      if c.unpaid and not c.promise then
        row("S_" .. d.key, d.short or d.name, sotr_co_summary(units), cost, status, "Promise", true, tip_of(d, units),
          string.format("Promise a sack||The company stays if its army sacks or loots a settlement within %d turns, and keeps all the loot. If it has not by the start of your turn after next, while you still cannot pay, it leaves.", SOTR_CO_PROMISE), note)
      else
        local early = turn < (c.till or 0) - SOTR_CO_RENEW
        local can = (not early) and (not c.promise) and tr >= (c.fee or 0)
        local btip = "Renew||" .. ((can and string.format("Another %d turns, for %s florins.", SOTR_CO_TERM, sotr_house_florins(c.fee or 0)))
          or (early and string.format("A contract can be renewed in its last %d turns.", SOTR_CO_RENEW))
          or (c.promise and "Not while it waits for its sack.") or "The treasury cannot pay the fee.")
        row("K_" .. d.key, d.short or d.name, sotr_co_summary(units), cost, status, "Renew", can, tip_of(d, units), btip, note)
      end
    end
  end
  if #offered > 0 then
    header("Leaving an enemy's pay: yours to buy this turn", "Leaving an enemy's pay||Unpaid, these companies have left one of your enemies. Each can be bought where it stands, for the fee its employer paid, until his next turn; unsold, it disbands.")
    for _, d in ipairs(offered) do
      local c = SOTR_CO[d.key]
      local units = c.units or {}
      row("B_" .. d.key, d.short or d.name, sotr_co_summary(units), string.format("Fee %s florins; upkeep about %s florins a turn",
        sotr_house_florins(c.fee or 0), sotr_house_florins(sotr_co_upkeep(units))), "Left " .. sotr_co_fname(c.from), "Buy",
        tr >= (c.fee or 0), tip_of(d, units), "Buy||" .. (tr >= (c.fee or 0) and string.format("It joins you where it stands, for %d turns, for %s florins.",
        SOTR_CO_TERM, sotr_house_florins(c.fee or 0)) or "The treasury cannot pay the fee."),
        c.reg and ("It stands in " .. sotr_co_rname(c.reg)) or nil)
    end
  end
  if #here > 0 then
    header("On offer where this army stands: " .. sotr_co_rname(army.key), "On offer||These companies are on offer in the lands where the selected army stands, your own or an enemy's. Hired, a company musters beside the army.")
    for _, d in ipairs(here) do
      local units = sotr_co_units(d, year)
      local fee = sotr_co_fee(units)
      row("Q_" .. d.key, d.short or d.name, sotr_co_summary(units), string.format("Fee %s florins; upkeep about %s florins a turn",
        sotr_house_florins(fee), sotr_house_florins(sotr_co_upkeep(units))), "On offer", "Hire", tr >= fee, tip_of(d, units),
        "Hire||" .. (tr >= fee and string.format("It musters beside this army, in %s, for %d turns, for %s florins.", sotr_co_rname(army.key),
        SOTR_CO_TERM, sotr_house_florins(fee)) or "The treasury cannot pay the fee."), "It musters beside this army")
    end
  elseif not army then
    header("Select an army to hire a company", "Free Companies||A company is hired by an army standing in its lands, your own or an enemy's: select the army, and the button beside its Mercenaries button.")
  end
  if #away > 0 then
    header("Elsewhere", "Elsewhere||The companies of these years this army cannot hire: in another's pay, away, or on offer in lands where it does not stand.")
    for _, d in ipairs(away) do
      local c = SOTR_CO[d.key] or {}
      local status = "On offer"
      if c.st == "hired" then status = "With " .. sotr_co_fname(c.emp)
      elseif c.st ~= "adrift" and sotr_co_on_offer(d, turn) then status = "On offer"
      elseif c.st == "adrift" then status = "Left " .. sotr_co_fname(c.from)
      elseif c.st == "away" and turn < (c.back or 0) then status = "Back " .. sotr_turn_date(c.back) end
      row("X_" .. d.key, d.short or d.name, "Its lands: " .. (d.lands_text or ""), d.about or "", status, "Hire", false, tip_of(d, sotr_co_units(d, year)),
        "Hire||Only an army standing in its lands can hire it, while it is on offer.")
    end
  end
  if #mine + #offered + #here + #away == 0 then
    header("No company is abroad in these years", "Free Companies||No company of the period is about in these years.")
  end
end

-- 1.0.14: the army panel's button applies to the selected army?
function sotr_co_button_wanted(me)
  local sel = SOTR_CO_SEL
  if not SOTR_CO_DATA or not sel or sel.f ~= me then return false, "no army of yours selected" end
  local turn = sotr_co_now()
  local at = sotr_co_sel_at(me)
  for _, d in ipairs(SOTR_CO_DEFS) do
    local c = SOTR_CO[d.key] or {}
    if c.st == "hired" and c.emp == me and c.gq and c.gq == sel.q then return true, "one of your companies" end
    if c.st == "adrift" and c.offer and c.offer[me] then return true, "a company offered to you" end
  end
  if #sotr_co_here(at, turn) > 0 then return true, "a company on offer where it stands" end
  return false, "no company here"
end

function sotr_co_button_update()
  local okr, root = pcall(function() return cm:ui_root() end)
  if not okr or not root then return end
  local found = root:Find(SOTR_CO_BUTTON)
  if not found then
    if not SOTR_CO_LOGGED.button then SOTR_CO_LOGGED.button = true; sotr_co_log("no Free Companies button in the army panel (the launcher's layout)") end
    return
  end
  local b = UIComponent(found)
  local show, why = sotr_co_button_wanted(cm:get_local_faction())
  pcall(function() b:SetVisible(show) end)
  if not show then return end
  pcall(function() b:SetState("active") end)
  -- beside Mercenaries, or after Crusaders while that shows
  local okm, mx, my, step, cv = pcall(function()
    local merc = UIComponent(root:Find("button_mercenaries"))
    local x1, y1 = merc:Position()
    local st = 61
    pcall(function()
      local rx = UIComponent(root:Find("button_recruitment")):Position()
      if x1 - rx > 20 and x1 - rx < 120 then st = x1 - rx end
    end)
    local vis = false
    pcall(function() vis = UIComponent(root:Find("button_crusaders")):Visible() end)
    return x1, y1, st, vis
  end)
  if okm and mx then
    sotr_move(b, mx + step * (cv and 2 or 1), my)
    local key = tostring(mx + step * (cv and 2 or 1)) .. "," .. tostring(my)
    if SOTR_CO_LOGGED.at ~= key then
      SOTR_CO_LOGGED.at = key
      sotr_co_log(string.format("the Free Companies button at %s (%s; Mercenaries at %d,%d%s)", key, tostring(why), mx, my, cv and ", Crusaders showing" or ""))
    end
  end
end

-- a character selected: the player's own army's general is noted, and the button follows
function sotr_co_selected(context)
  local c = context:character()
  local me = cm:get_local_faction()
  local okf, fname = pcall(function() return c:faction():name() end)
  local oka, army = pcall(function() return c:has_military_force() and c:military_force():is_army() end)
  if okf and fname == me and oka and army then
    SOTR_CO_SEL = {q = c:command_queue_index(), f = me}
  else
    SOTR_CO_SEL = nil
  end
  pcall(function() cm:add_time_trigger("sotr_co_button", 0.1) end)
  if SOTR_DEC_OPEN and SOTR_DEC_VIEW == "companies" then pcall(function() cm:add_time_trigger("sotr_dec_redraw", 0.1) end) end
end

-- the button's look: selected while its window is open (the game's button
-- group would otherwise leave it as the click left it)
function sotr_co_button_state(state)
  local found = cm:ui_root():Find(SOTR_CO_BUTTON)
  if found then UIComponent(found):SetState(state) end
end

-- the button clicked: the Free Companies window, for the selected army
function sotr_co_button_clicked()
  if SOTR_DEC_OPEN and SOTR_DEC_VIEW == "companies" then
    pcall(function() local p = sotr_dec_host():Find("SotR_Dec_Panel"); if p then UIComponent(p):SetVisible(false) end end)
    SOTR_DEC_OPEN = false
    pcall(sotr_co_button_state, "active")
    return
  end
  if SOTR_EL_PANEL then pcall(sotr_el_close) end
  SOTR_DEC_VIEW, SOTR_DEC_PAGE = "companies", 1
  local ok, err = pcall(sotr_dec_draw)
  if not ok then sotr_co_log("the window failed: " .. tostring(err)) end
  pcall(sotr_co_button_state, "selected")
end

function SotR_Companies_Add_Listeners()
  local events = {
    {"CharacterSelected", function(context)
      local ok, err = pcall(sotr_co_selected, context)
      if not ok then sotr_co_log("selection failed: " .. tostring(err)) end
    end},
    {"ComponentLClickUp", function(context)
      if context.string == SOTR_CO_BUTTON then pcall(sotr_co_button_clicked) end
    end},
    {"TimeTrigger", function(context)
      if context.string == "sotr_co_button" then
        local ok, err = pcall(sotr_co_button_update)
        if not ok then sotr_co_log("the button failed: " .. tostring(err)) end
      end
    end},
    {"FactionTurnEnd", function(context)
      local ok, human = pcall(function() return context:faction():is_human() end)
      if ok and human then
        local okt, err = pcall(sotr_co_turn_end, context:faction():name())
        if not okt then sotr_co_log("turn end failed: " .. tostring(err)) end
      end
    end},
    {"PanelOpenedCampaign", function(context)
      if context.string == "settlement_captured" then pcall(sotr_co_snap, cm:get_local_faction()) end
    end},
    {"CharacterCompletedBattle", function(context)
      pcall(function()
        local f = context:character():faction()
        if f:is_human() then sotr_co_snap(f:name()) end
      end)
    end},
    {"CharacterPerformsOccupationDecisionSack", function(context)
      local ok, err = pcall(sotr_co_sacked, context, "sacked")
      if not ok then sotr_co_log("the sack failed: " .. tostring(err)) end
    end},
    {"CharacterPerformsOccupationDecisionLoot", function(context)
      local ok, err = pcall(sotr_co_sacked, context, "took and looted")
      if not ok then sotr_co_log("the looting failed: " .. tostring(err)) end
    end},
  }
  for _, e in ipairs(events) do
    local ok, err = pcall(function() cm:add_listener("SotR_Companies_" .. e[1], e[1], true, e[2], true) end)
    if not ok then sotr_co_log("listener " .. e[1] .. " failed: " .. tostring(err)) end
  end
end

-- saved: key~s=state~e=employer~g=general~f=force~i=since~t=till~p=fee~u=unpaid~r=promise~b=back~o=from~w=left~x=~y=~a=region~m=muster~n=unit+unit~v=faction,faction;...
cm:register_saving_game_callback(function(context)
  local out = {}
  for key, c in pairs(SOTR_CO) do
    local parts = {key, "s=" .. tostring(c.st or "offer")}
    local function add(k, v) if v ~= nil then table.insert(parts, k .. "=" .. string.gsub(tostring(v), "[~;=]", "")) end end
    add("e", c.emp); add("g", c.gq); add("f", c.fq); add("i", c.since); add("t", c.till); add("p", c.fee); add("u", c.unpaid)
    add("r", c.promise); add("b", c.back); add("o", c.from); add("w", c.t); add("x", c.x); add("y", c.y); add("a", c.reg); add("m", c.at)
    if c.units and #c.units > 0 then add("n", table.concat(c.units, "+")) end
    if c.offer then
      local o = {}
      for fo, _ in pairs(c.offer) do table.insert(o, fo) end
      table.sort(o)
      add("v", table.concat(o, ","))
    end
    table.insert(out, table.concat(parts, "~"))
  end
  table.sort(out)
  cm:save_value("SOTR_CO", table.concat(out, ";"), context)
end)
cm:register_loading_game_callback(function(context)
  SOTR_CO = {}
  local nums = {g = "gq", f = "fq", i = "since", t = "till", p = "fee", u = "unpaid", r = "promise", b = "back", w = "t", x = "x", y = "y"}
  local strs = {s = "st", e = "emp", o = "from", a = "reg", m = "at"}
  for entry in string.gmatch(cm:load_value("SOTR_CO", "", context) or "", "[^;]+") do
    local key = string.match(entry, "^([^~]+)")
    if key then
      local c = {}
      for k, v in string.gmatch(entry, "~(%a)=([^~]*)") do
        if nums[k] then c[nums[k]] = tonumber(v)
        elseif strs[k] then c[strs[k]] = v
        elseif k == "n" then c.units = {}; for u in string.gmatch(v, "[^+]+") do table.insert(c.units, u) end
        elseif k == "v" then c.offer = {}; for fo in string.gmatch(v, "[^,]+") do c.offer[fo] = true end end
      end
      SOTR_CO[key] = c
    end
  end
end)

-- ---------------------------------------------------------------------------
-- 1.0.9: the Doge's portrait beside the Election panel, as the College shows
-- the Pope's: a copy of the College's panel (ui/new/sotr_doge_panel, made at
-- launch) with the figure and flag MK1212's campaign menu shows for Venice. Only
-- its portrait, flag and name plate are shown; it stands left of the panel.
-- ---------------------------------------------------------------------------
SOTR_EL_FIGURES = {mk_fact_venice = "ui/new/sotr_doge_panel"}
-- 1.0.11: MK1212's painting of the realm's ruler (its campaign menu's), over the
-- College's banner: the 3D figure drew nothing inside the Faction panel
SOTR_EL_FIGURE_PORTS = {mk_fact_venice = "ui/new/sotr_doge_port"}
SOTR_EL_FIGURE_GAP = 16
SOTR_EL_FIGURE_HIDE = {"parchment", "listview", "button_ok", "header_frame", "dog_model", "minspec_model_image", "regency_label",
  "3D_window"}

-- Moves a component; if its children do not follow, each is moved with it.
function sotr_el_move(u, x, y)
  local ox, oy = u:Position()
  local dx, dy = x - ox, y - oy
  if dx == 0 and dy == 0 then return true end
  local kids = {}
  pcall(function()
    for i = 0, u:ChildCount() - 1 do
      local k = UIComponent(u:Find(i))
      local kx, ky = k:Position()
      table.insert(kids, {k, kx, ky})
    end
  end)
  u:SetMoveable(true)
  u:MoveTo(x, y)
  u:SetMoveable(false)
  local followed = true
  for _, e in ipairs(kids) do
    local kx, ky = e[1]:Position()
    if kx ~= e[2] + dx or ky ~= e[3] + dy then followed = false end
  end
  if not followed then
    for _, e in ipairs(kids) do sotr_el_move(e[1], e[2] + dx, e[3] + dy) end
  end
  return followed
end

function sotr_el_figure_make(holder, layout)
  holder:CreateComponent("sotr_el_figure", layout)
  local fig = UIComponent(holder:Find("sotr_el_figure"))
  for _, id in ipairs(SOTR_EL_FIGURE_HIDE) do sotr_el_ui_show(fig, id, false) end
  fig:SetInteractive(false)
  for _, id in ipairs({"main", "tab_child", "fe_flag_background", "mon", "fe_floor", "3D_window", "title_plaque_pope", "tx_pope"}) do
    local u = sotr_el_ui(fig, id)
    if u then u:SetInteractive(false) end
  end
  return fig
end

function sotr_el_figure_place(fig, panel, me, spec, mode, st)
  local pf = sotr_el_ui(fig, "portrait_frame")
  if not pf then return "no portrait frame in the layout" end
  local px, py = panel:Position()
  local pw, ph = panel:Bounds()
  local fx, fy = pf:Position()
  local fw, fh = pf:Bounds()
  local gap = SOTR_EL_FIGURE_GAP
  local left = px + math.floor(pw / 2) - math.floor((fw + gap + pw) / 2)
  if left < 4 then left = 4 end
  local top = py + math.floor((ph - fh) / 2)
  local cx, cy = fig:Position()
  local whole = sotr_el_move(fig, cx + left - fx, cy + top - fy)
  sotr_el_move(panel, left + fw + gap, py)
  local vacant = st.vac ~= nil and mode ~= "result"
  local lead = sotr_el_lead(me)
  local plaque, label, tip
  -- 1.0.11: the painting, centred on the banner (drawn under the plate and the house)
  local port, port_note = nil, "no painting"
  local port_layout = SOTR_EL_FIGURE_PORTS[sotr_el_base(me)]
  local fb = sotr_el_ui(fig, "fe_flag_background")
  if port_layout and fb then
    local okq, qerr = pcall(function()
      fb:CreateComponent("sotr_el_figure_port", port_layout)
      port = UIComponent(fb:Find("sotr_el_figure_port"))
      local bx, by = fb:Position()
      local bw, bh = fb:Bounds()
      local qw, qh = port:Bounds()
      sotr_el_move(port, bx + math.floor((bw - qw) / 2), by + math.floor((bh - qh) / 2))
      port:SetInteractive(false)
      local px2, py2 = port:Position()
      port_note = string.format("painting at %d,%d, %dx%d", px2, py2, qw, qh)
    end)
    if not okq then port, port_note = nil, "the painting failed: " .. tostring(qerr) end
  end
  if not lead then
    plaque = "The seat is vacant"
    label = ""
    sotr_el_ui_show(fig, "3D_window", false)
    if port then pcall(function() port:SetVisible(false) end) end
  elseif vacant then
    -- 1.0.12: no sede vacante: the heir acts in the dead man's place, shown
    -- as the ruler is; his house's terms wait for the vote
    local q = sotr_el_num(function() return lead:command_queue_index() end)
    plaque = "Acting " .. spec.title .. " " .. sotr_el_name(lead)
    local h = sotr_house_on(me) and sotr_house_of(q) or nil
    label = h and SOTR_HOUSES[h].name or ""
    tip = string.format("Acting %s||%s acts as %s until %s votes, at the start of your next turn.%s", spec.title,
      sotr_el_name(lead), spec.title, spec.council,
      h and string.format(" He is of %s; the houses' terms wait for the vote.", SOTR_HOUSES[h].of) or "")
  else
    local q = sotr_el_num(function() return lead:command_queue_index() end)
    plaque = spec.title .. " " .. sotr_el_name(lead)
    local h = sotr_house_on(me) and sotr_house_of(q) or nil
    label = h and SOTR_HOUSES[h].name or ""
    if h then
      local H = SOTR_HOUSES[h]
      tip = string.format("%s||%s %s is of %s%s. %s.", H.name, spec.title, sotr_el_name(lead), H.of,
        H.party and (", " .. H.party) or "", sotr_el_cap(sotr_house_reign_terms(me, h)))
    end
  end
  sotr_el_ui_text(fig, "tx_pope", plaque)
  local rl = sotr_el_ui_text(fig, "regency_label", label)
  if rl then rl:SetVisible(label ~= "") end
  if tip then
    pcall(function() pf:SetInteractive(true) end)
    pcall(function() pf:SetTooltipText(tip) end)
  end
  local nx, ny = pf:Position()
  local wx, wy = 0, 0
  pcall(function() wx, wy = sotr_el_ui(fig, "3D_window"):Position() end)
  return string.format("the %s's portrait at %d,%d, %dx%d (%s; %s); the panel at %d,%d", spec.title, nx, ny, fw, fh, port_note,
    whole and "moved whole" or "moved part by part", left + fw + gap, py)
end

-- saved: faction~v=turn~a=cqi~q=cqi~s=cqi:n,cqi:n~l=turn:votes:of:ok:name;...
cm:register_saving_game_callback(function(context)
  local out = {}
  for fname, st in pairs(SOTR_EL) do
    local sw = {}
    for q, n in pairs(st.sway or {}) do table.insert(sw, q .. ":" .. tostring(n)) end
    table.sort(sw)
    local e = fname .. "~s=" .. table.concat(sw, ",")
    if st.vac then e = e .. "~v=" .. tostring(st.vac) end
    if st.wait then e = e .. "~w=" .. tostring(st.wait) end
    if st.acting then e = e .. "~a=" .. tostring(st.acting) end
    if st.seated then e = e .. "~q=" .. tostring(st.seated) end
    if st.last then
      e = e .. string.format("~l=%d:%d:%d:%d:%s", st.last.turn or 0, st.last.votes or 0, st.last.of or 0, st.last.ok or 0,
        string.gsub(tostring(st.last.name or ""), "[~;]", ""))
    end
    table.insert(out, e)
  end
  table.sort(out)
  cm:save_value("SOTR_EL", table.concat(out, ";"), context)
end)
cm:register_loading_game_callback(function(context)
  SOTR_EL = {}
  for entry in string.gmatch(cm:load_value("SOTR_EL", "", context) or "", "[^;]+") do
    local fname = string.match(entry, "^([^~]+)")
    if fname then
      local st = {sway = {}}
      for k, v in string.gmatch(entry, "~(%a)=([^~]*)") do
        if k == "v" then st.vac = tonumber(v)
        elseif k == "w" then st.wait = tonumber(v)
        elseif k == "a" then st.acting = tonumber(v)
        elseif k == "q" then st.seated = tonumber(v)
        elseif k == "s" then
          for q, n in string.gmatch(v, "(%d+):(%d+)") do st.sway[q] = tonumber(n) end
        elseif k == "l" then
          local t, vo, of, ok, name = string.match(v, "^(%d+):(%d+):(%d+):(%d):(.*)$")
          if t then st.last = {turn = tonumber(t), votes = tonumber(vo), of = tonumber(of), ok = tonumber(ok), name = name} end
        end
      end
      SOTR_EL[fname] = st
    end
  end
end)

function sotr_dec_charter_open(fname)
  local n, low = sotr_dec_nobles(fname)
  return n >= SOTR_DEC_CHARTER_NOBLES and low >= math.ceil(n * SOTR_DEC_CHARTER_SHARE), n, low
end

-- A cost bundle for some turns, in the first of its slots not still running.
function sotr_dec_cost(fname, kind, turns)
  local st = sotr_dec_state(fname)
  local now = sotr_dec_turn()
  local pick = nil
  for i = 1, SOTR_DEC_SLOTS do
    local b = "sotr_decree_cost_" .. kind .. "_" .. i
    if not st.costs[b] or st.costs[b] < now then pick = b; break end
  end
  if not pick then
    -- every slot running: the one ending soonest is renewed
    local soon = nil
    for i = 1, SOTR_DEC_SLOTS do
      local b = "sotr_decree_cost_" .. kind .. "_" .. i
      if not soon or st.costs[b] < st.costs[soon] then soon = b end
    end
    pick = soon
  end
  cm:apply_effect_bundle(pick, fname, turns)
  st.costs[pick] = now + turns
end

-- Whether a decree can be enacted now, and if not why not.
function sotr_dec_can(fname, key)
  local d = sotr_dec_def(key)
  if not d then return false, "No such decree." end
  if not sotr_dec_allowed(fname) then return false, "This realm issues no decrees." end
  local st = sotr_dec_state(fname)
  if sotr_dec_has(fname, key) then return false, "Already in force." end
  if d.kind == "realm" and sotr_dec_count(st.realm) >= SOTR_DEC_REALM_MAX then
    return false, string.format("Up to %d realm decrees at once: revoke one first.", SOTR_DEC_REALM_MAX)
  end
  if d.kind == "ruler" and sotr_dec_count(st.ruler) >= SOTR_DEC_RULER_MAX then
    return false, string.format("Up to %d ruler's decree at once: revoke it first.", SOTR_DEC_RULER_MAX)
  end
  if not sotr_dec_leader(fname) then return false, "The realm has no ruler." end
  return true, nil
end

function sotr_dec_enact(fname, key)
  local ok, why = sotr_dec_can(fname, key)
  if not ok then sotr_dec_log(key .. " not enacted: " .. tostring(why)) return false end
  local d = sotr_dec_def(key)
  local st = sotr_dec_state(fname)
  cm:apply_effect_bundle("sotr_decree_" .. key, fname, 0)
  sotr_dec_cost(fname, d.kind, SOTR_DEC_COST_TURNS)
  if d.gold then sotr_dec_cost(fname, "gold", SOTR_DEC_GOLD_TURNS) end
  st[d.kind][key] = sotr_dec_turn()
  if d.kind == "ruler" then st.rcqi = sotr_dec_leader(fname) end
  sotr_dec_log(string.format("%s enacted on turn %d (%s)%s", d.name, st[d.kind][key], sotr_turn_date(st[d.kind][key]),
    d.gold and ", with the crown's outlay" or ""))
  return true
end

-- quiet: the decree ends by itself (the ruler died), with no cost
function sotr_dec_revoke(fname, key, quiet)
  local d = sotr_dec_def(key)
  local st = sotr_dec_state(fname)
  if not d or not sotr_dec_has(fname, key) then return false end
  cm:remove_effect_bundle("sotr_decree_" .. key, fname)
  st.realm[key], st.ruler[key] = nil, nil
  if not quiet then sotr_dec_cost(fname, "revoke", SOTR_DEC_REVOKE_TURNS) end
  sotr_dec_log(d.name .. (quiet and " ended" or " revoked"))
  return true
end

function sotr_dec_charter_can(fname)
  local st = sotr_dec_state(fname)
  if st.charter then
    local cqi = sotr_dec_leader(fname)
    if cqi and cqi == st.charter.cqi then return false, "The ruler who granted it cannot revoke it; a successor can." end
    return true, nil
  end
  if not sotr_dec_allowed(fname) then return false, "This realm grants no charter." end
  local open, n, low = sotr_dec_charter_open(fname)
  if not open then
    return false, string.format("Only when a quarter of the nobles are close to defecting (loyalty %d or less): now %d of %d.", SOTR_DEC_DISLOYAL, low, n)
  end
  return true, nil
end

function sotr_dec_charter(fname)
  local ok, why = sotr_dec_charter_can(fname)
  if not ok then sotr_dec_log("charter: " .. tostring(why)) return false end
  local st = sotr_dec_state(fname)
  if st.charter then
    cm:remove_effect_bundle("sotr_charter", fname)
    cm:apply_effect_bundle("sotr_charter_revoked", fname, 10)
    sotr_dec_log(string.format("the charter of turn %d revoked", st.charter.turn or 0))
    st.charter = nil
  else
    cm:apply_effect_bundle("sotr_charter", fname, 0)
    st.charter = {turn = sotr_dec_turn(), cqi = sotr_dec_leader(fname)}
    sotr_dec_log("a charter granted on turn " .. st.charter.turn)
  end
  return true
end

-- At the start of the player's turn: the ruler's decrees end with him.
function sotr_dec_turn_start(fname)
  local st = SOTR_DEC[fname]
  if not st then return end
  local cqi = sotr_dec_leader(fname)
  if cqi and st.rcqi and cqi ~= st.rcqi and sotr_dec_count(st.ruler) > 0 then
    local keys = {}
    for key, _ in pairs(st.ruler) do table.insert(keys, key) end
    for _, key in ipairs(keys) do sotr_dec_revoke(fname, key, true) end
    st.rcqi = nil
    pcall(function()
      cm:show_message_event(fname, "message_event_text_text_sotr_decree_title", "message_event_text_text_sotr_decree_ruler",
        "message_event_text_text_sotr_decree_ruler_secondary", true, 936)
    end)
  end
end

-- ---------------------------------------------------------------------------
-- the window, in the Faction panel's Family tab
-- ---------------------------------------------------------------------------
function sotr_dec_host()
  local root = cm:ui_root()
  local ok, clan = pcall(function() return root:Find("clan") end)
  if ok and clan then return UIComponent(clan), true end
  return root, false
end

-- true when the Family tab is the one shown, nil when that cannot be told
function sotr_dec_family_shown(host)
  local okf, fam = pcall(function() return host:Find("Family") end)
  if not okf or not fam then return nil end
  local ok, state = pcall(function() return UIComponent(fam):CurrentState() end)
  if not ok or type(state) ~= "string" then return nil end
  return string.match(string.lower(state), "selected") ~= nil
end

function sotr_dec_hide()
  local root = cm:ui_root()
  for _, idn in ipairs({"SotR_Dec_Button", "SotR_Dec_Panel"}) do
    pcall(function()
      local host = sotr_dec_host()
      local c = host:Find(idn)
      if c then UIComponent(c):SetVisible(false) end
    end)
  end
  SOTR_DEC_OPEN = false
end

-- The button beside the Power bar, while the Family tab is shown.
function sotr_dec_place()
  local me = cm:get_local_faction()
  local elective = sotr_el_realm(me)   -- 1.0.5
  local decrees = sotr_dec_allowed(me)   -- 1.0.14: an elective realm has its decrees too
  if not SOTR_DEC_CLAN or not (decrees or elective) then sotr_dec_hide() return end
  local root = cm:ui_root()
  local host, in_clan = sotr_dec_host()
  local shown = sotr_dec_family_shown(host)
  local okp, pf = pcall(function() return host:Find("power_frame") end)
  local x, y, w, h = nil, nil, nil, nil
  if okp and pf then x, y, w, h = sotr_mtag_rect(UIComponent(pf)) end
  if shown == false or not x or not in_clan then
    sotr_dec_hide()
    if not SOTR_DEC_LOGGED.place then
      SOTR_DEC_LOGGED.place = true
      sotr_dec_log(string.format("no button yet: Faction panel %s, Family tab %s, Power bar %s", tostring(in_clan), tostring(shown), x and "found" or "not found"))
    end
    return
  end
  local b = host:Find("SotR_Dec_Button")
  if not b then
    host:CreateComponent("SotR_Dec_Button", "UI/campaign ui/script_dummy")
    b = host:Find("SotR_Dec_Button")
  end
  b = UIComponent(b)
  local okb, sw = pcall(function() return root:Bounds() end)
  if not okb or type(sw) ~= "number" then sw = 1920 end
  local bx, by = x + w + 12, y + math.floor((h - 34) / 2)
  if bx + 136 > sw - 10 then bx = x - 148 end
  -- drawn once, and again only if the Power bar has moved (the poll runs
  -- twice a second; a button made afresh each time would lose clicks)
  local at = bx .. "," .. by .. (elective and "e" or "") .. (decrees and "d" or "")
  if b:ChildCount() == 0 or SOTR_DEC_BTN_AT ~= at then
    b:DestroyChildren()
    local tip = "Decrees||Issue and revoke the realm's decrees. Enacting one spends power: control and the ruler's influence."
    local ex = bx   -- 1.0.14: Election beside Decrees
    if decrees then
      sotr_ui_piece(b, "SotR_Dec_Open", "tab", bx, by, 136, 34, tip)
      sotr_ui_text(b, "SotR_Dec_Open~t", "head", "Decrees", bx + 4, by + 9, 128, "center", tip)
      ex = (bx > x) and (bx + 148) or (bx - 148)
      if ex + 136 > sw - 10 then ex = bx - 148 end
    end
    if elective then
      local _, _, dis = sotr_dec_nobles(me)
      local nobles = sotr_dec_nobles(me)
      local cw = SOTR_CW[me] or {}
      local etip = string.format("Election||%s elects the %s for life. See who would stand at his death, and canvass the electors." ..
        " Nobles: %d, disloyal %d (a civil war needs %d); oaths of fealty: loyalty +%d.",
        sotr_el_cap(elective.council), elective.title, nobles, dis, sotr_cw_need(nobles), cw.b or 0)
      sotr_ui_piece(b, "SotR_Dec_El", "tab", ex, by, 136, 34, etip)
      sotr_ui_text(b, "SotR_Dec_El~t", "head", "Election", ex + 4, by + 9, 128, "center", etip)
    end
    SOTR_DEC_BTN_AT = at
  end
  b:SetVisible(true)
  if SOTR_DEC_LOGGED.placed ~= bx .. "," .. by then
    SOTR_DEC_LOGGED.placed = bx .. "," .. by
    sotr_dec_log(string.format("button at %d,%d beside the Power bar (%d,%d %dx%d)", bx, by, x, y, w, h))
  end
  if SOTR_DEC_OPEN then
    local p = host:Find("SotR_Dec_Panel")
    if p then UIComponent(p):SetVisible(true) end
  end
end

function sotr_dec_draw()
  local me = cm:get_local_faction()
  SOTR_DEC_GEN = SOTR_DEC_GEN + 1
  local gen = SOTR_DEC_GEN
  local function id(n) return "SotR_Dec_" .. n .. "#" .. gen end
  local host = sotr_dec_host()
  local p = host:Find("SotR_Dec_Panel")
  if not p then
    host:CreateComponent("SotR_Dec_Panel", "UI/campaign ui/script_dummy")
    p = host:Find("SotR_Dec_Panel")
  end
  p = UIComponent(p)
  p:DestroyChildren()
  local root = cm:ui_root()
  local okb, sw, sh = pcall(function() return root:Bounds() end)
  if not okb or type(sw) ~= "number" or type(sh) ~= "number" or sw < 1200 or sw > 2600 or sh < 800 or sh > 1700 then sw, sh = 1920, 1200 end
  local W, H = SOTR_DEC_W, SOTR_DEC_H
  local X, Y = math.max(0, math.floor((sw - W) / 2)), math.max(40, math.floor((sh - H) / 2))
  sotr_ui_piece(p, id("frame"), "dframe", X, Y, W, H, "")
  sotr_ui_piece(p, id("plate"), "plate", X + math.floor(W / 2) - 210, Y - 16, 420, 50)
  local el = sotr_el_realm(me)   -- 1.0.5
  local co = SOTR_DEC_VIEW == "companies"   -- 1.0.13: the Free Companies
  if SOTR_DEC_VIEW ~= "election" then el = nil end   -- 1.0.14: an elective realm's decrees (the Election panel has its election)
  sotr_ui_text(p, id("title"), "sect", co and "Free Companies" or (el and ("Election of the " .. el.title) or "Decrees of the Realm"), X + math.floor(W / 2) - 190, Y - 2, 380, "center")
  local st = sotr_dec_state(me)
  local open, nobles, low = sotr_dec_charter_open(me)
  local power_tip = string.format("Power||Enacting a realm decree spends power: control -%d, and the ruler's influence -%d a turn, for %d turns. A ruler's decree: control -%d and influence -%d a turn, for %d turns. Revoking one: control -2 for %d turns. Some cost the crown's outlay too: tax -%d%% for %d turns. The costs of several decrees add up. Raise your power before you enact.",
    SOTR_DEC_POWER.realm.control, SOTR_DEC_POWER.realm.influence, SOTR_DEC_COST_TURNS, SOTR_DEC_POWER.ruler.control, SOTR_DEC_POWER.ruler.influence,
    SOTR_DEC_COST_TURNS, SOTR_DEC_REVOKE_TURNS, SOTR_DEC_GOLD_TAX, SOTR_DEC_GOLD_TURNS)
  if co then
    sotr_co_lines(p, id, me, X, Y, W)   -- 1.0.13
  elseif el then
    sotr_ui_text(p, id("s1"), "light", sotr_el_line(me, el), X + 44, Y + 68, W - 88, nil,
      string.format("Election||%s elects the %s for life. When he dies the seat falls vacant: the heir acts for a turn, and at the start of the next %s votes.", el.council, el.title, el.council))
  else
  sotr_ui_text(p, id("s1"), "light", string.format("Realm decrees in force: %d of %d.   Ruler's decree: %d of %d.",
    sotr_dec_count(st.realm), SOTR_DEC_REALM_MAX, sotr_dec_count(st.ruler), SOTR_DEC_RULER_MAX), X + 44, Y + 68, W - 88, nil, power_tip)
  end
  -- 1.0.4: the nobles, their oaths and the civil war threshold
  local _, _, dis = sotr_dec_nobles(me)
  local cw = SOTR_CW[me] or {}
  local cw_tip = string.format("Civil war||A noble at loyalty %d or less may defect, and one defection starts a civil war. While fewer than a third of the nobles are disloyal, their oaths of fealty hold: every noble gains the loyalty that keeps the least loyal at %d or more (up to +%d), shown among the realm's effects. Once a third are disloyal, the oaths break, and the disloyal may rise together. They hold again once fewer than a quarter are disloyal. Loyalty here is counted without the oaths. Offices, marriages, victories and a charter of liberties raise it.",
    SOTR_CW_DISLOYAL, SOTR_CW_SAFE, SOTR_CW_MAX)
  local cw_line
  if cw.broken then
    cw_line = string.format("Nobles: %d.  Disloyal: %d, and their oaths are broken: they may rise.  The oaths hold again below %d.",
      nobles, dis, sotr_cw_restore(nobles))
  else
    cw_line = string.format("Nobles: %d.  Disloyal: %d (a civil war needs %d); close to defecting: %d.  Oaths of fealty: loyalty +%d.",
      nobles, dis, sotr_cw_need(nobles), low, cw.b or 0)
  end
  if not co then sotr_ui_text(p, id("s2"), "light", cw_line, X + 44, Y + 92, W - 88, nil, cw_tip) end
  local px, py, pw = X + 33, Y + 122, W - 66
  sotr_ui_piece(p, id("parch"), "ptile", px, py, pw, 630)
  -- 1.0.1: the rows are gathered first, then laid out a page at a time
  local items = {}
  local function header(text, tip) table.insert(items, {h = 32, head = text, tip = tip}) end
  local function row(rid, name, does, cost, status, label, can, tip, btip, note)
    table.insert(items, {h = SOTR_DEC_ROW, rid = rid, name = name, does = does, cost = cost, status = status, label = label,
      can = can, tip = tip, btip = btip, note = note})
  end
  local gd = SOTR_GOODS and SOTR_GOODS[me]
  local charter_gain = gd and gd.prosp and gd.prosp.charter
  local function cost_text(d)
    local pw2 = SOTR_DEC_POWER[d.kind]
    if d.gold then
      return string.format("Control -%d, influence -%d a turn, %d turns; tax -%d%%, %d turns", pw2.control, pw2.influence, SOTR_DEC_COST_TURNS,
        SOTR_DEC_GOLD_TAX, SOTR_DEC_GOLD_TURNS)
    end
    return string.format("Control -%d and the ruler's influence -%d a turn, for %d turns", pw2.control, pw2.influence, SOTR_DEC_COST_TURNS)
  end
  if co then
    sotr_co_items(me, header, row)   -- 1.0.13
  elseif el then
    sotr_el_items(me, el, header, row)   -- 1.0.5
  else
  for _, kind in ipairs({"realm", "ruler"}) do
    if kind == "realm" then
      header(string.format("Realm decrees: in force until revoked (up to %d)", SOTR_DEC_REALM_MAX),
        "Realm decrees||A realm decree stays in force under every ruler, until it is revoked. Revoking one costs control -2 for 5 turns.")
    else
      header("The ruler's decree: ends with the ruler (one at a time)",
        "Ruler's decrees||A ruler's decree is issued in his own name and ends when he dies, at no cost. Revoking it while he lives costs control -2 for 5 turns.")
    end
    for _, d in ipairs(SOTR_DEC_DEFS) do
      if d.kind == kind then
        local since = st[kind][d.key]
        local tip = d.name .. "||" .. d.why .. string.char(10) .. string.char(10) .. d.does .. "." .. string.char(10) .. "Enacting it costs: " .. cost_text(d) .. "."
        if since then
          local note = nil
          if d.key == "charters" then
            note = charter_gain and string.format("Last turn: %+d prosperity from trade across the realm, from the charters", math.floor(charter_gain + 0.5))
              or "Its prosperity shows from the end of your turn, in each province's prosperity"
          end
          row("R_" .. d.key, d.name, d.does, cost_text(d), "In force since " .. sotr_turn_date(since),
            "Revoke", true, tip, "Revoke||" .. d.name .. " ends at once. Revoking costs control -2 for 5 turns.",
            kind == "ruler" and "In force while the ruler lives; it ends with him, at no cost" or note)
        else
          local can, why = sotr_dec_can(me, d.key)
          row("E_" .. d.key, d.name, d.does, cost_text(d), nil, "Enact", can, tip,
            "Enact||" .. (can and (d.name .. " takes effect at once. " .. cost_text(d) .. ".") or why))
        end
      end
    end
  end
  header("Charter of liberties", "Charter||When a quarter of the nobles are close to defecting, the ruler can grant a charter of their liberties, as King John did at Runnymede in 1215. Every noble gains loyalty; the dynasty's control is lowered for good. A later ruler can revoke it, at great cost.")
  local ctip = "Charter of liberties||Every noble +3 loyalty; the dynasty's control -4, for good. Granting it costs nothing more. A successor can revoke it: control -6, nobles -4 loyalty and tax -20% for 10 turns."
  local ccan, cwhy = sotr_dec_charter_can(me)
  if st.charter then
    row("C_charter", "The Charter", "Nobles +3 loyalty; the dynasty's control -4, for good",
      "Revoking it: control -6, nobles -4 loyalty and tax -20% for 10 turns", "Granted " .. sotr_turn_date(st.charter.turn or 1),
      "Revoke", ccan, ctip, "Revoke||" .. (ccan and "The charter is torn up: control -6, nobles -4 loyalty and tax -20% for 10 turns." or cwhy))
  else
    row("C_charter", "The Charter", "Nobles +3 loyalty; the dynasty's control -4, for good",
      string.format("Only when a quarter of the nobles are close to defecting: now %d of %d", low, nobles), nil,
      "Grant", ccan, ctip, "Grant||" .. (ccan and "The charter is granted at once." or cwhy))
  end
  end   -- 1.0.5: the decrees, for a realm that is not elective
  -- 1.0.1: pages; a header is never left at the foot of a page
  local pages, cur, used = {}, {}, 0
  for _, it in ipairs(items) do
    local need = it.h + (it.head and SOTR_DEC_ROW or 0)
    if used + need > SOTR_DEC_ROOM and #cur > 0 then table.insert(pages, cur); cur, used = {}, 0 end
    table.insert(cur, it); used = used + it.h
  end
  if #cur > 0 then table.insert(pages, cur) end
  local np = #pages
  SOTR_DEC_PAGE = math.max(1, math.min(np, SOTR_DEC_PAGE or 1))
  local y, k = py + 6, 0
  for _, it in ipairs(pages[SOTR_DEC_PAGE] or {}) do
    k = k + 1
    if it.head then
      sotr_ui_text(p, id("h" .. k), "head", it.head, px + 24, y + 2, pw - 48, nil, it.tip)
      sotr_ui_piece(p, id("hr" .. k), "rule", px + 20, y + 16, 874, 19)
      y = y + 32
    else
      local RH = SOTR_DEC_ROW
      if k % 2 == 1 then sotr_ui_piece(p, id("b" .. k), "band", px + 20, y, 874, RH - 2) end
      sotr_ui_text(p, id("n" .. k), "head", it.name, px + 30, y + 7, 220, nil, it.tip)
      if it.status then sotr_ui_text(p, id("st" .. k), "ital", it.status, px + 30, y + 33, 220, nil, it.tip) end
      sotr_ui_text(p, id("d" .. k), nil, it.does, px + 258, y + 5, 476, nil, it.tip)
      sotr_ui_text(p, id("c" .. k), "small", it.cost, px + 258, y + 26, 476, nil, it.tip)
      if it.note then sotr_ui_text(p, id("o" .. k), "small", it.note, px + 258, y + 43, 476, nil, it.tip) end
      local bx, by = px + pw - 20 - 146, y + math.floor((RH - 2 - 34) / 2)
      sotr_ui_piece(p, "SotR_Dec_" .. it.rid .. "#" .. gen, it.can and "tab" or "tab2", bx, by, 136, 34, it.btip)
      sotr_ui_text(p, "SotR_Dec_" .. it.rid .. "~t#" .. gen, "head", it.label, bx + 4, by + 9, 128, "center", it.btip)
      y = y + RH
    end
  end
  if np > 1 then
    -- the page slider at the parchment's right edge: a mark on the page shown;
    -- each page's stretch of it takes a click, and Previous and Next below
    local seg = math.floor(614 / np)
    local sx0, sy0 = px + pw - 18, py + 8
    sotr_ui_piece(p, id("pgframe"), "sldframe", sx0, sy0, 12, 614)
    for i = 1, np do
      sotr_ui_piece(p, "SotR_Dec_P_" .. i .. "#" .. gen, "clear", sx0 - 5, sy0 + (i - 1) * seg, 22, seg,
        string.format("Page %d of %d", i, np))
    end
    sotr_ui_piece(p, id("pgknob"), "sldknob", sx0 - 6, sy0 + (SOTR_DEC_PAGE - 1) * seg + math.floor(seg / 2) - 12, 24, 24,
      string.format("Page %d of %d", SOTR_DEC_PAGE, np))
    local prev_ok, next_ok = SOTR_DEC_PAGE > 1, SOTR_DEC_PAGE < np
    sotr_ui_piece(p, "SotR_Dec_Prev#" .. gen, prev_ok and "tab" or "tab2", X + 44, Y + H - 56, 136, 34, "The page before.")
    sotr_ui_text(p, "SotR_Dec_Prev~t#" .. gen, "head", "Previous", X + 48, Y + H - 47, 128, "center", "The page before.")
    sotr_ui_piece(p, "SotR_Dec_Next#" .. gen, next_ok and "tab" or "tab2", X + W - 180, Y + H - 56, 136, 34, "The next page.")
    sotr_ui_text(p, "SotR_Dec_Next~t#" .. gen, "head", "Next", X + W - 176, Y + H - 47, 128, "center", "The next page.")
    sotr_ui_text(p, id("pgtext"), "light", string.format("Page %d of %d", SOTR_DEC_PAGE, np), X + 190, Y + H - 47, 200, "center")
  end
  sotr_ui_piece(p, id("close"), "tab", X + math.floor(W / 2) - 80, Y + H - 56, 160, 34, "Close the decrees.")
  sotr_ui_text(p, "SotR_Dec_Close~t#" .. gen, "head", "Close", X + math.floor(W / 2) - 66, Y + H - 47, 132, "center", "Close the decrees.")
  p:SetVisible(true)
  SOTR_DEC_OPEN = true
  if not SOTR_DEC_LOGGED.drawn then
    SOTR_DEC_LOGGED.drawn = true
    sotr_dec_log(string.format("window drawn at %d,%d, %d pieces, on a screen of %dx%d", X, Y, p:ChildCount(), sw, sh))
  end
end

function SotR_Dec_Clicked(context)
  local s = tostring(context.string or "")
  if string.sub(s, 1, 9) ~= "SotR_Dec_" then return end
  s = string.gsub(s, "#%d+$", "")
  s = string.gsub(s, "~t$", "")
  pcall(SotR_Trace, "decrees click " .. s)
  local me = cm:get_local_faction()
  local acted = false
  if s == "SotR_Dec_El" then   -- 1.0.14: an elective realm's Election panel, beside its Decrees
    if SOTR_DEC_OPEN then
      pcall(function() local p = sotr_dec_host():Find("SotR_Dec_Panel"); if p then UIComponent(p):SetVisible(false) end end)
      SOTR_DEC_OPEN = false
    end
    if SOTR_EL_PANEL then sotr_el_close() else sotr_el_open("canvass") end
    return
  elseif s == "SotR_Dec_Open" then
    if SOTR_EL_PANEL then pcall(sotr_el_close) end   -- 1.0.14: the Election panel gives way
    if SOTR_DEC_OPEN and SOTR_DEC_VIEW == "decrees" then
      local host = sotr_dec_host()
      local p = host:Find("SotR_Dec_Panel")
      if p then UIComponent(p):SetVisible(false) end
      SOTR_DEC_OPEN = false
    else
      SOTR_DEC_VIEW = "decrees"   -- 1.0.13
      SOTR_DEC_PAGE = 1   -- 1.0.1: the first page each time it opens
      acted = true
    end
  elseif s == "SotR_Dec_Co" then   -- 1.0.13: the Free Companies (1.0.14: opened from an army's button)
    if SOTR_DEC_OPEN and SOTR_DEC_VIEW == "companies" then
      local host = sotr_dec_host()
      local p = host:Find("SotR_Dec_Panel")
      if p then UIComponent(p):SetVisible(false) end
      SOTR_DEC_OPEN = false
    else
      if SOTR_EL_PANEL then pcall(sotr_el_close) end
      SOTR_DEC_VIEW, SOTR_DEC_PAGE = "companies", 1
      acted = true
    end
  elseif s == "SotR_Dec_close" or s == "SotR_Dec_Close" then
    pcall(sotr_co_button_state, "active")   -- 1.0.14
    local host = sotr_dec_host()
    local p = host:Find("SotR_Dec_Panel")
    if p then UIComponent(p):SetVisible(false) end
    SOTR_DEC_OPEN = false
  elseif SOTR_DEC_OPEN and (s == "SotR_Dec_Prev" or s == "SotR_Dec_Next" or string.match(s, "^SotR_Dec_P_%d+$")) then
    -- 1.0.1: the pages
    local before = SOTR_DEC_PAGE or 1
    if s == "SotR_Dec_Prev" then SOTR_DEC_PAGE = before - 1
    elseif s == "SotR_Dec_Next" then SOTR_DEC_PAGE = before + 1
    else SOTR_DEC_PAGE = tonumber(string.match(s, "(%d+)$")) or before end
    acted = SOTR_DEC_PAGE ~= before
  elseif SOTR_DEC_OPEN then
    local e = string.match(s, "^SotR_Dec_E_([%a_]+)$")
    local r = string.match(s, "^SotR_Dec_R_([%a_]+)$")
    if e then acted = sotr_dec_enact(me, e) or true
    elseif r then acted = sotr_dec_revoke(me, r) or true
    elseif s == "SotR_Dec_C_charter" then acted = sotr_dec_charter(me) or true
    elseif string.match(s, "^SotR_Dec_V_%d+$") then acted = sotr_el_canvass(me, tonumber(string.match(s, "(%d+)$"))) or true
    elseif string.match(s, "^SotR_Dec_[QKSB]_[%a_]+$") then   -- 1.0.13: the companies' buttons
      acted = sotr_co_click(me, string.sub(s, 10, 10), string.sub(s, 12)) or true
    end
  end
  if acted then pcall(function() cm:add_time_trigger("sotr_dec_redraw", 0.05) end) end
end

function SotR_Decrees_Add_Listeners()
  local events = {
    {"ComponentLClickUp", function(context) pcall(SotR_Dec_Clicked, context); pcall(SotR_El_Clicked, context) end},
    {"PanelOpenedCampaign", function(context)
      if context.string == "clan" then
        SOTR_DEC_CLAN = true
        pcall(function() cm:add_time_trigger("sotr_dec_poll", 0.3) end)
        -- 1.0.7: an Election panel open over the map moves into the Faction panel
        if SOTR_EL_PANEL and SOTR_EL_HOST == "root" then pcall(function() cm:add_time_trigger("sotr_el_redraw", 0.3) end) end
      end
    end},
    {"PanelClosedCampaign", function(context)
      if context.string == "clan" then
        SOTR_DEC_CLAN = false
        pcall(sotr_dec_hide)
        if SOTR_EL_HOST == "clan" then pcall(sotr_el_close) end   -- 1.0.7
      end
    end},
    {"TimeTrigger", function(context)
      if context.string == "sotr_agent_check" then   -- 1.0.4
        pcall(sotr_agent_missions_check, cm:get_local_faction(), "recruited")
      elseif context.string == "sotr_el_open" then   -- 1.0.6: the Election panel
        sotr_el_open("canvass")
      elseif context.string == "sotr_el_result" then
        sotr_el_open("result")
      elseif context.string == "sotr_el_redraw" then
        if SOTR_EL_PANEL then sotr_el_open(SOTR_EL_PANEL) end
      elseif context.string == "sotr_el_close" then
        sotr_el_close()
      elseif context.string == "sotr_dec_poll" then
        local ok, err = pcall(sotr_dec_place)
        if not ok then sotr_dec_log("button failed: " .. tostring(err)) end
        if SOTR_DEC_CLAN then pcall(function() cm:add_time_trigger("sotr_dec_poll", 0.5) end) end
      elseif context.string == "sotr_dec_redraw" then
        local ok, err = pcall(sotr_dec_draw)
        if not ok then sotr_dec_log("draw failed: " .. tostring(err)) end
      end
    end},
    {"FactionTurnEnd", function(context)
      SOTR_EL_ACTIVE = nil   -- 1.0.6
      local ok, human = pcall(function() return context:faction():is_human() end)
      if ok and human then SOTR_DEC_CLAN = false; pcall(sotr_dec_hide); pcall(sotr_el_close) end
    end},
    {"CharacterBecomesFactionLeader", function(context)
      local ok, err = pcall(sotr_el_vacancy, context)   -- 1.0.5
      if not ok then sotr_dec_log("election vacancy failed: " .. tostring(err)) end
    end},
  }
  for _, e in ipairs(events) do
    local ok, err = pcall(function() cm:add_listener("SotR_Decrees_" .. e[1], e[1], true, e[2], true) end)
    if not ok then sotr_dec_log("listener " .. e[1] .. " failed: " .. tostring(err)) end
  end
end

-- saved: faction~r=key:turn,...~u=key:turn~q=cqi~c=turn:cqi~k=bundle:turn,...;...
cm:register_saving_game_callback(
  function(context)
    local out = {}
    for fname, st in pairs(SOTR_DEC) do
      local function list(map)
        local l = {}
        for key, v in pairs(map or {}) do table.insert(l, key .. ":" .. tostring(v)) end
        table.sort(l)
        return table.concat(l, ",")
      end
      local e = fname .. "~r=" .. list(st.realm) .. "~u=" .. list(st.ruler) .. "~k=" .. list(st.costs)
      if st.rcqi then e = e .. "~q=" .. tostring(st.rcqi) end
      if st.charter then e = e .. "~c=" .. tostring(st.charter.turn or 0) .. ":" .. tostring(st.charter.cqi or 0) end
      table.insert(out, e)
    end
    cm:save_value("SOTR_DEC", table.concat(out, ";"), context)
  end
)
cm:register_loading_game_callback(
  function(context)
    SOTR_DEC = {}
    for entry in string.gmatch(cm:load_value("SOTR_DEC", "", context) or "", "[^;]+") do
      local fname = string.match(entry, "^([^~]+)")
      if fname then
        local st = sotr_dec_state(fname)
        for part in string.gmatch(entry, "~([^~]+)") do
          local tag, body = string.match(part, "^(%a)=(.*)$")
          if tag == "r" or tag == "u" or tag == "k" then
            local map = tag == "r" and st.realm or (tag == "u" and st.ruler or st.costs)
            for kv in string.gmatch(body, "[^,]+") do
              local key, v = string.match(kv, "^([^:]+):(%-?%d+)$")
              if key then map[key] = tonumber(v) end
            end
          elseif tag == "q" then st.rcqi = tonumber(body)
          elseif tag == "c" then
            local t, q = string.match(body, "^(%-?%d+):(%-?%d+)$")
            if t then st.charter = {turn = tonumber(t), cqi = tonumber(q)} end
          end
        end
      end
    end
  end
)

-- 0.8.9: no attempt to hide the estates' icons from the Province Effects list.
-- Reading the interface from the script is not safe in this engine (see the
-- repository's README: Lua walks of the interface crashed it in the engine's
-- interface code, at the same place as the crashes of 17 December), and the
-- 0.8.4 to 0.8.8 attempts never found the icons anyway.
SOTR_EST_UI_LIVE = true    -- false from the end of the player's turn until his next turn starts


-- The button on the settlement panel.
SOTR_EST_TIP = "Province||The province's estates: farms, mines, guilds, roads and the coast."

-- 0.8.5: the button sits beside the settlement panel's "?" button, in the
-- panel's header, so it is in the same place whatever the number of rows of
-- slots. The panel lays itself out over a moment after opening, so the button
-- is placed again shortly after (0.8.4 placed it once, from the slot area,
-- which could still be moving: it landed on the slots or below them).
SOTR_EST_TREE_LOGGED = false

-- 0.8.9: the settlement panel's help button by its name (found in the goods
-- log of 17 December: "button_info"); no walk through the panel.
SOTR_EST_HELP_IDS = {"button_info", "button_help"}
function sotr_est_find_help(panel)
  for _, id in ipairs(SOTR_EST_HELP_IDS) do
    local f = panel:Find(id)
    if f then
      local c = UIComponent(f)
      local x, y = c:Position()
      local w, h = c:Bounds()
      if type(x) == "number" and type(w) == "number" and c:Visible() then return {c = c, x = x, y = y, w = w, h = h, id = id} end
    end
  end
  return nil
end


-- ---------------------------------------------------------------------------
-- Rankings of the realms (0.8.12): a screen laid out as MK1212's campaign
-- selection screen. The realms' flags across the top; the chosen realm's
-- leader on the left with its place in each ranking; the rankings on the
-- right: a graph of the chosen measure over the campaign for the realms
-- picked (click a flag to add or remove a realm, up to eight) and the table
-- of the leading realms. A realm that has fallen is greyed; its line falls to
-- nothing and stays flat. Every realm is measured at the start of each of the
-- player's turns.
SOTR_RANK_STATS = {
  {key = "regions", name = "Territory", unit = "regions", tip = "The regions each realm holds."},
  {key = "pop", name = "Population", unit = "people", tip = "The people of each realm's regions (MK1212's population)."},
  {key = "army", name = "Armies", unit = "units", tip = "The units in each realm's armies (not its fleets)."},
  {key = "treasury", name = "Treasury", unit = "", tip = "The money in each realm's treasury."},
  {key = "trade", name = "Trade", unit = "a turn", tip = "Each realm's trade income as the game counts it."},
  {key = "town", name = "Prosperity", unit = "prosperity", tip = "The prosperity of each realm's provinces, added up."},
}
SOTR_RANK = SOTR_RANK or {}          -- stat -> faction -> {values} (saved)
SOTR_RANK_TURNS = SOTR_RANK_TURNS or {}   -- the turn of each sample (saved)
SOTR_RANK_MAX = 60                   -- samples kept; older ones are thinned
SOTR_RANK_STAT = SOTR_RANK_STAT or "regions"
SOTR_RANK_SEL = SOTR_RANK_SEL or nil -- realms on the graph
SOTR_RANK_FOCUS = SOTR_RANK_FOCUS or nil
SOTR_RANK_OPEN = false
SOTR_RANK_GEN = 0
-- 0.8.13: each realm's leader portrait, from MK1212's own table of which
-- political party leads which realm (filled at launch: faction -> suffix)
SOTR_RANK_PORTRAIT = SOTR_RANK_PORTRAIT or {}

function sotr_rank_log(text) pcall(sotr_goods_log, "rankings: " .. text) end

local function sotr_rank_listed(name)
  return string.sub(name, 1, 8) == "mk_fact_" and name ~= "mk_fact_unknown"
end

-- One measure of every realm.
function sotr_rank_measure()
  local out = {}
  for _, st in ipairs(SOTR_RANK_STATS) do out[st.key] = {} end
  local factions = cm:model():world():faction_list()
  for i = 0, factions:num_items() - 1 do
    local f = factions:item_at(i)
    local name = f:name()
    if sotr_rank_listed(name) then
      local regions = f:region_list()
      local n = regions:num_items()
      out.regions[name] = n
      local okt, tr = pcall(function() return f:treasury() end)
      out.treasury[name] = (okt and n > 0) and math.max(0, math.floor(tonumber(tr) or 0)) or 0
      local trade = 0
      if n > 0 then
        local ok, v = pcall(function() return f:trade_value() end)
        trade = ok and math.floor(tonumber(v) or 0) or 0
      end
      out.trade[name] = trade
      local units = 0
      pcall(function()
        local forces = f:military_force_list()
        for k = 0, forces:num_items() - 1 do
          local mf = forces:item_at(k)
          if mf:is_army() then units = units + mf:unit_list():num_items() end
        end
      end)
      out.army[name] = units
      local pop, town = 0, 0
      for k = 0, n - 1 do
        local rn = regions:item_at(k):name()
        local p = POPULATION_REGIONS_POPULATIONS and POPULATION_REGIONS_POPULATIONS[rn]
        if type(p) == "table" then for _, v in pairs(p) do pop = pop + (tonumber(v) or 0) end end
        town = town + ((SOTR_PROSP or {})[rn] or 0)
      end
      out.pop[name] = math.floor(pop)
      out.town[name] = math.floor(town)
    end
  end
  return out
end

function sotr_rank_sample()
  local okr, turn = pcall(function() return cm:model():turn_number() end)
  if not okr then return end
  if SOTR_RANK_TURNS[#SOTR_RANK_TURNS] == turn then return end
  local m = sotr_rank_measure()
  local before = #SOTR_RANK_TURNS
  table.insert(SOTR_RANK_TURNS, turn)
  for _, st in ipairs(SOTR_RANK_STATS) do
    SOTR_RANK[st.key] = SOTR_RANK[st.key] or {}
    local series = SOTR_RANK[st.key]
    for name, v in pairs(m[st.key]) do
      series[name] = series[name] or {}
      local list = series[name]
      while #list < before do table.insert(list, 1, 0) end   -- a realm first seen now was nothing before
      table.insert(list, v)
    end
    for name, list in pairs(series) do
      if #list < before + 1 then table.insert(list, 0) end      -- gone from the list: nothing
    end
  end
  -- thin the oldest half when full, keeping the newest samples as they are
  if #SOTR_RANK_TURNS > SOTR_RANK_MAX then
    local function thin(list)
      local out, half = {}, math.floor(#list / 2)
      for k = 1, #list do
        if k > half or k % 2 == 0 then table.insert(out, list[k]) end
      end
      return out
    end
    SOTR_RANK_TURNS = thin(SOTR_RANK_TURNS)
    for _, st in ipairs(SOTR_RANK_STATS) do
      for name, list in pairs(SOTR_RANK[st.key]) do SOTR_RANK[st.key][name] = thin(list) end
    end
  end
end

function sotr_rank_value(stat, name)
  local list = (SOTR_RANK[stat] or {})[name]
  local v = tonumber(list and list[#list]) or 0
  -- 0.8.16: no math.huge in the game's Lua (0.8.15's "-math.huge" stopped every drawing of the panel)
  if v ~= v or v > 1e300 or v < -1e300 then v = 0 end   -- never a broken number in a sort
  return v
end

-- The realms in order of a measure (alive ones, then fallen ones).
function sotr_rank_order(stat)
  local names = {}
  for name, _ in pairs(SOTR_RANK.regions or {}) do table.insert(names, name) end
  table.sort(names, function(a, b)
    local va, vb = sotr_rank_value(stat, a), sotr_rank_value(stat, b)
    if va ~= vb then return va > vb end
    return a < b
  end)
  return names
end

function sotr_rank_alive(name) return sotr_rank_value("regions", name) > 0 end

function sotr_rank_place(stat, name)
  for k, n in ipairs(sotr_rank_order(stat)) do if n == name then return k end end
  return nil
end

function sotr_rank_close()
  local p = cm:ui_root():Find("SotR_Rank_Panel")
  if p then UIComponent(p):SetVisible(false) end
  if SOTR_RANK_OPEN then pcall(sotr_est_sound, "close") end
  SOTR_RANK_OPEN = false
end

function sotr_rank_open()
  local root = cm:ui_root()
  if not root:Find("SotR_Rank_Panel") then
    root:CreateComponent("SotR_Rank_Panel", "UI/campaign ui/script_dummy")
    local p = UIComponent(root:Find("SotR_Rank_Panel"))
    p:CreateComponent("SotR_Rank_Body", "UI/campaign ui/script_dummy")
  end
  pcall(sotr_est_close)
  pcall(sotr_market_close)
  pcall(sotr_rank_sample)
  local me = cm:get_local_faction()
  if not SOTR_RANK_FOCUS then SOTR_RANK_FOCUS = me end
  if not SOTR_RANK_SEL then
    SOTR_RANK_SEL = {me}
    for _, n in ipairs(sotr_rank_order(SOTR_RANK_STAT)) do
      if #SOTR_RANK_SEL >= 5 then break end
      if n ~= me and sotr_rank_alive(n) then table.insert(SOTR_RANK_SEL, n) end
    end
  end
  UIComponent(root:Find("SotR_Rank_Panel")):SetVisible(true)
  SOTR_RANK_OPEN = true
  pcall(sotr_est_sound, "open")
  local ok, err = pcall(sotr_rank_draw)
  if not ok then sotr_rank_log("draw failed: " .. tostring(err)) end
  -- 0.8.14: the first opens of a session say what was drawn and where
  SOTR_RANK_OPENS = (SOTR_RANK_OPENS or 0) + 1
  if SOTR_RANK_OPENS <= 3 then
    pcall(function()
      local p = UIComponent(root:Find("SotR_Rank_Panel"))
      local body = UIComponent(p:Find("SotR_Rank_Body"))
      local fx, fy = 0, 0
      if body:ChildCount() > 0 then fx, fy = UIComponent(body:Find(0)):Position() end
      local sw, sh = root:Bounds()
      sotr_rank_log(string.format("opened: %d pieces, the frame at %d,%d on a screen of %dx%d; panel shown %s; %d realms sampled over %d turns",
        body:ChildCount(), fx, fy, sw, sh, tostring(p:Visible()), (function() local n = 0 for _ in pairs(SOTR_RANK.regions or {}) do n = n + 1 end return n end)(),
        #(SOTR_RANK_TURNS or {})))
    end)
  end
end

local function sotr_rank_fmt(v)
  v = math.floor(v + 0.5)
  if v >= 1000000 then return string.format("%.1fm", v / 1000000) end
  if v >= 10000 then return string.format("%dk", math.floor(v / 1000 + 0.5)) end
  return tostring(v)
end

-- The screen (laid out again in 0.8.13), built from the pieces of MK1212's
-- large panels at the sizes they are drawn: the double frame, the name plate,
-- the bars and the parchments. The flags of every realm across the top, on
-- the frame's dark ground as on the campaign selection screen; the chosen
-- realm's leader and its places on the left; the measure's tabs, the graph
-- and the leading realms on the right.
SOTR_RANK_W, SOTR_RANK_H = 1240, 840
SOTR_RANK_FLAG, SOTR_RANK_PITCH = 30, 36
SOTR_RANK_GW, SOTR_RANK_GH = 520, 260      -- the graph's area
SOTR_RANK_POINTS = 30                      -- points drawn per line, at most
SOTR_RANK_SEG = {512, 256, 128, 64, 32, 16, 8, 4, 2, 1}

-- A run of a line, horizontal or vertical, from the pieces of its colour.
local function sotr_rank_run(body, idbase, colour, x, y, len, vertical)
  local k, at = 0, 0
  len = math.floor(len + 0.5)
  for _, p in ipairs(SOTR_RANK_SEG) do
    while len - at >= p do
      k = k + 1
      if vertical then
        sotr_ui_art(body, idbase .. "_" .. k, "sotr_z_seg" .. colour .. "_3x" .. p, x, y + at)
      else
        sotr_ui_art(body, idbase .. "_" .. k, "sotr_z_seg" .. colour .. "_" .. p .. "x3", x + at, y)
      end
      at = at + p
    end
  end
end

-- The samples to draw for a line: every one, or SOTR_RANK_POINTS spread evenly.
local function sotr_rank_points(n)
  local out = {}
  if n <= SOTR_RANK_POINTS then
    for i = 1, n do out[i] = i end
  else
    for i = 1, SOTR_RANK_POINTS do out[i] = 1 + math.floor((i - 1) * (n - 1) / (SOTR_RANK_POINTS - 1) + 0.5) end
  end
  return out
end

function sotr_rank_draw()
  SOTR_RANK_GEN = SOTR_RANK_GEN + 1
  local gen = SOTR_RANK_GEN
  local function id(n) return "SotR_Rank_" .. n .. "#" .. gen end
  local root = cm:ui_root()
  local body = UIComponent(UIComponent(root:Find("SotR_Rank_Panel")):Find("SotR_Rank_Body"))
  body:DestroyChildren()
  local okb, sw, sh = pcall(function() return root:Bounds() end)
  if not okb or type(sh) ~= "number" then sw, sh = 1920, 1080 end
  -- 0.8.14: the market's panel (the game's own layout) sits at 240,150,
  -- 1440 by 900, the middle of a 1920 by 1200 interface; a root size far from
  -- that is not trusted
  if sw < 1200 or sw > 2600 or sh < 800 or sh > 1700 then sw, sh = 1920, 1200 end
  local W, H = SOTR_RANK_W, SOTR_RANK_H
  local X = math.max(0, math.floor((sw - W) / 2))
  local Y = math.max(56, math.floor((sh - H) / 2))
  local me = cm:get_local_faction()
  local stat = SOTR_RANK_STAT
  local stat_def = SOTR_RANK_STATS[1]
  for _, st in ipairs(SOTR_RANK_STATS) do if st.key == stat then stat_def = st end end
  -- the frame (it takes the clicks that fall on it, as the game's panels do)
  sotr_ui_piece(body, id("frame"), "dframe", X, Y, W, H, "")
  sotr_ui_piece(body, id("plate"), "plate", X + math.floor(W / 2) - 210, Y - 16, 420, 50)
  sotr_ui_text(body, id("title"), "sect", "Rankings of the Realms", X + math.floor(W / 2) - 190, Y - 2, 380, "center")
  -- the flags, three rows across the top; the realms on the graph are marked
  -- with their line's colour, fallen realms are greyed
  local names = {}
  for name, _ in pairs(SOTR_RANK.regions or {}) do table.insert(names, name) end
  table.sort(names, function(a, b)
    local aa, ab = sotr_rank_alive(a), sotr_rank_alive(b)
    if aa ~= ab then return aa end
    return sotr_faction_title(a) < sotr_faction_title(b)
  end)
  local sel = {}
  for k, n in ipairs(SOTR_RANK_SEL or {}) do sel[n] = k end
  local inner = W - 66
  local per_row = math.floor((inner - 20) / SOTR_RANK_PITCH)
  local rows = math.min(3, math.ceil(#names / per_row))
  local fy0 = Y + 76
  for k, name in ipairs(names) do
    if k > per_row * rows then break end
    local row = math.floor((k - 1) / per_row)
    local in_row = math.min(per_row, #names - row * per_row)
    local col = (k - 1) % per_row
    local x = X + 33 + math.floor((inner - in_row * SOTR_RANK_PITCH) / 2) + col * SOTR_RANK_PITCH + 3
    local y = fy0 + row * SOTR_RANK_PITCH
    local alive = sotr_rank_alive(name)
    local tip = sotr_faction_title(name) .. "||" .. (alive and "" or "Fallen. ") .. (sel[name] and "On the graph: click to take it off." or "Click to add it to the graph and show it on the left.")
    if sel[name] then sotr_ui_piece(body, id("fs" .. k), "sel", x - 4, y - 4, SOTR_RANK_FLAG + 8, SOTR_RANK_FLAG + 8) end
    local flag = sotr_ui_art(body, "SotR_Rank_F_" .. name .. "#" .. gen, "sotr_flag30_" .. name, x, y, tip, alive and nil or 90)
    if not flag then sotr_ui_piece(body, "SotR_Rank_F_" .. name .. "#" .. gen, "veil", x, y, SOTR_RANK_FLAG, SOTR_RANK_FLAG, tip) end
    if sel[name] then sotr_ui_art(body, id("fd" .. k), "sotr_k_dot" .. sel[name], x + SOTR_RANK_FLAG - 7, y + SOTR_RANK_FLAG - 7) end
  end
  sotr_ui_piece(body, id("hbar"), "hbar", X + 33, Y + 192, W - 66, 19)
  local top = Y + 214
  -- the left: the chosen realm's leader and its places
  local focus = SOTR_RANK_FOCUS or me
  local lx, lw = X + 40, 300
  sotr_ui_piece(body, id("lbg"), "ptile", lx, top, lw, 560)
  sotr_ui_text(body, id("fname"), "head", sotr_faction_title(focus), lx + 14, top + 16, lw - 40, "center")
  sotr_ui_piece(body, id("frule"), "rule", lx + 20, top + 38, 240, 19)
  local py = top + 62
  sotr_ui_piece(body, id("pframe"), "sframe", lx + 46, py, 200, 318)
  local suffix = SOTR_RANK_PORTRAIT[focus]
  local port = suffix and sotr_ui_art(body, id("port"), "sotr_port_" .. suffix, lx + 53, py + 10)
  if not port then
    sotr_ui_piece(body, id("pbg"), "carddark", lx + 53, py + 10, 186, 297)
    pcall(function()
      body:CreateComponent(id("fb"), "UI/new/faction_flags/" .. focus .. "_flag_big")
      local fb = UIComponent(body:Find(id("fb")))
      sotr_move(fb, lx + 82, py + 94)
      pcall(function() fb:SetInteractive(false) end)
    end)
  end
  if not sotr_rank_alive(focus) then sotr_ui_piece(body, id("pveil"), "veil", lx + 53, py + 10, 186, 297) end
  py = py + 330
  sotr_ui_text(body, id("fallen"), "head", sotr_rank_alive(focus) and "Places among the realms" or "Fallen", lx + 14, py, lw - 40, "center")
  py = py + 26
  for k, st in ipairs(SOTR_RANK_STATS) do
    local place = sotr_rank_place(st.key, focus)
    if k % 2 == 1 then sotr_ui_piece(body, id("lb" .. k), "band", lx + 18, py - 2, 252, 21) end
    sotr_ui_text(body, id("ls" .. k), nil, st.name, lx + 24, py, 110, nil, st.tip)
    sotr_ui_text(body, id("lp" .. k), nil, place and ("#" .. place) or "", lx + 134, py, 50, "right", st.tip)
    sotr_ui_text(body, id("lv" .. k), nil, sotr_rank_fmt(sotr_rank_value(st.key, focus)), lx + 190, py, 74, "right", st.tip)
    py = py + 22
  end
  -- the right: the measure's tabs, the graph and its key, the leading realms
  local rx, rw = X + 350, 852
  sotr_ui_piece(body, id("rbg"), "ptile", rx, top, rw, 560)
  for k, st in ipairs(SOTR_RANK_STATS) do
    local tx = rx + 8 + (k - 1) * 140
    local chosen = st.key == stat
    sotr_ui_piece(body, "SotR_Rank_TT_" .. st.key .. "#" .. gen, chosen and "tab" or "tab2", tx, top + 10, 136, 34, st.tip)
    sotr_ui_text(body, "SotR_Rank_TX_" .. st.key .. "#" .. gen, nil, st.name, tx + 12, top + 19, 112, "center", st.tip)
  end
  local gx, gy, gw, gh = rx + 76, top + 64, SOTR_RANK_GW, SOTR_RANK_GH
  local series = SOTR_RANK[stat] or {}
  local turns = SOTR_RANK_TURNS or {}
  local nsamp = #turns
  local vmax = 1
  for _, name in ipairs(SOTR_RANK_SEL or {}) do
    for _, v in ipairs(series[name] or {}) do if v > vmax then vmax = v end end
  end
  -- a round top for the scale
  local mag = 1   -- 0.8.16: by steps, not math.log10
  while mag * 10 <= vmax do mag = mag * 10 end
  local top_v = math.ceil(vmax / mag) * mag
  if top_v < 4 then top_v = 4 end
  for k = 0, 4 do
    local yy = gy + gh - math.floor(gh * k / 4)
    if k == 0 then sotr_ui_piece(body, id("xaxis"), "axis", gx, yy, gw, 2)
    else sotr_ui_piece(body, id("grid" .. k), "grid", gx, yy, gw, 1) end
    sotr_ui_text(body, id("gl" .. k), "small", sotr_rank_fmt(top_v * k / 4), gx - 70, yy - 8, 62, "right")
  end
  sotr_ui_piece(body, id("yaxis"), "axis", gx, gy, 2, gh)
  if nsamp >= 1 then
    sotr_ui_text(body, id("t0"), "small", "Turn " .. tostring(turns[1]), gx - 20, gy + gh + 8, 90)
    if nsamp > 1 then sotr_ui_text(body, id("t1"), "small", "Turn " .. tostring(turns[nsamp]), gx + gw - 70, gy + gh + 8, 90, "right") end
  end
  local pts = sotr_rank_points(nsamp)
  local function px_of(i) return (#pts <= 1) and (gx + gw) or (gx + math.floor((i - 1) * gw / (#pts - 1))) end
  local function py_of(v) return gy + gh - math.floor(math.max(0, math.min(1, v / top_v)) * gh) end
  for s, name in ipairs(SOTR_RANK_SEL or {}) do
    local list = series[name] or {}
    local prev_x, prev_y = nil, nil
    for i, at in ipairs(pts) do
      local x, y = px_of(i), py_of(list[at] or 0)
      if prev_x then   -- 0.8.28: diagonally
        sotr_graph_seg(body, id("g" .. s .. "_" .. i), s, prev_x, prev_y, x, y, (#(SOTR_RANK_SEL or {}) > 6) and 4 or 6)
      end
      prev_x, prev_y = x, y
    end
    -- 0.8.24: one sample: a level line across the chart; a small mark at the end
    if #pts == 1 and prev_x then sotr_rank_run(body, id("f" .. s), s, gx, prev_y - 1, gw, false) end
    if prev_x then
      sotr_ui_art(body, id("e" .. s), "sotr_k_pip" .. s, prev_x - 2, prev_y - 2,
        sotr_faction_title(name) .. "||" .. stat_def.name .. ": " .. sotr_rank_fmt(list[#list] or 0))
    end
  end
  -- the key: one line per realm on the graph
  local kx, ky = gx + gw + 24, gy
  for s, name in ipairs(SOTR_RANK_SEL or {}) do
    sotr_rank_run(body, id("ld" .. s), s, kx - 4, ky + 9, 14, false)   -- 0.8.24: a line, as on the chart
    local label = sotr_faction_title(name) .. (sotr_rank_alive(name) and "" or " (fallen)")
    sotr_ui_text(body, "SotR_Rank_L_" .. name .. "#" .. gen, nil, label, kx + 16, ky, rx + rw - 16 - (kx + 16),
      nil, "Click to show this realm on the left.")
    ky = ky + 24
  end
  if #(SOTR_RANK_SEL or {}) == 0 then
    sotr_ui_para(body, id("nokey"), "ital", "Click the realms' flags above to compare them here.", kx, ky, rx + rw - 16 - kx, 16, 3)
  end
  -- the leading realms in this measure, two columns of seven
  local ty = top + 360
  sotr_ui_text(body, id("thead"), "head", "The leading realms: " .. stat_def.name, rx + 20, ty, rw - 40, "center")
  sotr_ui_piece(body, id("trule"), "rule", rx + 126, ty + 20, 600, 19)
  local order = sotr_rank_order(stat)
  local list = {}
  for k = 1, math.min(13, #order) do table.insert(list, order[k]) end
  local mine_at = nil
  for k, n in ipairs(order) do if n == me then mine_at = k end end
  if mine_at and mine_at > 13 then table.insert(list, me) else
    if order[14] then table.insert(list, order[14]) end
  end
  local cw = 400
  for k, name in ipairs(list) do
    local col, row = math.floor((k - 1) / 7), (k - 1) % 7
    local x, y = rx + 22 + col * (cw + 8), ty + 44 + row * 21
    local place = (name == me and mine_at) or k
    if name == me then sotr_ui_piece(body, id("tb" .. k), "band", x - 4, y - 2, cw, 21) end
    sotr_ui_text(body, id("tp" .. k), nil, tostring(place) .. ".", x, y, 30)
    sotr_ui_art(body, id("tf" .. k), "sotr_flag18_" .. name, x + 30, y)
    sotr_ui_text(body, "SotR_Rank_N_" .. name .. "#" .. gen, nil, sotr_faction_title(name) .. (sotr_rank_alive(name) and "" or " (fallen)"),
      x + 54, y, cw - 150, nil, "Click to show this realm on the left and on the graph.")
    sotr_ui_text(body, id("tv" .. k), nil, sotr_rank_fmt(sotr_rank_value(stat, name)), x + cw - 98, y, 88, "right")
  end
  -- close
  sotr_ui_piece(body, "SotR_Rank_Close#" .. gen, "tab", X + math.floor(W / 2) - 80, Y + H - 40, 160, 34, "Close the rankings.")
  sotr_ui_text(body, "SotR_Rank_CloseT#" .. gen, "head", "Close", X + math.floor(W / 2) - 66, Y + H - 31, 132, "center", "Close the rankings.")
end

function sotr_rank_toggle(name)
  SOTR_RANK_SEL = SOTR_RANK_SEL or {}
  for k, n in ipairs(SOTR_RANK_SEL) do
    if n == name then table.remove(SOTR_RANK_SEL, k); return end
  end
  if #SOTR_RANK_SEL >= 8 then table.remove(SOTR_RANK_SEL, 1) end
  table.insert(SOTR_RANK_SEL, name)
  SOTR_RANK_FOCUS = name
end

-- 0.8.13: the button is part of the game's button bar (added to its layout at
-- launch, beside the Market button), so nothing is placed here any more.
function sotr_rank_button() end

function SotR_Rank_Clicked(context)
  local s = string.gsub(tostring(context.string or ""), "#%d+$", "")
  if s == "SotR_Rank_Button" then
    -- 0.8.14: an error opening the screen is written to the log (0.8.13's
    -- went unseen), and a second click straight after opening (a double
    -- click, or one while the screen is still being drawn) leaves it open
    pcall(SotR_Trace, "rankings button: " .. (SOTR_RANK_OPEN and "open" or "closed") .. (SOTR_RANK_JUST_OPENED and ", just opened" or ""))
    if SOTR_RANK_OPEN then
      if SOTR_RANK_JUST_OPENED then return end
      sotr_rank_close()
    else
      SOTR_RANK_JUST_OPENED = true
      pcall(function() cm:add_time_trigger("sotr_rank_settle", 1.0) end)
      local ok, err = pcall(sotr_rank_open)
      if not ok then
        SOTR_RANK_OPEN = false
        sotr_rank_log("could not open: " .. tostring(err))
      end
    end
    return
  end
  if not SOTR_RANK_OPEN or string.sub(s, 1, 10) ~= "SotR_Rank_" then return end
  local acted = false
  local flag = string.match(s, "^SotR_Rank_F_(.+)$")
  local tabkey = string.match(s, "^SotR_Rank_T[TX]_(.+)$")
  local named = string.match(s, "^SotR_Rank_[LN]_(.+)$")
  if s == "SotR_Rank_Close" or s == "SotR_Rank_CloseT" then sotr_rank_close(); return
  elseif flag then sotr_rank_toggle(flag); acted = true
  elseif tabkey then SOTR_RANK_STAT = tabkey; acted = true
  elseif named then
    SOTR_RANK_FOCUS = named
    local on = false
    for _, n in ipairs(SOTR_RANK_SEL or {}) do if n == named then on = true end end
    if not on then sotr_rank_toggle(named) end
    acted = true
  end
  if acted then pcall(function() cm:add_time_trigger("sotr_rank_redraw", 0.05) end) end
end

function SotR_Rank_Add_Listeners()
  local events = {
    {"ComponentLClickUp", function(context) pcall(SotR_Rank_Clicked, context) end},
    {"TimeTrigger", function(context)
      if context.string == "sotr_rank_redraw" and SOTR_RANK_OPEN then
        local ok, err = pcall(sotr_rank_draw)
        if not ok then sotr_rank_log("draw failed: " .. tostring(err)) end
      elseif context.string == "sotr_rank_button" then
        pcall(sotr_rank_button)
      elseif context.string == "sotr_rank_settle" then
        SOTR_RANK_JUST_OPENED = false
      end
    end},
    {"FactionTurnStart", function(context)
      local ok, human = pcall(function() return context:faction():is_human() end)
      if ok and human then
        pcall(sotr_events_guard, "turn")   -- 0.8.27: listeners attached since start-up
        pcall(sotr_listeners_guard)        -- 0.8.28
        pcall(sotr_guard_install)
        local oks, err = pcall(sotr_rank_sample)
        if not oks then sotr_rank_log("sample failed: " .. tostring(err)) end
        pcall(function() cm:add_time_trigger("sotr_rank_button", 1.0) end)
      end
    end},
    {"FactionTurnEnd", function(context)
      local ok, human = pcall(function() return context:faction():is_human() end)
      if ok and human then pcall(sotr_rank_close) end
    end},
    {"PanelOpenedCampaign", function(context) if SOTR_RANK_OPEN then pcall(sotr_rank_close) end end},
  }
  for _, e in ipairs(events) do
    local ok, err = pcall(function() cm:add_listener("SotR_Rank_" .. e[1], e[1], true, e[2], true) end)
    if not ok then sotr_rank_log("listener " .. e[1] .. " failed: " .. tostring(err)) end
  end
  pcall(function() cm:add_time_trigger("sotr_rank_button", 2.0) end)
end

-- saved: the turns sampled and each measure's series, one realm to an entry
cm:register_saving_game_callback(
  function(context)
    local node_on = {}
    for f, v in pairs(SOTR_NODE_ON or {}) do table.insert(node_on, f .. "=" .. v) end
    cm:save_value("SOTR_NODE_ON", table.concat(node_on, ";"), context)
    cm:save_value("SOTR_RANK_TURNS", table.concat(SOTR_RANK_TURNS, ","), context)
    for _, st in ipairs(SOTR_RANK_STATS) do
      local parts = {}
      for name, list in pairs(SOTR_RANK[st.key] or {}) do table.insert(parts, name .. "=" .. table.concat(list, ",")) end
      cm:save_value("SOTR_RANK_" .. st.key, table.concat(parts, ";"), context)
    end
  end
)
cm:register_loading_game_callback(
  function(context)
    SOTR_NODE_ON = {}
    for entry in string.gmatch(cm:load_value("SOTR_NODE_ON", "", context) or "", "[^;]+") do
      local f, v = string.match(entry, "^([^=]+)=(.*)$")
      if f then SOTR_NODE_ON[f] = v end
    end
    SOTR_RANK_TURNS = {}
    for v in string.gmatch(cm:load_value("SOTR_RANK_TURNS", "", context) or "", "[^,]+") do table.insert(SOTR_RANK_TURNS, tonumber(v)) end
    for _, st in ipairs(SOTR_RANK_STATS) do
      SOTR_RANK[st.key] = {}
      for entry in string.gmatch(cm:load_value("SOTR_RANK_" .. st.key, "", context) or "", "[^;]+") do
        local name, vals = string.match(entry, "^([^=]+)=(.*)$")
        if name then
          local list = {}
          for v in string.gmatch(vals, "[^,]+") do table.insert(list, tonumber(v) or 0) end
          SOTR_RANK[st.key][name] = list
        end
      end
    end
  end
)
'''


def _great_works_lua() -> bytes:
    entries = ",\n".join(f'  ["{key}"] = "{kind}"' for key, kind in sorted(GREAT_WORK_LEVELS.items()))
    return ('''-- State of the Realm v0.3.8: great works, one built per faction.
SOTR_GW_LEVELS = {
''' + entries + '''
};
SOTR_GW_PENDING_TURNS = ''' + str(GW_TURNS + 2) + ''';
SOTR_GW_SEEN = SOTR_GW_SEEN or {};       -- region|kind -> faction that held it when first seen (its builder)
SOTR_GW_PENDING = SOTR_GW_PENDING or {}; -- faction -> turns left on a great work the player has started
SOTR_GW_RESTRICTED = {};                 -- not saved: restrictions are re-applied after a load
SOTR_GW_LOGGED = 0;
SOTR_GW_ROUTE = nil;                     -- which call restricts buildings in this build of the game

local function sotr_gw_log_paths()
  local paths = {}
  local ok, user = pcall(os.getenv, "USER")
  if ok and type(user) == "string" and user ~= "" then
    table.insert(paths, "/Users/" .. user .. "/attila-diag/sotr-check/sotr_great_works_log.txt")
  end
  table.insert(paths, "sotr_great_works_log.txt")
  return paths
end

function sotr_gw_log(text)
  if SOTR_GW_LOGGED >= 300 then return end
  SOTR_GW_LOGGED = SOTR_GW_LOGGED + 1
  pcall(function()
    for _, path in ipairs(sotr_gw_log_paths()) do
      local f = io.open(path, "a")
      if f then f:write(os.date("%H:%M:%S ") .. text .. "\\n"); f:close(); return end
    end
  end)
end

local function sotr_gw_interfaces()
  local found = {}
  local ok, gi = pcall(function() return cm:get_game_interface() end)
  if ok and gi then table.insert(found, {"cm:get_game_interface()", gi}) end
  ok, gi = pcall(function() return scripting.game_interface end)
  if ok and gi then table.insert(found, {"scripting.game_interface", gi}) end
  table.insert(found, {"cm", cm})
  return found
end

-- Finds a call that restricts a building for one faction; failing that, one that
-- restricts it for everyone (used only as a last resort, and logged).
local function sotr_gw_call(level, faction_name, on)
  local names = on and {"add_event_restricted_building_record_for_faction", "add_event_restricted_building_record"}
                    or {"remove_event_restricted_building_record_for_faction", "remove_event_restricted_building_record"}
  if SOTR_GW_ROUTE then
    local route = SOTR_GW_ROUTE
    local fn = route.target[names[route.which]]
    if route.which == 1 then return pcall(fn, route.target, level, faction_name) end
    return pcall(fn, route.target, level)
  end
  local errors = {}
  for which, name in ipairs(names) do
    if which == 2 then break end -- the faction-less call would also block the AI; do not use it
    for _, pair in ipairs(sotr_gw_interfaces()) do
      local label, target = pair[1], pair[2]
      local okget, fn = pcall(function() return target[name] end)
      if okget and type(fn) == "function" then
        local ok, err = pcall(fn, target, level, faction_name)
        if ok then
          SOTR_GW_ROUTE = {target = target, which = which}
          sotr_gw_log("restriction works through " .. label .. ":" .. name)
          return true
        end
        table.insert(errors, label .. ":" .. name .. " -> " .. tostring(err))
      else
        table.insert(errors, label .. ":" .. name .. " missing (" .. type(fn) .. ")")
      end
    end
  end
  return false, table.concat(errors, " | ")
end

local function sotr_gw_restrict(faction_name, on)
  if SOTR_GW_RESTRICTED[faction_name] == on then return end
  local okh, human = pcall(function() return cm:model():world():faction_by_key(faction_name):is_human() end)
  local changed, failed, first_error = sotr_block(faction_name, "gw", on and SOTR_GW_LEVELS or nil, okh and human)
  local okl, local_name = pcall(function() return cm:get_local_faction() end)
  if failed > 0 or (okl and local_name == faction_name) then
    sotr_gw_log((on and "restrict " or "release ") .. faction_name .. ": " .. changed .. " calls, " .. failed .. " failed"
                .. (first_error and (" first error: " .. tostring(first_error)) or ""))
  end
  SOTR_GW_RESTRICTED[faction_name] = on
end

local function sotr_gw_is_human(faction)
  local ok, human = pcall(function() return faction:is_human() end)
  return ok and human
end

-- A faction is blocked while it holds a great work it built itself, or while
-- the player has one under construction.
function SotR_Great_Works_Turn(faction)
  pcall(SotR_Trace, "great works turn: " .. tostring(faction:name()))
  local faction_name = faction:name()
  local own, found = false, 0
  local regions = faction:region_list()
  for i = 0, regions:num_items() - 1 do
    local region = regions:item_at(i)
    local ok, buildings = pcall(function() return region:garrison_residence():buildings() end)
    if ok and buildings then
      for j = 0, buildings:num_items() - 1 do
        local kind = SOTR_GW_LEVELS[buildings:item_at(j):name()]
        if kind then
          found = found + 1
          local seen_key = region:name() .. "|" .. kind
          if SOTR_GW_SEEN[seen_key] == nil then SOTR_GW_SEEN[seen_key] = faction_name end
          if SOTR_GW_SEEN[seen_key] == faction_name then own = true end
        end
      end
    end
  end
  if SOTR_GW_FRESH then SOTR_GW_FRESH[faction_name] = nil end
  local pending = SOTR_GW_PENDING[faction_name]
  if own then pending = nil elseif pending then pending = pending - 1; if pending <= 0 then pending = nil end end
  SOTR_GW_PENDING[faction_name] = pending
  local okl, local_name = pcall(function() return cm:get_local_faction() end)
  if sotr_gw_is_human(faction) or (okl and local_name == faction_name) then
    sotr_gw_log("turn " .. faction_name .. ": " .. found .. " great works held, own=" .. tostring(own)
                .. ", pending=" .. tostring(pending))
  end
  sotr_gw_restrict(faction_name, own or pending ~= nil)
end

SOTR_GW_CLICKS = {}   -- the last few interface components the player clicked, newest last
SOTR_GW_TESTED = false

local function sotr_gw_context_methods(context)
  local names = {}
  pcall(function()
    local mt = getmetatable(context)
    local index = mt and (type(mt.__index) == "table" and mt.__index or mt)
    if type(index) == "table" then
      for k, _ in pairs(index) do table.insert(names, tostring(k)) end
    end
  end)
  table.sort(names)
  return table.concat(names, ",")
end

local function sotr_gw_probe(context, label)
  local found = {}
  local probes = {
    {"string", function() return context.string end},
    {"building()", function() return context:building() end},
    {"building():name()", function() return context:building():name() end},
    {"building_level()", function() return context:building_level() end},
    {"building_key()", function() return context:building_key() end},
    {"garrison_residence():region():name()", function() return context:garrison_residence():region():name() end},
  }
  for _, p in ipairs(probes) do
    local ok, value = pcall(p[2])
    if ok and value ~= nil then table.insert(found, p[1] .. "=" .. tostring(value)) end
  end
  sotr_gw_log(label .. " fired: " .. (#found > 0 and table.concat(found, ", ") or "no building readable")
              .. "; methods: " .. sotr_gw_context_methods(context)
              .. "; recent clicks: " .. table.concat(SOTR_GW_CLICKS, " "))
end

-- A great work's key inside a clicked component's name, if any.
local function sotr_gw_level_in(text)
  if type(text) ~= "string" then return nil end
  if SOTR_GW_LEVELS[text] then return text end
  local key = string.match(text, "(sotr_gw_[%w_]+)")
  while key do
    if SOTR_GW_LEVELS[key] then return key end
    key = string.match(key, "^(.*)_[^_]*$")
  end
  return nil
end

local function sotr_gw_issued_level(context)
  local tries = {
    function() return context:building() end,
    function() return context:building():name() end,
    function() return context:building_level() end,
    function() return context:building_key() end,
  }
  for _, try in ipairs(tries) do
    local ok, value = pcall(try)
    if ok and type(value) == "string" and SOTR_GW_LEVELS[value] then return value end
  end
  for i = #SOTR_GW_CLICKS, 1, -1 do
    local level = sotr_gw_level_in(SOTR_GW_CLICKS[i])
    if level then return level end
  end
  return nil
end

local function sotr_gw_issuing_faction(context)
  local tries = {
    function() return context:garrison_residence():faction():name() end,
    function() return context:faction():name() end,
    function() return context:garrison_residence():region():owning_faction():name() end,
    function() return cm:get_local_faction() end,
  }
  for _, try in ipairs(tries) do
    local ok, value = pcall(try)
    if ok and type(value) == "string" then return value end
  end
  return nil
end

-- Checks once whether the game accepts the restriction call, and logs the answer.
local function sotr_gw_self_test()
  if SOTR_GW_TESTED then return end
  SOTR_GW_TESTED = true
  local ok_name, faction_name = pcall(function() return cm:get_local_faction() end)
  if not ok_name or type(faction_name) ~= "string" then sotr_gw_log("self-test: no local faction"); return end
  local level = next(SOTR_GW_LEVELS)
  local ok, err = sotr_gw_call(level, faction_name, true)
  sotr_gw_log("self-test restrict " .. level .. " for " .. faction_name .. ": " .. tostring(ok) .. " " .. tostring(err or ""))
  if ok and not SOTR_GW_RESTRICTED[faction_name] then
    local ok2, err2 = sotr_gw_call(level, faction_name, false)
    sotr_gw_log("self-test release: " .. tostring(ok2) .. " " .. tostring(err2 or ""))
  end
end

SOTR_GW_PAID = {}        -- faction -> what its pending great work cost, to recognise the refund on cancelling
SOTR_GW_CLICK_TREASURY = nil

local function sotr_gw_treasury(faction_name)
  local ok, value = pcall(function() return cm:model():world():faction_by_key(faction_name):treasury() end)
  if ok and type(value) == "number" then return value end
  return nil
end

SOTR_GW_BASE = {}        -- faction -> lowest treasury since it paid for its pending great work

-- Cancelling a construction fires no event, but it refunds the cost. While a
-- great work is pending, compare the treasury with the lowest it has been since
-- paying: a rise of the whole cost is the refund.
-- The baseline is taken again at the first check of each turn and after a
-- load, so a turn's income is never mistaken for a refund; and a refund must
-- match the great work's cost within 5%.
SOTR_GW_FRESH = {}   -- faction -> baseline taken this turn (not saved)

local function sotr_gw_check_refund(faction_name, label)
  local paid, base = SOTR_GW_PAID[faction_name], SOTR_GW_BASE[faction_name]
  local now = sotr_gw_treasury(faction_name)
  if not paid or not now then return end
  if not SOTR_GW_FRESH[faction_name] or not base or now < base then
    SOTR_GW_BASE[faction_name] = now
    SOTR_GW_FRESH[faction_name] = true
    SOTR_GW_FRESH[faction_name] = true
    return
  end
  local rise = now - base
  if rise >= paid * 0.95 and rise <= paid * 1.05 then
    sotr_gw_log("great work cancelled by " .. faction_name .. " (refund " .. (now - base) .. ", seen on " .. label .. "); limit lifted")
    SOTR_GW_PENDING[faction_name] = nil
    SOTR_GW_PAID[faction_name] = nil
    SOTR_GW_BASE[faction_name] = nil
    SOTR_GW_RESTRICTED[faction_name] = nil
    sotr_gw_restrict(faction_name, false)
  end
end

local function sotr_gw_watch_cancel(faction_name)
  sotr_gw_check_refund(faction_name, "click")
  pcall(function() cm:callback(function() pcall(sotr_gw_check_refund, faction_name, "callback") end, 0.5) end)
end

function SotR_Great_Works_Turn_End(context)
  local faction_name = context:faction():name()
  if SOTR_GW_PENDING[faction_name] then sotr_gw_check_refund(faction_name, "turn end") end
end

function SotR_Great_Works_Clicked(context)
  local ok, id = pcall(function() return context.string end)
  if not ok or type(id) ~= "string" then return end
  table.insert(SOTR_GW_CLICKS, id)
  while #SOTR_GW_CLICKS > 6 do table.remove(SOTR_GW_CLICKS, 1) end
  local okl, local_name = pcall(function() return cm:get_local_faction() end)
  if okl and type(local_name) == "string" then
    SOTR_GW_CLICK_TREASURY = sotr_gw_treasury(local_name)
    if SOTR_GW_PENDING[local_name] then sotr_gw_watch_cancel(local_name) end
  end
  if sotr_gw_level_in(id) then sotr_gw_log("clicked great work: " .. id) end
end

function SotR_Great_Works_Issued(context, label)
  sotr_gw_self_test()
  sotr_gw_probe(context, label)
  local level = sotr_gw_issued_level(context)
  SOTR_GW_CLICKS = {}
  if not level then return end
  local faction_name = sotr_gw_issuing_faction(context)
  sotr_gw_log("great work started: " .. level .. " by " .. tostring(faction_name))
  if faction_name then
    SOTR_GW_PENDING[faction_name] = SOTR_GW_PENDING_TURNS
    local now = sotr_gw_treasury(faction_name)
    if now and SOTR_GW_CLICK_TREASURY and SOTR_GW_CLICK_TREASURY > now then
      SOTR_GW_PAID[faction_name] = SOTR_GW_CLICK_TREASURY - now
    end
    SOTR_GW_BASE[faction_name] = now
    sotr_gw_log("paid " .. tostring(SOTR_GW_PAID[faction_name]))
    SOTR_GW_RESTRICTED[faction_name] = nil
    sotr_gw_restrict(faction_name, true)
  end
end

function SotR_Great_Works_Add_Listeners()
  sotr_gw_log("great works script loaded (v0.3.8); " .. #sotr_gw_interfaces() .. " game interfaces found")
  local events = {
    {"BuildingConstructionIssuedByPlayer", function(context) pcall(SotR_Great_Works_Issued, context, "BuildingConstructionIssuedByPlayer") end},
    {"ComponentLClickUp", function(context) pcall(SotR_Great_Works_Clicked, context) end},
    {"ComponentLClickDown", function(context) pcall(SotR_Great_Works_Clicked, context) end},
    {"FactionTurnEnd", function(context) pcall(SotR_Great_Works_Turn_End, context) end},
    {"ComponentMouseOn", function(context)
      local okl, local_name = pcall(function() return cm:get_local_faction() end)
      if okl and SOTR_GW_PENDING[local_name] then pcall(sotr_gw_check_refund, local_name, "mouse") end
    end},
  }
  for _, e in ipairs(events) do
    local ok, err = pcall(function() cm:add_listener("SotR_GreatWorks_" .. e[1], e[1], true, e[2], true) end)
    if not ok then sotr_gw_log("listener " .. e[1] .. " failed: " .. tostring(err)) end
  end
end

local function sotr_gw_pack(map)
  local parts = {}
  for k, v in pairs(map) do table.insert(parts, k .. "=" .. tostring(v)) end
  return table.concat(parts, ";")
end

SOTR_PACK = sotr_gw_pack   -- 0.8.15: for the trade and prosperity module
local function sotr_gw_unpack(text, map, numeric)
  for k, v in string.gmatch(text, "([^;=]+)=([^;]+)") do map[k] = numeric and tonumber(v) or v end
end
SOTR_UNPACK = sotr_gw_unpack

cm:register_saving_game_callback(
  function(context)
    cm:save_value("SOTR_GW_SEEN", sotr_gw_pack(SOTR_GW_SEEN), context)
    cm:save_value("SOTR_GW_PENDING", sotr_gw_pack(SOTR_GW_PENDING), context)
    cm:save_value("SOTR_GW_PAID", sotr_gw_pack(SOTR_GW_PAID), context)
    cm:save_value("SOTR_GW_BASE", sotr_gw_pack(SOTR_GW_BASE), context)
  end
)

cm:register_loading_game_callback(
  function(context)
    sotr_gw_unpack(cm:load_value("SOTR_GW_SEEN", "", context), SOTR_GW_SEEN, false)
    sotr_gw_unpack(cm:load_value("SOTR_GW_PENDING", "", context), SOTR_GW_PENDING, true)
    sotr_gw_unpack(cm:load_value("SOTR_GW_PAID", "", context), SOTR_GW_PAID, true)
    sotr_gw_unpack(cm:load_value("SOTR_GW_BASE", "", context), SOTR_GW_BASE, true)
  end
)

-- State of the Realm v0.4.0: the goods model.
-- Production and building use come from the game's own tables (generated
-- below); settlements consume staples by tier. Each round the script sums
-- every faction's balance, estimates imports from trading partners, moves one
-- world price per good with supply and demand, pays each faction the price
-- difference on its surplus, and hides from the player buildings that need a
-- good in deficit.
--[[SOTR_GOODS_DATA]]
SOTR_PRICE = SOTR_PRICE or {}
SOTR_GOODS_SCALE = SOTR_GOODS_SCALE or {}   -- good -> basket scale (saved); unused while calibration is off
SOTR_GOODS_CALIBRATE = false                -- off: the agreed per-tier demand is meant as written
SOTR_GOODS = {}
SOTR_GOODS_ROUND = -1
SOTR_GOODS_LOGGED = 0
SOTR_GOODS_PAY_FAILED = false
-- Watch-only until demand and imports are modelled for every good: in play
-- (0.4.4), goods with no modelled use fell to the price floor and the payout
-- cost producers thousands a turn, and imports the engine provides were missed,
-- so the surplus rule hid buildings the engine still allows.
SOTR_GOODS_PAYOUT = false
SOTR_GOODS_ENFORCE = false
SOTR_GOODS_NEEDS = {}
for level, uses in pairs(SOTR_GOODS_USE) do
  for good, _ in pairs(uses) do
    SOTR_GOODS_NEEDS[good] = SOTR_GOODS_NEEDS[good] or {}
    SOTR_GOODS_NEEDS[good][level] = true
  end
end

local function sotr_goods_path(name)
  local ok, user = pcall(os.getenv, "USER")
  if ok and type(user) == "string" and user ~= "" then
    return {"/Users/" .. user .. "/attila-diag/sotr-check/" .. name, name}
  end
  return {name}
end

-- 0.8.8: a trace of what State of the Realm does, step by step, in
-- sotr_trace.txt (started afresh each time the game starts): after a crash
-- its last lines show what the script was doing.
SOTR_TRACE_N = 0
function SotR_Trace(text)
  if SOTR_TRACE_N >= 40000 then return end
  SOTR_TRACE_N = SOTR_TRACE_N + 1
  pcall(function()
    for _, path in ipairs(sotr_goods_path("sotr_trace.txt")) do
      local f = io.open(path, SOTR_TRACE_N == 1 and "w" or "a")
      if f then f:write(os.date("%H:%M:%S ") .. text .. "\\n"); f:close(); return end
    end
  end)
end

function sotr_goods_log(text)
  if SOTR_GOODS_LOGGED >= 400 then return end
  SOTR_GOODS_LOGGED = SOTR_GOODS_LOGGED + 1
  pcall(function()
    for _, path in ipairs(sotr_goods_path("sotr_goods_log.txt")) do
      local f = io.open(path, "a")
      if f then f:write(os.date("%H:%M:%S ") .. text .. "\\n"); f:close(); return end
    end
  end)
end

SOTR_GOODS_WRITE = nil   -- 0.8.15: set just below, for the trade and prosperity module
local function sotr_goods_write(name, text)
  pcall(function()
    for _, path in ipairs(sotr_goods_path(name)) do
      local f = io.open(path, "w")
      if f then f:write(text); f:close(); return end
    end
  end)
end

SOTR_GOODS_WRITE = sotr_goods_write
local function sotr_add(t, good, n) t[good] = (t[good] or 0) + n end

-- Every building level a faction could have hidden for any reason, so that
-- restrictions still held by the game after a load can be released.
SOTR_BLOCKS = {}    -- faction -> reason -> set of levels
SOTR_APPLIED = {}   -- faction -> set of levels hidden now (not saved)

function sotr_block(faction_name, reason, levels, human)
  SOTR_BLOCKS[faction_name] = SOTR_BLOCKS[faction_name] or {}
  SOTR_BLOCKS[faction_name][reason] = levels
  local want = {}
  for _, set in pairs(SOTR_BLOCKS[faction_name]) do
    for level, _ in pairs(set) do want[level] = true end
  end
  local have = SOTR_APPLIED[faction_name]
  local changed, failed, first_error = 0, 0, nil
  local function call(level, on)
    local ok, err = sotr_gw_call(level, faction_name, on)
    changed = changed + 1
    if not ok then failed = failed + 1; first_error = first_error or err end
  end
  if have == nil then
    have = {}
    for level, _ in pairs(SOTR_GW_LEVELS) do if not want[level] then call(level, false) end end
    if human then
      for level, _ in pairs(SOTR_GOODS_USE) do
        if not want[level] and not SOTR_GW_LEVELS[level] then call(level, false) end
      end
    end
  end
  for level, _ in pairs(want) do if not have[level] then call(level, true) end end
  for level, _ in pairs(have) do if not want[level] then call(level, false) end end
  SOTR_APPLIED[faction_name] = want
  return changed, failed, first_error
end

-- Internal supply lines (0.4.24): a province's goods reach the realm only while
-- its link holds. The link is cut while the settlement is under siege, while an
-- enemy army raids in the region, or while its port is blockaded (where the
-- game tells scripts so); the province's production is then lost to the realm
-- until the link is restored. Its own need still counts.
SOTR_SUPPLY_CUTS = {}
SOTR_SUPPLY_PROBED = false

local function sotr_has(obj, name)
  local ok, v = pcall(function() return obj[name] end)
  return ok and v ~= nil
end

local function sotr_supply_probe(list)
  if SOTR_SUPPLY_PROBED then return end
  SOTR_SUPPLY_PROBED = true
  local notes = {}
  pcall(function()
    for i = 0, list:num_items() - 1 do
      local f = list:item_at(i)
      if f:region_list():num_items() > 0 and f:military_force_list():num_items() > 0 then
        local region = f:region_list():item_at(0)
        local gr = region:garrison_residence()
        local mf = f:military_force_list():item_at(0)
        for _, pair in ipairs({{"garrison", gr, {"is_under_siege", "is_blockaded", "is_settlement_port_blockaded", "is_port_blockaded", "has_port"}},
                               {"region", region, {"is_blockaded", "is_port_blockaded", "is_being_raided", "is_raided", "owning_faction"}},
                               {"force", mf, {"active_stance", "general_character", "has_general", "is_army", "is_navy"}}}) do
          local has, lacks = {}, {}
          for _, m in ipairs(pair[3]) do table.insert(sotr_has(pair[2], m) and has or lacks, m) end
          table.insert(notes, pair[1] .. " has " .. table.concat(has, ",") .. "; lacks " .. table.concat(lacks, ","))
        end
        return
      end
    end
  end)
  sotr_goods_log("supply lines probe: " .. table.concat(notes, " | "))
end

-- Which regions are cut off this round, and why.
function sotr_supply_cuts(list)
  local cuts = {}
  pcall(sotr_supply_probe, list)
  for i = 0, list:num_items() - 1 do
    local f = list:item_at(i)
    pcall(function()
      local regions = f:region_list()
      for k = 0, regions:num_items() - 1 do
        local region = regions:item_at(k)
        local gr = region:garrison_residence()
        local oks, sieged = pcall(function() return gr:is_under_siege() end)
        if oks and sieged then cuts[region:name()] = "under siege" end
        for _, m in ipairs({"is_blockaded", "is_settlement_port_blockaded", "is_port_blockaded"}) do
          local okb, blocked = pcall(function() return gr[m](gr) end)
          if okb and blocked == true and not cuts[region:name()] then cuts[region:name()] = "port blockaded" end
        end
      end
    end)
    pcall(function()
      local forces = f:military_force_list()
      for k = 0, forces:num_items() - 1 do
        local mf = forces:item_at(k)
        local okst, stance = pcall(function() return mf:active_stance() end)
        if okst and type(stance) == "string" and string.find(stance, "RAID") then
          local okr, region = pcall(function() return mf:general_character():region() end)
          if okr and region then
            local oko, owner = pcall(function() return region:owning_faction():name() end)
            if oko and owner ~= f:name() and not cuts[region:name()] then cuts[region:name()] = "raided" end
          end
        end
      end
    end)
  end
  return cuts
end

function sotr_region_title(key)
  local names = REGIONS_NAMES_LOCALISATION
  if type(names) == "table" and type(names[key]) == "string" and names[key] ~= "" then return names[key] end
  return (string.gsub(string.gsub(key, "^[a-z]+_reg_", ""), "_", " "))
end

-- Off-map trade (0.7.4): trade nodes at the edges of the map, marked on the
-- map where the game allows. A merchant within reach of a node trades with the
-- lands beyond it. Each node's goods a turn are shared among the merchants
-- there, cost half the world price, and are bought whatever the realm already
-- has. y grows northward, x eastward. The points are first guesses, to be
-- moved once tested: the goods log records where merchants stand.
SOTR_NODES = {
  -- 0.7.8: one good per node, as in Empire, at the edges of the map. x, y are
  -- the game's logical map positions (y grows northward); anchors are nearby
  -- towns, used to place the map markers.
  -- 0.8.30: every node yields 30 of its good a turn (20 to 30 before)
  {key = "sudan_gold", name = "Sub-Saharan gold", where = "the Sahara south of Ghadames and Germa",
   x = 305, y = 160, anchors = {"att_reg_phazania_garama", "att_reg_phazania_cydamus"}, goods = {res_sotr_gold = 30}},
  {key = "taghaza_salt", name = "Saharan salt", where = "the desert south of Marrakesh",
   x = 45, y = 200, anchors = {"att_reg_mauretania_tamousiga"}, goods = {res_att_salt = 30}},
  -- 0.8.20: inland, on the Sahara road to Mali (was at sea off the coast south of
  -- Marrakesh). 0.8.24: 25 south of Dimmidi (45 was out of every merchant's reach)
  {key = "mali_gold", name = "Gold of Mali", where = "the Sahara, on the gold road to Mali",
   x = 188, y = 206, off = {dx = 0, dy = -25}, anchors = {"att_reg_phazania_dimmidi"}, goods = {res_sotr_gold = 30}},
  -- 0.8.20: opened only to realms with an Explorers' Guild of this tier
  -- 0.8.24: the sea nodes lie 12 to 15 off their port, so a merchant in the
  -- port is within reach (a merchant cannot go to sea; 0.8.20 put them 45 to
  -- 100 out)
  {key = "indies_silk", name = "Silk of the Indies", where = "the sea off Hormuz, on the route to the Indies",
   x = 859, y = 164, off = {dx = 0, dy = -12}, anchors = {"att_reg_makran_harmosia"}, goods = {res_rom_textiles = 30}, explorers = 2},
  {key = "guinea_pepper", name = "Guinea coast pepper", where = "the Atlantic off Mogador, on the route to the Guinea coast",
   x = 10, y = 208, off = {dx = -12, dy = -8}, anchors = {"att_reg_mauretania_tamousiga"}, goods = {res_att_spices = 30}, explorers = 3},
  {key = "caribbean_sugar", name = "Caribbean sugar", where = "the Atlantic off Lisbon, bound for the New World",
   x = 15, y = 320, off = {dx = -12, dy = 0}, anchors = {"att_reg_lusitania_olisipo"}, goods = {res_mk_sugar = 30}, explorers = 4},
  {key = "new_world_silver", name = "New World silver", where = "the Atlantic off Galicia, bound for the New World",
   x = 37, y = 398, off = {dx = -12, dy = 0}, anchors = {"att_reg_gallaecia_brigantium"}, goods = {res_mk_silver = 30}, explorers = 4},
  {key = "fezzan_slaves", name = "Fezzan slave road", where = "the desert south-east of Germa",
   x = 350, y = 160, anchors = {"att_reg_phazania_garama"}, goods = {res_att_slaves = 30}},
  {key = "nubia_gold", name = "Nubian gold", where = "the Nile beyond Dongola",
   x = 560, y = 90, anchors = {"att_reg_aethiopia_pachoras"}, goods = {res_sotr_gold = 30}},
  {key = "abyssinia_ivory", name = "Ivory of the Blue Nile", where = "the Nile at the southern edge of the map",
   x = 610, y = 35, anchors = {"att_reg_aethiopia_aksum"}, goods = {res_sotr_ivory = 30}},
  {key = "zanj_ivory", name = "Zanj coast ivory", where = "the sea beyond the tip of the Horn of Africa",
   x = 825, y = 32, anchors = {"att_reg_arabia_felix_eudaemon"}, goods = {res_sotr_ivory = 30}},
  {key = "zanj_slaves", name = "Zanj slaves", where = "the Gulf of Aden off the Horn of Africa",
   x = 760, y = 38, anchors = {"att_reg_arabia_felix_eudaemon"}, goods = {res_att_slaves = 30}},
  {key = "socotra_incense", name = "Socotra incense", where = "the sea east of Aden",
   x = 800, y = 55, anchors = {"att_reg_arabia_felix_eudaemon"}, goods = {res_sotr_incense = 30}},
  {key = "malabar_spices", name = "Malabar pepper", where = "the Arabian Sea at the eastern edge",
   x = 915, y = 110, anchors = {"att_reg_makran_harmosia"}, goods = {res_att_spices = 30}},
  {key = "gujarat_cotton", name = "Gujarat cotton", where = "the sea off Makran at the eastern edge",
   x = 920, y = 160, anchors = {"att_reg_makran_harmosia"}, goods = {res_sotr_cotton = 30}},
  {key = "silk_road", name = "Silk Road", where = "the eastern edge beyond Merv",
   x = 926, y = 338, anchors = {"att_reg_khwarasan_merv", "att_reg_khwarasan_harey"}, goods = {res_rom_textiles = 30}},
  {key = "steppe_horses", name = "Steppe horses", where = "the eastern steppe beyond the Volga",
   x = 898, y = 475, anchors = {"att_reg_scythia_ra"}, goods = {res_sotr_horses = 30}},
  -- 0.8.12: moved west out of the Urals (860,625 was in the mountains), with a wider reach
  {key = "fur_road", name = "Fur road", where = "the Kama east of Bilyar, below the Urals",
   x = 838, y = 610, reach = 32, anchors = {"att_reg_scythia_bolghar"}, goods = {res_rom_leather = 30}},
  {key = "volga_wax", name = "Volga wax and honey", where = "the foot of the Urals south-east of Bilyar",
   x = 855, y = 590, anchors = {"att_reg_scythia_bolghar"}, goods = {res_att_gems = 30}},
}
SOTR_NODE_REACH, SOTR_NODE_DISCOUNT = 20, 0.5
SOTR_NODE_BY_KEY = {}
for _, nd in ipairs(SOTR_NODES) do SOTR_NODE_BY_KEY[nd.key] = nd end

-- 0.8.30: Caravan Master. Each merchant's turns at trade nodes are counted
-- (saved, by command queue index), once a round. After 6, 15 and 30 he is
-- Caravan Master I, II and III and brings 10%, 20% and 30% more of a node's
-- goods. The turns need not run together or be at one node, and he keeps the
-- title wherever he goes. The game gives scripts no way to give a merchant
-- experience, so the title is the script's own.
SOTR_CARAVAN = SOTR_CARAVAN or {}       -- cqi -> {n = turns at nodes, t = last round counted, s = last round seen}
SOTR_CARAVAN_NEWS = SOTR_CARAVAN_NEWS or {}   -- faction -> titles reached, for the player's turn
SOTR_CARAVAN_LEVELS = {6, 15, 30}   -- 1.0.1: was 3, 6 and 10 (titles came too quickly)
SOTR_CARAVAN_BONUS = 0.1
SOTR_CARAVAN_NAMES = {"Caravan Master I", "Caravan Master II", "Caravan Master III"}
function sotr_caravan_level(cqi)
  local rec = cqi and SOTR_CARAVAN[cqi]
  local n = (rec and rec.n) or 0
  local lvl = 0
  for i, need in ipairs(SOTR_CARAVAN_LEVELS) do if n >= need then lvl = i end end
  return lvl, n
end

function sotr_caravan_count(info, fname, human)
  local cqi = info.cqi
  local turn = SOTR_CARAVAN_TURN
  if not cqi or not turn then return end
  local rec = SOTR_CARAVAN[cqi]
  if info.kind == "node" and SOTR_CARAVAN_COUNTING then
    local before = sotr_caravan_level(cqi)
    rec = rec or {n = 0, t = -1, s = turn}
    if rec.t ~= turn then rec.n = rec.n + 1; rec.t = turn end
    SOTR_CARAVAN[cqi] = rec
    local after = sotr_caravan_level(cqi)
    if human and after > before then
      SOTR_CARAVAN_NEWS[fname] = SOTR_CARAVAN_NEWS[fname] or {}
      table.insert(SOTR_CARAVAN_NEWS[fname], after)
      sotr_goods_log(string.format("merchant %s: %s after %d turns at trade nodes", tostring(cqi), SOTR_CARAVAN_NAMES[after], rec.n))
    end
  end
  if rec then rec.s = turn end
  info.caravan, info.caravan_turns = sotr_caravan_level(cqi)
end

-- The title's words for a merchant's tooltip.
function sotr_caravan_words(lvl, n)
  lvl, n = lvl or 0, n or 0
  local nxt = SOTR_CARAVAN_LEVELS[lvl + 1]
  local now = lvl > 0 and string.format("%s: %d%% more of a node's goods.", SOTR_CARAVAN_NAMES[lvl], math.floor(lvl * SOTR_CARAVAN_BONUS * 100 + 0.5))
    or "Not yet a Caravan Master."
  local later = nxt and string.format(" %d more turn%s at trade nodes for %s.", nxt - n, nxt - n == 1 and "" or "s", SOTR_CARAVAN_NAMES[lvl + 1]) or ""
  return string.format("Turns at trade nodes: %d. %s%s", n, now, later)
end

-- The player's merchants' new titles, at the player's turn.
function sotr_caravan_news(fname)
  local list = SOTR_CARAVAN_NEWS[fname]
  if not list then return end
  SOTR_CARAVAN_NEWS[fname] = nil
  for _, lvl in ipairs(list) do
    pcall(function()
      cm:show_message_event(fname, "message_event_text_text_sotr_caravan_title", "message_event_text_text_sotr_caravan_" .. lvl,
        "message_event_text_text_sotr_caravan_" .. lvl .. "_secondary", true, 936)
    end)
  end
end

-- Marks the nodes on the map (not kept in a save, so done each session).
-- 0.7.9: the markers show only while one of the player's merchants is
-- selected, so the map's edges are not lined with arrows the rest of the time.
function sotr_node_markers_hide()
  if not SOTR_NODE_SHOWN then return end
  SOTR_NODE_SHOWN = false
  pcall(SotR_Trace, "trade node markers removed (" .. tostring(SOTR_NODE_HOW) .. ")")
  -- 0.8.9: each marker is removed once, through the call that placed it
  -- (0.7.9 to 0.8.8 removed each twice, through both calls)
  for _, nd in ipairs(SOTR_NODES) do
    if SOTR_NODE_HOW == "game_interface:add_marker" then
      pcall(function() scripting.game_interface:remove_marker("sotr_node_" .. nd.key) end)
    else
      pcall(function() cm:remove_marker("sotr_node_" .. nd.key) end)
    end
  end
end

function sotr_node_markers()
  if SOTR_NODE_SHOWN then return end
  SOTR_NODE_SHOWN = true
  -- Markers take display coordinates, not the logical ones the script reads
  -- (0.7.6's markers sat about half as far again from the map's corner). Fit
  -- display = a * logical + b on each axis from the anchor towns.
  local pts = {}
  for _, list in pairs(SOTR_NODE_POS or {}) do
    for _, a in ipairs(list) do if a.dx then table.insert(pts, a) end end
  end
  local function fit(lk, dk)
    local n, sl, sd, sll, sld = 0, 0, 0, 0, 0
    for _, p in ipairs(pts) do
      n = n + 1; sl = sl + p[lk]; sd = sd + p[dk]; sll = sll + p[lk] * p[lk]; sld = sld + p[lk] * p[dk]
    end
    if n < 2 or (n * sll - sl * sl) == 0 then return nil end
    local a = (n * sld - sl * sd) / (n * sll - sl * sl)
    return a, (sd - a * sl) / n
  end
  local ax, bx = fit("x", "dx")
  local ay, by = fit("y", "dy")
  if ax and ay then
    sotr_goods_log(string.format("trade nodes: display = logical x %.3f %+.1f, y %.3f %+.1f (from %d towns)", ax, bx, ay, by, #pts))
  else
    ax, bx, ay, by = 1, 0, 1, 0
    sotr_goods_log("trade nodes: no display positions from the towns; markers placed at logical positions")
  end
  local made, how = 0, "none"
  -- 0.7.10: the engine has a few kinds of marker and no custom icons; until one
  -- is chosen, the nodes cycle through the kinds so each can be seen in play.
  local kinds = SOTR_NODE_MARKER_KINDS or {"move_to_vfx", "select_vfx", "look_at_vfx", "objective_vfx", "pointer"}
  local tries = {
    {"cm:add_marker", function(k, t, x, y) cm:add_marker(k, t, x, y, 1) end},
    {"game_interface:add_marker", function(k, t, x, y) scripting.game_interface:add_marker(k, t, x, y, 1) end},
  }
  local used = {}
  for _, t in ipairs(tries) do
    local ok_all = true
    local me = nil
    pcall(function() me = cm:get_local_faction() end)
    for i, nd in ipairs(SOTR_NODES) do
      if sotr_node_open(nd, me) then   -- 0.8.20: only the nodes the realm can trade at
      local kind = kinds[(i - 1) % #kinds + 1]
      local ok, err = pcall(t[2], "sotr_node_" .. nd.key, kind, ax * nd.x + bx, ay * nd.y + by)
      if not ok and kind ~= "move_to_vfx" then
        kind = "move_to_vfx"
        ok, err = pcall(t[2], "sotr_node_" .. nd.key, kind, ax * nd.x + bx, ay * nd.y + by)
      end
      if ok then made = made + 1; table.insert(used, nd.name .. "=" .. kind)
      else ok_all = false; sotr_goods_log("trade node marker via " .. t[1] .. " failed: " .. tostring(err)); break end
      end
    end
    if ok_all then how = t[1]; break end
  end
  SOTR_NODE_HOW = how
  pcall(SotR_Trace, "trade node markers placed (" .. tostring(how) .. ")")
  if not SOTR_NODE_KINDS_LOGGED then
    SOTR_NODE_KINDS_LOGGED = true
    sotr_goods_log("trade node markers: " .. table.concat(used, ", "))
  end
  sotr_goods_log(string.format("trade nodes: %d marked on the map (%s)", made, how))
end

-- 0.8.20: whether a realm's merchants can trade at a node (an Explorers'
-- Guild's nodes only for a realm with one of that tier)
function sotr_node_open(nd, fname)
  if not nd.explorers then return true end
  if not fname then return false end
  local ok, tier = pcall(sotr_chain_tier, fname, "guild_explorers")
  return ok and (tonumber(tier) or 0) >= nd.explorers
end

function sotr_node_anchors()
  if SOTR_NODE_POS then return SOTR_NODE_POS end
  local pos = {}
  for _, nd in ipairs(SOTR_NODES) do
    pos[nd.key] = {}
    for _, rk in ipairs(nd.anchors) do
      local ok, x, y = pcall(function()
        local st = cm:model():world():region_manager():region_by_key(rk):settlement()
        return st:logical_position_x(), st:logical_position_y()
      end)
      local okd, dx, dy = pcall(function()
        local st = cm:model():world():region_manager():region_by_key(rk):settlement()
        return st:display_position_x(), st:display_position_y()
      end)
      if ok and x then
        table.insert(pos[nd.key], {x = x, y = y, region = rk, dx = okd and tonumber(dx) or nil, dy = okd and tonumber(dy) or nil})
        sotr_goods_log(string.format("anchor %s: logical %d,%d display %s,%s", rk, x, y, tostring(dx), tostring(dy)))
      end
    end
    -- 0.8.20: a node placed from its first town's position (kept on the map)
    local a = pos[nd.key][1]
    if nd.off and a then
      nd.x = math.max(4, math.floor(a.x + (nd.off.dx or 0) + 0.5))
      nd.y = math.max(4, math.floor(a.y + (nd.off.dy or 0) + 0.5))
    end
    sotr_goods_log(string.format("trade node %s at %d,%d", nd.key, nd.x, nd.y))
  end
  SOTR_NODE_POS = pos
  return pos
end

function sotr_node_at(x, y, fname)
  sotr_node_anchors()
  for _, nd in ipairs(SOTR_NODES) do
    if sotr_node_open(nd, fname) and (x - nd.x) ^ 2 + (y - nd.y) ^ 2 <= (nd.reach or SOTR_NODE_REACH) ^ 2 then return nd end
  end
  return nil
end

-- 0.7.11: a merchant reaching a node is noticed when he stops moving (the
-- game has no event for that, so the check runs a moment after his icon moves
-- or a character is selected or deselected): a message, then the market is
-- worked out again at once, so the goods and the trade income show this turn.
SOTR_NODE_AT = SOTR_NODE_AT or {}   -- merchant cqi -> node key, this session
function sotr_node_arrivals()
  local fname = cm:get_local_faction()
  local f = cm:model():world():faction_by_key(fname)
  local chars = f:character_list()
  local arrived, left = {}, 0
  local seen = {}
  for i = 0, chars:num_items() - 1 do
    local c = chars:item_at(i)
    if c:character_type("champion") then
      local cqi = c:command_queue_index()
      local nd = sotr_node_at(c:logical_position_x(), c:logical_position_y(), fname)
      local now = nd and nd.key or false
      seen[cqi] = true
      if SOTR_NODE_AT[cqi] == nil then
        SOTR_NODE_AT[cqi] = now   -- first sight this session: no message
      elseif SOTR_NODE_AT[cqi] ~= now then
        if now then table.insert(arrived, nd) else left = left + 1 end
        SOTR_NODE_AT[cqi] = now
      end
    end
  end
  for cqi, _ in pairs(SOTR_NODE_AT) do if not seen[cqi] then SOTR_NODE_AT[cqi] = nil end end
  if #arrived == 0 and left == 0 then return end
  for _, nd in ipairs(arrived) do
    sotr_goods_log("trade node reached: " .. nd.name)
    pcall(function()
      cm:show_message_event(fname, "message_event_text_text_sotr_node_title", "message_event_text_text_sotr_node_" .. nd.key,
        "message_event_text_text_sotr_node_" .. nd.key .. "_secondary", true, 936)
    end)
  end
  -- work the market out again now (prices held), and the trade income with it
  local d0 = SOTR_GOODS and SOTR_GOODS[fname]
  local slaves0 = d0 and sotr_node_slaves_kept(d0) or 0   -- 0.8.30: the node's slaves not sold
  local ok, err = pcall(sotr_goods_world, true)
  if not ok then sotr_goods_log("recount after arrival failed: " .. tostring(err)); return end
  local d = SOTR_GOODS and SOTR_GOODS[fname]
  -- 0.8.17: a node's slaves join the realm's slaves on the turn he arrives
  -- (once a turn: leaving and coming back brings no more)
  local slaves1 = d and sotr_node_slaves_kept(d) or 0
  if slaves1 > slaves0 then
    local turn = -1
    pcall(function() turn = cm:model():turn_number() end)
    local g = SOTR_NODE_SLAVES_GIVEN[fname]
    if not g or g.turn ~= turn then g = {turn = turn, n = 0}; SOTR_NODE_SLAVES_GIVEN[fname] = g end
    local want = slaves1 * SOTR_SLAVES_PER_GOOD
    if want > g.n then
      pcall(sotr_slaves_add_now, fname, want - g.n)
      g.n = want
    end
  end
  if d then
    pcall(sotr_trade_line, fname, d, true)
    pcall(sotr_goods_apply_bundles, fname, d)
    pcall(sotr_node_apply, fname, d)
  end
  if SOTR_MARKET_OPEN then SOTR_MARKET_PENDING = "refresh"; pcall(function() cm:add_time_trigger("sotr_market_redraw", 0.05) end) end
end

function sotr_node_nearest(x, y, fname)
  pcall(sotr_node_anchors)
  local best, bd = nil, nil
  for _, nd in ipairs(SOTR_NODES) do
    local dist = math.sqrt((x - nd.x) ^ 2 + (y - nd.y) ^ 2)
    if sotr_node_open(nd, fname) and (not bd or dist < bd) then best, bd = nd.key, dist end
  end
  return best, bd
end

-- 0.8.13: the goods bought at trade nodes land at the realm's capital as the
-- game's own production, so its Trade & Finance screen and its buildings'
-- requirements see them (one bundle per good, at the nearest amount).
SOTR_NODE_ON = SOTR_NODE_ON or {}   -- faction -> "region|bundle,bundle" applied (saved)
-- 0.8.30: an amount as the bundles that make it up: its tens (to 120) and its
-- ones (0.8.29 took the nearest of 5 to 60, so two nodes' 50 landed as 50 and
-- 66 as 60)
function sotr_node_parts(n)
  n = math.floor((n or 0) + 0.5)
  local have = {}
  for _, v in ipairs(SOTR_NODE_STEPS or {}) do have[v] = true end
  local tens = math.min(120, math.floor(n / 10) * 10)
  local ones = math.min(9, n - tens)
  local parts = {}
  if tens > 0 and have[tens] then table.insert(parts, tens) end
  if ones > 0 and have[ones] then table.insert(parts, ones) end
  return parts
end

-- 0.8.31: each realm's own use of a good (its need in whole units, and the
-- slaves it keeps from trade nodes) taken out of the game's production of it,
-- so the game's own trade, which exports all it counts as made, sells what the
-- Market panel sells. Taken from the provinces that make most, never below what
-- a province makes; the realm keeps at least one unit in the game's count, so
-- buildings that require the good still see it.
SOTR_KEEP_ON = SOTR_KEEP_ON or {}   -- region -> {good = units taken out} (saved)

function sotr_keep_keys(good, n)
  local out = {}
  for _, p in ipairs(sotr_node_parts(n or 0)) do out["sotr_bundle_keep_" .. good .. "_" .. p] = true end
  return out
end

function sotr_keep_want(factions, names)
  local want = {}
  for _, n in ipairs(names) do
    local d = factions[n]
    d.keep = {}
    for good, _ in pairs(SOTR_KEEP_BUNDLE or {}) do
      local made = math.floor((d.prod[good] or 0) + 0.5)
      if made >= 2 then
        local kept = good == "res_att_slaves" and (d.slaves_kept or 0) or 0
        local left = math.min(math.floor((d.need[good] or 0) + kept + 0.5), made - 1)
        if left > 0 then
          local regs = {}
          for r, rp in pairs(d.rprod or {}) do
            local q = math.floor((rp[good] or 0) + 0.5)
            if q > 0 then table.insert(regs, {r, q}) end
          end
          table.sort(regs, function(a, b) if a[2] ~= b[2] then return a[2] > b[2] end return a[1] < b[1] end)
          for _, rq in ipairs(regs) do
            if left <= 0 then break end
            local take = math.min(left, rq[2], 129)
            want[rq[1]] = want[rq[1]] or {}
            want[rq[1]][good] = take
            d.keep[good] = (d.keep[good] or 0) + take
            left = left - take
          end
        end
      end
    end
  end
  return want
end

function sotr_keep_apply(factions, names)
  local call = sotr_region_call_global and sotr_region_call_global()
  if not call then return end
  local want = sotr_keep_want(factions, names)
  local nr, na = 0, 0
  for r, goods in pairs(SOTR_KEEP_ON) do
    for good, q in pairs(goods) do
      local nq = (want[r] and want[r][good]) or 0
      if nq ~= q then
        local stay = sotr_keep_keys(good, nq)
        for b, _ in pairs(sotr_keep_keys(good, q)) do
          if not stay[b] then pcall(call.remove, call.obj, b, r); nr = nr + 1 end
        end
      end
    end
  end
  for r, goods in pairs(want) do
    for good, q in pairs(goods) do
      local oq = (SOTR_KEEP_ON[r] and SOTR_KEEP_ON[r][good]) or 0
      if oq ~= q then
        local had = sotr_keep_keys(good, oq)
        for b, _ in pairs(sotr_keep_keys(good, q)) do
          if not had[b] then pcall(call.apply, call.obj, b, r, 0); na = na + 1 end
        end
      end
    end
  end
  SOTR_KEEP_ON = want
  if nr + na > 0 then sotr_goods_log(string.format("own use out of the game's trade: %d bundles on, %d off", na, nr)) end
end

-- 0.8.30: slaves from trade nodes that stay in the realm (not sold)
function sotr_node_slaves_kept(d)
  local ni = (d and d.node_imp and d.node_imp["res_att_slaves"]) or 0
  return math.max(0, ni - ((d and d.slaves_node_out) or 0))
end

function sotr_node_apply(faction_name, d)
  local call = sotr_region_call_global and sotr_region_call_global()
  if not call then return end
  local cap = nil
  pcall(function() cap = cm:model():world():faction_by_key(faction_name):home_region():name() end)
  local want = {}
  if cap then
    for good, n in pairs((d and d.node_imp) or {}) do
      -- 0.8.31: node slaves land in full; those kept come off with the realm's own use
      if SOTR_NODE_BUNDLE and SOTR_NODE_BUNDLE[good] then
        for _, p in ipairs(sotr_node_parts(n)) do want["sotr_bundle_node_" .. good .. "_" .. p] = true end
      end
    end
  end
  local old_region, old_list = string.match(SOTR_NODE_ON[faction_name] or "", "^([^|]*)|(.*)$")
  for b in string.gmatch(old_list or "", "[^,]+") do
    if old_region ~= cap or not want[b] then pcall(call.remove, call.obj, b, old_region) end
  end
  local list = {}
  for b, _ in pairs(want) do
    pcall(call.apply, call.obj, b, cap, 0)
    table.insert(list, b)
  end
  table.sort(list)
  SOTR_NODE_ON[faction_name] = (#list > 0 and cap) and (cap .. "|" .. table.concat(list, ",")) or nil
end

-- Where each realm's merchants stand (0.7.0). Returns buyer -> list of
-- partners where it holds a trade mission; adds caravan contracts to the
-- partners lists; records every merchant on the realm's data for the panel.
function sotr_merchants_scan(factions, partners, names)
  local missions, visits = {}, {}
  local capitals = {}
  for _, n in ipairs(names) do
    local okc, cap = pcall(function() return factions[n].obj:home_region():name() end)
    if okc and cap then capitals[cap] = n end
  end
  local function trades(a, b)
    for _, x in ipairs(partners[a] or {}) do if x == b then return true end end
    return false
  end
  local count = {mission = 0, contract = 0, idle = 0}
  for _, n in ipairs(names) do
    local d = factions[n]
    d.merchants = {}
    missions[n] = {}
    local okl, chars = pcall(function() return d.obj:character_list() end)
    local okh0, human0 = pcall(function() return d.obj:is_human() end)
    if okl and chars then
      for i = 0, chars:num_items() - 1 do
        local c = chars:item_at(i)
        local ok, info = pcall(function()
          if not c:character_type("champion") then return nil end
          local okp, px, py = pcall(function() return c:logical_position_x(), c:logical_position_y() end)
          local near0, dist0 = nil, nil
          if okp and px then
            local nd = sotr_node_at(px, py, n)
            near0, dist0 = sotr_node_nearest(px, py, n)
            if okh0 and human0 then
              local near, dist = sotr_node_nearest(px, py, n)
              sotr_goods_log(string.format("merchant at %d,%d: %s (nearest trade node %s, %.0f away)", px, py,
                nd and nd.name or "no trade node", tostring(near), dist or -1))
            end
            if nd then
              local entry = {node = nd.key, kind = "node"}
              table.insert(visits, {faction = n, node = nd, info = entry})   -- 0.8.30: his own yield and title on the entry
              return entry
            end
          end
          if not c:has_region() then
            -- 0.8.16: at sea, the nearest land, for the market's merchant list
            local off = nil
            pcall(function() off = FindClosestRegion(px, py, "none"):name() end)
            return {kind = "idle", near = near0, dist = dist0, off = off}
          end
          local rname = c:region():name()
          local target = capitals[rname]
          local entry = {region = rname, target = target, kind = "idle", near = near0, dist = dist0}
          if not target or target == n or not factions[target] then return entry end
          local okw, war = pcall(function() return d.obj:at_war_with(factions[target].obj) end)
          if okw and war then entry.kind = "war"; return entry end
          -- 0.7.1: a player's merchant must be set to Trade Mission, if the
          -- game lets the script see it; the AI's count by where they stand.
          local okb, set = pcall(function() return c:has_effect_bundle("sotr_bundle_sotr_merchant_trade_mission_cannot_fail_actor") end)
          if SOTR_MERCHANT_STANCE_SEEN == nil then
            SOTR_MERCHANT_STANCE_SEEN = okb
            sotr_goods_log("merchants: trade mission stance " .. (okb and "visible to the script" or "not visible; position counts"))
          end
          local okh, human = pcall(function() return d.obj:is_human() end)
          if okb and okh and human and not set then entry.kind = "no_stance"; return entry end
          if trades(n, target) then
            entry.kind = "mission"
            table.insert(missions[n], target)
            return entry
          end
          for _, b in ipairs(partners[n] or {}) do
            if b ~= target and trades(b, target) then
              entry.kind, entry.via = "contract", b
              table.insert(partners[n], target)
              table.insert(partners[target], n)
              return entry
            end
          end
          entry.kind = "no_route"
          return entry
        end)
        if ok and info then
          pcall(function() info.cqi = c:command_queue_index() end)   -- 0.8.16: for the merchant's plaque
          local okcv, cverr = pcall(sotr_caravan_count, info, n, okh0 and human0)
          if not okcv then sotr_goods_log("caravan count failed: " .. tostring(cverr)) end
          table.insert(d.merchants, info)
          count[info.kind] = (count[info.kind] or 0) + 1
        end
      end
    end
  end
  sotr_goods_log(string.format("merchants: %d trade missions, %d caravan contracts, %d at trade nodes, %d elsewhere",
    count.mission or 0, count.contract or 0, count.node or 0,
    (count.idle or 0) + (count.no_route or 0) + (count.war or 0) + (count.no_stance or 0)))
  return missions, visits
end

-- Slaves (0.5.0): a sixth class kept beside MK1212's five, per region (saved).
SOTR_SLAVES = SOTR_SLAVES or {}        -- region -> slaves
SOTR_SLAVES_SHARE_ON = {}              -- region -> share band applied this session
SOTR_SLAVES_LAST = {}                  -- faction -> {inflow, markets, trade, total} last turn (not saved)

local function sotr_mk_population(region_name)
  local p = POPULATION_REGIONS_POPULATIONS and POPULATION_REGIONS_POPULATIONS[region_name]
  if type(p) ~= "table" then return 0 end
  local total = 0
  for i = 1, 5 do total = total + (tonumber(p[i]) or 0) end
  return total
end

function sotr_slaves_of(region_name) return math.floor(SOTR_SLAVES[region_name] or 0) end

local function sotr_slaves_band(region_name)
  local slaves = SOTR_SLAVES[region_name] or 0
  local total = sotr_mk_population(region_name) + slaves
  if slaves <= 0 or total <= 0 then return 0, 0 end
  local share = slaves / total
  local band = 0
  for n, row in ipairs(SOTR_SLAVE_SHARES) do if share >= row[1] then band = n end end
  return band, share
end

local function sotr_slaves_effects(region_name)
  local band = sotr_slaves_band(region_name)
  local have = SOTR_SLAVES_SHARE_ON[region_name]
  if have == band then return end
  local call = SOTR_REGION_CALL
  if not call then return end
  if have == nil then
    for n = 1, #SOTR_SLAVE_SHARES do pcall(call.remove, call.obj, "sotr_bundle_slaves_share_" .. n, region_name) end
  elseif have > 0 then
    pcall(call.remove, call.obj, "sotr_bundle_slaves_share_" .. have, region_name)
  end
  if band > 0 then pcall(call.apply, call.obj, "sotr_bundle_slaves_share_" .. band, region_name, 0) end
  SOTR_SLAVES_SHARE_ON[region_name] = band
end

-- A realm starts with ten turns of what its slave markets bring (on the first
-- turn, or the first load of an older save).
function sotr_slaves_seed(faction, inflow)
  local fname = faction:name()
  if SOTR_SLAVES_SEEDED[fname] then return end
  SOTR_SLAVES_SEEDED[fname] = 1
  local regions = faction:region_list()
  local n = regions:num_items()
  if n == 0 then return end
  if inflow == nil then
    inflow = 0
    for i = 0, n - 1 do
      pcall(function()
        local b = regions:item_at(i):garrison_residence():buildings()
        for j = 0, b:num_items() - 1 do
          local tier = tonumber(string.match(b:item_at(j):name(), "_civic_%a+_slaves_(%d)$") or "")
          if tier then inflow = inflow + tier * SOTR_SLAVE_MARKET_INFLOW end
        end
      end)
    end
  end
  local have = 0
  for i = 0, n - 1 do have = have + (SOTR_SLAVES[regions:item_at(i):name()] or 0) end
  if have == 0 and inflow > 0 then
    for i = 0, n - 1 do SOTR_SLAVES[regions:item_at(i):name()] = 10 * inflow / n end
  end
end

function sotr_slaves_seed_all()
  local list = cm:model():world():faction_list()
  local seeded = 0
  for i = 0, list:num_items() - 1 do
    local f = list:item_at(i)
    local ok = pcall(function()
      if f:region_list():num_items() > 0 and not SOTR_SLAVES_SEEDED[f:name()] then sotr_slaves_seed(f); seeded = seeded + 1 end
    end)
  end
  if seeded > 0 then sotr_goods_log(string.format("slaves: starting slaves given to %d realms", seeded)) end
end

-- Replenishing slave soldiers takes slaves too (0.5.2): each time MK1212 checks
-- an army's replenishment, the men a slave unit has regained since the last
-- check are taken from the realm's slaves (at MK1212's manpower scale), and the
-- army cannot replenish while the realm lacks the slaves to bring its slave
-- units back to full strength.
SOTR_SLAVE_UNIT_STRENGTH = {}   -- unit id -> strength % at the last check (not saved)

local function sotr_slaves_take(faction, region_name, amount)
  local left = amount
  if region_name and SOTR_SLAVES[region_name] then
    local take = math.min(left, SOTR_SLAVES[region_name])
    SOTR_SLAVES[region_name] = SOTR_SLAVES[region_name] - take
    left = left - take
  end
  local regions = faction:region_list()
  for i = 0, regions:num_items() - 1 do
    if left <= 0 then break end
    local r = regions:item_at(i):name()
    local take = math.min(left, SOTR_SLAVES[r] or 0)
    if take > 0 then SOTR_SLAVES[r] = SOTR_SLAVES[r] - take; left = left - take end
  end
  return amount - left
end

function sotr_slave_replenishment(character)
  if not character:faction():is_human() or not character:has_military_force() then return end
  local force = character:military_force():unit_list()
  local cqi = tostring(character:cqi())
  local okr, region_name = pcall(function() return character:region():name() end)
  local regained, missing = 0, 0
  for i = 1, force:num_items() - 1 do
    local unit = force:item_at(i)
    local key = unit:unit_key()
    local cost = SOTR_SLAVE_UNITS[key]
    if cost then
      local okid, uid = pcall(function() return unit:command_queue_index() end)
      local id = okid and uid and ("u" .. tostring(uid)) or (cqi .. "_" .. i .. "_" .. key)
      local pct = unit:percentage_proportion_of_full_strength()
      local before = SOTR_SLAVE_UNIT_STRENGTH[id]
      if before and pct > before then regained = regained + cost * (pct - before) / 100 end
      SOTR_SLAVE_UNIT_STRENGTH[id] = pct
      missing = missing + cost * (100 - pct) / 100
    end
  end
  if regained >= 1 then
    local took = sotr_slaves_take(character:faction(), okr and region_name or nil, math.floor(regained + 0.5))
    if SOTR_SLAVES_REPLENISH_LOGGED < 20 then
      SOTR_SLAVES_REPLENISH_LOGGED = SOTR_SLAVES_REPLENISH_LOGGED + 1
      sotr_goods_log(string.format("slaves: %d taken to replenish slave soldiers", took))
    end
  end
  if missing >= 1 and sotr_slaves_realm(character:faction()) < missing then
    pcall(function() cm:apply_effect_bundle_to_characters_force("mk_bundle_population_no_replenishment", character:cqi(), 0, true) end)
  end
end
SOTR_SLAVES_REPLENISH_LOGGED = 0

function sotr_slaves_turn(faction, d)
  local regions = faction:region_list()
  local n = regions:num_items()
  if n == 0 then return end
  local markets, inflow = 0, 0
  local sugar = {}
  for i = 0, n - 1 do
    local region = regions:item_at(i)
    local rname = region:name()
    local ok, buildings = pcall(function() return region:garrison_residence():buildings() end)
    if ok and buildings then
      for j = 0, buildings:num_items() - 1 do
        local key = buildings:item_at(j):name()
        local tier = tonumber(string.match(key, "_civic_%a+_slaves_(%d)$") or "")
        if tier then markets = markets + 1; inflow = inflow + tier * SOTR_SLAVE_MARKET_INFLOW end
        local stier = tonumber(string.match(key, "resources_sugar_(%d)") or "")
        if stier and SOTR_SLAVE_SUGAR[stier] then sugar[rname] = math.max(sugar[rname] or 0, SOTR_SLAVE_SUGAR[stier]) end
      end
    end
  end
  local traded = 0
  if d then
    -- 0.8.16: slaves from a trade node join the realm's slaves too
    traded = (((d.imp or {})["res_att_slaves"] or 0) + ((d.node_imp or {})["res_att_slaves"] or 0)
      - ((d.exp or {})["res_att_slaves"] or 0)) * SOTR_SLAVES_PER_GOOD
    -- 0.8.17: what a node brings at the start of the turn counts against an arrival later this turn
    pcall(function()
      SOTR_NODE_SLAVES_GIVEN[faction:name()] = {turn = cm:model():turn_number(),
        n = sotr_node_slaves_kept(d) * SOTR_SLAVES_PER_GOOD}   -- 0.8.30: those not sold
    end)
  end
  local each = (inflow + traded) / n
  local fname = faction:name()
  sotr_slaves_seed(faction, inflow)
  local total = 0
  for i = 0, n - 1 do
    local rname = regions:item_at(i):name()
    local stock = (SOTR_SLAVES[rname] or 0)
    stock = stock * (1 - SOTR_SLAVE_DECAY + (sugar[rname] or 0)) + each
    if stock < 1 then stock = 0 end
    SOTR_SLAVES[rname] = stock
    total = total + stock
    pcall(sotr_slaves_effects, rname)
  end
  SOTR_SLAVES_LAST[faction:name()] = {inflow = inflow, markets = markets, traded = traded, total = math.floor(total)}
  local okh, human = pcall(function() return faction:is_human() end)
  if okh and human then
    local _, opened, closed = pcall(sotr_slave_units_gate, fname)
    SOTR_SLAVES_LAST[fname].units_open, SOTR_SLAVES_LAST[fname].units_closed = opened, closed
  end
  pcall(function() Update_Faction_Total_Population(faction) end)
  return SOTR_SLAVES_LAST[faction:name()]
end

SOTR_NODE_SLAVES_GIVEN = {}   -- 0.8.17: faction -> {turn, slaves given from nodes on arrival this turn}

-- 0.8.17: slaves added at once (a merchant's first load from a trade node),
-- spread evenly over the realm's regions as at the start of a turn.
function sotr_slaves_add_now(fname, amount)
  if not amount or amount <= 0 then return end
  local faction = cm:model():world():faction_by_key(fname)
  local regions = faction:region_list()
  local n = regions:num_items()
  if n == 0 then return end
  local each = amount / n
  for i = 0, n - 1 do
    local rname = regions:item_at(i):name()
    SOTR_SLAVES[rname] = (SOTR_SLAVES[rname] or 0) + each
    pcall(sotr_slaves_effects, rname)
  end
  local last = SOTR_SLAVES_LAST[fname]
  if last then
    last.traded = (last.traded or 0) + amount
    last.total = (last.total or 0) + amount
  end
  pcall(function() Update_Faction_Total_Population(faction) end)
  sotr_goods_log(string.format("slaves: %d from a trade node join the realm's slaves this turn", math.floor(amount + 0.5)))
end

-- Slave soldiers (0.5.1): ghulams and mamluks are recruited from the realm's
-- slaves, not from MK1212's classes. Like MK1212's manpower, this binds the
-- player only. A unit can be recruited while the realm holds at least its
-- manpower cost in slaves; recruiting takes that many, from the region it is
-- raised in first.
SOTR_SLAVE_UNITS = {}            -- unit -> slaves it costs (filled from MK1212's unit table)
SOTR_SLAVE_UNIT_PATTERNS = {"mamluk", "ghulam", "bahriyya", "jamdariyya"}
SOTR_SLAVE_UNITS_OPEN = {}       -- unit -> true/false as last set for the player (not saved)
SOTR_SLAVES_SEEDED = SOTR_SLAVES_SEEDED or {}   -- faction -> 1 once given its starting slaves (saved)

function sotr_slave_units_take()
  if type(POPULATION_UNITS_TO_POPULATION) ~= "table" then return 0 end
  local n = 0
  for key, row in pairs(POPULATION_UNITS_TO_POPULATION) do
    if type(row) == "table" and not string.find(key, "merc") then
      for _, pat in ipairs(SOTR_SLAVE_UNIT_PATTERNS) do
        if string.find(key, pat) then
          SOTR_SLAVE_UNITS[key] = tonumber(row[1]) or 80
          n = n + 1
          break
        end
      end
    end
  end
  for key, _ in pairs(SOTR_SLAVE_UNITS) do POPULATION_UNITS_TO_POPULATION[key] = nil end
  return n
end

function sotr_slaves_realm(faction)
  local total = 0
  local regions = faction:region_list()
  for i = 0, regions:num_items() - 1 do total = total + (SOTR_SLAVES[regions:item_at(i):name()] or 0) end
  return total
end

function sotr_slave_units_gate(faction_name)
  local okf, faction = pcall(function() return cm:model():world():faction_by_key(faction_name) end)
  if not okf or not faction then return end
  local total = sotr_slaves_realm(faction)
  local opened, closed = 0, 0
  for key, cost in pairs(SOTR_SLAVE_UNITS) do
    local open = total >= cost
    if SOTR_SLAVE_UNITS_OPEN[key] ~= open then
      if open then
        pcall(function() cm:remove_event_restricted_unit_record_for_faction(key, faction_name) end)
      else
        pcall(function() cm:add_event_restricted_unit_record_for_faction(key, faction_name) end)
      end
      SOTR_SLAVE_UNITS_OPEN[key] = open
    end
    if open then opened = opened + 1 else closed = closed + 1 end
  end
  return opened, closed, total
end

function sotr_slave_unit_trained(unit)
  local key = unit:unit_key()
  local cost = SOTR_SLAVE_UNITS[key]
  if not cost then return end
  local faction = unit:faction()
  if not faction:is_human() then return end
  local left = cost
  pcall(function()
    local r = unit:force_commander():region():name()
    if SOTR_SLAVES[r] then
      local take = math.min(left, SOTR_SLAVES[r])
      SOTR_SLAVES[r] = SOTR_SLAVES[r] - take
      left = left - take
    end
  end)
  local regions = faction:region_list()
  for i = 0, regions:num_items() - 1 do
    if left <= 0 then break end
    local r = regions:item_at(i):name()
    local take = math.min(left, SOTR_SLAVES[r] or 0)
    if take > 0 then SOTR_SLAVES[r] = SOTR_SLAVES[r] - take; left = left - take end
  end
  sotr_goods_log(string.format("slaves: %s recruited for %d slaves", key, cost - left))
  pcall(sotr_slave_units_gate, faction:name())
end

-- MK1212's totals and its region tooltip count slaves too; its occupy, sack
-- and raze handlers take their share of slaves as of every other class.
SOTR_SLAVES_HOOKED = false
function sotr_slaves_hook()
  if SOTR_SLAVES_HOOKED then return end
  SOTR_SLAVES_HOOKED = true
  if type(Get_Total_Population_Region) == "function" then
    local orig = Get_Total_Population_Region
    Get_Total_Population_Region = function(region_name)
      return orig(region_name) + sotr_slaves_of(region_name)
    end
  end
  if type(Update_Faction_Total_Population) == "function" then
    local orig = Update_Faction_Total_Population
    Update_Faction_Total_Population = function(faction)
      orig(faction)
      pcall(function()
        if POPULATION_FACTION_TOTAL_POPULATIONS and not faction:is_horde() then
          local regions, extra = faction:region_list(), 0
          for i = 0, regions:num_items() - 1 do extra = extra + sotr_slaves_of(regions:item_at(i):name()) end
          POPULATION_FACTION_TOTAL_POPULATIONS[faction:name()] = (POPULATION_FACTION_TOTAL_POPULATIONS[faction:name()] or 0) + extra
        end
      end)
    end
  end
  if type(Change_Tooltip_Population_UI) == "function" then
    local orig = Change_Tooltip_Population_UI
    Change_Tooltip_Population_UI = function(key, class, own_region)
      orig(key, class, own_region)
      if class == 0 then
        pcall(function()
          local slaves = sotr_slaves_of(key)
          local tip = UIComponent(cm:ui_root():Find("TechTooltipPopup"))
          local desc = UIComponent(tip:Find("description_window"))
          local _, share = sotr_slaves_band(key)
          local text = UI_LOCALISATION["total_population_prefix"] .. tostring(sotr_mk_population(key) + slaves)
            .. string.format(" (slaves %d, %d%%)", slaves, math.floor((share or 0) * 100 + 0.5))
          local people = sotr_region_people_growth(key)
          if people then
            text = text .. string.format("\\n%+d people a turn", math.floor(people + 0.5))   -- 0.8.16: growth is the game's own
          end
          if own_region == true then text = text .. "\\n\\nLeft-click to cycle through growth details." end
          desc:SetStateText(text)
        end)
      end
    end
  end
  for name, factor in pairs({CharacterPerformsOccupationDecisionOccupy_Population = 0.95,
                             CharacterPerformsOccupationDecisionLootSack_Population = 0.80,
                             CharacterPerformsOccupationDecisionRaze_Population = 0}) do
    local env = getfenv(1)   -- 0.8.24: MK1212's script environment (0.8.15 to 0.8.23 looked in _G and found nothing)
    local orig = env[name]
    if type(orig) == "function" then
      env[name] = function(context)
        pcall(function()
          local region = FindClosestRegion(context:character():logical_position_x(), context:character():logical_position_y(), "none")
          if region and SOTR_SLAVES[region:name()] then
            SOTR_SLAVES[region:name()] = math.floor(SOTR_SLAVES[region:name()] * factor)
          end
          local how = ({CharacterPerformsOccupationDecisionOccupy_Population = "occupy",
                        CharacterPerformsOccupationDecisionLootSack_Population = "sack",
                        CharacterPerformsOccupationDecisionRaze_Population = "raze"})[name]
          if region and how then sotr_prosp_occupied(region:name(), how) end
        end)
        return orig(context)
      end
    end
  end
  local units = sotr_slave_units_take()
  -- sanitation raises population growth (0.6.5)
  if type(POPULATION_BUILDINGS_TO_GROWTH) == "table" then
    local added = 0
    for key, tier in pairs(SOTR_SANITATION_LEVELS or {}) do
      local row = POPULATION_BUILDINGS_TO_GROWTH[key]
      if type(row) ~= "table" then
        row = {0, 0, 0, 0, 0, 0, 0}
        POPULATION_BUILDINGS_TO_GROWTH[key] = row
      end
      for cls = 1, 3 do row[cls] = (row[cls] or 0) + SOTR_SANITATION_GROWTH * tier end
      added = added + 1
    end
    sotr_goods_log(string.format("population: sanitation growth added to %d building levels", added))
  end
  if type(CheckArmyReplenishment) == "function" then
    local orig = CheckArmyReplenishment
    CheckArmyReplenishment = function(character)
      orig(character)
      pcall(sotr_slave_replenishment, character)
    end
  end
  pcall(sotr_slaves_seed_all)
  pcall(function() sotr_slave_units_gate(cm:get_local_faction()) end)
  -- 0.8.17: MK1212's population panel reads its last selected character only
  -- after it is found again (the crashes of 18 and 19 December)
  local okg, guarded, missing = pcall(sotr_last_char_guard)
  sotr_goods_log("selected character: " .. (okg and tostring(guarded) or ("guard failed: " .. tostring(guarded)))
    .. " of MK1212's selection, population, crusade and nickname handlers guarded, in " .. tostring(SOTR_LCS_ENV)
    .. ((okg and missing and missing ~= "") and ("; not found: " .. missing) or ""))
  sotr_goods_log(string.format("slaves: hooked into MK1212's population totals, tooltip, occupation handlers and replenishment; %d slave-soldier units recruited from slaves", units))
end

-- Population drives growth (0.6.0). People added per turn in a region (MK1212's
-- class sizes times its class growth rates) become growth points through one
-- factor per campaign (people per point, saved), set so that the world as a
-- whole grows as fast as its buildings made it grow before.
SOTR_GROWTH_SCALE = SOTR_GROWTH_SCALE or nil
SOTR_GROWTH_ON = SOTR_GROWTH_ON or {}   -- region -> growth bundle value applied (saved)

function sotr_region_people_growth(region_name)
  local pop = POPULATION_REGIONS_POPULATIONS and POPULATION_REGIONS_POPULATIONS[region_name]
  local rates = POPULATION_REGIONS_GROWTH_RATES and POPULATION_REGIONS_GROWTH_RATES[region_name]
  if type(pop) ~= "table" or type(rates) ~= "table" then return nil end
  local d = 0
  for i = 1, 5 do d = d + (tonumber(pop[i]) or 0) * (tonumber(rates[i]) or 0) end
  return d
end

local function sotr_region_building_growth(region)
  local g = 0
  local ok, b = pcall(function() return region:garrison_residence():buildings() end)
  if ok and b then
    for j = 0, b:num_items() - 1 do g = g + (SOTR_BUILDING_GROWTH[b:item_at(j):name()] or 0) end
  end
  return g
end

function sotr_growth_calibrate()
  if SOTR_GROWTH_SCALE then return end
  local people, points, regions = 0, 0, 0
  local list = cm:model():world():faction_list()
  for i = 0, list:num_items() - 1 do
    local f = list:item_at(i)
    pcall(function()
      if f:is_horde() or f:name() == "rebels" then return end
      local rl = f:region_list()
      for k = 0, rl:num_items() - 1 do
        local region = rl:item_at(k)
        local d = sotr_region_people_growth(region:name())
        if d then
          people = people + math.max(0, d)
          points = points + sotr_region_building_growth(region)
          regions = regions + 1
        end
      end
    end)
  end
  if people > 0 and points > 0 then
    SOTR_GROWTH_SCALE = math.max(1, people / points)
    sotr_goods_log(string.format("growth: calibrated once: %d regions add %d people a turn against %d building growth; %.1f people per growth point",
      regions, math.floor(people), math.floor(points), SOTR_GROWTH_SCALE))
  end
end

-- 0.8.16: growth is the game's own again: buildings and estates give it, as
-- in MK1212. Population drives recruitment and demand only. The growth
-- bundles 0.6.0 to 0.8.15 set are taken off, a province at a time.
function sotr_growth_turn(faction)
  local call0 = SOTR_REGION_CALL
  if call0 == nil and type(sotr_region_call_global) == "function" then call0 = sotr_region_call_global() end
  if not call0 then return nil end
  local rl0 = faction:region_list()
  local off = 0
  for k = 0, rl0:num_items() - 1 do
    local rname = rl0:item_at(k):name()
    local have = SOTR_GROWTH_ON[rname] or 0
    if have ~= 0 then
      pcall(call0.remove, call0.obj, "sotr_bundle_growth_" .. (have < 0 and "n" or "p") .. math.abs(have), rname)
      off = off + 1
    end
    SOTR_GROWTH_ON[rname] = nil
  end
  if true then return 0, off end
  pcall(sotr_growth_calibrate)
  if not SOTR_GROWTH_SCALE then return nil end
  local call = SOTR_REGION_CALL
  if call == nil and type(sotr_region_call_global) == "function" then call = sotr_region_call_global() end
  if not call then return nil end
  local rl = faction:region_list()
  local total, changed = 0, 0
  for k = 0, rl:num_items() - 1 do
    local rname = rl:item_at(k):name()
    local d = sotr_region_people_growth(rname)
    if d then
      local want = math.floor(d / SOTR_GROWTH_SCALE + 0.5)
      want = math.max(SOTR_POP_GROWTH_MIN, math.min(SOTR_POP_GROWTH_MAX, want))
      local have = SOTR_GROWTH_ON[rname] or 0
      if want ~= have then
        if have ~= 0 then
          pcall(call.remove, call.obj, "sotr_bundle_growth_" .. (have < 0 and "n" or "p") .. math.abs(have), rname)
        end
        if want ~= 0 then
          pcall(call.apply, call.obj, "sotr_bundle_growth_" .. (want < 0 and "n" or "p") .. math.abs(want), rname, 0)
        end
        SOTR_GROWTH_ON[rname] = want
        changed = changed + 1
      end
      total = total + want
    end
  end
  return total, changed
end

-- 0.8.14's town wealth, read from an older save to start its provinces' prosperity.
SOTR_TOWN_WEALTH = SOTR_TOWN_WEALTH or {}
SOTR_TOWN_WEALTH_ON = SOTR_TOWN_WEALTH_ON or {}
SOTR_TOWN_PCT_ON = SOTR_TOWN_PCT_ON or {}

-- The realm's land tax level (the finance screen's tax slider), 1 (lowest) to
-- 5 (highest), as prosperity reads it (0.6.3; 0.8.15). The engine's script interface
-- is probed once for a tax-level call; whatever it answers is logged, and a
-- realm whose level cannot be read counts as Normal.
SOTR_TAX_CALL = nil      -- name of the faction call that answered, or false
SOTR_TAX_SEEN = {}       -- raw values seen, for the log

-- 1.0.2: the land tax's setting, read from the realm's tax rate as the game
-- answers it (raw: about 50, 75, 100, 125 and 150 for Minimal to Very high,
-- moved a little by the realm's modifiers), and its share of prosperity a
-- turn: 1%, 3%, 5%, 7% or 10% (SOTR_PROSP_LOSS)
function sotr_tax_level_of(raw)
  local n = tonumber(raw)
  if not n then return 3 end
  if n < 62.5 then return 1 elseif n < 87.5 then return 2 elseif n < 112.5 then return 3 elseif n < 137.5 then return 4 end
  return 5
end

function sotr_tax_loss(raw)
  return (SOTR_PROSP_LOSS or {})[sotr_tax_level_of(raw)] or 0.05
end

SOTR_TAX_NAMES = {"Minimal", "Low", "Normal", "High", "Very high"}

function sotr_land_tax_level(faction)
  local raw = nil
  if SOTR_TAX_CALL == nil then
    SOTR_TAX_CALL = false
    for _, m in ipairs({"tax_level", "tax_rate", "tax_category", "taxation_level"}) do
      local ok, v = pcall(function() return faction[m](faction) end)
      if ok and v ~= nil then SOTR_TAX_CALL = m; break end
    end
    sotr_goods_log("check 3: land tax read through " .. tostring(SOTR_TAX_CALL or "nothing (every realm counted as Normal)"))
  end
  if SOTR_TAX_CALL then
    local ok, v = pcall(function() return faction[SOTR_TAX_CALL](faction) end)
    if ok then raw = v end
  end
  local n = tonumber(raw)
  if not n then return 3, nil end
  -- The engine answers the realm's tax rate after its modifiers, Normal about
  -- 100 (seen in play: 47, 71 and 94 at Minimal, Low and Normal for Sicily;
  -- 84 to 121 for AI realms at Normal). 1.0.2: the setting is the nearest
  -- of 50, 75, 100, 125 and 150.
  local level = sotr_tax_level_of(n)
  local okh, human = pcall(function() return faction:is_human() end)
  if okh and human and SOTR_TAX_SEEN[faction:name()] ~= level then
    SOTR_TAX_SEEN[faction:name()] = level
    sotr_goods_log(string.format("prosperity: land tax rate %s read as %s, %d%% of prosperity a turn", tostring(raw), SOTR_TAX_NAMES[level],
      math.floor(sotr_tax_loss(n) * 100 + 0.5)))
  end
  return level, n
end


''' + MARKET_LUA + _Z_LUA + ESTATES_LUA + PROSPERITY_LUA + '''
function Add_MK1212_Common_Listeners()
\tpcall(SotR_Great_Works_Add_Listeners);
\tpcall(SotR_Market_Add_Listeners);
\tpcall(SotR_Estates_Add_Listeners);''').encode()


PATCHES = PATCHES + (
    Patch(
        key="great-works",
        path="campaigns/main_attila/common/mk1212_common.lua",
        description="great works: each faction may build one; captured ones keep working for their owner",
        edits=(
            Edit(b"function Add_MK1212_Common_Listeners()", _great_works_lua()),
            Edit(b"\tFACTION_TURN = context:faction():name();",
                 b"\tFACTION_TURN = context:faction():name(); pcall(SotR_Great_Works_Turn, context:faction()); pcall(SotR_Estates_Turn, context:faction()); pcall(SotR_Goods_Turn, context:faction());"),
        ),
    ),
)
# MK1212's 16 December 2026 update fixed these itself: governors' temporary
# immortality is now kept and cleared by MK1212, the buffer-state spear units
# point at real units, and the HRE debug log is off.
# 0.8.0: MK1212's population script counts each region's buildings; the
# province's estates stand for the farms and other buildings they replace, so
# their growth and population caps are added in the same place.
_EST_GROWTH_ANCHOR = (b'\tfor i = 1, 5 do\r\n\t\tPOPULATION_REGIONS_GROWTH_FACTORS[region_name] = '
                      b'POPULATION_REGIONS_GROWTH_FACTORS[region_name].."buildings_"')
_EST_GROWTH_CODE = (b'\tif SotR_Estates_Sources then\r\n'
                    b'\t\tlocal sotr_ok, sotr_src = pcall(SotR_Estates_Sources, region_name);\r\n'
                    b'\t\tif sotr_ok and sotr_src then\r\n'
                    b'\t\t\tfor _, sotr_key in ipairs(sotr_src) do\r\n'
                    b'\t\t\t\tlocal sotr_g = POPULATION_BUILDINGS_TO_GROWTH[sotr_key];\r\n'
                    b'\t\t\t\tif sotr_g then\r\n'
                    b'\t\t\t\t\tfor j = 1, 5 do growth[j] = growth[j] + sotr_g[j]; end\r\n'
                    b'\t\t\t\t\tsoft_cap = soft_cap + sotr_g[6]; hard_cap = hard_cap + sotr_g[7];\r\n'
                    b'\t\t\t\tend\r\n'
                    b'\t\t\tend\r\n'
                    b'\t\tend\r\n'
                    b'\tend\r\n\r\n')
PATCHES = PATCHES + (
    Patch(
        key="estates-growth",
        path="campaigns/main_attila/mechanics/population/mechanics_population.lua",
        description="province estates add the population growth of the buildings they stand for",
        edits=(Edit(_EST_GROWTH_ANCHOR, _EST_GROWTH_CODE + _EST_GROWTH_ANCHOR),),
    ),
)
UPSTREAM_FIXED = ("immortality-leak", "buffer-spear-units", "debug-log-path")
PATCHES = tuple(p for p in PATCHES if p.key not in UPSTREAM_FIXED)


def _propagate_requirements(t: _Tables):
    """A good required from tier III on stays required up the chain, so a building
    cannot skip it by being converted from a sibling branch at a higher tier."""
    levels = {r[0]: r for r in t.get("building_levels")}
    after = {}
    for a, b in t.get("building_upgrades_junction"):
        after.setdefault(a, []).append(b)
    changed = 0
    queue = [k for k, r in levels.items() if r[LEVEL_RESOURCE] and r[2] >= 2 and not k.startswith("sotr_gw_")]
    while queue:
        key = queue.pop()
        good = levels[key][LEVEL_RESOURCE]
        for nxt in after.get(key, []):
            row = levels.get(nxt)
            if row is None or nxt.startswith("sotr_gw_") or row[1] != levels[key][1]:
                continue
            if row[LEVEL_RESOURCE] is None:
                row[LEVEL_RESOURCE] = good
                changed += 1
                queue.append(nxt)
    t.note("building_levels", f"[requirements-up-the-chain] {changed} higher tiers now need the good their lower tier needs")



# --- v0.3.10: monasteries keep bees; pig farms and conversion -----------------
# Every Christian monastery made wine, so wine came from anywhere a Christian
# faction ruled, whatever the climate. They now keep bees: honey at every tier,
# and wax for candles only at the top tier, so wax stays scarce. Pig farms in
# Christian lands slow conversion to Islam and Judaism.
WINE_EFFECT, WAX_EFFECT = "att_effect_region_resource_wine_production", "att_effect_region_resource_gem_production"
MONASTERY_HONEY = {20.0: (10.0, 0.0), 35.0: (20.0, 0.0), 50.0: (20.0, 10.0)}  # wine it made -> (honey, wax)
PIG_LEVELS = tuple(f"mk_bld_{k}kingdoms_agriculture_pigs_{n}" for k in ("wes", "cen", "sla", "ort") for n in (2, 3, 4)) + tuple(
    f"att_bld_all_livestock_pigs_{n}" for n in (2, 3, 4))
PIG_CONVERSION = ("att_effect_religion_conversion_semitic_paganism", "mk_effect_religion_conversion_shia_islam",
                  "mk_effect_religion_conversion_ibadi_islam", "att_effect_religion_conversion_judaism")


def _monastery_bees(t: _Tables):
    fx = t.get("building_effects_junction")
    has_wax = {r[0] for r in fx if r[1] == WAX_EFFECT}
    wax_rows, changed = [], 0
    for r in fx:
        if r[1] == WINE_EFFECT and ("monast" in r[0] or "monest" in r[0]) and "religion" in r[0]:
            if r[0] in has_wax or r[3] not in MONASTERY_HONEY:
                raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: {r[0]} no longer makes wine as expected")
            honey, wax = MONASTERY_HONEY[r[3]]
            r[1], r[3], r[4], r[5] = WAVE2_EFFECT["honey"], honey, round(honey / 2), 0.0
            if wax:
                wax_rows.append([r[0], WAX_EFFECT, r[2], wax, round(wax / 2), 0.0])
            changed += 1
    if changed < 30:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: only {changed} monastery levels make wine; MK1212 changed them")
    t.append("building_effects_junction", wax_rows, (0, 1, 2), "wax from top-tier monasteries")
    t.note("building_effects_junction", f"[monastery-bees] {changed} monastery levels make honey instead of wine")


def _pig_conversion(t: _Tables):
    levels = {r[0] for r in t.get("building_levels")}
    missing = [k for k in PIG_LEVELS if k not in levels]
    if missing:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: {missing[0]} no longer exists in MK1212")
    rows = [[k, e, "region_to_region_own", -1.0, -1.0, -1.0] for k in PIG_LEVELS for e in PIG_CONVERSION]
    t.append("building_effects_junction", rows, (0, 1, 2), "pig farms slow conversion to Islam and Judaism")


# --- AI build preferences -------------------------------------------------------
# The construction AI scores each building level through
# cai_construction_system_building_values: a row names one level, or a range of
# levels in one chain, with a score (or a score range across the levels). Every
# new level gets the score its original has; great works score above their tier
# IV and carry a per-faction limit of one, so the AI does not queue a second.
CAI = "cai_construction_system_building_values"
CAI_START, CAI_END, CAI_SCORE_END, CAI_SCORE = 2, 3, 26, 27
CAI_FACTION_LIMIT = (10, 11)
CAI_FACTION_DISCOUNT = (12, 13, 14, 15, 16, 17)
GW_AI_SCORE = 1.25


def _ai_values(t: _Tables):
    levels = {r[0]: r for r in t.get("building_levels")}
    rows = t.get(CAI)
    def score_for(base, row):
        start, end = row[CAI_START], row[CAI_END]
        if base == start:
            return row[CAI_SCORE]
        if end is None or base not in levels or start not in levels or end not in levels:
            return None
        chain = levels[start][1]
        if levels[base][1] != chain or levels[end][1] != chain:
            return None
        i0, i1, i = levels[start][2], levels[end][2], levels[base][2]
        if not i0 <= i <= i1:
            return None
        if base == end or i1 == i0:
            return row[CAI_SCORE_END] if base == end else row[CAI_SCORE]
        return round(row[CAI_SCORE] + (row[CAI_SCORE_END] - row[CAI_SCORE]) * (i - i0) / (i1 - i0))
    named = {r[CAI_START] for r in rows if r[CAI_END] is None}
    added, missing = [], []
    for new, base in sorted(COPY_SOURCE.items()):
        if new in named:
            continue
        found = False
        seen = set()
        for row in sorted(rows, key=lambda r: r[CAI_END] is not None):
            score = score_for(base, row)
            if score is None:
                continue
            clone = list(row)
            clone[0] = clone[1] = None
            clone[CAI_START], clone[CAI_END] = new, None
            clone[CAI_SCORE], clone[CAI_SCORE_END] = score, 0
            key = tuple(clone[c] for c in tuple(range(10)) + (28,))
            if key in seen:
                continue
            seen.add(key)
            if new.startswith("sotr_gw_"):
                clone[CAI_SCORE] = round(score * GW_AI_SCORE)
                for c in CAI_FACTION_LIMIT:
                    clone[c] = 1
                for c in CAI_FACTION_DISCOUNT:
                    clone[c] = 100
            added.append(clone)
            found = True
        if not found:
            missing.append(new)
    t.append(CAI, added, tuple(range(10)) + (28,), "AI build preferences")
    t.note(CAI, f"{len(missing)} new levels had no AI value to copy: {', '.join(missing[:8])}")
    AI_MISSING[:] = missing


AI_MISSING = []




# --- v0.4.4: base values ------------------------------------------------------------
# Base value per unit (commodities.baseline_price_per_unit), wheat 4 to gold 28.
BASE_VALUES = {
    "res_mk_grain": 4.0, "res_sotr_rice": 5.0, "res_rom_timber": 5.0,
    "res_rom_oil": 6.0, "res_sotr_hemp": 6.0, "res_sotr_honey": 6.0, "res_att_salt": 6.0, "res_rom_marble": 6.0,
    "res_sotr_wool": 6.0, "res_sotr_flax": 6.0, "res_sotr_dates": 6.0,
    "res_rom_wine": 8.0, "res_att_gems": 8.0,
    "res_att_dye": 10.0, "res_rom_iron": 10.0, "res_sotr_cotton": 10.0, "res_att_slaves": 10.0,
    "res_att_industry": 10.0, "res_mk_sugar": 10.0,
    "res_cha_cloth": 12.0, "res_rom_lead": 12.0, "res_rom_glass": 12.0, "res_sotr_horses": 12.0, "res_sotr_fine_clothing": 22.0,
    "res_sotr_paper": 14.0, "res_mk_silver": 14.0,
    "res_rom_leather": 16.0, "res_rom_textiles": 16.0,
    "res_sotr_incense": 18.0, "res_att_spices": 18.0,
    "res_sotr_saffron": 24.0, "res_sotr_gold": 28.0, "res_sotr_ivory": 20.0,
}


def _base_values(t: _Tables):
    rows = {r[0]: r for r in t.get("commodities")}
    missing = [k for k in BASE_VALUES if k not in rows]
    if missing:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: no commodity row for {missing[0]}")
    changed = 0
    for key, value in BASE_VALUES.items():
        if rows[key][1] != value:
            rows[key][1] = value
            changed += 1
    t.note("commodities", f"[base-values] {changed} base values set")


# --- v0.4.7: global effects per good ---------------------------------------------
# A faction holding a surplus of a good (what it makes beyond what its own
# buildings use) gets a faction-wide bonus: a small one from SURPLUS_SMALL units,
# a large one from SURPLUS_LARGE, where a few goods also carry a drawback. The
# script applies one bundle per good each turn. Bonuses that need population
# classes (v0.6) or effects the engine lacks wait (saffron, flax, wax).
SURPLUS_SMALL, SURPLUS_LARGE = 20, 100
F_FACTION, F_REGION, F_PROVINCE, F_FORCE = ("faction_to_faction_own", "faction_to_region_own",
                                            "faction_to_province_own", "faction_to_force_own")
GOOD_EFFECTS = {
    # good: (name, [(effect, scope, small, large)], [large-surplus drawbacks (effect, scope, value)])
    "res_mk_grain": ("Grain", [("att_effect_growth_all", F_PROVINCE, 1, 2)], []),
    "res_sotr_rice": ("Rice", [("att_effect_growth_all", F_PROVINCE, 1, 1)], []),
    "res_sotr_dates": ("Dates", [("att_effect_force_army_campaign_attrition_desert_resistance", F_FORCE, -25, -50)], []),
    "res_att_salt": ("Salt", [("att_effect_force_army_campaign_siege_defend_holdout_time", F_FORCE, 1, 2)], []),
    "res_rom_oil": ("Olive Oil", [("att_effect_economy_gdp_mod_subsistence", F_REGION, 5, 10)], []),
    "res_rom_wine": ("Wine", [("att_effect_public_order_base", F_PROVINCE, 1, 2)], []),
    "res_sotr_honey": ("Honey", [("att_effect_agent_recruitment_cost_mod", F_PROVINCE, -5, -10)], []),
    "res_mk_sugar": ("Sugar", [("att_effect_public_order_base", F_PROVINCE, 1, 2)], []),
    "res_att_spices": ("Spices", [("att_effect_economy_gdp_mod_commerce_all", F_REGION, 5, 10)], []),
    "res_rom_textiles": ("Silk", [("att_effect_economy_gdp_mod_culture", F_REGION, 5, 10)], []),
    "res_sotr_incense": ("Incense", [("att_effect_public_order_penalty_other_religions", F_PROVINCE, -10, -20)], []),
    "res_rom_leather": ("Furs", [("att_effect_force_army_campaign_attrition_snow_resistance", F_FORCE, -25, -50)], []),
    # Gold and silver: since 0.4.21 a great surplus feeds the coinage (and so
    # inflation) instead of bringing corruption.
    "res_sotr_gold": ("Gold", [("att_effect_economy_gdp_mod_all", F_REGION, 10, 10)], []),
    "res_mk_silver": ("Silver", [("att_effect_economy_gdp_mod_all", F_REGION, 5, 5)], []),
    "res_rom_timber": ("Timber", [("att_effect_building_construction_cost_mod_industry_and_agriculture", F_REGION, -10, -20),
                                  ("att_effect_building_construction_cost_mod_ports", F_REGION, -10, -20)], []),
    "res_rom_marble": ("Stone", [("att_effect_building_construction_cost_mod_settlements", F_REGION, -10, -20),
                                 ("att_effect_building_construction_cost_mod_civic", F_REGION, -10, -20),
                                 ("att_effect_building_construction_cost_mod_religious", F_REGION, -10, -20)], []),
    "res_rom_iron": ("Iron", [("att_effect_force_army_campaign_upkeep_cost_melee_infantry", F_FORCE, -5, -10)], []),
    "res_att_dye": ("Copper", [("att_effect_economy_gdp_mod_industry", F_REGION, 5, 10)], []),
    "res_rom_lead": ("Glass", [("att_effect_religion_conversion_state", F_REGION, 1, 2)], []),
    "res_sotr_horses": ("Horses", [("att_effect_force_army_campaign_recruitment_cost_cavalry", F_FORCE, -5, -10)], []),
    "res_sotr_hemp": ("Hemp", [("att_effect_force_navy_campaign_upkeep_naval", F_FORCE, -5, -10)], []),
    "res_att_slaves": ("Slaves", [("att_effect_economy_gdp_mod_agriculture_and_livestock", F_REGION, 10, 20)],
                       [("att_effect_public_order_base", F_PROVINCE, -1)]),
    "res_sotr_wool": ("Wool", [("att_effect_economy_gdp_mod_commerce_land", F_REGION, 5, 10)], []),
    "res_sotr_cotton": ("Cotton", [("att_effect_economy_gdp_mod_industry", F_REGION, 5, 10)], []),
    "res_sotr_paper": ("Paper", [("att_effect_technology_research_points_mod", F_FACTION, 5, 10)], []),
    "res_sotr_fine_clothing": ("Fine Clothing", [("att_effect_economy_gdp_mod_commerce_all", F_REGION, 5, 10)], []),
    "res_att_industry": ("Manufactured Goods", [("att_effect_economy_gdp_mod_industry", F_REGION, 5, 10)], []),
    "res_sotr_ivory": ("Ivory", [("att_effect_building_construction_cost_mod_religious", F_REGION, -5, -10)], []),
}


def _good_bundle(good: str, level: int) -> str:
    return f"sotr_bundle_goods_{good.split('_', 2)[2]}_{level}"


# --- v0.4.21: deficits (agreed 11 December 2026) ---------------------------------
# A realm whose production plus imports falls short of its own need (its
# buildings and towns) is in deficit of that good. Essentials cost about +10% on
# what they feed, mid-value goods about +5%; each missing luxury takes 1% off
# commerce wealth, at most 5%. Grain waits for growth from the population
# classes (v0.6). Raw fibres (wool, flax, cotton) feed cloth, so cloth carries
# their penalty; foods other than grain, slaves, gold and silver carry none.
GOOD_DEFICITS = {
    # good: [(effect, scope, value)]
    "res_rom_iron": [("att_effect_force_all_campaign_recruitment_cost_heavy", F_FORCE, 10)],
    "res_cha_cloth": [("att_effect_force_army_campaign_recruitment_cost_land", F_FORCE, 10)],
    "res_rom_timber": [("att_effect_force_navy_campaign_recruitment_cost_naval", F_FORCE, 10)],
    "res_rom_marble": [("att_effect_building_construction_cost_mod", F_REGION, 10)],
    "res_att_gems": [("mk_effect_province_garrison_building_upkeep", F_REGION, 10),
                     ("mk_effect_province_religious_building_upkeep", F_REGION, 10)],
    "res_att_salt": [("att_effect_force_army_campaign_upkeep_land", F_FORCE, 5)],
    "res_sotr_horses": [("att_effect_force_army_campaign_recruitment_cost_cavalry", F_FORCE, 5)],
    "res_sotr_hemp": [("att_effect_force_navy_campaign_upkeep_naval", F_FORCE, 5)],
    "res_att_dye": [("att_effect_building_construction_cost_mod_industry_and_agriculture", F_REGION, 5)],
    "res_att_industry": [("att_effect_building_construction_cost_mod_civic", F_REGION, 5)],
    "res_rom_lead": [("att_effect_building_construction_cost_mod_religious", F_REGION, 5)],
    "res_sotr_paper": [("att_effect_technology_research_points_mod", F_FACTION, -5)],
    "res_sotr_honey": [("att_effect_agent_recruitment_cost_mod", F_FACTION, 5)],
}
LUXURY_DEFICITS = ("res_att_spices", "res_rom_textiles", "res_rom_leather", "res_sotr_saffron", "res_sotr_incense",
                   "res_mk_sugar", "res_sotr_fine_clothing")
LUXURY_DEFICIT_CAP = 5
LUXURY_EFFECT = "att_effect_economy_gdp_mod_commerce_all"


def _deficit_bundle(good: str) -> str:
    return f"sotr_bundle_goods_{good.split('_', 2)[2]}_0"


def _luxury_bundle(n: int) -> str:
    return f"sotr_bundle_goods_luxuries_short_{n}"


def _deficit_text(good):
    parts = []
    for effect, _, value in GOOD_DEFICITS[good]:
        words, pct = EFFECT_WORDS.get(effect, (effect, False))
        parts.append(f"{value:+d}{'%' if pct else ''} {words}")
    return "; ".join(parts)


# --- v0.4.21: coinage, inflation and deflation (agreed 11 December 2026) --------
# Each realm keeps a stock of coin (saved): struck each turn from the gold,
# silver and copper it has (made plus imported, at market value; more with
# mints), gained from what it sells abroad and lost on what it buys, with a
# tenth wearing away each turn. Since 0.4.22 the stock is the coin above or
# below a realm's ordinary circulation, so every realm starts balanced: the
# price level is 1 + stock / (ten turns of the realm's goods), which settles at
# 1 + (coin struck + trade balance) / goods per turn. Against the world's
# middle realm it is high inflation (dearer buildings and units), balanced, or
# high deflation (less commerce wealth).
COIN_METALS = {"res_sotr_gold": 1.0, "res_mk_silver": 1.0, "res_att_dye": 0.5}
COIN_MINT_BONUS = 0.1        # per mint tier held, on the coin struck
COIN_MINT_CAP = 1.0
COIN_KEEP = 0.9              # share of the stock kept each turn
COIN_HORIZON = 10            # turns of goods the ordinary circulation stands for
COIN_HIGH, COIN_LOW = 2.0, 0.5   # price level against the world median
COIN_BUNDLES = {
    "inflation": ("High inflation", "Too much coin chases too few goods: building and recruiting cost more.",
                  [("att_effect_building_construction_cost_mod", F_REGION, 10),
                   ("att_effect_force_all_campaign_recruitment_cost_all", F_FORCE, 10)]),
    "deflation": ("High deflation", "Coin is scarce: the markets slow and commerce earns less.",
                  [(LUXURY_EFFECT, F_REGION, -10)]),
}


def _coin_bundle(state: str) -> str:
    return f"sotr_bundle_coin_{state}"


def _goods_deficits(t: _Tables):
    known = {r[0] for r in t.get("effects")}
    bundles, rows = [], []
    def check(effect):
        if effect not in known:
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: effect {effect} no longer exists in MK1212")
    for good, effects in GOOD_DEFICITS.items():
        key = _deficit_bundle(good)
        name = GOOD_EFFECTS.get(good, (None,))[0] or DEFICIT_NAMES.get(good, good)
        title, text = f"Shortage: {name}", f"The realm lacks {name.lower()}: {_deficit_text(good)}."
        bundles.append([key, text, title, "wealth_negative.png", "faction"])
        for effect, scope, value in effects:
            check(effect)
            rows.append([key, effect, scope, float(value), "start_turn_completed"])
        LOCALISATION[f"effect_bundles_localised_title_{key}"] = title
        LOCALISATION[f"effect_bundles_localised_description_{key}"] = text
    check(LUXURY_EFFECT)
    for n in range(1, LUXURY_DEFICIT_CAP + 1):
        key = _luxury_bundle(n)
        title = "Shortage of luxuries"
        text = f"The realm lacks {n} luxur{'y' if n == 1 else 'ies'}: {-n:+d}% commerce wealth."
        bundles.append([key, text, title, "wealth_negative.png", "faction"])
        rows.append([key, LUXURY_EFFECT, F_REGION, float(-n), "start_turn_completed"])
        LOCALISATION[f"effect_bundles_localised_title_{key}"] = title
        LOCALISATION[f"effect_bundles_localised_description_{key}"] = text
    for state, (title, text, effects) in COIN_BUNDLES.items():
        key = _coin_bundle(state)
        bundles.append([key, text, title, "wealth_negative.png", "faction"])
        for effect, scope, value in effects:
            check(effect)
            rows.append([key, effect, scope, float(value), "start_turn_completed"])
        LOCALISATION[f"effect_bundles_localised_title_{key}"] = title
        LOCALISATION[f"effect_bundles_localised_description_{key}"] = text
    t.append("effect_bundles", bundles, (0,), "deficits and coinage")
    t.append("effect_bundles_to_effects_junctions", rows, (0, 1, 2), "deficits and coinage")


DEFICIT_NAMES = {"res_cha_cloth": "Cloth", "res_att_gems": "Beeswax", "res_sotr_hemp": "Hemp"}


# --- v0.4.17: trade wealth ------------------------------------------------------
# The merchants' share of each sale (and the import bill, as a loss) reaches the
# regions as "Wealth from trade goods": a flat wealth effect through the engine's
# general wealth bucket, as MK1212's banking does. A region's amount is built from
# bundles of 25 to 6,400 (binary steps), applied to the region by script; if the
# engine has no script call for a region, the same amounts go realm-wide instead.
TRADE_WEALTH_EFFECT = "sotr_effect_economy_gdp_trade_goods"
# Since 0.4.23 one bundle per region, the nearest step of a ladder (at most
# about 12% off), so a region shows a single "Trade wealth" icon. The ladder
# keeps the old binary steps so their bundles are cleared from older saves.
TRADE_WEALTH_STEPS = (25, 50, 75, 100, 125, 150, 200, 250, 300, 350, 400, 500, 600, 700, 800, 1000, 1200, 1400, 1600,
                      2000, 2400, 2800, 3200, 4000, 4800, 5600, 6400, 8000, 10000, 12000, 14000, 16000, 20000)


def _trade_wealth_bundle(kind: str, sign: str, value: int) -> str:
    return f"sotr_bundle_trade_wealth_{kind}_{sign}{value}"


def _trade_wealth(t: _Tables):
    known = {r[0] for r in t.get("effects")}
    if "mk_effect_economy_gdp_trade_banking" not in known:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: MK1212's banking effect is gone; trade wealth copies it")
    t.append("effects", [[TRADE_WEALTH_EFFECT, "wealth_positive.png", 69, "wealth_negative.png"]], label="trade wealth")
    t.append("effect_bonus_value_basic_junction", [[TRADE_WEALTH_EFFECT, "gdp_other"]], (0, 1), "trade wealth")
    LOCALISATION[f"effects_description_{TRADE_WEALTH_EFFECT}"] = "Wealth: %n from trade goods"
    LOCALISATION["uied_component_texts_localised_string_sotr_market_button_Tooltip"] = "Market||Goods, prices and trade of the realm."
    bundles, rows = [], []
    for kind, target, scope in (("r", "region", "region_to_region_own"), ("f", "faction", "faction_to_region_own")):
        for sign, factor in (("p", 1), ("n", -1)):
            for value in TRADE_WEALTH_STEPS:
                key = _trade_wealth_bundle(kind, sign, value)
                title = "Trade wealth" if factor > 0 else "Import costs"
                text = ("The merchants' share of the realm's trade in goods." if factor > 0
                        else "What the region pays for the goods it imports.")
                bundles.append([key, text, title, "wealth_positive.png" if factor > 0 else "wealth_negative.png", target])
                rows.append([key, TRADE_WEALTH_EFFECT, scope, float(factor * value), "start_turn_completed"])
                LOCALISATION[f"effect_bundles_localised_title_{key}"] = title
                LOCALISATION[f"effect_bundles_localised_description_{key}"] = text
    t.append("effect_bundles", bundles, (0,), "trade wealth")
    t.append("effect_bundles_to_effects_junctions", rows, (0, 1, 2), "trade wealth")


# --- v0.4.23: the trade tax in the top bar's income ------------------------------
# The engine's projected income counts its own trade income, which the script
# replaces each turn. A bundle on the engine's trade-income modifier brings the
# engine's figure to about the crown's (from last turn's trade at the chosen tax
# level), so the top bar shows the change as soon as the tax level is changed;
# the script still settles the exact difference each turn.
TRADE_MOD_EFFECT = "att_effect_economy_trade_tariff_mod"
TRADE_MOD_STEPS = tuple(v for v in range(-90, 305, 5) if v != 0)


def _trade_mod_bundle(value: int) -> str:
    return f"sotr_bundle_trade_mod_{'n' if value < 0 else 'p'}{abs(value)}"


def _trade_mod(t: _Tables):
    if TRADE_MOD_EFFECT not in {r[0] for r in t.get("effects")}:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: effect {TRADE_MOD_EFFECT} no longer exists in MK1212")
    bundles, rows = [], []
    for value in TRADE_MOD_STEPS:
        key = _trade_mod_bundle(value)
        title, text = "Trade tax", "The crown's trade income at the chosen trade tax."
        bundles.append([key, text, title, "wealth_positive.png" if value > 0 else "wealth_negative.png", "faction"])
        rows.append([key, TRADE_MOD_EFFECT, F_FACTION, float(value), "start_turn_completed"])
        LOCALISATION[f"effect_bundles_localised_title_{key}"] = title
        LOCALISATION[f"effect_bundles_localised_description_{key}"] = text
    t.append("effect_bundles", bundles, (0,), "trade tax in the top bar")
    t.append("effect_bundles_to_effects_junctions", rows, (0, 1, 2), "trade tax in the top bar")


# --- v0.5.0: slaves as a population class ----------------------------------------
# MK1212's five classes live in fixed five-slot tables (slot 6 is a building's
# population cap), so slaves are kept beside them, per region, by this script,
# and added to every total MK1212 reports. They do not grow on their own:
# slave markets bring them in, pooled and spread evenly over the realm's
# regions; trade in the slaves good moves them in and out; they decay slowly,
# less on sugar plantations. Their share of a region's people (not their
# number) sets the effects: farm and herding wealth with the share, and unrest
# where the share is very high.
SLAVE_MARKET_INFLOW = 100      # slaves a turn per tier of a slave market
SLAVES_PER_GOOD = 10           # people per unit of the slaves good bought or sold
SLAVE_DECAY = 0.0005           # -0.05% a turn
SLAVE_SUGAR = {3: 0.0005, 4: 0.001}   # +0.05% / +0.10% a turn on sugar plantations III / IV
SLAVE_SHARES = (               # (share of the region's people, farm and herding wealth %, public order)
    (0.05, 5, 0), (0.10, 10, 0), (0.20, 15, 0), (0.35, 20, -2))
SLAVE_WEALTH_EFFECT = "att_effect_economy_gdp_mod_agriculture_and_livestock"


def _slave_bundle(n: int) -> str:
    return f"sotr_bundle_slaves_share_{n}"


SLAVE_INFLOW_EFFECT = "sotr_effect_slaves_inflow"
SLAVE_SUGAR_EFFECT = "sotr_effect_slaves_sugar_{}"


def _slaves_display(t: _Tables):
    """Building tooltips say what slave markets and sugar plantations do for slaves (display only)."""
    levels = [r[0] for r in t.get("building_levels")]
    rows = []
    for key in levels:
        m = re.search(r"_civic_[a-z]+_slaves_(\d)$", key)
        if m:
            rows.append([key, SLAVE_INFLOW_EFFECT, "building_to_building_own", float(int(m.group(1)) * SLAVE_MARKET_INFLOW), 0.0, 0.0])
        m = re.search(r"resources_sugar_(\d)", key)
        if m and int(m.group(1)) in SLAVE_SUGAR:
            rows.append([key, SLAVE_SUGAR_EFFECT.format(m.group(1)), "building_to_building_own", 1.0, 0.0, 0.0])
    effects = [[SLAVE_INFLOW_EFFECT, "resource_positive.png", 1, "resource_negative.png"]]
    LOCALISATION[f"effects_description_{SLAVE_INFLOW_EFFECT}"] = "Slaves: +%n a turn, spread over the realm's regions"
    for tier, rate in SLAVE_SUGAR.items():
        effects.append([SLAVE_SUGAR_EFFECT.format(tier), "resource_positive.png", 1, "resource_negative.png"])
        LOCALISATION[f"effects_description_{SLAVE_SUGAR_EFFECT.format(tier)}"] = (
            f"Slaves in this region: +{rate * 100:.2f}% a turn (against a decline of {SLAVE_DECAY * 100:.2f}%)")
    t.append("effects", effects, label="slave display effects")
    t.append("building_effects_junction", rows, (0, 1, 2), "slave markets and sugar plantations show their slaves")


def _slaves(t: _Tables):
    _slaves_display(t)
    known = {r[0] for r in t.get("effects")}
    for effect in (SLAVE_WEALTH_EFFECT, "att_effect_public_order_base"):
        if effect not in known:
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: effect {effect} no longer exists in MK1212")
    bundles, rows = [], []
    for n, (share, wealth, order) in enumerate(SLAVE_SHARES, start=1):
        key = _slave_bundle(n)
        title = "Slave labour"
        text = (f"Slaves are {int(share * 100)}% or more of the region's people: {wealth:+d}% farm and herding wealth"
                + (f", {order:+d} public order" if order else "") + ".")
        bundles.append([key, text, title, "wealth_positive.png", "region"])
        rows.append([key, SLAVE_WEALTH_EFFECT, "region_to_region_own", float(wealth), "start_turn_completed"])
        if order:
            rows.append([key, "att_effect_public_order_base", "region_to_province_own", float(order), "start_turn_completed"])
        LOCALISATION[f"effect_bundles_localised_title_{key}"] = title
        LOCALISATION[f"effect_bundles_localised_description_{key}"] = text
    t.append("effect_bundles", bundles, (0,), "slaves")
    t.append("effect_bundles_to_effects_junctions", rows, (0, 1, 2), "slaves")


# --- v0.6.0: population drives growth (write-back) ---------------------------------
# The engine's growth from buildings is set to zero; instead, each turn the
# script gives every region the growth its people actually add (MK1212's own
# class growth rates, which buildings and research already set), converted
# into growth points by one factor worked out once per campaign: the world's
# population growth against the growth the buildings would have given. Food,
# technologies and other engine sources of growth are left as they are.
GROWTH_EFFECT = "att_effect_province_growth_building"
POP_GROWTH_EFFECT = "att_effect_province_growth_other"
POP_GROWTH_STEPS = tuple(v for v in range(-20, 41) if v != 0)
BUILDING_GROWTH = {}   # building level -> the engine growth it gave (filled by _population_growth)


def _pop_growth_bundle(value: int) -> str:
    return f"sotr_bundle_growth_{'n' if value < 0 else 'p'}{abs(value)}"


def _population_growth(t: _Tables):
    known = {r[0] for r in t.get("effects")}
    for effect in (GROWTH_EFFECT, POP_GROWTH_EFFECT):
        if effect not in known:
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: effect {effect} no longer exists in MK1212")
    rows = t.get("building_effects_junction")
    BUILDING_GROWTH.clear()
    zeroed = 0
    for r in rows:
        if r[1] == GROWTH_EFFECT and r[2] == "province_to_province_own":
            BUILDING_GROWTH[r[0]] = BUILDING_GROWTH.get(r[0], 0) + float(r[3])
            zeroed += 1   # 0.8.16: counted, no longer set to zero
    if zeroed < 100:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: only {zeroed} building growth rows found; MK1212 has changed")
    t.note("building_effects_junction", f"[growth] {zeroed} building growth values kept (0.8.16: the game's own growth); "
                                        "the growth-from-population bundles stay defined so older saves can drop them")
    bundles, jrows = [], []
    for value in POP_GROWTH_STEPS:
        key = _pop_growth_bundle(value)
        title = "Growth from population"
        text = ("Growth comes from the region's people: what its classes add each turn (see the population tooltip) "
                "becomes growth points, about one point per hundred people.")
        bundles.append([key, text, title, "wealth_positive.png" if value > 0 else "wealth_negative.png", "region"])
        jrows.append([key, POP_GROWTH_EFFECT, "region_to_province_own", float(value), "start_turn_completed"])
        LOCALISATION[f"effect_bundles_localised_title_{key}"] = title
        LOCALISATION[f"effect_bundles_localised_description_{key}"] = text
    t.append("effect_bundles", bundles, (0,), "growth from population")
    t.append("effect_bundles_to_effects_junctions", jrows, (0, 1, 2), "growth from population")


# --- v0.6.1 / 0.6.2: town wealth ------------------------------------------------------
# Empire and Shogun 2 kept a stock of wealth in each town. Here each region keeps
# one (saved), and the whole stock counts as the region's wealth each turn
# ("Wealth: N from the town's wealth"), taxed like any other wealth. It grows each
# turn, without limit, by what the region's buildings add (agreed 16 December
# 2026): the settlement +1 to +4 by tier; a building that produces a trade good
# +2/+4/+6/+8; farms and herds that produce none +1 to +4; the civic line +1 to
# +4; markets, bazaars and trade ports +4/+8/+12 (tiers II to IV); fishing ports
# +1 to +4; military ports +1. The realm's land tax (the tax slider, not the
# trade tax) adds or takes, lowest to highest: +1, -2, -4, -8, -16 a region. A region under siege,
# raided or blockaded does not grow. Occupying takes 10% of the stock, sacking
# 50%, razing all.
TOWN_WEALTH_EFFECT = "sotr_effect_economy_gdp_town_wealth"
TOWN_GROWTH_EFFECT = "sotr_effect_town_wealth_growth"
TOWN_WEALTH = {"occupy": 0.90, "sack": 0.50, "raze": 0.0}
TOWN_TAX = {1: 1, 2: -2, 3: -4, 4: -8, 5: -16}
TOWN_STEPS = (tuple(range(5, 101, 5)) + tuple(range(110, 501, 10)) + tuple(range(525, 2001, 25))
              + tuple(range(2050, 5001, 50)) + tuple(range(5100, 20001, 100)) + tuple(range(20500, 50001, 500)))
TOWN_GROWTH = {}   # building level -> town wealth a turn (filled by _goods_data)
# 0.8.12: the town's wealth as a share of the region's wealth (counted by the game)
TOWN_PCT_EFFECT = "sotr_effect_economy_gdp_mod_town_wealth"
TOWN_PCT_STEPS = (tuple(range(1, 51)) + tuple(range(52, 101, 2)) + tuple(range(105, 201, 5)) + tuple(range(210, 301, 10)))


def _town_wealth_bundle(value: int) -> str:
    return f"sotr_bundle_town_wealth_{value}"


def _town_growth_of(key: str, tier: int, produces_goods: bool, settlement: bool) -> int:
    if "ruin" in key:
        return 0
    if "jewish_community" in key:   # 0.6.5: +2, +4, +6, +8
        return 2 * min(tier, 4)
    cap = 5 if key.startswith("sotr_gw_") else 4   # great works are tier V
    if key.startswith("sotr_gw_"):
        tier = 5
    if re.search(r"(market|bazaar|port_trade|port_spice)", key):
        return 4 * (min(tier, cap) - 1) if tier >= 2 else 1
    if produces_goods:
        return 2 * min(tier, cap)
    if "port_fish" in key:
        return min(tier, cap)
    if "port_military" in key:
        return 1
    if "_civic_" in key or key.startswith("sotr_gw_"):
        return min(tier, cap)
    if re.search(r"(market|bazaar|port_trade|port_spice)", key):
        return 4 * (min(tier, 4) - 1) if tier >= 2 else 1
    if produces_goods:
        return 2 * min(tier, 4)
    if "port_fish" in key:
        return min(tier, 4)
    if "port_military" in key:
        return 1
    if "_civic_" in key:
        return min(tier, 4)
    if re.search(r"(agriculture|livestock|grazing)", key):
        return min(tier, 4)
    if settlement:
        return tier
    return 0


def _town_wealth(t: _Tables):
    t.append("effects", [[TOWN_WEALTH_EFFECT, "wealth_positive.png", 69, "wealth_negative.png"],
                         [TOWN_GROWTH_EFFECT, "wealth_positive.png", 70, "wealth_negative.png"]], label="town wealth")
    t.append("effect_bonus_value_basic_junction", [[TOWN_WEALTH_EFFECT, "gdp_other"]], (0, 1), "town wealth")
    LOCALISATION[f"effects_description_{TOWN_WEALTH_EFFECT}"] = "Wealth: %n from the town's wealth"
    LOCALISATION[f"effects_description_{TOWN_GROWTH_EFFECT}"] = "Prosperity: +%n a turn"
    bundles, rows = [], []
    for value in TOWN_STEPS:
        key = _town_wealth_bundle(value)
        title = "Town wealth"
        text = ("The wealth stored up in the town over the years, counted as the region's wealth each turn. It grows with "
                "the town's buildings and shrinks under high land taxes; sacking the town takes half of it.")
        bundles.append([key, text, title, "wealth_positive.png", "region"])
        rows.append([key, TOWN_WEALTH_EFFECT, "region_to_region_own", float(value), "start_turn_completed"])
        LOCALISATION[f"effect_bundles_localised_title_{key}"] = title
        LOCALISATION[f"effect_bundles_localised_description_{key}"] = text
    t.append("effects", [[TOWN_PCT_EFFECT, "wealth_positive.png", 69, "wealth_negative.png"]], label="town wealth share")
    t.append("effect_bonus_value_basic_junction", [[TOWN_PCT_EFFECT, "gdp_mod_all"]], (0, 1), "town wealth share")
    LOCALISATION[f"effects_description_{TOWN_PCT_EFFECT}"] = "Wealth: %+n% from the town's wealth"
    for value in TOWN_PCT_STEPS:
        key = f"sotr_bundle_town_pct_{value}"
        title = "Town wealth"
        text = ("The wealth the town has stored up over the years raises the region's wealth: one point for every 20 stored. "
                "It grows with the town's buildings and estates, shrinks under high taxes, and sacking the town takes half of it.")
        bundles.append([key, text, title, "wealth_positive.png", "region"])
        rows.append([key, TOWN_PCT_EFFECT, "region_to_region_own", float(value), "start_turn_completed"])
        LOCALISATION[f"effect_bundles_localised_title_{key}"] = title
        LOCALISATION[f"effect_bundles_localised_description_{key}"] = text
    t.append("effect_bundles", bundles, (0,), "town wealth")
    t.append("effect_bundles_to_effects_junctions", rows, (0, 1, 2), "town wealth")


# --- v0.6.5: sanitation raises population growth ---------------------------------
# The sanitation chain (Leprosarium, Physician, Clinic, Hospital and their
# kin) adds +0.05% a tier to the growth of nobles, burghers and peasants:
# shown on the building with MK1212's own population-growth lines, applied by
# adding the levels to MK1212's growth table at start-up.
SANITATION_GROWTH = 0.0005
SANITATION_LEVELS = {}   # level -> tier (filled by _sanitation_growth)


def _sanitation_growth(t: _Tables):
    SANITATION_LEVELS.clear()
    rows = []
    for r in t.get("building_levels"):
        m = re.search(r"_water_(major|minor)_(\d)$", r[0])
        if m:
            tier = int(m.group(2))
            SANITATION_LEVELS[r[0]] = tier
            for cls in (1, 2, 3):
                v = struct.unpack("<f", struct.pack("<f", SANITATION_GROWTH * tier * 100))[0]   # exact in float32
                rows.append([r[0], f"mk_effect_population_dummy_{cls}", "region_to_region_own", v, v, v])
    if len(SANITATION_LEVELS) < 40:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: only {len(SANITATION_LEVELS)} sanitation levels found")
    t.append("building_effects_junction", rows, (0, 1, 2), "sanitation raises population growth")


# --- v0.7.0: the merchant (agreed 16 December 2026) ---------------------------------
# Attila has three field agents and no varieties of them (no subtype tables), and
# MK1212 uses all three: the Assassin (champion), the Priest (dignitary) and the
# Spy. So the Spy takes over the Assassin's work, and the champion becomes the
# Merchant: fast, recruited at markets and bazaars, with its hostile actions
# gone. What a merchant does is read by the script from where it stands.
MERCHANT_SPEED = 1.5                 # the merchant's movement against the old champion's
MERCHANT_CAP = 10                    # 0.7.4: the ceiling (as MK1212 had it); markets and ports raise the cap from 0
# 0.7.1: the Assassin's actions the Spy takes over, with the effect that unlocks
# each from the merged skill tree. Every other Assassin action goes; the ones
# MK1212's trees never unlocked could not be used anyway.
# 0.7.5 (MK1212's 16 December update): every subculture has its own spy and
# assassin trees, each with two roots. The merged Spy tree keeps, per
# subculture, the spy's intelligence half (left), a sabotage column in the
# middle and the assassin's killing half (right): node base name -> (indent,
# tier). The rest of both trees goes. Links among kept nodes stay as MK1212
# drew them; the two that change shape are redrawn below.
SPY_KEEP = {
    "spy_surveillance": (1.0, 0), "spy_local_agents": (0.0, 1), "spy_subterfuge": (2.0, 1),
    "spy_smuggler": (0.0, 2), "spy_eyes_and_ears": (2.0, 2), "spy_black_market": (1.0, 3),
    "spy_arsonist": (3.0, 0), "spy_sabotage": (3.0, 1), "spy_sapping": (3.0, 2), "spy_papal_intrigue": (3.0, 3),
    "assassin_assassin": (5.0, 0), "assassin_thugs": (4.0, 1), "assassin_determined": (6.0, 1),
    "assassin_terror": (4.0, 2), "assassin_assault_unit": (6.0, 2), "assassin_opportunism": (5.0, 3),
}
SPY_LINK_FIX = {("spy_sabotage", "spy_arsonist"): (3, 1), ("spy_papal_intrigue", "spy_sapping"): (3, 1)}
# The assassin's skills unlock the Spy's copies (or the Spy's own actions)
# through effects of their own: (MK1212's effect, new effect, action, name).
SPY_UNLOCKS = [
    ("att_effect_agent_action_enable_champion_hinder_army_harass_army", "sotr_effect_enable_spy_harass_army",
     "sotr_spy_att_agent_action_champion_hinder_army_harass_army", "Harass Army"),
    ("att_effect_agent_action_enable_champion_hinder_army_assault_unit", "sotr_effect_enable_spy_assault_unit",
     "sotr_spy_att_agent_action_champion_hinder_army_assault_unit", "Assault Unit"),
    ("att_effect_agent_action_enable_champion_hinder_province_guerrilla", "sotr_effect_enable_spy_guerrilla",
     "sotr_spy_att_agent_action_champion_hinder_province_guerrilla", "Guerrilla Activity"),
    ("cha_effect_agent_action_assassinate_enable", "sotr_effect_enable_spy_assassinate",
     "att_agent_action_spy_hinder_character_assassinate", "Assassinate"),
    ("cha_effect_agent_action_exploit_corruption_enable", "sotr_effect_enable_spy_exploit_corruption",
     "att_agent_action_spy_hinder_settlement_exploit_corruption", "Exploit Corruption"),
]
SPY_TAKES = {rec[len("sotr_spy_"):] for _, _, rec, _ in SPY_UNLOCKS if rec.startswith("sotr_spy_")}
# 0.7.4: the merchant's own skills and tree (the old Assassin set), modelled on
# the Priest's: starting skills on the left, a root, three branches and a top.
# skill -> (icon, name, quote, [(effect, scope, level 1, level 2)])
_A = "agent_to_agent_action_"
MERCHANT_SKILLS = {
    "sotr_skill_merchant_trader": ("cha_skill_merchant.png", "Trader", "Buy cheap, sell dear, and keep the ledger honest.",
        [("sotr_effect_enable_merchant_supply_trade", _A + "passive", 1, 1),
         ("sotr_effect_enable_merchant_organise_markets", _A + "assist_province", 1, 1),
         ("sotr_effect_enable_merchant_trade_mission", _A + "hinder_province", 1, 1),
         ("sotr_effect_enable_merchant_acquire_business", _A + "hinder_agent", 1, 1),
         ("att_effect_agent_attribute_zeal_mod", "character_to_character_own", 0, 1)]),
    "sotr_skill_merchant_caravaneer": ("cha_skill_rider.png", "Caravaneer", "The road is long, and the camels know it better than you.",
        [("att_effect_agent_movement_range_mod", "character_to_character_own", 10, 20)]),
    "sotr_skill_merchant_means": ("cha_skill_patron.png", "Man of Means", "Credit opens more doors than swords.",
        [("sotr_effect_enable_merchant_supply_trade", _A + "passive", 1, 1),
         ("sotr_effect_enable_merchant_organise_markets", _A + "assist_province", 1, 1),
         ("sotr_effect_enable_merchant_trade_mission", _A + "hinder_province", 1, 1),
         ("sotr_effect_enable_merchant_acquire_business", _A + "hinder_agent", 1, 1),
         ("att_effect_agent_attribute_zeal_mod", "character_to_character_own", 1, 2)]),
    "sotr_skill_merchant_guild_ties": ("cha_skill_bureaucrat.png", "Guild Ties", "Every guild master owes someone a favour.",
        [("att_effect_building_construction_cost_mod_civic", "character_to_province_own", -5, -10)]),
    "sotr_skill_merchant_banker": ("cha_skill_landowner.png", "Banker", "Lend to princes, and princes will owe you.",
        [("att_effect_economy_gdp_mod_all", "character_to_region_own_provincewide", 5, 10)]),
    "sotr_skill_merchant_bribery": ("cha_skill_racketeer.png", "Bribery", "Every soldier has a price; most are cheap.",
        [("sotr_effect_enable_merchant_bribe_deserters", _A + "hinder_army", 1, 1),
         ("sotr_effect_merchant_bribe_deserters_critical", _A + "own", 0, 20)]),
    "sotr_skill_merchant_cornering": ("cha_skill_extortion.png", "Cornering the Market", "Buy every sack of grain, and name your price.",
        [("sotr_effect_enable_merchant_disrupt_commerce", _A + "hinder_settlement", 1, 1),
         ("sotr_effect_merchant_disrupt_commerce_critical", _A + "own", 0, 20)]),
    "sotr_skill_merchant_sweet_talker": ("cha_skill_sweet_talker.png", "Silver Tongue", "A fair word costs nothing and sells everything.",
        [("att_effect_agent_attribute_authority_mod", "character_to_character_own", 1, 2)]),
    "sotr_skill_merchant_prince": ("cha_skill_politician.png", "Merchant Prince", "Kings borrow from him; cities name streets for him.",
        [("att_effect_economy_gdp_mod_commerce_all", "character_to_region_own_provincewide", 10, 20)]),
}
# node -> (skill, indent, tier, points on creation)
MERCHANT_TREE = {
    "sotr_merchant_trader": ("sotr_skill_merchant_trader", 0.0, 1, 1),
    "sotr_merchant_caravaneer": ("sotr_skill_merchant_caravaneer", 0.0, 2, 1),
    "sotr_merchant_means": ("sotr_skill_merchant_means", 3.5, 0, 0),
    "sotr_merchant_black_market": ("mk_skill_spy_black_market", 2.0, 1, 0),
    "sotr_merchant_guild_ties": ("sotr_skill_merchant_guild_ties", 2.0, 2, 0),
    "sotr_merchant_banker": ("sotr_skill_merchant_banker", 2.0, 3, 0),
    "sotr_merchant_bribery": ("sotr_skill_merchant_bribery", 3.5, 1, 0),
    "sotr_merchant_cornering": ("sotr_skill_merchant_cornering", 3.5, 2, 0),
    "sotr_merchant_smuggler": ("mk_skill_spy_smuggler", 3.5, 3, 0),
    "sotr_merchant_eyes_ears": ("mk_skill_assassin_eyes_ears", 5.0, 1, 0),
    "sotr_merchant_sweet_talker": ("sotr_skill_merchant_sweet_talker", 5.0, 2, 0),
    "sotr_merchant_bodyguard": ("mk_skill_assassin_bodyguard", 5.0, 3, 0),
    "sotr_merchant_prince": ("sotr_skill_merchant_prince", 3.5, 4, 0),
}
MERCHANT_LINKS = [
    ("sotr_merchant_black_market", "sotr_merchant_means", 4, 1),
    ("sotr_merchant_bribery", "sotr_merchant_means", 3, 1),
    ("sotr_merchant_eyes_ears", "sotr_merchant_means", 2, 1),
    ("sotr_merchant_guild_ties", "sotr_merchant_black_market", 3, 1),
    ("sotr_merchant_banker", "sotr_merchant_guild_ties", 3, 1),
    ("sotr_merchant_cornering", "sotr_merchant_bribery", 3, 1),
    ("sotr_merchant_smuggler", "sotr_merchant_cornering", 3, 1),
    ("sotr_merchant_sweet_talker", "sotr_merchant_eyes_ears", 3, 1),
    ("sotr_merchant_bodyguard", "sotr_merchant_sweet_talker", 3, 1),
    ("sotr_merchant_prince", "sotr_merchant_banker", 2, 4),
    ("sotr_merchant_prince", "sotr_merchant_smuggler", 3, 1),
    ("sotr_merchant_prince", "sotr_merchant_bodyguard", 4, 2),
]
# Which merchant action each new effect unlocks or sharpens: effect -> (bonus value, action)
MERCHANT_UNLOCKS = {
    "sotr_effect_enable_merchant_acquire_business": ("active", "sotr_merchant_acquire_business", "Enables: [[col:yellow]]Acquire Business[[/col]]"),
    "sotr_effect_enable_merchant_supply_trade": ("active", "sotr_merchant_supply_trade", "Enables: [[col:yellow]]Supply Trade[[/col]]"),
    "sotr_effect_enable_merchant_organise_markets": ("active", "sotr_merchant_organise_markets", "Enables: [[col:yellow]]Organise Markets[[/col]]"),
    "sotr_effect_enable_merchant_trade_mission": ("active", "sotr_merchant_trade_mission", "Enables: [[col:yellow]]Trade Mission[[/col]]"),
    "sotr_effect_enable_merchant_bribe_deserters": ("active", "sotr_merchant_bribe_deserters", "Enables: [[col:yellow]]Bribe Deserters[[/col]]"),
    "sotr_effect_enable_merchant_disrupt_commerce": ("active", "sotr_merchant_disrupt_commerce", "Enables: [[col:yellow]]Disrupt Commerce[[/col]]"),
    "sotr_effect_merchant_bribe_deserters_critical": ("critical_success_mod", "sotr_merchant_bribe_deserters", "Bribe Deserters: %+n% critical success chance"),
    "sotr_effect_merchant_disrupt_commerce_critical": ("critical_success_mod", "sotr_merchant_disrupt_commerce", "Disrupt Commerce: %+n% critical success chance"),
}
MERCHANT_RECRUIT = r"(_civic_(major|minor)_(market|bazaar)_\d|_port_(trade|spice)_\d)"
_DUMMY = ("att_agent_action_outcome_dummy_failure_critical", "att_agent_action_outcome_dummy_success_critical",
          "att_agent_action_outcome_dummy_failure", "att_agent_action_dummy_failure_opportune",
          "att_agent_action_outcome_dummy_success")
def _hinder(kind):
    return ("att_agent_action_outcome_dummy_cannot_fail", f"att_agent_action_all_failure_critical_{kind}", None,
            f"att_agent_action_all_failure_{kind}", f"att_agent_action_all_failure_opportune_{kind}", None)
# The merchant's five actions: (ability, id, name, description, results, odds).
# results: key -> (actor bundle, target bundle, target turns, bundle effects, outcomes)
MERCHANT_ACTIONS = [
    ("passive_ability", "sotr_merchant_supply_trade", "Supply Trade",
     "[[col:yellow]]Sells provisions to armies in the local region, which replenish faster, also in foreign lands. Raises commerce wealth in the province by 4%.[[/col]]",
     {"cannot_fail": ("sotr_merchant_supply_trade_cannot_fail", "region", 1,
                      [("att_effect_agent_action_outcome_target_army_replenishment_enable_foreign_territroy", "character_to_region_own", 1.0, "actor"),
                       ("att_effect_economy_gdp_mod_commerce_all", "region_to_region_own_provincewide", 4.0, "target")],
                      [("generic_bonus_value", 4.0, "att_effect_agent_action_outcome_target_army_replenishment_increase",
                        "character_to_force_regionwide", False)])},
     ("Supply Trade", "This merchant sells provisions to the armies in his region.",
      "Armies here are being provisioned by a merchant.", "replenishment_positive.png")),
    ("assist_province", "sotr_merchant_organise_markets", "Organise Markets",
     "[[col:yellow]]Organises fairs and markets in the local province: +10% commerce wealth while the merchant stays.[[/col]]",
     {"cannot_fail": ("sotr_merchant_organise_markets_cannot_fail", "province", 1,
                      [("att_effect_economy_gdp_mod_commerce_all", "province_to_region_own", 10.0, "target")], [])},
     ("Organised Markets", "This merchant is organising fairs and markets in the province.",
      "A merchant is organising fairs and markets in this province.", "wealth_positive.png")),
    ("hinder_province", "sotr_merchant_trade_mission", "Trade Mission",
     "[[col:yellow]]Set up once in a foreign capital and it holds while the merchant stays. With a trading partner: a trade mission, first call on the partner's spare goods. With a realm you do not trade with: a caravan contract through a partner you both trade with. The host province gains 4% commerce wealth.[[/col]]",
     {"cannot_fail": ("sotr_merchant_trade_mission_cannot_fail", "province", 1,
                      [("att_effect_economy_gdp_mod_commerce_all", "province_to_region_own", 4.0, "target")], [])},
     ("Trade Mission", "This merchant holds a trade mission in a foreign capital.",
      "A foreign merchant holds a trade mission in this province.", "wealth_positive.png")),
    ("hinder_agent", "sotr_merchant_acquire_business", "Acquire Business",
     "[[col:yellow]]Buys out a rival agent's business, as merchants did in Medieval II: the target leaves the game. Best used on rival merchants holding a trade node or a trade mission.[[/col]]",
     {"success": ("sotr_merchant_acquire_business_success", "character", 1, [],
                  [("target_agent_killed", 0.0, "", "", True)]),
      "critical_success": ("sotr_merchant_acquire_business_critical_success", "character", 1, [],
                           [("target_agent_killed", 0.0, "", "", True)])},
     ("Business Acquired", "This merchant has bought out a rival's business.",
      "This agent's business has been bought out by a rival.", "wealth_positive.png")),
    ("hinder_army", "sotr_merchant_bribe_deserters", "Bribe Deserters",
     "[[col:yellow]]Pays soldiers in the target army to desert: one unit loses 40% of its men; on a critical success, the rest of the army loses some men too.[[/col]]",
     {"success": ("sotr_merchant_bribe_deserters_success", "force", 1, [],
                  [("target_army_damage_single_unit", 40.0, "", "", True)]),
      "critical_success": ("sotr_merchant_bribe_deserters_critical_success", "force", 1, [],
                           [("target_army_damage_single_unit", 40.0, "", "", True),
                            ("target_army_damage_units", 10.0, "", "", True)])},
     ("Bribe Deserters", "This merchant has bought soldiers out of an enemy army.",
      "Soldiers in this army have been bribed to desert.", "replenishment_negative.png")),
    ("hinder_settlement", "sotr_merchant_disrupt_commerce", "Disrupt Commerce",
     "[[col:yellow]]Corners the target settlement's markets: -25% commerce wealth in its province for a turn, -40% for two turns on a critical success.[[/col]]",
     {"success": ("sotr_merchant_disrupt_commerce_success", "region", 1,
                  [("att_effect_economy_gdp_mod_commerce_all", "region_to_region_own_provincewide", -25.0, "target")], []),
      "critical_success": ("sotr_merchant_disrupt_commerce_critical_success", "region", 2,
                           [("att_effect_economy_gdp_mod_commerce_all", "region_to_region_own_provincewide", -40.0, "target")], [])},
     ("Disrupted Commerce", "This merchant has cornered an enemy settlement's markets.",
      "This province's markets have been cornered by a foreign merchant.", "wealth_negative.png")),
]
# New tables' headers, as the base game writes them (GUID, version).
NEW_TABLE_HEADS = {
    "action_results": ("5db0b77c-a3a2-4367-9767-5867647dccc2", 1, "SSSII"),
    "action_results_additional_outcomes": ("58764740-b572-4cf9-b58a-f64ec6a6da15", 3, "SSFOOSOBO"),
    "effect_bonus_value_agent_action_record_junctions": ("b3e393ca-611f-4dfa-9e1c-eae979be7837", 0, "SSS"),
}
NEW_TABLES = {}


def _new_table(table, rows):
    guid, version, schema = NEW_TABLE_HEADS[table]
    head = b"\xfd\xfe\xfc\xff" + _encode("W", guid)
    if version:
        head += b"\xfc\xfd\xfe\xff" + struct.pack("<i", version)
    data = head + b"\x01" + struct.pack("<I", len(rows)) + b"".join(
        _encode(code, value) for row in rows for code, value in zip(schema, row))
    if read_table(data, schema) != rows:
        raise PatchError(f"{SOTR_NAME}: new {table} table did not round-trip")
    return data
MERCHANT_TEXT = ("A trader with goods, letters of credit and friends in foreign courts. Recruited at markets, "
                 "bazaars and trade ports. Set up a Trade Mission once in a trading partner's capital and your realm "
                 "is first in line for its goods while he stays; in the capital of a realm you do not trade with, he "
                 "opens a caravan contract through a partner you both trade with. He can also bribe soldiers to desert "
                 "and corner a rival settlement's markets. At the trade nodes marked on the edges of the map he buys "
                 "the goods of the lands beyond: gold, salt, slaves and ivory from Africa, incense, pepper and cotton "
                 "from the Indian Ocean, silk and horses from the east, furs and wax from the north.")


def _merchants(t: _Tables):
    agents = t.get("agents")
    champ = next((r for r in agents if r[0] == "champion"), None)
    if champ is None:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: MK1212 has no champion agent")
    champ[1] = int(champ[1] * MERCHANT_SPEED)
    champ[7] = MERCHANT_CAP
    t.note("agents", f"[merchant] the champion becomes the merchant: movement {champ[1]}, base cap {MERCHANT_CAP}")
    actions = t.get("agent_actions")
    keep, moved, dropped = [], 0, 0
    names = read_loc(t.read("text/db/agent_actions.loc"))
    for r in actions:
        if r[1] != "champion":
            keep.append(r)
            continue
        keep.append(r)   # 0.7.3: kept; the base game's tables point at these records
        if r[15] in SPY_TAKES:
            new = list(r)
            new[1], new[2], new[15] = "spy", "subterfuge", "sotr_spy_" + r[15]
            keep.append(new)
            for part in ("name", "description"):
                text = names.get(f"agent_actions_localised_action_{part}_{r[15]}")
                if text:
                    LOCALISATION[f"agent_actions_localised_action_{part}_{new[15]}"] = text
            moved += 1
    if moved != len(SPY_TAKES):
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: MK1212's Assassin no longer has all of {sorted(SPY_TAKES)}")
    # The merchant's own five actions.
    results, outcomes, bundles, effects = [], [], [], []
    for ability, uid, name, text, res, (btitle, actor_text, target_text, icon) in MERCHANT_ACTIONS:
        hinder = ability.startswith("hinder_")
        if hinder:
            kind = {"hinder_army": "hinder_army", "hinder_settlement": "hinder_province",
                    "hinder_province": None, "hinder_agent": "hinder_character"}[ability]
        if hinder and kind:
            slots = list(_hinder(kind))
        else:
            slots = [None] + list(_DUMMY)
        order = ["cannot_fail", "critical_failure", "critical_success", "failure", "opportune_failure", "success"]
        for slot, (key, target_scope, turns, bfx, outs) in res.items():
            slots[order.index(slot)] = key
            actor, target = f"sotr_bundle_{key}_actor", f"sotr_bundle_{key}_target"
            results.append([actor, key, target, 1, turns])
            bundles.append([actor, actor_text, btitle, icon, "character"])
            bundles.append([target, target_text, btitle, icon, target_scope])
            for title, desc, b in ((btitle, actor_text, actor), (btitle, target_text, target)):
                LOCALISATION[f"effect_bundles_localised_title_{b}"] = title
                LOCALISATION[f"effect_bundles_localised_description_{b}"] = desc
            for effect, scope, value, who in bfx:
                effects.append([actor if who == "actor" else target, effect, scope, float(value), "start_turn_completed"])
            for i, (outcome, value, effect, scope, affects) in enumerate(outs):
                outcomes.append([outcome, key, float(value), effect, scope, f"{key}_outcome_{i}", "", affects,
                                 "start_round_completed"])
        if None in slots:
            raise PatchError(f"{SOTR_NAME}: merchant action {uid} is missing a result")
        odds = (1.5, 0.5, 1.0) if not (hinder and kind) else (1.25, 0.75, 1.25)
        keep.append([ability, "champion", "zeal", *slots, name, text, None, None, None, None, uid, "zeal", *odds, None])
        LOCALISATION[f"agent_actions_localised_action_name_{uid}"] = name
        LOCALISATION[f"agent_actions_localised_action_description_{uid}"] = text
    actions[:] = keep
    t.note("agent_actions", f"[merchant] {moved} Assassin actions copied to the Spy (the Assassin's own stay, locked); "
                            f"the merchant gets {len(MERCHANT_ACTIONS)} actions of his own")
    t.append("effect_bundles", bundles, (0,), "merchant actions")
    t.append("effect_bundles_to_effects_junctions", effects, (0, 1, 2), "merchant actions")
    NEW_TABLES["db/action_results_tables/sotr_state_of_the_realm"] = (_new_table("action_results", results), "merchant action results")
    NEW_TABLES["db/action_results_additional_outcomes_tables/sotr_state_of_the_realm"] = (
        _new_table("action_results_additional_outcomes", outcomes), "merchant action outcomes")
    _skill_trees(t)
    unlocks = [["active", effect, record] for _, effect, record, _ in SPY_UNLOCKS]
    unlocks += [[bonus, effect, action] for effect, (bonus, action, _) in MERCHANT_UNLOCKS.items()]
    t.append("effects", [[effect, "agent_action.png", 50, "agent_action.png"] for effect in MERCHANT_UNLOCKS],
             label="merchant unlocks")
    for effect, (_, _, text) in MERCHANT_UNLOCKS.items():
        LOCALISATION[f"effects_description_{effect}"] = text
    t.append("effects", [[effect, "agent_action.png", 50, "agent_action.png"] for _, effect, _, _ in SPY_UNLOCKS],
             label="spy unlocks")
    for _, effect, _, name in SPY_UNLOCKS:
        LOCALISATION[f"effects_description_{effect}"] = f"Enables: [[col:yellow]]{name}[[/col]]"
    spy_skills = {r[1] for r in t.get("character_skill_nodes") if r[2] == "mk_spy_skills"}
    new_of = {old: new for old, new, _, _ in SPY_UNLOCKS}
    added = [[r[0], new_of[r[1]], r[2], r[3], r[4]] for r in t.get("character_skill_level_to_effects_junctions")
             if r[0] in spy_skills and r[1] in new_of]
    if {a[1] for a in added} != set(new_of.values()):
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: the merged Spy tree no longer unlocks all of "
                         f"{sorted(set(new_of.values()) - {a[1] for a in added})}")
    t.append("character_skill_level_to_effects_junctions", added, (0, 1, 2, 3), "spy unlocks")
    NEW_TABLES["db/effect_bonus_value_agent_action_record_junctions_tables/sotr_state_of_the_realm"] = (
        _new_table("effect_bonus_value_agent_action_record_junctions", unlocks), "spy actions unlocked by the merged tree")
    LOCALISATION["effects_description_att_effect_agent_enable_recruitment_champion"] = "Enables agent recruitment: Merchants"
    LOCALISATION["effects_description_att_effect_agent_recruitment_cap_champion"] = "Maximum amount of active Merchants increased by %+n"
    for r in t.get("agent_culture_details"):
        if r[0] == "champion":
            LOCALISATION[f"agent_culture_details_onscreen_name_{r[3]}"] = "Merchant"
            LOCALISATION[f"agent_culture_details_description_text_{r[3]}"] = MERCHANT_TEXT
    # Merchants are recruited at markets, bazaars and trade ports; their cap rises with them.
    rows = t.get("building_effects_junction")
    enable = "att_effect_agent_enable_recruitment_champion"
    def market(key):
        return re.search(MERCHANT_RECRUIT, key) is not None
    kept = [row for row in rows if not (row[1] == enable and not market(row[0]))]
    removed = len(rows) - len(kept)
    rows[:] = kept
    have = {row[0] for row in rows if row[1] == enable}
    levels = [r[0] for r in t.get("building_levels") if market(r[0])]
    added = [[k, enable, "province_to_province_own", 1.0, 0.0, 0.0] for k in levels if k not in have]
    added += [[k, "att_effect_agent_recruitment_cap_champion", "faction_to_faction_own", 1.0, 0.0, 0.0] for k in levels]
    t.append("building_effects_junction", added, (0, 1, 2), "merchants at markets, bazaars and trade ports")
    t.note("building_effects_junction", f"[merchant] champion recruitment taken from {removed} other buildings; "
                                        f"{len(levels)} market and trade-port levels recruit merchants")


def _skill_base(row):
    """'mk_skill_m_spy_sapping_eastern_desert' -> 'spy_sapping' (None for other rows)."""
    if not row[7] or not row[7].startswith("att_sub_cult_"):
        return None
    suffix = "_" + row[7][len("att_sub_cult_"):]
    key = row[5]
    if not (key.startswith("mk_skill_") and key.endswith(suffix) and key[10:11] == "_"):
        return None
    return key[len("mk_skill_x_"):-len(suffix)]


def _skill_trees(t: _Tables):
    """One Spy tree per subculture holding spy and assassin skills (0.7.1,
    redone for MK1212's per-subculture trees in 0.7.5); the Assassin's set
    becomes the merchant's."""
    nodes, links = t.get("character_skill_nodes"), t.get("character_skill_node_links")
    sets = ("mk_spy_skills", "mk_assassin_skills")
    per_sub = {}
    for r in nodes:
        base = _skill_base(r) if r[2] in sets else None
        if base in SPY_KEEP:
            per_sub.setdefault(r[7], set()).add(base)
    if not per_sub or any(found != set(SPY_KEEP) for found in per_sub.values()):
        missing = {sub: sorted(set(SPY_KEEP) - found) for sub, found in per_sub.items() if found != set(SPY_KEEP)}
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: MK1212's spy and assassin trees changed shape: {missing or 'none found'}")
    visible = {r[5] for r in nodes if r[2] in sets and r[7] is not None}
    base_of = {}
    keep_nodes = []
    for r in nodes:
        if r[2] not in sets or r[7] is None:
            keep_nodes.append(r)
            continue
        base = _skill_base(r)
        if base in SPY_KEEP:
            r[2], (r[4], r[6]) = "mk_spy_skills", SPY_KEEP[base]
            r[4], r[6] = float(r[4]), float(r[6])
            base_of[r[5]] = base
            keep_nodes.append(r)
    removed = len(nodes) - len(keep_nodes)
    for k, (skill, indent, tier, poc) in MERCHANT_TREE.items():
        keep_nodes.append([None, skill, "mk_assassin_skills", None, float(indent), k, float(tier), None, poc])
    # the merchant's own skills
    t.append("character_skills", [[icon, k, quote, name, None, 0, False, False, False, 0.0]
                                  for k, (icon, name, quote, _) in MERCHANT_SKILLS.items()], (1,), "merchant skills")
    t.append("character_skill_level_details", [[None, None, "x", lvl, k, None, 0] for k in MERCHANT_SKILLS for lvl in (1, 2)],
             (3, 4), "merchant skills")
    fx = []
    for k, (_, name, quote, effects) in MERCHANT_SKILLS.items():
        LOCALISATION[f"character_skills_localised_name_{k}"] = name
        LOCALISATION[f"character_skills_localised_description_{k}"] = quote
        for effect, scope, v1, v2 in effects:
            for lvl, v in ((1, v1), (2, v2)):
                if v:
                    fx.append([k, effect, scope, lvl, float(v)])
    t.append("character_skill_level_to_effects_junctions", fx, (0, 1, 2, 3), "merchant skills")
    nodes[:] = keep_nodes
    t.note("character_skill_nodes", f"[skills] spy and assassin trees merged into the Spy's; {removed} nodes dropped; "
                                    "the Assassin's set becomes the merchant's")
    kept = []
    for l in links:
        if l[0] in visible or l[2] in visible:
            if l[0] not in base_of or l[2] not in base_of:
                continue
            fix = SPY_LINK_FIX.get((base_of[l[0]], base_of[l[2]]))
            if fix:
                l[3], l[4], l[5], l[6] = fix[0], fix[1], 0.0, 0.0
        kept.append(l)
    links[:] = kept
    new = [[a, 1, b, pa, pb, 0.0, 0.0] for a, b, pa, pb in MERCHANT_LINKS]
    t.append("character_skill_node_links", new, (0, 2), "merged spy tree and merchant tree")


def _goods_effects(t: _Tables):
    known = {r[0] for r in t.get("effects")}
    bundles, rows = [], []
    for good, (name, effects, drawbacks) in GOOD_EFFECTS.items():
        for effect, *_ in effects + drawbacks:
            if effect not in known:
                raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: effect {effect} no longer exists in MK1212")
        for level in (1, 2):
            key = _good_bundle(good, level)
            title = (f"Surplus: {name}" if level == 1 else f"Great surplus: {name}")
            text = (f"{name} is plentiful in the realm." if level == 1 else f"{name} is abundant in the realm.")
            bundles.append([key, text, title, "wealth_positive.png", "faction"])
            for effect, scope, small, large in effects:
                rows.append([key, effect, scope, float(small if level == 1 else large), "start_turn_completed"])
            if level == 2:
                for effect, scope, value in drawbacks:
                    rows.append([key, effect, scope, float(value), "start_turn_completed"])
            LOCALISATION[f"effect_bundles_localised_title_{key}"] = title
            LOCALISATION[f"effect_bundles_localised_description_{key}"] = text
    t.append("effect_bundles", bundles, (0,), "surplus bonuses per good")
    t.append("effect_bundles_to_effects_junctions", rows, (0, 1, 2), "surplus bonuses per good")

# --- v0.4.0: the goods model's data ----------------------------------------------
# The script cannot ask the game how much a building produces, so the tables
# are written into it: what every level produces, what levels that require a
# good use of it, and the tier of every settlement's main building.
GOODS_USE = {2: 20, 3: 40}   # building index (tier III = 2) -> use of its required good; IV and above 40
GOODS_GREAT_WORK_USE = 40     # of each of its two goods
# Wine is not a staple: Muslim lands do not drink it and grow little of it. It
# is used only by buildings that need it, such as finished monasteries.
# What every settlement consumes each turn, by its tier (I to IV): rate x tier.
# Agreed 8 December 2026: staples 5/10/15/20 (grain) and 4/8/12/16 (salt,
# timber, rice); everyday goods 3/6/9/12; fine goods 2/4/6/8; luxuries 1/2/3/4.
# No calibration: the numbers are meant as written, so goods the map makes too
# little of (salt, timber today) sit at the price cap until supply grows.
GOODS_BASKET = {
    # staples
    "res_mk_grain": (5, 1), "res_att_salt": (4, 1), "res_rom_timber": (4, 1), "res_sotr_rice": (4, 1),
    # everyday goods
    **{g: (3, 1) for g in ("res_att_industry", "res_sotr_wool", "res_sotr_flax", "res_sotr_cotton", "res_sotr_hemp",
                           "res_rom_oil", "res_sotr_honey", "res_sotr_dates", "res_rom_wine", "res_rom_iron",
                           "res_att_dye", "res_rom_marble", "res_att_gems", "res_cha_cloth")},
    # fine goods
    **{g: (2, 1) for g in ("res_mk_sugar", "res_rom_lead", "res_sotr_paper", "res_sotr_horses", "res_att_slaves")},
    # luxuries
    **{g: (1, 1) for g in ("res_att_spices", "res_rom_textiles", "res_rom_leather", "res_sotr_saffron", "res_sotr_fine_clothing",
                           "res_sotr_incense", "res_sotr_gold", "res_mk_silver", "res_sotr_ivory")},
}
GOODS_NOT_FOR_MUSLIMS = ("res_rom_wine",)
MUSLIM_RELIGIONS = ("att_rel_semitic_paganism", "mk_rel_shia_islam", "mk_rel_ibadi_islam", "cha_rel_islam")
PRICE_FLOOR, PRICE_CEILING, PRICE_STEP = 0.5, 2.0, 0.1


def _lua_table(name, mapping):
    def value(v):
        if isinstance(v, dict):
            return "{" + ",".join(f'["{k}"]={value(x)}' for k, x in sorted(v.items())) + "}"
        if isinstance(v, float):
            return repr(round(v, 3))
        return str(v)
    return f"{name} = {{\n" + ",\n".join(f'  ["{k}"]={value(v)}' for k, v in sorted(mapping.items())) + "\n}\n"


EFFECT_WORDS = {
    "att_effect_growth_all": ("growth", False),
    "att_effect_force_army_campaign_attrition_desert_resistance": ("desert attrition", True),
    "att_effect_force_army_campaign_attrition_snow_resistance": ("snow attrition", True),
    "att_effect_force_army_campaign_siege_defend_holdout_time": ("turns holding out under siege", False),
    "att_effect_economy_gdp_mod_subsistence": ("subsistence wealth", True),
    "att_effect_public_order_base": ("public order", False),
    "att_effect_agent_recruitment_cost_mod": ("agent cost", True),
    "att_effect_economy_gdp_mod_commerce_all": ("commerce wealth", True),
    "att_effect_economy_gdp_mod_culture": ("culture wealth", True),
    "att_effect_public_order_penalty_other_religions": ("unrest from other religions", True),
    "att_effect_economy_gdp_mod_all": ("wealth", True),
    "att_effect_economy_corruption_mod": ("corruption", True),
    "att_effect_building_construction_cost_mod_industry_and_agriculture": ("farm and industry building cost", True),
    "att_effect_building_construction_cost_mod_ports": ("port building cost", True),
    "att_effect_building_construction_cost_mod_settlements": ("settlement building cost", True),
    "att_effect_building_construction_cost_mod_civic": ("civic building cost", True),
    "att_effect_building_construction_cost_mod_religious": ("religious building cost", True),
    "att_effect_force_army_campaign_upkeep_cost_melee_infantry": ("melee infantry upkeep", True),
    "att_effect_economy_gdp_mod_industry": ("industry wealth", True),
    "att_effect_religion_conversion_state": ("conversion to the realm's faith a turn", False),
    "att_effect_force_army_campaign_recruitment_cost_cavalry": ("cavalry cost", True),
    "att_effect_force_navy_campaign_upkeep_naval": ("navy upkeep", True),
    "att_effect_economy_gdp_mod_agriculture_and_livestock": ("farming and herding wealth", True),
    "att_effect_economy_gdp_mod_commerce_land": ("land trade wealth", True),
    "att_effect_technology_research_points_mod": ("research", True),
    "att_effect_force_all_campaign_recruitment_cost_heavy": ("heavy unit cost", True),
    "att_effect_force_army_campaign_recruitment_cost_land": ("land unit cost", True),
    "att_effect_force_navy_campaign_recruitment_cost_naval": ("ship cost", True),
    "att_effect_building_construction_cost_mod": ("building cost", True),
    "mk_effect_province_garrison_building_upkeep": ("garrison building upkeep", True),
    "mk_effect_province_religious_building_upkeep": ("religious building upkeep", True),
    "att_effect_force_army_campaign_upkeep_land": ("army upkeep", True),
    "att_effect_force_all_campaign_recruitment_cost_all": ("unit cost", True),
}


def _bonus_text(good):
    _, effects, drawbacks = GOOD_EFFECTS[good]
    parts = []
    for effect, _, small, large in effects:
        words, pct = EFFECT_WORDS.get(effect, (effect, False))
        unit = "%" if pct else ""
        values = f"{small:+d}{unit}" if small == large else f"{small:+d}{unit} / {large:+d}{unit}"
        parts.append(f"{values} {words}")
    text = "; ".join(parts)
    for effect, _, value in drawbacks:
        words, pct = EFFECT_WORDS.get(effect, (effect, False))
        text += f"; a great surplus also brings {value:+d}{'%' if pct else ''} {words}"
    return text


def _good_names(t, goods):
    names = {}
    try:
        names.update(read_loc(t.read("text/db/resources.loc")))
    except Exception:
        pass
    names.update(LOC_OVERRIDES.get("text/db/resources.loc", {}))
    names.update(LOCALISATION)
    out = {}
    for good in goods:
        out[good] = (GOOD_EFFECTS.get(good, (None,))[0] or names.get(f"resources_onscreen_text_{good}")
                     or good.split("_", 2)[-1].replace("_", " ").title())
    return out


def _lua_strings(name, mapping):
    def q(text):
        return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'
    return f"{name} = {{\n" + ",\n".join(f'  ["{k}"]={q(v)}' for k, v in sorted(mapping.items())) + "\n}\n"


def _goods_data(t: _Tables):
    global GOODS_LUA_DATA
    levels = {r[0]: r for r in t.get("building_levels")}
    produces = {r[0]: r[2] for r in t.get("effect_bonus_value_resource_junction") if r[1] == "production"}
    base = {r[0]: r[1] for r in t.get("commodities")}
    prod = {}
    for r in t.get("building_effects_junction"):
        if r[1] in produces and r[0] in levels and r[3] > 0:
            good = produces[r[1]]
            prod.setdefault(r[0], {})
            prod[r[0]][good] = prod[r[0]].get(good, 0) + int(round(r[3]))
    use = {}
    for key, r in levels.items():
        good = r[LEVEL_RESOURCE]
        if not good:
            continue
        if key.startswith("sotr_gw_"):
            entry = {good: GOODS_GREAT_WORK_USE}
            under = levels.get(COPY_SOURCE.get(key, ""), [None] * 30)[LEVEL_RESOURCE]
            if under:
                entry[under] = entry.get(under, 0) + GOODS_GREAT_WORK_USE
            use[key] = entry
        else:
            use[key] = {good: GOODS_USE.get(r[2], 40) if r[2] >= 2 else 20}
    tier = {}
    for key, r in levels.items():
        chain = r[1]
        if chain.endswith(("_castle", "_town")) or "_city" in chain or chain.endswith("_settlement"):
            if "ruins" not in key and r[2] > 0:
                tier[key] = r[2]
    TOWN_GROWTH.clear()
    display = []
    # a level's tier is the place of its level index in its chain, ruins not counted
    by_chain = {}
    for key, r in levels.items():
        by_chain.setdefault(r[1], []).append((int(r[2]), key))
    rank = {}
    for chain, items in by_chain.items():
        places = sorted({i for i, key in items if "ruin" not in key})
        for i, key in items:
            if "ruin" not in key:
                rank[key] = places.index(i) + 1
    for key, r in levels.items():
        chain = r[1]
        settlement = chain.endswith(("_castle", "_town")) or "_city" in chain or chain.endswith("_settlement")
        v = _town_growth_of(key, rank.get(key, int(r[2]) + 1), key in prod, settlement)
        if v > 0:
            TOWN_GROWTH[key] = v
            display.append([key, TOWN_GROWTH_EFFECT, "building_to_building_own", float(v), 0.0, 0.0])
    t.append("building_effects_junction", display, (0, 1, 2), "town wealth a turn shown on buildings")
    lua = ("-- generated by State of the Realm from the game's tables\n"
           + _lua_table("SOTR_GOODS_BASE", {g: float(v) for g, v in base.items()})
           + _lua_table("SOTR_GOODS_PROD", prod)
           + _lua_table("SOTR_GOODS_USE", use)
           + _lua_table("SOTR_GOODS_TIER", tier)
           + _lua_table("SOTR_BUILDING_GROWTH", {k: float(v) for k, v in BUILDING_GROWTH.items()})
           + f"SOTR_POP_GROWTH_MIN, SOTR_POP_GROWTH_MAX = {min(POP_GROWTH_STEPS)}, {max(POP_GROWTH_STEPS)}\n"
           + _lua_table("SOTR_TOWN_WEALTH_RULES", TOWN_WEALTH)
           + _lua_table("SOTR_TOWN_GROWTH", TOWN_GROWTH)
           + _lua_table("SOTR_SANITATION_LEVELS", SANITATION_LEVELS)
           + f"SOTR_SANITATION_GROWTH = {SANITATION_GROWTH}\n"
           + "SOTR_TOWN_TAX = {" + ", ".join(f"[{k}]={v}" for k, v in TOWN_TAX.items()) + "}\n"
           + "SOTR_TOWN_STEPS = {" + ", ".join(str(v) for v in TOWN_STEPS) + "}\n"
           + "SOTR_TOWN_PCT_STEPS = {" + ", ".join(str(v) for v in TOWN_PCT_STEPS) + "}\n"
           + _lua_table("SOTR_GOODS_BASKET", {g: {"rate": float(r), "from": f, "halal": 0 if g in GOODS_NOT_FOR_MUSLIMS else 1}
                                              for g, (r, f) in GOODS_BASKET.items()})
           + _lua_table("SOTR_GOODS_MUSLIM", {r: 1 for r in MUSLIM_RELIGIONS})
           + _lua_strings("SOTR_GOODS_NAMES", _good_names(t, base))
           + _lua_strings("SOTR_GOODS_BONUS_TEXT", {g: _bonus_text(g) for g in GOOD_EFFECTS})
           + "SOTR_GOODS_BUNDLES = {\n" + ",\n".join(f'  ["{g}"]={{"{_good_bundle(g, 1)}", "{_good_bundle(g, 2)}"}}'
                                                     for g in sorted(GOOD_EFFECTS)) + "\n}\n"
           + _lua_strings("SOTR_GOODS_DEFICIT", {g: _deficit_bundle(g) for g in GOOD_DEFICITS})
           + _lua_strings("SOTR_GOODS_DEFICIT_TEXT", {g: _deficit_text(g) for g in GOOD_DEFICITS})
           + _lua_table("SOTR_LUXURY_SHORT", {g: 1 for g in LUXURY_DEFICITS})
           + "SOTR_LUXURY_BUNDLES = {" + ", ".join(f'"{_luxury_bundle(n)}"' for n in range(1, LUXURY_DEFICIT_CAP + 1)) + "}\n"
           + _lua_strings("SOTR_COIN_BUNDLES", {k: _coin_bundle(k) for k in COIN_BUNDLES})
           + _lua_table("SOTR_COIN_METALS", COIN_METALS)
           + _lua_table("SOTR_COIN_MINTS", {k: i + 1 for i, k in enumerate(MINT_LEVELS)})
           + f"SOTR_COIN_MINT_BONUS, SOTR_COIN_MINT_CAP, SOTR_COIN_KEEP, SOTR_COIN_HORIZON = {COIN_MINT_BONUS}, {COIN_MINT_CAP}, {COIN_KEEP}, {COIN_HORIZON}\n"
           + f"SOTR_COIN_HIGH, SOTR_COIN_LOW = {COIN_HIGH}, {COIN_LOW}\n"
           + f"SOTR_SURPLUS_SMALL, SOTR_SURPLUS_LARGE = {SURPLUS_SMALL}, {SURPLUS_LARGE}\n"
           + "SOTR_TRADE_STEPS = {" + ", ".join(str(v) for v in TRADE_WEALTH_STEPS) + "}\n"
           + f"SOTR_TRADE_MOD_MIN, SOTR_TRADE_MOD_MAX = {min(TRADE_MOD_STEPS)}, {max(TRADE_MOD_STEPS)}\n"
           + f"SOTR_SLAVE_MARKET_INFLOW, SOTR_SLAVES_PER_GOOD, SOTR_SLAVE_DECAY = {SLAVE_MARKET_INFLOW}, {SLAVES_PER_GOOD}, {SLAVE_DECAY}\n"
           + "SOTR_SLAVE_SUGAR = {" + ", ".join(f"[{k}]={v}" for k, v in SLAVE_SUGAR.items()) + "}\n"
           + "SOTR_SLAVE_SHARES = {" + ", ".join(f"{{{a}, {b}, {c}}}" for a, b, c in SLAVE_SHARES) + "}\n"
           + f"SOTR_PRICE_FLOOR, SOTR_PRICE_CEILING, SOTR_PRICE_STEP = {PRICE_FLOOR}, {PRICE_CEILING}, {PRICE_STEP}\n")
    GOODS_LUA_DATA = lua.encode()
    GOOD_NAMES_ALL.clear(); GOOD_NAMES_ALL.update(base)
    GOODS_SUMMARY.update(produce=len(prod), use=len(use), tiers=len(tier), goods=len(base))


# ===========================================================================
# v0.8.0: province estates
# ===========================================================================
# Attila has no buildings outside the settlement, so a province's estates are
# kept by the script: ten slots per province, shown in a Province panel beside
# the settlement's own ten (MK1212 has one settlement per province). Each
# estate has four tiers. A tier's effects are an effect bundle on the region,
# copied where possible from the settlement building it replaces; its goods and
# wealth are counted by the script, and its population growth is added to
# MK1212's own. Farms, resource buildings and monasteries leave the settlement
# build menu (buildings already standing stay).
#
# Slots: 1 religious, 1 guild, 2 infrastructure, 1 special resource; 2 coastal
# on a coast or a large lake, 3 on an island, none inland; the rest farmland.
EST_TOTAL, EST_TIERS = 10, 4
EST_FERTILITY = 3           # a region's fertility, for farm wealth that scales with it
EST_FIXED_SLOTS = ("religious", "guild", "infra", "infra", "special")
# Region (without att_reg_): (zone, coastal slots). Zones choose the crops a
# province can grow: N north, W west and central Europe, M Mediterranean,
# I Iberia and the Maghreb, L the Levant, Egypt and Iraq, A Arabia and the Horn,
# P Persia, the Caucasus and Khorasan, S the steppe, D the desert.
EST_REGIONS = {
    "aegyptus_alexandria": ("L", 2), "aegyptus_berenice": ("A", 2), "aegyptus_oxyrhynchus": ("L", 0),
    "aethiopia_adulis": ("A", 2), "aethiopia_aksum": ("A", 0), "aethiopia_pachoras": ("D", 0),
    "africa_carthago": ("I", 2), "africa_constantina": ("I", 2), "africa_hadrumentum": ("I", 2),
    "aquitania_avaricum": ("W", 0), "aquitania_burdigala": ("W", 2), "aquitania_elusa": ("W", 2),
    "arabia_felix_eudaemon": ("A", 2), "arabia_felix_omana": ("A", 2), "arabia_felix_zafar": ("A", 2),
    "arabia_magna_dumatha": ("D", 0), "arabia_magna_hira": ("A", 2), "arabia_magna_yathrib": ("A", 2),
    "armenia_duin": ("P", 0), "armenia_payttakaran": ("P", 2), "armenia_tosp": ("P", 0),
    "asia_cyzicus": ("M", 2), "asia_ephesus": ("M", 2), "asia_synnada": ("M", 0),
    "asorstan_arbela": ("L", 0), "asorstan_ctesiphon": ("L", 0), "asorstan_meshan": ("L", 2),
    "baetica_corduba": ("I", 0), "baetica_hispalis": ("I", 2), "baetica_malaca": ("I", 2),
    "belgica_augusta_treverorum": ("W", 0), "belgica_colonia_agrippina": ("N", 2), "belgica_durocorterum": ("N", 2),
    "bithynia_amasea": ("M", 2), "bithynia_ancyra": ("M", 0), "bithynia_nicomedia": ("M", 2),
    "britannia_inferior_eboracum": ("N", 2), "britannia_inferior_lindum": ("N", 2),
    "britannia_inferior_segontium": ("N", 2), "britannia_superior_camulodunon": ("N", 2),
    "britannia_superior_corinium": ("N", 2), "britannia_superior_londinium": ("N", 2),
    "caledonia_et_hibernia_eblana": ("N", 3), "caledonia_et_hibernia_eildon": ("N", 2),
    "caledonia_et_hibernia_tuesis": ("N", 2),
    "cappadocia_caesarea_eusebia": ("P", 0), "cappadocia_melitene": ("P", 0), "cappadocia_trapezus": ("M", 2),
    "carthaginensis_carthago_nova": ("I", 2), "carthaginensis_segobriga": ("I", 2), "carthaginensis_toletum": ("I", 0),
    "caucasia_gabala": ("P", 2), "caucasia_kotais": ("M", 2), "caucasia_mtskheta": ("P", 0),
    "cilicia_iconium": ("M", 0), "cilicia_myra": ("M", 2), "cilicia_tarsus": ("M", 2),
    "dacia_apulum": ("W", 0), "dacia_petrodava": ("N", 0), "dacia_romula": ("W", 0),
    "dalmatia_domavia": ("M", 0), "dalmatia_salona": ("M", 2), "dalmatia_siscia": ("W", 0),
    "dardania_scupi": ("M", 2), "dardania_serdica": ("M", 0), "dardania_viminacium": ("M", 0),
    "frisia_angulus": ("N", 2), "frisia_flevum": ("N", 2), "frisia_tulifurdum": ("N", 0),
    "gallaecia_asturica": ("I", 2), "gallaecia_bracara": ("I", 2), "gallaecia_brigantium": ("I", 2),
    "germania_aregelia": ("N", 0), "germania_lupfurdum": ("N", 0), "germania_uburzis": ("W", 0),
    "germano_sarmatia_duna": ("N", 2), "germano_sarmatia_oium": ("N", 2), "germano_sarmatia_palteskja": ("N", 0),
    "gothiscandza_ascaucalis": ("N", 0), "gothiscandza_gothiscandza": ("N", 2), "gothiscandza_rugion": ("N", 2),
    "hercynia_budorgis": ("N", 0), "hercynia_casurgis": ("W", 0), "hercynia_nitrahwa": ("W", 0),
    "hyperborea_kariskos": ("N", 0), "hyperborea_moramar": ("N", 0), "hyperborea_sylis": ("N", 0),
    "italia_fiorentia": ("M", 2), "italia_neapolis": ("M", 2), "italia_roma": ("M", 2),
    "khwarasan_abarshahr": ("P", 2), "khwarasan_harey": ("P", 0), "khwarasan_merv": ("P", 0),
    "libya_augila": ("D", 0), "libya_paraetonium": ("D", 2), "libya_ptolemais": ("I", 2),
    "liguria_genua": ("M", 2), "liguria_mediolanum": ("M", 0), "liguria_segusio": ("W", 0),
    "lugdunensis_lugdunum": ("W", 0), "lugdunensis_rotomagus": ("W", 2), "lugdunensis_turonum": ("W", 2),
    "lusitania_emerita_augusta": ("I", 0), "lusitania_olisipo": ("I", 2), "lusitania_pax_augusta": ("I", 2),
    "macedonia_corinthus": ("M", 2), "macedonia_dyrrhachium": ("M", 2), "macedonia_thessalonica": ("M", 2),
    "magna_graecia_rhegium": ("M", 2), "magna_graecia_syracusae": ("M", 3), "magna_graecia_tarentum": ("M", 2),
    "makran_harmosia": ("A", 2), "makran_phra": ("D", 0), "makran_pura": ("A", 2),
    "mauretania_caesarea": ("I", 2), "mauretania_tamousiga": ("I", 2), "mauretania_tingis": ("I", 2),
    "maxima_sequanorum_argentoratum": ("W", 0), "maxima_sequanorum_octodurus": ("W", 0),
    "maxima_sequanorum_vesontio": ("W", 0),
    "media_atropatene_ecbatana": ("P", 0), "media_atropatene_ganzaga": ("P", 0), "media_atropatene_rhaga": ("P", 2),
    "mediterraneus_occidentalis_ajax": ("M", 3), "mediterraneus_occidentalis_caralis": ("M", 3),
    "mediterraneus_occidentalis_palma": ("I", 3), "mediterraneus_orientalis_constantia": ("L", 3),
    "mediterraneus_orientalis_gortyna": ("M", 3), "mediterraneus_orientalis_rhodes": ("M", 3),
    "narbonensis_aquae_sextiae": ("M", 2), "narbonensis_narbo": ("M", 2), "narbonensis_vienna": ("W", 0),
    "osroene_amida": ("L", 0), "osroene_edessa": ("L", 0), "osroene_nisibis": ("L", 0),
    "palaestinea_aelia_capitolina": ("L", 2), "palaestinea_aila": ("D", 2), "palaestinea_nova_trajana_bostra": ("L", 0),
    "pannonia_savaria": ("W", 0), "pannonia_sirmium": ("W", 0), "pannonia_sopianae": ("W", 0),
    "persis_behdeshir": ("P", 0), "persis_siraf": ("P", 2), "persis_stakhr": ("P", 0),
    "phazania_cydamus": ("D", 0), "phazania_dimmidi": ("D", 0), "phazania_garama": ("D", 0),
    "raetia_et_noricum_augusta_vindelicorum": ("W", 0), "raetia_et_noricum_iuvavum": ("W", 0),
    "raetia_et_noricum_virunum": ("W", 0),
    "sarmatia_asiatica_anacopia": ("S", 2), "sarmatia_asiatica_samandar": ("S", 2), "sarmatia_asiatica_tanais": ("S", 2),
    "sarmatia_europaea_chersonessus": ("M", 2), "sarmatia_europaea_gelonus": ("S", 0), "sarmatia_europaea_olbia": ("S", 2),
    "scandza_alabu": ("N", 2), "scandza_hafn": ("N", 3), "scandza_hrefnesholt": ("N", 2),
    "scythia_bolghar": ("N", 0), "scythia_ra": ("S", 0), "scythia_sarai": ("S", 2),
    "spahan_issatis": ("D", 0), "spahan_spahan": ("P", 0), "spahan_susa": ("L", 2),
    "syria_antiochia": ("L", 2), "syria_emesa": ("L", 0), "syria_tyrus": ("L", 2),
    "tarraconensis_caesaraugusta": ("I", 0), "tarraconensis_pompaelo": ("I", 2), "tarraconensis_tarraco": ("I", 2),
    "thracia_constantinopolis": ("M", 2), "thracia_marcianopolis": ("M", 2), "thracia_trimontium": ("M", 2),
    "transcarpathia_arheimar": ("N", 0), "transcarpathia_belz": ("N", 0), "transcarpathia_leopolis": ("N", 0),
    "transcaspia_dahistan": ("S", 2), "transcaspia_kath": ("S", 2), "transcaspia_siahkuh": ("S", 2),
    "tripolitana_leptis_magna": ("I", 2), "tripolitana_macomades": ("D", 2), "tripolitana_sabrata": ("I", 2),
    "venetia_aquileia": ("M", 2), "venetia_ravenna": ("M", 2), "venetia_verona": ("M", 2),
}
EST_RESOURCE_TABLE = "start_pos_region_slot_templates"


def _est_wes(branch, n):
    return f"mk_bld_weskingdoms_agriculture_{branch}_{n}"


def _est_res(name, first=None, rest=None):
    first = first or name
    rest = rest or name
    return (f"att_bld_all_resources_{first}_1", f"att_bld_all_resources_{rest}_2",
            f"att_bld_all_resources_{rest}_3", f"att_bld_all_resources_{rest}_4")


EST_FARM1 = _est_wes("generic", 1)
# key: name, slot, tier names, source levels (one per tier), and options:
#   goods      {good: (t1..t4)} replaces the sources' own goods
#   scale      (t1..t4) multiplies a source's effects, goods and wealth
#   extra      [(effect, scope, (t1..t4))] added to the bundle
#   wealth     (t1..t4) replaces the sources' wealth
#   cost/turns (t1..t4) replace the sources' own
#   zones      zones that may build it; resources: region resources that may
#   muslim     True: only Muslim realms; False: never Muslim realms
#   coastal    True: only coastal provinces
EST_CHAINS = {
    # --- farmland -------------------------------------------------------------
    "grain": dict(name="Grain Fields", slot="farm", tiers=("Farmstead", "Wheat Fields", "Great Fields", "Granary Estate"), stage=("Farm", "", "", ""),
                  src=(EST_FARM1, _est_wes("grain", 2), _est_wes("grain", 3), _est_wes("grain", 4)),
                  text="Wheat, barley and rye: the bread of the province."),
    "cattle": dict(name="Cattle Pasture", slot="farm", tiers=("Common Pasture", "Cattle Farm", "Cattle Ranch", "Great Herds"),
                   src=(EST_FARM1, _est_wes("cattle", 2), _est_wes("cattle", 3), _est_wes("cattle", 4)),
                   goods={"res_mk_grain": (5, 0, 0, 0)}, text="Oxen for the plough, cows for milk and meat."),
    "sheep": dict(name="Sheepfold", slot="farm", tiers=("Common Grazing", "Sheep Farm", "Sheep Run", "Great Flocks"),
                  src=(EST_FARM1, _est_wes("sheep", 2), _est_wes("sheep", 3), _est_wes("sheep", 4)),
                  goods={"res_sotr_wool": (10, 20, 30, 40)}, text="Wool for the weavers, mutton for the table."),
    "pigs": dict(name="Pig Farm", slot="farm", tiers=("Pannage", "Pig Farm", "Piggery", "Great Piggery"),
                 src=(EST_FARM1, _est_wes("pigs", 2), _est_wes("pigs", 3), _est_wes("pigs", 4)), muslim=False,
                 goods={"res_mk_grain": (5, 0, 0, 0)}, text="Pigs fattened on acorns in the woods."),
    "horses": dict(name="Stud Farm", slot="farm", tiers=("Paddock", "Stud Farm", "Great Stud", "Royal Stud"),
                   src=(EST_FARM1, "sotr_bld_weskingdoms_agriculture_horses_2", "sotr_bld_weskingdoms_agriculture_horses_3",
                        "sotr_bld_weskingdoms_agriculture_horses_4"),
                   goods={"res_sotr_horses": (10, 20, 30, 40)}, text="Horses bred for war and for the road."),
    "timber": dict(name="Woodland", slot="farm", tiers=("Coppice", "Logging Camp", "Timber Yards", "Managed Forest"),
                   src=_est_res("wood"), zones="NWMIPSL", text="Timber for building, ships and fuel."),
    "royal": dict(name="Royal Reserve", slot="farm", tiers=("Hunting Grounds", "Chase", "Royal Forest", "Royal Reserve"),
                  src=_est_res("furs"), scale=(0.5, 0.5, 0.5, 0.5), zones="NWMIPS",
                  goods={"res_rom_leather": (5, 10, 15, 20)},   # 0.8.18: 5, 10, 15, 20 furs
                  extra=[("att_effect_public_order_base", "province_to_province_own", (1, 1, 2, 3))],
                  text="Woods kept for the hunt of the crown and its nobles; game, furs and loyalty."),
    "flax": dict(name="Flax Fields", slot="farm", tiers=("Flax Plots", "Flax Fields", "Flax Farm", "Great Flax Farm"),
                 src=(EST_FARM1, _est_wes("grain", 2), "sotr_bld_weskingdoms_agriculture_flax_3",
                      "sotr_bld_weskingdoms_agriculture_flax_4"),
                 goods={"res_sotr_flax": (10, 20, 30, 40)}, zones="NWMIL", text="Flax, retted and spun into linen."),
    "hemp": dict(name="Hemp Fields", slot="farm", tiers=("Hemp Plots", "Hemp Fields", "Hemp Farm", "Great Hemp Farm"),
                 src=(EST_FARM1, _est_wes("grain", 2), "sotr_bld_weskingdoms_agriculture_hemp_3",
                      "sotr_bld_weskingdoms_agriculture_hemp_4"),
                 goods={"res_sotr_hemp": (10, 20, 30, 40)}, zones="NWM", text="Hemp for rope, sailcloth and sacking."),
    "cotton": dict(name="Cotton Fields", slot="farm", tiers=("Cotton Plots", "Cotton Fields", "Cotton Farm", "Cotton Plantation"),
                   src=(EST_FARM1, _est_wes("grain", 2), "sotr_bld_arakingdoms_agriculture_cotton_3",
                        "sotr_bld_arakingdoms_agriculture_cotton_4"),
                   goods={"res_sotr_cotton": (10, 20, 30, 40)}, zones="ILAP", text="Cotton, picked and ginned for the weavers."),
    "rice": dict(name="Rice Paddies", slot="farm", tiers=("Rice Plots", "Rice Paddies", "Irrigated Paddies", "Great Rice Fields"),
                 src=(EST_FARM1, _est_wes("grain", 2), "sotr_bld_arakingdoms_agriculture_rice_3",
                      "sotr_bld_arakingdoms_agriculture_rice_4"),
                 goods={"res_sotr_rice": (10, 20, 30, 40)}, zones="ILP", text="Rice, grown in flooded, irrigated fields."),
    "dates": dict(name="Date Groves", slot="farm", tiers=("Oasis Gardens", "Date Grove", "Palm Groves", "Great Date Groves"),
                  src=(EST_FARM1, _est_wes("grain", 2), "sotr_bld_arakingdoms_agriculture_dates_3",
                       "sotr_bld_arakingdoms_agriculture_dates_4"),
                  goods={"res_sotr_dates": (10, 20, 30, 40)}, wealth=(30, 45, 100, 200), wealth_from="agriculture",
                  zones="ADL", text="Dates, food of the oasis and the caravan."),
    # --- special resource -------------------------------------------------------
    "iron": dict(name="Iron Mine", slot="special", tiers=("Bog Iron Pits", "Iron Mine", "Deep Iron Mine", "Iron Mines & Forges"),
                 src=("att_bld_all_resources_iron_1",) + tuple(f"att_bld_all_resources_iron_blacksmith_{n}" for n in (2, 3, 4)),
                 resources=("att_major_iron",), text="Iron ore, smelted for arms, tools and nails."),
    "gold": dict(name="Gold Mine", slot="special", tiers=("Gold Panning", "Gold Mine", "Deep Gold Mine", "Great Gold Mines"),
                 src=("att_bld_all_resources_gold_1",) + tuple(f"att_bld_all_resources_gold_mine_{n}" for n in (2, 3, 4)),
                 resources=("att_major_gold",), text="Gold, for coin, ornament and the treasury."),
    "silver": dict(name="Silver Mine", slot="special", tiers=("Silver Diggings", "Silver Mine", "Deep Silver Mine", "Great Silver Mines"),
                   src=("sotr_bld_all_resources_silver_1",) + tuple(f"sotr_bld_all_resources_silver_mine_{n}" for n in (2, 3, 4)),
                   resources=("att_major_gold", "att_major_iron", "att_major_dyes", "att_major_marble"),
                   text="Silver, the metal of Europe's coinage."),
    "copper": dict(name="Copper Mine", slot="special", tiers=("Copper Diggings", "Copper Mine", "Deep Copper Mine", "Great Copper Mines"),
                   src=_est_res("dyes"), resources=("att_major_dyes",), text="Copper for bronze, brass and bells."),
    "glass": dict(name="Glass Sands", slot="special", tiers=("Sand Pits", "Glass Sands", "Glass Furnaces", "Great Glassworks"),
                  src=_est_res("lead"), resources=("att_major_lead",), text="Sand and ash, melted into glass."),
    "stone": dict(name="Stone Quarry", slot="special", tiers=("Stone Pits", "Quarry", "Great Quarry", "Masons' Quarries"),
                  src=("att_bld_all_resources_marble_1",) + tuple(f"att_bld_all_resources_marble_mason_{n}" for n in (2, 3, 4)),
                  resources=("att_major_marble",), text="Stone for walls, churches and bridges."),
    "salt": dict(name="Salt Mine", slot="special", tiers=("Brine Springs", "Salt Mine", "Deep Salt Mine", "Great Salt Mines"),
                 src=_est_res("salt"), resources=("att_major_salt",), zones="D",
                 text="Rock salt and brine, to keep meat and fish through the winter."),
    "wax": dict(name="Bee Gardens", slot="special", tiers=("Wild Hives", "Bee Gardens", "Forest Apiaries", "Great Apiaries"),
                src=_est_res("gems"), resources=("att_major_gems",), text="Beeswax for the candles of church and court."),
    "furs": dict(name="Fur Trapping", slot="special", tiers=("Trap Lines", "Fur Trappers", "Fur Traders' Posts", "Great Fur Grounds"),
                 src=_est_res("furs"), resources=("att_major_furs",), zones="NS", text="Furs from the northern forests and the steppe."),
    "forest": dict(name="Great Forest", slot="special", tiers=("Old Woods", "Great Forest", "Shipwrights' Forest", "Crown Forest"),
                   src=_est_res("wood"), resources=("att_major_wood",), text="The tall timber the shipyards and cathedrals need."),
    "wine": dict(name="Vineyards", slot="special", tiers=("Vines", "Vineyard", "Great Vineyard", "Famous Vineyards"),
                 src=("att_bld_all_resources_orchards_1",) + tuple(f"att_bld_all_resources_orchards_vineyard_{n}" for n in (2, 3, 4)),
                 goods={"res_rom_wine": (20, 40, 60, 80)}, resources=("att_major_wine",), zones="WMI",
                 text="Wine for the table, the market and the Mass."),
    "olives": dict(name="Olive Groves", slot="special", tiers=("Olive Trees", "Olive Grove", "Olive Presses", "Great Olive Groves"),
                   src=_est_res("olives"), resources=("att_major_olives",), zones="MIL", text="Oil for food, lamps and soap."),
    "silk": dict(name="Mulberry Groves", slot="special", tiers=("Mulberry Trees", "Silkworm Sheds", "Silk Farms", "Great Silk Estates"),
                 src=_est_res("silk"), resources=("att_major_silk",), zones="MLP", text="Silkworms fed on mulberry leaves."),
    "sugar": dict(name="Sugar Cane", slot="special", tiers=("Cane Plots", "Cane Fields", "Sugar Mills", "Sugar Plantations"),
                  src=("mk_bld_all_resources_sugar_1", "mk_bld_all_resources_sugar_2", "mk_bld_all_resources_sugar_3",
                       "mk_bld_all_resources_sugar_4"), resources=("mk_major_sugar",), zones="IL",
                  text="Cane crushed and boiled into sugar, the costliest sweetness."),
    "saffron": dict(name="Saffron Fields", slot="special", tiers=("Crocus Plots", "Saffron Fields", "Saffron Farm", "Great Saffron Fields"),
                    src=(EST_FARM1, _est_wes("grain", 2), "sotr_bld_arakingdoms_agriculture_saffron_3",
                         "sotr_bld_arakingdoms_agriculture_saffron_4"),
                    goods={"res_sotr_saffron": (3, 5, 8, 10)}, zones="IP", text="Saffron, picked by hand from the crocus."),
    "incense": dict(name="Incense Trees", slot="special", tiers=("Wild Trees", "Incense Garden", "Incense Groves", "Great Incense Groves"),
                    src=(EST_FARM1, _est_wes("grain", 2), "sotr_bld_arakingdoms_agriculture_incense_3",
                         "sotr_bld_arakingdoms_agriculture_incense_4"),
                    goods={"res_sotr_incense": (10, 20, 30, 40)}, zones="A", text="Frankincense and myrrh, tapped from the trees."),
    # --- religious --------------------------------------------------------------
    "monastery": dict(name="Monastery", slot="religious", tiers=("Hermitage", "Priory", "Abbey", "Great Abbey"),
                      src=("att_bld_religion_catholic_major_monestary_2", "att_bld_religion_catholic_major_monestary_2",
                           "att_bld_religion_catholic_major_monestary_3", "att_bld_religion_catholic_major_monestary_4"),
                      scale=(0.5, 1, 1, 1), muslim=False, town=(2, 4, 6, 8),
                      goods={"res_sotr_honey": (10, 15, 20, 25), "res_att_gems": (0, 5, 10, 15)},
                      extra=[("att_effect_religion_conversion_state", "region_to_region_own", (2, 2, 2, 2)),
                             ("att_effect_public_order_base", "province_to_province_own", (0, 1, 1, 2))],
                      text="Monks and nuns at prayer and at work: fields, bees, books and the poor."),
    "khanqah": dict(name="Khanqah", slot="religious", tiers=("Zawiya", "Khanqah", "Great Khanqah", "Dargah"),
                    src=("mk_bld_religion_sunni_major_khanqah_2", "mk_bld_religion_sunni_major_khanqah_2",
                         "mk_bld_religion_sunni_major_khanqah_3", "mk_bld_religion_sunni_major_khanqah_4"),
                    scale=(0.5, 1, 1, 1), muslim=True, town=(1, 2, 3, 4),
                    extra=[("att_effect_religion_conversion_state", "region_to_region_own", (2, 2, 2, 3)),
                           ("att_effect_public_order_base", "province_to_province_own", (0, 1, 1, 2))],
                    text="A Sufi lodge in the countryside: teaching, alms and shelter for travellers."),
    # --- infrastructure ---------------------------------------------------------
    "roads": dict(name="Roads & Tolls", slot="infra", tiers=("Tracks", "Paved Roads", "Bridges & Ferries", "Toll Houses"),
                  cost=(800, 1600, 3000, 4500), turns=(1, 2, 3, 4), wealth=(25, 50, 100, 200), wealth_from="commerce",
                  town=(1, 2, 3, 4),
                  extra=[("att_effect_building_road", "region_to_region_own", (10, 20, 30, 40)),
                         ("att_effect_economy_gdp_mod_commerce_land", "province_to_region_own", (3, 6, 9, 12))],
                  text="Roads, bridges and ferries; the tolls pay for them."),
    "water": dict(name="Dikes & Drainage", slot="infra", tiers=("Ditches", "Irrigation", "Dikes", "Drained Marshland"),
                  cost=(800, 1600, 3000, 4500), turns=(1, 2, 3, 4),
                  extra=[("att_effect_food_production_fertility", "region_to_region_own", (5, 10, 15, 20)),
                         ("att_effect_sanitation_buildings", "region_to_region_own", (1, 1, 2, 2)),
                         ("att_effect_economy_gdp_mod_agriculture_farming", "province_to_region_own", (5, 10, 15, 20)),
                         ("att_effect_province_fertility_buildings", "region_to_region_own", (0, 0, 1, 1))],
                  text="Ditches, channels and dikes: more land, better harvests."),
    "watch": dict(name="Watchtowers", slot="infra", tiers=("Beacons", "Watchtowers", "Outposts", "Border Forts"),
                  cost=(800, 1600, 3000, 4500), turns=(1, 2, 3, 4),
                  extra=[("att_effect_force_all_campaign_raid_income", "province_to_force_enemy", (-10, -20, -25, -30)),
                         ("att_effect_public_order_base", "province_to_province_own", (0, 0, 1, 2)),
                         ("att_effect_force_all_campaign_replenishment_rate", "province_to_army_own", (0, 0, 1, 2))],
                  text="Towers and outposts that watch the roads and the borders. Raiders damage them last."),
    # --- coastal ----------------------------------------------------------------
    # 0.8.8: the settlement's Fishing Docks, copied (food, wealth from maritime
    # commerce, town wealth, peasantry growth, squalor and public order)
    "fishery": dict(name="Fishery", slot="coastal", tiers=("Fishing Huts", "Fishery", "Fishing Fleet", "Great Fishery"),
                    src=("att_bld_all_resources_port_fish_2", "att_bld_all_resources_port_fish_2",
                         "att_bld_all_resources_port_fish_3", "att_bld_all_resources_port_fish_4"),
                    scale=(0.5, 1, 1, 1), cost=(700, 1400, 2800, 4200), turns=(1, 2, 3, 4),
                    goods={"res_att_salt": (5, 5, 10, 10)}, town=(1, 2, 3, 4),
                    wealth=(100, 200, 300, 400), wealth_from="maritime commerce",
                    set={"att_effect_food_production_fishing": (20, 40, 60, 80),
                         "mk_effect_food_production_fishing_adjacent": (5, 10, 15, 20),
                         "att_effect_public_order_sanitation": (0, -1, -2, -3)},
                    text="Boats, nets and drying racks; salt pans beside them."),
    "lighthouse": dict(name="Lighthouse & Coastal Watch", slot="coastal",
                       tiers=("Coastal Watch", "Beacon Tower", "Lighthouse", "Great Lighthouse"),
                       cost=(800, 1600, 3000, 4500), turns=(1, 2, 3, 4), goods={"res_att_salt": (5, 5, 5, 5)},
                       town=(1, 1, 2, 2),
                       extra=[("att_effect_economy_gdp_mod_commerce_sea", "province_to_region_own", (2, 4, 6, 8)),
                              ("att_effect_force_all_campaign_raid_income", "province_to_force_enemy", (-5, -10, -15, -20)),
                              ("att_effect_public_order_base", "province_to_province_own", (0, 0, 1, 2))],
                       text="A light for ships at night and a watch against raiders; salt pans beside it. Raiders damage it last, or second last where there are Watchtowers."),
}
EST_GUILDS = {
    # key: (name, extras, coastal only, text); 0.8.18: wealth, its source and
    # prosperity per guild in EST_GUILD_WEALTH below
    "merchants": ("Merchants' Guild", [("att_effect_economy_gdp_mod_commerce_all", "province_to_region_own", (5, 10, 15, 20)),
                                       ("att_effect_economy_trade_tariff_mod", "province_to_faction", (1, 2, 3, 4)),
                                       ("att_effect_agent_recruitment_cap_champion", "province_to_faction", (1, 1, 1, 2)),
                                       ("att_effect_agent_recruitment_xp_champion", "province_to_province_own", (0, 1, 2, 2))], False,
                  "Merchants who trade from the province, push for lower tariffs and send out their own factors."),
    "masons": ("Masons' Guild", [("att_effect_building_construction_cost_mod", "province_to_province_own", (-10, -20, -30, -40)),
                                 ("mk_effect_building_construction_cost_mod_adjacent", "province_to_regions_own_in_adjacent_province",
                                  (-2, -5, -10, -15))],
               False, "Master masons and bricklayers for walls, churches and bridges."),
    "engineers": ("Engineers' Guild", [("att_effect_force_army_campaign_recruitment_cost_artillery", "province_to_province_own", (-10, -15, -20, -25)),
                                       ("att_effect_force_army_campaign_movement_range", "province_to_army_factionwide", (1, 2, 3, 4))],
                  False, "Builders of engines, roads and bridges."),
    "armourers": ("Armourers' Guild", [("att_effect_force_all_campaign_recruitment_cost_heavy", "province_to_province_own", (-5, -10, -15, -20)),
                                       ("mk_effect_building_upkeep_mod_military", "province_to_region_own", (-10, -20, -30, -40))],
                  False, "Armourers and weaponsmiths."),
    "horsebreeders": ("Horse Breeders' Guild", [("att_effect_force_army_campaign_recruitment_cost_cavalry", "province_to_province_own", (-5, -10, -15, -20)),
                                                ("att_effect_force_army_campaign_experience_base_cavalry", "province_to_province_own", (0, 1, 1, 2))],
                      False, "Breeders and trainers of warhorses."),
    "woodsmen": ("Woodsmen's Guild", [("att_effect_force_army_campaign_recruitment_cost_ranged_infantry", "province_to_province_own", (-5, -10, -15, -20)),
                                      ("att_effect_force_army_battle_bow_unit_missile_range", "province_to_force_factionwide", (0, 2, 4, 5))],
                 False, "Foresters, bowyers and archers."),
    "scholars": ("Scholars' Guild", [("att_effect_technology_research_points_mod", "province_to_faction", (3, 6, 9, 12))],
                 False, "Masters and students: law, medicine and the arts."),
    "theologians": ("Theologians' Guild", [("att_effect_agent_recruitment_xp_dignitary", "province_to_province_own", (1, 1, 2, 2)),
                                           ("att_effect_agent_recruitment_cap_dignitary", "province_to_faction", (0, 1, 1, 2)),
                                           ("att_effect_religion_conversion_state", "region_to_region_own", (1, 2, 3, 4))],
                    False, "Doctors of divinity who train the clergy and preach the faith."),
    "thieves": ("Thieves' Guild", [("att_effect_agent_recruitment_cap_spy", "province_to_faction", (1, 1, 1, 1))],
                False, "Fences, informers and cutpurses: eyes and ears for hire."),
    "explorers": ("Explorers' Guild", [("att_effect_force_army_campaign_movement_range", "province_to_army_factionwide", (2, 3, 4, 5)),
                                       ("att_effect_force_navy_campaign_movement_range", "province_to_navy_factionwide", (2, 3, 4, 5))],
                  False, "Pilots, guides and mapmakers, who open sea routes to new trade. One per realm."),
    "shipwrights": ("Shipwrights' Guild", [("att_effect_force_navy_campaign_recruitment_cost_naval", "province_to_province_own", (-10, -15, -20, -25)),
                                           ("att_effect_force_navy_campaign_experience_base_ships_all", "province_to_province_own", (0, 1, 2, 3))],
                    True, "Shipwrights and ropewalks."),
    # 0.8.18: the realm-wide part (prosperity in every province, interest on
    # the treasury, unrest among Christians and Muslims) comes from the
    # realm's best Banking House only, by script (BANK_* below)
    "banking": ("Banking House", [], False,
                "Money changers, moneylenders and bills of exchange: credit for the crown and for trade, and resentment at usury. "
                "One per realm."),
}
# 0.8.18: each guild's wealth (and where it comes from) and prosperity a turn
EST_GUILD_WEALTH = {
    "merchants": ((100, 200, 300, 400), "commerce", (2, 4, 6, 8)),
    "masons": ((25, 50, 75, 100), "industry", (1, 2, 3, 4)),
    "engineers": ((25, 50, 75, 100), "industry", (1, 2, 3, 4)),
    "armourers": ((25, 50, 75, 100), "industry", (1, 2, 3, 4)),
    "horsebreeders": ((25, 50, 75, 100), "animal husbandry", (1, 2, 3, 4)),
    "woodsmen": ((25, 50, 75, 100), "industry", (1, 2, 3, 4)),
    "scholars": ((25, 50, 75, 100), "culture", (1, 2, 3, 4)),
    "theologians": ((25, 50, 75, 100), "culture", (1, 2, 3, 4)),
    "thieves": ((50, 100, 150, 200), "other sources", (1, 2, 3, 4)),
    "explorers": ((50, 100, 150, 200), "maritime commerce", (1, 2, 3, 4)),
    "shipwrights": ((25, 50, 75, 100), "maritime commerce", (1, 2, 3, 4)),
    "banking": ((100, 200, 300, 400), "banking services", (0, 0, 0, 0)),
}
EST_GUILD_TIERS = {"banking": ("Money Changers", "Counting House", "Banking House", "Great Banking House")}
# 0.8.24: an effect on someone other than the province's owner, in words that say whom
EST_SCOPED_TEXT = {("att_effect_force_all_campaign_raid_income", "province_to_force_enemy"):
                   "Raiding income of enemy armies in this province: {v}%"}
# 0.8.20: tier IV of the Explorers' Guild needs the last research of a civic
# technology tree (any one of MK1212's five; New World Expeditions in the west)
EST_TECH_FIXED = {"guild_explorers": {4: ("mk_west_civil_new_world_expeditions", "mk_east_civil_discovery_of_coffee",
                                          "mk_orth_civil_imperial_restoration", "mk_barb_civil_imperial_autocracy",
                                          "mk_noma_civil_chingissid_legacy")}}
BANK_TOWN = (2, 4, 6, 8)        # prosperity a turn in every province of the realm
BANK_INTEREST = (1, 2, 3, 4)    # % interest on the treasury at the end of the turn
BANK_UNREST = (-1, -2, -3, -4)  # public order, up to, from Christians and Muslims, every province
BANK_INTEREST_EFFECT = "mk_effect_jewish_income_from_interest"
BANK_RELIGIONS = (  # religion, our effect's suffix, its name
    ("att_rel_chr_catholic", "catholic", "Catholic Christianity"),
    ("att_rel_chr_orthodox", "orthodox", "Orthodox Christianity"),
    ("att_rel_church_east", "church_east", "Eastern Christianity"),
    ("mk_rel_chr_bogomilist", "bogomilist", "Bogomilist Christianity"),
    ("mk_rel_chr_cathar", "cathar", "Cathar Christianity"),
    ("att_rel_semitic_paganism", "sunni", "Sunni Islam"),
    ("mk_rel_shia_islam", "shia", "Shia Islam"),
    ("mk_rel_ibadi_islam", "ibadi", "Ibadi Islam"),
)
for _key, (_name, _extra, _coastal, _text) in EST_GUILDS.items():
    _w, _from, _town = EST_GUILD_WEALTH[_key]
    EST_CHAINS["guild_" + _key] = dict(name=_name, slot="guild",
                                       tiers=EST_GUILD_TIERS.get(_key, ("Chapter", "Lodge", "Guildhall", "Great Guildhall")),
                                       cost=(1500, 3000, 5000, 8000), turns=(2, 3, 4, 5), extra=_extra, coastal=_coastal,
                                       wealth=_w, wealth_from=_from, town=_town, text=_text)
EST_CHAINS["guild_explorers"]["lines"] = [
    [],
    [("Opens a trade node to your merchants: Silk of the Indies (the Arabian Sea)", "resource_positive.png")],
    [("Opens trade nodes to your merchants: Silk of the Indies (the Arabian Sea), Guinea coast pepper (off West Africa)",
      "resource_positive.png")],
    [("Opens trade nodes to your merchants: Silk of the Indies, Guinea coast pepper, and in the Atlantic, "
      "New World silver and Caribbean sugar", "resource_positive.png")]]
# 1.0.1: the realm's agents move further too, as its armies and fleets do
# (a bundle on the realm for its Explorers' Guild's tier, put on by the script)
EXPLORERS_AGENTS = (2, 3, 4, 5)
EXPLORERS_AGENT_EFFECT = ("att_effect_agent_movement_range_mod", "faction_to_agent_factionwide")
for _i in range(4):
    EST_CHAINS["guild_explorers"]["lines"][_i] = (
        [(f"Agents' movement: +{EXPLORERS_AGENTS[_i]}% in the whole realm", "agent_positive.png")]
        + EST_CHAINS["guild_explorers"]["lines"][_i])
EST_CHAINS["guild_banking"]["lines"] = [
    [(f"Prosperity: +{BANK_TOWN[i]} a turn in every province of the realm", "wealth_positive.png"),
     (f"Income: +{BANK_INTEREST[i]}% interest on treasury at end of turn", "wealth_positive.png"),
     (f"Public order: up to {BANK_UNREST[i]} from the presence of Christians and Muslims, in every province", "public_order_negative.png"),
     ("One Banking House per realm; these three apply to the whole realm.", "wealth_positive.png")]
    for i in range(4)]
EST_ICONS = {  # estate: icon per tier (ui/buildings/icons, MK1212's own art)
    "grain": ('mk_bld_weskingdoms_agriculture_generic_1', 'mk_bld_weskingdoms_agriculture_grain_2', 'mk_bld_weskingdoms_agriculture_grain_3', 'mk_bld_weskingdoms_agriculture_grain_4'),
    "cattle": ('mk_bld_weskingdoms_agriculture_generic_1', 'mk_bld_weskingdoms_agriculture_cattle_2', 'mk_bld_weskingdoms_agriculture_cattle_3', 'mk_bld_weskingdoms_agriculture_cattle_4'),
    "sheep": ('mk_bld_weskingdoms_agriculture_generic_1', 'mk_bld_weskingdoms_agriculture_sheep_2', 'mk_bld_weskingdoms_agriculture_sheep_3', 'mk_bld_weskingdoms_agriculture_sheep_4'),
    "pigs": ('mk_bld_weskingdoms_agriculture_generic_1', 'mk_bld_weskingdoms_agriculture_pigs_2', 'mk_bld_weskingdoms_agriculture_pigs_3', 'mk_bld_weskingdoms_agriculture_pigs_4'),
    "horses": ('mk_bld_eastkingdoms_grazinggrounds_1', 'mk_bld_eastkingdoms_grazinggrounds_2', 'mk_bld_eastkingdoms_grazinggrounds_3', 'mk_bld_eastkingdoms_grazinggrounds_4'),
    "timber": ('mk_bld_resources_lumber_01', 'mk_bld_resources_lumber_02', 'mk_bld_resources_lumber_03', 'mk_bld_resources_lumber_04'),
    "royal": ('mk_bld_resources_furs_01', 'mk_bld_resources_furs_02', 'mk_bld_resources_furs_03', 'mk_bld_resources_furs_04'),
    "flax": ('mk_bld_weskingdoms_agriculture_generic_1', 'mk_bld_weskingdoms_agriculture_grain_2', 'mk_bld_weskingdoms_agriculture_grain_3', 'mk_bld_weskingdoms_agriculture_grain_4'),
    "hemp": ('mk_bld_weskingdoms_agriculture_generic_1', 'mk_bld_weskingdoms_agriculture_grain_2', 'mk_bld_weskingdoms_agriculture_grain_3', 'mk_bld_weskingdoms_agriculture_grain_4'),
    "cotton": ('mk_bld_weskingdoms_agriculture_generic_1', 'mk_bld_weskingdoms_agriculture_grain_2', 'mk_bld_eastkingdoms_agriculture_grain_3', 'mk_bld_eastkingdoms_agriculture_grain_4'),
    "rice": ('mk_bld_weskingdoms_agriculture_generic_1', 'mk_bld_weskingdoms_agriculture_grain_2', 'mk_bld_eastkingdoms_agriculture_grain_3', 'mk_bld_eastkingdoms_agriculture_grain_4'),
    "dates": ('mk_bld_weskingdoms_agriculture_generic_1', 'mk_bld_weskingdoms_agriculture_grain_2', 'mk_bld_eastkingdoms_agriculture_grain_3', 'mk_bld_eastkingdoms_agriculture_grain_4'),
    "iron": ('mk_bld_resources_iron_01', 'mk_bld_resources_iron_02', 'mk_bld_resources_iron_03', 'mk_bld_resources_iron_04'),
    "gold": ('mk_bld_resources_gold_01', 'mk_bld_resources_gold_02', 'mk_bld_resources_gold_03', 'mk_bld_resources_gold_04'),
    "silver": ('mk_bld_resources_silver_01', 'mk_bld_resources_silver_02', 'mk_bld_resources_silver_03', 'mk_bld_resources_silver_04'),
    "copper": ('mk_bld_resources_copper_01', 'mk_bld_resources_copper_02', 'mk_bld_resources_copper_03', 'mk_bld_resources_copper_04'),
    "glass": ('mk_bld_resources_glass_01', 'mk_bld_resources_glass_02', 'mk_bld_resources_glass_03', 'mk_bld_resources_glass_04'),
    "stone": ('mk_bld_resources_stone_01', 'mk_bld_resources_stone_02', 'mk_bld_resources_stone_03', 'mk_bld_resources_stone_04'),
    "salt": ('mk_bld_resources_salt_01', 'mk_bld_resources_salt_02', 'mk_bld_resources_salt_03', 'mk_bld_resources_salt_04'),
    "wax": ('mk_bld_resources_wax_01', 'mk_bld_resources_wax_02', 'mk_bld_resources_wax_03', 'mk_bld_resources_wax_04'),
    "furs": ('mk_bld_resources_furs_01', 'mk_bld_resources_furs_02', 'mk_bld_resources_furs_03', 'mk_bld_resources_furs_04'),
    "forest": ('mk_bld_resources_lumber_01', 'mk_bld_resources_lumber_02', 'mk_bld_resources_lumber_03', 'mk_bld_resources_lumber_04'),
    "wine": ('mk_bld_resources_wine_01', 'mk_bld_resources_wine_02', 'mk_bld_resources_wine_03', 'mk_bld_resources_wine_04'),
    "olives": ('mk_bld_resources_olive_01', 'mk_bld_resources_olive_02', 'mk_bld_resources_olive_03', 'mk_bld_resources_olive_04'),
    "silk": ('mk_bld_resources_silk_01', 'mk_bld_resources_silk_02', 'mk_bld_resources_silk_03', 'mk_bld_resources_silk_04'),
    "sugar": ('mk_bld_resources_sugar_01', 'mk_bld_resources_sugar_02', 'mk_bld_resources_sugar_03', 'mk_bld_resources_sugar_04'),
    "saffron": ('mk_bld_weskingdoms_agriculture_generic_1', 'mk_bld_weskingdoms_agriculture_grain_2', 'mk_bld_eastkingdoms_agriculture_grain_3', 'mk_bld_eastkingdoms_agriculture_grain_4'),
    "incense": ('mk_bld_weskingdoms_agriculture_generic_1', 'mk_bld_weskingdoms_agriculture_grain_2', 'mk_bld_eastkingdoms_agriculture_grain_3', 'mk_bld_eastkingdoms_agriculture_grain_4'),
    "monastery": ('mk_bld_religion_catholic_monastery_2', 'mk_bld_religion_catholic_monastery_2', 'mk_bld_religion_catholic_monastery_3', 'mk_bld_religion_catholic_monastery_4'),
    "khanqah": ('mk_bld_religion_sunni_khanqah_2', 'mk_bld_religion_sunni_khanqah_2', 'mk_bld_religion_sunni_khanqah_3', 'mk_bld_religion_sunni_khanqah_4'),
    "roads": ('mk_bld_nomkingdoms_yam_1', 'mk_bld_nomkingdoms_yam_2', 'mk_bld_nomkingdoms_yam_3', 'mk_bld_nomkingdoms_yam_4'),
    "water": ('mk_bld_itakingdoms_water_1', 'mk_bld_itakingdoms_water_2', 'mk_bld_itakingdoms_water_3', 'mk_bld_itakingdoms_water_4'),
    "watch": ('mk_bld_weskingdoms_military_garrison_1', 'mk_bld_weskingdoms_military_garrison_2', 'mk_bld_weskingdoms_military_garrison_3', 'mk_bld_weskingdoms_military_garrison_4'),
    "fishery": ('mk_bld_westkingdoms_port_fish_1', 'mk_bld_westkingdoms_port_fish_2', 'mk_bld_westkingdoms_port_fish_3', 'mk_bld_westkingdoms_port_fish_3'),
    "lighthouse": ('mk_bld_westkingdoms_port_trade_1', 'mk_bld_westkingdoms_port_trade_2', 'mk_bld_westkingdoms_port_trade_3', 'mk_bld_westkingdoms_port_trade_3'),
    "guild_merchants": ('mk_bld_weskingdoms_civic_market_1', 'mk_bld_weskingdoms_civic_market_2', 'mk_bld_weskingdoms_civic_market_3', 'mk_bld_weskingdoms_civic_market_3'),
    "guild_masons": ('mk_bld_itakingdoms_civic_bricklayer_2', 'mk_bld_itakingdoms_civic_bricklayer_2', 'mk_bld_itakingdoms_civic_bricklayer_3', 'mk_bld_itakingdoms_civic_bricklayer_4'),
    "guild_engineers": ('mk_bld_weskingdoms_military_siege_1', 'mk_bld_weskingdoms_military_siege_2', 'mk_bld_weskingdoms_military_siege_3', 'mk_bld_weskingdoms_military_siege_3'),
    "guild_armourers": ('mk_bld_weskingdoms_military_armory_1', 'mk_bld_weskingdoms_military_armory_2', 'mk_bld_weskingdoms_military_armory_3', 'mk_bld_weskingdoms_military_armory_4'),
    "guild_horsebreeders": ('mk_bld_nommigs_military_cavalry_1', 'mk_bld_nommigs_military_cavalry_2', 'mk_bld_nommigs_military_cavalry_3', 'mk_bld_nommigs_military_cavalry_3'),
    "guild_woodsmen": ('mk_bld_resources_lumber_01', 'mk_bld_resources_lumber_02', 'mk_bld_resources_lumber_03', 'mk_bld_resources_lumber_04'),
    "guild_scholars": ('mk_bld_weskingdoms_civic_school_1', 'mk_bld_weskingdoms_civic_school_2', 'mk_bld_weskingdoms_civic_school_3', 'mk_bld_weskingdoms_civic_school_3'),
    "guild_theologians": ('mk_bld_religion_catholic_generic', 'mk_bld_religion_catholic_generic', 'mk_bld_religion_catholic_generic', 'mk_bld_religion_catholic_generic'),
    "guild_thieves": ('mk_bld_weskingdoms_civic_tavern_1', 'mk_bld_weskingdoms_civic_tavern_2', 'mk_bld_weskingdoms_civic_tavern_3', 'mk_bld_weskingdoms_civic_tavern_3'),
    "guild_explorers": ('mk_bld_westkingdoms_port_generic', 'mk_bld_westkingdoms_port_generic', 'mk_bld_westkingdoms_port_generic', 'mk_bld_westkingdoms_port_generic'),
    "guild_shipwrights": ('mk_bld_westkingdoms_port_military_1', 'mk_bld_westkingdoms_port_military_2', 'mk_bld_westkingdoms_port_military_3', 'mk_bld_westkingdoms_port_military_3'),
    "guild_banking": ('mk_bld_crukingdoms_civic_bank_1', 'mk_bld_crukingdoms_civic_bank_1', 'mk_bld_crukingdoms_civic_bank_2', 'mk_bld_crukingdoms_civic_bank_3'),
}
EST_CARD, EST_BIG = (120, 84), (216, 152)   # picture sizes on the Province panel
# 0.8.4: short names for the cards (the full name is in the tooltip)
EST_SHORT = {"grain": "Grain", "cattle": "Cattle", "sheep": "Sheep", "pigs": "Pigs", "horses": "Stud", "timber": "Woodland",
             "royal": "Royal Reserve", "flax": "Flax", "hemp": "Hemp", "cotton": "Cotton", "rice": "Rice", "dates": "Dates",
             "iron": "Iron", "gold": "Gold", "silver": "Silver", "copper": "Copper", "glass": "Glass Sands", "stone": "Quarry",
             "salt": "Salt", "wax": "Bees", "furs": "Furs", "forest": "Great Forest", "wine": "Vineyards", "olives": "Olives",
             "silk": "Mulberries", "sugar": "Sugar", "saffron": "Saffron", "incense": "Incense", "monastery": "Monastery",
             "khanqah": "Khanqah", "roads": "Roads", "water": "Dikes", "watch": "Watchtowers", "fishery": "Fishery",
             "lighthouse": "Lighthouse", "guild_merchants": "Merchants", "guild_masons": "Masons", "guild_engineers": "Engineers",
             "guild_armourers": "Armourers", "guild_horsebreeders": "Horse Breeders", "guild_woodsmen": "Woodsmen",
             "guild_scholars": "Scholars", "guild_theologians": "Theologians", "guild_thieves": "Thieves",
             "guild_explorers": "Explorers", "guild_shipwrights": "Shipwrights", "guild_banking": "Bank"}
EST_PRODUCTION_SCOPE = "region_to_region_own"
EST_COPIES = {"farm": 5, "coastal": 3, "infra": 2}   # bundles for up to this many of one estate in a province
EST_DEFAULT_COST, EST_DEFAULT_TURNS = (1000, 2000, 3500, 5000), (1, 2, 3, 4)
# Settlement chains whose levels leave the build menu: farms, resource sites and
# monasteries (their tiers live on as estates).
EST_MOVED_CHAINS = tuple(f"mk_bch_{k}kingdoms_agriculture" for k in
                         ("afr", "ara", "cen", "cru", "eas", "ibe", "ita", "moo", "nom", "ort", "sla", "wes")) + (
    "att_bch_resources_dyes", "att_bch_resources_furs", "att_bch_resources_gems", "att_bch_resources_gold",
    "att_bch_resources_gold_dummy", "att_bch_resources_iron", "att_bch_resources_iron_dummy", "att_bch_resources_lead",
    "att_bch_resources_marble", "att_bch_resources_marble_dummy", "att_bch_resources_olives", "att_bch_resources_orchards",
    "att_bch_resources_orchards_dummy", "att_bch_resources_salt", "att_bch_resources_silk", "att_bch_resources_wood",
    "mk_bch_resources_sugar", "sotr_bch_resources_silver", "mk_bch_easkingdoms_grazing_grounds",
    # 0.8.6: the farms of the settled migrant cultures and the game's own
    # Attila farms (still offered to a few of its older culture sets)
    "mk_bch_cenmigs_agriculture", "mk_bch_moomigs_agriculture", "mk_bch_nommigs_agriculture", "att_bch_all_agriculture")
# 0.8.8: research. An estate tier needs the research its settlement building
# needs (any one of MK1212's trees' technologies for it, as the game does).
# Estates with no settlement building of their own follow a similar one.
EST_TECH_REFS = {
    "roads": (None, None, r"_civic_major_market_2$", r"_civic_major_market_3$"),
    "water": (None, None, r"_agriculture_grain_3$", r"_agriculture_grain_4$"),
    "watch": (None, None, r"_military_garrison_3$", r"_military_garrison_4$"),
    "lighthouse": (None, r"_resources_port_trade_2$", r"_resources_port_trade_3$", r"_resources_port_trade_4$"),
    "guild_merchants": (None, r"_civic_major_market_1$", r"_civic_major_market_2$", r"_civic_major_market_3$"),
    "guild_masons": (None, r"_civic_major_architect_1$", r"_civic_major_architect_2$", r"_civic_major_architect_3$"),
    "guild_engineers": (None, r"_military_siege_1$", r"_military_siege_2$", r"_military_siege_3$"),
    "guild_armourers": (None, r"_military_armory_2$", r"_military_armory_3$", r"_military_armory_4$"),
    "guild_horsebreeders": (None, r"_military_barracks_1$", r"_military_barracks_2$", r"_military_barracks_3$"),
    "guild_woodsmen": (None, None, r"_resources_wood_3$", r"_resources_wood_4$"),
    "guild_scholars": (None, r"_civic_major_school_1$", r"_civic_major_school_2$", r"_civic_major_school_3$"),
    "guild_theologians": (None, r"_civic_major_court_1$", r"_civic_major_court_2$", r"_civic_major_court_3$"),
    "guild_thieves": (None, r"_civic_major_tavern_1$", r"_civic_major_tavern_2$", r"_civic_major_tavern_3$"),
    "guild_explorers": (None, r"_resources_port_trade_2$", r"_resources_port_trade_3$", r"_resources_port_trade_4$"),
    "guild_shipwrights": (None, r"_resources_port_military_2$", r"_resources_port_military_3$", r"_resources_port_military_4$"),
    "guild_banking": (None, r"_civic_major_market_1$", r"_civic_major_market_2$", r"_civic_major_market_3$"),
}
# 0.8.18: the settlement's Bricklayers' and Architecture Guilds leave the build
# menu; the Masons' Guild estate does their work. One standing at a new
# campaign's start is handed to the province as a Masons' Guild.
EST_MASON_LEVELS = re.compile(r"_civic_(major|minor)_(architect|bricklayer)_\d(_arm)?$")
EST_TECH_TREES = ("mk_west_", "mk_east_", "mk_orth_", "mk_barb_", "mk_noma_")
# 0.8.10: farmland grows as MK1212's agriculture chain does. A Farm (tier I)
# branches at tier II into grain, cattle, sheep, pigs or horses, and the
# Wheat Fields branch again at tier III into the cash crops. The branches are
# not built from an empty slot.
EST_TREE = {
    ("grain", 1): ("grain", "cattle", "sheep", "pigs", "horses"),
    ("grain", 2): ("grain", "flax", "hemp", "cotton", "rice", "dates"),
}
EST_BRANCH_ONLY = {"cattle", "sheep", "pigs", "horses", "flax", "hemp", "cotton", "rice", "dates"}
EST_CONVERT_BRANCHES = {"generic": "grain", "goats": "sheep", "camels": "horses", "vegetables": "grain"}
EST_CONVERT_CHAINS = {
    "att_bch_resources_dyes": "copper", "att_bch_resources_furs": "furs", "att_bch_resources_gems": "wax",
    "att_bch_resources_gold": "gold", "att_bch_resources_gold_dummy": "gold", "att_bch_resources_iron": "iron",
    "att_bch_resources_iron_dummy": "iron", "att_bch_resources_lead": "glass", "att_bch_resources_marble": "stone",
    "att_bch_resources_marble_dummy": "stone", "att_bch_resources_olives": "olives", "att_bch_resources_orchards": "wine",
    "att_bch_resources_orchards_dummy": "wine", "att_bch_resources_salt": "salt", "att_bch_resources_silk": "silk",
    "att_bch_resources_wood": "timber", "mk_bch_resources_sugar": "sugar", "sotr_bch_resources_silver": "silver",
    "mk_bch_easkingdoms_grazing_grounds": "cattle"}
EST_SKIP_EFFECTS = ("mk_effect_population_dummy", "sotr_effect_town_wealth_growth", "sotr_effect_slaves_")
EST_SCOPES = {"building_to_region_own": "region_to_region_own", "building_to_province_own": "region_to_province_own"}
EST_WORDS = {
    "att_effect_food_production_farming_grain": ("food from crops", False),
    "att_effect_food_production_farming_animal_husbandry": ("food from herds", False),
    "att_effect_food_production_fertility": ("food (with fertility)", False),
    "att_effect_food_production_fishing": ("food from fishing", False),
    "att_effect_food_production_reserves": ("food reserves", False),
    "att_effect_food_consumption": ("food eaten", False),
    "att_effect_public_order_sanitation": ("public order (squalor)", False),
    "att_effect_sanitation_squalor_buildings": ("squalor", False),
    "att_effect_sanitation_buildings": ("sanitation", False),
    "att_effect_province_tax_rate": ("tax", True),
    "att_effect_building_road": ("road quality", False),
    "att_effect_economy_gdp_mod_commerce_sea": ("sea trade wealth", True),
    "att_effect_economy_gdp_mod_agriculture_farming": ("farming wealth", True),
    "att_effect_economy_gdp_mod_livestock": ("herding wealth", True),
    "att_effect_force_all_campaign_replenishment_rate": ("replenishment", True),
    "att_effect_force_army_campaign_recruitment_cost_artillery": ("artillery cost", True),
    "att_effect_force_army_campaign_recruitment_cost_ranged_infantry": ("missile infantry cost", True),
    "att_effect_force_army_campaign_movement_range": ("army movement", True),
    "att_effect_force_navy_campaign_movement_range": ("fleet movement", True),
    "att_effect_force_army_campaign_experience_base_cavalry": ("cavalry starting rank", False),
    "att_effect_force_army_battle_bow_unit_missile_range": ("bow range", True),
    "att_effect_agent_recruitment_xp_dignitary": ("priest starting rank", False),
    "att_effect_agent_recruitment_cap_dignitary": ("priests", False),
    "att_effect_agent_recruitment_xp_champion": ("spy starting rank", False),
    "att_effect_agent_recruitment_cap_champion": ("spies", False),
    "att_effect_economy_trade_tariff_mod": ("tariffs", True),
    "mk_effect_building_upkeep_mod_military": ("military building upkeep", True),
    "mk_effect_building_construction_cost_mod_adjacent": ("building cost next door", True),
    "mk_effect_force_army_campaign_recruitment_cost_cannons": ("cannon cost", True),
    "mk_effect_force_army_campaign_recruitment_time_cannons": ("cannon training time", False),
    "att_effect_unit_equipment_cavalry_horse_bonus_i": ("better horses", False),
    "att_effect_unit_equipment_cavalry_horse_bonus_ii": ("better horses", False),
    "att_effect_unit_equipment_cavalry_horse_bonus_iii": ("better horses", False),
    "att_effect_economy_gdp_mod_culture": ("culture wealth", True),
    "att_effect_economy_gdp_mod_commerce_all": ("commerce wealth", True),
    "att_effect_public_order_penalty_other_religions": ("unrest from other religions", True),
}
EST_SUMMARY = {}


def _est_lua(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(round(v, 3)) if isinstance(v, float) else str(v)
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'
    if isinstance(v, (list, tuple)):
        return "{" + ",".join(_est_lua(x) for x in v) + "}"
    if isinstance(v, dict):
        return "{" + ",".join(f'["{k}"]={_est_lua(x)}' for k, x in sorted(v.items())) + "}"
    raise TypeError(type(v))


def _est_bundle(key, tier):
    return f"sotr_bundle_estate_{key}_{tier}"


def _estates(t: _Tables):
    global GOODS_LUA_DATA
    levels = {r[0]: r for r in t.get("building_levels")}
    fx = {}
    for r in t.get("building_effects_junction"):
        fx.setdefault(r[0], []).append(r)
    produces = {r[0]: r[2] for r in t.get("effect_bonus_value_resource_junction") if r[1] == "production"}
    # 0.8.6: each good's own production effect, so an estate's goods count in
    # the game's own Trade & Finance screen too (the region's production)
    good_effect = {}
    for effect, good in sorted(produces.items()):
        if good not in good_effect or effect.startswith("att_effect_region_resource_"):
            good_effect.setdefault(good, effect)
    effects = {r[0] for r in t.get("effects")}
    scopes = {r[2] for r in t.get("effect_bundles_to_effects_junctions")} | set(EST_SCOPES.values())
    scopes |= {r[2] for r in t.get("building_effects_junction")}
    scopes.add("province_to_force_enemy")   # 0.8.18: raiding armies in the province (the game's own scope)
    # the chains MK1212's realms can build (read before 0.8.6 takes the moved ones out)
    avail_chains = {r[0] for r in t.get("building_chain_availability_sets")}
    # 0.8.8: the game's own words for each effect ("Food: +60 from fishing")
    game_loc = {}
    for name in ("effects", "technologies"):
        path = f"text/db/{name}.loc"
        if path in t.paths:
            try:
                game_loc.update(read_loc(t.read(path)))
                game_loc.update(LOC_OVERRIDES.get(path, {}))   # 0.8.18: our own renamed texts (silk)
            except Exception as exc:  # the words only; the effects stand without them
                t.note("effect_bundles", f"[estates] {path} not read: {exc}")

    # 0.8.12: each effect's icon, as the game's building box shows it
    fx_icons = {r[0]: (r[1], r[3]) for r in t.get("effects")}

    def fx_icon(effect, value):
        icon = fx_icons.get(effect)
        if not icon:
            return "wealth_positive.png" if value >= 0 else "wealth_negative.png"
        return (icon[1] or icon[0]) if value < 0 else icon[0]

    def fx_text(effect, value):
        value = round(value, 2)
        text = game_loc.get(f"effects_description_{effect}") or LOCALISATION.get(f"effects_description_{effect}")
        if not text:
            w, pct = EST_WORDS.get(effect) or EFFECT_WORDS.get(effect) or (effect.replace("att_effect_", "").replace("_", " "), False)
            return f"{value:+g}{'%' if pct else ''} {w}"
        text = re.sub(r"\[\[[^\]]*\]\]", "", text)
        text = text.replace("+%n", f"{value:+g}").replace("%+n", f"{value:+g}").replace("%n", f"{value:g}")
        return text.strip()

    chains_lua, order, bundles, rows = {}, [], [], []
    for key, spec in EST_CHAINS.items():
        src = spec.get("src")
        if src:
            for level in src:
                if level not in levels:
                    raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: estate '{key}' copies {level}, which MK1212 no longer has")
        scale = spec.get("scale", (1, 1, 1, 1))
        cost, turns, wealth, goods, words, town, icon_words = [], [], [], [], [], [], []
        for i in range(EST_TIERS):
            tier, f = i + 1, scale[i]
            effects_here, made, rich = {}, {}, 0.0
            rich_lines, growth_lines, rich_icons, growth_icons = [], [], [], []
            if src:
                for r in fx.get(src[i], []):
                    effect, scope, value = r[1], r[2], r[3]
                    if effect.startswith("mk_effect_population_dummy"):
                        growth_lines.append(fx_text(effect, value))   # MK1212's population script counts it
                        growth_icons.append(fx_icon(effect, value))
                        continue
                    if any(effect.startswith(p) for p in EST_SKIP_EFFECTS):
                        continue
                    if effect in produces:
                        made[produces[effect]] = made.get(produces[effect], 0) + value * f
                        continue
                    if scope == "building_to_building_own":
                        if effect.startswith("att_effect_economy_gdp_") and "_mod_" not in effect:
                            rich += value * f * (EST_FERTILITY if "fertility" in effect else 1)
                            rich_lines.append(fx_text(effect, round(value * f)))
                            rich_icons.append(fx_icon(effect, value))
                        continue
                    # 0.8.12: a religious building's own faith becomes the
                    # realm's state religion; a penalty to a named faith
                    # (pig farms: -1 Judaism, -1 Islam) stays with that faith
                    if effect.startswith("att_effect_religion_conversion_") and not effect.endswith("_state") and value > 0:
                        effect = "att_effect_religion_conversion_state"
                    scope = EST_SCOPES.get(scope, scope)
                    effects_here[(effect, scope)] = effects_here.get((effect, scope), 0) + value * f
            # 0.8.18: a source's effect set to another value per tier (0: none)
            for (effect, scope) in list(effects_here):
                if effect in spec.get("set", {}):
                    effects_here[(effect, scope)] = spec["set"][effect][i]
            for effect, scope, values in spec.get("extra", ()):
                if values[i]:
                    effects_here[(effect, scope)] = effects_here.get((effect, scope), 0) + values[i]
            if "goods" in spec:
                made = {g: v[i] for g, v in spec["goods"].items() if v[i]}
            if "wealth" in spec:
                rich = spec["wealth"][i]
                # 0.8.18: as the game words a building's wealth ("Wealth: 200 from industry")
                rich_lines = ([f"Wealth: {int(rich)} from {spec['wealth_from']}"] if spec.get("wealth_from") else [f"Wealth: {int(rich)}"]) if rich else []
                rich_icons = ["wealth_positive.png"] if rich else []
            grow = int(spec["town"][i]) if "town" in spec else (int(TOWN_GROWTH.get(src[i], 0)) if src else 0)
            bundle = _est_bundle(key, tier)
            parts, icons = [], []
            for good, amount in sorted(made.items()):
                if round(amount) > 0:
                    if good_effect.get(good):
                        parts.append(fx_text(good_effect[good], round(amount)))
                        icons.append(fx_icon(good_effect[good], 1))
                    else:
                        parts.append(f"Resource production: {int(round(amount))} {good}")
                        icons.append("resource_positive.png")
            parts.extend(rich_lines)
            icons.extend(rich_icons)
            if grow:
                parts.append(fx_text(TOWN_GROWTH_EFFECT, grow))
                icons.append("wealth_positive.png")
            for (effect, scope), value in sorted(effects_here.items()):
                if effect not in effects:
                    raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: estate effect {effect} no longer exists in MK1212")
                if scope not in scopes:
                    raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: estate scope {scope} is unknown")
                value = round(value, 2)
                if value == 0:
                    continue
                for n in range(1, EST_COPIES.get(spec["slot"], 1) + 1):
                    rows.append([bundle + (f"x{n}" if n > 1 else ""), effect, scope, float(value * n), "start_turn_completed"])
                scoped = EST_SCOPED_TEXT.get((effect, scope))   # 0.8.24
                parts.append(scoped.format(v=f"{value:+g}") if scoped else fx_text(effect, value))
                icons.append(fx_icon(effect, value))
            parts.extend(growth_lines)
            icons.extend(growth_icons)
            for line, icon in spec.get("lines", [[]] * EST_TIERS)[i]:   # 0.8.18: realm-wide effects, in words
                parts.append(line)
                icons.append(icon)
            for good, amount in sorted(made.items()):
                if good_effect.get(good) and round(amount) > 0:
                    for n in range(1, EST_COPIES.get(spec["slot"], 1) + 1):
                        rows.append([bundle + (f"x{n}" if n > 1 else ""), good_effect[good], EST_PRODUCTION_SCOPE,
                                     float(round(amount) * n), "start_turn_completed"])
            for n in range(1, EST_COPIES.get(spec["slot"], 1) + 1):
                key_n = bundle + (f"x{n}" if n > 1 else "")
                title = f"{spec['name']}: {spec['tiers'][i]}" + (f" (x{n})" if n > 1 else "")
                bundles.append([key_n, spec["text"], title, "wealth_positive.png", "region"])
                LOCALISATION[f"effect_bundles_localised_title_{key_n}"] = title
                LOCALISATION[f"effect_bundles_localised_description_{key_n}"] = spec["text"]
            base = levels[src[i]] if src else None
            cost.append(int(spec["cost"][i]) if "cost" in spec else (int(round(base[4] * f, -1)) if base else EST_DEFAULT_COST[i]))
            turns.append(int(spec["turns"][i]) if "turns" in spec else (max(1, min(int(base[3]), i + 2)) if base else EST_DEFAULT_TURNS[i]))
            wealth.append(int(round(rich)))
            goods.append({g: int(round(v)) for g, v in made.items() if round(v) > 0})
            words.append("; ".join(p.replace(";", ",") for p in parts))
            icon_words.append(";".join(i if i in EST_FX_ICONS else ("wealth_negative.png" if "negative" in i else "wealth_positive.png") for i in icons))
            town.append(grow)
        entry = {"short": EST_SHORT.get(key, spec["name"]), "name": spec["name"], "slot": spec["slot"], "tiers": list(spec["tiers"]), "cost": cost, "turns": turns,
                 "wealth": wealth, "goods": goods, "fx": words, "fxi": icon_words, "text": spec["text"], "town": town}
        if src:
            entry["src"] = list(src)
        if "zones" in spec:
            entry["zones"] = {z: 1 for z in spec["zones"]}
        if "resources" in spec:
            entry["res"] = {r: 1 for r in spec["resources"]}
        if "muslim" in spec:
            entry["muslim"] = spec["muslim"]
        if spec.get("coastal"):
            entry["coastal"] = True
        if "stage" in spec:
            entry["sname"] = list(spec["stage"])
        if key in EST_BRANCH_ONLY:
            entry["bo"] = True
        chains_lua[key] = entry
        order.append(key)
    # 0.8.16: the message when an estate is finished, per estate and tier
    LOCALISATION["message_event_text_text_sotr_est_done_title"] = "Estate completed"
    for _key, _e in chains_lua.items():
        for _i in range(EST_TIERS):
            _nm = (_e.get("sname") or [""] * EST_TIERS)[_i] or _e["name"]
            _roman = ("I", "II", "III", "IV")[_i]
            _k = f"message_event_text_text_sotr_est_done_{_key}_{_i + 1}"
            LOCALISATION[_k] = f"{_nm} {_roman} ({_e['tiers'][_i]})"
            _fx = _e["fx"][_i]
            LOCALISATION[_k + "_secondary"] = (f"Work on {_nm} {_roman} ({_e['tiers'][_i]}) among the province's estates is finished, "
                                               "and it works from this turn." + (f" It gives: {_fx}." if _fx else ""))
    t.append("effect_bundles", bundles, (0,), "province estates")
    t.append("effect_bundles_to_effects_junctions", rows, (0, 1, 2), "province estates")
    # each region's resource, from the game's own slot templates
    resources = {}
    try:
        data = t.read(table_path(EST_RESOURCE_TABLE, t.paths))
        for r in read_table(data, "SSSSS"):
            if r[0] == "main_attila" and r[4] == "secondary" and r[3] != "rom_major_secondary":
                resources[r[2]] = r[3]
    except Exception as exc:  # the templates only refine the choice of special resource
        t.note("effect_bundles", f"[estates] region resources not read: {exc}")
    regions = {}
    for suffix, (zone, coast) in EST_REGIONS.items():
        key = "att_reg_" + suffix
        regions[key] = {"z": zone, "c": coast}
        if key in resources:
            regions[key]["r"] = resources[key]
    moved = sorted(k for k, r in levels.items() if r[1] in EST_MOVED_CHAINS
                   or (("monast" in k or "monest" in k or "khanqah" in k) and "religion" in k and not k.startswith(("bel_", "cha_")))
                   or EST_MASON_LEVELS.search(k))
    # 0.8.2: settlement buildings handed over to the province at a new
    # campaign's start: level -> (estate, tier)
    convert = {}
    for k in moved:
        r = levels[k]
        tier = max(1, min(EST_TIERS, int(r[2]) + 1))
        chain = r[1]
        estate = None
        m = re.search(r"_agriculture_([a-z]+)", k)
        if "_agriculture" in chain and m:
            estate = EST_CONVERT_BRANCHES.get(m.group(1), m.group(1))
        elif chain in EST_CONVERT_CHAINS:
            estate = EST_CONVERT_CHAINS[chain]
        elif EST_MASON_LEVELS.search(k):
            estate, tier = "guild_masons", max(1, min(EST_TIERS, int(r[2])))   # 0.8.18: the branch's tiers 1 to 3
        elif "khanqah" in k:
            estate = "khanqah"
        elif "monast" in k or "monest" in k:
            estate = "monastery"
        if estate in EST_CHAINS:
            convert[k] = {"c": estate, "t": tier}
    # 0.8.8: research. Each tier needs one of the technologies its settlement
    # buildings need (MK1212 lists one per tech tree; any one unlocks it).
    needs = {}
    for lvl, tech in t.get("building_level_required_technology_junctions"):
        if tech.startswith(EST_TECH_TREES):
            needs.setdefault(lvl, set()).add(tech)
    stands_for = {}
    for lvl, cv in convert.items():
        if levels[lvl][1] in avail_chains:
            stands_for.setdefault((cv["c"], cv["t"]), set()).add(lvl)
    tech_names, short_trees = {}, []
    for key, entry in chains_lua.items():
        spec = EST_CHAINS[key]
        per = []
        for i in range(EST_TIERS):
            lvls = set(stands_for.get((key, i + 1), ()))
            src = spec.get("src")
            if src and src[i] in levels and levels[src[i]][1] in avail_chains:
                lvls.add(src[i])
            ref = EST_TECH_REFS.get(key, (None,) * EST_TIERS)[i]
            if ref:
                pat = re.compile(ref)
                lvls |= {k for k, r in levels.items() if pat.search(k) and r[1] in avail_chains}
            techs = sorted(set().union(*(needs.get(l, set()) for l in lvls))) if lvls else []
            if i + 1 in EST_TECH_FIXED.get(key, {}):   # 0.8.20
                techs = sorted(EST_TECH_FIXED[key][i + 1])
                for x in techs:
                    if not game_loc.get(f"technologies_onscreen_name_{x}"):
                        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: technology {x} no longer exists in MK1212")
            if techs:
                missing = [tree for tree in EST_TECH_TREES if not any(x.startswith(tree) for x in techs)]
                if missing:
                    short_trees.append(f"{key} {i + 1}: {','.join(missing)}")
            for x in techs:
                tech_names[x] = game_loc.get(f"technologies_onscreen_name_{x}") or x
            per.append(techs)
        # 1.0.1: in each tech tree, a tier needs a technology the tiers before it
        # did not (where its buildings name one), so no tier is open for free
        for i in range(1, len(per)):
            if i + 1 in EST_TECH_FIXED.get(key, {}):
                continue
            earlier = set().union(*per[:i])
            kept = []
            for tree in EST_TECH_TREES:
                mine = [x for x in per[i] if x.startswith(tree)]
                newer = [x for x in mine if x not in earlier]
                kept += newer or mine
            per[i] = sorted(kept)
        entry["tech"] = per
    if short_trees:
        t.note("effect_bundles", "[estates] tiers with no technology in some tech trees (those realms build them freely): "
               + "; ".join(short_trees[:20]))
    EST_SUMMARY.update(tech_tiers=sum(1 for e in chains_lua.values() for x in e["tech"] if x))
    # 0.8.6: the settlement build menus no longer offer farms, resource
    # buildings or monasteries at all: their chains are not offered for
    # construction and no building upgrades into them. Buildings already
    # standing stay valid (their levels are untouched).
    moved_set = set(moved)
    avail = t.get("building_chain_availability_sets")
    before = len(avail)
    avail[:] = [r for r in avail if r[0] not in EST_MOVED_CHAINS]
    t.note("building_chain_availability_sets", f"[estates] {before - len(avail)} offers of farm and resource chains removed")
    ups = t.get("building_upgrades_junction")
    before = len(ups)
    ups[:] = [r for r in ups if r[1] not in moved_set]
    t.note("building_upgrades_junction", f"[estates] {before - len(ups)} upgrades into farms, resources and monasteries removed")
    EST_SUMMARY.update(offers_removed=before - len(ups))
    lua = ("-- province estates, generated by State of the Realm\n"
           + f"SOTR_EST_TOTAL, SOTR_EST_TIERS = {EST_TOTAL}, {EST_TIERS}\n"
           + "SOTR_EST_FIXED = " + _est_lua(list(EST_FIXED_SLOTS)) + "\n"
           + "SOTR_EST_ORDER = " + _est_lua(order) + "\n"
           + "SOTR_EST_CHAINS = {\n" + ",\n".join(f'  ["{k}"]={_est_lua(v)}' for k, v in chains_lua.items()) + "\n}\n"
           + "SOTR_EST_REGIONS = {\n" + ",\n".join(f'  ["{k}"]={_est_lua(v)}' for k, v in sorted(regions.items())) + "\n}\n"
           + "SOTR_EST_ICONS = {\n" + ",\n".join(f'  ["{k}"]={_est_lua(list(v))}' for k, v in sorted(EST_ICONS.items())) + "\n}\n"
           + "SOTR_EST_CONVERT = {\n" + ",\n".join(f'  ["{k}"]={_est_lua(v)}' for k, v in sorted(convert.items())) + "\n}\n"
           + "SOTR_EST_MOVED = {\n" + ",\n".join(f'  ["{k}"]=true' for k in moved) + "\n}\n"
           + "SOTR_EST_TECH_NAMES = " + _est_lua(tech_names) + "\n"
           + "SOTR_EST_TREE = " + _est_lua({f"{k}:{t}": list(v) for (k, t), v in EST_TREE.items()}) + "\n")
    _sup = {"att_sch_settlement_major", "att_sch_settlement_minor", "att_sch_nomad_settlement", "att_sch_barbmigs_settlement"}
    _mchains = {r[0] for r in t.get("building_chains") if r[4] in _sup}
    _main = {k: int(r[2]) for k, r in levels.items() if r[1] in _mchains}
    if len(_main) < 100:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: only {len(_main)} settlement main buildings found")
    lua += "SOTR_EST_MAIN = {\n" + ",\n".join(f'  ["{k}"]={v}' for k, v in sorted(_main.items())) + "\n}\n"
    GOODS_LUA_DATA = GOODS_LUA_DATA + lua.encode()
    EST_SUMMARY.update(converted=len(convert), chains=len(chains_lua), bundles=len(bundles), effects=len(rows), regions=len(regions),
                       resources=len(resources), moved=len(moved))


GOODS_SUMMARY = {}

# --- v0.4.16: the market button in MK1212's own button bar ---------------------
# The round buttons beside the faction emblem (Technology, Finance, Missions,
# Decisions, HRE, Pope, Diplomacy) are children of one button group in MK1212's
# interface layout. The market button is a copy of the Decisions button's block,
# with its own name, the base game's trade glyph and its own tooltip, placed
# after Decisions; the group's child count goes from 7 to 8. Every step checks
# the bytes it expects and refuses if MK1212's layout has changed.
LAYOUT_PATH = "ui/campaign ui/layout"
MARKET_BUTTON_ID = "SotR_Market_Button"
RANK_BUTTON_ID = "SotR_Rank_Button"


def _u16s(text: str) -> bytes:
    raw = text.encode("ascii")
    return struct.pack("<H", len(raw)) + raw


def _w16s(text: str) -> bytes:
    return struct.pack("<H", len(text)) + text.encode("utf-16-le")


def _layout_market_button(data: bytes) -> bytes:
    def fail(what):
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: market button: {what}; MK1212's layout has changed, refusing to edit it")
    if data.count(_u16s(MARKET_BUTTON_ID)):
        fail("the button is already there")
    decisions = _u16s("button_decisions") + _u16s("ButtonGroupButton")
    hre = _u16s("button_hre") + _u16s("ButtonGroupButton")
    technology = _u16s("button_technology") + _u16s("ButtonGroupButton")
    group = _u16s("button_group_management") + _u16s("ButtonGroup")
    for marker in (decisions, hre, technology, group):
        if data.count(marker) != 1:
            fail("expected one " + marker[2:].split(b"\x00")[0].decode(errors="replace"))
    start = data.index(decisions) - 4
    end = data.index(hre) - 4
    first = data.index(technology) - 4
    if not data.index(group) < first < start < end:
        fail("the buttons are not where expected")
    if data[first - 4:first] != struct.pack("<I", 7):
        fail("the button group does not hold 7 buttons")
    block = data[start:end]
    icon_old = _u16s("ui\\skins\\default\\icons_politics_seek_office.png")
    if block.count(icon_old) != 1 or not block.endswith(b"grp_gw_generic_button_small" + b"\x00" * 7):
        fail("the Decisions button is not as expected")
    copy = bytearray(block)
    uid = struct.pack("<I", 0x534F5452)  # "RTOS": a component id used nowhere else
    if data.count(uid):
        fail("the new button's id is already in use")
    copy[0:4] = uid
    copy = bytes(copy)
    copy = copy.replace(_u16s("button_decisions"), _u16s(MARKET_BUTTON_ID), 1)
    copy = copy.replace(icon_old, _u16s("ui\\skins\\default\\icon_trade.png"), 1)
    tip_old = _w16s("Objectives||View details of your current missions and of your ultimate victory objectives.")
    if copy.count(tip_old) == 1:
        copy = copy.replace(tip_old, _w16s("Market||Goods, prices and trade of the realm."), 1)
    # The copy's tooltip key, image ids and state ids are shared with Decisions
    # (the game looks them up by id), so they all get new values of their own.
    key_old = _w16s("button_decision_Tooltip_19003e")
    if copy.count(key_old) != 1:
        fail("the Decisions tooltip key is not as expected")
    copy = copy.replace(key_old, _w16s("sotr_market_button_Tooltip"), 1)
    ids = []
    for m in re.finditer(rb"(.{4})(.{2})ui\\skins", copy, re.S):
        ids.append(m.group(1))
    states = (b"NewState", b"active", b"hover", b"down", b"down_off", b"selected", b"selected_hover",
              b"selected_down", b"selected_down_off", b"inactive", b"selected_inactive")
    for name in states:
        for m in re.finditer(rb"(.{4})" + re.escape(struct.pack("<H", len(name)) + name) + rb"(?![A-Za-z_])", copy, re.S):
            ids.append(m.group(1))
    fresh = 0x53540000
    mapping = {}
    for old in ids:
        if old in mapping or old in (b"\x00" * 4, b"\xff" * 4) or old == uid:
            continue
        while struct.pack("<I", fresh) in data or struct.pack("<I", fresh) in copy:
            fresh += 1
        mapping[old] = struct.pack("<I", fresh)
        fresh += 1
    for old, new in mapping.items():
        copy = copy.replace(old, new)
    # 0.8.13: a second copy for the rankings, beside the market's, so it sits in
    # the bar at the bar's own size and spacing (0.8.12 placed one by hand)
    rank = bytearray(block)
    rank_uid = struct.pack("<I", 0x524F5452)  # "RTOR"
    if data.count(rank_uid) or copy.count(rank_uid):
        fail("the rankings button's id is already in use")
    rank[0:4] = rank_uid
    rank = bytes(rank)
    rank = rank.replace(_u16s("button_decisions"), _u16s(RANK_BUTTON_ID), 1)
    rank = rank.replace(icon_old, _u16s("ui\\skins\\default\\icon_objectives_trophy.png"), 1)
    if rank.count(tip_old) == 1:
        rank = rank.replace(tip_old, _w16s("Rankings||How the realms compare: territory, population, armies, treasury, trade and town wealth, over the campaign."), 1)
    rank = rank.replace(key_old, _w16s("sotr_rank_button_Tooltip"), 1)
    fresh2 = 0x53550000
    mapping2 = {}
    for old in ids:
        if old in mapping2 or old in (b"\x00" * 4, b"\xff" * 4) or old == uid:
            continue
        while (struct.pack("<I", fresh2) in data or struct.pack("<I", fresh2) in copy
               or struct.pack("<I", fresh2) in rank):
            fresh2 += 1
        mapping2[old] = struct.pack("<I", fresh2)
        fresh2 += 1
    for old, new in mapping2.items():
        rank = rank.replace(old, new)
    out = data[:first - 4] + struct.pack("<I", 9) + data[first:end] + copy + rank + data[end:]
    return out


# --- 1.0.14: the Free Companies button in MK1212's army panel -----------------
# The army panel's round buttons (Recruit, Mercenaries, MK1212's Crusaders, ...)
# are children of one button group, at fixed places 61 apart. The Free
# Companies button is a copy of the Crusaders button's block (hidden until the
# script shows it), named and pictured anew, placed after it (one place right);
# the script moves it into the Crusaders' place while that button is hidden.
# The group's child count goes from 7 to 8. Every step checks the bytes it
# expects and refuses if MK1212's layout has changed.
CO_BUTTON_ID = "SotR_Companies_Button"
CO_BUTTON_ICON = "icon_satrapy_levy.png"   # the base game's, for a levy raised whole (Sassanid satrapies)
CO_BUTTON_TIP = "Free Companies||Hire a whole company of mercenaries on offer where this army stands, and see your companies' contracts."
LOCALISATION["uied_component_texts_localised_string_sotr_companies_button_Tooltip"] = CO_BUTTON_TIP


def _layout_companies_button(data: bytes) -> bytes:
    def fail(what):
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: companies button: {what}; MK1212's layout has changed, refusing to edit it")
    bs = chr(92)
    if data.count(_u16s(CO_BUTTON_ID)):
        fail("the button is already there")
    crus = _u16s("button_crusaders") + _u16s("ButtonGroupButton")
    after = _u16s("button_contained_army_panel") + _u16s("ButtonGroupButton")
    first_b = _u16s("button_recruitment") + _u16s("ButtonGroupButton")
    group = _u16s("button_group_army") + _u16s("ButtonGroup")
    for marker in (crus, after, first_b, group):
        if data.count(marker) != 1:
            fail("expected one " + marker[2:].split(bytes([0]))[0].decode(errors="replace"))
    start = data.index(crus) - 4
    end = data.index(after) - 4
    first = data.index(first_b) - 4
    if not data.index(group) < first < start < end:
        fail("the buttons are not where expected")
    if data[first - 4:first] != struct.pack("<I", 7):
        fail("the army buttons' group does not hold 7 buttons")
    block = data[start:end]
    icon_old = _u16s("ui" + bs + "skins" + bs + "default" + bs + "icon_crusaders.png")
    tip_old = _w16s("Recruit Crusaders")
    key_old = _w16s("button_confirm_Tooltip_2d0066")
    if block.count(icon_old) != 1 or block.count(tip_old) != 1 or block.count(key_old) != 1:
        fail("the Crusaders button is not as expected")
    k = 4 + len(crus)
    if struct.unpack("<ii", block[k:k + 8]) != (183, 0):
        fail("the Crusaders button is not in its place")
    uid = struct.pack("<I", 0x434F5452)   # "RTOC": a component id used nowhere else
    if data.count(uid):
        fail("the new button's id is already in use")
    copy = uid + block[4:k] + struct.pack("<ii", 244, 0) + block[k + 8:]
    copy = copy.replace(_u16s("button_crusaders"), _u16s(CO_BUTTON_ID), 1)
    copy = copy.replace(icon_old, _u16s("ui" + bs + "skins" + bs + "default" + bs + CO_BUTTON_ICON), 1)
    copy = copy.replace(tip_old, _w16s(CO_BUTTON_TIP), 1)
    copy = copy.replace(key_old, _w16s("sotr_companies_button_Tooltip"), 1)
    # the copy's image and state ids are shared with Crusaders (the game looks
    # them up by id): each gets a new value of its own
    ids = []
    for m in re.finditer(b"(.{4})(.{2})ui" + bytes([92, 92]) + b"skins", copy, re.S):
        ids.append(m.group(1))
    states = (b"NewState", b"active", b"hover", b"down", b"down_off", b"selected", b"selected_hover",
              b"selected_down", b"selected_down_off", b"inactive", b"selected_inactive")
    for name in states:
        for m in re.finditer(b"(.{4})" + re.escape(struct.pack("<H", len(name)) + name) + b"(?![A-Za-z_])", copy, re.S):
            ids.append(m.group(1))
    fresh = 0x53560000
    mapping = {}
    for old in ids:
        if old in mapping or old in (bytes(4), bytes([255]) * 4) or old == uid:
            continue
        while struct.pack("<I", fresh) in data or struct.pack("<I", fresh) in copy:
            fresh += 1
        mapping[old] = struct.pack("<I", fresh)
        fresh += 1
    for old, new in mapping.items():
        copy = copy.replace(old, new)
    return data[:first - 4] + struct.pack("<I", 8) + data[first:end] + copy + data[end:]


# --- v0.4.21: table styling for the market panel -------------------------------
# Row shading and column lines for the goods table. Scripts cannot draw, so
# these are three tiny interface layouts of our own: copies of MK1212's bullet
# layout (ui/new/template_bullet_point) showing a plain image of our own at a
# fixed size, with ids of their own so the game does not mix their images up
# with the bullet's. The images are solid colours written here as PNGs.
STYLE_TEMPLATE = "ui/new/template_bullet_point"
STYLE_TEMPLATE_IMAGE = b"ui\\skins\\default\\bullet_point.png"
STYLE_LAYOUTS = {   # layout: (image, width, height, rgba)
    "ui/new/sotr_row_band": ("sotr_row_band.png", 570, 21, (135, 111, 69, 56)),
    "ui/new/sotr_col_line": ("sotr_col_line.png", 1, 21, (102, 49, 36, 110)),
    "ui/new/sotr_table_rule": ("sotr_table_rule.png", 570, 2, (102, 49, 36, 190)),
}


# 0.8.6: the Province panel's own shapes: hollow frames in the colours the
# settlement panel gives each kind of building (the card's picture shows
# through), a gold frame for the selected card, a faint parchment fill and a
# "+" for an empty slot, as on the settlement panel. kind: frame (border
# width), fill, plus.
EST_MID = (144, 101)       # the province's ten cards
EST_CARD_SHAPES = {   # layout: (image, size, rgba, kind, border)
    "ui/new/sotr_est_frame_sel": ("sotr_est_frame_sel.png", (154, 111), (232, 196, 108, 255), "frame", 5),
    "ui/new/sotr_est_frame_religious": ("sotr_est_frame_religious.png", (150, 107), (104, 74, 128, 255), "frame", 3),
    "ui/new/sotr_est_frame_guild": ("sotr_est_frame_guild.png", (150, 107), (139, 52, 40, 255), "frame", 3),
    "ui/new/sotr_est_frame_infra": ("sotr_est_frame_infra.png", (150, 107), (92, 110, 128, 255), "frame", 3),
    "ui/new/sotr_est_frame_special": ("sotr_est_frame_special.png", (150, 107), (176, 138, 58, 255), "frame", 3),
    "ui/new/sotr_est_frame_coastal": ("sotr_est_frame_coastal.png", (150, 107), (62, 104, 150, 255), "frame", 3),
    "ui/new/sotr_est_frame_farm": ("sotr_est_frame_farm.png", (150, 107), (79, 122, 58, 255), "frame", 3),
    "ui/new/sotr_est_frame_damaged": ("sotr_est_frame_damaged.png", (150, 107), (176, 40, 30, 255), "frame", 5),
    "ui/new/sotr_est_empty": ("sotr_est_empty.png", (144, 101), (120, 98, 62, 46), "fill", 0),
    # 0.8.8: the panel's plain background (no parchment, no middle fold)
    "ui/new/sotr_est_bg": ("sotr_est_bg.png", (1367, 718), (226, 215, 188, 255), "fill", 0),
    "ui/new/sotr_est_plus": ("sotr_est_plus.png", (44, 44), (96, 76, 48, 210), "plus", 0),
    "ui/new/sotr_est_optframe": ("sotr_est_optframe.png", (126, 90), (70, 52, 30, 255), "frame", 3),
    "ui/new/sotr_est_optframe_off": ("sotr_est_optframe_off.png", (126, 90), (150, 140, 120, 255), "frame", 3),
    "ui/new/sotr_est_bigframe": ("sotr_est_bigframe.png", (222, 158), (70, 52, 30, 255), "frame", 3),
    # 0.8.11: the strip's cards are the settlement panel's size (108 by 76)
    "ui/new/sotr_est_cframe_sel": ("sotr_est_cframe_sel.png", (118, 86), (232, 196, 108, 255), "frame", 5),
    "ui/new/sotr_est_cframe_religious": ("sotr_est_cframe_religious.png", (114, 82), (104, 74, 128, 255), "frame", 3),
    "ui/new/sotr_est_cframe_guild": ("sotr_est_cframe_guild.png", (114, 82), (139, 52, 40, 255), "frame", 3),
    "ui/new/sotr_est_cframe_infra": ("sotr_est_cframe_infra.png", (114, 82), (92, 110, 128, 255), "frame", 3),
    "ui/new/sotr_est_cframe_special": ("sotr_est_cframe_special.png", (114, 82), (176, 138, 58, 255), "frame", 3),
    "ui/new/sotr_est_cframe_coastal": ("sotr_est_cframe_coastal.png", (114, 82), (62, 104, 150, 255), "frame", 3),
    "ui/new/sotr_est_cframe_farm": ("sotr_est_cframe_farm.png", (114, 82), (79, 122, 58, 255), "frame", 3),
    "ui/new/sotr_est_cframe_damaged": ("sotr_est_cframe_damaged.png", (114, 82), (176, 40, 30, 255), "frame", 4),
    "ui/new/sotr_est_cframe_opt": ("sotr_est_cframe_opt.png", (114, 82), (196, 170, 110, 255), "frame", 3),
    "ui/new/sotr_est_cframe_off": ("sotr_est_cframe_off.png", (114, 82), (110, 100, 88, 255), "frame", 3),
    "ui/new/sotr_est_cempty": ("sotr_est_cempty.png", (108, 76), (120, 98, 62, 46), "fill", 0),
    # the build menu's box: dark, as the game's own menus and tooltips
    "ui/new/sotr_est_popfill": ("sotr_est_popfill.png", (128, 96), (34, 30, 26, 236), "fill", 0),
    "ui/new/sotr_est_popframe": ("sotr_est_popframe.png", (132, 100), (150, 132, 96, 255), "frame", 2),
}
# 0.8.14: an empty slot outlined in its kind's colour, as 0.8.11 drew it
for _kind, _rgba in (("religious", (104, 74, 128, 255)), ("guild", (139, 52, 40, 255)), ("infra", (92, 110, 128, 255)),
                     ("special", (176, 138, 58, 255)), ("coastal", (62, 104, 150, 255)), ("farm", (79, 122, 58, 255)),
                     ("plain", (120, 98, 62, 255)), ("off", (128, 120, 108, 220))):
    EST_CARD_SHAPES[f"ui/new/sotr_est_eframe_{_kind}"] = (f"sotr_est_eframe_{_kind}.png", (108, 76), _rgba, "frame", 2)
EST_CARD_SHAPES["ui/new/sotr_est_shutfill"] = ("sotr_est_shutfill.png", (104, 72), (60, 50, 40, 70), "fill", 0)

# 0.8.11: the strip is drawn from the game's own skin: the settlement panel's
# stone bar, its parchment, the name plate and the tier numerals of its
# building cards. The images stay where the game keeps them (the faction's
# skin replaces them as it does for the game's own panels); each layout
# here declares the size the strip draws them at.
EST_SKIN_LAYOUTS = {   # layout: (image, size)
    "ui/new/sotr_skin_hbar": ("ui\\skins\\default\\panel_h_bar.png", (864, 85)),
    "ui/new/sotr_skin_parch": ("ui\\skins\\default\\panel_tile_parchment_basic_tile.png", (260, 270)),
    "ui/new/sotr_skin_plate": ("ui\\skins\\default\\tooltip_frame_title.png", (360, 50)),
    "ui/new/sotr_skin_num1": ("ui\\skins\\default\\settlement_silver_numeral_1.png", (40, 28)),
    "ui/new/sotr_skin_num2": ("ui\\skins\\default\\settlement_silver_numeral_2.png", (40, 28)),
    "ui/new/sotr_skin_num3": ("ui\\skins\\default\\settlement_silver_numeral_3.png", (40, 28)),
    "ui/new/sotr_skin_num4": ("ui\\skins\\default\\settlement_silver_numeral_4.png", (40, 28)),
    "ui/new/sotr_skin_num5": ("ui\\skins\\default\\settlement_silver_numeral_5.png", (40, 28)),
}
EST_SMALL = (108, 76)      # the strip's cards

# 0.8.12: the Province strip and its building box drawn as the settlement
# panel and the game's building box are: the same frame, bars, parchment,
# name plate, card frames (tinted per kind of slot, as the game tints them),
# silver tier numerals at their own size, the upgrade hammer and the menu's
# demolish, convert and repair pictures.
# the effect icons the estates use (MK1212's effects table, 17 December 2026);
# an icon not listed here is drawn as the plain wealth icon
EST_FX_ICONS = ('accuracy_negative.png', 'accuracy_positive.png', 'agent_negative.png', 'agent_positive.png', 'archer_negative.png',
                'archer_positive.png', 'artillery_negative.png', 'artillery_positive.png', 'battle_movement_negative.png',
                'battle_movement_positive.png', 'campaign_movement_negative.png', 'campaign_movement_positive.png', 'cavalry_negative.png',
                'cavalry_positive.png', 'champion_negative.png', 'champion_positive.png', 'construction_negative.png',
                'construction_positive.png', 'dignitary_negative.png', 'dignitary_positive.png', 'experience_negative.png',
                'experience_positive.png', 'food_negative.png', 'food_positive.png', 'growth_positive.png', 'infantry_negative.png',
                'infantry_positive.png', 'navy_negative.png', 'navy_positive.png', 'public_order_negative.png', 'public_order_positive.png',
                'religion_catholic_negative.png', 'religion_catholic_positive.png', 'religion_cha_islam_negative.png',
                'religion_cha_islam_positive.png', 'religion_negative.png', 'religion_positive.png', 'replenishment_negative.png',
                'replenishment_positive.png', 'resource_negative.png', 'resource_positive.png', 'sanitation_negative.png',
                'sanitation_positive.png', 'tax_growth_1.png', 'tax_growth_negative.png', 'technology_negative.png',
                'technology_positive.png', 'trade_negative.png', 'trade_positive.png', 'wealth_negative.png', 'wealth_positive.png')
EST_PIC = (92, 60)          # the picture inside a 108 by 76 card frame
EST_DETAIL = (220, 140)     # the picture in the building box
UI_LAYOUTS = {   # layout: (image, size, scales as a frame, colour)
    "ui/new/sotr_k_frame": ("tooltip_frame.png", (864, 296), True, None),
    "ui/new/sotr_k_hbar2": ("panel_h_bar_unmerged_2.png", (849, 19), True, None),
    "ui/new/sotr_k_parch": ("panel_tile_parchment_basic_no_line.png", (805, 190), True, None),
    "ui/new/sotr_k_parchc": ("panel_tile_parchment_basic_no_line_corner.png", (159, 190), True, None),
    "ui/new/sotr_k_shadow": ("panel_tile_basic_shadow.png", (864, 59), False, None),
    "ui/new/sotr_k_plate": ("tooltip_frame_title.png", (360, 50), True, None),
    "ui/new/sotr_k_tab": ("tab_small_selected.png", (280, 39), True, None),
    "ui/new/sotr_k_info": ("info_frame.png", (300, 560), True, None),
    "ui/new/sotr_k_radar": ("radar_frame.png", (300, 620), True, None),
    "ui/new/sotr_k_pbasic": ("panel_tile_parchment_basic.png", (288, 608), True, None),
    "ui/new/sotr_k_ptile": ("panel_tile_parchment_basic_tile.png", (260, 260), False, None),
    "ui/new/sotr_k_hline": ("h_line.png", (233, 24), True, None),
    "ui/new/sotr_k_pbar": ("panel_tile_parchment_hbar.png", (98, 19), True, None),
    "ui/new/sotr_k_sframe": ("settlement_frame.png", (94, 62), True, None),
    "ui/new/sotr_k_sel": ("unit_card_frame_selected.png", (124, 92), True, None),
    "ui/new/sotr_k_dark": ("expand_slot_frame.png", (108, 76), True, None),
    "ui/new/sotr_k_upg": ("icon_upgrade.png", (20, 20), False, None),
    "ui/new/sotr_k_dismantle": ("building_slot_dismantle.png", (50, 43), False, None),
    "ui/new/sotr_k_repair": ("building_slot_repair.png", (50, 43), False, None),
    "ui/new/sotr_k_convert": ("building_slot_convert.png", (50, 43), False, None),
    "ui/new/sotr_k_convsm": ("building_slot_convert.png", (28, 24), False, None),
    "ui/new/sotr_k_damaged": ("damaged_building .png", (46, 46), False, None),
    "ui/new/sotr_k_num1": ("settlement_silver_numeral_1.png", (12, 19), False, None),
    "ui/new/sotr_k_num2": ("settlement_silver_numeral_2.png", (21, 19), False, None),
    "ui/new/sotr_k_num3": ("settlement_silver_numeral_3.png", (29, 19), False, None),
    "ui/new/sotr_k_num4": ("settlement_silver_numeral_4.png", (28, 20), False, None),
    "ui/new/sotr_k_num5": ("settlement_silver_numeral_5.png", (21, 20), False, None),
    "ui/new/sotr_k_coin": ("income_icon.png", (18, 14), False, None),
}
for _kind, _rgba in (("religious", (196, 160, 232, 255)), ("guild", (236, 146, 132, 255)), ("infra", (176, 192, 222, 255)),
                     ("special", (240, 206, 136, 255)), ("coastal", (140, 186, 236, 255)), ("farm", (164, 210, 146, 255)),
                     ("plain", (255, 255, 255, 255)), ("damaged", (236, 96, 80, 255)), ("off", (150, 150, 150, 200))):
    UI_LAYOUTS[f"ui/new/sotr_k_cframe_{_kind}"] = ("building_type_frame.png", (108, 76), True, _rgba)
UI_LAYOUTS["ui/new/sotr_k_bigframe"] = ("building_type_frame.png", (236, 156), True, (236, 220, 190, 255))
UI_LAYOUTS["ui/new/sotr_k_lock"] = ("lock_closed.png", (20, 20), False, None)   # 0.8.14: a slot the town has not opened
UI_LAYOUTS["ui/new/sotr_k_lockbig"] = ("icon_locked_tech_chain.png", (50, 50), False, None)
# 0.8.12: each good's icon in the market panel: the icon the game's Trade &
# Finance screen shows for it (MK1212's resources table, 18 December 2026)
GOODS_ICON_PATHS = {
    'res_att_dye': 'ui\\campaign ui\\pips\\resource_copper.png', 'res_att_gems': 'ui\\campaign ui\\pips\\resource_wax.png',
    'res_att_industry': 'ui\\campaign ui\\pips\\resource_textiles.png', 'res_att_salt': 'ui\\campaign ui\\pips\\resource_salt.png',
    'res_att_slaves': 'ui\\campaign ui\\pips\\resource_slaves.png', 'res_att_spices': 'ui\\campaign ui\\pips\\resource_spice.png',
    'res_cha_cloth': 'ui\\campaign ui\\pips\\resource_textiles.png', 'res_mk_grain': 'ui\\campaign ui\\pips\\resource_grain.png',
    'res_mk_silver': 'ui\\campaign ui\\pips\\resource_silver.png', 'res_mk_sugar': 'ui\\campaign ui\\pips\\resource_sugar.png',
    'res_rom_glass': 'ui\\campaign ui\\pips\\resource_glass.png', 'res_rom_iron': 'ui\\campaign ui\\pips\\resource_iron.png',
    'res_rom_lead': 'ui\\campaign ui\\pips\\resource_glass.png', 'res_rom_leather': 'ui\\campaign ui\\pips\\resource_fur.png',
    'res_rom_marble': 'ui\\campaign ui\\pips\\resource_marble.png', 'res_rom_oil': 'ui\\campaign ui\\pips\\resource_olive_oil.png',
    'res_rom_textiles': 'ui\\campaign ui\\pips\\resource_silk.png', 'res_rom_timber': 'ui\\campaign ui\\pips\\region_specialty_timber.png',
    'res_rom_wine': 'ui\\campaign ui\\pips\\resource_wine.png', 'res_sotr_cotton': 'ui\\campaign ui\\pips\\resource_cotton.png',
    'res_sotr_dates': 'ui\\campaign ui\\pips\\resource_dates.png', 'res_sotr_fine_clothing': 'ui\\campaign ui\\pips\\resource_fine_clothing.png',
    'res_sotr_flax': 'ui\\campaign ui\\pips\\resource_flax.png', 'res_sotr_gold': 'ui\\campaign ui\\pips\\region_specialty_gold.png',
    'res_sotr_hemp': 'ui\\campaign ui\\pips\\resource_hemp.png', 'res_sotr_honey': 'ui\\campaign ui\\pips\\resource_honey.png',
    'res_sotr_horses': 'ui\\campaign ui\\pips\\resource_horses.png', 'res_sotr_incense': 'ui\\campaign ui\\pips\\resource_incense.png',
    'res_sotr_ivory': 'ui\\campaign ui\\pips\\resource_ivory.png', 'res_sotr_paper': 'ui\\campaign ui\\pips\\resource_paper.png',
    'res_sotr_rice': 'ui\\campaign ui\\pips\\resource_rice.png', 'res_sotr_saffron': 'ui\\campaign ui\\pips\\resource_saffron.png',
    'res_sotr_wool': 'ui\\campaign ui\\pips\\resource_wool.png',
}
for _good, _path in GOODS_ICON_PATHS.items():
    # 0.8.13: copied into our own skin folder at launch (the pips folder drew white)
    UI_LAYOUTS[f"ui/new/sotr_res_{_good}"] = (f"sotr_res_{_good}.png", (20, 20), False, None)
# 0.8.12: the rankings screen. The leaders' portraits of MK1212's campaign
# selection screen (one per faction that has one), the game's inactive tab,
# and a point of each of the graph's eight colours.
RANK_PORTRAITS = ("abbasids", "almohad", "antioch", "aragon", "austria", "ayyubid", "bohemia", "brabant", "bulgaria", "burgundy",
                  "castile", "cilicia", "croatia", "cumans", "denmark", "england", "epirus", "flanders", "france", "genoa",
                  "georgia", "ghurid", "goldenhorde", "hafsid", "hre", "hungary", "ildegizid", "ilkhanate", "jerusalem", "khwarazm",
                  "kiev", "latinempire", "lithuania", "lorraine", "makuria", "marinid", "milan", "navarre", "nicaea", "pisa",
                  "poland", "portugal", "schwyz", "scotland", "seljuks", "serbia", "sicily", "sweden", "teuton", "toulouse",
                  "trebizond", "trier", "venice", "volga", "wales")
RANK_COLOURS = GRAPH_COLOURS   # 0.8.24: one palette
UI_LAYOUTS["ui/new/sotr_k_tab2"] = ("tab_small_active.png", (150, 36), True, None)
UI_LAYOUTS["ui/new/sotr_k_pframe"] = ("settlement_frame.png", (248, 400), True, None)
UI_SHAPES = {   # layout: (image, size, rgba, kind, border) - drawn by us
    "ui/new/sotr_k_token": ("sotr_k_token.png", (30, 30), (222, 206, 170, 255), "token", 0),
    "ui/new/sotr_k_empty": ("sotr_k_empty.png", (108, 76), (232, 222, 196, 110), "fill", 0),
    "ui/new/sotr_k_plus": ("sotr_k_plus.png", (46, 46), (120, 104, 80, 170), "plus", 0),
    "ui/new/sotr_k_shade": ("sotr_k_shade.png", (92, 60), (20, 16, 10, 120), "fill", 0),
    "ui/new/sotr_k_dot": ("sotr_k_dot.png", (8, 8), (255, 255, 255, 255), "token", 0),
    "ui/new/sotr_k_axis": ("sotr_k_axis.png", (4, 4), (73, 31, 24, 200), "fill", 0),
    "ui/new/sotr_k_grid": ("sotr_k_grid.png", (4, 4), (73, 31, 24, 60), "fill", 0),
    "ui/new/sotr_k_band": ("sotr_k_band.png", (4, 4), (135, 111, 69, 60), "fill", 0),
    "ui/new/sotr_k_dim": ("sotr_k_dim.png", (4, 4), (12, 10, 8, 170), "fill", 0),
}
for _k, _rgba in enumerate(RANK_COLOURS):
    UI_SHAPES[f"ui/new/sotr_k_dot{_k + 1}"] = (f"sotr_k_dot{_k + 1}.png", (9, 9), _rgba, "token", 0)
    UI_SHAPES[f"ui/new/sotr_k_pip{_k + 1}"] = (f"sotr_k_pip{_k + 1}.png", (5, 5), _rgba, "fill", 0)   # 0.8.24: a chart's mark
    UI_SHAPES[f"ui/new/sotr_k_seg{_k + 1}"] = (f"sotr_k_seg{_k + 1}.png", (4, 4), _rgba, "fill", 0)


def _png(width, height, pixel) -> bytes:
    """A PNG of the given size; pixel(x, y) gives an (r, g, b, a) tuple."""
    import zlib
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + b"".join(bytes(pixel(x, y)) for x in range(width)) for y in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def _shape_png(size, rgba, kind, border) -> bytes:
    w, h = size
    clear = (0, 0, 0, 0)
    if kind == "frame":
        return _png(w, h, lambda x, y: rgba if (x < border or y < border or x >= w - border or y >= h - border) else clear)
    if kind == "plus":
        import math
        cx, cy, radius = (w - 1) / 2, (h - 1) / 2, w / 2 - 2
        def px(x, y):
            d = math.hypot(x - cx, y - cy)
            ring = max(0.0, 1.0 - abs(d - radius) / 1.4)
            bar = 1.0 if (abs(x - cx) <= 1.6 and abs(y - cy) <= radius * 0.55) or \
                         (abs(y - cy) <= 1.6 and abs(x - cx) <= radius * 0.55) else 0.0
            a = max(ring, bar)
            return (rgba[0], rgba[1], rgba[2], int(rgba[3] * a))
        return _png(w, h, px)
    if kind == "token":
        import math
        cx, cy, radius = (w - 1) / 2, (h - 1) / 2, w / 2 - 0.5
        def px(x, y):
            d = math.hypot(x - cx, y - cy)
            if d > radius:
                return (0, 0, 0, max(0, int(255 * (1 - (d - radius)))) if d < radius + 1 else 0)
            if d > radius - 2.2:
                return (60, 44, 28, 255)
            return rgba
        return _png(w, h, px)
    return _solid_png(rgba)


def _solid_png(rgba, size=4) -> bytes:
    import zlib
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + bytes(rgba) * size for _ in range(size))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def _style_layout(data: bytes, index: int, image: str, width: int, height: int, stretch=False, rgba=None) -> bytes:
    def fail(why):
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: MK1212's bullet layout has changed ({why}); refusing to copy it")
    if not data.startswith(b"Version09"):
        fail("version")
    old = struct.pack("<H", len(STYLE_TEMPLATE_IMAGE)) + STYLE_TEMPLATE_IMAGE
    if data.count(old) != 1:
        fail("image path")
    at = data.index(old)
    image_uid = data[at - 4:at]
    path = (image if "\\" in image else "ui\\skins\\default\\" + image).encode()
    size = struct.pack("<II", width, height)
    if data[at + len(old):at + len(old) + 8] != struct.pack("<II", 16, 16):
        fail("image size")
    out = data[:at] + struct.pack("<H", len(path)) + path + size + data[at + len(old) + 8:]
    place = image_uid + b"\x00" * 8 + struct.pack("<II", 16, 16)
    if out.count(place) != 1:
        fail("image placement")
    out = out.replace(place, image_uid + b"\x00" * 8 + size)
    # 0.8.12: the image's colour (the game tints its building-card frames so)
    # and its scaling: frames and bars scale as the game's own do (the flag the
    # settlement panel sets on its frame, bars and parchment)
    at2 = out.index(image_uid + b"\x00" * 8 + size) + len(image_uid) + 16
    if out[at2:at2 + 4] != b"\xff\xff\xff\xff":
        fail("image colour")
    if rgba is not None:
        r, g, b, a = rgba
        out = out[:at2] + bytes([b, g, r, a]) + out[at2 + 4:]
    if stretch:
        out = out[:at2 + 4] + b"\x01" + out[at2 + 5:]
    name = b"\x15\x00template_bullet_point"
    if out.count(name) != 1:
        fail("component name")
    state = out.index(b"\x08\x00NewState", out.index(name))
    out = out[:state + 10] + size + out[state + 18:]
    # fresh ids for every component, state and image of the copy
    seen = set()
    for m in re.finditer(rb"(.{4})\x08\x00NewState", out, re.S):
        seen.add(m.group(1))
    for m in re.finditer(rb"(.{4})(.{2})(?:root|template_bullet_point)", out, re.S):
        seen.add(m.group(1))
    seen.add(image_uid)
    for k, uid in enumerate(sorted(seen)):
        fresh = b"S" + bytes([0x53 + index // 200, 0x30 + index % 200, 0x41 + k])
        if out.count(uid) < 1 or fresh in data:
            fail("ids")
        out = out.replace(uid, fresh)
    return out


def _piece_layout(data: bytes, index: int, image: str, native, size, tiled, margins, rgba=None) -> bytes:
    """0.8.13: one image at one size, set up as the game's own layouts set it up:
    the image declared at its own size, drawn at `size`, tiled or stretched, its
    margins kept whole, and free to be resized. A copy of MK1212's bullet layout."""
    def fail(why):
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: MK1212's bullet layout has changed ({why}); refusing to copy it")
    if not data.startswith(b"Version09"):
        fail("version")
    old = struct.pack("<H", len(STYLE_TEMPLATE_IMAGE)) + STYLE_TEMPLATE_IMAGE
    if data.count(old) != 1:
        fail("image path")
    at = data.index(old)
    image_uid = data[at - 4:at]
    path = (image if "\\" in image else "ui\\skins\\default\\" + image).encode()
    if data[at + len(old):at + len(old) + 8] != struct.pack("<II", 16, 16):
        fail("image size")
    out = data[:at] + struct.pack("<H", len(path)) + path + struct.pack("<II", *native) + data[at + len(old) + 8:]
    place = image_uid + b"\x00" * 8 + struct.pack("<II", 16, 16)
    if out.count(place) != 1:
        fail("image placement")
    sz = struct.pack("<II", *size)
    out = out.replace(place, image_uid + b"\x00" * 8 + sz)
    colour = out.index(image_uid + b"\x00" * 8 + sz) + len(image_uid) + 16
    if out[colour:colour + 4] != b"\xff\xff\xff\xff":
        fail("image colour")
    if rgba is not None:
        r, g, b, a = rgba
        out = out[:colour] + bytes([b, g, r, a]) + out[colour + 4:]
    # after the colour: tiled (0), ..., can be resized across and down (15, 16),
    # ..., the four margins (47 to 62), as the game's own layouts store them
    t = colour + 4
    tail = bytearray(out[t:t + 63])
    if len(tail) < 63 or tail[0] or tail[15] or tail[16] or any(tail[47:63]):
        fail("image settings")
    tail[0] = 1 if tiled else 0
    tail[15] = tail[16] = 1
    tail[47:63] = struct.pack("<4f", *margins)
    out = out[:t] + bytes(tail) + out[t + 63:]
    name = b"\x15\x00template_bullet_point"
    if out.count(name) != 1:
        fail("component name")
    state = out.index(b"\x08\x00NewState", out.index(name))
    out = out[:state + 10] + sz + out[state + 18:]
    seen = set()
    for m in re.finditer(rb"(.{4})\x08\x00NewState", out, re.S):
        seen.add(m.group(1))
    for m in re.finditer(rb"(.{4})(.{2})(?:root|template_bullet_point)", out, re.S):
        seen.add(m.group(1))
    seen.add(image_uid)
    for k, uid in enumerate(sorted(seen)):
        fresh = b"Z" + bytes([0x30 + index // 200, 0x30 + index % 200, 0x41 + k])
        if out.count(uid) < 1 or fresh in data:
            fail("ids")
        out = out.replace(uid, fresh)
    return out


# 0.8.12: text in the game's own type. MK1212's plain text layout (tx_votes)
# is copied with the font and text style of the game's panels: the dark
# small capitals of parchment headings, the light capitals of the name plates,
# the italic of building descriptions and the light text of dark panels.
TEXT_TEMPLATE = "ui/new/tx_votes"
TEXT_LAYOUTS = {  # layout: (font, size, a, b, colour as the game stores it (BGRA), text style)
    "ui/new/sotr_tx_head": ("la_gioconda_uppercase", 16, 2, 1, "181f49ff", "parchment_header"),
    "ui/new/sotr_tx_sect": ("la_gioconda_uppercase", 18, 4, 0, "d7f8ffff", "fe_section_heading"),
    "ui/new/sotr_tx_para": ("la_gioconda_uppercase", 16, 4, 0, "d7f8ffff", "fe_paragraph_heading"),
    "ui/new/sotr_tx_ital": ("georgia_italic", 12, 2, 1, "181f49ff", "parchment italic"),
    "ui/new/sotr_tx_light": ("la_gioconda", 12, 7, 0, "d7f8ffff", "fe_text"),
    "ui/new/sotr_tx_small": ("la_gioconda", 10, 6, 1, "181f49ff", "parchment_text"),
}


def _text_layout(data: bytes, index: int, font: str, size: int, a: int, b: int, colour: str, style: str) -> bytes:
    def fail(why):
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: MK1212's text layout has changed ({why}); refusing to copy it")
    name = b"\x08\x00tx_votes"
    if data.count(name) != 1:
        fail("component name")
    old = b"\x0b\x00la_gioconda" + struct.pack("<III", 12, 6, 1) + bytes.fromhex("181f49ff") + b"\x0e\x00parchment_text"
    at = data.find(old, data.index(name))
    if at < 0:
        fail("text style")
    new = (struct.pack("<H", len(font)) + font.encode() + struct.pack("<III", size, a, b) + bytes.fromhex(colour)
           + struct.pack("<H", len(style)) + style.encode())
    out = data[:at] + new + data[at + len(old):]
    seen = set()
    for m in re.finditer(rb"(.{4})\x08\x00NewState", out, re.S):
        seen.add(m.group(1))
    for m in re.finditer(rb"(.{4})(.{2})(?:root|tx_votes)", out, re.S):
        seen.add(m.group(1))
    for k, uid in enumerate(sorted(seen)):
        fresh = b"T" + bytes([0x53 + index // 200, 0x30 + index % 200, 0x41 + k])
        if out.count(uid) < 1 or fresh in data:
            fail("ids")
        out = out.replace(uid, fresh)
    return out


RANK_BUTTON_TEMPLATE = "ui/new/button_small_decision_map"


def _button_layout(data: bytes, icon: str) -> bytes:
    """0.8.12: a copy of MK1212's small map button with another icon and fresh ids."""
    old = b"ui/skins/default/icon_decision_map.png"
    at = data.find(struct.pack("<H", len(old)) + old)
    if not data.startswith(b"Version09") or at < 0:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: MK1212's map button has changed; refusing to copy it")
    new = icon.encode()
    out = data[:at] + struct.pack("<H", len(new)) + new + data[at + 2 + len(old):]
    names = (b"root", b"NewState", b"button_small", b"hover", b"inactive", b"active", b"down", b"down_off")
    seen = set()
    for m in re.finditer(rb"(.{4})([\x03-\x7f])\x00([ -~]{3,80})", out, re.S):
        n = m.group(2)[0]
        name = m.group(3)[:n]
        if name in names or name.lower().endswith(b".png"):
            seen.add(m.group(1))
    seen.discard(b"\x00\x00\x00\x00")
    for k, uid in enumerate(sorted(seen)):
        fresh = b"R" + bytes([0x52, 0x41 + k, 0x41])
        out = out.replace(uid, fresh)
    return out


# 1.0.9: the Doge's portrait in the Election panel, as the College of Cardinals
# shows the Pope's: a copy of MK1212's College panel with the figure and pose
# MK1212's campaign menu shows for Venice (its frontend_faction_leaders table,
# 22 December 2026: the campaign general mk_campaign_ven_t1_general_01, in the
# Doge's cap, in the Alamanni leader's pose) and Venice's flag in place of the
# Papacy's, the College's outer frame and bar drawn clear, and fresh ids for
# every component, state and image of the copy. The script shows only the
# portrait, its flag and its name plate.
DOGE_TEMPLATE = "ui/new/college_of_cardinals_panel"
DOGE_LAYOUT = "ui/new/sotr_doge_panel"
DOGE_SWAPS = (
    ("VariantMeshes/VariantMeshDefinitions/mk_pap_t1_pope_chair.VariantMeshDefinition",
     "VariantMeshes/VariantMeshDefinitions/mk_campaign_ven_t1_general_01.VariantMeshDefinition"),
    ("animations/ROME2/human/front_end/att_faction_leader_bel_vandals_01.anim",
     "animations/ROME2/human/front_end/att_alamanni_01.anim"),
    ("ui/skins/default/flag_papacy_256.png", "ui/skins/default/sotr_flag_venice_256.png"),
)
DOGE_CLEAR = "ui/skins/default/sotr_clear_{0}x{1}.png"   # 1.0.11: at the size the layout declares for the image it stands for
# 1.0.11: MK1212's painting of Venice's ruler (ui/skins/default, 376x594 on 23
# December 2026), drawn 416x657 to fill the College's banner (416x688) across
DOGE_PORT_LAYOUT = "ui/new/sotr_doge_port"
DOGE_PORT_IMAGE = "fe_porthole_mk_politics_venice_ruler.png"
DOGE_PORT_NATIVE = (376, 594)
DOGE_PORT_SIZE = (416, 657)
DOGE_CLEARED = ("ui/skins/default/tooltip_double_frame.png", "ui/skins/default/panel_h_bar_unmerged_2.png")
DOGE_FLAG_SOURCE = "ui/flags/venice/mon_256.png"   # MK1212's Venetian flag, as its campaign menu shows it
DOGE_FLAG_FILE = "ui/skins/default/sotr_flag_venice_256.png"
DOGE_COMPONENTS = ("root", "college_of_cardinals_panel", "main", "tab_child", "parchment", "listview", "list_clip", "list_box",
                   "vslider", "frame_top", "frame_bottom", "bottom", "handle", "top", "portrait_frame", "fe_flag_background",
                   "mon", "fe_floor", "3D_window", "minspec_model_image", "regency_label", "dog_model", "title_plaque_pope",
                   "tx_pope", "button_ok", "holder", "header_frame", "dy_heading_text")
DOGE_STATES = ("NewState", "hover", "inactive", "active", "down", "down_off")


def _s16(text: str) -> bytes:
    raw = text.encode("ascii")
    return struct.pack("<H", len(raw)) + raw


def _doge_layout(data: bytes) -> bytes:
    def fail(why):
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: the Doge's portrait: MK1212's College panel has changed ({why}); refusing to copy it")
    if not data.startswith(b"Version09"):
        fail("version")
    # the ids: the four bytes before each component's name (in file order),
    # each state's name and each image's path
    at, uids = 10, []
    for name in DOGE_COMPONENTS:
        i = data.find(_s16(name), at)
        if i < 4:
            fail("component " + name)
        uids.append(data[i - 4:i])
        at = i + 1
    for name in DOGE_STATES:
        i = data.find(_s16(name))
        while i >= 4:
            uids.append(data[i - 4:i])
            i = data.find(_s16(name), i + 1)
    for marker in (b"ui/skins/", b"ui" + bytes([92]) + b"skins" + bytes([92])):
        i = data.find(marker)
        while i >= 6:
            n = struct.unpack("<H", data[i - 2:i])[0]
            path = data[i:i + n]
            if path.endswith(b".png") and all(32 <= c < 127 for c in path):
                uids.append(data[i - 6:i - 2])
            i = data.find(marker, i + 1)
    out = data
    for old, new in DOGE_SWAPS:
        if out.count(_s16(old)) != 1:
            fail(old)
        out = out.replace(_s16(old), _s16(new))
    # the College's outer frame and its bar, drawn clear: only the portrait
    # shows. 1.0.11: each clear image has the size the layout declares for the
    # image it replaces (a smaller one drew the game's image sheet around it)
    main = out.find(_s16("main"))
    clears = []
    for img in DOGE_CLEARED:
        tab = out.find(_s16("tab_child"), main)
        i = out.find(_s16(img), main, tab)
        if main < 0 or i < 0:
            fail("frame " + img)
        j = i + len(_s16(img))
        w, h = struct.unpack("<II", out[j:j + 8])
        if not (0 < w <= 4096 and 0 < h <= 4096):
            fail("frame size " + img)
        clear = DOGE_CLEAR.format(w, h)
        clears.append((clear, w, h))
        out = out[:i] + _s16(clear) + out[j:]
    seen = []
    for u in uids:
        if u not in seen and u != bytes(4) and u != bytes([255]) * 4:
            seen.append(u)
    for k, u in enumerate(seen):
        fresh = b"D" + bytes([0x47, 0x30 + k // 40, 0x30 + k % 40])
        if fresh in data or out.count(u) < 1:
            fail("ids")
        out = out.replace(u, fresh)
    return out, clears


def _clear_png(w: int, h: int) -> bytes:
    """1.0.11: a clear image of w by h."""
    import zlib
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    raw = (bytes(1) + bytes(4 * w)) * h
    return (bytes([137, 80, 78, 71, 13, 10, 26, 10]) + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def _doge_files(relative_paths, read):
    hit = next((rel for rel in relative_paths if rel.replace(chr(92), "/").casefold() == DOGE_TEMPLATE), None)
    if hit is None:
        return []
    data, clears = _doge_layout(read(hit))
    files = [(DOGE_LAYOUT, data, f"{SOTR_NAME} {SOTR_VERSION}: the Doge's portrait (a copy of MK1212's College panel)")]
    for path, w, h in clears:
        files.append((path, _clear_png(w, h), f"{SOTR_NAME} {SOTR_VERSION}: a clear image {w}x{h} (the portrait's outer frame)"))
    return files


def _doge_flag(relative_paths, read):
    """1.0.9: MK1212's Venetian flag, copied into our skin folder for the portrait."""
    hit = next((rel for rel in relative_paths if rel.replace(chr(92), "/").casefold() == DOGE_FLAG_SOURCE), None)
    if hit is None:
        return [("text/db/sotr_missing_doge_flag.txt", (DOGE_FLAG_SOURCE + chr(10)).encode(),
                 f"{SOTR_NAME} {SOTR_VERSION}: the Doge's flag not found")]
    return [(DOGE_FLAG_FILE, read(hit), f"{SOTR_NAME} {SOTR_VERSION}: the Doge's flag (MK1212's Venetian flag)")]


def _style_files(relative_paths, read):
    doge = _doge_files(relative_paths, read)   # 1.0.9
    template = next((rel for rel in relative_paths if rel.replace("\\", "/").casefold() == STYLE_TEMPLATE), None)
    if template is None:
        return doge
    data = read(template)
    files = doge
    for index, (layout, (image, width, height, rgba)) in enumerate(STYLE_LAYOUTS.items()):
        files.append((layout, _style_layout(data, index, image, width, height),
                      f"{SOTR_NAME} {SOTR_VERSION}: market table styling ({layout})"))
        files.append((f"ui/skins/default/{image}", _solid_png(rgba), f"{SOTR_NAME} {SOTR_VERSION}: market table styling ({image})"))
    # 0.8.1: the Province panel's cards: a frame, a selected frame, an empty
    # slot, and every estate picture at card and large size (MK1212's own art)
    index = len(STYLE_LAYOUTS)
    for layout, (image, (width, height), rgba, kind, border) in EST_CARD_SHAPES.items():
        files.append((layout, _style_layout(data, index, image, width, height), f"{SOTR_NAME} {SOTR_VERSION}: estate cards ({layout})"))
        files.append((f"ui/skins/default/{image}", _shape_png((width, height), rgba, kind, border),
                      f"{SOTR_NAME} {SOTR_VERSION}: estate cards ({image})"))
        index += 1
    for layout, (image, (width, height)) in EST_SKIN_LAYOUTS.items():
        files.append((layout, _style_layout(data, index, image, width, height), f"{SOTR_NAME} {SOTR_VERSION}: strip skin ({layout})"))
        index += 1
    # 0.8.12: the game's own pieces, at the sizes and colours the panels use
    for layout, (image, (width, height), stretch, rgba) in UI_LAYOUTS.items():
        path = image if "\\" in image else "ui\\skins\\default\\" + image
        files.append((layout, _style_layout(data, index, path, width, height, stretch, rgba), f"{SOTR_NAME} {SOTR_VERSION}: interface ({layout})"))
        index += 1
    for layout, (image, size, rgba, kind, border) in UI_SHAPES.items():
        files.append((layout, _style_layout(data, index, image, *size), f"{SOTR_NAME} {SOTR_VERSION}: interface ({layout})"))
        files.append((f"ui/skins/default/{image}", _shape_png(size, rgba, kind, border), f"{SOTR_NAME} {SOTR_VERSION}: interface ({image})"))
        index += 1
    for icon in EST_FX_ICONS:
        # 0.8.13: from our own skin folder (copied there at launch); the game
        # drew the effect icons' own folder as white squares
        files.append((f"ui/new/sotr_fxi_{icon[:-4]}", _style_layout(data, index, f"sotr_fx_{icon}", 24, 24),
                      f"{SOTR_NAME} {SOTR_VERSION}: effect icon {icon}"))
        index += 1
    # 0.8.13: every stretched piece at each size it is drawn
    zi = 0
    for piece, sizes in SIZES.items():
        for w, h in dict.fromkeys(sizes):
            if piece in PIECES:
                image, native, tiled, margins, rgba = PIECES[piece]
            else:
                image, native, tiled, margins, rgba = f"sotr_z_{piece}.png", (4, 4), 0, (0, 0, 0, 0), None
            files.append((f"ui/new/sotr_z_{piece}_{w}x{h}", _piece_layout(data, zi, image, native, (w, h), tiled, margins, rgba),
                          f"{SOTR_NAME} {SOTR_VERSION}: interface piece {piece} {w}x{h}"))
            zi += 1
    for piece, rgba in SHAPE_PIECES.items():
        files.append((f"ui/skins/default/sotr_z_{piece}.png", _solid_png(rgba), f"{SOTR_NAME} {SOTR_VERSION}: interface colour {piece}"))
    # the leaders' portraits (MK1212's, in the skin folder the game draws from)
    for suffix in RANK_PORTRAITS:
        files.append((f"ui/new/sotr_port_{suffix}", _piece_layout(data, zi, f"fe_porthole_mk_politics_{suffix}_ruler.png", (372, 594),
                      (186, 297), 0, (0, 0, 0, 0)), f"{SOTR_NAME} {SOTR_VERSION}: portrait {suffix}"))
        zi += 1
    # 1.0.11: the Doge's painting in the Election panel
    files.append((DOGE_PORT_LAYOUT, _piece_layout(data, zi, DOGE_PORT_IMAGE, DOGE_PORT_NATIVE, DOGE_PORT_SIZE, 0, (0, 0, 0, 0)),
                  f"{SOTR_NAME} {SOTR_VERSION}: the Doge's painting (MK1212's, of Venice's ruler)"))
    zi += 1
    # each realm's flag at the rankings' two sizes, from MK1212's own flag layouts
    by_name = {rel.replace("\\", "/").casefold(): rel for rel in relative_paths}
    for rel_cf, rel in sorted(by_name.items()):
        m = re.match(r"ui/new/faction_flags/(.+)_flag_(big|small)$", rel_cf)
        if not m:
            continue
        flag = read(rel)
        img = re.search(rb"[\x05-\x90]\x00(ui[\\/]skins[\\/]default[\\/]flag_[ -~]+?\.png)", flag)
        if not img:
            continue
        path = img.group(1).decode().replace("/", "\\")
        native = (128, 128) if m.group(2) == "big" else (24, 24)
        size = (30, 30) if m.group(2) == "big" else (18, 18)
        files.append((f"ui/new/sotr_flag{size[0]}_{m.group(1)}", _piece_layout(data, zi, path, native, size, 0, (0, 0, 0, 0)),
                      f"{SOTR_NAME} {SOTR_VERSION}: flag {m.group(1)}"))
        zi += 1
    tx = next((rel for rel in relative_paths if rel.replace("\\", "/").casefold() == TEXT_TEMPLATE), None)
    if tx is not None:
        tdata = read(tx)
        for k, (layout, spec) in enumerate(TEXT_LAYOUTS.items()):
            files.append((layout, _text_layout(tdata, k, *spec), f"{SOTR_NAME} {SOTR_VERSION}: text ({layout})"))
    # 0.8.4: the pictures are copies of MK1212's art in our own skin folder
    # (added with the tables); pointing at the art where MK1212 keeps it drew
    # white cards in the game
    for icon in sorted({i for tiers in EST_ICONS.values() for i in tiers}):
        for prefix, size, art in (("sotr_est_", EST_CARD, "sotr_est_"), ("sotr_estbig_", EST_BIG, "sotr_estbig_"),
                                  ("sotr_estmid_", EST_MID, "sotr_estbig_"), ("sotr_estsm_", EST_SMALL, "sotr_est_"),
                                  ("sotr_estc_", EST_PIC, "sotr_est_"), ("sotr_estd_", EST_DETAIL, "sotr_estbig_")):
            files.append((f"ui/new/{prefix}{icon}", _style_layout(data, index, f"{art}{icon}.png", *size),
                          f"{SOTR_NAME} {SOTR_VERSION}: estate picture {icon}"))
            index += 1
    return files


# 0.8.13: the goods a merchant brings back from a trade node, set on the realm's
# capital so the game's own Trade & Finance screen and its building
# requirements see them, as an estate's goods are. One bundle per good and
# amount; the script picks the nearest amount to what the merchants bought.
NODE_GOODS = ("res_sotr_gold", "res_att_salt", "res_att_slaves", "res_sotr_ivory", "res_sotr_incense", "res_att_spices",
              "res_sotr_cotton", "res_rom_textiles", "res_sotr_horses", "res_rom_leather", "res_att_gems",
              "res_mk_sugar", "res_mk_silver")   # 0.8.20: the Explorers' Guild's New World nodes
# 0.8.30: in tens and ones, so that any amount to 129 is landed exactly (two
# nodes of one good add up); 15 and 25 are kept so that 0.8.29's come off
NODE_STEPS = tuple(range(1, 10)) + tuple(range(10, 121, 10)) + (15, 25)


def _node_bundles(t: _Tables):
    global GOODS_LUA_DATA
    produces = {}
    for effect, kind, good in t.get("effect_bonus_value_resource_junction"):
        if kind == "production" and (good not in produces or effect.startswith("att_effect_region_resource_")):
            produces[good] = effect
    bundles, rows, have = [], [], []
    for good in NODE_GOODS:
        effect = produces.get(good)
        if not effect:
            continue
        have.append(good)
        name = (GOODS_NAMES.get(good) if "GOODS_NAMES" in globals() else None) or good
        for n in NODE_STEPS:
            key = f"sotr_bundle_node_{good}_{n}"
            title = "Goods from beyond the frontier"
            text = ("What the realm's merchants bring back from a trade node at the edge of the map, landed at the capital: "
                    "the realm has the good for its buildings and its trade while they stay there.")
            bundles.append([key, text, title, "resource_positive.png", "region"])
            rows.append([key, effect, "region_to_region_own", float(n), "start_turn_completed"])
            LOCALISATION[f"effect_bundles_localised_title_{key}"] = title
            LOCALISATION[f"effect_bundles_localised_description_{key}"] = text
    t.append("effect_bundles", bundles, (0,), "goods from trade nodes")
    t.append("effect_bundles_to_effects_junctions", rows, (0, 1, 2), "goods from trade nodes")
    lua = ("\n-- 0.8.13: goods a trade node can land at the capital, and the amounts\n"
           "SOTR_NODE_BUNDLE = {" + ",".join(f'["{g}"]=true' for g in have) + "}\n"
           "SOTR_NODE_STEPS = {" + ",".join(str(n) for n in NODE_STEPS) + "}\n")
    GOODS_LUA_DATA = GOODS_LUA_DATA + lua.encode()


# 0.8.31: each realm's own use of a good, taken out of the game's production of
# it in the provinces that make it, so that the game's own trade sells only the
# surplus (the game exports all it counts as made). Tens and ones, to 129 a province.
KEEP_STEPS = tuple(range(1, 10)) + tuple(range(10, 121, 10))


def _keep_bundles(t: _Tables):
    global GOODS_LUA_DATA
    produces = {}
    for effect, kind, good in t.get("effect_bonus_value_resource_junction"):
        if kind == "production" and (good not in produces or effect.startswith("att_effect_region_resource_")):
            produces[good] = effect
    bundles, rows = [], []
    title = "Kept for the realm's own use"
    text = ("The part of this good the realm uses itself (its people's and buildings' need, in whole units), taken out of "
            "the game's trade so that only the surplus is sold, as the Market panel shows.")
    for good in sorted(produces):
        for n in KEEP_STEPS:
            key = f"sotr_bundle_keep_{good}_{n}"
            bundles.append([key, text, title, "resource_negative.png", "region"])
            rows.append([key, produces[good], "region_to_region_own", float(-n), "start_turn_completed"])
            LOCALISATION[f"effect_bundles_localised_title_{key}"] = title
            LOCALISATION[f"effect_bundles_localised_description_{key}"] = text
    t.append("effect_bundles", bundles, (0,), "goods kept for the realm's own use")
    t.append("effect_bundles_to_effects_junctions", rows, (0, 1, 2), "goods kept for the realm's own use")
    lua = (chr(10) + "-- 0.8.31: goods whose own use can be taken out of the game's trade" + chr(10)
           + "SOTR_KEEP_BUNDLE = {" + ",".join(f'["{g}"]=true' for g in sorted(produces)) + "}" + chr(10))
    GOODS_LUA_DATA = GOODS_LUA_DATA + lua.encode()


# 1.0.0: decrees (v1.0 Governance, step 1). Each decree is a bundle on the
# realm; enacting one also puts on a cost bundle for 10 turns (control and the
# ruler's influence), revoking one a smaller one for 5. Six of each cost bundle,
# so the costs of several decrees add up. Market Charters' prosperity and
# Sumptuary Laws' needs are the script's own.
DEC_LOYALTY = ("att_effect_character_loyalty_mod_faction", "faction_to_general_own")
DEC_CONTROL = ("att_effect_politics_political_power_events", "faction_to_faction_own")
DEC_INFLUENCE = ("att_effect_character_gravitas_per_turn", "character_to_character_own_faction_leader")
DEC_TAX = ("att_effect_economy_tax_mod", "faction_to_faction_own")
DEC_ORDER = ("att_effect_public_order_events", "faction_to_province_own")
DEC_CORRUPTION = ("att_effect_economy_corruption_mod", "faction_to_faction_own")
DEC_REPLENISH = ("att_effect_force_all_campaign_replenishment_rate", "faction_to_force_own")
DEC_RECRUIT = ("att_effect_force_all_campaign_recruitment_cost_all", "faction_to_force_own")
DEC_FARMS = ("att_effect_economy_gdp_mod_agriculture_and_livestock", "faction_to_region_own")
# 1.0.2: State of the Realm's own effects (prosperity from trade, the nobles'
# goods needed), listed with the decree's other effects in the faction summary;
# the script applies them, so they are effects with no game bonus of their own
DEC_TRADE_PROSP = ("sotr_effect_decree_trade_prosperity", "faction_to_faction_own")
DEC_NOBLE_GOODS = ("sotr_effect_decree_noble_goods", "faction_to_faction_own")
DEC_SHOWN_EFFECTS = {   # effect: (icon, negative icon, description)
    DEC_TRADE_PROSP[0]: ("wealth_positive.png", "wealth_negative.png", "Prosperity from trade: %+n% in every province"),
    DEC_NOBLE_GOODS[0]: ("resource_positive.png", "resource_negative.png", "Nobles' goods needed: %+n%"),
}
DECREES = {   # bundle: (title, description, effects)
    "sotr_decree_justice": ("Decree: Royal Justice", "The crown's judges ride circuit through the provinces, and the king's peace is kept in every one.",
                            [(DEC_ORDER, 2), (DEC_CORRUPTION, -10)]),
    "sotr_decree_scutage": ("Decree: Scutage", "Shield money: the nobles pay the crown instead of serving in its host. The treasury fills, the lords grumble, and fewer men answer the summons.",
                            [(DEC_TAX, 8), (DEC_LOYALTY, -2), (DEC_REPLENISH, -2)]),
    "sotr_decree_levy": ("Decree: Feudal Levy", "Every lord owes the crown a quota of armed men at short notice. Armies are cheap to raise; the countryside resents the summons, and the crown forgoes some dues.",
                         [(DEC_RECRUIT, -20), (DEC_ORDER, -1), (DEC_TAX, -5)]),
    "sotr_decree_charters": ("Decree: Market Charters", "Towns hold markets and fairs by royal charter, and merchants trade under the crown's protection. Trade enriches the provinces; the crown takes less from them.",
                             [(DEC_TRADE_PROSP, 50), (DEC_TAX, -5)]),
    "sotr_decree_sumptuary": ("Decree: Sumptuary Laws", "Laws set what each rank may wear and eat, and keep the nobility's silks, spices and furs from the commons. The realm needs fewer luxuries; nobles and commons alike chafe.",
                              [(DEC_NOBLE_GOODS, -25), (DEC_ORDER, -1), (DEC_LOYALTY, -1)]),
    "sotr_decree_demesne": ("Decree: Royal Demesne", "The crown takes its own estates in hand, and its stewards farm them for the royal purse. The lands yield more; the lords who held them lose out.",
                            [(DEC_FARMS, 10), (DEC_LOYALTY, -1)]),
    "sotr_decree_fiefs": ("Decree: Grants of Fiefs", "The crown grants land to its nobles in return for their service. They are bound to it more closely, and the land's dues go to them.",
                          [(DEC_LOYALTY, 2), (DEC_TAX, -6)]),
    "sotr_decree_council": ("Decree: Royal Council", "The great lords sit in the ruler's council and are heard on the affairs of the realm. They are content; the ruler shares his influence with them.",
                            [(DEC_LOYALTY, 2), (DEC_INFLUENCE, -1)]),
    "sotr_decree_progress": ("Decree: Royal Progress", "The ruler travels the realm with his court, holding audience in his nobles' halls. While he lives, they remember the honour.",
                             [(DEC_LOYALTY, 2)]),
    "sotr_decree_ironhand": ("Decree: Iron Hand", "Informers, guards and swift punishment: the ruler keeps a tight grip on the realm. Control grows, the people fear him, and the guard is paid from the dues.",
                             [(DEC_CONTROL, 3), (DEC_ORDER, -1), (DEC_TAX, -4)]),
    "sotr_decree_largesse": ("Decree: Largesse", "Feasts, tournaments and gifts: the ruler is open-handed with nobles and people alike, at the treasury's expense.",
                             [(DEC_ORDER, 2), (DEC_LOYALTY, 1), (DEC_TAX, -6)]),
    "sotr_charter": ("Charter of Liberties", "Pressed by his nobles, a ruler granted this charter of their liberties, as King John did at Runnymede in 1215. The nobles are reconciled; the dynasty's grip on the realm is loosened for good.",
                     [(DEC_LOYALTY, 3), (DEC_CONTROL, -4)]),
    "sotr_charter_revoked": ("Charter revoked", "The ruler has torn up the charter his forebear granted. The nobles are outraged, the realm is in uproar, and the crown pays to keep order.",
                             [(DEC_LOYALTY, -4), (DEC_CONTROL, -6), (DEC_TAX, -20)]),
}
DECREE_COSTS = {   # kind: (title, description, effects)
    "realm": ("Power spent on a decree", "Enacting a realm decree spends power: control falls, and the ruler's influence each turn, for 10 turns.",
              [(DEC_CONTROL, -4), (DEC_INFLUENCE, -2)]),
    "ruler": ("Power spent on a decree", "Enacting a ruler's decree spends power: control falls, and the ruler's influence each turn, for 10 turns.",
              [(DEC_CONTROL, -2), (DEC_INFLUENCE, -1)]),
    "revoke": ("A decree revoked", "Revoking a decree costs the crown control for 5 turns.", [(DEC_CONTROL, -2)]),
    "gold": ("The crown's outlay", "Paying for a decree: the crown's tax income falls by a quarter for 5 turns.", [(DEC_TAX, -25)]),
    # 1.0.5: canvassing the electors (SOTR_EL_TAX, SOTR_EL_COST_TURNS)
    "elect": ("Gifts to the Electors", "Canvassing the electors for a candidate: the crown's tax income falls by a tenth for 5 turns.",
              [(DEC_TAX, -10)]),
}
DECREE_COST_SLOTS = 6


def _decrees(t: _Tables):
    t.append("effects", [[k, icon, 1, neg] for k, (icon, neg, _) in DEC_SHOWN_EFFECTS.items()], label="decrees' own effects")
    for k, (_, _, text) in DEC_SHOWN_EFFECTS.items():
        LOCALISATION[f"effects_description_{k}"] = text
    known = {r[0] for r in t.get("effects")}
    bundles, rows = [], []
    def add(key, title, text, effects, icon):
        bundles.append([key, text, title, icon, "faction"])
        for (effect, scope), value in effects:
            if effect not in known:
                raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: effect {effect} no longer exists in MK1212")
            rows.append([key, effect, scope, float(value), "start_turn_completed"])
        LOCALISATION[f"effect_bundles_localised_title_{key}"] = title
        LOCALISATION[f"effect_bundles_localised_description_{key}"] = text
    for key, (title, text, effects) in DECREES.items():
        add(key, title, text, effects, "political_power_5.png")
    for kind, (title, text, effects) in DECREE_COSTS.items():
        for i in range(1, DECREE_COST_SLOTS + 1):
            add(f"sotr_decree_cost_{kind}_{i}", title, text, effects, "political_power_1.png")
    # 1.0.4: the nobles' oaths of fealty, loyalty +1 to +5 (SOTR_CW_MAX)
    for i in range(1, OATH_LEVELS + 1):
        add(f"sotr_bundle_oaths_{i}", OATH_TITLE, OATH_TEXT, [(DEC_LOYALTY, i)], "political_power_5.png")
    t.append("effect_bundles", bundles, (0,), "decrees")
    t.append("effect_bundles_to_effects_junctions", rows, (0, 1, 2), "decrees")


# 1.0.4: the civil war threshold (v1.0 Governance, step 2)
OATH_LEVELS = 5
OATH_TITLE = "Oaths of Fealty"
OATH_TEXT = ("While fewer than a third of the realm's nobles are disloyal, their oaths of fealty hold: every noble gains the "
             "loyalty that keeps the least loyal clear of defection (3 or more). Once a third are disloyal, the oaths break, and "
             "the disloyal may rise together; they hold again once fewer than a quarter are disloyal.")
LOCALISATION["message_event_text_text_sotr_cw_title"] = "Oaths of Fealty"
LOCALISATION["message_event_text_text_sotr_cw_warning"] = "The nobles grow restless"
LOCALISATION["message_event_text_text_sotr_cw_warning_secondary"] = (
    "One more disloyal noble and their oaths of fealty will break. Until a third of your nobles are disloyal, no single "
    "noble defects; once they are, the disloyal may rise together. Offices, marriages, victories and a charter of liberties "
    "raise their loyalty. The Faction panel's Family tab shows the count, beside the Power bar.")
LOCALISATION["message_event_text_text_sotr_cw_broken"] = "The nobles' oaths are broken"
LOCALISATION["message_event_text_text_sotr_cw_broken_secondary"] = (
    "A third of your nobles are disloyal. The oaths of fealty that held each of them from defecting no longer hold: the "
    "disloyal may now rise against you, and others with them. Raise their loyalty until fewer than a quarter are disloyal, "
    "and the oaths will hold again.")
LOCALISATION["message_event_text_text_sotr_cw_restored"] = "The nobles' oaths hold again"
LOCALISATION["message_event_text_text_sotr_cw_restored_secondary"] = (
    "Fewer than a quarter of your nobles are disloyal, and their oaths of fealty hold again: no single noble will defect "
    "while fewer than a third are disloyal.")
LOCALISATION["message_event_text_text_sotr_decree_title"] = "Decrees"
LOCALISATION["message_event_text_text_sotr_decree_ruler"] = "The ruler's decrees end with him"
LOCALISATION["message_event_text_text_sotr_decree_ruler_secondary"] = (
    "A new ruler sits on the throne, and the decrees his predecessor issued in his own name have ended. "
    "Realm decrees stay in force. The new ruler can issue his own from the Faction panel's Family tab, beside the Power bar.")


# 1.0.5: elective succession. The realms that elect their ruler; the
# experience for ranks 2 to 10 of a general (the game's
# character_experience_skill_tiers).
ELECT_REALMS = ("mk_fact_venice", "mk_fact_genoa", "mk_fact_pisa", "mk_fact_milan", "mk_fact_bologna", "mk_fact_florence",
                "mk_fact_novgorod", "mk_fact_teutonicorder", "mk_fact_hospitaller", "mk_fact_mamluks", "mk_fact_ghurids")
GENERAL_RANK_XP = (10, 30, 60, 100, 150, 210, 280, 360, 450)
# realms with no portraits of their own take a neighbour's: Florence Pisa's
# (Tuscany), Novgorod Kiev's (the Rus'), the Hospitallers Jerusalem's
# (Outremer), the Mamluks the Ayyubids' (Egypt)
ELECT_ART_BORROW = {"mk_fact_florence": "mk_fact_pisa", "mk_fact_novgorod": "mk_fact_kiev",
                    "mk_fact_hospitaller": "mk_fact_jerusalem", "mk_fact_mamluks": "mk_fact_ayyubids"}
ELECT_KINDS = {   # kind: (title, council, the realm's name in the messages)
    "venice": ("Doge", "The Great Council", "Venice"),
    "republic": ("Consul", "The Council", "the republic"),
    "novgorod": ("Posadnik", "The Veche", "Novgorod"),
    "order": ("Grand Master", "The Chapter", "the order"),
    "sultanate": ("Sultan", "The emirs", "the realm"),
}
for _k, (_title, _council, _realm) in ELECT_KINDS.items():
    LOCALISATION[f"message_event_text_text_sotr_el_{_k}_title"] = f"Election of the {_title}"
    LOCALISATION[f"message_event_text_text_sotr_el_{_k}_vacant"] = f"The {_title} is dead"
    LOCALISATION[f"message_event_text_text_sotr_el_{_k}_vacant_secondary"] = (
        f"{_council} will elect his successor at the start of your next turn, from the realm's most eminent nobles; "
        f"until then the heir governs. The Election panel shows the candidates, and canvassing the electors can win "
        f"a man support; it is also beside the Power bar, in the Faction panel's Family tab.")
    LOCALISATION[f"message_event_text_text_sotr_el_{_k}_elected_secondary"] = (
        f"{_council} has elected him {_title} of {_realm}, for life. He keeps his name and age; his traits and rank "
        f"are carried over where the game allows.")
    LOCALISATION[f"message_event_text_text_sotr_el_{_k}_failed"] = "The election could not be carried out"
    LOCALISATION[f"message_event_text_text_sotr_el_{_k}_failed_secondary"] = (
        f"The game would not seat the man {_council.lower()} elected, and the acting ruler keeps the seat. "
        f"State of the Realm's log (sotr_goods_log.txt) has the details.")


# 1.0.9: the houses of Venice (SOTR_HOUSES in the script): the terms of the
# Doge's house while he reigns, a bundle for each house. The out of favour (a
# trait), the seas' stance and the florins are the script's own; the bundles
# list them with the game's effects.
HOUSE_WEALTH = ("att_effect_economy_gdp_mod_all", "faction_to_region_own")
HOUSE_SEA_TRADE = ("att_effect_economy_gdp_mod_commerce_sea", "faction_to_region_own")
HOUSE_UPKEEP = ("att_effect_force_army_campaign_upkeep_land", "faction_to_force_own")
HOUSE_RIVALS = ("sotr_effect_house_rivals", "faction_to_faction_own")
HOUSE_SEAS = ("sotr_effect_house_seas", "faction_to_faction_own")
HOUSE_GIFT = ("sotr_effect_house_gift", "faction_to_faction_own")
HOUSE_GRAFT_UP = ("sotr_effect_house_graft_up", "faction_to_faction_own")       # 1.0.12, shown only
HOUSE_GRAFT_DOWN = ("sotr_effect_house_graft_down", "faction_to_faction_own")   # 1.0.12, shown only
HOUSE_GRAFT_MAX = 30
HOUSE_SHOWN_EFFECTS = {   # effect: (icon, negative icon, description)
    HOUSE_RIVALS[0]: ("dignitary_negative.png", "dignitary_negative.png", "Nobles of the other houses: loyalty %+n (out of favour)"),
    HOUSE_SEAS[0]: ("dignitary_negative.png", "dignitary_negative.png",
                    "The realms on the Adriatic, Ionian and Aegean grow unfriendly towards us"),
    HOUSE_GIFT[0]: ("wealth_positive.png", "wealth_negative.png",
                    "On his election: 2,000 florins for each region the realm holds (at least 10,000) to the treasury"),
    HOUSE_GRAFT_UP[0]: ("wealth_negative.png", "wealth_negative.png",
                        "On his election: corruption +4% from bought offices, which outlasts his reign"),
    HOUSE_GRAFT_DOWN[0]: ("wealth_positive.png", "wealth_positive.png", "On his election: corruption from bought offices -1%"),
}
HOUSE_BUNDLES = {   # bundle: (title, description, effects)
    "sotr_house_vecchie": ("Doge of the Case Vecchie",
                           "The Doge is of the Case Vecchie, the old houses of the Great Council (the Longhi). The oldest families "
                           "put the state's affairs in order and the realm prospers; the newer houses resent their hold on the Council.",
                           [(HOUSE_WEALTH, 10), (HOUSE_RIVALS, -1), (HOUSE_GRAFT_DOWN, 1)]),
    "sotr_house_nuove": ("Doge of the Case Nuove",
                         "The Doge is of the Case Nuove, the new houses of the Great Council (the Curti). Their galleys and "
                         "counting houses are the city's fortune, and they keep the army lean; the realms that share Venice's "
                         "seas grow wary of her.",
                         [(HOUSE_SEA_TRADE, 10), (HOUSE_UPKEEP, -10), (HOUSE_SEAS, 1), (HOUSE_GRAFT_DOWN, 1)]),
    "sotr_house_soldo": ("Doge of the Case fatte per soldo",
                         "The Doge is of the houses that bought their seats in the Great Council. They paid the state handsomely "
                         "for his election, and the offices they bought for their friends stay sold long after him.",
                         [(HOUSE_GIFT, 1), (HOUSE_GRAFT_UP, 1)]),
}
# 1.0.12: Bought Offices, the corruption the Case fatte per soldo's elections
# leave behind, one realm bundle for each level (the script keeps the level)
for _n in range(1, HOUSE_GRAFT_MAX + 1):
    HOUSE_BUNDLES[f"sotr_house_graft_{_n}"] = (
        "Bought Offices",
        f"Offices of the state bought and sold since Doges of the Case fatte per soldo were elected: corruption +{_n}%. Each "
        "election of one of theirs adds 4%; each election of a Doge of the other two houses takes 1% away.",
        [(DEC_CORRUPTION, _n)])


# The Out of Favour trait (SOTR_HOUSE_TRAIT in the script), made as the base
# game makes Spurned (att_trait_general_status_all_spurned: loyalty from
# att_effect_character_loyalty_mod_characters on the general himself). The
# game's scripts can add a trait but not take one away, so its ten levels
# alternate: odd levels Out of Favour (loyalty -1), even levels Back in Favour
# (nothing); each step is one point, one level.
HOUSE_TRAIT = "sotr_trait_house_out_of_favour"
HOUSE_TRAIT_LEVELS = 10
HOUSE_TRAIT_LOYALTY = ("att_effect_character_loyalty_mod_characters", "general_to_character_own")
HOUSE_TRAIT_TEXT = {
    True: ("Out of Favour", "His house is out of favour: a Doge of the Case Vecchie reigns, and the old houses keep the Great "
                            "Council's offices for their own."),
    False: ("Back in Favour", "His house was out of favour while a Doge of the Case Vecchie reigned; that reign is over."),
}
# the base game's tables' headers (GUID, version) and their layouts, as its own
# files have them (data.pack, 22 December 2026)
NEW_TABLE_HEADS["character_traits"] = ("74ef55de-3346-41f6-adda-27b394d74df2", 1, "SIBISBBB")
NEW_TABLE_HEADS["character_trait_levels"] = ("4aedfa8d-d13d-4d3e-a24a-095218db078b", 0, "SISI")
NEW_TABLE_HEADS["trait_level_effects"] = ("6e83a797-aaa5-4824-ad32-e67cabeed8f2", 0, "SSSF")
NEW_TABLE_HEADS["trait_to_included_agents"] = ("2fceac46-93fd-4783-aa38-778663d11479", 0, "SS")
NEW_TABLE_HEADS["trait_info"] = ("bb9d83ac-d983-4991-bb7c-68475428faa3", 0, "SS")


def _house_trait(t: _Tables):
    global GOODS_LUA_DATA
    known = {r[0] for r in t.get("effects")}
    if HOUSE_TRAIT_LOYALTY[0] not in known:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: effect {HOUSE_TRAIT_LOYALTY[0]} no longer exists in MK1212")
    levels = [[f"{HOUSE_TRAIT}_{i}", i, HOUSE_TRAIT, i] for i in range(1, HOUSE_TRAIT_LEVELS + 1)]
    effects = [[f"{HOUSE_TRAIT}_{i}", HOUSE_TRAIT_LOYALTY[0], HOUSE_TRAIT_LOYALTY[1], -1.0]
               for i in range(1, HOUSE_TRAIT_LEVELS + 1) if i % 2 == 1]
    tables = {
        "character_traits": [[HOUSE_TRAIT, 1, False, 1, "status_bad", True, False, False]],
        "character_trait_levels": levels,
        "trait_level_effects": effects,
        "trait_to_included_agents": [[HOUSE_TRAIT, "general"]],
        "trait_info": [[HOUSE_TRAIT, "agent"]],
    }
    for table, rows in tables.items():
        NEW_TABLES[f"db/{table}_tables/sotr_state_of_the_realm"] = (_new_table(table, rows), "the Out of Favour trait (the houses of Venice)")
    for i in range(1, HOUSE_TRAIT_LEVELS + 1):
        name, text = HOUSE_TRAIT_TEXT[i % 2 == 1]
        LOCALISATION[f"character_trait_levels_onscreen_name_{HOUSE_TRAIT}_{i}"] = name
        LOCALISATION[f"character_trait_levels_colour_text_{HOUSE_TRAIT}_{i}"] = text
    GOODS_LUA_DATA = GOODS_LUA_DATA + (chr(10) + "-- 1.0.9: the Out of Favour trait is in the database" + chr(10)
                                       + "SOTR_HOUSE_TRAIT_OK = true" + chr(10)).encode()


def _houses(t: _Tables):
    t.append("effects", [[k, icon, 1, neg] for k, (icon, neg, _) in HOUSE_SHOWN_EFFECTS.items()], label="the houses' own effects")
    for k, (_, _, text) in HOUSE_SHOWN_EFFECTS.items():
        LOCALISATION[f"effects_description_{k}"] = text
    known = {r[0] for r in t.get("effects")}
    bundles, rows = [], []
    for key, (title, text, effects) in HOUSE_BUNDLES.items():
        bundles.append([key, text, title, "wealth_negative.png" if key.startswith("sotr_house_graft_") else "political_power_5.png", "faction"])
        for (effect, scope), value in effects:
            if effect not in known:
                raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: effect {effect} no longer exists in MK1212")
            rows.append([key, effect, scope, float(value), "start_turn_completed"])
        LOCALISATION[f"effect_bundles_localised_title_{key}"] = title
        LOCALISATION[f"effect_bundles_localised_description_{key}"] = text
    t.append("effect_bundles", bundles, (0,), "the houses of Venice and their bought offices")
    t.append("effect_bundles_to_effects_junctions", rows, (0, 1, 2), "the houses of Venice")
    _house_trait(t)


# ---------------------------------------------------------------------------
# 1.0.13: free companies. Each: key, name, first and last year, lands (Attila's
# provinces, as the regions' keys begin: att_reg_<land>_), the lands' names as
# MK1212 has them, a line of history, and its units: (MK1212's mercenary group,
# unit, how many); each unit is taken at its time's tier (t1 before 1300, t2
# before 1400, t3 after), else the nearest tier MK1212 has.
# ---------------------------------------------------------------------------
CO_COMPANIES = [
    ("brabancons", "The Brabançons", 1212, 1300, ("belgica", "lugdunensis", "britannia"), "Lotharingia, Francia, Anglia and Mercia",
     "Footmen of Brabant and Flanders, who sold their pikes and crossbows to the kings of England and France and to the Emperor.",
     [("bra", "brabanzonen_goedendag", 3), ("bra", "brabanzonen_voulgier", 2), ("bra", "flemish_pikemen", 2),
      ("bra", "brabanzonen_crossbowmen", 3), ("bra", "brabanzonen_cavalry", 2)]),
    ("routiers", "The Routiers of Gascony", 1212, 1380, ("aquitania", "narbonensis", "tarraconensis"),
     "Aquitania, Provincia, Castella et Aragonia",
     "Gascon and Navarrese freebooters, who fought for whoever paid from the Albigensian wars to the Hundred Years' War.",
     [("fre", "routiers_spearmen", 3), ("fre", "routiers_guisarmiers", 2), ("fre", "gascon_bideaux", 3), ("fre", "routiers_mounted", 2)]),
    ("cumans", "The Cuman Horde", 1212, 1300, ("pannonia", "hercynia", "dacia", "thracia", "dardania", "sarmatia_europaea"),
     "Pannonia, Bohemia et Hungaria, Carpathia, Thracia, Balcania, Sarmatia",
     "Steppe horsemen, who rode for the kings of Hungary, the tsars of Bulgaria and the emperors at Constantinople.",
     [("cuman", "horse_archers", 6), ("cuman", "light_lancers", 4)]),
    ("genoese", "The Genoese Crossbowmen", 1212, 1450,
     ("liguria", "italia", "narbonensis", "lugdunensis", "mediterraneus_occidentalis", "syria", "sarmatia_europaea"),
     "Lombardia, Italia, Provincia, Francia, Insulae Occidentalis, Syria, Sarmatia",
     "The crossbowmen of Genoa and the Ligurian coast, hired by kings from Paris to the Black Sea.",
     [("gen", "genoese_crossbowmen", 6), ("ita", "spearmen", 4)]),
    ("turkomans", "The Turkoman Bands", 1212, 1500, ("asia", "bithynia", "cappadocia", "cilicia", "osroene", "syria", "armenia"),
     "Asia, Bithynia, Cappadocia, Cilicia, Assyria, Syria, Armenia",
     "Tribesmen of the Anatolian marches, who served sultans, emperors and atabegs alike.",
     [("tur", "turkoman_horse_archer", 5), ("tur", "turkoman_lancers", 3), ("tur", "turkoman_archers", 2), ("tur", "spearmen", 2)]),
    ("zenata", "The Zenata Riders", 1212, 1492, ("mauretania", "africa", "baetica", "carthaginensis", "lusitania"),
     "Maghreb, Ifriqiya, Andalusia, Castella Nova, Lusitania",
     "Berber light horse of the Zenata, who crossed the strait to fight for Granada, and even for Castile.",
     [("mag", "berber_jinetes", 6), ("mag", "maghrebi_spearmen", 3), ("mag", "maghrebi_tribesmen", 3)]),
    ("gallowglass", "The Gallowglass", 1259, 1500, ("caledonia_et_hibernia",), "Caledonia et Hibernia",
     "Norse-Gaelic axemen of the Isles, who crossed to Ireland to fight for its kings from 1259.",
     [("gael", "galloglaich", 6), ("ire", "kern", 4), ("sco", "highlanders", 2)]),
    ("almogavars", "The Almogavars", 1282, 1302, ("tarraconensis", "magna_graecia", "italia", "mediterraneus_occidentalis"),
     "Castella et Aragonia, Calabria et Sicilia, Italia, Insulae Occidentalis",
     "Light footmen of the Aragonese frontier, who won Sicily for Peter III after the Vespers of 1282.",
     [("ara", "almogavar", 8), ("ara", "catalan_crossbowmen", 3), ("his", "farfanes", 1)]),
    ("catalans", "The Catalan Company", 1303, 1388, ("thracia", "macedonia", "asia", "bithynia"), "Thracia, Achaia, Asia, Bithynia",
     "Roger de Flor's almogavars, hired by Byzantium against the Turks in 1303; unpaid, they ravaged Thrace and took Athens.",
     [("ara", "catalan_company", 4), ("ara", "almogavar", 5), ("ara", "catalan_crossbowmen", 3), ("tur", "turkoman_horse_archer", 2)]),
    ("great", "The Great Company", 1342, 1365, ("italia", "liguria", "venetia"), "Italia, Lombardia, Romagna",
     "Werner of Urslingen's German horse, the first great company of Italy, who lived on the ransoms of its cities.",
     [("ger", "knights", 4), ("ger", "cavalry", 2), ("ger", "crossbowmen", 3), ("ger", "halberdiers", 3), ("ita", "spearmen", 2)]),
    ("white", "The White Company", 1361, 1394, ("italia", "liguria", "venetia", "narbonensis"), "Italia, Lombardia, Romagna, Provincia",
     "English veterans of the French wars under John Hawkwood, the most famous condottiere of his age.",
     [("eng", "billmen", 4), ("eng", "longbowmen", 5), ("eur", "knights", 3)]),
    ("stgeorge", "The Company of St George", 1377, 1410, ("italia", "liguria", "venetia"), "Italia, Lombardia, Romagna",
     "Alberico da Barbiano's company of Italians, who showed from 1379 that Italy need not hire foreigners.",
     [("ita", "condottieri", 4), ("ita", "berrovieri", 2), ("ita", "ronconieri", 3), ("ita", "spearmen", 2), ("gen", "genoese_crossbowmen", 2)]),
    ("swiss", "The Swiss Companies", 1400, 1500, ("maxima_sequanorum", "liguria", "raetia_et_noricum"), "Alamannia, Lombardia, Bavaria",
     "Pikemen and halberdiers of the Confederacy, the most feared foot in Europe after Grandson and Morat.",
     [("swi", "swiss_halberdiers", 6), ("swi", "swiss_pikemen", 4)]),
    ("hussites", "The Hussite Brotherhoods", 1420, 1471, ("hercynia", "gothiscandza", "transcarpathia", "pannonia"),
     "Bohemia et Hungaria, Pomerania, Ruthenia, Pannonia",
     "Veterans of the Hussite wars and their war wagons, who sold their service to Poland and Hungary.",
     [("boh", "warwagon", 3), ("boh", "flailmen", 3), ("boh", "pavise_spearmen", 3), ("boh", "crossbowmen", 3)]),
    ("stradioti", "The Stradioti", 1470, 1500, ("venetia", "macedonia", "dalmatia", "magna_graecia"),
     "Romagna, Achaia, Dalmatia, Calabria et Sicilia",
     "Albanian and Greek light horse of the Balkans, hired by Venice and then by every army in Italy.",
     [("alb", "stradioti", 8), ("serb", "krajisnici", 2)]),
]
CO_SHORT = {   # the window's name column holds about 17 capitals
    "brabancons": "The Brabançons", "routiers": "Gascon Routiers", "cumans": "The Cuman Horde", "genoese": "The Genoese",
    "turkomans": "Turkoman Bands", "zenata": "The Zenata Riders", "gallowglass": "The Gallowglass", "almogavars": "The Almogavars",
    "catalans": "Catalan Company", "great": "Great Company", "white": "White Company", "stgeorge": "San Giorgio",
    "swiss": "Swiss Companies", "hussites": "The Hussites", "stradioti": "The Stradioti",
}
CO_MIN_UNITS = 6
CO_NO_DESERTION = ("mk_effect_pretender_no_desertion", "army_to_army_own")   # MK1212's own, in its scripts pack
CO_NO_DESERTION_SEEN = None   # True or False once that pack has been read (1-1212scripts comes first)
CO_SHOWN = ("sotr_effect_co_contract", "army_to_army_own")
CO_ICON = "military_spending_positive.png"
CO_MESSAGES = {   # kind: (primary, secondary)
    "unpaid": ("A company has not been paid",
               "Your treasury is empty, and a free company in your pay has not been paid. It leaves at the end of this turn, and "
               "your enemies may buy it, unless you promise it a city to sack within two turns, the loot all its own: select its "
               "army, and the Free Companies button beside the Mercenaries button."),
    "left": ("A company has left your service",
             "Unpaid, a free company has left your pay. Your enemies may buy it where it stands until your next turn; unsold, it "
             "disbands, and will be on offer again."),
    "offered": ("A company offers its swords",
                "A free company has left an enemy's pay for want of money. It is yours for the fee its employer paid, where it "
                "stands, this turn only: select any of your armies, and the Free Companies button beside the Mercenaries button."),
    "ended": ("A contract has ended",
              "A free company's contract has run out and it has left your service. It will be on offer again in a few turns."),
    "lost": ("A company is lost",
             "A free company in your pay has been destroyed or disbanded. It will form again in some years."),
    "sacked": ("The company has had its sack",
               "Your free company has sacked a settlement as you promised and kept all the loot. It stays in your pay."),
}
LOCALISATION["message_event_text_text_sotr_co_title"] = "Free Companies"
for _k, (_p, _s) in CO_MESSAGES.items():
    LOCALISATION[f"message_event_text_text_sotr_co_{_k}"] = _p
    LOCALISATION[f"message_event_text_text_sotr_co_{_k}_secondary"] = _s


def _loc_entries(data: bytes) -> dict:
    """A .loc file's keys and texts (empty if it cannot be read)."""
    out = {}
    try:
        n = struct.unpack("<I", data[10:14])[0]
        i = 14
        for _ in range(n):
            kl = struct.unpack("<H", data[i:i + 2])[0]
            i += 2
            k = data[i:i + 2 * kl].decode("utf-16-le")
            i += 2 * kl
            tl = struct.unpack("<H", data[i:i + 2])[0]
            i += 2
            out[k] = data[i:i + 2 * tl].decode("utf-16-le")
            i += 2 * tl + 1
    except (struct.error, UnicodeDecodeError):
        pass
    return out


def _co_q(text) -> str:
    return '"' + str(text).replace(chr(92), chr(92) * 2).replace('"', chr(92) + '"').replace(chr(10), " ") + '"'


def _mercenary_upkeep(data: bytes) -> dict:
    """MK1212's mercenary units' upkeep, from main_units: in each row the unit's
    land unit (its own key again) is followed by the upkeep and the weight."""
    up = {}
    for m in re.finditer(rb"([" + bytes([5]) + rb"-" + bytes([127]) + rb"])" + bytes([0]) + rb"(mk_merc_[a-z0-9_]+)", data):
        n = m.group(1)[0]
        key = m.group(2)[:n]
        if len(key) != n:
            continue
        j = m.start(2) + n
        if j + 7 > len(data):
            continue
        value = struct.unpack("<I", data[j:j + 4])[0]
        wl = struct.unpack("<H", data[j + 5:j + 7])[0]
        weight = data[j + 7:j + 7 + wl]
        if data[j + 4] in (0, 1) and 3 <= wl <= 12 and re.fullmatch(rb"[a-z_]+", weight) and 50 <= value <= 3000:
            up[key.decode()] = value
    return up


def _companies(t: _Tables):
    """1.0.13: the free companies: their units' upkeep and names, the realms' and
    regions' names (for the window), and each company's force bundle."""
    global GOODS_LUA_DATA
    paths = {p.replace(chr(92), "/").casefold(): p for p in t.paths}
    mu = next((p for k, p in sorted(paths.items()) if k.startswith("db/main_units_tables/")), None)
    upkeep = _mercenary_upkeep(t.read(mu)) if mu else {}
    if len(upkeep) < 50:
        t.note("effect_bundles", f"[companies] MK1212's mercenary units not read ({len(upkeep)}): no free companies")
        return
    def loc(name):
        p = paths.get(name)
        return _loc_entries(t.read(p)) if p else {}
    units_loc, fac_loc, reg_loc = loc("text/db/land_units.loc"), loc("text/db/factions.loc"), loc("text/db/regions.loc")
    regions = {k[len("regions_onscreen_"):] for k in reg_loc if k.startswith("regions_onscreen_att_reg_")}
    kept, dropped = [], []
    for key, name, y0, y1, lands, lands_text, about, units in CO_COMPANIES:
        ok_units = [u for u in units if any(f"mk_merc_{u[0]}_t{k}_{u[1]}" in upkeep for k in (1, 2, 3))]
        ok_lands = tuple(land for land in lands if not regions or any(r.startswith(f"att_reg_{land}_") for r in regions))
        for u in units:
            if u not in ok_units:
                dropped.append(f"{key}: no unit {u[0]} {u[1]}")
        for land in lands:
            if land not in ok_lands:
                dropped.append(f"{key}: no land {land}")
        if sum(u[2] for u in ok_units) < CO_MIN_UNITS or not ok_lands:
            dropped.append(f"{key}: dropped")
            continue
        kept.append((key, name, y0, y1, ok_lands, lands_text, about, ok_units))
    effects = [[CO_SHOWN[0], CO_ICON, 1, CO_ICON]]
    t.append("effects", effects, label="the free companies' own effect")
    LOCALISATION[f"effects_description_{CO_SHOWN[0]}"] = (
        "A free company under contract: it does not desert an empty treasury, but leaves an employer who cannot pay")
    bundles, rows = [], []
    for key, name, y0, y1, lands, lands_text, about, units in kept:
        bk = f"sotr_co_{key}"
        bundles.append([bk, about, name, CO_ICON, "force"])
        rows.append([bk, CO_SHOWN[0], CO_SHOWN[1], 1.0, "start_turn_completed"])
        if CO_NO_DESERTION_SEEN is not False:
            rows.append([bk, CO_NO_DESERTION[0], CO_NO_DESERTION[1], 1.0, "start_turn_completed"])
        LOCALISATION[f"effect_bundles_localised_title_{bk}"] = name
        LOCALISATION[f"effect_bundles_localised_description_{bk}"] = (
            about + " A free company under contract: it does not desert an empty treasury, but leaves an employer who cannot pay.")
    t.append("effect_bundles", bundles, (0,), "the free companies")
    t.append("effect_bundles_to_effects_junctions", rows, (0, 1, 2), "the free companies")
    defs = []
    for key, name, y0, y1, lands, lands_text, about, units in kept:
        us = ",".join("{" + _co_q(g) + "," + _co_q(u) + "," + str(n) + "}" for g, u, n in units)
        defs.append("{key=" + _co_q(key) + ",name=" + _co_q(name) + ",short=" + _co_q(CO_SHORT.get(key, name)) + ",from=" + str(y0) + ",to=" + str(y1)
                    + ",lands={" + ",".join(_co_q(x) for x in lands) + "},lands_text=" + _co_q(lands_text)
                    + ",about=" + _co_q(about) + ",units={" + us + "}}")
    names = {}
    for k in upkeep:   # "Mercenary Genoese Crossbowmen (High)": "Genoese Crossbowmen"
        v = units_loc.get(f"land_units_onscreen_name_{k}")
        if v:
            names[k] = re.sub(" +[(][A-Za-z ]+[)]$", "", re.sub("^Mercenary +", "", v.strip())) or v
    fnames = {k[len("factions_screen_name_"):]: v for k, v in fac_loc.items() if k.startswith("factions_screen_name_mk_fact_")}
    rnames = {k[len("regions_onscreen_"):]: v for k, v in reg_loc.items() if k.startswith("regions_onscreen_att_reg_")}
    lua = (chr(10) + "-- 1.0.13: free companies (" + str(len(kept)) + " of " + str(len(CO_COMPANIES)) + ")" + chr(10)
           + "SOTR_CO_DEFS = {" + ",".join(defs) + "}" + chr(10)
           + _lua_table("SOTR_CO_UPKEEP", upkeep)
           + _lua_strings("SOTR_CO_UNIT_NAMES", {k: v for k, v in names.items() if v})
           + _lua_strings("SOTR_CO_FNAMES", fnames)
           + _lua_strings("SOTR_CO_RNAMES", rnames)
           + "SOTR_CO_DATA = true" + chr(10))
    GOODS_LUA_DATA = GOODS_LUA_DATA + lua.encode()
    t.note("effect_bundles", f"[companies] {len(kept)} free companies, {len(upkeep)} mercenary units' upkeep read"
                             + (f"; {'; '.join(dropped)}" if dropped else "")
                             + ("" if CO_NO_DESERTION_SEEN is not False else "; MK1212's no-desertion effect is gone: not borrowed"))


def _elect_data(t: _Tables):
    """1.0.5: for seating an elected ruler, each elective realm's generals'
    portrait sets and the traits a character can carry, from MK1212's tables."""
    global GOODS_LUA_DATA

    def strings_of(prefix):
        path = next((p for p in t.paths if p.replace("\\", "/").casefold().startswith(prefix)), None)
        if path is None:
            return []
        data = t.read(path)
        return [m.group(2)[:m.group(1)[0]].decode("utf-8", "replace")
                for m in re.finditer(rb"([\x03-\x80])\x00([ -~]{3,128})", data)]

    arts = {}
    sets = strings_of("db/campaign_character_art_sets_tables/")
    for i in range(1, len(sets) - 2):
        art, culture, fac = sets[i], sets[i + 1], sets[i + 2]
        if sets[i - 1] == "general" and (fac in ELECT_REALMS or fac in ELECT_ART_BORROW.values()) and "general" in art                 and "wife" not in art and "_cult_" in culture:
            if art not in arts.setdefault(fac, []):
                arts[fac].append(art)
    traits = []
    levels = strings_of("db/character_trait_levels_tables/")
    for a, b in zip(levels, levels[1:]):
        if re.fullmatch(re.escape(b) + r"_\d+", a) and b not in traits:
            traits.append(b)
    for f, other in ELECT_ART_BORROW.items():
        if f not in arts and other in arts:
            arts[f] = list(arts[other])
    arts = {f: v for f, v in arts.items() if f in ELECT_REALMS}
    missing = [f for f in ELECT_REALMS if f not in arts]
    lua = (chr(10) + "-- 1.0.5: elective succession: portraits, traits and ranks" + chr(10)
           + "SOTR_EL_ART = {" + ",".join(f'["{f}"]={{' + ",".join(f'"{a}"' for a in sorted(v)) + "}" for f, v in sorted(arts.items())) + "}" + chr(10)
           + "SOTR_EL_TRAITS = {" + ",".join(f'"{k}"' for k in sorted(traits)) + "}" + chr(10)
           + "SOTR_EL_XP = {" + ",".join(str(x) for x in GENERAL_RANK_XP) + "}" + chr(10)
           + "-- portraits for " + str(len(arts)) + " realms" + (("; none for " + ", ".join(missing)) if missing else "") + chr(10))
    GOODS_LUA_DATA = GOODS_LUA_DATA + lua.encode()


def _rank_data(t: _Tables):
    """0.8.13: which leader's portrait goes with which realm, from MK1212's table
    of the party that leads each realm (only where MK1212 has the portrait)."""
    global GOODS_LUA_DATA
    path = next((p for p in t.paths if p.replace("\\", "/").casefold().startswith(
        "db/faction_political_parties_junctions_tables/")), None)
    portraits = {}
    if path is not None:
        data = t.read(path)
        strings = [m.group(2)[:m.group(1)[0]].decode("utf-8", "replace")
                   for m in re.finditer(rb"([\x03-\x80])\x00([ -~]{3,128})", data)]
        have = {p.replace("\\", "/").casefold() for p in t.paths}
        for a, b in zip(strings, strings[1:]):
            m = re.fullmatch(r"mk_politics_(\w+)_ruler", b)
            if a.startswith("mk_fact_") and m and m.group(1) in RANK_PORTRAITS and \
               f"ui/skins/default/fe_porthole_mk_politics_{m.group(1)}_ruler.png" in have:
                portraits.setdefault(a, m.group(1))
    lua = "\n-- 0.8.13: each realm's leader portrait\nSOTR_RANK_PORTRAIT = {" + ",".join(
        f'["{k}"]="{v}"' for k, v in sorted(portraits.items())) + "}\n"
    GOODS_LUA_DATA = GOODS_LUA_DATA + lua.encode()


def _icon_copies(relative_paths, read, extra_file=None, stock_read=None):
    """0.8.13: the goods' and effects' icons, copied into our own skin folder.

    The game draws an image from a layout only out of a skin folder: pointing at
    the pips or effect_bundles folders drew white squares (0.8.12), as pointing
    at MK1212's building art did (0.8.3). The icons come from MK1212's pack, from
    State of the Realm's own files, or from the game's own packs."""
    by_name = {rel.replace("\\", "/").casefold(): rel for rel in relative_paths}
    extra_by_path = {path.casefold(): name for path, name in EXTRA_FILES.items()}

    def find(rel):
        rel = rel.replace("\\", "/")
        hit = by_name.get(rel.casefold())
        if hit is not None:
            return read(hit)
        name = extra_by_path.get(rel.casefold())
        if name is not None and extra_file is not None:
            try:
                return extra_file(name)
            except OSError:
                pass
        if stock_read is not None:
            return stock_read(rel)
        return None

    wanted = []
    for good, path in GOODS_ICON_PATHS.items():
        source = path.replace("\\", "/")
        wanted.append((f"sotr_res_{good}.png", [source, "ui/campaign ui/effect_bundles/resource_positive.png"]))
    for icon in EST_FX_ICONS:
        wanted.append((f"sotr_fx_{icon}", [f"ui/campaign ui/effect_bundles/{icon}",
                                           "ui/campaign ui/effect_bundles/" + ("wealth_negative.png" if "negative" in icon else "wealth_positive.png")]))
    out, missing = [], []
    for dest, sources in wanted:
        data = None
        for src in sources:
            data = find(src)
            if data:
                break
        if not data:
            missing.append(dest)
            continue
        out.append((f"ui/skins/default/{dest}", data, f"{SOTR_NAME} {SOTR_VERSION}: icon {dest}"))
    if missing:
        out.append(("text/db/sotr_missing_icons.txt", ("\n".join(missing) + "\n").encode(),
                    f"{SOTR_NAME} {SOTR_VERSION}: icons not found ({len(missing)})"))
    return out


def _estate_art(relative_paths, read):
    """0.8.4: MK1212's building pictures for the Province panel, copied into our skin folder."""
    by_name = {rel.replace("\\", "/").casefold(): rel for rel in relative_paths}
    out, missing = [], []
    for icon in sorted({i for tiers in EST_ICONS.values() for i in tiers}):
        for prefix, suffix in (("sotr_est_", ""), ("sotr_estbig_", "_large")):
            rel = by_name.get(f"ui/buildings/icons/{icon}{suffix}.png".casefold())
            if rel is None:
                missing.append(icon + suffix)
                continue
            out.append((f"ui/skins/default/{prefix}{icon}.png", read(rel), f"{SOTR_NAME} {SOTR_VERSION}: estate picture {icon}"))
    if missing:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: MK1212 no longer has the building picture {missing[0]}")
    return out


# ===========================================================================
# v0.8.15: trade and prosperity (agreed 18 December 2026)
# ===========================================================================
# The script moves no money: every gain or loss is a game effect. Prosperity
# replaces town wealth; customs replace the trade tax; the crown's customs
# ride on the game's own trade income (its trade-income effect set on the
# realm), the merchants' share becomes prosperity; estates add wealth as a
# share of the region's wealth.
PROSPERITY_LEVELS = (  # key, name, from, demand multiplier, wealth %, growth
    ("destitute", "Destitute", 0, 0.5, -10, -2),
    ("poor", "Poor", 50, 1.0, 0, 0),
    ("modest", "Modest", 200, 1.25, 5, 0),
    ("prosperous", "Prosperous", 600, 1.5, 10, 1),
    ("rich", "Rich", 1200, 1.75, 20, 2),
    ("opulent", "Opulent", 2400, 2.0, 30, 3),
)
PROSPERITY_POOR = 100
# Starting levels. A city not on MK1212's map is matched to the region that
# holds it where there is one (Palermo: Sicily's region, Syracuse; Bruges and
# Ghent: Flanders, Tournai; Cologne: the region MK1212 names Antwerp, whose
# key is Cologne's own); Florence is Pisa's region; Samarkand is not on the map.
PROSPERITY_START = {
    1500: ("att_reg_asorstan_ctesiphon", "att_reg_aegyptus_oxyrhynchus", "att_reg_aegyptus_alexandria",
           "att_reg_palaestinea_nova_trajana_bostra"),
    800: ("att_reg_venetia_aquileia", "att_reg_liguria_genua", "att_reg_italia_roma", "att_reg_magna_graecia_syracusae",
          "att_reg_baetica_hispalis"),
    300: ("att_reg_lugdunensis_turonum", "att_reg_britannia_superior_londinium", "att_reg_belgica_colonia_agrippina",
          "att_reg_belgica_durocorterum", "att_reg_liguria_mediolanum", "att_reg_italia_fiorentia",
          "att_reg_thracia_constantinopolis", "att_reg_mauretania_tamousiga", "att_reg_baetica_corduba",
          "att_reg_africa_carthago", "att_reg_transcaspia_kath"),
}
# 1.0.2: the share of prosperity the land tax takes a turn, by the setting,
# Minimal to Very high (0.8.15 to 1.0.0: 1, 2, 3, 5 and 7%; 1.0.1 followed the
# rate itself)
PROSPERITY_LOSS = (0.01, 0.03, 0.05, 0.07, 0.10)
PROSPERITY_FLOOR = 50          # the land tax never takes a province below Poor
# The merchants' share: a point for every 100 florins. Florins are on the
# game's own money scale (a large trading realm moves several thousand a
# turn), so the agreed first guess, a point for every 10, made every trading
# city Opulent many times over in the trial runs.
PROSPERITY_PER_FLORIN = 0.01
PROSPERITY_RAID = 0.05         # a turn's raiding takes 5%
PROSPERITY_RULES = {"occupy": 0.9, "sack": 0.2, "raze": 0.0}
PROSPERITY_HALF = 5            # from Rich up, the price factor is felt half
# Who wants what (1 peasants and slaves, 2 burghers, tribesmen and foreigners,
# 3 nobles). The rest are wanted by buildings only.
PEOPLE_GOODS = {
    **{g: 1 for g in ("res_mk_grain", "res_sotr_rice", "res_att_salt", "res_sotr_wool", "res_rom_timber")},
    **{g: 2 for g in ("res_cha_cloth", "res_rom_wine", "res_sotr_honey", "res_rom_oil", "res_sotr_dates", "res_mk_sugar",
                      "res_sotr_paper", "res_rom_glass", "res_att_industry", "res_att_gems")},
    **{g: 3 for g in ("res_rom_textiles", "res_sotr_fine_clothing", "res_att_spices", "res_sotr_saffron", "res_sotr_incense",
                      "res_rom_leather", "res_sotr_gold", "res_mk_silver", "res_sotr_ivory", "res_sotr_horses")},
}
PEOPLE_CLASS_NAMES = ("Peasants' goods", "Burghers' goods", "Nobles' goods", "Goods for buildings")
FILL_TARGET = (1.0, 1.2, 2.5)  # demand against world production at launch, by class
CROSS_SHARE = 0.25             # what a class wants of the next class's goods when prosperous
CROSS_FROM = {1: 4, 2: 5}      # peasants reach up from Prosperous, burghers from Rich
KEEP_FULFILLED = 0.95
STAPLES = {   # key: (goods, name); a shortage costs public order and growth
    "food": (("res_mk_grain", "res_sotr_rice"), "Grain"),
    "wool": (("res_sotr_wool",), "Wool"),
    "timber": (("res_rom_timber",), "Timber"),
}
# public order, growth. Kept small: a realm short of a staple is short in every
# province, and three staples could otherwise stack into revolt.
STAPLE_PENALTY = {"partial": (-1, 0), "none": (-2, -1)}
# 1.0.1: five settings again, as the land tax has (0.8.15 to 1.0.0 had four)
CUSTOMS = (("minimal", "Minimal", 0.05, 2), ("low", "Low", 0.10, 1), ("normal", "Normal", 0.20, 0), ("high", "High", 0.30, -1),
           ("veryhigh", "Very high", 0.40, -2))
# 0.8.16: the crown's money from trade is the game's own trade income, changed
# by the setting through the game's trade-income effect (as its technologies)
CUSTOMS_TARIFF = {"minimal": -50, "low": -25, "normal": 0, "high": 25, "veryhigh": 50}
CUSTOMS_POOR = 2000            # an AI realm at war with less than this raises its customs again
MERCHANT_REALMS = ("mk_fact_venice", "mk_fact_genoa", "mk_fact_pisa", "mk_fact_flanders")
TRAIT_FACTIONS = {"mk_faction_trait_ayyubid": "mk_fact_ayyubids", "mk_faction_trait_genoa": "mk_fact_genoa",
                  "mk_faction_trait_kiev": "mk_fact_kiev", "mk_faction_trait_portugal": "mk_fact_portugal"}
TMOD_COARSE = tuple(v for v in range(-300, 2001, 100) if v != 0)
TMOD_FINE = tuple(range(5, 100, 5))
TLINE_TOLERANCE = 0.3
MONEY_FALLBACK = 10.0
ESTW_STEPS = tuple(range(1, 101)) + tuple(range(105, 401, 5))
ESTW_MIN_BASE = 100

PROSP_WEALTH_EFFECT = "sotr_effect_economy_gdp_mod_prosperity"
PROSP_GROWTH_EFFECT = "sotr_effect_province_growth_prosperity"
EST_WEALTH_EFFECT = "sotr_effect_economy_gdp_mod_estates"
CUSTOMS_ORDER_EFFECT = "sotr_effect_public_order_customs"
STAPLE_ORDER_EFFECT = "sotr_effect_public_order_staples"
STAPLE_GROWTH_EFFECT = "sotr_effect_province_growth_staples"


def _prosp_bundle(key):
    return None if key == "poor" else f"sotr_bundle_prosperity_{key}"


def _staple_bundle(key, state):
    return f"sotr_bundle_staple_{key}_{state}"


def _customs_bundle(key):
    return None if key == "normal" else f"sotr_bundle_customs_{key}"


def _tmod_bundle(kind, value):
    if kind == "c":
        return f"sotr_bundle_tmod_c{'n' if value < 0 else 'p'}{abs(value)}"
    return f"sotr_bundle_tmod_f{value}"


def _lua_num(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return repr(round(v, 4))
    return str(v)


def _banking(t: _Tables):
    """0.8.18: the realm's best Banking House: interest on the treasury and unrest
    among Christians and Muslims in every province, as a bundle on the realm
    (the script applies the one for that tier); prosperity by script."""
    global GOODS_LUA_DATA
    known = {r[0] for r in t.get("effects")}
    if BANK_INTEREST_EFFECT not in known:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: effect {BANK_INTEREST_EFFECT} no longer exists in MK1212")
    faiths = {r[2] for r in t.get("effect_bonus_value_religion_junction")}
    for rel, _, _ in BANK_RELIGIONS:
        if rel not in faiths:
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: religion {rel} no longer exists in MK1212")
    effects = [(f"sotr_effect_bank_unrest_{suffix}", rel, name) for rel, suffix, name in BANK_RELIGIONS]
    t.append("effects", [[e, "public_order_positive.png", 101, "public_order_negative.png"] for e, _, _ in effects], label="banking")
    t.append("effect_bonus_value_religion_junction", [[e, "public_order", rel] for e, rel, _ in effects], (0, 1, 2), "banking")
    for e, _, name in effects:
        LOCALISATION[f"effects_description_{e}"] = f"Usury: up to %+n public order from the presence of {name}"
    bundles, rows = [], []
    tiers = EST_GUILD_TIERS["banking"]
    for i in range(EST_TIERS):
        key = f"sotr_bundle_bank_realm_{i + 1}"
        title = f"Banking House: {tiers[i]}"
        text = (f"The realm's Banking House ({tiers[i]}): {BANK_INTEREST[i]}% interest on the treasury each turn, "
                f"{BANK_TOWN[i]} prosperity a turn in every province, and Christians and Muslims who resent usury.")
        bundles.append([key, text, title, "wealth_positive.png", "faction"])
        rows.append([key, BANK_INTEREST_EFFECT, "faction_to_faction_own", float(BANK_INTEREST[i]), "start_turn_completed"])
        for e, _, _ in effects:
            rows.append([key, e, F_PROVINCE, float(BANK_UNREST[i]), "start_turn_completed"])
        LOCALISATION[f"effect_bundles_localised_title_{key}"] = title
        LOCALISATION[f"effect_bundles_localised_description_{key}"] = text
    t.append("effect_bundles", bundles, (0,), "banking")
    t.append("effect_bundles_to_effects_junctions", rows, (0, 1, 2), "banking")
    lua = ("SOTR_BANK = {chain = \"guild_banking\", town = " + _est_lua(list(BANK_TOWN))
           + ", bundles = " + _est_lua([f"sotr_bundle_bank_realm_{i + 1}" for i in range(EST_TIERS)]) + "}\n")
    GOODS_LUA_DATA = GOODS_LUA_DATA + lua.encode()


def _explorers_agents(t: _Tables):
    """1.0.1: the Explorers' Guild's agents' movement, a bundle on the realm per tier."""
    global GOODS_LUA_DATA
    effect, scope = EXPLORERS_AGENT_EFFECT
    if effect not in {r[0] for r in t.get("effects")}:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: effect {effect} no longer exists in MK1212")
    bundles, rows, keys = [], [], []
    for i, v in enumerate(EXPLORERS_AGENTS):
        key = f"sotr_bundle_explorers_agents_{i + 1}"
        title = "Explorers' Guild"
        text = f"The realm's Explorers' Guild: pilots and guides who know the roads. Agents move {v}% further."
        bundles.append([key, text, title, "agent_positive.png", "faction"])
        rows.append([key, effect, scope, float(v), "start_turn_completed"])
        LOCALISATION[f"effect_bundles_localised_title_{key}"] = title
        LOCALISATION[f"effect_bundles_localised_description_{key}"] = text
        keys.append(key)
    t.append("effect_bundles", bundles, (0,), "explorers' agents")
    t.append("effect_bundles_to_effects_junctions", rows, (0, 1, 2), "explorers' agents")
    GOODS_LUA_DATA = GOODS_LUA_DATA + ("SOTR_EXPL_AGENTS = " + _est_lua(keys) + chr(10)).encode()


def _trade_prosperity(t: _Tables):
    global GOODS_LUA_DATA
    known = {r[0] for r in t.get("effects")}
    if TRADE_MOD_EFFECT not in known:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: effect {TRADE_MOD_EFFECT} no longer exists in MK1212")
    for good in list(PEOPLE_GOODS) + [g for k in STAPLES.values() for g in k[0]]:
        if good not in GOOD_NAMES_ALL:
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: good {good} is not one of the market's goods")
    # new effects, each linked to the game's own bonus value
    effects = [(PROSP_WEALTH_EFFECT, "wealth", "gdp_mod_all", "Wealth: %+n% from prosperity"),
               (PROSP_GROWTH_EFFECT, "growth", "province_development_growth_added_other", "Growth: %+n from prosperity"),
               (EST_WEALTH_EFFECT, "wealth", "gdp_mod_all", "Wealth: %+n% from the province's estates"),
               (CUSTOMS_ORDER_EFFECT, "public_order", "province_public_order_happiness_building_positive_factor",
                "Public order: %+n from customs"),
               (STAPLE_ORDER_EFFECT, "public_order", "province_public_order_happiness_building_positive_factor",
                "Public order: %+n from shortages of staples"),
               (STAPLE_GROWTH_EFFECT, "growth", "province_development_growth_added_other", "Growth: %+n from shortages of staples")]
    icons = {"wealth": ("wealth_positive.png", "wealth_negative.png"), "growth": ("growth_positive.png", "growth_positive.png"),
             "public_order": ("public_order_positive.png", "public_order_negative.png")}
    t.append("effects", [[e, icons[k][0], 69, icons[k][1]] for e, k, _, _ in effects], label="trade and prosperity")
    t.append("effect_bonus_value_basic_junction", [[e, bv] for e, _, bv, _ in effects], (0, 1), "trade and prosperity")
    for e, _, _, text in effects:
        LOCALISATION[f"effects_description_{e}"] = text
    bundles, rows = [], []

    def bundle(key, title, text, icon, target, fx):
        bundles.append([key, text, title, icon, target])
        for effect, scope, value in fx:
            rows.append([key, effect, scope, float(value), "start_turn_completed"])
        LOCALISATION[f"effect_bundles_localised_title_{key}"] = title
        LOCALISATION[f"effect_bundles_localised_description_{key}"] = text

    for key, name, low, mult, wealth, growth in PROSPERITY_LEVELS:
        b = _prosp_bundle(key)
        if not b:
            continue
        fx = []
        if wealth:
            fx.append((PROSP_WEALTH_EFFECT, "region_to_region_own", wealth))
        if growth:
            fx.append((PROSP_GROWTH_EFFECT, "region_to_province_own", growth))
        bundle(b, f"Prosperity: {name}",
               f"The province's stored prosperity ({low} or more). Its people buy {mult:g} times what a Poor province's buy. "
               "Buildings, estates and trade add to it each turn; the land tax takes a share of it; sacking takes most of it.",
               "wealth_negative.png" if wealth < 0 else "wealth_positive.png", "region", fx)
    for key, (goods, name) in STAPLES.items():
        for state, (order, growth) in STAPLE_PENALTY.items():
            words = "falls short of" if state == "partial" else "cannot be had at all for"
            bundle(_staple_bundle(key, state), f"{'Short of' if state == 'partial' else 'No'} {name.lower()}",
                   f"The realm's {name.lower()} {words} what its people need: unrest in its provinces"
                   + (", and slower growth." if growth else "."),
                   "wealth_negative.png", "faction",
                   [fx for fx in ((STAPLE_ORDER_EFFECT, F_PROVINCE, order), (STAPLE_GROWTH_EFFECT, F_PROVINCE, growth)) if fx[2]])
    for key, name, rate, order in CUSTOMS:
        b = _customs_bundle(key)
        if b:
            tariff = CUSTOMS_TARIFF[key]
            bundle(b, f"Customs: {name}",
                   f"{name} customs at the realm's borders ({int(rate * 100)}% of every trade, out and in). "
                   f"The crown's trade income {tariff:+d}%. "
                   + ("Merchants keep more of each trade, so trade adds more to the provinces' prosperity, and the people are content."
                      if order > 0 else "Merchants keep less of each trade, so trade adds less to the provinces' prosperity, and the people resent the duties."),
                   "wealth_positive.png" if order > 0 else "wealth_negative.png", "faction",
                   [(CUSTOMS_ORDER_EFFECT, F_PROVINCE, order), (TRADE_MOD_EFFECT, "faction_to_faction_own_unseen", tariff)])
    for kind, values in (("c", TMOD_COARSE), ("f", TMOD_FINE)):
        for v in values:
            bundle(_tmod_bundle(kind, v), "Customs", "The crown's customs on the realm's trade, paid as its trade income.",
                   "wealth_positive.png", "faction", [(TRADE_MOD_EFFECT, "faction_to_faction_own_unseen", v)])
    for v in ESTW_STEPS:
        bundle(f"sotr_bundle_estwealth_{v}", "Estates", "The wealth the province's estates make, counted in the region's wealth.",
               "wealth_positive.png", "region", [(EST_WEALTH_EFFECT, "region_to_region_own", v)])
    t.append("effect_bundles", bundles, (0,), "trade and prosperity")
    t.append("effect_bundles_to_effects_junctions", rows, (0, 1, 2), "trade and prosperity")

    # the game's own trade bonuses: every effect the game counts as trade income
    tariff_fx = {TRADE_MOD_EFFECT} | {r[0] for r in t.get("effect_bonus_value_basic_junction") if r[1] == "trade_income_mod"}
    tariff_bld = {}
    for r in t.get("building_effects_junction"):
        if r[1] in tariff_fx and r[3]:
            tariff_bld[r[0]] = tariff_bld.get(r[0], 0) + float(r[3])
    tariff_tech = {}
    try:
        for r in t.get("technology_effects_junction"):
            if r[1] in tariff_fx and r[3]:
                tariff_tech[r[0]] = tariff_tech.get(r[0], 0) + float(r[3])
    except Exception as exc:   # the bonus then counts buildings and traits only
        t.notes.setdefault("effect_bundles", []).append(f"{SOTR_NAME} {SOTR_VERSION}: [trade] technologies not read: {exc}")
    tariff_estb, tariff_faction = {}, {}
    for r in t.get("effect_bundles_to_effects_junctions"):
        if r[1] in tariff_fx and r[3]:
            if r[0].startswith("sotr_bundle_estate_"):
                tariff_estb[r[0]] = tariff_estb.get(r[0], 0) + float(r[3])
            elif r[0] in TRAIT_FACTIONS:
                f = TRAIT_FACTIONS[r[0]]
                tariff_faction[f] = tariff_faction.get(f, 0) + float(r[3])
    # each building level's own flat wealth, for the estates' share of it
    gdp = {}
    for r in t.get("building_effects_junction"):
        effect, scope, value = r[1], r[2], r[3]
        if scope == "building_to_building_own" and re.match(r"^(att|mk)_effect_economy_gdp_", effect) and "_mod_" not in effect:
            gdp[r[0]] = gdp.get(r[0], 0) + float(value) * (EST_FERTILITY if "fertility" in effect else 1)
    gdp = {k: v for k, v in gdp.items() if v > 0}

    L = ["-- 0.8.15: trade and prosperity (generated by State of the Realm)"]
    L.append("SOTR_PROSP_LEVELS = {" + ", ".join(
        f'{{key = "{k}", name = "{n}", from = {lo}, mult = {_lua_num(float(m))}, wealth = {w}, growth = {g}'
        + (f', bundle = "{_prosp_bundle(k)}"' if _prosp_bundle(k) else "") + "}"
        for k, n, lo, m, w, g in PROSPERITY_LEVELS) + "}")
    L.append("SOTR_PROSP_START = {" + ",".join(f'["{r}"]={v}' for v, regions in sorted(PROSPERITY_START.items()) for r in regions) + "}")
    L.append(f"SOTR_PROSP_POOR, SOTR_PROSP_FLOOR, SOTR_PROSP_PER_FLORIN, SOTR_PROSP_RAID, SOTR_PROSP_HALF = "
             f"{PROSPERITY_POOR}, {PROSPERITY_FLOOR}, {PROSPERITY_PER_FLORIN}, {PROSPERITY_RAID}, {PROSPERITY_HALF}")
    L.append("SOTR_PROSP_LOSS = {" + ", ".join(_lua_num(v) for v in PROSPERITY_LOSS) + "}")
    L.append("SOTR_PROSP_RULES = {" + ", ".join(f"{k} = {_lua_num(v)}" for k, v in PROSPERITY_RULES.items()) + "}")
    L.append("SOTR_PEOPLE_GOODS = {" + ",".join(f'["{g}"]={c}' for g, c in sorted(PEOPLE_GOODS.items())) + "}")
    L.append("SOTR_PEOPLE_CLASS_NAMES = {" + ", ".join(f'"{n}"' for n in PEOPLE_CLASS_NAMES) + "}")
    L.append("SOTR_FILL_TARGET = {" + ", ".join(_lua_num(v) for v in FILL_TARGET) + "}")
    L.append(f"SOTR_CROSS = {_lua_num(CROSS_SHARE)}")
    L.append("SOTR_CROSS_FROM = {" + ", ".join(f"[{k}] = {v}" for k, v in CROSS_FROM.items()) + "}")
    L.append(f"SOTR_KEEP_FULFILLED = {_lua_num(KEEP_FULFILLED)}")
    L.append("SOTR_STAPLES = {" + ", ".join(
        f'{key} = {{goods = {{{", ".join(chr(34) + g + chr(34) for g in goods)}}}, name = "{name}", '
        f'partial = "{_staple_bundle(key, "partial")}", none = "{_staple_bundle(key, "none")}"}}'
        for key, (goods, name) in STAPLES.items()) + "}")
    L.append("SOTR_STAPLE_PENALTY = {" + ", ".join(f"{k} = {{{a}, {b}}}" for k, (a, b) in STAPLE_PENALTY.items()) + "}")
    L.append("SOTR_CUSTOMS_NAMES = {" + ", ".join(f'"{n}"' for _, n, _, _ in CUSTOMS) + "}")
    L.append("SOTR_CUSTOMS_RATE = {" + ", ".join(_lua_num(r) for _, _, r, _ in CUSTOMS) + "}")
    L.append("SOTR_CUSTOMS_ORDER = {" + ", ".join(str(o) for _, _, _, o in CUSTOMS) + "}")
    L.append("SOTR_CUSTOMS_TARIFF = {" + ", ".join(str(CUSTOMS_TARIFF[k]) for k, _, _, _ in CUSTOMS) + "}")
    L.append("SOTR_CUSTOMS_BUNDLE = {" + ", ".join(f'[{i + 1}] = "{_customs_bundle(k)}"' for i, (k, _, _, _) in enumerate(CUSTOMS)
                                                    if _customs_bundle(k)) + "}")
    L.append(f"SOTR_CUSTOMS_POOR = {CUSTOMS_POOR}")
    L.append("SOTR_SLIDER_WIDTHS = {" + ", ".join(str(w) for w in SLIDER_WIDTHS) + "}")
    L.append("SOTR_MERCHANT_REALMS = {" + ",".join(f'["{f}"]=true' for f in MERCHANT_REALMS) + "}")
    L.append("SOTR_TMOD_COARSE = {" + ", ".join(str(v) for v in TMOD_COARSE) + "}")
    L.append("SOTR_TMOD_FINE = {" + ", ".join(str(v) for v in TMOD_FINE) + "}")
    L.append(f"SOTR_TMOD_MIN, SOTR_TMOD_MAX = {min(TMOD_COARSE)}, {max(TMOD_COARSE) + max(TMOD_FINE)}")
    L.append(f"SOTR_TLINE_TOLERANCE, SOTR_MONEY_FALLBACK = {_lua_num(TLINE_TOLERANCE)}, {_lua_num(MONEY_FALLBACK)}")
    L.append("SOTR_ESTW_STEPS = {" + ", ".join(str(v) for v in ESTW_STEPS) + "}")
    L.append(f"SOTR_ESTW_MIN_BASE = {ESTW_MIN_BASE}")
    L.append("SOTR_TARIFF_BLD = {" + ",".join(f'["{k}"]={_lua_num(v)}' for k, v in sorted(tariff_bld.items())) + "}")
    L.append("SOTR_TARIFF_TECH = {" + ",".join(f'["{k}"]={_lua_num(v)}' for k, v in sorted(tariff_tech.items())) + "}")
    L.append("SOTR_TARIFF_ESTB = {" + ",".join(f'["{k}"]={_lua_num(v)}' for k, v in sorted(tariff_estb.items())) + "}")
    L.append("SOTR_TARIFF_FACTION = {" + ",".join(f'["{k}"]={_lua_num(v)}' for k, v in sorted(tariff_faction.items())) + "}")
    L.append("SOTR_BLD_GDP = {" + ",".join(f'["{k}"]={_lua_num(round(v, 1))}' for k, v in sorted(gdp.items())) + "}")
    L.append("SOTR_FULFILLED_TEXT = {" + ",".join(f'["{g}"]="{_fulfilled_text(g)}"' for g in sorted(GOOD_EFFECTS)) + "}")
    def _pen(state):
        order, growth = STAPLE_PENALTY[state]
        return f"{order:+d} public order" + (f" and {growth:+d} growth" if growth else "")
    L.append("SOTR_STAPLE_TEXT = {" + ", ".join(
        f'{key} = "{_pen("partial")} in every province when short; {_pen("none")} with none at all"' for key in STAPLES) + "}")
    GOODS_LUA_DATA = GOODS_LUA_DATA + ("\n".join(L) + "\n").encode()
    t.note("effect_bundles", f"[trade] {len(tariff_bld)} buildings, {len(tariff_tech)} technologies, {len(tariff_estb)} estate bundles "
                             f"and {len(tariff_faction)} faction traits give trade bonuses; {len(gdp)} building levels' wealth read")


def _fulfilled_text(good):
    _, effects, _ = GOOD_EFFECTS[good]
    parts = []
    for effect, _, small, _ in effects:
        words, pct = EFFECT_WORDS.get(effect, (effect, False))
        parts.append(f"{small:+d}{'%' if pct else ''} {words}")
    return "; ".join(parts)


GOOD_NAMES_ALL = set()   # filled from the goods' base values (_goods_data)


def _mason_upgrades(relative_paths, read, skip=None):
    """1.0.1: upgrades into the settlement's Bricklayers' and Architecture Guilds
    come out of every building_upgrades_junction table a pack carries, not only
    MK1212's main one (the plaza still offered the Brickmaker in 1.0.0)."""
    out = []
    schema = SCHEMAS["building_upgrades_junction"]
    for rel in sorted(p for p in relative_paths if p.startswith("db/building_upgrades_junction_tables/") and "sotr_" not in p):
        if rel == skip:
            continue
        try:
            raw = read(rel)
            rows = read_table(raw, schema)
        except Exception:
            continue
        if not all(isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_]+", v) for r in rows for v in r):
            continue
        keep = [r for r in rows if not EST_MASON_LEVELS.search(r[1])]
        if len(keep) == len(rows):
            continue
        rebuilt = write_table(raw, schema, keep)
        if read_table(rebuilt, schema) != keep:
            continue
        out.append((rel, rebuilt, f"{SOTR_NAME} {SOTR_VERSION}: {len(rows) - len(keep)} upgrades into the Bricklayers' and "
                    "Architecture Guilds removed (the Masons' Guild estate does their work)"))
    return out


def pack_changes(relative_paths: set[str], read, extra_file=None, stock_read=None):
    """Database changes for one source pack.

    ``read(relative_path)`` returns a file's bytes; ``extra_file(name)`` returns
    the bytes of a file shipped with State of the Realm; ``stock_read(path)``
    (0.8.13) returns a file from the game's own packs, or None. Returns (edits,
    additions): edits replace MK1212's own files; additions are new files.
    Only the pack that carries MK1212's building_levels table is changed.
    """
    layout_edits = []
    global CO_NO_DESERTION_SEEN   # 1.0.13: MK1212's scripts pack has its pretenders' effect, which the companies borrow
    mk_effects = next((rel for rel in relative_paths if rel.replace(chr(92), "/").casefold().startswith("db/effects_tables/mkscript")), None)
    if mk_effects is not None:
        CO_NO_DESERTION_SEEN = CO_NO_DESERTION[0].encode() in read(mk_effects)
    layout = next((rel for rel in relative_paths if rel.replace("\\", "/").casefold() == LAYOUT_PATH), None)
    if layout is not None:
        layout_edits.append((layout, _layout_companies_button(_layout_market_button(read(layout))),   # 1.0.14
                             f"{SOTR_NAME} {SOTR_VERSION}: Market and Rankings buttons in the button bar beside Decisions; "
                             "the Free Companies button in the army panel, beside Mercenaries"))
    if BUILDING_LEVELS[0] not in relative_paths:
        return layout_edits + _mason_upgrades(relative_paths, read), _style_files(relative_paths, read)
    t = _Tables(relative_paths, read)
    _requirements(t)
    _resource_values(t)
    _mint(t)
    _silver_mining(t)
    _horse_branch(t)
    _building_sets(t)
    _order_garrisons(t)
    _teutonic_garrisons(t)
    _wave2(t)
    _industry_for_all(t)
    _ivory(t)
    _chain_variants(t)
    _variants_closed(t)
    _great_works(t)
    _propagate_requirements(t)
    _monastery_bees(t)
    _pig_conversion(t)
    _ai_values(t)
    t.append("resources", NEW_RESOURCES, label="gold, wool and horses")
    t.append("resources_to_campaign_junctions", [["main_attila", GOLD], ["main_attila", WOOL], ["main_attila", HORSES]], (0, 1),
             "gold, wool and horses")
    t.append("commodities", COMMODITIES, label="gold, wool and horses")
    t.append("effects", [[e, "resource_positive.png", 1, "resource_negative.png"]
                         for e in (GOLD_EFFECT, WOOL_EFFECT, HORSES_EFFECT)])
    t.append("effect_bonus_value_resource_junction", [[GOLD_EFFECT, "production", GOLD],
                                                      [WOOL_EFFECT, "production", WOOL],
                                                      [HORSES_EFFECT, "production", HORSES]])
    t.append("building_effects_junction", PRODUCTION, (0, 1, 2), "gold, wool and horse production")
    _base_values(t)
    _goods_effects(t)
    _goods_deficits(t)
    _trade_wealth(t)
    _town_wealth(t)
    _trade_mod(t)
    _slaves(t)
    _merchants(t)
    _population_growth(t)
    _sanitation_growth(t)
    _goods_data(t)
    _estates(t)
    _banking(t)
    _trade_prosperity(t)
    _node_bundles(t)
    _keep_bundles(t)   # 0.8.31
    _decrees(t)        # 1.0.0
    _explorers_agents(t)   # 1.0.1
    _rank_data(t)
    _elect_data(t)     # 1.0.5
    _houses(t)         # 1.0.9
    _companies(t)      # 1.0.13
    edits = t.edits() + layout_edits
    try:   # 1.0.1: any other upgrade table in this pack
        main_ups = table_path("building_upgrades_junction", relative_paths)
    except PatchError:
        main_ups = None
    edits += _mason_upgrades(relative_paths, read, skip=main_ups)
    for path, changes in LOC_OVERRIDES.items():
        if path not in relative_paths:
            raise PatchError(f"{SOTR_NAME}: {path} is missing")
        entries = read_loc(read(path))
        missing = [k for k in changes if k not in entries]
        if missing:
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: {path} no longer has {missing[0]}; refusing to rename it")
        entries.update(changes)
        edits.append((path, write_loc(entries), f"{SOTR_NAME} {SOTR_VERSION}: renamed {len(changes)} texts"))
    additions = _estate_art(relative_paths, read)
    additions += _icon_copies(relative_paths, read, extra_file, stock_read)
    additions += _doge_flag(relative_paths, read)   # 1.0.9
    additions += [("text/db/sotr_state_of_the_realm.loc", write_loc(LOCALISATION),
                  f"{SOTR_NAME} {SOTR_VERSION}: localisation")]
    for path, (data, label) in NEW_TABLES.items():
        additions.append((path, data, f"{SOTR_NAME} {SOTR_VERSION}: {label}"))
    if extra_file is not None:
        for path, name in EXTRA_FILES.items():
            additions.append((path, extra_file(name), f"{SOTR_NAME} {SOTR_VERSION}: icon {name}"))
    return edits, additions
