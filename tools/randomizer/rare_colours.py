"""Rare colours: now and then a Spectrobe is awakened or evolves in other colours (options rare_colours, shiny_colours, disc_colours).

What it does:
  A library for randomize.py. rare_colours is the chance, in percent. Two lists say who can get them, a tick for each
  Spectrobe: shiny_colours (our own new colours, new_colours.py) and disc_colours (the second looks that are on the disc,
  which the plain game only gives through card codes). One that is in both lists gets either, equally often.
  Only the look changes. A Spectrobe keeps its rare colours when it evolves, if its next form has them too.
  usual_if_missing() is for every build: a save with a colour that this build doesn't have shows the usual one.

How to run (from the project folder):
  python tools/randomizer/rare_colours.py 100    prints the patched addresses and bytes for the unshuffled game, all ticked

Notes:
  A card code gives nothing for a Spectrobe you already have in the code's colours; a shiny one doesn't count as that.
  How the game finds colours, and what is left as it is: docs/randomizer/shiny-colours.md. Addresses: docs/game/game-code.md.

Details
  A record has the creature row (+0) and a colour number (+4): 0 usual, 1 the disc's second look, 2 ours. Our code runs in
  two places. EVOLVE: evolving moved the record to its next row; 1 and 2 stay if that row has them. AWAKEN: the Lab makes
  a new record. Both ask `pick`, which looks the row up in a list of bytes (SHINY, DISC, ...) and takes a number from
  the Wii's clock, which nobody can foresee. Rows are those after the evolution shuffle.
"""
import re
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
from randomizer import new_colours
from randomizer.asm import BLR, Asm, add, addi, andi_, cmplwi, divwu, lbzx, li, load, lwz, mflr, mr, mtlr, mulli, slw, slwi, stw, subf
from randomizer.gamedata import HEAP_BLOCK_PATCH, HEAP_BLOCK_USERS, MEMORY_PATCHES, dol_read

EVOLVE, RELEARN = (0x80200620, 0x80200648), 0x80200690      # the calls after a child's and an adult's record moved on; r3 = the record
AWAKEN, AWAKEN_WORD = 0x802715AC, 0x38ADA278     # Lab_AwakenFossil: r5 = the address of the new one's colour number; r4 = of its row
CODE = 0x8175B880                                # claimed in gamedata.HEAP_BLOCK_USERS
GET_COLOUR, GET_COLOUR_WORDS = 0x801FEF0C, (lwz(3, 4, 3), BLR)   # Record_GetSkin: r3 = a record -> its colour number; 35 places use it
SHOWN = 0x81758F60                               # claimed in gamedata.HEAP_BLOCK_USERS
ROW, COLOUR = 0, 4                               # in a record
SRWI_R0_R11_3 = 0x5560E8FE                       # r0 = r11 >> 3
MFTB_R5 = 0x7CAC42E6                             # r5 = the low half of the clock
DISC, SHINY, ON_DISC, COSTUME = 1, 2, 4, 8       # a row's byte: what it can get by chance (these two are the colour numbers); has number 1, number 2 on the disc
DISC_ENDINGS = {**{f"S{n:03d}C": "_CL" for n in (0, 2, 11, 13, 14, 16, 19, 21, 23, 24, 25, 26, 27)}, **dict.fromkeys(new_colours.METALLIC, "_MT")}

CAN_GET = {"disc_colours": set(DISC_ENDINGS), "shiny_colours": set(new_colours.SPECIES)}


def spectrobe_rows(db):
    """{creature row: actor name} of every Spectrobe, as this build has them."""
    from randomizer.evolution import _rows
    return {r: name for r, _, _, name in _rows(db) if name.startswith("S0")}


def row_bytes(rows, shiny, disc):
    """{row: its byte in our list}. shiny, disc: the actor names that can get those colours."""
    return {r: SHINY * (n in shiny) | DISC * (n in disc) | ON_DISC * (n in DISC_ENDINGS)
            | (ON_DISC | COSTUME) * (n in new_colours.NONE) for r, n in rows.items()}


