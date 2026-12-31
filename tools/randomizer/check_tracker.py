"""The check tracker without its window: which checks are done, which can be reached now, what the rest needs (library).

What it does:
  Seed(folder) reads the last build's fill.json: its checks, its item at each one and its logic table.
  Seed.look(mem) reads the running game once: the story step, the finished checks and the items held.
  Seed.view(held) sorts every check into DONE, NOW (reachable), STORY (reachable once the story is
  played further) and LATER; Seed.first and Seed.needs name what a LATER check still waits for.
  Seed.todo(held, states) says which child Spectrobe a NOW check still needs in the search team.
  Seed.coming(held) names the gifts that the next story step gives: they are NOW too.
  Seed.doors lists the ways out of each area. With shuffled doors, where one leads counts as unknown until
  look() has seen the player go through it; DoorNotes keeps those between two starts of the program.

  Seed.read_hints() gives the Archipelago hints about this seed's checks, which the client saved.

How to run:
  Nothing to run on its own: the settings window's Tracker tab (tracker_tab.py) uses it.

Notes:
  It only reads the game's memory, never writes. A build from an Archipelago seed is recognised by its
  mark, and so are its saves. A normal build has no mark, so any save loaded in the game counts as this seed's.
  Items held = what the finished checks gave, plus everything the save ever had in its inventory, plus
  the species in its log book, its Lab and its team (so items from other players and starting items count too).
  Doc: docs/randomizer/check-tracker.md.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import json
import re
import struct
import threading
import zlib

from live import ap_game, game_ram as ram, sparkles
from randomizer import ids, logic_table as logic, names, warp_layout, warp_shuffle
from randomizer.gamedata import PROJECT, LxmfDatabase, game_hit
from randomizer.evolution import lines
from randomizer.logic import child_names, species_elements
from randomizer.placed_items import CLEANED_BOXES, row_names
from research import exits, items

DONE, NOW, STORY, LATER = "done", "now", "story", "later"
FACTS = PROJECT / "apworld" / "spectrobes_origins" / "data" / "facts.json"
DOORS_FILE = "tracker_doors.json"        # beside the build's folder: which doors were used, per seed
HINTS_FOLDER = "hints"                   # beside it too: the Archipelago client writes <seed's mark>.json there (client.py save_hints)
CLEANED = " (cleaned fossil)"
FOSSIL = re.compile(r"S(\d{3}) ")
FIRST_STEP = (1, 0, 0)
# Modes in which the save can be read though the player isn't walking: a talk, the Cosmo menu, an "Obtained:" box
PAUSED_MODES = {16, 28, 34}         # docs/game/area-warp.md, *Mode server*
FOLLOWING = "Following your save."
AWAY = "The game is running. Waiting for you to load a save or start a new game."
# Where the player has a child Spectrobe of some kind, best first. Slots 0-5 are the children of the team
# (docs/game/game-code.md, ChildGroup_Get); any of them can be called while walking (Z + left/right), the ones in the lab can't
TEAM, LAB, FOSSIL_ONLY = "team", "lab", "fossil"
TEAM_CHILDREN = 6
TO_DO = {LAB: "put one in your search team", FOSSIL_ONLY: "awaken your fossil first", None: "you have none right now"}
SMITH_LINE = 13                     # the blacksmith's story line: 1.1.0, 1.2.0 and 1.3.0 = he asks for his 1st, 2nd, 3rd child
ORDINAL = {1: "1st", 2: "2nd", 3: "3rd"}


class NoSeed(Exception):
    """There is no build to track; the text says why, for the player."""


class Held:
    """What one look at the save shows. done: names of finished checks; items: rule names held;
    step: the story step; stage: the area the player is in, or None; doors: the shuffled doors used so far;
    children: {species: TEAM | LAB | FOSSIL_ONLY}, None if not looked at; shown: how many children the blacksmith has seen."""

    def __init__(self, done=(), items=(), step=FIRST_STEP, stage=None, finished=False, doors=(), children=None, shown=0):
        self.done, self.items, self.step = frozenset(done), frozenset(items), tuple(step)
        self.stage, self.finished, self.doors = stage, finished, frozenset(doors)
        self.children, self.shown = children, shown

    @property
    def key(self):
        """The same for two looks that show the same progress."""
        return self.done, self.items, self.step, self.doors, frozenset((self.children or {}).items()), self.shown


def places(db, table):
    """{check: (x, z, height)} on the area's map. Checks without one fixed place (story gifts) are left out."""
    rows = {r["source"].split(";")[0]: r["where"] for r in items.script_rows(db)}
    spots, out = {}, {}
    cubes = {f"{script}: {event}": (stage, event) for stage, event, how, _, script, _ in logic.CUBES if how is None}
    for loc in table["locations"]:
        if loc["kind"] in logic.DIG_KINDS:
            stage, spot = loc["source"].partition(",")[0].split()[:2]
            if stage not in spots:
                spots[stage] = {s[0]: s[1] for s in sparkles.spots(db, stage)}
            at = spots[stage].get(spot)
        elif loc["source"] in cubes:                    # a gift in the table, but dug: Expansion Cubes 3 and 4
            stage, spot = cubes[loc["source"]]
            at = game_hit(sparkles.stages()[stage][1]).position(spot)
        else:
            # an NPC who stands in several places over the story has no one place to show
            found = set(re.findall(r"\((-?\d+), (-?\d+), (-?\d+)\)", rows.get(loc["source"], "")))
            at = [float(v) for v in found.pop()] if len(found) == 1 else None
        if at:
            out[loc["name"]] = (at[0], at[2], at[1])
    return out


