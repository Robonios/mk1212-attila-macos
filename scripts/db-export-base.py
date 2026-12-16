#!/usr/bin/env python3
"""Read-only: copy the base game's database tables (db/...) and their texts
(text/db/...) out of ATTILA's own data packs into ~/attila-diag/db-export-base/,
so State of the Realm can be built against the base game's agents, effects and
other tables. Changes nothing in the game or the packs."""
import sys, json, pathlib, importlib.util
H = pathlib.Path.home()
src = H / "mk1212-review/src"
spec = importlib.util.spec_from_file_location("t", str(src / "mk1212_mac_tool.py"))
t = importlib.util.module_from_spec(spec); sys.modules["t"] = t; spec.loader.exec_module(t)
state = json.loads((t.DEFAULT_STATE / "state.json").read_text())
root = pathlib.Path(state.get("game_root") or "")
target = H / "attila-diag/db-export-base"
packs = sorted(p for p in root.rglob("*.pack")
               if p.name.lower().startswith(("data", "local_en")) and "mk1212" not in str(p).lower())
if not packs:
    sys.exit(f"No base-game data packs found under {root}")
count = size = 0
for pack in packs:
    try:
        _, entries = t.read_pack(pack)
    except Exception as exc:
        print(f"skipped {pack.name}: {exc}")
        continue
    with pack.open("rb") as st:
        for e in entries:
            rel = e.relative_path.replace("\\", "/")
            low = rel.lower()
            if not (low.startswith("db/") or low.startswith("text/db/")):
                continue
            out = target / pack.stem / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(t.read_entry(st, e))
            count += 1; size += e.size
(target / "game_root.txt").write_text(str(root))
print(f"Copied {count} database files ({size // 1024} KB) from {len(packs)} base-game packs to {target}")
