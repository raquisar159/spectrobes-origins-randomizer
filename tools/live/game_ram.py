"""Where things are in the running game's RAM, and small readers for them (Dolphin must be running).

What it does:
  One place for every live-game address the tools use, so a new tool can import it
  instead of finding it again. All known addresses, live or not, are indexed in docs/game/game-code.md.

How to run / use (from the project folder):
  python tools/live/game_ram.py     one line of "where am I": area, story step, position, facing, camera
  python tools/live/game_ram.py menus   which menu is open and which option is highlighted
  From another tool:
    from live.game_ram import connect, position, facing, camera_heading, area, loaded_stage
    d = connect()
    print(area(d), loaded_stage(d), position(d), facing(d), camera_heading(d))

Rules for this file:
- Each address says what it is, how it was found or checked, and when (US game RXXE4Q, Dolphin).
- When you find a new address, add it here, not in your own tool, note it in the doc that
  explains it, and add a row to docs/game/game-code.md. When one turns out wrong or moves, fix it
  here; every tool picks the fix up.
- Angles are compass degrees in the x/z plane: 0 = facing +z, 90 = facing +x. Facing +z, the
  player's right is -x.
"""
import sys
from pathlib import Path
import math
import re
import struct

if __package__:                         # imported: from tools/live, or its copy in the Archipelago world
    from .dolphin_mem import Dolphin, MEM1_BASE, MEM1_SIZE
else:                                   # run as a program
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from live... import ..." works
    from live.dolphin_mem import Dolphin, MEM1_BASE, MEM1_SIZE

# --- Save block: RAM copy of gmdt00.bin. File offset X is at SAVE + X (docs/randomizer/fossils.md). ---
# It is heap memory, so SAVE is only its USUAL place: in a build with a bigger text table it is
# higher (by 0x430, for example), and everything read there is 0. So never read or write these addresses (SAVE to
# SPECTROBES, and SLOTS) directly: use read_save(d, ADDRESS, n), or save_at(d, ADDRESS) for the real place.
SAVE_PTR = 0x807825BC                    # r13-0x1A44: the game's own pointer to SAVE + 4 (retry_keep.py's
                                         # LIVE_PTR; the next word points at the backup Retry puts back)
SAVE, SAVE_SIZE = 0x812A153C, 0x8820    # a second copy follows in RAM at +0x8820; the file holds
                                         # 0x87F8 bytes from +0x04 once, then Wi-Fi data (docs/archipelago/archipelago.md)
AREA = SAVE + 0x10F                      # current area number (5 Haven Village, 8 Excavation Site,
                                         # 9 Dawn Bridge, 10 Sunny Grassland, 11 Valley of Mist,
                                         # 0x13 ship); changes ~1 s before Rallen is moved
STORY_CHAPTER, STORY_STEP = SAVE + 0x175, SAVE + 0x176   # docs/game/story-progress.md
PLANET = SAVE + 0x174                    # really the story chapter; section/step restart at 0 in a
                                         # new chapter (docs/game/area-warp.md)
DEFEATED = SAVE + 0x124                  # u32: +1 per defeated enemy (docs/game/story-progress.md)
DUG = SAVE + 0x12B                       # u8: +1 per thing dug (docs/game/story-progress.md)
EVENT_BITS, EVENT_BITS_SIZE = SAVE + 0x1D0, 0xC0   # story event bits in the save (+0x1D0-+0x290):
                                         # in fact the tail of KEY_BITS and TALK_BITS below
# Done flags (docs/archipelago/archipelago.md, "Spotting checks"): bit n of a set = byte n // 8, bit n % 8 (LSB first)
STORY_LINES = SAVE + 0x174               # story line N (story(N) in scripts) = 3 bytes at + 3*N:
                                         # chapter, section, step; 19 lines (0 = main story)
CODE_BITS = SAVE + 0x1AD                 # item card codes used, bit = the reward's card# (8 bytes)
KEY_BITS = SAVE + 0x1B5                  # enableKey/keyEnabled n (36 bytes; deposits are keys 158-257)
TALK_BITS = SAVE + 0x1D9                 # talkHeard n: talk (message) n heard (168 bytes)
TUTORIAL_BITS = SAVE + 0x281             # set 7: tutorial page n shown once (20 bytes; not a check)
PLANET_FLAGS, PLANET_FLAGS_SIZE = SAVE + 0xA5C, 10  # one byte per PlanetTable row: bit 0 = route open
                                         # (enableRoute(n)), bit 2 = its new-planet cutscene played
                                         # (docs/game/key-items.md)
PLANET_ROWS = ("Wyterra", "Doldogo", "Kogoeria", "Menahat", "Slayso", "Bahmud", "Krawlosphere")
DEPOSITS = SAVE + 0x1C8                  # property mineral deposits (MIN_K) dug: 1 bit each,
                                         # LSB-first; mapping in sparkles.deposit_bits()
LOGBOOK = SAVE + 0xA66                   # log book bitfield, LSB-first by actor row (docs/game/logbook.md)
CHILD_ACTOR = 186                        # actor row of species n's child = this + 3 * n
INVENTORY, INV_FIRST_ROW, INV_RECORD = 0x812A2010, 2, 12   # one record per ItemTable row from row 2
                                                           # (u32 count first); Lost Memo n at
                                                           # 0x812A231C + (n-1)*12
