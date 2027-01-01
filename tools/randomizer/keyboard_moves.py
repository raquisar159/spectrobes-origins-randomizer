"""Keyboard moves: keys do what swinging the Wii Remote and Nunchuk does (Go!, Come back!, dodge, shield, hammer, song).

What it does:
  Adds code to the game that takes four "moves" from a small mailbox in RAM as well as from the real movements. The
  settings window writes the mailbox while it is open (tools/live/key_helper.py). No Wii Remote button is pressed for it, and
  real swings keep working. Off unless the keyboard_moves option is on.

How to run (library, part of a build):
  randomize.py --keyboard-moves, or its tick box in the window; not run on its own.

Notes:
  What the game checks for each movement: docs/randomizer/button-controls.md.

  The mailbox is four big-endian words: +0 frames the keys still count for, +4 moves held, +8 moves held the frame before,
  +0xC moves pressed this frame. The helper writes the first two again and again. If it stops (window closed, or it crashed),
  +0 runs out within half a second and no key stays held. The moves are the game's own movement flags, so they are just added.
  Three places are changed:
  1. InputDaemon_Update, right after it wrote a player's movement flags: player 1 gets the flags of the moves too. RAISED counts
     as long as it is held, the others for the one frame they are pressed. DODGE becomes a Nunchuk flick the way the stick
     points (sideways with the stick at rest, which also pets a child close by).
  2. The excavation hammer (Hammer_ReadSwing): GO counts as the strongest swing, BACK as the weakest.
  3. The awakening song: GO is a blue note, BACK a pink one.
  The helper knows the patch is in the running game by the branch at UPDATE.
"""
import struct

from randomizer.asm import Asm, _d, addi, cmpwi, li, lis, lwz, stw
from randomizer.gamedata import HEAP_BLOCK_PATCH, HEAP_BLOCK_USERS, MEMORY_PATCHES

CODE = 0x8175A380                               # claimed in gamedata.HEAP_BLOCK_USERS
MAILBOX = CODE + 0x130
TIME, HELD, BEFORE, PRESSED = (MAILBOX + 4 * i for i in range(4))
GO, BACK, DODGE, RAISED, BOTH_SWUNG = 0x1, 0x4, 0x40, 0x2800, 0x1000    # the moves: remote up, remote left, a flick, both raised, both swung

UPDATE = 0x8017D82C                             # InputDaemon_Update: addi r29,r29,1 (r29 = player, r28 = the daemon)
HAMMER_KIND, HAMMER_FORCE = 0x8024AC28, 0x8024AC6C      # cmpwi r3,2 (2 = shaken); lfs f0,-20816(r2) (3.0), force in f1
SONG_BLUE, SONG_PINK = 0x8026DFD8, 0x8026E004   # cmpwi r3,2; bl NUNCHUK_STARTED
NUNCHUK_STARTED = 0x800A4398
FLAGS, HOLDER = 8 + 0x130, 8 + 0x134            # player 1's action map is at daemon + 8
STICK_X, STICK_Y = 0x6C + 0x24, 0x6C + 0x28     # of the controller, in the holder
STICK_MOVED = 0x3E99                            # upper half of 0.3 as a float
FLICK_FORWARD, FLICK_BACK, FLICK_LEFT, FLICK_RIGHT = 0x10, 0x20, 0x40, 0x80

BLR = 0x4E800020
HI, LO = (MAILBOX + 0x8000) >> 16, lambda address: address - ((MAILBOX + 0x8000) & 0xFFFF0000)
_andi = lambda ra, rs, v: _d(28, rs, ra, v)     # sets cr0
_andc = lambda ra, rs, rb: (31 << 26) | (rs << 21) | (ra << 16) | (rb << 11) | (60 << 1)
_or = lambda ra, rs, rb: (31 << 26) | (rs << 21) | (ra << 16) | (rb << 11) | (444 << 1)
_cmpw = lambda ra, rb: (31 << 26) | (ra << 16) | (rb << 11)
_abs = lambda ra, rs: (21 << 26) | (rs << 21) | (ra << 16) | (1 << 6) | (31 << 1)       # a float's bits without its sign
_lfs = lambda fd, d, ra: _d(48, fd, ra, d)


