#!/usr/bin/env python3
"""Read-only: report what the launcher's active profile contains for State of the Realm.
Writes ~/attila-diag/sotr-diag.txt. Changes nothing."""
import sys, json, hashlib, pathlib, importlib.util
H = pathlib.Path.home()
src = H / "mk1212-review/src"
spec = importlib.util.spec_from_file_location("t", str(src / "mk1212_mac_tool.py"))
t = importlib.util.module_from_spec(spec); sys.modules["t"] = t; spec.loader.exec_module(t)
s = t.state_of_the_realm
out = []
p = lambda *a: out.append(" ".join(str(x) for x in a))
state_dir = t.DEFAULT_STATE
state = json.loads((state_dir / "state.json").read_text())
p("module", s.SOTR_VERSION, "revision", t.PROFILE_COMPATIBILITY_REVISION)
p("game_root", state.get("game_root"))
profiles = state.get("profiles", {})
for key, prof in profiles.items():
    p("profile", key, prof.get("compatibility_revision"), prof.get("created_at"))
prof = sorted(profiles.values(), key=lambda x: x.get("created_at", ""))[-1]
p("newest profile", prof["key"], prof.get("compatibility_revision"))
for r in prof.get("texture_case_fixes", []):
    p("  texture paths corrected:", r["pack"], r["models"], "models,", r["paths"], "paths")
for r in prof.get("dds_repairs", []):
    p("  dds_repair", r["path"], "|", r["reason"][:200])
for r in prof.get("db_repairs", []):
    p("  db_repair", r["path"], "|", r["reason"][:160])
cache = pathlib.Path(prof["cache_dir"])
for f in prof["files"]:
    if f["kind"] != "lua":
        p("  file", f["kind"], f["relative_path"], f["size"])
def tables_in(pack):
    meta, entries = t.read_pack(pack)
    return {e.relative_path: e for e in entries}, pack
for f in prof["files"]:
    if f["kind"] == "repair_pack" and "compbuild" in f["relative_path"]:
        pack = cache / f["cache_relative_path"]
        by, _ = tables_in(pack)
        p("overlay", pack.name, "entries:", len(by))
        with pack.open("rb") as st:
            def rows(rel, table):
                return s.read_table(t.read_entry(st, by[rel]), s.SCHEMAS[table])
            fx = rows("db/building_effects_junction_tables/building_effects_junction", "building_effects_junction")
            p("  mint silver production rows:", [r for r in fx if r[0].startswith("mk_bld_all_resources_silver") and "production" in r[1]])
            p("  silver mine rows:", sum(r[0].startswith("sotr_bld_all_resources_silver") for r in fx))
            cm = rows("db/commodities_tables/commodities", "commodities")
            p("  commodities gold:", [r for r in cm if r[0] == "res_att_gold"])
            rs = rows("db/resources_tables/resources", "resources")
            p("  resources gold:", [r for r in rs if r[0] == "res_att_gold"])
            sl = rows("db/slot_template_to_building_superchain_junctions_tables/slot_template_to_building_superchain_junctions", "slot_template_to_building_superchain_junctions")
            p("  silver mining templates:", [r for r in sl if r[0] == s.SILVER_SUPERCHAIN])
            bl = rows("db/building_levels_tables/building_levels", "building_levels")
            import collections, re
            kinds = collections.Counter(re.sub(r"sotr_bld_[a-z]+kingdoms_", "", r[0])[:-2] for r in bl if r[0].startswith("sotr_"))
            p("  new levels by kind:", dict(kinds))
            up = rows("db/building_upgrades_junction_tables/building_upgrades_junction", "building_upgrades_junction")
            for k in ("wes", "cen", "ara", "ibe"):
                p(f"  {k} farm upgrades:", [b for a, b in up if a == f"mk_bld_{k}kingdoms_agriculture_generic_1"])
            cv = rows("db/building_culture_variants_tables/building_culture_variants", "building_culture_variants")
            p("  flax variants (wes):", [r for r in cv if r[0].startswith("sotr_bld_weskingdoms_agriculture_flax")])
for f in prof["files"]:
    if f["kind"] == "content_pack" and "compbuild" in f["relative_path"]:
        by, _ = tables_in(cache / f["cache_relative_path"])
        stray = [r for r in by if r.startswith(("db/", "text/")) and "/~" in r]
        moved = [r for r in by if r.startswith("~")]
        p("content clone", f["relative_path"], "disabled files still inside db/ or text/:", stray, "moved out:", len(moved))
# Live Workshop compbuild vs the 4 November baseline
for rec in state.get("sources", state.get("source_packs", [])) if isinstance(state.get("sources"), list) else prof["source_packs"]:
    if "compbuild" in rec.get("name", rec.get("path", "")):
        live = pathlib.Path(rec["path"])
        p("live compbuild", live, live.stat().st_size, live.stat().st_mtime)
# Which packs in the game data folder carry these tables (priority check)
data = pathlib.Path(state["data_root"])
for pack in sorted(data.glob("*.pack")):
    try:
        by, _ = tables_in(pack)
    except Exception as e:
        continue
    hits = [r for r in by if r.startswith(("db/commodities_tables", "db/building_effects_junction_tables", "db/slot_template_to_building_superchain"))]
    if hits:
        p("data pack", pack.name, hits)
manifest = pathlib.Path(state["manifest"]).read_text(errors="replace").splitlines()
p("manifest lines mentioning zzz:", [l for l in manifest if "zzz" in l][:10])
(H / "attila-diag/sotr-diag.txt").write_text("\n".join(out) + "\n")
print("\n".join(out))
