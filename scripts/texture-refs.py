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
by_folder = collections.Counter()
by_pair = collections.Counter()
spelled = {}
for x in exact:
    spelled.setdefault(x.casefold(), x)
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
                if kind == "found only with different capitals":
                    by_folder["/".join(norm(e.relative_path).split("/")[:3]).lower()] += 1
                    actual = spelled.get(ref.casefold(), "")
                    diff = next((i for i, (a, b) in enumerate(zip(ref, actual)) if a != b), 0)
                    start = ref.rfind("/", 0, diff) + 1
                    end = ref.find("/", diff)
                    end = len(ref) if end < 0 else end
                    by_pair[f"{ref[start:end]} -> {actual[start:end]}"] += 1
                if kind != "found exactly" and len(examples[kind]) < 60:
                    examples[kind].append(f"{ref}   (in {e.relative_path} of {pack.name})")
lines = [f"{n:8d}  {k}" for k, n in counts.most_common()]
lines.append("-- references with different capitals, by the folder of the model that holds them:")
for folder, n in by_folder.most_common(25):
    lines.append(f"    {n:7d}  {folder}")
lines.append("-- how the spellings differ (model's spelling -> file's spelling), most common:")
for pair, n in by_pair.most_common(15):
    lines.append(f"    {n:7d}  {pair}")
for k, ex in examples.items():
    lines.append(f"-- {k}, first {len(ex)}:")
    lines += ["    " + x for x in ex]
(H / "attila-diag/texture-refs.txt").write_text("\n".join(lines) + "\n")
print("\n".join(lines[:40]))
print(f"\nFull report: {H / 'attila-diag/texture-refs.txt'}")