def code():
    """The machine code and {name: address} of its five entries. Each only uses registers its place in the game leaves free."""
    a = Asm(CODE)
    a.at("update")
    a(cmpwi(29, 0)); a.br("bne", "end")
    a(lis(12, HI), lwz(11, LO(TIME), 12), lwz(10, LO(HELD), 12), cmpwi(11, 0)); a.br("bgt", "fresh")
    a(li(10, 0), li(11, 1))                     # the helper is gone: nothing held, and the time stays 0
    a.at("fresh")
    a(addi(11, 11, -1), stw(11, LO(TIME), 12))
    a(lwz(9, LO(BEFORE), 12), stw(10, LO(BEFORE), 12), _andc(9, 10, 9), stw(9, LO(PRESSED), 12))
    a(_andi(8, 10, RAISED), _andi(0, 9, GO | BACK | BOTH_SWUNG), _or(8, 8, 0))      # r8 = flags to add, r9 = pressed
    a(_andi(0, 9, DODGE)); a.br("beq", "store")
    a(lwz(7, HOLDER, 28), lwz(6, STICK_X, 7), lwz(5, STICK_Y, 7), _abs(4, 6), _abs(3, 5))
    a(li(7, FLICK_LEFT), _cmpw(4, 3)); a.br("blt", "up or down")
    a(cmpwi(6, 0)); a.br("blt", "flick")
    a(li(7, FLICK_RIGHT)); a.br("b", "flick")
    a.at("up or down")
    a(lis(11, STICK_MOVED), _cmpw(3, 11)); a.br("blt", "flick")
    a(li(7, FLICK_FORWARD), cmpwi(5, 0)); a.br("bge", "flick")
    a(li(7, FLICK_BACK))
    a.at("flick")
    a(_or(8, 8, 7))
    a.at("store")
    a(lwz(7, FLAGS, 28), _or(7, 7, 8), stw(7, FLAGS, 28))
    a.at("end")
    a(addi(29, 29, 1), BLR)

    def pressed(name, moves):                   # r12 = the moves of `moves` pressed this frame, cr0 = none
        a.at(name)
        a(lis(12, HI), lwz(12, LO(PRESSED), 12), _andi(12, 12, moves))

    pressed("hammer kind", GO | BACK); a.br("beq", "kind"); a(li(3, 2)); a.at("kind")
    a(cmpwi(3, 2), BLR)
    pressed("hammer force", GO | BACK); a.br("beq", "force")
    a(_lfs(1, -20816, 2), cmpwi(12, BACK)); a.br("bne", "force")        # 3.0
    a(_lfs(1, -20812, 2))                                              # 2.0
    a.at("force")
    a(_lfs(0, -20816, 2), BLR)
    pressed("song blue", GO); a.br("beq", "blue"); a(li(3, 2)); a.at("blue")
    a(cmpwi(3, 2), BLR)
    pressed("song pink", BACK); a.br("beq", "pink"); a(li(3, 1), BLR); a.at("pink")
    a.br("b", NUNCHUK_STARTED)
    entries = {n: CODE + a.labels[n] for n in ("update", "hammer kind", "hammer force", "song blue", "song pink")}
    return a.bytes(), entries


def _branch(at, to):
    """The instruction `bl to`, for the place `at`."""
    return struct.pack(">I", 18 << 26 | to - at & 0x3FFFFFC | 1)


UPDATE_HOOK = _branch(UPDATE, CODE)             # what the helper looks for in the running game


def patches():
    out, entry = code()
    assert len(out) <= MAILBOX - CODE, "the code runs into its mailbox"
    assert PRESSED + 4 <= CODE + HEAP_BLOCK_USERS[CODE][0], "claim too small"
    places = {UPDATE: "update", HAMMER_KIND: "hammer kind", HAMMER_FORCE: "hammer force", SONG_BLUE: "song blue", SONG_PINK: "song pink"}
    return {**HEAP_BLOCK_PATCH, CODE: out, MAILBOX: bytes(16), **{at: _branch(at, entry[name]) for at, name in places.items()}}


def keyboard_moves(db, rng, log):
    """The keyboard_moves option. No randomness: a seed is the same with and without it."""
    MEMORY_PATCHES.update(patches())
    log.append("Keyboard moves: keys can do the swings while the randomizer's window is open")
