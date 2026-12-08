#!/usr/bin/env python3
"""Read-only: copy files of one type out of the packs the launcher uses into
~/attila-diag/<type>-export/. Usage: python3 pack-export.py lua   (or: xml, txt, loc)
Changes nothing in the game or the packs."""
import sys, json, pathlib, importlib.util
H = pathlib.Path.home()
src = H / "mk1212-review/src"
spec = importlib.util.spec_from_file_location("t", str(src / "mk1212_mac_tool.py"))
t = importlib.util.module_from_spec(spec); sys.modules["t"] = t; spec.loader.exec_module(t)
kind = (sys.argv[1] if len(sys.argv) > 1 else "lua").lstrip(".").lower()
state = json.loads((t.DEFAULT_STATE / "state.json").read_text())
target = H / f"attila-diag/{kind}-export"
count = 0
for record in state.get("source_packs", []):
    pack = pathlib.Path(record["path"])
    if not pack.exists():
        continue
    _, entries = t.read_pack(pack)
    with pack.open("rb") as st:
        for e in entries:
            if e.relative_path.lower().endswith("." + kind) and e.size < 20_000_000:
                out = target / pack.stem / e.relative_path.replace("\\", "/")
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(t.read_entry(st, e)); count += 1
print(f"Copied {count} .{kind} files to {target}")
