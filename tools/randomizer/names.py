"""Names for people: what an area, a check or an enemy is called wherever a person reads it.

What it does:
  Keeps one table of readable names in the committed file tools/randomizer/names.json. The Tracker
  tab, the build's spoiler log and our Archipelago world all read it. Everything else keeps using the
  codes (WII_SOUGEN KASEKI_03, E000A_2): they are the keys of the table and of every seed file.
  Library: area(code), enemy(code), location(name), title(name) = a check's name without its area,
  and readable(text), which swaps every code in a text for its name.

How to run (from the project folder; needs the game unpacked):
  python tools/randomizer/names.py             counts, and any problem (missing, double or out-of-date names)
  python tools/randomizer/names.py --update    read the game again and rewrite names.json
  python tools/randomizer/names.py --find WORD every code and name that holds WORD

Notes:
  Each entry is [name, whose it is]: "game" = the game's own text, "ours" = we described it,
  "both" = the game's name with something of ours added, because two things share it or the game has
  a name for the area only. Dig spots have no name in the game: they get their number and the side
  of the area they lie on, with north at the top of the Tracker tab's map.
  Changing a location's name also changes it in Archipelago games generated later (never its ID).
  Doc: docs/randomizer/names.md.

Details:
  apworld.py copies this file and names.json into the Archipelago world, so the top may only import
  Python's own modules; what reads the game is imported where it is used.
"""
import json
import re
import struct

GAME_S, OURS, BOTH = "game", "ours", "both"
EXTRA_ENEMIES = {"E023_2": "2nd version"}       # enemies that share their name with another: what we add
# Who hands a gift over, by the script it comes from (the scripts name the person in the talk) or by
# the start of the check's name. STORY: nobody does, it comes in a story scene. DIG: dug up. "": no seed uses it any more.
STORY, DIG = "story find", "dig spot"
GIVERS = {
    "wii_sontyou_group_talk": "Radese", "wii_mura_group_talk": "Kotetsu", "wii_mura_kajiya": "Kotetsu",
    "wii_mura_smart_man_b": "Gado", "wii_sakaba_fat_man_e": "Rizo", "wii_sakaba_okami": "Sazana",
    "wii_iseki_okami": "Sazana", "wii_iseki_mario": STORY, "wii_doukutu_group_talk": STORY,
    "wii_ship_group_talk": "Jeena", "dol_sontyou_salia": "Salia", "dol_tyakuriku_fisher": "Walay",
    "dol_tyakuriku_kudamono": "Nella", "dol_tyakuriku_towl": "Toley", "dol_tyakuriku_neal": "Neal",
    "dol_boss_group_talk": STORY, "dol_iseki_group_talk": STORY, "kog_isekimae_neal": "Neal",
    "kog_tyakuriku_neal": "Neal", "kog_tyakuriku_yuki": "Yuki", "kog_kamtoga_group_talk": "Kamtoga",
    "kog_boss_group_talk": STORY, "kog_kurebasu_group_talk": STORY, "kog_shield_ev_liberation": STORY,
    "men_iseki_c_group_talk": "Neal", "men_mura_group_talk": "Neal", "men_mura_welk": "Welk",
    "men_kakera_group_talk": STORY, "men_sabaku_group_talk": STORY, "sla_f002_group_talk": "Tidy",
    "sla_f002_scout": "Scout", "sla_top_group_talk": STORY, "bah_tyakuriku_group_talk": STORY,
    "bah_kazan_b": DIG, "wii_sando": DIG,
    "WII_DOUKUTU 2 x Lost Memo 1": STORY, "BAH_SHIP Expansion Cube": "", "WII_SHIP Expansion Cube": "",
    "WII_SHIP 2 x Expansion Cube": "",
}
NO_CHECKS = ["ANOTHER_WORLD"]                   # areas with no check that the spoiler log still talks about
SIDES = (("northwest", "north", "northeast"), ("west", "center", "east"), ("southwest", "south", "southeast"))
SPOTS = {"KASEKI": "fossil spot", "MIN": "mineral spot", "MIN_K": "deposit"}


