"""Enemy spawn-location feature for randomize.py.

What it does:
  spawn_shuffle: within each .HIT file, the enemy spawn points trade places (position + facing),
  so each enemy group appears at another spot the designers placed in that same area. Moving
  points only between existing ones keeps enemies on walkable ground. Points the story scripts
  spawn enemies at (boss and liberation fights) stay put: keep() reads them from SCRIPT/*
  (docs/game/spawn-points.md, "Story bosses").
  Where the points are: each area's STAGE_*.STG lists spawn slots (SPAWN_01 -> ENE_01 ...). The
  ENE_xx points are named 3D positions inside that area's collision file
  STAGE/Hit/<planet>/<stage>.HIT (see HitFile in gamedata.py and docs/game/spawn-points.md).
  StageList.STG says which list .txt each area uses, and that .txt's HIT line names the .HIT file.

How to use:
  through randomize.py (feature spawn_shuffle); not run on its own.
"""
import functools
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
from randomizer import names
from randomizer.gamedata import (GAME, OUT_FILES, HitFile, area_stages, stage_hit_path,
                                 stage_list, stg_spawn_points, stg_spawn_slots)

# Spawn commands in the story scripts (SCRIPT/*, docs/game/scripts.md) that put an enemy at a spawn
# slot: {opcode: which argument is the slot}. Slots are 0-based into the area's .STG section 4
# (slot 5 = SPAWN_06 = ENE_06). All three hand their slot to the same game function
# (FUN_803B67A8, mode 1 = "around the point"), so the number means the same in each.
# To shuffle ordinary fights' points too (keep only bosses), comment out 0x21 and 0x2B.
SLOT_COMMANDS = {
    0x24: 1,   # popEnemy(h, slot): a reserved (big) enemy, e.g. a story boss
    0x21: 2,   # addEnemyToPoint(h, creature, slot)
    0x2B: 2,   # addEnemyAroundPoint(h, creature, slot)
}

# Scripts whose name doesn't start with their area's ScriptTable name: {prefix: ScriptTable name}.
SCRIPT_ALIASES = {"dol_taizu": "dol_taizyu"}   # dol_taizu_ev_rescue: a misspelt older copy

# ScriptTable rows for testing, not the real game: their scripts get no stage.
DEBUG_SCRIPTS = {"zako_test"}

# Points checked in game: kept even if the scripts were to say otherwise.
KEEP_CHECKED = {
    # Dawn Bridge boss (Dogan), wii_hasi_ev_liberation popEnemy slot 5. Shuffled, it lands across the broken bridge.
    "01Wiitera/STG1_05_KOWAREHASI.HIT": {"ENE_06"},
}


def script_table():
    """DB/ScriptTable rows: the base script name of each row (36-byte rows from 0x20)."""
    raw = (GAME / "DB" / "ScriptTable.bin").read_bytes()
    count = struct.unpack(">I", raw[4:8])[0]
    return [raw[0x20 + i * 36 + 4:0x20 + i * 36 + 24].split(b"\0")[0].decode() for i in range(count)]


def script_stages():
    """{ScriptTable name: [stage numbers (StageList.STG rows)]}: where each area script runs.

    A ScriptTable row is an area number, and gamedata.area_stages() gives the stage that area
    loads, so each row's script runs in that stage. Several rows can share a name (wii_mura:
    WII_MURA, WII_MURAKOWARE, WII_MURAEND). Rows whose stage is NONE or an E3 demo stage are left
    out, as is the debug row zako_test (row 112, loads WII_SIREN): none is part of the real game.
    """
    rows = stage_list()
    out = {}
    for name, stage in zip(script_table(), area_stages()):
        stem = Path(stage[0]).stem
        out.setdefault(name, [])
        if stem == "STAGE_NONE" or stem.startswith("STAGE_E3_") or name in DEBUG_SCRIPTS:
            continue
        if rows.index(stage) not in out[name]:
            out[name].append(rows.index(stage))
    return out


def script_area(script_name, bases):
    """The ScriptTable name a script file belongs to (wii_hasi_ev_liberation -> wii_hasi), or None."""
    return _script_area(script_name, tuple(bases))


@functools.cache        # every logic table asks for all the scripts
def _script_area(script_name, bases):
    name = script_name.removeprefix("btl_")
    for alias, base in SCRIPT_ALIASES.items():
        if name == alias or name.startswith(alias + "_"):
            return base
    found = [b for b in bases if name == b or name.startswith(b + "_")]
    return max(found, key=len) if found else None


