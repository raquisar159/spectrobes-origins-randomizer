"""Draws the program's icon: a six-sided die with a fossil in place of the 6. Our own drawing; nothing in it comes from the game.

What it does:
  Writes icon.ico next to this file, with every size Windows uses (16 to 256 pixels), see-through around the die. Small
  sizes are drawn simpler.

How to run (from the project folder; needs Pillow):
  python tools/randomizer/make_icon.py                 write tools/randomizer/icon.ico
  python tools/randomizer/make_icon.py --png FILE      also save the largest size as a .png
  python tools/randomizer/make_icon.py --picture FILE  also save all sizes side by side as a picture, to look at
"""
import argparse
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

ICON = Path(__file__).with_name("icon.ico")
SIZES = (16, 20, 24, 30, 32, 36, 40, 42, 48, 64, 128, 256)     # 24, 30, 36, 42, 48: the taskbar at 100% to 200% scaling
FINE = 8                                    # drawn this many times larger, then made smaller: smooth edges
EDGE = (142, 112, 232)                      # the die's rounded edges, between its faces
SHELL, SHADE, SPOT = (250, 202, 98), (92, 48, 30), (110, 215, 255)
PIT, GLINT = (26, 22, 84), (190, 168, 255)     # a spot is a hollow: dark under its upper rim, a glint on its lower one
TURNS, TIGHT = 2.6, 0.17                    # the shell: how often it goes round, how fast it gets smaller
TALL, WIDE = 0.485, 0.42                    # from the die's middle to its top corner, and to its side ones
# Its corners, clockwise from the top, and the three faces we see: where a face's own top left, top right and bottom left
# corners are, its colours from top to bottom, and its spots. One purple; only the light differs from side to side.
CORNERS = [(0.5, 0.5 - TALL), (0.5 + WIDE, 0.5 - TALL / 2), (0.5 + WIDE, 0.5 + TALL / 2),
           (0.5, 0.5 + TALL), (0.5 - WIDE, 0.5 + TALL / 2), (0.5 - WIDE, 0.5 - TALL / 2)]
MIDDLE = (0.5, 0.5)
# The shell stands for the 6, so with the 2 and the 3 beside it the opposite sides (5, 4 and 1, unseen) add up to 7,
# and they go round this corner the way they do on a real die.
FACES = {"top": ((CORNERS[5], CORNERS[0], MIDDLE), ((106, 64, 198), (92, 54, 182)), [(0.25, 0.25), (0.5, 0.5), (0.75, 0.75)]),
         "right": ((MIDDLE, CORNERS[1], CORNERS[3]), ((86, 46, 168), (66, 34, 138)), []),
         "left": ((CORNERS[5], MIDDLE, CORNERS[4]), ((78, 44, 160), (60, 32, 130)), [(0.27, 0.27), (0.73, 0.73)])}


def draw(size):
    n = size * FINE
    small = size < 32
    image = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    body(ImageDraw.Draw(image), n)
    for corners, colors, spots in FACES.values():
        side = n // 2
        face = Image.new("RGBA", (1, side))
        for y in range(side):
            face.putpixel((0, y), (*(round(a + (b - a) * y / side) for a, b in zip(*colors)), 255))
        face = face.resize((side, side))
        d = ImageDraw.Draw(face)
        spot = side * (0.135 if small else 0.125)
        for x, y in spots:
            hollow(d, side * x, side * y, spot, (0.7, -0.7) if corners[2] == MIDDLE else (0, -1), small)
        if not spots:
            shell(d, side, small)
            face = ImageOps.mirror(face)        # this way round, the slant doesn't stretch it
        shape = Image.new("L", (side, side), 0)
        gap = side * (0.02 if small else 0.018)
        ImageDraw.Draw(shape).rounded_rectangle((gap, gap, side - gap, side - gap), side * 0.12, fill=255)
        face.putalpha(shape)
        image.alpha_composite(lay(face, corners, n))
    return image.resize((size, size), Image.LANCZOS)


