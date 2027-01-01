"""Every randomizer option in one list: randomize.py's flags, the settings window and settings files read it.

What it does:
  Lists each option once: its name (the key in a settings file, Archipelago style), kind,
  default, a label and a line of help, its group, and the command-line flag randomize.py makes
  from it. A "choice" option also lists its values (choices); the first is usually the default. Run on its own, it prints the table.

How to run (from the project folder):
  python tools/randomizer/options.py        every option: name, group, default, flag, help

Notes:
  Adding an option: add an Option below; randomize.py, the window (tools/randomizer/window.py)
  and settings files (tools/randomizer/settings.py) pick it up. Then make the build use it
  (randomize.py run()). Names never change once released: settings files use them.
  Kinds: bool (tick box), picks (a tick per name in a list: choices=names; the value is "all", "none" or "Leo, Ryza"), int, range (a slider: low=, high=, as Archipelago's Range), text, choice (a drop-down: choices=(value, ...) or
  ((value, label), ...); the value goes in settings files and flags, the label in the window).
  Groups: "game" (player options), "checks" (which places are checks and how the fill places
  items; a new check kind is used=False until it gives its placed items, placed_items.PATCHED),
  "test" (test aids; window=False keeps one off the window).
  Weights: a settings file or the window can give an option a Weighted (values with weights) instead
  of one value. resolve() keeps it; roll(opts, seed) picks its value once the build knows the seed.
  Library: OPTIONS, BY_NAME, add_arguments(parser), resolve(given, from_file), defaults(),
  label_of / value_of (choice value <-> window label), file_value / weighted (check them), roll.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import math
import random
import re
from dataclasses import dataclass

from randomizer import item_doors


@dataclass(frozen=True)
class Option:
    name: str          # settings-file key and argparse dest; never renamed once released
    kind: str          # "bool", "int" (None allowed: "not set"), "range" (whole number low-high), "text", "choice" (one of choices) or "picks" (any of choices)
    default: object
    label: str         # short text for the window
    help: str          # one line: what it does
    group: str         # "game", "checks", "multiworld" (Archipelago games only: the build ignores it) or "test"
    flag: str = ""     # command-line flag; "" = made from the name ("--no-NAME" for a bool on by default; both forms always work)
    window: bool = True    # shown in the window
    used: bool = True      # randomize.py's build uses it (False: listed for later, not offered yet)
    low: int = 0           # kind "range": smallest and largest value
    high: int = 0
    choices: tuple = ()    # kind "choice": values, or (value, label) pairs; the value goes in settings files, the label in the window

    @property
    def values(self):
        """A choice option's values (choices may be plain values or (value, label) pairs)."""
        return [c if isinstance(c, str) else c[0] for c in self.choices]

    @property
    def labels(self):
        """{value: window label}; a plain value is its own label."""
        return {c: c for c in self.choices if isinstance(c, str)} | dict(c for c in self.choices if not isinstance(c, str))

    @property
    def cli(self):
        if self.flag:
            return self.flag
        dashed = self.name.replace("_", "-")
        return f"--no-{dashed}" if self.kind == "bool" and self.default else f"--{dashed}"


# The Spectrobes that can get shiny colours (new_colours.SPECIES, in its order: child, adult, evolved of each line, then the
# five that only a card code gives), and those with a second look on the disc (rare_colours.DISC_ENDINGS). Tests check both.
SHINY = tuple("""
    Tekka Tekkadon Tekkadorax  Zen Gazen Totsuzen  Hiko Hikodrake Hikolossa  Torga Torgazar Torgallup  Zaza Zazane Zazanero
    Leo Leopuba Leozar  Zeni Zenigor Zenipyra  Ukabi Ukalos Ukazeer  Ryza Rygazelle Rydrake  Paga Pagani Pagadori
    Shakin Shakor Shakablad  Tamazoa Tiazoa Gokazoa  Zuwa Zuwaja Zuwakrid  Dongu Rapagu Daidongu  Spiko Spikan Spikanor
    Pepe Pepeza Pepethraz  Sabo Sabogar Saboquill  Hananomi Piximi Florami  Dongor Dongora Dongiga
    Shimainu Shimanoto Shimadoros  Mayar Mayarex Mayazerra  Tobasu Ketobasu Butobasu  Gorz Gorgan Gorberus
    Zappi Zappira Zappizor  Totemo Totemoon Totegarda  Zora Bazora Yagizora  Aoi Aoba Aobasar
    Flamerax Mizusar Bombzar Scarazook Optoger""".split())
DISC_COLOURS = tuple("""
    Tekkadorax  Hikolossa  Leo Leopuba Leozar  Ryza Rygazelle Rydrake  Shakablad  Zuwakrid  Daidongu  Spikanor
    Florami  Shimadoros  Butobasu  Gorberus  Zappizor  Totegarda  Yagizora""".split())
