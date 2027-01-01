"""Spectrobes: Origins randomizer: builds a Riivolution patch from a seed.

What it does:
  Shuffles the game's enemies, fossils and evolutions (each a feature,
  listed under Details at the top of this file), writes the changed files as a Riivolution patch in output/randomizer/
  with a spoiler log (spoiler.txt), and can start Dolphin on it.

How to run (from the project folder; needs the DB folder unpacked first: python tools/research/unpack.py DB):
  python tools/randomizer/randomize.py                  build with the last seed (saves keep their Spectrobes)
  python tools/randomizer/randomize.py --new-seed       build with a new random seed
  python tools/randomizer/randomize.py --play --cheats  build, then start Dolphin on it with cheats on
  python tools/randomizer/randomize.py --install        copy the patch into Dolphin; then right-click the
                                                        game > Start with Riivolution Patches > "Randomizer"
  python tools/randomizer/randomize.py --wii            build, and make the SD card folder for a real Wii (wii_build.py)
  python tools/randomizer/randomize.py --ap-seed FILE   build a seed made by Archipelago (ap_seed.py)
  The options below explain the rest (seed, save state, test aids).

Notes:
  Same seed = same result. Left out, the last build's seed is used again (output/seed.txt), so a
  save keeps its Spectrobes: saves store each Spectrobe as a creature row, and evolution_shuffle
  puts other species in the adult/evolved rows for every seed. The first build ever picks a random seed.

Details (the features; not printed by --help):
  Each feature is a function that edits the game data and writes lines to the spoiler log.
  enemy_variants - shuffles enemies among variants of the same Krawl family (E005A_1 <-> E005C_1).
                   Cross-family swaps need enemy_any instead (below).
  enemy_any      - (--cross-family) shuffles all normal enemies across families. It moves each
                   enemy's LearnTable row (its attack set) along with it; without that the game
                   crashes in battle, see docs/game/enemy-data.md.
  fossil_shuffle - fossil species trade places in the random dig-spot pools (tools/randomizer/fossils.py),
                   unless --no-fossil-shuffle.
  mineral_shuffle- (--mineral-shuffle) each MIN_xx dig-spot pool gets its own even mix of the 7 colour
                   minerals (tools/randomizer/minerals.py, docs/randomizer/fossils.md). Not in FEATURES: own
                   random stream, so turning it on changes nothing else in a seed.
  passive_skills - (--passive-skills) adults and evolved forms trade built-in skills (passive_skills.py). Own random stream.
  rare_colours   - (--rare-colours PERCENT) now and then a Spectrobe is awakened or evolves in rare colours (rare_colours.py):
                   --disc-colours the second looks on the disc, --shiny-colours new ones (new_colours.py); all, none or names.
  xp_rate        - (--xp-rate PERCENT) fights give more experience (xp_rate.py).
  enemy_level_limit - (--enemy-level-limit N) no enemy more than N levels above the team (enemy_limit.py).
  evolution_shuffle - each child Spectrobe evolves into another line's adult/evolved forms, unless --no-evolution-shuffle
                   (tools/randomizer/evolution.py, docs/randomizer/evolution.md). Also makes the new game's two
                   starting adults different elements (seed_plan.py; --starters original keeps
                   Mayarex + Spikan, --starters evolved gives two evolved forms). The 5 code-only evolved
                   forms (Flamerax & co.) are in its pool unless --no-code-evolutions.
  area_enemies   - (--area-enemies) each area's field fights use other enemy families, at about the
                   same level (tools/randomizer/area_enemies.py, docs/game/enemy-data.md). Not in
                   FEATURES: own random stream, run after them so the spoiler shows the final names.
                   --area-enemy-pool any|same_planet|other_planets: which families an area may
                   get; --area-enemy-mix: each spawn picks its own family.
  story_enemies  - (--story-enemies) the same for story, liberation and quest fights, except bosses,
                   big enemies, special copies and the tutorial. Own random stream; uses the same
                   pool and mix options. Not in FEATURES: run after them, for the final names.
  game fixes     - always on, no randomness: the bah_kazan_b Dark Crystal jam, High Meadow's
                   Light Bridge that couldn't be seen, and Life, Attack and Guard Minerals that turned into
                   one another when left on the Incubator room's floor (tools/randomizer/fixes.py).
  mineral stack  - always on, no randomness: a Spectrobe eats all minerals of a kind at once (mineral_stack.py).
  missable checks- always on: Neal's two Purple Mineral gifts stay offered after their chapter
                   (tools/randomizer/missables.py). --neal-once: the Doldogo one once in chapter 5 too.
                   The two Rice Ball gifts become checks (tutorial item + its box; tavern first talk,
                   key 21); --rice-test gives them test items.
  done flags     - always on, no randomness: memo fossil spots and monuments set a key of their own
                   so a client can see them done (tools/randomizer/doneflags.py, docs/archipelago/archipelago.md).
  dig-spot flags - always on, no randomness: script keys 288-2847 work, saved in the dead Wi-Fi
                   rankings, one per dig spot later (tools/randomizer/digflags.py, docs/archipelago/archipelago.md).
  card-code skins- always on: where evolution_shuffle gave a card-colour code a species without
                   card colours, the code gives normal colours (cardcodes.sync_skins). The codes
                   themselves are never shuffled (docs/game/card-codes.md).
  randomizer text- always on, no randomness: RANDOMIZER on the loading, title and save-list screens
  live Cosmokey  - always on, no randomness: a Stone Marker opens as soon as the Cosmokey arrives,
                   without reloading the area (tools/randomizer/livekeys.py, docs/game/live-key-checks.md).
  key item tracker - always on, no randomness: a 7th pause-menu row, "Key Items", opens a panel of
                   key-item icons, owned bright, missing dim, with the passes of zone_blockers /
                   area_locks and the battle_slots and search_slots items when on (tools/randomizer/tracker.py, docs/game/menus.md).
  coordinate_items - (on unless --no-coordinate-items) planet coordinates are inventory items; a
                   planet joins the ship's menu once you own them (tools/randomizer/coordinates.py).
  sparkle_hint   - (--sparkle-hint) deposits and random dig spots: needed items sparkle red, useful ones turquoise
                   (tools/randomizer/sparkle_hint.py, docs/randomizer/fossils.md). No randomness.
  skip_tutorials - (--skip-tutorials) no help pages, battle lessons or Lab lessons
                   (tools/randomizer/skip_tutorials.py, docs/randomizer/skip-tutorials.md). No randomness.
  start screens  - always skipped, no randomness: the game starts at the title, without the Wii Remote
                   warning and the logos (tools/randomizer/skip_boot.py, docs/game/menus.md).
  HOME menu      - its Reset does nothing, always, no randomness (home_menu.py, docs/game/menus.md).
  evolving lesson - only starts with an Expansion Cube, always, no randomness (evolve_lesson.py).
  zone_blockers  - (--zone-blockers) four side doors open only with a new key
                   item (Doldogo Pass, Village Pass) once their planet's story is over (zone_blockers.py).
  area_locks     - (--area-locks) the Dawn Bridge and Master's Cave each need a new key item
                   (Bridge, Cave Pass) (area_locks.py).
  battle_slots   - (--battle-slots) battle team slots 3-6 each need one more Battle Team Slot item (team_slots.py).
  warp_shuffle   - (--warp-shuffle within_planet|across_planets) the load zones between areas lead to
                   other areas (warp_shuffle.py, docs/randomizer/warp-shuffle.md). Turns off story_exit_items,
                   zone_blockers and area_locks. Not in FEATURES: own random stream. With it, one of
                   --early-entry-one-chapter and --early-entry-no-limit opens areas before their story step.

Adding a feature:
  write a function(db, rng, log) and add it to FEATURES.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import json
import os
import random
import shutil
import subprocess

from randomizer.area_enemies import area_enemies, story_enemies
from randomizer.coordinates import coordinate_items
from randomizer.evolve_lesson import evolve_lesson_needs_cube
from randomizer.zone_blockers import zone_blockers
from randomizer.area_locks import area_locks
from randomizer import ap_seed, cardcodes, item_doors
from randomizer import tracker, warp_shuffle
from randomizer.enemy_limit import enemy_level_limit
from randomizer.passive_skills import passive_skills
from randomizer import new_colours
from randomizer.rare_colours import actors, rare_colours, usual_if_missing
from randomizer.xp_rate import xp_rate
from randomizer.digflags import dig_flag_keys
from randomizer.doneflags import add_done_flags
from randomizer import fossil_pictures
from randomizer.fixes import game_fixes
from randomizer.mineral_stack import stack_minerals
from randomizer.livekeys import live_cosmokey
from randomizer.missables import missable_checks
from randomizer.placed_items import fill_options, place_items
from randomizer.randomizer_text import randomizer_text
from randomizer.received_items import receive_items
from randomizer.retry_keep import keep_items
from randomizer.seed_mark import mark_build
from randomizer.skip_boot import skip_boot_screens
from randomizer.home_menu import safe_reset
from randomizer.skip_tutorials import skip_tutorials
from randomizer import names, options, progress, settings
from randomizer.gamedata import MEMORY_PATCHES, OUT_FILES, PACKED, PROJECT, USER_DIR, ActorTable, LxmfDatabase, dolphin_exe, dolphin_user_dir, learn_rows, load_config, no_dolphin, own_dlls
from randomizer.story_exits import story_exit_items
from randomizer.team_slots import battle_slots, search_slots
from randomizer.fossils import fossil_shuffle
from randomizer.minerals import mineral_shuffle
from randomizer.keyboard_moves import keyboard_moves
from randomizer import wii_build
from randomizer.testing import RICE_TEST, make_menu_test, make_warp, no_enemies, sparkle_test, stage_number
from randomizer import evolution, fossils
from randomizer.evolution import evolution_shuffle

OUT = USER_DIR / "output" / "randomizer"
SEED_FILE = USER_DIR / "output" / "seed.txt"   # the last build's seed, reused when --seed is left out
PATCH = "spectrobes-randomizer-seed"   # folder inside Load/Riivolution


def enemy_variants(db, rng, log):
    """Shuffle whole ActorTable entries within each enemy family, keeping each slot's ID."""
    actors = ActorTable(db.table("ActorTable"))
    originals = {i: bytes(actors.entry(i)) for i in range(actors.count)}
    for family, slots in sorted(actors.enemy_families().items()):
        donors = slots[:]
        rng.shuffle(donors)
        for slot, donor in zip(slots, donors):
            new = bytearray(originals[donor])
            new[16:20] = originals[slot][16:20]   # keep the slot's own actor ID
            actors.entry(slot)[:] = new
            if slot != donor:
                log.append(f"{actors_name(originals[slot])} -> {actors_name(originals[donor])}")


