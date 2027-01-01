"""The running game as an Archipelago client sees it: is it the right build and save, and what is done (library).

What it does:
  Watcher(room, flags, attach).poll() reads the game's RAM once and says what the client may do: nothing
  (and why, as a sentence for the player), or which checks are done and whether the game is finished.
  It never guesses: without the marks of this very seed and player it reports nothing.
  Also here: the marks themselves, so the build (randomizer/seed_mark.py) and the client can't disagree.

How to run:
  Nothing to run on its own: from live.ap_game import Room, Watcher, seed_mark

Notes:
  apworld.py copies this file, game_ram.py and dolphin_mem.py into the Archipelago world, so it may
  only import Python's own modules and those two. No Archipelago code here, so it
  also runs on simulated memory (RamImage). Doc: docs/archipelago/archipelago-world.md, "The client".

  The seed mark is 8 bytes made from the multiworld's name, the player's slot number and what the build
  depends on (world version, randomizer seed, options, doors). The build carries it (AP_BUILD), and starting a new
  game in that build puts it into the save (AP_SAVE). A save from any other game has another mark or none.
"""
import hashlib
import json
import re
import struct
import time
from pathlib import Path

if __package__:
    from . import game_ram as ram
else:
    from live import game_ram as ram

MAGIC = b"SOAP"                             # Spectrobes Origins, ArchiPelago
IN_AREA = 4                                 # stage state: an area is loaded
GAME_OVER, RETRY, RELOAD = 0x13, 0x25, 0x26 # the game over screen, and what its menu starts
PLAY_MODES = {5, 7, 8, 10}                  # modes of normal play (docs/game/area-warp.md); title and game over have none
FINISHED = (7, 9, 1)                        # story line 0 goes past this when the last boss is beaten (kb_boss)
LAST_CHAPTER, MOST_STEPS = 8, 100           # a story line beyond these isn't real
WAITING, DONE, FULL, REFUSED = 1, 0, 2, 3   # the letter's states (randomizer/received_items.py says what they mean)
ADD, CLEAN, NEXT = 1, 2, 3                  # its kinds of gives
GIVES_AT, GIVE_SIZE, MOST_GIVES = 24, 32, 5
MEND_AT, CAN_MEND = GIVES_AT + GIVE_SIZE * MOST_GIVES, 0x4D454E44   # the letter's flag word and bit; "MEND" after them
SAVE_PART = (ram.STORY_LINES, ram.TUTORIAL_BITS - ram.STORY_LINES)     # story lines, keys and talks


# ---- marks ----

def _hash(*parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True, separators=(",", ":")).encode()).digest()[:8]


def seed_mark(multiworld, slot, slot_data):
    """The 8 bytes that say "this seed, this player"; slot_data as the world's fill_slot_data made it."""
    built_from = {k: slot_data.get(k) for k in ("world_version", "seed", "options", "doors")}
    mark = _hash("save", multiworld, slot, built_from)
    return mark if any(mark) else b"\1" * 8         # never the empty mark of an ordinary save


def build_mark(multiworld, slot, slot_data):
    """The AP_BUILD_SIZE bytes a build carries."""
    return MAGIC + struct.pack(">I", slot) + _hash("multiworld", multiworld) + seed_mark(multiworld, slot, slot_data)


# ---- flags ----

def is_spot(name):
    """True for a random dig spot's location name ("WII_HASI KASEKI_01", "WII_HASI MIN_01", and in the
    Great Desert "MEN_SABAKU MIN001"); not for Lost Memo spots (KASEKI_M_01) and deposits (MIN_K_01)."""
    return re.match(r"(KASEKI|MIN)_?\d", name.partition(" ")[2]) is not None


def spot_flags(locations):
    """{location name: its number in the dig flags} for every random dig spot in the ID list."""
    return {name: n for n, name in enumerate(filter(is_spot, locations))}


def location_flags(known, locations):
    """{location ID: flag}: known = {name: flag} from check_flags.py, locations = {name: ID} of ids.json."""
    out = {locations[name]: tuple(flag) for name, flag in known.items()}
    out.update({locations[name]: ("dig", n) for name, n in spot_flags(locations).items()})
    return out