FORMS = ("Child", "Adult", "Evolved")
CARD_ONLY = 5       # the last ones of SHINY: a line each, with only an evolved form


def line_and_form(name):
    """(the number of its line in the game's files, 0 child / 1 adult / 2 evolved) of a name in SHINY."""
    at, lines = SHINY.index(name), (len(SHINY) - CARD_ONLY) // len(FORMS)
    return divmod(at, len(FORMS)) if at < lines * len(FORMS) else (at - lines * (len(FORMS) - 1), 2)

OPTIONS = [
    # ---- game: player options ----
    Option("seed", "int", None, "Seed",
           "same seed = same result; empty = the last build's seed, so saves keep their Spectrobes", "game"),
    Option("cross_family", "bool", False, "Enemies across families",
           "shuffle enemies across Krawl families (enemy_any)", "game"),
    Option("area_enemies", "bool", True, "Other enemies in each area",
           "each area's field fights use other enemy families at about the same level", "game"),
    Option("area_enemy_pool", "choice", "same_planet", "Where an area's new enemies come from",
           "with area_enemies or story_enemies: any family; same planet: only families found in that planet's field "
           "fights; other planets: only families never found there", "game",
           choices=(("any", "Anywhere"), ("same_planet", "Same planet"), ("other_planets", "Other planets"))),
    Option("area_enemy_mix", "bool", True, "Mix enemies within an area",
           "with area_enemies or story_enemies: each spawn picks its own family, so one fight can have more kinds", "game"),
    Option("story_enemies", "bool", False, "Other enemies in story fights",
           "story, liberation and quest fights use other enemy families at about the same level; bosses, big "
           "enemies and the tutorial stay; the pool and mix options above count here too", "game"),
    Option("fossil_shuffle", "bool", True, "Shuffle fossils",
           "the fossils in dig spots trade places: a spot gives another Spectrobe than in the game; off: the game's own", "game"),
    Option("evolution_shuffle", "bool", True, "Shuffle evolutions",
           "a child Spectrobe grows into another line's adult, and that into another evolved form; off: the game's own "
           "lines (the starting pair can still be random)", "game"),
    Option("code_evolutions", "bool", True, "Card-code Spectrobes in the evolution shuffle",
           "the 5 code-only evolved forms (Flamerax & co.) join the evolution shuffle; off: each card "
           "code gives its own Spectrobe", "game"),
    Option("starters", "choice", "random", "Starting pair",
           "the new game's two fighting Spectrobes: random adults of two elements, the game's own "
           "Mayarex + Spikan, or random evolved forms of two elements", "game",
           choices=(("random", "Random adults (two elements)"), ("original", "Mayarex + Spikan"),
                    ("evolved", "Random evolved forms (two elements)"))),
    Option("mineral_shuffle", "bool", True, "Shuffle minerals in dig spots",
           "each group of mineral dig spots (MIN_xx) gives its own random mix of the 7 colour minerals, all "
           "equally likely; Blue Minerals always turn up in Wiitera's first areas (tools/randomizer/minerals.py)", "game"),
    Option("passive_skills", "bool", False, "Shuffle passive skills",
           "the skill that every adult and evolved Spectrobe has built in (Auto Guard, Damage Up, Fire Boost, ...) trades places with "
           "another one's; an adult's skill still gets better when it evolves; attacks and stats stay", "game"),
    Option("rare_colours", "range", 0, "Chance of shiny colours",
           "how often, in percent, a Spectrobe that you awaken or that evolves gets other colours than usual; which ones can is ticked in "
           "the two lists beside it. Only the look changes, and it keeps them when it evolves, if its next form has them too; 0 = never",
           "game", low=0, high=100),
    Option("disc_colours", "picks", "all", "Second looks from the game",
           "who can get the second look that is already on the disc, which the plain game only gives through card codes (needs a chance "
           "above 0)", "game", choices=DISC_COLOURS),
    Option("shiny_colours", "picks", "none", "Shiny colours",
           "who can get new colours made for this randomizer: the opposite ones (orange becomes blue), and gold for Gorz, Gorgan and "
           "Gorberus (needs a chance above 0). Not for the Komainu line and the Riding Spectrobe, nor on a real Wii. Don't load a save "
           "that has shiny ones in the game without the randomizer: it has no such colours", "game", choices=SHINY),
    Option("xp_rate", "range", 100, "Fight experience",
           "in percent: 100 is the plain game, 200 gives Rallen, Jeena and the Spectrobes twice as much; minerals and Kyptos's training "
           "stay as they are", "game", low=100, high=500),
    Option("enemy_level_limit", "range", 0, "Enemy level limit",
           "enemies and bosses are at most this many levels above the highest level of Rallen, Jeena and your battle team; "
           "it only ever lowers a level; 0 = no limit", "game", low=0, high=50),
    Option("neal_once", "bool", True, "Neal's Purple Minerals only once",
           "Neal's Doldogo Purple Minerals only once, also in chapter 5 (off: each visit there)", "game"),
    Option("memo_spots_after", "choice", "fossil", "Lost Memo spots after their item",
           "what a Lost Memo dig spot gives once its shuffled item is dug (needs memo_spots): its normal "
           "fossil on every later visit, or nothing (the sparkle is gone)", "game",
           choices=(("fossil", "Their normal fossil, every visit"), ("nothing", "Nothing (no sparkle)"))),
    Option("sparkle_hint", "bool", True, "Red and turquoise sparkles on good dig spots",
           "mineral deposits and random dig spots sparkle red if their item is needed to finish the game (or is a trap), "
           "and turquoise if it is useful (weapons, gear, fossils, Rice Balls, Evolve, Life, Attack and Guard Minerals "
           "that nothing needs); plain minerals, Lost Memos and Kyptos keep the normal sparkle. Lost Memo spots are "
           "always red until their first dig (needs deposits, fossil_spots or mineral_spots)", "game"),
    Option("keyboard_moves", "bool", True, "Keyboard keys instead of swings",
           "keys do what swinging the Wii Remote and Nunchuk does (Go!, Come back!, dodge, shield, hammer, awakening song) "
           "while this program's window is open; choose the keys in its Keys tab; real swings still work", "game"),
    Option("skip_tutorials", "bool", True, "Skip tutorials",
           "no help pages, no battle lessons with Urag and no Lab lessons; the first fossil waits in the Lab for you to clean and "
           "wake when you like; the Rice Balls, the first dig and the first planet menu stay", "game"),

    # ---- checks: the item fill's options (the same names as in logic.py and fill.py OPTIONS) ----
    Option("monuments", "bool", True, "Stone Markers are checks", "Stone Markers (monuments) give shuffled items", "checks"),
    Option("deposits", "bool", True, "Mineral deposits are checks", "mineral deposits (property dig spots) give shuffled items", "checks"),
    Option("memo_spots", "bool", True, "Lost Memo spots are checks", "Lost Memo dig spots give shuffled items", "checks"),
    Option("gifts", "bool", True, "Gifts are checks", "story and talk gifts give shuffled items", "checks"),
    Option("fossil_spots", "bool", False, "Random fossil spots are checks",
           "the first dig at each random fossil spot is a check: it gives a shuffled item, later digs the normal find (tools/randomizer/spot_checks.py)", "checks"),
    Option("mineral_spots", "bool", False, "Random mineral spots are checks",
           "the first dig at each random mineral spot is a check: it gives a shuffled item, later digs the normal find (tools/randomizer/spot_checks.py)", "checks"),
    Option("dig_spots_per_area", "range", 100, "Dig-spot checks per area",
           "with random fossil or mineral spots as checks: at most this many of them in each area, picked "
           "by the seed; 100 = every spot", "checks", low=1, high=100),
    Option("logbook_checks", "range", 27, "Log book checks",
           "the first time you awaken a kind of child Spectrobe in the ship's Lab, you get a shuffled item as you leave the "
           "Lab: this many kinds, picked by the seed; 0 = off, 27 = every kind (tools/randomizer/placed_logbook.py)",
           "checks", low=0, high=27),
    Option("battle_slots", "bool", False, "Battle team slots need an item",
           "you start with two battle team slots; each Battle Team Slot you find opens the next one, up to six (a closed slot "
           "shows a block and can't be chosen). The first three are needed to finish the game, the fourth is only useful. Search "
           "team slots stay open. The four items take empty places first, then common minerals, then Lost Memos; needs gifts, deposits or "
           "random dig spots as checks, or enough log book checks", "checks"),
    Option("search_slots", "bool", True, "Extra search team slots are items",
           "two Search Team Slots join the item pool; each gives you one more search team slot, five in all (never needed to finish "
           "the game). The search team's bar is then as long as the battle team's, in the pause menu and in the Lab: slots 1 "
           "to 5 (4 and 5 closed until you find the items), then the riding Spectrobe. The two items take empty places first, then "
           "common minerals, then Lost Memos; needs gifts, deposits or random dig spots as checks, or enough log book checks", "checks"),
    Option("card_code_items", "bool", True, "Card-code weapons are items",
           "the 14 card-code rewards (10 weapons, 4 minerals) join the item pool, after the battle team slots; the codes still give them too. They take empty "
           "places first, then common minerals, then Lost Memos; needs gifts, deposits or random dig spots as checks, or "
           "enough log book checks", "checks"),
    Option("key_items_anywhere", "bool", False, "Key items at any check",
           "Cosmokey, Riding Spectrobe and the planet coordinates can be at any check; with both key item options off: only "
           "at gifts (small ones too) and Stone Markers. Only one of the two can be on", "checks"),
    Option("key_items_important", "bool", True, "Key items in important places",
           "everything that opens the way (Cosmokey, Riding Spectrobe, coordinates, Shards, passes, Cosmo Axe and Shield, Pedestal "
           "Data, Expansion Cubes) is only at Stone Markers and the 31 important gifts, never at mineral deposits, Lost Memo "
           "spots or small gifts; needs gifts as checks (without them: at any check). Fossils can still be anywhere. In Archipelago these places are priority locations: other players' "
           "needed items go there too, and yours can be at a priority location in their game", "checks"),
    Option("coordinate_items", "bool", True, "Planet coordinates are items",
           "a planet joins the ship's menu only once you own its coordinates; the Wiitera chief's five "
           "coordinates become checks (tools/randomizer/coordinates.py)", "checks"),
    Option("story_exit_items", "bool", False, "Story exits need a Shard",
           "five story exits (two in Doldogo's Tree of Life, two on Kogoeria, one on Bahmud) open only once you also "
           "own the right planet's Shard; needs gifts as checks, and is off with shuffled load zones", "checks"),
    # progressive items (logic.PROGRESSIVE)
    Option("progressive_coordinates", "bool", True, "Progressive coordinates",
           "each coordinates item found opens the next planet in the game's order (Doldogo first), "
           "wherever it was found; needs coordinate_items", "checks"),
    Option("progressive_shards", "bool", True, "Progressive Shards",
           "each Shard found is the next one in the game's order (Doldogo first)", "checks"),
    Option("progressive_cubes", "bool", True, "Progressive Expansion Cubes",
           "each Expansion Cube found is the next one (Cube 1 first: 5 Incubator boxes)", "checks"),
    Option("zone_blockers", "bool", False, "Passes open four side doors",
           "after its planet's story, a side door opens only with a new key item: Doldogo Pass (Glow Moss "
           "Cave, Doldogo chief's house), Village Pass (Wiitera tavern, Kamtoga's house); "
           "needs mineral deposits as checks, and is off with shuffled load zones", "checks"),
    Option("area_locks", "bool", False, "Passes open two Wiitera areas",
           "Wiitera's Dawn Bridge and Master's Cave each open only with a new key item (Bridge Pass, Cave Pass), and "
           "the story waits there for it; needs gifts as checks, and mineral deposits or random dig spots, and is off with "
           "shuffled load zones", "checks"),
    Option("warp_shuffle", "choice", "off", "Shuffle load zones",
           "the doors between a planet's areas lead to other areas; the way back leads to the door you came "
           "through, and a door stays shut until the story step at which the game first lets you into the area "
           "behind it (tools/randomizer/warp_shuffle.py); turns off the three options that lock doors "
           "(story_exit_items, zone_blockers, area_locks)", "checks",
           choices=(("off", "Off"), ("within_planet", "Within each planet"),
                    ("across_planets", "Across planets"))),
    Option("early_entry_one_chapter", "bool", False, "Enter areas early: one chapter ahead",
           "with shuffled load zones: you can enter an area before the story gets there, so more doors change; on the way "
           "to the story's next scene no area is more than about one chapter ahead, side trips can be further. Enemies there "
           "can be much stronger than usual. Only one of the two early options can be on", "checks"),
    Option("early_entry_no_limit", "bool", False, "Enter areas early: no limit",
           "with shuffled load zones: you can enter an area before the story gets there, however far ahead it is, and the way "
           "to the story's next scene can lead through it. Enemies there can be very much stronger than usual. Only "
           "one of the two early options can be on", "checks"),

    # ---- test: aids for testing; the window shows those with window=True under Advanced ----
    Option("cheats", "bool", False, "Dolphin cheats (with Play)", "with Play: turn on Dolphin cheats for this run (tools/live/cheats.py)", "test"),
    Option("state", "int", None, "Save-state slot (with Play)", "with Play: boot straight into save state slot N", "test"),
    Option("no_enemies", "bool", False, "No roaming enemies",
           "areas load without roaming enemies (tools/randomizer/testing.py)", "test", window=False),
    Option("warp", "text", None, "Warp", "every load zone of warp_from leads to this area, e.g. SLA_TOWER_001 "
           "or 67:0 (tools/randomizer/testing.py)", "test", window=False),
    Option("warp_from", "text", "01Wiitera", "Warp from", "with warp: whose load zones to redirect "
           "(a STAGE/List folder, e.g. 05Slayso)", "test", window=False),
    Option("place", "text", None, "Force placed items", "test only (the seed may not be beatable): put items at patched "
           "checks, e.g. \"WII_HASI memo spot=Progressive Shard; WII_HASI Stone Marker=Koma Axe\" "
           "(tools/randomizer/placed_items.py)", "test", window=False),
    Option("rice_test", "bool", False, "Rice Ball test items", "the two Rice Ball checks give test items: "
           "tutorial a Purple Mineral, tavern a Blue Mineral (tools/randomizer/testing.py)", "test", window=False),
    Option("deposit_test", "bool", False, "Deposit test items", "five Sunny Grassland deposits give test items: "
           "a mineral, a fossil, two Progressive Shards, a weapon (tools/randomizer/testing.py)", "test", window=False),
    Option("sparkle_test", "bool", False, "Sparkle test", "nine dig spots close together in Sunny Grassland each get a "
           "different sparkle, to compare them (tools/randomizer/testing.py)", "test", window=False),
    Option("menu_test", "bool", False, "Menu test", "the pause menu's Cosmolink Data option looks and "
           "acts like Mission (tools/randomizer/testing.py)", "test", window=False),
    # Archipelago games only: our world's own options (MULTIWORLD in apworld/spectrobes_origins/options.py), here so that
    # the window and the settings files have them. Same names, ranges and defaults there.
    Option("trap_percentage", "range", 0, "Traps", "how many of the Orange and Pink Minerals become traps, in percent: Ambush (a "
           "Krawl fight), Slow, Freeze, Poison and Return; with the usual options 25 makes about 26 traps, with random fossil and "
           "mineral spots as checks over 400, so choose 1 or 2 there", "multiworld", low=0, high=100),
    Option("trap_link", "bool", False, "Trap link", "when a trap strikes you, everyone else with trap link gets one like it, and the "
           "other way round", "multiworld"),
    Option("death_link", "bool", False, "Death link", "when you die, everyone else with death link dies, and the other way round",
           "multiworld"),
    # every Archipelago game has these two: its generator does the work, our world and logic don't know them
    Option("accessibility", "choice", "full", "Accessibility", "Everything: every check can be reached. Only the goal: the game can "
           "be finished, but some checks may stay out of reach for good", "multiworld",
           choices=(("full", "Everything can be reached"), ("minimal", "Only the goal is certain"))),
    Option("progression_balancing", "range", 50, "Progression balancing", "how much is done against long waits for items from other "
           "players: a higher number puts the items you need to go on in places that are reached earlier. 0 is off, 50 is normal, "
           "99 is the most", "multiworld", low=0, high=99),
]
# ---- how the window shows them (names, settings files and flags don't change) ----
SECTIONS = {                # the boxes, top to bottom, and the options in each in order (the "test" group has its own place)
    "Spectrobes and enemies": (
        "starters", "fossil_shuffle", "evolution_shuffle", "code_evolutions", "passive_skills",
        "area_enemies", "story_enemies", "area_enemy_pool", "area_enemy_mix", "cross_family",
        "enemy_level_limit", "xp_rate"),            # the sliders last: together they make one wide column
    "Places that give shuffled items": (
        "gifts", "monuments", "deposits", "memo_spots", "logbook_checks", "fossil_spots", "mineral_spots", "dig_spots_per_area"),
    "Items and doors": (
        "key_items_anywhere", "key_items_important", "mineral_shuffle", "warp_shuffle", "early_entry_one_chapter", "early_entry_no_limit",
        "story_exit_items", "zone_blockers", "area_locks", "battle_slots", "search_slots", "card_code_items",
        "coordinate_items", "progressive_coordinates", "progressive_shards", "progressive_cubes"),
    "Game tweaks": ("skip_tutorials", "keyboard_moves", "sparkle_hint", "neal_once", "memo_spots_after",
                    "rare_colours", "disc_colours", "shiny_colours"),
    "Archipelago": ("trap_percentage", "trap_link", "death_link", "accessibility", "progression_balancing")}
