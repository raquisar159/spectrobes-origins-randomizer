"""The settings window's Tracker tab: the last build's checks by area, with a map, following the running game (library).

What it does:
  Left: planets and areas with how many checks are done and how many can be reached now. Right: the
  chosen area's map with a mark per check, the player and the ways out, and its checks with what each
  still needs. About once a second it looks at the game in Dolphin. An item is only named once its check
  is done, and a shuffled door only says where it leads once the player has been through it.

How to run:
  Nothing to run on its own: double-click Randomizer.pyw and choose the Tracker tab.

Notes:
  All thinking is in check_tracker.py and the maps come from area_maps.py; this file only draws.
  Reading Dolphin and the build runs in a thread that talks to the window through a queue. It also runs
  while another tab is shown, so no door is missed, but never during a build. An Archipelago hint is the one
  thing that names an item early: somebody in the multiworld asked for it. Doc: docs/randomizer/check-tracker.md.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import math
import queue
import struct
import threading
import time
import tkinter as tk
from tkinter import ttk

from live import game_ram
from randomizer import area_maps, theme
from randomizer.check_tracker import AWAY, DONE, DOORS_FILE, FOLLOWING, LATER, NOW, STORY, DoorNotes, Held, NoSeed, Seed
from randomizer.gamedata import USER_DIR
from randomizer.logic_table import PLANETS, region_of
from randomizer.story_areas import STONE_MARKER, next_area
from randomizer.theme import px

FOLDER = USER_DIR / "output" / "randomizer"
LOOK_EVERY = 1.0            # seconds between looks at the game
MOVE_EVERY = 0.2            # and between looks at where the player stands, while the tab is shown
NO_GAME_EVERY = 5.0         # while another tab is shown and no game was found
WORDS = {DONE: "Done", NOW: "Reachable now", STORY: "After more story", LATER: "Not yet"}
COLORS = {DONE: "#8c8c8c", NOW: "#1a8a45", STORY: "#2c6fb8", LATER: "#c4562f"}
DARK_COLORS = {DONE: "#9a9da4", NOW: "#5fd08a", STORY: "#7ab8ff", LATER: "#ff9a73"}      # the list's words in the dark look
FIRST = [NOW, STORY, LATER, DONE]       # a mark that stands for several checks shows the first of these
# The map's own colours: (light, dark). "ground": walkable ground the game's own map leaves out (side rooms, hidden corners)
MAP = {"paper": ("#f7f4ec", "#1a1b1e"), "floor": ("#ddd6c6", "#4a4c53"), "ground": ("#ebe6d9", "#313338"),
       "edge": ("#8d8572", "#8b8f99"), "words": ("#000000", "#e6e6e6"), "door": ("#6b4a2b", "#9a6a3c"),
       "door words": ("#6b4a2b", "#e0b080")}
AWAY_LOOKS = 6              # an area load takes 2-3 s: only after this many looks does the text say so
ME = "#d11a7a"
LEVEL_GAP = 150             # between two levels of an area drawn side by side, in the game's own units
MAX_FOUND = 100             # a search lists this many checks at most
GOAL = "#8e4ad0"            # the flag at the area where the story goes on
# The small pictures before an area's name in the list, one letter per pixel: # is coloured, anything else is see-through
ARROW = """\
..#.........
..###.......
..#####.....
...######...
....#######.
.....#######
....#######.
...######...
..#####.....
..###.......
..#........."""
FLAG = """\
.##.........
.########...
.##########.
.##########.
.########...
.#####......
.##.........
.##.........
.##.........
.##.........
.##........."""
BADGE = "#f2c230"           # the "!" on a mark whose check needs a child Spectrobe the search team doesn't have
HINT = "#7a3fd1"            # the "?" on a mark whose check somebody in the multiworld asked a hint for
SAME_MARK = 15              # checks closer than this many pixels share one mark. By design: the marks don't
                            # shrink with the window


