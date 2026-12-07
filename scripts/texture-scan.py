#!/usr/bin/env python3
"""Read-only: list the texture formats in the MK1212 packs the launcher uses.
Writes ~/attila-diag/texture-scan.txt. Changes nothing."""
import sys, json, struct, pathlib, importlib.util, collections
H = pathlib.Path.home()
src = H / "mk1212-review/src"
spec = importlib.util.spec_from_file_location("t", str(src / "mk1212_mac_tool.py"))
t = importlib.util.module_from_spec(spec); sys.modules["t"] = t; spec.loader.exec_module(t)
state = json.loads((t.DEFAULT_STATE / "state.json").read_text())
out = []
p = lambda *a: out.append(" ".join(str(x) for x in a))
DXGI = {71: "BC1", 72: "BC1_srgb", 74: "BC2", 75: "BC2_srgb", 77: "BC3", 78: "BC3_srgb", 80: "BC4", 81: "BC4s",
        83: "BC5", 84: "BC5s", 95: "BC6H_uf16", 96: "BC6H_sf16", 98: "BC7", 99: "BC7_srgb", 28: "RGBA8", 29: "RGBA8_srgb",
        87: "BGRA8", 91: "BGRA8_srgb", 61: "R8", 10: "RGBA16F", 2: "RGBA32F"}
for record in state.get("source_packs", []):
    pack = pathlib.Path(record["path"])
    if not pack.exists():
        p("missing pack", pack); continue
    _, entries = t.read_pack(pack)
    formats = collections.Counter()
    unusual = collections.defaultdict(list)
    with pack.open("rb") as st:
        for e in entries:
            if not e.relative_path.lower().endswith(".dds"):
                continue
            st.seek(e.offset); head = st.read(min(e.size, 148))
            if len(head) < 128 or head[:4] != b"DDS ":
                formats["not a DDS"] += 1; unusual["not a DDS"].append(e.relative_path); continue
            height, width, _, _, mips = struct.unpack_from("<5I", head, 12)
            fourcc = head[84:88].rstrip(b"\0").decode("ascii", "replace")
            bits = struct.unpack_from("<I", head, 88)[0]
            if fourcc == "DX10" and len(head) >= 148:
                name = "DX10 " + DXGI.get(struct.unpack_from("<I", head, 128)[0], "dxgi%d" % struct.unpack_from("<I", head, 128)[0])
            elif fourcc:
                name = fourcc
            else:
                name = f"uncompressed {bits}-bit"
            formats[name] += 1
            if name not in ("DXT1", "DXT3", "DXT5", "uncompressed 32-bit"):
                unusual[name].append(f"{e.relative_path} {width}x{height} mips={mips}")
    p(f"== {pack.name}: {sum(formats.values())} textures")
    for name, n in formats.most_common():
        p(f"   {n:6d}  {name}")
    for name, paths in unusual.items():
        p(f"   -- {name}: first {min(40, len(paths))} of {len(paths)}")
        for path in paths[:40]:
            p("      ", path)
target = H / "attila-diag/texture-scan.txt"
target.write_text("\n".join(out) + "\n")
print("\n".join(out[:80]))
print(f"\nFull report: {target}")
