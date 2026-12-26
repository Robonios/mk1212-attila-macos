#!/usr/bin/env python3
"""Read-only: copy what State of the Realm needs to put an icon of its good over
each trade node, out of ATTILA's own data packs into ~/attila-diag/marker-export/:
- the map markers' effects (vfx/ui_vfx_*.xml) and every effect and texture they name;
- where the campaign map keeps its own effects and scenery
  (terrain/campaigns/main_attila_map/*.markers).
Also writes markers.txt, a list of every file in those two folders.
Changes nothing in the game or the packs.

Run: python3 ~/Robotniks/mk1212-attila-macos/scripts/marker-export.py"""
import importlib.util, json, pathlib, sys

H = pathlib.Path.home()
MINES = ("vfx/campaign_vfx_gold_mines", "vfx/campaign_vfx_silver_mines", "vfx/campaign_vfx_famous_battles")
MAP = "terrain/campaigns/main_attila_map/"
LIMIT, EACH = 150_000_000, 40_000_000


def path_of(entry):
    return entry.relative_path.replace("\\", "/").lower()


def is_marker(path):
    """A map marker's effect, or an effect that stands over a place on the map."""
    return path.endswith(".xml") and path.startswith(("vfx/ui_vfx_",) + MINES)


def is_place(path):
    """A list of what stands where on the campaign map."""
    return path.startswith(MAP) and path.endswith(".markers")


def is_named(path, text):
    """An effect's file whose name, without its ending, stands in the text."""
    stem = path.rsplit("/", 1)[-1].split(".", 1)[0]
    return path.startswith("vfx/") and len(stem) > 5 and stem in text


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
    found = []
    for pack in packs:
        try:
            _, entries = t.read_pack(pack)
        except Exception as exc:
            print(f"skipped {pack.name}: {exc}")
            continue
        found += [(pack, e) for e in entries if path_of(e).startswith(("vfx/", MAP))]
    done, size = set(), 0

    def copy(pack, e):
        """The file's own text, for the names in it."""
        nonlocal size
        path = path_of(e)
        done.add(path)
        if e.size > EACH or size + e.size > LIMIT:
            print(f"too large, left out: {path}")
            return ""
        with pack.open("rb") as stream:
            data = t.read_entry(stream, e)
        out = target / path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        size += e.size
        return data.replace(b"\0", b"").decode("utf-8", "replace").lower() if path.endswith((".xml", ".markers")) else ""

    text = "ui_icons_diffuse"
    for pack, e in found:
        if is_marker(path_of(e)) or is_place(path_of(e)):
            text += copy(pack, e)
    while True:   # what they name, and what that names in turn
        more = [(p, e) for p, e in found if path_of(e) not in done and is_named(path_of(e), text)]
        if not more:
            break
        for pack, e in more:
            text += copy(pack, e)
    (target / "markers.txt").write_text("\n".join(sorted(f"{p.name}\t{path_of(e)}\t{e.size}" for p, e in found)) + "\n")
    places = sorted(p for p in done if is_place(p))
    print(f"Copied {len(done)} files ({size // 1024} KB) of {len(found)} in {len(packs)} packs to {target}")
    print("The campaign map's own lists: " + (", ".join(p.rsplit("/", 1)[-1] for p in places) or "none found"))


if __name__ == "__main__":
    main()
