"""Builds the game from an .apspectrobes file and starts it, by running the randomizer.

Archipelago's programs bring their own Python without the randomizer, and the build reads the player's
unpacked game, so this runs the randomizer's own command (--ap-seed FILE --play): with "Spectrobes Randomizer.exe", which needs
nothing else, or with the player's Python on randomize.py in the project folder. Standard library only; the client
(client.py) says what happens and asks where the randomizer is.
"""
import json
import os
import re
import shutil
import subprocess
import threading
import zipfile
from pathlib import Path

ENDING = ".apspectrobes"
COMMAND = Path("tools", "randomizer", "randomize.py")
EXE = "Spectrobes Randomizer.exe"
EXE_MARK = re.compile(rb"spectrobes-origins-world-(\d+\.\d+\.\d+)\.mark")    # the name of a file inside it (build_exe.py)
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class CantBuild(Exception):
    """Why the game can't be built, as a sentence for the player."""


def read(path):
    """(server address or None, player name, the seed's data) of a build file."""
    try:
        with zipfile.ZipFile(path) as z:
            manifest, seed = (json.loads(z.read(name)) for name in ("archipelago.json", "seed.json"))
        return manifest.get("server") or None, seed["player"][1], seed
    except (OSError, KeyError, IndexError, TypeError, ValueError, zipfile.BadZipFile):
        raise CantBuild(f"{path} can't be read as an {ENDING} file. Get it again from the multiworld's host.") from None


def find(place):
    """The randomizer at this place, as text: the .exe, or the project folder. None if there is none. place: either of
    them, Randomizer.pyw, or the folder the .exe is in."""
    if not place:
        return None
    place = Path(place)
    if place.name.lower() == "randomizer.pyw":
        place = place.parent
    if (place / COMMAND).is_file():
        return str(place)
    if (place / EXE).is_file():
        place = place / EXE
    return str(place) if place.suffix.lower() == ".exe" and _exe_version(place) else None


def _exe_version(exe):
    """The version of our world in the .exe's mark, read without running it; None if it isn't our .exe."""
    try:
        found = EXE_MARK.search(Path(exe).read_bytes())
    except OSError:
        return None
    return found and found[1].decode()


def made_for(folder):
    """The version of our world that this randomizer (find()) goes with, or None if it doesn't say."""
    if Path(folder).suffix.lower() == ".exe":
        return _exe_version(folder)
    try:
        return json.loads((Path(folder) / "apworld" / "spectrobes_origins" / "archipelago.json").read_text(encoding="utf-8"))["world_version"]
    except (OSError, KeyError, TypeError, ValueError):
        return None


def hints_folder(folder):
    """Where the Tracker of this randomizer (find()) looks for hints (tools/randomizer/check_tracker.py, HINTS_FOLDER).
    The .exe keeps its files in a folder of its own (gamedata.USER_DIR)."""
    if Path(folder).suffix.lower() == ".exe":
        folder = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Spectrobes Randomizer"
    return Path(folder) / "output" / "hints"


def environment():
    """Ours without what Archipelago's own Python set for itself."""
    return {**{k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}, "PYTHONIOENCODING": "utf-8"}


def python():
    """The command of the player's own Python 3."""
    for name, *more in (("py", "-3"), ("python",)):
        if exe := shutil.which(name):
            try:
                if subprocess.run([exe, *more, "-c", "import sys; sys.exit(sys.version_info[0] != 3)"], env=environment(),
                                  stdin=subprocess.DEVNULL, capture_output=True, creationflags=NO_WINDOW, timeout=30).returncode == 0:
                    return [exe, *more]
            except (OSError, subprocess.TimeoutExpired):
                pass                        # e.g. Windows' placeholder that only opens the Store
    raise CantBuild("The randomizer needs Python 3: install it from python.org and tick \"Add python.exe to PATH\".")


def build_and_play(folder, path, say):
    """Build the patch and start Dolphin on it. folder: from find(). say(line): called with everything the randomizer prints; if
    it fails, its last lines are in the error too."""
    packed = Path(folder).suffix.lower() == ".exe"
    command = [folder] if packed else [*python(), "-u", str(Path(folder) / COMMAND)]
    command += ["--ap-seed", str(Path(path).resolve()), "--play"]
    p = subprocess.Popen(command, cwd=Path(folder).parent if packed else folder, env=environment(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)

    last = []

    def pass_on():
        for line in p.stdout:
            if line.strip():
                last[:] = [*last[-2:], line.strip()]
                say(line.rstrip())
    # In a thread: Dolphin gets hold of the same output, so it only ends when Dolphin is closed.
    reader = threading.Thread(target=pass_on, daemon=True)
    reader.start()
    p.wait()
    reader.join(1)                          # its last lines
    if p.returncode:
        raise CantBuild("The randomizer stopped, so the game was not started. It said:\n" + "\n".join(last))