INV_ENTRIES = SAVE + 0xAB8               # same block as full entries: ItemTable row r at + 12*r =
                                         # u32 flags, u32 count now, u32 count ever got (docs/game/formats.md)
WEAPON_ROWS = range(1, 50)               # weapons are ItemTable rows 1-49 (ArmTable row = item row),
                                         # owned = count now != 0; no separate weapon list
EQUIPPED = SAVE + 0x857C                 # u32: the weapon in Rallen's hand, its ItemTable row;
                                         # after writing it, an area load puts it in his hand
CLEANED, CLEANED_PLACES = 0x812A2918, 40  # cleaned fossils: a place = 16 bytes (u32 StoneTable row = species number + 1,
                                         # 0 = free; u16 +12: 1 = cleaned, 0 = still a block; u16 +14: its health); then the places in use, in order (u32 each)
CLEANED_ORDER, CLEANED_COUNT = CLEANED + 0x280, CLEANED + 0x320     # ... and how many (CleanStones_Add, docs/game/logbook.md)
BOXES = 0x812A9AA4                       # u32 Incubator boxes: 6 lab slots each, from slot 12 (SpectrobeStorage_*)
SPECTROBES, SPECTROBE_RECORD = 0x812A2F60, 0xCC  # owned Spectrobes: u32 creature row, XP at +8,
                                                 # level at +0x7C, name at +0xA4
FLAGS, FLAGS_SIZE = 0x806B3E50, 0x26F8   # Wi-Fi ranking block, saved at gmdt00.bin +0x8848; not story flags
DIG_FLAGS, DIG_FLAGS_SIZE = 0x806B63F0, 0x140  # its record 28's entries: our dig-spot done flags (docs/archipelago/archipelago.md)

# Our own data at the end of that area (Archipelago builds, seed_mark.py; saved with the game, put back by
# Retry together with the flags): the flags may only use the bits below AP_SAVE. The last 32 bits before it
# are the log book checks' (placed_logbook.py: species n = bit LOGBOOK_FLAG + n), the dig spots' end before those
LOGBOOK_FLAG = 8 * 0x134 - 32             # 2432
AP_SAVE, AP_SAVE_SIZE = DIG_FLAGS + 0x134, 12   # u32 received items given so far, then the 8-byte seed mark
AP_BUILD, AP_BUILD_SIZE = 0x8175B7E0, 24        # the build's own mark (heap block): "SOAP", u32 slot, 8 bytes
                                                # multiworld, 8 bytes seed mark (live/ap_game.py)
AP_BUILD_BEFORE = 0x817617E0                     # where builds from before version 0.24.0 have it (the heap block was higher)
LETTER, LETTER_SIZE = 0x81759840, 0xD0          # the item the client hands the game (heap block; received_items.py)

# Item boxes the client opens (ap_boxes.py): the list of waiting boxes (randomizer/itemboxes.py), 12 numbers of 32 bits, and
# the first word of the code behind it, which tells such a build from one whose list holds bytes
BOX_LIST, BOX_LIST_SIZE, BOX_CODE = 0x8175B500, 48, 0x80ADED60
ITEM_TABLE_PTR, ITEM_ROW_SIZE = 0x806A76CC, 0x48    # pointer to the ItemTable, then its number of rows; a row starts with its name's string id
TEXTS_PTR, TEXT_SIZE, TEXT_INDEX_PTR, TEXT_COUNT = 0x806A78CC, 0x806A78D0, 0x806A78DC, 0x806A78E0   # pointer to the texts; bytes; where each id (from 1) starts; ids
PLAYER_SERVER_PTR, PLAYER_LOCKS = 0x80782C18, (0x14, 0x124)     # bytes in it that are on while the game holds the player still (Play_Stop)

# Mode server (switches field / area-change / menus): pointer at r13-0x12A0. Events go in its
# held list B at [ptr]+0x60 (ptr, count, capacity). Area change = event 0x19 (docs/game/area-warp.md).
MODE_SERVER_PTR = 0x80782D60
MODES_ACTIVE, MODES_SUSPENDED = 0x24, 0x30   # its lists: a ring from [server]+this (next node at +4,
                                         # mode id at +8)
SCREENS = {                              # what the last active mode means for the player
    5: "free",                           # mode 4 is always there too. Free = he can
    7: "fight", 8: "fight", 9: "fight ending",      # walk; the small mineral line on screen doesn't change it
    26: "planets",                       # the ship's planet menu (its stage state isn't 4: see screen())
    27: "cards",                         # the ship's card menu, its help pages and its access code screen
    20: "lab",                           # its menus and its cleaning screen
    24: "save point",                    # "Select an action": Save, Change Characters, Lab Menu, Database
    22: "child",                         # Search Mode: the stick steers the child
    16: "talk", 34: "box", 28: "pause", 19: "gameover",     # box = "Obtained: ..."; pause = the Cosmolink menu;
    33: "help",                          # a page such as "New Weapon (Glove)", A closes it; can also come between a box and a talk
    10: "fight",                         # a challenge with a timer and a count (the 100 Krawl one in WII_SIREN)
    36: "credits",                       # the names roll, about 95 s; the stage state is 3 then: see screen()
    6: "loading", 37: "loading", 32: "scene", 13: "scene"}  # gameover = Retry / Continue; scene = before a fight (32),
                                         # between two talks (13)
