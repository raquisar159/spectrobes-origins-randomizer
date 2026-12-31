"""Evolution shuffle: a child Spectrobe grows into another line's adult, and that into another evolved form.

What it does:
  Feature `evolution_shuffle` of randomize.py: each child Spectrobe evolves into another line's
  adult, and that adult into another evolved form (code-only forms like Flamerax included,
  unless --no-code-evolutions).
  With --no-evolution-shuffle the lines stay the game's own and only the starting pair is drawn.
  Details in docs/randomizer/evolution.md.

How to run (from the project folder):
  python tools/randomizer/evolution.py --seed N
  prints that seed's shuffle and writes output/evolution-test/CreatureTable.ram and LearnTable.ram,
  plus the RAM address each one goes to, to test from a save state without rebooting (Dolphin
  debugger > Memory > type the address > Import > "Load file to current address").

Details (how the shuffle works; not printed by --help):
  How evolution lines are stored (docs/randomizer/evolution.md):
  CreatureTable (56-byte rows from 0x20) row bytes 0-3 = ActorTable row (model + name), byte 4 =
  line number ("family", 0x25 = S000), byte 5 = form (0 child, 1 adult, 2 evolved), byte 6 =
  element. A line is the three rows sharing one line byte. LearnTable row N belongs to row N.
  The shuffle keeps every row in place with its line/form bytes, and moves the *rest* of the adult
  and evolved rows (who it is, stats, element) plus their LearnTable rows. So the game still finds
  "this line's next form" where it expects it, but a different Spectrobe is there.
  Adults are shuffled among the normal lines; evolved forms among the normal lines *and* the
  code-only slots, so a code can hand out a normal evolved form and a child can grow into Flamerax
  & co. Memory patches keep the evolve-screen icons and default names in step (below).
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import random
import shutil
import struct

from randomizer.gamedata import CODE_CAVES, GAME, MEMORY_PATCHES, PROJECT, LxmfDatabase, dol_read
from randomizer.seed_plan import evolution_plan

ROW, FIRST = 56, 0x20
KEEP = slice(4, 6)   # line + form bytes stay with the row position
ELEMENT = 6
# main.dol list of icon names ("vr_ico_s019b"), one pointer per creature row from row 113. The icon
# archive LAYOUT/VR/icon_arc/<actor name>.arc is loaded by the Spectrobe's name, but the icon inside
# it is picked from this list by creature row, so a moved Spectrobe needs its pointer moved too, or
# the evolve screen crashes (Invalid read from 0x8, PC 0x801ef3b0 crash_EvolveIcon). See docs/randomizer/evolution.md.
ICON_LIST, ICON_FIRST_ROW, ICON_ROWS = 0x806445FC, 113, 105   # EvolveIconNames
# The Lab and pause menus' pictures: for each skin (0-5) a line of 119 numbers, one per creature row from
# row 113, that say which ending the picture's name gets (0 none, 1 "_CL", 2 "_MT", ...). Six menus have a
# copy each. Left as they are, a Spectrobe in another colour that moved to a new row gets the usual picture,
# or none at all. See docs/randomizer/evolution.md.
SKIN_ENDINGS = (0x8064BDE8, 0x8064CAC8, 0x8064D6F8, 0x8065E458, 0x80661280, 0x80663E28)   # MenuSkinEndings
SKIN_LINES, SKIN_ROWS = 6, 119
# The Database at save points: which creature row each picture of its Spectrobes part opens. Pictures and unlocking go
# by species (LabFormActorRows), so a species that moved has to be looked up in its new row. See docs/randomizer/evolution.md.
DATABASE_ROWS, DATABASE_SLOTS = 0x8065B2A8, 102      # DatabaseCreatureRows
# Card-input code rewards (docs/game/card-codes.md): 21 Spectrobe entries of (u32 card#, u32 creature row)
# in main.dol. CardTable (DB.LXMF, u32 per card# from 0x20) gives the reward's skin; skin 1 on an
# evolved form loads "<name>_CL" files, which only the 13 species the original codes colour have.
CODE_REWARDS, SPECTROBE_CODES = 0x805F937C, 21   # CardCodeRewards
# A new game gives these creature rows as the two starting fighters (Mayarex's and Spikan's adult
# rows; seen in RAM at story 0.0, docs/randomizer/evolution.md). Whatever the shuffle puts there is the
# starting pair, so the shuffle makes sure the two have different elements. The rows come from
# a list in main.dol (NewGame_Spectrobes: u32 row, u32 level per entry, then Komainu 128 and
# Pegatinum 215) that NewGame_GiveSpectrobes (0x80309468) hands to Spectrobe_Create; no script
# gives a Spectrobe. STARTER_ROW_ADDRS are the two row words, patched for evolved starters.
STARTER_ROWS = (180, 162)
STARTER_ROW_ADDRS = (0x8077F5AC, 0x8077F5B8)   # NewGame_Spectrobes entries 0 and 1 (row 180, row 162)
# Option "starters" (randomize.py --starters): "random" (two adults of different elements, from
# the shuffle), "original" (Mayarex + Spikan stay in their rows), "evolved" (the new game gives two
# evolved forms of different elements instead, by patching STARTER_ROW_ADDRS).
STARTERS = "random"
# The creature rows the last shuffle made the new game give (logic.starter_evolved reads it).
given_starters = list(STARTER_ROWS)
# Default names ("MAY000") are "%s%03d" of a 3-letter prefix (StringEngTable, string number in
# FamilyTable[family]) and the record number, made by Spectrobe_Create (0x80309190).
# It takes the family from the row's line byte (Creature_GetFamily, 0x801fe8ec), which stays put, so a shuffled adult
# was named after the line (Hikodrake as "MAY000"). NAME_FAMILY replaces that one call with a
# function that takes the family from the Spectrobe's own actor: normal actors 186-272 run in
# line order, 3 per line, so family = 0x25 + (actor - 186) / 3; the 5 code-only forms (actors
# 273-277, CODE_POOL) have one line each, families 0x42-0x46 (FLA MIZ BOM SCA OPT); anything else
# keeps byte 4. For unshuffled rows that's the same family as before. The function goes into an SDK function nothing
# in main.dol calls or points to (not low memory: Dolphin's Gecko code handler lives there).
NAME_CALL, NAME_FAMILY = 0x80309234, 0x8044EFF8   # a cave in gamedata.CODE_CAVES
NAME_FAMILY_CODE = [
    0x80830008,   # lwz r4,8(r3)        creature row pointer (as 0x801fe8ec reads it)
    0x80A40000,   # lwz r5,0(r4)        actor (row bytes 0-3, moves with the Spectrobe)
    0x38A5FF46,   # addi r5,r5,-186
    0x28050057,   # cmplwi r5,87        a normal Spectrobe actor?
    0x40800014,   # bge +20             no: maybe a code-only form
    0x1CA55556,   # mulli r5,r5,0x5556
    0x54A3843E,   # srwi r3,r5,16       = (actor - 186) / 3 for 0..86
    0x38630025,   # addi r3,r3,0x25     family of the actor's own line
    0x4E800020,   # blr
    0x3865FFEB,   # addi r3,r5,-21      = 0x42 + (actor - 273), the code-only form's own family
    0x2805005C,   # cmplwi r5,92        actor 273-277?
    0x4D800020,   # bltlr               yes: done
    0x88640004,   # lbz r3,4(r4)        the game's own answer: the row's line byte
    0x4E800020,   # blr
]


def name_patches():
    """{RAM address: bytes}: default names follow the Spectrobe, not the row (see NAME_FAMILY)."""
    assert len(NAME_FAMILY_CODE) * 4 <= CODE_CAVES[NAME_FAMILY][0]
    bl = 0x48000001 | ((NAME_FAMILY - NAME_CALL) & 0x03FFFFFC)
    return {NAME_FAMILY: b"".join(struct.pack(">I", w) for w in NAME_FAMILY_CODE),
            NAME_CALL: struct.pack(">I", bl)}

# Normal lines in the shuffle, by their child's name. Left out: S015 (unused: no name, flat stats).
POOL = [f"S{n:03d}A" for n in range(29) if n != 15]
# Code-only evolved forms (Card Input codes) in the evolved-form shuffle: Flamerax, Mizusar,
# Bombzar, Scarazook, Optoger. Their lines (bytes 0x42-0x46) use S005A/S005B rows as filler child
# and adult. Left out: Pegatinum (S034C, kind 8, no code gives it) and Kaio (S035C).
CODE_POOL = ["S029C", "S030C", "S031C", "S032C", "S033C"]
# Option (randomize.py --no-code-evolutions turns it off): when False, the code-only evolved forms
# stay out of the shuffle; each code keeps its own Spectrobe and children only grow into normal forms.
CODE_FORMS = True
# Option (randomize.py --no-evolution-shuffle turns it off): when False, every line and card code keeps the game's own
# Spectrobes; only the starting pair can still be random (STARTERS).
SHUFFLE = True


def _rows(db):
    """[(creature row, line byte, form, actor name)] in table order."""
    actors, ct = db.table("ActorTable"), db.table("CreatureTable")
    out = []
    for r in range(struct.unpack(">I", bytes(ct[4:8]))[0]):
        o = FIRST + r * ROW
        a = struct.unpack(">I", bytes(ct[o:o + 4]))[0]
        out.append((r, ct[o + 4], ct[o + 5],
                    bytes(actors[FIRST + a * ROW:FIRST + a * ROW + 16]).split(b"\0")[0].decode()))
    return out


def lines(db):
    """{child name: {form: creature row}} for the lines in POOL."""
    by_line = {}
    for r, line, form, name in _rows(db):
        by_line.setdefault(line, {}).setdefault(form, (r, name))
    out = {}
    for forms in by_line.values():
        # first line per child name wins: the evolved-only lines reuse S005A/S005B as filler
        if 0 in forms and forms[0][1] in POOL and forms[0][1] not in out and {1, 2} <= forms.keys():
            out[forms[0][1]] = {f: r for f, (r, _) in forms.items()}
    missing = set(POOL) - out.keys()
    if missing:
        raise ValueError(f"evolution lines not found: {sorted(missing)}")
    return out


def code_rows(db):
    """{name: creature row} of the evolved row of each CODE_POOL Spectrobe."""
    out = {}
    for r, _, form, name in _rows(db):
        if form == 2 and name in CODE_POOL:
            out.setdefault(name, r)
    if len(out) != len(CODE_POOL):
        raise ValueError(f"code Spectrobes not found: {sorted(set(CODE_POOL) - out.keys())}")
    return out


def english_names():
    """{actor ID: English name} reader. StringEngTable (not inside DB.LXMF) string N is at
    offset index[N] + 0x20; a Spectrobe's name is string number (ActorTable ID - 1)."""
    text = (GAME / "DB" / "StringEngTable.bin").read_bytes()
    index = (GAME / "DB" / "StringEngTableIndex.bin").read_bytes()

    def name(actor_id):
        o = struct.unpack(">I", index[0x20 + (actor_id - 1) * 4:0x24 + (actor_id - 1) * 4])[0] + 0x20
        return text[o:text.index(b"\0", o)].decode("latin-1")
    return name


