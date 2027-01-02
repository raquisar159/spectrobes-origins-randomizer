"""First-time setup for a new player: check their game and Dolphin, unpack the files the build needs.

What it does:
  Checks that a game file is Spectrobes: Origins (USA, RXXE4Q) and that a Dolphin folder has both
  DolphinTool.exe and Dolphin.exe, saves the game file and DolphinTool.exe in config.json, then unpacks only the game folders the randomizer
  reads (NEEDED, about 260 MB) into the game folder, using DolphinTool. The settings window
  (window.py) runs this from its Setup screen; it can also run on its own.

How to run (from the project folder):
  python tools/randomizer/setup.py                       say what's set up and what's missing
  python tools/randomizer/setup.py GAME_FILE DOLPHIN_DIR  check, save in config.json, unpack
  python tools/randomizer/setup.py --unpack-to FOLDER GAME_FILE DOLPHIN_DIR
                                                         unpack into another folder (a test; no config change)

Notes:
  We never ship game files: each player unpacks their own copy. DolphinTool can't extract
  sys/main.dol on its own (it isn't in the disc's file table), so this extracts the whole game
  partition into a temporary folder (about 2.7 GB, half a minute), keeps NEEDED and deletes the rest.
  Developers can still unpack more with tools/research/unpack.py. Library: status(), check_game(),
  dolphin_tool_in(), dolphin_problem(), save_config(), unpack(); for the window's client button: archipelago_dir(), start_client().
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import json
import re
import shutil
import socket
import subprocess
import tempfile
import winreg
import zipfile

from randomizer import gamedata
from randomizer.item_models import FILES as ITEM_FILES
from randomizer import new_colours
from randomizer.marker_scenes import CUBE, FILES, PICTURES, SCENES
from randomizer.randomizer_text import PLACES

GAME_ID = "RXXE4Q"
LAUNCHER, CLIENT, WORLD = "ArchipelagoLauncher.exe", "Spectrobes: Origins Client", "spectrobes_origins.apworld"
GENERATOR = "ArchipelagoGenerate.exe"
PORT = 38281     # the one an Archipelago server uses unless told otherwise
WORLD_FACTS = gamedata.PROJECT / "apworld" / "spectrobes_origins" / "archipelago.json"
# Game folders and files the build reads. A new feature that reads another one must add it here, or a
# new player's build fails.
NEEDED = ["DB", "SCRIPT", "STAGE/List", "STAGE/Hit", "STAGE/Gimmick/List",
          "STAGE/Gimmick/Fld/03Kogoeria/STG3_05_ROCK.brres", "LAYOUT/cosmo_menu", "LAYOUT/excavate/us/excavateSel.arc", "EFFECT/common.breff",
          "ITEM/MINERAL_BLUE.brres", "LAYOUT/common/info_win/item_pic/MEMO_001.tpl", "WEAPON/WEP_SH_S018_R.brres",
          "WEAPON/WEP_SH_COZMO_R.brres", "WEAPON/WEP_BG_S002_R.brres", "CHARA/MDL/S034C/S034C.brres", "sys"]
# The Key item tracker's pictures, one by one: a folder that already holds some of them would count as unpacked.
NEEDED += [f"LAYOUT/common/info_win/item_pic/TOOL_{name}.tpl" for name in (
    "ALTAR_DATA", "CARDINPUT", "FIRST_BLOCK", "GEO", "MASTER_LICENCE", "PIECE_BAH", "PIECE_DOL", "PIECE_KOG", "PIECE_MEN",
    "PIECE_SLA", "ROUTE_BAH", "ROUTE_DOL", "ROUTE_KOG", "ROUTE_MEN", "ROUTE_SLA", "VIRTUAL_ROOM")]
# What the Stone Markers' scenes show (marker_scenes.py): the scenes, the weapons without a scene, every item's picture
NEEDED += [*SCENES.values(), *FILES.values(), *ITEM_FILES, CUBE]
NEEDED += [f"LAYOUT/common/info_win/item_pic/{name}.tpl" for name in PICTURES]
NEEDED += [place.arc for place in PLACES.values()]     # the screens that say RANDOMIZER
NEEDED += ["LAYOUT/labo/hensei/us.arc"]                # the Lab's team screen, with its longer bar (search_slots, team_bar.py)
NEEDED += [f for name in new_colours.SPECIES for f in new_colours.sources(name)] + [new_colours.LAB]     # what the shiny colours are made from
# The Tracker tab's maps, 2.5 MB out of a 1.6 GB folder; the game names them in three ways. A build works without them.
MAPS = ["STAGE/Fld/*/*[mM]inimap*", "STAGE/Fld/*/*_mmap*", "STAGE/Fld/*/*_map.*"]
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)   # no console window flashing up from the window


def status():
    """{"config", "game_file", "dolphin_tool", "dolphin_dir", "missing"}: what's set up, and NEEDED folders not unpacked.
    dolphin_dir is the folder picked before, for the Setup screen. A DolphinTool without Dolphin.exe beside it doesn't count: the game couldn't be started."""
    cfg = gamedata.load_config()
    ok = lambda key: cfg.get(key) if cfg.get(key) and Path(cfg[key]).exists() else None
    tool = ok("dolphin_tool")
    return {"config": gamedata.CONFIG_FILE, "game_file": ok("game_file"),
            "dolphin_tool": tool if tool and gamedata.dolphin_exe(tool).is_file() else None,
            "dolphin_dir": str(Path(tool).parent) if tool else "",
            "missing": [f for f in NEEDED if not (gamedata.GAME / f).exists()]}


def dolphin_tool_in(folder):
    """DolphinTool.exe in a Dolphin folder (or the file itself), or None."""
    p = Path(folder)
    if p.is_file() and p.name.lower() == "dolphintool.exe":
        return p
    for name in ("DolphinTool.exe", "dolphin-tool.exe"):
        if (p / name).exists():
            return p / name
    return None


def dolphin_problem(folder):
    """None if a Dolphin folder has both programs we start, else a message saying which one is missing."""
    tool = dolphin_tool_in(folder)
    if not tool:
        return "No DolphinTool.exe in that folder: pick the folder Dolphin.exe is in."
    return None if gamedata.dolphin_exe(tool).is_file() else gamedata.no_dolphin(tool)


def run_tool(command):
    """Run DolphinTool and return its result, with what it printed. No stdin: a windowed .exe has none."""
    with gamedata.own_dlls():
        return subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", creationflags=NO_WINDOW)


def check_game(game_file, dolphin_tool):
    """None if game_file is Spectrobes: Origins (USA), else a message saying what's wrong."""
    if not Path(game_file).is_file():
        return f"No file at {game_file}"
    r = run_tool([str(dolphin_tool), "header", "-j", "-i", str(game_file)])
    try:
        game_id = json.loads(r.stdout).get("game_id", "")
    except ValueError:
        return f"DolphinTool couldn't read {Path(game_file).name}: {(r.stderr or r.stdout).strip()[:200]}"
    if game_id != GAME_ID:
        return f"{Path(game_file).name} is game {game_id or '?'}, not Spectrobes: Origins USA ({GAME_ID})"
    return None


