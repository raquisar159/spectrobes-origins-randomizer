"""The Archipelago client: watches the game in Dolphin and tells the server which checks are done.

Archipelago's own client framework (CommonClient) does the connection, the reconnecting and the window. What the
game says comes from ap_game.py, one of the randomizer's own files, copied in when the .apworld is built. Windows
only, because that is how the game's memory is read (dolphin_mem.py).

The window shows little on purpose: connecting and disconnecting, items sent and received,
deaths, and what the player has to do something about. Everything else goes to the log file only (note()).

Opened with an .apspectrobes file (double-click), it first has the randomizer build the game and start it (build_game.py).

For tests (ap_client_check.py): --ram-file FILE reads a file instead of Dolphin.
"""
import asyncio
import copy
import json
import logging
import os
import sys
import threading
import time
from pathlib import Path

from CommonClient import ClientCommandProcessor, CommonContext, get_base_parser, gui_enabled, logger, server_loop
from MultiServer import mark_raw
from NetUtils import ClientStatus
import Utils

from . import ap_boxes, ap_game, ap_traps, build_game
from .data_files import FACTS, IDS, world_version
from .world import NAMES

GAME = "Spectrobes Origins"
NAME = "Spectrobes: Origins Client"
STARTING = -2                       # the "location" of a starting item, as the server says it
LOOK_EVERY = 1.0                    # seconds between two looks at the game (tests: four a second)
PRIORITY = {20: " (not wanted now)", 30: " (wanted soon)"}      # what the receiver said about a hint (Archipelago's HintStatus)
DEATHS_EVERY = 0.1                  # the same for death link and traps
ITEM_NAMES = {number: name for name, number in IDS["items"].items()}
CHECK_NAMES = {NAMES.location(name): number for name, number in IDS["locations"].items()}      # readable, as shown
FLAGS = ap_game.location_flags(FACTS["flags"], IDS["locations"])


def attach_dolphin():
    from .dolphin_mem import Dolphin        # Windows only: not needed to generate seeds
    return Dolphin()


def keep_in_front(title, seconds=3.0, wait=15.0):
    """Lift our own window with this title above the others, for `seconds` from when it opens. The file window opens while the
    client's window does, and whichever is later covers the other."""
    import ctypes
    from ctypes import wintypes
    user = ctypes.WinDLL("user32")
    user.FindWindowW.argtypes, user.FindWindowW.restype = [wintypes.LPCWSTR] * 2, wintypes.HWND
    user.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, *[ctypes.c_int] * 4, wintypes.UINT]
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    end, seen = time.monotonic() + wait, False
    while time.monotonic() < end:
        window, owner = user.FindWindowW("#32770", title), wintypes.DWORD()     # #32770: Windows' own dialogs
        if window:
            user.GetWindowThreadProcessId(window, ctypes.byref(owner))
        if window and owner.value == os.getpid():
            if not seen:
                end, seen = time.monotonic() + seconds, True
            for place in (-1, -2):          # above everything, then an ordinary window again, still on top
                user.SetWindowPos(window, place, 0, 0, 0, 0, 0x4013)    # not moved, resized, activated or waited for
        elif seen:
            return                          # answered already
        time.sleep(0.25)


FOLDER = "randomizer folder"        # where Archipelago's own storage keeps it


class Commands(ClientCommandProcessor):
    def _cmd_play(self):
        """Build the game from your .apspectrobes file and start it in Dolphin."""
        Utils.async_start(self.ctx.play(), name="build")

    @mark_raw                       # the text as typed: else the \ of a Windows path get lost
    def _cmd_randomizer(self, place=""):
        """Say where the randomizer is: /randomizer C:\\path\\to\\Spectrobes Randomizer.exe (or its project folder)."""
        self.ctx.set_randomizer(place.strip('" '))

    def _cmd_deathlink(self):
        """Turn death link on or off, until the client is closed."""
        self.ctx.set_death_link(not self.ctx.death_link)


    def _cmd_traplink(self):
        """Turn trap link on or off, until the client is closed."""
        self.ctx.set_trap_link(not self.ctx.trap_link)


def note(text):
    """A line for the log file only (Archipelago's logs folder)."""
    logging.getLogger("FileLog").info(text, extra={"NoStream": True})


