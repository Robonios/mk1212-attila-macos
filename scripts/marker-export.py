#!/usr/bin/env python3
"""Read-only: copy the base game's campaign map markers (the arrows and rings
over trade nodes) out of ATTILA's own data packs into ~/attila-diag/marker-export/,
so that State of the Realm can make markers of its own with each node's good.
The markers are small effect files, vfx/ui_vfx_*.xml, and the textures they name.
Changes nothing in the game or the packs.

Run: python3 ~/Robotniks/mk1212-attila-macos/scripts/marker-export.py"""
import importlib.util, json, pathlib, sys

H = pathlib.Path.home()
MINES = ("vfx/campaign_vfx_gold_mines", "vfx/campaign_vfx_silver_mines", "vfx/campaign_vfx_famous_battles")
LIMIT, EACH = 60_000_000, 6_000_000


def path_of(entry):
    return entry.relative_path.replace("\\", "/").lower()


def is_marker(path):
    """A map marker's effect, the interface's library of effects, or an effect that stands over a place."""
    return path.endswith(".xml") and (path.startswith(("vfx/ui_vfx_", "vfx/library_ui")) or path.startswith(MINES))


def is_named(path, text):
    """An effect's file whose name, with or without its ending, stands in the markers' text."""
    if not path.startswith("vfx/") or is_marker(path):
        return False
    stem = path.rsplit("/", 1)[-1].split(".", 1)[0]
    return len(stem) > 5 and stem in text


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
    found, count, size, text = [], 0, 0, ""
    for pack in packs:
        try:
            _, entries = t.read_pack(pack)
        except Exception as exc:
            print(f"skipped {pack.name}: {exc}")
            continue
        found += [(pack, e) for e in entries if path_of(e).startswith("vfx/")]

    def copy(pack, e):
        nonlocal count, size
        if e.size > EACH or size + e.size > LIMIT:
            print(f"too large, left out: {path_of(e)}")
            return b""
        with pack.open("rb") as stream:
            data = t.read_entry(stream, e)
        out = target / path_of(e)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        count += 1; size += e.size
        return data

    for pack, e in found:   # the markers themselves
        if is_marker(path_of(e)):
            text += copy(pack, e).replace(b"\0", b"").decode("utf-8", "replace").lower()
    for pack, e in found:   # and the textures and effects they name
        if is_named(path_of(e), text):
            copy(pack, e)
    (target / "markers.txt").write_text("\n".join(sorted(f"{p.name}\t{path_of(e)}\t{e.size}" for p, e in found)) + "\n")
    print(f"Copied {count} marker files ({size // 1024} KB) of {len(found)} effects in {len(packs)} packs to {target}")


if __name__ == "__main__":
    main()
