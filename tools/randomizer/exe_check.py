"""Exe check: presses the window's Archipelago buttons and tick boxes, and opens its drop-downs, inside the packed .exe (library: Randomizer.pyw --check-buttons).

What it does:
  Things can work from the project folder and fail in the .exe, where the project's files are somewhere else and an
  error has no console to show in. build_exe.py starts the new .exe with
  --check-buttons REPORT and renames the .exe to .broken if something fails. The window opens on a Windows desktop
  of its own, which nobody sees, and no other program is started.

How to run (also by hand; the .exe or Randomizer.pyw):
  "Spectrobes Randomizer.exe" --check-buttons REPORT                       writes "ok" or what went wrong into the file REPORT
  "Spectrobes Randomizer.exe" --check-buttons REPORT ARCHIPELAGO PLAYERS   also makes a real shared game from the .yaml files in PLAYERS

Notes:
  It uses a made-up Archipelago folder and settings file, never your own.
"""
import ctypes
import os
import sys
import tempfile
import time
import traceback
import zipfile
from pathlib import Path


def out_of_sight():
    """Windows opened from now on are on a desktop of their own, not on the screen. Windows removes it when this program ends."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.CreateDesktopW.restype = ctypes.c_void_p
    user32.SetThreadDesktop.argtypes = [ctypes.c_void_p]
    desktop = user32.CreateDesktopW(f"randomizer_check_{os.getpid()}", None, None, 0, 0x10000000, None)
    if not desktop or not user32.SetThreadDesktop(desktop):
        raise ctypes.WinError(ctypes.get_last_error())


def drop_downs(root, w, window):
    """Click every drop-down and "weights..." link that shows. Returns what didn't open, or not under its drop-down."""
    wrong, opened, px = [], {"list": 0, "ticks": 0, "weights": 0}, window.px
    root.geometry("1150x900+60+40")
    root.deiconify()

    def until(true):
        """Give Windows and the layout up to 3 seconds. Returns whether it came true."""
        end = time.monotonic() + 3
        while root.update() or not true():
            if time.monotonic() > end:
                return False
            time.sleep(0.02)
        return True

    places = []

    def settled():
        """The columns arrange themselves after the window shows: nothing has moved for ten looks."""
        places.append([(c.winfo_rootx(), c.winfo_rooty(), c.winfo_width()) for c in boxes])
        return len(places) > 10 and all(p == places[-1] for p in places[-10:])

    boxes = [c for c in window.descendants(root) if c.winfo_class() == "TCombobox"]
    if not until(settled):
        wrong.append("the options never stop moving")
    merged = {box: label for label, box in w.merged_boxes.items()}

    def place(name, top, box, free):
        """An open list is under its drop-down, or as near as the screen's edges let it be (a plain one goes above it)."""
        if not until(lambda: top.winfo_viewable() and top.winfo_width() >= px(40) and top.winfo_height() >= px(15)):
            return wrong.append(f"{name}: its list doesn't show ({top.winfo_geometry()})")
        left, under = box.winfo_rootx(), box.winfo_rooty() + box.winfo_height()
        wide, high = top.winfo_width(), top.winfo_height()
        right, bottom = top.winfo_vrootx() + top.winfo_vrootwidth(), top.winfo_vrooty() + top.winfo_vrootheight() - free
        xs, ys = {left}, {under}
        if left + wide > right:
            xs.add(right - wide)
        if under + high > bottom:
            ys |= {max(bottom - high, top.winfo_vrooty()), box.winfo_rooty() - high}
        if not until(lambda: min(abs(top.winfo_rootx() - x) for x in xs) <= 2 and min(abs(top.winfo_rooty() - y) for y in ys) <= 2):
            wrong.append(f"{name}: its list opens at {top.winfo_rootx()}, {top.winfo_rooty()}, not at {left}, {under}")

    for box in boxes:
        if not box.winfo_viewable() or "disabled" in box.state():
            continue
        name = merged.get(box) or box.get()
        box.event_generate("<Button-1>", x=box.winfo_width() - px(8), y=box.winfo_height() // 2)
        if box in merged:
            if not w.menu:
                wrong.append(f"{name}: a click opens nothing")
                continue
            place(name, w.menu, box, px(window.TASKBAR))
            w.menu.destroy()
            opened["ticks"] += 1
        else:
            box.event_generate("<ButtonRelease-1>", x=box.winfo_width() - px(8), y=box.winfo_height() // 2)
            top = window.tk.Toplevel.__new__(window.tk.Toplevel)        # Tk made this list itself: a name for it to ask by
            top.tk, top._w = root.tk, str(root.tk.call("ttk::combobox::PopdownWindow", box))
            place(name, top, box, 0)
            root.tk.call("ttk::combobox::Unpost", box)
            opened["list"] += 1
        root.update()
    for name, (_, _, link) in w.rows.items():
        if not link.winfo_viewable() or name in w.why:
            continue
        link.event_generate("<Button-1>")
        dialogs = lambda: [c for c in root.winfo_children() if isinstance(c, window.WeightsDialog)]
        if not until(lambda: [d for d in dialogs() if d.winfo_viewable() and 0 < d.winfo_rootx() - root.winfo_rootx() < px(100)
                              and 0 < d.winfo_rooty() - root.winfo_rooty() < px(150)]):
            wrong.append(f"{name}: its weights don't open over the window ({[d.winfo_geometry() for d in dialogs()]})")
        for d in dialogs():
            d.destroy()
        opened["weights"] += 1
    if not all(opened.values()):
        wrong.append(f"not every kind of drop-down was there to open: {opened}")
    return wrong


def press(tmp, archipelago=None, players=None):
    """Press the buttons; raises when one doesn't do its work."""
    import ssl  # noqa: F401  for its download
    from PIL import Image  # noqa: F401  what the HD textures tab needs is in the .exe too
    from randomizer import gamedata, setup, window
    from research import hd_pack, textures  # noqa: F401
    fake, config = tmp / "ap", {}
    (fake / "custom_worlds").mkdir(parents=True)
    (fake / setup.LAUNCHER).write_bytes(b"")
    with zipfile.ZipFile(fake / "custom_worlds" / setup.WORLD, "w") as z:
        z.writestr("spectrobes_origins/archipelago.json", setup.WORLD_FACTS.read_text(encoding="utf-8"))
    (tmp / "me.yaml").write_text("name: Me\ngame: Spectrobes Origins\n", encoding="utf-8")
    mine = tmp / "my game.apspectrobes"
    mine.write_bytes(b"")
    config["archipelago_dir"] = str(fake)
    gamedata.load_config = lambda need=(): dict(config)
    setup.server_here = lambda: True
    setup.status = lambda: {"config": "", "game_file": "x", "dolphin_tool": "x", "dolphin_dir": "x", "missing": []}   # the options show
    window.REMEMBER = tmp / "last.yaml"
    window.beside_exe = lambda: {"initialdir": str(tmp)}
    said, started, jobs = [], [], []
    window.messagebox.showinfo = window.messagebox.showerror = lambda title, text, **_: said.append(text)
    window.messagebox.askyesnocancel = lambda *_, **__: True
    setup.subprocess.Popen, popen = lambda command, **_: started.append(command), setup.subprocess.Popen
    try:
        root = window.tk.Tk()
        root.withdraw()
        w = window.Window(root)
        failed = []
        root.report_callback_exception = lambda *e: failed.append("".join(traceback.format_exception(*e)))
        w.run_job = lambda job, done=None: jobs.append(job)
        for button in (w.client_button, w.shared_button, w.make_button):
            button.invoke()
        # the early entry boxes: there once the warp shuffle is on, and only one of them can be on
        w.set_value("warp_shuffle", "across_planets")
        for name in (pair := window.options.ONE_OF[0]):
            w.rows[name][0].invoke()
            if not w.lines[name].winfo_manager() or [n for n in pair if w.current()[n]] != [name]:
                failed.append(f"the tick box {name} doesn't work")
        before = w.current()["skip_tutorials"]
        w.rows["skip_tutorials"][0].invoke()
        if w.current()["skip_tutorials"] == before:
            failed.append("the tick box skip_tutorials doesn't work")
        failed += drop_downs(root, w, window)
    finally:
        setup.subprocess.Popen = popen
    launcher = str(fake / setup.LAUNCHER)
    here = ["--", "--connect", f"localhost:{setup.PORT}"]
    started = [command for command in started if command[0] != "tasklist"]      # the Tracker tab looks for Dolphin by itself
    if failed or said or started != [[launcher, setup.CLIENT, *here], [launcher, str(mine), *here]] or len(jobs) != 1:
        raise RuntimeError(f"started {started}, {len(jobs)} jobs, said {said}\n" + "\n".join(failed))
    if archipelago:
        setup.make_shared(archipelago, setup.player_files(players), tmp, "", log=lambda *_: None)


def main():
    report, *real = sys.argv[sys.argv.index("--check-buttons") + 1:]
    try:
        out_of_sight()
        with tempfile.TemporaryDirectory() as tmp:
            press(Path(tmp), *real)
        text = "ok"
    except BaseException:       # also SystemExit: make_shared's plain message
        text = traceback.format_exc()
    Path(report).write_text(text, encoding="utf-8")
