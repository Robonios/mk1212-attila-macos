#!/usr/bin/env python3
"""Build State of the Realm as an ordinary ATTILA mod pack.

The pack is made on your own machine, from the MK1212 files you subscribe to:
MK1212's files are read, never changed, and nothing is downloaded. The result,
state_of_the_realm.pack, goes in the game's data folder, where a mod manager
finds it like any other mod. Put it above MK1212's own packs.

    python3 build_pack.py              build it and put it in the game's data folder
    python3 build_pack.py --out FILE   build it somewhere else
    python3 build_pack.py --remove     take it out of the game's data folder

Build it again after MK1212 updates, or after State of the Realm does.
Needs Python 3.9 or newer, and nothing else.
"""
from __future__ import annotations

import argparse
import os
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import state_of_the_realm as sotr  # noqa: E402

APP_ID = "325610"
PACK_NAME = "state_of_the_realm.pack"
MOD_PACK = 3
# MK1212's packs, highest priority first, by Workshop item.
MK1212_PACKS = (
    ("1934544571", "1-1212scripts.pack"),
    ("3010246623", "Custom cities beta.pack"),
    ("1429109380", "1212compbuild_v2.pack"),
)
# The game's own packs that State of the Realm copies a few interface icons from.
GAME_PACKS = {
    "blood.pack", "boot.pack", "charlemagne.pack", "data.pack", "models.pack", "models2.pack", "models3.pack",
    "movies.pack", "music.pack", "slavs.pack", "sound.pack", "terrain.pack", "terrain2.pack", "tiles.pack",
    "tiles2.pack", "tiles3.pack", "tiles4.pack", "local_en.pack", "local_en_shared_rome2.pack",
    "music_en_shared_rome2.pack",
}
# Left to the launcher on macOS, and as MK1212 made it on Windows, where it works.
LEAVE_ALONE = {"campaigns/main_attila/mk1212_change_capital.lua"}


class BuildError(RuntimeError):
    pass


def folded(path: str) -> str:
    return path.replace("\\", "/").casefold()


class Pack:
    """One of the game's .pack files (PFH4), read only."""

    def __init__(self, path: Path):
        self.path = path
        self.files: dict[str, tuple[str, int, int]] = {}   # folded path: (path, offset, size)
        with path.open("rb") as stream:
            head = stream.read(24)
            if len(head) != 24 or head[:4] != b"PFH4":
                raise BuildError(f"{path.name} is not a pack this script can read")
            _, self.kind, deps, dep_bytes, count, index_bytes = struct.unpack("<4s5I", head)
            if self.kind & ~0xF:
                raise BuildError(f"{path.name} has a compressed or encrypted index")
            stream.seek(24 + dep_bytes + 4)
            index = stream.read(index_bytes)
        at, offset = 0, 24 + dep_bytes + 4 + index_bytes
        for _ in range(count):
            size = struct.unpack_from("<I", index, at)[0]
            end = index.index(0, at + 4)
            raw = index[at + 4:end]
            try:
                name = raw.decode("utf-8")
            except UnicodeDecodeError:
                name = raw.decode("cp1252")
            self.files[folded(name)] = (name.replace("\\", "/"), offset, size)
            at, offset = end + 1, offset + size
        if offset != path.stat().st_size:
            raise BuildError(f"{path.name} is incomplete: let Steam finish downloading, then try again")

    def read(self, name: str) -> bytes:
        _, offset, size = self.files[folded(name)]
        with self.path.open("rb") as stream:
            stream.seek(offset)
            data = stream.read(size)
        if len(data) != size:
            raise BuildError(f"{self.path.name}: {name} is cut short")
        return data


def write_pack(path: Path, files: dict[str, bytes]) -> None:
    """Write a mod pack. The index is sorted, as the game expects."""
    names = sorted(files, key=lambda name: name.replace("/", "\\").lower())
    index = b"".join(struct.pack("<I", len(files[name])) + name.replace("/", "\\").encode("utf-8") + b"\0"
                     for name in names)
    part = path.with_name(path.name + ".part")
    with part.open("wb") as stream:
        stream.write(struct.pack("<4s5I", b"PFH4", MOD_PACK, 0, 0, len(names), len(index)))
        stream.write(struct.pack("<I", 0))
        stream.write(index)
        for name in names:
            stream.write(files[name])
    check = Pack(part)
    if check.kind != MOD_PACK or len(check.files) != len(names) or any(check.read(n) != files[n] for n in names):
        part.unlink()
        raise BuildError("the finished pack did not read back as written")
    os.replace(part, path)