class Save:
    """The parts of the save data that hold flags, read at one moment."""

    def __init__(self, main, dig):
        self.main, self.dig = main, dig

    def line(self, n):
        return tuple(self.main[3 * n:3 * n + 3])

    def done(self, flag):
        kind, *n = flag
        if kind == "story":
            return self.line(n[0]) > tuple(n[1:])
        if kind == "dig":
            return ram.bit(self.dig, n[0])
        start = {"key": ram.KEY_BITS, "talk": ram.TALK_BITS}[kind] - SAVE_PART[0]
        return ram.bit(self.main[start:], n[0])

    @property
    def real(self):
        """False for something that can't be a game in progress."""
        chapter, section, step = self.line(0)
        return chapter <= LAST_CHAPTER and max(section, step) < MOST_STEPS and any(self.main)

    @property
    def mark(self):
        return self.dig[-8:]

    @property
    def finished(self):
        return self.line(0) > FINISHED


# ---- memory ----

class RamImage:
    """The game's memory as a file or in Python, to test without Dolphin. Same read/write as dolphin_mem.Dolphin."""

    def __init__(self, path=None):
        self.path = path and Path(path)
        self.data = None if path else bytearray(ram.MEM1_SIZE)

    def read(self, at, n):
        at -= ram.MEM1_BASE
        if self.path:
            with open(self.path, "rb") as f:
                f.seek(at)
                return f.read(n)
        return bytes(self.data[at:at + n])

    def write(self, at, data):
        at -= ram.MEM1_BASE
        if self.path:
            with open(self.path, "r+b") as f:
                f.seek(at)
                f.write(data)
        else:
            self.data[at:at + len(data)] = data


# ---- received items ----

def keep_order(known, listed, count):
    """The received items in the order to give them. known: that order so far; listed: what the server has for us now
    (both [[item name, location, finder]]); count: how many the save has.
    The server's list normally only grows. But one that stopped without saving gets the finds again when the players
    reconnect, in any order, and the save knows only how many items it has, not which. So the first `count` stay as
    they are, listed or not. Of the rest, only what the server lists counts: the same seed may be hosted anew."""
    new, order = list(listed), []
    for i, item in enumerate(known):
        if item in new:
            new.remove(item)
        elif i >= count:
            continue
        order.append(item)
    return order + new


