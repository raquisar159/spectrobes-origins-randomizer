"""The search team's bar with six frames, as long as the battle team's, on both team screens.

What it does:
  A library for team_slots.py (build option search_slots). The game's search bar has three frames, and in the pause menu
  a fourth for the riding Spectrobe. This makes it six in the Lab and in the pause menu: 1 2 3, the two extra slots, and
  the riding Spectrobe at the end.
    layouts()     {path under DATA: bytes}: the two layout archives with the new frames drawn in
    code()        (patches {RAM address: bytes}, {screen name: Place}): the screens' code, made to count to twelve frames

How to run (from the project folder; needs the game unpacked):
  python tools/randomizer/team_bar.py        self-check: builds both and prints how much room the tables take

Notes:
  English (US) layouts only. docs/randomizer/team-slots-longer-bar.md: how the screens work, what was tried in play.

Details
  Each screen is one object with its lists inside: animations (0x38 bytes each), panes (pointers), shut marks, and in the
  Lab the panes the pointer hits. A longer list doesn't fit in its old spot, so the object gets bigger, the lists move to its new
  end, and every instruction that names a place in them is changed (menu_option.py does the same for the pause menu).
  Frames are numbered 0-5 battle, 6-11 search (they were 6-8, and 9 in the pause menu for the riding Spectrobe).
  A new list is written as the old one's entries plus copies of the first search frame's under new names, so what each
  animation needs (file, start, looping) comes from the game's own tables, and "old number -> new number" from the same list.
  The tables: the old ones' room, and the code that copied them to the stack, which nothing needs any more. Nothing else is taken.
  The Lab's list of what lights up has -1 for "Back has no cross": the game then writes just before the animations, so
  there the list starts 64 bytes after the old end.
"""
import re
import struct
import sys
from dataclasses import dataclass
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer.asm import Asm, add, addi, cmplwi, cmpwi, li, lis, lwz, mr, slwi, stw
from randomizer.gamedata import OUT_FILES, dol_read, game_file
from randomizer.layout_edit import (PANE_KINDS, _pane_name, _section, _sections, brlyt_add_materials, brlyt_clone,
                                    brlyt_group_add, material_copy, pane_pos, pane_set_material, pane_set_pos, u8_replace)

ANIM, FRAMES = 0x38, 12
PANE_SET_VISIBLE = 0x800FD848
ARC_FILE, TEXTURE_SET, PICTURES_LOADED = 0x800E357C, 0x800FD460, 0x80265C64
RING_CAVE = 0x804DCCEC                          # claimed in gamedata.CODE_CAVES; the picture's code stands behind the ring's
RIDING_PICTURE, RIDING_FILE = 103, 0x805FCF6B   # the riding Spectrobe's picture in the Lab's window (free there) / "S034C.tpl"
NOP, BLR = 0x60000000, 0x4E800020
LAB, PAUSE = "the Lab's team screen", "the pause menu's team"


# --- the new lists, as (old number, new name or None) ---
def renumber(name, step):
    """The name of the frame `step` after this one: SPE_icn01_00 -> SPE_icn01_03, form_luster06_01 -> form_luster09_01."""
    pattern = r"(form_luster)(\d\d)(_\d\d)" if name.startswith("form_luster") else r"(.*?)(\d\d)(b?)"
    head, number, tail = re.fullmatch(pattern, name).groups()
    return f"{head}{int(number) + step:02}{tail}"


def frames(names, first, search, new, last=False, battle=6, skip=0):
    """One kind of pane for every frame. first: its old number for battle frame 0; search: how many search frames had one;
    new: how many to add; last: the last of the old ones is the riding Spectrobe's and stays last; skip: names left out."""
    kept = first + battle + search - last
    return ([(i, None) for i in range(first, kept)]
            + [(first + battle, renumber(names[first + battle], search + skip + i)) for i in range(new)] + [(kept, None)] * last)


def pick(*olds):
    return [(i, None) for i in olds]


def text(at):
    return dol_read(at, 40).split(b"\0")[0].decode("latin1")


def words(at, n):
    return struct.unpack(f">{n}I", dol_read(at, 4 * n))


class Room:
    """Free pieces of memory: put(data) copies data in the first one with room and gives its address."""
    def __init__(self, *pieces):
        self.pieces, self.out = [list(p) for p in pieces], {}

    def put(self, data, *pieces):
        data += bytes(-len(data) % 4)
        for p in [self.pieces[i] for i in pieces]:
            if p[0] + len(data) <= p[1]:
                at, p[0] = p[0], p[0] + len(data)
                self.out[at] = data
                return at
        raise SystemExit(f"team_bar: no room for {len(data)} bytes ({[e - s for s, e in self.pieces]} left)")