def hollow(d, x, y, r, up, small):
    """A spot pressed into the die, lit from above. up: which way the picture's top is on this face."""
    def disc(size, shift, color):
        a, b = x - up[0] * r * shift, y - up[1] * r * shift
        d.ellipse((a - r * size, b - r * size, a + r * size, b + r * size), fill=color)
    if not small:
        disc(1.04, 0.14, GLINT)
    disc(1, 0, PIT)
    steps = 24                                  # from the dark rim down to the lit floor
    for i in range(steps + 1):
        part = i / steps
        disc(0.97 - 0.29 * part, 0.03 + 0.25 * part, tuple(round(a + (b - a) * min(1, part ** 1.3 * 1.1)) for a, b in zip(PIT, SPOT)))


def body(d, n):
    """The die's outline with rounded corners, in the colour of its edges."""
    r = n * 0.05
    inside = [(n / 2 + (x - 0.5) * n * (1 - 0.05 / WIDE), n / 2 + (y - 0.5) * n * (1 - 0.05 / WIDE)) for x, y in CORNERS]
    d.polygon(inside, fill=EDGE)
    for (ax, ay), (bx, by) in zip(inside, inside[1:] + inside[:1]):
        d.line((ax, ay, bx, by), fill=EDGE, width=round(2 * r))
        d.ellipse((ax - r, ay - r, ax + r, ay + r), fill=EDGE)


def lay(face, corners, n):
    """The square face, slanted onto its place on the die."""
    (ox, oy), (ux, uy), (vx, vy) = [(x * n, y * n) for x, y in corners]
    ux, uy, vx, vy = ux - ox, uy - oy, vx - ox, vy - oy
    s = face.width / (ux * vy - uy * vx)
    turn = (vy * s, -vx * s, (vx * oy - vy * ox) * s, -uy * s, ux * s, (uy * ox - ux * oy) * s)
    return face.transform((n, n), Image.AFFINE, turn, Image.BICUBIC)


def shell(d, n, small):
    """A coiled shell: circles along a spiral, from its wide mouth inwards."""
    across, down, reach = n * 0.42, n * 0.49, n * (0.34 if small else 0.3)      # its wide mouth reaches further right
    turns = 1.6 if small else TURNS
    steps = 700
    along = []
    for i in range(steps + 1):
        angle = turns * 2 * math.pi * i / steps
        r = reach * math.exp(-TIGHT * angle)
        along.append((across + r * math.cos(angle - 0.5), down + r * math.sin(angle - 0.5), r * 0.46, angle))
    edge = n * (0.035 if small else 0.024)
    for x, y, r, _ in along:                                    # the dark line around it, all first
        d.ellipse((x - r - edge, y - r - edge, x + r + edge, y + r + edge), fill=SHADE)
    hole = reach * 0.35
    d.ellipse((across - hole, down - hole, across + hole, down + hole), fill=SHADE)
    for x, y, r, _ in along:
        r = max(r - edge * 0.4, 1)
        d.ellipse((x - r, y - r, x + r, y + r), fill=SHELL)
    if small:
        r = along[-1][2] * 0.7
        d.ellipse((across - r, down - r, across + r, down + r), fill=SHADE)
        return
    last = -1.0
    for x, y, r, angle in along:                                # its ribs
        if angle - last < 0.33 or r < n * 0.012:
            continue
        last = angle
        out = angle - 0.5
        a, b = (x + r * 0.8 * math.cos(out), y + r * 0.8 * math.sin(out)), (x - r * 0.35 * math.cos(out), y - r * 0.35 * math.sin(out))
        d.line((*a, *b), fill=SHADE, width=max(1, round(r * 0.2)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--png", metavar="FILE")
    ap.add_argument("--picture", metavar="FILE")
    a = ap.parse_args()
    images = [draw(size) for size in SIZES]
    images[-1].save(ICON, sizes=[(s, s) for s in SIZES], append_images=images[:-1])
    print(f"Wrote {ICON.name}: {', '.join(map(str, SIZES))} pixels")
    if a.png:
        images[-1].save(a.png)
    if a.picture:
        sheet = Image.new("RGB", (sum(SIZES) + 12 * (len(SIZES) + 1), 2 * 280), "#f3f3f3")
        sheet.paste("#202124", (0, 280, sheet.width, 560))
        x = 12
        for image in images:
            for y in (12, 292):
                sheet.paste(image, (x, y), image)
            x += image.width + 12
        sheet.save(a.picture)


if __name__ == "__main__":
    main()
