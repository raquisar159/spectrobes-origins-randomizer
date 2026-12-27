"""Unpack chosen folders from the Spectrobes: Origins disc image into game/.

What it does:
  Uses DolphinTool to extract folders from the game's data partition into
  game/<FOLDER>/ (for example game/ITEM/), then prints how many files and how much
  data each folder holds. game/ is gitignored: the extracted files stay on your
  computer and are never committed.

How to run (from the project folder):
  python tools/research/unpack.py                  # the default folders: DB ITEM KASEKI EXCAVATE
  python tools/research/unpack.py STAGE CHARA      # any folders you name
  python tools/research/unpack.py --force ITEM     # re-extract a folder that's already there

Needs config.json (copy config.example.json and fill in your paths).

Details:
  Game access goes through `DolphinTool.exe extract` (-l lists files, -g = game data
  partition only, -o = output folder). Quirks: -s paths need the DATA/ prefix
  (-s DATA/ITEM), and -o nests output as <out>/DATA/files/DATA/<folder>; this script
  flattens that into game/<FOLDER>/.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import shutil
import subprocess
import tempfile

from research.list_files import PROJECT_DIR, load_config

GAME_DIR = PROJECT_DIR / "game"
DEFAULT_FOLDERS = ["DB", "ITEM", "KASEKI", "EXCAVATE"]


def extract_folder(config, folder):
    """Extract one top-level game folder to game/<folder>/."""
    with tempfile.TemporaryDirectory(dir=PROJECT_DIR) as tmp:
        result = subprocess.run(
            [config["dolphin_tool"], "extract", "-i", config["game_file"],
             "-g", "-q", "-s", f"DATA/{folder}", "-o", tmp],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        # DolphinTool nests its output as <out>/DATA/files/DATA/<folder>.
        extracted = Path(tmp) / "DATA" / "files" / "DATA" / folder
        if result.returncode != 0 or not extracted.exists():
            print(f"  {folder}: FAILED. {(result.stderr or result.stdout).strip()}")
            return False
        shutil.move(str(extracted), str(GAME_DIR / folder))
    return True


def describe(folder_path):
    """'N files, M KB' for an unpacked folder."""
    files = [p for p in folder_path.rglob("*") if p.is_file()]
    size_kb = sum(p.stat().st_size for p in files) / 1024
    return f"{len(files):>5} files, {size_kb:>9,.0f} KB"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\nDetails")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folders", nargs="*", default=DEFAULT_FOLDERS,
                        help="top-level game folders to unpack (default: %(default)s)")
    parser.add_argument("--force", action="store_true",
                        help="re-extract folders that are already unpacked")
    args = parser.parse_args()

    config = load_config()
    GAME_DIR.mkdir(exist_ok=True)

    failed = False
    for folder in args.folders:
        target = GAME_DIR / folder
        if target.exists():
            if not args.force:
                print(f"  {folder}: already unpacked ({describe(target)}); use --force to redo")
                continue
            shutil.rmtree(target)
        print(f"  {folder}: unpacking...", end="", flush=True)
        if extract_folder(config, folder):
            print(f"\r  {folder}: {describe(target)}      ")
        else:
            failed = True

    print(f"\nUnpacked files are in {GAME_DIR.relative_to(PROJECT_DIR)}{'' if not failed else ' (some folders failed, see above)'}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
