"""Done flags of our own: each memo fossil spot and monument sets an unused key, so a client can see it.

What it does:
  Part of every randomizer build (randomize.py runs add_done_flags; no randomness). The game
  keeps no record of a dug memo fossil spot (KASEKI_M_01, one per area; they refill on every
  area load) and only "you own its weapon" for a monument. This patches the story scripts so
  that both also run enableKey(k), a key bit in the save (+0x1B5, game_ram.KEY_BITS) that no
  script or game code uses. The keys are fixed (MEMO_KEYS, MONUMENT_KEYS), so a client can rely
  on them across seeds:
  - memo fossil spot: a new event in the area's script, `when treasureDug(n): enableKey(k)`,
    n = the spot's STG section 2 index (the same way the game records mineral deposits).
  - monument: enableKey(k) added to its GetItemInfo event (the one that gives the weapon).

How to run (from the project folder):
  python tools/randomizer/doneflags.py     prints the key table (location, script, key)

Notes:
  Keys 1-20 and 56-88: free in every script and in main.dol (docs/archipelago/archipelago.md, "Flags of our
  own"). The game's own KeyTable names 56-89 "super-form stone monument (S000-S033)", so the
  monuments were meant to have keys like this.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import struct

from randomizer.gamedata import GAME, OUT_FILES, game_file, stage_list
from randomizer.spawns import script_stages
from research.script_ops import COMMANDS, Script, game_script

# Area script -> key set when its memo fossil spot (KASEKI_M_01) is dug. StageList order.
MEMO_KEYS = {
    "wii_tyakuriku": 1, "wii_hakkutu": 2, "wii_hasi": 3, "wii_tihoumura": 4,
    "dol_taizyu": 5, "dol_megumi": 6, "dol_taki": 7, "dol_numa": 8, "dol_doukutu": 9,
    "kog_setugen": 10, "kog_doukutu": 11, "kog_isekimae": 12,
    "men_iseki_b": 13, "men_iseki_c": 14, "men_iseki_d": 15,
    "sla_tyakuriku": 16, "sla_f001": 17,
    "bah_kazan_a": 18, "bah_kazan_c": 19, "bah_kazan_d": 20,
}
# Monument script -> key set when it gives its weapon. StageList order of the areas.
MONUMENT_KEYS = {
    "wii_tyakuriku_monument": 56, "wii_hakkutu_monument": 57, "wii_hasi_monument": 58,
    "wii_sougen_monument": 59, "wii_huzityaku_monument": 60, "wii_tihoumura_monument": 61,
    "wii_sando_monument": 62,
    "dol_kairou_monument": 63, "dol_taizyu_monument": 64, "dol_numa_monument": 65,
    "dol_doukutu_monument": 66, "dol_takadai_monument": 67, "dol_iseki_monument": 68,
    "kog_setugen_monument": 69, "kog_kurebasu_monument": 70, "kog_siren_a_monument": 71,
    "kog_iseki_a_monument": 72,
    "men_tyakuriku_monument": 73, "men_sabaku_monument": 74, "men_iseki_b_monument": 75,
    "men_iseki_c_monument": 76, "men_iseki_d_monument": 77, "men_iseki_e_monument": 78,
    "men_iseki_f_monument": 79,
    "sla_tyakuriku_monument": 80, "sla_f002_monument": 81, "sla_f102_monument": 82,
    "sla_f203_monument": 83, "sla_f503_monument": 84, "sla_f802_monument": 85,
    "bah_tyakuriku_monument": 86, "bah_kazan_b_monument": 87, "bah_kazan_d_monument": 88,
}
MEMO_SPOT = "KASEKI_M_"
GIFT_KEYS = {"bah_kazan_b": 22, "wii_sando": 23, "dol_tyakuriku_neal": 89}   # set by placed_gifts.py
EVENT_NAME = "doneFlagMemoDug"   # our new event's name in the script's names list
MEMO_ITEM_EVENT = "placedMemoItem"  # placed_memo_spots.py's event: gives the item, then sets the key itself


def stg_objects(stg_rel):
    """Names of a STAGE_*.STG's section 2 objects; list index = the n of treasureDug(n)."""
    d = game_file(stg_rel)
    (c2, o2), (c3, o3) = (struct.unpack(">II", d[i:i + 8]) for i in (16, 24))
    if not c2:
        return []
    size = (o3 - o2) // c2
    return [d[o2 + e * size + 24:o2 + (e + 1) * size].split(b"\0")[0].decode("ascii", "replace")
            for e in range(c2)]


def memo_spots():
    """{area script: (stage name, n)} for every memo fossil spot, from the STG files. A script
    that runs in several stages (WII_TYAKURIKU and its story version 2) must have the spot at the
    same n in each, or a dig of another spot could set the key."""
    rows, out = stage_list(), {}
    for script, stages in script_stages().items():
        found = set()
        for r in stages:
            objs = stg_objects(rows[r][0]) if (GAME / rows[r][0]).exists() else []
            found |= {(Path(rows[r][0]).stem.removeprefix("STAGE_"), n)
                      for n, name in enumerate(objs) if name.startswith(MEMO_SPOT)}
        if len({n for _, n in found}) > 1:
            raise SystemExit(f"{script}: memo spot at different indexes in its stages: {sorted(found)}")
        if found:
            out[script] = min(found)
    return out


def _script(name):
    """(path, Script) of a script as this build has it so far; the caller may edit it."""
    rel = f"SCRIPT/{name}"
    return rel, Script(OUT_FILES[rel]) if OUT_FILES.get(rel) else game_script(name)


def add_done_flags(log):
    """Patch every memo-spot area script and monument script; one spoiler line each."""
    spots = memo_spots()
    if set(spots) != set(MEMO_KEYS):
        raise SystemExit(f"memo spots changed: {sorted(set(spots) ^ set(MEMO_KEYS))}")
    for script, key in MEMO_KEYS.items():
        rel, s = _script(script)
        stage, n = spots[script]
        if MEMO_ITEM_EVENT not in s.names.values():     # a key set here, at the dig, would be too early for it
            s.add_event(EVENT_NAME, s.add_cond("treasureDug", n), [s.add_cmd("enableKey", key)])
            OUT_FILES[rel] = s.to_bytes()
        log.append(f"{stage} memo fossil spot ({rel}, treasureDug({n})) -> key {key}")
    for script, key in MONUMENT_KEYS.items():
        rel, s = _script(script)
        blocks = [bx for ev, _, bx in s.events if s.names.get(ev) == "GetItemInfo"]
        if len(blocks) != 1:
            raise SystemExit(f"{rel}: expected one GetItemInfo event, found {len(blocks)}")
        s.blocks[blocks[0]].append(s.add_cmd("enableKey", key))
        OUT_FILES[rel] = s.to_bytes()
        log.append(f"{rel} monument (GetItemInfo) -> key {key}")


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        return
    spots = memo_spots()
    print("key  location")
    for script, key in MEMO_KEYS.items():
        stage, n = spots[script]
        print(f"{key:3}  memo fossil spot, {stage} (SCRIPT/{script}, treasureDug({n}))")
    for script, key in MONUMENT_KEYS.items():
        print(f"{key:3}  monument, SCRIPT/{script}")


if __name__ == "__main__":
    main()
