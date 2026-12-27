"""Menu layouts: list what's inside the game's LAYOUT/*.arc files (the menu and HUD screens).

What it does:
  Each menu screen is a U8 archive (.arc) holding Nintendo layout files: .brlyt (the screen's
  panes: pictures, text boxes, highlight windows, pointer hit boxes) and .brlan (animations),
  plus .tpl textures. This prints the files in an archive and, with --panes, every pane of its
  .brlyt as an indented tree (kind and name, and the text of text panes). Option labels are
  mostly pictures; `menu_curNN` windows are the highlights, `hit_menuNN` the pointer hit boxes.

How to run (from the project folder):
  python tools/research/layouts.py cosmo_menu/top_menu/us.arc --panes
  python tools/research/layouts.py common/title.arc save/us.arc     (several at once)
  Paths are under game/LAYOUT/ (unpack it first: python tools/sr.py unpack LAYOUT).

Notes:
  Pane kinds: pan1 group pane, pic1 picture, txt1 text, wnd1 window (frame), bnd1 hit box,
  grp1 a named group of panes. Textures (.tpl) are listed only without --panes.
  Read-only; writing layouts back isn't done yet. Findings: docs/game/menus.md.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import struct

from randomizer.gamedata import GAME

U8_MAGIC = 0x55AA382D


def u8_files(data):
    """[(path, bytes), ...] of the files in a U8 archive."""
    magic, root = struct.unpack(">II", data[:8])
    if magic != U8_MAGIC:
        raise ValueError("not a U8 archive")
    count = struct.unpack(">I", data[root + 8:root + 12])[0]
    names = root + count * 12
    out, folders = [], []                       # folders: (name, index after its last entry)
    for i in range(count):
        word, a, b = struct.unpack(">III", data[root + i * 12:root + i * 12 + 12])
        is_dir, name_at = word >> 24, names + (word & 0xFFFFFF)
        name = data[name_at:data.index(b"\0", name_at)].decode("latin1")
        while folders and folders[-1][1] <= i:
            folders.pop()
        if is_dir:
            if i:                               # entry 0 is the unnamed root
                folders.append((name, b))
        else:
            out.append(("/".join([f[0] for f in folders] + [name]), data[a:a + b]))
    return out


def brlyt_panes(blob):
    """[(depth, kind, name, text), ...] for every pane and group of a .brlyt, in file order."""
    out, depth, off = [], 0, struct.unpack(">H", blob[0xC:0xE])[0]
    while off + 8 <= len(blob):
        kind = blob[off:off + 4].decode("latin1")
        size = struct.unpack(">I", blob[off + 4:off + 8])[0]
        if kind in ("pas1", "grs1"):
            depth += 1
        elif kind in ("pae1", "gre1"):
            depth -= 1
        elif kind in ("pan1", "pic1", "txt1", "wnd1", "bnd1"):
            name = blob[off + 0xC:off + 0x1C].split(b"\0")[0].decode("latin1")
            text = ""
            if kind == "txt1":
                length = struct.unpack(">H", blob[off + 0x4C:off + 0x4E])[0]
                at = off + struct.unpack(">I", blob[off + 0x58:off + 0x5C])[0]
                text = blob[at:at + length].decode("utf-16-be", "replace").rstrip("\0")
            out.append((depth, kind, name, text))
        elif kind == "grp1":
            out.append((depth, kind, blob[off + 8:off + 0x18].split(b"\0")[0].decode("latin1"), ""))
        if size == 0:
            break
        off += size
    return out


def main(args):
    panes = "--panes" in args
    for rel in [a for a in args if not a.startswith("--")]:
        path = GAME / "LAYOUT" / rel
        print(f"### {rel}")
        for name, blob in u8_files(path.read_bytes()):
            if panes and name.endswith(".tpl"):
                continue
            print(f"  {name}  {len(blob)} bytes")
            if panes and name.endswith(".brlyt"):
                for depth, kind, pane, text in brlyt_panes(blob):
                    print("      " + "  " * depth + f"{kind} {pane}" + (f"  {text!r}" if text else ""))


if __name__ == "__main__":
    if not sys.argv[1:] or {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        sys.exit()
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])
