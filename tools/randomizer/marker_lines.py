"""Marker lines: what is said at an opened Stone Marker fits any item, not only a weapon.

What it does:
  A library for placed_items.place_items: set_marker_lines(db, log) rewrites the talk lines in LINES and
  the goal hint HINT (StringEngTable, in OUT_FILES) when the Stone Markers give shuffled items.
  The game's own lines say "weapon" ("We got a new weapon!"). The new ones name no item, so they are right
  for the player's own item, another player's, a trap and a real weapon; the item box names it.
  With the option monuments off the game's own lines stay.

How to run (from the project folder):
  python tools/randomizer/marker_lines.py     prints the lines, old and new

Notes:
  All 33 markers share the same four talks (1316-1319), so one set of lines covers them all; that is
  also why a line can't name the item.
  Left as they are: what people say markers hold ("Legendary Weapons are scattered about the planets"),
  the goal hint before the first marker, the talks at a marker not open yet (1312-1315), and the first
  talk's lines that fit any item.
  Doc: docs/randomizer/marker-scenes.md, *What is said at a marker*.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import struct

from randomizer.gamedata import GAME, OUT_FILES
from randomizer.gift_lines import STRINGS, string_id, wrap
from randomizer.testing import set_string

FIRST, LATER, USED_RALLEN, USED_JEENA = 1316, 1317, 1318, 1319      # the markers' talks; USED: while playing as that person
LINES = {               # {(talk, line of that talk, from 0): new text}
    (FIRST, 0): "So this is what was sealed inside! The Cosmokey really works!",
    (FIRST, 3): "Wow, so I guess we're the first to open this marker since ancient times.",
    (FIRST, 6): "Let's go tell Kamtoga that we opened a stone marker!",
    (LATER, 0): "That's another stone marker opened!",
    (LATER, 1): "You never know what you'll find in these things!",
    (USED_RALLEN, 0): "Rallen, we've already opened this stone marker.",
    (USED_JEENA, 0): "Jeena, forget about this stone marker. We already opened it.",
    # away from the markers, about the first one opened:
    (882, 0): "Kamtoga, we opened a stone marker!",
    (439, 0): "Hey, great to see ya again. Whoa! You opened one of those stone marker things!?",
    (439, 1): "I have a few tidbits about those markers if you're interested.",      # "those kinds of weapons" pointed at line 0
}
HINT = (3, 5, 1), "You opened a stone marker!\nGo talk to Kamtoga!"     # the goal at this story step


def hint_id(db, step):
    """The StringEngTable id of the goal hint shown at a story step (HintTable: step, two texts, a number)."""
    table = db.table("HintTable")
    found = [struct.unpack(">I", table[at + 8:at + 12])[0] for at in range(0x20, len(table) - 15, 16)
             if tuple(table[at:at + 3]) == step]
    if len(found) != 1:
        raise SystemExit(f"expected one goal hint for story step {step}, found {len(found)}")
    return found[0]


def new_strings(db):
    """{string id: new text}, wrapped to the talk box."""
    return {**{string_id(db, *at): wrap(text) for at, text in LINES.items()}, hint_id(db, HINT[0]): HINT[1]}


def set_marker_lines(db, log):
    """Put the lines in the string files (OUT_FILES); one spoiler line."""
    files = [OUT_FILES.get(n) or (GAME / n).read_bytes() for n in STRINGS]
    strings = new_strings(db)
    for n, text in strings.items():
        files = set_string(*files, n, text)
    OUT_FILES.update(zip(STRINGS, files))
    log.append(f"Stone Marker talks: {len(strings)} lines no longer say weapon")


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        return
    from randomizer.gamedata import LxmfDatabase
    text, index = ((GAME / n).read_bytes() for n in STRINGS)
    for n, new in new_strings(LxmfDatabase()).items():
        at = 0x20 + struct.unpack(">I", index[0x1C + 4 * n:0x20 + 4 * n])[0]
        old = text[at:text.index(b"\0", at)].decode("utf-8")
        print(f"{n}: {' '.join(old.split())}\n   -> " + new.replace("\n", " / "))


if __name__ == "__main__":
    main()
