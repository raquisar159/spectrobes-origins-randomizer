"""Extra pause-menu option: a 7th row, "Key Items", in the Cosmo Menu, under System Settings.

What it does:
  Gives the pause menu a 7th option that can be highlighted with the D-pad and the Wii Remote
  pointer. The seven rows sit a little closer together than the game's six, each in a socket of the
  dark panel behind them (the game's picture has six; a seventh is made from it). Its label reads
  "Key Items" (its own picture, label_picture.py). tracker.py builds on it (the key-item tracker,
  in every build). On its own (the prototype) its help line reads
  "Spectrobes: Origins" and A changes the line to "Access code accepted.": existing game messages.

How to run (from the project folder):
  python tools/randomizer/menu_option.py           prints the memory patches (address: hex)
  python tools/randomizer/menu_option.py --arc F   also writes the changed us.arc to file F
  In the game: python tools/randomizer/randomize.py --play

Notes:
  English (us.arc) only. Findings and the addresses used: docs/game/menus.md ("Adding a menu option").

Details (how it works; not printed by --help):
  Layout (us.arc, top_menu.brlyt): menu05 (btn05, menu_fnt05, menu_cur05) copied as menu06
  (btn06, menu_fnt06, menu_cur06), hit_menu05 as hit_menu06; all seven rows and hit boxes are put
  STEP_Y apart from TOP_Y down, so row 7 and its glow clear the help bar; top_menu_IN/OUT.brlan
  get menu06 entries copied from menu05 (slide in 2 frames later). menu_fnt06 gets its own
  material (a copy of menu_fnt05's) on a new texture, US/timg/menu_fnt06.tpl. The highlight animations
  (menu_cur_brink, menu_sel) only animate option 0's panes and are shared with the others through
  the layout's "AS_" groups (animation share), so the new panes are added to AS_menu, AS_menu_cur,
  AS_menu_hit and AS_btn (without that the game crashes binding them).
  Backing: menu_win00-03.tpl are four strips, 512 lines high, of one picture with a socket every 52 lines.
  backing_lines() lists which of its lines to show: the 52 from SEAM - 52 twice (there its curved right edge
  is upright, so the join doesn't show), two plain lines (TRIM) left out of each socket, moved up as the rows are.
  Only whole lines are moved: colours, palette and file size stay the game's.
  Code: the menu object (factory screen 0x42) packs 24 pane animations (0x38 bytes each, at
  +0x2F8) and five 6-entry pointer arrays (+0x838 menu_cur, +0x850 btn, +0x868 menu, +0x880
  hit_menu, +0x9CC menu_cur panes) back to back, so a 7th entry has no room. The patch makes the
  object 0x1940 bytes instead of 0x128C (LayoutCtl_CreateScreen + 0xD78) and moves them to the new end:
  28 animations at +0x1290, arrays of 7 at +0x18B0/+0x18CC/+0x18E8/+0x1904/+0x1920. Every
  instruction that used the old offsets, the counts 6 and 24, or the name tables is patched
  (constructor, destructor, PauseMenu_Setup, PauseMenu_Update). The 24-name table at 0x8063E7E4
  becomes a 28-name one (7 x menu_cur, btn, menu, hit_menu), also used for the hit boxes and the
  highlight panes. +0x193C holds PICKED when option 7 was picked (anything else: not picked).
  Two hooks in a code cave: HELP replaces PauseMenu_Update's help-id load (+0x294) and gives
  option 7 its own message (unless the pointer is on the Back button); PICK runs where Update
  handles A for an option that isn't 0-5 (+0x3C0) and sets PICKED.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import struct

from randomizer.asm import Asm, addi, cmplwi, li, load, lwz, mr, stw, stwu, MFLR, MTLR
from randomizer.gamedata import CODE_CAVES, GAME, dol_read
from randomizer import label_picture
from randomizer.layout_edit import (brlan_clone, brlyt_add_materials, brlyt_add_textures, brlyt_clone,
                                    brlyt_group_add, material_copy, pane_set_material, pane_set_pos,
                                    u8_build)

ARC = "LAYOUT/cosmo_menu/top_menu/us.arc"   # path on the disc, under DATA/
CAVE = 0x803EE354                           # claimed in gamedata.CODE_CAVES
SIZE_OLD, SIZE_NEW = 0x128C, 0x1940
ANIMS = 0x1290                              # 28 x 0x38 pane animations
CUR, BTN, MENU, HIT, PANES = 0x18B0, 0x18CC, 0x18E8, 0x1904, 0x1920   # arrays of 7
PICKED_AT, PICKED = 0x193C, 0x50494B44      # "PIKD"
NAMES = 0x8063E7E4                          # pane-name table (r31 + 60 in PauseMenu_Setup)
MESSAGE_GET = 0x8012F38C
HELP_ID, PICKED_ID = 0x9E, 0xB2             # "Spectrobes: Origins", "Access code accepted."
ROW_X, TOP_Y, STEP_Y = -179.0, 141.0, -50.0   # the rows: x, the first one's y, spacing (the game's: 137, -52)
# The backing picture (menu_win00-03.tpl), in its lines from the top (line = 240 - layout y):
BACKING = [f"US/timg/menu_win0{i}.tpl" for i in range(4)]
SOCKET, SOCKETS_AT, SEAM = 52, 79, 257      # lines per socket, the first socket's line, where the added 52 go in
TRIM = (13, 35)                             # lines of a socket left out: plain ones, so 52 becomes 50

# Patched functions: LayoutCtl_CreateScreen (the factory), PauseMenu_Ctor, _Dtor, _Setup, _Update.
FACTORY, CTOR, DTOR, SETUP, UPDATE = 0x800FD960, 0x80175644, 0x80175818, 0x80175A4C, 0x801760BC
# Offsets moved: old -> new (the low 16 bits of each listed instruction).
MOVED = {0x2F8: ANIMS, 0x838: CUR, 0x850: BTN, 0x868: MENU, 0x880: HIT, 0x9CC: PANES}
MOVE_AT = [DTOR + 0xC0,                                              # destructor: array base
           SETUP + 0xE4, SETUP + 0x128, SETUP + 0x170, SETUP + 0x184, SETUP + 0x188, SETUP + 0x18C,
           SETUP + 0x198, SETUP + 0x1A4, SETUP + 0x1AC, SETUP + 0x1B0, SETUP + 0x1C8, SETUP + 0x1F8,
           SETUP + 0x200, SETUP + 0x2B8, SETUP + 0x2C0, SETUP + 0x2CC, SETUP + 0x2D8, SETUP + 0x484,
           SETUP + 0x48C, SETUP + 0x498, SETUP + 0x4A4,
           UPDATE + 0x28, UPDATE + 0x30, UPDATE + 0x3C, UPDATE + 0x48,
           UPDATE + 0x144, UPDATE + 0x154, UPDATE + 0x164, UPDATE + 0x174]
# Other immediates: address -> (old, new).
CHANGE = {
    FACTORY + 0xD78: (SIZE_OLD, SIZE_NEW),                    # li r3,size (case 0x42)
    CTOR + 0xA0: (24, 28), DTOR + 0xCC: (24, 28),             # animation count
    SETUP + 0x100: (6, 7),                                    # menu_cur animations
    SETUP + 0x110: (6, 7), SETUP + 0x114: (6 * 0x38, 7 * 0x38),   # btn, menu, hit_menu animations
    SETUP + 0x118: (24, 28), SETUP + 0x144: (24, 28),
    SETUP + 0x150: (180, 60),                                 # highlight pane names: the new table's first 7
    SETUP + 0x160: (6, 7), SETUP + 0x16C: (12, 14), SETUP + 0x17C: (18, 21), SETUP + 0x1DC: (6, 7),
    SETUP + 0x214: (6, 7), SETUP + 0x2EC: (6, 7),
    SETUP + 0x34C: (6, 7), SETUP + 0x358: (6, 7),             # pointer list: count, shown
    SETUP + 0x380: (156, 144), SETUP + 0x384: (6, 7),         # hit boxes: names (the table's last 7), count
    SETUP + 0x3A8: (6, 7), SETUP + 0x3B4: (6, 7),             # key list: count, shown
    SETUP + 0x4B8: (6, 7), UPDATE + 0x5C: (6, 7),             # highlight loops
}
CTOR_ARRAY = CTOR + 0x90      # mr r3,r31 -> addi r3,r29,ANIMS (r31 also ends a loop)
HELP_AT, PICK_AT = UPDATE + 0x294, UPDATE + 0x3C0   # the two hooks (bl to the cave)


def _word(addr):
    return struct.unpack(">I", dol_read(addr, 4))[0]


def _imm(addr, old, new):
    w = _word(addr)
    assert w & 0xFFFF == old & 0xFFFF, f"{addr:08X}: expected immediate {old:#x}, found {w:08X}"
    return struct.pack(">I", (w & 0xFFFF0000) | (new & 0xFFFF))


def _hooks(action=None, help_id=HELP_ID):
    """The cave: HELP, PICK, the two message ids and the four new pane names. -> (bytes, HELP, PICK, name addrs)
    action: address of a routine PICK jumps to for A on option 7 (r3 = the menu, r4 = 1; it must
    return with r0 != 1); None = the prototype (set PICKED). help_id: option 7's help message."""
    a = Asm(CAVE)
    cmplw_r6_r5 = (31 << 26) | (6 << 16) | (5 << 11) | (32 << 1)
    lbz = lambda rd, d, ra: (34 << 26) | (rd << 21) | (ra << 16) | (d & 0xFFFF)
    BEQLR, BNELR, BLR = 0x4D820020, 0x4C820020, 0x4E800020
    mr_r4_r3 = 0x7C641B78
    ids_at = CAVE + 0x90
    # HELP: replaces "lwzx r4,r4,r0" (help text of option r26) in PauseMenu_Update.
    a.at("help")
    a(0x7C84002E)                                   # lwzx r4,r4,r0   (the original)
    a(cmplwi(27, 6)); a.br("bne", "clear")          # option 7 highlighted?
    a(lbz(0, 1688, 30), cmplwi(0, 1), BEQLR)        # pointer on Back: keep "Go back"
    a(stwu(1, -16, 1), MFLR, stw(0, 20, 1))
    a(load(5, PICKED), lwz(6, PICKED_AT, 31), load(3, ids_at), cmplw_r6_r5)
    a.br("bne", "get"); a(addi(3, 3, 4))
    a.at("get")
    a.br("bl", MESSAGE_GET)
    a(mr_r4_r3, lwz(3, 2604, 31))                  # r3 = the help bar again
    a(lwz(0, 20, 1), MTLR, addi(1, 1, 16), BLR)
    a.at("clear")                                   # another option: forget the pick
    a(li(0, 0), stw(0, PICKED_AT, 31), BLR)
    # PICK: replaces "lbz r0,1688(r30)" where A was pressed on an option that isn't 0-5.
    a.at("pick")
    a(lbz(0, 1688, 30), cmplwi(0, 1), BEQLR)        # Back button: the game closes the menu
    a(cmplwi(27, 6), BNELR)
    if action is None:
        a(load(5, PICKED), stw(5, PICKED_AT, 31), BLR)
    else:
        a(mr(3, 31), li(4, 1)); a.br("b", action)
    code = a.bytes()
    assert len(code) <= ids_at - CAVE, "hooks too long"
    data = struct.pack(">II", help_id, PICKED_ID)
    names, at = {}, ids_at + 8
    for n in ("menu_cur06", "btn06", "menu06", "hit_menu06"):
        names[n], data, at = at, data + n.encode() + b"\0", at + len(n) + 1
    blob = code.ljust(ids_at - CAVE, b"\0") + data
    assert len(blob) <= CODE_CAVES[CAVE][0], "cave too small"
    return blob, CAVE + a.labels["help"], CAVE + a.labels["pick"], names