# Names main.dol refers to directly (strings next to the boss names); left in place to be safe.
FIXED = {"E018A_1", "E019_1", "E020_1", "E022_1"}


def enemy_any(db, rng, log):
    """Shuffle whole ActorTable entries across all normal enemies, with their attack sets."""
    actors = ActorTable(db.table("ActorTable"))
    learn = db.table("LearnTable")
    learn_of = learn_rows(db)
    slots = [s for ss in actors.enemy_families().values() for s in ss
             if actors.name(s) not in FIXED]
    originals = {i: bytes(actors.entry(i)) for i in slots}
    old_learn = {i: bytes(learn[0x20 + learn_of[i] * 8:0x28 + learn_of[i] * 8]) for i in slots}
    donors = slots[:]
    rng.shuffle(donors)
    for slot, donor in zip(slots, donors):
        actors.entry(slot)[:] = originals[donor]
        o = 0x20 + learn_of[slot] * 8
        learn[o:o + 8] = old_learn[donor]
        if slot != donor:
            log.append(f"{actors_name(originals[slot])} -> {actors_name(originals[donor])}")


def actors_name(entry_bytes):
    """An ActorTable entry's name (its first 16 bytes, up to the first zero)."""
    return entry_bytes[:16].split(b"\0")[0].decode()


