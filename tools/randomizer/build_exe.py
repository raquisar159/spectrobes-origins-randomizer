"""Packs the settings window (Randomizer.pyw) into one .exe that needs no Python, and checks what is inside.

What it does:
  Runs PyInstaller, which puts Python, our code and the Tracker tab's data in "Spectrobes Randomizer.exe".
  Then it opens the finished file and checks every part: only known data files may be in it (so no game
  files and no config.json), and none of its contents may name this computer, its user or its folders.
  If a check fails, it says what it found and deletes the .exe.

How to run (from the project folder):
  python tools/randomizer/build_exe.py                 build and check: output/exe/Spectrobes Randomizer.exe
  python tools/randomizer/build_exe.py --check FILE    only check an .exe built before
  python tools/randomizer/build_exe.py --list FILE     list everything inside it

Notes:
  Needs PyInstaller and, for the HD textures tab, Pillow (python -m pip install pyinstaller pillow); only the person building needs it, not players.
  Commit first: the .exe carries the git commit it was made from, for the spoiler log.
  A new data file the window reads must be added to DATA below. Doc: docs/randomizer/settings-window.md.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import getpass
import io
import marshal
import platform
import re
import subprocess
import zipfile

from randomizer.ap_seed import world_version
from randomizer.gamedata import PROJECT
from randomizer.randomize import BUILT_FROM, code_version

NAME = "Spectrobes Randomizer"
OUT = PROJECT / "output" / "exe"
WORK = OUT / "work"
# Project files the window reads while running, packed at the same place they have in the project.
DATA = ["apworld/spectrobes_origins/data/facts.json", "apworld/spectrobes_origins/archipelago.json",
        "tools/randomizer/ids.json", "tools/randomizer/names.json", "tools/randomizer/icon.ico"]
# An empty file whose name says which version of our Archipelago world the .exe goes with. Names stand uncompressed in the
# .exe, so the client can read it without running the file (EXE_MARK in apworld/spectrobes_origins/build_game.py).
MARK = f"spectrobes-origins-world-{world_version()}.mark"
# Everything that may be in the .exe besides our data: programs and libraries, and Tcl/Tk's own files (tkinter), Pillow's.
UNUSED = ("PIL._avif", "PIL._webp", "PIL._imagingcms")     # big parts of Pillow the HD textures don't need
LIBRARY = re.compile(r"[^/]+\.(dll|pyd)|PIL/[^/]+\.pyd|base_library\.zip|(_tcl_data|_tk_data|tcl8)/.+|PYZ\.pyz")


def private_words():
    """{what: bytes to look for} (lower case) that would tell whose computer this is. A user name can be a
    single letter, so it only counts as a folder under Users; other names from 4 letters on."""
    git = lambda key: subprocess.run(["git", "config", key], cwd=PROJECT, capture_output=True, text=True).stdout.strip()
    user = getpass.getuser()
    words = {"a user's folder": f"\\users\\{user}\\", "a user's folder (/)": f"/users/{user}/",
             "the project's folder": str(PROJECT), "the home folder": str(Path.home())}
    # The main folder's name too: a git worktree's own path doesn't end in it.
    names = {"the user name": user, "the computer's name": platform.node(), "the git name": git("user.name"),
             "the git email": git("user.email"), "the workspace": _workspace()}
    words.update({what: name for what, name in names.items() if len(name) >= 4})
    return {what: word.lower() for what, word in words.items()}


def _workspace():
    """Name of the folder that holds projects/, or "" if this project isn't in one."""
    parts = PROJECT.parts
    return parts[parts.index("projects") - 1] if "projects" in parts[1:] else ""


def found_words(data, words):
    """What of private_words() stands in these bytes, as plain text, with doubled backslashes or as UTF-16."""
    data = data.lower()
    return [what for what, word in words.items()
            if any(form.encode(code) in data for form in {word, word.replace("\\", "\\\\"), word.replace("\\", "/")}
                   for code in ("utf-8", "utf-16-le"))]


