"""Placed Lost Memo spots: each Lost Memo dig spot (KASEKI_M_01) gives its placed item, once.

What it does:
  A library for placed_items.py. A spot refills on every area load, so its first dig must give
  the placed item and later digs must not. For each of the 20 spots:
  - A mineral, fossil or food item is buried there and digs up as normal, with no item box. For
    anything else the spot holds a Rock Block (item 172), which has no pick-up box of its own; the
    area's script takes it away and gives the placed item with its box. As at the deposits
    (placed_deposits.py).
  - What the spot does once its done flag is set (key 1-20, doneflags.py) is the option
    memo_spots_after: "fossil" (a second copy of the spot, with the fossil it always had, takes
    its place from the next visit on) or "nothing" (no sparkle any more).
  - The sparkle of a spot still to do is bright red in deep magenta (memo_sparkle.py); done, it looks normal.
  - The Lost Memo item that told of the spot now names the area, the place and the placed item.

How to run (from the project folder):
  a library: placed_items.py calls place_memo_spots; not run on its own.
  python tools/randomizer/placed_memo_spots.py     prints the spots, their keys and memos

Notes:
  Doc: docs/randomizer/fossils.md, *Lost Memo spots as checks*. English texts only, like the other patches.
  --sparkle-test (testing.py) shows the sparkle
  beside the game's own (SPARKLES).

Details:
  STAGE_*.STG section 2 (56-byte objects: id, id, 1, property, 1, 1, name[32]) and section 3
  (28 bytes: id, id, TreasureTable row x3, two flags) describe a dig spot together, in the same
  order; a spot's index there is the n of treasureDug(n) / disableTreasure(n). The copy is added
  at the end of both, so no other spot's number moves; later sections shift by 84 bytes.
  The game adds a dug item to the bag before it marks the spot dug (0x800BB688), so removeItem in
  the treasureDug event always finds the block.
  The look: section 2 word +0x10 is 1 on every spot of the game and only tested for zero; we add
  the effect number << 8. Stage_GetTreasure turned it into a plain 1 (`lwz r0,0(r27)` before
  `ori r0,r0,1`); without that load the whole word reaches the spot record's flags (+0x34), whose
  readers (0x800BAC6C, 0x800BAC78) look at the lowest two bits only.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import re
import struct
import textwrap

from randomizer import dig_models, memo_sparkle, placed_deposits
from randomizer.asm import lwz
from randomizer.doneflags import MEMO_ITEM_EVENT, MEMO_KEYS, _script, memo_spots, stg_objects
from randomizer.gamedata import GAME, MEMORY_PATCHES, OUT_FILES, dol_read, stage_list
from randomizer.spawns import script_stages

BLOCK_ITEM, BLOCK_ROW = placed_deposits.ROCK_BLOCK, placed_deposits.ROCK_ROW
OBJ, DIG = 56, 28                       # record sizes of STG sections 2 and 3
EVENT_NAME = MEMO_ITEM_EVENT

# Area script -> (the Lost Memo that tells of its spot, where to look). Own words, not the game's.
MEMOS = {
    "wii_tyakuriku": (1, "Inception Hill", "near Sanctum Ruins"),
    "wii_hakkutu": (2, "Excavation Site", "in the pond (bring a Water Spectrobe)"),
    "wii_hasi": (3, "Dawn Bridge", "on the hill facing the waterfall"),
    "wii_tihoumura": (6, "Ancient Village", "among the old houses"),
    "dol_taizyu": (9, "Tree of Life", "near the great tree"),
    "dol_megumi": (10, "Serenity Woods", "under the blue umbrella tree"),
    "dol_taki": (11, "Triple Falls", "near the falls"),
    "dol_numa": (12, "Thunder Crag", "by the river below"),
    "dol_doukutu": (13, "Glow Moss Cave", "past the hidden passage"),
    "kog_setugen": (15, "Long Snowfield", "by the ancient remains"),
    "kog_doukutu": (16, "Ice Cavern", "somewhere in the cave"),
    "kog_isekimae": (19, "Shining Plaza", "in front of the Ice Ruins"),
    "men_iseki_b": (22, "Desert Ruins 2", "in the colored-panel room"),
    "men_iseki_c": (23, "Desert Ruins 3", "in the revolving room"),
    "men_iseki_d": (24, "Desert Ruins 4", "in the room with the sloped path"),
    "sla_tyakuriku": (25, "Wasteland", "outside the tower"),
    "sla_f001": (26, "Tower 1F", "in the wall-painting room"),
    "bah_kazan_a": (28, "Fire Ruins 1F", "between the two wall paintings"),
    "bah_kazan_c": (29, "Fire Ruins B2", "near the lava crater"),
    "bah_kazan_d": (30, "Fire Ruins B3", "in the inner room past the lava"),
}
MEMO_STRING = 2691                      # Lost Memo N's text = string id MEMO_STRING + N
LINE, LINES = 34, 8                     # what the item screen's text box holds

# The sparkle's look is chosen by TreasureMark_Setup (0x8035B780): effect 15, 16-20 for a spot that
# needs a property, 21 for a Dark Crystal (item kind 3, number 23). The same 18 words, reading the
# record's fields directly, leave room for one more test: an effect number in the spot's flags.
MARK_AT, MARK_EFFECT = 0x8035B83C, memo_sparkle.EFFECT
FLAG_AT, FLAG_OLD, NOP = 0x801659C8, bytes.fromhex("801B0000"), bytes.fromhex("60000000")   # Stage_GetTreasure: lwz r0,0(r27)
SPARKLES = {memo_sparkle.EFFECT: "ours: red in magenta, Lost Memo spots and needed items", memo_sparkle.USEFUL: "ours: turquoise in teal, useful items",
            15: "tansa_kira_00, the normal sparkle",
            16: "tansa_kira_01, Fire", 17: "tansa_kira_02, Water", 18: "tansa_kira_03, Plant", 19: "tansa_kira_04, Earth",
            20: "tansa_kira_05, Sky", 21: "tansa_kira_06, the Dark Crystal's"}      # what --sparkle-test shows
MARK_OLD = bytes.fromhex(
    "38610010 4bd5f40d 3800000f 907d06e4 38610010 901d06e8 4bd5f401 2c030003 40820028"
    "38610010 4bd5f3f9 2c030017 40820018 38600015 38000001 907d06e8 981d06f0 48000078")


def mark_patch():
    """{address: bytes}: a spot marked with mark_word(effect) sparkles with that effect."""
    if dol_read(MARK_AT, len(MARK_OLD)) != MARK_OLD or dol_read(FLAG_AT, 4) != FLAG_OLD:
        raise SystemExit(f"main.dol at {MARK_AT:08X} or {FLAG_AT:08X} is not the expected sparkle code")
    return {FLAG_AT: NOP, MARK_AT: struct.pack(
        ">18I",
        lwz(3, 72, 1), 0x3800000F, 0x907D06E4, 0x901D06E8,     # property -> +0x6E4; effect = 15
        lwz(0, 68, 1), 0x5403C23F, 0x40820028,              # r3 = flags >> 8; not 0: our effect, store it
        lwz(3, 76, 1), 0x2C030003, 0x40820024,              # item kind not 3: go on (the property's effect)
        lwz(3, 80, 1), 0x2C030017, 0x40820018,              # item number not 23: go on
        0x38600015, 0x38000001, 0x981D06F0,                 # Dark Crystal: 21, and its mark
        0x907D06E8, 0x48000078)}                            # store the effect; done


def mark_word(effect):
    """STG section 2 word +0x10 of a spot that sparkles with this effect (1-255)."""
    return effect << 8 | 1


def spot_stages(script):
    """The STG files (paths under DATA/) of a script's areas that have its memo spot."""
    rows = stage_list()
    return [rows[r][0] for r in script_stages()[script] if (GAME / rows[r][0]).exists()
            and any(n.startswith("KASEKI_M_") for n in stg_objects(rows[r][0]))]


