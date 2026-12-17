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
SOTR_VERSION = "0.8.11"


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
NODE_MESSAGES = {
    "sudan_gold": ("Gold of the Sudan", "30 gold"), "taghaza_salt": ("Saharan salt", "30 salt"),
    "atlantic_gold": ("Atlantic gold coast", "20 gold"), "fezzan_slaves": ("Fezzan slave road", "30 slaves"),
    "nubia_gold": ("Nubian gold", "20 gold"), "abyssinia_ivory": ("Ivory of the Blue Nile", "25 ivory"),
    "zanj_ivory": ("Zanj coast ivory", "25 ivory"), "zanj_slaves": ("Zanj slaves", "25 slaves"),
    "socotra_incense": ("Socotra incense", "25 incense"), "malabar_spices": ("Malabar pepper", "30 spices"),
    "gujarat_cotton": ("Gujarat cotton", "25 cotton"), "silk_road": ("Silk Road", "30 silk"),
    "steppe_horses": ("Steppe horses", "25 horses"), "fur_road": ("Fur road", "30 furs"),
    "volga_wax": ("Volga wax and honey", "20 beeswax"),
}
LOCALISATION["message_event_text_text_sotr_node_title"] = "Trade node reached"
for _k, (_name, _goods) in NODE_MESSAGES.items():
    LOCALISATION[f"message_event_text_text_sotr_node_{_k}"] = _name
    LOCALISATION[f"message_event_text_text_sotr_node_{_k}_secondary"] = (
        f"Your merchant has reached {_name}. While he stays, the realm buys {_goods} a turn here at half the world "
        "price, shared with any other merchant at the node; what the realm does not need is sold on to its trading "
        "partners. The market panel shows the goods and the trade income from now on.")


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


