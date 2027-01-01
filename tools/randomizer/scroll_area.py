"""A part of the settings window that scrolls when it is taller than its room (library: used by window.py).

What it does:
  ScrollArea holds one frame, `inside`. As long as that fits, it looks like a plain frame. Once it is taller than `limit`, a
  scrollbar appears beside it and the mouse wheel moves it, also over a drop-down, which would otherwise change its value.

How to use:
  from randomizer.scroll_area import ScrollArea
  area = ScrollArea(parent); put widgets into area.inside; area.wheel_everywhere() once they are all there
  area.set_limit(pixels)      the most height it may take

Notes:
  Going through the widgets with Tab brings each into view.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.theme import ..." works
from tkinter import ttk

from randomizer.theme import px

NOTCH, WHEEL_STEP = 120, 60         # what Windows reports for one notch of the wheel, and how many pixels that moves


class ScrollArea(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.limit = None           # the most height; None until the window has a size
        self.top = 0                # how many pixels of `inside` are above the edge
        self.scrolls = False        # whether it is taller than its room
        self.view = ttk.Frame(self)
        self.bar = ttk.Scrollbar(self, command=self.bar_moved)
        self.view.pack(side="left", fill="both", expand=True)
        self.inside = ttk.Frame(self.view)
        self.inside.place(x=0, y=0, relwidth=1)
        self.inside.bind("<Configure>", self.fit)
        window = self.winfo_toplevel()
        window.bind("<MouseWheel>", self.wheel, add="+")
        window.bind("<<TraverseIn>>", self.tabbed, add="+")

    def wheel_everywhere(self):
        """The drop-downs inside leave the wheel to the page while it scrolls."""
        todo = [self.inside]
        while todo:
            widget = todo.pop()
            todo += widget.winfo_children()
            if widget.winfo_class() == "TCombobox":
                widget.bind("<MouseWheel>", self.wheel)

    def set_limit(self, limit):
        if limit != self.limit:
            self.limit = limit
            self.fit()

    def fit(self, _event=None):
        """Take the height `inside` needs, up to the limit, and show the bar if that isn't enough."""
        tall = self.inside.winfo_reqheight()
        room = tall if self.limit is None else max(1, min(tall, self.limit))
        self.view.config(height=room, width=self.inside.winfo_reqwidth())
        if self.scrolls != (tall > room):
            self.scrolls = tall > room
            if self.scrolls:
                self.bar.pack(side="right", fill="y", padx=px((4, 0)), before=self.view)
            else:
                self.bar.pack_forget()
        self.top = min(max(self.top, 0), tall - room)
        self.inside.place(y=-round(self.top))
        self.bar.set(self.top / tall, (self.top + room) / tall)

    def move_to(self, top):
        self.top = top
        self.fit()

    def bar_moved(self, what, number, unit=None):
        """The scrollbar was dragged ("moveto", a part of the whole) or clicked ("scroll", steps, their unit)."""
        if what == "moveto":
            self.move_to(float(number) * self.inside.winfo_reqheight())
        else:
            self.move_to(self.top + int(number) * (px(WHEEL_STEP) if unit == "units" else self.view.winfo_height() * 0.9))

    def holds(self, widget):
        return str(widget).startswith(f"{self.inside}.")

    def wheel(self, event):
        if self.scrolls and self.holds(event.widget):
            self.move_to(self.top - event.delta / NOTCH * px(WHEEL_STEP))
            return "break"          # a drop-down keeps its value
        return None

    def tabbed(self, event):
        if self.holds(event.widget):
            self.see(event.widget)

    def see(self, widget):
        """Move just far enough that the widget shows; of one taller than the room, its top."""
        self.update_idletasks()
        self.fit()
        y = widget.winfo_rooty() - self.inside.winfo_rooty()
        room, gap = int(str(self.view.cget("height"))), px(8)
        self.move_to(min(max(self.top, y + widget.winfo_height() + gap - room), y - gap))