class Code:
    """Changes to the game's code; each one first checks what is there."""
    def __init__(self):
        self.out = {}

    def word(self, at, was, new):
        found = struct.unpack(">I", dol_read(at, 4))[0]
        if found != was or at in self.out:
            raise SystemExit(f"main.dol at {at:08X}: not the code expected ({found:08x}, not {was:08x})")
        self.out[at] = struct.pack(">I", new)

    def number(self, at, was, new):
        """The number in the lower half of an instruction."""
        found = struct.unpack(">I", dol_read(at, 4))[0]
        assert -0x8000 <= new < 0x8000, f"{at:08X}: {new}"
        self.word(at, found & 0xFFFF0000 | was & 0xFFFF, found & 0xFFFF0000 | new & 0xFFFF)

    def address(self, high, low, was, new):
        """An address made by lis + addi."""
        for at, half in ((high, lambda v: v + 0x8000 >> 16), (low, lambda v: v & 0xFFFF)):
            self.number(at, signed(half(was)), signed(half(new)))

    def replace(self, start, end, make):
        """The game's instructions from start to end give way to make(Asm); what is left over becomes a jump to end."""
        a = Asm(start)
        make(a)
        if start + 4 * len(a.prog) < end:
            a.br("b", end)
        data = a.bytes()
        assert start + len(data) <= end, f"{start:08X}: {len(data)} bytes, room for {end - start}"
        self.out[start] = data
        return start + len(data)


def signed(half):
    return half - 0x10000 if half & 0x8000 else half


def far(reg, at):
    """Two instructions that put an address in a register, in the form a lower half read as signed needs."""
    return [lis(reg, at + 0x8000 >> 16), addi(reg, reg, signed(at & 0xFFFF))]


# --- the code ---
@dataclass(frozen=True)
class Place:
    """Where a screen's lists are now (offsets in its object), for team_slots.py."""
    panes: tuple            # per frame: Spectrobe, form, shine (the pause menu has two of those)
    marks: int


class Lists:
    """The animations and panes of one screen: old and new numbers, and where they are in its object."""
    def __init__(self, anims, panes, old_anims, old_panes, at, gap=0):
        self.anims, self.panes, self.old_anims, self.old_panes = anims, panes, old_anims, old_panes
        self.anims_at = at + gap
        self.panes_at = self.anims_at + ANIM * len(anims)
        self.marks_at = self.panes_at + 4 * len(panes) + 4     # the game also looks at the mark before the first: always clear
        self.end = self.marks_at + FRAMES
        self.new_anim = {old: i for i, (old, name) in enumerate(anims) if name is None}
        self.new_pane = {old: i for i, (old, name) in enumerate(panes) if name is None}

    def move(self, code, bases, single, panes):
        """Changes every instruction that names a place in the two lists."""
        for at in bases:
            code.number(at, self.old_anims, self.anims_at)
        for at, old in single:
            code.number(at, self.old_anims + ANIM * old, self.anims_at + ANIM * self.new_anim[old])
        for at, old in panes:
            code.number(at, self.old_panes + 4 * old, self.pane(old))

    def pane(self, old):
        return self.panes_at + 4 * self.new_pane[old]


def tables(room, lists, anim_names, pane_names, files, flags, starts, *pieces):
    """The new lists as bytes: (animation names, pane names, file numbers, settings per file); the new names themselves go in
    the room's pieces. files, flags, starts: the game's own, one per old animation."""
    strings = {}

    def pointers(entries, old):
        for _, name in entries:
            if name and name not in strings:
                strings[name] = room.put(name.encode() + b"\0", *pieces)
        return struct.pack(f">{len(entries)}I", *(strings[name] if name else old[i] for i, name in entries))
    settings = {}
    for old, _ in lists.anims:
        value = settings.setdefault(files[old], (starts[old], flags[old]))
        assert value == (starts[old], flags[old]), "two settings for one animation file"
    per_file = b"".join(struct.pack(">IB11x", *settings[i]) for i in range(max(settings) + 1))
    return (pointers(lists.anims, anim_names), pointers(lists.panes, pane_names),
            bytes(files[old] for old, _ in lists.anims), per_file)


def ring_code(base):
    """Which frame shows the active child: r29 = its place in the save; back: r28 = 4 * frame, r29 = 1 (0 if it has none)."""
    a = Asm(base)
    a(cmplwi(29, 5), li(28, 0))
    a.br("ble", "ok")
    a(li(29, 0), BLR)
    a.at("ok")
    a(mr(28, 29), cmpwi(29, 3))
    a.br("blt", "go")
    a(addi(28, 29, -1))                         # places 4 and 5 are frames 4 and 5 (counted from 1)
    a.br("bne", "go")
    a(li(28, 5))                                # the riding Spectrobe's place is the last frame
    a.at("go")
    a(slwi(28, 28, 2), li(29, 1), BLR)
    return a.bytes()