class Giver:
    """Hands the game the items that came from the server, one letter at a time. The save's own counter says how
    many it has: after Retry, or with an older save, the same items are given again. `order` says which ones those are;
    the client keeps it over a restart (keep_order says why)."""
    AT_ONCE, PATIENCE = 20, 0.5     # items per look; seconds for the game to take a letter (it takes one frame)

    def __init__(self, room, gives, order=(), boxes=None):
        self.room, self.gives = room, gives     # gives: {item name: [[kind, numbers...]]}
        self.boxes = boxes or {}                # {item name: the row its item box shows, 0 = the rows it gives}; the others have none
        self.rows = {}                          # {place in order: ItemTable rows whose boxes go with that item}
        self.order = list(order)                # [[item name, location, finder]]
        self.late = None                        # (counter, name) of a letter the game hadn't taken when we stopped waiting
        self.last = 0                           # the counter after the last item given: order[last - 1] is that item

    def box_rows(self, mem, name):
        """The rows whose item boxes the player would see on finding this item now (asked before it is given)."""
        row = self.boxes.get(name)
        if row != 0:
            return [row] if row else []
        got = []
        for _, *rows in self.gives[name]:       # each gives the first of its rows not owned yet
            got += [r for r in rows if r not in got and not any(ram.read_save(mem, ram.item_count(r), 4))][:1]
        return got

    def state(self, mem):
        return struct.unpack(">I", mem.read(ram.LETTER, 4))[0]

    def counter(self, mem):
        """How many received items the save has, or None if it isn't (or no longer) this seed's."""
        count, mark = struct.unpack(">I8s", mem.read(ram.AP_SAVE, ram.AP_SAVE_SIZE))
        return count if mark == self.room.mark else None

    def write(self, mem, count, gives, flag=None):
        """flag: the number of a dig flag. Then these gives are the player's own find there (Mender)."""
        letter = struct.pack(">II", count, len(gives)) + bytes(GIVES_AT - 12)
        for give in gives:
            letter += struct.pack(">8I", *give, *[0] * (8 - len(give)))
        assert len(gives) <= MOST_GIVES and len(letter) + 4 <= MEND_AT
        mem.write(ram.LETTER + 4, letter)
        if can_mend(mem):
            word, bit = (0, 0) if flag is None else (ram.DIG_FLAGS + flag // 32 * 4, 1 << flag % 8 << 24 - flag // 8 % 4 * 8)
            mem.write(ram.LETTER + MEND_AT, struct.pack(">2I", word, bit))
        mem.write(ram.LETTER, struct.pack(">I", WAITING))       # last: now the game may read it

    def taken(self, mem):
        """The letter's state once the game took it, or WAITING if it didn't in time."""
        end = time.monotonic() + self.PATIENCE
        while (state := self.state(mem)) == WAITING and time.monotonic() < end:
            time.sleep(0.005)
        return state

    def deliver(self, mem, listed):
        """listed: every item the server has for us, [[item name, location, finder]]. Hands over those the save lacks.
        Returns (the names given now, a problem as text or None)."""
        given = []
        if self.state(mem) == WAITING:          # still there: the game hasn't come round to it (a pause, a loading screen)
            return given, None
        if self.late and self.counter(mem) == self.late[0] + 1 and self.state(mem) == DONE:
            given.append(self.late[1])          # taken since
            self.last = self.late[0] + 1
        self.late = None
        self.order = keep_order(self.order, listed, self.counter(mem) or 0)
        while len(given) < self.AT_ONCE:
            count = self.counter(mem)
            if count is None or count >= len(self.order):
                break
            name = self.order[count][0]
            if name not in self.gives:
                return given, f"The server sent \"{name}\", which this version doesn't know. Update the .apworld."
            self.rows[count] = self.box_rows(mem, name)
            self.write(mem, count, self.gives[name])
            state = self.taken(mem)
            if state == WAITING:
                self.late = count, name
            if state == FULL:
                return given, (f"{name} is waiting for you: all places for cleaned fossils in your storage are taken. "
                               "Make room; the items after it wait too.")
            if state != DONE:                   # not taken yet, or another save was loaded: the next look decides anew
                break
            given.append(name)
            self.last = count + 1
        return given, None


# ---- an older save ----

def can_mend(mem):
    """False for an older build, whose code knows only received items."""
    return struct.unpack(">I", mem.read(ram.LETTER + MEND_AT + 8, 4))[0] == CAN_MEND


class Mender:
    """Brings an older save (loaded after a crash, say) up to date: random dig spots the player had dug already are
    marked as dug again, and what they held for the player's own game is given back. The game does both in one go, so a
    spot is never marked without its item, nor the item given twice. Other kinds of checks are left to the player:
    their flags belong to scenes and events."""

    def __init__(self, giver, flags):
        self.giver = giver
        self.spots = {n: flag[1] for n, flag in flags.items() if flag[0] == "dig" and flag[1] < ram.LOGBOOK_FLAG}

    def mend(self, mem, undug, finds):
        """undug: location IDs of dug spots the save has as undug; finds: {ID: item name, None for another player's or a
        trap}. Returns (the IDs put right now, those `finds` doesn't have)."""
        done, unknown = [], [n for n in undug if n not in finds]
        if self.giver.state(mem) == WAITING or not can_mend(mem):
            return done, unknown
        for n in [n for n in undug if n in finds][:self.giver.AT_ONCE]:
            name, count = finds[n], self.giver.counter(mem)
            if count is None:
                break
            if name is not None and name not in self.giver.gives:
                continue
            self.giver.write(mem, count, self.giver.gives[name] if name else [], self.spots[n])
            state = self.giver.taken(mem)
            if state == DONE:
                done.append(n)
            elif state != FULL:             # not taken yet, or something changed: the next look decides anew
                break
        return done, unknown


# ---- death link ----

class Deaths:
    """Notices the player's own deaths, and lets the player die for others' (docs/archipelago/archipelago-death-link.md).
    Look about ten times a second. ours(mem): is this seed's build and save running? now = seconds, any clock."""
    MODES = {5, 7, 8}               # exploring, battle, boss battle: only there does the game start a game over
    STILL, PATIENCE = 0.5, 5.0      # seconds it must have been safe; seconds the game may take to notice health 0

    def __init__(self, ours):
        self.ours = ours
        self.forget()

    def forget(self):
        self.alive = False          # seen playing since the last game over: so one that was there before isn't sent
        self.waiting = False        # someone else died, and we haven't yet
        self.safe = self.struck = None      # since when it has been safe; when we wrote health 0

    def receive(self):
        self.waiting = True

    def is_safe(self, mem, modes):
        """Playing, nothing loading, no scene or talk running, and the pointers lead to a living character."""
        if not modes & self.MODES or modes - self.MODES - {4} or any(ram.script_busy(mem)[1:]) or \
                ram.stage_state(mem)[0] != IN_AREA:
            return False
        actor = ram.player_actor(mem)
        if not actor:
            return False
        health, most = struct.unpack(">2f", mem.read(actor + ram.HEALTH, 8))
        return 0 < health <= most < 100000 and mem.read(actor + ram.HEALTH_LOCK, 1) == b"\0"

    def look(self, mem, now):
        """True if the player just died, and not because of someone else's death."""
        if not self.ours(mem):
            self.forget()
            return False
        modes = set(ram.modes(mem))
        if GAME_OVER in modes:
            own = self.alive and self.struck is None
            self.forget()           # dead now, so a death still waiting has come true
            return own
        if modes & {RETRY, RELOAD}:
            self.forget()
            return False
        self.alive |= bool(modes & self.MODES)
        if self.struck is not None and now - self.struck > self.PATIENCE:
            self.struck = None      # nothing happened: try again
        if not self.waiting or self.struck is not None or not self.is_safe(mem, modes):
            self.safe = None
        elif self.safe is None:
            self.safe = now
        elif now - self.safe >= self.STILL:
            mem.write(ram.player_actor(mem) + ram.HEALTH, struct.pack(">f", 0))
            self.struck, self.safe = now, None
        return False


# ---- the watcher ----

class Room:
    """What the server says about the player's seed."""

    def __init__(self, multiworld, slot, slot_data):
        self.multiworld, self.slot = multiworld, slot
        self.build = build_mark(multiworld, slot, slot_data)
        self.mark = self.build[-8:]


class Report:
    """One look at the game. ready: this seed's own save is being played. text: what the game is doing, for the log.
    gone: no game runs. wrong: the game or save isn't this seed's, and `text` tells the player what to do.
    done: IDs of the checks that are done; finished: the last boss is beaten (both only when ready).
    given: names of the received items given now; problem: why one couldn't be, or None.
    older: IDs of the dig spots an older save lacked when this look began (Mender); unknown: those whose item we must ask for first."""

    def __init__(self, text, ready=False, done=frozenset(), finished=False, given=(), problem=None, gone=False, wrong=False,
                 older=(), unknown=()):
        self.older, self.unknown = set(older), unknown
        self.text, self.ready, self.done, self.finished = text, ready, done, finished
        self.given, self.problem, self.gone, self.wrong = given, problem, gone, wrong


class Watcher:
    """Looks at the running game for one Room. attach() gives a memory object, or raises SystemExit / OSError
    while the game isn't running. gives: what each item name gives (received_items.py); order, boxes: Giver's."""

    def __init__(self, room, flags, attach, gives=None, order=(), boxes=None):
        self.room, self.flags, self.attach = room, flags, attach
        self.giver = Giver(room, gives or {}, order, boxes)
        self.mender = Mender(self.giver, flags)
        self.deaths = Deaths(lambda mem: not self.wrong_build(mem) and self.giver.counter(mem) is not None)
        self.mem, self.looks = None, 0     # looks: how often in a row the save was the right one

    def poll(self, received=None, dug=(), finds=None):
        """One look at the game: a Report. received: all items the server has for us, as in Giver.deliver;
        those the save lacks are handed to the game. None: no server, so nothing is given now.
        dug: IDs of the dig spots this player is known to have dug; finds: what was in them (Mender.mend)."""
        try:
            if self.mem is None:
                self.mem = self.attach()
            return self._look(self.mem, received, dug, finds or {})
        except (OSError, SystemExit, struct.error, IndexError):     # Dolphin closed, or the game not up yet
            self.mem = None
            return Report("Waiting for the game: start your seed's build in Dolphin.", gone=True)

    def died(self):
        """For death link, about ten times a second: True if the player just died by themselves."""
        try:
            return self.mem is not None and self.deaths.look(self.mem, time.monotonic())
        except (OSError, struct.error, IndexError):
            self.deaths.forget()
            return False

    def wrong_build(self, mem):
        """Why the running build isn't this seed's, or None."""
        here = mem.read(ram.AP_BUILD, ram.AP_BUILD_SIZE)
        if here[:4] != MAGIC and mem.read(ram.AP_BUILD_BEFORE, 4) == MAGIC:
            return ("The game in Dolphin was built by an older version of the randomizer. Close Dolphin and build it again from "
                    "your .apspectrobes file, or type /play. Your save stays.")
        if here[:4] != MAGIC:
            return ("The game in Dolphin is not a build of an Archipelago seed. Close Dolphin and open your .apspectrobes "
                    "file, or type /play. (Dolphin's Emulation > Reset takes the build out too.)")
        if here[8:16] != self.room.build[8:16]:
            return "The game in Dolphin is the build of another multiworld, not of the one this server runs."
        if here[4:8] != self.room.build[4:8]:
            return (f"The game in Dolphin is the build of player {struct.unpack('>I', here[4:8])[0]} of this multiworld, "
                    f"but you are connected as player {self.room.slot}. Connect with that player's name.")
        if here[16:] != self.room.mark:
            return ("The game in Dolphin was built from another version of this seed's file. Build it again from the "
                    ".apspectrobes file that belongs to this server's multiworld.")
        return None

    def playing(self, mem):
        """True while an area is loaded and the player is in it: not on the title screen or while loading."""
        return ram.stage_state(mem)[0] == IN_AREA and ram.area(mem) != 0 and bool(PLAY_MODES & set(ram.modes(mem)))

    def _look(self, mem, received, dug, finds):
        before, self.looks = self.looks, 0
        if mem.read(ram.MEM1_BASE, 6) != b"RXXE4Q":
            raise OSError("no game")
        if wrong := self.wrong_build(mem):
            return Report(wrong, wrong=True)
        waiting = Report("This seed's build is running. Waiting for you to load your save or start a new game.")
        if not self.playing(mem):
            return waiting
        save = Save(ram.read_save(mem, *SAVE_PART), mem.read(ram.DIG_FLAGS, ram.DIG_FLAGS_SIZE))
        if not self.playing(mem) or self.wrong_build(mem) or not save.real:
            return waiting              # something changed while we read
        if save.mark != self.room.mark:
            if not any(save.mark):
                return Report("This save was not started in this seed's build, so nothing is sent from it. "
                              "Start a new game in an empty save slot.", wrong=True)
            return Report("This save belongs to another Archipelago seed or player, so nothing is sent from it. "
                          "Load the save you started for this seed, or start a new game.", wrong=True)
        self.looks = before + 1
        if self.looks < 2:              # it may be a save half loaded: only the same answer twice in a row counts
            return Report("Found your save, reading it.")
        done = frozenset(n for n, flag in self.flags.items() if save.done(flag))
        given, problem = ([], None) if received is None else self.giver.deliver(mem, received)
        undug = sorted(n for n in dug if n not in done)
        undug = undug if undug and received is not None and can_mend(mem) else ()
        _, unknown = self.mender.mend(mem, undug, finds) if undug else ((), ())
        return Report("Playing: your checks are being sent.", True, done, save.finished, given, problem, older=undug, unknown=unknown)
