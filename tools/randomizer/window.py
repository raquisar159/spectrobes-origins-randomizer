"""The settings window: tick options, type or roll a seed, press Build (and Install or Play).

What it does:
  A window (tkinter, part of Python) over randomize.py: one row per option in options.py, a
  seed box with a dice button, and buttons to build, install into Dolphin, play or uninstall.
  The build's messages show in the window. A Setup screen comes first when the game or
  Dolphin isn't set up yet (setup.py). The last settings are remembered in output/settings.yaml
  and can be saved to or loaded from any .yaml file (settings.py, Archipelago-style).
  "weights..." beside an option lets the seed choose its value: each value gets a weight, and the
  build picks one. Such an option shows its weights in place of its tick box or drop-down.
  Some tick boxes stand for several options (the "Choose each..." button opens them one by one), and
  some rows show only when they matter: options.py's MERGED and ONLY_WITH. What another
  setting switches off is greyed out (NEEDS, NOT_WITH). Ticking one of ONE_OF unticks the others.
  Beside Build + play is the number of checks these settings give (check_count.py).
  A second tab, Tracker, shows the last build's checks while you play (tracker_tab.py); a third, Keys, lets keyboard
  keys do the swings (keys_tab.py); a fourth, HD textures, makes sharper pictures, apart from all this (hd_tab.py).

How to run (from the project folder):
  double-click Randomizer.pyw (in the project folder), or: python tools/randomizer/window.py

Notes:
  Builds run in a background thread with randomize.run(), the same code as the command line,
  so a new option in options.py shows up here once it is in a box there (SECTIONS). Options with used=False (none
  today) show greyed out until the build uses them; test aids with window=True sit under
  Advanced. Packaging as one .exe for players: build_exe.py.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import contextlib
import ctypes
import json
import os
import queue
import random
import threading
import time
import traceback
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from randomizer import check_count, gamedata, item_doors, options, settings, setup, theme, wii_build
from randomizer.hd_tab import HdTab
from randomizer.keys_tab import KeysTab
from randomizer.scroll_area import ScrollArea
from randomizer.still_picture import StillPicture, held, next_picture
from randomizer.theme import px
from randomizer.tracker_tab import TrackerTab

REMEMBER = gamedata.USER_DIR / "output" / "settings.yaml"
LOOK = "window.json"                # beside REMEMBER: whether the window is dark
ICON = gamedata.PROJECT / "tools" / "randomizer" / "icon.ico"
PARKED = "archipelago-off.yaml"     # beside REMEMBER while the Archipelago section is off: what was picked in it
ARCHIPELAGO = [o.name for o in options.OPTIONS if o.group == "multiworld"]
SAVE_AS = "Spectrobes Rando.yaml"   # the file name "Save .yaml..." suggests
NAME = "Player"     # the player name until one is typed
RESIZE_PAUSE = 80                   # ms without a size change before the options move to other columns
LET_GO = 30                         # ms between two looks whether the mouse still drags the window
TYPED_PAUSE = 1000                  # ms after the last key: a number box shows what counts (number_box)
PAUSE_TICK = 20                     # ms: that pause is counted in ticks (Window.pause)
CLASS_STYLE, REDRAW_ALL = -26, 0x3  # Windows' GCL_STYLE and CS_HREDRAW | CS_VREDRAW (draw_only_changes)
BIG_ICON, TASKBAR_ICON = -14, 24      # Windows' GCL_HICON; the taskbar's icon in pixels at 100% scaling (sharp_icon)
GROUP_PADDING, COLUMN_GAP, MAX_COLUMNS = 6, 20, 4     # the option groups (Window.arrange)
LOG_LEAST = 58                      # pixels: three lines of the log stay, and the options scroll (Window.make_room)
TITLE = "Spectrobes: Origins Randomizer"


class QueueWriter:
    """A stand-in for print's output: sends each piece of text to the window's queue."""
    def __init__(self, q):
        self.q = q

    def write(self, text):
        if text:
            self.q.put(("text", text))

    def flush(self):
        pass


class BuildBar(ttk.Frame):
    """How far the build is, in the free space beside the buttons. Empty until the first build; then the last one's end stays."""
    WIDE = 230          # from this width on, the words fit above the bar; below it only the percentage

    def __init__(self, parent):
        super().__init__(parent)
        self.share, self.text, self.ended = 0, "", ""
        self.label = ttk.Label(self, width=1)       # width 1 and fill: it takes only the space that is there
        self.bar = ttk.Progressbar(self, maximum=1000, length=1)
        self.bind("<Configure>", lambda _: self.write())

    def show(self, share, text, ended=""):
        """share: 0 to 1, or None to leave the bar where it is. ended: the one word for a narrow window once the build is over."""
        if not self.text:
            self.label.pack(fill="x")
            self.bar.pack(fill="x", pady=px((4, 0)))
        self.share, self.text, self.ended = self.share if share is None else share, text, ended
        self.bar.config(value=1000 * self.share)
        self.write()

    def write(self):
        if self.text:
            short = self.ended or f"{100 * self.share:.0f}%"
            self.label.config(text=short if self.winfo_width() < px(self.WIDE) else self.text if self.ended else f"{self.text}   {short}")