def order_file(room, kind=""):
    """Where the order of a seed's received items is kept, or (kind "-traps") the traps that already happened, or (kind
    "-dug") the dig spots seen dug: a small file in Archipelago's folder."""
    return Path(Utils.user_path("spectrobes_origins", f"{room.build.hex()}{kind}.json"))


def load_order(room, kind=""):
    try:
        return json.loads(order_file(room, kind).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def save_order(room, order, kind=""):
    write_file(order_file(room, kind), order)


def write_file(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_suffix(".new")          # so that a crash while writing leaves the old one
    new.write_text(json.dumps(data), encoding="utf-8")
    new.replace(path)


def dolphin_open():
    from .dolphin_mem import dolphin_pids
    try:
        return bool(dolphin_pids())
    except (OSError, SystemExit):
        return False


class SpectrobesOriginsContext(CommonContext):
    command_processor = Commands
    game = GAME
    items_handling = 0b111          # all items for us; our own finds are in the game itself, but for our own traps
    want_slot_data = True
    server_names = {}               # the server's own name of each check, where it isn't the one we show: {ours, small: its}

    def __init__(self, server_address, password, attach=attach_dolphin):
        super().__init__(server_address, password)
        self.attach = attach
        self.look_every = LOOK_EVERY if attach is attach_dolphin else LOOK_EVERY / 4
        self.multiworld = None      # the server's seed name
        self.watcher = None         # looks at the game for the seed we are (or were last) connected to
        self.done = set()           # checks seen done in that seed: kept, so neither Retry nor a lost connection undoes one
        self.beaten = False         # its last boss was seen beaten
        self.dug = set()            # its random dig spots seen dug, also in earlier sessions: an older save gets them back
        self.lacked, self.older = set(), set()      # those the save lacked and we haven't told of, those it lacked at the last look
        self.sent = set()           # what this connection was told
        self.file = None            # the player's .apspectrobes file, if we were opened with one
        self.building = False
        self.death_link = False     # from the player's settings, then as /deathlink left it
        self.trap_link = False      # the same, /traplink
        self.traps = None           # makes the traps happen (ap_traps.py), for the same seed as the watcher
        self.boxes = None           # opens the game's item boxes for received items (ap_boxes.py), likewise
        self.noted = None           # the last thing the game did, as in the log file
        self.warned = None          # the last wrong game or save the player was told about
        self.in_game = False        # the player was told that the game is connected
        self.told = 0               # how many received items were shown: after Retry the same ones are given again
        self.problem = None         # the last trouble with a received item

    # ---- the server ----

    def update_game(self, game_package, game):
        """The names a server uses. A game made with an older version has codes for our checks (WII_SOUGEN KASEKI_03): show the
        readable names of the same IDs instead."""
        super().update_game(game_package, game)
        if game == GAME:
            theirs = {number: name for name, number in game_package["location_name_to_id"].items()}
            self.server_names = {name.lower(): theirs[number] for name, number in CHECK_NAMES.items()
                                 if theirs.get(number, name) != name}
            self.location_names.update_game(game, {**game_package["location_name_to_id"], **CHECK_NAMES})

    def on_user_say(self, text):
        """What the player typed for the server: "!hint_location Dawn Bridge: Stone Marker" with the name that server knows."""
        command, _, name = text.partition(" ")
        if command.lower() == "!hint_location":
            name = self.server_names.get(name.strip().lower(), name)
            text = f"{command} {name}"
        return super().on_user_say(text)

    async def server_auth(self, password_requested=False):
        if password_requested and not self.password:
            await super().server_auth(password_requested)
        await self.get_username()
        await self.send_connect(game=self.game)

    def on_package(self, cmd, args):
        if cmd == "RoomInfo":
            self.multiworld = args["seed_name"]
        elif cmd == "Connected":
            self.sent = set()
            self.items_received = []        # the server sends the whole list next; never one seed's items to another
            self.finished_game = False      # said again on every connection: harmless, and never lost
            self.warned = self.problem = None
            self.join(args["slot_data"])
            self.set_notify(self.hints_key)     # the answer comes as "Retrieved", every change as "SetReply"
        elif cmd == "Retrieved" and self.hints_key in args.get("keys", {}) or cmd == "SetReply" and args.get("key") == self.hints_key:
            self.save_hints()
        elif cmd == "Bounced" and "TrapLink" in args.get("tags", ()):
            self.on_trap_link(args.get("data") or {})

    def join(self, slot_data):
        """Watch the game for this seed and player; what was seen for another one is forgotten."""
        made = slot_data.get("world_version")
        if made != world_version():
            self.watcher = self.traps = self.boxes = None
            logger.warning(f"This seed was made with version {made} of the Spectrobes: Origins world, but yours is version "
                           f"{world_version()}. Install the .apworld the seed was made with.")
            return
        room = ap_game.Room(self.multiworld, self.slot, slot_data)
        if self.watcher is None or self.watcher.room.build != room.build:
            self.done, self.beaten, self.in_game, self.told = set(), False, False, 0
            self.watcher = ap_game.Watcher(room, FLAGS, self.attach, FACTS["gives"], load_order(room), FACTS["boxes"])
            self.boxes = ap_boxes.Boxes(self.watcher)
            self.dug = set(load_order(room, "-dug"))
            self.lacked, self.older = set(), set()
            self.locations_info.clear()
            self.traps = ap_traps.Traps(FACTS["traps"], self.watcher, load_order(room, "-traps"))
            self.death_link = bool(slot_data.get("death_link"))
            self.trap_link = bool(slot_data.get("trap_link"))
        if self.death_link:
            self.set_death_link(True, note)
        if self.trap_link:
            self.set_trap_link(True, note)

    # ---- hints, for the randomizer's Tracker ----

    @property
    def hints_key(self):
        """The server's name for the list of hints that this player gave or got."""
        return f"_read_hints_{self.team}_{self.slot}"

    def hinted(self):
        """[{"location": ID, "item": "Hookshot for Jeena"}] of the hints that name one of our checks."""
        out = []
        for hint in self.stored_data.get(self.hints_key) or ():
            if hint["finding_player"] == self.slot and not hint["found"]:
                to = hint["receiving_player"]
                item = self.item_names.lookup_in_slot(hint["item"], to)
                owner = "you" if to == self.slot else self.player_names.get(to, f"player {to}")
                out.append({"location": hint["location"], "item": f"{item} for {owner}" + PRIORITY.get(hint.get("status"), "")})
        return sorted(out, key=lambda h: h["location"])

    def save_hints(self):
        """Write them where the Tracker reads them, once we know which randomizer the player has."""
        folder = build_game.find(Utils.persistent_load().get(GAME, {}).get(FOLDER))
        if not (folder and self.watcher and self.hints_key in self.stored_data):
            return
        try:
            write_file(build_game.hints_folder(folder) / f"{self.watcher.room.build.hex()}.json", self.hinted())
        except OSError as e:
            note(f"The hints for the Tracker could not be saved: {e}")

    def set_death_link(self, on, say=logger.info):
        self.death_link = on
        if self.watcher:
            self.watcher.deaths.forget()
        Utils.async_start(self.update_death_link(on), name="death link")
        say("Death link is on: when you die, so do the others who have it on, and the other way round. "
            "/deathlink turns it off." if on else "Death link is off.")

    def on_deathlink(self, data):
        super().on_deathlink(data)              # shows who died
        if self.death_link and self.watcher:
            self.watcher.deaths.receive()

    def set_trap_link(self, on, say=logger.info):
        self.trap_link = on
        self.tags = self.tags | {"TrapLink"} if on else self.tags - {"TrapLink"}
        if self.server and not self.server.socket.closed:
            Utils.async_start(self.tell_tags(), name="trap link")
        say("Trap link is on: when a trap strikes you, the others who have it on get one too, and the other way round. "
            "/traplink turns it off." if on else "Trap link is off.")

    async def tell_tags(self):
        """Tell the server which links are on, as they are when this runs: set_death_link's task may have changed them
        since it was started, and a list made too early would switch death link off again."""
        await self.send_msgs([{"cmd": "ConnectUpdate", "tags": list(self.tags)}])

    def on_trap_link(self, data):
        """Another player's trap (the server also sends us our own). One that comes while the game is closed is dropped."""
        source, name = data.get("source"), data.get("trap_name")
        if self.trap_link and self.in_game and self.traps and source != self.player_names.get(self.slot):
            taken = isinstance(name, str) and self.traps.link(name, str(source))
            note(f"Trap link: {name} from {source}" + ("" if taken else ", which we don't have"))

    async def tell_trap(self, trap):
        """A trap happened: say so, and send it on, unless it came by trap link itself (or it would go round forever)."""
        name, location, finder = trap
        if location is None:
            logger.info(f"{name}! (trap link, from {finder})")
            return
        who = "your own" if finder == self.slot else f"from {self.player_names.get(finder, f'player {finder}')}" if finder \
            else "from the server"
        logger.info(f"{name}! ({who})")
        if self.trap_link and self.online:
            await self.send_msgs([{"cmd": "Bounce", "tags": ["TrapLink"], "data": {
                "time": time.time(), "source": self.player_names[self.slot], "trap_name": name}}])

    @property
    def online(self):
        return bool(self.server and self.slot is not None and self.watcher)

    # ---- the game ----

    def on_print_json(self, args):
        """The server's lines. Shown: chat, who comes and goes, hints, and items we send or find. An item for us
        gets its line when it is in the game (show_received); the rest is only noted."""
        kind = args.get("type")
        if kind != "Chat":              # the server's own sentences (!missing) hold its names as plain text
            args = {**args, "data": [{**part, "text": NAMES.readable(part["text"])} if part.get("type", "text") == "text" else part
                                     for part in args["data"]]}
        shown = kind not in ("TagsChanged", "Tutorial")
        if kind in ("ItemSend", "ItemCheat"):
            shown = kind == "ItemSend" and args["item"].player == self.slot
        if shown:
            super().on_print_json(args)
        else:
            note(self.rawjsontotextparser(copy.deepcopy(args["data"])))

    def show(self, report):
        """Tell the player when the game connects or disconnects, or isn't the right one."""
        if report.text != self.noted:
            self.noted = report.text
            note(report.text)
        if report.wrong and report.text != self.warned:
            logger.warning(report.text)
        if report.wrong or report.gone or report.ready:         # not while a scene or a loading screen is on
            self.warned = report.text if report.wrong else None
        if report.ready and not self.in_game:
            self.in_game = True
            logger.info("Connected to your game.")
        elif report.gone and self.in_game:
            self.in_game = False
            logger.info("Disconnected from your game.")

    def show_received(self, items, last):
        """The items the game got now, up to number `last` of all: one line each, but none for those given again.
        Those that have an item box when found in the player's own game get it here too, except starting items."""
        for n, (name, location, finder) in enumerate(items, last - len(items)):
            who = f"from {self.player_names.get(finder, f'player {finder}')}" if finder else \
                "(starting item)" if location == STARTING else "from the server"
            (logger.info if n >= self.told else note)(f"Received {name} {who}")
            rows = self.watcher.giver.rows.pop(n, [])
            if n >= self.told and location != STARTING and self.boxes.add(rows):
                note(f"No item box for {name}: enough are waiting")
        self.told = max(self.told, last)

    def received(self, traps=False):
        """All items the server has for us that the client must bring, or all traps: [[name, location, finder]]; None
        without a server."""
        if not self.online:
            return None
        items = [[ITEM_NAMES.get(i.item, f"item {i.item}"), i.location, i.player] for i in self.items_received]
        return [i for i in items if (i[0] in ap_traps.TRAPS) == traps and (traps or i[2] != self.slot)]

    def finds(self):
        """{location ID: the item there if it is our own, None if the client has nothing to give back for it}, as far as
        the server told us. Left out, so those spots stay as they are: an item we don't know, and a cube that isn't
        progressive, since the build gave each a row of its own."""
        out = {}
        for n, item in self.locations_info.items():
            name = ITEM_NAMES.get(item.item)
            if item.player != self.slot or name in ap_traps.TRAPS:
                out[n] = None
            elif name in FACTS["gives"] and name != "Expansion Cube":
                out[n] = name
        return out

    async def mend(self, watcher, report):
        """An older save: remember the spots seen dug, ask what the undug ones held, and say what was put right.
        Only spots the server has too: the same seed may be hosted anew."""
        dug = self.dug | (report.done & watcher.mender.spots.keys())
        if dug != self.dug:
            self.dug = dug
            save_order(watcher.room, sorted(dug), "-dug")
        ask = [n for n in report.unknown if n not in self.locations_info]
        if ask and self.online:
            await self.send_msgs([{"cmd": "LocationScouts", "locations": ask, "create_as_hint": 0}])
        # Told once the save lacks no more of them, or no more can be put right now (storage full). Counted from the save:
        # the game may take one a moment after we stopped waiting for it.
        self.lacked |= report.older
        if self.lacked and (not report.older or report.older == self.older):
            finds, right = self.finds(), self.lacked - report.older
            back = [finds[n] for n in sorted(right) if finds.get(n)]
            if right:
                logger.info(f"Your save was older: {len(right)} dig spots you had dug are marked as dug again"
                            + (f", and you got back what you found there: {len(back)} items." if back else "."))
                note("Given back: " + ", ".join(back))
            self.lacked = set(report.older)
        self.older = report.older

    async def look(self):
        """One look at the game, and send what is new."""
        watcher = self.watcher
        if watcher is None:
            return
        order = watcher.giver.order
        report = await asyncio.to_thread(watcher.poll, self.received(), self.dug & self.checked_locations, self.finds())
        if watcher.giver.order != order:        # remembered over a restart (ap_game.keep_order says why)
            save_order(watcher.room, watcher.giver.order)
        if watcher is not self.watcher:         # connected to another seed meanwhile
            return
        self.show(report)
        if report.given:
            last = watcher.giver.last
            self.show_received(watcher.giver.order[last - len(report.given):last], last)
        if report.problem and report.problem != self.problem:
            logger.warning(report.problem)
        if report.ready:
            self.problem = report.problem
            self.done |= report.done
            self.beaten |= report.finished
            await self.mend(watcher, report)
        if self.online:
            await self.send_new()

    async def send_new(self):
        new = (self.done & self.missing_locations) - self.sent
        if new:
            await self.send_msgs([{"cmd": "LocationChecks", "locations": sorted(new)}])
            self.sent |= new
        if self.beaten and not self.finished_game:
            await self.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])
            self.finished_game = True
            logger.info("You beat the last boss: your goal is reached!")

    async def look_for_death(self):
        if await asyncio.to_thread(self.watcher.died) and self.online:
            await self.send_death(f"{self.player_names[self.slot]} was defeated.")

    async def look_for_traps(self):
        traps = self.traps
        happened = await asyncio.to_thread(traps.look, time.monotonic(), self.received(traps=True))
        if happened and any(trap[1] is not None for trap in happened):
            save_order(traps.watcher.room, traps.fired, "-traps")       # first of all: none twice
        for trap in happened:
            await self.tell_trap(trap)

    async def look_for_boxes(self):
        row = await asyncio.to_thread(self.boxes.look, time.monotonic())
        if row:
            note(f"Opened the item box of row {row}")

    async def watch(self):
        """Look at the game until the client is closed. An error is shown, and the watching goes on."""
        next_look = 0
        while not self.exit_event.is_set():
            links = self.death_link and self.watcher
            try:
                if links:
                    await self.look_for_death()
                if self.traps:
                    await self.look_for_traps()
                if self.boxes:
                    await self.look_for_boxes()
                if time.monotonic() >= next_look:
                    await self.look()
                    next_look = time.monotonic() + self.look_every
            except Exception as e:
                logger.exception(e)
                next_look = time.monotonic() + self.look_every
            try:
                await asyncio.wait_for(self.exit_event.wait(), DEATHS_EVERY if links or self.traps and self.traps.busy
                                       or self.boxes and self.boxes.busy else self.look_every)
            except asyncio.TimeoutError:
                pass

    # ---- building and starting the game ----

    def fits(self, folder):
        """Does this randomizer go with our world's version? If not, the player is told."""
        made = build_game.made_for(folder)
        if made in (None, world_version()):
            return True
        logger.warning(f"The randomizer in \"{folder}\" goes with version {made} of the Spectrobes: Origins world, but "
                       f"yours is version {world_version()}. Choose the matching one.")
        return False

    def set_randomizer(self, place):
        folder = build_game.find(place)
        if not folder:
            logger.warning(f"The randomizer is not in \"{place}\". Choose {build_game.EXE}, or Randomizer.pyw in the project folder.")
            return False
        if not self.fits(folder):
            return False
        Utils.persistent_store(GAME, FOLDER, folder)
        logger.info(f"The randomizer is in {folder}")
        self.save_hints()
        return True

    async def randomizer(self):
        """The randomizer (build_game.find()): remembered, or asked for the first time."""
        folder = build_game.find(Utils.persistent_load().get(GAME, {}).get(FOLDER))
        if not folder or not self.fits(folder):
            place = None
            if gui_enabled:
                logger.info(f"Choose {build_game.EXE} (or Randomizer.pyw, if you have the project folder).")
                title = "The Spectrobes: Origins randomizer"
                if sys.platform == "win32":
                    threading.Thread(target=keep_in_front, args=(title,), daemon=True).start()
                place = await asyncio.to_thread(Utils.open_filename, title, (("Randomizer", (".exe", ".pyw")),))
            if not place or not self.set_randomizer(place):
                raise build_game.CantBuild(f"Where is the randomizer? Type /randomizer and the path of {build_game.EXE}, then /play.")
            folder = build_game.find(place)
        return folder

    def running(self, seed):
        """What Dolphin runs now: "this" seed's build, something "else", or None."""
        try:
            mem = self.attach()
            if mem.read(ap_game.ram.MEM1_BASE, 6) == b"RXXE4Q":
                mark = ap_game.build_mark(seed["multiworld"], seed["player"][0], seed)
                return "this" if mem.read(ap_game.ram.AP_BUILD, len(mark)) == mark else "else"
        except (OSError, SystemExit):
            pass
        return "else" if self.attach is attach_dolphin and dolphin_open() else None

    async def play(self):
        """Build the player's file and start the game, unless it runs already."""
        if self.building:
            logger.info("The game is being built already.")
            return
        self.building = True
        try:
            if not self.file:
                raise build_game.CantBuild(f"Open your {build_game.ENDING} file with the Archipelago Launcher first.")
            seed = build_game.read(self.file)[2]
            here = await asyncio.to_thread(self.running, seed)
            if here == "this":
                logger.info("Your game is running already.")
                return
            if here:        # building replaces the files that game is played from
                raise build_game.CantBuild("Dolphin is open: save your game and close it, then type /play.")
            folder = await self.randomizer()
            logger.info("Building your game...")
            await asyncio.to_thread(build_game.build_and_play, folder, self.file, note)
            logger.info("Dolphin is starting. The first time, choose New Game: only saves started in this build work.")
        except build_game.CantBuild as e:
            logger.warning(str(e))
        except Exception as e:
            logger.exception(e)
        finally:
            self.building = False

    def make_gui(self):
        ui = super().make_gui()
        ui.base_title = f"Archipelago {NAME}"
        return ui


