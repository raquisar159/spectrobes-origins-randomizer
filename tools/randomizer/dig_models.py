"""Dig-spot models: a placed item that is dug up looks like that item, not like a rock.

What it does:
  A library for placed_items.py and the files that fill the three kinds of dig spot. An item that can't be buried
  itself is dug up as a stand-in, a Rock Block, which looks like the plain cube of a buried fossil. This gives it a
  better look:
  - show_cube: every Rock Block looks like the game's other key items, the rainbow cube.
  - install: a spot that holds a weapon shows that weapon's own model, and one that holds an item listed in
    MADE shows the model given there. Works at deposits, random dig spots and Lost Memo spots.
  - the two team slot items show their own 3D models (slot_models.py).
  - Kyptos also show their own model where the game itself buries them, as ordinary finds of a dig spot.
  - mark: the word that a filled spot's record gets, so that the game knows which model belongs there.

How to run (from the project folder):
  a library: placed_items.py calls show_cube before the dig spots are filled (if a kind of check that needs Rock
  Blocks is on) and install after it; the files that fill spots call mark. Not run on its own.

Notes:
  Only looks: a dig spot still holds a Rock Block (ItemTable row 172). The story's own Rock Block in the Excavation Site gets the rainbow cube too.
  Only the models of the items in an area are loaded there (a weapon: 23-118 KB, at most 6 in one area in 15 seeds;
  a Kyptos: 91-108 KB).
  Another model of our own: a line in MADE and its file in FILES in made_models.py. The code has room
  (1,160 of 1,536 bytes used, with the file names of MADE). The build stops if it doesn't fit.
  How the game picks a model: docs/randomizer/fossils.md, *What a dug-up item looks like*.

Details
  Model numbers: 0x40 and up for the lines of MADE, 0x51 + ItemTable row for a weapon (0x52-0x82). The game's own
  pickup models end at 29. The same number is the pickup model and the item model. Only the three shields, the
  last weapons, have the bit 0x80 (SHIELD_BIT).
  The mark: a dig spot's record in the stage file has an "active" word (+0x14) that the game only
  compares with 0. Its low byte becomes the model number (1: none, as in the game), the next byte is 1 at a random
  dig spot that holds a placed item (spot_checks.py asks for it).
  The game frees that file once the area has loaded, so the first hook copies the marks while it is there.
  The hooks, all into one part of the heap block (docs/game/code-patches.md):
  - marks: at the end of Stage_BuildTreasures, copies each record's mark into two spare bytes (+0x16: random spot,
    +0x17: model) of the spot's entry in the stage's own list (24 bytes; the game uses +0 to +0x15), which stays.
  - pick_spot, pick_child: the two calls of Treasure_PickupModelId, when the dig spot is made
    (spot number in r25) and when the Child picks the item up (spot number at r28+0x24). For a
    Rock Block they return the spot's model number, if it has one; for a Kyptos (kind 4, number 1-6) always its model.
  - convert: PickupModel_ToItemModel returns numbers from 0x40 up unchanged.
  - name: ItemModel_NameOf gives our file name for them: "../WEAPON/<file>", as the game puts
    DATA/ITEM/ in front (the disc's path routine, 0x803E2D50, follows ".."). A weapon's name is put together in one
    buffer: both callers copy it into a path at once.
  - rise: the item comes up the way a fossil does (starts underground, rises 15 above the spot, floats
    and turns; TreasurePoint_CubeCtor) instead of popping up and falling. The hook runs once that object
    is made, sets its size, turns the item head up and starts it 15 lower than the spot, as a weapon is longer than
    the fossil's cube.
  - spin: the game turns the item about y, after its x and before its z angle. A lance lies along x and stands up
    with a z angle, so it has to turn about x to turn about its own length.
  - request: TreasurePoint_RequestModels also asks for the models in this area's list, and for the model of each
    Kyptos the game's own roll put in a spot (entry +8: its TreasureContentsTable row, rolled during the load). Both
    must know the same Kyptos: a model that isn't loaded shows nothing.
  - fade_part: one half of the new fade routine, see below.
  A shield's file holds two models: its centre and the disc around it. The game's object for a dug-up item has two
  spare places for one more model of the same file (+0x54, +0x58), which it never uses. SHIELD holds instructions
  changed in place: an object made for a number with SHIELD_BIT uses +0x54, and that place draws the file's
  second model, in the same pass as the first and right after it (the disc is partly see-through, so it goes last).
  The game's fade-out sets only the first model's strength, so its routine is written anew for both (FADE).
  RISE holds six instructions changed in place for that. The rising object has a vector at +0x7D0 that is
  set to 1 and never read; it now holds the start height, which stays -5 for fossils.
"""
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer import ap_item, kyptos_models, made_models, progress
from randomizer.asm import MFLR, MTLR, Asm, add, addi, cmplwi, cmpwi, li, lis, lwz, mr, slwi, stw, stwu
from randomizer.gamedata import CODE_CAVES, HEAP_BLOCK_PATCH, HEAP_BLOCK_USERS, MEMORY_PATCHES, OUT_FILES, dol_read

