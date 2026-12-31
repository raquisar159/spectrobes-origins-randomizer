"""HD texture pack: makes sharper versions of the game's pictures with an AI upscaler, for Dolphin to show.

What it does:
  Takes the pictures that textures.py finds, enlarges them 4x with Real-ESRGAN on this computer's graphics card, and writes
  them under the names Dolphin looks for. Nothing is sent anywhere, and the game's files stay as they are.
  Left out: areas (unless asked for; three pictures of them always, ALWAYS), effects, menus in other languages than the US game's, and pictures of 8 pixels (but for the snowflake) or a single colour.

How to run (from the project folder, after: python tools/sr.py textures count):
  python tools/sr.py hd_pack --upscaler FOLDER              the whole pack, in output/hd-pack/RXXE4Q/
  python tools/sr.py hd_pack --upscaler FOLDER --only WORD  only pictures with WORD in the file or texture name
  python tools/sr.py hd_pack --upscaler FOLDER --areas      also the areas (ground, walls, trees), at 2x
  FOLDER: the unpacked Real-ESRGAN ncnn zip (docs/randomizer/hd-textures.md). Stopped halfway? Run it again: it goes on.
  To use the pack: copy RXXE4Q into Load/Textures of Dolphin's user folder and tick Load Custom Textures.

Notes:
  Needs the Pillow picture library (pip install pillow), the only tool here that needs more than Python.
  The pack is game data: it stays under output/ (gitignored). Never commit or share it.
  The settings window's HD textures tab does all of this for players (tools/randomizer/hd_textures.py).
  Works in batches with pauses, so a game running at the same time keeps most of the graphics card.

Details
  small(): the AI leaves noise in the lowest bits of the colours, which PNG can't compress; rounding it away nearly halves the pack.
  Colour and transparency are enlarged apart (NAME.png and NAME.a.png), since the upscaler only smooths transparency. Colour is
  first spread into the see-through part, or its black would show as a dark edge. Each result is made small again and
  compared with the original; one that differs too much gets the difference back (give_back), as areas, stone and digits always do;
  one that is still wrong, or was noise, is replaced by a plain enlargement and listed in plain.txt.
  smooth_steps(): the glass of the name keyboard has 16 shades, and the upscaler would draw a line at each step between two.
  cloth(): the cloths over Haven Village's streets get a new, finer weave and smooth tears.
  rocky(): the walls of the first Stone Marker's cave are soft in the game itself; they get the grain of a cliff from the same area.
  flake(): the snowflake's rim isn't clear in the game, so one close to the camera is a square; it gets a clear one. No AI.
  built_label(): the randomizer's own "Key Items" label isn't in the game's files, so it is drawn here as the build draws it.
  Models: each picture gets both names, with and without _m (docs/randomizer/hd-textures.md, Names), as two names for one file on disk.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import os
import re
import shutil
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor

from randomizer.gamedata import GAME, STAGE_LIST, own_dlls, read_stage_list
from randomizer.menu_option import ARC as MENU
from research.textures import WORKERS, dolphin_name, drawn_solid, kind, listed, repeats, rgba, textures

OUT = Path(__file__).resolve().parents[2] / "output" / "hd-pack"
SKIP = ("areas", "effects")                                # areas only with --areas
NO_PICTURE = ("0", "1", "2", "3")                          # grey formats: in areas these are light, shadow and masks
LABEL = "US/timg/menu_fnt06.tpl"                          # the label our build adds to the pause menu
OTHER_LANGUAGE = re.compile(r"/(jp|fr|de|it|es|ne)[/.]", re.I)      # the US game reads us; ne is Dutch
# The first is cleanest on words and small numbers; the second is made for photos, softer on ground, rock and rough skin.
MODEL = {"menus and text": "realesr-animevideov3", "areas": "realesrgan-x4plus", "enemies": "realesrgan-x4plus",
         "bosses": "realesrgan-x4plus"}
SCALE = {"areas": 2}                                       # the rest 4: ground is seldom seen closer (docs/randomizer/hd-textures.md)
OTHER_MODEL = "realesrgan-x4plus-anime"                    # crispest on people and Spectrobes
# Stone: fossils, rocks and the ground they are cleaned on, their icons in the Lab. The two models for drawings wipe
# its grain into smooth patches, so it goes through the photo one and then give_back(). The cards of the fossils only
# through the photo one: give_back() also brings back the coarse dots of their blue background.
STONE = re.compile(r"^(EXCAVATE/(\w+_STONE|kaseki_\d+_F)\.|KASEKI/(GANSEKI|KOMAINU|STRATUM)/)|/(ex_ico_s\d|ex_blk_ico_|lab_ico_s\d)", re.I)
CARD = re.compile(r"/item_pic/STONE_", re.I)
# Digits: the upscaler makes most of them too bright. All of a set get give_back(), or a 1 would be whiter than the 0 beside it.
DIGIT = re.compile(r"^LAYOUT/.*num_?([a-z]+_?)?\d+[a-z]?(\.tpl)?$", re.I)
# The speech bubble: the upscaler thins the cream line at the corner picture's edge, which the game stretches along the whole box,
# so without give_back() the tail's own cream line looks pasted on.
BUBBLE = re.compile(r"^LAYOUT/common/talk_window\.arc/.*win\d+\.tpl", re.I)
# The glass buttons of the name keyboard: their see-through colours have 16 shades, and the upscaler draws a line at each step.
GLASS = re.compile(r"^LAYOUT/common/_?name\.arc/.*name_(button|cell)", re.I)
# The cloths over Haven Village's streets: four to a 256x256 picture, a coarse weave, holes that are either there or not.
# Enlarged they stay grain with stairs for edges, so their weave is taken off and a finer one drawn (cloth()).
CLOTH = re.compile(r"^STAGE/.*MuraCloth", re.I)
# The walls of the first Stone Marker's cave: the left half of their picture. ROCK: a cliff of the same area, and its part without grass.
CAVE = re.compile(r"^STAGE/.*STG1_04_HAKKUTU\.brres/s01_04_najia_03$", re.I)
ROCK, ROCK_PART = "s01_04_cliff_04", (0, 312, 512, 512)
# Area pictures that are always made, also without the areas: {file: picture}
ALWAYS = {"STAGE/Fld/01Wiitera/STG1_03muraCloth.brres": "cloth_01", "STAGE/Fld/01Wiitera/STG1_15_MuraCloth.brres": "S15_cloth_01",
          "STAGE/Fld/01Wiitera/STG1_04_HAKKUTU.brres": "s01_04_najia_03"}
# The falling snow, 8x8: the only picture that small in the pack
SNOW = "LAYOUT/effect/snow.tpl"
FLAKE = 8                       # times as big: 64x64, enough for a round rim
SHADE = 17                      # one such shade, of 255
BORDER = 16                     # pixels put round each picture: one 8 pixels thin crashes the graphics driver
BATCH, PAUSE = 60, 1.0          # pictures at a time, seconds between
MIRROR_FROM = 128               # area pictures this big go on past their edge as in a mirror; in some smaller ones that costs grain in the middle
TOO_DIFFERENT = 12              # average difference (of 255) from the original
NOISE = 40                      # the same before give_back(): smeared grass is at most 26, too bright digits 30, noise far more
STEP, BUSY = 4, 12              # colours are rounded to steps of 4 where they differ by 12 or more within 5x5 pixels, else of 2
EDGE = 8                        # pixels round what can be seen that keep their colour, for smooth edges
running = None                  # the upscaler at work now (run_upscaler)


def area_files(game=GAME):
    """The area files that the game's stage lists name, and the gimmicks: about half of STAGE/ is never loaded.
    game: the unpacked game folder; of STAGE it needs Fld, Gimmick and List."""
    out = {p.relative_to(game).as_posix().lower() for p in (game / "STAGE/Gimmick").rglob("*.brres")}
    for _, text in read_stage_list((game / STAGE_LIST).read_bytes()):
        lines = (game / text).read_text("latin1").splitlines() if (game / text).is_file() else []
        for line in lines:
            if not line.startswith("MINI_MAP"):
                out |= {f"stage/fld/{f}".lower() for f in re.findall(r'"([^"]+\.brres)"', line.split("//")[0], re.I)}
    return out


def wanted(row, areas=()):
    if ALWAYS.get(row[0]) == row[2] or row[0] == SNOW:
        return True
    if kind(row[0]) == "areas":
        return row[0].lower() in areas and str(row[5]) not in NO_PICTURE and max(int(row[3]), int(row[4])) > 8
    return (kind(row[0]) not in SKIP and not OTHER_LANGUAGE.search(row[0]) and "/gomi/" not in row[0]      # gomi: rubbish
            and not row[0].startswith("FONT/debug")
            and max(int(row[3]), int(row[4])) > 8)


def spread_colour(im):
    """The picture without transparency, its colours carried on into the see-through part."""
    from PIL import Image, ImageFilter
    clear = im.getchannel("A").point(lambda v: 255 if v == 0 else 0)
    out = im.convert("RGB")
    if clear.getbbox():
        under = Image.new("RGB", im.size)
        for radius in (32, 8, 3, 1):
            near = im.convert("RGBa").filter(ImageFilter.BoxBlur(radius)).convert("RGBA")
            under.paste(near.convert("RGB"), mask=near.getchannel("A").point(lambda v: 255 if v else 0))
        out.paste(under, mask=clear)
    return out


def tiles(im):
    """(sideways, up and down): do the picture's opposite edges fit together, as in one made to repeat?"""
    from PIL import Image, ImageChops, ImageStat
    def apart(p, q):
        return max(ImageStat.Stat(ImageChops.difference(p, q)).mean)
    out = []
    for flat in (im.convert("RGB"), im.convert("RGB").transpose(Image.TRANSPOSE)):
        w, h = flat.size
        first, second, last = (flat.crop((x, 0, x + 1, h)) for x in (0, 1, w - 1))
        before = flat.crop((w - 2, 0, w - 1, h))
        out.append(apart(first, last) <= max(6, 1.6 * max(apart(first, second), apart(before, last))))
    return tuple(out)