def archipelago_dir():
    """The Archipelago folder: the one set in config.json, else the installed one (its installer registers
    archipelago:// links), or None. Archipelago is optional."""
    picked = gamedata.load_config().get("archipelago_dir")
    if picked and (Path(picked) / LAUNCHER).exists():
        return Path(picked)
    try:
        command = winreg.QueryValue(winreg.HKEY_CLASSES_ROOT, r"archipelago\shell\open\command")
    except OSError:
        return None
    folder = Path(command.split('"')[1] if command.startswith('"') else command.split(" ")[0]).parent
    return folder if (folder / LAUNCHER).exists() else None


def world_version(folder):
    """The version of our world installed in an Archipelago folder, or None."""
    try:
        with zipfile.ZipFile(Path(folder) / "custom_worlds" / WORLD) as z:
            return json.loads(z.read(f"{Path(WORLD).stem}/archipelago.json"))["world_version"]
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        return None


def server_here(port=PORT):
    """Is an Archipelago server running on this computer? Tries to reserve its port, which only works while nobody has it.
    (Connecting instead would leave an error in the server's window.)"""
    with socket.socket() as s:
        try:
            s.bind(("", port))
        except OSError:
            return True
    return False


def has_address(file):
    """Does this .apspectrobes file say where its server is? Archipelago's website fills that in, its generator doesn't."""
    try:
        with zipfile.ZipFile(file) as z:
            return bool(json.loads(z.read("archipelago.json")).get("server"))
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        return False


