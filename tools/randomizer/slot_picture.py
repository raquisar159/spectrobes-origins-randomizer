"""The picture of the team slot item: a crystal in the style of the game's Cosmolink, drawn by us in another colour.

What it does:
  Library for tracker.py: rows(colour, size) is the picture of an item box (BOX_SIZE) and of the Key Items panel (128). No
  file of the game is used: a slanted crystal with metal caps, a narrow cut in each side, a metal band round
  its middle and there a round team slot with three claw marks.

How to run:
  Nothing to run. To see it: python tools/randomizer/tracker.py --help (its preview shows the panel).

Notes:
  The look: other than the passes' cards, like a Cosmolink in another colour, no lights (the slot's rim is metal too),
  narrow cuts in the sides, no outline, a slot that fits between the crystal's edges, a metal band, caps that look plated on,
  and claw marks in the slot. The search slot's item is the same drawing: a green crystal in darker metal with an ochre yellow paw print, GUNMETAL.
"""
import functools
import math
from collections import Counter, namedtuple

BOX_SIZE = 256                          # pixels in the item box; the game's own have 128
TILT = math.radians(22)                 # it leans to the right. All lengths below are for a picture of 128
LONG, WIDE, TIP = 60.0, 20.0, 37.0      # half its length and width; its tips start this far from the middle
CUT, CUT_FROM, CUT_TO = 6.0, 6.8, 3.4   # the narrow cut in each side: how deep, and where it starts and is deepest
FACE = 8.0                              # half the width of its front face
BAND = 4.6                              # half the height of the metal band round the middle
RAISED, SHADOW = 1.5, 3.0               # how far the band stands off the crystal, and the shadow of band and slot
CAP, PLATE, EDGE = 45.0, 0.6, 1.1       # where the end caps start, how thick they are (thin, like plating), their bright edge
SOCKET, RIM = 7.6, 1.9                  # the slot's radius (it stays between the front face's edges) and its metal rim
CLAWS = [(-2.4, -0.1, 3.1), (0.0, 0.0, 3.9), (2.4, 0.1, 3.1)]     # the three claw marks: beside the middle, along it, half the length
CLAW_TILT, CLAW = math.radians(32), 0.8         # how far they lean, half their thickness where they are widest
COS, SIN, WIDEST = math.cos(TILT), math.sin(TILT), WIDE + max(RAISED, PLATE)     # no part of it is wider
SIDE = [(WIDE - CUT, 0), (WIDE - CUT, CUT_TO), (WIDE, CUT_FROM), (WIDE, TIP), (0, LONG)]    # a quarter of its edge, from the middle to a tip


def claws(u, v):
    """Is this point, counted from the slot's middle along the leaning crystal, in one of the three claw marks: thick near the
    top, running out to a point."""
    lean = CLAW_TILT - TILT
    along, across = -u * math.sin(lean) + v * math.cos(lean), u * math.cos(lean) + v * math.sin(lean)
    for beside, middle, half in CLAWS:
        t = (along - middle + half) / (2 * half)            # 0 at the top, 1 at the point
        if 0 <= t <= 1 and abs(across - beside - 1.2 * (t - 0.5) ** 2) <= CLAW * min(1.0, 5 * t) * min(1.0, 1.5 * (1 - t)):
            return True
    return False


PAW = [(0, 2.0, 2.7, 2.1), (-3.7, -0.6, 1.05, 1.4), (-1.4, -2.9, 1.1, 1.55), (1.4, -2.9, 1.1, 1.55), (3.7, -0.6, 1.05, 1.4)]


def paw(u, v):
    """The same for a paw print: PAW is the pad and four toes, each an oval (middle, half its width and height)."""
    return any(((u - x) / a) ** 2 + ((v - y) / b) ** 2 <= 1 for x, y, a, b in PAW)


# Besides the crystal's own colour: the metal, its brightest light, inside the slot, the line where two faces meet; the symbol
# in the slot and its colour
Look = namedtuple("Look", "metal light dark line shape symbol")
SILVER = Look((176, 184, 200), (255, 255, 255), (26, 16, 56), (215, 202, 252), claws, (250, 250, 255))     # the battle slot's
GUNMETAL = Look((84, 92, 104), (196, 208, 220), (8, 34, 36), (196, 244, 232), paw, (214, 158, 46))      # the search slot's
COLOURS = 256                           # the format holds no more
# Each colour has only 32 steps. Neighbouring pixels are rounded up or down in this pattern, which hides the bands between two steps.
PATTERN = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def _mix(a, b, t):
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def background(x, y):
    """A blue glow with soft rays, like the game's item pictures have."""
    d = min(1.0, math.hypot(x, y) / 88)
    v = _mix((232, 248, 255), (70, 160, 240), d / 0.55) if d < 0.55 else _mix((70, 160, 240), (18, 62, 170), (d - 0.55) / 0.45)
    ray = 0.5 + 0.5 * math.cos(10 * math.atan2(y, x) + 0.6)
    return _mix(v, (255, 255, 255), 0.22 * ray * ray * (1 - d))


def _width(far):
    """Half the crystal's width this far from its middle."""
    return next((a + (c - a) * (far - b) / (d - b) for (a, b), (c, d) in zip(SIDE, SIDE[1:]) if b <= far < d), 0.0)


