#!/usr/bin/env python3
"""Read-only: do the textures MK1212's models point to exist, with the exact spelling?
Scans every model (.rigid_model_v2) in the packs the launcher uses for the texture
paths written inside it, and checks each against every texture in those packs and
in the base game: found exactly, found only with different capital letters, or
not found at all. Writes ~/attila-diag/texture-refs.txt. Changes nothing."""
import sys, re, json, pathlib, importlib.util, collections
H = pathlib.Path.home()
src = H / "mk1212-review/src"
spec = importlib.util.spec_from_file_location("t", str(src / "mk1212_mac_tool.py"))
t = importlib.util.module_from_spec(spec); sys.modules["t"] = t; spec.loader.exec_module(t)
state = json.loads((t.DEFAULT_STATE / "state.json").read_text())
norm = lambda p: p.replace("\\", "/")
exact, folded = set(), set()
packs = [pathlib.Path(r["path"]) for r in state.get("source_packs", [])]
data = pathlib.Path(state["game_root"]) / "TotalWarAttilaData/data"
stock = [p for p in sorted(data.glob("*.pack")) if p.name in t.STOCK_PACK_NAMES]
for pack in packs + stock:
    if not pack.exists():
        continue
    try:
        _, entries = t.read_pack(pack)
    except Exception:
        continue
    for e in entries:
        if e.relative_path.lower().endswith(".dds"):
            exact.add(norm(e.relative_path)); folded.add(norm(e.relative_path).casefold())
pattern = re.compile(rb"[A-Za-z0-9_/\\ .()-]{6,250}\.dds", re.I)
counts = collections.Counter()
examples = collections.defaultdict(list)
for pack in packs:
    if not pack.exists():
        continue
    _, entries = t.read_pack(pack)
    with pack.open("rb") as st:
        for e in entries:
            if not e.relative_path.lower().endswith(".rigid_model_v2"):
                continue
            blob = t.read_entry(st, e)
            for m in set(pattern.findall(blob)):
                ref = norm(m.decode("ascii", "replace")).lstrip("/")
                if ref in exact:
                    kind = "found exactly"
                elif ref.casefold() in folded:
                    kind = "found only with different capitals"
                else:
                    kind = "not found anywhere"
                counts[kind] += 1
                if kind != "found exactly" and len(examples[kind]) < 60:
                    examples[kind].append(f"{ref}   (in {e.relative_path} of {pack.name})")
lines = [f"{n:8d}  {k}" for k, n in counts.most_common()]
for k, ex in examples.items():
    lines.append(f"-- {k}, first {len(ex)}:")
    lines += ["    " + x for x in ex]
(H / "attila-diag/texture-refs.txt").write_text("\n".join(lines) + "\n")
print("\n".join(lines[:40]))
print(f"\nFull report: {H / 'attila-diag/texture-refs.txt'}")