async def run(args):
    attach = (lambda: ap_game.RamImage(args.ram_file)) if args.ram_file else attach_dolphin
    ctx = SpectrobesOriginsContext(args.connect, args.password, attach)
    ctx.auth = args.name
    ctx.server_task = asyncio.create_task(server_loop(ctx), name="server loop")
    if gui_enabled:
        ctx.run_gui()
    ctx.run_cli()
    if args.file:
        ctx.file = args.file
        Utils.async_start(ctx.play(), name="build")
    watching = asyncio.create_task(ctx.watch(), name="game watcher")
    await ctx.exit_event.wait()
    await watching
    await ctx.shutdown()


def launch(*args):
    """Start the client; args as on a command line (see get_base_parser)."""
    import colorama
    from urllib.parse import unquote, urlparse
    Utils.init_logging("SpectrobesOriginsClient", exception_logger="Client")
    parser = get_base_parser(description="Spectrobes: Origins client for Archipelago")
    parser.add_argument("--name", help="player name")
    parser.add_argument("--ram-file", help="for tests: read this file instead of Dolphin's memory")
    parser.add_argument("url", nargs="?", help="archipelago:// link, or an .apspectrobes file: build and start the game too")
    args = parser.parse_args(args)
    args.file = None
    if args.url and args.url.lower().endswith(build_game.ENDING):
        args.file = args.url
        try:
            server, name, _ = build_game.read(args.file)
            args.connect, args.name = args.connect or server, args.name or name
        except build_game.CantBuild:
            pass                            # play() says so in the window
    if args.url and args.url.startswith("archipelago://"):      # "Connect" on the website's room page
        url = urlparse(args.url)
        args.connect = url.netloc.rpartition("@")[2]
        args.name = args.name or (unquote(url.username) if url.username else None)
        if url.password and url.password != "None":
            args.password = unquote(url.password)
    colorama.just_fix_windows_console()
    asyncio.run(run(args))
    colorama.deinit()