NO_WEIGHTS = frozenset((    # how you like to play, not what the seed should pick: no "weights..." link (a file's weights still work)
    "area_enemy_pool", "fossil_shuffle", "evolution_shuffle", "code_evolutions", "logbook_checks", "dig_spots_per_area", "key_items_anywhere", "key_items_important",
    "passive_skills", "rare_colours", "xp_rate", "enemy_level_limit",
    "mineral_shuffle", "warp_shuffle", "card_code_items",       # the everyday ones
    "skip_tutorials", "keyboard_moves", "sparkle_hint", "neal_once", "trap_link", "death_link", "accessibility",
    "progression_balancing",
    "story_exit_items", "zone_blockers", "area_locks", "battle_slots", "search_slots", "early_entry_one_chapter", "early_entry_no_limit",
    "cheats", "starters", "memo_spots_after",
    "coordinate_items", "progressive_coordinates", "progressive_shards", "progressive_cubes"))
ONLY_WITH = {               # does nothing, and so is hidden, unless one of these is on
    "area_enemy_pool": ("area_enemies", "story_enemies"), "code_evolutions": ("evolution_shuffle",),
    "early_entry_one_chapter": ("warp_shuffle",), "early_entry_no_limit": ("warp_shuffle",),
    "area_enemy_mix": ("area_enemies", "story_enemies")}