def skin_ending_patches(got):
    """{address: bytes}: the menus' picture endings (SKIN_ENDINGS), moved with the species. got: {row: old row}."""
    patches = {}
    for table in SKIN_ENDINGS:
        for line in range(1, SKIN_LINES):     # line 0 is the usual colours: no ending anywhere
            start = table + line * SKIN_ROWS * 4
            old = struct.unpack(f">{SKIN_ROWS}I", dol_read(start, SKIN_ROWS * 4))
            new = list(old)
            for dst, src in got.items():
                new[dst - ICON_FIRST_ROW] = old[src - ICON_FIRST_ROW]
            changed = [i for i in range(SKIN_ROWS) if new[i] != old[i]]
            if changed:                       # one patch from the first to the last changed number
                a, b = changed[0], changed[-1] + 1
                patches[start + a * 4] = struct.pack(f">{b - a}I", *new[a:b])
    return patches


def database_patch(got):
    """{address: bytes}: the Database opens each species' page from the row it is in now. got: {row: old row}."""
    now_in = {src: dst for dst, src in got.items()}
    rows = struct.unpack(f">{DATABASE_SLOTS}I", dol_read(DATABASE_ROWS, DATABASE_SLOTS * 4))
    return {DATABASE_ROWS: struct.pack(f">{DATABASE_SLOTS}I", *(now_in.get(r, r) for r in rows))}


