"""The settings window's Keys tab: which keyboard key or controller button does which swing, and whether the game hears them (library).

What it does:
  A check box that switches the keys on and off, then a row for each move with its key and its controller button; click one and press another. A line below says whether the running game
  takes the keys. The watching itself is tools/live/key_helper.py, in the background as long as the window is open.

How to run:
  Nothing to run on its own: double-click Randomizer.pyw and choose the Keys tab.

Notes:
  The keys and buttons belong to the player, not to a seed: they are kept in output/keys.json, not in settings files.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from live import ..." works
import queue
import time
import tkinter as tk
from tkinter import ttk

from live import gamepad, key_helper
from live.key_helper import AWAY, DEFAULTS, MOVES, NAMES, NO_GAME, NO_PATCH, OFF, READY
from randomizer.theme import px

WORDS = {"go": ("Go!", "the child searches and digs, a Spectrobe attacks; hammer: hardest hit; awakening song: blue note"),
         "back": ("Come back!", "calls them back; hammer: light hit; awakening song: pink note"),
         "dodge": ("Dodge roll", "in a fight, the way you hold the stick; next to the child: pet it"),
         "guard": ("Shield (hold)", "in a fight, with a shield equipped; where the game asks to hold both controllers up and then swing "
                                    "both, hold this and press the Go! key")}
STATES = {OFF: "Switched off: the keys do nothing. Swinging works as always.",
          AWAY: "Waiting for Dolphin's window to be in front.", NO_GAME: "Dolphin is in front, but the game isn't running in it.",
          NO_PATCH: "This game was built without \"Keyboard keys instead of swings\": tick it, then build and install again.",
          READY: "Connected: the keys work in the running game."}
INTRO = ("These keys do what swinging the Wii Remote and Nunchuk does. They work while this window is open (it may be minimized) and "
         "Dolphin is in front, in a game built with \"Keyboard keys instead of swings\". Choose keys that your Dolphin "
         "controls don't use. Only these keys and buttons are looked at, only while Dolphin is in front, and nothing is recorded.")
PAD_INTRO = ("Controller buttons are optional, for Xbox-type controllers. Take a button away from Dolphin's own controls first, or it does "
             "both things at once. To pick one, click its box and press the button; Delete empties the box, Esc leaves it as it was.")
NO_PAD = "No Xbox-type controller found: plug it in or switch it on."
PAD_LOOK = 30               # milliseconds between looks at the controller while a box waits for a button


class KeysTab(ttk.Frame):
    """The tab itself. path, helper, pads: other ones in tests."""

    def __init__(self, parent, path=key_helper.KEYS_FILE, helper=key_helper.Helper, pads=None):
        super().__init__(parent, padding=px(10))
        self.path, self.keys, self.waiting, self.buttons = path, key_helper.load_keys(path), None, {}
        self.pad, self.pad_waiting, self.pad_buttons = key_helper.load_buttons(path), None, {}     # the controller's side of the same
        self.pads, self.pad_before = pads or gamepad.Pads(), set()
        self.q = queue.Queue()
        ttk.Label(self, text=INTRO, wraplength=px(520), justify="left").grid(row=0, column=0, columnspan=4, sticky="w", pady=px((0, 6)))
        ttk.Label(self, text=PAD_INTRO, wraplength=px(520), justify="left").grid(row=1, column=0, columnspan=4, sticky="w", pady=px((0, 10)))
        self.on = tk.BooleanVar(self, key_helper.load_on(path))
        ttk.Checkbutton(self, text="Use these keys and buttons", variable=self.on, command=self.switch).grid(
            row=2, column=0, columnspan=4, sticky="w", pady=px((0, 6)))
        ttk.Label(self, text="Keyboard").grid(row=3, column=1)
        ttk.Label(self, text="Controller").grid(row=3, column=2)
        for row, move in enumerate(MOVES, 4):
            title, text = WORDS[move]
            ttk.Label(self, text=title, font=("Segoe UI", 9, "bold")).grid(row=row, column=0, sticky="nw", pady=px(4))
            self.buttons[move] = ttk.Button(self, width=16, command=lambda m=move: self.ask(m))
            self.buttons[move].grid(row=row, column=1, sticky="nw", padx=px(10), pady=px(2))
            self.buttons[move].bind("<Key>", self.pressed)
            self.pad_buttons[move] = ttk.Button(self, width=17, command=lambda m=move: self.ask_pad(m))
            self.pad_buttons[move].grid(row=row, column=2, sticky="nw", padx=px((0, 10)), pady=px(2))
            self.pad_buttons[move].bind("<Key>", self.pad_key)
            ttk.Label(self, text=text, wraplength=px(215), justify="left").grid(row=row, column=3, sticky="nw", pady=px(4))
        ttk.Button(self, text="Back to the usual keys", command=self.reset).grid(row=8, column=0, columnspan=2, sticky="w", pady=px((10, 0)))
        self.note = ttk.Label(self, style="Warning.TLabel")
        self.note.grid(row=8, column=2, columnspan=2, sticky="w", pady=px((10, 0)))
        self.status = ttk.Label(self, text=STATES[AWAY if self.on.get() else OFF], wraplength=px(520))
        self.status.grid(row=9, column=0, columnspan=4, sticky="w", pady=px((10, 0)))
        self.columnconfigure(3, weight=1)
        self.show()
        self.helper = helper(self.keys, self.q.put, buttons=self.pad)
        self.helper.on = self.on.get()
        self.helper.start()
        self.after(200, self.poll)
        self.bind("<Destroy>", self.closed)

    def closed(self, event):
        if event.widget is self:
            self.helper.stop.set()
            self.helper.join(1)         # so that it lets go of a held key

    def switch(self):
        """The check box: the running helper stops or starts at once, and it is remembered."""
        self.helper.on = self.on.get()
        self.save()

    def show(self):
        for move, button in self.buttons.items():
            button.config(text="press a key..." if move == self.waiting else self.keys[move])
        for move, button in self.pad_buttons.items():
            button.config(text="press a button..." if move == self.pad_waiting else self.pad[move] or "-")

    def ask(self, move):
        self.waiting, self.pad_waiting = None if self.waiting == move else move, None
        self.note.config(text="")
        self.buttons[move].focus_set()
        self.show()

    def pressed(self, event):
        """A key pressed while a button waits for one. "break" keeps Space and Tab from doing their usual thing."""
        if self.waiting is None:
            return None
        name = NAMES.get(event.keycode)
        taken = next((m for m in MOVES if self.keys[m] == name and m != self.waiting), None)
        if event.keysym == "Escape":
            self.waiting = None
        elif name is None:
            self.note.config(text="That key can't be used here.")
        elif taken:
            self.note.config(text=f"{name} is already {WORDS[taken][0]}")
        else:
            self.keys[self.waiting] = name
            self.waiting = None
            self.note.config(text="")
            self.save()
        self.show()
        return "break"

    def ask_pad(self, move):
        start = self.pad_waiting is None
        self.waiting, self.pad_waiting = None, None if self.pad_waiting == move else move
        self.note.config(text="")
        self.pad_buttons[move].focus_set()
        self.show()
        if start:
            self.pads = type(self.pads)(self.pads.read)     # look for a controller now, not when the pause is over
            self.pad_before = self.pads.down(time.monotonic())
            self.after(PAD_LOOK, self.poll_pad)

    def poll_pad(self):
        """While a box waits: looks at the controllers, but only with this window in front."""
        if self.pad_waiting is None:
            return
        if self.focus_get() is not None:
            self.pad_down(self.pads.down(time.monotonic()))
        self.after(PAD_LOOK, self.poll_pad)

    def pad_down(self, down):
        """down: the controller buttons held now. The first one that wasn't held before is taken."""
        new, self.pad_before = down - self.pad_before, down
        if not self.pads.found:
            self.note.config(text=NO_PAD)
        elif self.note.cget("text") == NO_PAD:
            self.note.config(text="")
        if self.pad_waiting is None or not new:
            return
        name = min(new, key=gamepad.NAMES.index)
        taken = next((m for m in MOVES if self.pad[m] == name and m != self.pad_waiting), None)
        if taken:
            self.note.config(text=f"{name} is already {WORDS[taken][0]}")
        else:
            self.set_pad(name)

    def pad_key(self, event):
        """The keyboard while a box waits for a controller button: Delete empties it, Esc stops waiting."""
        if self.pad_waiting is None:
            return None
        if event.keysym in ("Delete", "BackSpace"):
            self.set_pad(None)
        elif event.keysym == "Escape":
            self.pad_waiting = None
            self.note.config(text="")
            self.show()
        return "break"

    def set_pad(self, name):
        self.pad[self.pad_waiting], self.pad_waiting = name, None
        self.note.config(text="")
        self.save()
        self.show()

    def reset(self):
        """The keyboard's keys only: the controller has no usual buttons."""
        self.keys.update(DEFAULTS)
        self.waiting = self.pad_waiting = None
        self.note.config(text="")
        self.save()
        self.show()

    def save(self):
        try:
            key_helper.save_keys(self.keys, self.path, self.on.get(), self.pad)
        except OSError as e:
            self.note.config(text=f"Couldn't save the keys: {e}")

    def poll(self):
        while not self.q.empty():
            self.status.config(text=STATES[self.q.get()])
        self.after(200, self.poll)