DIG_CHECKS = ("deposits", "fossil_spots", "mineral_spots")
NEEDS = {                   # greyed out while every option of one of these groups is off (item_doors.settle has the same rules)
    "story_exit_items": (("gifts",),), "zone_blockers": (("deposits",),), "area_locks": (("gifts",), DIG_CHECKS),
    "memo_spots_after": (("memo_spots",),), "sparkle_hint": (DIG_CHECKS,), "dig_spots_per_area": (DIG_CHECKS[1:],),
    "progressive_coordinates": (("coordinate_items",),), "key_items_important": (("gifts",),)}
ONE_OF = (("early_entry_one_chapter", "early_entry_no_limit"),      # at most one of these: ticking one unticks the others
          ("key_items_important", "key_items_anywhere"))            # (with two on in a file, the first one stays)
NOT_WITH = {name: "warp_shuffle" for name in ("story_exit_items", "zone_blockers", "area_locks")}     # and while this one is on
MERGED = {                  # one drop-down (All, None, or each by itself) for several bool options: {label: (their names, help)}
    "Find planets, Shards and Cubes in order": (
        ("progressive_coordinates", "progressive_shards", "progressive_cubes"),
        "each planet's coordinates, Shard or Expansion Cube you find is the next one in the game's order, wherever it was found"),
    "Locked doors that need an item": (
        ("story_exit_items", "zone_blockers", "area_locks"),
        "five story exits need the right planet's Shard, and four side doors and two Wiitera areas open only with a new "
        "key item; needs gifts and mineral deposits as checks, and is off with shuffled load zones")}