def patches(percent, rows):
    """{RAM address: bytes}: our functions with their list, and the calls to them. rows: row_bytes()."""
    first, last = min(rows), max(rows)
    table = bytes(rows.get(r, 0) for r in range(first, last + 1))

    def code(word):
        """word: where the new Spectrobe's colour number goes; the list is behind it."""
        a = Asm(CODE)
        # after evolving: r3 = the record. Ends in the game's own call, which returns for us
        a(mflr(10), lwz(7, ROW, 3), lwz(8, COLOUR, 3))
        a.br("bl", "pick")
        a(stw(5, COLOUR, 3), mtlr(10))
        a.br("b", RELEARN)
        # awakening: r4 = the address of the row. r3, r4, r6 and r12 are in use
        a.at("awaken")
        a(mflr(10), lwz(7, 0, 4), li(8, 0))
        a.br("bl", "pick")
        a(load(9, word), stw(5, 0, 9), mr(5, 9), mtlr(10), BLR)
        # r5 = the colour for row r7, now in colour r8. Uses r0, r5, r8, r9, r11
        a.at("pick")
        a(mr(5, 8), cmplwi(8, SHINY))
        a.br("bgt", "done")                      # one of Komainu's costumes: as the plain game does it
        a(addi(9, 7, -first), cmplwi(9, last - first))
        a.br("bgt", "done")
        a(load(11, word + 4), lbzx(11, 11, 9), cmplwi(8, 1))
        a.br("blt", "roll")
        a.br("beq", "was the disc's")
        a(andi_(0, 11, SHINY | COSTUME))
        a.br("b", "has it")
        a.at("was the disc's")
        a(andi_(0, 11, ON_DISC))
        a.at("has it")
        a.br("bne", "done")                      # its next form has the same kind of colours: they stay
        a.at("roll")
        a(li(5, 0), andi_(11, 11, SHINY | DISC))
        a.br("beq", "done")
        a(MFTB_R5, li(0, 100), divwu(8, 5, 0), mulli(0, 8, 100), subf(0, 0, 5), cmplwi(0, percent), li(5, 0))
        a.br("bge", "done")                      # clock % 100
        a(mr(5, 11), cmplwi(11, SHINY | DISC))
        a.br("bne", "done")                      # only one kind: its number
        a(andi_(5, 8, 1), addi(5, 5, 1))         # both: by what is left of the clock
        a.at("done")
        a(BLR)
        return a.bytes(), CODE + a.labels["awaken"]
    size = len(code(CODE)[0])
    data, awaken = code(CODE + size)
    data += bytes(4) + table
    data += bytes(-len(data) % 4)
    assert len(data) <= HEAP_BLOCK_USERS[CODE][0], "no room"
    hooks = {}
    for at, to in ((EVOLVE[0], CODE), (EVOLVE[1], CODE), (AWAKEN, awaken)):
        hook = Asm(at)
        hook.br("bl", to)
        hooks[at] = hook.bytes()
    return {CODE: data, **hooks, **HEAP_BLOCK_PATCH}


def name_slots(db):
    """[(actor name, offset in BodyTable of its six file names)], and the table."""
    table, out = db.table("BodyTable"), []
    for at in range(0x20, len(table) - 95, 96):
        name = bytes(table[at:at + 16]).split(b"\0")[0].decode("latin-1")
        if len(name) == 5 and name.startswith("S0") and name[2:4].isdigit():
            out.append((name, at))
    return out, table


def english(db):
    """{actor name (S008A): English name} of every Spectrobe."""
    from randomizer.evolution import english_names
    from randomizer.gamedata import ActorTable
    name, table = english_names(), ActorTable(db.table("ActorTable"))
    return {table.name(i): name(struct.unpack_from(">I", table.entry(i), 16)[0])
            for i in range(table.count) if re.fullmatch("S0..[ABC]", table.name(i))}


def actors(db, option, value):
    """{actor name} of the Spectrobes that an option's value ("all", "none", "Leo, Ryza") names."""
    from randomizer import options
    wanted = options.picked(options.BY_NAME[option], value)
    return {actor for actor, name in english(db).items() if name in wanted and actor in CAN_GET[option]}


def fill_empty_names(db, shiny=()):
    """BodyTable has a file name for each of a species' six colour numbers; the new looks get theirs, and every number
    that has none gets the usual file. Returns {actor name: the numbers that have a look of their own}."""
    slots, table = name_slots(db)
    own = {}
    for name, at in slots:
        for number in range(1, 6):
            o = at + 16 * number
            if not any(table[o:o + 16]):
                new = name + new_colours.ending(name) if number == new_colours.COLOUR and name in shiny else name
                table[o:o + 16] = new.encode().ljust(16, b"\0")
            if bytes(table[o:o + 16]).split(b"\0")[0] != name.encode():
                own.setdefault(name, set()).add(number)
    return own