CUBE = {    # RAM address: (original instruction, ours)
    0x801E88AC: ("38600010", "3860001C"),       # Rock Block's pickup model: 0x1C, the other key items' cube
    0x80275434: ("4082004C", "4800004C"),       # and set up like those: scale 1.5 (bne -> b)
}
RISE = {    # RAM address: (original instruction, ours); in place, for the items with a model of their own
    0x80275430: ("2C1B0015", "281A0040"),       # key item: is it one of our models (r26 >= FIRST_MADE)?
    0x80275434: ("4082004C", "4180004C"),       # no: a scaled model as before; yes: the rising object
    0x802752B4: ("41820260", "4182017C"),       # gear: to the question above instead of straight to the scaled model
    0x80274A60: ("C022B340", "C022B374"),       # the rising object's spare vector: -5 instead of 1 ...
    0x80274C34: ("C002B374", "C01F07D4"),       # ... and the start height is read from there
    0x80274CC8: ("38847A70", "389F06C0"),       # when it starts to turn: from its own angle, not from 0
}
SHIELD = {  # RAM address: (original instruction, ours); in place, so that a shield shows both its models
    0x80274AB8: ("38C00000", "54860630"),       # rising object: one more model if the number (r4) has SHIELD_BIT
    0x80210FEC: ("38C00000", "54860630"),       # the item a Child picks up: the same
    0x8010BFFC: ("38A00000", "38A00001"),       # that model is the second in the file, not the first again
    0x8010C1E4: ("38C00007", "38C00001"),       # it is drawn in the same pass as the first one ...
    0x8010C1EC: ("38E00026", "38E00017"),       # ... and at the same place in the drawing order
}
FLAT, Z_UP, X_UP = 0, 1, 2      # how to turn a model: not at all; its -z end up; its +x end up
KINDS = {       # weapon kind, as in its file's name: (scale, turn)
    "AX": (0.6, Z_UP),          # 20.5 long
    "SW": (0.9, Z_UP),          # 12 long
    "LN": (0.7, X_UP),          # 17 long
    "GL": (1.5, FLAT),          # gloves, 6 long
    "GN": (1.8, FLAT),          # the four kinds of blaster, 4-6 long
    "PG": (1.8, FLAT),
    "LG": (1.8, FLAT),
    "BG": (1.8, FLAT),
    "SH": (0.9, FLAT),          # both parts of a shield, 12 wide
}
WEAPONS = [     # ItemTable rows 1-49 = ArmTable rows: game/WEAPON/WEP_<name>_R.brres
    *"SW_COZMO SW_S004 SW_S009 SW_S017 SW_S023 SW_S027 SW_CARD SW_CARD2".split(),
    *"LN_COZMO LN_S003 LN_S007 LN_S022 LN_S025 LN_CARD LN_CARD2".split(),
    *"AX_COZMO AX_S005 AX_S011 AX_S016 AX_S020 AX_S031 AX_CARD AX_CARD2".split(),
    *"GL_COZMO GL_S001 GL_S008 GL_S013 GL_S021 GL_S026 GL_CARD GL_CARD2".split(),
    *"GN_COZMO PG_S010 PG_S019 PG_S028 PG_S029 PG_S033 LG_S006 LG_S024 LG_S030".split(),
    *"BG_S002 BG_S012 BG_S014 BG_S032 GN_CARD GN_CARD2 SH_COZMO SH_S000 SH_S018".split(),
]
SLOTS = {54: "CHARA/MDL/E001B_1/E001B_1old", 58: "CHARA/MDL/E001C_1/E001C_1old"}  # Battle and Search Team Slot: disc files
                                                # that nothing names; slot_models.dug_up makes what we put there