BY_NAME = {o.name: o for o in OPTIONS}
REMOVED = {"all_codes", "key_tracker", "skip_boot_screens"}   # no longer options (the last two are in every build):
                                         # settings.py skips them, so old settings files still load
ALIASES = {"starters": {"random_adults": "random"},      # the Archipelago world's own name for a value (docs/archipelago/archipelago-world.md)
           "accessibility": {"items": "full", "locations": "full", "none": "minimal"},  # Archipelago's own older names
           "progression_balancing": {"disabled": 0, "normal": 50, "extreme": 99, "true": 50, "false": 0}}     # and its names for numbers


@dataclass(frozen=True)
class Weighted:
    """An option's possible values with their weights; roll() picks one for each seed. A value can also be one
    of Archipelago's random words ("random", "random-low", "random-range-10-30", see random_word)."""
    pairs: tuple   # ((value, weight), ...), in the order given

    def __str__(self):
        if len(self.pairs) == 1:    # a random word on its own
            return str(self.pairs[0][0])
        return ", ".join(f"{str(v).lower() if isinstance(v, bool) else v} {w}" for v, w in self.pairs)


def blocked(name, values):
    """Why another setting switches this option off ("..." is off), or None. values: {option: value}; one with
    weights blocks nothing, since the seed may pick either."""
    off = lambda n: values.get(n) is False
    for group in NEEDS.get(name, ()):
        if all(map(off, group)):
            return " and ".join(f'"{BY_NAME[n].label}"' for n in group) + (" is off" if len(group) == 1 else " are off")
    other = NOT_WITH.get(name)
    if other and not isinstance(values.get(other), Weighted) and values.get(other, "off") != "off":
        return f'"{BY_NAME[other].label}" is on'
    if name in item_doors.NEW_ITEMS and all(map(off, item_doors.ROOMY)):
        book = values.get("logbook_checks")
        if isinstance(book, int) and book < (needed := item_doors.logbook_needed(
                name, {"logbook_checks": book, **{n: values.get(n) is True for n in item_doors.NEW_ITEMS}})):
            return (f"there is no room for its {item_doors.NEW_ITEMS[name]} items: "
                    + ", ".join(f'"{BY_NAME[n].label}"' for n in item_doors.ROOMY)
                    + f' are all off, and "{BY_NAME["logbook_checks"].label}" is below {needed}')
    return None