def steam_folders() -> list[Path]:
    if sys.platform == "darwin":
        roots = [Path.home() / "Library/Application Support/Steam"]
    elif os.name == "nt":
        roots = [Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Steam"]
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
                roots.insert(0, Path(winreg.QueryValueEx(key, "SteamPath")[0]))
        except OSError:
            pass
    else:
        roots = [Path.home() / ".steam/steam", Path.home() / ".local/share/Steam"]
    found: list[Path] = []
    for root in roots:
        listed = root / "steamapps/libraryfolders.vdf"
        more = re.findall(r'"path"\s+"([^"]+)"', listed.read_text(errors="replace")) if listed.is_file() else []
        for folder in [root] + [Path(raw.replace("\\\\", "\\")) for raw in more]:
            if (folder / "steamapps").is_dir() and folder.resolve() not in found:
                found.append(folder.resolve())
    return found


def game_data(given: str | None) -> Path:
    """The folder that holds the game's own packs."""
    if given:
        places = [Path(given).expanduser()]
    else:
        places = []
        for folder in steam_folders():
            manifest = folder / f"steamapps/appmanifest_{APP_ID}.acf"
            match = re.search(r'"installdir"\s+"([^"]+)"', manifest.read_text(errors="replace")) if manifest.is_file() else None
            if match:
                places.append(folder / "steamapps/common" / match.group(1))
    for place in places:
        for data in (place / "TotalWarAttilaData/data", place / "data", place):
            if (data / "data.pack").is_file():
                return data
    raise BuildError("Total War: ATTILA was not found. Give its folder with --game")


def mk1212_packs(given: str | None) -> list[Pack]:
    places = [Path(given).expanduser()] if given else [f / f"steamapps/workshop/content/{APP_ID}" for f in steam_folders()]
    packs = []
    for item, name in MK1212_PACKS:
        hits = [path for place in places for path in (place / item / name, place / name) if path.is_file()]
        if not hits:
            raise BuildError(f"MK1212's {name} was not found. Subscribe to it on the Steam Workshop (item {item}), "
                             "and let Steam finish downloading")
        packs.append(Pack(hits[0]))
    return packs


def build(packs: list[Pack], stock_read, say=print) -> dict[str, bytes]:
    """Every file of the mod, by its path in the pack."""
    files: dict[str, bytes] = {}
    known: set[str] = set()

    def extra(name: str) -> bytes:
        return (HERE / "state_of_the_realm_files" / name).read_bytes()

    for pack in packs:
        paths = {name for name, _, _ in pack.files.values()}
        edits, additions = sotr.pack_changes(paths, pack.read, extra, stock_read=stock_read)
        for name, data, _ in list(edits) + list(additions):
            # A file two packs share is taken from the one the game would use.
            if folded(name) not in known:
                known.add(folded(name))
                files[name] = data
        if edits or additions:
            say(f"  {pack.path.name}: {len(edits)} files changed, {len(additions)} new")
    scripts = 0
    for path in sorted({patch.path for patch in sotr.PATCHES}):
        if folded(path) in LEAVE_ALONE:
            continue
        source = next((pack for pack in packs if folded(path) in pack.files), None)
        if source is None:
            raise BuildError(f"MK1212 no longer has {path}")
        data, _ = sotr.apply(path, source.read(path))
        files[source.files[folded(path)][0]] = data
        scripts += 1
    say(f"  scripts: {scripts} changed")
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--game", help="the folder Total War: ATTILA is installed in")
    parser.add_argument("--workshop", help="the folder that holds MK1212's packs")
    parser.add_argument("--out", help="write the pack here, and leave the game's folder alone")
    parser.add_argument("--remove", action="store_true", help="take the pack out of the game's data folder")
    args = parser.parse_args()
    try:
        data = game_data(args.game)
        target = Path(args.out).expanduser() if args.out else data / PACK_NAME
        if args.remove:
            if target.is_file():
                target.unlink()
                print(f"Removed {target}")
            else:
                print("There is no State of the Realm pack to remove.")
            return 0
        print(f"State of the Realm {sotr.SOTR_VERSION}: building from your MK1212 files. This takes a minute or two.")
        game: dict[str, Pack] = {}

        def stock(name: str) -> bytes | None:
            if not game:
                for path in sorted(data.glob("*.pack"), key=lambda p: p.name.casefold()):
                    if path.name in GAME_PACKS:
                        try:
                            pack = Pack(path)
                        except BuildError:
                            continue
                        game.update({key: pack for key in pack.files})
            hit = game.get(folded(name))
            return hit.read(name) if hit else None

        files = build(mk1212_packs(args.workshop), stock)
        write_pack(target, files)
    except (BuildError, sotr.PatchError, OSError) as error:
        print(f"Not built: {error}", file=sys.stderr)
        return 1
    print(f"Done: {len(files)} files, {target.stat().st_size / 1e6:.0f} MB, in {target}")
    print("Choose it in your mod manager, above MK1212's own packs, and start a new campaign.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