def patch_stage(raw, n, copy, row, mark=1):
    """(STG bytes with spot n holding TreasureTable row `row` and marked as still to do, the index of
    its copy with the old contents and look). copy False: no copy (index None). mark: dig_models.mark, for spot n only."""
    raw = bytearray(raw)
    first = struct.unpack(">I", raw[4:8])[0]
    head = [list(struct.unpack(">II", raw[i:i + 8])) for i in range(0, first, 8)]
    (c2, o2), (c3, o3), (_, o4) = head[2:5]
    if c2 != c3 or o3 - o2 != c2 * OBJ or o4 - o3 != c3 * DIG:
        raise SystemExit("STG sections 2 and 3 are not laid out as expected")
    obj, dig = o2 + n * OBJ, o3 + n * DIG
    if not raw[obj + 24:obj + OBJ].startswith(b"KASEKI_M_"):
        raise SystemExit(f"STG spot {n} is not a memo spot")
    old_obj, old_dig = raw[obj:obj + OBJ], raw[dig:dig + DIG]
    raw[dig + 8:dig + 20] = struct.pack(">3I", *[row] * 3)
    if any(raw[dig + 20:dig + 24]):     # 0: switched off in this version of the area; stays so
        raw[dig + 20:dig + 24] = struct.pack(">I", mark)
    raw[obj + 16:obj + 20] = struct.pack(">I", mark_word(MARK_EFFECT))
    if not copy:
        return bytes(raw), None
    new_id = struct.pack(">I", 1 + max(struct.unpack(">I", raw[o2 + i * OBJ:o2 + i * OBJ + 4])[0] for i in range(c2)))
    out = raw[:o3] + new_id * 2 + old_obj[8:] + raw[o3:o4] + new_id * 2 + old_dig[8:] + raw[o4:]
    head[2][0] += 1
    head[3][0] += 1
    head[3][1] += OBJ
    for h in head[4:]:
        h[1] += OBJ + DIG
    for i, h in enumerate(head):
        out[i * 8:i * 8 + 8] = struct.pack(">II", *h)
    return bytes(out), c2