FEATURES = [enemy_variants, fossil_shuffle, evolution_shuffle]

XML = f"""<wiidisc version="1">
  <id game="RXXE" />
  <options>
    <section name="Spectrobes Randomizer">
      <option name="Randomizer">
        <choice name="Enabled"><patch id="randomizer" /></choice>
      </option>
    </section>
  </options>
  <patch id="randomizer" root="/{PATCH}">
    <folder external="DATA" disc="/DATA" create="NEW_FILES" recursive="true" />
MEMORY_LINES  </patch>
</wiidisc>
"""


# Bump when a change makes old seeds give different results (it is in the spoiler log).
VERSION = "0.2.0"


BUILT_FROM = "built_from.txt"


def code_version():
    """The exact code a build came from: git commit, plus "+changes" if files were edited since.
    The packed .exe has no git: build_exe.py put this same text in a file inside it."""
    if PACKED:
        return (PROJECT / BUILT_FROM).read_text(encoding="utf-8")
    try:
        run = lambda *a: subprocess.run(["git", *a], cwd=PROJECT, capture_output=True, text=True).stdout.strip()
        commit = run("rev-parse", "--short", "HEAD")
        return (commit + ("+changes" if run("status", "--porcelain", "--", "tools") else "")) or "unknown commit"
    except OSError:
        return "unknown commit (git not found)"


