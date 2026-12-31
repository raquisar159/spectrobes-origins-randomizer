"""Archipelago client check: the real client against a real local server, with a made-up game memory.

What it does:
  Generates a multiworld with the test copy of Archipelago (ap_check.py), starts its server on this
  computer only (localhost) and our client without a window. Instead of Dolphin the client reads a file that this
  tool fills like the game's memory (FakeGame), and what the server got is looked at after each step.
  Its parts run side by side, each with its own server, client and file: PARTS lists them.

How to run (from the project folder; needs ap_check.py's test copy, not the game or Dolphin):
  python tools/randomizer/ap_client_check.py          every part (about a minute)
  python tools/randomizer/ap_client_check.py wrong_games   only that part
  python tools/randomizer/ap_client_check.py --log    also show what the client and the server print

Notes:
  Nothing leaves this computer, and Dolphin is never touched. If a test copy lacks the
  server and the client, make it again with ap_check.py --copy-from. What a real game does to the
  same memory can only be seen in play. Library: FakeGame.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import io
import json
import random
import shutil
import socket
import struct
import subprocess
import tempfile
import threading
import time
import traceback
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor

from live import ap_game, ap_traps
from live import game_ram as ram
from randomizer import ap_check, ap_seed, apworld, ids, names as readable

NODES = ram.MEM1_BASE + 0xA00000      # where the made-up lists live: anywhere in memory
WAIT = 45                   # seconds until a step counts as failed


class FakeGame:
    """The game's memory as the client reads it, in an ap_game.RamImage. moved: how far the save block is from its
    usual place (0x430 in a real build); None: the game has no pointer to it yet."""

    def __init__(self, mem, moved=0x430):
        self.mem, self.moved = mem, moved

    def save(self, at):
        return ram.save_at(self.mem, at)

    def u32(self, at, *values):
        self.mem.write(at, struct.pack(f">{len(values)}I", *values))

    def modes(self, *active):
        """Make these the active modes (a ring of nodes: next at +4, mode id at +8)."""
        ring = NODES + ram.MODES_ACTIVE
        nodes = [NODES + 0x100 + 16 * i for i in range(len(active))]
        self.u32(ram.MODE_SERVER_PTR, NODES)
        self.u32(NODES + 0x60, NODES + 0x80)            # its list of waiting events: room for 4
        self.u32(NODES + 0x68, 4)
        self.u32(ring + 4, *(nodes or [ring])[:1])
        for node, after, mode in zip(nodes, nodes[1:] + [ring], active):
            self.u32(node, 0, after, mode)

    def start(self, build=None):
        """The game has just started: title screen, with the build mark `build` (None = no Archipelago build)."""
        self.mem.write(ram.MEM1_BASE, b"RXXE4Q")
        self.u32(ram.SAVE_PTR, 0 if self.moved is None else ram.SAVE + self.moved + 4)
        self.mem.write(ram.AP_BUILD, build or bytes(ram.AP_BUILD_SIZE))
        self.title()

    def title(self):
        self.u32(ram.STAGE_MGR, 0)
        self.modes(1, 2)

    def play(self, area=5):
        """An area is loaded and the player is in it; nothing says yet that he is held still."""
        self.u32(ram.PLAYER_SERVER_PTR, NODES + 0x40000)
        self.mem.write(self.save(ram.AREA), bytes([area]))
        self.mem.write(ram.STAGE_CUR, struct.pack(">4i", area, 0, -1, 0))      # entrance 0, nothing pending
        self.u32(ram.STAGE_MGR, 4)
        self.modes(4, 5)

    def health(self, value=None):
        """The played character's health; value: make it so, in an object of its own (maximum 750)."""
        actor = NODES + 0x10000
        if value is not None:
            self.u32(ram.PARTY_PTR, NODES + 0x1000)
            self.u32(NODES + 0x1000 + 0x78, NODES + 0x2000)
            self.u32(NODES + 0x2000 + 4, NODES + 0x3000)
            self.u32(NODES + 0x3000 + 0x14, actor)
            self.mem.write(actor + ram.HEALTH, struct.pack(">2f", value, 750))
            self.u32(actor + ram.ACTOR_RECORD, self.save(ram.STATUS_RECORDS[0]))
        return struct.unpack(">f", self.mem.read(actor + ram.HEALTH, 4))[0]

    def box_tables(self, name=lambda row: row * 8, text=b"A\0"):
        """What ap_boxes.py reads: the build's list of waiting boxes, and an ItemTable whose row n has string id n, whose
        text starts at name(n) and is `text`."""
        items, index = NODES + 0x20000, NODES + 0x30000
        self.mem.write(ram.BOX_LIST, bytes(ram.BOX_LIST_SIZE) + struct.pack(">I", ram.BOX_CODE))
        self.u32(ram.ITEM_TABLE_PTR, items, 178)
        for row in range(1, 178):
            self.u32(items + row * ram.ITEM_ROW_SIZE, row)
            self.u32(index + 4 * (row - 1), name(row))
            self.mem.write(NODES + 0x50000 + name(row), text)
        self.u32(ram.TEXTS_PTR, NODES + 0x50000)
        self.u32(ram.TEXT_SIZE, 0x100000)
        self.u32(ram.TEXT_INDEX_PTR, index, 178)

    def take_box(self):
        """The game opens the first waiting box: (row, where its text starts), or None."""
        number = struct.unpack(">I", self.mem.read(ram.BOX_LIST, 4))[0]
        self.u32(ram.BOX_LIST, 0)
        return (number & 0xFF, number >> 8) if number else None

    def fight(self, on=True, mode=7):
        """A fight begins or ends (after health(), which makes the party)."""
        self.u32(NODES + 0x1000 + ram.PARTY_FIGHT, NODES if on else 0)
        self.modes(4, mode if on else 5)

    def effect(self, *values):
        """The played character's (effect, timer); values: make them so."""
        if values:
            self.u32(self.save(ram.STATUS_RECORDS[0]) + ram.STATUS_EFFECT, *values)
        return ram.status(self.mem, self.save(ram.STATUS_RECORDS[0]))

    def crystals(self, *count):
        """How many Dark Crystals the player has: one more starts an ambush."""
        if count:
            self.u32(self.save(ram.item_count(ap_traps.AMBUSH_ITEM)), *count)
        return struct.unpack(">I", self.mem.read(self.save(ram.item_count(ap_traps.AMBUSH_ITEM)), 4))[0]

    def warp_asked(self):
        """(area, entrance) of the area change that waits, or None."""
        return ram.stage_state(self.mem)[2] if ram.EVENT_AREA_CHANGE in ram.event_list(self.mem)[2] else None

    def take_warp(self):
        """Begin loading the area that was asked for."""
        ram.drop_event(self.mem)
        self.u32(ram.STAGE_MGR, 2)

    def new_save(self, mark=None):
        """An empty save at the start of the story, with this seed mark."""
        area = self.mem.read(self.save(ram.AREA), 1)       # part of the save data too: stay where we are
        self.mem.write(self.save(ram.SAVE), bytes(0x1000))
        self.mem.write(self.save(ram.AREA), area)
        self.mem.write(ram.DIG_FLAGS, bytes(ram.DIG_FLAGS_SIZE))
        self.mem.write(ram.AP_SAVE + 4, mark or bytes(8))
        self.story(0, 1, 0, 0)

    def story(self, line, *step):
        self.mem.write(self.save(ram.STORY_LINES + 3 * line), bytes(step))

    def bit(self, start, n, on=True):
        byte = self.mem.read(start + n // 8, 1)[0]
        self.mem.write(start + n // 8, bytes([byte | 1 << n % 8 if on else byte & ~(1 << n % 8)]))

    def do(self, flag, on=True):
        """Set the flag of a check (or clear it); a story step: go just past it (or back to it)."""
        kind, *n = flag
        if kind == "story":
            self.story(n[0], *n[1:3], n[3] + on)
        else:
            self.bit({"key": self.save(ram.KEY_BITS), "talk": self.save(ram.TALK_BITS), "dig": ram.DIG_FLAGS}[kind], n[0], on)


class Taker(threading.Thread):
    """Does in the made-up game what received_items.py's code does in the real one: takes the client's letters.
    got = every give so far, as in the letters."""

    def __init__(self, mem):
        super().__init__(daemon=True)
        self.mem, self.got, self.running, self.busy = mem, [], True, threading.Lock()
        self.game, self.boxes = FakeGame(mem), []       # boxes: the rows of the item boxes opened (after box_tables())
        mem.write(ram.LETTER + ap_game.MEND_AT, struct.pack(">3I", 0, 0, ap_game.CAN_MEND))

    def u32(self, at, n=1):
        return struct.unpack(f">{n}I", self.mem.read(at, 4 * n))

    def run(self):
        while self.running:
            with self.busy:
                if self.u32(ram.LETTER) == (ap_game.WAITING,):
                    _, count, gives = self.u32(ram.LETTER, 3)
                    right = self.u32(ram.AP_SAVE) == (count,) and \
                        self.mem.read(ram.AP_SAVE + 4, 8) == self.mem.read(ram.AP_BUILD + ram.AP_BUILD_SIZE - 8, 8)
                    word, bit = self.u32(ram.LETTER + ap_game.MEND_AT, 2)
                    right = right and not (bit and self.u32(word)[0] & bit)
                    if right:
                        for i in range(gives):
                            self.got.append(self.u32(ram.LETTER + ap_game.GIVES_AT + i * ap_game.GIVE_SIZE, 8))
                        if bit:
                            self.mem.write(word, struct.pack(">I", self.u32(word)[0] | bit))
                        else:
                            self.mem.write(ram.AP_SAVE, struct.pack(">I", count + 1))
                    self.mem.write(ram.LETTER, struct.pack(">I", ap_game.DONE if right else ap_game.REFUSED))
                if box := self.game.take_box():
                    self.boxes.append(box[0])
            time.sleep(0.01)

    def snapshot(self):
        with self.busy:
            return list(self.got), self.mem.read(ram.AP_SAVE, 4)

    def retry(self, snapshot):
        with self.busy:
            self.got = list(snapshot[0])
            self.mem.write(ram.AP_SAVE, snapshot[1])


class Program:
    """A program of the test copy; its output is collected, and text can be typed into it."""

    def __init__(self, show, exe, *args):
        self.show, self.lines = show, []
        self.p = subprocess.Popen([str(ap_check.COPY / exe), *map(str, args)], cwd=ap_check.COPY, text=True, encoding="utf-8",
                                  errors="replace", stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  creationflags=subprocess.CREATE_NO_WINDOW)
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.p.stdout:
            self.lines.append(line.rstrip())
            if self.show:
                print("   |", line.rstrip()[:200])

    def type(self, text):
        self.p.stdin.write(text + "\n")
        self.p.stdin.flush()

    def wait_for(self, text, start=0, seconds=WAIT):
        """Wait until a line from number `start` on has the text; returns the number after it."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            for i, line in enumerate(self.lines[start:], start):
                if text in line:
                    return i + 1
            if self.p.poll() is not None and text not in "\n".join(self.lines[start:]):
                break
            time.sleep(0.05)
        raise SystemExit(f"FAILED: no line with \"{text}\". The last lines were:\n  " + "\n  ".join(self.lines[-15:]))

    def stop(self):
        if self.p.poll() is None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.p.pid)], capture_output=True)
        self.p.wait()


def free_port():
    """A free port below 49152: Windows gives those above to any program's connections, also between here and the
    server's start."""
    while True:
        port = random.randrange(20000, 49000)
        try:
            for family, address in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
                with socket.socket(family) as s:
                    s.bind((address, port))
            return port
        except OSError:
            pass


class Table:
    """One multiworld and its own server; made once by make(), then copied so that every part has a fresh one."""

    def __init__(self, folder, multidata, seeds, show):
        self.show, self.seeds = show, seeds
        folder.mkdir(parents=True)
        self.multidata = Path(shutil.copy(multidata, folder))       # the server saves next to it
        self.port = free_port()
        self.server = None

    def serve(self):
        self.server = Program(self.show, "ArchipelagoServer.exe", self.multidata, "--host", "localhost", "--port", self.port)
        self.server.wait_for("server listening on")
        return self.server

    def saved(self):
        """What the server has written down: {"location_checks", "client_game_state", ...}."""
        at = self.multidata.with_suffix(".apsave")
        before = at.stat().st_mtime_ns if at.exists() else 0
        self.server.type("/save")
        end = time.monotonic() + WAIT
        while not at.exists() or at.stat().st_mtime_ns == before:
            if time.monotonic() > end:
                raise SystemExit("FAILED: the server didn't save")
            time.sleep(0.05)
        for _ in range(20):                 # it may still be writing
            try:
                return ap_check.PlainUnpickler(io.BytesIO(zlib.decompress(at.read_bytes()))).load()
            except (zlib.error, EOFError):
                time.sleep(0.05)
        raise SystemExit("FAILED: the server's save can't be read")

    def checked(self, slot):
        return set(self.saved()["location_checks"].get((0, slot), ()))


def make(folder, seed, players):
    """Generate a multiworld: (its .archipelago file, {player name: ap_seed.read()})."""
    folder.mkdir()
    ap_check.generate(players, seed, folder)
    with zipfile.ZipFile(next(folder.glob("*.zip"))) as z:
        name = next(n for n in z.namelist() if n.endswith(".archipelago"))
        z.extract(name, folder)
    return folder / name, {ap["player"][1]: {**ap, "file": p.name} for p in folder.glob(f"*{ap_seed.ENDING}") for ap in [ap_seed.read(p)]}


def make_old(folder, players):
    """A multiworld as older versions of our world made it: the same world with a table where every check is called by its code."""
    codes = json.dumps({"areas": {}, "enemies": {}, "locations": {n: [n, "game"] for n in ids.location_name_to_id()}})
    packed = Path(apworld.pack(ap_check.COPY / "custom_worlds"))
    with zipfile.ZipFile(packed) as z:
        files = {n: z.read(n) for n in z.namelist()}
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, codes if name.endswith("data/names.json") else data)
    return make(folder / "old", 15, players)


def settle(seconds=2.0):
    """Give the client time for several looks (four a second at a file), when nothing should happen."""
    time.sleep(seconds)


class Part:
    """One part of the check: its own server, client and made-up game, so that all parts can run at once."""

    def __init__(self, folder, worlds, show, world="one"):
        self.folder, self.worlds, self.show, self.programs, self.said = Path(folder), worlds, show, [], []
        self.table = self.new_table(world)
        self.seed = self.table.seeds["Rallen"]
        self.me, self.build = self.seed["player"][0], self.seed["mark"]
        self.mark = self.build[-8:]
        facts = json.loads(apworld.FACTS_FILE.read_text(encoding="utf-8"))
        self.flags = ap_game.location_flags(facts["flags"], ids.location_name_to_id())
        self.gives, self.boxes = facts["gives"], facts["boxes"]
        self.mine = {c["location_id"] for c in self.seed["checks"]}
        self.lines = [loc for loc in self.mine if self.flags[loc][0] == "story"]
        self.bits = sorted(self.mine - set(self.lines))
        self.ram_file = self.folder / "ram.bin"
        self.ram_file.write_bytes(bytes(ram.MEM1_SIZE))
        self.game = FakeGame(ap_game.RamImage(self.ram_file))

    def new_table(self, world):
        return Table(self.folder / f"server {world}", *self.worlds[world], self.show)

    def serve(self, table=None):
        self.programs.append((table or self.table).serve())

    def client(self, *more, name="Rallen", table=None):
        c = Program(self.show, "ArchipelagoLauncherDebug.exe", "Spectrobes: Origins Client", "--", "--nogui", "--connect",
                    f"localhost:{(table or self.table).port}", "--name", name, "--ram-file", self.ram_file, *more)
        self.programs.append(c)
        return c

    def started(self):
        """The right build with a new game, and the client watching it."""
        self.serve()
        self.game.start(self.build)
        self.game.new_save(self.mark)
        self.game.play()
        c = self.client()
        self.at = c.wait_for("Connected to your game")
        return c

    def fine(self, what):
        self.said.append(f"  fine: {what}")

    def expect(self, what, got, want):
        if got != want:
            missing, extra = ((sorted(want - got)[:5], sorted(got - want)[:5]) if isinstance(want, set) else (want, got))
            raise SystemExit(f"FAILED: {what}: missing {missing}, too much {extra}")
        self.fine(what)


# ---- the parts ----

def wrong_games(p):
    """Wrong builds and saves, the title screen: nothing is sent, and the message says why."""
    game, other = p.game, p.worlds["two"][1]["Rallen"]["mark"]
    p.serve()
    c = p.client()
    at = c.wait_for("has joined")
    for what, set_up, text in (
            ("an ordinary build", lambda: (game.start(), game.new_save(p.mark), game.play()), "not a build of an Archipelago seed"),
            ("another multiworld's build", lambda: game.start(other), "build of another multiworld"),
            ("the other player's build", lambda: game.start(p.table.seeds["Jeena"]["mark"]), "build of player 2"),
            ("the title screen", lambda: (game.start(p.build), game.new_save(p.mark)), None),
            ("a save without a mark", lambda: (game.new_save(), game.play()), "not started in this seed's build"),
            ("a save of another seed", lambda: game.new_save(other[-8:]), "belongs to another Archipelago seed")):
        set_up()
        for loc in p.bits[:5]:              # checks that look done, and the end of the story
            game.do(p.flags[loc])
        game.story(0, 8, 0, 0)
        at = c.wait_for(text, at) if text else at
        settle()
        p.expect(f"nothing is sent from {what}", p.table.checked(p.me), set())
        p.expect(f"no win from {what}", any("completed their goal" in l for l in p.table.server.lines), False)
    game.new_save(p.mark)
    c.wait_for("Connected to your game", at)
    settle()
    p.expect("nothing is sent from a new game", p.table.checked(p.me), set())


def every_flag(p):
    """Every check that has a flag of its own (key, talk, dig): sent when it is done, and no other."""
    p.started()
    done = set()
    for part in (p.bits[:1], p.bits[1:40], p.bits[40:]):
        for loc in part:
            p.game.do(p.flags[loc])
        flags = {p.flags[loc] for loc in part}
        done |= {loc for loc in p.bits if p.flags[loc] in flags}
        settle()
        p.expect(f"{len(done)} checks by key, talk and dig flag", p.table.checked(p.me), done)
    p.expect("that is every check but the story's", done, set(p.bits))


def _story(p, half):
    """Half of the checks that are story steps, one by one: sent when the step is over, and not before."""
    p.started()
    steps, done = sorted({p.flags[loc] for loc in p.lines}), set()
    middle = len(steps) // 2
    for step in steps[:middle] if half == 0 else steps[middle - 1:]:       # the second starts where the first ends
        p.game.story(step[1], *step[2:])
        settle(1.2)
        before = {loc for loc in p.lines if p.flags[loc][1] == step[1] and p.flags[loc] < step}
        p.expect(f"story {step[1:]}: not before it is over", p.table.checked(p.me), done | before)
        p.game.do(step)
        done |= before | {loc for loc in p.lines if p.flags[loc] == step}
        settle(1.2)
        p.expect(f"story {step[1:]}: sent", p.table.checked(p.me), done)
    if half:
        p.expect("that is every check of the story", done, set(p.lines))


def story_first_half(p):
    """The first half of the story's checks."""
    _story(p, 0)


def story_second_half(p):
    """The other half of the story's checks."""
    _story(p, 1)


def lost_connection(p):
    """The server goes away while checks are done and Retry undoes one; then the win."""
    c = p.started()
    game, flags = p.game, p.flags
    story, first, second = ("story", 0, 1, 6, 7), flags[p.bits[-1]], flags[p.bits[0]]
    game.do(story)
    done = {n for n in p.lines if flags[n][1] == 0 and flags[n] <= story}
    settle()
    p.expect("the first story checks", p.table.checked(p.me), done)
    p.table.server.stop()
    game.do(first)
    settle()
    game.do(first, on=False)                # Retry took both back while the server was away
    game.do(story, on=False)
    settle()
    p.serve()
    p.table.server.wait_for("has joined", 0, 90)
    game.do(second)
    settle(3)
    done |= {n for n in p.mine if flags[n] in (first, second)}
    p.expect("checks done while the server was away, one of them undone by Retry", p.table.checked(p.me), done)
    game.story(0, 7, 9, 1)
    settle()
    p.expect("no win in the last fight itself", any("completed their goal" in l for l in p.table.server.lines), False)
    game.story(0, 7, 9, 2)
    c.wait_for("your goal is reached")
    p.table.server.wait_for("completed their goal")
    p.fine("the win")


def received(p):
    """Starting items, and what the other player finds for us: each given once, again after Retry, never twice."""
    gives = p.gives
    c, taker = p.started(), Taker(p.game.mem)
    p.game.health(700)
    p.game.box_tables()
    taker.start()

    def want(names):
        return [(*g, *[0] * (8 - len(g))) for n in names for g in gives[n]]

    def arrive(what, names):
        end = time.monotonic() + WAIT
        while len(taker.got) < len(want(names)) and time.monotonic() < end:
            time.sleep(0.05)
        settle()                            # and nothing more comes
        p.expect(what, taker.got, want(names))

    names = p.seed["start_items"]
    p.expect("this seed has starting items", len(names), 3)
    arrive("the starting items", names)
    said = lambda: [l for l in c.lines if "Received " in l or "your game" in l]
    p.expect("each is told in one line", said(), ["Connected to your game."] + [f"Received {n} (starting item)" for n in names])
    quiet = len(c.lines)
    for _ in range(3):                      # scenes and loading screens
        p.game.modes(4, 0x11)
        settle(0.6)
        p.game.play()
        settle(0.8)
    p.expect("scenes are not told", c.lines[quiet:], [])
    settle(3)
    p.expect("no item box for a starting item", taker.boxes, [])
    before = taker.snapshot()

    jeena_ram = p.folder / "ram2.bin"
    jeena_ram.write_bytes(bytes(ram.MEM1_SIZE))
    hers, her_game = p.table.seeds["Jeena"], FakeGame(ap_game.RamImage(jeena_ram))
    her_game.start(hers["mark"])
    her_game.new_save(hers["mark"][-8:])
    her_game.play()
    p.client("--ram-file", jeena_ram, name="Jeena").wait_for("Connected to your game")
    ours = [k for k in hers["checks"] if k["owner"][0] == p.me and p.flags[k["location_id"]][0] != "story"]
    for check in ours[:6]:                  # one by one, so that their order is known
        her_game.do(p.flags[check["location_id"]])
        names = names + [k["item"] for k in hers["checks"] if p.flags[k["location_id"]] == p.flags[check["location_id"]]
                         and k["owner"][0] == p.me]
        settle(0.7)
    p.expect("the other player finds items for us", len(names) > 8, True)
    arrive("items from the other player's game", names)

    p.expect("with who found them", sum(l.startswith("Received ") and l.endswith(" from Jeena") for l in said()), len(names) - 3)
    important = [n for n in names[3:] if n in p.boxes]
    end = time.monotonic() + WAIT
    while len(taker.boxes) < len(important) and time.monotonic() < end:
        time.sleep(0.05)
    settle(3)
    p.expect("an item box for each important one", [taker.boxes.count(p.boxes[n]) >= 1 for n in important if p.boxes[n]],
             [True for n in important if p.boxes[n]])
    p.expect("and for nothing else", len(taker.boxes), len(important))
    shown = list(taker.boxes)
    quiet = len(c.lines)
    taker.retry(before)
    arrive("after Retry, those it took back come again", names)
    settle(3)
    p.expect("without telling them again", c.lines[quiet:], [])
    p.expect("or another item box", taker.boxes, shown)
    p.table.server.stop()
    p.serve()
    p.table.server.wait_for("Rallen (Team #1) playing", 0, 90)
    settle(3)
    arrive("after a lost connection, none comes twice", names)
    p.table.server.type("/send Rallen Red Mineral")
    names = names + ["Red Mineral"]
    arrive("an item the server's host sends", names)
    c.wait_for("Received Red Mineral from the server")
    p.game.new_save(p.mark)
    taker.got.clear()
    arrive("a second new game in the same build gets everything", names)
    c.stop()
    p.table.server.stop()                   # it dies without saving, and the client starts anew with an empty memory
    p.serve()
    p.client()
    p.table.server.wait_for("Rallen (Team #1) playing", 0, 90)
    settle(3)
    arrive("after a crash of server and client, none comes twice", names)
    taker.running = False
    taker.join()


def older_save(p):
    """An older save is loaded: spots dug since are dug again and give our own items back, once; nothing else changes."""
    c, taker = p.started(), Taker(p.game.mem)
    taker.start()
    names = {k["location_id"]: k for k in p.seed["checks"]}
    spots = [n for n in p.bits if p.flags[n][0] == "dig" and p.flags[n][1] < ram.LOGBOOK_FLAG and names[n]["item"] not in ap_traps.TRAPS]
    ours = [n for n in spots if names[n]["owner"][0] == p.me][:30]
    hers = [n for n in spots if names[n]["owner"][0] != p.me][:10]
    never = [n for n in spots if n not in ours + hers][0]
    key = next(n for n in p.bits if p.flags[n][0] == "key")
    p.expect("the seed has such spots", (len(ours), len(hers)), (30, 10))
    settle()                                # the starting items
    count, start = p.game.mem.read(ram.AP_SAVE, 4), list(taker.got)
    for n in ours + hers + [key]:
        p.game.do(p.flags[n])
    p.table.server.type(f"/send_location Rallen {readable.location(names[never]['location'])}")      # the server has it, but nobody dug it
    settle()
    same_key = {n for n in p.bits if p.flags[n] == p.flags[key]}
    p.expect("the server has them", p.table.checked(p.me), {*ours, *hers, never, *same_key})
    p.expect("digging gives nothing by the client", taker.got, start)

    def is_dug(n):
        return ram.bit(p.game.mem.read(ram.DIG_FLAGS, ram.DIG_FLAGS_SIZE), p.flags[n][1])

    def older():
        with taker.busy:
            taker.got.clear()
            p.game.new_save(p.mark)
            p.game.mem.write(ram.AP_SAVE, count)

    def back(what):
        end = time.monotonic() + WAIT
        while not all(map(is_dug, ours + hers)) and time.monotonic() < end:
            time.sleep(0.05)
        settle()
        p.expect(f"{what}: every spot is dug", {n for n in spots if is_dug(n)}, {*ours, *hers})
        p.expect(f"{what}: our items are back, once", sorted(taker.got),
                 sorted((*g, *[0] * (8 - len(g))) for n in ours for g in p.gives[names[n]["item"]]))
        p.expect(f"{what}: the count of received items stays", p.game.mem.read(ram.AP_SAVE, 4), count)

    older()
    back("an older save")
    p.expect("other kinds of checks are left alone", ram.bit(p.game.mem.read(p.game.save(ram.KEY_BITS), 64), p.flags[key][1]), False)
    p.expect("it is told in one line", [l for l in c.lines if "Your save was older: " in l],
             [f"Your save was older: {len(ours + hers)} dig spots you had dug are marked as dug again, "
              f"and you got back what you found there: {len(ours)} items."])
    c.stop()
    older()
    p.client()
    back("the client was closed meanwhile")
    taker.running = False
    taker.join()


older_save.world = "four"      # its own: the clients of all parts share a folder, and another part digs every spot of "one"


def death_link(p):
    """A death goes to the other player and comes from them, never back, and /deathlink turns it off."""
    mine = p.started()
    her_ram = p.folder / "ram2.bin"
    her_ram.write_bytes(bytes(ram.MEM1_SIZE))
    hers = p.table.seeds["Jeena"]["mark"]
    her_game = FakeGame(ap_game.RamImage(her_ram))
    her_game.start(hers)
    her_game.new_save(hers[-8:])
    her_game.play()
    her = p.client("--ram-file", her_ram, name="Jeena")
    her.wait_for("Connected to your game")
    p.game.health(700)
    her_game.health(700)

    def told(c):
        return sum("DeathLink: Sending death" in line for line in c.lines)

    def dies(game):
        game.modes(4, ap_game.GAME_OVER)

    def health(game, want, seconds=WAIT):
        end = time.monotonic() + seconds
        while game.health() != want and time.monotonic() < end:
            time.sleep(0.05)
        return game.health()

    settle()
    p.expect("nobody dies by themselves", (told(mine), told(her), p.game.health(), her_game.health()), (0, 0, 700, 700))
    dies(p.game)
    p.expect("our death kills the other player", health(her_game, 0), 0)
    dies(her_game)
    settle()
    p.expect("and is told once, by us only", (told(mine), told(her), p.game.health()), (1, 0, 700))
    for game in (p.game, her_game):         # Retry
        game.modes(4, ap_game.RETRY)
        settle(0.5)
        game.health(700)
        game.play()
    settle()
    p.game.modes(4, 5, 0x11)                # a menu is open: wait
    dies(her_game)
    settle()
    p.expect("a death waits while a menu is open", p.game.health(), 700)
    p.game.play()
    p.expect("and comes when it is closed", health(p.game, 0), 0)
    dies(p.game)
    settle()
    p.expect("without being sent back", (told(mine), told(her)), (1, 1))
    for game in (p.game, her_game):
        game.health(700)
        game.play()
    mine.type("/deathlink")
    mine.wait_for("Death link is off")
    settle()
    dies(her_game)
    settle()
    p.expect("turned off, none comes", p.game.health(), 700)
    dies(p.game)
    settle()
    p.expect("and none goes", told(mine), 1)


def traps(p):
    """Traps from our own checks, the other player and the server's host strike once; trap link passes them on."""
    mine, taker = p.started(), Taker(p.game.mem)
    taker.start()
    her_ram = p.folder / "ram2.bin"
    her_ram.write_bytes(bytes(ram.MEM1_SIZE))
    hers = p.table.seeds["Jeena"]["mark"]
    her_game = FakeGame(ap_game.RamImage(her_ram))
    her_game.start(hers)
    her_game.new_save(hers[-8:])
    her_game.play()
    her = p.client("--ram-file", her_ram, name="Jeena")
    her.wait_for("Connected to your game")
    for game in (p.game, her_game):
        game.health(700)

    def seen(read, want, seconds=WAIT):
        end = time.monotonic() + seconds
        while read() != want and time.monotonic() < end:
            time.sleep(0.05)
        return read()

    alone = [c for c in p.seed["checks"] if p.flags[c["location_id"]][0] != "story"
             and sum(p.flags[loc] == p.flags[c["location_id"]] for loc in p.mine) == 1 and c["owner"][0] == p.me]
    slow = next(c for c in alone if c["item"] == ap_traps.SLOW)
    p.game.do(p.flags[next(c for c in alone if c["item"] not in ap_traps.TRAPS)["location_id"]])
    p.game.do(p.flags[slow["location_id"]])
    p.expect("a trap in our own check strikes us", seen(p.game.effect, (5, 450)), (5, 450))
    mine.wait_for("Slow Trap! (your own)")
    p.expect("by trap link the other player too", seen(her_game.effect, (5, 450)), (5, 450))
    her.wait_for("Slow Trap! (trap link, from Rallen)")
    p.expect("our other finds are left to the game", taker.got, [])
    p.table.server.type("/send Rallen Freeze Trap")
    settle(4)
    p.expect("the next trap waits for the first one's end", p.game.effect(), (5, 450))
    for game in (p.game, her_game):
        game.effect(0, 0)
    p.expect("and strikes then", seen(p.game.effect, (2, 120)), (2, 120))
    mine.wait_for("Freeze Trap! (from the server)")
    p.expect("again both", seen(her_game.effect, (2, 120)), (2, 120))
    for game in (p.game, her_game):
        game.effect(0, 0)
    settle(5)
    p.expect("none is sent back", (p.game.effect(), her_game.effect()), ((0, 0), (0, 0)))

    p.table.server.type("/send Rallen Ambush Trap")
    settle(5)
    p.expect("no ambush in a village", p.game.crystals(), 0)
    p.table.server.type("/send Rallen Red Mineral")
    p.expect("a waiting trap doesn't hold back items", seen(lambda: len(taker.got), 1), 1)
    p.game.play(area=22)
    p.expect("but in the next area with one", seen(p.game.crystals, 1), 1)
    p.game.crystals(0)
    p.table.server.type("/send Rallen Return Trap")
    p.expect("the way back is asked for", seen(p.game.warp_asked, (22, 0)), (22, 0))
    p.expect("and told when it happens", any("Return Trap!" in line for line in mine.lines), False)
    p.game.take_warp()
    settle()
    p.game.play(area=22)
    mine.wait_for("Return Trap! (from the server)")

    mine.type("/traplink")
    mine.wait_for("Trap link is off")
    p.table.server.type("/send Jeena Slow Trap")
    p.expect("a trap of the other player's own", seen(her_game.effect, (5, 450)), (5, 450))
    settle(5)
    p.expect("doesn't reach us with trap link off", p.game.effect(), (0, 0))
    mine.stop()
    p.table.server.stop()                   # it dies without saving, and the client starts anew with an empty memory
    p.serve()
    p.client()
    p.table.server.wait_for("Rallen (Team #1) playing", 0, 90)
    settle(8)
    p.expect("after a crash of server and client, none strikes twice", (p.game.effect(), p.game.crystals(), p.game.warp_asked()),
             ((0, 0), 0, None))
    taker.running = False
    taker.join()


traps.world = "three"
FAKE_RANDOMIZER = """
import subprocess, sys
from pathlib import Path
here = Path(__file__).parent
print("Building \u00e9 " + " ".join(sys.argv[1:]))
if (here / "broken").exists():
    sys.exit("config.json: something is wrong")
subprocess.Popen([sys.executable, "-c", "import time; time.sleep(25)"])      # like Dolphin: goes on when we end
with open(here / "ran.txt", "a", encoding="utf-8") as f:
    print(*sys.argv[1:], file=f)
"""


def double_click(p):
    """The .apspectrobes file opened with the Launcher: the randomizer builds and starts the game, the client connects."""
    file = p.folder / "my seed.apspectrobes"
    with zipfile.ZipFile(p.table.multidata.parent.parent.parent / "one" / p.seed["file"]) as old, zipfile.ZipFile(file, "w") as new:
        for name in old.namelist():         # as Archipelago's website hands it out: with the server's address
            data = old.read(name)
            if name == "archipelago.json":
                data = json.dumps({**json.loads(data), "server": f"localhost:{p.table.port}"})
            new.writestr(name, data)
    folder = p.folder / "the randomizer"
    tool = folder / "tools" / "randomizer" / "randomize.py"
    tool.parent.mkdir(parents=True)
    ran = tool.with_name("ran.txt")
    p.serve()

    def opened(file=file, *more):
        c = Program(p.show, "ArchipelagoLauncherDebug.exe", file, "--", *more, "--nogui", "--ram-file", p.ram_file)
        p.programs.append(c)
        return c
    c = opened()
    at = c.wait_for("Where is the randomizer?")
    c.wait_for("Rallen (Team #1) playing")  # connected by itself, with the file's address and name
    p.fine("the file's server and player are used")
    c.type(f"/randomizer {folder}")
    at = c.wait_for("The randomizer is not in", at)
    tool.write_text(FAKE_RANDOMIZER, encoding="utf-8")
    says = folder / "apworld" / "spectrobes_origins" / "archipelago.json"
    says.parent.mkdir(parents=True)
    says.write_text('{"world_version": "0.0.1"}', encoding="utf-8")
    c.type(f"/randomizer {folder}")
    at = c.wait_for("goes with version 0.0.1", at)
    c.type("/play")
    at = c.wait_for("Where is the randomizer?", at)
    p.fine("a randomizer of another version is told, and not remembered")
    says.unlink()
    exe = p.folder / "Spectrobes Randomizer.exe"
    exe.write_bytes(b"MZ some other program")
    c.type(f"/randomizer {exe}")
    at = c.wait_for("The randomizer is not in", at)
    exe.write_bytes(b"MZ spectrobes-origins-world-0.0.1.mark")
    c.type(f"/randomizer {exe}")
    at = c.wait_for("goes with version 0.0.1", at)
    exe.write_bytes(f"MZ spectrobes-origins-world-{ap_seed.world_version()}.mark".encode())
    c.type(f"/randomizer {exe}")
    at = c.wait_for("Spectrobes Randomizer.exe", c.wait_for("The randomizer is in", at) - 1)
    p.fine("the .exe is taken, other programs and versions are not")
    c.type(f"/randomizer {folder}")
    at = c.wait_for("The randomizer is in", at)
    tool.with_name("broken").touch()
    c.type("/play")
    at = c.wait_for("the game was not started", at)
    c.wait_for("something is wrong", at - 1)
    p.fine("a failed build is told")
    tool.with_name("broken").unlink()
    c.type("/play")
    at = c.wait_for("Dolphin is starting", at, 15)
    once = f"--ap-seed {file} --play\n"
    p.expect("the game is built and started", ran.read_text(encoding="utf-8"), once)
    p.game.start(p.worlds["two"][1]["Rallen"]["mark"])
    c.type("/play")
    at = c.wait_for("save your game and close it", at)
    p.game.start(p.build)
    p.game.new_save(p.mark)
    p.game.play()
    c.type("/play")
    at = c.wait_for("Your game is running already", at)
    c.wait_for("Connected to your game")
    c.stop()
    c = opened()                            # again, with the game still running
    c.wait_for("Your game is running already")
    c.wait_for("Connected to your game")
    p.expect("a running game is left alone", ran.read_text(encoding="utf-8"), once)
    c.stop()
    bare = p.folder / "no address.apspectrobes"         # made on somebody's own computer: the window adds --connect (setup.start_client)
    with zipfile.ZipFile(file) as old, zipfile.ZipFile(bare, "w") as new:
        for name in old.namelist():
            data = old.read(name)
            new.writestr(name, json.dumps({**json.loads(data), "server": ""}) if name == "archipelago.json" else data)
    c = opened(bare, "--connect", f"localhost:{p.table.port}")
    c.wait_for("Rallen (Team #1) playing")
    p.fine("the address on the command line is used")


def other_server(p):
    """The right game, but connected to another multiworld's server, or as the other player."""
    table = p.new_table("two")
    p.serve(table)
    p.game.start(p.build)
    p.game.new_save(p.mark)
    p.game.play()
    p.game.do(p.flags[p.bits[0]])
    p.client(table=table).wait_for("build of another multiworld")
    settle()
    p.expect("nothing is sent to another multiworld's server", table.checked(p.me), set())
    p.serve()
    p.client(name="Jeena").wait_for("build of player 1")
    settle()
    p.expect("nothing is sent as the other player", p.table.checked(2), set())


def old_names(p):
    """A game made before the checks had readable names: its server has only the codes, the client shows the names."""
    c = p.started()
    name = next(c["location"] for c in p.seed["checks"] if c["owner"] != p.seed["player"][1] and p.flags[c["location_id"]][0] != "story")
    p.game.do(p.flags[ids.location_name_to_id()[name]])
    at = c.wait_for(readable.location(name))
    p.expect("a found item is told with the readable name", name in "\n".join(c.lines), False)
    p.table.server.wait_for(name)
    p.fine("and that server really has only the code")
    c.type("!missing")
    at = c.wait_for("Missing: ", at)
    settle()
    p.expect("!missing lists readable names", [l for l in c.lines if "WII_" in l][:3], [])
    other = next(c["location"] for c in p.seed["checks"] if c["location"] != name)
    c.type(f"!hint_location {readable.location(other)}")
    p.table.server.wait_for(f"!hint_location {other}")
    p.fine("a hint asked by the readable name reaches the server with its own")


def hints(p):
    """What somebody asked a hint for is written where the randomizer's Tracker looks, and leaves again once it is found."""
    folder = p.folder / "the randomizer"
    tool = folder / "tools" / "randomizer" / "randomize.py"
    tool.parent.mkdir(parents=True)
    tool.touch()
    file = folder / "output" / "hints" / f"{p.build.hex()}.json"

    def said(want):
        end = time.monotonic() + WAIT
        while time.monotonic() < end:
            if file.exists() and want(got := json.loads(file.read_text(encoding="utf-8"))):
                return got
            time.sleep(0.2)
        raise SystemExit(f"FAILED: hints: {file.read_text(encoding='utf-8') if file.exists() else 'no file'}")
    c = p.started()
    c.type(f"/randomizer {folder}")
    said(lambda got: got == [])
    p.fine("no hints yet: an empty list")
    ours, theirs = (next(ch for ch in p.seed["checks"] if (ch["owner"][0] == p.me) == own and
                         p.flags[ch["location_id"]][0] != "story") for own in (True, False))
    for ch in (ours, theirs):
        p.table.server.type(f"/hint_location {p.seed['player'][1]} {readable.location(ch['location'])}")
    got = said(lambda got: len(got) == 2)
    p.expect("both hinted checks are there", {h["location"] for h in got}, {ours["location_id"], theirs["location_id"]})
    text = {h["location"]: h["item"] for h in got}
    p.expect("our own item is ours", " for you" in text[ours["location_id"]], True)
    p.expect("another's item says whose", f" for {theirs['owner'][1]}" in text[theirs["location_id"]], True)
    p.game.do(p.flags[theirs["location_id"]])
    said(lambda got: [h["location"] for h in got] == [ours["location_id"]])
    p.fine("a hint leaves once its check is done")


old_names.world = "old"
PARTS = (old_names, wrong_games, every_flag, story_first_half, story_second_half, lost_connection, received, older_save, death_link, traps, double_click, other_server, hints)


def run(part, folder, worlds, show):
    """Run one part: (its name, what it said, None or what went wrong)."""
    p = Part(folder / part.__name__, worlds, show, getattr(part, "world", "one"))
    try:
        part(p)
        return part.__name__, p.said, None
    except (SystemExit, Exception) as e:
        return part.__name__, p.said, str(e) if isinstance(e, SystemExit) else traceback.format_exc()
    finally:
        for program in p.programs:
            program.stop()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("parts", nargs="*", help="only these: " + ", ".join(f.__name__ for f in PARTS))
    ap.add_argument("--log", action="store_true", help="also show what the clients and servers print")
    args = ap.parse_args()
    if not (ap_check.COPY / "ArchipelagoServer.exe").exists():
        raise SystemExit("No test copy of Archipelago with its server: run ap_check.py --copy-from INSTALL_FOLDER")
    if unknown := set(args.parts) - {f.__name__ for f in PARTS}:
        raise SystemExit(f"No such part: {', '.join(sorted(unknown))}")
    parts = [f for f in PARTS if not args.parts or f.__name__ in args.parts]
    # what the copy's clients remember: a real randomizer's folder there would make double_click() start Dolphin
    (ap_check.COPY / "_persistent_storage.yaml").unlink(missing_ok=True)
    players = {"a.yaml": ap_check.yaml("Rallen", ap_check.GAME, {"fossil_spots": True, "mineral_spots": True, "death_link": True, "trap_link": True,
                                                                         "start_inventory": {"Cosmokey": 1, "Lost Memo 5": 2}}),
               "b.yaml": ap_check.yaml("Jeena", ap_check.GAME, {"death_link": True})}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        coded = [make_old(folder, players)] if old_names in parts else []
        apworld.pack(ap_check.COPY / "custom_worlds")
        trapped = {"a.yaml": ap_check.yaml("Rallen", ap_check.GAME, {"trap_percentage": 100, "trap_link": True}),
                   "b.yaml": ap_check.yaml("Jeena", ap_check.GAME, {"trap_link": True})}
        with ThreadPoolExecutor(len(PARTS)) as pool:
            one, two, three, four = pool.map(lambda w: make(folder / w[0], *w[1:]),
                                       (("one", 11, players), ("two", 12, players), ("three", 13, trapped), ("four", 14, players)))
            # the seeds are the same every time: forget what their last check's clients remember (only these seeds), or its traps count as happened already
            for _, seeds in (one, two, three, four, *coded):
                for ap_file in seeds.values():
                    for old in (ap_check.COPY / "spectrobes_origins").glob(f"{ap_file['mark'].hex()}*.json"):
                        old.unlink()
            for part in parts:
                (folder / part.__name__).mkdir()
            results = pool.map(lambda f: run(f, folder, {"one": one, "two": two, "three": three, "four": four, **{"old": w for w in coded}}, args.log), parts)
            failed = 0
            for name, said, wrong in results:
                print(name, *said, *([wrong] if wrong else []), sep="\n", flush=True)
                failed += bool(wrong)
    if failed:
        raise SystemExit(f"{failed} of {len(parts)} parts failed")
    print("The client passed every part")


if __name__ == "__main__":
    main()
