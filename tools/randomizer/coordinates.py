"""Planet coordinates as items: a planet joins the ship's menu once you own its coordinates.

What it does:
  Part of the randomizer build when the option "coordinate_items" is on (default; no randomness).
  In the unmodified game the Wiitera chief (wii_sontyou_group_talk) shows the "<Planet>
  Coordinates" item box and then runs enableRoute(n): the planet joins the ship's menu at once
  and the item never goes in the inventory. With this on:
  - the chief's five events keep their dialog and story step, but give the item
    (addItem(row)) instead of opening the route;
  - every ship forks sys_ship_planet, which gets one live event per planet:
        when itemCount>(row, 0) and not story(0) < READY and not planetOpen(n):
            enableRoute(n); startItemDialog(row)       (the item box is the message)
    READY is the story step after the chapter's last ship scene, so a landing (whose initialize
    runs advanceChapter when the story is one chapter behind) never skips the rest of a chapter;
  - the forced planet-menu tutorial (wii_ship tutrialMovePlanet, 1.11.4) opens Doldogo first if
    you already hold its coordinates, so the tutorial menu lists it as in the unmodified game.
  The logic side (landings need the item and READY, the chief's steps become gift checks) is
  in logic.py (option of the same name). The Krawlosphere (route 6) is left alone: it has no
  coordinates item, its route opens in a chapter-7 cutscene (wii_sontyou_mario crisisWiitera).

How to run (from the project folder):
  python tools/randomizer/randomize.py           (runs it; --no-coordinate-items turns it off)
  python tools/randomizer/coordinates.py         prints the planets, READY steps and chief events

Notes:
  Doc: docs/randomizer/progress-blockers.md, *1. Planet coordinates as items*. planetOpen = condition 0x47
  (Ghidra, docs/game/scripts.md); story< = 0x08. Event conditions are read every frame, so an item
  that arrives while you are on the ship opens the route at once.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer.doneflags import _script
from randomizer.gamedata import OUT_FILES
from research.script_ops import COMMANDS

# planet, route n (enableRoute / planetOpen), ItemTable row, step the chief gives it, READY step
PLANETS = [("Doldogo", 1, 167, "1.10.5", "1.11.5"),
           ("Kogoeria", 2, 168, "2.9.3", "2.9.4"),
           ("Menahat", 3, 169, "3.14.1", "3.14.8"),
           ("Slayso", 4, 170, "4.18.1", "4.18.2"),
           ("Bahmud", 5, 171, "5.8.4", "5.8.8")]
CHIEF = "wii_sontyou_group_talk"
SHIP_PLANET = "sys_ship_planet"
TUTORIAL = ("wii_ship", "tutrialMovePlanet")
EVENT_NAME = "coordinatesRoute"      # our new events' name in sys_ship_planet's names list


def _op(name):
    return next(op for op, (n, _, _) in COMMANDS.items() if n == name)


def step(text):
    return [int(x) for x in text.split(".")]


def patch_chief(s):
    """Swap each enableRoute(n) in the chief's script for addItem(row); returns [(n, row)] done."""
    rows = {n: row for _, n, row, _, _ in PLANETS}
    done = []
    for block in s.blocks:
        for i, cx in enumerate(block):
            op, args = s.cmds[cx]
            if op == _op("enableRoute") and args[0] in rows:
                block[i] = s.add_cmd("addItem", rows[args[0]])
                done.append((args[0], rows[args[0]]))
    if sorted(done) != sorted((n, row) for _, n, row, _, _ in PLANETS):
        raise SystemExit(f"{CHIEF}: expected enableRoute 1-5 once each, found {sorted(done)}")
    return done


def add_ship_events(s):
    """One live event per planet in sys_ship_planet."""
    for planet, n, row, _, ready in PLANETS:
        cond = s.add_cond("and",
                          s.add_cond("and", s.add_cond("itemCount>", row, 0),
                                     s.add_cond("not", s.add_cond("story<", 0, *step(ready)))),
                          s.add_cond("not", s.add_cond("planetOpen", n)))
        s.add_event(EVENT_NAME, cond, [s.add_cmd("enableRoute", n), s.add_cmd("startItemDialog", row)])


def patch_tutorial(s):
    """wii_ship tutrialMovePlanet: if you hold the Doldogo Coordinates, open route 1 first."""
    _, n, row, _, _ = PLANETS[0]
    blocks = [bx for ev, _, bx in s.events if s.names.get(ev) == TUTORIAL[1]]
    if len(blocks) != 1 or s.cmds[s.blocks[blocks[0]][0]][0] != _op("movePlanetSelector"):
        raise SystemExit(f"{TUTORIAL}: expected one event starting with movePlanetSelector")
    s.blocks.append([s.add_cmd("enableRoute", n)])
    s.blocks[blocks[0]].insert(0, s.add_cmd("if", s.add_cond("itemCount>", row, 0), len(s.blocks) - 1, -1))


def coordinate_items(db, rng, log):
    """The build step (randomize.py, option coordinate_items): patch the three scripts."""
    rel, s = _script(CHIEF)
    patch_chief(s)
    OUT_FILES[rel] = s.to_bytes()
    log.append(f"{rel}: the chief gives each planet's coordinates as an item instead of opening its route")
    rel, s = _script(SHIP_PLANET)
    add_ship_events(s)
    OUT_FILES[rel] = s.to_bytes()
    for planet, n, row, _, ready in PLANETS:
        log.append(f"{rel}: route {n} ({planet}) opens on the ship with item {row} from story {ready}")
    rel, s = _script(TUTORIAL[0])
    patch_tutorial(s)
    OUT_FILES[rel] = s.to_bytes()
    log.append(f"{rel}: the planet-menu tutorial opens Doldogo first if you hold its coordinates")


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        return
    print("planet    route  item  chief gives  route opens from")
    for planet, n, row, given, ready in PLANETS:
        print(f"{planet:9} {n:5}  {row:4}  {given:11}  {ready}")


if __name__ == "__main__":
    main()