def defaults(used_only=True):
    """{name: default} for every option (only those the build uses, unless used_only=False)."""
    return {o.name: o.default for o in OPTIONS if o.used or not used_only}


def add_arguments(parser):
    """Add a flag per used option. Defaults are left out (argparse.SUPPRESS), so resolve() can
    tell a flag that was given from one that wasn't."""
    for o in OPTIONS:
        if not o.used or o.group == "multiworld":     # those do nothing in a build
            continue
        kw = dict(dest=o.name, default=argparse.SUPPRESS,
                  help=f"turn off: {o.help}" if o.kind == "bool" and o.default else o.help)
        if o.kind == "bool":
            parser.add_argument(o.cli, action="store_false" if o.default else "store_true", **kw)
            if not o.flag:          # the other form too, so a command line means the same whatever the default is
                dashed = o.name.replace("_", "-")
                parser.add_argument(f"--{dashed}" if o.default else f"--no-{dashed}", dest=o.name, default=argparse.SUPPRESS,
                                    action="store_true" if o.default else "store_false", help=argparse.SUPPRESS)
        elif o.kind == "picks":
            parser.add_argument(o.cli, metavar="all|none|NAME,NAME", **kw)
        elif o.kind == "choice":
            parser.add_argument(o.cli, choices=o.values, metavar="|".join(o.values), **kw)
        else:
            parser.add_argument(o.cli, type=int if o.kind in ("int", "range") else str, metavar=o.name.upper(), **kw)


