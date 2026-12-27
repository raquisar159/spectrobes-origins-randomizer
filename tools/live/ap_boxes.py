"""Item boxes for received items: shows the game's own "Obtained: ..." box for what another player found (library).

What it does:
  Boxes(watcher).add(rows) puts boxes in line; look(now) opens the next one once the player is free: walking about, with no
  talk, box, menu, scene, load or fight on. One at a time, with a pause in between, and at most MOST waiting.
  A box is only for show: the item is in the save already (ap_game.Giver), so losing one loses nothing.

How to run:
  Nothing to run on its own: from live.ap_boxes import Boxes

Notes:
  apworld.py copies this file into the Archipelago world: only Python's own modules, game_ram.py, ap_game.py, ap_traps.py.
  Which items have a box: received_items.boxes(). Doc: docs/archipelago/archipelago-world.md, "The client".

Details
  Every build with items of other players has a list of boxes that wait their turn (randomizer/itemboxes.py); the game
  opens the first one by itself in the next frame. We write into it, only while it is empty, so no code of ours is needed.
  The number we write is not just the ItemTable row: a script may be waiting for the box of that very row to close
  (itemDialogClosed), and ours would set it off. As in an owner box (randomizer/owner_boxes.py), the upper 24 bits say
  where the box's text starts. We point them at the item's usual name: the box looks the same, but no script knows its number.
"""
import struct

if __package__:
    from . import game_ram as ram
    from .ap_traps import FIELD, Traps
else:
    from live import game_ram as ram
    from live.ap_traps import FIELD, Traps


def has_list(mem):
    """False for a build without the list of 32-bit numbers: one with no other player's item in it."""
    return struct.unpack(">I", mem.read(ram.BOX_LIST + ram.BOX_LIST_SIZE, 4))[0] == ram.BOX_CODE


def box_number(mem, row):
    """The number that opens the box of this ItemTable row, or None if its name can't be found or is empty
    (a pass in a build without its option: the box would show the last box's picture and no name)."""
    u32 = lambda at: struct.unpack(">I", mem.read(at, 4))[0]
    table, rows = struct.unpack(">2I", mem.read(ram.ITEM_TABLE_PTR, 8))
    if not 0 < row < min(rows, 256):
        return None
    name = u32(table + row * ram.ITEM_ROW_SIZE)
    if not 0 < name <= u32(ram.TEXT_COUNT):
        return None
    start = u32(u32(ram.TEXT_INDEX_PTR) + 4 * (name - 1))
    if not 0 < start < min(u32(ram.TEXT_SIZE), 1 << 24) or mem.read(u32(ram.TEXTS_PTR) + start, 1) == b"\0":
        return None
    return start << 8 | row


class Boxes:
    """The boxes still to be shown. watcher: ap_game.Watcher, for the memory and "is it this seed's own save"."""
    STILL, GAP, MOST = 0.5, 2.0, 5      # seconds the player must have been free: at first, after a box; most in line

    def __init__(self, watcher):
        self.watcher = watcher
        self.waiting = []               # ItemTable rows
        self.since, self.need = None, self.STILL    # free since when; for how long he must have been

    @property
    def busy(self):
        """Something waits: look about ten times a second."""
        return bool(self.waiting)

    def add(self, rows):
        """Put these in line. Returns those that found no room."""
        room = max(0, self.MOST - len(self.waiting))
        self.waiting += rows[:room]
        return rows[room:]

    def look(self, now):
        """now: seconds, any clock. Returns the row whose box was opened now, or None."""
        if not self.waiting:
            return None
        mem = self.watcher.mem
        try:
            if mem is None or not self.watcher.deaths.ours(mem):    # closed, or another save
                self.waiting, self.since = [], None
                return None
            if not self.free(mem):
                self.since = None
                return None
            if self.since is None:
                self.since = now
            if now - self.since < self.need:
                return None
            row = self.waiting.pop(0)
            self.since, self.need = None, self.GAP if self.waiting else self.STILL
            number = box_number(mem, row)
            if number is None:
                return None
            mem.write(ram.BOX_LIST, struct.pack(">I", number))
            return row
        except (OSError, struct.error, IndexError):
            self.since = None
            return None

    @staticmethod
    def free(mem):
        """May a box open now? Exploring, nothing else on or about to come, and nobody holds the player still."""
        modes = set(ram.modes(mem))
        if FIELD not in modes or modes - {4, FIELD} or not Traps.ready(mem, modes) or ram.in_fight(mem) \
                or not ram.warp_free(mem) or ram.held_still(mem):
            return False
        return has_list(mem) and not any(mem.read(ram.BOX_LIST, 4))
