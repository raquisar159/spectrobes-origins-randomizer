"""Exe check: presses the window's Archipelago buttons and tick boxes inside the packed .exe (library: Randomizer.pyw --check-buttons).

What it does:
  Things can work from the project folder and fail in the .exe, where the project's files are somewhere else and an
  error has no console to show in. build_exe.py starts the new .exe with
  --check-buttons REPORT and renames the .exe to .broken if a button fails. The window stays hidden and no other program is started.

How to run (also by hand; the .exe or Randomizer.pyw):
  "Spectrobes Randomizer.exe" --check-buttons REPORT                       writes "ok" or what went wrong into the file REPORT
  "Spectrobes Randomizer.exe" --check-buttons REPORT ARCHIPELAGO PLAYERS   also makes a real shared game from the .yaml files in PLAYERS

Notes:
  It uses a made-up Archipelago folder and settings file, never your own.
"""
import sys
import tempfile
import traceback
import zipfile
from pathlib import Path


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
    finally:
        setup.subprocess.Popen = popen
    launcher = str(fake / setup.LAUNCHER)
    here = ["--", "--connect", f"localhost:{setup.PORT}"]
    if failed or said or started != [[launcher, setup.CLIENT, *here], [launcher, str(mine), *here]] or len(jobs) != 1:
        raise RuntimeError(f"started {started}, {len(jobs)} jobs, said {said}\n" + "\n".join(failed))
    if archipelago:
        setup.make_shared(archipelago, setup.player_files(players), tmp, "", log=lambda *_: None)


def main():
    report, *real = sys.argv[sys.argv.index("--check-buttons") + 1:]
    try:
        with tempfile.TemporaryDirectory() as tmp:
            press(Path(tmp), *real)
        text = "ok"
    except BaseException:       # also SystemExit: make_shared's plain message
        text = traceback.format_exc()
    Path(report).write_text(text, encoding="utf-8")
