"""Check flags: which bit of the save says that a check is done, for every check of the logic table.

What it does:
  The Archipelago client (apworld/spectrobes_origins/client.py) can't ask the game "was this check
  done?", it can only read the save data in RAM. This works out the flag of each check from the
  game's own scripts and our fixed key numbers:
  - mineral deposit, Lost Memo spot, Stone Marker, the dig spots of Cubes 3 and 4, the tavern's
    Rice Balls, Neal's minerals on Doldogo: a key (enableKey) that is set when it is done
  - log book check: a dig flag of its own (placed_logbook.py)
  - gift in a story scene: its story line has gone past the scene's step
  - gift from a talk: "talk heard", or the story step after it if nothing keeps that talk's bit
  Random dig spots aren't in the table: their flags follow from ids.json alone (ap_game.spot_flags).
  apworld.py --facts stores the result in the world's facts.json, so the client needs no game files.

How to run (from the project folder; needs the game unpacked):
  python tools/randomizer/check_flags.py      prints every check and its flag

Notes:
  A flag is ["key", n], ["dig", n] (key 288 + n), ["talk", n] or ["story", line, chapter, section, step]; live/ap_game.py
  reads them. It stops if a check has no flag, so a new kind of check can't be forgotten.
  Doc: docs/archipelago/archipelago-world.md, "The client".
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import re

from live.game_ram import LOGBOOK_FLAG
from randomizer import doneflags, logic, missables, placed_deposits, placed_gifts
from randomizer.gamedata import GAME
from research.script_ops import CONDITIONS, Script

# Talk gifts whose talk leaves no usable "heard" bit behind (no script asks for it), or where the story
# can't go on without the talk: done once line 0 is past this step (read from the scripts)
AFTER_STEP = {("dol_tyakuriku_towl", "getMasterMemo"): (0, 2, 2, 0),
              ("men_iseki_c_group_talk", "talkednealScream"): (0, 4, 7, 8),
              ("bah_tyakuriku_group_talk", "talkedletsGoWiitera"): (0, 6, 6, 0),
              ("wii_ship_group_talk", "talkPartner08"): (0, 1, 10, 1)}


def _original(script):
    """A story script as it is in the unchanged game."""
    return Script((GAME / "SCRIPT" / script).read_bytes())


def _conditions(s, cx):
    """[(name, arguments)] of a condition, with every part of and/or."""
    op, args = s.conds[cx]
    name = CONDITIONS[op][0]
    return [c for a in args for c in _conditions(s, a)] if name in ("and", "or") else [(name, tuple(args))]


def _gift_flag(l, names):
    script, _, event = l["source"].partition(": ")
    if script in placed_gifts.CUBE_DIGS:
        return ["key", doneflags.GIFT_KEYS[script]]
    if (script, event) == placed_gifts.TAVERN:
        return ["key", missables.RICE_KEY]
    if (script, event) in placed_gifts.REPEATS:
        return ["key", doneflags.GIFT_KEYS[script]]
    if (script, event) in AFTER_STEP:
        return ["story", *AFTER_STEP[script, event]]
    if (script, event) in placed_gifts.NO_BOX:
        return ["story", *placed_gifts.NO_BOX[script, event]]
    s = _original(script)
    label = re.sub(rf"^{l['region']} | \({re.escape(event)}\)$", "", l["name"])
    if label.endswith(" Coordinates"):          # only shown there in the unchanged game: found by its box
        row, = (r for r, name in names.items() if name == label)
        show, = (i for i, (ev, cx, _) in enumerate(s.events)
                 if s.names.get(ev) == event and row in placed_gifts.closed_rows(s, cx))
    else:
        show, _ = placed_gifts.find_events(s, event, label, names)
    found = _conditions(s, s.events[show][1])
    steps = [args for name, args in found if name == "story=="]
    talks = [args[1] for name, args in found if name == "talkEnded"]
    if len(steps) == 1:
        return ["story", *steps[0]]
    if len(talks) == 1 and not steps:
        return ["talk", talks[0]]
    raise SystemExit(f"{l['name']}: no flag says when it is done ({found})")


def check_flags(db=None):
    """{location name: flag} of every check except the random dig spots."""
    from research.items import item_names
    from randomizer.gamedata import LxmfDatabase
    db = db or LxmfDatabase()
    names, out, deposits = item_names(db), {}, {}
    for l in logic.build(db, {"logbook_checks": logic.LOGBOOK_MOST})["locations"]:
        if not l["shuffled"]:
            continue
        kind, source = l["kind"], l["source"]
        if kind == "deposit":
            stage, spot = source.partition(",")[0].split()
            if stage not in deposits:
                s = _original(stage.lower())
                objects = doneflags.stg_objects(f"{placed_deposits.STG_DIR}/STAGE_{stage}.STG")
                events = placed_deposits.deposit_events(s, objects, stage)
                deposits[stage] = {name: s.cmds[s.blocks[s.events[i][2]][0]][1][0] for name, i in events.items()}
            out[l["name"]] = ["key", deposits[stage][spot]]
        elif kind == "monument":
            out[l["name"]] = ["key", doneflags.MONUMENT_KEYS[source.partition(": ")[0]]]
        elif kind == "memo spot":
            stage = source.split()[0]
            script, = (s for s, (name, _) in doneflags.memo_spots().items() if name == stage)
            out[l["name"]] = ["key", doneflags.MEMO_KEYS[script]]
        elif kind == "log book":
            out[l["name"]] = ["dig", LOGBOOK_FLAG + int(source.split()[-1][1:])]
        elif kind == "gift":
            out[l["name"]] = _gift_flag(l, names)
        else:
            raise SystemExit(f"{l['name']}: no flag known for the kind {kind}")
    return out


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        return
    flags = check_flags()
    for name, flag in flags.items():
        print(f"{name:60} {flag[0]:6}{'.'.join(map(str, flag[1:]))}")
    print(f"{len(flags)} checks, every one with a flag")


if __name__ == "__main__":
    main()