def evolution_shuffle(db, rng, log):
    """Children stay; adults shuffle among lines; evolved forms among lines and (CODE_FORMS) code slots."""
    ct, lt, actors = db.table("CreatureTable"), db.table("LearnTable"), db.table("ActorTable")
    english = english_names()
    ls, codes = lines(db), code_rows(db)
    children = sorted(ls)
    adult_slots = [ls[c][1] for c in children]
    evolved_slots = [ls[c][2] for c in children] + ([codes[n] for n in CODE_POOL] if CODE_FORMS and SHUFFLE else [])
    old_ct = {r: bytes(ct[FIRST + r * ROW:FIRST + (r + 1) * ROW])
              for r in adult_slots + evolved_slots + [ls[c][0] for c in children]}
    old_lt = {r: bytes(lt[FIRST + r * 8:FIRST + r * 8 + 8]) for r in old_ct}

    def name(r):   # "Tekka (S000A)": the Spectrobe originally in creature row r
        a = struct.unpack(">I", old_ct[r][:4])[0]
        e = actors[FIRST + a * ROW:FIRST + (a + 1) * ROW]
        return f"{english(struct.unpack('>I', bytes(e[16:20]))[0])} ({bytes(e[:16]).split(b'\0')[0].decode()})"

    # The random picks: starters of different elements, every element among the evolved forms
    # (seed_plan.py, shared with the Archipelago world).
    plan = evolution_plan(rng, adult_slots, evolved_slots, len(children), lambda r: old_ct[r][ELEMENT],
                          STARTERS, STARTER_ROWS, SHUFFLE)
    adults, evolved = plan["adults"], plan["evolved"]
    given_starters[:] = plan["given"]
    pair = " + ".join(name(r) for r in plan["pair"])
    if given_starters != list(STARTER_ROWS):     # evolved, or no shuffle: the new game gives two other rows. Code-only slots are
        MEMORY_PATCHES.update({addr: struct.pack(">I", row)     # left out (their card-colour skins need CardTable)
                               for addr, row in zip(STARTER_ROW_ADDRS, given_starters)})
        kind = ", evolved" if STARTERS == "evolved" else ""
        log.append(f"Starting pair (new game{kind}): {pair} (rows {given_starters[0]} and {given_starters[1]})")
    else:
        log.append(f"Starting pair (new game{', kept' if STARTERS == 'original' else ''}): {pair}")
    if not SHUFFLE:
        log.append("Off: every line keeps the game's own Spectrobes")
    for dst, src in list(zip(adult_slots, adults)) + list(zip(evolved_slots, evolved)):
        new = bytearray(old_ct[src])
        new[KEEP] = old_ct[dst][KEEP]
        ct[FIRST + dst * ROW:FIRST + (dst + 1) * ROW] = new
        lt[FIRST + dst * 8:FIRST + dst * 8 + 8] = old_lt[src]
    got = dict(zip(adult_slots + evolved_slots, adults + evolved))
    icons = dol_read(ICON_LIST, ICON_ROWS * 4)
    new_icons = bytearray(icons)
    for dst, src in got.items():
        i, j = (dst - ICON_FIRST_ROW) * 4, (src - ICON_FIRST_ROW) * 4
        new_icons[i:i + 4] = icons[j:j + 4]
    MEMORY_PATCHES[ICON_LIST] = bytes(new_icons)
    MEMORY_PATCHES.update(skin_ending_patches(got))
    MEMORY_PATCHES.update(database_patch(got))
    MEMORY_PATCHES.update(name_patches())
    # A skinned code whose row now holds a species without that skin would load missing files:
    # give it the normal colours instead.
    cards = db.table("CardTable")
    rewards = [struct.unpack(">II", dol_read(CODE_REWARDS + i * 8, 8)) for i in range(SPECTROBE_CODES)]
    skin = lambda card: struct.unpack(">I", bytes(cards[FIRST + card * 4:FIRST + card * 4 + 4]))[0]
    actor = lambda r: old_ct[r][:4]
    skinned = {actor(row) for card, row in rewards if skin(card) and row in got}
    for card, row in rewards:
        if skin(card) and row in got and actor(got[row]) not in skinned:
            cards[FIRST + card * 4:FIRST + card * 4 + 4] = bytes(4)
            log.append(f"Card-colours code for {name(row)} now gives {name(got[row])} in normal colours"
                       " (it has no card-colour model)")
        elif skin(card) and row in got and got[row] != row:
            log.append(f"Card-colours code for {name(row)} now gives {name(got[row])} (card colours)")
    for c in children:
        a, e = ls[c][1], ls[c][2]
        if got[a] != a or got[e] != e:
            log.append(f"{name(ls[c][0])} -> {name(got[a])} -> {name(got[e])}"
                       f"  (was {name(a)} -> {name(e)})")
    for n in CODE_POOL:
        r = codes[n]
        if r in got and got[r] != r:
            log.append(f"Code for {name(r)} now gives {name(got[r])}")


RAM_BASE = 0x81088580   # where DB.LXMF sits in RAM (save slots 1-3), see docs/game/enemy-data.md

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\nDetails")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--no-code-evolutions", action="store_true", help="keep the code-only evolved forms out")
    a = ap.parse_args()
    CODE_FORMS = not a.no_code_evolutions
    db, log = LxmfDatabase(), []
    evolution_shuffle(db, random.Random(a.seed), log)
    print("\n".join(log))
    out = PROJECT / "output" / "evolution-test"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for t in ("CreatureTable", "LearnTable"):
        (out / f"{t}.ram").write_bytes(bytes(db.table(t)))
        print(f"{out / (t + '.ram')} -> RAM address {RAM_BASE + db.offset(t)[0]:08X}")
    (out / "IconList.ram").write_bytes(MEMORY_PATCHES[ICON_LIST])
    print(f"{out / 'IconList.ram'} -> RAM address {ICON_LIST:08X}")