def _metal(look, face, shine):
    """Metal on a face (1 = the front), shine 0 to 1 towards its light, below 0 towards black."""
    c = tuple(min(255.0, m * face) for m in look.metal)
    return _mix(c, look.light, shine * min(1.0, face)) if shine > 0 else _mix(c, (20, 22, 34), -shine)


def crystal(x, y, colour, look=SILVER, slot=True):
    """The crystal's colour (r, g, b) at a point, counted from the picture's middle, or None beside it. slot: with its slot and
    the band's streak of light (not in slot_models.py, the 3D models)."""
    u = x * COS + y * SIN
    v = -x * SIN + y * COS
    far, side, r = abs(v), abs(u), math.hypot(u, v)
    if side > WIDEST or far > LONG + PLATE:                 # beside everything below
        return None
    if slot and r <= SOCKET:                                # the slot, its rim lit from the upper left
        if r > SOCKET - RIM:
            return _metal(look, 1.0, -0.75 * (x + y) / (r * math.sqrt(2)) * (1.0 if r > SOCKET - RIM / 2 else -0.6))
        return look.symbol if look.shape(u, v) else look.dark
    front = FACE if far <= TIP else FACE * (LONG - far) / (LONG - TIP)
    if far <= BAND:
        if side > WIDE - CUT + RAISED:
            return None
        face = 1.2 if u < -front else (1.0 if u < front else 0.62)
        streak = 0.8 * max(0.0, 1 - abs(v + 1.4) / 1.8) if slot else 0.0
        return _metal(look, face, streak - 0.5 * max(0.0, far / BAND - 0.55) / 0.45)     # round: a streak of light, darker edges
    if far >= CAP:                                          # a cap: a thin plate over the tip, its edge catches the light
        if side > (_width(far) if far < LONG else 0.0) + PLATE - max(0.0, far - LONG):
            return None
        face = (1.2 if u < -front else (1.0 if u < front else 0.6)) * (1.0 if v < 0 else 0.92)
        if far < CAP + EDGE:
            return _metal(look, face, 0.75 if v < 0 else 0.45)
        return _metal(look, face * 0.95, 0.45 * max(0.0, 1 - abs(side - front) / 1.2))
    if side > _width(far):
        return None
    face = 1.6 if u < -front else (1.12 if u < front else 0.66)
    light = face * (1.12 - 0.24 * (v + LONG) / (2 * LONG)) * (1.0 if far <= TIP else 1.22 if v < 0 else 0.8)
    if side > front and CUT_TO < far < CUT_FROM:            # the slopes of the cuts: one looks up, one down
        light *= 0.72 if v < 0 else 1.25
    line = min(abs(side - front), abs(far - TIP) * 1.2)     # where two faces meet, a thin pale line
    body = _mix(tuple(min(255.0, c * light) for c in colour), look.line, 0.5 * max(0.0, 1 - line / 0.9))
    near = max(0.0, min(far - BAND, r - SOCKET))                    # the shadow of what stands off it, and the caps' thin one
    dark = max(0.6 * max(0.0, 1 - near / SHADOW), 0.5 * max(0.0, 1 - (CAP - far) / 1.3))
    return tuple(c * (1 - dark) for c in body)


def _palette(seen):
    """{colour: one of at most COLOURS} for a Counter of colours: boxes of colours, the widest and fullest cut in two until there are enough."""
    boxes = [list(seen)]
    spread = lambda box: max((max(c[k] for c in box) - min(c[k] for c in box), k) for k in range(3))
    while len(boxes) < min(COLOURS, len(seen)):
        box = max(boxes, key=lambda b: spread(b)[0] * sum(seen[c] for c in b) ** 0.4)     # often seen: finer
        k = spread(box)[1]
        middle = (max(c[k] for c in box) + min(c[k] for c in box)) / 2
        boxes.remove(box)
        boxes += [[c for c in box if c[k] <= middle], [c for c in box if c[k] > middle]]
    out = {}
    for box in boxes:
        n = sum(seen[c] for c in box)
        mean = tuple(round(sum(c[k] * seen[c] for c in box) / n) for k in range(3))
        out.update(dict.fromkeys(box, mean))
    return out


@functools.cache
def rows(colour, size, look=SILVER):
    """size rows of RGB5A3 values, at most COLOURS different ones."""
    scale, places = 128 / size, [(i + 0.5) / 3 for i in range(3)]
    out = []
    for y in range(size):
        out.append([])
        for x in range(size):                               # nine samples a pixel: smooth edges
            up = (PATTERN[y % 4][x % 4] + 0.5) / 16
            back = background((x + 0.5) * scale - 64, (y + 0.5) * scale - 64)
            seen = [crystal((x + dx) * scale - 64, (y + dy) * scale - 64, colour, look) or back for dx in places for dy in places]
            out[-1].append(tuple(min(31, int(sum(c[k] for c in seen) / 9 * 31 / 255 + up)) for k in range(3)))
    near = _palette(Counter(c for row in out for c in row))
    return [[0x8000 | r << 10 | g << 5 | b for r, g, b in (near[c] for c in row)] for row in out]