CLEANED = "cleaned fossil"                      # stands for the item row of the command addCleanStone in MADE
MADE = [        # other items: (their ItemTable rows, file seen from DATA/ITEM without .brres, scale, turn)
    ((*range(67, 97), 161), "../WEAPON/WEP_LN_C000", 1.0, FLAT),  # Lost Memos 1-30, "Lost Memo": made_models.memo_disk
    ((CLEANED,), "TANSA_CUBE", 1.0, FLAT),       # a cleaned fossil: the rock cube of a buried one
    ((ap_item.ROW,), *ap_item.DIG_MODEL, FLAT),  # Archipelago Item: the ball ring; ap_item.install makes the file
    *(((row,), f"../{file}", 1.0, FLAT) for row, file in SLOTS.items()),
    *(((row,), f"../{kyptos_models.FOLDER}{file}", 0.35, FLAT)      # the six Kyptos, 31 high
      for row, file in zip(kyptos_models.ROWS, kyptos_models.FILES.values())),
]
FIRST_MADE, FIRST_ID, END_ID = 0x40, 0x51, 0xC0  # model numbers: MADE, then weapons (+ row)
FIRST_KYPTOS = FIRST_MADE + len(MADE) - len(kyptos_models.ROWS)
SHIELD_BIT = 0x80                               # only the numbers of the shields (rows 47-49) have it

CAVE = 0x8175F000                               # claimed in gamedata.HEAP_BLOCK_USERS
NAMES = 0x8044F038                              # constant texts, claimed in gamedata.CODE_CAVES
PICKUP_ID, REQUEST = 0x801E8774, 0x801C5CC0     # Treasure_PickupModelId(kind, number); request(list, id)
CONTENTS_ROW = 0x8012F2A8                       # (pointer to a TreasureContentsTable row number) -> the row; +0xC item
KEY_ITEM, ROCK_NUMBER = 3, 0x15                 # the Rock Block's kind and number
GEAR = 4                                        # a Kyptos's kind; its number is 1-6
CONTENTS_AT = 8                                 # an entry in the stage's dig-spot list: what the game rolled for it
STAGE_SERVER = -7564                            # its pointer, from r13; the stage is at +0x120
RANDOM_AT, MODEL_AT = 0x16, 0x17                # spare bytes of an entry in the stage's dig-spot list (24 bytes)
FADE, FADE_SIZE = 0x8010BED0, 84                # ItemModel_SetAlpha(object, 0-255): replaced whole
BLR, BEQLR, MTCTR_12, BCTR, NOP = 0x4E800020, 0x4D820020, 0x7D8903A6, 0x4E800420, 0x60000000
MINUS_15, HALF_PI = -19584, -19312              # the game's own numbers, from r2
HOOKS = {   # RAM address: (original instruction, "bl" or "b", label in the cave)
    0x801637F4: ("B9E1004C", "b", "marks"),
    0x8027528C: ("4BF734E9", "bl", "pick_spot"),
    0x801AA818: ("4803DF5D", "bl", "pick_child"),
    0x802D5E78: ("38A0FFFF", "b", "convert"),
    0x8010C46C: ("3C808064", "b", "name"),
    0x80274CDC: ("FC600890", "bl", "spin"),
    0x8027547C: ("48000128", "b", "rise"),
    0x80275C64: ("4BF5005D", "bl", "request"),
}


def mulli(rd, ra, v):
    return (7 << 26) | (rd << 21) | (ra << 16) | (v & 0xFFFF)


def lfs(fd, d, ra):
    return (48 << 26) | (fd << 21) | (ra << 16) | (d & 0xFFFF)


def lfd(fd, d, ra):
    return (50 << 26) | (fd << 21) | (ra << 16) | (d & 0xFFFF)


def addis(rd, ra, v):
    return (15 << 26) | (rd << 21) | (ra << 16) | (v & 0xFFFF)


def stfs(fs, d, ra):
    return (52 << 26) | (fs << 21) | (ra << 16) | (d & 0xFFFF)


def lbz(rd, d, ra):
    return (34 << 26) | (rd << 21) | (ra << 16) | (d & 0xFFFF)


def stb(rs, d, ra):
    return (38 << 26) | (rs << 21) | (ra << 16) | (d & 0xFFFF)


def lhz(rd, d, ra):
    return (40 << 26) | (rd << 21) | (ra << 16) | (d & 0xFFFF)


def sth(rs, d, ra):
    return (44 << 26) | (rs << 21) | (ra << 16) | (d & 0xFFFF)