def build(seed, with_area_enemies=False, neal_once=False, opts=None, ap=None, rolled=None):
    """Run every feature with this seed and write the patch and spoiler log to output/randomizer/.
    with_area_enemies: also run area_enemies (--area-enemies), with opts' area_enemy_pool and
    area_enemy_mix; neal_once: --neal-once.
    opts: the options (options.py) to list in the spoiler log, so the seed can be built again.
    ap: an Archipelago seed (ap_seed.read()): its placement and doors instead of our own.
    rolled: {option: Weighted} of the options in opts that were rolled from weights, for the spoiler log."""
    progress.stage("shuffle")
    rng = random.Random(seed)
    db = LxmfDatabase()
    spoiler = [f"Spectrobes: Origins randomizer {VERSION} ({code_version()}), seed {seed}",
               "The same seed gives the same result only with the same randomizer version.",
               "Options: " + ", ".join(f"{k}={v}" for k, v in sorted((opts or {}).items())), ""]
    if rolled:
        spoiler[-1:] = ["Rolled from the settings' weights with this seed:"] + rolled_lines(opts, rolled) + [""]
    if ap:
        spoiler[-1:] = ap_seed.summary(ap) + ["The seed, options, doors and items come from its build file (--ap-seed).", ""]
    for feature in FEATURES:
        log = []
        feature(db, rng, log)
        spoiler += [f"== {feature.__name__} ({len(log)} changes)"] + log + [""]
    if with_area_enemies:   # own rng, after the ActorTable shuffles: the spoiler shows final names
        log = []
        area_enemies(db, random.Random(f"{seed}-area-enemies"), log,
                     (opts or {}).get("area_enemy_pool") or "any", bool((opts or {}).get("area_enemy_mix")))
        spoiler += [f"== area_enemies ({len(log)} field fight scripts; old -> new, base levels)"] + log + [""]
    if (opts or {}).get("story_enemies"):   # own rng; keeps what the features above did to these scripts
        log = []
        story_enemies(db, random.Random(f"{seed}-story-enemies"), log,
                      opts.get("area_enemy_pool") or "any", bool(opts.get("area_enemy_mix")))
        spoiler += [f"== story_enemies ({len(log)} story, liberation and quest fight scripts; "
                    "old -> new, base levels)"] + log + [""]
    elif (opts or {}).get("cross_family"):  # it can put enemies that get lost behind walls into these fights
        log = []
        story_enemies(db, random.Random(f"{seed}-story-enemies"), log, only_strays=True)
        spoiler += [f"== story fights without the enemies that stay behind walls ({len(log)} scripts; "
                    "old -> new, base levels)"] + log + [""]
    if (opts or {}).get("mineral_shuffle"):   # own rng: the rest of the seed stays the same
        log = []
        mineral_shuffle(db, random.Random(f"{seed}-minerals"), log)
        spoiler += [f"== mineral_shuffle ({len(log)} lines)"] + log + [""]
    if (opts or {}).get("passive_skills"):    # after evolution_shuffle: it goes by the rows the Spectrobes are in now
        log = []
        passive_skills(db, random.Random(f"{seed}-passive-skills"), log)
        spoiler += [f"== passive_skills ({len(log)} Spectrobes; its own skill -> what it gets)"] + log + [""]
    log = []      # these three change the running game only; no randomness in the build
    shiny = set()
    if (opts or {}).get("rare_colours"):
        shiny, disc = (actors(db, o, opts.get(o, options.BY_NAME[o].default)) for o in ("shiny_colours", "disc_colours"))
        if shiny or disc:
            rare_colours(db, opts["rare_colours"], shiny, disc, log)
    if (opts or {}).get("xp_rate", 100) != 100:
        xp_rate(opts["xp_rate"], log)
    if (opts or {}).get("enemy_level_limit"):
        enemy_level_limit(opts["enemy_level_limit"], log)
    if log:
        spoiler += ["== levels and colours"] + log + [""]
    warp_mode = (opts or {}).get("warp_shuffle") or "off"
    if warp_mode != "off":      # own rng; before the fixes and items, which add to the scripts it changes
        log = []
        doors = ap and ap["doors"]
        early = warp_shuffle.early_entry(opts)
        warp_shuffle.warp_shuffle(db, seed, warp_mode, log, doors, early)
        moved = len(warp_shuffle.changed(doors or warp_shuffle.layout(seed, warp_mode, early)))
        entered = {None: "", "one_chapter": ", areas early (one chapter)", "no_limit": ", areas early (no limit)"}[early]
        spoiler += [f"== warp_shuffle, {warp_mode}{entered} ({moved} of {len(log)} doors changed; "
                    "each way back leads to the door you came through)"] + log + [""]
    log = []
    game_fixes(log)   # always on, no randomness
    stack_minerals(log)     # the same
    spoiler += [f"== game fixes ({len(log)})"] + log + [""]
    log = []
    skip_boot_screens(log)   # always on, no randomness
    spoiler += ["== start screens skipped"] + log + [""]
    log = []
    safe_reset(log)   # always on, no randomness
    spoiler += ["== HOME menu"] + log + [""]
    log = []
    evolve_lesson_needs_cube(log)   # always on, no randomness
    spoiler += ["== evolving lesson"] + log + [""]
    if (opts or {}).get("skip_tutorials"):      # no randomness
        log = []
        skip_tutorials(log)
        spoiler += ["== tutorials skipped"] + log + [""]
    log = []
    missable_checks(log, neal_once, **(RICE_TEST if (opts or {}).get("rice_test") else {}))   # always on
    spoiler += [f"== missable checks made permanent ({len(log)})"] + log + [""]
    log = []
    live_cosmokey(db, None, log)   # always on, no randomness; before done flags, as tested in game
    spoiler += [f"== live Cosmokey ({len(log)} Stone Markers)"] + log + [""]
    log = []      # the item fill: patched checks give their placed items (placed_items.py; after
                  # live Cosmokey, the missable checks and coordinate_items, whose scripts it changes)
    progress.stage("items")
    fill_opts = {"coordinate_items": coordinate_items in FEATURES, **(opts or {})}
    kept = []
    fill_lines, fill_json = place_items(db, fill_opts, seed, log, kept, ap)
    if (opts or {}).get("sparkle_test"):
        sparkle_test(log)
    if fill_json:
        spoiler += [f"== placed items ({len(log)} checks patched; kinds not patched yet keep "
                    "their vanilla items)"] + log + [""] + fill_lines + [""]
    log = []
    add_done_flags(log)   # always on, no randomness
    spoiler += [f"== done flags ({len(log)}): enableKey(key) when the location is done"] + log + [""]
    log = []
    dig_flag_keys(log)   # always on, no randomness: keys 288+ for the dig spots
    spoiler += ["== dig-spot flag keys"] + log + [""]
    if ap:
        log = []
        mark_build(ap, log)
        receive_items(log)      # after the placed items: it keeps their item boxes' hook working
        spoiler += ["== Archipelago client"] + log + [""]
    if kept:
        log = []
        keep_items(kept, log)   # after the done flags: it repeats each placed item's gives and flag for the backup
        spoiler += ["== kept after Retry"] + log + [""]

    # always on, no randomness: the pause menu's Key Items panel, with the passes of the door features in
    # this build (tracker.PASSES), on the us.arc another feature already changed, if any (--menu-test)
    progress.stage("pictures")
    passes = [o for o, f in (("zone_blockers", zone_blockers), ("area_locks", area_locks), ("battle_slots", battle_slots), ("search_slots", search_slots)) if f in FEATURES]
    if passes:
        log = []
        tracker.box_pictures(db, passes, log)   # after everything that looks a Lost Memo up by its internal name
        spoiler += ["== pictures of the passes"] + log + [""]
    log = []
    fossil_pictures.install(db, log)    # always on; after everything that looks an item up by its internal name
    spoiler += ["== item box pictures"] + log + [""]
    progress.stage("menu")
    log = []
    randomizer_text(log)   # always on, no randomness
    spoiler += ["== randomizer text on the start and loading screens"] + log + [""]
    OUT_FILES[tracker.ARC] = tracker.build_arc(OUT_FILES.get(tracker.ARC), passes)
    MEMORY_PATCHES.update(tracker.patches(passes))
    spoiler += ["== key item tracker", f"Pause menu > Key Items: {len(tracker.items(passes))} items", ""]
    cardcodes.sync_skins(db)   # after evolution_shuffle: give normal colours where CardTable says so
    usual_if_missing(db, shiny)     # always on: a save with colours that this build doesn't have shows the usual ones
    if shiny:
        progress.stage("colours")
        for name in progress.part(0, 1, sorted(shiny)):
            OUT_FILES.update(new_colours.files(name))
        OUT_FILES.update(new_colours.lab_archive(shiny))

    progress.stage("files")
    if OUT.exists():
        shutil.rmtree(OUT)
    db_out = OUT / PATCH / "DATA" / "DB"
    db_out.mkdir(parents=True)
    (db_out / "DB.LXMF").write_bytes(db.data)
    for rel, data in OUT_FILES.items():   # other files features changed (e.g. STAGE/Hit/*.HIT)
        (OUT / PATCH / "DATA" / rel).parent.mkdir(parents=True, exist_ok=True)
        (OUT / PATCH / "DATA" / rel).write_bytes(data)
    (OUT / "riivolution").mkdir()
    (OUT / "riivolution" / f"{PATCH}.xml").write_text(
        XML.replace("NEW_FILES", "true" if shiny else "false").replace("MEMORY_LINES", memory_lines(MEMORY_PATCHES)),
        encoding="utf-8")
    (OUT / "spoiler.txt").write_text(names.readable("\n".join(spoiler)), encoding="utf-8")
    if fill_json:
        if ap:      # so the Tracker tab knows this seed's own game and saves (seed_mark.py)
            fill_json["ap_build"] = ap["mark"].hex()
        (OUT / "fill.json").write_text(json.dumps(fill_json, indent=1), encoding="utf-8")
    print(f"Seed {seed}: {db.changed_bytes()} bytes changed in DB.LXMF")
    print(f"Patch in {OUT}, spoiler log in {OUT / 'spoiler.txt'}")


