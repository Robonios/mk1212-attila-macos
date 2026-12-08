#!/usr/bin/env python3
"""Read-only: copy MK1212's interface layouts (ui/...) out of the packs the
launcher uses into ~/attila-diag/ui-export/, for designing new panels.
Changes nothing in the game or the packs."""
import sys, json, pathlib, importlib.util
H = pathlib.Path.home()
src = H / "mk1212-review/src"
spec = importlib.util.spec_from_file_location("t", str(src / "mk1212_mac_tool.py"))
t = importlib.util.module_from_spec(spec); sys.modules["t"] = t; spec.loader.exec_module(t)
state = json.loads((t.DEFAULT_STATE / "state.json").read_text())
target = H / "attila-diag/ui-export"
count = size = 0
for record in state.get("source_packs", []):
    pack = pathlib.Path(record["path"])
    if not pack.exists():
        continue
    _, entries = t.read_pack(pack)
    with pack.open("rb") as st:
        for e in entries:
            rel = e.relative_path.replace("\\", "/")
            low = rel.lower()
            if not low.startswith("ui/") or low.endswith((".dds", ".wav", ".mp4", ".ca_vp8")):
                continue
            if e.size > 3_000_000:
                continue
            out = target / pack.stem / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(t.read_entry(st, e))
            count += 1; size += e.size
print(f"Copied {count} interface files ({size // 1024} KB) to {target}")