def start_client(folder, file=None):
    """Open our Archipelago client in its own window. With the player's .apspectrobes file the client also has the
    game built and started: the launcher knows our client by the file's ending. It connects by itself when the file
    says where, or when the server runs on this computer. Returns the address it was given here, or None."""
    address = f"localhost:{PORT}" if server_here() and not (file and has_address(file)) else None
    with gamedata.own_dlls():
        subprocess.Popen([str(Path(folder) / LAUNCHER), str(file) if file else CLIENT,
                          *(["--", "--connect", address] if address else [])], cwd=folder, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return address


def player_files(folder):
    """Every player's settings file (.yaml with a "game:" line) in this folder and the folders directly in it."""
    files = [f for pattern in ("*.y*ml", "*/*.y*ml") for f in sorted(Path(folder).glob(pattern)) if f.suffix.lower() in (".yaml", ".yml")]
    return [f for f in files if re.search(r"^game:", f.read_text(encoding="utf-8-sig", errors="replace"), re.M)]


def why_not(text):
    """The part of the generator's output that says what is wrong."""
    text = text.split("Press enter to close")[0]
    numbered = re.search(r"^1\. .*", text, re.M | re.S)
    if numbered:
        return numbered[0].strip()
    errors = re.findall(r"^[\w.]*(?:Error|Exception|Exit)\b.*", text, re.M)
    return errors[-1] if errors else text.strip()[-600:]


def make_shared(archipelago, files, out, name, log=print):
    """Have Archipelago's generator make one shared game from the players' files. The zip for the server goes into the folder out,
    and beside it the .apspectrobes file of the player with this name (or of the only Spectrobes player). Returns (zip, that file or None)."""
    with tempfile.TemporaryDirectory(prefix="shared-game-") as tmp:
        players, made = Path(tmp, "players"), Path(tmp, "made")
        players.mkdir()
        made.mkdir()
        for i, f in enumerate(files, 1):            # copies: the generator tries to read every file in the folder it gets
            shutil.copyfile(f, players / (f"{i} {f.name}" if (players / f.name).exists() else f.name))
        with gamedata.own_dlls():
            r = subprocess.run([str(Path(archipelago) / GENERATOR), "--player_files_path", str(players), "--outputpath", str(made)],
                               cwd=archipelago, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
        zips = list(made.glob("AP_*.zip"))
        if len(zips) != 1:
            raise SystemExit("Archipelago couldn't make the shared game. It says:\n\n" + why_not(r.stdout)
                             + "\n\n\"No world found\" means a player's game isn't in your Archipelago yet: double-click the .apworld file "
                               "they sent you, then try again.")
        shared = Path(out) / zips[0].name
        shutil.copyfile(zips[0], shared)
    mine = None
    with zipfile.ZipFile(shared) as z:
        ours = [n for n in z.namelist() if n.endswith(".apspectrobes")]
        names = {n: json.loads(zipfile.ZipFile(z.open(n)).read("seed.json"))["player"][1] for n in ours}
        found = [n for n in ours if names[n] == name] or (ours if len(ours) == 1 else [])
        if found:
            mine = Path(out) / Path(found[0]).name
            mine.write_bytes(z.read(found[0]))
    log(f"The shared game is ready: {shared}")
    log("That zip is for the server. Other players' own files are inside it. It also holds a spoiler log.")
    log(f"Your own file: {mine}" if mine else f"No Spectrobes player in it is called {name}, so your own file stays in the zip.")
    return shared, mine


def save_config(game_file, dolphin_tool, archipelago=None):
    """Write game_file and dolphin_tool (and the Archipelago folder, unless None) into config.json, keeping its other keys."""
    cfg = gamedata.load_config()
    cfg.update(game_file=str(game_file), dolphin_tool=str(dolphin_tool))
    if archipelago is not None:
        cfg["archipelago_dir"] = str(archipelago)
    gamedata.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    gamedata.CONFIG_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def unpack(game_file, dolphin_tool, game_dir=None, log=print):
    """Extract the game partition into a temporary folder next to game_dir, move NEEDED into
    game_dir (default: the game folder), delete the rest. Returns True when every NEEDED folder is there."""
    game_dir = Path(game_dir or gamedata.GAME)
    game_dir.mkdir(parents=True, exist_ok=True)
    todo = [f for f in NEEDED if not (game_dir / f).exists()]
    maps = [m for m in MAPS if not any(game_dir.glob(m))]       # an older version unpacked only the first kind
    if not todo and not maps:
        log("Every needed game folder is already unpacked.")
        return True
    log("Unpacking the game (about 2.7 GB in a temporary folder; a minute or two)...")
    with tempfile.TemporaryDirectory(dir=game_dir.parent, prefix="unpack-") as tmp:
        r = run_tool([str(dolphin_tool), "extract", "-i", str(game_file), "-g", "-q", "-o", tmp])
        if r.returncode != 0:
            log(f"DolphinTool failed: {(r.stderr or r.stdout).strip()[:300]}")
            return False
        root = Path(tmp) / "DATA"
        for folder in todo:
            if (game_dir / folder).exists():     # moved already, inside a folder or as another feature's file
                continue
            # main.dol is under DATA/sys; the game's own files under DATA/files/DATA/...
            src = root / "sys" if folder == "sys" else root / "files" / "DATA" / folder
            if not src.exists():
                log(f"  {folder}: not in the extracted game")
                continue
            (game_dir / folder).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(game_dir / folder))
            log(f"  {folder}: done")
        for src in [f for m in maps for f in (root / "files" / "DATA").glob(m)]:
            to = game_dir / src.relative_to(root / "files" / "DATA")
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(to))
    missing = [f for f in NEEDED if not (game_dir / f).exists()]
    log("Game files ready." if not missing else f"Still missing: {', '.join(missing)}")
    return not missing


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\nDetails")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("game_file", nargs="?")
    ap.add_argument("dolphin_dir", nargs="?", help="the Dolphin folder (or DolphinTool.exe)")
    ap.add_argument("--unpack-to", metavar="FOLDER")
    a = ap.parse_args()
    if not a.game_file:
        s = status()
        print(f"config.json: {s['config']}\n  game file: {s['game_file'] or 'not set'}\n"
              f"  DolphinTool: {s['dolphin_tool'] or 'not set'}\n"
              f"game folders missing: {', '.join(s['missing']) or 'none'}")
        return
    tool = dolphin_tool_in(a.dolphin_dir or "")
    problem = dolphin_problem(a.dolphin_dir or "") or check_game(a.game_file, tool)
    if problem:
        sys.exit(problem)
    if not a.unpack_to:
        save_config(a.game_file, tool)
        print(f"Saved in {gamedata.CONFIG_FILE}")
    sys.exit(0 if unpack(a.game_file, tool, a.unpack_to) else 1)


if __name__ == "__main__":
    main()