class Window:
    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.busy = False
        self.vars = {}
        self.weights = {}   # {option: options.Weighted}: rolled by the build instead of set here
        self.rows = {}      # {option: (its normal control, the label with its weights, the "weights..." link)}
        self.lines = {}     # {option or MERGED label: the frame of its whole row}, placed by arrange()
        self.merged_vars = {}   # {MERGED label: what its drop-down says: "All", "None", "2 of 3"}
        self.merged_boxes = {}  # {MERGED label: its drop-down}; both also have the "picks" options, by name
        self.why = {}           # {option or MERGED label: why another setting switches it off}: greyed out
        self.menu = None        # the open MergedList
        self.shown = []         # the rows that show now, in order
        self.placed = {}        # {a group's frame: what arrange() put in it last}
        self.waiting = None     # the timer of arrange_soon()
        self.archipelago = tk.BooleanVar(value=True)    # the Archipelago section's tick box
        self.name = tk.StringVar(value=NAME)            # the player's name in an Archipelago game
        root.title(TITLE)
        root.minsize(px(560), px(480))
        root.report_callback_exception = self.show_error
        self.saved = self.load_remembered()
        book = ttk.Notebook(root)
        book.pack(fill="both", expand=True)
        outer = self.outer = ttk.Frame(book, padding=px(10))
        book.add(outer, text="Randomizer")
        self.tracker = TrackerTab(book, busy=lambda: self.busy)
        book.add(self.tracker, text="Tracker")
        self.keys = KeysTab(book)
        book.add(self.keys, text="Keys")
        self.hd = HdTab(book)
        book.add(self.hd, text="HD textures")
        self.setup_frame = ttk.LabelFrame(outer, text="Setup: your game and Dolphin", padding=px(8))
        self.main_frame = ttk.Frame(outer)
        self.build_setup(self.setup_frame)
        self.build_main(self.main_frame)
        self.log_box = tk.Text(outer, height=10, wrap="word", state="disabled")
        self.log_box.pack(side="bottom", fill="both", expand=True, pady=px((8, 0)))
        self.dark = tk.BooleanVar(value=theme.load(REMEMBER.with_name(LOOK)))
        ttk.Checkbutton(root, text="Dark mode", variable=self.dark, command=self.switch_look).place(relx=1, x=-px(8), y=px(2), anchor="ne")
        for widget in (outer, self.after_adv):
            widget.bind("<Configure>", self.make_room, add="+")
        self.show_screen()
        theme.apply(root, self.dark.get())
        root.update_idletasks()         # the finished window opens; draw_only_changes() needs it open
        draw_only_changes(root)
        sharp_icon(root)
        self.still = StillPicture(root, book)
        self.place = self.place_now()
        root.bind("<Configure>", self.moved, add="+")
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(100, self.poll)

    def switch_look(self):
        """The "Dark mode" tick box, beside the tabs: counts at once and for the next start."""
        theme.apply(self.root, self.dark.get())
        with contextlib.suppress(OSError):
            theme.save(REMEMBER.with_name(LOOK), self.dark.get())

    # ---- settings ----
    def load_remembered(self):
        opts = {}
        self.archipelago.set(REMEMBER.exists())     # off at the very first start
        with contextlib.suppress(OSError, settings.SettingsError):
            found = settings.parse(REMEMBER.read_text(encoding="utf-8"))
            opts = found["options"]
            self.use_name(found)
        with contextlib.suppress(OSError, settings.SettingsError):
            picked = settings.parse(REMEMBER.with_name(PARKED).read_text(encoding="utf-8"))["options"]
            self.archipelago.set(False)
            opts.update({name: picked[name] for name in ARCHIPELAGO if name in picked})
        return opts

    def use_name(self, found):
        """The player name of a settings file (settings.parse), if it has a plain one."""
        if found["name"] not in (None, ""):
            self.name.set(str(found["name"])[:settings.NAME_LENGTH])

    def player_name(self):
        return self.name.get().strip() or NAME

    def remember(self):
        """Keep the settings for the next start; those of a switched-off Archipelago section in a file of their own."""
        settings.write(REMEMBER, self.current(), self.player_name())
        parked = REMEMBER.with_name(PARKED)
        if self.archipelago.get():
            parked.unlink(missing_ok=True)
        else:
            settings.write(parked, self.current(everything=True))

    def current(self, everything=False):
        """{option: value} from the window (raises ValueError on a bad number). While the Archipelago section is off its
        options are at their defaults, unless everything."""
        off = () if everything or self.archipelago.get() else ARCHIPELAGO
        return {name: options.BY_NAME[name].default if name in off else self.weights.get(name) or self.current_value(name)
                for name in self.vars}

    def current_value(self, name):
        """The value set in an option's own control."""
        value = self.vars[name].get()
        if options.BY_NAME[name].kind == "choice":
            value = options.value_of(name, value)
        return options.convert(name, value)

    def set_values(self, opts):
        opts = options.with_one_of(opts)
        values = {name: opts.get(name, options.BY_NAME[name].default) for name in self.vars}
        for group in options.ONE_OF:        # a file with both: the first one, as the build does
            for other in [n for n in group if values.get(n) is True][1:]:
                values[other] = False
        for name, value in values.items():
            self.set_value(name, value)
        self.refresh()

    def set_value(self, name, value):
        """Show one value for an option, or its weights (options.Weighted) in place of its control."""
        var = self.vars[name]
        is_weighted = isinstance(value, options.Weighted)
        if is_weighted:
            self.weights[name] = value
        else:
            self.weights.pop(name, None)
            if options.BY_NAME[name].kind == "choice":
                value = options.label_of(name, value)
            var.set(bool(value) if isinstance(var, tk.BooleanVar) else ("" if value is None else str(value)))
        if name in self.rows:
            control, summary, link = self.rows[name]
            for w in (control, summary, link):
                w.pack_forget()
            if is_weighted:
                summary.config(text=weights_text(name, value))
            (summary if is_weighted else control).pack(side="left")
            if is_weighted or name not in options.NO_WEIGHTS and options.BY_NAME[name].kind in ("bool", "choice", "range"):
                link.pack(side="left", padx=px(8))
        self.refresh()

    def only_one(self, name):
        """After a click on a tick box: options that can't be on together (options.ONE_OF) go off."""
        for group in options.ONE_OF:
            if name in group and self.vars[name].get():
                for other in group:
                    if other != name and self.is_on(other):
                        self.set_value(other, False)

    # ---- which rows show ----
    def is_on(self, name):
        return name in self.weights or self.vars[name].get() not in (False, 0, "", options.BY_NAME[name].labels.get("off"))

    def is_changed(self, name):
        """Not at its default (a half-typed number counts as changed)."""
        try:
            return name in self.weights or self.current_value(name) != options.BY_NAME[name].default
        except ValueError:
            return True

    def visible(self, key):
        """Whether a row (an option, or a MERGED label) shows now."""
        names = options.MERGED[key][0] if key in options.MERGED else (key,)
        if key in ARCHIPELAGO and not self.archipelago.get():
            return False
        return key not in options.ONLY_WITH or any(self.is_on(n) for n in options.ONLY_WITH[key])

    def refresh(self):
        """After any change: what the merged drop-downs say and the rows that show."""
        if not self.lines:
            return      # still being built
        for label, (names, _) in options.MERGED.items():
            on, some = sum(map(self.is_on, names)), any(n in self.weights for n in names)
            self.merged_vars[label].set(f"{on} of {len(names)}, by weights" if some else how_many(on, len(names)))
        for name in PICKS:
            self.merged_vars[name].set(how_many(len(self.picked(name)), len(options.BY_NAME[name].choices)))
        self.grey_out()
        self.shown = [key for key in self.lines if self.visible(key)]
        if self.archipelago.get():
            self.archipelago_rows.grid(row=98, column=0, columnspan=MAX_COLUMNS, sticky="w", pady=px((4, 0)))
        else:
            self.archipelago_rows.grid_forget()
        self.arrange()
        self.count_label.config(text=self.check_text())
        if self.menu:
            self.menu.fill()

    def grey_out(self):
        """Grey out what another setting switches off; it keeps its own value for when that changes back."""
        values = {}
        for name in self.vars:
            with contextlib.suppress(ValueError):       # a half-typed number blocks nothing
                values[name] = self.weights.get(name) or self.current_value(name)
        self.why = {name: why for name in {*options.NEEDS, *options.NOT_WITH, *item_doors.NEW_ITEMS} if (why := options.blocked(name, values))}
        for label, (names, _) in options.MERGED.items():
            if all(n in self.why for n in names):
                self.why[label] = " and ".join(dict.fromkeys(self.why[n] for n in names))
        for key, line in self.lines.items():
            for w in descendants(line):
                state = "disabled" if key in self.why else "readonly" if isinstance(w, ttk.Combobox) else "normal"
                with contextlib.suppress(tk.TclError):      # a frame has no state
                    if str(w.cget("state")) != state:
                        w.config(state=state)

    def help_text(self, key, text):
        """An option's help, with why it is greyed out."""
        return f"{text}\n\nGreyed out because {self.why[key]}." if key in self.why else text

    def place_now(self):
        """((x, y), (width, height)) of the whole window."""
        return (self.root.winfo_x(), self.root.winfo_y()), (self.root.winfo_width(), self.root.winfo_height())

    def moved(self, event):
        """The whole window was dragged a bit: a picture takes the widgets' place until the mouse lets go (still_picture.py), and
        each step waits for the screen, since a mouse reports up to 1000 a second (docs/randomizer/settings-window.md)."""
        if event.widget is not self.root:       # Tk reports every widget's changes here
            return
        before, self.place = self.place, self.place_now()
        if self.menu and self.place != before:
            self.menu.destroy()                 # it would stay behind
        if self.place[1] != before[1]:
            self.still.away()                   # a new size: the picture no longer fits
        elif self.place[0] != before[0]:
            if held() and not self.waiting and not self.still.top:      # waiting: the rows are still to move
                self.still.show()
                self.root.after(LET_GO, self.let_go)
            next_picture()

    def let_go(self):
        """While the window is dragged: the widgets come back once no mouse button is down."""
        if held() and self.still.top:
            self.root.after(LET_GO, self.let_go)
        else:
            self.still.away()

    def arrange_soon(self, _event=None):
        """A group or a row changed size: arrange() once the size has stopped changing, so dragging the window's edge
        stays smooth."""
        if self.waiting:
            self.root.after_cancel(self.waiting)
        self.pause(0)

    def pause(self, calm):
        """Counts RESIZE_PAUSE in short ticks; calm: the ms so far. A tick only counts once the window has nothing left to
        draw, and not if that made it late: one step of a drag can take longer to draw than the whole pause."""
        due = time.monotonic() + PAUSE_TICK / 1000

        def drawn():
            late = time.monotonic() > due + PAUSE_TICK / 1000
            self.waiting = None
            if late:
                self.pause(0)
            elif calm + PAUSE_TICK < RESIZE_PAUSE:
                self.pause(calm + PAUSE_TICK)
            else:
                self.arrange()

        def tick():
            self.waiting = self.root.after_idle(drawn)
        self.waiting = self.root.after(PAUSE_TICK, tick)

    def arrange(self):
        """Put each group's rows in as many columns as fit its width, reading down. It only moves rows when the outcome
        differs, so it can't go round in circles."""
        if self.waiting:
            self.root.after_cancel(self.waiting)
            self.waiting = None
        groups = {}
        for key, line in self.lines.items():
            groups.setdefault(line.master, []).append(line)
        for group, lines in groups.items():
            shown = [self.lines[key] for key in self.shown if self.lines[key].master is group]
            room = group.winfo_width() - 2 * px(GROUP_PADDING) - px(4)
            tall = next(tall for n in range(MAX_COLUMNS, 0, -1)
                        if (tall := -(-len(shown) // n)) and columns_width(shown, tall) <= room or n == 1)
            if self.placed.get(group) == (shown, tall):
                continue
            self.placed[group] = (shown, tall)
            for line in lines:
                if line not in shown:
                    line.grid_forget()
            for i, line in enumerate(shown):
                line.grid(row=i % tall, column=i // tall, sticky="w", padx=px((0, COLUMN_GAP)))
        room = self.archipelago_rows.master.winfo_width() - 2 * px(GROUP_PADDING) - px(4)
        beside = self.name_row.winfo_reqwidth() + self.shared_row.winfo_reqwidth() + px(4) <= room
        if self.placed.get(self.shared_row) != beside:
            self.placed[self.shared_row] = beside
            self.shared_row.grid(row=0 if beside else 1, column=1 if beside else 0, sticky="w",
                                 padx=px((4 if beside else 0, 0)), pady=px((0 if beside else 4, 0)))

    def check_text(self, **instead):
        """How many checks these settings give; instead: values to use for some options (the weights editor's)."""
        now = {name: self.weights.get(name) or self.current_value(name) for name in check_count.KEYS}
        return check_count.text(dict(now, **instead))

    def picked(self, name):
        """The names ticked in a "picks" option's list."""
        return options.picked(options.BY_NAME[name], self.vars[name].get() or "none")

    def set_picked(self, name, names):
        """Ticks in such a list. The colours need a chance above 0, so the first tick gives them one."""
        self.set_value(name, options.convert(name, names))
        if names and self.vars[CHANCE].get() == "0":
            self.set_value(CHANCE, FIRST_CHANCE)

    def set_merged(self, label, on):
        """"All" or "None" in a merged drop-down."""
        if label in PICKS:
            return self.set_picked(label, options.BY_NAME[label].choices if on else ())
        for name in options.MERGED[label][0]:
            self.set_value(name, on)

    def show_merged(self, label):
        """A click on a merged drop-down: its list."""
        if label not in self.why and not self.menu:
            self.menu = (PicksList if label in PICKS else MergedList)(self, label)
        return "break"      # the drop-down's own list is empty

    def edit_weights(self, name):
        """The "weights..." link: a small window with a weight for each value."""
        if name in self.why:
            return
        value = self.weights.get(name)
        if value is None:
            value = self.current_value(name)
        if self.menu:
            self.menu.destroy()
        WeightsDialog(self.root, name, value, lambda new: self.set_value(name, new),
                      (lambda spec: self.check_text(**{name: spec})) if name in check_count.KEYS else None)

    # ---- screens ----
    def show_screen(self):
        s = setup.status()
        self.archipelago_dir.set(setup.archipelago_dir() or "")
        ready = s["game_file"] and s["dolphin_tool"] and not s["missing"]
        self.setup_frame.pack_forget()
        self.main_frame.pack_forget()
        if ready:
            self.main_frame.pack(fill="x", before=self.log_box)     # in a short window the log gives way first, then the options scroll (make_room)
        else:
            self.game_var.set(s["game_file"] or "")
            self.dolphin_var.set(s["dolphin_dir"])
            self.setup_frame.pack(fill="x", before=self.log_box)
            self.log("First, show the randomizer your copy of the game and your Dolphin folder.\n"
                     "It unpacks the game files it needs (about 260 MB) once.\n")
            if s["dolphin_dir"] and not s["dolphin_tool"]:      # set up before, but Dolphin.exe isn't there
                self.log(f"{setup.dolphin_problem(s['dolphin_dir'])}\n")

    def build_setup(self, f):
        self.game_var, self.dolphin_var = tk.StringVar(), tk.StringVar()
        ttk.Label(f, text="Game file (Spectrobes: Origins USA, .rvz or .iso):").grid(row=0, column=0, sticky="w")
        ttk.Entry(f, textvariable=self.game_var, width=60).grid(row=1, column=0, sticky="we")
        ttk.Button(f, text="Browse...", command=lambda: self.pick_file(self.game_var)).grid(row=1, column=1, padx=px(4))
        ttk.Label(f, text="Dolphin folder (the one with Dolphin.exe):").grid(row=2, column=0, sticky="w", pady=px((6, 0)))
        ttk.Entry(f, textvariable=self.dolphin_var, width=60).grid(row=3, column=0, sticky="we")
        ttk.Button(f, text="Browse...", command=lambda: self.pick_folder(self.dolphin_var)).grid(row=3, column=1, padx=px(4))
        ttk.Label(f, text="Archipelago folder (optional, for the button that opens its client):").grid(row=4, column=0, sticky="w", pady=px((6, 0)))
        self.archipelago_dir = tk.StringVar()
        ttk.Entry(f, textvariable=self.archipelago_dir, width=60).grid(row=5, column=0, sticky="we")
        ttk.Button(f, text="Browse...", command=lambda: self.pick_folder(self.archipelago_dir, f"Archipelago folder (with {setup.LAUNCHER})")
                   ).grid(row=5, column=1, padx=px(4))
        self.setup_button = ttk.Button(f, text="Set up", command=self.do_setup)
        self.setup_button.grid(row=6, column=0, sticky="w", pady=px((8, 0)))
        f.columnconfigure(0, weight=1)

    def make_room(self, _event=None):
        """The options get the height that the buttons and a few lines of the log leave, so the buttons always show."""
        if self.outer.winfo_height() > 1:       # 1: not laid out yet
            self.page.set_limit(self.outer.winfo_height() - self.after_adv.winfo_reqheight() - px(2 * 10 + 8 + 8 + LOG_LEAST))

    def build_main(self, main):
        self.page = ScrollArea(main)            # the options; the buttons are below it and stay put
        self.page.pack(fill="x")
        f = self.page.inside
        top = ttk.Frame(f)
        top.pack(fill="x")
        ttk.Label(top, text="Seed:").pack(side="left")
        self.vars["seed"] = tk.StringVar()
        ttk.Entry(top, textvariable=self.vars["seed"], width=12).pack(side="left", padx=px(4))
        ttk.Button(top, text="\U0001F3B2 Roll", command=self.roll).pack(side="left")
        self.seed_note = ttk.Label(top, text="")
        self.seed_note.pack(side="left", padx=px(8))

        boxes = {title: ttk.LabelFrame(f, text=title, padding=px(GROUP_PADDING)) for title in options.SECTIONS}
        for box in boxes.values():
            box.pack(fill="x", pady=px((8, 0)))
        multiworld = boxes["Archipelago"]
        multiworld.config(labelwidget=ttk.Checkbutton(multiworld, text="Archipelago", variable=self.archipelago, command=self.refresh))
        self.archipelago_rows = ttk.Frame(multiworld)       # name_row and shared_row: arrange() puts them beside or below each other
        self.name_row = ttk.Frame(self.archipelago_rows)
        self.name_row.grid(row=0, column=0, sticky="w")
        ttk.Label(self.name_row, text="Your name:").pack(side="left")
        fits = self.root.register(lambda text: len(text) <= settings.NAME_LENGTH)
        self.name_box = ttk.Entry(self.name_row, textvariable=self.name, width=18, validate="key", validatecommand=(fits, "%P"))
        self.name_box.pack(side="left", padx=px((4, 16)))
        Tooltip(self.name_box, f"What the other players see. Saved in your .yaml; everyone needs a different one, up to {settings.NAME_LENGTH} characters. "
                               "Type the same name in the client when it asks for your slot name.")
        self.save_button = ttk.Button(self.name_row, text="Save .yaml...", command=self.save_file)
        self.save_button.pack(side="left", padx=px((0, 4)))
        Tooltip(self.save_button, "Makes the file Archipelago needs from you: your name and every option in this window. "
                                  "Whoever makes the shared game needs it.")
        self.load_button = ttk.Button(self.name_row, text="Load .yaml...", command=self.load_file)
        self.load_button.pack(side="left", padx=px((0, 4)))
        Tooltip(self.load_button, "Fills this window in from a saved .yaml: the name and every option.")
        self.client_button = ttk.Button(self.name_row, text="Open the Archipelago client", command=self.open_client)
        self.client_button.pack(side="left", padx=px((0, 4)))
        Tooltip(self.client_button, "Connects your game to the others, when the game runs already.")
        self.shared_row = ttk.Frame(self.archipelago_rows)
        self.make_button = ttk.Button(self.shared_row, text="Make the shared game...", command=self.make_shared)
        self.make_button.pack(side="left", padx=px((0, 4)))
        Tooltip(self.make_button, "For whoever hosts. Has Archipelago make one game out of every player's .yaml: put them all in one folder, or in "
                                  "folders inside it. You get the zip for the server, and your own file for \"Play the shared game\". Uses your saved "
                                  ".yaml, not what this window shows now.")
        self.shared_button = ttk.Button(self.shared_row, text="Play the shared game", command=self.play_shared)
        self.shared_button.pack(side="left")
        Tooltip(self.shared_button, "Builds your .apspectrobes file (from whoever made the shared game), starts it in Dolphin "
                                    "and opens the Archipelago client. The options in this window don't count for it.")
        ttk.Frame(multiworld, width=1, height=1).grid(row=99)      # keeps the box small, not its old size, once it is empty
        self.adv_shown = tk.BooleanVar(value=False)
        ttk.Checkbutton(f, text="Show advanced (test aids)", variable=self.adv_shown,
                        command=self.toggle_advanced).pack(anchor="w", pady=px((6, 0)))
        self.advanced = ttk.Frame(f, padding=px((16, 0)))
        lines = {}
        rows = [(boxes[title], options.BY_NAME[name]) for title, names in options.SECTIONS.items() for name in names]
        rows += [(self.advanced, o) for o in options.OPTIONS if o.group == "test" and o.window]
        for parent, o in rows:
            label = next((m for m, (names, _) in options.MERGED.items() if o.name in names), None)
            if o.kind == "picks":
                self.vars[o.name] = tk.StringVar(value=o.default)
                lines[o.name] = self.add_merged_row(parent, o.name, o.help, o.label)
                continue
            if label is None:
                lines[o.name] = self.add_option_row(parent, o)
                continue
            self.vars[o.name] = tk.BooleanVar()
            if label not in lines:
                lines[label] = self.add_merged_row(parent, label, options.MERGED[label][1])
        self.lines = lines
        for widget in {line.master for line in lines.values()} | set(lines.values()):
            widget.bind("<Configure>", self.arrange_soon, add="+")
        self.after_adv = ttk.Frame(main)
        self.after_adv.pack(fill="x", pady=px((8, 0)))
        buttons = ttk.Frame(self.after_adv)
        buttons.pack(fill="x")
        self.action_buttons = [
            ttk.Button(buttons, text="Build + play", style="Main.TButton", command=lambda: self.start_build(play=True)),
        ]
        self.action_buttons[0].pack(side="left")
        self.count_label = ttk.Label(buttons, font=("Segoe UI", 11))
        self.count_label.pack(side="left", padx=px(12))
        lower = ttk.Frame(self.after_adv)
        lower.pack(fill="x", pady=px((6, 0)))
        rows = ttk.Frame(lower)
        rows.pack(side="left")
        self.build_bar = BuildBar(lower)
        self.build_bar.pack(side="left", fill="x", expand=True, padx=px((16, 0)))
        only = ttk.Frame(rows)
        only.pack(fill="x")
        self.action_buttons += [
            ttk.Button(only, text="Build", command=lambda: self.start_build()),
            ttk.Button(only, text="Build + install in Dolphin", command=lambda: self.start_build(install=True)),
            ttk.Button(only, text="Build for a real Wii", command=lambda: self.start_build(wii=True)),
        ]
        Tooltip(self.action_buttons[-1], "Makes a folder for an SD card, for the Riivolution channel on a real Wii, and opens it. Only the start of the game is "
                                         "tested there. Solo games only, without shiny colours; keys can't do the swings there.")
        for b in self.action_buttons[1:]:
            b.pack(side="left", padx=px((0, 4)))
        more = ttk.Frame(rows)
        more.pack(fill="x", pady=px((4, 0)))
        for text, cmd in (("Uninstall from Dolphin", self.uninstall), ("Open output folder", self.open_output),
                          ("Reset to standard", self.reset),
                          ("Setup...", self.reopen_setup)):
            ttk.Button(more, text=text, command=cmd).pack(side="left", padx=px((0, 4)))
        self.page.wheel_everywhere()
        self.set_values(self.saved)
        for name, var in self.vars.items():
            var.trace_add("write", lambda *_: self.refresh())
        self.update_seed_note()

    def add_merged_row(self, row_parent, label, text, shown=None):
        """One drop-down for several on/off options (MergedList is what it opens), or for a "picks" option (PicksList)."""
        line = ttk.Frame(row_parent)
        self.merged_vars[label] = tk.StringVar()
        ttk.Label(line, text=(shown or label) + ":").pack(side="left")
        box = ttk.Combobox(line, textvariable=self.merged_vars[label], state="readonly", width=17)
        box.pack(side="left", padx=px(4))
        for event in ("<Button-1>", "<Down>", "<space>"):
            box.bind(event, lambda _: self.show_merged(label))
        self.merged_boxes[label] = box
        Tooltip(line, lambda: self.help_text(label, text))
        return line

    def add_option_row(self, row_parent, o):
        parent = ttk.Frame(row_parent)      # one row: the control (or its weights), then the "weights..." link
        if o.kind == "bool":
            var = tk.BooleanVar()
            w = ttk.Checkbutton(parent, text=o.label, variable=var, command=lambda: self.only_one(o.name))
        elif o.kind == "choice":   # a drop-down of the choices' labels
            var = tk.StringVar()
            w = ttk.Frame(parent)
            ttk.Label(w, text=o.label + ":").pack(side="left")
            labels = list(o.labels.values())
            ttk.Combobox(w, textvariable=var, values=labels, state="readonly",
                         width=max(map(len, labels)) + 2).pack(side="left", padx=px(4))
        elif o.kind == "range":    # a slider with its number beside it
            var = tk.StringVar()
            w = ttk.Frame(parent)
            ttk.Label(w, text=o.label + ":").pack(side="left")
            tk.Scale(w, variable=var, from_=o.low, to=o.high, orient="horizontal", width=px(15), sliderlength=px(30), length=px(220),
                     showvalue=False).pack(side="left", padx=px(4))
            number_box(w, var, o.low, o.high).pack(side="left")
        else:
            var = tk.StringVar()
            w = ttk.Frame(parent)
            ttk.Label(w, text=o.label + ":").pack(side="left")
            ttk.Entry(w, textvariable=var, width=8).pack(side="left", padx=px(4))
        summary = ttk.Label(parent)
        link = ttk.Label(parent, style="Link.TLabel", text="weights...", cursor="hand2")
        link.bind("<Button-1>", lambda _: self.edit_weights(o.name))
        self.rows[o.name] = (w, summary, link)      # set_value() shows them
        if not o.used:
            for child in [w, *w.winfo_children()]:
                with contextlib.suppress(tk.TclError):
                    child.state(["disabled"])
        Tooltip(w, lambda: self.help_text(o.name, o.help))
        Tooltip(summary, lambda: self.help_text(o.name, o.help))
        Tooltip(link, "Let the seed choose this option: give each value a weight")
        self.vars[o.name] = var
        return parent

    def toggle_advanced(self):
        if self.adv_shown.get():
            self.advanced.pack(fill="x")
            self.root.after_idle(self.page.see, self.advanced)
        else:
            self.advanced.pack_forget()

    # ---- actions ----
    def last_seed(self):
        from randomizer import randomize
        return int(randomize.SEED_FILE.read_text()) if randomize.SEED_FILE.exists() else None

    def update_seed_note(self):
        last = self.last_seed()
        self.seed_note.config(text=f"empty = last seed ({last})" if last is not None else "empty = a random seed")

    def roll(self):
        self.vars["seed"].set(str(random.randrange(1_000_000)))

    def pick_file(self, var):
        path = filedialog.askopenfilename(title="Spectrobes: Origins game file",
                                          filetypes=[("Wii disc images", "*.rvz *.iso *.wbfs *.ciso *.gcz"), ("All files", "*.*")])
        if path:
            var.set(path)

    def pick_folder(self, var, title="Dolphin folder (with Dolphin.exe)"):
        path = filedialog.askdirectory(title=title)
        if path:
            var.set(path)

    def reopen_setup(self):
        self.main_frame.pack_forget()
        s = setup.status()
        self.archipelago_dir.set(setup.archipelago_dir() or "")
        self.game_var.set(s["game_file"] or "")
        self.dolphin_var.set(s["dolphin_dir"])
        self.setup_frame.pack(fill="x", before=self.log_box)

    def do_setup(self):
        if problem := setup.dolphin_problem(self.dolphin_var.get()):
            messagebox.showerror(TITLE, problem)
            return
        tool = setup.dolphin_tool_in(self.dolphin_var.get())
        game, archipelago = self.game_var.get(), self.archipelago_dir.get().strip()
        if archipelago and not (Path(archipelago) / setup.LAUNCHER).exists():
            messagebox.showerror(TITLE, f"No {setup.LAUNCHER} in the Archipelago folder: pick the folder it is in, or leave the box empty.")
            return

        def job():
            problem = setup.check_game(game, tool)
            if problem:
                print(problem)
                return
            setup.save_config(game, tool, archipelago)
            # GAME was read when the program started; a new config may name another game folder
            setup.unpack(game, tool)
        self.run_job(job, done=self.show_screen)

    def start_build(self, install=False, play=False, wii=False):
        try:
            opts = self.current()
        except ValueError as e:
            messagebox.showerror(TITLE, str(e))
            return
        last = self.last_seed()
        if opts.get("seed") is not None and last is not None and opts["seed"] != last:
            if not messagebox.askyesno(TITLE, f"The seed changes from {last} to {opts['seed']}.\n\nSaves made with "
                                       f"seed {last} will show other adult and evolved Spectrobes. Build anyway?"):
                return
        if wii and opts["shiny_colours"] != "none" and not self.busy:       # the build leaves them out anyway; the window shows it
            self.set_value("shiny_colours", "none")
            opts = self.current()
            self.log("A game for a real Wii has no shiny colours, so they are unticked.\n")
        self.remember()
        if wii and self.archipelago.get():
            self.log("Archipelago is ticked, but a real Wii can only play solo games. This makes a solo game.\n")

        def job():
            try:
                from randomizer import progress, randomize
                with progress.told(lambda share, text: self.q.put(("progress", (share, text)))):
                    seed = randomize.run(opts, install_it=install, play_it=play, wii=wii)
            except BaseException:       # run_job says why
                self.q.put(("progress", (None, "It didn't work: see below.", "Failed")))
                raise
            self.q.put(("progress", (1, "Finished.", "Finished")))
            self.q.put(("seed", seed))
            if wii:
                self.q.put(("open", randomize.OUT / wii_build.FOLDER))
        if not self.busy:
            self.build_bar.show(0, "Getting ready")
        self.run_job(job, done=self.update_seed_note)

    def make_shared(self):
        """Have Archipelago make the shared game from the players' .yaml files: those around the .exe, or in a folder the player picks."""
        archipelago = self.find_archipelago(same=True)
        if not archipelago:
            return
        here = beside_exe()
        folder = here.get("initialdir")
        files = setup.player_files(folder) if folder else []
        if files:
            names = "\n".join(f"- {f.relative_to(folder)}" for f in files)
            use = messagebox.askyesnocancel(TITLE, f"Make one shared game from {'this file' if len(files) == 1 else f'these {len(files)} files'}?\n\n"
                                                   f"{names}\n\nNo = pick another folder.")
            if use is None:
                return
            files = files if use else []
        if not files:
            folder = filedialog.askdirectory(title="The folder with every player's .yaml", **here)
            if not folder:
                return
            files = setup.player_files(folder)
            if not files:
                messagebox.showinfo(TITLE, f"No player's .yaml in {folder}.")
                return
        out, name = here.get("initialdir") or folder, self.name.get()
        self.log(f"Making the shared game from {', '.join(f.name for f in files)}...\n")
        self.run_job(lambda: setup.make_shared(archipelago, files, out, name))

    def play_shared(self):
        """Build and start the player's side of a shared game, as opening its .apspectrobes file with Archipelago does.
        The only such file beside the .exe is taken; with none or several there, the player picks."""
        here = beside_exe()
        found = list(Path(here["initialdir"]).glob("*.apspectrobes")) if here else []
        file = found[0] if len(found) == 1 else filedialog.askopenfilename(
            title="Your file of the shared game", **here, filetypes=[("Archipelago game file", "*.apspectrobes")])
        if file:
            self.open_client(Path(file))

    def open_client(self, file=None):
        """The Archipelago section's button: opens the client. With an .apspectrobes file the client builds and starts that game too."""
        folder = self.find_archipelago()
        if not folder:
            return
        address = setup.start_client(folder, file)
        self.log("Opening the Archipelago client. It takes a few seconds.\n")
        if address:
            self.log(f"The server runs on this computer, so it connects to {address} by itself.\n")
        if file:
            self.log(f"It then builds {file.name} and starts Dolphin. If it asks for the randomizer, choose this program.\n")

    def find_archipelago(self, same=False):
        """The Archipelago folder with our world in it, or None after saying what is missing. same: it must be this program's
        version of the world, since this program can't build a game made with another."""
        folder = setup.archipelago_dir()
        if not folder:
            messagebox.showinfo(TITLE, "Archipelago wasn't found. Install it, or press \"Setup...\" and pick its folder.")
            return None
        ours = json.loads(setup.WORLD_FACTS.read_text(encoding="utf-8"))["world_version"]
        installed = setup.world_version(folder)
        if installed is None:
            messagebox.showinfo(TITLE, f"This Archipelago doesn't have Spectrobes: Origins yet. Double-click {setup.WORLD} to install it, then try again.")
            return None
        if installed != ours and same:
            messagebox.showinfo(TITLE, f"Archipelago has version {installed} of Spectrobes: Origins, this program is {ours}: it couldn't play "
                                       f"the game made. Double-click the {setup.WORLD} that came with this program, then try again.")
            return None
        if installed != ours:
            self.log(f"Archipelago has version {installed} of Spectrobes: Origins, this program is {ours}: install the "
                     f"{setup.WORLD} that came with it.\n")
        return folder

    def uninstall(self):
        from randomizer import randomize
        self.run_job(randomize.uninstall)

    def open_output(self):
        folder = gamedata.USER_DIR / "output" / "randomizer"
        if folder.exists():
            os.startfile(folder)
        else:
            messagebox.showinfo(TITLE, "Nothing built yet.")

    def changed_labels(self):
        """The options that are not at their default, by the names the window shows, also the hidden ones."""
        out = {}
        for name in self.vars:
            if name != "seed" and self.is_changed(name):
                out[next((m for m, (names, _) in options.MERGED.items() if name in names), options.BY_NAME[name].label)] = True
        return list(out)

    def reset(self):
        """Every option back to its default, weights too, after asking. The seed and the player name stay."""
        changed = self.changed_labels()
        if not changed:
            messagebox.showinfo(TITLE, "Everything is at its standard setting already.")
            return
        if messagebox.askyesno(TITLE, f"Put {'this' if len(changed) == 1 else f'these {len(changed)}'} back to standard?\n\n- "
                               + "\n- ".join(changed) + "\n\nThe seed and the player name stay. Files you saved don't change."):
            self.set_values({"seed": self.vars["seed"].get()})
            self.log("All settings are back to standard.\n")

    def load_file(self):
        path = filedialog.askopenfilename(title="Load .yaml", **beside_exe(), filetypes=[("Archipelago .yaml", "*.yaml *.yml")])
        if not path:
            return
        try:
            found = settings.parse(Path(path).read_text(encoding="utf-8"), Path(path).name)
        except settings.SettingsError as e:
            messagebox.showerror(TITLE, str(e))
            return
        if any(found["options"].get(name, options.BY_NAME[name].default) != options.BY_NAME[name].default for name in ARCHIPELAGO):
            self.archipelago.set(True)
        self.use_name(found)
        self.set_values(found["options"])
        self.log(f"Loaded {path}\n")
        for group in options.ONE_OF:
            if len(both := [n for n in group if found["options"].get(n) is True]) > 1:
                self.log(f"The file has {' and '.join(both)} on, but only one of them can be: {both[0]} stays on.\n")
        left = [n for n, v in found["options"].items() if n not in self.vars and v != options.BY_NAME[n].default]
        if left:
            self.log(f"Not in this window, so not used here: {', '.join(left)}. "
                     "The command line uses them: randomize.py --settings FILE\n")
        if left + found["skipped"]:
            self.log(f"Saving from here leaves out: {', '.join(left + found['skipped'])}. "
                     "Save under another name to keep them in the file.\n")

    def save_file(self):
        try:
            opts = self.current()
            if self.archipelago.get() and (why := settings.name_problem(self.player_name())):
                raise ValueError(f"Archipelago can't use the name {self.player_name()!r}: {why}.")
        except ValueError as e:
            messagebox.showerror(TITLE, str(e))
            return
        path = filedialog.asksaveasfilename(title="Save .yaml", defaultextension=".yaml", initialfile=SAVE_AS, **beside_exe(),
                                            filetypes=[("Archipelago .yaml", "*.yaml")])
        if path:
            settings.write(path, opts, self.player_name())
            self.log(f"Saved {path}\n")

    # ---- background jobs ----
    def show_error(self, kind, error, trace):
        """A click went wrong: say so in the log box. The .exe has no console, so it would look as if nothing happened."""
        self.log(f"Error: {kind.__name__}: {error}\n{''.join(traceback.format_exception(kind, error, trace))}")

    def run_job(self, job, done=None):
        """Run job() in a thread, its printed text going to the log box; one job at a time."""
        if self.busy:
            return
        self.busy = True
        self.set_buttons("disabled")

        def worker():
            writer = QueueWriter(self.q)
            try:
                with contextlib.redirect_stdout(writer), contextlib.redirect_stderr(writer):
                    job()
            except SystemExit as e:        # the build's plain messages (missing config, bad slot)
                if e.code not in (None, 0):
                    self.q.put(("text", f"{e.code}\n"))
            except Exception as e:         # anything else: show it, keep the window open
                self.q.put(("text", f"Error: {type(e).__name__}: {e}\n{traceback.format_exc()}"))
            self.q.put(("done", done))
        threading.Thread(target=worker, daemon=True).start()

    def set_buttons(self, state):
        for b in self.action_buttons + [self.setup_button, self.make_button]:
            b.state([state] if state == "disabled" else ["!disabled"])

    def poll(self):
        """Move text from the background job into the log box (tkinter only from this thread)."""
        try:
            while True:
                kind, value = self.q.get_nowait()
                if kind == "text":
                    self.log(value)
                elif kind == "seed":
                    self.vars["seed"].set(str(value))
                elif kind == "progress":
                    self.build_bar.show(*value)
                elif kind == "open":
                    os.startfile(value)
                elif kind == "done":
                    self.busy = False
                    self.set_buttons("normal")
                    if value:
                        value()
        except queue.Empty:
            pass
        self.root.after(100, self.poll)

    def log(self, text):
        self.log_box.config(state="normal")
        self.log_box.insert("end", text)
        self.log_box.see("end")
        self.log_box.config(state="disabled")

    def close(self):
        if not self.hd.may_close():
            return
        with contextlib.suppress(ValueError, OSError):
            self.remember()
        if self.waiting:
            self.root.after_cancel(self.waiting)
        self.root.destroy()


def draw_only_changes(root):
    """Tk asks Windows to draw every widget again at each step of a size change, about 100 of them here, which made dragging
    the window's edge slow. Every widget already draws itself when its own size changes, so that isn't needed."""
    if sys.platform != "win32":
        return
    user32 = ctypes.WinDLL("user32")        # an own copy, so these types change nothing for others
    user32.GetParent.restype, user32.GetParent.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
    user32.GetClassLongPtrW.restype, user32.GetClassLongPtrW.argtypes = ctypes.c_size_t, [ctypes.c_void_p, ctypes.c_int]
    user32.SetClassLongPtrW.restype = ctypes.c_size_t
    user32.SetClassLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_size_t]
    inside = root.winfo_id()
    for window in (inside, user32.GetParent(inside)):       # Tk has one kind of window for widgets, one for the frame around them
        style = user32.GetClassLongPtrW(window, CLASS_STYLE)
        user32.SetClassLongPtrW(window, CLASS_STYLE, style & ~REDRAW_ALL)


def sharp_icon(root):
    """Give the taskbar the icon in exactly its own size. Tk takes the one for Alt+Tab and the like (40 pixels at
    125% scaling, 32 at 100%), and the taskbar's squeezing it (to 30 or 24) blurs it."""
    if sys.platform != "win32":
        return
    user32 = ctypes.WinDLL("user32")        # an own copy, so these types change nothing for others
    pointer, number = ctypes.c_void_p, ctypes.c_int
    user32.GetParent.restype, user32.GetParent.argtypes = pointer, [pointer]
    user32.LoadImageW.restype = pointer
    user32.LoadImageW.argtypes = [pointer, ctypes.c_wchar_p, ctypes.c_uint, number, number, ctypes.c_uint]
    user32.SetClassLongPtrW.restype, user32.SetClassLongPtrW.argtypes = ctypes.c_size_t, [pointer, number, pointer]
    size = px(TASKBAR_ICON)
    icon = user32.LoadImageW(None, str(ICON), 1, size, size, 0x10)      # 1: an icon; 0x10: from a file
    if icon:                                # else Tk's stays
        user32.SetClassLongPtrW(user32.GetParent(root.winfo_id()), BIG_ICON, icon)


def number_box(parent, var, low, high):
    """A slider's number, which can be typed too. var: the slider's. What is typed counts at once, kept between low and high."""
    typed = tk.StringVar(value=var.get())
    box = ttk.Entry(parent, textvariable=typed, width=max(len(str(low)), len(str(high))) + 1, justify="right")
    box.typed = typed       # else Python drops it
    box.later, box.ours = None, False       # settle()'s timer; whether this code writes now, not the player

    def show(*_):
        """The slider's number: it moved, or a file was loaded."""
        if not box.ours:
            box.ours = True
            typed.set(var.get())
            box.ours = False

    def settle(_event=None):
        """Show what counts, instead of nothing or a number out of range."""
        if box.later:
            box.after_cancel(box.later)
            box.later = None
        show()

    def typing(*_):
        if box.ours:
            return
        if box.later:
            box.after_cancel(box.later)
        box.later = box.after(TYPED_PAUSE, settle)
        with contextlib.suppress(ValueError):       # nothing, or no number: the slider stays
            number = min(high, max(low, int(typed.get())))
            box.ours = True
            var.set(str(number))
            box.ours = False
    var.trace_add("write", show)
    typed.trace_add("write", typing)
    for event in ("<Return>", "<FocusOut>"):
        box.bind(event, settle)
    box.bind("<Destroy>", lambda _: box.later and box.after_cancel(box.later))
    return box


def columns_width(rows, tall):
    """The width of these rows in columns of `tall`; endless while a row isn't measured yet (it says 1 then)."""
    widths = [row.winfo_reqwidth() for row in rows]
    if any(w <= 1 for w in widths):
        return float("inf")
    return sum(max(widths[i:i + tall]) + px(COLUMN_GAP) for i in range(0, len(widths), tall))


def value_text(name, value):
    """A value or random word as the window shows it."""
    if options.random_word(name, value):
        return "any value" if value == "random" else value
    if isinstance(value, bool):
        return "On" if value else "Off"
    return options.label_of(name, value) if options.BY_NAME[name].kind == "choice" else "empty" if value is None else str(value)


def weights_text(name, spec):
    """"Label: On (50%), Off (50%)": what the seed chooses from; values with weight 0 are left out."""
    total = sum(w for _, w in spec.pairs)
    parts = [value_text(name, v) + (f" ({100 * w / total:.0f}%)" if w < total else "") for v, w in spec.pairs if w]
    shown = ", ".join(parts[:4]) + (f" and {len(parts) - 4} more" if len(parts) > 4 else "")
    return f"\U0001F3B2 {options.BY_NAME[name].label}: {shown}"


def beside_exe():
    """For a file dialog: start in the folder the .exe is in. Without the .exe Windows picks the last one used."""
    return {"initialdir": str(Path(sys.executable).parent)} if getattr(sys, "frozen", False) else {}


def descendants(widget):
    """Everything inside a widget."""
    return [w for child in widget.winfo_children() for w in (child, *descendants(child))]


def how_many(on, of):
    return {0: "None", of: "All"}.get(on, f"{on} of {of}")


PICKS = [o.name for o in options.OPTIONS if o.kind == "picks"]
CHANCE, FIRST_CHANCE = "rare_colours", 10       # the slider that both colour lists need above 0; what a first tick sets it to
PICKS_WIDTH = 6     # columns of a PicksList: twice child, adult and evolved
TASKBAR = 48        # kept free at the bottom of the screen
FIRST_TICK = 3      # the row of its first option in a MergedList, below All, None and a line


class MergedList(tk.Toplevel):
    """What a merged drop-down opens: All, None and each option with its own tick, which counts at once. All and None close
    it, and so does a click beside it; a tick doesn't, so that several can be set. window: the settings Window."""
    def __init__(self, window, label):
        super().__init__(window.root)
        self.withdraw()                 # hidden until it has its place: -topmost forgets a move that Windows hasn't made yet
        self.window, self.label, self.boxes = window, label, {}
        self.overrideredirect(True)     # no title bar: a list, not a window
        body = ttk.Frame(self, padding=px(6), relief="solid", borderwidth=1)
        body.pack(fill="both", expand=True)
        self.whole = {}
        for row, (text, on) in enumerate((("All", True), ("None", False))):
            self.whole[text] = ttk.Radiobutton(body, text=text, value=text, variable=window.merged_vars[label],
                                               command=lambda on=on: self.choose(label, on))
            self.whole[text].grid(row=row, column=0, sticky="w")
        ttk.Separator(body).grid(row=2, column=0, columnspan=PICKS_WIDTH, sticky="ew", pady=px(4))
        self.add_ticks(body)
        self.bind("<Escape>", lambda _: self.destroy())
        self.bind("<Button-1>", self.clicked)
        self.fill()
        theme.dress(self)
        box = window.merged_boxes[label]
        self.update_idletasks()
        x, y = box.winfo_rootx(), box.winfo_rooty() + box.winfo_height()
        right, bottom = self.winfo_vrootx() + self.winfo_vrootwidth(), self.winfo_vrooty() + self.winfo_vrootheight() - px(TASKBAR)
        if x < right and y < bottom:        # a big list moves left or up until it is on the screen, over the drop-down if it has to
            x, y = min(x, right - self.winfo_reqwidth()), max(min(y, bottom - self.winfo_reqheight()), self.winfo_vrooty())
        self.geometry(f"+{x}+{y}")
        self.attributes("-topmost", True)  # Windows knows no owner for a window without a title bar: transient() put it under the main one
        self.deiconify()
        self.lift()
        self.grab_set()                 # clicks beside it come here too
        self.focus_set()
        self.bind("<FocusOut>", lambda _: self.after_idle(self.left))

    def add_ticks(self, body):
        """A tick for each option."""
        for row, name in enumerate(options.MERGED[self.label][0], FIRST_TICK):
            o = options.BY_NAME[name]
            box = ttk.Checkbutton(body, text=o.label, variable=self.window.vars[name])
            box.grid(row=row, column=0, sticky="w")
            summary = ttk.Label(body, style="Link.TLabel", cursor="hand2")      # weights from a settings file
            summary.bind("<Button-1>", lambda _, name=name: self.window.edit_weights(name))
            self.boxes[name] = box, summary
            Tooltip(box, lambda o=o: self.window.help_text(o.name, o.help), under=self)

    def left(self):
        """Another program is in front now: the list would stay on top of it."""
        if self.winfo_exists() and self.focus_displayof() is None:
            self.destroy()

    def choose(self, label, on):
        self.destroy()
        self.window.set_merged(label, on)

    def clicked(self, event):
        if not (0 <= event.x_root - self.winfo_rootx() < self.winfo_width() and
                0 <= event.y_root - self.winfo_rooty() < self.winfo_height()):
            self.destroy()

    def fill(self):
        """After any change: which can be ticked, and the weights instead of a tick."""
        for row, (name, (box, summary)) in enumerate(self.boxes.items(), FIRST_TICK):
            weights = self.window.weights.get(name)
            box.config(state="disabled" if name in self.window.why or weights else "normal")
            if weights:
                summary.config(text=weights_text(name, weights))
                summary.grid(row=row, column=1, sticky="w", padx=px((8, 0)))
            else:
                summary.grid_remove()

    def destroy(self):
        self.window.menu = None
        super().destroy()


class PicksList(MergedList):
    """The same for a "picks" option: a tick for each name. Each line of Spectrobes has a row, in the order of the game's files,
    with a column for child, adult and evolved; a place stays empty if that form isn't in the list."""
    def add_ticks(self, body):
        names = options.BY_NAME[self.label].choices
        forms = len(options.FORMS)
        lines = sorted({options.line_and_form(name)[0] for name in names})
        tall = -(-len(lines) // 2)                  # lines in the left half; the right half has the rest
        self.ticks = {}
        for name in names:
            line, form = options.line_and_form(name)
            line = lines.index(line)
            column = line // tall * forms + form
            if not body.grid_slaves(FIRST_TICK, column):        # no heading over an empty column
                ttk.Label(body, text=options.FORMS[form], font=("Segoe UI", 9, "bold")).grid(row=FIRST_TICK, column=column, sticky="w")
            self.ticks[name] = tk.BooleanVar(self)
            self.boxes[name] = ttk.Checkbutton(body, text=name, variable=self.ticks[name], command=self.tick)
            self.boxes[name].grid(row=FIRST_TICK + 1 + line % tall, column=column, sticky="w",
                                  padx=px((0, 24 if form == forms - 1 and line < tall else 8)))

    def tick(self):
        self.window.set_picked(self.label, [name for name, on in self.ticks.items() if on.get()])

    def fill(self):
        on = self.window.picked(self.label)
        for name, var in self.ticks.items():
            var.set(name in on)


class WeightsDialog(tk.Toplevel):
    """A weight for each value of one option. OK gives done() an options.Weighted (or one plain value, if only
    one can come up); "Use one value" gives back a plain value. count: makes the line about the number of
    checks from the value being edited (None: this option doesn't change it)."""
    def __init__(self, parent, name, value, done, count=None):
        super().__init__(parent)
        self.withdraw()         # hidden until it has its place, or it flashes up in the corner of the screen
        self.name, self.done, self.entries = name, done, []     # entries: (value, its slider's number as text)
        self.chances = []       # the "33%" label beside each slider
        o = options.BY_NAME[name]
        self.title("Weights")
        self.transient(parent)
        self.resizable(False, False)
        body = ttk.Frame(self, padding=px(10))
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=o.label, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        ttk.Label(body, text="The seed picks one value. A value with weight 50 comes up twice as often as one with 25; "
                             "0 = never.", wraplength=px(380), justify="left").pack(anchor="w", pady=px((0, 6)))
        self.count, self.count_label = count, ttk.Label(body)
        self.rows = ttk.Frame(body)
        self.rows.pack(fill="x")
        given = dict(value.pairs) if isinstance(value, options.Weighted) else {value: 50}
        self.top = max(100, *(int(w) for w in given.values()))      # a file may hold weights over 100
        usual = {"bool": [True, False], "choice": o.values,
                 "range": ["random", "random-low", "random-middle", "random-high"]}.get(o.kind, [])
        for v in [*given, *(u for u in usual if u not in given)]:
            self.add_row(v, given.get(v, 0))
        if o.kind not in ("bool", "choice"):
            more = ttk.Frame(body)
            more.pack(fill="x", pady=px((6, 0)))
            self.new = tk.StringVar()
            ttk.Entry(more, textvariable=self.new, width=20).pack(side="left")
            ttk.Button(more, text="Add value", command=self.add_value).pack(side="left", padx=px(4))
            if o.kind == "range":
                ttk.Label(body, text=f"A number from {o.low} to {o.high}, or e.g. random-range-10-30.").pack(anchor="w")
        if count:
            self.count_label.pack(anchor="w", pady=px((6, 0)))
        buttons = ttk.Frame(body)
        buttons.pack(fill="x", pady=px((10, 0)))
        ttk.Button(buttons, text="OK", command=self.ok).pack(side="left")
        ttk.Button(buttons, text="Use one value", command=self.one_value).pack(side="left", padx=px(4))
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="left")
        self.bind("<Escape>", lambda _: self.destroy())
        theme.dress(self)
        self.geometry(f"+{parent.winfo_rootx() + px(60)}+{parent.winfo_rooty() + px(80)}")
        self.deiconify()
        self.grab_set()

    def add_row(self, value, weight):
        n = len(self.entries)
        var = tk.StringVar(value=str(weight))
        ttk.Label(self.rows, text=value_text(self.name, value)).grid(row=n, column=0, sticky="w", padx=px((0, 12)))
        tk.Scale(self.rows, variable=var, from_=0, to=self.top, orient="horizontal", width=px(15), sliderlength=px(30), length=px(200),
                 showvalue=False).grid(row=n, column=1, pady=px(1))
        number_box(self.rows, var, 0, self.top).grid(row=n, column=2, padx=px((6, 0)))
        chance = ttk.Label(self.rows, width=7)
        chance.grid(row=n, column=3, padx=px((6, 0)))
        self.entries.append((value, var))
        self.chances.append(chance)
        var.trace_add("write", lambda *_: self.show_chances())
        self.show_chances()

    def show_chances(self):
        """Each weight, and the chance it gives next to the others."""
        weights = [int(var.get()) for _, var in self.entries]
        for w, chance in zip(weights, self.chances):
            chance.config(text=f"{100 * w / sum(weights):.0f}%" if w else "never")
        if self.count and any(weights):
            self.count_label.config(text=self.count(options.weighted(self.name, [(v, w) for (v, _), w in zip(self.entries, weights)])))

    def add_value(self):
        try:
            value = options.checked(self.name, self.new.get())
            if value in [v for v, _ in self.entries]:
                raise ValueError(f"{value_text(self.name, value)} is already in the list")
        except ValueError as e:
            messagebox.showerror(TITLE, str(e), parent=self)
            return
        self.add_row(value, 50)
        theme.dress(self.rows)
        self.new.set("")

    def ok(self):
        try:
            spec = options.weighted(self.name, [(v, var.get()) for v, var in self.entries])
        except ValueError as e:
            messagebox.showerror(TITLE, str(e), parent=self)
            return
        self.destroy()
        self.done(spec)

    def one_value(self):
        """Back to a normal control, at the likeliest plain value."""
        plain = [(int(var.get()), v) for v, var in self.entries
                 if not options.random_word(self.name, v)]
        value = max(plain, key=lambda p: p[0])[1] if plain else options.BY_NAME[self.name].default
        self.destroy()
        self.done(value)


class Tooltip:
    """Shows an option's help line while the mouse is over it.

    The mouse crossing between a row and the drop-down inside it reports "enter" again without a "leave", and an open
    drop-down list swallows the "leave". So there is only ever one box, a click closes it, and it looks for the mouse itself.
    under: what it shows below, if not the widget (in a list it would cover the next options)."""
    def __init__(self, widget, text, under=None):
        self.widget, self.text, self.tip, self.under = widget, text, None, under or widget
        widget.bind("<Enter>", self.show)
        widget.bind("<Leave>", self.left)
        for w in (widget, *widget.winfo_children()):
            w.bind("<ButtonPress>", self.hide, add="+")
        widget.bind("<Unmap>", self.hide, add="+")

    def mouse_over(self):
        x, y = self.widget.winfo_pointerxy()
        left, top = self.widget.winfo_rootx(), self.widget.winfo_rooty()
        return left <= x < left + self.widget.winfo_width() and top <= y < top + self.widget.winfo_height()

    def left(self, _):
        if not self.mouse_over():       # still over it: only onto the drop-down or slider inside the row
            self.hide()

    def watch(self):
        """Every 0.1 s while the box shows: close it once the mouse is somewhere else."""
        if self.tip:
            if self.mouse_over():
                self.tip.after(100, self.watch)
            else:
                self.hide()

    def show(self, _=None):
        if self.tip:
            return
        x, y = self.widget.winfo_rootx() + px(20), self.under.winfo_rooty() + self.under.winfo_height() + px(2)
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x}+{y}")
        tk.Label(self.tip, text=self.text() if callable(self.text) else self.text, background=theme.color("tip"),
                 foreground=theme.color("tip text"), relief="solid", borderwidth=1,
                 wraplength=px(420), justify="left").pack()
        self.tip.after(100, self.watch)

    def hide(self, _=None):
        if self.tip:
            self.tip.destroy()
            self.tip = None


def opening_size(screen_width, screen_height):
    """The window's first size: wide enough for columns, so every option and button fits the height (one column needs 1,135)."""
    return f"{min(px(1150), screen_width - px(40))}x{min(px(900), screen_height - px(120))}"


def main():
    if "-h" in sys.argv or "--help" in sys.argv:
        print(__doc__.split("\nDetails")[0])
        return
    theme.real_pixels()
    root = tk.Tk()
    with contextlib.suppress(tk.TclError):
        root.iconbitmap(default=str(ICON))      # default: the windows it opens too
    root.geometry(opening_size(root.winfo_screenwidth(), root.winfo_screenheight()))
    Window(root)
    root.mainloop()


if __name__ == "__main__":
    main()