def picture_code(base):
    """Jumped to from the loading of the Lab's pictures (r25 = the window, r26 = the archive): loads the riding Spectrobe's too."""
    a = Asm(base)
    a(lis(4, RIDING_FILE + 0x8000 >> 16), addi(4, 4, signed(RIDING_FILE & 0xFFFF)), mr(3, 26))
    a.br("bl", ARC_FILE)
    a(mr(4, 3), addi(3, 25, 28 * RIDING_PICTURE))
    a.br("bl", TEXTURE_SET)
    a(li(0, 102))                               # the instruction the jump replaced
    a.br("b", PICTURES_LOADED + 4)
    return a.bytes()


def rings(code, at, was, new):
    """The nine instructions that show the ring of the active child took its place for its frame; they ask ring_code now."""
    old, a = Asm(at), Asm(at)
    old(slwi(28, 29, 2))
    a.br("bl", RING_CAVE)
    for i in (0, 1):
        first = (li(4, 1), add(3, 31, 28))
        old(*(first if i == 0 else first[::-1]), lwz(3, was[i], 3))
        a(mr(4, 29), add(3, 31, 28), lwz(3, new[i], 3))
        for part in (old, a):
            part.br("bl", PANE_SET_VISIBLE)
    if dol_read(at, 36) != old.bytes():
        raise SystemExit(f"main.dol at {at:08X}: not the code expected")
    code.out[at] = a.bytes()


def lbzx(rd, ra, rb):
    return 31 << 26 | rd << 21 | ra << 16 | rb << 11 | 87 << 1


def lfsx(fd, ra, rb):
    return 31 << 26 | fd << 21 | ra << 16 | rb << 11 | 535 << 1


def lwzx(rd, ra, rb):
    return 31 << 26 | rd << 21 | ra << 16 | rb << 11 | 23 << 1


def mulli(rd, ra, v):
    return 7 << 26 | rd << 21 | ra << 16 | v


def stw_place(places):
    return struct.pack(f">{len(places)}i", *places)


def pause_lists():
    a, p = [text(x) for x in words(0x80661F1C, 86)], [text(x) for x in words(0x80662074, 77)]
    anims = [e for first in (0, 10, 20, 30, 40) for e in frames(a, first, 4, 2, True)]
    # 68: the picture of a fainted child, which has no riding Spectrobe but its names have (_03)
    anims += [e for first in (50, 59, 68, 77) for e in frames(a, first, 3, 2, skip=int(first == 68))]
    panes = frames(p, 0, 4, 2, True) + frames(p, 10, 3, 2) + frames(p, 19, 4, 2, True)
    for first in (29, 35):                      # numbers and rings: the battle team's together, then the search team's
        panes += pick(*range(first, first + 6))
    for first in (41, 45):
        panes += frames(p, first, 4, 2, True, 0)
    panes += frames(p, 49, 4, 2, True) + frames(p, 59, 3, 2) + frames(p, 68, 3, 2)
    return Lists(anims, panes, 456, 5708, 0x1A2C)