EVENT_AREA_CHANGE = 0x19
AREA_CHANGE_MODES = {5, 6, 7, 8, 10, 0x25, 0x26}   # modes that accept event 0x19; others keep it waiting

# --- Stage manager: area loading (docs/game/area-warp.md; writing STAGE_PENDING alone does NOT load: tools/live/warp_now.py also posts event 0x19). A fixed object (getter FUN_8018bab8). Fields are s32. ---
STAGE_MGR = 0x806A7B1C
STAGE_STATE = STAGE_MGR + 0x00           # 4 = in the area (normal play); 2 then 3 while loading
STAGE_CUR = STAGE_MGR + 0x08             # current area, entrance (two s32)
STAGE_PENDING = STAGE_MGR + 0x10         # next area, entrance: -1, 0 when none. A load zone puts
                                         # its STG exit's destination here ~1 s (the fade) before
                                         # the load; then it's copied to STAGE_CUR and cleared
EXIT_CHECKER_PTR = 0x807829A0            # r13-0x1660: pointer to Mode_ExitChecker (12 bytes:
                                         # u8 off, s32 area, s32 entrance; area -1 = not in a zone)
TALK_SERVER_PTR = 0x80782C08             # r13-0x13F8: pointer to the TalkServer; its partner map
                                         # gives each talk partner's record (docs/game/scripts.md, Talk records)
TALK_DONE, TALK_ASLEEP = 0x55, 0x5C      # record bytes: a talk just ended (cond 0x19); asleep (0x20)
STAGE_SCRIPT = STAGE_MGR + 0x04          # the area's script object (0 = none); Script_IsBusy reads it

# --- Party and Spectrobe slots (docs/game/scripts.md conditions
# 0x40 childAtSpot and 0x5F hasSpectrobe) ---
PARTY_PTR = 0x8078238C                   # r13-0x1C74: the party (PuppetSharedManager); +0x78 -> +0x14 = child
PLAYER_STEPS = (0x78, 4, 0x14)           # from the party on: [+0x78], [+4], [+0x14] = the played character's actor
ACTOR_POS = (0x2D40, 0x2DD0, 0x2E30, 0x3030)   # in that actor: x, y, z floats, four copies: writing them all teleports;
ACTOR_SIZE = 0x2E80                      # and its size (x, y, z floats, 1.0). See docs/game/cheats.md
ACTOR_FACING = 0x4094                    # in the same actor: the way he faces, float radians, compass as above (docs/game/map-positions.md)
POS_LIMIT = 1e5                          # a real coordinate is well inside this (maps span a few thousand)
POS_TOLERANCE = 5.0                      # the copies may differ a little for a frame while he moves
HEALTH, HEALTH_MAX, HEALTH_LOCK = 0x4F84, 0x4F88, 0x4FA9   # in the played character's actor (player_actor): two floats, and
                                         # a byte that isn't 0 while hits do nothing (docs/archipelago/archipelago-death-link.md)
ACTOR_MOVEMENT = 0x57D4                   # in an actor: the number of the movement it is making (docs/game/controls-and-lab.md)
LYING = range(48, 55)                     # Rallen's: thrown, falling, lying. 118 is getting up; he does that only when the stick moves
ACTOR_RECORD = 0x78E4                    # in the same actor: pointer to the character's status record, one of:
STATUS_RECORDS = (0x812A9AA8, 0x812A9B6C)     # Rallen's and Jeena's, in the save block: usual places, use save_at() (docs/archipelago/archipelago-traps.md)
STATUS_EFFECT, STATUS_TIMER = 0x98, 0x9C # in the record: poison, slow, ... (0 = none), and how long it still runs (30 a second)
PARTY_ENEMIES = 0x38 + 3 * 0x34            # in the party: first entity pointer and count of the enemies in play (an entity: +0x14 = its
                                         # actor, laid out as Rallen's). From the code (Entity_Find)
PARTY_PARTNER = 0x88                      # in the party: the entity of the Spectrobe that fights beside him (+0x14 = its actor)
PARTY_FIGHT = 0x2374                     # in the party: the fight that is on (0 = none)
CHILD_SPOT, CHILD_OUT = 0x4A60, 0x7813   # in the child's actor: spot object (+0x30 arrived u8, +0x34 spot
                                         # s32; set for ~2 frames on arrival), and "child is out" byte
SLOTS = SAVE + 0x8354                    # u32 per Spectrobe slot (spectrobe_slots reads 32): record index + 1 (0 = empty); slots 0-5
                                         # children, 6-11 adults/evolved (the team), 12+ the ship's lab

# --- Wii Remote pointer (SpePointer.cpp; docs/game/scripts.md condition 0x34) ---
POINTER_MGR_PTR = 0x80782284             # r13-0x1D7C: the pointer manager; player n's pointer is at
                                         # mgr + 0x10 + n*0x140; its mark list: +0x14 array of pointers
                                         # to (kind, value) pairs, +0x18 count (at most 6)

