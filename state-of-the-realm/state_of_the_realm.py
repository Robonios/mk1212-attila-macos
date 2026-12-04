"""State of the Realm: a campaign-mechanics submod for Medieval Kingdoms 1212.

Version 0.1 applies bug fixes to MK1212's campaign Lua at install time.

Every patch is an exact byte substitution with a required match count.
If MK1212 changes a file so an anchor no longer matches, the patch refuses
to apply rather than editing a file it does not recognise. Nothing here
touches the original Workshop packs; patched copies go into the launcher's
profile cache like every other repair.
"""
from __future__ import annotations

from dataclasses import dataclass

SOTR_NAME = "State of the Realm"
SOTR_VERSION = "0.1.0"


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
