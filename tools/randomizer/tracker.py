"""Key-item tracker: the pause menu's 7th row opens a panel of key-item icons (owned bright, missing dim).

What it does:
  In every build (randomize.py). The pause menu (Cosmo Menu) gets a 7th row, "Key Items", under
  System Settings (menu_option.py). A on it opens a panel that looks like the game's own Excavated
  Items screen (its window, slots and gold highlight, on the menu's background, with "Key Items" in
  the title bar) with the game's own key-item pictures, in three rows: the five planet Coordinates,
  the five Shards, then Blueprints, Cosmokey, Geo, Pedestal Data, Rock Block and Expansion Cube;
  builds with zone_blockers or area_locks add a 4th row with their passes (pictures this tool draws).
  Owned items are bright, the others dimmed. A blinking gold edge highlights one slot: the D-pad (or
  stick) moves it, wrapping round, and the Wii Remote pointer picks the slot under it. The help line
  names the item and what it does ("Cosmokey: opens every Stone Marker"), or the name and " - not
  found yet". Counts "owned/total" show on blue plates beside the Coordinates and Shards rows and on
  the Expansion Cube's slot (all four cubes). B goes back to the Cosmo Menu.

How to run (from the project folder):
  python tools/randomizer/tracker.py           prints the memory patches (address: hex)
  python tools/randomizer/tracker.py --arc F   also writes the changed us.arc to file F
  python tools/randomizer/tracker.py --png F   a preview of the panel (PNG), without the menu around it
    add --zone-blockers / --area-locks / --battle-slots / --search-slots to any of these for the panel with those passes
  In the game: python tools/randomizer/randomize.py --play

Notes:
  English (us.arc) only. The list is ITEMS below (a row: ItemTable row, a picture from
  LAYOUT/common/info_win/item_pic/, its name and what it does; adjust ROWS so it adds up), and
  PASSES for items that exist only with an option. Doc: docs/game/menus.md ("Key-item tracker").

Details (how it works; not printed by --help):
  Layout (us.arc, top_menu.brlyt), on top of menu_option's 7th row: the pictures are copied into
  US/timg/ (TOOL_*.tpl, 128x128, from the "Obtained" popup's item_pic folder) with four made from the
  Excavated Items screen's (PARTS_ARC): trk_win (the window's left half; two panes, the right one
  mirrored, since both halves are the same: 88 KB less memory), trk_slot, trk_cur (the gold edge, its
  see-through middle removed) and trk_plate (the name plate's right end and its mirror image).
  resize() changes a picture's size without stretching its corners. All are named in txl1, one
  material each (copies of the Cosmokey icon's material, master_licence, on the new texture). A hidden
  pane trk_root, the root pane's last child, holds the window, slots, icons trk_00..trk_NN, the hidden
  highlights trk_c00..NN (one per slot: no pane has to move at run time), plates and count digits.
  With passes the panel has 4 rows and lower slots (GRID, layout()); the pass pictures
  (TRK_PASS_<letter>.tpl, 128x128 C8, pass_rows) are a coloured card with a letter on a blue glow.
  Code (in the heap block, gamedata.HEAP_BLOCK_USERS): menu_option's PICK hook jumps to SHOW
  (menu, 1) for A on row 7. SHOW finds trk_root by name (root pane +0x13C of the menu, vtable
  +0x3C = find by name), shows it (0x800FD848, pane flag +0xBB bit 0) and hides Null_all, the pane
  that holds the menu's own rows, characters and status (closing does the reverse); writes "Key Items"
  or the game's own "Cosmo Menu" in the title bar (0x80213C78); marks the menu +0x193C = OPEN and
  sets each icon pane's alpha (+0xB8): 255 if Item_Have(row) (0x801C47B8) or, for the
  Coordinates, if the planet's route is open (ScriptCond_planetOpen 0x801C4A84), else DIM.
  PauseMenu_Update's first instruction branches to ENTRY: while OPEN, the update is skipped (the
  menu's own highlight can't move under the panel) and B is read (0x8000E920 -> vtable +8(0, 2,
  0) -> vtable +0x14(0x100) = pressed this frame); B runs SHOW(menu, 0): hidden, OPEN cleared.
  Highlight (FRAME, each frame while OPEN): Pad_DirRepeat 0x80128080(obj, 2, dir), the check the
  game's selection lists use (D-pad or stick, with key repeat), for each direction; a press
  moves to NEIGHBOURS[icon][dir] (neighbours() below). Then the pointer, read the way
  SelectList_MoveByPointer does (Pointer_Get, the on-screen checks, Pointer_Pos), goes through
  SelectList_HitTest with our own hit-box list: the menu's screen rect (+0x9A0 +4..+0x10),
  the icon count and the ICONS pane array SHOW filled. The block (offsets()): code, then the item
  table, neighbours, help-line pointers, state, pane arrays and help lines packed from TABLE (their
  places depend on the icon count, up to 22 with all of PASS_OPTIONS), COUNT at COUNT_AT. A changed icon hides the old frame and shows
  the new one; the shown frame's alpha follows a 64-frame triangle (BLINK_LOW..251). The help
  bar (menu +0xA2C) gets TEXTS[icon] (owned / missing line by the owned bits SHOW stored)
  through HelpBar_SetText 0x80213C54, every frame (the skipped update no longer sets it).
  Counts (COUNTS): SHOW calls COUNT (CODE + COUNT_AT), which counts each group's owned rows from a
  rows table, then shows the one digit pane tkn<group><count> and hides the others (digit panes
  are copies of hp_num00 on the HP numbers' status_num_NN.tpl; trk_s/trk_t = slash and total).
  The pane arrays sit in the heap block, but the panes themselves are in MEM2 (0x91...), which
  live/dolphin_mem.py doesn't read (it returns 0xCC there).
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import functools
import struct

from randomizer import area_locks, menu_option, progress, zone_blockers
from randomizer.logic_table import BATTLE_ROW, BATTLE_SLOT, SEARCH_ROW, SEARCH_SLOT
from randomizer.asm import (Asm, add, addi, cmplwi, cmpwi, li, load, lwz, mr, slwi, stw, stwu, vcall,
                            MFLR, MTLR)
from randomizer.gamedata import GAME, HEAP_BLOCK_PATCH, HEAP_BLOCK_USERS, dol_read
from randomizer.layout_edit import (brlyt_add_child_panes, brlyt_add_materials, brlyt_add_textures,
                                    material_copy, pane_copy, u8_build)

ARC = menu_option.ARC
PICTURES = "LAYOUT/common/info_win/item_pic"   # the game's key-item pictures (on the disc, under DATA/)

# (ItemTable row, planet for "route open counts too" or -1, picture, help-line name, what it does).
# Rows: docs/game/key-items.md. Names: ItemTable's, except the Shards (all just "Shard" there). What it
# does (shown once you own it): from docs/game/key-items.md.
ITEMS = [
    (167, 1, "TOOL_ROUTE_DOL", "Doldogo Coordinates", "fly to Doldogo"),
    (168, 2, "TOOL_ROUTE_KOG", "Kogoeria Coordinates", "fly to Kogoeria"),
    (169, 3, "TOOL_ROUTE_MEN", "Menahat Coordinates", "fly to Menahat"),
    (170, 4, "TOOL_ROUTE_SLA", "Slayso Coordinates", "fly to Slayso"),
    (171, 5, "TOOL_ROUTE_BAH", "Bahmud Coordinates", "fly to Bahmud"),
    (162, -1, "TOOL_PIECE_DOL", "Doldogo Shard", "a story item"),
    (163, -1, "TOOL_PIECE_KOG", "Kogoeria Shard", "a story item"),
    (164, -1, "TOOL_PIECE_MEN", "Menahat Shard", "a story item"),
    (165, -1, "TOOL_PIECE_SLA", "Slayso Shard", "a story item"),
    (166, -1, "TOOL_PIECE_BAH", "Bahmud Shard", "a story item"),
    (160, -1, "TOOL_CARDINPUT", "Blueprints", "plans for Card Input"),
    (174, -1, "TOOL_MASTER_LICENCE", "Cosmokey", "opens every Stone Marker"),
    (175, -1, "TOOL_GEO", "Geo", "a story item"),
    (176, -1, "TOOL_ALTAR_DATA", "Pedestal Data", "a story item"),
    (172, -1, "TOOL_FIRST_BLOCK", "Rock Block", "trade it for a Torgapod"),
    (155, -1, "TOOL_VIRTUAL_ROOM", "Expansion Cube", "more Incubator boxes"),
]
# The new key items, in a 4th row, each only when its build option is on (the doors exist only then):
# (option, ItemTable row, letter and card colour of the picture this tool draws (the game has no pass
# picture), help-line name, what it does). Rows from zone_blockers.KEYS / area_locks.PASSES.
PASSES = [
    ("zone_blockers", zone_blockers.KEYS["Doldogo Pass"][0], "D", (60, 170, 70), "Doldogo Pass",
     "Glow Moss Cave, chief's house"),
    ("zone_blockers", zone_blockers.KEYS["Village Pass"][0], "V", (225, 180, 40), "Village Pass",
     "the tavern, Kamtoga's house"),
    ("area_locks", area_locks.PASSES["Bridge Pass"][0], "B", (205, 50, 60), "Bridge Pass",
     "opens the Dawn Bridge gate"),
    ("area_locks", area_locks.PASSES["Cave Pass"][0], "C", (135, 80, 205), "Cave Pass", "opens Master's Cave"),
    ("battle_slots", BATTLE_ROW, "S", (84, 62, 150), BATTLE_SLOT, "opens one more team slot"),
    ("search_slots", SEARCH_ROW, "T", (24, 124, 104), SEARCH_SLOT, "adds a search slot"),
]
# Pictures the passes' item boxes take over, one per line of PASSES, and what their own items show instead: Lost Memos (all 30
# pictures are the same) and, since none is left, one of the planets' Coordinates (all five are the same)
# (ap_item.py uses MEMO_028 and MEMO_029, made_models.py reads MEMO_001)
BOX_MEMOS = ("MEMO_024", "MEMO_025", "MEMO_026", "MEMO_027", "MEMO_023")
BOX_SPARE = "MEMO_028"
BOX_ROUTE, ROUTE_SPARE = "TOOL_ROUTE_BAH", "TOOL_ROUTE_SLA"
PASS_OPTIONS = ("zone_blockers", "area_locks", "battle_slots", "search_slots")
MISSING = " - not found yet"     # added to a missing item's help line
ROWS = [5, 5, 6]                 # icons per row on the panel (ITEMS; the passes add a 4th row)
COLUMNS = 6                      # every row on the same grid, left-aligned: a short row's last cells
                                 # hold its group's count
STEP_X = 112.0
# The window keeps clear of the title bar (its bottom edge is at y = 176) and the B button (top at
# -178, x 252 to 324). GRID, by number of rows: (slot (w, h), row step, icon size).
WINDOW, WINDOW_Y = (720.0, 342.0), -1.0
GRID = {3: ((112, 100), 102.0, 86.0), 4: ((112, 76), 78.0, 64.0)}
# Counts "owned/total" (for progressive items: logic.PROGRESSIVE).
# (rows counted, each with the planet whose open route counts too or 0; where: ("cell", row, column)
# on the grid, or ("on", ItemTable row): over the bottom edge of that item's slot, where the game puts a
# fossil's name). Each count sits on a plate. The screen shows about 390 units each side of the centre
# (Dolphin's widescreen), not only the layout's 320. Owned = Item_Have(row) or the route open, the same
# test as the icons; the Cube counts all four rows though only Cube 1 has an icon.
COUNTS = [
    ([(167, 1), (168, 2), (169, 3), (170, 4), (171, 5)], ("cell", 0, 5)),   # Coordinates
    ([(162, 0), (163, 0), (164, 0), (165, 0), (166, 0)], ("cell", 1, 5)),   # Shards
    ([(155, 0), (156, 0), (157, 0), (158, 0)], ("on", 155)),                # Expansion Cubes
]
DIGIT, DIGIT_STEP = 20.0, 16.0   # the count's digit pictures (the HP numbers' status_num_NN.tpl, 16x16)
PLATE = 88, 28                   # the plate under a count
DIGIT_UP = 3.0                   # the plate picture has a shadow below it, so its middle is a little higher
DIM = 56                         # alpha of a missing item's icon (on the dark slot)
BLINK_LOW, BLINK_STEP = 96, 5    # the highlight's alpha goes 96 .. 251 .. 96 every 64 frames
TITLE = "Key Items"              # in the title bar while the panel is up
MENU_PANES = "Null_all"          # the pane with everything of the menu's own, hidden meanwhile

CODE = 0x81760500                # claimed in gamedata.HEAP_BLOCK_USERS
OPEN = 0x5452434B                # "TRCK" at menu +0x193C (menu_option.PICKED_AT) while the panel is up
UPDATE = menu_option.UPDATE      # PauseMenu_Update; its first instruction is replaced
INPUT, SET_VISIBLE = 0x8000E920, 0x800FD848
ITEM_HAVE, PLANET_OPEN = 0x801C47B8, 0x801C4A84
B_BUTTON = 0x100
HELP_ID = 0xC                    # "View data on your items." (MessageTable row 12)
HELP_BAR, HELP_SET = 0xA2C, 0x80213C54   # menu +0xA2C: the help bar; HelpBar_SetText(bar, text)
TITLE_SET = 0x80213C78           # Header_SetTitle(bar, text): the screen's name in the title bar
TITLE_GET, MENU_TITLE = 0x8012F308, -28896   # PauseMenu_Setup's "Cosmo Menu": TITLE_GET(r13 + MENU_TITLE)
PAD_DIR = 0x80128080             # Pad_DirRepeat(obj, 2, dir): D-pad or stick, with key repeat
UP, DOWN, RIGHT, LEFT = range(4) # its directions (Wii Remote bits 8, 4, 2, 1)
PAD_OF = 0x898 + 0x18            # the key list's controller number (obj +4 for Pad_DirRepeat)
POINTER_GET, POINTER_ON, POINTER_POS = 0x8019D1BC, 0x803C0B78, 0x803C0C80
POINTER_FLAG, POINTER_SHOWN, HIT_TEST = 0x803C0B34, 0x803C4090, 0x8019D0B4
MENU_HITBOXES = 0x9A0            # the menu's own hit-box list: its screen rect (+4..+0x10) is copied
ENTRY_SIZE = 20                  # table entry: u16 row, s16 planet, 8-byte icon name, 8-byte frame name
# Offsets in the block (CODE + ...): the code, then from TABLE the tables, state and help lines packed
# one after another (offsets(): they depend on how many icons the build has), then COUNT at COUNT_AT.
TABLE = 0x500                    # the item table (ENTRY_SIZE each, then NAMES)
COUNT_AT = 0xE48                 # the count routine (COUNT), then its two tables, to the block's end
STATE_SIZE = 0x10                # +0 selected icon, +4 blink counter, +8 owned bits (bit i = icon i)
HITBOX_SIZE = 0x28               # our hit-box list
# In 16:9 the picture shows 388 units left and right of the middle, not the rect's 320. The game's own hit boxes
# have a pane flag (4) for that, which would also shrink our pictures, so our list gets the wider rect instead.
IS_WIDE = 0x80420C64             # 1 when the Wii is set to 16:9 (SelectList_HitTest asks it too)
WIDE_EDGE = 320 / 0.825          # the game's own factor (0x807859E8)
NAMES = ("trk_root", MENU_PANES, TITLE)   # texts after the item table


def passes_for(options):
    """The PASSES rows shown for these build options (a dict or a list of option names that are on)."""
    on = {o for o in PASS_OPTIONS if (options.get(o) if isinstance(options, dict) else o in options)}
    return [p for p in PASSES if p[0] in on]


def items(passes=()):
    """The panel's icons, ITEMS then the passes of these options (PASSES order), as ITEMS rows:
    (row, -1, picture, name, what); a pass's picture is the tool's own (_pass_picture)."""
    return ITEMS + [(row, -1, _pass_picture(letter), name, what)
                    for _, row, letter, _, name, what in passes_for(passes)]


def rows(passes=()):
    """Icons per row: ROWS, and a 4th row for the passes if any."""
    extra = len(passes_for(passes))
    return ROWS + [extra] if extra else list(ROWS)


def offsets(count):
    """{name: offset in the block} for a panel of `count` icons: TABLE (item table), NEIGHBOURS
    (4 bytes per icon), TEXTS (2 help-line pointers per icon), STATE, ICONS and CURS (a pane per
    icon), HITBOXES and STRINGS (the help lines, up to COUNT_AT)."""
    align = lambda v: (v + 3) & ~3
    out = {"TABLE": TABLE}
    out["NEIGHBOURS"] = align(TABLE + ENTRY_SIZE * count + sum(len(n) + 1 for n in NAMES))
    out["TEXTS"] = out["NEIGHBOURS"] + 4 * count
    out["STATE"] = out["TEXTS"] + 8 * count
    out["ICONS"] = out["STATE"] + STATE_SIZE
    out["CURS"] = out["ICONS"] + 4 * count
    out["HITBOXES"] = out["CURS"] + 4 * count
    out["STRINGS"] = out["HITBOXES"] + HITBOX_SIZE
    return out


def _pane(i):
    return f"trk_{i:02d}"


def _cur(i):
    return f"trk_c{i:02d}"


def _digit(group, value):
    return f"tkn{group}{value}"             # 5 letters: 8 bytes an entry in count_tables()


def _pass_picture(letter):
    return f"TRK_PASS_{letter}"


def _grid(passes=()):
    """[(row, column), ...] of each icon, in items() order."""
    return [(r, c) for r, count in enumerate(rows(passes)) for c in range(count)]


def neighbours(passes=()):
    """[[up, down, right, left], ...]: the icon each D-pad direction moves to (wrapping round).
    Up/down keep the column number (the last one if the row is shorter)."""
    grid, lines = _grid(passes), rows(passes)
    index = {rc: i for i, rc in enumerate(grid)}
    return [[index[((r - 1) % len(lines), min(c, lines[(r - 1) % len(lines)] - 1))],
             index[((r + 1) % len(lines), min(c, lines[(r + 1) % len(lines)] - 1))],
             index[(r, (c + 1) % lines[r])], index[(r, (c - 1) % lines[r])]] for r, c in grid]


def help_lines(passes=()):
    """[(owned line, missing line), ...] for the help bar, in items() order (ASCII): "Name: what it
    does" once you own it, "Name - not found yet" before."""
    return [(f"{name}: {what}", name + MISSING) for *_, name, what in items(passes)]


