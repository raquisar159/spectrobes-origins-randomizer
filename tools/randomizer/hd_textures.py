"""HD textures for players: gets the upscaler, makes the pack from the player's own game and puts it into Dolphin (library).

What it does:
  The work behind the settings window's HD textures tab (hd_tab.py). It downloads Real-ESRGAN once (45 MB, from its GitHub page;
  the file must match the known checksum), unpacks the picture folders of the player's game, has tools/research/hd_pack.py make the
  pack, moves it to Load/Textures/RXXE4Q/randomizer-hd in Dolphin's user folder and turns on Load Custom Textures.

How to run:
  Nothing to run on its own: the tab starts it as a process of its own (Randomizer.pyw --hd-textures), so that the window stays
  quick, the work gets a low priority and Stop can end it at once.

Notes:
  Only tried on one graphics card (an RTX 5070). It waits while Dolphin runs, stops at the upscaler's first error or when most of a
  batch comes back broken, and installs only a whole pack. Stopped halfway, it goes on from there the next time.
  Works in output/hd-textures of gamedata.USER_DIR. The pack is made from the game: for the player only, never to be shared.

Details
  The process prints plain lines for the tab, and "@progress DONE TOTAL SECONDS" lines. It ends when the file STOP appears or the window is
  gone; a file is used because a pipe someone reads from can block the start of the worker processes on Windows.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import ctypes
import hashlib
import json
import msvcrt
import multiprocessing
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import traceback
import urllib.request
import zipfile

from randomizer import gamedata, setup

URL = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip"
SHA256 = "abc02804e17982a3be33675e4d471e91ea374e65b70167abc09e31acb412802d"
HOME = gamedata.USER_DIR / "output" / "hd-textures"
FOLDERS = ("CHARA", "EXCAVATE", "FONT", "ITEM", "KASEKI", "LAYOUT", "WEAPON")      # where the pictures hd_pack.wanted() takes are
AREA_FOLDERS = ("STAGE/Fld", "STAGE/Gimmick", "STAGE/List")               # and for the areas: hd_pack.area_files()
OURS = "randomizer-hd"          # our folder in Load/Textures/RXXE4Q, so that other packs there are left alone
SPACE, SPACE_AREAS = 12, 30     # GB that must be free while it works: without and with the areas
SIZE, SIZE_AREAS = 2, 4         # GB the finished pack takes
RESOLUTION = 3                  # Dolphin's internal resolution; at 1x sharper pictures hardly show
MOST_PLAIN = 0.1                # more pictures than this that differ too much from the game's: something is wrong (usual: 0.02)
MARK = "@progress"


# ---- Dolphin's side ----

def pack_folder():
    return gamedata.dolphin_user_dir() / "Load" / "Textures" / setup.GAME_ID / OURS


def gfx_file():
    return gamedata.dolphin_user_dir() / "Config" / "GFX.ini"


def installed():
    return pack_folder().is_dir()


def other_pack():
    """Is there a texture pack for this game in Dolphin that we didn't put there?"""
    folder = pack_folder().parent
    return folder.is_dir() and any(p.name != OURS for p in folder.iterdir())


def dolphin_runs():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Dolphin.exe", "/FO", "CSV", "/NH"], stdin=subprocess.DEVNULL, capture_output=True,
                         text=True, errors="replace", creationflags=setup.NO_WINDOW).stdout
    return '"Dolphin.exe"' in out


def ini_get(text, section, key):
    """The value of a key in an .ini file's text, or None."""
    part = re.search(rf"^\[{section}\][^\n]*\n((?:(?!\[).*(?:\n|\Z))*)", text, re.M)
    found = part and re.search(rf"^{key}[ \t]*=[ \t]*(.*?)[ \t]*$", part[1], re.M)
    return found[1] if found else None


def ini_set(text, section, key, value):
    """The text with that key set (None: taken out); everything else stays as it is."""
    out, inside, done = [], False, value is None
    for line in text.splitlines():
        if line.startswith("["):
            if inside and not done:
                out.append(f"{key} = {value}")
                done = True
            inside = line.strip() == f"[{section}]"
        elif inside and line.split("=")[0].strip() == key:
            if not done:
                out.append(f"{key} = {value}")
                done = True
            continue
        out.append(line)
    if not done:
        out += [*([] if inside else [f"[{section}]"]), f"{key} = {value}"]
    return "".join(line + "\n" for line in out)


def read_gfx():
    return gfx_file().read_text(encoding="utf-8-sig") if gfx_file().exists() else ""


