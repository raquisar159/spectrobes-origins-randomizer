"""Which area each script belongs to, and their names for the spoiler log (library).

What it does:
  script_stages() says in which stages each area script runs, script_area() which area a script
  file belongs to, and script_label() names both for the spoiler log. The rows of DB/ScriptTable
  are area numbers (docs/game/scripts.md, "How it was found").

How to use:
  from randomizer.spawns import script_stages   (from tools/; not run on its own)

"""
import functools
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
from randomizer import names
from randomizer.gamedata import GAME, area_stages, stage_list

# Scripts whose name doesn't start with their area's ScriptTable name: {prefix: ScriptTable name}.
SCRIPT_ALIASES = {"dol_taizu": "dol_taizyu"}   # dol_taizu_ev_rescue: a misspelt older copy

# ScriptTable rows for testing, not the real game: their scripts get no stage.
DEBUG_SCRIPTS = {"zako_test"}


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