def bordered(im, wrap=(False, False), mirror=False):
    """The picture with BORDER more pixels on every side: its outermost ones repeated or, where wrap says so
    (sideways, up and down), the opposite side's, so that a repeating picture still fits itself afterwards.
    mirror: the other sides go on as in a mirror; the photo model takes repeated pixels in stone and grass for stripes, and draws them inwards."""
    from PIL import Image, ImageOps
    w, h, b = *im.size, BORDER
    if any(wrap):
        across, down = b if wrap[0] else 0, b if wrap[1] else 0
        big = Image.new(im.mode, (w + 2 * across, h + 2 * down))
        for x in range(across % w - w if across else 0, w + 2 * across, w):
            for y in range(down % h - h if down else 0, h + 2 * down, h):
                big.paste(im, (x, y))
        if all(wrap):
            return big
        edge = bordered(big, mirror=mirror)
        return edge.crop((across, down, edge.width - across, edge.height - down))
    if mirror and min(w, h) >= b:
        out = Image.new(im.mode, (w + 2 * b, h + 2 * b))
        for x, across in ((b - w, ImageOps.mirror), (b, lambda i: i), (b + w, ImageOps.mirror)):
            for y, down in ((b - h, ImageOps.flip), (b, lambda i: i), (b + h, ImageOps.flip)):
                out.paste(down(across(im)), (x, y))
        return out
    out = Image.new(im.mode, (w + 2 * b, h + 2 * b))
    wide = Image.new(im.mode, (w + 2 * b, h))
    wide.paste(im.crop((0, 0, 1, h)).resize((b, h)), (0, 0))
    wide.paste(im.crop((w - 1, 0, w, h)).resize((b, h)), (w + b, 0))
    wide.paste(im, (b, 0))
    out.paste(wide.crop((0, 0, w + 2 * b, 1)).resize((w + 2 * b, b)), (0, 0))
    out.paste(wide.crop((0, h - 1, w + 2 * b, h)).resize((w + 2 * b, b)), (0, h + b))
    out.paste(wide, (0, b))
    return out