def patches(action=None, help_id=HELP_ID):
    """{RAM address: bytes} for the 7-option pause menu. action, help_id: what option 7 does and
    its help message (see _hooks); tracker.py passes its own, the defaults are the prototype."""
    out = {a: _imm(a, old, MOVED[old]) for a in MOVE_AT for old in [_word(a) & 0xFFFF]}
    out.update({a: _imm(a, old, new) for a, (old, new) in CHANGE.items()})
    assert _word(CTOR_ARRAY) == 0x7FE3FB78, "constructor: expected mr r3,r31"
    out[CTOR_ARRAY] = struct.pack(">I", addi(3, 29, ANIMS))
    blob, help_at, pick_at, new = _hooks(action, help_id)
    out[CAVE] = blob
    for at, target, original in ((HELP_AT, help_at, 0x7C84002E), (PICK_AT, pick_at, 0x881E0698)):
        assert _word(at) == original, f"{at:08X} is not the expected instruction"
        out[at] = struct.pack(">I", (18 << 26) | ((target - at) & 0x3FFFFFC) | 1)   # bl
    old = [_word(NAMES + 4 * i) for i in range(24)]
    table = []
    for group, name in enumerate(("menu_cur06", "btn06", "menu06", "hit_menu06")):
        table += old[6 * group:6 * group + 6] + [new[name]]
    out[NAMES] = struct.pack(">28I", *table)
    return out