def pause(code):
    """The pause menu's screen. r31 = 0x80661258 while it is made, 0x805FC078 while it lights a frame up."""
    s = pause_lists()
    assert (len(s.anims), len(s.panes)) == (104, 93)
    room = Room((0x80661F1C, 0x806621A8), (0x805FCA10, 0x805FCD40), (0x803AA84C, 0x803AA9E8), (0x805FCD50, 0x805FCE18))
    anim_names, pane_names, files, per_file = tables(room, s, words(0x80661F1C, 86), words(0x80662074, 77), words(0x805FCA10, 86),
                                                     dol_read(0x805FCB68, 86), words(0x805FCBC0, 86), 3, 1)
    hits = anim_names[4 * 12:4 * 24]
    panes_at, hits_at = room.put(pane_names, 0), room.put(hits, 0)
    files_at, per_file_at = room.put(files, 0, 1), room.put(per_file, 0, 1)
    anims_at = room.put(anim_names, 1)
    places = room.put(stw_place((6, 7, 8, 9, 10, 11, 0, 1, 2, 4, 5, -1)), 1)
    count_up = room.put(struct.pack(">71I", *range(71)), 2)     # the lists of what lights up are all "frame + a fixed number"

    s.move(code, (0x803A9C68, 0x803A9A0C, 0x803AA644, 0x803AA6B8, 0x803AAA08, 0x803AAA1C, 0x803AAA44, 0x803AAA5C, 0x803AAA74, 0x803AAA94,
                  0x803AAEB8, 0x803AAED0, 0x803AAF38, 0x803AAF50),
           ((0x803A9FB0, 30), (0x803A9FBC, 0), (0x803A9FC8, 10), (0x803A9FD4, 30), (0x803A9FDC, 30)),
           ((0x803A9F88, 0), (0x803A9FE8, 49), (0x803AA784, 0), (0x803AA7A8, 29), (0x803AA7B8, 35), (0x803AAABC, 0), (0x803AAAE4, 0),
            (0x803AACF8, 0), (0x803AAD04, 10), (0x803AAD70, 0), (0x803AAD98, 10), (0x803AADA4, 0), (0x803AADB0, 10), (0x803AADCC, 9),
            (0x803AADE0, 9), (0x803AAE4C, 19), (0x803AAF90, 28), (0x803AB23C, 59), (0x803AB244, 68), (0x803AB26C, 0), (0x803AB2C4, 59),
            (0x803AB2F0, 59), (0x803AB2FC, 68), (0x803AB31C, 68)))
    code.word(0x803A9860, mr(3, 31), addi(3, 29, s.anims_at))
    for at, was, new in ((0x800FE89C, signed(0x83E8), signed(0x69BC + s.end)),                      # the screen's size
                         (0x803A9870, 86, 104), (0x803A9A18, 86, 104), (0x803A9CA4, 86, 104),
                         (0x803A98F0, 9, 4 + FRAMES), (0x803A9944, 6472, s.marks_at - 4),
                         (0x803A9D34, 10, 12), (0x803A9D40, 10, 12), (0x803A9D78, 10, 12), (0x803A9D90, 9, 11),     # what the pointer hits
                         (0x803A9F00, 4, 6), (0x803A9F14, 3, 5),                                    # the cursor's list
                         (0x803A9F84, 77, 93), (0x803AA670, 40, 48), (0x803AA6D8, 40, 48),
                         (0x803AA774, 29, 35), (0x803AA778, 116, 140), (0x803AA794, 49, 59),
                         (0x803AAAAC, 49, 59), (0x803AAAB0, 196, 236), (0x803AAACC, 59, 71),
                         (0x803AADC4, 9, 11), (0x803AAE5C, 10, 12), (0x803AAEDC, 9, 11), (0x803AAF60, 9, 11), (0x803AB330, 9, 11),
                         (0x803AAEA8, 68, 82), (0x803AAEC0, 77, 93), (0x803AAF28, 68, 82), (0x803AAF40, 77, 93)):
        code.number(at, was, new)
    for high, low in ((0x803AACC4, 0x803AACCC), (0x803AAEE4, 0x803AAEEC), (0x803AAFEC, 0x803AAFF4), (0x803AB224, 0x803AB22C)):
        code.address(high, low, 0x805FC330, places)
    code.number(0x803AAB0C, 696, places - 0x805FC078)
    code.number(0x803A9F54, 3612, panes_at - 0x80661258)
    code.word(0x803AA5D4, addi(0, 4, -6), li(0, 3))                     # A on the last frame: "ride" gets the place, not the frame
    code.word(0x803A8DAC, li(3, 3), li(3, 6))                           # the help line: battle Spectrobes from place 6 on, not 3
    # A on the others calls the child of the frame's place, not of its number
    was = (lwz(5, 4, 31), mr(3, 30), addi(4, 1, 12), addi(0, 5, -6), stw(0, 12, 1))
    a = Asm(0x803AA57C)
    a(mr(3, 31))
    a.br("bl", 0x803AAFD8)                                              # the place under the cursor
    a(stw(3, 12, 1), addi(4, 1, 12), mr(3, 30))
    for i, (old, new) in enumerate(zip(was, struct.unpack(">5I", a.bytes()))):
        code.word(0x803AA57C + 4 * i, old, new)

    # making the animations: the settings come per file, no longer per animation
    code.replace(0x803A9BCC, 0x803A9C44, lambda a: a(far(22, anims_at), far(23, files_at), far(24, per_file_at), addi(25, 24, 4)))
    for i, at in enumerate(range(0x803A9C44, 0x803A9C54, 4)):
        code.word(at, (addi(22, 31, 3268), addi(23, 1, 812), addi(24, 1, 468), addi(25, 1, 80))[i], NOP)
    code.word(0x803A9C60, lwzx(0, 23, 26), lbzx(0, 23, 20))
    code.word(0x803A9C74, 0x88F90000, lbzx(7, 25, 0))
    code.word(0x803A9C7C, lfsx(1, 24, 26), lfsx(1, 24, 0))
    code.word(0x803A9CA8, addi(25, 25, 1), NOP)
    code.replace(0x803A9D08, 0x803A9D30, lambda a: None)
    for at in (0x803A9D74, 0x803A9D8C):
        code.word(at, addi(5, 1, 40), addi(5, 31, hits_at - 0x80661258))

    a = Asm(0x803AA828)                         # lighting a frame up: r3 = the screen; the five lists by frame
    a(lwz(5, 4, 3), far(18, count_up), addi(28, 18, 4 * 12), addi(27, 18, 4 * 24), addi(4, 18, 4 * 36), addi(26, 18, 4 * 59), mr(6, 5))
    a.br("b", 0x803AA9E8)
    code.out[0x803AA828] = a.bytes()
    assert len(a.bytes()) <= 0x24

    def crosses(a):                             # the search team can't be called here: a cross on every frame but the last
        a(li(27, 29))
        a.at("next")
        a(slwi(0, 27, 2), add(3, 31, 0), li(4, 1), lwz(3, s.panes_at, 3))
        a.br("bl", PANE_SET_VISIBLE)
        a(addi(27, 27, 1), cmplwi(27, 34))
        a.br("blt", "next")
    code.replace(0x803AAE74, 0x803AAEA4, crosses)
    rings(code, 0x803AA7C0, (5872, 5888), (s.pane(41), s.pane(45)))
    code.out |= room.out
    return room, Place((s.pane(0), s.pane(10), s.pane(59), s.pane(68)), s.marks_at)


