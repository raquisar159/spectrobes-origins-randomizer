"""Draws the program's icon: a die whose middle spot is a fossil. Our own drawing; nothing in it comes from the game.

What it does:
  Writes icon.ico next to this file, with every size Windows uses (16 to 256 pixels). Small sizes are drawn simpler.

How to run (from the project folder; needs Pillow):
  python tools/randomizer/make_icon.py                 write tools/randomizer/icon.ico
  python tools/randomizer/make_icon.py --picture FILE  also save all sizes side by side as a picture, to look at
"""
import argparse
import math
from pathlib import Path

from PIL import Image, ImageDraw

ICON = Path(__file__).with_name("icon.ico")
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
FINE = 8                                    # drawn this many times larger, then made smaller: smooth edges
TOP, BOTTOM, RIM = (52, 112, 150), (22, 48, 82), (13, 28, 50)
SHELL, SHADE, SPOT = (246, 196, 92), (150, 88, 34), (240, 244, 248)
TURNS, TIGHT = 2.6, 0.17                    # the shell: how often it goes round, how fast it gets smaller


def draw(size):
    n = size * FINE
    small = size < 32
    face = Image.new("RGB", (1, n))
    for y in range(n):
        face.putpixel((0, y), tuple(round(a + (b - a) * y / n) for a, b in zip(TOP, BOTTOM)))
    shape = Image.new("L", (n, n), 0)
    ImageDraw.Draw(shape).rounded_rectangle((0, 0, n - 1, n - 1), n * 0.2, fill=255)
    image = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    image.paste(face.resize((n, n)), (0, 0), shape)
    d = ImageDraw.Draw(image)
    d.rounded_rectangle((0, 0, n - 1, n - 1), n * 0.2, outline=RIM, width=round(n * 0.03))
    spot = n * (0.075 if small else 0.062)
    for x in (0.17, 0.83):
        for y in (0.17, 0.83):
            d.ellipse((n * x - spot, n * y - spot, n * x + spot, n * y + spot), fill=SPOT)
    shell(d, n, small)
    return image.resize((size, size), Image.LANCZOS)


def shell(d, n, small):
    """A coiled shell: circles along a spiral, from its wide mouth inwards."""
    across, down, reach = n * 0.435, n * 0.495, n * (0.27 if small else 0.255)      # its wide mouth reaches further right
    turns = 1.6 if small else TURNS
    steps = 700
    along = []
    for i in range(steps + 1):
        angle = turns * 2 * math.pi * i / steps
        r = reach * math.exp(-TIGHT * angle)
        along.append((across + r * math.cos(angle - 0.5), down + r * math.sin(angle - 0.5), r * 0.46, angle))
    edge = n * (0.03 if small else 0.018)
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
    ap.add_argument("--picture", metavar="FILE")
    a = ap.parse_args()
    images = [draw(size) for size in SIZES]
    images[-1].save(ICON, sizes=[(s, s) for s in SIZES], append_images=images[:-1])
    print(f"Wrote {ICON.name}: {', '.join(map(str, SIZES))} pixels")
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