class Follower(threading.Thread):
    """Reads the build and the running game; puts ("seed", Seed), ("none", why) and ("look", text, Held) in `out`, and
    ("hints", {check: item}) when they changed, and ("me", where the player is) while `shown` is set. wanted: cleared during a build."""

    def __init__(self, out, folder, attach, wanted, shown, notes):
        super().__init__(daemon=True)
        self.out, self.folder, self.attach, self.wanted = out, Path(folder), attach, wanted
        self.shown, self.notes = shown, notes
        self.stop = threading.Event()
        self.seed, self.mem, self.version, self.hints = None, None, (), {}

    def run(self):
        looked = -NO_GAME_EVERY
        while not self.stop.is_set():
            shown = self.shown.is_set()
            every = LOOK_EVERY if shown or self.mem else NO_GAME_EVERY
            if self.wanted.is_set() and time.monotonic() - looked >= every:
                self.step()
                looked = time.monotonic()
            elif self.wanted.is_set() and shown and self.seed and self.mem:
                self.out.put(("me", self.where()))
            self.stop.wait(min(MOVE_EVERY, LOOK_EVERY))

    def step(self):
        """Load the build if it is a new one, then look at the game once."""
        try:
            stat = (self.folder / "fill.json").stat()
            version = (stat.st_mtime_ns, stat.st_size)
        except OSError:
            version = None
        if version != self.version:
            self.version, self.seed, self.hints = version, None, {}
            try:
                self.seed = Seed(self.folder, notes=self.notes)
                self.out.put(("seed", self.seed))
            except NoSeed as e:
                self.out.put(("none", str(e)))
            except (Exception, SystemExit) as e:        # half-written, or the game files are missing
                self.out.put(("none", f"The last build can't be read ({type(e).__name__}: {e})."))
        if self.seed:
            hints = self.seed.read_hints()
            if hints is not None and hints != self.hints:
                self.hints = hints
                self.out.put(("hints", hints))
            self.out.put(("look", *self.look()))

    def look(self):
        try:
            self.mem = self.mem or self.attach()
            return self.seed.look(self.mem)
        except (OSError, SystemExit, struct.error, IndexError):
            self.mem = self.seed.last = None
            return "The game isn't running in Dolphin.", None

    def where(self):
        try:
            return self.seed.where(self.mem)
        except (OSError, SystemExit, struct.error, IndexError):
            return None             # the next look says what is wrong


def shade(name):
    """A colour of the map, as the window looks now."""
    return MAP[name][theme.dark]


def planet_of(region):
    """The name of a region's planet, or None."""
    return next((p[0] for p in PLANETS if region and region.startswith(p[1] + "_")), None)