def lab_lists():
    a, p = [text(x) for x in words(0x80650AC4, 72)], [text(x) for x in words(0x80650C14, 68)]
    anims = pick(*range(9)) + [e for first in range(9, 72, 9) for e in frames(a, first, 3, 3)]
    panes = pick(0) + [e for first in (1, 10, 19) for e in frames(p, first, 3, 3)]
    for first in (28, 34):
        panes += pick(*range(first, first + 6))
    for first in (40, 43):
        panes += frames(p, first, 3, 3, battle=0)
    panes += frames(p, 46, 3, 3) + pick(55, 56, 57) + frames(p, 58, 3, 3) + pick(67)
    return Lists(anims, panes, 744, 5356, 0x19EC, 64)


def lab(code):
    """The Lab's screen. r31 = 0x805EA6C0 and r30 = 0x80650A88 while it is made, r31 the same while it lights a frame up."""
    s = lab_lists()
    assert (len(s.anims), len(s.panes)) == (93, 89)
    room = Room((0x80650AC4, 0x80650D24), (0x805EADA0, 0x805EAF50), (0x802A0F44, 0x802A1120), (0x805EAFC4, 0x805EB09C),
                (0x802A1290, 0x802A13E0))
    anim_names, pane_names, files, per_file = tables(room, s, words(0x80650AC4, 72), words(0x80650C14, 68), dol_read(0x805EADA0, 72),
                                                     dol_read(0x805EADE8, 72), words(0x805EAE30, 72), 4, 3)
    hits = struct.pack(">3I", *words(0x80650BE4, 3)) + anim_names[4 * 21:4 * 33]
    panes_at, hits_at = room.put(pane_names, 0), room.put(hits, 0)
    files_at = room.put(files, 0)
    per_file_at = room.put(per_file, 0)
    anims_at = room.put(anim_names, 1)
    places = room.put(stw_place((6, 7, 8, 9, 10, 11, 0, 1, 2, 4, 5, -1)), 3)      # -1: the riding Spectrobe is only shown
    hit_list = room.put(hits[:4] + hits[4 * 9:], 3)
    rows = []                                   # what lights up: cursor, picture, pointer's pane, cross, the cursor's pane
    for two in ((7, 8), (1, 2), (4, 5), (-1, -1), (s.new_pane[56], s.new_pane[57])):       # state 0: the two team buttons
        rows += [*two, 0, 0, 0, 0, 0]
    for frame in (6, 0):                        # state 1 = the search team, 2 = the battle team; [Back, six frames]
        for back, first in ((6, 45), (0, 9), (3, 21), (-1, 33)):
            rows += [back] + [first + frame + i for i in range(6)]
        rows += [s.new_pane[55]] + [s.new_pane[46] + frame + i for i in range(6)]
    rows_at = room.put(struct.pack(">105i", *rows), 2)

    s.move(code, (0x8029FBEC, 0x8029F980, 0x802A0C64, 0x802A0D78, 0x802A1194, 0x802A11B4, 0x802A11D4, 0x802A11F8, 0x802A121C, 0x802A1240,
                  0x802A1260, 0x802A1408, 0x802A1428, 0x802A1448, 0x802A146C, 0x802A1490, 0x802A14B4, 0x802A14E0, 0x802A1500), (),
           ((0x8029FFE0, 0), (0x802A002C, 0), (0x802A0CC0, 0), (0x802A0CE4, 0), (0x802A0D04, 67), (0x802A0D20, 0), (0x802A0E44, 0),
            (0x802A0E68, 28), (0x802A0E78, 34), (0x802A0EB4, 0), (0x802A1284, 0), (0x802A1524, 0), (0x802A1618, 0), (0x802A163C, 0),
            (0x802A165C, 67), (0x802A1B9C, 1), (0x802A1BA8, 10), (0x802A1C28, 1), (0x802A1C50, 10), (0x802A1C5C, 1), (0x802A1C68, 10),
            (0x802A1D1C, 19), (0x802A2254, 58), (0x802A2268, 1), (0x802A22C0, 58), (0x802A22E8, 58)))
    code.word(0x8029F754, mr(3, 30), addi(3, 31, s.anims_at))
    hits_end = s.end + 4 * 15
    for at, was, new in ((0x800FE9B8, -26352, signed(0x7F24 + hits_end)),                           # the screen's size
                         (0x8029F764, 72, 93), (0x8029F98C, 72, 93), (0x8029FC28, 72, 93),
                         (0x8029F804, 9, 4 + FRAMES), (0x8029F85C, 6084, s.marks_at - 4),
                         (0x802A0620, 6084, s.marks_at), (0x802A0654, 6084, s.marks_at), (0x802A06D0, 6084, s.marks_at),
                         (0x802A1E70, 6084, s.marks_at),
                         (0x8029FC6C, 12, 15), (0x8029FC70, 4776, s.end),                           # what the pointer hits
                         (0x8029FD54, 4, 7), (0x8029FDAC, 3, 6), (0x802A16F0, 4, 7), (0x802A175C, 3, 6),
                         (0x8029FFDC, 68, 89), (0x802A0C90, 45, 57), (0x802A0D98, 45, 57),
                         (0x802A0D10, 46, 61), (0x802A0D14, 184, 244), (0x802A0D30, 58, 76),
                         (0x802A0E34, 28, 37), (0x802A0E38, 112, 148), (0x802A0E54, 46, 61),
                         (0x802A0EA4, 46, 61), (0x802A0EA8, 184, 244), (0x802A0EC4, 58, 76),
                         (0x802A1A6C, 6, 0),                                                        # the name tag: where the battle team's is
                         (0x802A1C7C, 9, FRAMES), (0x802A1D2C, 9, FRAMES), (0x802A22FC, 9, FRAMES)):
        code.number(at, was, new)
    for high, low in ((0x802A0718, 0x802A0720), (0x802A080C, 0x802A0814), (0x802A1B74, 0x802A1B7C), (0x802A1E1C, 0x802A1E24), (0x802A1EBC, 0x802A1EC4),
                      (0x802A1F30, 0x802A1F38), (0x802A2008, 0x802A2010),
                      (0x802A223C, 0x802A2244)):
        code.address(high, low, 0x805EAD78, places)
    code.number(0x802A157C, 1720, places - 0x805EA6C0)
    code.number(0x8029FFAC, 396, panes_at - 0x80650A88)
    code.number(0x8029FC3C, 348, hits_at - 0x80650A88)
    code.word(0x8029FD50, addi(5, 1, 116), addi(5, 31, hit_list - 0x805EA6C0))
    code.word(0x8029FDA8, addi(5, 1, 120), addi(5, 31, hit_list + 4 - 0x805EA6C0))

    code.replace(0x8029FB50, 0x8029FBC8, lambda a: a(far(21, anims_at), far(23, files_at), far(22, per_file_at), addi(24, 22, 4)))
    for i, at in enumerate(range(0x8029FBC8, 0x8029FBD8, 4)):
        code.word(at, (addi(21, 30, 60), addi(22, 1, 616), addi(23, 1, 244), addi(24, 1, 172))[i], NOP)
    code.word(0x8029FBF8, 0x88F80000, lbzx(7, 24, 0))
    code.word(0x8029FC00, lfsx(1, 22, 25), lfsx(1, 22, 0))
    code.word(0x8029FC2C, addi(24, 24, 1), NOP)

    # lighting a frame up: r16-r20 = the five lists of the row the cursor is on
    a = Asm(0x802A0F10)
    a(lwz(0, 4, 3), mulli(0, 0, 140), far(16, rows_at), add(16, 16, 0))
    a(addi(17, 16, 28), addi(18, 16, 56), addi(19, 16, 84), addi(20, 16, 112))
    a.br("b", 0x802A1120)
    code.out[0x802A0F10] = a.bytes()
    assert len(a.bytes()) <= 0x34
    for at, reg, was, new in ((0x802A1180, 15, 24, 16), (0x802A1228, 15, 24, 16), (0x802A11E0, 3, 40, 17), (0x802A1204, 3, 32, 18),
                              (0x802A126C, 3, 16, 20), (0x802A13F4, 15, 156, 16), (0x802A14C0, 15, 156, 16), (0x802A1454, 3, 240, 17),
                              (0x802A1478, 3, 212, 18), (0x802A149C, 3, 184, 19), (0x802A150C, 3, 128, 20)):
        code.word(at, addi(reg, 1, was), mr(reg, new))
    code.word(0x802A114C, 0x41820000 | 0x802A1290 - 0x802A114C, 0x41820000 | 0x802A13E0 - 0x802A114C)  # the search team: as the battle team
    for at, to in ((0x802080A8, 0x802080B8), (0x80208100, 0x80208110)):         # the picked-up child: the battle team's positions
        code.out[at] = one("b", at, to)
    rings(code, 0x802A0E80, (5516, 5528), (s.pane(40), s.pane(43)))
    code.out |= room.out
    return room, Place((s.pane(1), s.pane(10), s.pane(58)), s.marks_at)