def rolled_lines(opts, rolled):
    """"  area_enemies = true   (from: true 50, false 50)" for each option that was rolled."""
    return [f"  {name} = {str(opts[name]).lower() if isinstance(opts[name], bool) else opts[name]}   (from: {spec})"
            for name, spec in rolled.items()]


def pick_seed(seed=None, new=False, ap=False):
    """The seed to build: --seed if given, a random one with --new-seed (or on the first build),
    else the last build's seed again. Warns when it changes, because saves store Spectrobes by
    creature row, so a save's adult/evolved Spectrobes become other species under another seed.
    ap: an Archipelago seed, without the warning: its number can't be chosen, and its client refuses other seeds' saves."""
    last = int(SEED_FILE.read_text()) if SEED_FILE.exists() else None
    if seed is None:
        seed = random.randrange(1_000_000) if new or last is None else last
        if seed == last:
            print(f"Using the last seed again: {seed} (--seed N or --new-seed for another)")
    if last is not None and seed != last and not ap:
        print(f"WARNING: seed changed from {last} to {seed}. Saves made with seed {last} will show "
              "other adult and evolved Spectrobes (saves store them by creature row). "
              f"Use --seed {last} to keep them.")
    SEED_FILE.parent.mkdir(parents=True, exist_ok=True)
    SEED_FILE.write_text(str(seed))
    return seed


