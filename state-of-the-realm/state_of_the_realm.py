"""State of the Realm: a campaign-mechanics submod for Medieval Kingdoms 1212.

Version 0.1 applies bug fixes to MK1212's campaign Lua at install time.
Version 0.2 adds database changes: gold as a tradeable good, and resource
requirements on the final tier of great Christian religious buildings.

Every patch is an exact byte substitution with a required match count.
If MK1212 changes a file so an anchor no longer matches, the patch refuses
to apply rather than editing a file it does not recognise. Nothing here
touches the original Workshop packs; patched copies go into the launcher's
profile cache like every other repair.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

SOTR_NAME = "State of the Realm"
SOTR_VERSION = "0.2.0"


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


def write_loc(entries: dict[str, str]) -> bytes:
    out = b"\xff\xfeLOC\x00" + struct.pack("<II", 1, len(entries))
    for key, text in entries.items():
        out += _encode("W", key) + _encode("W", text) + b"\x01"
    return out


# Schemas, decoded from MK1212's own tables and checked by exact byte count.
BUILDING_LEVELS = ("db/building_levels_tables/building_levels",
                   "SSIII" "IS" "IIIIIBBB" "O" "B" "O" "I" "BOS" "BIIB" "BO")
BUILDING_LEVELS_RESOURCE = 17
SCHEMAS = {
    "commodities": "SFF",
    "effects": "SOIO",
    "effect_bonus_value_resource_junction": "SSS",
    "building_effects_junction": "SSSFFF",
}

GOLD_EFFECT = "sotr_effect_region_resource_gold_production"
GREAT_CHRISTIAN_BUILDINGS = (
    "att_bld_eos_religion_east_church_major_4",
    "att_bld_eos_religion_east_church_major_faction_4",
    "att_bld_religion_catholic_irish_major_monestary_4",
    "att_bld_religion_catholic_major_church_4",
    "att_bld_religion_catholic_major_monestary_4",
    "att_bld_religion_orthodox_major_church_4",
    "att_bld_religion_orthodox_major_ikon_4",
    "att_bld_religion_orthodox_major_monestary_4",
    "mk_bld_religion_bogomilism_major_church_4",
    "mk_bld_religion_bogomilism_major_monastery_4",
    "mk_bld_religion_cathar_major_church_4",
    "mk_bld_religion_cathar_major_monastery_4",
    "mk_bld_religion_eastern_major_church_3",
    "mk_bld_religion_eastern_major_ikon_3",
    "mk_bld_religion_eastern_major_monastery_3",
)
BEESWAX = "res_att_gems"  # MK1212 displays this resource as Beeswax

ADDITIONS = {
    # table folder: rows
    "commodities": [["res_att_gold", 28.0, 1.0]],  # silver is 14
    "effects": [[GOLD_EFFECT, "resource_positive.png", 1, "resource_negative.png"]],
    "effect_bonus_value_resource_junction": [[GOLD_EFFECT, "production", "res_att_gold"]],
    "building_effects_junction": [
        ["att_bld_all_resources_gold_1", GOLD_EFFECT, "building_to_building_own", 20.0, 5.0, 0.0],
        ["att_bld_all_resources_gold_mine_2", GOLD_EFFECT, "building_to_building_own", 40.0, 10.0, 0.0],
        ["att_bld_all_resources_gold_mine_3", GOLD_EFFECT, "building_to_building_own", 60.0, 15.0, 0.0],
        ["att_bld_all_resources_gold_mine_4", GOLD_EFFECT, "building_to_building_own", 80.0, 20.0, 0.0],
    ],
}
LOCALISATION = {
    f"effects_description_{GOLD_EFFECT}": "Resource production: %n gold",
}


def pack_changes(relative_paths: set[str], read) -> tuple[list[tuple[str, bytes, str]], list[tuple[str, bytes, str]]]:
    """Database changes for one source pack.

    ``read(relative_path)`` returns a file's bytes. Returns (edits, additions):
    edits replace an existing file; additions are new files. Only the pack that
    carries MK1212's building_levels table is changed.
    """
    path, schema = BUILDING_LEVELS
    if path not in relative_paths:
        return [], []
    edits, additions = [], []

    data = read(path)
    rows = read_table(data, schema)
    by_key = {row[0]: row for row in rows}
    for key in GREAT_CHRISTIAN_BUILDINGS:
        row = by_key.get(key)
        if row is None:
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: building level {key} no longer exists in MK1212")
        if row[BUILDING_LEVELS_RESOURCE] not in (None, BEESWAX):
            raise PatchError(f"{SOTR_NAME} {SOTR_VERSION}: {key} already requires "
                             f"{row[BUILDING_LEVELS_RESOURCE]}; refusing to replace it")
        row[BUILDING_LEVELS_RESOURCE] = BEESWAX
    rebuilt = write_table(data, schema, rows)
    if read_table(rebuilt, schema) != rows:
        raise PatchError(f"{SOTR_NAME}: building_levels did not round-trip")
    edits.append((path, rebuilt, f"{SOTR_NAME} {SOTR_VERSION} [beeswax-churches]: "
                  f"{len(GREAT_CHRISTIAN_BUILDINGS)} great Christian religious buildings now need Beeswax at their final tier"))

    for table, new_rows in ADDITIONS.items():
        template_path = next((p for p in sorted(relative_paths)
                              if p.startswith(f"db/{table}_tables/")), None)
        if template_path is None:
            raise PatchError(f"{SOTR_NAME}: no {table} table to take a header from")
        template = read(template_path)
        read_table(template, SCHEMAS[table])  # proves the schema still matches MK1212
        additions.append((f"db/{table}_tables/sotr_state_of_the_realm",
                          write_table(template, SCHEMAS[table], new_rows),
                          f"{SOTR_NAME} {SOTR_VERSION} [gold-trade]: added {len(new_rows)} {table} row(s)"))
    additions.append(("text/db/sotr_state_of_the_realm.loc", write_loc(LOCALISATION),
                      f"{SOTR_NAME} {SOTR_VERSION}: localisation"))
    return edits, additions
