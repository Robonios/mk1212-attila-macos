#!/bin/bash
# Rebuild the launcher after a Steam Workshop update (README: "After a Workshop update").
set -euo pipefail
GAME="$HOME/Library/Application Support/Steam/steamapps/common/Total War Attila"
DATA="$GAME/TotalWarAttilaData/data"
MANIFEST="$GAME/TotalWarAttilaData/feral/en/manifest.txt"
STATE="$HOME/Library/Application Support/MK1212 Mac Launcher"
CACHE="$GAME/TotalWarAttilaData/.mk1212-cache"
cd "$HOME/mk1212-review"

# 1. The game must be closed and the live game files clean.
if pgrep -fi "Total War.*ATTILA|AttilaGame" >/dev/null; then echo "Quit ATTILA first."; exit 1; fi
if ls "$DATA" | grep -q '^zzz_mk1212shim_'; then echo "Converted packs are still in the game's data folder; stopping."; exit 1; fi
if [ -f "$HOME/mk1212-manifest-original.txt" ] && ! cmp -s "$MANIFEST" "$HOME/mk1212-manifest-original.txt"; then
  echo "manifest.txt differs from ~/mk1212-manifest-original.txt; stopping."; exit 1
fi
grep -q "state_of_the_realm" src/mk1212_mac_tool.py || { echo "Launcher fork changes missing; stopping."; exit 1; }

# 2. Remove the old launcher state and cache (both are rebuilt by install).
rm -rf "$STATE" "$CACHE"

# 3. Rebuild.
python3 src/mk1212_mac_tool.py install

# 4. Re-apply the isolation directory: a real VFS/Local with a read-only, empty mods/.
VFS="$STATE/runtime-home/Library/Application Support/Feral Interactive/Total War ATTILA/VFS"
mkdir -p "$VFS"
if [ -L "$VFS/Local" ]; then rm "$VFS/Local"; fi
mkdir -p "$VFS/Local/mods"
chmod 555 "$VFS/Local/mods"
echo "Rebuild complete. Launch with: python3 src/mk1212_mac_tool.py launch"
