"""The settings window's HD textures tab: makes sharper pictures for the game, apart from the randomizer (library).

What it does:
  Says beforehand that it takes a while and was only tried on one graphics card, then has hd_textures.py make and install the pack in the
  background: a progress bar with the time left, Stop (it goes on from there later) and Remove from Dolphin.

How to run:
  Nothing to run on its own: double-click Randomizer.pyw and choose the HD textures tab.

Notes:
  Nothing here changes a seed, the settings or a save. The work itself: tools/randomizer/hd_textures.py.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer import ..." works
import importlib.util
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from randomizer import hd_textures, setup
from randomizer.theme import px

TITLE = "HD textures"
INTRO = ("Optional, and separate from the randomizer: makes the pictures of menus, people, Spectrobes, enemies and items sharper. It works "
         "with every seed and with the normal game, and changes no seed or save. Landscapes stay as they are unless you tick them "
         "below, except the village's cloths and one cave.")
FACTS = (
    ("It takes a while.", "About 15 minutes on the one computer it was tried on (an RTX 5070). An older or a laptop graphics card can "
                          "take an hour or much longer. You can stop, and go on another time."),
    ("Untested on other graphics cards.", "The screen may freeze for a moment, or it may not work at all. If the upscaler reports an error or "
                                          "makes broken pictures, it stops and installs nothing. Save your work in other programs first."),
    ("Don't play meanwhile.", "It needs the graphics card. It pauses by itself while Dolphin is open, but not for other games."),
    ("It downloads one program.", f"Real-ESRGAN, the upscaler: 45 MB, once, from its GitHub page. It needs {hd_textures.SPACE} GB of free space while "
                                  f"it works; the finished pictures take {hd_textures.SIZE} GB."))
AREAS = "Also the landscapes: ground, walls and trees"
AREAS_FACT = ("Only a modest gain: crisper close to the camera, hardly any difference far away. On the RTX 5070 it takes about 40 minutes more. "
              f"It needs {hd_textures.SPACE_AREAS} GB of free space while it works, and the finished pictures take {hd_textures.SIZE_AREAS} GB. Adding "
              "them later makes everything again.")
SHARPER = f"Also draw the game at {hd_textures.RESOLUTION}x resolution, if Dolphin is still at 1x (more work for the graphics card)"
ASK = ("This can take from {least} to several hours, and it was only tried on one graphics card (an RTX 5070).\n\nIt downloads the upscaler "
       "Real-ESRGAN (45 MB) if it isn't there yet, and puts the pictures into your Dolphin when they are done.\n\nStart now?")
OTHER = ("\n\nDolphin already has another texture pack for this game. It stays, and where both have the same picture either one may show.")


def ask(areas):
    """The question before it starts."""
    return ASK.format(least="about an hour" if areas else "15 minutes")


def time_left(done, total, seconds):
    """"about 12 minutes left", from how long the work so far took."""
    left = seconds * (total - done) / done / 60
    if left < 1.5:
        return "about a minute left"
    return f"about {left:.0f} minutes left" if left < 90 else f"about {left / 60:.1f} hours left"


class HdTab(ttk.Frame):
    """The tab itself. work: another hd_textures in tests."""

    def __init__(self, parent, work=hd_textures):
        super().__init__(parent, padding=px(10))
        self.work, self.process, self.stopping, self.q = work, None, False, queue.Queue()
        ttk.Label(self, text=INTRO, wraplength=px(520), justify="left").pack(anchor="w", pady=px((0, 8)))
        box = ttk.LabelFrame(self, text="Before you start", padding=px(8))
        box.pack(fill="x")
        for title, text in FACTS:
            ttk.Label(box, text=title, font=("Segoe UI", 9, "bold")).pack(anchor="w")
            ttk.Label(box, text=text, wraplength=px(500), justify="left").pack(anchor="w", pady=px((0, 6)))
        self.areas = tk.BooleanVar(self, False)
        ttk.Checkbutton(self, text=AREAS, variable=self.areas).pack(anchor="w", pady=px((8, 0)))
        ttk.Label(self, text=AREAS_FACT, wraplength=px(500), justify="left").pack(anchor="w", padx=px((20, 0)))
        self.sharper = tk.BooleanVar(self, True)
        ttk.Checkbutton(self, text=SHARPER, variable=self.sharper).pack(anchor="w", pady=px((8, 4)))
        row = ttk.Frame(self)
        row.pack(fill="x", pady=px((4, 6)))
        self.make_button = ttk.Button(row, text="Make HD textures...", command=self.make)
        self.stop_button = ttk.Button(row, text="Stop", command=self.stop)
        self.remove_button = ttk.Button(row, text="Remove from Dolphin", command=self.remove)
        for b in (self.make_button, self.stop_button, self.remove_button):
            b.pack(side="left", padx=px((0, 4)))
        self.bar = ttk.Progressbar(self, maximum=1000)
        self.bar.pack(fill="x")
        self.left = ttk.Label(self)
        self.left.pack(anchor="w", pady=px((2, 4)))
        self.log_box = tk.Text(self, height=5, wrap="word", state="disabled")
        self.log_box.pack(fill="both", expand=True)
        self.bind("<Map>", lambda _: self.show())
        self.show()

    def show(self):
        """The buttons as they should be now."""
        busy = self.process is not None
        self.make_button.state(["disabled" if busy else "!disabled"])
        self.stop_button.state(["!disabled" if busy and not self.stopping else "disabled"])
        self.remove_button.state(["disabled" if busy or not self.work.installed() else "!disabled"])

    def log(self, text):
        self.log_box.config(state="normal")
        self.log_box.insert("end", text)
        self.log_box.see("end")
        self.log_box.config(state="disabled")

    def make(self):
        s = setup.status()
        if not s["game_file"] or not s["dolphin_tool"]:
            messagebox.showinfo(TITLE, "Choose your game and your Dolphin folder first: Setup..., on the Randomizer tab.")
        elif not importlib.util.find_spec("PIL"):       # the .exe has it inside
            messagebox.showinfo(TITLE, "This needs the Pillow picture library. Install it with: python -m pip install pillow")
        elif messagebox.askokcancel(TITLE, ask(self.areas.get()) + (OTHER if self.work.other_pack() else "")):
            self.process, self.stopping = self.work.start(self.sharper.get(), self.areas.get()), False
            threading.Thread(target=self.listen, args=(self.process,), daemon=True).start()
            self.bar.config(value=0)
            self.left.config(text="Getting ready...")
            self.show()
            self.poll()

    def listen(self, process):
        """In a thread: what the process prints goes to the queue, then its exit code."""
        for line in process.stdout:
            self.q.put(line)
        self.q.put(process.wait())

    def poll(self):
        while True:
            try:
                got = self.q.get_nowait()
            except queue.Empty:
                break
            if isinstance(got, int):
                self.ended(got)
                return
            if got.startswith(self.work.MARK):
                done, total, seconds = map(int, got.split()[1:])
                self.bar.config(value=1000 * done / total)
                self.left.config(text=f"{100 * done // total}% of the pictures, {time_left(done, total, seconds)}")
            else:
                self.log(got)
        self.after(200, self.poll)

    def ended(self, code):
        if self.stopping:
            self.log("Stopped. What is finished is kept: press Make HD textures to go on.\n")
        self.left.config(text="" if self.stopping else "Finished." if code == 0 else "It didn't work: see below.")
        self.process, self.stopping = None, False
        self.show()

    def stop(self):
        self.stopping = True
        self.left.config(text="Stopping...")
        self.work.stop()
        self.show()

    def remove(self):
        if not messagebox.askokcancel(TITLE, "Take the HD textures out of Dolphin? To have them again, they must be made again."):
            return
        try:
            self.work.remove()
            self.log("The HD textures are out of Dolphin.\n")
        except SystemExit as e:
            messagebox.showinfo(TITLE, str(e.code))
        except OSError as e:
            messagebox.showerror(TITLE, f"Some pictures couldn't be deleted: {e}")
        self.show()

    def may_close(self):
        """Asked by the window before it closes."""
        if self.process is None:
            return True
        if not messagebox.askokcancel(TITLE, "The HD textures are still being made. Stop, and go on another time?"):
            return False
        self.work.stop()
        return True