def memory_lines(patches):
    """Riivolution <memory> lines for {RAM address: bytes}, in the order of their addresses."""
    at = sorted(patches)
    for a, b in zip(at, at[1:]):
        if a + len(patches[a]) > b:              # the second would win, whatever order the features ran in
            raise SystemExit(f"two memory patches overlap: 0x{a:08X} ({len(patches[a])} bytes) and 0x{b:08X}")
    return "".join(f'    <memory offset="0x{a:08X}" value="{v.hex().upper()}" />\n'
                   for a, v in sorted(patches.items()))


def write_mod_descriptor(card=None, choice=1):
    """Write a Dolphin "game mod descriptor": a .json that boots the game with this patch applied.
    card: a Wii build's (folder, .xml), so that Dolphin starts what a Wii would; choice: which one of its list."""
    cfg = load_config(need=("game_file", "dolphin_tool"))
    desc = {
        "type": "dolphin-game-mod-descriptor",
        "version": 1,
        "base-file": cfg["game_file"],
        "display-name": "Spectrobes: Origins (Randomizer)",
        "riivolution": {"patches": [{
            "xml": str(card[1] if card else OUT / "riivolution" / f"{PATCH}.xml"),
            "root": str(card[0] if card else OUT),
            "options": [{"section-name": "Spectrobes Randomizer", "option-name": name, "choice": number}
                        for name, number in ((("Randomizer", choice), ("Save on the SD card", 1)) if card else (("Randomizer", 1),))],
        }]},
    }
    path = OUT / "randomizer.json"
    path.write_text(json.dumps(desc, indent=2), encoding="utf-8")
    return path, dolphin_exe(cfg["dolphin_tool"])


def need_dolphin():
    """Stop with a plain message if the Dolphin.exe to start isn't there."""
    tool = load_config(need=("dolphin_tool",))["dolphin_tool"]
    if not dolphin_exe(tool).is_file():
        raise SystemExit(no_dolphin(tool))