def _code(passes=()):
    """(bytes, ENTRY address, SHOW address) of the routines, their tables and state, at CODE, for
    the icons of these options (items())."""
    icons = items(passes)
    o = offsets(len(icons))
    NEIGHBOURS, TEXTS, STATE, ICONS, CURS, HITBOXES, STRINGS = (
        o[k] for k in ("NEIGHBOURS", "TEXTS", "STATE", "ICONS", "CURS", "HITBOXES", "STRINGS"))
    a = Asm(CODE)
    d = lambda op, rd, disp, ra: (op << 26) | (rd << 21) | (ra << 16) | (disp & 0xFFFF)
    x = lambda rd, ra, rb, xo: (31 << 26) | (rd << 21) | (ra << 16) | (rb << 11) | (xo << 1)
    lbz, stb, lhz, lha = (lambda rd, disp, ra, op=op: d(op, rd, disp, ra) for op in (34, 38, 40, 42))
    stmw = lambda rs, disp, ra: d(47, rs, disp, ra)
    lmw = lambda rd, disp, ra: d(46, rd, disp, ra)
    mulli = lambda rd, ra, v: d(7, rd, v, ra)
    subfic = lambda rd, ra, v: d(8, rd, v, ra)
    andi_ = lambda ra, rs, v: d(28, rs, v, ra)                 # andi. ra,rs,v (sets cr0)
    lwzx = lambda rd, ra, rb: x(rd, ra, rb, 23)
    slw = lambda ra, rs, rb: x(rs, ra, rb, 24)
    srw = lambda ra, rs, rb: x(rs, ra, rb, 536)
    or_ = lambda ra, rs, rb: x(rs, ra, rb, 444)
    cmpw = lambda ra, rb: x(0, ra, rb, 0)
    cmplw_r0_r12 = cmpw(0, 12) | (32 << 1)
    BLR = 0x4E800020
    first = struct.unpack(">I", dol_read(UPDATE, 4))[0]
    assert first == stwu(1, -64, 1), f"PauseMenu_Update starts with {first:08X}, not stwu r1,-64(r1)"
    at = lambda off: CODE + off
    name_at = {}                                    # address of each of NAMES
    for n in NAMES:
        name_at[n] = at(TABLE) + ENTRY_SIZE * len(icons) + sum(len(m) + 1 for m in name_at)
    sel, blink, owned = 0, 4, 8                                 # in STATE (r30 below)

    a.at("entry")                                   # r3 = the menu; Update's first instruction jumps here
    a(lwz(0, menu_option.PICKED_AT, 3), load(12, OPEN), cmplw_r0_r12)
    a.br("beq", "frame")
    a(first); a.br("b", UPDATE + 4)                 # panel not up: the normal update

    # FRAME: the panel is up. B closes it; the D-pad / stick / pointer move the highlight; the
    # highlighted frame blinks; the help bar shows the item's line. Stack: 8 pad object (+4 = the
    # controller), 16-23 pointer position, 28-47 saved r27-r31, 52 lr.
    a.at("frame")
    a(stwu(1, -48, 1), MFLR, stw(0, 52, 1), stmw(27, 28, 1), mr(31, 3), load(30, at(STATE)))
    a.br("bl", INPUT)
    a(li(4, 0), li(5, 2), li(6, 0), vcall(8))       # the controller
    a(li(4, B_BUTTON), vcall(0x14), cmpwi(3, 0))    # B pressed this frame?
    a.br("beq", "move")
    a(mr(3, 31), li(4, 0)); a.br("bl", "show")
    a.br("b", "frame_end")
    a.at("move")
    a(lwz(28, sel, 30), mr(29, 28), lwz(0, PAD_OF, 31), stw(0, 12, 1))
    for direction in (UP, DOWN, RIGHT, LEFT):
        a(addi(3, 1, 8), li(4, 2), li(5, direction)); a.br("bl", PAD_DIR)
        a(cmpwi(3, 0)); a.br("beq", f"dir{direction}")
        a(load(12, at(NEIGHBOURS)), slwi(0, 28, 2), add(12, 12, 0), lbz(29, direction, 12))
        a.at(f"dir{direction}")
    # The pointer, the way SelectList_MoveByPointer reads it, tested against the icon panes.
    a.br("bl", POINTER_GET)
    a(mr(27, 3), cmpwi(3, 0)); a.br("beq", "moved")
    a.br("bl", POINTER_ON)
    a(cmpwi(3, 0)); a.br("beq", "moved")
    a(lbz(0, 0x85, 27), cmpwi(0, 0)); a.br("bne", "moved")
    a(lbz(0, 0x89, 27), cmpwi(0, 0)); a.br("beq", "shown")
    a(mr(3, 27)); a.br("bl", POINTER_FLAG)
    a(cmpwi(3, 0)); a.br("bne", "aim")
    a.at("shown")
    a(mr(3, 27)); a.br("bl", POINTER_SHOWN)
    a(cmpwi(3, 0)); a.br("beq", "moved")
    a.at("aim")
    a(mr(3, 27)); a.br("bl", POINTER_POS)
    a(stw(3, 16, 1), stw(4, 20, 1), load(3, at(HITBOXES)), addi(4, 1, 16)); a.br("bl", HIT_TEST)
    a(cmpwi(3, 0)); a.br("blt", "moved")
    a(mr(29, 3))
    a.at("moved")
    a(stw(29, sel, 30), cmpw(29, 28)); a.br("beq", "blink")
    a(mr(3, 28), li(4, 0)); a.br("bl", "cur")      # the old frame off, the new one on
    a(mr(3, 29), li(4, 1)); a.br("bl", "cur")
    a.at("blink")
    # (r11, not r0: addi with rA = 0 adds to the number 0, not to r0)
    a(lwz(11, blink, 30), addi(11, 11, 1), andi_(11, 11, 63), stw(11, blink, 30), cmpwi(11, 32))
    a.br("blt", "rising")
    a(subfic(11, 11, 63))
    a.at("rising")
    a(mulli(11, 11, BLINK_STEP), addi(11, 11, BLINK_LOW))
    a(load(12, at(CURS)), slwi(10, 29, 2), lwzx(3, 12, 10), cmpwi(3, 0)); a.br("beq", "text")
    a(stb(11, 0xB8, 3))
    a.at("text")                                    # help bar: TEXTS[sel] (owned) or +4 (missing)
    a(load(12, at(TEXTS)), slwi(0, 29, 3), add(12, 12, 0))
    a(lwz(0, owned, 30), srw(0, 0, 29), andi_(0, 0, 1), lwz(4, 0, 12))
    a.br("bne", "say")
    a(lwz(4, 4, 12))
    a.at("say")
    a(lwz(3, HELP_BAR, 31)); a.br("bl", HELP_SET)
    a.at("frame_end")
    a(lmw(27, 28, 1), lwz(0, 52, 1), MTLR, addi(1, 1, 48), BLR)

    # CUR(r3 = icon, r4 = 1 show / 0 hide): its frame pane (a leaf: Pane_SetVisible touches only r0).
    a.at("cur")
    a(load(12, at(CURS)), slwi(3, 3, 2), lwzx(3, 12, 3), cmpwi(3, 0))
    a(0x4D820020)                                   # beqlr: no pane
    a.br("b", SET_VISIBLE)

    # SHOW(r3 = menu, r4 = 1 open / 0 close). Opening finds every icon and frame pane, sets the
    # icons' alpha and the owned bits, puts the highlight on the first icon and fills our hit-box
    # list. Stack: 8-15 planet argument, 24-47 saved r26-r31, 52 lr.
    a.at("show")
    a(stwu(1, -48, 1), MFLR, stw(0, 52, 1), stmw(26, 24, 1), mr(31, 3), mr(30, 4))
    a(li(0, 0), cmpwi(30, 0)); a.br("beq", "mark")
    a(load(0, OPEN))
    a.at("mark")
    a(stw(0, menu_option.PICKED_AT, 31))
    a(lwz(3, 0x13C, 31), load(4, name_at["trk_root"]), li(5, 1), vcall(0x3C), cmpwi(3, 0))
    a.br("beq", "out")
    a(mr(4, 30)); a.br("bl", SET_VISIBLE)
    a(lwz(3, 0x13C, 31), load(4, name_at[MENU_PANES]), li(5, 1), vcall(0x3C), cmpwi(3, 0))
    a.br("beq", "title")
    a(subfic(4, 30, 1)); a.br("bl", SET_VISIBLE)    # the menu's own panes: hidden while the panel is up
    a.at("title")
    a(load(4, name_at[TITLE]), cmpwi(30, 0)); a.br("bne", "titled")
    a(addi(3, 13, MENU_TITLE)); a.br("bl", TITLE_GET)
    a(mr(4, 3))
    a.at("titled")
    a(lwz(3, HELP_BAR, 31)); a.br("bl", TITLE_SET)
    a(cmpwi(30, 0)); a.br("beq", "out")
    a(load(29, at(TABLE)), li(28, 0), li(26, 0))
    a.at("loop")
    a(load(12, at(CURS)), slwi(0, 28, 2), add(27, 12, 0))   # find trk_cNN -> CURS[i], hidden
    a(lwz(3, 0x13C, 31), addi(4, 29, 12), li(5, 1), vcall(0x3C), stw(3, 0, 27), cmpwi(3, 0))
    a.br("beq", "find_icon")
    a(li(4, 0)); a.br("bl", SET_VISIBLE)
    a.at("find_icon")                               # find trk_NN -> ICONS[i]
    a(lwz(3, 0x13C, 31), addi(4, 29, 4), li(5, 1), vcall(0x3C), stw(3, ICONS - CURS, 27))
    a(mr(27, 3), cmpwi(3, 0)); a.br("beq", "next")
    a(lhz(3, 0, 29)); a.br("bl", ITEM_HAVE)
    a(cmpwi(3, 0)); a.br("bne", "owned")
    a(lha(0, 2, 29), cmpwi(0, 0)); a.br("blt", "dim")
    a(stw(0, 12, 1), addi(3, 1, 8)); a.br("bl", PLANET_OPEN)   # its argument: n at +4
    a(cmpwi(3, 0)); a.br("bne", "owned")
    a.at("dim")
    a(li(0, DIM)); a.br("b", "set")
    a.at("owned")
    a(li(0, 1), slw(0, 0, 28), or_(26, 26, 0), li(0, 255))
    a.at("set")
    a(stb(0, 0xB8, 27))                             # the icon's alpha
    a.at("next")
    a(addi(29, 29, ENTRY_SIZE), addi(28, 28, 1), cmplwi(28, len(icons)))
    a.br("blt", "loop")
    a(load(30, at(STATE)), li(0, 0), stw(0, sel, 30), stw(0, blink, 30), stw(26, owned, 30))
    a(li(3, 0), li(4, 1)); a.br("bl", "cur")       # highlight on the first icon
    a(load(3, at(HITBOXES)), addi(4, 31, MENU_HITBOXES))   # hit boxes: the menu's screen rect,
    for off in (4, 8, 12, 16):                      # the icon count, the ICONS array
        a(lwz(0, off, 4), stw(0, off, 3))
    a(li(0, len(icons)), stw(0, 0x14, 3), load(0, at(ICONS)), stw(0, 0x18, 3))
    a.br("bl", IS_WIDE)                             # 16:9 shows more to the left and right
    a(andi_(0, 3, 1)); a.br("beq", "counts")
    a(load(3, at(HITBOXES)))
    for off, x in ((4, -WIDE_EDGE), (12, WIDE_EDGE)):
        a(load(0, struct.unpack(">I", struct.pack(">f", x))[0]), stw(0, off, 3))
    a.at("counts")
    a(mr(3, 31)); a.br("bl", at(COUNT_AT))        # the counts
    a.at("out")
    a(lmw(26, 24, 1), lwz(0, 52, 1), MTLR, addi(1, 1, 48), li(0, 0), BLR)   # r0 = 0: PICK's caller goes on

    code = a.bytes()
    assert len(code) <= TABLE, f"tracker code too long ({len(code):#x} bytes)"
    assert len(icons) <= 32, "owned bits: one 32-bit word"
    table = b"".join(struct.pack(">Hh", row, planet) + _pane(i).encode().ljust(8, b"\0")
                     + _cur(i).encode().ljust(8, b"\0") for i, (row, planet, *_) in enumerate(icons))
    table += b"".join(n.encode() + b"\0" for n in NAMES)
    assert TABLE + len(table) <= NEIGHBOURS, "item table too long"
    neigh = bytes(n for entry in neighbours(passes) for n in entry)
    strings, texts = b"", b""
    for line in (s for pair in help_lines(passes) for s in pair):
        texts += struct.pack(">I", at(STRINGS) + len(strings))
        strings += line.encode("ascii") + b"\0"
    blob = bytearray(COUNT_AT)                      # state and pane arrays start as zero
    blob[:len(code)] = code
    blob[TABLE:TABLE + len(table)] = table
    blob[NEIGHBOURS:NEIGHBOURS + len(neigh)] = neigh
    assert NEIGHBOURS + len(neigh) <= TEXTS and TEXTS + len(texts) <= STATE
    blob[TEXTS:TEXTS + len(texts)] = texts
    blob[STRINGS:STRINGS + len(strings)] = strings
    assert STRINGS + len(strings) <= COUNT_AT, "help lines too long"
    blob[COUNT_AT:] = _count_code()
    assert len(blob) == COUNT_AT + len(_count_code()), "COUNT doesn't fit"
    size, _ = HEAP_BLOCK_USERS[CODE]
    assert len(blob) <= size, f"tracker block too small ({len(blob):#x} bytes)"
    return bytes(blob), CODE + a.labels["entry"], CODE + a.labels["show"]