def known(name):
    """The option with this name; stops on a typo."""
    if name not in BY_NAME:
        raise ValueError(f"unknown option {name!r} (known: {', '.join(BY_NAME)})")
    return BY_NAME[name]


def picked(o, value):
    """The names that a picks option's value stands for, in the option's own order. value: "all", "none", "Leo, Ryza" or a list."""
    if value is None:
        raise ValueError(f"{o.name}: needs all, none or names")
    words = [str(w).strip() for w in (value if isinstance(value, (list, tuple, set, frozenset)) else str(value).split(","))]
    low = {w.lower() for w in words if w}
    wrong = low - {c.lower() for c in o.choices} - {"all", "none"}
    if wrong or "none" in low and len(low) > 1:
        said = next((w for w in words if w.lower() in wrong), None)
        raise ValueError(f"{o.name}: " + (f"there is no {said!r} to pick; the names are {', '.join(o.choices)}" if said
                                          else "none doesn't go with other names"))
    return [c for c in o.choices if "all" in low or c.lower() in low]


def convert(name, value):
    """Check one value against its option's kind; returns it converted, or raises ValueError."""
    o = known(name)
    if isinstance(value, Weighted):
        return value        # weighted() has checked it
    if o.kind == "picks":
        names = picked(o, value)
        return "all" if len(names) == len(o.choices) else ", ".join(names) or "none"
    if value is None or value == "":
        if o.kind == "bool":
            raise ValueError(f"{name}: needs true or false")
        if o.kind == "range":
            raise ValueError(f"{name}: needs a whole number from {o.low} to {o.high}")
        if o.kind == "choice":
            raise ValueError(f"{name}: needs one of {', '.join(o.values)}")
        return None
    if o.kind == "bool":
        if isinstance(value, bool):
            return value
        text = str(value).strip().lower()
        if text in ("true", "yes", "on", "1", "enabled"):
            return True
        if text in ("false", "no", "off", "0", "disabled"):
            return False
        raise ValueError(f"{name}: {value!r} is not true or false")
    if o.kind in ("int", "range"):
        try:
            number = int(value)
        except (TypeError, ValueError):
            raise ValueError(f"{name}: {value!r} is not a whole number") from None
        if o.kind == "range" and not o.low <= number <= o.high:
            raise ValueError(f"{name}: {number} is not from {o.low} to {o.high}")
        return number
    if o.kind == "choice":
        text = str(value).strip().lower()
        text = ALIASES.get(name, {}).get(text, text)
        match = [v for v in o.values if v.lower() == text]
        if not match:
            raise ValueError(f"{name}: {value!r} is not one of {', '.join(o.values)}")
        return match[0]
    return str(value)


# ---- weights: Archipelago's rules (its Generate.py get_choice and Options.py, version 0.6.7) ----
def random_word(name, value):
    """The value as one of Archipelago's random words, or None if it's an ordinary value.
    "random" is any value of a bool, choice or range. Only a range also takes random-low, -middle, -high
    (more often near that end) and random-range-10-30, random-range-low-10-30 ... (between two numbers).
    A value of the option itself comes first: starters' "random" is its random adults, not "any value"."""
    o, text = known(name), str(value).strip().lower()
    if o.kind not in ("bool", "choice", "range") or not re.match(r"random(-|$)", text) or text in o.values:
        return None
    if text == "random":
        return text
    if o.kind != "range":
        raise ValueError(f"{name}: {value!r} is only for number options; use random")
    m = re.fullmatch(r"random-(?:low|middle|high|range-(?:(?:low|middle|high)-)?(\d+)-(\d+))", text)
    if not m:
        raise ValueError(f"{name}: {value!r} is not one of random, random-low, random-middle, random-high, "
                         f"random-range-{o.low}-{o.high}, random-range-low-{o.low}-{o.high} (also middle, high)")
    if m[1] and not all(o.low <= int(n) <= o.high for n in m.groups()):
        raise ValueError(f"{name}: {value!r} goes outside {o.low} to {o.high}")
    return text