def fmr(fd, fb):
    return (63 << 26) | (fd << 21) | (fb << 11) | (72 << 1)


def address(rd, at):
    """lis + addi: an address into rd."""
    return [lis(rd, at + 0x8000 >> 16), addi(rd, rd, at & 0xFFFF)]


def expect(at, old):
    """Stop the build if main.dol doesn't hold these bytes (hex) at a RAM address."""
    found = dol_read(at, len(old) // 2).hex()
    if found != old.lower():
        raise SystemExit(f"main.dol at {at:08X}: expected {old.lower()}, found {found}")


def show_cube(log):
    """Rock Blocks look like the rainbow cube; one spoiler line."""
    for at, (old, new) in CUBE.items():
        expect(at, old)
        MEMORY_PATCHES[at] = bytes.fromhex(new)
    log.append("a Rock Block (the stand-in for placed items) looks like the rainbow key-item cube")


def model_of(gives):
    """The model number for what a dig spot gives (Recipes.take's commands), or 0: the cube."""
    for cmd, args in gives:
        item = args[0] if cmd == "addItem" else CLEANED if cmd == "addCleanStone" else None
        if item in range(1, len(WEAPONS) + 1):
            return FIRST_ID + item
        for i, (items, *_) in enumerate(MADE):
            if item in items:
                return FIRST_MADE + i
    return 0


def mark(gives, random_spot=False):
    """The "active" word for the record of a dig spot that holds a Rock Block and gives this."""
    return random_spot << 8 | (model_of(gives) or 1)


def names():
    """The constant texts at NAMES, 6 bytes per weapon: the end of its name (up to 5 letters, then zeros), its kind's
    number. A kind's number is below any letter, so it ends a name."""
    out = b""
    for name in WEAPONS:
        kind, end = name.split("_")
        out += end.encode().ljust(5, b"\0") + bytes([list(KINDS).index(kind)])
    return out + bytes(-len(out) % 4)


def _tables():
    """The data after the code: one 8-byte look per weapon kind, then per MADE line (scale, turn, a spare byte,
    kind letters or where the path starts, from the first look on), the buffer for a weapon's file name, the paths."""
    looks = b"".join(struct.pack(">fBx2s", *look, kind.encode()) for kind, look in KINDS.items())
    buffer, paths = b"../WEAPON/WEP_".ljust(28, b"\0"), b""
    for _, path, scale, turn in MADE:
        looks += struct.pack(">fBxH", scale, turn, 8 * (len(KINDS) + len(MADE)) + len(buffer) + len(paths))
        paths += path.encode() + b"\0"
    return looks, buffer, paths + bytes(-len(paths) % 4)


def _code(looks):
    """The code; looks = address of the data after it."""
    buffer = looks + len(_tables()[0])
    ours = lambda: [addi(0, 8, -FIRST_MADE), cmplwi(0, END_ID - FIRST_MADE)]    # then "blt": r8 is one of our models
    a = Asm(CAVE)
    a.at("marks")                               # r29 = stage, r31 = the file's dig-spot records
    a(lwz(5, 0x60, 29), lwz(6, 0x5C, 29))       # how many entries, the first one
    a.at("next")
    a(cmpwi(5, 0))
    a.br("beq", "copied")
    a(lwz(7, 0, 6), mulli(7, 7, 28), add(7, 31, 7), lwz(7, 0x14, 7), sth(7, RANDOM_AT, 6))
    a(addi(6, 6, 24), addi(5, 5, -1))
    a.br("b", "next")
    a.at("copied")
    a(0xB9E1004C)                               # the game's own instruction: lmw r15,76(r1)
    a.br("b", 0x801637F8)

    a.at("pick_spot")                           # r3 kind, r4 number -> r3 pickup model
    a(mr(5, 25))
    a.br("b", "pick")
    a.at("pick_child")
    a(lwz(5, 0x24, 28))
    a.at("pick")                                # r5 = spot number
    a(cmpwi(3, GEAR), addi(6, 4, -1))
    a.br("beq", "pick_gear")
    a(cmpwi(3, KEY_ITEM))
    a.br("bne", "game")
    a(cmpwi(4, ROCK_NUMBER))
    a.br("bne", "game")
    a(lwz(6, STAGE_SERVER, 13), lwz(6, 0x120, 6), cmpwi(6, 0))      # the stage, if one is loaded
    a.br("beq", "game")
    a(lwz(7, 0x60, 6), (31 << 26) | (5 << 16) | (7 << 11) | (32 << 1))      # cmplw r5,r7: spot count
    a.br("bge", "game")
    a(lwz(7, 0x5C, 6), mulli(5, 5, 24), add(7, 7, 5), lbz(6, MODEL_AT, 7))
    a(cmplwi(6, FIRST_MADE))
    a.br("blt", "game")
    a(mr(3, 6), BLR)
    a.at("pick_gear")
    a(cmplwi(6, len(kyptos_models.ROWS)))
    a.br("bge", "game")
    a(addi(3, 6, FIRST_KYPTOS), BLR)
    a.at("game")
    a.br("b", PICKUP_ID)

    a.at("convert")                             # r3 pickup model -> r5 item model (-1: none)
    a(li(5, -1), cmplwi(3, FIRST_MADE))
    a.br("blt", "small")
    a(mr(5, 3))
    a.at("small")
    a(cmplwi(3, 29))                            # the comparison the game goes on with
    a.br("b", 0x802D5E7C)

    a.at("look")                                # r8 our model number -> r5 its look, r6 a weapon's name; r0 stays
    a(cmplwi(8, FIRST_ID), addi(5, 8, len(KINDS) - FIRST_MADE))
    a.br("blt", "looked")
    a(mulli(8, 8, 6), address(6, NAMES - 6 * (FIRST_ID + 1)), add(6, 6, 8), lbz(5, 5, 6))
    a.at("looked")
    a(slwi(8, 5, 3), address(5, looks), add(5, 5, 8), BLR)

    a.at("name")                                # r3 item model -> r3 its file name
    a(mr(8, 3), ours())
    a.br("blt", "our_name")
    a(lis(4, 0x8064))                           # the game's own instruction
    a.br("b", 0x8010C470)
    a.at("our_name")
    a(MFLR)
    a.br("bl", "look")
    a(MTLR, cmplwi(3, FIRST_ID), lhz(7, 6, 5))
    a.br("bge", "weapon_name")
    a(address(3, looks), add(3, 3, 7), BLR)
    a.at("weapon_name")
    a(address(3, buffer), sth(7, 14, 3), li(7, ord("_")), stb(7, 16, 3), mr(4, 3))
    a.at("letter")
    a(lbz(7, 0, 6), cmplwi(7, 32))
    a.br("blt", "name_end")
    a(stb(7, 17, 4), addi(4, 4, 1), addi(6, 6, 1))
    a.br("b", "letter")
    a.at("name_end")
    a(li(7, ord("_")), stb(7, 17, 4), li(7, ord("R")), stb(7, 18, 4), li(7, 0), stb(7, 19, 4), BLR)

    a.at("fade_part")                           # r3 = a model, 8(r1) = 0x43300000 and the strength: sets it (0 to 1)
    a(lfd(1, 8, 1), lfd(2, -26888, 2), lfs(0, -26896, 2), 0xEC211028, 0xEC210024)       # f1 = (f1 - f2) / f0, as the game
    a(li(4, 1), lwz(12, 0, 3), lwz(12, 0xD0, 12), MTCTR_12, BCTR)

    a.at("rise")                                # r26 = pickup model, r29 = the new rising object
    a(mr(8, 26))
    a.br("bl", "look")
    a(lfs(1, 0, 5), stfs(1, 0x780, 29), stfs(1, 0x784, 29), stfs(1, 0x788, 29))         # size
    a(lbz(5, 4, 5), cmpwi(5, FLAT))
    a.br("beq", "turned")
    a(slwi(5, 5, 3), add(5, 29, 5), lfs(1, HALF_PI, 2), stfs(1, 0x6C0 - 8 * Z_UP, 5))   # +0x6C0 x angle, +0x6C8 z
    a.at("turned")
    a(lfs(1, MINUS_15, 2), stfs(1, 0x7D4, 29))  # start height, from the spot
    a.br("b", 0x802755A4)                       # where the game was going

    a.at("spin")                                # r31 = the rising object; f1, f2, f3 = its turning about x, y, z
    a(fmr(3, 1), lwz(0, 0x6C8, 31), cmpwi(0, 0), BEQLR, fmr(1, 2), fmr(2, 3), BLR)

    a.at("request")                             # r31 = the list; the game's own request first
    a(stwu(1, -32, 1), MFLR, stw(0, 36, 1), stw(29, 8, 1), stw(30, 12, 1))
    a.br("bl", REQUEST)
    a(lwz(5, STAGE_SERVER, 13), lwz(5, 0x120, 5), cmpwi(5, 0))
    a.br("beq", "requested")
    a(lwz(30, 0x60, 5), lwz(29, 0x5C, 5))       # how many dig spots, the first one
    a.at("next_spot")
    a(cmpwi(30, 0))
    a.br("beq", "requested")
    a(lbz(4, MODEL_AT, 29), cmplwi(4, FIRST_MADE))
    a.br("blt", "no_model")
    a(mr(3, 31))
    a.br("bl", REQUEST)                         # a model that is in the list already isn't added twice
    a.at("no_model")
    a(addi(3, 29, CONTENTS_AT))
    a.br("bl", CONTENTS_ROW)                    # outside the table it gives row 0, which holds nothing
    a(lwz(4, 12, 3), addi(4, 4, -kyptos_models.ROWS[0]), cmplwi(4, len(kyptos_models.ROWS)))
    a.br("bge", "no_gear")
    a(addi(4, 4, FIRST_KYPTOS), mr(3, 31))
    a.br("bl", REQUEST)
    a.at("no_gear")
    a(addi(29, 29, 24), addi(30, 30, -1))
    a.br("b", "next_spot")
    a.at("requested")
    a(lwz(29, 8, 1), lwz(30, 12, 1), lwz(0, 36, 1), MTLR, addi(1, 1, 32), BLR)
    return a


def _fade(part):
    """The game's routine that fades a dug-up item, for both models of an object; part = address of fade_part."""
    a = Asm(FADE)
    a(stwu(1, -32, 1), MFLR, stw(0, 36, 1), lis(0, 0x4330), stw(0, 8, 1), stw(4, 12, 1), stw(3, 16, 1))
    a(lwz(3, 0x50, 3))
    a.br("bl", part)
    a(lwz(3, 16, 1), lwz(3, 0x54, 3), cmpwi(3, 0))      # the second model, if there is one
    a.br("beq", "faded")
    a.br("bl", part)
    a.at("faded")
    a(lwz(0, 36, 1), MTLR, addi(1, 1, 32), BLR)
    a([NOP] * (FADE_SIZE // 4 - len(a.prog)))
    return a.bytes()


def patches():
    """{RAM address: bytes}: the code, its tables and the hooks. The same for every seed."""
    a = _code(CAVE + len(_code(CAVE).bytes()))
    code, texts = a.bytes() + b"".join(_tables()), names()
    for data, room in ((code, HEAP_BLOCK_USERS[CAVE][0]), (texts, CODE_CAVES[NAMES][0])):
        if len(data) > room:
            raise SystemExit(f"dig_models: {len(data)} bytes don't fit the {room} claimed")
    out = {**HEAP_BLOCK_PATCH, CAVE: code, NAMES: texts}
    for at, (old, kind, label) in HOOKS.items():
        expect(at, old)
        hook = Asm(at)
        hook.br(kind, CAVE + a.labels[label])
        out[at] = hook.bytes()
    expect(FADE, "9421FFF07C0802A6C84296F8900100143C004330C00296F09081000C388000018063005090010008"
                 "81830000C8210008818C00D0EC211028EC2100247D8903A64E800421800100147C0803A6382100104E800020")
    out[FADE] = _fade(CAVE + a.labels["fade_part"])
    for at, (old, new) in {**RISE, **SHIELD}.items():
        expect(at, old)
        out[at] = bytes.fromhex(new)
    return out


def install(log):
    """The marked spots show their items' own models (after show_cube); one spoiler line."""
    from randomizer import slot_models          # here, as marker_scenes.py, which it uses, needs this file
    MEMORY_PATCHES.update(patches())
    for name, make in made_models.FILES.items():
        OUT_FILES[name] = make()
    for letter, file in kyptos_models.FILES.items():
        OUT_FILES[f"{kyptos_models.FOLDER}{file}.brres"] = kyptos_models.model(letter)
    for row, file in progress.part(0.6, 1, SLOTS.items()):
        OUT_FILES[f"{file}.brres"] = slot_models.dug_up(row)
    OUT_FILES["WEAPON/WEP_SH_COZMO_R.brres"] = made_models.cosmo_shield()
    log.append("a dug-up weapon looks like itself, a Lost Memo like a floppy disk, a cleaned fossil like a rock, "
               "a Kyptos and a team slot item like itself")