def name_every_child(table, items, elements):
    """Put every species' fossil into the table's rules for "a child of this property" and "this species", in place.
    The table leaves out fossils that no check of the unchanged game gives (Tekka, and Komainu, whom every new game
    starts with), so having one of those would not count."""
    fossils = {n[:4]: n for n in sorted(items, reverse=True) if FOSSIL.match(n)}
    for e in table["events"]:
        kind, _, prop = e["item"].partition(": ")
        species = ([s for s in fossils if elements.get(s, (None,))[0] == prop] if kind == "Child" else
                   [e["item"][8:]] if e["item"].startswith("Species ") else [])
        if species and e["rule"]:
            named = {n[:4] for n in logic.rule_names(e["rule"])}
            e["rule"] = [*e["rule"], *(fossils[s] for s in sorted(species) if s in fossils and s not in named)]


def children(mem, bag, fossil_rows, child_rows):
    """{species: TEAM | LAB | FOSSIL_ONLY}: the child Spectrobes and fossils the player has right now. Adults and evolved
    ones don't count. bag: the inventory's entries; fossil_rows: {item row: species}; child_rows: {creature row: species}."""
    out = {s: FOSSIL_ONLY for row, s in fossil_rows.items() if struct.unpack_from(">I", bag, 12 * row + 4)[0]}
    places = ram.read_save(mem, ram.CLEANED, 16 * ram.CLEANED_PLACES)          # those lie in the Lab, not in the bag
    lying = {f"S{n - 1:03d}" for n, in struct.iter_unpack(">I12x", places)}
    out.update(dict.fromkeys(lying & set(child_rows.values()), FOSSIL_ONLY))    # number 35 there is a block with only minerals
    room = (ram.SLOTS - ram.SPECTROBES) // ram.SPECTROBE_RECORD                 # the records end where the slots begin
    save = ram.read_save(mem, ram.SPECTROBES, ram.SLOTS - ram.SPECTROBES + 4 * room)
    slots = struct.unpack_from(f">{room}I", save, ram.SLOTS - ram.SPECTROBES)
    for slot in reversed(range(room)):                                          # the team last, so that it wins
        if 0 < slots[slot] <= room:
            species = child_rows.get(struct.unpack_from(">I", save, (slots[slot] - 1) * ram.SPECTROBE_RECORD)[0])
            if species:
                out[species] = TEAM if slot < TEAM_CHILDREN else LAB
    return out


