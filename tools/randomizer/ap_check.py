"""Archipelago check: generate seeds with the world and replay them in the randomizer's own logic.

What it does:
  Packs the world (apworld.py) into a test copy of Archipelago, generates seeds with many option
  sets (some with a second Spectrobes player, some with APQuest), and checks each result with the
  real thing: that seed's shuffled game tables and logic.py. The checks must be the same, every one
  must be reachable with Archipelago's placement, and the final boss beatable. Each player's build file (ap_seed.py)
  must say the same as Archipelago's own data.

How to run (from the project folder; needs the game unpacked and Archipelago 0.6.7 or newer):
  python tools/randomizer/ap_check.py --copy-from INSTALL_FOLDER   make the test copy, once
  python tools/randomizer/ap_check.py                 one seed per option set (84; a minute or two)
  python tools/randomizer/ap_check.py --count 45 --first 100       more, other seeds
  python tools/randomizer/ap_check.py --only warp_shuffle --count 100   only the sets with that option
  python tools/randomizer/ap_check.py --build         also build every Spectrobes player's patch and read
                                                      each check and door back from it (built_checks.py)
  python tools/randomizer/ap_check.py --yaml FILE     generate one seed with this settings file

Notes:
  The test copy goes to output/archipelago/ (never committed) and holds only Archipelago's own
  program files: no ROMs, settings or other people's worlds. Your installation is only read.
  The placements of a multiworld are compared, but its playthrough is left to Archipelago (it
  checks that itself), because some items are in the other player's game.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import io
import json
import pickle
import re
import shutil
import subprocess
import tempfile
import zipfile
import zlib
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from unittest import mock

from randomizer import ap_seed, apworld

COPY = apworld.ROOT / "output" / "archipelago"
PROGRAM = ("lib", "data", "share", "ArchipelagoGenerate.exe", "ArchipelagoServer.exe", "ArchipelagoLauncherDebug.exe",
           "manifest.json", "LICENSE")    # plus the .dll files; the last two programs are for ap_client_check.py
GAME = "Spectrobes Origins"
LOCKS = {"area_locks": True, "story_exit_items": True, "zone_blockers": True}
QUEST_PRIORITY = {"Top Left Room Chest": 1, "Top Middle Chest": 2}     # APQuest locations and their numbers, for priority_locations
SETS = [{}, {"key_items_anywhere": False}, {"gifts": False}, {"deposits": False, "card_code_items": False},
        {"fossil_spots": True, "mineral_spots": True}, {"fossil_spots": True, "dig_spots_per_area": 3},
        {"coordinate_items": False}, {"starters": "random"}, {"starters": "evolved", "cross_family": True},
        {"progressive_coordinates": False, "progressive_cubes": False, "progressive_shards": False},
        {"starters": "original", "code_evolutions": False}, {"fossil_shuffle": False}, {"evolution_shuffle": False},
        {"rare_colours": 20, "shiny_colours": ["Ryza", "Leo"], "disc_colours": "none"}, {"rare_colours": 5, "shiny_colours": "all"},
        {"fossil_shuffle": False, "evolution_shuffle": False, "starters": "original", "fossil_spots": True},
        {"evolution_shuffle": False, "starters": "evolved", "key_items_anywhere": False}, {"monuments": False, "memo_spots": False},
        {"progressive_coordinates": False, "key_items_anywhere": False}, {"key_items_anywhere": False, "deposits": False},
        {"mineral_spots": True, "gifts": False, "area_enemies": True, "memo_spots_after": "nothing"},
        {"warp_shuffle": "within_planet"}, {"warp_shuffle": "across_planets"},
        {"warp_shuffle": "across_planets", "key_items_anywhere": False, "fossil_spots": True},
        {"warp_shuffle": "across_planets", "early_entry_one_chapter": True}, {"warp_shuffle": "across_planets", "early_entry_no_limit": True},
        {"warp_shuffle": "within_planet", "early_entry_no_limit": True, "key_items_anywhere": False, "fossil_spots": True},
        {"logbook_checks": 27}, {"logbook_checks": 10, "gifts": False, "key_items_anywhere": False},
        {"trap_percentage": 25}, {"trap_percentage": 100, "key_items_anywhere": False, "fossil_spots": True},
        {"story_exit_items": True}, {"zone_blockers": True}, {"story_exit_items": True, "zone_blockers": True},
        {"story_exit_items": True, "zone_blockers": True, "key_items_anywhere": False},
        {"story_exit_items": True, "zone_blockers": True, "progressive_shards": False, "card_code_items": False},
        {"story_exit_items": True, "zone_blockers": True, "fossil_spots": True, "trap_percentage": 100},
        {"area_locks": True}, {"area_locks": True, "key_items_anywhere": False}, {"area_locks": True, "memo_spots": False, "monuments": False},
        {"area_locks": True, "deposits": False, "fossil_spots": True, "dig_spots_per_area": 1},
        {"area_locks": True, "story_exit_items": True, "zone_blockers": True},
        {"area_locks": True, "story_exit_items": True, "zone_blockers": True, "key_items_anywhere": False, "trap_percentage": 100},
        {"key_items_important": True}, {"key_items_important": True, "key_items_anywhere": True, "fossil_spots": True, "mineral_spots": True},
        {**LOCKS, "key_items_important": True}, {**LOCKS, "key_items_important": True, "monuments": False},
        {"key_items_important": True, "monuments": False}, {"key_items_important": True, "gifts": False, "zone_blockers": True},
        {"key_items_important": True, "warp_shuffle": "across_planets", "early_entry_no_limit": True},
        {"key_items_important": True, "warp_shuffle": "within_planet", "logbook_checks": 27, "trap_percentage": 100},
        {"key_items_important": True, "accessibility": "minimal", "progressive_coordinates": False, "progressive_shards": False},
        {"key_items_important": True, "deposits": False, "memo_spots": False, "progressive_cubes": False},
        {"accessibility": "minimal"}, {"accessibility": "minimal", "key_items_anywhere": False, "fossil_spots": True},
        {"accessibility": "minimal", "warp_shuffle": "across_planets"},
        {"accessibility": "minimal", "area_locks": True, "story_exit_items": True, "zone_blockers": True},
        {"progression_balancing": 0}, {"progression_balancing": 99, "story_exit_items": True, "zone_blockers": True},
        # these can't work: the world must switch the door options off (item_doors.settle)
        {"story_exit_items": True, "zone_blockers": True, "warp_shuffle": "across_planets"},
        {"story_exit_items": True, "gifts": False}, {"zone_blockers": True, "deposits": False},
        {"key_items_important": True, "gifts": False, "monuments": False, "zone_blockers": True},
        {"area_locks": True, "gifts": False}, {"area_locks": True, "deposits": False}, {"area_locks": True, "warp_shuffle": "within_planet"},
        {"warp_shuffle": "across_planets", "early_entry_one_chapter": True, "early_entry_no_limit": True}, {"early_entry_no_limit": True},
        {"sparkle_hint": True, "fossil_spots": True, "mineral_spots": True, "dig_spots_per_area": 8, "trap_percentage": 25},
        {"sparkle_hint": True},
        {"battle_slots": True}, {**LOCKS, "battle_slots": True}, {"battle_slots": True, "key_items_important": True},
        {**LOCKS, "battle_slots": True, "key_items_anywhere": False, "trap_percentage": 100},
        {"battle_slots": True, "deposits": False}, {"battle_slots": True, "warp_shuffle": "across_planets", "early_entry_no_limit": True},
        {"battle_slots": True, "accessibility": "minimal", "fossil_spots": True, "mineral_spots": True},
        {"battle_slots": True, "gifts": False, "deposits": False, "logbook_checks": 20},
        # room for the slots only, then for neither: the world must switch the rest off
        {"battle_slots": True, "gifts": False, "deposits": False, "logbook_checks": 5}, {"battle_slots": True, "gifts": False, "deposits": False},
        {"search_slots": True}, {**LOCKS, "battle_slots": True, "search_slots": True, "key_items_important": True},
        {"search_slots": True, "accessibility": "minimal", "fossil_spots": True, "mineral_spots": True},
        # room for the battle slots only, for both kinds of slots, for none
        {"battle_slots": True, "search_slots": True, "gifts": False, "deposits": False, "logbook_checks": 5},
        {"battle_slots": True, "search_slots": True, "gifts": False, "deposits": False, "logbook_checks": 6},
        {"search_slots": True, "gifts": False, "deposits": False}]


class PlainUnpickler(pickle.Unpickler):
    """Reads Archipelago's .archipelago file: its own classes become plain tuples, nothing is run."""

    def find_class(self, module, name):
        if module == "builtins" and name in ("set", "frozenset"):
            return {"set": set, "frozenset": frozenset}[name]
        return type(name, (tuple,), {"__new__": lambda cls, *a: tuple.__new__(cls, a)})


