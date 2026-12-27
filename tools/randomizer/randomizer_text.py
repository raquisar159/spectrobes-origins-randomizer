"""Randomizer text: the word RANDOMIZER on the loading screen, the title screen and the save-file list.

What it does:
  Always on, in every build; no randomness and no machine code. Adds one picture to three of the
  game's screen files (LAYOUT/*.arc, English):
  - loading screen: between ORIGINS and NOW LOADING in the small logo, which moves up to make room
  - title screen: under ORIGINS, above "Press A"
  - save-file list: bottom left, beside the copyright line

How to run (from the project folder):
  python tools/randomizer/randomizer_text.py --png FILE    writes the picture (3x size) to look at
  randomize.py's build() calls randomizer_text(log) for every build.

Notes:
  The letters are drawn here, not taken from the game. Doc: docs/game/menus.md, "Randomizer text".
  To move or resize it: PLACES.

Details
  Each letter is a few lines (strokes) in a box 1 high, widened like the ORIGINS lettering. For every
  pixel the distance to the nearest stroke decides whether it is letter, outline or empty, which also
  gives smooth edges. Lines that run out of the letter's box are cut off there: that makes flat ends.
  The new pane is a copy of a picture pane and its material on the same screen, put right after a pane
  that fixes who its parent is, so it fades and slides with that parent.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import functools
import math
import struct
from typing import NamedTuple

from randomizer.gamedata import GAME, OUT_FILES
from randomizer.label_picture import png, tpl_c8
from randomizer.layout_edit import (brlyt_add_after, brlyt_add_materials, brlyt_add_textures, material_copy,
                                    pane_copy, pane_pos, pane_set_pos, u8_build)
from research.layouts import u8_files

WORD = "RANDOMIZER"
PANE = PICTURE = "rando_text"       # the new pane and material; the picture is rando_text.tpl

# ---- the picture ----
THICK, WIDE, GAP, OUTLINE = 0.2, 1.3, 0.24, 0.14     # stroke, letter width, space between, outline (letter height = 1)
L, R, T, B, MID = THICK / 2, WIDE - THICK / 2, THICK / 2, 1 - THICK / 2, 0.56     # middle lines of the outer strokes
OUT = 0.3                                            # how far a line runs out of the box, to be cut off flat
ROUND = 0.2                                          # corner radius


def _corner(before, at, after, r=ROUND):
    """Points of a rounded corner at `at` of a line before -> at -> after (straight, at right angles)."""
    def toward(p):
        d = math.dist(at, p)
        return (at[0] + (p[0] - at[0]) * r / d, at[1] + (p[1] - at[1]) * r / d)
    a, b = toward(before), toward(after)
    centre = (a[0] + b[0] - at[0], a[1] + b[1] - at[1])
    points = []
    for i in range(7):
        t = i / 6 * math.pi / 2
        points.append(tuple(centre[k] + (a[k] - centre[k]) * math.cos(t) + (b[k] - centre[k]) * math.sin(t) for k in (0, 1)))
    return points


def _box(left, top, right, bottom, sharp_left=False):
    """A closed rounded rectangle; sharp_left: square corners on the left."""
    c = [(left, top), (right, top), (right, bottom), (left, bottom)]
    line = []
    for i, at in enumerate(c):
        line += [at] if sharp_left and at[0] == left else _corner(c[i - 1], at, c[(i + 1) % 4])
    return line + line[:1]


# letter: (width, lines); y runs down
LETTERS = {
    "R": (WIDE, [[(L, 1 + OUT), (L, T)], _box(L, T, R, MID, True), [(WIDE * .55, MID), (R + OUT * .9, 1 + OUT)]]),
    "A": (WIDE, [[(L - OUT * .6, 1 + OUT), (WIDE / 2, -.02), (R + OUT * .6, 1 + OUT)], [(.33, .7), (WIDE - .33, .7)]]),
    "N": (WIDE, [[(L, 1 + OUT), (L, -OUT)], [(L, .06), (R, .94)], [(R, 1 + OUT), (R, -OUT)]]),
    "D": (WIDE, [_box(L, T, R, B, True)]),
    "O": (WIDE, [_box(L, T, R, B)]),
    "M": (WIDE * 1.1, [[(L, 1 + OUT), (L, -OUT)], [(L, .06), (WIDE * .55, .8), (WIDE * 1.1 - L, .06)],
                       [(WIDE * 1.1 - L, 1 + OUT), (WIDE * 1.1 - L, -OUT)]]),
    "I": (THICK, [[(L, 1 + OUT), (L, -OUT)]]),
    "Z": (WIDE, [[(-OUT, T), (R, T), (L, B), (WIDE + OUT, B)]]),
    "E": (WIDE * .92, [[(L, T), (L, B)]] + [[(L, y), (WIDE + OUT, y)] for y in (T, .5, B)]),
}


def _distance(x, y, line):
    best = 9.0
    for (ax, ay), (bx, by) in zip(line, line[1:]):
        dx, dy = bx - ax, by - ay
        t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        best = min(best, math.hypot(x - ax - t * dx, y - ay - t * dy))
    return best


@functools.cache
def picture(w, h):
    """The word as h rows of w RGB5A3 values, as big as fits: white letters, a little darker towards the
    bottom, with a dark outline, on nothing."""
    length = sum(LETTERS[c][0] for c in WORD) + GAP * (len(WORD) - 1) + 2 * OUTLINE
    size = min((w - 2) / length, (h - 2) / (1 + 2 * OUTLINE))   # pixels per letter height, 1 pixel free all round
    top, at, starts = (h - size) / 2, (w - length * size) / 2 + OUTLINE * size, []
    for c in WORD:
        starts.append((at, *LETTERS[c]))
        at += (LETTERS[c][0] + GAP) * size
    rows = []
    for py in range(h):
        y, row = (py + .5 - top) / size, []
        for px in range(w):
            d = 9.0                                             # to the nearest letter's edge, below 0 = inside
            for start, width, lines in starts:
                x = (px + .5 - start) / size
                if -OUTLINE - .1 < x < width + OUTLINE + .1:
                    stroke = min(_distance(x, y, line) for line in lines) - THICK / 2
                    d = min(d, max(stroke, -x, x - width, -y, y - 1))
            letter = max(0.0, min(1.0, .5 - d * size))
            solid = max(0.0, min(1.0, .5 - (d - OUTLINE) * size))
            row.append(_colour(letter * (255 - 60 * max(0.0, min(1.0, y))), solid))
        rows.append(row)
    return rows


def _colour(light, solid):
    """RGB5A3 of a grey (0-255, faintly blue) that is `solid` (0-1) opaque."""
    rgb = (light, light, min(255, light + 20))
    see = round(solid * 7)
    if see == 7:
        return 0x8000 | sum(round(v * 31 / 255) << s for v, s in zip(rgb, (10, 5, 0)))
    return 0 if not see else see << 12 | sum(round(v * 15 / 255) << s for v, s in zip(rgb, (8, 4, 0)))


# ---- the screens ----

class Place(NamedTuple):
    arc: str            # the screen's file
    like: str           # picture pane whose settings and material are copied
    after: str          # the new pane comes right after this one (same parent, drawn over it)
    pos: tuple          # middle, from the parent's middle
    width: int          # on the screen; the height follows from the picture
    pixels: tuple       # size of the picture
    moves: dict = {}    # {pane of the game: how far it moves up}


PLACES = {
    "loading screen": Place("LAYOUT/loading/loading/us.arc", "loading02", "loading02", (0, -26), 190, (320, 32),
                            {"loading00": 21, "loading01": 21}),
    "title screen": Place("LAYOUT/common/title/us/title.arc", "copyright", "copyright", (0, -84), 300, (512, 48)),
    # the parent is the help line at the top, (30, 210) from the screen's middle
    "save-file list": Place("LAYOUT/save/us.arc", "help", "help_text00", (-220, -410), 190, (320, 32)),
}


def add_text(arc, place):
    """The screen file `arc` (bytes) with the word on it."""
    files = dict(u8_files(arc))
    path = next(p for p in files if p.endswith(".brlyt"))
    brlyt, (w, h) = files[path], place.pixels
    brlyt, texture = brlyt_add_textures(brlyt, [PICTURE + ".tpl"])
    brlyt, material = brlyt_add_materials(brlyt, [material_copy(brlyt, place.like, PANE, texture)])
    pane = bytearray(pane_copy(brlyt, place.like, PANE, place.pos, (place.width, place.width * h / w), material))
    pane[0x4C:0x5C] = b"\xff" * 16                              # corner colours: white, so the picture stays as drawn
    pane[0x60:0x80] = struct.pack(">8f", 0, 0, 1, 0, 0, 1, 1, 1)     # the whole picture
    brlyt = brlyt_add_after(brlyt, place.after, bytes(pane))
    for name, up in place.moves.items():
        x, y = pane_pos(brlyt, name)
        brlyt = pane_set_pos(brlyt, name, (x, y + up))
    files[path] = brlyt
    files[f"{path.split('/')[0]}/timg/{PICTURE}.tpl"] = tpl_c8(w, h, picture(w, h))
    return u8_build(list(files.items()))


def randomizer_text(log):
    """Put the word on every screen of PLACES; one spoiler line each."""
    for name, place in PLACES.items():
        OUT_FILES[place.arc] = add_text(OUT_FILES.get(place.arc) or (GAME / place.arc).read_bytes(), place)
        log.append(f"{name}: {WORD}")


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] != "--png":
        print(__doc__.split("\nDetails")[0])
        raise SystemExit(0)
    Path(sys.argv[2]).write_bytes(png(picture(512, 48)))
    print(f"wrote {sys.argv[2]}")