def one(kind, at, to):
    a = Asm(at)
    a.br(kind, to)
    return a.bytes()


# --- the layouts ---
def with_children(brlyt, pane):
    """The names of a pane and every pane under it."""
    names, depth = [], None
    for o, kind, _ in _sections(brlyt):
        if depth is None:
            if kind in PANE_KINDS and _pane_name(brlyt, o) == pane:
                names, depth = [pane], 0
            continue
        depth += {b"pas1": 1, b"pae1": -1}.get(kind, 0)
        if depth <= 0 and kind != b"pae1":
            break
        if kind in PANE_KINDS:
            names.append(_pane_name(brlyt, o))
        elif kind == b"pae1" and depth <= 0:
            break
    return names


def groups_of(brlyt, pane):
    """The names of the groups a pane is in (the AS_ groups share an animation)."""
    out = []
    for o, kind, _ in _sections(brlyt):
        if kind == b"grp1":
            count = struct.unpack(">H", brlyt[o + 0x18:o + 0x1A])[0]
            if pane in [brlyt[o + 0x1C + 16 * i:o + 0x2C + 16 * i].split(b"\0")[0].decode("latin1") for i in range(count)]:
                out.append(brlyt[o + 8:o + 0x18].split(b"\0")[0].decode("latin1"))
    return out


