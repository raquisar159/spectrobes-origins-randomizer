"""Log book checks: the first awakening of a kind of child Spectrobe gives its placed item.

What it does:
  A library for placed_items.py (option logbook_checks). The game marks each kind of Spectrobe in its log
  book the moment you awaken one in the ship's Lab. The script all seven ships share (sys_ship) gets one event
  per species that is a check in this seed: once the child is in the log book and its item was not given
  yet, give the item with its item box. The box opens after you leave the Lab; several in one visit follow
  each other (itemboxes.py). Evolving, or awakening the same kind again, gives nothing.

How to run (from the project folder):
  a library: randomize.py --logbook-checks N uses it through placed_items.py.
  python tools/randomizer/placed_logbook.py     prints each species' log book bit and done flag

Notes:
  Komainu is never a check: the new game gives it. Which species: logic_table.logbook_species.
  Doc: docs/game/logbook.md, *Log book checks*.

Details
  The done flag of species n is key 288 + LOGBOOK_FLAG + n, in the save's dig-flag area (digflags.py).
  The item waits while the ship runs story scenes by itself: before the Lab's tutorial is over; from 1.6.9 until the
  story is at 1.7.0 (a talk starts as the Lab closes at 1.6.12, then the story leaves the ship); from 1.10.0 (the
  story goes on once any Evolve Mineral box was closed) to 1.11.5, after the planet-menu tutorial. No step in
  between needs an item, so nothing can wait for itself. It comes once the story is past that, on any ship.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from live.game_ram import CHILD_ACTOR, LOGBOOK_FLAG
from randomizer import logic
from randomizer.ap_seed import TheirItem
from randomizer.digflags import dig_key
from randomizer.doneflags import _script
from randomizer.gamedata import OUT_FILES
from randomizer.itemboxes import boxes_in_a_row

SCRIPT = "sys_ship"
WAIT = (((1, 6, 9), (1, 7, 0)), ((1, 10, 0), (1, 11, 5)))     # [from, up to) story steps with no box


def event_name(species):
    return f"logbook{species}"


def key_of(species):
    """The key that says the item of species "S004" was given."""
    return dig_key(LOGBOOK_FLAG + int(species[1:]))


def bit_of(species):
    """The log book bit (ActorTable row) of the child of species "S004"."""
    return CHILD_ACTOR + 3 * int(species[1:])


def calm_story(s):
    """Condition index: the story is past the tutorial, and at no step of WAIT."""
    since = lambda step: s.add_cond("story>=", 0, *step)
    out = since(logic.step(logic.LOGBOOK_STEP))
    for first, after in WAIT:
        out = s.add_cond("and", out, s.add_cond("or", s.add_cond("not", since(first)), since(after)))
    return out


def place_logbook(table, placement, take, gives_cmds, log):
    """Add the events; one spoiler line per check. take, gives_cmds: placed_items.Recipes.take and its
    command writer. Returns the events that give a progressive item, for placed_deposits.take_turns."""
    boxes_in_a_row(wide=any(isinstance(i, TheirItem) for i in placement.values()))     # as patch_gifts does
    rel, s = _script(SCRIPT)
    waiting, calm = {}, calm_story(s)
    for l in table["locations"]:
        if l["kind"] != "log book" or not l["shuffled"]:
            continue
        species, item = l["source"].split()[-1], placement[l["name"]]
        key, bit = key_of(species), bit_of(species)
        gives, dialog = take(item)
        if gives[0][0] == "progressive":
            waiting.setdefault((SCRIPT, tuple(gives[0][1])), []).append(len(s.events))
        new = s.add_cond("and", s.add_cond("meetEnabled", bit), s.add_cond("not", s.add_cond("keyEnabled", key)))
        s.add_event(event_name(species), s.add_cond("and", new, calm),
                    [s.add_cmd("enableKey", key)] + gives_cmds(s, gives, dialog))
        log.append(f"{l['name']} ({rel}, log book bit {bit}, key {key}): {item}")
    OUT_FILES[rel] = s.to_bytes()
    return waiting


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    for name in logic.child_names().items():
        print(f"{name[0]} {name[1]:10} log book bit {bit_of(name[0])}  key {key_of(name[0])}  dig flag {key_of(name[0]) - 288}"
              + ("  never a check" if name[0] == logic.LOGBOOK_OWNED else ""))


if __name__ == "__main__":
    main()