class DoorNotes:
    """Which shuffled doors the player has been through, per seed, and two tick boxes of the tab: whether it shows where
    they lead (`show`) and where the story goes next (`story`, off until the player wants it).
    Kept in a file, so they are still there after a restart. The window and its thread both use it."""

    def __init__(self, path):
        self.path, self.lock = Path(path), threading.Lock()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.show, self.story = bool(data["show"]), bool(data.get("story", False))
            self._used = {str(k): [str(d) for d in v] for k, v in data["used"].items()}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            self.show, self.story, self._used = True, False, {}

    def used(self, seed):
        with self.lock:
            return frozenset(self._used.get(seed, ()))

    def add(self, seed, door):
        with self.lock:
            if door not in self._used.setdefault(seed, []):
                self._used[seed].append(door)
                self._write()

    def set_show(self, show):
        with self.lock:
            self.show = bool(show)
            self._write()

    def set_story(self, story):
        with self.lock:
            self.story = bool(story)
            self._write()

    def _write(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            new = self.path.with_name(self.path.name + ".new")      # so a crash never leaves half a file
            new.write_text(json.dumps({"show": self.show, "story": self.story, "used": self._used}, indent=1), encoding="utf-8")
            new.replace(self.path)
        except OSError:
            pass            # they are still known until the window closes


class Door:
    """One way out of an area. place: (x, z, height); to: the region it leads to; id: None if it leads where it always
    does, else the shuffled door's name (a door and the way back to it share one: whoever knows one knows both)."""

    def __init__(self, place, to, id):
        self.place, self.to, self.id = place, to, id


class Seed:
    """The last build in `folder` (output/randomizer), ready to be compared with a save. notes: a DoorNotes."""

    def __init__(self, folder, db=None, notes=None):
        path = Path(folder) / "fill.json"
        if not path.exists():
            raise NoSeed("There is no build with checks yet. Build one on the Randomizer tab.")
        data = json.loads(path.read_text(encoding="utf-8"))
        if "table" not in data:
            raise NoSeed("The last build was made by an older version of the randomizer. Build the seed again to track it.")
        self.seed, self.table = data["seed"], data["table"]
        logic.add_later_rules(self.table)                           # a build from before those rules
        logic.any_axe(self.table)
        db = db or LxmfDatabase()
        item_rows = row_names(db)
        self.elements, self.child_names = species_elements(db), child_names()
        name_every_child(self.table, item_rows.values(), self.elements)
        self.child_rows = {forms[0]: name[:4] for name, forms in lines(db).items()}
        self.fossil_rows = {row: n[:4] for row, n in item_rows.items() if FOSSIL.match(n) and row not in CLEANED_BOXES}
        self.build = bytes.fromhex(data.get("ap_build", ""))        # empty: not an Archipelago seed
        self.placed = {l["location"]: l for l in data["locations"]}
        self.checks = [l for l in self.table["locations"] if l["shuffled"]]
        self.titles = {c["name"]: names.title(c["name"]) for c in self.checks}      # short names for the list
        self.areas = {}                                              # region: its checks, in the table's order
        for c in self.checks:
            self.areas.setdefault(c["region"], []).append(c)
        known = json.loads(FACTS.read_text(encoding="utf-8"))["flags"]
        spots = ap_game.spot_flags(ids.location_name_to_id())
        flags = {**{n: tuple(f) for n, f in known.items()}, **{n: ("dig", k) for n, k in spots.items()}}
        self.flags = {l["name"]: flags[l["name"]] for l in self.table["locations"] if l["name"] in flags}
        everything = self.table["entrances"] + self.table["locations"] + self.table["events"]
        self.events = {e["item"] for e in self.table["events"]}
        self.wanted = set().union(*(logic.rule_names(x["rule"]) for x in everything)) - self.events
        self.told = dict(self.table, events=[e for e in self.table["events"] if not e["item"].startswith("Story ")])
        self.fossils = {n: int(m[1]) for n in self.wanted if (m := FOSSIL.match(n))}
        self.order = {}         # {item: (its progressive group, which copy)}; the four Expansion Cubes share a name: the first
        for g, p in self.table["progressive"].items():
            for i, n in enumerate(p["names"]):
                self.order.setdefault(n, (g, i + 1))
        self.rows = {row: n for row, n in item_rows.items() if n in self.wanted}
        self.copies = {p["rows"][0]: p["names"] for p in self.table["progressive"].values() if len(set(p["rows"])) == 1}
        self.places = places(db, self.table)
        self.stages = {n: s for s, n in items.area_numbers().items()}
        self._needs, self._swept = {}, (None, None)
        self.notes = notes or DoorNotes(Path(folder).parent / DOORS_FILE)
        self.doors, self._ways = self._read_doors()
        where_to = json.dumps(sorted((e["from"], e["to"], e["source"]) for e in self.table["entrances"]))
        self.key = self.build.hex() or f"{self.seed}-{zlib.crc32(where_to.encode()):08x}"     # whose doors these are
        self.hints_file = Path(folder).parent / HINTS_FOLDER / f"{self.build.hex()}.json"
        self.last = None        # the region the player was in at the look before

    def _read_doors(self):
        """({region: [Door]}, {(region, region it leads to, entrance there): shuffled door's name})."""
        stages = {s.name: s for s in exits.all_stages().values()}
        out, ways, leads = {}, {}, {}
        for e in self.table["entrances"]:
            if m := re.match(r"(\S+) exit (\d+)\b", e["source"]):
                leads[m[1], int(m[2])] = e["to"]
        shuffled = self.table["options"].get("warp_shuffle", "off") != "off"
        warps = {door: leads[door] for door in warp_layout.DOORS} if shuffled else {}
        changes = warp_shuffle.exit_changes(warps)
        door_to = {area: door for door, area in warps.items()}
        parent = {area: door[0] for door, area in warp_layout.VANILLA.items()}
        for (area, n), to in leads.items():
            number, entrance, trigger = stages[area].exits[n][:3]
            usual = logic.region_of(self.stages.get(number))
            door = ((area, n) if (area, n) in warps else
                    door_to[area] if area in door_to and usual == parent[area] else None)
            name = door and f"{door[0]} {door[1]}"
            if name:
                ways[area, to, changes.get((area, n), (number, entrance))[1]] = name
                self.areas.setdefault(area, [])         # shown for its doors, also without a check
            box = stages[area].box(trigger)
            if box:
                place = box[2][0], box[2][2], box[2][1]
                known = out.setdefault(area, [])
                if not any(d.to == to and abs(d.place[0] - place[0]) + abs(d.place[1] - place[1]) < 1 for d in known):
                    known.append(Door(place, to, name))     # the same door can be listed once per version of an area
        return out, ways

    # ---- the running game ----

    def look(self, mem):
        """(text for the player, Held or None if no save of this seed is being played)."""
        if mem.read(ram.MEM1_BASE, 6) != b"RXXE4Q":
            raise OSError("no game")
        running = mem.read(ram.AP_BUILD, ram.AP_BUILD_SIZE)
        if self.build and running != self.build:
            return "The game in Dolphin is not the build of this Archipelago seed.", None
        if not self.build and running[:4] == ap_game.MAGIC:
            return "The game in Dolphin is an Archipelago build, but the last build here is a normal one.", None
        if not self.playing(mem):
            if ram.stage_state(mem)[0] == 0:            # the title screen: the next area is not reached through a door
                self.last = None
            return AWAY, None
        save = ap_game.Save(ram.read_save(mem, *ap_game.SAVE_PART), mem.read(ram.DIG_FLAGS, ram.DIG_FLAGS_SIZE))
        size = 12 * (max([*self.rows, *self.copies, *self.fossil_rows]) + 1)
        bag, book = ram.read_save(mem, ram.INV_ENTRIES, size), ram.read_save(mem, ram.LOGBOOK, 40)
        own = children(mem, bag, self.fossil_rows, self.child_rows)
        stage = self.stages.get(ram.area(mem))
        entrance = ram.stage_state(mem)[1][1]
        if not self.playing(mem) or not save.real:
            return "Reading your save.", None               # it changed while we read
        if self.build and save.mark != self.build[-8:]:
            return "This save was not started in this Archipelago seed's build.", None
        done = {n for n, flag in self.flags.items() if save.done(flag)}
        held = {n for row, n in self.rows.items() if any(struct.unpack_from(">2I", bag, 12 * row + 4))}
        for row, copies in self.copies.items():         # one row, counted: as many of its names
            held |= set(copies[:max(struct.unpack_from(">2I", bag, 12 * row + 4))])
        held |= {n for n, species in self.fossils.items() if ram.bit(book, ram.CHILD_ACTOR + 3 * species) or n[:4] in own}
        chapter, section, _ = save.line(SMITH_LINE)
        self.went(logic.region_of(stage), entrance)
        return FOLLOWING, Held(done, held | self.given(done), save.line(0), stage, save.finished, self.notes.used(self.key),
                               own, section - 1 if chapter else 0)

    def went(self, region, entrance):
        """The player is in this region now, having come in at this entrance: note the shuffled door, if it was one.
        The area before and the entrance must both fit, so other ways to travel (ship, story, loading a save) don't count."""
        if region != self.last:
            door = self._ways.get((self.last, region, entrance))
            if door:
                self.notes.add(self.key, door)
            self.last = region

    def where(self, mem):
        """(region, x, z, height, the way he faces in degrees: 0 = +z, 90 = +x) of the played character, or None."""
        state, (area, _), _ = ram.stage_state(mem)
        if state != ap_game.IN_AREA:
            return None
        try:
            x, y, z = struct.unpack(">3f", mem.read(ram.find_position(mem), 12))
        except ram.PositionNotFound:
            return None
        return logic.region_of(self.stages.get(area)), x, z, y, ram.facing(mem)

    @staticmethod
    def playing(mem):
        """An area is loaded and the player is in it, a menu or talk open or not (not the title screen, not while loading)."""
        return (ram.stage_state(mem)[0] == ap_game.IN_AREA and ram.area(mem) != 0
                and bool((ap_game.PLAY_MODES | PAUSED_MODES) & set(ram.modes(mem))))

    def given(self, done):
        """The items these checks gave this player."""
        have = set()
        for name in done:
            got = self.placed.get(name)
            if got and got["item"] and "owner" not in got:
                logic.gain(self.table, have, got["item"])
        return have & self.wanted

    # ---- what can be reached ----

    def passed(self, held):
        """The story events the save has already been through."""
        return {e for e in self.events if e.startswith("Story ") and logic.step(e[6:]) <= held.step}

    def view(self, held):
        """{check: DONE | NOW | STORY | LATER}. A check for a child Spectrobe the player doesn't have yet is LATER,
        even though the fossil for it can be dug."""
        have = held.items | self.passed(held)
        now, waiting, *_ = self.sweeps(held)
        ever = {l["name"] for l in logic.reachable(self.table, *logic.sweep(self.table, have))}
        return {c["name"]: DONE if c["name"] in held.done else NOW if c["name"] in now
                else STORY if c["name"] in ever and c["name"] not in waiting else LATER for c in self.checks}

    def sweeps(self, held):
        """(checks reachable now, checks that only wait for a child or fossil, what the player has, the gifts among
        the first that the next story step gives), kept per held.
        The logic table counts a child as there once an area that can be reached has its fossils; here it counts
        only once the player has the fossil."""
        if self._swept[0] != held.key:
            have = held.items | self.passed(held)
            def reach(events):
                told = dict(self.told, events=events)
                regions, got = logic.sweep(told, have)
                return {l["name"] for l in logic.reachable(told, regions, got)}, got, regions
            now, owned, regions = reach([e for e in self.told["events"] if not e["item"].startswith("Fossil pool ")])
            now |= self._offered(held, owned, regions)
            coming = self._story_gifts(held, owned, regions) - now
            now |= coming
            self._swept = held.key, (now, reach(self.told["events"])[0] - now, owned, coming)
        return self._swept[1]

    def _offered(self, held, owned, regions):
        """Talks that are on offer from a step the table doesn't have, so that their rule is the next one it has: Kotetsu's
        Cosmo Glove is there from 1.11.0, its rule says 1.11.5."""
        steps, out = sorted(logic.step(e[6:]) for e in self.events if e.startswith("Story ")), set()
        for c in self.checks:
            how, at = logic.GIFT_STEPS.get(tuple(c["source"].split(": ")[:2]), ("", ""))
            if how == ">=" and logic.step(at) <= held.step and c["region"] in regions:
                rounded = next(s for s in steps if s >= logic.step(at))
                if logic.passes(c["rule"], owned | {f"Story {logic.step_text(rounded)}"}):
                    out.add(c["name"])
        return out

    def _story_gifts(self, held, owned, regions):
        """The gifts of the next story step, if its area can be reached and nothing it needs is missing. Their rule is the
        step their own talk sets, so without this they would count as reachable only while they are being given.
        Only gifts whose done flag is that step too (the last Shard's is the step before): a dig spot or another talk opens after it."""
        ahead = sorted((e for e in self.table["events"] if e["item"].startswith("Story ")
                        and logic.step(e["item"][6:]) > held.step), key=lambda e: logic.step(e["item"][6:]))
        have, out, last = set(owned), set(), None
        for e in ahead:
            at = logic.step(e["item"][6:])
            if last and (e["region"] != last[0] or at != (*last[1][:2], last[1][2] + 1)):
                break                           # only a step right behind it in the same area is part of the same talk
            if e["region"] not in regions or not logic.passes(e["rule"], have):
                break
            have.add(e["item"])
            out |= {c["name"] for c in self.checks if c["kind"] == "gift" and c["region"] == e["region"]
                    and e["item"] in logic.rule_names(c["rule"]) and self.flags[c["name"]][:2] == ("story", 0)
                    and self.flags[c["name"]][2:] <= at and logic.passes(c["rule"], have)}
            last = e["region"], at
        return out

    def coming(self, held):
        """The NOW checks that the next step of the story gives."""
        return self.sweeps(held)[3]

    def first(self, name, held):
        """For a LATER check that only waits for a child or fossil: what to do, as text; else "". Never where: the
        tracker doesn't tell where items are."""
        _, waiting, owned, _ = self.sweeps(held)
        if name not in waiting:
            return ""
        loc = next(c for c in self.checks if c["name"] == name)
        out = []
        for want in sorted(logic.rule_names(loc["rule"]) - owned):
            if want.startswith(("Child: ", "Evolved: ", "Species ")):
                kind, _, prop = want.partition(": ")
                out.append("first find its fossil" if want.startswith("Species ") else
                           f"first get {'a child' if kind == 'Child' else 'an evolved one'}: {prop}")
        return "; ".join(out)

    def todo(self, held, states):
        """{check: what to do about its child Spectrobe}, for the NOW checks that need one the search team doesn't have.
        They stay NOW. Not for a log book check, which is the awakening itself."""
        if held.children is None:
            return {}
        out = {}
        for c in self.checks:
            if states[c["name"]] != NOW or c["kind"] == "log book":
                continue
            smith = logic.GIFT_SPECIES.get(tuple(c["source"].split(": ")[:2]), ())
            says = []
            for want in sorted(logic.rule_names(c["rule"])):
                kind, _, prop = want.partition(": ")
                if kind == "Child" and c["kind"] == "deposit" and c["region"] == logic.FAR_DEPOSITS:    # an older build too
                    fits = [s for s in logic.FLYERS if self.elements[s][0] == logic.FAR_PROPERTY]
                    who = f"a flying {logic.FAR_PROPERTY} child"
                elif kind == "Child":
                    fits, who = [s for s in held.children if self.elements.get(s, (None,))[0] == prop], f"{'an' if prop == 'Earth' else 'a'} {prop} child"
                elif want.startswith("Species ") and want[8:] not in smith[:held.shown]:
                    fits, who = [want[8:]], self.child_names[want[8:]]
                else:
                    continue
                have = {held.children.get(s) for s in fits}
                if TEAM not in have:
                    says.append(f"needs {who}: {TO_DO[next((w for w in (LAB, FOSSIL_ONLY) if w in have), None)]}")
            if says:
                out[c["name"]] = "; ".join(says)
        return out

    def needs(self, name, held):
        """What a LATER check still waits for: a smallest set of missing things, as text for the player."""
        have = held.items | self.passed(held)
        loc = next(c for c in self.checks if c["name"] == name)
        key = (held.items, held.step, loc["region"], json.dumps(loc["rule"]))
        if key not in self._needs:
            if len(self._needs) > 2000:
                self._needs.clear()
            self._needs[key] = self._smallest(loc, have)
        return self._needs[key]

    def _smallest(self, loc, have):
        # "a Fire child" says more than one of its many fossils, so single fossils are tried away first
        kinds = {e for e in self.events if e.startswith(("Child: ", "Evolved: "))}
        left = (self.wanted | kinds) - have
        def enough(more):
            regions, got = logic.sweep(self.table, have | more)
            return loc["region"] in regions and logic.passes(loc["rule"], got)
        if not enough(left):
            return "something the logic can't name"
        rank = lambda n: (n not in self.fossils, not n.startswith("Evolved"), not n.startswith("Child"),
                          -self.order.get(n, ("", 0))[1], n)
        for name in sorted(left, key=rank):
            if enough(left - {name}):
                left = left - {name}
        # of a progressive item only the furthest copy matters
        far = {}
        for n in left & set(self.order):
            group, k = self.order[n]
            far[group] = max(far.get(group, (0, "")), (k, n))
        keep = [n for n in left if n not in self.order or far[self.order[n][0]][1] == n]
        return ", ".join(sorted(map(self.word, keep)))

    def word(self, name):
        kind, _, prop = name.partition(": ")
        if kind == "Child":
            return f"a child Spectrobe ({prop})"
        if kind == "Evolved":
            return f"an evolved Spectrobe ({prop})"
        if name in logic.AXES:
            return "any axe"                # only the door to the KOG_SHIELD fight asks for one, and it takes each of them
        if name in self.order:
            group, k = self.order[name]
            return f"{name} ({ORDINAL.get(k, f'{k}th')} {group})"
        return name

    # ---- words for the list ----

    def item_at(self, name):
        """What a check held (only ever shown once it is done)."""
        got = self.placed[name]
        return f"{got['their_item']} for {got['owner']}" if "owner" in got else str(got["item"] or "nothing")

    def read_hints(self):
        """{check: "Hookshot for Jeena"} of the hints that somebody in the multiworld asked for. None while there is no file."""
        if not self.build:
            return None
        try:
            given = json.loads(self.hints_file.read_text(encoding="utf-8"))
            names_of = {number: name for name, number in ids.location_name_to_id().items()}
            return {name: str(h["item"]) for h in given if (name := names_of.get(h["location"])) in self.titles}
        except (OSError, ValueError, TypeError, KeyError):
            return None

    def area_name(self, region):
        return names.area(region)

    def planets(self):
        """[(planet, [its regions that have checks])] in story order."""
        out = [(p[0], [r for r in self.areas if r.startswith(p[1] + "_")]) for p in logic.PLANETS]
        return [(p, regions) for p, regions in out if regions]