def play(state=None, cheats=False, wii=()):
    """Start Dolphin on the randomized game (no install needed), optionally at a save state slot. wii: write_mod_descriptor()'s arguments."""
    path, dolphin = write_mod_descriptor(*wii)
    cmd = [str(dolphin), "-e", str(path)]
    if cheats:  # turn Dolphin's cheats on for this run only (codes: tools/live/cheats.py --install)
        cmd += ["-C", "Dolphin.Core.EnableCheats=True"]
    if state:
        save = dolphin_user_dir() / "StateSaves" / f"RXXE4Q.s{state:02d}"
        if not save.exists():
            raise SystemExit(f"No save state in slot {state}: {save}")
        cmd += ["-s", str(save)]
    with own_dlls():
        subprocess.Popen(cmd)
    print(f"Started {dolphin.name} with {path.name}" + (f" at save state {state}" if state else ""))


def install():
    """Copy the built patch into Dolphin's Load/Riivolution folder."""
    load_dir = dolphin_user_dir() / "Load" / "Riivolution"
    shutil.rmtree(load_dir / PATCH, ignore_errors=True)
    shutil.copytree(OUT / PATCH, load_dir / PATCH)
    (load_dir / "riivolution").mkdir(parents=True, exist_ok=True)
    shutil.copy2(OUT / "riivolution" / f"{PATCH}.xml", load_dir / "riivolution")
    print(f"Installed into {load_dir}")


def uninstall():
    """Remove the randomizer patch from Dolphin's Load/Riivolution folder."""
    load_dir = dolphin_user_dir() / "Load" / "Riivolution"
    shutil.rmtree(load_dir / PATCH, ignore_errors=True)
    xml = load_dir / "riivolution" / f"{PATCH}.xml"
    if xml.exists():
        xml.unlink()
    print("Removed the randomizer patch from Dolphin")


def parse_args(argv=None):
    """Command-line flags: the actions below, plus one per option in options.py."""
    ap = argparse.ArgumentParser(description=__doc__.split("\nDetails")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--settings", metavar="FILE", help="read options from a settings file (.yaml, tools/randomizer/settings.py); "
                                                     "flags given here win over it")
    ap.add_argument("--ap-seed", metavar="FILE", help="build an Archipelago seed from its .apspectrobes file (ap_seed.py): "
                                                     "seed, options and items come from the file")
    ap.add_argument("--save-settings", metavar="FILE", help="write this build's options and seed to a settings file (weights stay weights: "
                                                           "the same seed rolls the same values again)")
    ap.add_argument("--new-seed", action="store_true", help="pick a new random seed (saves made with the old one get other adult/evolved Spectrobes)")
    ap.add_argument("--install", action="store_true", help="copy the patch into Dolphin's Load/Riivolution folder")
    ap.add_argument("--uninstall", action="store_true", help="remove it from Dolphin")
    ap.add_argument("--play", action="store_true", help="start Dolphin on the randomized game")
    ap.add_argument("--wii", action="store_true", help="also make the SD card folder for a real Wii, with the keyboard keys off (wii_build.py); "
                                                       "--play then starts that one in Dolphin")
    ap.add_argument("--wii-choice", type=int, default=1, choices=range(1, len(wii_build.CHOICES) + 1),
                    help="with --wii and Dolphin: which entry of the Riivolution channel's list to start (1 = the whole randomizer)")
    options.add_arguments(ap)
    a = vars(ap.parse_args(argv))
    actions = {k: a.pop(k) for k in ("settings", "save_settings", "new_seed", "install", "uninstall", "play", "ap_seed", "wii", "wii_choice")}
    from_file = settings.read(actions["settings"]) if actions["settings"] else {}
    if actions["ap_seed"]:
        if actions["wii"]:
            ap_seed.stop("--wii is for solo games: an Archipelago game needs its client beside Dolphin")
        if actions["new_seed"] or actions["save_settings"]:
            ap_seed.stop("the seed file sets seed and options, so --new-seed and --save-settings don't go with --ap-seed")
        actions["ap_seed"] = ap_seed.read(actions["ap_seed"])
        return ap_seed.build_options(actions["ap_seed"], {**from_file, **a}), actions
    return options.resolve(a, from_file), actions


