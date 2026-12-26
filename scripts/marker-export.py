#!/usr/bin/env python3
"""Read-only: copy the base game's campaign map markers (the arrows and rings
over trade nodes) out of ATTILA's own data packs into ~/attila-diag/marker-export/,
so that State of the Realm can make markers of its own with each node's good.
Also writes markers.txt, a list of every effect file the packs hold.
Changes nothing in the game or the packs.

Run: python3 ~/Robotniks/mk1212-attila-macos/scripts/marker-export.py"""
import importlib.util, json, pathlib, sys

H = pathlib.Path.home()
MARKERS = ("move_to_vfx", "select_vfx", "look_at_vfx", "objective_vfx", "pointer")
EFFECTS = (".vfx", ".csc", ".cs2", ".cs2.parsed", ".variantmeshdefinition", ".rigid_model_v2", ".wsmodel", ".xml", ".anim", ".dds", ".txt")
LIMIT, EACH = 60_000_000, 6_000_000


def main(root=None, target=None):
    src = H / "mk1212-review/src"
    spec = importlib.util.spec_from_file_location("t", str(src / "mk1212_mac_tool.py"))
    t = importlib.util.module_from_spec(spec); sys.modules["t"] = t; spec.loader.exec_module(t)
    if root is None:
        state = json.loads((t.DEFAULT_STATE / "state.json").read_text())
        root = pathlib.Path(state.get("game_root") or "")
    target = target or H / "attila-diag/marker-export"
    packs = sorted(p for p in root.rglob("*.pack") if "mk1212" not in str(p).lower())
    if not packs:
        sys.exit(f"No game data packs found under {root}")
    target.mkdir(parents=True, exist_ok=True)
    listing, count, size = [], 0, 0
    entries_of = []
    for pack in packs:
        try:
            _, entries = t.read_pack(pack)
        except Exception as exc:
            print(f"skipped {pack.name}: {exc}")
            continue
        entries_of.append((pack, entries))

    def copy(pack, e):
        nonlocal count, size
        if e.size > EACH or size + e.size > LIMIT:
            return b""
        with pack.open("rb") as stream:
            data = t.read_entry(stream, e)
        out = target / e.relative_path.replace("\\", "/")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        count += 1; size += e.size
        return data

    # first the markers themselves, then whatever file names they mention
    named = b""
    for pack, entries in entries_of:
        for e in entries:
            low = e.relative_path.replace("\\", "/").lower()
            if low.endswith((".vfx", ".csc")) or "vfx" in low.split("/")[0]:
                listing.append(f"{pack.name}\t{low}\t{e.size}")
            if any(m in low for m in MARKERS) and low.endswith(EFFECTS):
                named += copy(pack, e).lower()
    for pack, entries in entries_of:
        for e in entries:
            low = e.relative_path.replace("\\", "/").lower()
            name = low.rsplit("/", 1)[-1]
            if low.endswith(EFFECTS) and len(name) > 8 and not any(m in low for m in MARKERS) and name.encode() in named:
                copy(pack, e)
    (target / "markers.txt").write_text("\n".join(sorted(listing)) + "\n")
    print(f"Copied {count} marker files ({size // 1024} KB) and listed {len(listing)} effects from {len(entries_of)} packs, in {target}")


if __name__ == "__main__":
    main()