def count_tables():
    """(rows table, digits table) for COUNT: rows = u16 row, u8 planet, u8 group, ending in row 0;
    digits = 6-byte pane name, u8 group, u8 value, ending in an empty name."""
    rows = b"".join(struct.pack(">HBB", row, planet, g) for g, (counted, _) in enumerate(COUNTS)
                    for row, planet in counted) + b"\0" * 4
    digits = b"".join(_digit(g, v).encode().ljust(6, b"\0") + bytes([g, v])
                      for g, (counted, _) in enumerate(COUNTS) for v in range(len(counted) + 1)) + b"\0" * 8
    return rows, digits


def _count_code():
    """COUNT(r3 = menu), at CODE + COUNT_AT, then its tables: counts each group's owned rows and
    shows the one digit pane tkn<group><count>, hiding the others. Stack: 8-15 the planet
    argument, 16-19 the counts, 32-47 saved r28-r31, 68 lr."""
    a = Asm(CODE + COUNT_AT)
    d = lambda op, rd, disp, ra: (op << 26) | (rd << 21) | (ra << 16) | (disp & 0xFFFF)
    x = lambda rd, ra, rb, xo: (31 << 26) | (rd << 21) | (ra << 16) | (rb << 11) | (xo << 1)
    lbz = lambda rd, disp, ra: d(34, rd, disp, ra)
    lhz = lambda rd, disp, ra: d(40, rd, disp, ra)
    stmw = lambda rs, disp, ra: d(47, rs, disp, ra)
    lmw = lambda rd, disp, ra: d(46, rd, disp, ra)
    lbzx = lambda rd, ra, rb: x(rd, ra, rb, 87)
    stbx = lambda rs, ra, rb: x(rs, ra, rb, 215)
    cmpw = lambda ra, rb: x(0, ra, rb, 0)
    BLR = 0x4E800020
    a(stwu(1, -64, 1), MFLR, stw(0, 68, 1), stmw(28, 32, 1), mr(31, 3))
    a(li(0, 0), stw(0, 16, 1), load(29, 0))         # counts = 0; r29 = rows table (filled in below)
    rows_at = len(a.prog) - 2                       # the two words of load(29, ...)
    a.at("row")
    a(lhz(3, 0, 29), cmpwi(3, 0)); a.br("beq", "digits")
    a.br("bl", ITEM_HAVE)
    a(cmpwi(3, 0)); a.br("bne", "inc")
    a(lbz(0, 2, 29), cmpwi(0, 0)); a.br("beq", "next")
    a(stw(0, 12, 1), addi(3, 1, 8)); a.br("bl", PLANET_OPEN)   # its argument: n at +4
    a(cmpwi(3, 0)); a.br("beq", "next")
    a.at("inc")
    a(lbz(0, 3, 29), addi(12, 1, 16), lbzx(11, 12, 0), addi(11, 11, 1), stbx(11, 12, 0))
    a.at("next")
    a(addi(29, 29, 4)); a.br("b", "row")
    a.at("digits")                                  # r29 = digits table (right after the rows)
    a(addi(29, 29, 4))
    a.at("digit")
    a(lbz(0, 0, 29), cmpwi(0, 0)); a.br("beq", "done")
    a(lwz(3, 0x13C, 31), mr(4, 29), li(5, 1), vcall(0x3C), cmpwi(3, 0))   # find the pane by name
    a.br("beq", "skip")
    a(lbz(0, 6, 29), addi(12, 1, 16), lbzx(11, 12, 0), lbz(0, 7, 29), cmpw(11, 0), li(4, 0))
    a.br("bne", "set")
    a(li(4, 1))
    a.at("set")
    a.br("bl", SET_VISIBLE)
    a.at("skip")
    a(addi(29, 29, 8)); a.br("b", "digit")
    a.at("done")
    a(lmw(28, 32, 1), lwz(0, 68, 1), MTLR, addi(1, 1, 64), BLR)
    rows, digits = count_tables()
    code = a.bytes()
    table = CODE + COUNT_AT + len(code)
    words = load(29, table)
    code = code[:rows_at * 4] + struct.pack(">II", *words) + code[rows_at * 4 + 8:]
    return code + rows + digits


