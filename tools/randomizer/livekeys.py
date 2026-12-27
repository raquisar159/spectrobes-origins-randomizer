"""Live Cosmokey: a Stone Marker (monument) opens as soon as you own the Cosmokey, without reloading.

What it does:
  Part of every randomizer build (randomize.py runs live_cosmokey; no randomness). In the
  unmodified game each monument script reads the Cosmokey (item 174) once, when the area loads
  (event changedMonument): without it the monument is set to "just a talk" (gimmick state 177)
  and stays so until you leave and come back. This adds one event to every monument script:
      when (gimmickState==(g, 177) and itemCount>(174 Cosmokey, 0)):
          setGimmickState(g, 178) and the rest of changedMonument's Cosmokey branch
  so a Cosmokey given while you're in the area (a shuffled source, or Archipelago) opens the
  monument at once. Events switch off once they fire, so it runs at most once per visit.
  A second event makes A at an already opened monument count at story step 3.5.0, where the game waits until you open
  one: with the Cosmokey found early, every monument within reach may be open by then (docs/randomizer/logic.md).

How to run (from the project folder):
  python tools/randomizer/randomize.py     (always runs it)
  python tools/randomizer/livekeys.py      prints the scripts and gimmick numbers it would patch

Notes:
  With the Cosmokey given mid-visit, the next A press opens the monument. How it works: docs/game/live-key-checks.md.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer.doneflags import MONUMENT_KEYS, _script
from randomizer.gamedata import OUT_FILES
from research.script_ops import COMMANDS, CONDITIONS

COSMOKEY = 174
NO_KEY, OPEN = 177, 178            # monument gimmick states: talk only / ready to open
EVENT_NAME = "liveCosmokey"        # our new event's name in the script's names list


USED_TALKS = 1318, 1319             # what the partner says at an opened monument
USED_EVENT = "usedMonumentStep"


def _op(table, name):
    return next(op for op, (n, _, _) in table.items() if n == name)


def cosmokey_branch(s):
    """(gimmick number, command indexes of changedMonument's Cosmokey branch) of a monument script."""
    events = [bx for ev, _, bx in s.events if s.names.get(ev) == "changedMonument"]
    if len(events) != 1:
        raise SystemExit(f"expected one changedMonument event, found {len(events)}")
    first = s.cmds[s.blocks[events[0]][0]]
    if first[0] != _op(COMMANDS, "if"):
        raise SystemExit("changedMonument does not start with an if")
    cond, then_block, _ = first[1]
    if s.conds[cond] != (_op(CONDITIONS, "itemCount>"), [COSMOKEY, 0]):
        raise SystemExit(f"changedMonument's if is not itemCount>({COSMOKEY}, 0): {s.conds[cond]}")
    branch = list(s.blocks[then_block])
    op, args = s.cmds[branch[0]]
    if op != _op(COMMANDS, "setGimmickState") or args[1] != OPEN:
        raise SystemExit(f"Cosmokey branch does not start with setGimmickState(g, {OPEN})")
    return args[0], branch


def live_cosmokey(db, rng, log):
    """Always on (randomize.py build): patch every monument script; one spoiler line each."""
    for script in MONUMENT_KEYS:
        rel, s = _script(script)
        g, branch = cosmokey_branch(s)
        cond = s.add_cond("and", s.add_cond("gimmickState==", g, NO_KEY),
                          s.add_cond("itemCount>", COSMOKEY, 0))
        s.add_event(EVENT_NAME, cond, branch)   # the same commands changedMonument runs
        talk = _op(CONDITIONS, "talkEnded")
        who = next(args[0] for op, args in s.conds if op == talk and args[1] == 1316)     # 1316: it gave its weapon
        used = s.add_cond("or", *(s.add_cond("talkEnded", who, t) for t in USED_TALKS))
        s.add_event(USED_EVENT, s.add_cond("and", s.add_cond("story==", 0, 3, 5, 0), used), [s.add_cmd("advanceStep", 0)])
        OUT_FILES[rel] = s.to_bytes()
        log.append(f"{rel}: gimmick {g} opens when the Cosmokey arrives mid-visit")


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        return
    for script in MONUMENT_KEYS:
        g, branch = cosmokey_branch(_script(script)[1])
        print(f"SCRIPT/{script}: gimmick {g}, {len(branch)} commands")


if __name__ == "__main__":
    main()
