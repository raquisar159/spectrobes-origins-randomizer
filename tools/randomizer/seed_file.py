"""Builds an Archipelago seed and starts it without the settings window: what the .exe does for the client.

What it does:
  The Archipelago client (apworld/spectrobes_origins/build_game.py) starts "Spectrobes Randomizer.exe" with
  --ap-seed FILE --play. Randomizer.pyw sees that and comes here instead of opening the window. This runs
  randomize.py's own command line, says so if setup isn't done, and ends with an exit code the client reads.

How to run:
  "Spectrobes Randomizer.exe" --ap-seed FILE --play
  From the project folder, use randomize.py --ap-seed FILE --play itself.

Notes:
  A windowed .exe shows a box and waits when a script stops with an error, so errors are printed here instead.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import os
import traceback

from randomizer import randomize, setup


def run(argv):
    """The exit code: 0 if the game was built, 1 with the reason printed if not."""
    try:
        s = setup.status()
        if not s["game_file"] or not s["dolphin_tool"] or s["missing"]:
            print("The randomizer isn't set up yet: open Spectrobes Randomizer.exe once, choose your game and your Dolphin "
                  "folder there, and press Set up.")
            return 1
        randomize.main(argv)
        return 0
    except SystemExit as e:
        if e.code and not isinstance(e.code, int):
            print(e.code)
        return 1 if e.code else 0
    except Exception:
        traceback.print_exc(file=sys.stdout)
        return 1


def main():
    if sys.stdout is None:          # started without anything that reads what we print
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    else:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    sys.stderr = sys.stdout
    sys.exit(run(sys.argv[1:]))


if __name__ == "__main__":
    main()