def checked(name, value):
    """An ordinary value converted, or a random word. A range also takes low, high, default and its ALIASES, as in Archipelago."""
    o = known(name)
    if name == "seed" and str(value).strip().lower().startswith("random"):
        raise ValueError("seed: can't be random here, as the other options are rolled from it; leave it empty instead")
    if o.kind == "range":
        words = {"low": o.low, "high": o.high, "default": o.default, **ALIASES.get(name, {})}
        value = words.get(str(value).strip().lower(), value)
    return random_word(name, value) or convert(name, value)


def file_value(name, value):
    """One value from a settings file: converted, or a Weighted if it's a random word."""
    return weighted(name, [(value, 1)])


def weighted(name, pairs):
    """A Weighted from (value, weight) pairs, all checked; or just the value, if only one can come up.
    Weights are whole numbers from 0 (never) up; a value's chance is its weight out of their total.
    A value given under two of its names (ALIASES: normal and 50) has both weights together, as in Archipelago."""
    known(name)
    pairs = list(pairs)
    if name == "seed" and len(pairs) > 1:
        raise ValueError("seed: can't have weights, as the other options are rolled from it; give one number")
    out, spelled = {}, set()
    for value, weight in pairs:
        found, spelling = checked(name, value), str(value).strip().lower()
        if found in out and (name not in ALIASES or spelling in spelled):
            raise ValueError(f"{name}: {value} is there twice; give each value one weight")
        if isinstance(weight, bool) or not re.fullmatch(r"\+?\d+", str(weight).strip()):
            raise ValueError(f"{name}: the weight of {value} is {'missing' if weight is None else repr(weight)}; "
                             "it must be a whole number, 0 or more")
        spelled.add(spelling)
        out[found] = out.get(found, 0) + int(weight)
    possible = [v for v, w in out.items() if w]
    if not possible:
        raise ValueError(f"{name}: every weight is 0, so no value can come up; give at least one a higher weight")
    if len(possible) == 1 and not random_word(name, possible[0]):
        return possible[0]
    return Weighted(tuple(out.items()))


def _roll_word(o, word, rng):
    if o.kind == "bool":
        return rng.choice((False, True))
    if o.kind == "choice":
        return rng.choice(o.values)
    low, high = sorted(map(int, re.findall(r"\d+", word))) or (o.low, o.high)
    lean = {"low": 0.0, "middle": 0.5, "high": 1.0}.get(next((p for p in word.split("-") if p in ("low", "middle", "high")), None))
    if lean is None:
        return rng.randint(low, high)
    return min(high, math.floor(rng.triangular(0.0, 1.0, lean) * (high - low + 1) + low))   # Archipelago's triangular()


def roll(opts, seed):
    """(options with one value each, {name: Weighted} of those that were rolled). Every option has its own random
    stream, made from the seed and its name: giving another option weights, or taking them away, changes no other roll."""
    result, rolled = dict(opts), {}
    for name, spec in opts.items():
        if isinstance(spec, Weighted):
            rng = random.Random(f"{seed}-option-{name}")
            value = rng.choices([v for v, _ in spec.pairs], [w for _, w in spec.pairs])[0]
            word = random_word(name, value)
            result[name] = _roll_word(BY_NAME[name], word, rng) if word else value
            rolled[name] = spec
    return result, rolled


def label_of(name, value):
    """The window's label for a choice option's value."""
    return BY_NAME[name].labels[value]


def value_of(name, label):
    """A choice option's value for its window label (or a value given as it is)."""
    for v, lab in BY_NAME[name].labels.items():
        if label in (v, lab):
            return v
    raise ValueError(f"{name}: {label!r} is not one of its choices")


def with_one_of(given):
    """given, with the others of a ONE_OF group off where it turns one on and doesn't name them: choosing the one that is
    off by default then needs no word about the other (and a file from before key_items_important means what it did)."""
    out = dict(given)
    for group in ONE_OF:
        if any(given.get(name) not in (None, False) for name in group):
            for name in group:
                out.setdefault(name, False)
    return out


def resolve(given=None, from_file=None):
    """The options a build uses: defaults, then a settings file's values, then flags given.
    Options the build doesn't use yet (used=False) are kept if a file has them, unchecked by the build."""
    result = defaults()
    for source in (from_file or {}, given or {}):
        for name, value in with_one_of(source).items():
            if name in BY_NAME:
                result[name] = convert(name, value)
    return result


if __name__ == "__main__":
    if "-h" in sys.argv or "--help" in sys.argv:
        print(__doc__.split("\nDetails")[0])
        sys.exit()
    for o in OPTIONS:
        state = ("" if o.used else "  (not used yet)") + (
            f"  ({'any' if o.kind == 'picks' else 'one'} of: {', '.join(o.values)})" if o.choices else "")
        print(f"{o.name:16} {o.group:6} default {str(o.default):9} {o.cli:22} {o.help}{state}")