def copy_program(install):
    if not (install / "ArchipelagoGenerate.exe").exists():
        raise SystemExit("--copy-from: no ArchipelagoGenerate.exe in that folder")
    COPY.mkdir(parents=True, exist_ok=True)
    for path in [install / n for n in PROGRAM] + sorted(install.glob("*.dll")):
        if path.is_dir():
            shutil.copytree(path, COPY / path.name, dirs_exist_ok=True)
        else:
            shutil.copy2(path, COPY)
    print(f"test copy made in {COPY.relative_to(apworld.ROOT).as_posix()}")


def yaml(name, game, options):
    lines = "".join(f"  {k}: {json.dumps(v)}\n" for k, v in options.items())
    return f"name: {name}\ngame: {game}\n{game}:" + (f"\n{lines}" if lines else " {}\n")


def generate(players, seed, folder):
    """Run Archipelago's generator on {file name: yaml text}; returns its multidata as plain data. The
    players' build files are left in the folder."""
    (folder / "players").mkdir()
    for name, text in players.items():
        (folder / "players" / name).write_text(text, encoding="utf-8")
    run = subprocess.run([str(COPY / "ArchipelagoGenerate.exe"), "--seed", str(seed), "--spoiler", "3",
                          "--player_files_path", str(folder / "players"), "--outputpath", str(folder)],
                         cwd=COPY, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
    made = next(folder.glob("*.zip"), None)
    if not made:
        errors = re.findall(r"^\S*(?:Error|Exception|Exit).*$", run.stdout + run.stderr, re.M)
        raise RuntimeError(f"generation failed: {errors[0][:300] if errors else run.stdout[-300:]}")
    with zipfile.ZipFile(made) as z:
        for name in (n for n in z.namelist() if n.endswith(ap_seed.ENDING)):
            z.extract(name, folder)             # the build files: folder/*.apspectrobes
        raw = z.read(next(n for n in z.namelist() if n.endswith(".archipelago")))
    return PlainUnpickler(io.BytesIO(zlib.decompress(raw[1:]))).load()


def build_file_problems(data, folder, build):
    """What is wrong with the build files in the folder: each must hold what Archipelago's own multidata says
    about its player. build: also build each one's patch and read every check and door back."""
    out = []
    slots = [s for s, info in data["slot_info"].items() if info[1] == GAME]
    files = {ap["player"][0]: (ap, path) for path in folder.glob(f"*{ap_seed.ENDING}") for ap in [ap_seed.read(path)]}
    if sorted(files) != sorted(slots):
        return [f"build files for players {sorted(files)}, not {sorted(slots)}"]
    for slot, (ap, path) in files.items():
        said, name = data["slot_data"][slot], data["slot_info"][slot][0]
        told = {c["location_id"]: (c["item_id"], c["owner"][0]) for c in ap["checks"]}
        if told != {loc: tuple(value[:2]) for loc, value in data["locations"][slot].items()}:
            out.append(f"{name}'s build file has other items than Archipelago's data")
        # Archipelago's flags: 1 progression, 2 useful, 4 trap
        tiers = {loc: "needed" if flags & 1 else "trap" if flags & 4 else "useful" if flags & 2 else "lowest"
                 for loc, (_, _, flags) in data["locations"][slot].items()}
        if {c["location_id"]: c["tier"] for c in ap["checks"]} != tiers:
            out.append(f"{name}'s build file has other item tiers than Archipelago's data")
        doors = {(area, n): behind for area, n, behind in said.get("doors", ())} or None
        if (ap["seed"], ap["options"], ap["doors"]) != (said["seed"], said["options"], doors):
            out.append(f"{name}'s build file has another seed, options or doors than the slot data")
        if build:
            from randomizer.built_checks import Build
            with tempfile.TemporaryDirectory() as tmp:
                out += [f"{name}'s build: {p}" for p in Build(path, tmp).problems()[:3]]
    return out


def key_item_problems(data, slot, items, places, table):
    """key_items_important: our key items only at important places (of any Spectrobes player) and at other games' priority
    locations, and at our other checks nothing another player's game calls progression (fossils of a player who has the option
    too are fine: deprioritized, which the multidata doesn't say)."""
    from randomizer import logic
    important = {l["name"] for l in table["locations"] if logic.is_important(l)}
    out = []
    for there, where in data["locations"].items():
        game = data["slot_info"][there][1]
        for loc, value in where.items():
            item, owner, flags = value[:3]
            good = places[loc] in important if game == GAME else loc in QUEST_PRIORITY.values()
            if owner == slot and logic.opens_way(items[item]) and not good:
                out.append(f"our {items[item]} at {places.get(loc, loc)} of player {there}")
            if there == slot and owner != slot and flags & 1 and not good:
                theirs = data["slot_data"][owner]["options"] if data["slot_info"][owner][1] == GAME else {}
                if not theirs.get("key_items_important") or logic.opens_way(items[item]):
                    out.append(f"player {owner}'s item {item} at {places[loc]}")
    return out


def replay(data, asked):
    """(seed, options, number of checks, problems) of the player "Rallen", checked in our own logic."""
    from live.sparkles import randomized_db
    from live.ap_traps import TRAPS
    from randomizer import evolution, fill, fossils, ids, item_doors, logic, options, randomize, settings, warp_layout
    slot = next(s for s, info in data["slot_info"].items() if info[0] == "Rallen")
    seed, opts = data["slot_data"][slot]["seed"], data["slot_data"][slot]["options"]
    first = randomize.enemy_any if opts["cross_family"] else randomize.enemy_variants
    with mock.patch.multiple(evolution, STARTERS=opts["starters"], CODE_FORMS=opts["code_evolutions"], SHUFFLE=opts["evolution_shuffle"]), \
            mock.patch.object(fossils, "SHUFFLE", opts["fossil_shuffle"]), \
            mock.patch.object(randomize, "FEATURES", [first, *randomize.FEATURES[1:]]):
        table = logic.build(randomized_db(seed), {k: v for k, v in opts.items() if k in logic.OPTIONS}, seed)
    items = {n: name for name, n in ids.item_name_to_id().items()}
    places = {n: name for name, n in ids.location_name_to_id().items()}
    found = {places[loc]: items[value[0]] if value[1] == slot else None
             for loc, value in data["locations"][slot].items()}
    kind = {l["name"]: l["kind"] for l in table["locations"]}
    wanted, _ = item_doors.settle({**options.resolve({}), **asked, **{k: options.convert(k, v) for k, v in asked.items() if k.endswith("_colours")}})
    problems = [f"option {k} is {opts.get(k)}, not {wanted[k]}" for k in asked
                if k not in settings.ONLY_ARCHIPELAGO and options.BY_NAME[k].group != "multiworld" and opts.get(k) != wanted[k]]
    traps = [value for where in data["locations"].values() for value in where.values() if value[1] == slot and items[value[0]] in TRAPS]
    if bool(traps) != bool(asked.get("trap_percentage")) or any(value[2] != 0b100 for value in traps):
        problems.append(f"{len(traps)} traps, asked for {asked.get('trap_percentage', 0)}%, or not marked as traps")
    empty, common = table["pool"].count(None), sum(i in logic.MAKE_ROOM for i in table["pool"])
    if len(traps) != round((empty + common) * asked.get("trap_percentage", 0) / 100):
        problems.append(f"{len(traps)} traps for {empty} empty slots and {common} Orange and Pink Minerals")
    ours = [items[value[0]] for where in data["locations"].values() for value in where.values() if value[1] == slot]
    if (most := sum(i in logic.MAKE_ROOM for i in ours)) > common + 0.25 * empty + 5:      # logic.FILLER_MIX: about 14%
        problems.append(f"{most} Orange and Pink Minerals, {common} of them the game's own, for {empty} empty slots")
    doors = {(area, n): behind for area, n, behind in data["slot_data"][slot].get("doors", ())}
    if doors != (warp_layout.layout(seed, opts["warp_shuffle"], warp_layout.early_entry(opts)) if opts["warp_shuffle"] != "off" else {}):
        problems.append("other doors than the randomizer's")
    if set(found) != {l["name"] for l in table["locations"] if l["shuffled"]}:
        problems.append("other checks than the randomizer's")
    elif len(data["slot_info"]) == 1:
        said = fill.playthrough(table, found)[1]
        problems += [p for p in said if p == "goal not reached" or asked.get("accessibility") != "minimal"][:3]
    if opts["key_items_important"]:
        problems += key_item_problems(data, slot, items, places, table)[:3]
    elif not opts["key_items_anywhere"]:
        problems += [f"{item} at {loc}" for loc, item in found.items()
                     if fill.is_key(item) and kind[loc] not in fill.KEY_KINDS]
    return seed, opts, len(found), problems


def one(n, only="", build=False):
    """Generate and check seed n; its number picks the option set and the other players."""
    sets = [s for s in SETS if only in s] if only else SETS
    asked = sets[n % len(sets)]
    players, others = {"a.yaml": yaml("Rallen", GAME, asked)}, ""
    if n % 5 == 4:
        priority = {"priority_locations": list(QUEST_PRIORITY)} if n % 2 else {}
        players["b.yaml"], others = yaml("Quest", "APQuest", priority), " + APQuest" + (" with priority" if priority else "")
    if n % 7 == 6:
        jeena = {"key_items_important": True} if n % 2 else {}
        players["c.yaml"], others = yaml("Jeena", GAME, jeena), others + f" + Spectrobes {jeena or ''}"
    with tempfile.TemporaryDirectory() as folder:
        try:
            data = generate(players, n, Path(folder))
            seed, _, checks, problems = replay(data, asked)
            problems += build_file_problems(data, Path(folder), build)
        except (RuntimeError, SystemExit) as e:
            return False, f"{n} {asked}{others}: {e}"
    return not problems, f"{n} {asked}{others}: seed {seed}, {checks} checks, {'fine' if not problems else problems}"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\nDetails")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--copy-from", type=Path, metavar="FOLDER", help="make the test copy from this Archipelago installation")
    ap.add_argument("--count", type=int, default=len(SETS), help=f"how many seeds (default {len(SETS)})")
    ap.add_argument("--first", type=int, default=0, help="number of the first seed")
    ap.add_argument("--only", metavar="OPTION", help="only the option sets that set this option")
    ap.add_argument("--build", action="store_true", help="also build every player's patch and read each check and door back")
    ap.add_argument("--yaml", type=Path, help="generate with this settings file only and show what came out")
    a = ap.parse_args()
    if a.only and not any(a.only in s for s in SETS):
        ap.error(f"--only: no option set has {a.only}")
    if a.copy_from:
        copy_program(a.copy_from)
    if not (COPY / "ArchipelagoGenerate.exe").exists():
        raise SystemExit("No test copy of Archipelago yet: run this once with --copy-from INSTALL_FOLDER")
    apworld.pack(COPY / "custom_worlds")
    if a.yaml:
        from randomizer import settings
        text = re.sub(r"(?m)^name:.*$", "name: Rallen", a.yaml.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as folder:
            traps = settings.parse(text, a.yaml.name)["options"].get("trap_percentage", 0)
            seed, opts, checks, problems = replay(generate({"a.yaml": text}, a.first, Path(folder)), {"trap_percentage": traps})
        print(f"seed {seed}, {checks} checks, {'fine' if not problems else problems}")
        print("options: " + ", ".join(f"{k}={v}" for k, v in opts.items()))
        sys.exit(bool(problems))
    if not (COPY / "host.yaml").exists():       # written at the first start: not by three at once
        with tempfile.TemporaryDirectory() as folder:
            generate({"a.yaml": yaml("Rallen", GAME, {})}, 0, Path(folder))
    good = 0
    with ProcessPoolExecutor(3) as pool:
        for ok, line in pool.map(partial(one, only=a.only, build=a.build), range(a.first, a.first + a.count)):
            good += ok
            print(line, flush=True)
    print(f"{good} of {a.count} seeds fine")
    sys.exit(good != a.count)


if __name__ == "__main__":
    main()