def patch_script(script, n, copy, key, cmds):
    """The area script: the first dig of spot n runs the commands cmds(s), if any; initialize shows
    spot n until key is set, then its copy (None: nothing). That dig's event also sets the key, so
    placed_deposits.one_at_a_time can make it mean "the item has arrived"; without commands,
    doneflags.py adds an event for the key. Returns (script file, event index or None)."""
    rel, s = _script(script)
    inits = [bx for ev, _, bx in s.events if s.names.get(ev) == "initialize"]
    if len(inits) != 1:
        raise SystemExit(f"{rel}: expected one initialize event, found {len(inits)}")
    s.blocks.append([s.add_cmd("disableTreasure", n)])
    done, todo = len(s.blocks) - 1, -1
    if copy is not None:
        s.blocks.append([s.add_cmd("disableTreasure", copy)])
        todo = len(s.blocks) - 1
    s.blocks[inits[0]] = s.blocks[inits[0]] + [s.add_cmd("if", s.add_cond("keyEnabled", key), done, todo)]
    event = None
    if new := cmds(s):
        event = len(s.events)
        s.add_event(EVENT_NAME, s.add_cond("treasureDug", n), [s.add_cmd("enableKey", key)] + new)
    OUT_FILES[rel] = s.to_bytes()
    return rel, event


def memo_text(script, item):
    """The Lost Memo's new text: area, place, item."""
    _, area, place = MEMOS[script]
    item = re.sub(r"\bS\d{3} ", "", item)
    lines = [f"{area}:"] + textwrap.wrap(f"a strange sparkle {place} hides this:", LINE) + textwrap.wrap(item, LINE)
    if len(lines) > LINES:
        raise ValueError(f"{script}: memo text has {len(lines)} lines")
    return "\n".join(lines)


def write_memos(texts):
    """Put {memo number: text} into the English string table."""
    from randomizer.testing import set_string
    files = ("DB/StringEngTable.bin", "DB/StringEngTableIndex.bin")
    text, index = (OUT_FILES.get(f) or (GAME / f).read_bytes() for f in files)
    for memo, new in texts.items():
        text, index = set_string(text, index, MEMO_STRING + memo, new)
    OUT_FILES[files[0]], OUT_FILES[files[1]] = text, index


def place_memo_spots(table, placement, take, gives_cmds, dig_rows, after, log):
    """Patch every shuffled memo spot. placement: {location name: item}; take, gives_cmds: from
    placed_items.py; dig_rows: the seed's placed_deposits.DigRows (the one the deposits used);
    after: the option memo_spots_after ("fossil" or "nothing"). Returns the events that give a
    progressive item, for placed_deposits.take_turns."""
    if after not in ("fossil", "nothing"):
        raise ValueError(f"memo_spots_after: {after!r}")
    by_stage = {l["source"].split(" ")[0]: l for l in table["locations"]
                if l["kind"] == "memo spot" and l["shuffled"]}
    texts, spots, waiting = {}, memo_spots(), {}
    for script, key in MEMO_KEYS.items():
        stage, n = spots[script]
        loc = by_stage[stage]
        item = placement[loc["name"]]
        gives, dialog = take(item)
        row, cmds, text = placed_deposits.dig_or_box(dig_rows, gives, dialog, gives_cmds)
        copies = set()
        for stg in spot_stages(script):
            raw, copy = patch_stage(OUT_FILES.get(stg) or (GAME / stg).read_bytes(), n, after == "fossil", row,
                                    dig_models.mark(gives))
            OUT_FILES[stg] = raw
            copies.add(copy)
        if len(copies) != 1:
            raise SystemExit(f"{script}: its areas have different numbers of dig spots: {copies}")
        rel, event = patch_script(script, n, copies.pop(), key, cmds)
        dig_rows.kept.append((script, event, gives[0][1][0] if row != placed_deposits.ROCK_ROW else None))
        if gives[0][0] == "progressive":
            waiting[script, tuple(gives[0][1])] = [event]
        texts[MEMOS[script][0]] = memo_text(script, item)
        log.append(f"{loc['name']} ({rel}): {loc['item']} -> {item} ({text}); "
                   f"Lost Memo {MEMOS[script][0]} tells of it")
    write_memos(texts)
    memo_sparkle.add_sparkles()
    MEMORY_PATCHES.update(mark_patch())
    return waiting


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    spots = memo_spots()
    print("key  memo  spot")
    for script, key in MEMO_KEYS.items():
        memo, area, place = MEMOS[script]
        print(f"{key:3}  {memo:4}  {area} ({spots[script][0]} spot {spots[script][1]}), {place}")


if __name__ == "__main__":
    main()
