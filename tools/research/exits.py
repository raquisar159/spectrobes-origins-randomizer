"""Exit map: every load zone in the game, where it is, where it leads and where you arrive.
Also every save point (--save).

What it does:
  Reads every exit from the game files, so no playing is needed: where its trigger box is, which
  area and entrance it leads to, and where Rallen arrives (position and facing). --check compares
  it with load zones that zone_log.py logged while playing. How: Details in this file's header.

How to run (from the project folder; needs the game unpacked):
  python tools/research/exits.py                 every exit, by area
  python tools/research/exits.py WII_SOUGEN 10   only these areas (stage name or area number)
  python tools/research/exits.py --check         compare with output/zones.csv (logged by zone_log.py)
  python tools/research/exits.py --md            rewrite docs/game/exits.md (the table, for reading)
  python tools/research/exits.py --save [AREAS]  save points instead: the middle of each area's
                                                 SAVE_01 (ship: SAVE) box from its .HIT file
  python tools/research/exits.py --save --near   the loaded area's save point: distance and
                                                 direction on screen (Dolphin must be running)

Notes:
  Positions are x, y, z; facing is in degrees (0 = facing +z, 90 = facing +x), as zone_log.py logs it.
  Rallen arrives at the PL point and drops to the ground, so the y he ends up at is a bit lower.
  The box is given as its x and z ranges (the game's up axis is y). Scripts can still override
  an arrival (a cutscene's start spot) or load another version of a stage (WII_TYAKURIKU2 in the
  tutorial); those only show in play.
  The E3_* demo stages are left out.

Details (where the data comes from; not printed by --help):
  Where each part comes from (docs/game/area-warp.md, docs/game/formats.md):
  - a stage's exits: section 1 of its STAGE_*.STG, one record per exit: destination area number
    (a ScriptTable row = save +0x10F; gamedata.area_stages) and entrance, plus the trigger area's name (AREA_01...);
  - the trigger area: that name's box in the stage's .HIT file (world coordinates); walking into
    it starts the area change;
  - the arrival spot: the destination's section 0 names a PL_xx point for each entrance (ENT_xx);
    its position and facing are in the destination's .HIT file.
  Save points: the game places one with a gimmick list (decoded/STAGE/Gimmick/List/*/..._Save.txt)
  that names the .HIT area "SAVE_01"; that area's position is (0, 0, 0) and its box is in world
  coordinates, so the middle of the box is given. Areas whose save
  point has a non-zero position (MEN_ISEKI_D) show that position; not checked in-game.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import copy
import csv
import functools
import math
import re
import struct

from randomizer.gamedata import GAME, HitFile, area_stages, game_file, game_hit, stage_hit_path

ROOT = Path(__file__).resolve().parents[2]
ZONES_CSV = ROOT / "output" / "zones.csv"
EXITS_MD = ROOT / "docs" / "game" / "exits.md"
KEEP_FROM = "## What play still shows"
DEG = " deg"    # "°" in docs/game/exits.md; plain text in the console, which may not show "°"


def stg_entries(raw, n):
    """The raw records of section n of a STAGE_*.STG (header: u32 count, u32 offset per section)."""
    count, off = struct.unpack(">II", raw[8 * n:8 * n + 8])
    if not count:
        return []
    first = struct.unpack(">I", raw[4:8])[0]       # section 0's offset = end of the header
    offs = {struct.unpack(">I", raw[i + 4:i + 8])[0] for i in range(0, first, 8)} | {len(raw)}
    size = (min(o for o in offs if o > off) - off) // count
    return [raw[off + i * size:off + (i + 1) * size] for i in range(count)]


def text(b):
    """A NUL-terminated name."""
    return b.split(b"\0")[0].decode("ascii", "replace")


class Stage:
    """One area: its name, number, entrances {index: (ENT name, PL name)} and exits."""

    def __init__(self, number, stg, list_txt):
        self.number = number
        self.stg = stg
        self.name = re.sub(r"^.*/STAGE_|\.STG$", "", stg)
        raw = game_file(stg)
        self.entrances = {}
        for rec in stg_entries(raw, 0):
            pl = re.search(rb"PL_\w+", rec[36:])
            self.entrances[struct.unpack(">I", rec[:4])[0]] = (text(rec[4:36]), pl.group().decode() if pl else None)
        self.exits = self.exits_in(raw)
        hit = stage_hit_path(list_txt)
        self.hit = game_hit(hit) if hit and (GAME / "STAGE" / "Hit" / hit).exists() else None

    @staticmethod
    def exits_in(raw):
        """[(destination area, entrance, area name, exit name)] of a stage file."""
        # exit record: u32 id, u32 index, u32 destination area, u32 entrance, area name[32], exit name[32]
        return [(*struct.unpack(">II", rec[8:16]), text(rec[16:48]), text(rec[48:80])) for rec in stg_entries(raw, 1)]

    def point(self, name):
        """(position, facing in degrees) of a .HIT point, or None."""
        if not self.hit or name not in self.hit.points:
            return None
        return self.hit.position(name), math.degrees(self.hit.rotation(name)[1]) % 360

    def box(self, name):
        """((x min, x max), (z min, z max), centre) of a trigger area, or None."""
        if not self.hit or name not in self.hit.points:
            return None
        corners = self.hit.box(name)
        if not corners:
            return None
        xs, zs = [c[0] for c in corners], [c[2] for c in corners]
        return (min(xs), max(xs)), (min(zs), max(zs)), self.hit.center(name)


def all_stages():
    """{area number: Stage} for every real stage (area number = ScriptTable row, see
    gamedata.area_stages; debug rows that reload an earlier area's stage are left out). The Stages
    are read once per run and shared: only for reading."""
    return dict(_all_stages())


@functools.cache
def _all_stages():
    out, seen = {}, set()
    for i, (stg, txt) in enumerate(area_stages()):
        if i and stg not in seen and "/STAGE_NONE." not in stg and "/STAGE_E3_" not in stg \
                and (GAME / stg).exists():
            out[i] = Stage(i, stg, txt)
        seen.add(stg)
    return out


def built_stages(folder):
    """`all_stages` with the exits of a build: folder holds its changed files, laid out as in the game. Shuffled doors are in there."""
    out = all_stages()
    for i, st in out.items():
        if (file := folder / st.stg).exists():
            out[i] = copy.copy(st)
            out[i].exits = st.exits_in(file.read_bytes())
    return out


def exit_rows(stages, only=None):
    """One dict per exit: from, trigger box, to, entrance, arrival spot and facing."""
    rows = []
    for st in stages.values():
        if only and st.number not in only:
            continue
        for area, ent, trig, exit_name in st.exits:
            dest = stages.get(area)
            ent_name, pl = dest.entrances.get(ent, (None, None)) if dest else (None, None)
            rows.append({"from": st, "exit": exit_name, "trigger": trig, "box": st.box(trig),
                         "to_area": area, "to": dest, "entrance": ent, "ent_name": ent_name,
                         "pl": pl, "arrive": dest.point(pl) if dest and pl else None})
    return rows


def fmt(p, digits=1):
    return ", ".join(f"{v:.{digits}f}" for v in p)


def describe(r):
    box = r["box"]
    where = (f"x {box[0][0]:.0f}..{box[0][1]:.0f}, z {box[1][0]:.0f}..{box[1][1]:.0f} (middle {fmt(box[2], 0)})"
             if box else "no trigger box found")
    to = r["to"].name if r["to"] else f"area {r['to_area']} (not a stage)"
    arrive = (f"{fmt(r['arrive'][0])}, facing {r['arrive'][1]:.0f}{DEG}" if r["arrive"] else "arrival point not found")
    return where, to, arrive


def print_rows(rows):
    last = None
    for r in rows:
        if r["from"] is not last:
            last = r["from"]
            print(f"\n{last.number} {last.name}")
        where, to, arrive = describe(r)
        print(f"  {r['exit'] or r['trigger']:18} {where}")
        print(f"  {'':18} -> {r['to_area']} {to} entrance {r['entrance']} {r['ent_name']} ({r['pl']}): {arrive}")


def write_md(rows):
    global DEG
    DEG = "°"
    lines = ["# Exit map (load zones), from the game files",
             "",
             "Generated by `python tools/research/exits.py --md`; edit only the notes at the end. Trigger box = where walking",
             "in starts the area change (x and z ranges); arrival = the destination entrance's PL point",
             "(Rallen drops to the ground from it). Facing: 0° = +z, 90° = +x. See the tool's `--help`.",
             ""]
    last = None
    for r in rows:
        if r["from"] is not last:
            last = r["from"]
            lines += ["", f"## {last.number} {last.name}", "",
                      "| Exit | Trigger box | To (area, entrance) | Arrival, facing |", "|---|---|---|---|"]
        where, to, arrive = describe(r)
        lines.append(f"| `{r['exit'] or r['trigger']}` | {where} | {r['to_area']} `{to}`, "
                     f"{r['entrance']} `{r['ent_name']}` | {arrive} |")
    # the hand-written notes at the end ("## What play still shows ...") are kept
    old = EXITS_MD.read_text(encoding="utf-8") if EXITS_MD.exists() else ""
    keep = old[old.find(KEEP_FROM):] if KEEP_FROM in old else ""
    EXITS_MD.write_text("\n".join(lines) + "\n" + ("\n" + keep if keep else ""), encoding="utf-8")
    print(f"wrote {EXITS_MD.relative_to(ROOT)} ({len(rows)} exits)")


def box_distance(box, x, z):
    """How far (x, z) is outside a trigger box (0 = inside)."""
    (x0, x1), (z0, z1), _ = box
    return math.hypot(max(x0 - x, 0, x - x1), max(z0 - z, 0, z - z1))


def entrance_at(stages, pos, prefer=None, within=3):
    """'STAGE ENT_xx' of the entrance whose PL point is at pos (x/z), the `prefer` area's first."""
    order = sorted(stages.values(), key=lambda st: st.number != prefer)
    for st in order:
        for _, (ent, pl) in st.entrances.items():
            p = st.point(pl) if pl else None
            if p and math.hypot(p[0][0] - pos[0], p[0][2] - pos[2]) <= within:
                return f"{st.name} {ent}"
    return None


def check(stages, rows, path=ZONES_CSV, slack=40):
    """Compare every logged load zone with the exit map. Returns the number of rows that don't fit."""
    if not path.exists():
        sys.exit(f"{path} not found: it is written by tools/live/zone_log.py while playing.")
    bad = stale = 0
    with path.open(newline="", encoding="utf-8") as f:
        logged = list(csv.reader(f))[1:]
    for row in logged:
        # older rows: time, from, stage, x, y, z, to, stage, x, y, z; newer ones add a facing
        # after each position (the file's header line is still the old one)
        if len(row) == 13:
            row = row[:6] + row[7:12]
        frm, to = int(row[1]), int(row[6])
        last = float(row[3]), float(row[5])
        first = float(row[8]), float(row[9]), float(row[10])
        cands = [r for r in rows if r["from"].number == frm and r["to_area"] == to]
        label = f"{row[2]} -> {row[7]}"
        if math.hypot(first[0] - last[0], first[2] - last[1]) < 1:
            stale += 1      # an old zone_log row: "first" read before the new area loaded
            print(f"skipped  {label}: first spot = last spot (logged before zone_log.py's fix)")
            continue
        if not cands:
            # not through an exit: a script, the ship menu or a warp loaded the area
            at = entrance_at(stages, first, to)
            print(f"no exit  {label}: not an exit of {row[2]} (script/ship/warp); arrived at "
                  f"{at or 'no entrance point'}")
            continue
        best = min(cands, key=lambda r: (math.dist(r["arrive"][0], first) if r["arrive"] else 1e9))
        out = box_distance(best["box"], *last) if best["box"] else None
        arr = math.hypot(best["arrive"][0][0] - first[0], best["arrive"][0][2] - first[2]) if best["arrive"] else None
        ok = out is not None and arr is not None and out <= slack and arr <= 5
        bad += not ok
        note = "" if ok else f"; arrived at {entrance_at(stages, first, to) or 'no entrance point'} instead"
        print(f"{'ok' if ok else 'DIFFERS':8} {label}: last spot {out if out is None else round(out)} from "
              f"{best['trigger']}'s box, arrival {arr if arr is None else round(arr, 1)} from "
              f"{best['to'].name if best['to'] else '?'} {best['pl']} (x/z){note}")
    print(f"\n{len(logged)} logged, {stale} skipped, {bad} differ (a 'last spot' up to {slack} outside the box counts: "
          "zone_log reads every 0.1 s, so Rallen may still be a step short of it)")
    return bad


def save_points(names=None):
    """{stage: [(point name, (x, y, z))]} for every stage with a save point (or only these names)."""
    from live.sparkles import stages
    out = {}
    for stage, (stg, hit) in sorted(stages().items()):
        if not hit or (names and stage not in names):
            continue
        h = HitFile(GAME / "STAGE" / "Hit" / hit)
        found = [n for n in h.points if n.upper() in ("SAVE", "SAVE_01") or n.upper().startswith("SAVE_")]
        if found:
            out[stage] = [(n, h.center(n)) for n in found]
    return out


def print_save_points(names, near):
    """Every save point by area, or (near) the loaded area's, with distance and direction."""
    points = save_points(names)
    if near:
        from live import game_ram
        from live.sparkles import stages
        d = game_ram.connect()
        stage, pos, cam = game_ram.loaded_stage(d, set(stages())), game_ram.position(d), game_ram.camera_heading(d)
        if stage not in points:
            sys.exit(f"No save point in {stage}.")
        for name, c in points[stage]:
            print(f"{stage} {name} at ({c[0]:.1f}, {c[1]:.1f}, {c[2]:.1f}): "
                  f"{math.dist(pos, c):.0f} away, {game_ram.relative(cam, pos, c)}")
        return
    for stage, found in points.items():
        for name, c in found:
            print(f"{stage:16} {name:8} ({c[0]:7.1f}, {c[1]:6.1f}, {c[2]:7.1f})")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\nDetails")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("areas", nargs="*", help="stage names (WII_SOUGEN) or area numbers; default all")
    ap.add_argument("--check", action="store_true", help="compare with output/zones.csv")
    ap.add_argument("--md", action="store_true", help="rewrite docs/game/exits.md")
    ap.add_argument("--save", action="store_true", help="list save points instead of exits")
    ap.add_argument("--near", action="store_true", help="with --save: the loaded area's save point, from Dolphin")
    a = ap.parse_args()
    stages = all_stages()
    only = set()
    for name in a.areas:
        num = int(name, 0) if name[:1].isdigit() else next(
            (n for n, s in stages.items() if s.name == name.upper().removeprefix("STAGE_")), None)
        if num is None:
            sys.exit(f"unknown area {name!r}")
        only.add(num)
    if a.save or a.near:
        print_save_points({stages[n].name for n in only if n in stages}, a.near)
        return
    rows = exit_rows(stages, only or None)
    if a.check:
        sys.exit(1 if check(stages, exit_rows(stages)) else 0)
    if a.md:
        write_md(rows)
        return
    print_rows(rows)


if __name__ == "__main__":
    main()