def contents(exe):
    """Every part of the .exe, unpacked: [(name, bytes)]. Python modules are named module:NAME."""
    from PyInstaller.archive.readers import CArchiveReader
    archive = CArchiveReader(str(exe))
    parts = []
    for name in archive.toc:
        kind = archive.toc[name][-1]
        if kind == "o":                                     # an option for the starter, no contents
            continue
        if kind == "z":                                     # the Python modules
            modules = archive.open_embedded_archive(name)
            parts += [(f"module:{m}", marshal.dumps(modules.extract(m) or b"")) for m in modules.toc]
            continue
        data = archive.extract(name)
        name = name.replace("\\", "/")
        if kind in "smM":                                   # Python code that runs at the start
            name = f"module:{name}"
        parts.append((name, data))
        if name == "base_library.zip":
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                parts += [(f"module:{n}", z.read(n)) for n in z.namelist()]
    return parts


def problems(parts, words):
    """What must not be in the .exe but is, as sentences; and data files that are missing."""
    allowed = {*DATA, BUILT_FROM, MARK}
    bad = [f"unexpected file: {name}" for name, _ in parts
           if not name.startswith("module:") and name not in allowed and not LIBRARY.fullmatch(name)]
    bad += [f"{name} contains {what}" for name, data in parts for what in found_words(data, words)]
    return bad + [f"missing file: {name}" for name in sorted(allowed - {name for name, _ in parts})]


def check(exe):
    """Print what the check found; True if the .exe is clean."""
    parts, words = contents(exe), private_words()
    bad = problems(parts, words)
    # The file itself too: the starter program and its settings aren't in the list of parts.
    bad += [f"the .exe itself contains {what}" for what in found_words(Path(exe).read_bytes(), words)]
    modules = sum(name.startswith("module:") for name, _ in parts)
    print(f"Inside: {modules} Python modules, {len(parts) - modules} other files. Looked in each for: {', '.join(words)}.")
    for line in bad:
        print(f"  PROBLEM: {line}")
    if not bad:
        print("Clean: no game files, no config.json, nothing that names this computer or its user.")
    return not bad


def build():
    """Run PyInstaller; returns the finished .exe."""
    try:
        import PIL  # noqa: F401
        import PyInstaller  # noqa: F401
    except ImportError:
        sys.exit("PyInstaller or Pillow is missing: python -m pip install pyinstaller pillow")
    WORK.mkdir(parents=True, exist_ok=True)
    version = code_version()
    (WORK / BUILT_FROM).write_text(version, encoding="utf-8")
    (WORK / MARK).write_text("", encoding="utf-8")
    command = [sys.executable, "-m", "PyInstaller", "--onefile", "--windowed", "--noconfirm", "--clean", "--log-level", "WARN",
               "--name", NAME, "--icon", str(PROJECT / "tools" / "randomizer" / "icon.ico"), "--paths", str(PROJECT / "tools"),
               "--distpath", str(OUT), "--workpath", str(WORK), "--specpath", str(WORK),
               "--add-data", f"{WORK / BUILT_FROM}:.", "--add-data", f"{WORK / MARK}:."]
    for name in UNUSED:
        command += ["--exclude-module", name]
    for name in DATA:
        command += ["--add-data", f"{PROJECT / name}:{Path(name).parent.as_posix()}"]
    print(f"Packing (about a minute), from {version}...", flush=True)
    if subprocess.run([*command, str(PROJECT / "Randomizer.pyw")], cwd=PROJECT).returncode:
        sys.exit("PyInstaller stopped; its message is above.")
    return OUT / f"{NAME}.exe"


def buttons(exe):
    """Have the .exe press its own Archipelago buttons (exe_check.py): "ok", or what went wrong."""
    report = WORK / "buttons.txt"
    report.unlink(missing_ok=True)
    try:
        subprocess.run([str(exe), "--check-buttons", str(report)], timeout=60)
        return report.read_text(encoding="utf-8")
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"no report: {e}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", metavar="FILE")
    ap.add_argument("--list", metavar="FILE")
    a = ap.parse_args()
    if a.list:
        for name, data in contents(a.list):
            print(f"{len(data):>10}  {name}")
        return
    if a.check:
        sys.exit(0 if check(a.check) else 1)
    exe = build()
    if not check(exe):
        exe.unlink()
        sys.exit("Deleted the .exe: it must not hold any of that.")
    trouble = buttons(exe)
    if trouble != "ok":
        exe.replace(exe.with_suffix(".broken"))
        sys.exit(f"The .exe's buttons don't work, so it is now called .broken:\n{trouble}")
    print(f"Built {exe.relative_to(PROJECT)} ({exe.stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