# --- Menus (docs/game/menus.md). Menu screens are heap objects, so the
# readers find them by vtable. Every menu's highlight is a "selection list" object (vtable
# 0x8063FF10, 0x74 bytes): +0x20 option count, +0x28 selected option (0 = first). ---
SELECT_LIST_VT = 0x8063FF10
SELECT_COUNT, SELECT_INDEX = 0x20, 0x28
AWAKEN_VT = 0x8064E920                    # the Lab screen where a song awakens a fossil (its update: 0x8026D068)
MENU_SCREENS = {                         # screen vtable: (name, offset of its selection list)
    0x8063E8A4: ("pause menu", 0x898),   # factory screen 0x42; options 0-5 (docs/game/menus.md)
    0x80651BE0: ("save-file list", 0xE90),   # factory screen 0xA: saves 0-2, 3 = no save
                                             # (Down -> 1, Up -> 0). Its file popup
                                             # (Start, Edit Profile Name, Wi-Fi, Delete Data) is a
                                             # second list at +0xF04 (seen 1 = Edit Profile Name)
    0x80641CD4: ("title screen", 0x59C),     # factory screen 1 ("Press A"; builds screen 0xA)
}
# The ship's planet menu has no selection list (docs/game/menus.md, "Planet menu")
PLANET_MENU_PTR = 0x807830BC             # r13-0xF44: its fixed object: vtable, +8 u8 open, +0x10 the running menu (0 = none)
PLANET_MENU_VT = 0x8065769C
PLANET_MENU_HIGHLIGHT = 0x40             # in the running menu: highlighted planet, s32 (-1 = none); +0x3C = where you are
PLANET_MENU_STATE, PLANET_MENU_OPEN, PLANET_MENU_ANSWER = 0x30, 0x38, 0x4E9C   # state (8 = pick one, 9 = "go there?", later =
                                         # leaving), a bit per planet that can be picked, 0 = Yes 1 = No
PLANET_MENU_ROWS = (5, 3, 4, 1, 0, 6, 2) # that number -> PLANET_ROWS (the game's table at 0x80657528)

# --- Camera. Rallen's position and facing: ACTOR_POS and ACTOR_FACING above ---
STAGE_SERVER_PTR = 0x80782274  # the StageServer; +0x120 = the area's stage object
GIMMICK_LIST = 0x8C          # in the stage object: address and count of the list of switches, doors and lifts (id at +0x18)
FLOOR_SWITCH_VT = 0x80647638  # a floor switch: +0x90 its middle, +0x108 phase (2 up, 3 down), works within 6 of the middle
TOTEM_VT, PEDESTAL_VT = 0x80647400, 0x806474E0  # a totem: +0x90 its place; a pedestal: +0x120 its place, +0x170 the totem on it
CAMERA_VIEW = 0x8079B800     # camera view matrix, 3x4 floats; row 3 (+0x20 x, +0x28 z) is the
                             # camera's backward axis. Checked against his facing with the camera
                             # behind Rallen (174/170 vs 174 degrees) and after a half turn.


def connect():
    """Attach to the Dolphin that's running the game."""
    return Dolphin()


def save_at(d, addr):
    """Where an address of the save block (SAVE + X) really is now: the block moves with the heap. The usual
    place while the game has no save block yet."""
    at = struct.unpack(">I", d.read(SAVE_PTR, 4))[0]
    if at % 4 or not MEM1_BASE <= at - 4 <= MEM1_BASE + MEM1_SIZE - SAVE_SIZE:
        return addr
    return addr - SAVE + at - 4


def read_save(d, addr, n):
    """n bytes of the save block; addr is its usual address (SAVE + X, or a name made from it)."""
    return d.read(save_at(d, addr), n)


def _floats(d, addr, n):
    return struct.unpack(f">{n}f", d.read(addr, 4 * n))


def heading(dx, dz):
    """Compass degrees of a direction in x/z (0 = +z, 90 = +x)."""
    return math.degrees(math.atan2(dx, dz)) % 360


def relative(view_deg, pos, target):
    """Where target is from pos for someone looking at view_deg: 'left (+62°)' and so on."""
    rel = (heading(target[0] - pos[0], target[2] - pos[2]) - view_deg + 180) % 360 - 180
    word = "ahead" if abs(rel) <= 30 else "behind" if abs(rel) >= 150 else ("right" if rel < 0 else "left")
    return f"{word} ({rel:+.0f}°)"


def area(d):
    return read_save(d, AREA, 1)[0]


class PositionNotFound(LookupError):
    """Nobody is in play, or their position isn't a real one yet (title screen, or an area is loading)."""


_noted = set()                           # reasons position() has already printed a note for


def find_position(d):
    """Game address of the first of the four copies (ACTOR_POS) of the played character's x, y, z.

    Follows the game's pointers to the character's object every time, since the object moves. Raises
    PositionNotFound when no character is in play, or when the copies there are no real position: all zero
    (the game zeroes them while an area loads), not numbers, far outside any map, or not alike."""
    me = player_actor(d)
    if not me:
        raise PositionNotFound("no character is in play (title screen, or loading?)")
    first = ACTOR_POS[0]
    block = d.read(me + first, ACTOR_POS[-1] + 12 - first)
    copies = [struct.unpack_from(">3f", block, off - first) for off in ACTOR_POS]
    if not all(math.isfinite(c) and abs(c) < POS_LIMIT for v in copies for c in v) or not any(copies[0]):
        raise PositionNotFound("the character has no real position yet (loading?)")
    if any(abs(a - b) > POS_TOLERANCE for v in copies[1:] for a, b in zip(copies[0], v)):
        raise PositionNotFound("the copies of the character's position differ (loading?)")
    return me + first