class TrackerTab(ttk.Frame):
    """The tab itself. busy(): True while the window builds. folder, attach: other ones in tests."""

    def __init__(self, parent, busy=lambda: False, folder=FOLDER, attach=game_ram.connect):
        super().__init__(parent, padding=px(10))
        self.busy, self.q = busy, queue.Queue()
        self.seed, self.held, self.states, self.area = None, Held(), {}, None
        self.todo = {}              # {check that can be reached: the child Spectrobe to get ready for it}
        self.maps, self.files, self.marks, self.filling = {}, None, [], False
        self.floor = None                           # what the ground on the canvas was drawn from
        self.away = None            # looks since the save was last followed; None: not followed yet
        self.me, self.at, self.exits, self.searching = None, None, [], None
        self.here, self.goal = None, None       # the regions the player was last seen in and where the story goes on
        self.hints = {}             # {check: what an Archipelago hint says is there}
        self.signs = {}             # {row of the area list: the picture before its name}
        self.notes = DoorNotes(Path(folder).parent / DOORS_FILE)
        self.build_widgets()
        self.wanted, self.in_view = threading.Event(), threading.Event()
        self.follower = Follower(self.q, folder, attach, self.wanted, self.in_view, self.notes)
        self.follower.start()
        self.after(200, self.poll)
        self.bind("<Destroy>", self.closed)
        self.bind("<Map>", self.look_for_maps)

    def closed(self, event):
        if event.widget is self:
            self.follower.stop.set()

    # ---- widgets ----

    def build_widgets(self):
        self.status = ttk.Label(self, text="Reading the last build...")
        self.status.pack(anchor="w")
        self.arrow, self.flag = self.picture((ARROW, ME)), self.picture((FLAG, GOAL))
        self.arrow_flag = self.picture((ARROW, ME), (FLAG, GOAL))
        where = ttk.Frame(self)
        where.pack(fill="x", pady=px((4, 0)))
        self.show_goal = tk.BooleanVar(value=self.notes.story)
        ttk.Checkbutton(where, text="Show where the story goes next", variable=self.show_goal,
                        command=self.goal_ticked).pack(side="left")
        self.here_label, self.goal_label = ttk.Label(where, compound="left"), ttk.Label(where, compound="left")
        self.here_label.pack(side="left", padx=px(10))
        self.goal_label.pack(side="left")
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=px((4, 6)))
        self.follow, self.hide_done = tk.BooleanVar(value=True), tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text="Show the area I'm in", variable=self.follow, command=self.go_there).pack(side="left")
        ttk.Checkbutton(bar, text="Hide done checks", variable=self.hide_done, command=self.show_area).pack(side="left", padx=px(10))
        for state in (NOW, STORY, LATER, DONE):
            key = tk.Canvas(bar, width=px(16), height=px(16), highlightthickness=0)
            key.pack(side="left", padx=px((8, 2)))
            self.draw_mark(key, px(8), px(8), state)
            if state == DONE:
                self.done_key = key
            ttk.Label(bar, text=WORDS[state]).pack(side="left")
            if state == NOW:            # the same mark with its "!", beside the plain one
                key = tk.Canvas(bar, width=px(22), height=px(22), highlightthickness=0)
                key.pack(side="left", padx=px((8, 2)))
                self.draw_mark(key, px(9), px(12), NOW)
                self.draw_badge(key, px(9), px(12))
                ttk.Label(bar, text="Needs another child first").pack(side="left")
        self.hint_sign = ttk.Frame(bar)         # shown once there is a hint
        key = tk.Canvas(self.hint_sign, width=px(22), height=px(22), highlightthickness=0)
        key.pack(side="left", padx=px((8, 2)))
        self.draw_mark(key, px(13), px(12), NOW)
        self.draw_hint(key, px(13), px(12))
        ttk.Label(self.hint_sign, text="Hinted").pack(side="left")
        more = ttk.Frame(self)
        more.pack(fill="x", pady=px((0, 6)))
        self.only_now, self.show_doors = tk.BooleanVar(value=False), tk.BooleanVar(value=self.notes.show)
        ttk.Checkbutton(more, text="Only what I can reach now", variable=self.only_now, command=self.show_area).pack(side="left")
        ttk.Checkbutton(more, text="Show where used doors lead", variable=self.show_doors,
                        command=self.doors_ticked).pack(side="left", padx=px(10))
        ttk.Label(more, text="Search all areas:").pack(side="left", padx=px((8, 4)))
        self.search = tk.StringVar()
        ttk.Entry(more, textvariable=self.search, width=24).pack(side="left")
        ttk.Button(more, text="Clear", command=lambda: self.search.set("")).pack(side="left", padx=px(4))
        self.search.trace_add("write", self.search_soon)
        self.found_label = ttk.Label(more)
        self.found_label.pack(side="left", padx=px(4))

        panes = ttk.PanedWindow(self, orient="horizontal")
        panes.pack(fill="both", expand=True)
        left = ttk.Frame(panes)
        self.tree = self.table(left, "tree headings", {"#0": ("Area", 220), "done": ("Done", 60), "now": ("Now", 45)})
        self.tree.bind("<<TreeviewSelect>>", self.area_chosen)
        for event in ("<<TreeviewOpen>>", "<<TreeviewClose>>"):
            self.tree.bind(event, lambda e: self.after_idle(self.mark_areas))       # they come before the row opens or shuts
        panes.add(left, weight=1)
        right = ttk.PanedWindow(panes, orient="vertical")
        panes.add(right, weight=3)
        self.canvas = tk.Canvas(right, width=px(520), height=px(300), background=shade("paper"), highlightthickness=1,
                                highlightbackground=shade("edge"))
        self.canvas.keep_colors = True      # recolor() does it
        self.canvas.bind("<Configure>", lambda e: self.draw_map())
        self.canvas.bind("<Button-1>", self.map_clicked)
        right.add(self.canvas, weight=3)
        below = ttk.Frame(right)
        self.list = self.table(below, "tree headings", {"#0": ("Check", 330), "more": ("Needs / held", 315)})
        self.recolor()
        self.bind("<<ThemeChanged>>", self.recolor)
        self.list.bind("<<TreeviewSelect>>", self.check_chosen)
        right.add(below, weight=2)

    def hint_key(self):
        """The key says what the hint sign means as long as a check that isn't done has one."""
        (self.hint_sign.pack if self.hints else self.hint_sign.pack_forget)(**{"side": "left"} if self.hints else {})

    def recolor(self, _=None):
        """The window went dark or light: what this tab colours itself follows."""
        for state, color in (DARK_COLORS if theme.dark else COLORS).items():
            self.list.tag_configure(state, foreground=color)
        self.canvas.configure(background=shade("paper"), highlightbackground=shade("edge"))
        self.done_key.delete("all")
        self.draw_mark(self.done_key, px(8), px(8), DONE)
        self.draw_map()

    @staticmethod
    def picture(*signs):
        """A small picture of (lines of text, colour) signs side by side: ARROW, FLAG."""
        wide = len(ARROW.split("\n")[0]) + 4                        # a little room before the name
        high = len(ARROW.split("\n"))
        image = tk.PhotoImage(width=px(wide) * len(signs), height=px(high))
        for i, (shape, color) in enumerate(signs):
            rows = shape.split("\n")
            for y in range(px(high)):
                for x in range(px(wide)):
                    if rows[y * high // px(high)][x * wide // px(wide):][:1] == "#":
                        image.put(color, (i * px(wide) + x, y))
        return image

    @staticmethod
    def table(parent, show, columns):
        t = ttk.Treeview(parent, show=show, columns=[c for c in columns if c != "#0"], height=8)
        for c, (title, width) in columns.items():
            t.heading(c, text=title, anchor="w")
            t.column(c, width=px(width), minwidth=px(40), stretch=c in ("#0", "more"))
        bar = ttk.Scrollbar(parent, command=t.yview)
        t.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        return t

    # ---- news from the thread ----

    def poll(self):
        (self.wanted.clear if self.busy() else self.wanted.set)()
        (self.in_view.set if self.winfo_ismapped() else self.in_view.clear)()
        news = {}
        while not self.q.empty():
            kind, *rest = self.q.get_nowait()
            if kind in ("seed", "none"):
                news.pop("look", None)      # what was seen before belongs to the build before
                news.pop("seed", None)
                news.pop("none", None)
                news.pop("me", None)
                news.pop("hints", None)
            news[kind] = rest
        if "none" in news:
            self.no_seed(*news["none"])
        if "seed" in news:
            self.new_seed(*news["seed"])
        if "hints" in news and self.seed:
            self.hints = news["hints"][0]
            self.hint_key()
            self.show_area()
        if "look" in news and self.seed:
            self.looked(*news["look"])
        if "me" in news and self.seed and news["me"][0] != self.me:
            self.me = news["me"][0]
            self.draw_me()
        self.after(200, self.poll)

    def no_seed(self, why):
        self.seed, self.area, self.states, self.todo, self.me = None, None, {}, {}, None
        self.here = self.goal = None
        self.hints = {}
        self.hint_key()
        self.tree.delete(*self.tree.get_children())
        self.mark_areas()
        self.status.config(text=why)
        self.show_area()

    def new_seed(self, seed):
        self.seed, self.held, self.area, self.away = seed, Held(doors=self.notes.used(seed.key)), None, None
        self.me = self.here = self.goal = None
        self.hints = {}
        self.hint_key()
        if self.files is None:
            self.files = area_maps.map_files()
        self.tree.delete(*self.tree.get_children())
        for planet, regions in seed.planets():
            self.tree.insert("", "end", iid=planet, text=planet, open=True)
            for r in regions:
                self.tree.insert(planet, "end", iid=r, text=seed.area_name(r))
        self.mark_areas()
        self.recount()
        self.tree.selection_set(seed.planets()[0][1][0])

    def looked(self, text, held):
        """held None: nothing to follow now, so what was seen last stays on screen."""
        before = self.held
        if text == AWAY and self.away is not None:
            self.away += 1
            text = (FOLLOWING if self.away < AWAY_LOOKS else
                    "Showing what was seen last, until you are back in an area.")
        else:
            self.away = 0 if held else None
        if held:
            self.held = held
            if held.key != before.key:
                self.recount()
                self.show_area()
            if held.stage != before.stage:
                self.go_there()
            self.here = region_of(held.stage) or self.here      # a story scene's own stage is no place on the list
            self.goal = None if held.finished else next_area(held.step)
            self.mark_areas()
        done = sum(s == DONE for s in self.states.values())
        end = " Last boss beaten!" if self.held.finished else ""
        self.status.config(text=f"Seed {self.seed.seed}: {done} of {len(self.states)} checks done.{end} {text}")

    # ---- the list of areas ----

    def recount(self):
        self.states = self.seed.view(self.held)
        self.todo = self.seed.todo(self.held, self.states)
        for planet, regions in self.seed.planets():
            total = [0, 0, 0]
            for r in regions:
                states = [self.states[c["name"]] for c in self.seed.areas[r]]
                counts = states.count(DONE), len(states), states.count(NOW)
                self.tree.item(r, values=(f"{counts[0]}/{counts[1]}", counts[2] or ""))
                total = [a + b for a, b in zip(total, counts)]
            self.tree.item(planet, values=(f"{total[0]}/{total[1]}", total[2] or ""))

    def row_of(self, region):
        """The row of the area list that stands for this region: its own, or its planet's while that is folded up or
        when the area has no checks (the ship, for example). None: neither is there."""
        if region and self.tree.exists(region) and self.tree.item(self.tree.parent(region), "open"):
            return region
        planet = planet_of(region)
        return planet if planet and self.tree.exists(planet) else None

    def mark_areas(self):
        """Put the arrow before the area the player is in and, if wanted, the flag before the one where the story goes on,
        whichever area is chosen, and name both above the list. The flag never says which door leads there."""
        goal = self.goal if self.show_goal.get() else None
        here, there = self.row_of(self.here), self.row_of(goal)
        signs = {row: sign for row, sign in ((here, self.arrow), (there, self.flag)) if row}
        if here and here == there:
            signs = {here: self.arrow_flag}
        for old in self.signs.keys() - signs.keys():
            if self.tree.exists(old):
                self.tree.item(old, image="")
        for new, sign in signs.items():
            self.tree.item(new, image=sign)
        self.signs = signs
        self.here_label.config(image=self.arrow if self.here else "",
                               text=f"You are in {self.seed.area_name(self.here)}." if self.here else "")
        self.goal_label.config(image=self.flag if goal else "", text=f"Story: {self.goal_words(goal)}." if goal else "")

    def goal_words(self, goal):
        """Where the story goes on, with its planet: with shuffled doors that says which part of the list to look in."""
        if goal == STONE_MARKER:
            return "open any Stone Marker"
        name, planet = self.seed.area_name(goal), planet_of(goal)
        return f"next in {name}" + (f" ({planet})" if planet and planet not in name else "")

    def goal_ticked(self):
        self.notes.set_story(self.show_goal.get())
        self.mark_areas()

    def go_there(self):
        """Show the area the player is in, if that is wanted and it has checks."""
        if self.seed and self.follow.get():
            region = region_of(self.held.stage)
            if region in self.seed.areas and region != self.area:
                self.tree.selection_set(region)
                self.tree.see(region)

    def area_chosen(self, _=None):
        chosen = self.tree.selection()
        if self.seed and chosen and chosen[0] in self.seed.areas and chosen[0] != self.area:
            self.area = chosen[0]
            self.show_area()

    # ---- one area ----

    def shown(self):
        """The area's checks that the tick boxes let through: what can be done first, done ones last."""
        return self.sort(self.seed.areas[self.area]) if self.seed and self.area else []

    def sort(self, checks):
        """The checks that the tick boxes let through, in the list's order."""
        def wanted(state):
            return state == NOW if self.only_now.get() else not (self.hide_done.get() and state == DONE)
        return sorted((c for c in checks if wanted(self.states[c["name"]])), key=lambda c: FIRST.index(self.states[c["name"]]))

    def found(self):
        """The checks of every area that have all the words searched for in their name, their area's name, their state,
        or (once done) their item. None: nothing is searched for."""
        words = self.search.get().lower().split()
        if not (words and self.seed):
            return None
        def text(c):
            name = c["name"]
            state = self.states[name]
            return " ".join([self.seed.titles[name], self.seed.area_name(c["region"]), WORDS[state],
                             self.seed.item_at(name) if state == DONE else f"hinted: {self.hints[name]}" if name in self.hints else ""]).lower()
        return self.sort(c for _, regions in self.seed.planets() for r in regions for c in self.seed.areas[r]
                         if all(w in text(c) for w in words))

    def search_soon(self, *_):
        """The search box changed: search once the typing stops for a moment."""
        if self.searching:
            self.after_cancel(self.searching)
        self.searching = self.after(250, self.search_now)

    def search_now(self):
        self.searching = None
        self.show_area()

    def check_chosen(self, _=None):
        """A check was picked in the list: a search's one may lie in another area, so show that one's map."""
        if self.filling:
            return
        chosen = self.list.selection()
        if self.seed and len(chosen) == 1 and self.search.get().strip():
            region = next(c["region"] for c in self.seed.checks if c["name"] == chosen[0])
            if region != self.area:
                self.tree.selection_set(region)         # area_chosen() draws it
                self.tree.see(region)
                return
        self.draw_map()

    def doors_ticked(self):
        self.notes.set_show(self.show_doors.get())
        self.draw_map()

    def show_area(self):
        kept = set(self.list.selection())
        self.filling = True
        self.list.delete(*self.list.get_children())
        found = self.found()
        checks = self.shown() if found is None else found[:MAX_FOUND]
        self.found_label.config(text="" if found is None else f"{len(found)} found" +
                                (f", the first {MAX_FOUND} listed" if len(found) > MAX_FOUND else ""))
        for c in checks:
            name = c["name"]
            state = self.states[name]
            more = (self.seed.item_at(name) if state == DONE
                    else self.seed.first(name, self.held) or f"needs {self.seed.needs(name, self.held)}" if state == LATER
                    else "next in the story" if state == NOW and name in self.seed.coming(self.held)
                    else self.todo.get(name, ""))
            if state == STORY:
                more = "; ".join(filter(None, ["after more story", more]))
            if name in self.hints and state != DONE:
                more = "; ".join(filter(None, [f"hinted: {self.hints[name]}", more]))
            if name not in self.seed.places:
                more = "; ".join(filter(None, [more, "not on the map"]))
            self.list.insert("", "end", iid=name, values=(more,), tags=(state,),
                             text=self.seed.titles[name] if found is None else
                             f"{self.seed.area_name(c['region'])}: {self.seed.titles[name]}")
        self.list.selection_set([n for n in kept if self.list.exists(n)])
        self.update_idletasks()
        self.filling = False
        self.draw_map()

    def shape(self, region):
        """[(triangles, edges, ground, how far to the right it is drawn)] of the area's map, one for each of its levels;
        read once. What isn't unpacked yet is empty. Levels stand side by side, each as high on the map as it lies."""
        if region not in self.maps:
            pieces, end = [], None                      # end: where the level before ends on the right
            for i in range(len(area_maps.levels(region))):
                try:
                    flat, edges = area_maps.outline(self.files[region], region, i)
                except (KeyError, OSError, ValueError, struct.error, IndexError):
                    flat, edges = [], []
                try:
                    ground = area_maps.beyond(area_maps.ground(region, i), flat)
                except (OSError, ValueError, struct.error, IndexError):
                    ground = []
                xs = [p[0] for shapes in (flat, ground) for s in shapes for p in s] or [0]
                right = 0 if end is None else end + LEVEL_GAP - min(xs)
                end = max(xs) + right
                pieces.append((*([tuple((x + right, z) for x, z in s) for s in shapes] if right else shapes
                                 for shapes in (flat, edges, ground)), right))
            self.maps[region] = pieces
        return self.maps[region]

    def placed(self, p):
        """(x, z) on the chosen area's map of a place (x, z, height): on the drawing of its own level."""
        return p[0] + self.shape(self.area)[area_maps.level_of(self.area, p[2])][3], p[1]

    def look_for_maps(self, _=None):
        """The tab comes into view: if the area had no map, Setup may have unpacked it meanwhile."""
        if self.seed and self.area not in self.files:
            self.files = area_maps.map_files()
            if self.area in self.files:
                self.maps.clear()
                self.draw_map()

    def draw_map(self):
        c = self.canvas
        self.marks, self.exits, self.at = [], [], None
        if not (self.seed and self.area):
            c.delete("all")
            self.floor = None
            return
        pieces = self.shape(self.area)
        flat, edges, ground = ([s for piece in pieces for s in piece[k]] for k in range(3))
        spots = [(self.seed.places[k["name"]], k["name"]) for k in self.seed.areas[self.area] if k["name"] in self.seed.places]
        # the size counts every check, so the map doesn't move when done ones are hidden
        doors = self.seed.doors.get(self.area, [])
        points = [p for t in flat or ground for p in t] + [self.placed(p) for p in [d.place for d in doors] + [p for p, _ in spots]]
        wide, high = c.winfo_width(), c.winfo_height()
        # the ground is thousands of shapes: as long as it would come out the same, only what lies on it is drawn again
        floor = self.seed, self.area, self.shape(self.area), wide, high, theme.dark
        if fresh := floor != self.floor:
            c.delete("all")
            self.floor = floor
        else:
            c.delete("!ground")
        c.create_text(px(10), px(8), anchor="nw", text=self.seed.area_name(self.area), font=("", 11, "bold"), fill=shade("words"), tags="title")
        c.tag_lower("title")            # the map lies over it
        if not flat:
            c.create_text(px(10), px(28), anchor="nw", fill=shade("words"), tags="mark", text="Only the walkable ground: this area's own map isn't "
                          "unpacked yet.\nPress Setup... and then Set up on the Randomizer tab.")
        if not points or wide < px(60) or high < px(60):
            return
        xs, zs = zip(*points)
        margin = px(24)
        scale = min((wide - 2 * margin) / (max(xs) - min(xs) or 1), (high - 2 * margin) / (max(zs) - min(zs) or 1))
        left = (wide - scale * (max(xs) + min(xs))) / 2
        top = (high - scale * (max(zs) + min(zs))) / 2
        at = lambda p: (left + scale * p[0], top + scale * p[1])
        self.at = lambda p: at(self.placed(p))      # of a place (x, z, height)
        for g in ground if fresh else ():
            color = shade("ground" if flat else "floor")
            c.create_polygon(*(v for p in g for v in at(p)), fill=color, outline=color, tags="ground")
        for t in flat if fresh else ():
            c.create_polygon(*(v for p in t for v in at(p)), fill=shade("floor"), outline=shade("floor"), tags="ground")
        for a, b in edges if fresh else ():
            c.create_line(*at(a), *at(b), fill=shade("edge"), tags="ground")
        if len(pieces) > 1:
            for (name, *_), piece in zip(area_maps.levels(self.area), pieces):
                own = [p for t in piece[0] or piece[2] for p in t]
                if own:
                    x, y = at(((min(p[0] for p in own) + max(p[0] for p in own)) / 2, max(p[1] for p in own)))
                    c.create_text(x, min(y + px(4), high - px(18)), anchor="n", text=name, font=("", 10, "bold"), fill=shade("words"), tags="mark")
        for d in doors:
            self.draw_door(d, *self.at(d.place), wide)
        for p, name in spots:
            x, y = self.at(p)
            near = next((m for m in self.marks if abs(m[0] - x) < px(SAME_MARK) and abs(m[1] - y) < px(SAME_MARK)), None)
            if near:
                near[2].append(name)
            else:
                self.marks.append((x, y, [name]))
        # grouped before any is left out, so a mark stays where it is while its checks get done
        shown = {k["name"] for k in self.shown()}
        self.marks = [(x, y, listed) for x, y, names in self.marks if (listed := [n for n in names if n in shown])]
        chosen = set(self.list.selection())
        for x, y, names in self.marks:
            states = [self.states[n] for n in names]
            state = min(states, key=FIRST.index)
            if chosen & set(names):
                c.create_oval(x - px(12), y - px(12), x + px(12), y + px(12), outline=shade("words"), width=2)
            self.draw_mark(c, x, y, state, states.count(state))     # the number goes with the colour: done ones leave it
            if self.todo.keys() & set(names):
                self.draw_badge(c, x, y)
            if any(n in self.hints and self.states[n] != DONE for n in names):
                self.draw_hint(c, x, y)
        c.tag_raise("mark")
        c.tag_raise("badge")            # not hidden under the mark beside it
        self.draw_me()

    def leads_to(self, door):
        """The region a way out leads to, or None while the player doesn't know (or doesn't want to be told)."""
        return door.to if door.id is None or self.show_doors.get() and door.id in self.held.doors else None

    def draw_door(self, door, x, y, wide):
        """A small doorway, with the area behind it, or a question mark."""
        c, to = self.canvas, self.leads_to(door)
        c.create_arc(x - px(7), y - px(10), x + px(7), y + px(4), start=0, extent=180, fill=shade("door"), outline="white", tags="mark")
        c.create_rectangle(x - px(7), y - px(3), x + px(7), y + px(8), fill=shade("door"), outline=shade("door"), tags="mark")
        if to is None:
            c.create_text(x, y, text="?", font=("", 9, "bold"), fill="white", tags="mark")
        else:
            left = x < wide / 2         # the words go towards the middle, where there is room
            c.create_text(x + px(11 if left else -11), y, anchor="w" if left else "e", text=self.seed.area_name(to),
                          font=("", 8), fill=shade("door words"), tags="mark")
        self.exits.append((x, y, to))

    def draw_me(self):
        """An arrow where the player stands, pointing the way he faces. Only this one is moved, not the whole map."""
        c = self.canvas
        c.delete("me")
        if not (self.me and self.at and self.me[0] == self.area):
            return
        _, x, z, height, facing = self.me
        my_x, my_y = self.at((x, z, height))
        turn = math.radians(facing)
        ahead, side = (math.sin(turn), math.cos(turn)), (math.cos(turn), -math.sin(turn))
        points = [(my_x + a * ahead[0] + s * side[0], my_y + a * ahead[1] + s * side[1]) for a, s in px(((12, 0), (-8, 7), (-4, 0), (-8, -7)))]
        c.create_polygon(*(v for p in points for v in p), fill=ME, outline="white", width=1.5, tags="me")

    @staticmethod
    def draw_mark(c, x, y, state, count=1):
        """A shape of its own per state, so the colours aren't needed to tell them apart."""
        look = {"fill": COLORS[state], "outline": "white", "tags": "mark"}
        if state == NOW:
            c.create_oval(x - px(7), y - px(7), x + px(7), y + px(7), **look)
        elif state == STORY:
            c.create_polygon(x, y - px(8), x + px(8), y, x, y + px(8), x - px(8), y, **look)
        elif state == LATER:
            c.create_rectangle(x - px(6), y - px(6), x + px(6), y + px(6), **look)
        else:
            c.create_oval(x - px(5), y - px(5), x + px(5), y + px(5), fill=shade("paper"), outline=(DARK_COLORS if theme.dark else COLORS)[state], width=2, tags="mark")
        if count > 1:
            c.create_text(x, y, text=str(count), font=("", 8, "bold"), tags="mark",
                          fill=shade("words") if state == DONE else "white")

    @staticmethod
    def draw_badge(c, x, y):
        """A small "!" at a mark's corner: look in the list, a child Spectrobe has to be got ready first."""
        c.create_oval(x + px(2), y - px(12), x + px(12), y - px(2), fill=BADGE, outline="white", tags=("mark", "badge"))
        c.create_text(x + px(7), y - px(7), text="!", font=("", 7, "bold"), fill="black", tags=("mark", "badge"))

    @staticmethod
    def draw_hint(c, x, y):
        """A small "?" at a mark's other corner: an Archipelago hint says what is there (in the list)."""
        c.create_oval(x - px(12), y - px(12), x - px(2), y - px(2), fill=HINT, outline="white", tags=("mark", "badge", "hint"))
        c.create_text(x - px(7), y - px(7), text="?", font=("", 7, "bold"), fill="white", tags=("mark", "badge"))

    def map_clicked(self, event):
        """Choose the check(s) of the mark that was clicked; a door whose other side is known: go and see that area."""
        near = [m for m in self.marks if abs(m[0] - event.x) <= px(10) and abs(m[1] - event.y) <= px(10)]
        if near:
            names = near[0][2]
            if self.search.get().strip():
                self.search.set("")         # the list is about to be this area's again
                self.after_cancel(self.searching)
                self.search_now()
            self.list.selection_set(names)
            self.list.see(names[0])
            return
        to = next((to for x, y, to in self.exits if abs(x - event.x) <= px(10) and abs(y - event.y) <= px(12)), None)
        if to and self.tree.exists(to):
            self.tree.selection_set(to)
            self.tree.see(to)