def copy_frame(brlyt, source, new):
    """One more pane like `source` (with what is under it), in the same groups. new: its name."""
    step = int(re.findall(r"\d\d", new)[-1 if "luster" not in new else 0]) - int(re.findall(r"\d\d", source)[-1 if "luster" not in source else 0])
    names = {n: renumber(n, step) for n in with_children(brlyt, source)}
    assert names[source] == new, (source, new, names)
    brlyt = brlyt_clone(brlyt, source, names)
    for old, name in names.items():
        for group in groups_of(brlyt, old):
            brlyt = brlyt_group_add(brlyt, group, [name])
    return brlyt


def put_like(brlyt, pane, model, size=False):
    """Moves a search pane to the x of the battle team's `model` (their parents stand at the same x); size: its width too,
    and which edge or middle of it the x is for (byte 9)."""
    (x, _), (_, y) = pane_pos(brlyt, model), pane_pos(brlyt, pane)
    brlyt = pane_set_pos(brlyt, pane, (x, y))
    if size:
        at = {_pane_name(brlyt, o): o for o, kind, _ in _sections(brlyt) if kind in PANE_KINDS}
        out = bytearray(brlyt)
        out[at[pane] + 0x44:at[pane] + 0x48] = out[at[model] + 0x44:at[model] + 0x48]
        out[at[pane] + 9] = out[at[model] + 9]
        brlyt = bytes(out)
    return brlyt


SCREENS = {                                     # what is different about the two screens' layouts
    "LAYOUT/labo/hensei/us.arc": dict(frames=3, forms=3, last=None,
        rings=((("_10", "_11", "_12"), "_13 _14 _15"), (("_03", "_04", "_05"), "_16 _17 _18")), links="_06 _07", more_links="_19 _20 _21"),
    "LAYOUT/cosmo_menu/hensei/us.arc": dict(frames=4, forms=3, last=3,
        rings=((("_10", "_11", "_12", "_13"), "_16 _17"), (("_03", "_04", "_05", "_14"), "_18 _19")), links="_06 _07 _15", more_links="_20 _21"),
}
LINKS = "_09 _10 _12 _13 _14".split()           # the battle bar's short lines between its frames (_11 lies on _10)