def position(d):
    """The played character's x, y, z; (0, 0, 0) when find_position() finds none (as while an area
    loads), with one note on stderr for each new reason."""
    try:
        return _floats(d, find_position(d), 3)
    except PositionNotFound as e:
        if str(e) not in _noted:
            _noted.add(str(e))
            print(f"note: {e}; reading (0, 0, 0)", file=sys.stderr)
        return 0.0, 0.0, 0.0


def teleport(d, x, y, z):
    """Move the played character; give a y a little above the ground and he drops onto it. Writes all four
    copies; raises PositionNotFound, and writes nothing, when find_position() finds no position."""
    base = find_position(d)
    for off in ACTOR_POS:
        d.write(base - ACTOR_POS[0] + off, struct.pack(">3f", x, y, z))
    return base


def facing(d):
    """The way the played character faces, in compass degrees; 0 when nobody is in play."""
    me = player_actor(d)
    angle = _floats(d, me + ACTOR_FACING, 1)[0] if me else 0.0
    return math.degrees(angle) % 360 if math.isfinite(angle) else 0.0


def camera_heading(d):
    """The way the camera looks, in compass degrees."""
    bx, _, bz = _floats(d, CAMERA_VIEW + 0x20, 3)
    return heading(-bx, -bz)


def stage_state(d):
    """(state, (area, entrance), (pending area, pending entrance)) from the stage manager."""
    s, _, ca, ce, pa, pe = struct.unpack(">6i", d.read(STAGE_MGR, 24))
    return s, (ca, ce), (pa, pe)


def modes(d, which=MODES_ACTIVE):
    """Mode ids in one of the mode server's lists (MODES_ACTIVE or MODES_SUSPENDED); [] if unreadable."""
    u32 = lambda a: struct.unpack(">I", d.read(a, 4))[0]
    in_ram = lambda a: 0x80000000 <= a < 0x81800000 - 12
    end = u32(MODE_SERVER_PTR) + which
    out, node = [], u32(end + 4) if in_ram(end) else 0
    while node != end:
        if not in_ram(node) or len(out) >= 32:      # changed while we read it, or not a list
            return []
        out.append(u32(node + 8))
        node = u32(node + 4)
    return out


def screen(d):
    """What the player has in front of them (SCREENS): "free" when Rallen can walk; "mode N" for one not known
    yet; None when it can't be read right now."""
    if stage_state(d)[0] != 4:           # the planet menu unloads the area while it is open
        return "planets" if planet_menu(d) else "credits" if 36 in modes(d) else "loading"
    active = [m for m in modes(d) if m != 4]
    return SCREENS.get(active[-1], f"mode {active[-1]}") if active else None


def event_list(d):
    """(server address, buffer, [events waiting], capacity) of the mode server's held event list."""
    server = struct.unpack(">I", d.read(MODE_SERVER_PTR, 4))[0]
    buf, count, cap = struct.unpack(">3I", d.read(server + 0x60, 12))
    if not 0x80000000 <= buf < 0x81800000 or count > cap:
        return server, buf, [], 0
    return server, buf, list(struct.unpack(f">{count}I", d.read(buf, 4 * count))) if count else [], cap


def drop_event(d):
    """Take our area-change event out of the held list, keeping any other event. True if it was there."""
    server, buf, events, _ = event_list(d)
    if EVENT_AREA_CHANGE not in events:
        return False
    events.remove(EVENT_AREA_CHANGE)
    if events:
        d.write(buf, struct.pack(f">{len(events)}I", *events))
    d.write(server + 0x64, struct.pack(">I", len(events)))
    return True


def warp_free(d):
    """True if nothing else waits in that list, so that ask_warp() can use it."""
    _, _, events, cap = event_list(d)
    return not events and cap > 0


def ask_warp(d, target, entrance):
    """Ask the game to load an area (docs/game/area-warp.md). It does so at the next chance, or not at all: the caller
    looks whether the event is taken, and takes it back with drop_event() if not."""
    server, buf, _, _ = event_list(d)
    d.write(STAGE_PENDING, struct.pack(">2i", target, entrance))
    d.write(buf, struct.pack(">I", EVENT_AREA_CHANGE))
    d.write(server + 0x64, struct.pack(">I", 1))


def in_fight(d):
    """True while a fight is on (as the game itself asks, 0x800A00BC)."""
    party = struct.unpack(">I", d.read(PARTY_PTR, 4))[0]
    return struct.unpack(">I", d.read(party + PARTY_FIGHT, 4))[0] != 0


def held_still(d):
    """True while a menu, a box, a dig or a scene keeps the player from acting (Play_Stop, until Play_Release)."""
    server = struct.unpack(">I", d.read(PLAYER_SERVER_PTR, 4))[0]
    return any(d.read(server + at, 1) != b"\0" for at in PLAYER_LOCKS)


def status(d, record):
    """(effect, timer) of a character's status record."""
    return struct.unpack(">2I", d.read(record + STATUS_EFFECT, 8))


