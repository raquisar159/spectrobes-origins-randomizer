"""Item map: every place the game gives an item, read from the game files (no playing needed).

What it does:
  Puts every item source in one list, by area (docs/game/items.md is the readable copy): dig spots
  (sparkles), script gifts (every addItem / addCleanStone in the story scripts, with the
  conditions they need) and the 35 card-code rewards. Where each comes from: Details in this file's header.

How to run (from the project folder; needs the game unpacked):
  python tools/research/items.py                 every item source, by area
  python tools/research/items.py WII_SOUGEN 10   only these areas (stage name or area number)
  python tools/research/items.py --item Glove    only sources whose item name contains this
  python tools/research/items.py --seed 3        dig-spot contents as that seed's randomizer leaves them
  python tools/research/items.py --md            rewrite docs/game/items.md (the table, for reading)

Notes:
  Positions are x, y, z from the area's .HIT file. A monument gift is placed at the area's
  monument point (SEKIHI, else EV_MON_01). Rallen stops about 15 in front of
  SEKIHI; EV_MON_01 is taken from its name only. A gift
  from talk partner N is placed at the NPC point(s) the area's scripts stand N on (addActor /
  moveActor, see Details); story gifts with no talk partner (cutscenes) have no position.
  A script gift's conditions are those of its event plus any "if" around it; "talk(N)" is the
  script's talk partner N. Items in events that other events call (callPackage) show that
  event's own condition only.
  Spot positions and script gifts never change with a seed (no feature moves them yet).

Details (where each source comes from; not printed by --help):
  Puts every item source in one list, by area (docs/game/items.md is the readable copy):
  - dig spots (sparkles), from each STAGE_*.STG and its .HIT file (same code as
    tools/live/sparkles.py, see docs/randomizer/fossils.md):
      KASEKI_M  memo fossil spot: one fixed fossil, comes back; needs a Child of its property
      MIN_K     property mineral deposit: once per save; needs a Child of its property
      KASEKI, MIN, DIGG, TY  random spots that come back (fossils, minerals, Dark Crystals);
                listed once per area and pool, with how many spots use it
  - script gifts: every addItem / addCleanStone in the story scripts (SCRIPT/*, read with
    tools/research/script_ops.py), with the event it is in and the conditions it needs
    (story step, talk, gimmick state...). The area comes from the script's name
    (spawns.script_stages(), docs/game/scripts.md). removeItem in the same event is shown as the cost.
    Position: the partner is N of talk(N) in the conditions, else (a character's own script) the
    one its addActor adds. Every script of the area is searched for addActor(N, stand, ?) (or,
    if none, moveActor(N, stand)); the stand number is a row of the STG's section 5
    (gamedata.stg_stands: STAND_KAJIYA -> NPC_01), whose point the .HIT file places. Several
    stands = the character moves with the story; all are listed.
  - card-code rewards (35), from main.dol (tools/randomizer/cardcodes.py, docs/game/card-codes.md).
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import functools
import re
import struct
from collections import defaultdict

from randomizer.gamedata import area_stages, game_hit, stage_list, stg_stands
from randomizer.fossils import item_labels
from randomizer.spawns import script_area, script_stages
from randomizer import cardcodes
from research.script_ops import COMMANDS, cond_text, game_script, script_names
from live.sparkles import PROPERTY, describe, friendly, randomized_db, spots, stages

ROOT = Path(__file__).resolve().parents[2]
ITEMS_MD = ROOT / "docs" / "game" / "items.md"
KEEP_FROM = "## What play still shows"
GIVE = {"addItem", "addCleanStone"}        # commands that put an item in the inventory
MONUMENT_POINTS = ("SEKIHI", "EV_MON_01")   # where an area's monument (sekihi = stone tablet) stands
RANDOM_KINDS = ("KASEKI_", "MIN_", "DIGG_", "TY_")


def area_numbers():
    """{stage name: area number (ScriptTable row, gamedata.area_stages)} for every real stage."""
    out = {}
    for i, (stg, _) in enumerate(area_stages()):
        name = re.sub(r"^.*/STAGE_|\.STG$", "", stg)
        if i and not name.startswith("E3_"):
            out.setdefault(name, i)
    return out


def fmt(p):
    return "({:.0f}, {:.0f}, {:.0f})".format(*p) if p else ""


# ---- dig spots ----

def dig_rows(db, only=None):
    """Fixed dig checks one row each; random spots one row per (area, kind, pool)."""
    numbers = area_numbers()
    rows = []
    for stage in stages():
        if only and stage not in only:
            continue
        pools = defaultdict(list)
        for name, pos, prop, row, active, c in spots(db, stage):
            if not active:
                continue            # story-only version of an area: its spots are switched off
            need = PROPERTY.get(prop, str(prop)) if prop else ""
            if name.startswith(("KASEKI_M_", "MIN_K_")):
                memo = name.startswith("KASEKI_M_")
                rows.append({"area": numbers.get(stage), "stage": stage,
                             "kind": "memo fossil" if memo else "deposit",
                             "item": describe(c), "need": need, "where": fmt(pos), "point": name,
                             "once": "no" if memo else "yes", "source": f"TreasureTable {row}"})
            else:
                kind = next(k for k in RANDOM_KINDS if name.startswith(k)).rstrip("_")
                pools[(kind, row, need)].append(name)
        for (kind, row, need), names in sorted(pools.items()):
            label = {"KASEKI": "fossil spots", "MIN": "mineral spots", "DIGG": "dig spots",
                     "TY": "Dark Crystals"}[kind]
            rows.append({"area": numbers.get(stage), "stage": stage, "kind": f"{len(names)} {label}",
                         "item": describe(next(s[5] for s in spots(db, stage) if s[3] == row)),
                         "need": need, "where": "", "point": f"{names[0]}..", "once": "no",
                         "source": f"TreasureTable {row}"})
    return rows


# ---- script gifts ----

def gives_in_block(s, bx, conds, depth=0):
    """[(command name, args, [condition indexes], [removeItem rows])] inside block bx, ifs included."""
    if not 0 <= bx < len(s.blocks) or depth > 20:
        return []
    out, removed = [], []
    for cx in s.blocks[bx]:
        if not 0 <= cx < len(s.cmds):
            continue
        op, args = s.cmds[cx]
        name = COMMANDS[op][0]
        if op == 0:     # if C then A else B
            out += gives_in_block(s, args[1], conds + [args[0]], depth + 1)
            out += gives_in_block(s, args[2], conds + [("not", args[0])], depth + 1)
        elif name == "removeItem":
            removed.append(args[0])
        elif name in GIVE:
            out.append((name, args, conds, removed))     # removed fills in as the block goes on
    return out


def condition(s, conds, names):
    parts = []
    for c in conds:
        t = ("not " + cond_text(s, c[1], names)) if isinstance(c, tuple) else cond_text(s, c, names)
        if t != "true()":
            parts.append(t)
    text = " and ".join(parts) or "always"
    text = re.sub(r"talk(?:Ended|\?)\((\d+)(?:, \d+)?\)", r"talk(\1)", text)
    # a monument's gimmick reaching state 180 = it turns into the weapon (Gimmick/List/*_Monument)
    return re.sub(r"gimmickChangedTo\((\d+), 180\)", r"monument activated (gimmick \1)", text)


def script_kind(name):
    if "monument" in name:
        return "monument"
    if "group_talk" in name or "_ev_" in name:
        return "story"
    return "talk"


# Row 161 shares its raw name (MEMO_000) with Lost Memo 1, but its own text is just "Lost Memo":
# the item the "you got it" box shows whenever someone hands over Lost Memos.
NAMED_APART = {161: "Lost Memo"}


def item_names(db):
    """{ItemTable row: readable name}, every row (fossils.item_labels keeps one row per raw name)."""
    labels = item_labels(db)
    t = db.table("ItemTable")
    by_row = {}
    for row in range(struct.unpack(">I", t[4:8])[0]):
        raw = bytes(t[0x20 + row * 72 + 8:0x20 + row * 72 + 40]).split(b"\0")[0].decode("latin1")
        by_row[row] = raw
    eng = {raw.removeprefix("STONE_"): l for raw, l in ((by_row[r], l) for r, l in labels.items())}
    out = {}
    for row, raw in by_row.items():
        label = labels.get(row) or eng.get(raw.removeprefix("STONE_"), raw)
        if label.split(" ")[0] == raw.removeprefix("STONE_") and " " in label and not raw.startswith("STONE_"):
            label = label.partition(" ")[2]          # "TOOL_X Expansion Cube" -> "Expansion Cube"
        out[row] = friendly(label) if raw.startswith("STONE_") else label
    out.update(NAMED_APART)
    return out


@functools.cache
def read_scripts():
    """{file name: Script} for every story script the game can load (not the e3_* demo copies). Read
    once per run and shared: only for reading (game_script gives one to edit)."""
    out = {}
    for name in script_names():
        if name.startswith("e3_"):
            continue        # e3_*: the old E3 demo's copies
        try:
            s = game_script(name)
        except (ValueError, struct.error, UnicodeDecodeError):
            continue
        if s.has_length_word:   # the 34 without it are never loaded (docs/game/scripts.md)
            out[name] = s
    return out


def partner_stands(scripts, bases):
    """{script area: {partner: (addActor stands, moveActor stands)}} from every script of that area."""
    out = defaultdict(lambda: defaultdict(lambda: ([], [])))
    for name, s in scripts.items():
        base = script_area(name, bases)
        for op, args in s.cmds:
            which = {"addActor": 0, "moveActor": 1}.get(COMMANDS[op][0])
            if which is not None and len(args) >= 2 and args[1] not in out[base][args[0]][which]:
                out[base][args[0]][which].append(args[1])
    return out


def npc_where(partner, stands, stand_list, hit):
    """(point, where) for a talk partner: the NPC point(s) of the stand(s) scripts put it on.
    addActor stands first; a partner that is only moved (the ship's partner 1) uses moveActor's."""
    numbers = stands[0] or stands[1]
    points = [stand_list[n][1] for n in numbers if n < len(stand_list)]
    if not points or not hit:
        return "", ""
    if len(points) == 1:
        return points[0], fmt(hit.position(points[0])) if points[0] in hit.points else ""
    if len(points) > 3:
        return f"{len(points)} points ({', '.join(points)})", ""
    return "", " or ".join(f"{p} {fmt(hit.position(p))}" if p in hit.points else p for p in points)


def script_rows(db, only=None):
    """One row per item-giving command in every script, in the first area the script runs in
    (the source names the other versions of that area)."""
    return [dict(row) for areas, row in _script_rows(tuple(item_names(db).items())) if not only or only & set(areas)]


@functools.lru_cache(8)
def _script_rows(named):
    """[(the areas its script runs in, row)] for script_rows. Only the items' names (named) can differ between
    seeds, so the scripts are gone through once for each set of names."""
    names = {"item": dict(named)}
    bases = script_stages()
    numbers = area_numbers()
    # script_stages() gives StageList rows, not area numbers (they differ at areas 15-17)
    stage_names = {i: n for i, (stg, _) in enumerate(stage_list())
                   if (n := re.sub(r"^.*/STAGE_|\.STG$", "", stg)) in numbers}
    found = stages()
    scripts = read_scripts()
    actors = partner_stands(scripts, bases)
    rows = []
    for name, s in scripts.items():
        gives = []
        for ev, cx, bx in s.events:
            for cmd, args, conds, removed in gives_in_block(s, bx, [cx]):
                gives.append((s.names.get(ev, f"event {ev}"), cmd, args, condition(s, conds, names), removed))
        base = script_area(name, bases)
        areas = [stage_names[i] for i in bases.get(base, []) if i in stage_names]
        stage = areas[0] if areas else None
        if not gives:
            continue
        also = f"; also runs in {', '.join(areas[1:])}" if len(areas) > 1 else ""
        where, point = "", ""
        hit = game_hit(found[stage][1]) if stage in found and found[stage][1] else None
        if script_kind(name) == "monument" and hit:
            point = next((p for p in MONUMENT_POINTS if p in hit.points), "")
            where = fmt(hit.position(point)) if point else ""
        # a talk script's own partner: the one it adds (wii_mura_kajiya: addActor(15, 0, 0))
        own = {args[0] for op, args in s.cmds if COMMANDS[op][0] == "addActor" and args}
        counts = {}     # (event, item, condition) -> how many times that event gives it
        for event, cmd, args, cond, removed in gives:
            item = names["item"].get(args[0], f"item {args[0]}")
            if cmd == "addCleanStone":
                item += " (cleaned fossil)"
            key = (event, item, cond)
            if key not in counts:
                counts[key] = [0, ", ".join(names["item"].get(r, f"item {r}") for r in removed)]
            counts[key][0] += 1
        for (event, item, cond), (n, cost) in counts.items():
            row_point, row_where = point, where
            talks = {int(t) for t in re.findall(r"talk\((\d+)\)", cond)}
            partner = (talks or (own if script_kind(name) == "talk" else set()))
            if not point and len(partner) == 1 and hit and stage in found:
                stand_list = stg_stands(found[stage][0])
                row_point, row_where = npc_where(next(iter(partner)), actors[base][next(iter(partner))],
                                                 stand_list, hit)
            rows.append((areas, {"area": numbers.get(stage), "stage": stage or f"({base or name})",
                         "kind": script_kind(name), "item": f"{n} x {item}" if n > 1 else item,
                         "need": cond + (f"; takes {cost}" if cost else ""), "where": row_where,
                         "point": row_point, "once": "story", "source": f"{name}: {event}{also}"}))
    return rows


# ---- card codes ----

def card_rows(db):
    codes, rewards = cardcodes.read_codes(), cardcodes.reward_names(db)
    return [{"area": None, "stage": "card codes", "kind": "card code", "item": reward,
             "need": f"code {c[:3]}-{c[3:6]}-{c[6:]}", "where": "", "point": "", "once": "yes",
             "source": f"entry {i}"} for i, (c, reward) in enumerate(zip(codes, rewards))]


# ---- output ----

def all_rows(db, only=None, item=None):
    rows = dig_rows(db, only) + script_rows(db, only) + ([] if only else card_rows(db))
    if item:
        rows = [r for r in rows if item.lower() in r["item"].lower()]
    order = {"memo fossil": 0, "deposit": 1, "monument": 2, "talk": 3, "story": 4}
    return sorted(rows, key=lambda r: (r["area"] is None, r["area"] or 0, r["stage"],
                                       order.get(r["kind"], 5), r["point"]))


def print_rows(rows):
    last = None
    for r in rows:
        if r["stage"] != last:
            last = r["stage"]
            print(f"\n{r['area'] if r['area'] is not None else ''} {last}".rstrip())
        where = f" at {r['point']} {r['where']}".replace("  ", " ") if r["where"] else (f" {r['point']}" if r["point"] else "")
        need = f"  [needs {r['need']}]" if r["need"] and r["need"] != "always" else ""
        print(f"  {r['kind']:16} {r['item']}{need}{where}  ({r['source']}, once: {r['once']})")


def md_cell(t):
    return str(t).replace("|", "\\|")


def write_md(rows):
    lines = ["# Item map: every item source, from the game files",
             "",
             "Generated by `python tools/research/items.py --md`; edit only the notes at the end. One row per fixed",
             "check (memo fossil, property deposit, script gift, card code); random dig spots are one row per",
             "area and pool. *Needs*: the Child property a sparkle needs, or a script's conditions",
             "(`story(N) == a.b.c` = story line N at that step, `talk(N)` = talking to partner N).",
             "*Once*: yes = once per save; no = comes back after leaving the area; story = given by a",
             "story event (normally once). See the tool's `--help` and `docs/randomizer/fossils.md`, `docs/game/scripts.md`.",
             ""]
    counts = defaultdict(int)
    for r in rows:
        counts[r["kind"] if not r["kind"][0].isdigit() else "random spot pools"] += 1
    lines.append("Totals: " + ", ".join(f"{n} {k}" for k, n in sorted(counts.items())) + ".")
    last = None
    for r in rows:
        if r["stage"] != last:
            last = r["stage"]
            title = f"{r['area']} {last}" if r["area"] is not None else last
            lines += ["", f"## {title}", "", "| Kind | Item | Needs | Where | Once | Source |",
                      "|---|---|---|---|---|---|"]
        where = f"`{r['point']}` {r['where']}".strip() if r["point"] else r["where"]
        lines.append("| " + " | ".join(md_cell(v) for v in (r["kind"], r["item"], r["need"], where,
                                                              r["once"], r["source"])) + " |")
    old = ITEMS_MD.read_text(encoding="utf-8") if ITEMS_MD.exists() else ""
    keep = old[old.find(KEEP_FROM):] if KEEP_FROM in old else ""
    ITEMS_MD.write_text("\n".join(lines) + "\n" + ("\n" + keep if keep else ""), encoding="utf-8")
    print(f"wrote {ITEMS_MD.relative_to(ROOT)} ({len(rows)} rows)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__.split("\nDetails")[0])
        return
    ap.add_argument("areas", nargs="*", help="stage names or area numbers")
    ap.add_argument("--item", help="only items whose name contains this")
    ap.add_argument("--seed", type=int, help="dig contents as this seed leaves them")
    ap.add_argument("--md", action="store_true", help="rewrite docs/game/items.md")
    a = ap.parse_args()
    numbers = area_numbers()
    by_number = {i: n for n, i in numbers.items()}
    only = None
    if a.areas:
        only = {by_number.get(int(x), x) if x.isdigit() else x.upper() for x in a.areas}
    rows = all_rows(randomized_db(a.seed), only, a.item)
    if a.md:
        write_md(rows)
    else:
        print_rows(rows)


if __name__ == "__main__":
    main()