MARKET_LUA = r'''-- State of the Realm: the market panel. It is a second copy of MK1212's HRE
-- panel layout under its own name; MK1212's HRE panel is untouched. Opening
-- one closes the other, and MK1212's HRE script only reacts while its own
-- panel is open, so clicks in this one never reach it.
SOTR_PRICE_HIST = SOTR_PRICE_HIST or {}   -- good -> "p1,p2,..." last prices (saved)
SOTR_SUPPLY_HIST = SOTR_SUPPLY_HIST or {} -- good -> last world supplies (saved)
SOTR_DEMAND_HIST = SOTR_DEMAND_HIST or {} -- good -> last world demands (saved)
SOTR_MARKET_GOOD = nil                    -- the good shown on the Prices tab
SOTR_HIST_LEN = 20
SOTR_MARKET_OPEN = false
SOTR_MARKET_COLS = {{"good", 0, 160}, {"made", 160, 46}, {"used", 206, 46}, {"exported", 252, 72}, {"imported", 324, 72},
                    {"price", 396, 50}, {"vsbase", 446, 58}, {"bonus", 504, 62}}
SOTR_MARKET_PENDING = nil                 -- a redraw asked for by a click, run just after it

function sotr_market_log(text) pcall(sotr_goods_log, "market panel: " .. text) end

-- ---------------------------------------------------------------------------
-- The trade tax (0.4.17). Our market replaces the engine's trade income: each
-- turn the engine's trade income is taken back and the crown's share of the
-- realm's sales, plus tariffs on its imports, is paid instead. The merchants'
-- share of the sales becomes wealth in the regions that made the goods; the
-- import bill is taken from the regions' wealth.
SOTR_TRADE_LIVE = true
SOTR_TRADE_CAP = 2                          -- trade brings at most this many times the engine's trade income (0.8.8)
SOTR_TRADE_NAMES = {"Minimal", "Low", "Normal", "High", "Very high"}
SOTR_TRADE_RATE = {0.10, 0.20, 0.30, 0.40, 0.50}
SOTR_TRADE_VOLUME = {1.20, 1.10, 1.00, 0.85, 0.65}
SOTR_TRADE_TAX = SOTR_TRADE_TAX or {}       -- faction -> level 1..5 (saved; 3 unless chosen)
SOTR_REGION_WEALTH = {}                     -- region -> amount applied this session
SOTR_FACTION_WEALTH = {}                    -- faction -> amount applied realm-wide this session
SOTR_REGION_CALL = nil                      -- how bundles reach a region, found once

function sotr_trade_level(n) return SOTR_TRADE_TAX[n] or 3 end

-- Our market's prices are on a smaller scale than the engine's trade income
-- (which also pays tariffs pegged to partners' wealth). Each round, the
-- world's engine trade income is compared with the world's market sales, and
-- one conversion factor (saved) puts market values on the engine's scale; the
-- tax, volume, prices and buyers then decide each realm's share.
SOTR_TRADE_SCALE = SOTR_TRADE_SCALE or nil

-- 0.8.6: the factor follows the world every round. Calibrated once, on the
-- first round, it was set when the world's market had hardly started (sales
-- of 333 against 64,522 of engine trade gave a factor of 194), so as trade
-- grew the crown was paid several times the engine's own trade income. The
-- factor now moves most of the way to the world's ratio each round. The
-- player's engine trade income is counted without the top-bar adjustment.
function sotr_trade_calibrate(factions)
  local engine, sales = 0, 0
  local okl, local_name = pcall(function() return cm:get_local_faction() end)
  for name, d in pairs(factions) do
    local okt, v = pcall(function() return d.obj:trade_value() end)
    v = okt and tonumber(v) or 0
    if okl and name == local_name and (SOTR_TRADE_MOD_ON or 0) ~= 0 then v = v / (1 + SOTR_TRADE_MOD_ON / 100) end
    engine = engine + v
    for good, n in pairs(d.exp or {}) do sales = sales + n * (SOTR_PRICE[good] or SOTR_GOODS_BASE[good] or 0) end
  end
  if engine <= 0 or sales <= 0 then return end
  local target = math.max(0.05, math.min(200, engine / sales))
  local old = SOTR_TRADE_SCALE
  if old and old > 0 then
    SOTR_TRADE_SCALE = math.exp(0.25 * math.log(old) + 0.75 * math.log(target))
  else
    SOTR_TRADE_SCALE = target
  end
  sotr_goods_log(string.format("trade: world engine trade income %d, world market sales %d; factor %.2f (was %s, world ratio %.2f)",
    math.floor(engine), math.floor(sales), SOTR_TRADE_SCALE, old and string.format("%.2f", old) or "unset", target))
end

local function sotr_price_of(good) return SOTR_PRICE[good] or SOTR_GOODS_BASE[good] or 0 end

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
  sotr_goods_log("trade wealth: " .. (SOTR_REGION_CALL and ("applied per region through " .. SOTR_REGION_CALL.name)
    or "no per-region call in this engine; applied realm-wide instead"))
  return SOTR_REGION_CALL
end
sotr_region_call_global = sotr_region_call

-- Sets an amount of trade wealth as a sum of bundles (25 to 6,400; signed).
local function sotr_wealth_step(amount)
  local a = math.abs(amount or 0)
  if a < 12.5 then return nil end
  local best, err = nil, nil
  for _, v in ipairs(SOTR_TRADE_STEPS) do
    local e = math.abs(math.log(a / v))
    if not err or e < err then best, err = v, e end
  end
  return "sotr_bundle_trade_wealth_%s_" .. (amount < 0 and "n" or "p") .. best
end

local function sotr_set_wealth(kind, target, old, new, apply, remove)
  local want = sotr_wealth_step(new)
  want = want and string.format(want, kind)
  if old == nil then
    for _, v in ipairs(SOTR_TRADE_STEPS) do
      for _, sign in ipairs({"p", "n"}) do pcall(remove, "sotr_bundle_trade_wealth_" .. kind .. "_" .. sign .. v, target) end
    end
  else
    local have = sotr_wealth_step(old)
    have = have and string.format(have, kind)
    if have == want then return end
    if have then pcall(remove, have, target) end
  end
  if want then pcall(apply, want, target) end
end

-- The merchants' share goes to the regions that made the goods; the import bill
-- is shared by the regions by how much their towns need.
-- 0.7.9: the game does not count a flat amount of wealth set on a region by an
-- effect bundle (a region's wealth breakdown sums its buildings only), so the
-- merchants' share and town wealth were never taxed. Both now reach the
-- treasury directly, at the share the land tax takes, and the old bundles are
-- removed. Share by land tax level (lowest to highest).
SOTR_LAND_TAX_SHARE = {0.15, 0.25, 0.35, 0.45, 0.55}
function sotr_land_share(faction_name)
  local level = 3
  pcall(function() level = sotr_land_tax_level(cm:model():world():faction_by_key(faction_name)) end)
  return SOTR_LAND_TAX_SHARE[level] or 0.35, level
end

local function sotr_trade_wealth(faction_name, d, rate, scale)
  local per_region, total_need = {}, 0
  for r, need in pairs(d.rneed or {}) do total_need = total_need + need; per_region[r] = 0 end
  for good, n in pairs(d.exp or {}) do
    local made = d.prod[good] or 0
    if made > 0 then
      local value = n * sotr_price_of(good) * scale * (1 - rate)
      for r, rp in pairs(d.rprod or {}) do
        if rp[good] then per_region[r] = (per_region[r] or 0) + value * rp[good] / made end
      end
    end
  end
  d.merchant_regions = {}
  for r, v in pairs(per_region) do d.merchant_regions[r] = v end
  local bill = 0
  for good, n in pairs(d.imp or {}) do bill = bill + n * sotr_price_of(good) * scale end
  for good, n in pairs(d.node_imp or {}) do bill = bill - n * sotr_price_of(good) * scale * (SOTR_NODE_DISCOUNT or 0) end
  if total_need > 0 then
    for r, need in pairs(d.rneed) do per_region[r] = (per_region[r] or 0) - bill * need / total_need end
  end
  local call = sotr_region_call()
  if call then
    local count = 0
    local net = 0
    for _, amount in pairs(per_region) do net = net + amount end
    d.merchant_net = net
    for r, amount in pairs(per_region) do
      local new = 0   -- 0.7.9: no longer set on the region (see SOTR_LAND_TAX_SHARE)
      if (SOTR_REGION_WEALTH[r] or 0) ~= 0 and new ~= SOTR_REGION_WEALTH[r] then
        sotr_set_wealth("r", r, SOTR_REGION_WEALTH[r], new,
          function(key, target) call.apply(call.obj, key, target, 0) end,
          function(key, target) call.remove(call.obj, key, target) end)
        SOTR_REGION_WEALTH[r] = new
      end
      count = count + 1
    end
    return string.format("%d regions", count)
  else
    local total, regions = 0, 0
    for _, amount in pairs(per_region) do total = total + amount; regions = regions + 1 end
    d.merchant_net = total
    local each = 0   -- 0.7.9: see SOTR_LAND_TAX_SHARE
    if each ~= SOTR_FACTION_WEALTH[faction_name] then
      sotr_set_wealth("f", faction_name, SOTR_FACTION_WEALTH[faction_name], each,
        function(key, target) cm:apply_effect_bundle(key, target, 0) end,
        function(key, target) cm:remove_effect_bundle(key, target) end)
      SOTR_FACTION_WEALTH[faction_name] = each
    end
    return string.format("realm-wide, %d in each of %d regions", each, regions)
  end
end

-- The crown's expected trade income next turn, from a turn's trade at a level.
function sotr_trade_expect(last, level)
  local vol = SOTR_TRADE_VOLUME[last.level] or 1
  local sales = last.sales / vol * (SOTR_TRADE_VOLUME[level] or 1)
  return sales * SOTR_TRADE_RATE[level] + last.bill * SOTR_TRADE_RATE[level], sales
end

-- Brings the engine's own trade income to about the crown's, so the top bar's
-- projected income shows the trade tax (0.4.23). The player's realm only.
SOTR_TRADE_MOD_ON = nil   -- percent applied this session (nil: not yet known)
function sotr_trade_mod_apply(faction_name)
  local last = SOTR_TRADE_LAST
  local want = 0
  if last and last.engine and last.engine > 0 then
    local base = last.engine / (1 + (last.mod or 0) / 100)
    if base > 0 then
      local target = math.min(sotr_trade_expect(last, sotr_trade_level(faction_name)) + (last.landtax or 0), (SOTR_TRADE_CAP or 2) * base)
        + (last.townpaid or 0)
      want = math.floor((target / base - 1) * 20 + 0.5) * 5
      want = math.max(SOTR_TRADE_MOD_MIN, math.min(SOTR_TRADE_MOD_MAX, want))
    end
  end
  local function key(v) return "sotr_bundle_trade_mod_" .. (v < 0 and "n" or "p") .. math.abs(v) end
  if SOTR_TRADE_MOD_ON == want then return end
  if SOTR_TRADE_MOD_ON == nil then
    for v = SOTR_TRADE_MOD_MIN, SOTR_TRADE_MOD_MAX, 5 do
      if v ~= 0 then pcall(function() cm:remove_effect_bundle(key(v), faction_name) end) end
    end
  elseif SOTR_TRADE_MOD_ON ~= 0 then
    pcall(function() cm:remove_effect_bundle(key(SOTR_TRADE_MOD_ON), faction_name) end)
  end
  if want ~= 0 then pcall(function() cm:apply_effect_bundle(key(want), faction_name, 0) end) end
  SOTR_TRADE_MOD_ON = want
  pcall(function() cm:add_time_trigger("sotr_hide_bundles", 0.2) end)
end

function sotr_trade_turn(faction_name, d, preview)
  local level = sotr_trade_level(faction_name)
  local rate = SOTR_TRADE_RATE[level]
  local scale = SOTR_TRADE_SCALE or 1
  local sales, bill = 0, 0
  for good, n in pairs(d.exp or {}) do sales = sales + n * sotr_price_of(good) * scale end
  for good, n in pairs(d.imp or {}) do bill = bill + n * sotr_price_of(good) * scale end
  for good, n in pairs(d.node_imp or {}) do bill = bill - n * sotr_price_of(good) * scale * (SOTR_NODE_DISCOUNT or 0) end
  local okt, engine = pcall(function() return d.obj:trade_value() end)
  engine = okt and tonumber(engine) or 0
  local t = {level = level, sales = math.floor(sales), crown = math.floor(sales * rate),
             merchants = math.floor(sales * (1 - rate)), bill = math.floor(bill), tariff = math.floor(bill * rate),
             engine = math.floor(engine)}
  t.delta = t.crown + t.tariff - t.engine
  d.trade = t
  local okl, local_name = pcall(function() return cm:get_local_faction() end)
  if okl and local_name == faction_name then
    t.mod = SOTR_TRADE_MOD_ON or 0
    SOTR_TRADE_LAST = t
    pcall(sotr_trade_mod_apply, faction_name)
  end
  if preview then
    local share = sotr_land_share(faction_name)
    local net = 0
    for good, n in pairs(d.exp or {}) do if (d.prod[good] or 0) > 0 then net = net + n * sotr_price_of(good) * scale * (1 - rate) end end
    t.net = math.floor(net - bill); t.landtax = math.floor((net - bill) * share); t.share = share
    t.townpaid = SOTR_TRADE_LAST and SOTR_TRADE_LAST.townpaid or 0
    SOTR_TRADE_LAST = t; d.trade = t
    pcall(sotr_trade_mod_apply, faction_name)
    return t
  end
  if not SOTR_TRADE_LIVE or not SOTR_TRADE_SCALE then
    t.delta = 0; t.wealth_note = SOTR_TRADE_SCALE and "not applied (trade tax off)" or "not applied (not calibrated yet)"
    return t
  end
  local okw, note = pcall(sotr_trade_wealth, faction_name, d, rate, scale)
  t.wealth_note = okw and note or ("failed: " .. tostring(note))
  local share = sotr_land_share(faction_name)
  t.net = math.floor(d.merchant_net or 0)
  t.landtax = math.floor((d.merchant_net or 0) * share)
  t.share = share
  -- 0.8.6: the engine's trade income taken back, the crown's share and
  -- tariffs paid, and the land tax on the merchants' trade, as one change.
  -- Before 0.8.6 a negative change was never applied (the game ignores a
  -- negative treasury change); it now goes through sotr_treasury_charge,
  -- which never takes more than half the treasury in one turn.
  -- 0.8.8: a realm's trade never brings in more than twice the engine's own
  -- trade income for it. The world's market is mostly the player's estates in
  -- the first turns (Sicily sold 43% of the world's exports on turn 2), so
  -- the world factor alone still paid it about seven times the engine's.
  local change = t.delta + t.landtax
  local base = t.engine
  if (t.mod or 0) ~= 0 then base = t.engine / (1 + t.mod / 100) end   -- the top-bar adjustment in force when it was read
  local most = math.floor((SOTR_TRADE_CAP or 2) * math.max(0, base)) - t.engine
  if change > most then t.capped = change; change = most end
  local okc, applied = pcall(sotr_treasury_charge, faction_name, change)
  if not okc and not SOTR_TRADE_PAY_FAILED then
    SOTR_TRADE_PAY_FAILED = true
    sotr_goods_log("trade: treasury change failed: " .. tostring(applied))
  end
  t.change = change
  t.applied = okc and applied or 0
  return t
end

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

-- A good's class, from the agreed demand per tier.
local SOTR_CLASSES = {{4, "Staples"}, {3, "Everyday goods"}, {2, "Fine goods"}, {1, "Luxuries"}, {0, "Other goods"}}
local function sotr_class(good)
  local b = SOTR_GOODS_BASKET and SOTR_GOODS_BASKET[good]
  local r = b and b.rate or 0
  if r >= 4 then return 4 elseif r >= 3 then return 3 elseif r >= 2 then return 2 elseif r >= 1 then return 1 end
  return 0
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
SOTR_MARKET_TIP = "Market||Goods, prices and trade of the realm."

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
    local okg, group = pcall(function() return UIComponent(own:Parent()) end)
    if okg and group then
      local seen, visible, hidden = {}, {}, {}
      local ox, oy = own:Position()
      local ow = own:Bounds()
      for i = 0, group:ChildCount() - 1 do
        local c = UIComponent(group:Find(i))
        local id = tostring(c:Id())
        local x, y = c:Position()
        table.insert(seen, string.format("%s%s@%d,%d", id, c:Visible() and "" or "(hidden)", x, y))
        if id ~= "SotR_Market_Button" then
          if c:Visible() then table.insert(visible, x) else table.insert(hidden, x) end
        end
      end
      local function taken(x)
        for _, v in ipairs(visible) do if math.abs(v - x) < ow / 2 then return true end end
        return false
      end
      local target, first = nil, nil
      for _, v in ipairs(visible) do if not first or v < first then first = v end end
      table.sort(hidden)
      for _, x in ipairs(hidden) do
        if not taken(x) and first and x > first then target = x; break end
      end
      if not target then
        local right, step = nil, nil
        table.sort(visible)
        for k = 2, #visible do
          local gap = visible[k] - visible[k - 1]
          if gap > 0 and (not step or gap < step) then step = gap end
        end
        right = visible[#visible] or ox
        target = right + (step or ow)
      end
      sotr_move(own, target, oy)
      sotr_market_log("button bar: " .. table.concat(seen, " ") .. "; market button moved to " .. target .. "," .. oy)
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

function sotr_market_tooltip(good, d)
  local h = {}
  for _, v in ipairs(sotr_market_history(good)) do table.insert(h, string.format("%.1f", v)) end
  local lines = {SOTR_GOODS_NAMES[good] or good,
    string.format("World supply %d, world demand %d", SOTR_GOODS_SUPPLY[good] or 0, SOTR_GOODS_DEMAND[good] or 0),
    string.format("Base value %.1f", SOTR_GOODS_BASE[good] or 0)}
  if d then
    table.insert(lines, string.format("Your towns use %d", math.floor(d.staples[good] or 0)))
    table.insert(lines, string.format("Exported %d, imported %d", math.floor((d.exp or {})[good] or 0), math.floor(d.imp[good] or 0)))
  end
  table.insert(lines, "Prices, oldest first: " .. (#h > 0 and table.concat(h, ", ") or "none yet"))
  if SOTR_GOODS_BONUS_TEXT[good] then
    table.insert(lines, "Surplus bonus from " .. SOTR_SURPLUS_SMALL .. ", larger from " .. SOTR_SURPLUS_LARGE .. ": " .. SOTR_GOODS_BONUS_TEXT[good])
  end
  return table.concat(lines, "\n")
end

local function sotr_pct(a, b) return string.format("%+d%%", math.floor((a / b - 1) * 100 + 0.5)) end

-- Goods tab: the realm's goods on the left, a summary on the parchment.
local function sotr_market_fill_goods(panel, parchment, faction_name, d)
  local view = UIComponent(panel:Find("SotR_Market_Goods"))
  local side = UIComponent(panel:Find("SotR_Market_Summary"))
  view:DestroyChildren(); side:DestroyChildren()
  local qx, qy = parchment:Position()
  local qw, qh = parchment:Bounds()
  local px = panel:Position()
  local x0, y = qx + 40, qy + 30
  -- the plaques at the top left: the realm and its market income
  pcall(function() UIComponent(panel:Find("tx_emperor")):SetStateText(sotr_faction_title(faction_name)) end)
  pcall(function() UIComponent(panel:Find("tx_pretender")):SetStateText(
    (d and d.trade) and string.format("Trade income: %d", d.trade.crown + d.trade.tariff) or "Market") end)
  -- the parchment's own heading and divider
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
  local heads = {good = "Good", made = "Made", used = "Used", exported = "Exported", imported = "Imported",
                 price = "Price", vsbase = "vs base", bonus = "State"}
  local head_tips = {made = "Made by the realm's own buildings this turn.",
                     used = "Used by the realm's buildings and eaten by its towns this turn.",
                     exported = "Sold abroad to other realms this turn.",
                     imported = "Bought from other realms this turn."}
  for _, col in ipairs(SOTR_MARKET_COLS) do
    sotr_plain(view, "SotR_Mkt_head_" .. col[1], heads[col[1]], x0 + col[2], y, col[3], head_tips[col[1]])
  end
  if SOTR_STYLE_OK then
    sotr_shape(view, "SotR_Mkt_head_rule", "sotr_table_rule", x0 - 2, y + 23)
  end
  if not SOTR_STYLE_OK then sotr_plain(view, "SotR_Mkt_head_rule", string.rep("_", 72), x0, y + 8, 600) end
  y = y + 30
  local goods = {}
  local shortages = {}
  for good, _ in pairs(SOTR_GOODS_BASE) do
    local penalty = SOTR_GOODS_DEFICIT[good] or SOTR_LUXURY_SHORT[good]
    local short = penalty and sotr_goods_level(d, good) < 0
    if short then table.insert(shortages, good) end
    if short or (d.prod[good] or 0) ~= 0 or (d.use[good] or 0) ~= 0 or ((d.imp or {})[good] or 0) ~= 0
       or ((d.exp or {})[good] or 0) ~= 0 then table.insert(goods, good) end
  end
  table.sort(goods, function(a, b)
    local ca, cb = sotr_class(a), sotr_class(b)
    if ca ~= cb then return ca > cb end
    return (SOTR_GOODS_NAMES[a] or a) < (SOTR_GOODS_NAMES[b] or b)
  end)
  local bottom = qy + qh - 36
  -- 0.7.8: pages, so every good can be seen (click the line at the bottom)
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
    local level = sotr_goods_level(d, good)
    if level > 0 and SOTR_GOODS_BUNDLES[good] then table.insert(active, {good, level}) end
    local c = sotr_class(good)
    if page_of[good] ~= SOTR_MKT_PAGE then
    elseif c ~= class and y + 44 <= bottom then
      class = c
      for _, k in ipairs(SOTR_CLASSES) do
        if k[1] == c then sotr_plain(view, "SotR_Mkt_class_" .. c, string.upper(k[2]), x0, y + 4, 300) end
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
      local hist = sotr_market_history(good)
      local previous = hist[#hist - 1]
      local cells = {
        good = SOTR_GOODS_NAMES[good] or good,
        made = tostring(d.prod[good] or 0),
        used = tostring(math.floor((d.use[good] or 0) + (d.staples[good] or 0))),
        exported = tostring(math.floor((d.exp or {})[good] or 0)),
        imported = tostring(math.floor((d.imp or {})[good] or 0)),
        price = string.format("%.1f", price),
        vsbase = sotr_pct(price, base),
        bonus = level == 2 and "Great" or (level == 1 and "Surplus" or (level == 0 and "Enough" or "Short")),
      }
      for _, col in ipairs(SOTR_MARKET_COLS) do
        local tip = nil
        if col[1] == "good" then tip = sotr_market_tooltip(good, d)
        elseif col[1] == "bonus" then
          tip = sotr_market_state_tip(good, level)
        end
        sotr_plain(view, "SotR_Mkt_" .. col[1] .. "_" .. good, cells[col[1]], x0 + (col[1] == "good" and 12 or 0) + col[2], y, col[3], tip)
      end
      y = y + 21
    end
  end
  if pages > 1 then
    sotr_plain(view, "SotR_Mkt_more", string.format("Page %d of %d: click here for %s", SOTR_MKT_PAGE, pages,
      SOTR_MKT_PAGE < pages and "the next goods" or "the first goods"), x0, y + 6, 420, "Shows the realm's other goods.")
  end

  -- the summary on the left parchment: its own title, then sections
  pcall(function()
    local t = UIComponent(UIComponent(panel:Find("SotR_Market_Left")):Find("tx_title"))
    t:SetVisible(true); t:SetStateText("Trade of the Realm")
  end)
  local sx, sy, sw, n = px + 110, qy + 70, qx - px - 180, 0
  local half = math.floor(sw / 2)
  local function head(text)
    if n > 0 then sy = sy + 12 end
    n = n + 1; sotr_plain(side, "SotR_Mkt_side_" .. n, string.upper(text), sx, sy, sw)
    n = n + 1; sotr_plain(side, "SotR_Mkt_side_" .. n, string.rep("_", math.floor(sw / 9)), sx, sy + 8, sw)
    sy = sy + 34
  end
  local function line(text, tip) n = n + 1; sotr_plain(side, "SotR_Mkt_side_" .. n, text, sx + 12, sy, sw - 12, tip); sy = sy + 23 end
  local function item(text, tip, col) n = n + 1; sotr_bullet(side, "SotR_Mkt_side_" .. n, text, sx + 12 + (col or 0) * half, sy, half - 16, tip) end
  local level = sotr_trade_level(faction_name)
  head("Trade tax")
  local tax_tip = "The crown's share of each sale, and the tariff on what the realm imports. Lower taxes sell more and come first with buyers; higher taxes take more of less. Takes effect at the start of your next turn."
  local step = math.floor(sw / 5)
  for i = 1, 5 do
    n = n + 1
    sotr_plain(side, "SotR_Tax_" .. i, (i == level and "> " or "") .. SOTR_TRADE_NAMES[i], sx + 12 + (i - 1) * step, sy, step - 4,
      string.format("%s: the crown takes %d%%; %d%% of normal trade volume. %s", SOTR_TRADE_NAMES[i],
        math.floor(SOTR_TRADE_RATE[i] * 100 + 0.5), math.floor(SOTR_TRADE_VOLUME[i] * 100 + 0.5), tax_tip))
  end
  sy = sy + 23
  line(string.format("%d%% of each sale to the crown, %d%% of normal volume",
    math.floor(SOTR_TRADE_RATE[level] * 100 + 0.5), math.floor(SOTR_TRADE_VOLUME[level] * 100 + 0.5)), tax_tip)
  local last = d.trade or SOTR_TRADE_LAST
  if last and SOTR_TRADE_VOLUME[last.level] then
    -- what last turn's trade would have given at the chosen level
    local expect, sales = sotr_trade_expect(last, level)
    local crown = math.floor(expect + 0.5)
    line(string.format("Next turn, about %d to the crown (%d last turn); merchants about %d",
      crown, last.crown + last.tariff, math.floor(sales * (1 - SOTR_TRADE_RATE[level]) + 0.5)),
      "An estimate from last turn's trade at the chosen level, before buyers react: a lower tax also puts your goods first with buyers, so it can sell more than this.")
  end
  sy = sy + 10
  head("Trade this turn")
  local t = d.trade or SOTR_TRADE_LAST
  if t then
    line(string.format("Exports sold:  %d", t.sales), "The goods the realm's partners bought from it, at market prices.")
    line(string.format("Crown's share:  %d     Merchants' share:  %d", t.crown, t.merchants),
      "The crown's share goes to the treasury. The merchants' share stays in the economy as wealth from trade goods in the regions that made the goods; the land tax collects part of it.")
    line(string.format("Imports bought:  %d     Tariffs:  %d", t.bill, t.tariff),
      "The regions pay for what the realm imports, out of their wealth; the crown collects the tariff.")
    if t.landtax then
      line(string.format("Merchants' trade, net of imports:  %d;  land tax %d%%:  %+d", t.net or 0,
        math.floor((t.share or 0) * 100 + 0.5), t.landtax),
        "The merchants' share of exports, less what the realm's regions pay for imports, taxed at the land tax: the game does not count wealth set on a region by the script, so the tax is paid to the treasury directly.")
    end
    line(string.format("Trade income to the treasury:  %d", t.crown + t.tariff),
      string.format("Replaces the engine's own trade income (%d this turn), which is taken back.", t.engine))
    if t.applied then
      line(string.format("Net change to the treasury from trade:  %+d", t.applied),
        "The engine's trade income taken back, the crown's share and tariffs paid, and the land tax on the merchants' trade. A charge never takes more than half the treasury in one turn.")
    end
  else
    line("Worked out at the start of your next turn.")
  end
  sy = sy + 10
  local c = d.coin
  local coin_tip = "Coin is struck from the gold, silver and copper the realm has (more with mints), comes in from what it sells abroad and goes out on what it buys; a tenth wears away each turn. Against the value of the realm's goods that gives a price level, compared with the world's middle realm. Every realm starts at its ordinary circulation. Twice the middle or more: high inflation, +10% building and unit costs. Half or less: high deflation, -10% commerce wealth."
  if c then
    local names = {inflation = "High inflation", balanced = "Balanced", deflation = "High deflation"}
    head("Coinage: " .. (names[c.state] or "Balanced"))
    line(string.format("Price level %.2f times the world's middle realm", c.ratio or 1), coin_tip)
    line(string.format("Coin struck %d, trade %s%d; %s ordinary circulation %d", math.floor(c.struck + 0.5), c.net >= 0 and "+" or "",
      math.floor(c.net + 0.5), c.stock >= 0 and "above" or "below", math.floor(math.abs(c.stock) + 0.5)), coin_tip)
    sy = sy + 10
  end
  if d.town then
    head(string.format("Town wealth: %d", d.town.stock))
    line(string.format("%+d this turn; land tax %d%% pays %d to the treasury", d.town.growth,
      math.floor((d.town.share or 0) * 100 + 0.5), d.town.paid or 0),
      "Town wealth is taxed each turn at the land tax (lowest 15%, low 25%, normal 35%, high 45%, highest 55%) and paid to the treasury directly; the game does not count wealth set on a region by the script, so it does not appear in the region's wealth breakdown.")
    line("It grows with the towns' buildings; high land tax shrinks it",
      "Each town keeps a stock of wealth, taxed each turn at the land tax and paid to the treasury. It grows by what the town's buildings add (shown on each building as \"Town wealth: +N a turn\") and with the land tax (the finance screen's tax level): lowest +1, low -2, normal -4, high -8, highest -16 a town. Towns under siege, raided or blockaded do not grow. Occupying a town takes 10%, sacking half, razing all. Towns buy goods with it: a town with 250 town wealth buys its full share of staples (a quarter even with none), 500 its everyday goods, 1000 its fine goods, 2000 its luxuries; less wealth, proportionally less.")
    sy = sy + 10
  end
  local sl = SOTR_SLAVES_LAST and SOTR_SLAVES_LAST[faction_name]
  if sl and (sl.total > 0 or sl.markets > 0) then
    local slave_tip = "Slaves are a sixth class beside MK1212's five. They do not grow on their own: slave markets bring them in (100 a turn per tier), spread evenly over the realm's regions; buying the slaves good brings 10 per unit, selling takes 10 away; they decline by 0.05% a turn, less on sugar plantations. Where they are 5%, 10%, 20% or 35% of a region's people, farm and herding wealth rises by 5% to 20%; at 35% public order falls by 2."
    head(string.format("Slaves: %d", sl.total))
    line(string.format("%d slave markets bring %d a turn; trade %s%d", sl.markets, sl.inflow, sl.traded >= 0 and "+" or "",
      math.floor(sl.traded)), slave_tip)
    sy = sy + 10
  end
  if d.merchants and #d.merchants > 0 then
    local merchant_tip = "Merchants are your champions, recruited at markets, bazaars and trade ports. A merchant set to Trade Mission in a trading partner's capital holds a trade mission: your realm buys that partner's spare goods before anyone else. A merchant in the capital of a realm you do not trade with opens a caravan contract through a partner you both trade with. At war, or with no partner in common, he does nothing. Trade nodes, marked on the map at its edges, each trade one good from the lands beyond: a merchant who reaches one (within 20) buys its goods each turn, shared with any other merchants there, at half the world price. Gold of the Sudan, Saharan salt, the Fezzan slave road, Nubian gold, Ivory of Abyssinia, Zanj coast ivory, Zanj slaves, Socotra incense, Malabar pepper, Gujarat cotton, the Silk Road, Steppe horses, the Fur road, Volga wax and honey. A merchant elsewhere shows how far he is from the nearest node."
    local shown, elsewhere = 0, 0
    head(string.format("Merchants (%d)", #d.merchants))
    for _, m in ipairs(d.merchants) do
      local where = m.target and (sotr_region_title(m.region) .. " (" .. sotr_faction_title(m.target) .. ")") or nil
      local text = nil
      if m.kind == "node" then
        local nd = SOTR_NODE_BY_KEY[m.node]
        local gl = {}
        for good, _ in pairs(nd and nd.goods or {}) do table.insert(gl, SOTR_GOODS_NAMES[good] or good) end
        table.sort(gl)
        text = (nd and nd.name or m.node) .. ": buying " .. table.concat(gl, ", ")
      elseif m.kind == "mission" then text = where .. ": trade mission"
      elseif m.kind == "contract" then text = where .. ": caravan contract through " .. sotr_faction_title(m.via)
      elseif m.kind == "no_route" then text = where .. ": no partner in common"
      elseif m.kind == "war" then text = where .. ": at war"
      elseif m.kind == "no_stance" then text = where .. ": choose Trade Mission"
      else
        local nd = m.near and SOTR_NODE_BY_KEY[m.near]
        local here = m.region and sotr_region_title(m.region) or "At sea or in the wilds"
        text = here .. (nd and string.format(": %d from %s", math.floor((m.dist or 0) - SOTR_NODE_REACH + 0.5), nd.name) or "")
      end
      if sy > qy + qh - 120 then line(string.format("and %d more", #d.merchants - shown), merchant_tip); break end
      line(text, merchant_tip); shown = shown + 1
    end
    sy = sy + 10
  end
  local cut_list = {}
  for r, info in pairs(d.cut or {}) do table.insert(cut_list, {sotr_region_title(r), info}) end
  table.sort(cut_list, function(a, b) return a[1] < b[1] end)
  local supply_tip = "A province's goods reach the realm only while its link holds. The link is cut while its settlement is under siege, an enemy army raids the region, or its port is blockaded; its production is lost to the realm until the link is restored."
  if #cut_list > 0 then
    head(string.format("Supply lines: %d cut", #cut_list))
    for i, c in ipairs(cut_list) do
      if i > 3 then line(string.format("and %d more", #cut_list - 3), supply_tip); break end
      local lost = {}
      for good, n in pairs(c[2].goods) do table.insert(lost, string.format("%s %d", SOTR_GOODS_NAMES[good] or good, n)) end
      table.sort(lost)
      line(string.format("%s, %s: %s lost", c[1], c[2].why, #lost > 0 and table.concat(lost, ", ") or "nothing"), supply_tip)
    end
    sy = sy + 10
  end
  table.sort(active, function(a, b) return (SOTR_GOODS_NAMES[a[1]] or a[1]) < (SOTR_GOODS_NAMES[b[1]] or b[1]) end)
  head(string.format("Surplus bonuses (%d)", #active))
  for i, a in ipairs(active) do
    if sy > qy + qh - 30 then line(string.format("and %d more: see the State column", #active - i + 1)); break end
    item((SOTR_GOODS_NAMES[a[1]] or a[1]) .. (a[2] == 2 and " (great)" or ""), SOTR_GOODS_BONUS_TEXT[a[1]], (i - 1) % 2)
    if i % 2 == 0 or i == #active then sy = sy + 23 end
  end
  sy = sy + 14
  table.sort(shortages, function(a, b) return (SOTR_GOODS_NAMES[a] or a) < (SOTR_GOODS_NAMES[b] or b) end)
  if sy < qy + qh - 90 then
    head(string.format("Shortages (%d)", #shortages))
    for i, good in ipairs(shortages) do
      if sy > qy + qh - 50 then line("and more: hover a good's State"); break end
      item(SOTR_GOODS_NAMES[good] or good, sotr_market_state_tip(good, -1), (i - 1) % 2)
      if i % 2 == 0 or i == #shortages then sy = sy + 23 end
    end
  end
end

-- What a good's state means for the realm, for the State column's tooltip.
function sotr_market_state_tip(good, level)
  local lines = {}
  if level == 2 then table.insert(lines, "Great surplus: 100 or more beyond the realm's need, after imports.")
  elseif level == 1 then table.insert(lines, "Surplus: 20 or more beyond the realm's need, after imports.")
  elseif level == 0 then table.insert(lines, "Enough: the realm's need is covered, after imports.")
  else table.insert(lines, "Short: production and imports fall short of the realm's need (its buildings and towns).") end
  if SOTR_GOODS_BONUS_TEXT[good] then
    table.insert(lines, (level > 0 and "Bonus, active: " or "Bonus from a surplus: ") .. SOTR_GOODS_BONUS_TEXT[good])
  end
  if SOTR_GOODS_DEFICIT_TEXT[good] then
    table.insert(lines, (level < 0 and "Penalty, active: " or "Penalty when short: ") .. SOTR_GOODS_DEFICIT_TEXT[good])
  elseif SOTR_LUXURY_SHORT[good] then
    table.insert(lines, (level < 0 and "Penalty, active: " or "Penalty when short: ")
      .. "-1% commerce wealth for each luxury the realm lacks, at most -5% in all")
  end
  return table.concat(lines, "\n")
end

-- Prices tab, like Rome's faction overview: a chart over time for one good,
-- chosen from the list on the right. Price on top (dots, base value marked),
-- world supply and demand below (o and x), then the main producers.
local function sotr_market_fill_prices(panel, parchment, d)
  local view = UIComponent(panel:Find("SotR_Market_Prices"))
  view:DestroyChildren()
  local qx, qy = parchment:Position()
  local qw, qh = parchment:Bounds()
  local px = panel:Position()
  local goods = {}
  for good, _ in pairs(SOTR_GOODS_BASE) do table.insert(goods, good) end
  table.sort(goods, function(a, b) return (SOTR_GOODS_NAMES[a] or a) < (SOTR_GOODS_NAMES[b] or b) end)
  if not SOTR_MARKET_GOOD or not SOTR_GOODS_BASE[SOTR_MARKET_GOOD] then
    local best, value = goods[1], -1
    for _, good in ipairs(goods) do
      local v = d and (d.prod[good] or 0) * (SOTR_PRICE[good] or SOTR_GOODS_BASE[good]) or 0
      if v > value then best, value = good, v end
    end
    SOTR_MARKET_GOOD = best
  end
  local good = SOTR_MARKET_GOOD
  local name = SOTR_GOODS_NAMES[good] or good
  local base = SOTR_GOODS_BASE[good]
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
    sotr_plain(view, "SotR_Pick_" .. g, label, lx + col * col_w, ly + 34 + row * 24, col_w - 10, sotr_market_tooltip(g, d))
  end
  sotr_plain(view, "SotR_Pr_listkey", "* the realm's own goods", lx, ly + 44 + per_col * 24, col_w * 2)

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
  for k, v in ipairs(hist) do
    sotr_dot(view, "SotR_Pr_p" .. k, xat(k), yp(v), string.format("%d turns ago: %.1f", n - k, v))
    if k > 1 then
      local x1, y1, x2, y2 = xat(k - 1), yp(hist[k - 1]), xat(k), yp(v)
      for j = 1, 2 do
        sotr_plain(view, "SotR_Pr_j" .. k .. "_" .. j, ".", math.floor(x1 + (x2 - x1) * j / 3) - 3, math.floor(y1 + (y2 - y1) * j / 3) - 16, 10)
      end
    end
  end

  -- supply and demand chart
  local sup, dem = sotr_hist(SOTR_SUPPLY_HIST, good), sotr_hist(SOTR_DEMAND_HIST, good)
  local top2, h2 = top1 + h1 + 70, 200
  local most = 1
  for _, v in ipairs(sup) do if v > most then most = v end end
  for _, v in ipairs(dem) do if v > most then most = v end end
  local function yq(v) return math.floor(top2 + h2 - v / most * h2 + 0.5) end
  sotr_plain(view, "SotR_Pr_sdhead", string.format("World supply (o) and demand (x): now %d and %d",
    (SOTR_GOODS_SUPPLY or {})[good] or 0, (SOTR_GOODS_DEMAND or {})[good] or 0), px + 100, top2 - 40, w + 50)
  sotr_plain(view, "SotR_Pr_q1", tostring(most), px + 90, yq(most) - 11, 55)
  sotr_plain(view, "SotR_Pr_q2", "0", px + 90, yq(0) - 11, 55)
  local ns, nd = #sup, #dem
  for k, v in ipairs(sup) do
    sotr_plain(view, "SotR_Pr_s" .. k, "o", math.floor(x0 + (SOTR_HIST_LEN - ns + k - 1) * step) - 5, yq(v) - 12, 14,
      string.format("%d turns ago: supply %d", ns - k, v))
  end
  for k, v in ipairs(dem) do
    sotr_plain(view, "SotR_Pr_d" .. k, "x", math.floor(x0 + (SOTR_HIST_LEN - nd + k - 1) * step) - 5, yq(v) - 12, 14,
      string.format("%d turns ago: demand %d", nd - k, v))
  end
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
    elseif string.sub(s, 1, 9) == "SotR_Tax_" then
      local level = tonumber(string.sub(s, 10))
      if level and SOTR_TRADE_RATE[level] then
        SOTR_TRADE_TAX[cm:get_local_faction()] = level
        sotr_market_log("trade tax set to " .. SOTR_TRADE_NAMES[level])
        pcall(sotr_trade_mod_apply, cm:get_local_faction())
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
    if string.sub(id, 1, 18) == "sotr_bundle_goods_" or string.sub(id, 1, 22) == "sotr_bundle_trade_mod_" then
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
SOTR_EST_INCOME = {}              -- faction -> {wealth, paid, share} last turn (not saved)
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

function sotr_est_muslim(faction)
  local ok, rel = pcall(function() return faction:state_religion() end)
  return ok and SOTR_GOODS_MUSLIM ~= nil and SOTR_GOODS_MUSLIM[rel] ~= nil
end

function sotr_est_allowed(key, region_name, faction, slot_type)
  local c = SOTR_EST_CHAINS[key]
  if not c or c.slot ~= slot_type then return false end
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
    -- and works until the branch is finished
    if (s.t or 0) > 0 then s.nc = key else s.c = key end
  end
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
SOTR_EST_SOUNDS = {}   -- build = "<sound name>", demolish = "<sound name>"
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

-- 0.8.10: building moves on once a round, at its start, for every realm, so a
-- finished estate's goods and effects count from the turn it is finished
-- (0.8.0 to 0.8.9 finished it at its owner's turn, after the round's goods
-- had been worked out, so its goods came a turn late). An order counts from
-- the round after it is placed.
SOTR_EST_ROUND_DONE = SOTR_EST_ROUND_DONE or -1
SOTR_EST_DONE = {}   -- faction -> estates finished this round (for the log)

function SotR_Estates_Round()
  local okr, round = pcall(function() return cm:model():turn_number() end)
  if not okr or round == SOTR_EST_ROUND_DONE then return end
  SOTR_EST_ROUND_DONE = round
  SOTR_EST_DONE = {}
  local rm = cm:model():world():region_manager()
  for rname, slots in pairs(SOTR_EST) do
    local changed = false
    for idx, s in pairs(slots) do
      if (s.b or 0) > 0 and (s.r or -1) < round then
        s.n = (s.n or 1) - 1
        if s.n <= 0 then
          if s.nc then s.c, s.nc = s.nc, nil end
          s.t, s.b, s.n, s.p = s.b, 0, 0, 0
          changed = true
          local c = SOTR_EST_CHAINS[s.c]
          pcall(function()
            local owner = rm:region_by_key(rname):owning_faction():name()
            SOTR_EST_DONE[owner] = SOTR_EST_DONE[owner] or {}
            table.insert(SOTR_EST_DONE[owner], sotr_est_cname(c, s.t) .. " " .. SOTR_EST_ROMAN[s.t] .. " (" .. (c.tiers[s.t] or "") .. ") in " .. sotr_region_title(rname))
          end)
        end
      end
    end
    if changed then pcall(sotr_est_apply, rname) end
  end
  pcall(SotR_Trace, "estates: building moved on for round " .. tostring(round))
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
  if not s or (s.b or 0) == 0 then return end
  if (s.p or 0) > 0 then sotr_treasury_add(faction_name, s.p) end
  s.b, s.n, s.p, s.nc = 0, 0, 0, nil
  if (s.t or 0) == 0 then SOTR_EST[region_name][idx] = nil end
end

function sotr_est_demolish(region_name, idx)
  local slots = SOTR_EST[region_name]
  if slots then slots[idx] = nil end
  sotr_est_apply(region_name)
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
      if kind == want and not slots[idx] then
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
        if sotr_est_allowed(k, region_name, faction, layout[idx]) and sotr_est_tech_ok(faction, k, s.t + 1) then table.insert(choices, k) end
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

-- Each faction's turn: building moves on, bundles are set, wealth is paid.
function SotR_Estates_Turn(faction)
  local fname = faction:name()
  pcall(SotR_Trace, "estates turn: " .. fname)
  local okround, round_err = pcall(SotR_Estates_Round)
  if not okround then sotr_est_log("building could not move on: " .. tostring(round_err)) end
  if fname == "rebels" then return end
  local okh, human = pcall(function() return faction:is_human() end)
  human = okh and human
  if human then SOTR_EST_UI_LIVE = true end
  local okscan, scan_err = pcall(sotr_est_scan_raids)
  if not okscan then sotr_est_log("raid check failed: " .. tostring(scan_err)) end
  local regions = faction:region_list()
  local wealth, done, damaged, raided = 0, SOTR_EST_DONE[fname] or {}, {}, {}
  for i = 0, regions:num_items() - 1 do
    local rname = regions:item_at(i):name()
    if SOTR_EST_RAIDED[rname] then
      table.insert(raided, sotr_region_title(rname) .. " (by " .. tostring(SOTR_EST_RAIDED[rname]) .. ")")
      local intact = {}
      for idx, s in pairs(SOTR_EST[rname] or {}) do
        if (s.t or 0) > 0 and (s.x or 0) == 0 then table.insert(intact, idx) end
      end
      for k = 1, math.min(SOTR_EST_RAID_DAMAGE, #intact) do
        local pick = table.remove(intact, sotr_est_random(#intact))
        local s = SOTR_EST[rname][pick]
        s.x = 1
        local c = SOTR_EST_CHAINS[s.c]
        table.insert(damaged, (c and c.name or s.c) .. " in " .. sotr_region_title(rname))
      end
    end
    local factor = SOTR_EST_RAIDED[rname] and SOTR_EST_RAID_OUTPUT or 1
    for idx, s in pairs(SOTR_EST[rname] or {}) do
      local c = SOTR_EST_CHAINS[s.c]
      if c and (s.t or 0) > 0 and (s.x or 0) == 0 then wealth = wealth + math.floor((c.wealth[s.t] or 0) * factor) end
    end
    pcall(sotr_est_apply, rname)
  end
  local share = sotr_land_share(fname)
  local paid = math.floor(wealth * share)
  if paid > 0 then sotr_treasury_add(fname, paid) end
  SOTR_EST_INCOME[fname] = {wealth = wealth, paid = paid, share = share}
  if human then
    sotr_est_log(string.format("%s: estates make %d wealth; the land tax takes %d%%, %d to the treasury%s%s", fname, wealth,
      math.floor(share * 100 + 0.5), paid, #done > 0 and ("; finished: " .. table.concat(done, ", ")) or "",
      #damaged > 0 and ("; damaged by raiders: " .. table.concat(damaged, ", ")) or ""))
    if #raided > 0 then sotr_est_log(fname .. ": provinces being raided (estates make half): " .. table.concat(raided, ", ")) end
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
end

cm:register_saving_game_callback(
  function(context)
    local out = {}
    for r, slots in pairs(SOTR_EST) do
      local parts = {}
      for i, s in pairs(slots) do
        if s.c then table.insert(parts, string.format("%d:%s:%d:%d:%d:%d:%d:%s:%d:%d:%s", i, s.c, s.t or 0, s.b or 0, s.n or 0, s.p or 0,
          s.d or 0, s.f or "-", s.x or 0, s.r or 0, s.nc or "-")) end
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
                                   nc = (f[11] and f[11] ~= "-" and SOTR_EST_CHAINS[f[11]]) and f[11] or nil}
        end
      end
      SOTR_EST[r] = slots
    end
    sotr_gw_unpack(cm:load_value("SOTR_ESTATES_ON", "", context), SOTR_EST_ON, false)
    if tonumber(cm:load_value("SOTR_ESTATES_CONVERTED", 0, context)) == 1 then SOTR_EST_CONVERTED = 1 end
    SOTR_EST_ROUND_DONE = tonumber(cm:load_value("SOTR_ESTATES_ROUND", -1, context)) or -1
  end
)

-- ---------------------------------------------------------------------------
-- ---------------------------------------------------------------------------
-- The Province strip (0.8.11): a panel of the settlement panel's own size and
-- skin, resting above it. The game's stone bar and parchment, the province's
-- name on a plate, and the ten estates as cards of the settlement's size in
-- two rows of five on the right, each with its tier numeral. Clicking a card
-- opens the choices above it, as the settlement's build menu does: picture
-- cards, with the cost and effects in their tooltips. The left part shows the
-- province (its kind, what its estates pay, the town's wealth) and the chosen
-- estate with its actions. The strip opens with the settlement panel; the
-- Province button hides and shows it.
SOTR_EST_CARD_W, SOTR_EST_CARD_H = 108, 76
SOTR_EST_PITCH_X, SOTR_EST_PITCH_Y = 112, 84
SOTR_EST_STRIP_W, SOTR_EST_HEAD_H, SOTR_EST_BODY_H = 864, 85, 196
SOTR_EST_GAP = 48          -- between the strip and the settlement panel's header: the panel's name plate sits there
if SOTR_EST_AUTO == nil then SOTR_EST_AUTO = true end

function sotr_est_close()
  local p = cm:ui_root():Find("SotR_Est_Strip")
  if p then UIComponent(p):SetVisible(false) end
  SOTR_EST_OPEN = false
end

-- Where the strip goes: above the settlement panel's header. nil when the
-- panel is not open or answers no position (it is being taken down).
function sotr_est_anchor()
  local root = cm:ui_root()
  local outer = root:Find("settlement_panel")
  if not outer or not UIComponent(outer):Visible() then return nil end
  local head = root:Find("main_settlement_panel_header")
  local c = UIComponent(head or outer)
  local okp, hx, hy = pcall(function() return c:Position() end)
  local okb, hw, hh = pcall(function() return c:Bounds() end)
  if not okp or not okb or type(hx) ~= "number" or type(hy) ~= "number" or type(hw) ~= "number" then return nil end
  return {x = hx + math.floor((hw - SOTR_EST_STRIP_W) / 2), y = hy - SOTR_EST_GAP - SOTR_EST_HEAD_H - SOTR_EST_BODY_H,
          hx = hx, hy = hy, hw = hw, hh = hh, outer = UIComponent(outer)}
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
  return g
end

-- 0.8.1 to 0.8.6: the province's slots and choices are picture cards: small
-- interface layouts of our own showing copies of MK1212's building art. Each
-- redraw gives its pieces new names (the game can keep a destroyed piece
-- answering clicks for a moment), and the card texts take no clicks.
SOTR_EST_ART_OK = true
SOTR_EST_GEN = 0

function sotr_est_id(base) return base .. "#" .. SOTR_EST_GEN end

function sotr_est_art(parent, id, layout, x, y, tip, w, h)
  if not SOTR_EST_ART_OK or not layout then return nil end
  local ok, c = pcall(function()
    parent:CreateComponent(id, "UI/new/" .. layout)
    local c = UIComponent(parent:Find(id))
    sotr_move(c, x, y)
    if w and h then pcall(function() c:Resize(w, h) end) end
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

SOTR_EST_GEN = SOTR_EST_GEN or 0

-- Light text on the game's dark pieces (the settlement's own name plate text).
function sotr_est_light(parent, id, text, x, y, w, tip)
  local ok, c = pcall(function()
    parent:CreateComponent(id, "UI/campaign ui/city_info_bar_horde")
    local c = UIComponent(parent:Find(id))
    for _, part in ipairs({"mon_frame", "mon_24", "diplomatic_relations_fill"}) do
      pcall(function() UIComponent(c:Find(part)):SetVisible(false) end)
    end
    sotr_move(c, x, y)
    pcall(function() c:Resize(w, 22) end)
    UIComponent(c:Find("dy_name")):SetStateText(text)
    if tip then pcall(function() c:SetTooltipText(tip) end) else pcall(function() c:SetInteractive(false) end) end
    return c
  end)
  if not ok then return sotr_est_label(parent, id, text, x, y, w, tip) end
  return c
end

function sotr_est_create()
  local root = cm:ui_root()
  if root:Find("SotR_Est_Strip") then return end
  root:CreateComponent("SotR_Est_Strip", "UI/campaign ui/script_dummy")
  local strip = UIComponent(root:Find("SotR_Est_Strip"))
  strip:CreateComponent("SotR_Est_Skin", "UI/campaign ui/script_dummy")
  strip:CreateComponent("SotR_Est_Side", "UI/campaign ui/script_dummy")
  strip:CreateComponent("SotR_Est_View", "UI/campaign ui/script_dummy")
  strip:SetVisible(false)
  sotr_est_log("strip built")
end

-- The strip draws under the settlement panel's own menus (the build menu
-- opens over the same ground): its priority is set just below the panel's.
SOTR_EST_PRIO_OK = nil
function sotr_est_priority(strip, outer)
  if SOTR_EST_PRIO_OK == false then return end
  local ok, err = pcall(function()
    local p = outer:Priority()
    if type(p) ~= "number" then error("no priority") end
    strip:PropagatePriority(p - 1)
  end)
  if SOTR_EST_PRIO_OK == nil then
    SOTR_EST_PRIO_OK = ok
    sotr_est_log(ok and "strip drawn under the settlement panel's menus" or ("strip priority not set: " .. tostring(err)))
  end
end

function sotr_est_status(s)
  if not s then return "" end
  if (s.x or 0) > 0 then return "Damaged" end
  if (s.b or 0) > 0 then
    return string.format("%s in %d turn%s", SOTR_EST_ROMAN[s.b], s.n or 1, (s.n or 1) == 1 and "" or "s")
  end
  return ""
end

-- One card: its frame in the slot's colour, the picture (dimmed while it is
-- being built), the tier's numeral. Returns the picture.
function sotr_est_card(parent, id, x, y, frame, pic, tier, tip, dim)
  sotr_est_art(parent, sotr_est_id("SotR_Est_F" .. id), frame, x - 3, y - 3)
  local c = sotr_est_art(parent, sotr_est_id("SotR_Est_P" .. id), pic, x, y, tip)
  if c and dim then pcall(function() c:SetOpacity(150) end) end
  if tier and tier > 0 and tier <= 5 then
    sotr_est_art(parent, sotr_est_id("SotR_Est_N" .. id), "sotr_skin_num" .. tier, x + 3, y + SOTR_EST_CARD_H - 30, tip)
  end
  return c
end

SOTR_EST_OPT_IDS = {}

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
  local BY = Y + SOTR_EST_HEAD_H
  local title = sotr_region_title(rname)
  local inc = SOTR_EST_INCOME[oname]
  local layout = sotr_est_layout(rname)
  local slots = SOTR_EST[rname] or {}
  local sel = SOTR_EST_SEL and layout[SOTR_EST_SEL] and SOTR_EST_SEL or nil
  local sel_slot = sel and slots[sel]
  local sel_chain = sel_slot and SOTR_EST_CHAINS[sel_slot.c]
  local money = sotr_est_treasury(me)
  -- the skin: parchment under a stone bar, the name on a plate over the bar
  for i = 0, 3 do
    sotr_est_art(skin, sotr_est_id("SotR_Est_parch" .. i), "sotr_skin_parch", X + math.min(i * 260, SOTR_EST_STRIP_W - 260), Y + 11)
  end
  sotr_est_art(skin, sotr_est_id("SotR_Est_hbar"), "sotr_skin_hbar", X, Y)
  local plate_w = 360
  local plate_x = X + math.floor((SOTR_EST_STRIP_W - plate_w) / 2)
  sotr_est_art(skin, sotr_est_id("SotR_Est_plate"), "sotr_skin_plate", plate_x, Y - 24)
  sotr_est_light(skin, sotr_est_id("SotR_Est_title"), "Estates of " .. title, plate_x + 24, Y - 24 + 14, plate_w - 48)
  -- left: the province
  local info = SOTR_EST_REGIONS[rname] or {c = 0}
  local kind_text = (info.c or 0) >= 3 and "An island province" or ((info.c or 0) > 0 and "A coastal province" or "An inland province")
  local x0, y0 = X + 18, BY + 10
  local lw = 262
  if SOTR_EST_RAIDED[rname] then
    sotr_est_label(side, sotr_est_id("SotR_Est_head"), kind_text .. ", raided", x0, y0, lw,
      "Raided||The estates make half while raiders stay in the province, and are damaged each turn.")
  else
    sotr_est_label(side, sotr_est_id("SotR_Est_head"), kind_text, x0, y0, lw,
      "The province's estates||Farms, mines, crops, guilds, roads, the coast and the province's monastery: ten estates of four tiers each, beside the settlement's own buildings.")
  end
  if inc and mine then
    sotr_est_label(side, sotr_est_id("SotR_Est_sub"), string.format("The estates pay %d a turn", inc.paid), x0, y0 + 22, lw,
      string.format("Estates||The realm's estates make %d wealth a turn; the land tax pays %d of it to the treasury.", inc.wealth, inc.paid))
  elseif not mine then
    sotr_est_label(side, sotr_est_id("SotR_Est_sub"), "Held by " .. sotr_faction_title(oname), x0, y0 + 22, lw)
  end
  pcall(function()
    local built, tax = sotr_town_growth(region, oname)
    local from_estates = SotR_Estates_Town(rname)
    local stock = math.floor((SOTR_TOWN_WEALTH or {})[rname] or 0)
    sotr_est_label(side, sotr_est_id("SotR_Est_town"), string.format("Town wealth %d, %+d a turn", stock, built + tax), x0, y0 + 44, lw,
      string.format("Town wealth||The town's stock of wealth, taxed each turn at the land tax and paid to the treasury.\nSettlement buildings %+d, estates %+d, land tax %+d a turn.",
        built - from_estates, from_estates, tax))
  end)
  -- the ten estates, as cards
  local cx0, cy0 = X + SOTR_EST_STRIP_W - 5 * SOTR_EST_PITCH_X - 12, BY + 8
  local cards = {}
  for idx, kind in ipairs(layout) do
    local col, row = (idx - 1) % 5, math.floor((idx - 1) / 5)
    local x, y = cx0 + col * SOTR_EST_PITCH_X, cy0 + row * SOTR_EST_PITCH_Y
    cards[idx] = {x = x, y = y}
    local s = slots[idx]
    local c = s and SOTR_EST_CHAINS[s.c]
    local tier = s and (s.t or 0) or 0
    local bc = s and SOTR_EST_CHAINS[s.nc or s.c]
    local tip, pic, dim, num
    if c and tier > 0 then
      tip = sotr_est_cname(c, tier) .. " " .. SOTR_EST_ROMAN[tier] .. ": " .. c.tiers[tier] .. "||" .. sotr_est_tier_text(c, tier)
      if (s.x or 0) > 0 then tip = tip .. "\n\nDamaged by raiders: makes nothing until repaired." end
      if (s.b or 0) > 0 and bc then
        tip = tip .. string.format("\n\nBuilding %s %s (%s): %d turn%s left.", sotr_est_cname(bc, s.b), SOTR_EST_ROMAN[s.b], bc.tiers[s.b],
          s.n or 1, (s.n or 1) == 1 and "" or "s")
      end
      pic = "sotr_estsm_" .. ((SOTR_EST_ICONS[s.c] or {})[tier] or "")
      num = tier
    elseif c then
      tip = sotr_est_cname(c, s.b) .. " " .. SOTR_EST_ROMAN[s.b] .. ": " .. c.tiers[s.b] .. "||" .. string.format("Being built: %d turn%s left.", s.n or 1, (s.n or 1) == 1 and "" or "s")
      pic = "sotr_estsm_" .. ((SOTR_EST_ICONS[s.c] or {})[s.b] or "")
      dim = true
      num = s.b
    else
      tip = SOTR_EST_SLOT_NAMES[kind] .. "||An empty " .. string.lower(SOTR_EST_SLOT_NAMES[kind]) .. " slot. Click to see what can be built here."
      pic = "sotr_est_cempty"
    end
    local frame = (sel == idx) and "sotr_est_cframe_sel" or (s and (s.x or 0) > 0 and "sotr_est_cframe_damaged") or ("sotr_est_cframe_" .. kind)
    if sel == idx then
      sotr_est_art(side, sotr_est_id("SotR_Est_F" .. idx), frame, x - 5, y - 5)
      local p = sotr_est_art(side, sotr_est_id("SotR_Est_P" .. idx), pic, x, y, tip)
      if p and dim then pcall(function() p:SetOpacity(150) end) end
      if num then sotr_est_art(side, sotr_est_id("SotR_Est_N" .. idx), "sotr_skin_num" .. num, x + 3, y + SOTR_EST_CARD_H - 30, tip) end
    else
      sotr_est_card(side, tostring(idx), x, y, frame, pic, num, tip, dim)
    end
    if not c then sotr_est_art(side, sotr_est_id("SotR_Est_Z" .. idx), "sotr_est_plus", x + 32, y + 16) end
  end
  -- left, below the province: the chosen estate and its actions
  local sy = y0 + 74
  if not sel then
    sotr_est_label(side, sotr_est_id("SotR_Est_hint"), mine and "Pick an estate to build, upgrade or repair it." or "", x0, sy + 4, lw)
    return
  end
  local kind = layout[sel]
  local s, c = sel_slot, sel_chain
  local tier = s and (s.t or 0) or 0
  local ix, iy = x0, sy
  local tx, tw = x0 + SOTR_EST_CARD_W + 12, lw - SOTR_EST_CARD_W - 12
  if c then
    local pic = "sotr_estsm_" .. ((SOTR_EST_ICONS[s.c] or {})[tier > 0 and tier or s.b] or "")
    sotr_est_art(view, sotr_est_id("SotR_Est_bigf"), "sotr_est_cframe_" .. kind, ix - 3, iy - 3)
    sotr_est_art(view, sotr_est_id("SotR_Est_big"), pic, ix, iy, c.text)
    local shown = tier > 0 and tier or s.b
    sotr_est_label(view, sotr_est_id("SotR_Est_dt"), sotr_est_cname(c, shown) .. " " .. SOTR_EST_ROMAN[shown], tx, iy, tw, c.text)
    sotr_est_label(view, sotr_est_id("SotR_Est_tn"), c.tiers[shown] or "", tx, iy + 22, tw, tier > 0 and sotr_est_tier_text(c, tier) or nil)
    local st = sotr_est_status(s)
    if s.nc and (s.b or 0) > 0 and SOTR_EST_CHAINS[s.nc] then
      st = string.format("> %s %s, %d turn%s", sotr_est_cname(SOTR_EST_CHAINS[s.nc], s.b, true), SOTR_EST_ROMAN[s.b], s.n or 1, (s.n or 1) == 1 and "" or "s")
    end
    if st ~= "" then sotr_est_label(view, sotr_est_id("SotR_Est_st"), st, tx, iy + 44, tw) end
    if mine then
      local ay = iy + SOTR_EST_CARD_H + 6
      if (s.b or 0) > 0 then
        sotr_est_label(view, sotr_est_id("SotR_Est_C"), string.format("> Cancel building (refund %d)", s.p or 0), ix, ay, lw, "Stop building and get the money back.")
        ay = ay + 20
      end
      if tier > 0 and (s.b or 0) == 0 then
        sotr_est_label(view, sotr_est_id("SotR_Est_X"), "> Demolish", ix, ay, lw, "Clear the slot for another estate. Nothing is refunded.")
      end
    end
  else
    sotr_est_art(view, sotr_est_id("SotR_Est_bigf"), "sotr_est_cframe_" .. kind, ix - 3, iy - 3)
    sotr_est_art(view, sotr_est_id("SotR_Est_big"), "sotr_est_cempty", ix, iy)
    sotr_est_art(view, sotr_est_id("SotR_Est_bigz"), "sotr_est_plus", ix + 32, iy + 16)
    sotr_est_label(view, sotr_est_id("SotR_Est_dt"), SOTR_EST_SLOT_NAMES[kind] .. " slot", tx, iy, tw)
    sotr_est_label(view, sotr_est_id("SotR_Est_tn"), mine and "Empty: pick a building above" or "Empty", tx, iy + 22, tw)
  end
  -- the menu above the chosen card: what can be built, as picture cards
  local options = {}
  if mine then
    if not s then
      -- MK1212's farms share one picture at tier I and branch at tier II, so
      -- a choice whose tier I picture another choice also has shows its tier
      -- II picture, as the game's own build menu shows each branch
      local keys = sotr_est_options(rname, owner, kind)
      local shared = {}
      for _, key in ipairs(keys) do
        local i1 = (SOTR_EST_ICONS[key] or {})[1]
        if i1 then shared[i1] = (shared[i1] or 0) + 1 end
      end
      for _, key in ipairs(keys) do
        local o = SOTR_EST_CHAINS[key]
        local icons = SOTR_EST_ICONS[key] or {}
        local icon = icons[1]
        if icon and (shared[icon] or 0) > 1 and icons[2] then icon = icons[2] end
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
        table.insert(options, {id = "SotR_Est_O_" .. key, icon = icon, key = key, tier = 1, locked = not sotr_est_tech_ok(owner, key, 1),
          cost = o.cost[1], turns = o.turns[1],
          tip = sotr_est_cname(o, 1) .. " I: " .. o.tiers[1] .. "||" .. o.text .. "\n" .. sotr_est_tier_text(o, 1) .. later})
      end
    elseif (s.x or 0) > 0 then
      table.insert(options, {id = "SotR_Est_R", icon = (SOTR_EST_ICONS[s.c] or {})[s.t], key = s.c, tier = s.t,
        cost = sotr_est_repair_cost(s), turns = 0, tip = "Repair||Raiders damaged this estate; it makes and gives nothing until it is repaired."})
    elseif (s.b or 0) == 0 and (s.t or 0) < SOTR_EST_TIERS then
      -- the next tier, or each branch the estate can grow into
      local t = s.t + 1
      local nexts = sotr_est_next(s.c, s.t)
      for _, key in ipairs(nexts) do
        local nc = SOTR_EST_CHAINS[key]
        if nc and sotr_est_allowed(key, rname, owner, kind) then
          local same = key == s.c and #nexts == 1
          table.insert(options, {id = same and "SotR_Est_U" or ("SotR_Est_B_" .. key), icon = (SOTR_EST_ICONS[key] or {})[t],
            locked = not sotr_est_tech_ok(owner, key, t), key = key, tier = t, cost = nc.cost[t], turns = nc.turns[t],
            tip = sotr_est_cname(nc, t) .. " " .. SOTR_EST_ROMAN[t] .. ": " .. nc.tiers[t] .. "||" .. nc.text .. "\n" .. sotr_est_tier_text(nc, t)})
        end
      end
    end
  end
  if #options == 0 then return end
  local cols = #options > 5 and 2 or 1
  local rows = math.ceil(#options / cols)
  local pw, ph = cols * SOTR_EST_PITCH_X + 8, rows * SOTR_EST_PITCH_Y + 8
  local card = cards[sel]
  local px = card.x + math.floor(SOTR_EST_CARD_W / 2) - math.floor(pw / 2)
  local py = card.y - 10 - ph
  local okw, sw = pcall(function() return root:Bounds() end)
  if okw and type(sw) == "number" and sw > 0 then px = math.max(8, math.min(px, sw - pw - 8)) end
  if py < 8 then py = 8 end
  sotr_est_art(view, sotr_est_id("SotR_Est_popf"), "sotr_est_popframe", px - 2, py - 2, nil, pw + 4, ph + 4)
  sotr_est_art(view, sotr_est_id("SotR_Est_popb"), "sotr_est_popfill", px, py, nil, pw, ph)
  for k, o in ipairs(options) do
    local col, row = (k - 1) % cols, math.floor((k - 1) / cols)
    local x, y = px + 6 + col * SOTR_EST_PITCH_X, py + 8 + row * SOTR_EST_PITCH_Y
    local afford = money >= o.cost and not o.locked
    local tip = o.tip
    if o.turns > 0 then
      tip = tip .. string.format("\n\nCost %d, %d turn%s.", o.cost, o.turns, o.turns == 1 and "" or "s")
    else
      tip = tip .. string.format("\n\nCost %d.", o.cost)
    end
    if o.locked then
      tip = tip .. "\n" .. sotr_est_tech_text(o.key, o.tier or 1)
    elseif money < o.cost then
      tip = tip .. "\nNot enough money in the treasury."
    end
    SOTR_EST_OPT_IDS[k] = o.id
    sotr_est_art(view, sotr_est_id("SotR_Est_Q" .. k), afford and "sotr_est_cframe_opt" or "sotr_est_cframe_off", x - 3, y - 3, tip)
    local p = sotr_est_art(view, sotr_est_id(o.id), o.icon and ("sotr_estsm_" .. o.icon) or "sotr_est_cempty", x, y, tip)
    if p and not afford then pcall(function() p:SetOpacity(150) end) end
    if o.tier then sotr_est_art(view, sotr_est_id("SotR_Est_QN" .. k), "sotr_skin_num" .. o.tier, x + 3, y + SOTR_EST_CARD_H - 30, tip) end
  end
end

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
  -- 0.8.11: the strip opens with the panel, and the town's wealth is written
  -- on the panel itself
  local ok, err = pcall(sotr_est_town_line, root, outer)
  if not ok then sotr_est_log("town wealth line failed: " .. tostring(err)) end
  if SOTR_EST_AUTO and REGION_SELECTED and REGION_SELECTED ~= "" then
    if not SOTR_EST_OPEN or SOTR_EST_REGION ~= REGION_SELECTED then
      sotr_est_open(REGION_SELECTED)
    else
      local okd, errd = pcall(sotr_est_draw)   -- the panel may have moved
      if not okd then sotr_est_log("draw failed: " .. tostring(errd)) end
    end
  end
  local strip = root:Find("SotR_Est_Strip")
  if strip then pcall(sotr_est_priority, UIComponent(strip), outer) end
end

-- 0.8.11: the town's wealth on the settlement panel, under its building
-- slots, where the game leaves a band of parchment free.
function sotr_est_town_line(root, outer)
  local box = root:Find("SotR_Est_TownBox")
  if not box then
    root:CreateComponent("SotR_Est_TownBox", "UI/campaign ui/script_dummy")
    box = root:Find("SotR_Est_TownBox")
  end
  box = UIComponent(box)
  box:DestroyChildren()
  local rname = REGION_SELECTED
  if not rname or rname == "" then return end
  local last
  for _, id in ipairs({"building_slot_6", "building_slot_1"}) do
    local f = root:Find(id)
    if f then
      local c = UIComponent(f)
      local okv, vis = pcall(function() return c:Visible() end)
      if okv and vis then
        local okp, x, y = pcall(function() return c:Position() end)
        local okb, w, h = pcall(function() return c:Bounds() end)
        if okp and okb and type(x) == "number" and type(h) == "number" then last = {x = x, y = y, w = w, h = h} break end
      end
    end
  end
  if not last then return end
  local region = cm:model():world():region_manager():region_by_key(rname)
  local oname = region:owning_faction():name()
  local built, tax = sotr_town_growth(region, oname)
  local from_estates = (type(SotR_Estates_Town) == "function") and SotR_Estates_Town(rname) or 0
  local stock = math.floor((SOTR_TOWN_WEALTH or {})[rname] or 0)
  local x, y = last.x, last.y + last.h + 6
  sotr_est_label(box, "SotR_Est_TownLine", string.format("Town wealth %d, %+d a turn", stock, built + tax), x, y, 5 * SOTR_EST_PITCH_X,
    string.format("Town wealth||The town's stock of wealth, taxed each turn at the land tax and paid to the treasury.\nSettlement buildings %+d, estates %+d, land tax %+d a turn.",
      built - from_estates, from_estates, tax))
  box:SetVisible(true)
end

function sotr_est_town_line_hide()
  local box = cm:ui_root():Find("SotR_Est_TownBox")
  if box then UIComponent(box):SetVisible(false) end
end

function SotR_Estates_Clicked(context)
  if type(context.string) == "string" and string.sub(context.string, 1, 5) == "SotR_" then pcall(SotR_Trace, "click " .. context.string) end
  local s = string.gsub(tostring(context.string or ""), "#%d+$", "")
  if SOTR_EST_PRIO_OK == false then
    -- the strip could not be put under the settlement panel's menus, so it
    -- steps aside while the settlement's build menu is open
    if string.match(s, "^building_slot_%d+$") then
      if SOTR_EST_OPEN then SOTR_EST_STEPPED_ASIDE = "build menu"; sotr_est_close() end
      return
    elseif SOTR_EST_STEPPED_ASIDE == "build menu" and string.sub(s, 1, 9) ~= "SotR_Est_" then
      SOTR_EST_STEPPED_ASIDE = nil
      if SOTR_EST_AUTO then pcall(function() cm:add_time_trigger("sotr_est_button", 0.3) end) end
    end
  end
  if s == "SotR_Est_Button" then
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
  local owner_ok = pcall(function() return cm:model():world():region_manager():region_by_key(rname):owning_faction():name() end)
  local owner = owner_ok and cm:model():world():region_manager():region_by_key(rname):owning_faction() or nil
  local mine = owner and owner:name() == me
  local sel = SOTR_EST_SEL
  -- a menu card's frame or numeral stands for the card
  local k = string.match(s, "^SotR_Est_QN?(%d+)$")
  if k and SOTR_EST_OPT_IDS[tonumber(k)] then s = SOTR_EST_OPT_IDS[tonumber(k)] end
  local pre = string.sub(s, 1, 10)
  local idx = string.match(s, "^SotR_Est_[PFGNZ](%d+)$")
  if idx then
    idx = tonumber(idx)
    if SOTR_EST_SEL == idx then SOTR_EST_SEL = nil else SOTR_EST_SEL = idx end
    acted = true
  elseif mine and sel and string.sub(s, 1, 11) == "SotR_Est_O_" then
    local key = string.sub(s, 12)
    local kind = sotr_est_layout(rname)[sel]
    if not (SOTR_EST[rname] or {})[sel] and sotr_est_allowed(key, rname, owner, kind) and sotr_est_tech_ok(owner, key, 1) then
      if sotr_est_start(rname, sel, key, 1, me) then
        sotr_est_log(string.format("built %s I in %s; treasury now %d", key, rname, sotr_est_treasury(me)))
        pcall(sotr_est_sound, "build")
      end
    end
    acted = true
  elseif mine and sel and s == "SotR_Est_U" then
    local slot = (SOTR_EST[rname] or {})[sel]
    if slot and (slot.b or 0) == 0 and slot.t < SOTR_EST_TIERS
       and sotr_est_allowed(slot.c, rname, owner, sotr_est_layout(rname)[sel]) and sotr_est_tech_ok(owner, slot.c, slot.t + 1) then
      if sotr_est_start(rname, sel, slot.c, slot.t + 1, me) then
        sotr_est_log(string.format("upgrading %s in %s; treasury now %d", slot.c, rname, sotr_est_treasury(me)))
        pcall(sotr_est_sound, "build")
      end
    end
    acted = true
  elseif mine and sel and string.sub(s, 1, 11) == "SotR_Est_B_" then
    -- 0.8.10: grow a built estate into one of its branches
    local key = string.sub(s, 12)
    local slot = (SOTR_EST[rname] or {})[sel]
    local ok_branch = false
    if slot and (slot.b or 0) == 0 and (slot.t or 0) > 0 and slot.t < SOTR_EST_TIERS then
      for _, k2 in ipairs(sotr_est_next(slot.c, slot.t)) do if k2 == key then ok_branch = true end end
    end
    if ok_branch and sotr_est_allowed(key, rname, owner, sotr_est_layout(rname)[sel]) and sotr_est_tech_ok(owner, key, slot.t + 1) then
      if sotr_est_start(rname, sel, key, slot.t + 1, me) then
        sotr_est_log(string.format("growing %s into %s in %s; treasury now %d", slot.c, key, rname, sotr_est_treasury(me)))
        pcall(sotr_est_sound, "build")
      end
    end
    acted = true
  elseif mine and sel and s == "SotR_Est_R" then
    if sotr_est_repair(rname, sel, me) then
      sotr_est_log(string.format("repaired an estate in %s; treasury now %d", rname, sotr_est_treasury(me)))
      pcall(sotr_est_sound, "build")
    end
    acted = true
  elseif mine and sel and s == "SotR_Est_C" then
    sotr_est_cancel(rname, sel, me)
    sotr_est_log(string.format("cancelled building in %s; treasury now %d", rname, sotr_est_treasury(me)))
    pcall(sotr_est_sound, "demolish")
    acted = true
  elseif mine and sel and s == "SotR_Est_X" then
    sotr_est_demolish(rname, sel)
    sotr_est_log("demolished an estate in " .. rname)
    pcall(sotr_est_sound, "demolish")
    acted = true
  end
  if acted then
    SOTR_EST_PENDING = true
    pcall(function() cm:add_time_trigger("sotr_est_redraw", 0.05) end)
  end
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
    pcall(function() local root = cm:ui_root(); local outer = root:Find("settlement_panel"); if outer then sotr_est_town_line(root, UIComponent(outer)) end end)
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
  elseif context.string == "sotr_init" then
    local okc, errc = pcall(sotr_est_convert_all)
    if not okc then sotr_est_log("new-campaign hand-over failed: " .. tostring(errc)) end
    local ok, err = pcall(SotR_Estates_Load)
    if not ok then sotr_est_log("load failed: " .. tostring(err)) end
  end
end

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
      elseif SOTR_EST_OPEN then
        -- another panel over the map: the strip steps aside until it closes
        SOTR_EST_STEPPED_ASIDE = context.string
        pcall(sotr_est_close)
      end
    end},
    {"PanelClosedCampaign", function(context)
      if context.string == "settlement_panel" then
        pcall(sotr_est_close)
        pcall(sotr_est_town_line_hide)
        pcall(function() local b = cm:ui_root():Find("SotR_Est_Button"); if b then UIComponent(b):SetVisible(false) end end)
      elseif SOTR_EST_STEPPED_ASIDE == context.string then
        SOTR_EST_STEPPED_ASIDE = nil
        if SOTR_EST_AUTO then pcall(function() cm:add_time_trigger("sotr_est_button", 0.2) end) end
      end
    end},
    {"SettlementSelected", function(context)
      pcall(function() cm:add_time_trigger("sotr_est_button", 0.1) end)
      pcall(function() cm:add_time_trigger("sotr_est_button", 0.6) end)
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
    {"FactionTurnEnd", function(context)
      local ok, human = pcall(function() return context:faction():is_human() end)
      if ok and human then
        pcall(SotR_Trace, "the player's turn ends")
        pcall(sotr_est_close)
        pcall(sotr_est_town_line_hide)
        SOTR_EST_UI_LIVE = false
        pcall(function() local b = cm:ui_root():Find("SotR_Est_Button"); if b then UIComponent(b):SetVisible(false) end end)
      end
    end},
  }
  for _, e in ipairs(events) do
    local ok, err = pcall(function() cm:add_listener("SotR_Estates_" .. e[1], e[1], true, e[2], true) end)
    if not ok then sotr_est_log("listener " .. e[1] .. " failed: " .. tostring(err)) end
  end
end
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

local function sotr_gw_unpack(text, map, numeric)
  for k, v in string.gmatch(text, "([^;=]+)=([^;]+)") do map[k] = numeric and tonumber(v) or v end
end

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

local function sotr_goods_write(name, text)
  pcall(function()
    for _, path in ipairs(sotr_goods_path(name)) do
      local f = io.open(path, "w")
      if f then f:write(text); f:close(); return end
    end
  end)
end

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

local -- Town demand by class (0.7.7): 1 staples, 2 everyday, 3 fine, 4 luxuries.
-- Town wealth at which a town buys its full basket of that class, and the
-- share it buys with none.
SOTR_DEMAND_FULL = {250, 500, 1000, 2000}
SOTR_DEMAND_FLOOR = {0.25, 0, 0, 0}
function sotr_demand_class(rate)
  if rate >= 4 then return 1 elseif rate >= 3 then return 2 elseif rate >= 2 then return 3 end
  return 4
end

function sotr_goods_faction(faction)
  local prod, use, staples = {}, {}, {}
  local rprod, rneed = {}, {}
  local mints = 0
  local cut = {}
  local okr, religion = pcall(function() return faction:state_religion() end)
  local muslim = okr and SOTR_GOODS_MUSLIM[religion] ~= nil
  local regions = faction:region_list()
  for i = 0, regions:num_items() - 1 do
    local region = regions:item_at(i)
    local rname = region:name()
    rprod[rname], rneed[rname] = {}, 0
    local ok, buildings = pcall(function() return region:garrison_residence():buildings() end)
    if ok and buildings then
      for j = 0, buildings:num_items() - 1 do
        local key = buildings:item_at(j):name()
        local p = SOTR_GOODS_PROD[key]
        local why = SOTR_SUPPLY_CUTS[rname]
        if p and why then
          cut[rname] = cut[rname] or {why = why, goods = {}}
          for good, n in pairs(p) do sotr_add(cut[rname].goods, good, n) end
        elseif p then for good, n in pairs(p) do sotr_add(prod, good, n); sotr_add(rprod[rname], good, n) end end
        local u = SOTR_GOODS_USE[key]
        if u then for good, n in pairs(u) do sotr_add(use, good, n) end end
        if SOTR_COIN_MINTS and SOTR_COIN_MINTS[key] then mints = mints + SOTR_COIN_MINTS[key] end
        local tier = SOTR_GOODS_TIER[key]
        if tier and tier > 0 then
          -- 0.7.7: towns buy with their town wealth. A town's demand for a
          -- class of goods grows with its stock of town wealth, reaching the
          -- full basket at SOTR_DEMAND_FULL; staples never fall below a floor.
          local tw = (SOTR_TOWN_WEALTH and SOTR_TOWN_WEALTH[rname]) or 0
          for good, b in pairs(SOTR_GOODS_BASKET) do
            if tier >= b.from and (b.halal == 1 or not muslim) then
              local cls = sotr_demand_class(b.rate)
              local share = math.max(SOTR_DEMAND_FLOOR[cls], math.min(1, tw / SOTR_DEMAND_FULL[cls]))
              local n = b.rate * (tier - b.from + 1) * share
              sotr_add(staples, good, n)
              rneed[rname] = rneed[rname] + n
            end
          end
        end
      end
    end
    -- 0.8.0: the province's estates
    local oke, eg = pcall(function() return sotr_est_goods and sotr_est_goods(rname) end)
    if oke and eg then
      local why = SOTR_SUPPLY_CUTS[rname]
      for good, n in pairs(eg) do
        if why then
          cut[rname] = cut[rname] or {why = why, goods = {}}
          sotr_add(cut[rname].goods, good, n)
        else
          sotr_add(prod, good, n); sotr_add(rprod[rname], good, n)
        end
      end
    end
  end
  return prod, use, staples, rprod, rneed, mints, cut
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
  {key = "sudan_gold", name = "Gold of the Sudan", where = "the Sahara south of Ghadames and Germa",
   x = 305, y = 160, anchors = {"att_reg_phazania_garama", "att_reg_phazania_cydamus"}, goods = {res_sotr_gold = 30}},
  {key = "taghaza_salt", name = "Saharan salt", where = "the desert south of Marrakesh",
   x = 45, y = 200, anchors = {"att_reg_mauretania_tamousiga"}, goods = {res_att_salt = 30}},
  {key = "atlantic_gold", name = "Atlantic gold coast", where = "the Atlantic off the coast south of Marrakesh",
   x = 6, y = 205, anchors = {"att_reg_mauretania_tamousiga"}, goods = {res_sotr_gold = 20}},
  {key = "fezzan_slaves", name = "Fezzan slave road", where = "the desert south-east of Germa",
   x = 350, y = 160, anchors = {"att_reg_phazania_garama"}, goods = {res_att_slaves = 30}},
  {key = "nubia_gold", name = "Nubian gold", where = "the Nile beyond Dongola",
   x = 560, y = 90, anchors = {"att_reg_aethiopia_pachoras"}, goods = {res_sotr_gold = 20}},
  {key = "abyssinia_ivory", name = "Ivory of the Blue Nile", where = "the Nile at the southern edge of the map",
   x = 610, y = 35, anchors = {"att_reg_aethiopia_aksum"}, goods = {res_sotr_ivory = 25}},
  {key = "zanj_ivory", name = "Zanj coast ivory", where = "the sea beyond the tip of the Horn of Africa",
   x = 825, y = 32, anchors = {"att_reg_arabia_felix_eudaemon"}, goods = {res_sotr_ivory = 25}},
  {key = "zanj_slaves", name = "Zanj slaves", where = "the Gulf of Aden off the Horn of Africa",
   x = 760, y = 38, anchors = {"att_reg_arabia_felix_eudaemon"}, goods = {res_att_slaves = 25}},
  {key = "socotra_incense", name = "Socotra incense", where = "the sea east of Aden",
   x = 800, y = 55, anchors = {"att_reg_arabia_felix_eudaemon"}, goods = {res_sotr_incense = 25}},
  {key = "malabar_spices", name = "Malabar pepper", where = "the Arabian Sea at the eastern edge",
   x = 915, y = 110, anchors = {"att_reg_makran_harmosia"}, goods = {res_att_spices = 30}},
  {key = "gujarat_cotton", name = "Gujarat cotton", where = "the sea off Makran at the eastern edge",
   x = 920, y = 160, anchors = {"att_reg_makran_harmosia"}, goods = {res_sotr_cotton = 25}},
  {key = "silk_road", name = "Silk Road", where = "the eastern edge beyond Merv",
   x = 926, y = 338, anchors = {"att_reg_khwarasan_merv", "att_reg_khwarasan_harey"}, goods = {res_rom_textiles = 30}},
  {key = "steppe_horses", name = "Steppe horses", where = "the eastern steppe beyond the Volga",
   x = 898, y = 475, anchors = {"att_reg_scythia_ra"}, goods = {res_sotr_horses = 25}},
  {key = "fur_road", name = "Fur road", where = "the foot of the Urals east of Bilyar",
   x = 860, y = 625, anchors = {"att_reg_scythia_bolghar"}, goods = {res_rom_leather = 30}},
  {key = "volga_wax", name = "Volga wax and honey", where = "the foot of the Urals south-east of Bilyar",
   x = 855, y = 590, anchors = {"att_reg_scythia_bolghar"}, goods = {res_att_gems = 20}},
}
SOTR_NODE_REACH, SOTR_NODE_DISCOUNT = 20, 0.5
SOTR_NODE_BY_KEY = {}
for _, nd in ipairs(SOTR_NODES) do SOTR_NODE_BY_KEY[nd.key] = nd end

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
    for i, nd in ipairs(SOTR_NODES) do
      local kind = kinds[(i - 1) % #kinds + 1]
      local ok, err = pcall(t[2], "sotr_node_" .. nd.key, kind, ax * nd.x + bx, ay * nd.y + by)
      if not ok and kind ~= "move_to_vfx" then
        kind = "move_to_vfx"
        ok, err = pcall(t[2], "sotr_node_" .. nd.key, kind, ax * nd.x + bx, ay * nd.y + by)
      end
      if ok then made = made + 1; table.insert(used, nd.name .. "=" .. kind)
      else ok_all = false; sotr_goods_log("trade node marker via " .. t[1] .. " failed: " .. tostring(err)); break end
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
    sotr_goods_log(string.format("trade node %s at %d,%d", nd.key, nd.x, nd.y))
  end
  SOTR_NODE_POS = pos
  return pos
end

function sotr_node_at(x, y)
  sotr_node_anchors()
  for _, nd in ipairs(SOTR_NODES) do
    if (x - nd.x) ^ 2 + (y - nd.y) ^ 2 <= SOTR_NODE_REACH ^ 2 then return nd end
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
      local nd = sotr_node_at(c:logical_position_x(), c:logical_position_y())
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
  local ok, err = pcall(sotr_goods_world, true)
  if not ok then sotr_goods_log("recount after arrival failed: " .. tostring(err)); return end
  local d = SOTR_GOODS and SOTR_GOODS[fname]
  if d then
    pcall(sotr_trade_turn, fname, d, true)
    pcall(sotr_goods_apply_bundles, fname, d)
  end
  if SOTR_MARKET_OPEN then SOTR_MARKET_PENDING = "refresh"; pcall(function() cm:add_time_trigger("sotr_market_redraw", 0.05) end) end
end

function sotr_node_nearest(x, y)
  local best, bd = nil, nil
  for _, nd in ipairs(SOTR_NODES) do
    local dist = math.sqrt((x - nd.x) ^ 2 + (y - nd.y) ^ 2)
    if not bd or dist < bd then best, bd = nd.key, dist end
  end
  return best, bd
end

-- Each frontier's goods, shared among the merchants there, go to their realms.
function sotr_node_trade(factions, visits, supply)
  local per = {}
  for _, v in ipairs(visits) do per[v.node.key] = (per[v.node.key] or 0) + 1 end
  for _, v in ipairs(visits) do
    local d = factions[v.faction]
    d.node_imp = d.node_imp or {}
    for good, amount in pairs(v.node.goods) do
      if SOTR_GOODS_BASE[good] then
        local take = amount / per[v.node.key]
        d.imp[good] = (d.imp[good] or 0) + take
        d.node_imp[good] = (d.node_imp[good] or 0) + take
        sotr_add(supply, good, take)
      end
    end
  end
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
            local nd = sotr_node_at(px, py)
            near0, dist0 = sotr_node_nearest(px, py)
            if okh0 and human0 then
              local near, dist = sotr_node_nearest(px, py)
              sotr_goods_log(string.format("merchant at %d,%d: %s (nearest trade node %s, %.0f away)", px, py,
                nd and nd.name or "no trade node", tostring(near), dist or -1))
            end
            if nd then
              table.insert(visits, {faction = n, node = nd})
              return {node = nd.key, kind = "node"}
            end
          end
          if not c:has_region() then return {kind = "idle", near = near0, dist = dist0} end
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

function sotr_goods_world(hold_prices)
  local list = cm:model():world():faction_list()
  local factions, names, supply, demand, basket = {}, {}, {}, {}, {}
  local okc, cuts = pcall(sotr_supply_cuts, list)
  SOTR_SUPPLY_CUTS = okc and cuts or {}
  local ncut = 0
  for _ in pairs(SOTR_SUPPLY_CUTS) do ncut = ncut + 1 end
  if ncut > 0 then sotr_goods_log(string.format("supply lines: %d regions cut off this round", ncut)) end
  for i = 0, list:num_items() - 1 do
    local f = list:item_at(i)
    local ok, alive = pcall(function() return f:region_list():num_items() > 0 end)
    if ok and alive then
      local prod, use, staples, rprod, rneed, mints, cut = sotr_goods_faction(f)
      local bal = {}
      for good, n in pairs(prod) do bal[good] = n; sotr_add(supply, good, n) end
      for good, n in pairs(use) do bal[good] = (bal[good] or 0) - n; sotr_add(demand, good, n) end
      -- Until the province layer spreads timber and salt, settlements' staples
      -- move world prices only; they do not count against the faction's balance.
      for good, n in pairs(staples) do sotr_add(basket, good, n) end
      factions[f:name()] = {obj = f, prod = prod, use = use, staples = staples, bal = bal, imp = {}, exp = {},
                            rprod = rprod, rneed = rneed, mints = mints, cut = cut}
      table.insert(names, f:name())
    end
  end
  -- Calibrate once per campaign: scale each good's basket so that world
  -- demand starts near world supply. A good with no supply yet keeps its basket.
  for good, raw in pairs(basket) do
    if SOTR_GOODS_SCALE[good] == nil and SOTR_GOODS_CALIBRATE then
      local s_, u_ = supply[good] or 0, demand[good] or 0
      local scale = 1
      if s_ > 0 and raw > 0 then scale = math.max(0.05, math.min(20, math.max(s_ - u_, 0.25 * s_) / raw)) end
      SOTR_GOODS_SCALE[good] = scale
      sotr_goods_log(string.format("calibrated %s: supply %d, building use %d, basket %d, scale %.3f", good, s_, u_, raw, scale))
    end
    sotr_add(demand, good, raw * (SOTR_GOODS_SCALE[good] or 1))
  end
  for _, fd in pairs(factions) do
    for good, n in pairs(fd.staples) do fd.staples[good] = n * (SOTR_GOODS_SCALE[good] or 1) end
  end
  local partners = {}
  for _, n in ipairs(names) do partners[n] = {} end
  SOTR_KNOWN_PENDING = true
  for i = 1, #names do
    for k = i + 1, #names do
      local a, b = factions[names[i]].obj, factions[names[k]].obj
      local ok, yes = pcall(function() return a:is_trading_with(b) end)
      if ok and yes then
        table.insert(partners[names[i]], names[k]); table.insert(partners[names[k]], names[i])
      end
    end
  end
  -- 0.7.9: towns only want goods the realm knows: grain, salt and timber,
  -- what it makes, and what a trading partner makes. A good that does not reach
  -- the realm's economy is neither short nor in surplus.
  for n, d in pairs(factions) do
    local known = {res_mk_grain = true, res_att_salt = true, res_rom_timber = true}
    for good, k in pairs(d.prod) do if k > 0 then known[good] = true end end
    for _, p in ipairs(partners[n] or {}) do
      for good, k in pairs(factions[p] and factions[p].prod or {}) do if k > 0 then known[good] = true end end
    end
    d.known = known
    for good, _ in pairs(d.staples) do
      if not known[good] then d.staples[good] = 0 end
    end
  end
  -- Trade (0.4.17): each realm offers what is left after its own need (its
  -- buildings and towns), at the volume its trade tax allows; each realm buys
  -- what it lacks, at the volume its own tax (as a tariff) allows, from its
  -- partners, the lowest-taxed sellers first.
  -- Merchants (0.7.0): read where every realm's merchants stand. One in a
  -- partner's capital is a trade mission; one in the capital of a realm it does
  -- not trade with opens a caravan contract through a partner both trade with.
  -- 0.7.11: read before the realms' spare goods, so goods bought at trade
  -- nodes count towards them and can be sold on to partners.
  table.sort(names)
  local okm, missions, visits = pcall(sotr_merchants_scan, factions, partners, names)
  if not okm then sotr_goods_log("merchants failed: " .. tostring(missions)); missions, visits = {}, {} end
  local okn, node_err = pcall(sotr_node_trade, factions, visits or {}, supply)
  if not okn then sotr_goods_log("frontier trade failed: " .. tostring(node_err)) end
  local spare = {}
  for n, d in pairs(factions) do
    d.need = {}
    local vol = SOTR_TRADE_VOLUME[sotr_trade_level(n)] or 1
    spare[n] = {}
    for good, _ in pairs(SOTR_GOODS_BASE) do
      local left = (d.prod[good] or 0) + ((d.node_imp or {})[good] or 0) - (d.use[good] or 0) - (d.staples[good] or 0)
      d.need[good] = left
      if left > 0 then spare[n][good] = left * vol end
    end
  end
  local remaining = {}
  for _, n in ipairs(names) do
    local d = factions[n]
    local vol = SOTR_TRADE_VOLUME[sotr_trade_level(n)] or 1
    remaining[n] = {}
    for good, left in pairs(d.need) do
      if left < 0 then remaining[n][good] = -left * vol end
    end
  end
  local function buy(n, sellers)
    local d = factions[n]
    for good, want in pairs(remaining[n]) do
      for _, p in ipairs(sellers) do
        if want <= 0 then break end
        local have = spare[p] and spare[p][good] or 0
        if have > 0 then
          local take = math.min(want, have)
          spare[p][good] = have - take
          want = want - take
          d.imp[good] = (d.imp[good] or 0) + take
          factions[p].exp[good] = (factions[p].exp[good] or 0) + take
        end
      end
      remaining[n][good] = want
    end
  end
  -- first, realms with a trade mission buy from that partner before anyone else
  for _, n in ipairs(names) do
    if missions[n] and #missions[n] > 0 then buy(n, missions[n]) end
  end
  for _, n in ipairs(names) do
    local d = factions[n]
    local sellers = {}
    for _, p in ipairs(partners[n]) do table.insert(sellers, p) end
    table.sort(sellers, function(a, b)
      local la, lb = sotr_trade_level(a), sotr_trade_level(b)
      if la ~= lb then return la < lb end
      return a < b
    end)
    buy(n, sellers)
    d.partners = #partners[n]
    d.partner_list = partners[n]
  end
  pcall(sotr_trade_calibrate, factions)
  local okc, coin_err = pcall(sotr_coin_world, factions, hold_prices)
  if not okc then sotr_goods_log("coinage failed: " .. tostring(coin_err)) end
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
  SOTR_GOODS, SOTR_GOODS_SUPPLY, SOTR_GOODS_DEMAND = factions, supply, demand
  if not hold_prices then pcall(sotr_market_push_history) end
  local pairs_count = 0
  for _, list_ in pairs(partners) do pairs_count = pairs_count + #list_ end
  sotr_goods_log(string.format("world pass%s: %d factions with regions, %d trading links", hold_prices and " (on load, prices held)" or "", #names, pairs_count / 2))
end

local function sotr_goods_ledger(faction_name, d, pay, round, short)
  local goods = {}
  for good, _ in pairs(SOTR_GOODS_BASE) do
    if (d.prod[good] or 0) ~= 0 or (d.use[good] or 0) ~= 0 or (d.staples[good] or 0) ~= 0 then table.insert(goods, good) end
  end
  table.sort(goods)
  local okt, trade = pcall(function() return d.obj:trade_value() end)
  local lines = {string.format("Round %s, %s: %d trading partners; market sales this turn %d; engine trade value %s",
                               tostring(round), faction_name, d.partners or 0, pay, okt and tostring(trade) or "unavailable"),
                 string.format("%-18s %7s %7s %7s %8s %7s %7s %11s", "good", "made", "used", "import", "balance", "price", "base", "towns use")}
  for _, good in ipairs(goods) do
    local balance = (d.bal[good] or 0) + (d.imp[good] or 0)
    table.insert(lines, string.format("%-18s %7d %7d %7d %8d %7.1f %7.1f %11d%s", good, d.prod[good] or 0,
      d.use[good] or 0, d.imp[good] or 0, balance, SOTR_PRICE[good] or 0, SOTR_GOODS_BASE[good], d.staples[good] or 0,
      (short[good] and (SOTR_GOODS_ENFORCE and "  DEFICIT: buildings needing it hidden" or "  deficit (not enforced)") or "")
      .. ((SOTR_GOODS_BUNDLES[good] and sotr_goods_level(d, good) > 0) and ("  bonus: " .. (sotr_goods_level(d, good) == 2 and "great surplus" or "surplus")) or "")))
  end
  table.insert(lines, "")
  table.insert(lines, "World supply and demand")
  local all = {}
  for good, _ in pairs(SOTR_GOODS_BASE) do table.insert(all, good) end
  table.sort(all)
  for _, good in ipairs(all) do
    local producers = {}
    for name, fd in pairs(SOTR_GOODS) do
      if (fd.prod[good] or 0) > 0 then table.insert(producers, {name, fd.prod[good]}) end
    end
    table.sort(producers, function(a, b) return a[2] > b[2] end)
    local top = {}
    for i = 1, math.min(4, #producers) do table.insert(top, producers[i][1]:gsub("^mk_fact_", "") .. " " .. producers[i][2]) end
    table.insert(lines, string.format("%-18s supply %7d demand %7d price %6.1f (base %4.1f)  %d producers: %s", good,
      SOTR_GOODS_SUPPLY[good] or 0, SOTR_GOODS_DEMAND[good] or 0, SOTR_PRICE[good] or 0, SOTR_GOODS_BASE[good],
      #producers, table.concat(top, ", ")))
  end
  sotr_goods_write("sotr_goods_ledger.txt", table.concat(lines, "\\n") .. "\\n")
end

-- Surplus bonuses: one bundle per good, by the size of the faction's surplus
-- (what it makes beyond what its own buildings use). Bundles stay in a save, so
-- the first pass after a load clears any this session has not set itself.
SOTR_GOODS_EFFECTS = true
SOTR_GOODS_APPLIED = {}   -- faction -> good -> level applied this session (not saved)
SOTR_GOODS_APPLIED_B = {} -- faction -> bundle -> on, for shortages and coinage (not saved)

-- A good's state for a realm (0.4.21), against its own need (buildings and
-- towns) after imports: 2 great surplus, 1 surplus, 0 sufficient, -1 deficit.
function sotr_goods_stock(d, good)
  local imp = ((d.imp or {})[good] or 0)
  if d.need and d.need[good] then imp = imp - ((d.node_imp or {})[good] or 0) end   -- 0.7.11: already in need
  return ((d.need and d.need[good]) or (d.bal and d.bal[good]) or 0) + imp
end

function sotr_goods_level(d, good)
  local stock = sotr_goods_stock(d, good)
  if stock >= SOTR_SURPLUS_LARGE then return 2 elseif stock >= SOTR_SURPLUS_SMALL then return 1
  elseif stock >= 0 then return 0 end
  return -1
end

-- Coinage (0.4.21): each realm's coin stock (saved), struck from the gold,
-- silver and copper it has (more with mints), plus what it sells abroad, less
-- what it buys, a tenth wearing away each turn. Coin against the value of the
-- goods it has gives a price level; against the world's middle realm, that is
-- high inflation, balanced, or high deflation.
SOTR_COIN = SOTR_COIN or {}

local function sotr_coin_price(good) return SOTR_PRICE[good] or SOTR_GOODS_BASE[good] or 0 end

function sotr_coin_world(factions, hold)
  local levels = {}
  local fresh = 0
  for n, d in pairs(factions) do
    local goods, metal = 0, 0
    for good, _ in pairs(SOTR_GOODS_BASE) do
      local price = sotr_coin_price(good)
      local have = (d.prod[good] or 0) + (d.imp[good] or 0) - (d.exp[good] or 0)
      if have > 0 then goods = goods + have * price end
      local w = SOTR_COIN_METALS[good]
      if w then metal = metal + ((d.prod[good] or 0) + (d.imp[good] or 0)) * price * w end
    end
    local struck = metal * (1 + math.min(SOTR_COIN_MINT_CAP, (d.mints or 0) * SOTR_COIN_MINT_BONUS))
    local net = 0
    for good, k in pairs(d.exp) do net = net + k * sotr_coin_price(good) end
    for good, k in pairs(d.imp) do net = net - k * sotr_coin_price(good) end
    local stock = SOTR_COIN[n]
    local floor = -0.9 * SOTR_COIN_HORIZON * goods
    if stock == nil then
      stock = 0
      fresh = fresh + 1
    elseif not hold then
      stock = math.max(floor, stock * SOTR_COIN_KEEP + struck + net)
    end
    SOTR_COIN[n] = stock
    d.coin = {struck = struck, net = net, stock = stock, goods = goods, mints = d.mints or 0}
    if goods > 0 then
      d.coin.level = 1 + stock / (SOTR_COIN_HORIZON * goods)
      table.insert(levels, d.coin.level)
    end
  end
  table.sort(levels)
  local median = levels[math.max(1, math.floor((#levels + 1) / 2))] or 1
  SOTR_COIN_MEDIAN = median
  local count = {inflation = 0, balanced = 0, deflation = 0}
  for _, d in pairs(factions) do
    local c = d.coin
    if c then
      c.ratio = (c.level and median > 0) and c.level / median or 1
      c.state = c.ratio >= SOTR_COIN_HIGH and "inflation" or (c.ratio <= SOTR_COIN_LOW and "deflation" or "balanced")
      count[c.state] = count[c.state] + 1
    end
  end
  sotr_goods_log(string.format("coinage: world median price level %.2f; %d in high inflation, %d balanced, %d in high deflation%s",
    median, count.inflation, count.balanced, count.deflation, fresh > 0 and string.format(" (%d new coin stocks)", fresh) or ""))
end

function sotr_goods_apply_bundles(faction_name, d)
  if not SOTR_GOODS_EFFECTS then return "surplus bonuses off" end
  local active, failed, first_error = {}, 0, nil
  local applied = SOTR_GOODS_APPLIED[faction_name]
  local fresh = applied == nil
  if fresh then applied = {}; SOTR_GOODS_APPLIED[faction_name] = applied end
  for good, keys in pairs(SOTR_GOODS_BUNDLES) do
    local want = math.max(0, sotr_goods_level(d, good))
    local have = applied[good] or 0
    if fresh or want ~= have then
      for level = 1, 2 do
        if level ~= want and (fresh or level == have) then
          pcall(function() cm:remove_effect_bundle(keys[level], faction_name) end)
        end
      end
      if want > 0 and want ~= have then
        local ok, err = pcall(function() cm:apply_effect_bundle(keys[want], faction_name, 0) end)
        if not ok then
          failed = failed + 1
          first_error = first_error or (keys[want] .. ": " .. tostring(err))
          want = 0
        end
      end
      applied[good] = want
    end
    if (applied[good] or 0) > 0 then
      table.insert(active, string.gsub(good, "^res_%a+_", "") .. (applied[good] == 2 and " (great)" or ""))
    end
  end
  table.sort(active)
  local text = "surplus bonuses: " .. (#active > 0 and table.concat(active, ", ") or "none")
  -- shortages, luxuries and coinage: one on/off bundle each
  local on_b = SOTR_GOODS_APPLIED_B[faction_name]
  local fresh_b = on_b == nil
  if fresh_b then on_b = {}; SOTR_GOODS_APPLIED_B[faction_name] = on_b end
  local function set(key, on)
    if not fresh_b and (on_b[key] or false) == on then return end
    if on then
      local ok, err = pcall(function() cm:apply_effect_bundle(key, faction_name, 0) end)
      if not ok then failed = failed + 1; first_error = first_error or (key .. ": " .. tostring(err)); on = false end
    else
      pcall(function() cm:remove_effect_bundle(key, faction_name) end)
    end
    on_b[key] = on
  end
  local short = {}
  for good, key in pairs(SOTR_GOODS_DEFICIT or {}) do
    local on = sotr_goods_level(d, good) < 0
    set(key, on)
    if on_b[key] then table.insert(short, (string.gsub(good, "^res_%a+_", ""))) end
  end
  table.sort(short)
  local lux = 0
  for good, _ in pairs(SOTR_LUXURY_SHORT or {}) do
    if sotr_goods_level(d, good) < 0 then lux = lux + 1 end
  end
  local lux_n = math.min(lux, #(SOTR_LUXURY_BUNDLES or {}))
  for i, key in ipairs(SOTR_LUXURY_BUNDLES or {}) do set(key, i == lux_n) end
  d.luxuries_short = lux
  local state = d.coin and d.coin.state or "balanced"
  for k, key in pairs(SOTR_COIN_BUNDLES or {}) do set(key, k == state) end
  text = text .. "; shortages: " .. (#short > 0 and table.concat(short, ", ") or "none")
    .. string.format("; luxuries short %d (penalty %d%%); coinage %s", lux, lux_n, state)
  if failed > 0 then text = text .. string.format("; %d failed (%s)", failed, first_error) end
  return text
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
    traded = (((d.imp or {})["res_att_slaves"] or 0) - ((d.exp or {})["res_att_slaves"] or 0)) * SOTR_SLAVES_PER_GOOD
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
          if people and SOTR_GROWTH_SCALE then
            text = text .. string.format("\\n%+d people a turn: %+d growth (one point per %d people)", math.floor(people + 0.5),
              SOTR_GROWTH_ON[key] or 0, math.floor(SOTR_GROWTH_SCALE + 0.5))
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
    local orig = _G[name]
    if type(orig) == "function" then
      _G[name] = function(context)
        pcall(function()
          local region = FindClosestRegion(context:character():logical_position_x(), context:character():logical_position_y(), "none")
          if region and SOTR_SLAVES[region:name()] then
            SOTR_SLAVES[region:name()] = math.floor(SOTR_SLAVES[region:name()] * factor)
          end
          local tf = ({CharacterPerformsOccupationDecisionOccupy_Population = SOTR_TOWN_WEALTH_RULES.occupy,
                       CharacterPerformsOccupationDecisionLootSack_Population = SOTR_TOWN_WEALTH_RULES.sack,
                       CharacterPerformsOccupationDecisionRaze_Population = SOTR_TOWN_WEALTH_RULES.raze})[name]
          if region and tf and SOTR_TOWN_WEALTH[region:name()] then
            local before = SOTR_TOWN_WEALTH[region:name()]
            SOTR_TOWN_WEALTH[region:name()] = math.floor(before * tf)
            sotr_goods_log(string.format("town wealth: %s lost %d of %d", region:name(), before - SOTR_TOWN_WEALTH[region:name()], math.floor(before)))
          end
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

function sotr_growth_turn(faction)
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

-- Town wealth (0.6.1): a stock per region (saved), paid out a little each turn.
SOTR_TOWN_WEALTH = SOTR_TOWN_WEALTH or {}      -- region -> stock
SOTR_TOWN_WEALTH_ON = SOTR_TOWN_WEALTH_ON or {} -- region -> payout bundle value applied (saved)

local function sotr_region_tier(region)
  local tier = 0
  local ok, b = pcall(function() return region:garrison_residence():buildings() end)
  if ok and b then
    for j = 0, b:num_items() - 1 do tier = math.max(tier, SOTR_GOODS_TIER[b:item_at(j):name()] or 0) end
  end
  return tier
end

local function sotr_ladder(amount)
  if amount < 12.5 then return 0 end
  local best, err = 0, nil
  for _, v in ipairs(SOTR_TRADE_STEPS) do
    local e = math.abs(math.log(amount / v))
    if not err or e < err then best, err = v, e end
  end
  return best
end

local function sotr_town_step(amount)
  if amount < 2.5 then return 0 end
  local best, err = 0, nil
  for _, v in ipairs(SOTR_TOWN_STEPS) do
    local e = math.abs(amount - v)
    if not err or e < err then best, err = v, e end
  end
  return best
end

-- The realm's land tax level (the finance screen's tax slider), 1 (lowest) to
-- 5 (highest), as town wealth reads it (0.6.3). The engine's script interface
-- is probed once for a tax-level call; whatever it answers is logged, and a
-- realm whose level cannot be read counts as Normal.
SOTR_TAX_CALL = nil      -- name of the faction call that answered, or false
SOTR_TAX_SEEN = {}       -- raw values seen, for the log

function sotr_land_tax_level(faction)
  local raw = nil
  if SOTR_TAX_CALL == nil then
    SOTR_TAX_CALL = false
    for _, m in ipairs({"tax_level", "tax_rate", "tax_category", "taxation_level"}) do
      local ok, v = pcall(function() return faction[m](faction) end)
      if ok and v ~= nil then SOTR_TAX_CALL = m; break end
    end
    sotr_goods_log("town wealth: land tax read through " .. tostring(SOTR_TAX_CALL or "nothing (counted as Normal)"))
  end
  if SOTR_TAX_CALL then
    local ok, v = pcall(function() return faction[SOTR_TAX_CALL](faction) end)
    if ok then raw = v end
  end
  local n = tonumber(raw)
  if not n then return 3 end
  -- The engine answers a tax level where Normal is about 100 (seen in play:
  -- 61 to 65 at the second-lowest setting, 84 to 121 for AI realms at Normal).
  local level
  if n <= 45 then level = 1 elseif n <= 80 then level = 2 elseif n <= 120 then level = 3 elseif n <= 160 then level = 4 else level = 5 end
  local okh, human = pcall(function() return faction:is_human() end)
  if okh and human and SOTR_TAX_SEEN[faction:name()] ~= level then
    SOTR_TAX_SEEN[faction:name()] = level
    sotr_goods_log(string.format("town wealth: land tax %s read as level %d of 5", tostring(raw), level))
  end
  return level
end

function sotr_town_growth(region, faction_name)
  local g = 0
  local ok, b = pcall(function() return region:garrison_residence():buildings() end)
  if ok and b then
    for j = 0, b:num_items() - 1 do g = g + (SOTR_TOWN_GROWTH[b:item_at(j):name()] or 0) end
  end
  if type(SotR_Estates_Town) == "function" then
    local oke, e = pcall(SotR_Estates_Town, region:name())
    if oke and tonumber(e) then g = g + e end
  end
  local level = 3
  pcall(function() level = sotr_land_tax_level(cm:model():world():faction_by_key(faction_name)) end)
  return g, SOTR_TOWN_TAX[level] or 0
end

function sotr_town_wealth_turn(faction, d)
  local call = SOTR_REGION_CALL
  if call == nil and type(sotr_region_call_global) == "function" then call = sotr_region_call_global() end
  local fname = faction:name()
  local rl = faction:region_list()
  local stock_total, growth_total = 0, 0
  for k = 0, rl:num_items() - 1 do
    local region = rl:item_at(k)
    local rname = region:name()
    local built, tax = sotr_town_growth(region, fname)
    local growth = built + tax
    if SOTR_SUPPLY_CUTS and SOTR_SUPPLY_CUTS[rname] then growth = 0 end
    local stock = math.max(0, (SOTR_TOWN_WEALTH[rname] or 0) + growth)
    SOTR_TOWN_WEALTH[rname] = stock
    local want = 0   -- 0.7.9: town wealth is taxed into the treasury instead
    local have = SOTR_TOWN_WEALTH_ON[rname] or 0
    if call and want ~= have then
      if have ~= 0 then pcall(call.remove, call.obj, "sotr_bundle_town_wealth_" .. have, rname) end
      if want ~= 0 then pcall(call.apply, call.obj, "sotr_bundle_town_wealth_" .. want, rname, 0) end
      SOTR_TOWN_WEALTH_ON[rname] = want
    end
    stock_total = stock_total + stock
    growth_total = growth_total + growth
  end
  local share = sotr_land_share(fname)
  local paid = math.floor(stock_total * share)
  if SOTR_TRADE_LIVE ~= false then pcall(sotr_treasury_charge, fname, paid) end
  if d then d.town_paid, d.town_share = paid, share end
  return math.floor(stock_total), growth_total
end

function SotR_Goods_Turn(faction)
  pcall(SotR_Trace, "goods turn: " .. tostring(faction:name()))
  if type(SotR_Estates_Round) == "function" then pcall(SotR_Estates_Round) end
  local okr, round = pcall(function() return cm:model():turn_number() end)
  if okr and round ~= SOTR_GOODS_ROUND then
    SOTR_GOODS_ROUND = round
    local ok, err = pcall(sotr_goods_world)
    if not ok then sotr_goods_log("world pass failed: " .. tostring(err)) end
  end
  local faction_name = faction:name()
  local d = SOTR_GOODS[faction_name]
  if not d then
    local okh0, human0 = pcall(function() return faction:is_human() end)
    if okh0 and human0 then sotr_goods_log("no goods data for " .. faction_name .. " this round") end
    return
  end
  local pay = 0
  for good, b in pairs(d.bal) do
    local base = SOTR_GOODS_BASE[good]
    if base and b > 0 then pay = pay + ((SOTR_PRICE[good] or base) - base) * b end
  end
  pay = math.floor(pay + 0.5)
  d.pay = pay
  if not SOTR_GOODS_PAYOUT then pay = 0 end
  if pay ~= 0 then
    local ok, err = pcall(sotr_treasury_charge, faction_name, pay)
    if not ok and not SOTR_GOODS_PAY_FAILED then
      SOTR_GOODS_PAY_FAILED = true
      sotr_goods_log("treasury_mod failed: " .. tostring(err))
    end
  end
  local okb, bonus_text = pcall(sotr_goods_apply_bundles, faction_name, d)
  if not okb then bonus_text = "surplus bonuses failed: " .. tostring(bonus_text) end
  local okt, trade_err = pcall(sotr_trade_turn, faction_name, d)
  local oks, slaves_info = pcall(sotr_slaves_turn, faction, d)
  local okg, growth_total, growth_changed = pcall(sotr_growth_turn, faction)
  local okw, town_stock, town_growth = pcall(sotr_town_wealth_turn, faction, d)
  if not okw then sotr_goods_log("town wealth failed for " .. faction_name .. ": " .. tostring(town_stock)) end
  d.town = okw and {stock = town_stock, growth = town_growth, paid = d.town_paid or 0, share = d.town_share or 0} or nil
  if okw and d.trade and d.trade == SOTR_TRADE_LAST then
    SOTR_TRADE_LAST.townpaid = d.town_paid or 0
    pcall(sotr_trade_mod_apply, faction_name)
  end
  if not okg then sotr_goods_log("growth failed for " .. faction_name .. ": " .. tostring(growth_total)) end
  if not oks then sotr_goods_log("slaves failed for " .. faction_name .. ": " .. tostring(slaves_info)) end
  if not okt then sotr_goods_log("trade failed for " .. faction_name .. ": " .. tostring(trade_err)) end
  local okh, human = pcall(function() return faction:is_human() end)
  if okh and human then
    local short, hidden = {}, {}
    for good, b in pairs(d.bal) do
      if b + (d.imp[good] or 0) < 0 and SOTR_GOODS_NEEDS[good] then
        short[good] = true
        for level, _ in pairs(SOTR_GOODS_NEEDS[good]) do hidden[level] = true end
      end
    end
    local changed, failed, first_error = sotr_block(faction_name, "goods", SOTR_GOODS_ENFORCE and hidden or {}, true)
    local count = 0
    for _ in pairs(hidden) do count = count + 1 end
    sotr_goods_log(string.format("round %s %s: price income %d, %d buildings hidden for deficits (%d calls, %d failed%s)",
      tostring(round), faction_name, pay, count, changed, failed, first_error and (": " .. tostring(first_error)) or ""))
    sotr_goods_log(tostring(bonus_text))
    if oks and type(slaves_info) == "table" then
      sotr_goods_log(string.format("slaves: %d in the realm; %d slave markets bring %d a turn; trade %+d; slave-soldier units open %s, closed %s",
        slaves_info.total, slaves_info.markets, slaves_info.inflow, math.floor(slaves_info.traded),
        tostring(slaves_info.units_open), tostring(slaves_info.units_closed)))
    end
    if okw then
      sotr_goods_log(string.format("town wealth: %d in the realm's towns, %+d this turn; land tax %d%% pays %d to the treasury",
        town_stock, town_growth, math.floor((d.town_share or 0) * 100 + 0.5), d.town_paid or 0))
    end
    if okg and growth_total then
      sotr_goods_log(string.format("growth from population: %d points across the realm (%d regions changed); %.1f people per point",
        growth_total, growth_changed or 0, SOTR_GROWTH_SCALE or 0))
    end
    local cut_lines = {}
    for r, c in pairs(d.cut or {}) do
      local lost = {}
      for good, n in pairs(c.goods) do table.insert(lost, string.format("%s %d", (string.gsub(good, "^res_%a+_", "")), n)) end
      table.sort(lost)
      table.insert(cut_lines, string.format("%s (%s: %s)", r, c.why, table.concat(lost, ", ")))
    end
    if #cut_lines > 0 then sotr_goods_log("supply lines cut: " .. table.concat(cut_lines, "; ")) end
    if d.trade then
      local t = d.trade
      sotr_goods_log(string.format("trade: tax %s (%d%%); exports sold %d, crown %d, merchants %d; imports bought %d, tariffs %d; engine trade income removed %d; land tax on trade %d; treasury change %d%s, applied %d (treasury now %d); trade wealth: %s",
        SOTR_TRADE_NAMES[t.level], math.floor(SOTR_TRADE_RATE[t.level] * 100 + 0.5), t.sales, t.crown, t.merchants,
        t.bill, t.tariff, t.engine, t.landtax or 0, t.change or t.delta or 0,
        t.capped and string.format(" (capped from %d at twice the engine's trade income)", t.capped) or "", t.applied or 0,
        (function() local ok, v = pcall(sotr_est_treasury, faction_name) return ok and v or -1 end)(), tostring(t.wealth_note)))
    end
    pcall(function() cm:add_time_trigger("sotr_hide_bundles", 0.3) end)
    sotr_goods_ledger(faction_name, d, pay, round, short)
  end
end

-- On loading a save: work out the goods and the surplus bonuses for the
-- player straight away, without moving prices (they move only at turn start).
function SotR_Goods_Load()
  local ok, err = pcall(sotr_goods_world, true)
  if not ok then sotr_goods_log("world pass on load failed: " .. tostring(err)); return end
  local okl, local_name = pcall(function() return cm:get_local_faction() end)
  if not okl or type(local_name) ~= "string" then sotr_goods_log("on load: no local faction"); return end
  local d = SOTR_GOODS[local_name]
  if not d then sotr_goods_log("on load: no goods data for " .. local_name); return end
  local pay = 0
  for good, b in pairs(d.bal) do
    local base = SOTR_GOODS_BASE[good]
    if base and b > 0 then pay = pay + ((SOTR_PRICE[good] or base) - base) * b end
  end
  d.pay = math.floor(pay + 0.5)
  local okb, bonus_text = pcall(sotr_goods_apply_bundles, local_name, d)
  if not okb then bonus_text = "surplus bonuses failed: " .. tostring(bonus_text) end
  sotr_goods_log("on load " .. local_name .. ": " .. tostring(bonus_text))
  pcall(function() sotr_growth_turn(cm:model():world():faction_by_key(local_name)) end)
  pcall(sotr_trade_mod_apply, local_name)
  local okr, round = pcall(function() return cm:model():turn_number() end)
  pcall(sotr_goods_ledger, local_name, d, 0, okr and round or "?", {})
end

cm:register_saving_game_callback(
  function(context)
    cm:save_value("SOTR_PRICE", sotr_gw_pack(SOTR_PRICE), context)
    cm:save_value("SOTR_GOODS_SCALE", sotr_gw_pack(SOTR_GOODS_SCALE), context)
    cm:save_value("SOTR_PRICE_HIST", sotr_gw_pack(SOTR_PRICE_HIST), context)
    cm:save_value("SOTR_TRADE_TAX", sotr_gw_pack(SOTR_TRADE_TAX), context)
    local coin = {}
    for k, v in pairs(SOTR_COIN) do coin[k] = math.floor(v + 0.5) end
    cm:save_value("SOTR_COIN2", sotr_gw_pack(coin), context)
    local slaves = {}
    for k, v in pairs(SOTR_SLAVES) do if v >= 1 then slaves[k] = math.floor(v + 0.5) end end
    cm:save_value("SOTR_SLAVES", sotr_gw_pack(slaves), context)
    local gon = {}
    for k, v in pairs(SOTR_GROWTH_ON) do if v ~= 0 then gon[k] = v end end
    cm:save_value("SOTR_GROWTH_ON", sotr_gw_pack(gon), context)
    local tw, twon = {}, {}
    for k, v in pairs(SOTR_TOWN_WEALTH) do if v >= 1 then tw[k] = math.floor(v + 0.5) end end
    for k, v in pairs(SOTR_TOWN_WEALTH_ON) do if v ~= 0 then twon[k] = v end end
    cm:save_value("SOTR_TOWN_WEALTH2", sotr_gw_pack(tw), context)
    cm:save_value("SOTR_TOWN_WEALTH_ON2", sotr_gw_pack(twon), context)
    if SOTR_GROWTH_SCALE then cm:save_value("SOTR_GROWTH_SCALE", tostring(SOTR_GROWTH_SCALE), context) end
    cm:save_value("SOTR_SLAVES_SEEDED", sotr_gw_pack(SOTR_SLAVES_SEEDED), context)
    local t = SOTR_TRADE_LAST
    if t then
      cm:save_value("SOTR_TRADE_LAST", string.format("%d,%d,%d,%d,%d,%d,%d,%d", t.level, t.sales, t.crown, t.merchants,
        t.bill, t.tariff, t.engine, t.mod or 0), context)
    end
    if SOTR_TRADE_SCALE then cm:save_value("SOTR_TRADE_SCALE", tostring(SOTR_TRADE_SCALE), context) end
    cm:save_value("SOTR_SUPPLY_HIST", sotr_gw_pack(SOTR_SUPPLY_HIST), context)
    cm:save_value("SOTR_DEMAND_HIST", sotr_gw_pack(SOTR_DEMAND_HIST), context)
  end
)

cm:register_loading_game_callback(
  function(context)
    sotr_gw_unpack(cm:load_value("SOTR_PRICE", "", context), SOTR_PRICE, true)
    sotr_gw_unpack(cm:load_value("SOTR_GOODS_SCALE", "", context), SOTR_GOODS_SCALE, true)
    sotr_gw_unpack(cm:load_value("SOTR_PRICE_HIST", "", context), SOTR_PRICE_HIST, false)
    sotr_gw_unpack(cm:load_value("SOTR_TRADE_TAX", "", context), SOTR_TRADE_TAX, true)
    sotr_gw_unpack(cm:load_value("SOTR_COIN2", "", context), SOTR_COIN, true)
    sotr_gw_unpack(cm:load_value("SOTR_SLAVES", "", context), SOTR_SLAVES, true)
    sotr_gw_unpack(cm:load_value("SOTR_GROWTH_ON", "", context), SOTR_GROWTH_ON, true)
    sotr_gw_unpack(cm:load_value("SOTR_TOWN_WEALTH2", "", context), SOTR_TOWN_WEALTH, true)
    sotr_gw_unpack(cm:load_value("SOTR_TOWN_WEALTH_ON2", "", context), SOTR_TOWN_WEALTH_ON, true)
    local gs = tonumber(cm:load_value("SOTR_GROWTH_SCALE", "", context))
    if gs then SOTR_GROWTH_SCALE = gs end
    sotr_gw_unpack(cm:load_value("SOTR_SLAVES_SEEDED", "", context), SOTR_SLAVES_SEEDED, true)
    local last = {}
    for v in string.gmatch(cm:load_value("SOTR_TRADE_LAST", "", context) or "", "[^,]+") do table.insert(last, tonumber(v)) end
    if #last >= 7 then
      SOTR_TRADE_LAST = {level = last[1], sales = last[2], crown = last[3], merchants = last[4], bill = last[5],
                         tariff = last[6], engine = last[7], mod = last[8] or 0}
    end
    local scale = tonumber(cm:load_value("SOTR_TRADE_SCALE", "", context))
    if scale then SOTR_TRADE_SCALE = scale end
    sotr_gw_unpack(cm:load_value("SOTR_SUPPLY_HIST", "", context), SOTR_SUPPLY_HIST, false)
    sotr_gw_unpack(cm:load_value("SOTR_DEMAND_HIST", "", context), SOTR_DEMAND_HIST, false)
  end
)

''' + MARKET_LUA + ESTATES_LUA + '''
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
            r[3], r[4] = 0.0, 0.0
            zeroed += 1
    if zeroed < 100:
        raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: only {zeroed} building growth rows found; MK1212 has changed")
    t.note("building_effects_junction", f"[growth] {zeroed} building growth values set to zero; population gives growth instead")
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
    LOCALISATION[f"effects_description_{TOWN_GROWTH_EFFECT}"] = "Town wealth: +%n a turn"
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
    "venetia_aquileia": ("M", 2), "venetia_ravenna": ("M", 2), "venetia_verona": ("M", 0),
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
                 goods={"res_sotr_rice": (5, 10, 15, 20)}, zones="ILP", text="Rice, grown in flooded, irrigated fields."),
    "dates": dict(name="Date Groves", slot="farm", tiers=("Oasis Gardens", "Date Grove", "Palm Groves", "Great Date Groves"),
                  src=(EST_FARM1, _est_wes("grain", 2), "sotr_bld_arakingdoms_agriculture_dates_3",
                       "sotr_bld_arakingdoms_agriculture_dates_4"),
                  goods={"res_sotr_dates": (5, 10, 15, 20)}, zones="ADL", text="Dates, food of the oasis and the caravan."),
    # --- special resource -------------------------------------------------------
    "iron": dict(name="Iron Mine", slot="special", tiers=("Bog Iron Pits", "Iron Mine", "Deep Iron Mine", "Iron Mines and Forges"),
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
                      scale=(0.5, 1, 1, 1), muslim=False,
                      extra=[("att_effect_religion_conversion_state", "region_to_region_own", (2, 2, 2, 2)),
                             ("att_effect_public_order_base", "province_to_province_own", (0, 1, 1, 2))],
                      text="Monks and nuns at prayer and at work: fields, bees, books and the poor."),
    "khanqah": dict(name="Khanqah", slot="religious", tiers=("Zawiya", "Khanqah", "Great Khanqah", "Ribat"),
                    src=("mk_bld_religion_sunni_major_khanqah_2", "mk_bld_religion_sunni_major_khanqah_2",
                         "mk_bld_religion_sunni_major_khanqah_3", "mk_bld_religion_sunni_major_khanqah_4"),
                    scale=(0.5, 1, 1, 1), muslim=True,
                    extra=[("att_effect_religion_conversion_state", "region_to_region_own", (2, 2, 2, 3)),
                           ("att_effect_public_order_base", "province_to_province_own", (0, 1, 1, 2))],
                    text="A Sufi lodge in the countryside: teaching, alms and shelter for travellers."),
    # --- infrastructure ---------------------------------------------------------
    "roads": dict(name="Roads and Tolls", slot="infra", tiers=("Tracks", "Paved Roads", "Bridges and Ferries", "Toll Houses"),
                  cost=(800, 1600, 3000, 4500), turns=(1, 2, 3, 4), wealth=(25, 50, 100, 200), town=(1, 1, 2, 2),
                  extra=[("att_effect_building_road", "region_to_region_own", (10, 20, 30, 40)),
                         ("att_effect_economy_gdp_mod_commerce_land", "province_to_region_own", (3, 6, 9, 12))],
                  text="Roads, bridges and ferries; the tolls pay for them."),
    "water": dict(name="Dikes and Drainage", slot="infra", tiers=("Ditches", "Irrigation", "Dikes", "Drained Marshland"),
                  cost=(800, 1600, 3000, 4500), turns=(1, 2, 3, 4),
                  extra=[("att_effect_food_production_fertility", "region_to_region_own", (5, 10, 15, 20)),
                         ("att_effect_sanitation_buildings", "region_to_region_own", (1, 1, 2, 2)),
                         ("att_effect_economy_gdp_mod_agriculture_farming", "province_to_region_own", (5, 10, 15, 20))],
                  text="Ditches, channels and dikes: more land, better harvests."),
    "watch": dict(name="Watchtowers", slot="infra", tiers=("Beacons", "Watchtowers", "Outposts", "Border Forts"),
                  cost=(800, 1600, 3000, 4500), turns=(1, 2, 3, 4),
                  extra=[("att_effect_public_order_base", "province_to_province_own", (1, 2, 3, 4)),
                         ("att_effect_force_all_campaign_replenishment_rate", "province_to_army_own", (1, 2, 3, 4))],
                  text="Towers and outposts that watch the roads and the borders."),
    # --- coastal ----------------------------------------------------------------
    # 0.8.8: the settlement's Fishing Docks, copied (food, wealth from maritime
    # commerce, town wealth, peasantry growth, squalor and public order)
    "fishery": dict(name="Fishery", slot="coastal", tiers=("Fishing Huts", "Fishery", "Fishing Fleet", "Great Fishery"),
                    src=("att_bld_all_resources_port_fish_2", "att_bld_all_resources_port_fish_2",
                         "att_bld_all_resources_port_fish_3", "att_bld_all_resources_port_fish_4"),
                    scale=(0.5, 1, 1, 1), cost=(700, 1400, 2800, 4200), turns=(1, 2, 3, 4),
                    goods={"res_att_salt": (5, 5, 5, 5)},
                    text="Boats, nets and drying racks; salt pans beside them."),
    "lighthouse": dict(name="Lighthouse and Coastal Watch", slot="coastal",
                       tiers=("Coastal Watch", "Beacon Tower", "Lighthouse", "Great Lighthouse"),
                       cost=(800, 1600, 3000, 4500), turns=(1, 2, 3, 4), goods={"res_att_salt": (5, 5, 5, 5)},
                       town=(1, 1, 2, 2),
                       extra=[("att_effect_economy_gdp_mod_commerce_sea", "province_to_region_own", (5, 10, 15, 20)),
                              ("att_effect_public_order_base", "province_to_province_own", (0, 1, 1, 2))],
                       text="A light for ships at night and a watch against raiders; salt pans beside it."),
}
EST_GUILDS = {
    # key: (name, extras, coastal only)
    "merchants": ("Merchants' Guild", [("att_effect_economy_gdp_mod_commerce_all", "province_to_region_own", (5, 10, 15, 20)),
                                       ("att_effect_economy_trade_tariff_mod", "province_to_faction", (1, 2, 3, 4))], False,
                  "Merchants who trade from the province, and push for lower tariffs."),
    "masons": ("Masons' Guild", [("att_effect_building_construction_cost_mod", "province_to_province_own", (-5, -10, -15, -20)),
                                 ("att_effect_building_construction_cost_mod", "province_to_region_own_factionwide", (-1, -2, -3, -4))],
               False, "Master masons for walls, churches and bridges."),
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
    "scholars": ("Scholars' Guild", [("att_effect_technology_research_points_mod", "province_to_faction", (1, 2, 3, 5))],
                 False, "Masters and students: law, medicine and the arts."),
    "theologians": ("Theologians' Guild", [("att_effect_agent_recruitment_xp_dignitary", "province_to_province_own", (1, 1, 2, 2)),
                                           ("att_effect_agent_recruitment_cap_dignitary", "province_to_faction", (0, 1, 1, 2))],
                    False, "Doctors of divinity who train the clergy."),
    "thieves": ("Thieves' Guild", [("att_effect_agent_recruitment_xp_champion", "province_to_province_own", (1, 1, 2, 2)),
                                   ("att_effect_agent_recruitment_cap_champion", "province_to_faction", (0, 1, 1, 2))],
                False, "Fences, informers and cutpurses, for hire."),
    "explorers": ("Explorers' Guild", [("att_effect_force_army_campaign_movement_range", "province_to_army_factionwide", (2, 3, 4, 5)),
                                       ("att_effect_force_navy_campaign_movement_range", "province_to_navy_factionwide", (2, 3, 4, 5))],
                  False, "Pilots, guides and mapmakers."),
    "shipwrights": ("Shipwrights' Guild", [("att_effect_force_navy_campaign_recruitment_cost_naval", "province_to_province_own", (-10, -15, -20, -25))],
                    True, "Shipwrights and ropewalks."),
}
for _key, (_name, _extra, _coastal, _text) in EST_GUILDS.items():
    EST_CHAINS["guild_" + _key] = dict(name=_name, slot="guild", tiers=("Chapter", "Lodge", "Guildhall", "Great Guildhall"),
                                       cost=(1500, 3000, 5000, 8000), turns=(2, 3, 4, 5), extra=_extra, coastal=_coastal,
                                       wealth=(25, 50, 75, 100) if _key == "merchants" else (0, 0, 0, 0), text=_text)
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
             "guild_explorers": "Explorers", "guild_shipwrights": "Shipwrights"}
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
}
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
    # the chains MK1212's realms can build (read before 0.8.6 takes the moved ones out)
    avail_chains = {r[0] for r in t.get("building_chain_availability_sets")}
    # 0.8.8: the game's own words for each effect ("Food: +60 from fishing")
    game_loc = {}
    for name in ("effects", "technologies"):
        path = f"text/db/{name}.loc"
        if path in t.paths:
            try:
                game_loc.update(read_loc(t.read(path)))
            except Exception as exc:  # the words only; the effects stand without them
                t.note("effect_bundles", f"[estates] {path} not read: {exc}")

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
        cost, turns, wealth, goods, words, town = [], [], [], [], [], []
        for i in range(EST_TIERS):
            tier, f = i + 1, scale[i]
            effects_here, made, rich = {}, {}, 0.0
            rich_lines, growth_lines = [], []
            if src:
                for r in fx.get(src[i], []):
                    effect, scope, value = r[1], r[2], r[3]
                    if effect.startswith("mk_effect_population_dummy"):
                        growth_lines.append(fx_text(effect, value))   # MK1212's population script counts it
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
                        continue
                    if effect.startswith("att_effect_religion_conversion_") and not effect.endswith("_state"):
                        effect = "att_effect_religion_conversion_state"
                    scope = EST_SCOPES.get(scope, scope)
                    effects_here[(effect, scope)] = effects_here.get((effect, scope), 0) + value * f
            for effect, scope, values in spec.get("extra", ()):
                if values[i]:
                    effects_here[(effect, scope)] = effects_here.get((effect, scope), 0) + values[i]
            if "goods" in spec:
                made = {g: v[i] for g, v in spec["goods"].items() if v[i]}
            if "wealth" in spec:
                rich = spec["wealth"][i]
                rich_lines = [f"Wealth: {int(rich)} a turn"] if rich else []
            grow = int(spec["town"][i]) if "town" in spec else (int(TOWN_GROWTH.get(src[i], 0)) if src else 0)
            bundle = _est_bundle(key, tier)
            parts = []
            for good, amount in sorted(made.items()):
                if round(amount) > 0:
                    if good_effect.get(good):
                        parts.append(fx_text(good_effect[good], round(amount)))
                    else:
                        parts.append(f"Resource production: {int(round(amount))} {good}")
            parts.extend(rich_lines)
            if grow:
                parts.append(fx_text(TOWN_GROWTH_EFFECT, grow))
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
                parts.append(fx_text(effect, value))
            parts.extend(growth_lines)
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
            town.append(grow)
        entry = {"short": EST_SHORT.get(key, spec["name"]), "name": spec["name"], "slot": spec["slot"], "tiers": list(spec["tiers"]), "cost": cost, "turns": turns,
                 "wealth": wealth, "goods": goods, "fx": words, "text": spec["text"], "town": town}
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
                   or (("monast" in k or "monest" in k or "khanqah" in k) and "religion" in k and not k.startswith(("bel_", "cha_"))))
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
            if techs:
                missing = [tree for tree in EST_TECH_TREES if not any(x.startswith(tree) for x in techs)]
                if missing:
                    short_trees.append(f"{key} {i + 1}: {','.join(missing)}")
            for x in techs:
                tech_names[x] = game_loc.get(f"technologies_onscreen_name_{x}") or x
            per.append(techs)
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
    out = data[:first - 4] + struct.pack("<I", 8) + data[first:end] + copy + data[end:]
    return out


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
    return _solid_png(rgba)


def _solid_png(rgba, size=4) -> bytes:
    import zlib
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + bytes(rgba) * size for _ in range(size))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def _style_layout(data: bytes, index: int, image: str, width: int, height: int) -> bytes:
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


def _style_files(relative_paths, read):
    template = next((rel for rel in relative_paths if rel.replace("\\", "/").casefold() == STYLE_TEMPLATE), None)
    if template is None:
        return []
    data = read(template)
    files = []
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
    # 0.8.4: the pictures are copies of MK1212's art in our own skin folder
    # (added with the tables); pointing at the art where MK1212 keeps it drew
    # white cards in the game
    for icon in sorted({i for tiers in EST_ICONS.values() for i in tiers}):
        for prefix, size, art in (("sotr_est_", EST_CARD, "sotr_est_"), ("sotr_estbig_", EST_BIG, "sotr_estbig_"),
                                  ("sotr_estmid_", EST_MID, "sotr_estbig_"), ("sotr_estsm_", EST_SMALL, "sotr_est_")):
            files.append((f"ui/new/{prefix}{icon}", _style_layout(data, index, f"{art}{icon}.png", *size),
                          f"{SOTR_NAME} {SOTR_VERSION}: estate picture {icon}"))
            index += 1
    return files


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


def pack_changes(relative_paths: set[str], read, extra_file=None):
    """Database changes for one source pack.

    ``read(relative_path)`` returns a file's bytes; ``extra_file(name)`` returns
    the bytes of a file shipped with State of the Realm. Returns (edits,
    additions): edits replace MK1212's own files; additions are new files.
    Only the pack that carries MK1212's building_levels table is changed.
    """
    layout_edits = []
    layout = next((rel for rel in relative_paths if rel.replace("\\", "/").casefold() == LAYOUT_PATH), None)
    if layout is not None:
        layout_edits.append((layout, _layout_market_button(read(layout)),
                             f"{SOTR_NAME} {SOTR_VERSION}: market button in the button bar beside Decisions"))
    if BUILDING_LEVELS[0] not in relative_paths:
        return layout_edits, _style_files(relative_paths, read)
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
    edits = t.edits() + layout_edits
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
    additions += [("text/db/sotr_state_of_the_realm.loc", write_loc(LOCALISATION),
                  f"{SOTR_NAME} {SOTR_VERSION}: localisation")]
    for path, (data, label) in NEW_TABLES.items():
        additions.append((path, data, f"{SOTR_NAME} {SOTR_VERSION}: {label}"))
    if extra_file is not None:
        for path, name in EXTRA_FILES.items():
            additions.append((path, extra_file(name), f"{SOTR_NAME} {SOTR_VERSION}: icon {name}"))
    return edits, additions