def without_weave(im):
    """The cloth's pattern without its threads, for the upscaler: it takes them for grain and enlarges each."""
    from PIL import Image, ImageFilter
    return Image.blend(im, im.filter(ImageFilter.GaussianBlur(1.3)), .8)


def cloth(im, alpha):
    """The enlarged pattern im with threads of 4 pixels, and holes with smooth edges from the original's see-through part."""
    import random
    from PIL import Image, ImageChops, ImageFilter
    luck, (w, h) = random.Random(1), im.size                # always the same threads
    down, across = ([luck.randint(-14, 14) for _ in range(n // 4 + 1)] for n in (w, h))
    round_ = (-26, 8, 16, 2)                                # light and shade over one thread
    grey = Image.new("L", im.size)
    grey.putdata([128 + luck.randint(-7, 7) + (round_[y % 4] + across[y // 4] if (x // 4 + y // 4) % 2 else round_[x % 4] + down[x // 4])
                  for y in range(h) for x in range(w)])
    im = ImageChops.overlay(im, Image.merge("RGB", (grey,) * 3))
    im.putalpha(alpha.resize(im.size, Image.BICUBIC).filter(ImageFilter.GaussianBlur(5)).point(lambda v: max(0, min(255, v * 4 - 384))))
    return im


def rock_grain(cliff):
    """The grain of the cliff picture's bare part around middle grey: twice, the second upside down, so that it repeats without a seam."""
    from PIL import Image, ImageChops, ImageFilter, ImageOps
    bare = cliff.convert("L").crop(ROCK_PART)
    w, h = bare.width, 2 * bare.height
    wide = Image.new("L", (3 * w, 3 * h))
    for x in range(0, 3 * w, w):
        for y in range(0, 3 * h, h):
            wide.paste(bare, (x, y))
            wide.paste(ImageOps.flip(bare), (x, y + bare.height))
    return ImageChops.subtract(wide, wide.filter(ImageFilter.GaussianBlur(6)), 1 / 1.6, 128).crop((w, h, 2 * w, 2 * h))


def rocky(im, grain):
    """The enlarged cave picture with that grain on its left half, the walls; the right half is a cliff outside, sharp already."""
    from PIL import Image, ImageChops
    half, all_over = im.crop((0, 0, im.width // 2, im.height)), Image.new("L", (im.width // 2, im.height))
    for x in range(0, half.width, grain.width):
        for y in range(0, half.height, grain.height):
            all_over.paste(grain, (x, y))
    im.paste(ImageChops.overlay(half, Image.merge("RGB", (all_over,) * 3)), (0, 0))
    im.putalpha(255)
    return im


def flake(im):
    """The snowflake enlarged, fading to nothing before the picture's edge."""
    import math
    from PIL import Image, ImageChops
    im = im.resize((im.width * FLAKE, im.height * FLAKE), Image.BICUBIC)
    fade, (w, h) = Image.new("L", im.size), im.size
    out = [min(1, max(0, (.98 - math.hypot(2 * x + 1 - w, 2 * y + 1 - h) / w) / .53)) for y in range(h) for x in range(w)]     # 1 in the middle, 0 at the rim
    fade.putdata([round(255 * f * f * (3 - 2 * f)) for f in out])
    im.putalpha(ImageChops.multiply(im.getchannel("A"), fade))
    return im


def recipe(row):
    """(model, does it always get give_back(), or "cloth", "cave" or "flake") for one row of the list."""
    path, what = "/".join(filter(None, row[:3])), kind(row[0])
    if row[0] == SNOW:
        return MODEL["menus and text"], "flake"
    if CLOTH.search(path):
        return MODEL["menus and text"], "cloth"
    if CAVE.search(path):
        return MODEL["menus and text"], "cave"
    stone = bool(STONE.search(path))
    model = MODEL["areas"] if stone or CARD.search(path) else MODEL.get(what, OTHER_MODEL)
    return model, stone or what == "areas" or bool(DIGIT.search(path) or BUBBLE.search(path))


def built_label(file, data):
    """[(path inside, texture)]: the "Key Items" label that the randomizer's build adds to the pause menu's file, as textures() would find it."""
    if file != MENU:
        return []
    from randomizer.label_picture import key_items
    from research.layouts import u8_files
    return [(LABEL, t) for _, t in textures(key_items(dict(u8_files(data))), LABEL)]


def with_label(rows, game):
    """The rows of textures.scan() and, if the pause menu's pictures are among them, one for our label."""
    if not any(r[0] == MENU for r in rows):
        return rows
    return [*rows, *((MENU, inside, *t[:5], dolphin_name(t)) for inside, t in built_label(MENU, (Path(game) / MENU).read_bytes()))]


def smooth_steps(im):
    """Soft shading instead of steps of one shade: blurred, but no colour moves further than the rounding to that shade had moved it.
    What can be seen through stays exactly as it is, or a faint haze would stand round the button."""
    from PIL import ImageChops, ImageFilter
    alpha = im.getchannel("A")
    low, high = im.point(lambda v: v - SHADE // 2 - 1), im.point(lambda v: v + SHADE // 2 + 1)
    for _ in range(6):
        im = ImageChops.darker(ImageChops.lighter(im.filter(ImageFilter.GaussianBlur(1.5)), low), high)
    im.putalpha(alpha)
    return im


def take(job):
    """Writes one game file's pictures to work/in; returns [(name, kind, format, levels, (*recipe(), drawn_solid()))]."""
    from PIL import Image
    file, rows = job
    data = (GAME / file).read_bytes()
    found, done = textures(data, file) + built_label(file, data), []
    again = repeats(data) if kind(file) == "areas" else {}
    solid = drawn_solid(data)
    for r in rows:
        t = next(t for inside, t in found if inside == r[1] and t[0] == r[2])
        im = Image.frombytes("RGBA", t[1:3], rgba(t))
        if all(low == high for low, high in im.getextrema()):
            continue
        name = dolphin_name(t)
        im.save(OUT / "work/original" / f"{name}.png")
        if recipe(r)[1] == "flake":                          # nothing for the upscaler
            done.append((name, kind(file), t[3], int(r[6]), (*recipe(r), False)))
            continue
        if GLASS.search("/".join(r[:3])):
            im = smooth_steps(im)
        whole = t[0] in solid                                # its colours show everywhere, so none may be replaced
        spread = im.convert("RGB") if t[3] in (0, 1) or whole else spread_colour(im)
        if recipe(r)[1] == "cloth":
            spread = without_weave(spread)
        if recipe(r)[1] == "cave":
            cliff = next(t for _, t in found if t[0] == ROCK)
            rock_grain(Image.frombytes("RGBA", cliff[1:3], rgba(cliff))).save(OUT / "work/original" / f"{name}.grain.png")
        wrap = tuple(a and b for a, b in zip(again.get(t[0], (False, False)), tiles(spread)))
        mirror = bool(STONE.search("/".join(r[:3]))) or kind(file) == "areas" and min(im.size) >= MIRROR_FROM
        bordered(spread, wrap, mirror).save(OUT / "work/in" / f"{name}.png")
        low, high = im.getextrema()[3]
        if t[3] not in (0, 1) and low < high:
            bordered(im.getchannel("A").convert("RGB"), wrap, mirror).save(OUT / "work/in" / f"{name}.a.png")
        done.append((name, kind(file), t[3], int(r[6]), (*recipe(r), whole)))
    return done


def difference(new, old, whole=False):
    """How far the new picture, made small again, is from the original: the average over what can be seen (whole: of all its colours)."""
    from PIL import Image, ImageChops, ImageStat
    if whole:
        new, old = (Image.merge("RGBA", (*i.split()[:3], Image.new("L", i.size, 255))) for i in (new, old))
    flat = [Image.alpha_composite(Image.new("RGBA", old.size, (128, 128, 128, 255)), i).convert("RGB")
            for i in (new.resize(old.size, Image.BOX), old)]
    return max(ImageStat.Stat(ImageChops.difference(*flat)).mean)


def give_back(new, old):
    """Adds to the enlarged picture new what it lost of old: made small again it is old, only finer. AI smears grass."""
    from PIL import Image, ImageChops
    half = ImageChops.subtract(old, new.resize(old.size, Image.BOX), 2, 128).resize(new.size, Image.BICUBIC)
    for _ in range(2):                                      # half the difference, twice: a whole one doesn't fit in 0-255
        new = ImageChops.add(new, half, 1, -128)
    return new


def finish(job):
    """Puts one picture together, checks it and writes it into the pack; returns its name if the AI version was dropped."""
    from PIL import Image
    name, what, fmt, levels, (_, fix, whole) = job
    old = Image.open(OUT / "work/original" / f"{name}.png").convert("RGBA")
    scale = FLAKE if fix == "flake" else 4 if fix in ("cloth", "cave") else SCALE.get(what, 4)
    size = (old.width * scale, old.height * scale)
    up, up_alpha = (OUT / "work/up" / f"{name}{end}.png" for end in ("", ".a"))
    inner = (BORDER * 4, BORDER * 4, (BORDER + old.width) * 4, (BORDER + old.height) * 4)

    def cut(path, mode, fix):
        """The upscaler's 4x picture without its border, at the size the pack gets; fix: with give_back()."""
        nonlocal noise
        whole = Image.open(path).convert(mode)
        if whole.size != ((old.width + 2 * BORDER) * 4, (old.height + 2 * BORDER) * 4):
            return whole                                    # not what was asked for: the check below drops it
        if scale != 4:
            whole = whole.resize([n * scale // 4 for n in whole.size], Image.BOX)
        if fix and mode == "RGB":                                   # with the border on, so that repeating pictures still fit
            seen = Image.open(OUT / "work/in" / path.name).convert(mode)
            noise = difference(whole.convert("RGBA"), seen.convert("RGBA")) > NOISE
            whole = give_back(whole, seen)
        return whole.crop([n * scale // 4 for n in inner])

    def put_together(fix):
        if fix == "cloth":
            return cloth(cut(up, "RGB", False), old.getchannel("A"))
        if fix == "cave":
            return rocky(cut(up, "RGB", True), Image.open(OUT / "work/original" / f"{name}.grain.png"))
        new = cut(up, "RGB", fix)
        if fmt in (0, 1, 2, 3):                    # grey pictures stay grey
            new = new.convert("L").convert("RGB")
        if fmt in (0, 1):
            alpha = new.convert("L")
        elif up_alpha.exists():
            alpha = cut(up_alpha, "L", fix)
        else:
            alpha = plain.getchannel("A").resize(new.size)
        new.putalpha(alpha)
        return new

    like = old
    if fix == "cloth":                                      # its threads are new, so it's the pattern that has to fit
        like = without_weave(spread_colour(old))
        like.putalpha(old.getchannel("A"))

    def good():
        return new.size == size and not noise and difference(new, like, whole) <= TOO_DIFFERENT

    if whole:                                               # colours and see-through part each on their own
        plain = Image.merge("RGBA", [band.resize(size, Image.LANCZOS) for band in old.split()])
    else:
        plain = old.convert("RGBa").resize(size, Image.LANCZOS).convert("RGBA")
    new, dropped, noise = plain, None, False
    if up.exists():
        new = put_together(fix)
        if not fix and new.size == size and not good():     # crisp, but too bright or too dark: most digits of the levels
            new = put_together(True)
    if fix == "flake":
        new = flake(old)
    elif not up.exists() or not good():
        new, dropped = plain, name
    folder = OUT / "RXXE4Q" / what.replace(",", "").replace(" ", "-")
    folder.mkdir(parents=True, exist_ok=True)
    names = [name]
    if what != "menus and text":
        base = name.replace("_m_", "_")
        names = [base, re.sub(r"^(tex1_\d+x\d+)_", r"\1_m_", base)]
    first = folder / f"{names[-1]}.png"
    if levels > 1 or what == "areas":           # Dolphin uses these also where the game's texture has none: no flicker far away
        for n in range(1, 12 if what == "areas" else levels + 2):
            w, h = size[0] >> n, size[1] >> n
            if not (w and h) or what == "areas" and min(w, h) < 4:
                break
            little = (Image.merge("RGBA", [band.resize((w, h), Image.BOX) for band in new.split()]) if whole
                      else new.resize((w, h), Image.BOX))
            small(little, whole=whole).save(folder / f"{names[-1]}_mip{n}.png")
    small(new, whole=whole).save(first)
    for other in names[:-1]:
        (folder / f"{other}.png").unlink(missing_ok=True)
        link(first, folder / f"{other}.png")
    return dropped


def rounded(im, step):
    """The colours in steps of `step`: noise in the lowest bits is most of a PNG's size. Black, white, solid and clear stay exact."""
    if step < 2:
        return im
    table = [255 if v == 255 else min(255, (v + step // 2) // step * step) for v in range(256)]
    return im.point(table * len(im.getbands()))


def gentle(im, step):
    """rounded() where the picture is busy, and only half as coarse where it is smooth: there steps of 4 show as faint bands."""
    from PIL import ImageChops, ImageFilter
    if step < 2:
        return im
    seen = im.convert("RGB")
    r, g, b = ImageChops.subtract(seen.filter(ImageFilter.MaxFilter(5)), seen.filter(ImageFilter.MinFilter(5))).split()
    busy = ImageChops.lighter(ImageChops.lighter(r, g), b).point(lambda v: 255 if v >= BUSY else 0)
    out = rounded(im, step // 2).copy()
    out.paste(rounded(im, step), mask=busy)
    return out


def cleared(im):
    """Black where the picture is fully see-through and nothing seen is near: that colour never shows, but takes room."""
    from PIL import Image, ImageFilter
    near = im.getchannel("A").point(lambda v: 255 if v else 0).filter(ImageFilter.MaxFilter(2 * EDGE + 1))
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    out.paste(im, mask=near)
    return out


def small(im, step=STEP, whole=False):
    """The picture as the pack stores it, a little over half the size: colours gently rounded, and without what never shows (whole: all does)."""
    solid = im.mode == "RGB" or im.getextrema()[3][0] == 255
    return gentle(im.convert("RGB") if solid else im if whole else cleared(im), step)


def link(old, new):
    """A second name for the same file, or a copy where the drive can't do that (exFAT)."""
    try:
        os.link(old, new)
    except OSError:
        shutil.copyfile(old, new)


def looks_broken(got, sent):
    """True if most of a batch came back as something else: a graphics card can write noise and report no error."""
    from PIL import Image
    back = [p for p in got.iterdir() if (sent / p.name).exists()]
    bad = sum(difference(Image.open(p).convert("RGBA"), Image.open(sent / p.name).convert("RGBA")) > TOO_DIFFERENT for p in back)
    return bad >= 10 and bad > len(back) / 2


def run_upscaler(command):
    """Runs it and returns (exit code, what it said). It stays in `running` meanwhile, for whoever has to stop it.
    At normal priority, also when we have a low one: its threads wait for each other, and on a busy processor a low
    priority all but stops it. Its work is on the graphics card anyway."""
    global running
    with own_dlls():
        running = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                                   errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                                   | getattr(subprocess, "NORMAL_PRIORITY_CLASS", 0))
    said = running.communicate()[1]
    code, running = running.returncode, None
    return code, said


def upscale(program, model, todo, before, after):
    """Runs the upscaler with one model over these pictures, a batch at a time. before(): called before each batch;
    after(pictures, seconds): after it."""
    exe = next(program.glob("realesrgan-ncnn-vulkan*.exe"), None) if program else None
    if todo and not exe:
        raise SystemExit("no realesrgan-ncnn-vulkan.exe there: give its folder with --upscaler")
    batch, got = OUT / "work/batch", OUT / "work/batch-up"
    for at in range(0, len(todo), BATCH):
        before()
        start = time.time()
        for d in (batch, got):
            shutil.rmtree(d, ignore_errors=True)
            d.mkdir()
        for p in todo[at:at + BATCH]:
            link(p, batch / p.name)
        code, said = run_upscaler([exe, "-i", batch, "-o", got, "-n", model, "-s", "4", "-m", program / "models", "-j", "1:1:1"])
        if code or "failed" in said or not any(got.iterdir()):      # it writes noise after an error and says OK
            raise SystemExit("The upscaler failed, so this stops here: the graphics card's driver may have crashed. It said: " + said[-400:])
        if looks_broken(got, batch):
            raise SystemExit("The upscaler gives broken pictures on this graphics card, so this stops here.")
        for p in got.iterdir():
            p.replace(OUT / "work/up" / p.name)
        time.sleep(PAUSE)
        after(todo[at:at + BATCH], time.time() - start)


def pixels(picture):
    """How much work a picture in work/in is: its size with the border, from its name."""
    w, h = map(int, re.match(r"tex1_(\d+)x(\d+)", picture.name).groups())
    return (w + 2 * BORDER) * (h + 2 * BORDER)


def use(game, out):
    """Another game folder and pack folder than the project's (also run in each worker process)."""
    global GAME, OUT
    GAME, OUT = Path(game), Path(out)


def once(jobs):
    """Each picture one time: an item's and an area's can be the same but for the levels, and both would get the same names.
    Keeps the first, with the most levels of them all."""
    out = {}
    for name, what, fmt, levels, how in jobs:
        key = name if what == "menus and text" else name.replace("_m_", "_")
        first = out.get(key, (name, what, fmt, levels, how))
        out[key] = (*first[:3], max(first[3], levels), first[4])
    return sorted(out.values())


def by_file(rows, areas=()):
    """{game file: its rows}, each picture in one file only, with the most smaller copies that any of its places needs (areas: all).
    Areas last: a weapon's picture that an area also has is the weapon's, at 4x."""
    rows = sorted((r for r in rows if wanted(r, areas)), key=lambda r: (kind(r[0]) == "areas", r[0]))
    levels, files, seen = {}, {}, set()
    for r in rows:
        need = min(int(r[3]), int(r[4])).bit_length() - 1 if kind(r[0]) == "areas" else int(r[6])
        levels[r[7]] = max(need, levels.get(r[7], 0))
    for r in rows:
        if r[7] not in seen:
            seen.add(r[7])
            files.setdefault(r[0], []).append((*r[:6], levels[r[7]], r[7]))
    return files


def show(done, total, seconds):
    print(f"  {100 * done / total:.0f}%, {seconds:.0f} s", flush=True)


def build(rows, program, game=GAME, out=OUT, before=lambda: None, tell=show, areas=()):
    """Makes the pack out/RXXE4Q from these rows of textures.scan(). before(): called before each batch, may wait or raise.
    tell(done, total, seconds): how far it is, in pixels and seconds of work. areas: area_files(), or nothing for a pack
    without areas (of STAGE the game folder then needs only the files of ALWAYS). Returns (pictures, names only plainly enlarged)."""
    use(game, out)
    for d in ("original", "in", "up"):
        (OUT / "work" / d).mkdir(parents=True, exist_ok=True)
    files = by_file(with_label(rows, game), areas)
    print(f"{sum(map(len, files.values()))} pictures from {len(files)} files", flush=True)
    with ProcessPoolExecutor(WORKERS, initializer=use, initargs=(GAME, OUT)) as pool:
        jobs = once(j for part in pool.map(take, files.items(), chunksize=4) for j in part)
        print(f"{len(jobs)} to enlarge (the rest are one colour or the same)", flush=True)
        model_of = {j[0]: j[4][0] for j in jobs}
        todo = sorted(p for p in (OUT / "work/in").glob("*.png")
                      if p.name.split(".")[0] in model_of and not (OUT / "work/up" / p.name).exists())
        total, done, seconds = sum(map(pixels, todo)), 0, 0.0

        def after(pictures, took):
            nonlocal done, seconds
            done, seconds = done + sum(map(pixels, pictures)), seconds + took
            tell(done, total, seconds)
        for model in (MODEL["areas"], OTHER_MODEL, MODEL["menus and text"]):        # slow ones first: the time left isn't guessed too short
            upscale(program, model, [p for p in todo if model_of[p.name.split(".")[0]] == model], before, after)
        print("Putting the pack together...", flush=True)
        dropped = [n for n in pool.map(finish, jobs, chunksize=8) if n]
    return len(jobs), dropped


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\nDetails")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--upscaler", type=Path)
    ap.add_argument("--only", default="", metavar="WORD")
    ap.add_argument("--areas", action="store_true")
    a = ap.parse_args()
    from randomizer.hd_textures import wait_for_dolphin
    made, dropped = build(listed(a.only, every=True), a.upscaler, before=wait_for_dolphin, areas=area_files() if a.areas else ())
    (OUT / "plain.txt").write_text("".join(n + "\n" for n in dropped), encoding="utf-8")
    size = sum(p.stat().st_size / p.stat().st_nlink for p in (OUT / "RXXE4Q").rglob("*.png"))      # two names, one file
    print(f"pack: {OUT / 'RXXE4Q'}, {made} pictures, {size / 1e9:.2f} GB; {len(dropped)} only plainly enlarged (plain.txt)")


if __name__ == "__main__":
    main()