class Names:
    """The table, ready to look things up in. data: names.json as a dict."""

    def __init__(self, data):
        self.areas, self.enemies, self.locations = ({k: v[0] for k, v in data[part].items()}
                                                    for part in ("areas", "enemies", "locations"))
        self._in_area = {}
        for name in sorted(self.locations, key=len, reverse=True):      # longest first
            self._in_area.setdefault(name.split(" ")[0], []).append(name)
        self._code = re.compile(r"(?<![A-Za-z0-9_])(?:(?P<area>" + "|".join(sorted(self.areas, key=len, reverse=True))
                                + r")|(?P<enemy>" + "|".join(self.enemies) + r"))(?![A-Za-z0-9_])")

    def area(self, code):
        return self.areas.get(code, code)

    def enemy(self, code):
        return self.enemies.get(code, code)

    def location(self, name):
        return self.locations.get(name, name)

    def title(self, name):
        """A check's name without its area, for a list that shows the area already."""
        short = self.location(name).split(": ", 1)[-1]
        return short[:1].upper() + short[1:]

    def readable(self, text):
        """The text with the names in place of the codes of checks, areas and enemies."""
        out, at = [], 0
        while m := self._code.search(text, at):
            out.append(text[at:m.start()])
            at = m.end()
            if m["enemy"]:
                out.append(self.enemies[m["enemy"]])
                continue
            check = next((n for n in self._in_area.get(m["area"], ()) if text.startswith(n, m.start())
                          and not text[m.start() + len(n):][:1].isalnum()), None)
            if check:
                at = m.start() + len(check)
            out.append(self.locations[check] if check else self.areas[m["area"]])
        return "".join(out) + text[at:]


_table = None


def table():
    """The committed table (the randomizer's; the Archipelago world makes its own Names from its copy)."""
    global _table
    if _table is None:
        _table = Names(json.loads(_file().read_text(encoding="utf-8")))
    return _table


def area(code):
    return table().area(code)


def enemy(code):
    return table().enemy(code)


def location(name):
    return table().location(name)


def title(name):
    return table().title(name)


def readable(text):
    return table().readable(text)


# ---- making the table from the game ----

def _file():
    from randomizer.gamedata import PROJECT         # not from __file__: the .exe has it here too
    return PROJECT / "tools" / "randomizer" / "names.json"


def area_names():
    """{stage: the game's English area name}. StageTable's u32 at +0 is a StringEngTable number + 1."""
    from randomizer.gamedata import GAME
    table, index, text = ((GAME / "DB" / f"{n}.bin").read_bytes() for n in
                          ("StageTable", "StringEngTableIndex", "StringEngTable"))
    out = {}
    for row in range(struct.unpack(">I", table[4:8])[0]):
        at = 0x20 + 40 * row
        stage = table[at + 8:at + 24].split(b"\0")[0].decode("ascii", "replace")
        off = 0x20 + struct.unpack(">I", index[0x20 + 4 * (struct.unpack(">I", table[at:at + 4])[0] - 1):][:4])[0]
        out.setdefault(stage, text[off:text.index(b"\0", off)].decode("latin1"))
    return out


def read_areas(regions):
    """{area code: [name, whose]}. The game calls all ships "Patrol Cruiser" and two boss rooms "Sealed Chamber"."""
    from randomizer import logic
    game = area_names()
    used = [game[r] for r in regions]
    planets = {prefix: planet for planet, prefix, *_ in logic.PLANETS}
    return {r: [game[r], GAME_S] if used.count(game[r]) == 1 else [f"{game[r]} ({planets[r.split('_')[0]]})", BOTH]
            for r in regions}


def read_enemies(db):
    """{actor code: [name, whose]} of every Krawl and boss: an actor's name is the English string of its row."""
    from randomizer.evolution import english_names
    from randomizer.gamedata import ActorTable
    actors, text = ActorTable(db.table("ActorTable")), english_names()
    out = {}
    for row, code, kind in actors.entries():
        if kind in (actors.KIND_ENEMY, actors.KIND_BOSS):
            more = EXTRA_ENEMIES.get(code)
            out[code] = [f"{text(row + 1)} ({more})", BOTH] if more else [text(row + 1), GAME_S]
    return out


def side(place, points):
    """The ninth of the area a place lies in, as a word."""
    def third(v, all_v):
        low, high = min(all_v), max(all_v)
        return min(2, int(3 * (v - low) / ((high - low) or 1)))
    return SIDES[third(place[1], [p[1] for p in points])][third(place[0], [p[0] for p in points])]