def patches(passes=()):
    """{RAM address: bytes}: the 7-row menu (menu_option), the tracker code and its hooks. passes:
    the build options whose passes the panel shows (passes_for)."""
    blob, entry, show = _code(passes)
    out = menu_option.patches(action=show, help_id=HELP_ID)
    out.update(HEAP_BLOCK_PATCH)
    out[CODE] = blob
    out[UPDATE] = struct.pack(">I", (18 << 26) | ((entry - UPDATE) & 0x3FFFFFC))   # b ENTRY
    return out


def layout(passes=()):
    """Where everything goes on the panel (layout units, centre = 0, y up): {"slot": (w, h), "icon":
    size, "places": [(x, y) of each slot], "counts": [(x, y) of each COUNTS group's slash]}."""
    lines = rows(passes)
    slot, step_y, icon = GRID[len(lines)]
    top = WINDOW_Y + (len(lines) - 1) / 2 * step_y
    cell = lambda r, c: ((c - (COLUMNS - 1) / 2) * STEP_X, top - r * step_y)
    places = [cell(r, c) for r, c in _grid(passes)]
    counts = []
    for counted, where in COUNTS:
        if where[0] == "cell":
            counts.append(cell(where[1], where[2]))
        else:
            x, y = places[[row for row, *_ in ITEMS].index(where[1])]
            below = (x, y - step_y) in places       # an icon there too: the plate stays off its slot
            counts.append((x, y + PLATE[1] / 2 - step_y + slot[1] / 2 if below else y - slot[1] / 2))
    return {"slot": slot, "icon": icon, "places": places, "counts": counts}