def backing_lines(height=512):
    """Which line of the game's backing picture to show on each line of the new one, with seven sockets."""
    lines = list(range(SEAM)) + list(range(SEAM - SOCKET, height))
    end = SOCKETS_AT + 7 * SOCKET
    lines = [y for i, y in enumerate(lines)
             if not (SOCKETS_AT <= i < end and (i - SOCKETS_AT) % SOCKET in TRIM)]
    # up as far as the first row went (from 137), less the line already left out above its middle
    lines = lines[int(TOP_Y) - 137 - 1:]
    return (lines + [height - 1] * height)[:height]                     # the last line is empty


def backing(tpl):
    """A backing strip's .tpl with its lines put in backing_lines() order."""
    img = struct.unpack(">I", tpl[0xC:0x10])[0]
    h, w, fmt, at = struct.unpack(">HHII", tpl[img:img + 12])
    assert (h, fmt) == (512, 9), f"not a C8 picture 512 lines high ({h} lines, format {fmt})"
    block = lambda y, x: at + (y // 4 * (w // 8) + x // 8) * 32 + y % 4 * 8     # 8 pixels; blocks of 8x4
    out = bytearray(tpl)
    for y, source in enumerate(backing_lines(h)):
        for x in range(0, w, 8):
            out[block(y, x):block(y, x) + 8] = tpl[block(source, x):block(source, x) + 8]
    return bytes(out)


def build_arc(arc=None):
    """The pause menu's us.arc with the 7th row (bytes), built on `arc` (bytes) if given, else on
    the game's. randomize.py passes the us.arc another feature already changed (--menu-test), so
    its edits are kept."""
    from research.layouts import u8_files
    arc = arc or (GAME / ARC).read_bytes()
    files = dict(u8_files(arc))
    lyt = files["US/blyt/top_menu.brlyt"]
    lyt = brlyt_clone(lyt, "menu05", {"menu05": "menu06", "btn05": "btn06", "menu_fnt05": "menu_fnt06",
                                       "menu_cur05": "menu_cur06"})
    lyt = brlyt_clone(lyt, "hit_menu05", {"hit_menu05": "hit_menu06"})
    for row in range(7):
        for pane in (f"menu0{row}", f"hit_menu0{row}"):
            lyt = pane_set_pos(lyt, pane, (ROW_X, TOP_Y + STEP_Y * row))
    for group, pane in (("AS_menu", "menu06"), ("AS_menu_cur", "menu_cur06"), ("AS_menu_hit", "hit_menu06"),
                        ("AS_btn", "btn06")):
        lyt = brlyt_group_add(lyt, group, [pane])   # the highlight animations reach panes through these
    lyt, tex = brlyt_add_textures(lyt, ["menu_fnt06.tpl"])              # its own label picture
    lyt, mat = brlyt_add_materials(lyt, [material_copy(lyt, "menu_fnt05", "menu_fnt06", tex)])
    lyt = pane_set_material(lyt, "menu_fnt06", mat)
    new = {"US/blyt/top_menu.brlyt": lyt,
           "US/anim/top_menu_IN.brlan": brlan_clone(files["US/anim/top_menu_IN.brlan"], "menu05", "menu06", shift=2.0),
           "US/anim/top_menu_OUT.brlan": brlan_clone(files["US/anim/top_menu_OUT.brlan"], "menu05", "menu06"),
           **{path: backing(files[path]) for path in BACKING}}
    out = []
    for path, data in u8_files(arc):
        out.append((path, new.get(path, data)))
        if path == "US/timg/menu_fnt05.tpl":                             # name order, as the game's
            out.append(("US/timg/menu_fnt06.tpl", label_picture.key_items(files)))
    return u8_build(out)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"):
        print(__doc__.split("\nDetails")[0])
        raise SystemExit(0)
    for addr, data in sorted(patches().items()):
        print(f"{addr:08X}: {data.hex().upper()}")
    if "--arc" in sys.argv:
        dest = Path(sys.argv[sys.argv.index("--arc") + 1])
        dest.write_bytes(build_arc())
        print(f"wrote {dest}")