def describe(loc, where):
    """What a check is, in words. where: the side of its area, or None."""
    at = f" ({where})" if where else ""
    name, kind = loc["name"], loc["kind"]
    if kind == "monument":
        return "Stone Marker"
    if kind == "log book":
        return f"awaken your first {name.split()[-1]}"
    if kind == "memo spot":
        return "Lost Memo spot" + at
    if kind == "gift":
        item = re.sub(r"^S\d{3} | \(cleaned fossil\)$", "", re.fullmatch(r"\S+ (.*) \([^()]*\)", name)[1])
        script = loc["source"].split(":")[0]
        who = GIVERS[script] if script in GIVERS else next(w for start, w in GIVERS.items() if name.startswith(start))
        if who == DIG:
            return f"{item} dig spot"
        return (who if who == STORY else f"gift from {who}" if who else "gift") + f" (was {item})"
    group, number = re.search(r"(KASEKI|MIN_K|MIN)_?(\d+)$", name).groups()
    return f"{SPOTS[group]} {int(number)}{at}"


def read_locations(db, known, areas):
    """{check: [name, whose]} for every name of ids.json; also those no seed uses any more."""
    from randomizer import area_maps, logic
    from randomizer.check_tracker import places
    from randomizer.ids import ALL_ON
    logic_table = logic.build(db, ALL_ON, spot_rules=logic.EVER_CHECKS)      # older seeds have more checks
    spots, files, shapes, out = places(db, logic_table), area_maps.map_files(), {}, {}
    locs = {l["name"]: l for l in logic_table["locations"]}
    for name in [*known, *(n for n in locs if n not in known)]:
        region = name.split(" ")[0]
        loc = locs.get(name) or {"name": name, "kind": "gift", "source": ""}
        where = None
        if loc["kind"] in logic.DIG_KINDS and name in spots:
            if region not in shapes:
                flat = area_maps.outline(files[region])[0] if region in files else area_maps.ground(region)
                shapes[region] = ([p for t in flat for p in t]
                                  + [spots[l["name"]] for l in locs.values() if l["region"] == region and l["name"] in spots])
            where = side(spots[name], shapes[region])
        words = describe(loc, where)
        if loc["kind"] == "log book":       # done on any ship, so no area is named
            out[name] = [f"Log book: {words}", BOTH]
        else:
            out[name] = [f"{areas[region][0]}: {words}", BOTH]
    return out


def read_all():
    """The whole table, read from the unchanged game."""
    from randomizer import ids, logic
    from randomizer.gamedata import LxmfDatabase
    db = LxmfDatabase()
    regions = [r for r in logic.build(db, ids.ALL_ON)["regions"] if r not in (logic.ORIGIN, logic.NAV)] + NO_CHECKS
    areas = read_areas(regions)
    return {"areas": areas, "enemies": read_enemies(db), "locations": read_locations(db, ids.location_name_to_id(), areas)}


def text_of(data):
    """One name per line, so a git diff shows exactly which names changed."""
    def block(d):
        return ",\n".join(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in d.items())
    return "{\n" + ",\n".join(f'"{part}": {{\n{block(d)}\n}}' for part, d in data.items()) + "\n}\n"


def problems(data, regions=(), enemies=(), locations=()):
    """What is wrong with a table, as text lines: a name missing, used twice, or still with a code in it."""
    out = []
    for part, wanted in (("areas", regions), ("enemies", enemies), ("locations", locations)):
        have = data[part]
        out += [f"{part}: {code} has no name" for code in wanted if not (have.get(code) or [""])[0].strip()]
        seen = {}
        for code, (name, whose) in have.items():
            if name.lower() in seen:
                out.append(f"{part}: {code} and {seen[name.lower()]} are both called {name}")
            seen[name.lower()] = code
            if re.search(r"[A-Z0-9]_|_[A-Z0-9]|\b[EBS]\d{3}", name):
                out.append(f"{part}: {code}'s name still holds a code: {name}")
            if whose not in (GAME_S, OURS, BOTH):
                out.append(f"{part}: {code} doesn't say whose name it is")
    return out


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\nDetails")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--update", action="store_true", help="read the game again and rewrite names.json")
    ap.add_argument("--find", metavar="WORD", help="every code and name that holds WORD")
    a = ap.parse_args()
    if a.find:
        data = json.loads(_file().read_text(encoding="utf-8"))
        for part in data.values():
            for code, (name, whose) in part.items():
                if a.find.lower() in f"{code} {name}".lower():
                    print(f"{code} = {name}  [{whose}]")
        return
    data = read_all()
    if a.update:
        _file().write_text(text_of(data), encoding="utf-8", newline="\n")
    elif not _file().exists() or json.loads(_file().read_text(encoding="utf-8")) != data:
        print("names.json is out of date: run with --update")
    print(", ".join(f"{len(d)} {part}" for part, d in data.items()))
    print("\n".join(problems(data)) or "Every name is there once, without codes.")


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
    main()
