"""Log load zones automatically while you play: run it in a terminal next to Dolphin.

What it does:
  Each time the area changes, writes one line to output/zones.csv: time, from area number and
  stage, last position there and facing, to area number and stage, first position there and facing.
  Not run by default: exits.py reads every load zone from the game files. Use this only when a test
  needs what the files can't show (a script moving Rallen, which stage version loads), then compare
  with python tools/research/exits.py --check.

How to run (from the project folder):
  python tools/live/zone_log.py            (stop with Ctrl-C)

Details (how positions are read; not printed by --help):
  Every 0.1 s it reads the current area number (save block +0x10F, RAM 0x812A164B: e.g. 5 Haven
  Village, 8 Excavation Site, 9 Dawn Bridge, 0x13 ship) and Rallen's position (game_ram.position).
  Facing is in degrees (0 = facing +z, 90 = facing +x), from game_ram.facing.
  "Last position" is the last reading before the area number changes (Rallen stands still at
  the zone for about a second while it does). "First position" is the first reading after it that
  is more than MOVED units away sideways and not (0, 0, 0): the game zeroes the position while
  loading, and Rallen's height alone shifts before he is moved. The stage name is read a second later. Cutscenes that move Rallen right after a
  load give their own position, not the zone's.
  The title screen, a reset or a save being loaded is not a load zone: while the area number is 0
  or the position is garbage, nothing is logged, and when a save has loaded, its area becomes the
  new starting point without a row.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import csv
import math
import time
from datetime import datetime

from live import game_ram
from randomizer.gamedata import PROJECT
from live.sparkles import stages
OUT = PROJECT / "output" / "zones.csv"
MOVED = 5.0      # x/z units Rallen must be away from the old spot to count as placed in the new area
SANE = 100000.0  # positions beyond this are garbage (title screen, reset)


def in_game(area, pos):
    """True while a save is loaded and Rallen's position is real."""
    return area != 0 and all(math.isfinite(v) and abs(v) < SANE for v in pos)


def settle(d, read, facing):
    """After a save load: wait until Rallen is placed and the stage is known (max ~10 s)."""
    stage = None
    for _ in range(50):
        time.sleep(0.2)
        area, pos = read()
        if not in_game(area, pos) or not any(pos):
            continue
        stage = stage_name(d)
        if stage and stage != "?":
            break
    return area, pos, stage, facing()


def stage_name(d):
    """The loaded stage's name, limited to real stage names."""
    return game_ram.loaded_stage(d, set(stages()))


def main():
    while True:                      # started before Dolphin or the game: wait for it
        try:
            d = game_ram.connect()
            break
        except SystemExit as e:
            print(f"{e} Waiting for the game...")
            time.sleep(2)
    read = lambda: (game_ram.area(d), game_ram.position(d))
    facing = lambda: round(game_ram.facing(d))
    area, pos = read()
    face = facing()
    stage = stage_name(d)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    new_file = not OUT.exists()
    print(f"Watching (Ctrl-C to stop). Now in area {area} ({stage}) at "
          "({:.1f}, {:.1f}, {:.1f}). Log: {}".format(*pos, OUT))
    with open(OUT, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["time", "from_area", "from_stage", "last_x", "last_y", "last_z", "last_facing_deg",
                        "to_area", "to_stage", "first_x", "first_y", "first_z", "first_facing_deg"])
        while True:
            time.sleep(0.1)
            try:
                state = step(d, w, f, read, facing, area, pos, stage, face)
            except OSError as e:     # game stopped or restarted: dolphin_mem re-attaches on the next read
                print(f"{e} Waiting for the game...")
                time.sleep(2)
                continue
            area, pos, stage, face = state


def step(d, w, f, read, facing, area, pos, stage, face):
    """One reading; writes a row if the area changed. Returns the new (area, pos, stage, face)."""
    new_area, new_pos = read()
    if not in_game(new_area, new_pos):          # title screen / reset: nothing to log
        if area != 0:
            print("Left the game (title screen or reset); not logged.")
        return 0, new_pos, None, 0
    if area == 0:                                # a save was loaded: new starting point, no row
        area, pos, stage, face = settle(d, read, facing)
        print("Save loaded: now in area {} ({}) at ({:.1f}, {:.1f}, {:.1f}); not logged.".format(area, stage, *pos))
        return area, pos, stage, face
    if new_area == area:
        if any(new_pos):          # the game zeroes the position while loading
            pos, face = new_pos, facing()
        return area, pos, stage, face
    # The area number changes ~1 s before Rallen is moved, so `pos` is still the last spot
    # in the old area. Then his height alone shifts (settling); the arrival is the first
    # reading that is away from the old spot sideways (x/z) and not zeroed.
    first, waited = new_pos, 0.0
    while waited < 8.0:
        if any(first) and math.dist((first[0], first[2]), (pos[0], pos[2])) > MOVED:
            break
        time.sleep(0.05)
        waited += 0.05
        _, first = read()
    time.sleep(0.3)
    first_face = facing()
    time.sleep(0.7)
    new_stage = stage_name(d)
    row = [datetime.now().strftime("%Y-%m-%d %H:%M:%S"), area, stage, *(round(v, 1) for v in pos), face,
           new_area, new_stage, *(round(v, 1) for v in first), first_face]
    w.writerow(row)
    f.flush()
    print("{} -> {}: left at ({:.1f}, {:.1f}, {:.1f}) facing {}°, arrived at ({:.1f}, {:.1f}, {:.1f}) "
          "facing {}°".format(stage, new_stage, *pos, face, *first, first_face))
    return new_area, first, new_stage, first_face


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):   # --help prints the header at the top of this file
        print(__doc__.split("\nDetails")[0])
        sys.exit()
    try:
        main()
    except KeyboardInterrupt:
        print("stopped")
