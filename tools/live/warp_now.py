"""Load any area right now in the running game, the way the game's own scripts and ship menu do.

What it does (docs/game/area-warp.md):
  Writes the stage manager's pending pair (area, entrance), then event 0x19 into the mode
  server's held event list, which switches to the area-change mode. If the game leaves the event
  in the list after the load, it takes it out.
  It waits up to 10 s for the game to be ready (a load still running, a talk or an item box open), and
  writes nothing if it never is. If the game doesn't take the warp within 10 s, it cancels it, so it
  can't fire later. Every failure names its likely reason.

How to run (from the project folder; Dolphin running, Rallen standing in the field, no menu or cutscene):
  python tools/live/warp_now.py AREA[:ENTRANCE]      e.g. 22, 12:1, SLA_TOWER_100, WII_SOUGEN:2
  AREA is a number (save +0x10F; a DB/ScriptTable row, see gamedata.area_stages) or a stage name; ENTRANCE
  (default 0) is an index into that area's .STG section 0 (ENT_xx); a number that isn't there is
  refused, with the list of valid ones. Event stages with no entrances (EV_*...) only take 0.

Notes:
  Test aid: testing saves only. A warp keeps the save's planet/chapter/step as they were, even on
  another planet; saving and reloading that worked in a test, but story-gated places may not
  behave (docs/game/area-warp.md).
  Close any talk or item box first: the game takes no warp while one is open. Setting a story step
  can start a talk by itself. Reloading the area you are in works like any other warp.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import struct
import time

from live.game_ram import (AREA_CHANGE_MODES, EVENT_AREA_CHANGE, PLANET, STAGE_PENDING, area,
                      ask_warp, connect, drop_event, event_list, modes, position, read_save,
                      stage_state)
from randomizer.gamedata import GAME, area_stages
from randomizer.testing import stage_number

READY_LIMIT = 10        # seconds to wait for the game to be ready before writing anything
PICKUP_LIMIT = 10       # seconds the game may leave the event waiting before we cancel it
LOAD_LIMIT = 60         # seconds for the load itself; arrival scenes made some take 29 s

# Why a load that has started doesn't end, by stage state (causes: docs/game/area-warp.md)
STUCK = {
    5: "the old area's script never finished, so the game can't unload the area. Restart Dolphin",
    3: "the new area's script is still busy: a long arrival scene, an item box it can't show while "
       "loading, or a Dolphin warning (\"The disc could not be read\"). Take a screenshot",
}


def entrances(stg_rel):
    """Entrance names (ENT_xx) of a stage, in index order: its .STG section 0 (docs/game/formats.md)."""
    raw = (GAME / stg_rel).read_bytes()
    count, start, _, end = struct.unpack(">4I", raw[:16])
    size = (end - start) // count if count else 0
    return [raw[start + i * size + 4:start + (i + 1) * size].split(b"\0")[0].decode("ascii", "replace")
            for i in range(count)]


def not_ready(d):
    """Why the game wouldn't take a warp right now, in plain words; None when it would."""
    state, _, pending = stage_state(d)
    if state != 4:
        return f"an area is still loading, or none is loaded (stage state {state})"
    _, _, events, cap = event_list(d)
    if EVENT_AREA_CHANGE in events:
        return f"an earlier warp to {pending} is still waiting; it runs once the talk or box on screen is closed"
    if pending[0] != -1:
        return f"another area change is already on its way (pending {pending})"
    if events or cap < 1:
        return f"the mode server's event list is busy (events {events}, capacity {cap})"
    active = modes(d)
    if active and not AREA_CHANGE_MODES & set(active):      # an empty list = unreadable: let it try
        return f"a talk, item box, menu or scene is open (active modes {active}); close it first"
    return None


def wait_ready(d, limit=READY_LIMIT, poll=0.1):
    """Wait until the game would take a warp; stop with the reason if it doesn't within `limit` s."""
    t0 = time.monotonic()
    while (reason := not_ready(d)):
        if time.monotonic() - t0 >= limit:
            raise SystemExit(f"no warp, nothing written: {reason}")
        time.sleep(poll)


def cancel(d, target, settle=0.2):
    """Take back a warp the game hasn't taken: the event first, then the pending pair, so neither can
    fire later. False if the game took it at the last moment (then the load is under way)."""
    if not drop_event(d):
        return False
    time.sleep(settle)                  # a few frames: did the area-change mode (6) start after all?
    state, _, pending = stage_state(d)
    if state != 4 or 6 in modes(d):
        return False
    if pending == target:
        d.write(STAGE_PENDING, struct.pack(">2i", -1, 0))
    return True


def warp(d, target, entrance, pickup=PICKUP_LIMIT, load=LOAD_LIMIT, poll=0.005):
    """Post the warp and wait for the load. Returns the seconds it took; SystemExit names a failure."""
    goal = (target, entrance)
    ask_warp(d, *goal)
    t0, seen, taken = time.monotonic(), set(), False
    while True:
        state, cur, pending = stage_state(d)
        seen.add(state)
        took = time.monotonic() - t0
        if cur == goal and state == 4 and seen - {4}:
            if drop_event(d):
                print("took the leftover area-change event out of the list")
            return took
        taken = taken or state != 4 or EVENT_AREA_CHANGE not in event_list(d)[2]
        if not taken and took >= pickup:
            if cancel(d, goal):
                raise SystemExit(f"no warp: the game didn't take it within {pickup} s, so it was cancelled and "
                                 f"won't fire later. Most likely a talk, item box or scene is open (active "
                                 f"modes {modes(d)}): close it, then warp again")
            taken = True
        if took >= load:
            raise SystemExit(f"no load after {load} s: {STUCK.get(state, 'cause not known')} (stage state {state}, "
                             f"current {cur}, pending {pending}, seen states {sorted(seen)})")
        time.sleep(poll)


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    name, _, ent = sys.argv[1].partition(":")
    target, entrance = stage_number(name), int(ent or 0)
    stages = area_stages()
    if not 1 <= target < len(stages):
        raise SystemExit(f"area {target} is out of range (1-{len(stages) - 1}; 0 is STAGE_NONE)")
    label = stages[target][0].rsplit("/", 1)[-1]
    ents = entrances(stages[target][0])
    if not ents and entrance == 0:      # event stages (EV_*...): the game's scripts load them with 0
        print(f"note: {label} lists no entrances (an event stage?); trying entrance 0 like the game's scripts")
        ents = ["(none)"]
    if not 0 <= entrance < len(ents):
        listing = ", ".join(f"{i} {n}" for i, n in enumerate(ents)) or "none"
        raise SystemExit(f"{label} has no entrance {entrance}; its entrances: {listing}")
    d = connect()
    wait_ready(d)
    cur, story0 = stage_state(d)[1], read_save(d, PLANET, 3)
    print(f"area {cur[0]}:{cur[1]} -> {target}:{entrance} ({label}, {ents[entrance]})")
    took = warp(d, target, entrance)
    pos, end = position(d), time.monotonic() + 1
    while not any(pos) and time.monotonic() < end:      # zero for a frame while the game places him
        time.sleep(0.05)
        pos = position(d)
    where = ("Rallen at ({:.1f}, {:.1f}, {:.1f})".format(*pos) if any(pos)
             else "the warp worked, but Rallen's position can't be read yet")
    story1 = read_save(d, PLANET, 3)
    print(f"loaded in {took:.1f} s: area {area(d)}, {where}")
    if story1 != story0:
        print(f"note: planet/chapter/step changed {tuple(story0)} -> {tuple(story1)}")


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):   # --help prints the header at the top of this file
        print(__doc__)
        sys.exit()
    main()