DIGIT_SOURCE = "hp_num00"         # pane and material the count digits copy (HP number, 16x16)


def _texture_indices(lyt, names):
    """(brlyt, [txl1 index of each name]): names not yet in txl1 are added (their files must
    already be in the archive's timg/ folder)."""
    import struct as _s
    from randomizer.layout_edit import _section
    off, _ = _section(lyt, b"txl1")
    count = _s.unpack(">H", lyt[off + 8:off + 10])[0]
    table = off + 0xC
    have = [lyt[table + _s.unpack(">I", lyt[table + 8 * i:table + 8 * i + 4])[0]:].split(b"\0")[0].decode("latin1")
            for i in range(count)]
    new = [n for n in names if n not in have]
    if new:
        lyt, first = brlyt_add_textures(lyt, new)
        have += new
    return lyt, [have.index(n) for n in names]


PARTS_ARC = "LAYOUT/excavate/us/excavateSel.arc"   # the game's Excavated Items screen
CORNER = 14                      # pixels at a part's edges that resize() leaves as they are
WINDOW_HALF = 304                # pixels of the window picture kept (600 wide; a .tpl's width is a multiple of 8)


def resize(rows, w, h, edge=CORNER):
    """A picture (rows of pixels) as w x h: the `edge` pixels on each side stay as they are, what is
    between them is stretched or squeezed."""
    def pick(old, new):
        middle = lambda i: edge + (i - edge) * (old - 2 * edge) // (new - 2 * edge)
        return [i if i < edge else old - new + i if i >= new - edge else middle(i) for i in range(new)]
    columns = pick(len(rows[0]), w)
    return [[rows[y][x] for x in columns] for y in pick(len(rows), h)]