def shown_patches(rows, own):
    """{RAM address: bytes}: the game's function that reads a record's colour number says 0 for a 1 or 2 that this build has no
    look for. The record keeps its number. Without this, loading such a save never ends: the game waits for a second
    model of the same name. rows: {creature row: actor name}; own: fill_empty_names()."""
    first, last = min(rows), max(rows)
    bits = "".join("1" if number in own.get(rows.get(r), ()) else "0" for r in range(first, last + 1) for number in (DISC, SHINY))
    bits += "0" * (-len(bits) % 32)
    table = int(bits, 2).to_bytes(len(bits) // 8, "big")

    def code(table_at):
        a = Asm(SHOWN)
        a(lwz(11, ROW, 3), lwz(3, COLOUR, 3), addi(12, 3, -1), cmplwi(12, SHINY - DISC))    # only r0, r3, r11, r12
        a.br("bgt", "done")                      # the usual one, or one of Komainu's costumes
        a(addi(11, 11, -first), cmplwi(11, last - first))
        a.br("bgt", "done")
        a(slwi(11, 11, 1), add(11, 11, 12), load(12, table_at), SRWI_R0_R11_3, lbzx(12, 12, 0), andi_(11, 11, 7), slw(12, 12, 11),
          andi_(12, 12, 0x80))                   # two bits for each row
        a.br("bne", "done")
        a(li(3, 0))
        a.at("done")
        a(BLR)
        return a.bytes()
    data = code(SHOWN + len(code(0))) + table
    assert len(data) <= HEAP_BLOCK_USERS[SHOWN][0], "no room"
    hook = Asm(GET_COLOUR)
    hook.br("b", SHOWN)
    return {SHOWN: data, GET_COLOUR: hook.bytes(), **HEAP_BLOCK_PATCH}


def usual_if_missing(db, shiny):
    """For every build, after the evolution shuffle: a colour that this build doesn't have shows as the usual one."""
    if dol_read(GET_COLOUR, 8) != struct.pack(">2I", *GET_COLOUR_WORDS):
        raise SystemExit("rare_colours.py: the game's function for a colour number isn't where it was")
    MEMORY_PATCHES.update(shown_patches(spectrobe_rows(db), fill_empty_names(db, shiny)))


def picture_patches(rows, shiny):
    """{RAM address: bytes}: the menus' pictures of the new looks."""
    from randomizer import evolution as ev
    line = [0] * ev.SKIN_ROWS
    for r, name in rows.items():
        if name in shiny:
            line[r - ev.ICON_FIRST_ROW] = new_colours.ENDING_NUMBERS[new_colours.ending(name)]
        elif name in new_colours.NONE:           # Komainu's costume 2, in its row after the shuffle
            line[r - ev.ICON_FIRST_ROW] = GOLD_COSTUME
    at = new_colours.COLOUR * ev.SKIN_ROWS * 4
    return {table + at: struct.pack(f">{ev.SKIN_ROWS}I", *line) for table in ev.SKIN_ENDINGS}


GOLD_COSTUME = 4                                 # "_GD" in the tables' list of endings


def rare_colours(db, percent, shiny, disc, log):
    """Add it to this build, after evolution_shuffle; spoiler lines for the chance and who can get what.
    shiny, disc: actor names (S008A)."""
    call = [Asm(at) for at in EVOLVE]
    for a in call:
        a.br("bl", RELEARN)
    if [dol_read(at, 4) for at in EVOLVE] != [a.bytes() for a in call] or dol_read(AWAKEN, 4) != struct.pack(">I", AWAKEN_WORD):
        raise SystemExit("rare_colours.py: the game's code for evolving or awakening isn't where it was")
    rows = spectrobe_rows(db)
    MEMORY_PATCHES.update(patches(percent, row_bytes(rows, shiny, disc)))
    name = english(db)
    said = lambda actors: "all of them" if len(actors) > 80 else ", ".join(name[a] for a in sorted(actors)) or "none"
    log.append(f"{percent}% of the time a Spectrobe is awakened or evolves in shiny colours")
    log.append(f"Second looks on the disc: {said(disc)}")
    log.append(f"Shiny colours: {said(shiny)}")
    if shiny:
        for at, data in picture_patches(rows, shiny).items():    # whole lines, so what the evolution shuffle moved in them goes
            for old in [a for a in MEMORY_PATCHES if at <= a < at + len(data)]:
                del MEMORY_PATCHES[old]
            MEMORY_PATCHES[at] = data


if __name__ == "__main__":
    from randomizer.gamedata import LxmfDatabase
    every = row_bytes(spectrobe_rows(LxmfDatabase()), new_colours.SPECIES, DISC_ENDINGS)
    for at, data in patches(int(sys.argv[1]) if sys.argv[1:] else 10, every).items():
        print(f"0x{at:08X} ({len(data)} bytes): {data.hex().upper()}")
