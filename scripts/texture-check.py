#!/usr/bin/env python3
"""Read-only: check the launcher's newest profile for the blue-texture problem.
1. Is each content clone's pack index still in order?
2. Copy a few repaired textures, with MK1212's originals, to ~/attila-diag/texture-check/.
Changes nothing."""
import sys, json, pathlib, importlib.util
H = pathlib.Path.home()
src = H / "mk1212-review/src"
spec = importlib.util.spec_from_file_location("t", str(src / "mk1212_mac_tool.py"))
t = importlib.util.module_from_spec(spec); sys.modules["t"] = t; spec.loader.exec_module(t)
state = json.loads((t.DEFAULT_STATE / "state.json").read_text())
prof = sorted(state["profiles"].values(), key=lambda x: x.get("created_at", ""))[-1]
cache = pathlib.Path(prof["cache_dir"])
out_dir = H / "attila-diag/texture-check"; out_dir.mkdir(parents=True, exist_ok=True)
lines = [f"profile {prof['key']} {prof.get('compatibility_revision')} {prof.get('created_at')}"]
key = lambda s: s.casefold().replace("\\", "/")
for f in prof["files"]:
    if f["kind"] != "content_pack":
        continue
    _, entries = t.read_pack(cache / f["cache_relative_path"])
    names = [e.internal_path for e in entries]
    bad = [(a, b) for a, b in zip(names, names[1:]) if key(a) > key(b)]
    disabled = [n for n in names if n.lower().endswith((".ddr", ".ddq", ".ddp")) or "/~" in key(n) or key(n).startswith("~")]
    lines.append(f"{f['relative_path']}: {len(names)} entries, {len(bad)} out of order, {len(disabled)} disabled")
    for a, b in bad[:5]:
        lines.append(f"    out of order: {a}  >  {b}")
    for n in disabled[:3]:
        lines.append(f"    disabled: {n}")
# repaired samples
wanted = ["sassanid_diffuse.dds", "acacia_diffuse.dds"]
repairs = [r for r in prof.get("dds_repairs", []) if "->" in r["reason"]]
picks = [r for r in repairs if any(r["path"].lower().endswith(w) for w in wanted)]
picks += [r for r in repairs if "campaign/settlements" in r["path"].replace("\\", "/").lower()][:3]
picks += [r for r in repairs if "battleterrain" in r["path"].lower()][:2]
seen = set()
for f in prof["files"]:
    if f["kind"] != "repair_pack":
        continue
    _, entries = t.read_pack(cache / f["cache_relative_path"])
    by = {e.relative_path.lower(): e for e in entries}
    with (cache / f["cache_relative_path"]).open("rb") as st:
        for r in picks:
            k = r["path"].replace("\\", "/").lower()
            if k in by and k not in seen:
                seen.add(k)
                name = k.replace("/", "__")
                (out_dir / ("repaired__" + name)).write_bytes(t.read_entry(st, by[k]))
                lines.append(f"repaired copy: {k} | {r['reason']}")
# originals from the source packs
for record in state.get("source_packs", []):
    pack = pathlib.Path(record["path"])
    if not pack.exists():
        continue
    _, entries = t.read_pack(pack)
    by = {e.relative_path.replace("\\", "/").lower(): e for e in entries}
    with pack.open("rb") as st:
        for k in list(seen):
            if k in by and not (out_dir / ("original__" + k.replace("/", "__"))).exists():
                (out_dir / ("original__" + k.replace("/", "__"))).write_bytes(t.read_entry(st, by[k]))
                lines.append(f"original copy: {k} from {pack.name}")
(out_dir / "report.txt").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
print(f"\nCopies and report in {out_dir}")