def switch_on(sharper):
    """Turn on custom textures, and the higher resolution if asked and it is still at 1x. What was there before is kept in a file."""
    text = read_gfx()
    before = {key: ini_get(text, "Settings", key) for key in ("HiresTextures", "InternalResolution")}
    memory = HOME / "before.json"
    if not memory.exists():                 # a second pack: the first one's memory is the right one
        memory.write_text(json.dumps(before), encoding="utf-8")
    text = ini_set(text, "Settings", "HiresTextures", "True")
    if sharper and before["InternalResolution"] in (None, "", "1"):
        text = ini_set(text, "Settings", "InternalResolution", RESOLUTION)
    gfx_file().parent.mkdir(parents=True, exist_ok=True)
    gfx_file().write_text(text, encoding="utf-8")


def remove():
    """Take our pack out of Dolphin and put its two settings back as they were."""
    if dolphin_runs():
        raise SystemExit("Close Dolphin first, then try again.")
    shutil.rmtree(pack_folder())
    memory = HOME / "before.json"
    if memory.exists():
        before, text = json.loads(memory.read_text(encoding="utf-8")), read_gfx()
        if not other_pack():
            text = ini_set(text, "Settings", "HiresTextures", before["HiresTextures"])
        if ini_get(text, "Settings", "InternalResolution") == str(RESOLUTION):
            text = ini_set(text, "Settings", "InternalResolution", before["InternalResolution"])
        gfx_file().write_text(text, encoding="utf-8")
        memory.unlink()


def move_pack(pack, to):
    """Move the pack into Dolphin's folder, in place of ours if one is there. On another drive it is copied, and two names
    for one file stay that."""
    from research.hd_pack import link
    new = to.with_name(to.name + ".new")
    shutil.rmtree(new, ignore_errors=True)
    new.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.rename(pack, new)
    except OSError:
        copied = {}
        for p in sorted(p for p in pack.rglob("*") if p.is_file()):
            goal = new / p.relative_to(pack)
            goal.parent.mkdir(parents=True, exist_ok=True)
            first = copied.setdefault(p.stat().st_ino, goal)
            if first is goal:
                shutil.copyfile(p, goal)
            else:
                link(first, goal)
        shutil.rmtree(pack)
    if to.exists():
        shutil.rmtree(to)
    os.rename(new, to)


# ---- making it ----

def upscaler(url=URL, sha256=SHA256):
    """The folder with the upscaler; downloads it the first time."""
    folder = HOME / "upscaler"
    if (folder / "realesrgan-ncnn-vulkan.exe").exists():
        return folder
    print("Downloading the upscaler (Real-ESRGAN, 45 MB)...", flush=True)
    HOME.mkdir(parents=True, exist_ok=True)
    file = HOME / "upscaler.zip"
    try:
        with urllib.request.urlopen(url, timeout=60) as r, open(file, "wb") as f:
            shutil.copyfileobj(r, f)
    except OSError as e:
        raise SystemExit(f"The download didn't work ({e}). Check your internet connection and try again.")
    with open(file, "rb") as f:
        same = hashlib.file_digest(f, "sha256").hexdigest() == sha256
    if not same:
        file.unlink()
        raise SystemExit("The downloaded upscaler isn't the file it should be, so it was deleted. Nothing was run.")
    new = HOME / "upscaler.new"
    shutil.rmtree(new, ignore_errors=True)
    with zipfile.ZipFile(file) as z:
        z.extractall(new, [n for n in z.namelist() if not n.endswith((".mp4", ".jpg"))])
    os.rename(new, folder)
    file.unlink()
    return folder


def unpack_pictures(game_file, tool, areas=False):
    """The game folders with the pictures, in HOME/game; of STAGE, without areas, only the few files of hd_pack.ALWAYS."""
    from research.hd_pack import ALWAYS
    game = HOME / "game"
    game.mkdir(parents=True, exist_ok=True)
    fld = game / AREA_FOLDERS[0]
    if areas and {p.relative_to(game).as_posix() for p in fld.rglob("*") if p.is_file()} <= set(ALWAYS):
        shutil.rmtree(fld, ignore_errors=True)              # only those few, from a stopped run without areas
    todo = [f for f in (*FOLDERS, *(AREA_FOLDERS if areas else ALWAYS)) if not (game / f).exists()]
    if todo:
        print("Unpacking the pictures from your game...", flush=True)
    for folder in todo:
        with tempfile.TemporaryDirectory(dir=HOME, prefix="unpack-") as tmp:
            r = setup.run_tool([str(tool), "extract", "-i", str(game_file), "-g", "-q", "-s", f"DATA/{folder}", "-o", tmp])
            found = Path(tmp) / "DATA" / "files" / "DATA" / folder
            if r.returncode or not found.exists():
                raise SystemExit(f"DolphinTool couldn't unpack {folder}: {(r.stderr or r.stdout).strip()[:300]}")
            (game / folder).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(found), str(game / folder))
    return game