@functools.cache
def parts(slot):
    """{texture name: .tpl bytes} of the window, slot, highlight and plate, made from the game's own
    Excavated Items screen for slots of `slot` (w, h) pixels."""
    from randomizer.label_picture import tpl_c8
    from research.layouts import u8_files
    files = {p.replace("\\", "/").rsplit("/", 1)[-1]: d for p, d in u8_files((GAME / PARTS_ARC).read_bytes())}
    picture = lambda name: _tpl_rows(files[f"{name}.tpl"])
    window = [r[:WINDOW_HALF] for r in picture("ex_blk_win00")]
    edge = resize(picture("ex_blk_panel_cursor00"), *slot)
    edge = [[0 if 9 <= x < slot[0] - 9 and 9 <= y < slot[1] - 9 else v for x, v in enumerate(r)]
            for y, r in enumerate(edge)]
    plate = [r[len(r) // 2:] for r in picture("ex_blk_name00")]
    plate = resize([r[::-1] + r for r in plate], PLATE[0], 32)
    made = {"trk_win": window, "trk_slot": resize(picture("ex_blk_panel00"), *slot), "trk_cur": edge, "trk_plate": plate}
    return {f"{n}.tpl": tpl_c8(len(r[0]), len(r), r) for n, r in made.items()}


def _window_panes(lyt, material):
    """The window's two halves: the same picture, mirrored in the right one (texture corners at +0x60)."""
    half, u = WINDOW[0] / 2, 300 / WINDOW_HALF
    out = []
    for name, x, (left, right) in (("trk_winL", -half / 2, (0.0, u)), ("trk_winR", half / 2, (u, 0.0))):
        p = bytearray(pane_copy(lyt, "master_licence", name, (x, WINDOW_Y), (half, WINDOW[1]), material))
        struct.pack_into(">8f", p, 0x60, left, 0.0, right, 0.0, left, 1.0, right, 1.0)
        out.append(bytes(p))
    return out


PASS_PX = 128                     # the pass pictures: 128x128 C8 like the game's item pictures
# 5x7 letters, drawn 6 times as big
LETTERS = {"D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
           "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
           "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
           "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"]}
SLOT, SEARCH = "S", "T"            # no cards: slot_picture.py's crystal, in two looks


def pass_rows(letter, colour):
    """The pass picture as rows of RGB5A3 values: a card in `colour` (r, g, b) with a punched hole and
    a big white letter, on a blue glow like the game's item pictures (which have no pass)."""
    import math
    n = PASS_PX
    rgb = lambda c: 0x8000 | (min(31, int(c[0]) >> 3) << 10) | (min(31, int(c[1]) >> 3) << 5) | min(31, int(c[2]) >> 3)
    mix = lambda a, b, t: tuple(a[i] + (b[i] - a[i]) * t for i in range(3))
    shade = lambda f: tuple(min(255, v * f) for v in colour)
    left, right, top, bottom, radius = 14, 113, 30, 97, 10
    lx, ly, scale = 54, 43, 6                       # the letter's top-left corner and pixel size

    def inside(x, y, grow=0):
        """In the card's rounded rectangle, grown by `grow` pixels."""
        cx = min(max(x, left + radius), right - radius)
        cy = min(max(y, top + radius), bottom - radius)
        return (x - cx) ** 2 + (y - cy) ** 2 <= (radius + grow) ** 2 and \
            left - grow <= x <= right + grow and top - grow <= y <= bottom + grow

    def letter_at(x, y):
        c, r = (x - lx) // scale, (y - ly) // scale
        return 0 <= r < 7 and 0 <= c < 5 and LETTERS[letter][r][c] == "1"

    out = []
    for y in range(n):
        line = []
        for x in range(n):
            if letter_at(x, y):
                v = (250, 250, 250)
            elif any(letter_at(x + dx, y + dy) for dx in (-2, 0, 2) for dy in (-2, 0, 2)):
                v = shade(0.3)                      # the letter's outline
            elif (x - 30) ** 2 + (y - 63) ** 2 <= 36:
                v = (20, 40, 110)                   # the punched hole shows the glow behind
            elif inside(x, y, -3):
                band = 0 if y < top + 14 else (1 if y < 70 else 2)   # light strip, then two shades
                v = shade((1.35, 1.0, 0.8)[band])
            elif inside(x, y):
                v = shade(0.35)                     # the card's edge
            else:                                   # the glow: bright centre, rays, dark blue edge
                d = min(1.0, math.hypot(x - n / 2, y - n / 2) / 96)
                ray = 1 if math.cos(12 * math.atan2(y - n / 2, x - n / 2)) > 0.3 else 0
                t = round(d ** 1.4 * 12) / 12
                v = mix((240, 252, 255), (60, 150, 235), min(1, t * 1.6)) if t < 0.62 else \
                    mix((60, 150, 235), (20, 70, 185), (t - 0.62) / 0.38)
                if ray:
                    v = mix(v, (255, 255, 255), 0.3 * (1 - t))
            line.append(rgb(v))
        out.append(line)
    return out


@functools.cache
def pass_tpl(letter, colour, box=False):
    """The pass picture as a .tpl (C8 with an RGB5A3 palette, as the game's menu labels). SLOT and SEARCH: the team slots' crystals, with
    more pixels for the item box (box), which shows it bigger than the panel does."""
    from randomizer import slot_picture
    from randomizer.label_picture import tpl_c8
    look = {SLOT: slot_picture.SILVER, SEARCH: slot_picture.GUNMETAL}.get(letter)
    if look:
        size = slot_picture.BOX_SIZE if box else PASS_PX
        return tpl_c8(size, size, slot_picture.rows(colour, size, look))
    return tpl_c8(PASS_PX, PASS_PX, pass_rows(letter, colour))


def box_pictures(db, passes, log):
    """The "Obtained" boxes of the passes in this build show the same cards. A box shows item_pic/<the row's name>.tpl,
    the game has none for these rows (it would show the Axe), and the patch can only replace files
    (docs/game/code-patches.md). All 30 Lost Memo pictures are the same file, so each pass takes one over, and that memo's
    row uses BOX_SPARE instead; the search slot does the same with BOX_ROUTE. Call it last: other features look these items up by name."""
    from randomizer.gamedata import OUT_FILES
    t = db.table("ItemTable")
    at = lambda row: 0x20 + row * 72 + 8            # the row's internal name, 32 letters; the names here fit in 16
    name = lambda row: bytes(t[at(row):at(row) + 32]).split(b"\0")[0].decode("ascii")
    ours = [(row, letter, colour, shown, memo)
            for (option, row, letter, colour, shown, _), memo in zip(PASSES, (*BOX_MEMOS, BOX_ROUTE), strict=True) if option in passes]
    memos = {name(row): row for row in range((len(t) - 0x20) // 72) if name(row).startswith("MEMO_") or name(row) == BOX_ROUTE}
    for row, letter, colour, shown, memo in progress.part(0, 0.3, ours):
        for r, new in ((memos[memo], ROUTE_SPARE if memo == BOX_ROUTE else BOX_SPARE), (row, memo)):
            t[at(r):at(r) + 32] = new.encode().ljust(32, b"\0")
        OUT_FILES[f"{PICTURES}/{memo}.tpl"] = pass_tpl(letter, colour, box=True)
        log.append(f"{shown}: item box picture in {memo}.tpl")


def _pictures(passes=()):
    """[(file name, .tpl bytes)] of each icon, in items() order: the game's, then the passes'."""
    drawn = {_pass_picture(letter): (letter, colour) for _, _, letter, colour, *_ in PASSES}
    return [(f"{pic}.tpl", pass_tpl(*drawn[pic]) if pic in drawn else (GAME / PICTURES / f"{pic}.tpl").read_bytes())
            for _, _, pic, *_ in items(passes)]


def build_arc(arc=None, passes=()):
    """The pause menu's us.arc with the 7th row and the tracker panel (bytes), built on `arc`
    (bytes) if given, else on the game's (see menu_option.build_arc). passes: as patches()."""
    from research.layouts import u8_files
    files = u8_files(menu_option.build_arc(arc))
    lyt = dict(files)["US/blyt/top_menu.brlyt"]
    count = len(items(passes))
    place = layout(passes)
    made = parts(place["slot"])
    pictures = _pictures(passes) + list(made.items())
    lyt, tex = brlyt_add_textures(lyt, [n for n, _ in pictures])
    names = [_pane(i) for i in range(count)] + [n[:-4] for n in made]
    mats = [material_copy(lyt, "master_licence", n, tex + i) for i, n in enumerate(names)]
    # the count digits: the HP numbers' pictures (status_num_NN.tpl, already in US/timg/; txl1
    # names only 00, 01 and the slash, so the others are added), one material per picture
    lyt, digit_tex = _texture_indices(lyt, [f"status_num_{v:02d}.tpl" for v in range(10)] + ["status_num_slash.tpl"])
    digit_mat = len(mats)                           # materials: digits 0-9, then the slash
    mats += [material_copy(lyt, DIGIT_SOURCE, f"trk_d{v}", digit_tex[v]) for v in range(11)]
    lyt, mat = brlyt_add_materials(lyt, mats)
    icon, slot, places = place["icon"], place["slot"], place["places"]
    assert len(places) == count, "rows() doesn't add up to the number of icons"
    picture = lambda name, xy, size, m, **more: pane_copy(lyt, "master_licence", name, xy, size, mat + names.index(m), **more)
    # drawn in this order: window, slots, icons, highlights (hidden until SHOW), then the counts
    children = _window_panes(lyt, mat + names.index("trk_win"))
    children += [picture(f"trk_s{i:02d}", xy, slot, "trk_slot") for i, xy in enumerate(places)]
    children += [picture(_pane(i), xy, (icon, icon), _pane(i)) for i, xy in enumerate(places)]
    children += [picture(_cur(i), xy, slot, "trk_cur", visible=False) for i, xy in enumerate(places)]
    for g, ((counted, _), (x, y)) in enumerate(zip(COUNTS, place["counts"])):   # "N/total" on its plate
        size, total = (DIGIT, DIGIT), len(counted)
        children.append(picture(f"trk_p{g}", (x, y), PLATE, "trk_plate"))
        children += [pane_copy(lyt, DIGIT_SOURCE, _digit(g, v), (x - DIGIT_STEP, y + DIGIT_UP), size, mat + digit_mat + v,
                               visible=False) for v in range(total + 1)]        # N: all stacked, COUNT shows one
        children += [pane_copy(lyt, DIGIT_SOURCE, f"trk_sl{g}", (x, y + DIGIT_UP), size, mat + digit_mat + 10),
                     pane_copy(lyt, DIGIT_SOURCE, f"trk_t{g}", (x + DIGIT_STEP, y + DIGIT_UP), size, mat + digit_mat + total)]
    root = pane_copy(lyt, "Null_all", "trk_root", (0.0, 0.0), visible=False)
    lyt = brlyt_add_child_panes(lyt, root, children)
    out, timg_end = [], max(i for i, (p, _) in enumerate(files) if p.startswith("US/timg/"))
    for i, (path, data) in enumerate(files):
        out.append((path, lyt if path == "US/blyt/top_menu.brlyt" else data))
        if i == timg_end:
            out += [(f"US/timg/{n}", d) for n, d in pictures]
    return u8_build(out)


def _tpl_rows(data):
    """Rows of RGB5A3 values of a one-picture C8 .tpl (palette RGB565 as the item pictures, or
    RGB5A3 as the labels and the passes), for preview_png."""
    img, pal = struct.unpack(">II", data[0xC:0x14])
    h, w, fmt, at = struct.unpack(">HHII", data[img:img + 12])
    count, _, _, pfmt, pat = struct.unpack(">HBBII", data[pal:pal + 12])
    assert fmt == 9 and pfmt in (1, 2), f"not C8 (format {fmt}, palette {pfmt})"
    colours = struct.unpack(f">{count}H", data[pat:pat + 2 * count])
    if pfmt == 1:
        colours = [0x8000 | (c >> 11) << 10 | ((c >> 6) & 31) << 5 | (c & 31) for c in colours]
    out = [[0] * w for _ in range(h)]
    for by in range(0, h, 4):
        for bx in range(0, w, 8):
            for y in range(4):
                out[by + y][bx:bx + 8] = [colours[i] for i in data[at:at + 8]]
                at += 8
    return out


def _rgba(v):
    """An RGB5A3 value as (r, g, b, opacity 0-1)."""
    if v & 0x8000:
        return (*(((v >> s) & 31) * 255 // 31 for s in (10, 5, 0)), 1.0)
    return (*(((v >> s) & 15) * 17 for s in (8, 4, 0)), (v >> 12 & 7) / 7)


def preview_png(passes=()):
    """PNG bytes of the panel as layout() places it (every icon owned, the highlight on the first slot,
    the counts' digits left out) over plain light grey, 1 pixel per layout unit: the 780 units
    Dolphin's widescreen shows."""
    from randomizer.label_picture import png
    w, h = 780, 480
    out = [[(0xD8, 0xDE, 0xE2)] * w for _ in range(h)]

    def draw(rows, cx, cy, size):                   # layout centre (x, y up) -> pixels
        sx, sy = int(size[0]), int(size[1])
        x0, y0 = int(cx - sx / 2 + w / 2), int(h / 2 - cy - sy / 2)
        for y in range(sy):
            for x in range(sx):
                *colour, a = _rgba(rows[y * len(rows) // sy][x * len(rows[0]) // sx])
                under = out[y0 + y][x0 + x]
                out[y0 + y][x0 + x] = tuple(int(c * a + u * (1 - a)) for c, u in zip(colour, under))
    place = layout(passes)
    part = {n: _tpl_rows(d) for n, d in parts(place["slot"]).items()}
    half = [r[:300] for r in part["trk_win.tpl"]]
    draw([r + r[::-1] for r in half], 0, WINDOW_Y, WINDOW)
    for (x, y), (_, data) in zip(place["places"], _pictures(passes)):
        draw(part["trk_slot.tpl"], x, y, place["slot"])
        draw(_tpl_rows(data), x, y, (place["icon"], place["icon"]))
    draw(part["trk_cur.tpl"], *place["places"][0], place["slot"])
    for x, y in place["counts"]:
        draw(part["trk_plate.tpl"], x, y, PLATE)
    return png([[0x8000 | (r >> 3) << 10 | (g >> 3) << 5 | b >> 3 for r, g, b in line] for line in out], scale=1)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"):
        print(__doc__.split("\nDetails")[0])
        raise SystemExit(0)
    chosen = [o for o in PASS_OPTIONS if "--" + o.replace("_", "-") in sys.argv]
    if "--png" in sys.argv:
        dest = Path(sys.argv[sys.argv.index("--png") + 1])
        dest.write_bytes(preview_png(chosen))
        print(f"wrote {dest}")
        raise SystemExit(0)
    for addr, data in sorted(patches(chosen).items()):
        print(f"{addr:08X}: {data.hex().upper()}")
    if "--arc" in sys.argv:
        dest = Path(sys.argv[sys.argv.index("--arc") + 1])
        dest.write_bytes(build_arc(passes=chosen))
        print(f"wrote {dest}")