def _label(stages, file):
    """"Thunder Crag (btl_dol_numa)": the name of the first of these stages that has one, and the file."""
    codes = [Path(stage_list()[n][0]).stem.removeprefix("STAGE_") for n in stages]
    return next((f"{names.area(c)} ({file})" for c in codes if names.area(c) != c), file)


def script_label(script_name):
    """A script and its area, for the spoiler log."""
    stages, own = script_stages(), script_name.removeprefix("btl_")
    # the fights of btl_wii_sando1 and btl_dol_kairo are named a little differently from wii_sando and dol_kairou
    base = script_area(script_name, stages) or next((b for b in stages if own.startswith(b) or b.startswith(own)), None)
    return _label(stages.get(base, ()), script_name)


def hit_label(hit_rel):
    """A collision file and its area, for the spoiler log."""
    return _label([n for n, (_, txt) in enumerate(stage_list()) if stage_hit_path(txt) == hit_rel], Path(hit_rel).stem)


def script_slot_uses():
    """Every spawn-slot command in the scripts, as dicts (script, op, slot, stage, hit, point).

    One entry per (command, stage the script runs in). point is the ENE_xx name, or None when the
    slot is past the end of that stage's list or isn't an ENE_ point. Scripts the game never
    loads (docs/game/scripts.md, "Files without the length word") or have no area come back with stage None.
    """
    from research.script_ops import COMMANDS, Script
    stages = script_stages()
    stage_files = stage_list()
    uses = []
    for path in sorted((GAME / "SCRIPT").iterdir()):
        if path.suffix:                     # proto.csv and friends: not scripts
            continue
        try:
            script = Script(path.read_bytes())
            if not script.has_length_word:      # never loaded by the game (docs/game/scripts.md)
                raise ValueError("no length word")
        except (ValueError, struct.error):
            uses.append(dict(script=path.name, op=None, slot=None, stage=None, hit=None, point=None))
            continue
        base = script_area(path.name, stages)
        for op, args in script.cmds:
            if op not in SLOT_COMMANDS:
                continue
            slot = args[SLOT_COMMANDS[op]]
            for stage in stages.get(base, [None]):
                hit = point = None
                if stage is not None:
                    stg, txt = stage_files[stage]
                    hit = stage_hit_path(txt)
                    slots = stg_spawn_slots(stg)
                    point = slots[slot] if 0 <= slot < len(slots) else None
                uses.append(dict(script=path.name, op=COMMANDS[op][0], slot=slot, stage=stage,
                                 hit=hit, point=point))
    return uses


@functools.cache
def keep():
    """Spawn points spawn_shuffle leaves in place: {HIT path: set of ENE_xx}.

    Every point a story script spawns an enemy at (SLOT_COMMANDS), plus KEEP_CHECKED. Moving them
    could put a story or boss fight out of reach (Dawn Bridge's boss landed across the broken
    bridge). See docs/game/spawn-points.md, "Story bosses".
    """
    out = {hit: set(points) for hit, points in KEEP_CHECKED.items()}
    for u in script_slot_uses():
        if u["hit"] and u["point"]:
            out.setdefault(u["hit"], set()).add(u["point"])
    return out


def spawn_points_by_hit():
    """{HIT path under STAGE/Hit: sorted ENE_xx names used as spawn slots by any area}."""
    found = {}
    for stg, txt in stage_list():
        names = stg_spawn_points(stg)
        hit = stage_hit_path(txt)
        if names and hit:
            found.setdefault(hit, set()).update(names)
    return {hit: sorted(names) for hit, names in sorted(found.items())}


def spawn_shuffle(db, rng, log):
    """Shuffle enemy spawn positions within each area."""
    for hit_rel, names in spawn_points_by_hit().items():
        names = [n for n in names if n not in keep().get(hit_rel, ())]
        if len(names) < 2:
            continue
        hit = HitFile(GAME / "STAGE" / "Hit" / hit_rel)
        spots = {n: (hit.position(n), hit.rotation(n)) for n in names}
        donors = names[:]
        rng.shuffle(donors)
        for name, donor in zip(names, donors):
            hit.move(name, *spots[donor])
            if name != donor:
                log.append(f"{hit_label(hit_rel)}: enemy spot {int(name[4:])} -> spot {int(donor[4:])}'s place "
                           f"({', '.join(f'{v:.0f}' for v in spots[donor][0])})")
        OUT_FILES[f"STAGE/Hit/{hit_rel}"] = bytes(hit.data)