def item_count(row):
    """Usual address (see save_at) of the count of an ItemTable row in the inventory."""
    return INVENTORY + INV_RECORD * (row - INV_FIRST_ROW)


def bit(flags, n):
    """Bit n of a flag set read from the save (lowest bit of the first byte first)."""
    return bool(flags[n // 8] >> n % 8 & 1)


def story(d):
    """(chapter, step), e.g. (7, 10)."""
    return tuple(read_save(d, STORY_CHAPTER, 2))


def loaded_stages(d, known=None, everywhere=False):
    """Names of the STAGE_*.STG the game has loaded, as a set: one name when it's clear.

    Area loads leave "List/Informations/STAGE_<name>.STG" paths in RAM, and older ones linger.
    The current area is usually the copy at 0x8140xxxx-0x814Fxxxx, so that one is preferred
    (`everywhere`: no preference). `known` (optional) limits the answer to real stage names.
    """
    ram = d.read(MEM1_BASE, MEM1_SIZE)
    found = [(MEM1_BASE + m.start(), m.group(1).decode())
             for m in re.finditer(rb"List/Informations/STAGE_([A-Z0-9_]+)\.STG", ram)]
    keep = (lambda n: n in known) if known else (lambda n: not n.startswith("E3_"))
    named = {n for a, n in found if 0x81400000 <= a < 0x81500000 and keep(n)}
    if len(named) != 1 or everywhere:
        named = {n for a, n in found if keep(n)}
    return named


def loaded_stage(d, known=None):
    """The loaded stage's name, or several joined by '/' when it's unclear, or '?'."""
    named = loaded_stages(d, known)
    room = bool(named) and all(n.startswith("VR_AREA") for n in named)       # the Lab's Incubator room leaves its name, sometimes only its own
    from randomizer.gamedata import area_stages
    stages, n = area_stages(), area(d)
    if named and 0 < n < len(stages):                                        # the area's number decides
        own = {stages[n][0].rsplit("/", 1)[-1].removeprefix("STAGE_").removesuffix(".STG")}
        if room or own <= named or own <= loaded_stages(d, known, True):     # a single name can be the last area's (Shard Pedestal room)
            named = own
    return "/".join(sorted(named)) or "?"


def player_actor(d):
    """Address of the played character's object (it moves: ask every time), or 0."""
    at = PARTY_PTR
    for off in PLAYER_STEPS:
        at = struct.unpack(">I", d.read(at, 4))[0]
        if not 0x80000000 <= at < 0x81800000 - 0x5000:
            return 0
        at += off
    at = struct.unpack(">I", d.read(at, 4))[0]
    return at if 0x80000000 <= at < 0x81800000 - 0x5000 else 0


def movement(d):
    """The number of the movement the played character is making, or 0."""
    actor = player_actor(d)
    return struct.unpack(">I", d.read(actor + ACTOR_MOVEMENT, 4))[0] if actor else 0


def enemies(d):
    """[(address of its actor, (x, y, z), health, full health)] of the enemies in play; one that can't be read is left out."""
    u32 = lambda a: struct.unpack(">I", d.read(a, 4))[0]
    ok = lambda a: MEM1_BASE <= a < MEM1_BASE + MEM1_SIZE - 0x8000
    party = u32(PARTY_PTR)
    if not ok(party):
        return []
    first, count = struct.unpack(">2I", d.read(party + PARTY_ENEMIES, 8))
    out = []
    for i in range(count if ok(first) and count <= 32 else 0):
        entity = u32(first + 4 * i)
        actor = u32(entity + 0x14) if ok(entity) else 0
        if not ok(actor):
            continue
        place, (now, full) = _floats(d, actor + ACTOR_POS[0], 3), _floats(d, actor + HEALTH, 2)
        if all(math.isfinite(v) and abs(v) < POS_LIMIT for v in place) and full > 0 and 0 <= now <= full:
            out.append((actor, place, now, full))
    return out


def creature_row(d, actor):
    """CreatureTable row of a character in play (enemy, Spectrobe, Rallen = 20): the first word of its record; 0 if it can't be read."""
    record = struct.unpack(">I", d.read(actor + ACTOR_RECORD, 4))[0]
    row = struct.unpack(">I", d.read(record, 4))[0] if MEM1_BASE <= record < MEM1_BASE + MEM1_SIZE - 4 else 0
    return row if row < 1000 else 0


def partner_row(d):
    """CreatureTable row of the Spectrobe that fights beside him now, or 0."""
    ok = lambda a: MEM1_BASE <= a < MEM1_BASE + MEM1_SIZE - 0x8000
    at = struct.unpack(">I", d.read(PARTY_PTR, 4))[0]
    for off in (PARTY_PARTNER, 0x14):
        if not ok(at):
            return 0
        at = struct.unpack(">I", d.read(at + off, 4))[0]
    return creature_row(d, at) if ok(at) else 0


def child_actor(d):
    """Address of the child Spectrobe's object (it moves: ask every time), or 0."""
    at = struct.unpack(">I", d.read(PARTY_PTR, 4))[0]
    for off in (0x78, 0x14, 0x14):
        if not 0x80000000 <= at < 0x81800000 - 0x8000:
            return 0
        at = struct.unpack(">I", d.read(at + off, 4))[0]
    return at if 0x80000000 <= at < 0x81800000 - 0x8000 else 0


def script_busy(d):
    """(state, busy byte +0x6E9, queue count, wait kind) of the area's script; scriptIdle (cond 0x1E)
    is state 0, or state 4 with all three 0 (and no busy fork, which this doesn't read)."""
    u32 = lambda a: struct.unpack(">I", d.read(a, 4))[0]
    state, scr = u32(STAGE_MGR), u32(STAGE_SCRIPT)
    if not scr:
        return state, 0, 0, 0
    return state, d.read(scr + 0x6E9, 1)[0], u32(scr + 0x54), u32(scr + 0x644)


def child_at_spot(d):
    """(child out, arrived, spot) of the child Spectrobe, or None with no party; childAtSpot(n)
    (cond 0x40) is out and arrived and spot == n. Arrived lasts ~2 frames: poll in a tight loop."""
    u32 = lambda a: struct.unpack(">I", d.read(a, 4))[0]
    party = u32(PARTY_PTR)
    if not MEM1_BASE <= party < MEM1_BASE + MEM1_SIZE:
        return None
    actor = u32(u32(u32(party + 0x78) + 0x14) + 0x14)
    b = d.read(actor + CHILD_SPOT + 0x30, 8)
    return d.read(actor + CHILD_OUT, 1)[0], b[0], struct.unpack(">i", b[4:])[0]


def gimmick_objects(d):
    """{id: address} of this area's switches, doors, lifts, totems and pedestals."""
    u32 = lambda a: struct.unpack(">I", d.read(a, 4))[0]
    ok = lambda a: MEM1_BASE <= a < MEM1_BASE + MEM1_SIZE - 0x200
    stage = u32(STAGE_SERVER_PTR)
    stage = u32(stage + 0x120) if ok(stage) else 0
    if not ok(stage):
        return {}
    first, count = struct.unpack(">2I", d.read(stage + GIMMICK_LIST, 8))
    objects = [u32(first + 4 * i) for i in range(min(count, 64) if ok(first) else 0)]
    return {u32(at + 0x18): at for at in objects if ok(at) and ok(u32(at))}


def totems(d):
    """({totem id: (x, y, z)}, {pedestal id: ((x, y, z), id of the totem on it or None)}) of this area."""
    u32 = lambda a: struct.unpack(">I", d.read(a, 4))[0]
    objects = gimmick_objects(d)
    ids = {at: i for i, at in objects.items()}
    where = lambda at: struct.unpack(">3f", d.read(at, 12))
    return ({i: where(at + 0x90) for i, at in objects.items() if u32(at) == TOTEM_VT},
            {i: (where(at + 0x120), ids.get(u32(at + 0x170))) for i, at in objects.items() if u32(at) == PEDESTAL_VT})


def gimmicks(d):
    """{id: state} of this area's switches, doors and lifts, as the script condition gimmickState==(id, row) sees them (state =
    the second number of that GimmickStateTable row). A floor switch: 1 while someone stands on it (a moment before the script says so)."""
    u32 = lambda a: struct.unpack(">I", d.read(a, 4))[0]
    out = {}
    for i, at in gimmick_objects(d).items():
        if u32(at) == FLOOR_SWITCH_VT:
            out[i] = int(u32(at + 0x108) == 3)
            continue
        method = u32(u32(at) + 0x3C)
        getter = u32(method) if MEM1_BASE <= method < MEM1_BASE + MEM1_SIZE else 0
        if getter >> 16 == 0x8063:                               # lwz r3,off(r3): the state is a field of the object
            out[i] = u32(at + (getter & 0xFFFF))
    return out


def pointer_marks(d, player=0):
    """[(kind, value), ...] in player n's Wii Remote pointer mark list (cond 0x34 pointerMarked(n)
    is a (2, n) entry), or None before the pointer manager exists."""
    u32 = lambda a: struct.unpack(">I", d.read(a, 4))[0]
    mgr = u32(POINTER_MGR_PTR)
    if not MEM1_BASE <= mgr < MEM1_BASE + MEM1_SIZE:
        return None
    ptr = mgr + 0x10 + player * 0x140
    arr, n = u32(ptr + 0x14), min(u32(ptr + 0x18), 6)
    return [struct.unpack(">iI", d.read(u32(arr + 4 * i), 8)) for i in range(n)]


def spectrobe_slots(d):
    """{slot: record index} of the filled Spectrobe slots (0-11 team, 12+ lab)."""
    return {i: v - 1 for i, v in enumerate(struct.unpack(">32I", read_save(d, SLOTS, 0x80))) if v}


def _vtable_hits(ram, vt):
    """Addresses of 4-aligned words equal to vt in a MEM1 copy (object starts, for a vtable)."""
    pat, out, i = struct.pack(">I", vt), [], ram.find(struct.pack(">I", vt))
    while i >= 0:
        if i % 4 == 0:
            out.append(MEM1_BASE + i)
        i = ram.find(pat, i + 1)
    return out


def awaken_screen(d):
    """(screen address, state, number of the note to play, [0 = remote, 1 = Nunchuk, ...]) of the Lab's song that awakens
    a fossil, or None. State 11 = your turn; 9, 15 and 16 = before and between tries; 12 and up (but 15, 16) = awake."""
    ram = d.read(MEM1_BASE, MEM1_SIZE)
    for at in _vtable_hits(ram, AWAKEN_VT):
        o = at - MEM1_BASE
        state, = struct.unpack_from(">H", ram, o + 0xEC)
        now, = struct.unpack_from(">i", ram, o + 0x7070)         # -1 between tries
        notes = [k for k in struct.unpack_from(">20i", ram, o + 0x7024)[::2] if k in (0, 1)]
        if 0 < state <= 0x17 and -1 <= now <= 10:
            return at, state, now, notes
    return None


def planet_menu(d):
    """(name, address, highlighted PLANET_ROWS row or -1, 7) of the ship's planet menu, or None while it is closed."""
    u32 = lambda a: struct.unpack(">I", d.read(a, 4))[0]
    in_ram = lambda a: MEM1_BASE <= a < MEM1_BASE + MEM1_SIZE - 0x44
    obj = u32(PLANET_MENU_PTR)
    if not in_ram(obj) or u32(obj) != PLANET_MENU_VT or not d.read(obj + 8, 1)[0] or not in_ram(menu := u32(obj + 0x10)):
        return None
    n = u32(menu + PLANET_MENU_HIGHLIGHT)
    row = PLANET_MENU_ROWS[n] if n < len(PLANET_MENU_ROWS) else -1
    return f"planet menu ({PLANET_ROWS[row] if row >= 0 else 'no planet yet'})", menu, row, len(PLANET_ROWS)


def planet_choice(d):
    """(state, highlighted PLANET_ROWS row or -1, {rows that can be picked}, 0 = Yes / 1 = No) of the open planet menu, or None."""
    menu = planet_menu(d)
    if not menu:
        return None
    word = lambda at: struct.unpack(">I", d.read(menu[1] + at, 4))[0]
    ready = {row for n, row in enumerate(PLANET_MENU_ROWS) if word(PLANET_MENU_OPEN) >> n & 1}
    return word(PLANET_MENU_STATE), menu[2], ready, word(PLANET_MENU_ANSWER)


def open_planets(d):
    """{PLANET_ROWS rows} the save has open: bit 0 set and bit 1 not, as the planet menu itself checks."""
    return {row for row, b in enumerate(read_save(d, PLANET_FLAGS, len(PLANET_ROWS))) if b & 3 == 1}


def menus(d):
    """[(name, screen address, selected option, option count), ...] for the known menu screens
    that exist now (MENU_SCREENS, found by vtable; planet_menu). Empty when no known menu is open."""
    ram = d.read(MEM1_BASE, MEM1_SIZE)
    u32 = lambda a: struct.unpack(">I", ram[a - MEM1_BASE:a - MEM1_BASE + 4])[0]
    out = []
    for vt, (name, sel) in MENU_SCREENS.items():
        for obj in _vtable_hits(ram, vt):
            if u32(obj + sel) == SELECT_LIST_VT:        # a real screen, not a stray copy
                out.append((name, obj, u32(obj + sel + SELECT_INDEX), u32(obj + sel + SELECT_COUNT)))
    return out + [m for m in [planet_menu(d)] if m]


def select_lists(d):
    """[(address, selected option, option count), ...] of every selection list in RAM (any menu,
    known or not; old lists of closed menus can linger). Count is 1-64 to skip stray words."""
    ram = d.read(MEM1_BASE, MEM1_SIZE)
    u32 = lambda a: struct.unpack(">I", ram[a - MEM1_BASE:a - MEM1_BASE + 4])[0]
    return [(a, u32(a + SELECT_INDEX), u32(a + SELECT_COUNT)) for a in _vtable_hits(ram, SELECT_LIST_VT)
            if 0 < u32(a + SELECT_COUNT) <= 64]


def talk_records(d):
    """{partner h: talk record address} from the TalkServer's map (empty on the title screen)."""
    u32 = lambda a: struct.unpack(">I", d.read(a, 4))[0]
    header = u32(TALK_SERVER_PTR) + 8
    out, todo, seen = {}, [u32(header)], {header}     # header +0 = root node (0 when empty)
    while todo:
        node = todo.pop()
        if not MEM1_BASE <= node < MEM1_BASE + MEM1_SIZE or node in seen:
            continue
        seen.add(node)
        left, right, _, h, rec = struct.unpack(">5I", d.read(node, 20))
        out[h] = rec
        todo += [left, right]
    return out


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):   # --help prints the header at the top of this file
        print(__doc__)
        sys.exit()
    d = connect()
    if sys.argv[1:] == ["menus"]:
        for name, obj, idx, n in menus(d):
            print(f"{name} at {obj:08X}: option {idx} of {n} selected")
        print("selection lists (address, selected, count):",
              ", ".join(f"{a:08X} {i}/{n}" for a, i, n in select_lists(d)) or "none")
        sys.exit()
    x, y, z = position(d)          # prints a note if there is none
    ch, st = story(d)
    print(f"area {area(d)} ({loaded_stage(d)}), story {ch}.{st}, Rallen at ({x:.1f}, {y:.1f}, {z:.1f}) "
          f"facing {facing(d):.0f}°, camera looking {camera_heading(d):.0f}°")