def wide_layout(brlyt, textures, frames, forms, last, rings, links, more_links):
    """team_select.brlyt with six search frames, each where the battle team's frame above it is."""
    order = [n for n in range(6) if n != last] + [last] * (last is not None)       # the names' numbers, from left to right
    for kind, first, had in (("SPE_icn01_", 0, frames), ("sel_X01_", 0, frames), ("block_cur01_", 0, frames), ("hit_SPE_icn01_", 0, frames),
                             ("summon_icn01_", 1, frames), ("turn_num01_", 1, frames)):
        for n in range(had, 6):
            brlyt = copy_frame(brlyt, f"{kind}{first + n - 1:02}", f"{kind}{first + n:02}")
        for place, n in enumerate(order):
            brlyt = put_like(brlyt, f"{kind}{first + n:02}", f"{kind.replace('01_', '00_')}{first + place:02}")
    many = 6 - (last is not None)               # the riding Spectrobe's frame shows no form
    for n in range(forms, many):
        brlyt = copy_frame(brlyt, f"block01_form{n - 1:02}", f"block01_form{n:02}")
        brlyt = copy_frame(brlyt, f"form_luster{n + 5:02}_00", f"form_luster{n + 6:02}_00")
    for n in range(many):
        brlyt = put_like(brlyt, f"block01_form{n:02}", f"block00_form{n:02}")
        brlyt = put_like(brlyt, f"form_luster{n + 6:02}_00", f"form_luster{n:02}_00")
    for place, n in enumerate(order):           # the numbers 1 to 6
        for end in ("", "b"):
            pane, texture = f"turn_num01_{n + 1:02}{end}", textures.index(f"turn_num{place + 1:02}{end}.tpl")
            if n >= frames or n == last:
                source = f"turn_num01_01{end}"
                brlyt, at = brlyt_add_materials(brlyt, [material_copy(brlyt, source, f"turn_num_s{place + 1}{end}", texture)])
                brlyt = pane_set_material(brlyt, pane, at)
    bar = "team_sel_01"
    for (old, new), battle in zip(rings, (17, 3)):
        new = new.split()
        for name in reversed(new):
            brlyt = copy_piece(brlyt, bar + old[-1], bar + name)
        for i, name in enumerate([*old, *new]):
            brlyt = put_like(brlyt, bar + name, "team_sel_00_" + ("17 18 19 20 21 22" if battle == 17 else "03 04 05 06 07 08").split()[i])
    links = links.split()
    for name in more_links.split():
        brlyt = copy_piece(brlyt, bar + links[-1], bar + name)
    for name, model in zip(links + more_links.split(), LINKS):
        brlyt = put_like(brlyt, bar + name, "team_sel_00" + model)
    for name, model in (("_08", "_15"), ("_09", "_16")):
        brlyt = put_like(brlyt, bar + name, "team_sel_00" + model, size=True)
    if last is not None:
        x, y = pane_pos(brlyt, "block_fix")     # the riding Spectrobe's lock, beside its frame's old place
        brlyt = pane_set_pos(brlyt, "block_fix", (pane_pos(brlyt, "SPE_icn01_03")[0], y))
    return brlyt


def copy_piece(brlyt, source, new):
    """A copy of one background piece, right after it."""
    return brlyt_clone(brlyt, source, {source: new})


def layouts():
    """{path under DATA: the archive with the longer search bar}."""
    from research.layouts import u8_files
    out = {}
    for path, facts in SCREENS.items():
        arc = OUT_FILES.get(path) or game_file(path)
        name = "US/blyt/team_select.brlyt"
        brlyt = next(data for p, data in u8_files(arc) if p == name)
        out[path] = u8_replace(arc, {name: wide_layout(brlyt, texture_names(brlyt), **facts)})
    return out


def texture_names(brlyt):
    off, _ = _section(brlyt, b"txl1")
    count = struct.unpack(">H", brlyt[off + 8:off + 10])[0]
    at = [struct.unpack(">I", brlyt[off + 12 + 8 * i:off + 16 + 8 * i])[0] for i in range(count)]
    return [brlyt[off + 12 + a:].split(b"\0", 1)[0].decode("latin1") for a in at]


def code():
    """({RAM address: bytes}, {screen: Place}) for both screens."""
    c, places = Code(), {}
    places[LAB], places[PAUSE] = lab(c)[1], pause(c)[1]
    c.out[RING_CAVE] = ring_code(RING_CAVE)
    picture_at = RING_CAVE + len(c.out[RING_CAVE])
    c.out[picture_at] = picture_code(picture_at)
    c.word(PICTURES_LOADED, li(0, 102), struct.unpack(">I", one("b", PICTURES_LOADED, picture_at))[0])
    assert dol_read(RIDING_FILE, 10) == b"S034C.tpl\0"
    end = 0
    for at in sorted(c.out):
        assert at >= end, f"{at:08X}: written twice"
        end = at + len(c.out[at])
    return c.out, places


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(__doc__.split("\nDetails")[0])
        raise SystemExit(0)
    patches, found = code()
    print(f"code: {len(patches)} changes, {sum(map(len, patches.values()))} bytes")
    for make in (lab, pause):
        print(f"  {make.__name__}: room left in the old tables {[e - s for s, e in make(Code())[0].pieces]}")
    for screen, place in found.items():
        print(f"  {screen}: {place}")
    for path, data in layouts().items():
        print(f"{path}: {len(game_file(path))} -> {len(data)} bytes")