def run(opts, new_seed=False, install_it=False, play_it=False, ap=None, wii=False, wii_choice=1):
    """One build with these options (options.resolve()); the command line and the window call this.
    Sets the switches for this build only and puts them back after, so the window can build again.
    ap: an Archipelago seed (ap_seed.read()), with opts from ap_seed.build_options().
    wii: also the SD card folder for a real Wii (wii_build.py); wii_choice: which of its choices Dolphin starts."""
    opts = options.resolve(opts)   # options left out (e.g. not shown in the window) get their defaults
    if wii and ap:
        raise SystemExit("A game for a real Wii can't be an Archipelago one")
    if wii:
        opts["keyboard_moves"] = False      # they need the window on the PC
        if opts["rare_colours"] and opts["shiny_colours"] != "none":
            opts["shiny_colours"] = "none"
            print("shiny_colours is off in this build: nobody has tried its new files on a real Wii yet")
    if play_it or opts.get("state"):
        need_dolphin()      # before the build, not after it
    seed = pick_seed(opts.get("seed"), new_seed, ap is not None)
    opts, rolled = options.roll(opts, seed)     # after the seed is known, before anything looks at an option
    if rolled:
        print("\n".join(["Rolled from the settings' weights:"] + rolled_lines(opts, rolled)))
    opts, dropped = warp_shuffle.settle(opts)
    if dropped:
        print("\n".join(f"{name} is off in this build: {warp_shuffle.why_off(name)}" for name in dropped))
    fits, keys = fill_options(opts)
    if opts["key_items_important"] and not keys["key_items_important"]:
        print("key_items_important is off in this build: it needs gifts as checks")
    opts.update(keys)
    for name in warp_shuffle.CONFLICTS:     # a door option the fill can't place items for: no locked doors either
        if opts.get(name) and not fits[name]:
            opts[name] = False
            print(f"{name} is off in this build: the checks that are on can't hold its items")
    for name, why in item_doors.settle(opts)[1].items():        # battle team slots, card-code items: no room
        if name in item_doors.NEW_ITEMS:
            opts[name] = False
            print(f"{name} is off in this build: {why}")
    features = list(FEATURES)
    code_forms, starters = evolution.CODE_FORMS, evolution.STARTERS
    shuffles = evolution.SHUFFLE, fossils.SHUFFLE
    try:
        if opts.get("no_enemies"):
            FEATURES.append(no_enemies)
        if opts.get("coordinate_items"):
            FEATURES.append(coordinate_items)   # no randomness: the shared rng is not touched
        if opts.get("zone_blockers"):
            FEATURES.append(zone_blockers)   # no randomness: the shared rng is not touched
        if opts.get("area_locks"):
            FEATURES.append(area_locks)      # no randomness either
        if opts.get("battle_slots"):
            FEATURES.append(battle_slots)    # no randomness either
        if opts.get("search_slots"):
            FEATURES.append(search_slots)    # nor here; after battle_slots, whose lock it keeps
        if opts.get("warp"):
            stage, _, ent = opts["warp"].partition(":")
            FEATURES.append(make_warp(stage_number(stage), int(ent or 0), opts.get("warp_from") or "01Wiitera"))
        if opts.get("menu_test"):
            FEATURES.append(make_menu_test())
        if opts.get("keyboard_moves"):
            FEATURES.append(keyboard_moves)    # no randomness
        if opts.get("story_exit_items"):
            FEATURES.append(story_exit_items)
        evolution.CODE_FORMS = opts.get("code_evolutions", True)
        evolution.STARTERS = opts.get("starters", "random")
        evolution.SHUFFLE = opts.get("evolution_shuffle", True)
        fossils.SHUFFLE = opts.get("fossil_shuffle", True)
        if opts.get("cross_family"):
            FEATURES[FEATURES.index(enemy_variants)] = enemy_any
        OUT_FILES.clear()           # left over from an earlier build in the same program
        MEMORY_PATCHES.clear()
        build(seed, opts.get("area_enemies"), opts.get("neal_once"), dict(opts, seed=seed), ap, rolled)
        if ap:
            print("\n".join(ap_seed.summary(ap)))
        card = wii_build.write(OUT, PATCH, seed, MEMORY_PATCHES, memory_lines) if wii else None
        if card:
            print(f"For a real Wii: copy what is in {card[0]} to the top of the SD card")
        write_mod_descriptor(card, wii_choice)
        if install_it:
            install()
        if play_it or opts.get("state"):
            play(opts.get("state"), opts.get("cheats"), (card, wii_choice))
        return seed
    finally:
        FEATURES[:] = features
        evolution.CODE_FORMS, evolution.STARTERS = code_forms, starters
        evolution.SHUFFLE, fossils.SHUFFLE = shuffles


def main(argv=None):
    opts, actions = parse_args(argv)
    if actions["uninstall"]:
        uninstall()
        return
    seed = run(opts, actions["new_seed"], actions["install"], actions["play"], actions["ap_seed"],
               actions["wii"], actions["wii_choice"])
    if actions["save_settings"]:
        settings.write(actions["save_settings"], dict(opts, seed=seed))
        print(f"Settings written to {actions['save_settings']}")


if __name__ == "__main__":
    main()