def wait_for_dolphin():
    """Come back once Dolphin is closed: the upscaler and a game would fight over the graphics card."""
    if dolphin_runs():
        print("Paused while Dolphin is open. It goes on once you close it.", flush=True)
        while dolphin_runs():
            time.sleep(5)
        print("Going on.", flush=True)


def check_space(areas):
    """Stops if a drive is too full: the one it works on, or Dolphin's, where the finished pack goes."""
    needs = [(HOME, SPACE_AREAS if areas else SPACE, "while it works")]
    if HOME.drive != pack_folder().drive:
        needs.append((Path(pack_folder().anchor), SIZE_AREAS if areas else SIZE, "for the finished pictures"))
    for folder, need, what in needs:
        free = shutil.disk_usage(folder).free / 1e9
        if free < need:
            raise SystemExit(f"Not enough room: this needs about {need} GB free {what}, and drive {folder.drive} has {free:.0f} GB.")


def make(sharper=True, areas=False, only=""):
    """The whole thing. areas: also ground, walls and trees. only: just the pictures with this in their file's path (tests)."""
    from research import hd_pack, textures
    s = setup.status()
    if not s["game_file"] or not s["dolphin_tool"]:
        raise SystemExit("Choose your game and your Dolphin folder first: Setup..., on the Randomizer tab.")
    HOME.mkdir(parents=True, exist_ok=True)
    check_space(areas)
    program = upscaler()
    game = unpack_pictures(s["game_file"], s["dolphin_tool"], areas)
    print("Looking for the pictures (a few minutes)...", flush=True)
    rows = [r for r in textures.scan(game)[1] if only.lower() in r[0].lower()]
    shutil.rmtree(HOME / setup.GAME_ID, ignore_errors=True)     # half a pack from a stopped run, perhaps with areas; it's quickly made again
    made, plain = hd_pack.build(rows, program, game, HOME, wait_for_dolphin,
                                lambda *numbers: print(MARK, *(round(n) for n in numbers), flush=True),
                                hd_pack.area_files(game) if areas else ())
    if len(plain) > max(5, MOST_PLAIN * made):
        raise SystemExit(f"{len(plain)} of {made} pictures came out wrong on this graphics card, so nothing was installed.")
    wait_for_dolphin()
    print("Installing in Dolphin...", flush=True)
    move_pack(HOME / setup.GAME_ID, pack_folder())
    switch_on(sharper)
    for folder in ("work", "game"):
        shutil.rmtree(HOME / folder, ignore_errors=True)
    print(f"Done: {made} sharper pictures are in Dolphin. Start the game as usual.", flush=True)


# ---- the process of its own ----

def command(sharper, areas=False, only=""):
    """How the tab starts it."""
    start = [sys.executable] if gamedata.PACKED else [sys.executable, str(gamedata.PROJECT / "Randomizer.pyw")]
    return [*start, "--hd-textures", str(os.getpid()), "3x" if sharper else "same", "areas" if areas else "no-areas",
            *([only] if only else [])]


def start(sharper, areas=False, only=""):
    """Start the work; returns the process, whose stdout tells how it goes."""
    HOME.mkdir(parents=True, exist_ok=True)
    (HOME / "STOP").unlink(missing_ok=True)
    env = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1", "PYTHONIOENCODING": "utf-8"}     # the .exe: a temporary folder of its own
    with gamedata.own_dlls():
        return subprocess.Popen(command(sharper, areas, only), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                encoding="utf-8", errors="replace", env=env,
                                creationflags=setup.NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)


def stop():
    (HOME / "STOP").touch()


def watch(window):
    """Ends everything when STOP appears or the window with this process id is gone."""
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = ctypes.c_void_p(kernel.OpenProcess(0x100000, False, window))       # SYNCHRONIZE
    while not (HOME / "STOP").exists() and handle.value and kernel.WaitForSingleObject(handle, 500) == 0x102:      # still running
        pass
    from research import hd_pack
    helpers = multiprocessing.active_children()
    for p in filter(None, (hd_pack.running, *helpers)):
        p.kill()
    for p in helpers:
        p.join(5)
    (HOME / "STOP").unlink(missing_ok=True)
    os._exit(2)


def main():
    window, resolution, areas, *only = sys.argv[sys.argv.index("--hd-textures") + 1:]
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    sys.stderr = sys.stdout
    HOME.mkdir(parents=True, exist_ok=True)
    lock = open(HOME / "lock", "w")
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        print("The HD textures are already being made, in another window.")
        sys.exit(1)
    threading.Thread(target=watch, args=(int(window),), daemon=True).start()
    try:
        make(resolution == "3x", areas == "areas", *only)
    except SystemExit as e:
        print(e.code)
        sys.exit(1)
    except Exception:
        traceback.print_exc(file=sys.stdout)
        sys.exit(1)
