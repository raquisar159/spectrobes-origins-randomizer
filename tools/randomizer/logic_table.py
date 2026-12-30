"""The logic table itself: its facts from the docs, and the code that builds and checks it (library).

What it does:
  build_table(facts, options, seed) makes the table logic.py describes (regions, entrances,
  locations, events, item pool) out of the facts read from the game. The gates below are the facts
  of docs/game/key-items.md, written as data. Also: passes(), sweep(), check(), spheres(), and the
  progressive items. No game files needed: logic.read_facts() reads those.

How to use:
  from randomizer import logic   gives everything here too, plus the parts that read the game

Notes:
  apworld.py copies this file into the Archipelago world, so it may only import Python's own
  modules at the top and the other copied files, and must also run on Archipelago's Python (3.11 or newer). item_doors.py
  (story_exit_items, zone_blockers, area_locks) and warp_layout.py (warp_shuffle, imported when it is on) are copied too.
"""
import hashlib
import json
import random
import re

from . import item_doors         # ".": the same folder, also inside the Archipelago world

# ---- options: which kinds of places are checks ----
# Each kind is its own option. Off = kept vanilla (locked), except
# the random spots, which are not locations at all when off.
OPTIONS = {"monuments": True, "deposits": True, "memo_spots": True, "gifts": True,
           "fossil_spots": False, "mineral_spots": False}
# Not a kind of check: the 14 card-code item rewards (Galaxy and S weapons, 4 minerals) join the
# item pool, in place of the commonest filler (on by default).
OPTIONS["card_code_items"] = True
# Not a kind of check: with fossil_spots / mineral_spots on, at most this many random dig spots of
# each area are checks (both kinds together, picked by the seed). ALL_SPOTS or more = every spot.
ALL_SPOTS = 100                 # above every area but the Great Desert (168), so test for it, don't just take the smaller number
OPTIONS["dig_spots_per_area"] = ALL_SPOTS
# A kind of check whose option is a number: awakening this many kinds of child Spectrobe for the first
# time gives a shuffled item, picked by the seed (placed_logbook.py). 0 = off; 27 = every kind, the default.
OPTIONS["logbook_checks"] = 27
# Not a kind of check either: the five planet coordinates are items (coordinates.py; on by default): a landing needs them and the step READY, the chief's five
# coordinate steps become gift checks. Off: the chief opens the routes (events), as in the game.
OPTIONS["coordinate_items"] = True
# Progressive items, Archipelago style (all three groups, on by
# default): the item pool holds N copies of one "Progressive X" item, and the k-th one found gives
# the k-th ItemTable row of the group, whichever check it came from. option -> (name, rows in order)
PROGRESSIVE = {"progressive_coordinates": ("Progressive Coordinates", (167, 168, 169, 170, 171)),
               "progressive_shards": ("Progressive Shard", (162, 163, 164, 165, 166)),
               "progressive_cubes": ("Progressive Expansion Cube", (155, 156, 157, 158))}
OPTIONS.update({k: True for k in PROGRESSIVE})
# where the story is when each READY step (coordinates.PLANETS) is reached
READY_REGIONS = {"1.11.5": "WII_SHIP", "2.9.4": "WII_SONTYOU", "3.14.8": "WII_SHIP",
                 "4.18.2": "WII_SONTYOU", "5.8.8": "WII_SHIP"}
# Not a kind of check: five story exits also need a Shard (item_doors.py, story_exits.py; off by default)
OPTIONS["story_exit_items"] = False
# Not a kind of check either: four side doors need a new key item (Doldogo Pass, Village Pass) once
# their planet's story is over (zone_blockers.py). Off by default; needs deposits as checks (item_doors.settle).
OPTIONS["zone_blockers"] = False
# Not a kind of check either: the Dawn Bridge and Master's Cave need a new key item (Bridge, Cave Pass)
# (item_doors.py, area_locks.py). Off by default (item_doors.settle).
OPTIONS["area_locks"] = False
# Not a kind of check either: battle team slots 3-6 are shut, and each copy of one new item opens the next (team_slots.py).
# Off by default (item_doors.settle). The King Gate asks for five Spectrobes in the team at once, so the
# first three copies are needed and the fourth is only useful.
OPTIONS["battle_slots"] = False
BATTLE_SLOT, BATTLE_ROW, BATTLE_COPIES, BATTLE_NEEDED = "Battle Team Slot", 54, item_doors.NEW_ITEMS["battle_slots"], 3
# Not a kind of check either: each copy of one new item adds a search team slot to the game's three (team_slots.py; always
# only useful). On by default (item_doors.settle).
OPTIONS["search_slots"] = True
SEARCH_SLOT, SEARCH_ROW, SEARCH_COPIES = "Search Team Slot", 58, item_doors.NEW_ITEMS["search_slots"]
# Not a kind of check either: where the load zones between areas lead (warp_shuffle.py;
# two modes, off by default). Not together with the three options above.
OPTIONS["warp_shuffle"] = "off"
OPTIONS.update(early_entry_one_chapter=False, early_entry_no_limit=False)      # with it: areas before their story step
MAKE_ROOM = ("Orange Mineral", "Pink Mineral")   # filler that makes room, taken from the larger count
# What an empty slot of the pool gives where it needs an item: every one in an Archipelago seed, and those that end up
# away from the random dig spots in our own fill (a dig spot there keeps its normal find). The game's own mix over its
# 1,543 random mineral spots outside the Great Desert, finds of nothing left out (item: how many in 1,000).
FILLER_MIX = {"Blue Mineral": 222, "Green Mineral": 145, "Yellow Mineral": 128, "Orange Mineral": 102, "Pink Mineral": 39,
              "Red Mineral": 16, "Purple Mineral": 3, "Evolve Mineral": 52, "Life Mineral": 4, "Attack Mineral": 4,
              "Guard Mineral": 4, "Rice Ball": 127, "Mega Rice Ball": 71, "Giga Rice Ball": 38, "Neo Rice Ball": 5,
              **{f"{kind} Kyptos": 7 for kind in ("Fire", "Water", "Plant", "Sky", "Earth", "Clear")}}
# The low-level ones also come several at once: {how many: in how many of 100 cases}.
STACKS = {**dict.fromkeys(("Blue Mineral", "Green Mineral", "Yellow Mineral", "Rice Ball"), {1: 40, 2: 25, 3: 20, 5: 15}),
          "Mega Rice Ball": {1: 60, 2: 25, 3: 15}}
KIND_OPTION = {"monument": "monuments", "deposit": "deposits", "memo spot": "memo_spots",
               "gift": "gifts", "fossil spot": "fossil_spots",
               "mineral spot": "mineral_spots", "log book": "logbook_checks"}

ORIGIN, GOAL = "Menu", "Victory"
NAV = "Planetary Navigation"
PROPERTIES = ("Fire", "Water", "Plant", "Sky", "Earth")   # ElementTable 1-5 (docs/game/key-items.md)

# ---- regions ----
# Stages that are another version of the same place (key-items.md, Story-step area gates) share
# one region; the story-only and debug stages are not regions.
VERSIONS = {"WII_TYAKURIKU2": "WII_TYAKURIKU", "WII_MURAKOWARE": "WII_MURA", "WII_MURAEND": "WII_MURA",
            "WII_HAKKUTU2": "WII_HAKKUTU", "DOL_TYAKURIKU2": "DOL_TYAKURIKU"}
NOT_REGIONS = ("EV_", "ANOTHER_WORLD", "SPACE_SHIP", "MEN_RIDE2")
# Versions the story opens later, for good: {stage: step} (wii_mura, wii_iseki and wii_ship scripts). A dig spot
# that is switched on only there waits for that step (docs/randomizer/fossils.md, Switched-off spots).
LATE_VERSIONS = {"WII_TYAKURIKU": "1.4.9", "WII_HAKKUTU2": "1.4.13"}

# planet, stage prefix, ship stage, landing stage (ship menu table, area-warp.md), story chapter,
# step at which the Wiitera chief gives its coordinates (enableRoute, key-items.md rows 167-171)
PLANETS = [("Wiitera", "WII", "WII_SHIP", "WII_TYAKURIKU", 1, None),
           ("Doldogo", "DOL", "DOL_SHIP", "DOL_TYAKURIKU", 2, "1.10.5"),
           ("Kogoeria", "KOG", "KOG_SHIP", "KOG_TYAKURIKU", 3, "2.9.3"),
           ("Menahat", "MEN", "MEN_SHIP", "MEN_TYAKURIKU", 4, "3.14.1"),
           ("Slayso", "SLA", "SLA_SHIP", "SLA_TYAKURIKU", 5, "4.18.1"),
           ("Bahmud", "BAH", "BAH_SHIP", "BAH_TYAKURIKU", 6, "5.8.4"),
           ("Krawlosphere", "KB", "KB_SHIP", "KB_TYAKURIKU", 7, "7.4.0")]

# ---- story milestones (events "Story a.b.c") ----
# Story line 0 as a chain: each milestone needs the one before it and its region. These are the
# steps a gate needs (key-items.md), placed in the area where the gate is, so the gate never waits
# on a place behind itself. Gifts at "story(0) == step" add their own milestone in their area
# (generated). A rule "story >= s" needs the first milestone at or after s (a bit strict, never loose).
MILESTONES = {
    "1.0.0": "WII_TYAKURIKU",   # new game
    "1.1.6": "WII_ISEKI",       # Cosmobile: WII_ISEKI exit 1 opens
    "1.3.0": "WII_MURA",        # NPC lets you to the Excavation Site
    "1.4.9": "WII_SHIP",        # back from the Excavation Site: Inception Hill's later version
    "1.4.13": "WII_SONTYOU",    # after the chief's talk (1.4.12): the Excavation Site's later version
    "1.7.0": "WII_HASI",        # Kotetsu has repaired Dawn Bridge (BRIDGE)
    "1.8.0": "WII_HUZITYAKU",   # talk 333: Master's Cave opens
    "1.8.4": "WII_DOUKUTU",     # talk 341: way back out
    "2.0.0": "DOL_TYAKURIKU", "2.1.0": "DOL_TYAKURIKU",
    "2.2.0": "DOL_TAIZYU", "2.3.0": "DOL_TAIZYU", "2.4.0": "DOL_TAIZYU", "2.5.4": "DOL_TAIZYU",
    "2.4.5": "DOL_NUMA",        # the dig that opens Glow Moss Cave
    "3.0.0": "KOG_TYAKURIKU",
    "3.2.0": "KOG_DOUKUTU",     # at the door to the KOG_SHIELD fight, which needs the Cosmo Axe (need_story_items)
    "3.3.0": "KOG_TYAKURIKU", "3.3.3": "KOG_KUREBASU",
    "3.7.0": "KOG_SIREN_B",     # the rock is dug away (ROCK)
    "3.8.0": "KOG_ISEKIMAE",
    "4.0.0": "MEN_TYAKURIKU", "4.2.0": "MEN_MURA",
    "4.3.0": "MEN_SABAKU", "4.5.0": "MEN_SABAKU", "4.7.0": "MEN_SABAKU", "4.9.0": "MEN_SABAKU",
    "4.11.0": "MEN_SABAKU", "4.13.0": "MEN_SABAKU", "4.15.0": "MEN_SABAKU", "4.15.10": "MEN_SABAKU",
    "5.0.0": "SLA_TYAKURIKU",
    "6.0.0": "BAH_TYAKURIKU", "6.1.0": "BAH_TYAKURIKU", "6.1.3": "BAH_KAZAN_A",
    "6.6.0": "BAH_BOSS", "6.6.1": "BAH_TYAKURIKU",
    "7.0.0": "WII_TYAKURIKU", "7.1.0": "WII_TIHOUMURA", "7.2.0": "WII_TIHOUMURA",
    "7.3.17": "WII_KYOKUGEN",   # Geo (dialog only)
    "7.6.4": "KB_ZONE_01", "7.7.3": "KB_ZONE_02", "7.8.3": "KB_ZONE_03",
}
for _planet, _p, _s, _l, _c, _step in PLANETS:
    if _step:
        MILESTONES.setdefault(_step, "WII_SONTYOU")
# the King Gate (key-items.md): one evolved Spectrobe of each property, then section 7.2
MILESTONE_NEEDS = {"7.2.0": ("all",) + tuple(f"Evolved: {p}" for p in PROPERTIES)}
# The KOG_SHIELD fight (Samzaras guards against everything but an axe). The game hands over the Cosmo
# Axe halfway through it; once gifts are shuffled that check can hold anything, so the Cosmo Axe must
# be within reach before the fight : need_story_items().
# In the game any axe breaks the guard, so the Tracker tab takes each of AXES at the door: any_axe().
AXES = ("Cosmo Axe", "Koma Axe", "Shaka Axe", "Spika Axe", "Dongiga Axe", "Bombza Axe", "Galaxy Axe", "Giga Axe S")
AXE, AXE_DOOR, AXE_GIFT = "Cosmo Axe", ("KOG_DOUKUTU", "KOG_SHIELD"), "kog_shield_ev_liberation: Cutin2"
# What the story uses and the game never checks: the partner builds the evolving pedestal from Pedestal Data, the first
# Expansion Cube makes room in the Incubator, the five Shards go on their places before the last boss.
PEDESTAL, CUBE = "Pedestal Data", "Expansion Cube"
# Section 3.5 waits until a Stone Marker is opened, which takes the Cosmokey. 3.5.2 is the first step after it
# that the table has.
MARKER_STEP = "3.5.2"
# At 3.4.0 Kamtoga waits for a full search team, 3 children and 6 grown ones (kog_kamtoga, fullCozmolinkCheck). Two of the starters
# are grown; the others are raised in the Incubator room, which stays shut without an Expansion Cube.
TEAM_STEP = "3.4.2"         # the first step after it that the table has
STORY_NEEDS = {TEAM_STEP: (CUBE, PEDESTAL), MARKER_STEP: ("Cosmokey",), "7.2.0": (CUBE,), "7.3.17": (*item_doors.SHARDS.values(), "Cosmo Shield")}
# items of which only the first copies are needed (Archipelago: progression), the others useful: {name: how many}
COPIES_NEEDED = {CUBE: 1, PROGRESSIVE["progressive_cubes"][0]: 1, BATTLE_SLOT: BATTLE_NEEDED}
# Rules added after Archipelago seeds were made, oldest first. build_table(rules=n) = the table with only the first n of
# them, to know an older seed (placed_items.py); add_later_rules puts them on an older build's table.
LATER_RULES = ("bridge", "marker step", "rock", "flyer", "free checks", "out of reach", "stone", "new spots", "fight doors", "full team")
# Two story digs are high up and take only a child that flies: DOL_NUMA's at 2.4.5 and KOG_SIREN_B's at 3.6.5. The first is
# enough for the rule, as every later step needs it too. A flyer is a child with CreatureTable byte 7 = 1, not one of
# property Sky; child rows are never shuffled (logic.md, *A flying child*).
FLYER, FLYER_STEP = "Child: flying", "2.4.5"
FLYERS = ("S002", "S008", "S011", "S012", "S019", "S026", "S028")   # Hiko, Ukabi, Shakin, Tamazoa, Hananomi, Totemo, Aoi
# Dig spots out of reach for a child that walks (docs/randomizer/fossils.md, *Spots out of reach*). Icicle Cavern's ten
# deposits lie across a gap: only a flying child of their property gets there. Fire Ruins B3's three spots lie in a cave with
# no way in, so they are no checks; only an Archipelago seed made before the rule keeps them (build_table's spot_rules).
FAR_DEPOSITS, FAR_PROPERTY = "KOG_SIREN_A", "Water"
WATER_FLYER = f"Child: flying {FAR_PROPERTY}"
CLOSED_CAVE = ("BAH_KAZAN_D", {"KASEKI_02", "MIN_17", "MIN_18"})
# "new spots" (docs/randomizer/fossils.md, *Every kind of dig spot*): 167 sparkles that are easy to miss. The Great Desert's 160 mineral
# spots are named MIN001-MIN160, without the "_" of all others, and seven fossil spots hold only mineral fossil blocks, so their
# row is no fossil pool. A seed made before the rule is built without them. STORY_ROW: the one fossil spot that is no check,
# Hakkutu's Rock Block. EVER_CHECKS: the spot_rules with which every spot that was ever a check is one.
STORY_ROW, EVER_CHECKS = 7, ("new spots",)
GOAL_STEP, GOAL_REGION = "7.8.3", "KB_BOSS"

# ---- gates on load zones: (stage, exit n) -> (where it leads, rule) ----
# A step string means "Story <step>". From key-items.md (Story-step area gates, Light Bridges).
GATES = {
    ("WII_ISEKI", 1): ("WII_SIREN", "1.1.6"),
    ("WII_MURA", 1): ("WII_HAKKUTU", "1.3.0"),
    ("WII_MURA", 2): ("WII_HASI", "1.4.13"),        # the bridge gate: shut in 1.2-1.4 until talk 108
    ("WII_HASI", 1): ("WII_SOUGEN", "1.7.0"),       # on the far side of the broken bridge
    ("WII_HUZITYAKU", 1): ("WII_DOUKUTU", "1.8.0"),
    ("WII_DOUKUTU", 0): ("WII_HUZITYAKU", "1.8.4"),
    ("WII_SOUGEN", 2): ("WII_TIHOUMURA", "Riding Spectrobe"),          # Light Bridge
    ("WII_TIHOUMURA", 1): ("WII_SANDO", "7.2.0"),                      # King Gate
    ("DOL_TYAKURIKU", 0): ("DOL_KAIROU", "2.1.0"),
    ("DOL_TAIZYU", 1): ("DOL_MEGUMI", "2.2.0"),
    ("DOL_TAIZYU", 2): ("DOL_TAKI", "2.3.0"),
    ("DOL_TAIZYU", 3): ("DOL_NUMA", "2.4.0"),
    ("DOL_TAIZYU", 4): ("DOL_ISEKI", "2.5.4"),
    ("DOL_NUMA", 1): ("DOL_DOUKUTU", "2.4.5"),
    ("DOL_BOSS", 1): ("DOL_TYAKURIKU", "2.7.5"),
    ("KOG_TYAKURIKU", 1): ("KOG_KUREBASU", "3.3.0"),
    ("KOG_KUREBASU", 1): ("KOG_DOUKUTU", "3.3.3"),
    # The ice cave: its lower level (from the snowfield) leads only to the fight; the other two exits are
    # on the upper level, first entered from KOG_KUREBASU after it (walkthrough; exit heights 45 / 323).
    ("KOG_DOUKUTU", 1): ("KOG_SHIELD", "3.2.0"),
    ("KOG_DOUKUTU", 2): ("KOG_KUREBASU", "3.2.3"), ("KOG_DOUKUTU", 3): ("KOG_SIREN_A", "3.2.3"),
    ("KOG_SIREN_B", 1): ("KOG_ISEKIMAE", "3.7.0"),  # behind the rock (ROCK)
    ("KOG_ISEKIMAE", 1): ("KOG_HEKIGA", "3.8.0"),
    ("KOG_BOSS", 1): ("KOG_TYAKURIKU", "3.11.5"),
    ("MEN_MURA", 1): ("MEN_SABAKU", "4.2.0"),
    ("MEN_SABAKU", 1): ("MEN_ISEKI_A", "4.3.0"), ("MEN_SABAKU", 2): ("MEN_ISEKI_B", "4.5.0"),
    ("MEN_SABAKU", 3): ("MEN_ISEKI_C", "4.7.0"), ("MEN_SABAKU", 4): ("MEN_ISEKI_D", "4.9.0"),
    ("MEN_SABAKU", 5): ("MEN_ISEKI_E", "4.11.0"), ("MEN_SABAKU", 6): ("MEN_ISEKI_F", "4.13.0"),
    ("MEN_SABAKU", 7): ("MEN_KAKERA", "4.15.10"),
    ("MEN_SABAKU", 14): ("MEN_RIDE", "4.15.0"),     # open only 4.15.0-4.15.3 in the game
    ("SLA_TOWER_TOP", 0): ("SLA_TYAKURIKU", "5.6.8"),
    ("BAH_TYAKURIKU", 1): ("BAH_KAZAN_A", "6.1.0"),
    ("BAH_KAZAN_A", 1): ("BAH_KAZAN_B", "6.1.3"),
    ("BAH_BOSS", 1): ("BAH_TYAKURIKU", "6.6.0"),
    ("KB_ZONE_01", 1): ("KB_ZONE_02", "7.6.4"),
    ("KB_ZONE_02", 1): ("KB_ZONE_03", "7.7.3"),
    ("KB_ZONE_03", 1): ("KB_BOSS", "7.8.3"),
}
# never open in the game: the desert's ways to the ruin tops (the tops are reached from inside)
CLOSED = {("MEN_SABAKU", n) for n in range(8, 14)}
# Dawn Bridge itself is broken until Kotetsu has repaired it (wii_hasi's event 0: gimmick 0 stays a wall in sections 1.5
# and 1.6). The player always comes from the village side; these dig spots lie across (logic.md, *Dawn Bridge*).
BRIDGE = ("WII_HASI", "1.7.0", {"KASEKI_04", "KASEKI_M_01", *(f"MIN_{n}" for n in range(46, 77))})
# Aurora Pass: a rock (gimmick 0, wall GM_WALL_02) shuts off the north of the area until a child digs it away at 3.6.5
# (kog_siren_b's event 0). The player always comes from the south; these dig spots lie behind it (logic.md, *Aurora Pass*).
ROCK = ("KOG_SIREN_B", "3.7.0", {"KASEKI_02", *(f"MIN_{n:02}" for n in (2, 3, *range(22, 29)))})
# Thunder Crag: a gap that a stone (wall WALL_STONE) bridges only once a flying child has dug it loose at 2.4.5. The player
# comes from the Tree of Life's side; these dig spots lie across (logic.md, *Thunder Crag*). With early entry they wait
# anyway (warp_layout.READY). Glow Moss Cave's exit, across too, has the same step in GATES.
STONE = ("DOL_NUMA", "2.4.5", {"KASEKI_01", *(f"MIN_{n}" for n in range(36, 41))})
# ways in that are scripts, not load zones: (from, to, rule, where it comes from)
SCRIPTED = [("SLA_TOWER_803", "SLA_TOWER_TOP", None, "sla_f803 moveScript(84)")]

# ---- Stone Markers that need more than the Cosmokey (key-items.md) ----
BARRIERS = {"WII_TYAKURIKU": "Sky", "WII_HAKKUTU": "Earth", "WII_HASI": "Fire", "WII_SOUGEN": "Plant",
            "WII_HUZITYAKU": "Water", "WII_TIHOUMURA": "Earth", "DOL_KAIROU": "Plant",
            "DOL_DOUKUTU": "Sky", "DOL_ISEKI": "Plant", "KOG_SETUGEN": "Water", "KOG_SIREN_A": "Water",
            "KOG_ISEKI_A": "Water", "MEN_ISEKI_B": "Fire", "MEN_ISEKI_C": "Water", "MEN_ISEKI_D": "Plant",
            "MEN_ISEKI_E": "Earth", "MEN_ISEKI_F": "Sky", "BAH_KAZAN_B": "Fire", "BAH_KAZAN_D": "Fire"}
RIDE_MONUMENTS = {"DOL_TAIZYU", "DOL_TAKADAI", "KOG_KUREBASU"}   # across a Light Bridge
DIG_KINDS = ("memo spot", "deposit", "fossil spot", "mineral spot")
RANDOM_SPOTS = ("fossil spot", "mineral spot")
COSMOKEY, RIDING = "Cosmokey", "Riding Spectrobe"
ITEM_NAMES = {"TOOL_RIDE_SPECTROBES": RIDING, "TOOL_COSMOBILE": "Cosmobile"}

# ---- script gifts whose step items.py can't see (script, event) -> ("==" or ">=", step) ----
GIFT_STEPS = {
    ("men_sabaku_group_talk", "endrideSpeTips"): ("==", "4.17.2"),
    ("wii_mura_kajiya", "getGlove"): (">=", "1.11.0"),    # blacksmith quest (story line 13)
    ("wii_mura_kajiya", "getShield"): (">=", "2.9.4"),    # and three species: GIFT_SPECIES
    # Lost Memo talks: each is offered only from a later chapter on (the gate around its bindTalk)
    ("wii_mura_smart_man_b", "getMasterMemo"): (">=", "2.0.0"),
    ("wii_sakaba_fat_man_e", "getMasterMemo"): (">=", "3.0.0"),
    ("dol_tyakuriku_kudamono", "getMasterMemo"): (">=", "2.8.3"),
    ("dol_tyakuriku_fisher", "getMasterMemo"): (">=", "3.0.0"),
    ("dol_sontyou_salia", "getMasterMemo"): (">=", "3.0.0"),
    ("kog_tyakuriku_yuki", "getMasterMemo"): (">=", "4.0.0"),
    ("men_iseki_c_group_talk", "talkednealScream"): ("==", "4.7.8"),
    ("men_mura_welk", "getMasterMemo"): (">=", "5.0.0"),
    ("wii_ship_group_talk", "talkPartner08"): ("==", "1.10.1"),
    ("bah_tyakuriku_group_talk", "talkedletsGoWiitera"): ("==", "6.6.1"),
    ("dol_tyakuriku_towl", "getMasterMemo"): (">=", "2.2.0"),     # archipelago.md, Missable checks
    ("dol_tyakuriku_neal", "talkedLetsGo"): (">=", "5.6.0"),
    ("kog_isekimae_neal", "talkedLetsGo"): (">=", "6.2.0"),
    ("kog_tyakuriku_neal", "getMasterMemo"): (">=", "7.0.0"),
    ("sla_f002_scout", "getMasterMemo"): (">=", "6.0.0"),
}
# The blacksmith asks to see these three as a child before he gives the Cosmo Shield (childLine== 44, 60, 55 = 37 + species)
GIFT_SPECIES = {("wii_mura_kajiya", "getShield"): ("S007", "S023", "S018")}
# The four Expansion Cubes: (region, event or dig spot, kind of step, step, script, ItemTable row).
# Their items really arrive on the ship later, with no item box; the checks are where the player
# is told of them (Cubes 1, 2: the box of the preview) or digs them up (Cubes 3, 4), and give the
# placed item there (placed_gifts.py). The ship's own gives (CUBE_GIVES) are no checks.
CUBES = [("WII_MURA", "getVRData", "==", "1.6.6", "wii_mura_group_talk", 155),
         ("WII_SONTYOU", "getMenahutRoute", "==", "3.14.2", "wii_sontyou_group_talk", 156),
         ("BAH_KAZAN_B", "VR_CUBE_01", None, None, "bah_kazan_b", 157),
         ("WII_SANDO", "VR_CUBE_01", None, None, "wii_sando", 158)]
CUBE_DIG_SCRIPTS = {script for _, _, how, _, script, _ in CUBES if how is None}     # Cubes 3 and 4: dig spots
CUBE_GIVES = {("wii_ship_group_talk", "talkPartner07"), ("wii_ship_group_talk", "talkPartner02"),
              ("bah_ship_group_talk", "talkPartner02")}
# Log book checks: from which step awakening counts (after the Lab's tutorial), and the species the new
# game already gives. The most checks there can be: the 28 kinds without it (options.py's highest value).
LOGBOOK_STEP, LOGBOOK_OWNED, LOGBOOK_MOST = "1.4.13", "S005", 27
TUTORIAL_FOSSIL = ("wii_sontyou_group_talk", "showKasekiGet")   # the fossil shuffle changes this gift
# The Cosmobile (the menu tool) is handed out twice. The first time is a check that still hands it
# over, with the placed item on top (placed_gifts.py): so it is no pool item (item_pool). The second
# comes after the goal: not a check, kept as it is (locked).
COSMOBILE = ("wii_iseki_mario", "getCozmolink")
NOT_CHECKS = {("wii_ship_group_talk", "talkPartner14")}
# gifts that become checks once a game patch exists: kept vanilla until then, but they already
# have IDs (ids.py). Empty now: the two Rice Ball gifts were patched (missables.rice_ball_checks).
PATCH_FIRST = set()


def step(text):
    return tuple(int(x) for x in text.split("."))


def step_text(s):
    return ".".join(map(str, s))


def region_of(stage):
    """The region a stage belongs to, or None for story-only and debug stages."""
    if not stage or stage.startswith(NOT_REGIONS[0]) or stage in NOT_REGIONS[1:]:
        return None
    return VERSIONS.get(stage, stage)


def chapter_of(region):
    """The story chapter of a region's planet (WII 1, DOL 2, ... KB 7)."""
    return next((p[4] for p in PLANETS if region.startswith(p[1] + "_")), 1)


# ---- building the table ----

def build_table(facts, options=None, seed=None, doors=None, rules=None, spot_rules=None):
    """The logic table: {"origin", "goal", "options", "regions", "entrances", "locations", "events"}.
    facts: what logic.read_facts() read from the game (or seed_plan.seed_facts() made of it).
    seed: picks which spots are checks with dig_spots_per_area, the species with logbook_checks, and
    the doors with warp_shuffle.
    doors: {door: the area behind it} to use with warp_shuffle instead of drawing them from the seed.
    rules: how many of LATER_RULES it has (None = all), to know an Archipelago seed made before the others.
    spot_rules: those of LATER_RULES that say which dig spots are checks ("out of reach", "new spots"; None = the same as rules),
    for a seed that already has its items: all other rules may be newer than it, but not its list of checks."""
    has = LATER_RULES[:rules]
    spot_rules = has if spot_rules is None else spot_rules
    opts = dict(OPTIONS, **(options or {}))
    unknown = set(opts) - set(OPTIONS)
    if unknown:
        raise ValueError(f"unknown options: {sorted(unknown)}")
    early_entry = None
    # the door options have modules of their own
    if opts["warp_shuffle"] != "off":
        from . import warp_layout       # ".": the same folder, also inside the Archipelago world
        if dropped := warp_layout.settle(opts)[1]:
            raise ValueError("; ".join(f"{name} can't be on: {warp_layout.why_off(name)}" for name in dropped))
        early_entry = warp_layout.early_entry(opts)
    if not early_entry:                 # they do nothing: the table is the one from before these options (fingerprint)
        for name in ("early_entry_one_chapter", "early_entry_no_limit"):
            del opts[name]
    locations, entrances, events, milestones = [], [], [], dict(MILESTONES)
    walls = [wall for wall, known in ((BRIDGE, "bridge"), (ROCK, "rock"), (STONE, "stone")) if known in has]     # way shut until a step: (area, step, spots)
    unknown_walls = {wall[0] for wall in (BRIDGE, ROCK) if wall not in walls}
    for area, at, _ in (BRIDGE, ROCK):
        if area in unknown_walls:
            del milestones[at]
    dug_names = set()

    def add_location(name, region, kind, item, rule, source, check=True):
        if kind in DIG_KINDS and name in dug_names:
            return              # the same spot in another version of the stage (WII_HAKKUTU2)
        dug_names.add(name)
        locations.append({"name": name, "region": region, "kind": kind, "item": item, "rule": rule,
                          "shuffled": check and bool(opts[KIND_OPTION[kind]]), "source": source})

    # regions and load zones
    regions = [ORIGIN, NAV]
    for _number, stage, _exits in facts["stages"]:
        r = region_of(stage)
        if r and r not in regions:
            regions.append(r)
    seen = {}
    for _number, stage, exits in facts["stages"]:
        src = region_of(stage)
        for i, (exit_name, dest, ent_name) in enumerate(exits):
            dst = region_of(dest)
            if not src or not dst or dst == src or (stage, i) in CLOSED:
                continue
            rule = None
            if (stage, i) in GATES and stage not in unknown_walls:
                where, rule = GATES[(stage, i)]
                if dest != where:
                    raise ValueError(f"gate {stage} exit {i} leads to {dest}, not {where}")
                rule = f"Story {rule}" if re.fullmatch(r"[\d.]+", rule) else rule
                if opts["story_exit_items"] and (shard := item_doors.gate_rule(stage, i)):
                    rule = ("all", rule, shard)
            if opts["area_locks"] and (key := item_doors.area_rule(stage, i)):
                rule = key if rule is None else ("all", rule, key)
            name = f"{src}:{exit_name}"
            if name in seen:
                if seen[name] == dst:
                    continue            # the same exit in another version of the stage
                name = f"{name} ({dst})"
            seen[name] = dst
            entrances.append({"name": name, "from": src, "to": dst, "rule": rule,
                              "source": f"{stage} exit {i} {exit_name} -> {dest} {ent_name}"})
    for src, dst, rule, source in SCRIPTED:
        entrances.append({"name": f"{src}:{source}", "from": src, "to": dst, "rule": rule, "source": source})
    entrances.append({"name": f"{ORIGIN}:New Game", "from": ORIGIN, "to": "WII_TYAKURIKU", "rule": None,
                      "source": "a new game (and every save) starts on Wiitera"})
    coords = {c[0]: c for c in facts["coordinates"]} if opts["coordinate_items"] else {}
    chief = facts["chief_script"]
    for planet, _pre, ship, landing, _ch, given in PLANETS:
        entrances.append({"name": f"{ship}:{NAV}", "from": ship, "to": NAV, "rule": None,
                          "source": "ship destination menu"})
        if planet in coords:
            _, n, _row, _given, ready = coords[planet]
            milestones.setdefault(ready, READY_REGIONS[ready])
            entrances.append({"name": f"{NAV}:{planet}", "from": NAV, "to": landing,
                              "rule": ("all", f"{planet} Coordinates", f"Story {ready}"),
                              "source": "landing-area table 0x805F30C0; route opens on the ship "
                                        "(coordinates.py)"})
            event = facts["chief_events"][str(n)]
            add_location(f"WII_SONTYOU {planet} Coordinates ({event})", "WII_SONTYOU", "gift",
                         f"{planet} Coordinates", f"Story {given}", f"{chief}: {event}")
            continue
        entrances.append({"name": f"{NAV}:{planet}", "from": NAV, "to": landing,
                          "rule": f"{planet} Coordinates" if given else None,
                          "source": "landing-area table 0x805F30C0 (area-warp.md)"})
        if given:
            events.append({"name": f"WII_SONTYOU {planet} Coordinates", "region": "WII_SONTYOU",
                           "item": f"{planet} Coordinates", "rule": f"Story {given}",
                           "source": "wii_sontyou_group_talk enableRoute"})

    # fixed dig spots and (optionally) the first dig at random spots
    pools = facts["pools"]
    pool_regions = {}
    no_way_in = {(CLOSED_CAVE[0], n) for n in CLOSED_CAVE[1]} if "out of reach" in spot_rules else ()
    early = {(region_of(stage), name) for stage, rows in facts["spots"].items() if stage not in LATE_VERSIONS
             for name, _, _, active, _ in rows if active}
    for stage, rows in facts["spots"].items():
        region = region_of(stage)
        if not region:
            continue
        for name, prop, row, active, item in rows:
            if not active or (region, name) in no_way_in:
                continue
            need = f"Child: {prop}" if prop else None
            if region == FAR_DEPOSITS and name.startswith("MIN_K_") and "out of reach" in has:
                need = WATER_FLYER
            late = None if (region, name) in early else LATE_VERSIONS.get(stage)
            late = next((at for area, at, far in walls if stage == area and name in far), late)
            rule = need if not late else f"Story {late}" if not need else ("all", f"Story {late}", need)
            source = f"{stage} {name}, TreasureTable {row}"
            if name.startswith("KASEKI_M_") or name.startswith("MIN_K_"):
                kind = "memo spot" if name.startswith("KASEKI_M_") else "deposit"
                label = "memo spot" if kind == "memo spot" else f"deposit {name}"
                add_location(f"{region} {label}", region, kind, item, rule, source)
            elif name.startswith("KASEKI_") and (str(row) in pools or row != STORY_ROW and "new spots" in spot_rules):
                if str(row) in pools and ((region, row, need) not in pool_regions or not late):    # a spot that is on earlier wins
                    pool_regions[(region, row, need)] = (stage, rule)
                if opts["fossil_spots"]:
                    add_location(f"{region} {name}", region, "fossil spot", None, rule, source)
            elif re.match(r"MIN_?\d" if "new spots" in spot_rules else r"MIN_\d", name) and opts["mineral_spots"]:
                add_location(f"{region} {name}", region, "mineral spot", None, rule, source)
    if opts["dig_spots_per_area"] < ALL_SPOTS:
        keep_some_spots(locations, opts["dig_spots_per_area"], seed)
    for (region, row, need), (stage, rule) in sorted(pool_regions.items(), key=str):
        events.append({"name": f"{region} fossil pool {row}" + (f" ({need})" if need else ""),
                       "region": region, "item": f"Fossil pool {row}", "rule": rule,
                       "source": f"random fossil spots of {stage}"})

    # script gifts (story, talk, monuments)
    gifts = []
    for stage, gift_kind, label, item, at_step, script, event in facts["gifts"]:
        region = region_of(stage)
        if (script, event) in CUBE_GIVES:
            continue                                  # CUBES below
        if (script, event) == TUTORIAL_FOSSIL:
            item = facts["tutorial_fossil"]
        if (script, event) in GIFT_STEPS:
            how, at = GIFT_STEPS[(script, event)]
        elif at_step:
            how, at = "==", at_step
        else:
            how, at = ">=", f"{chapter_of(region)}.0.0"
        if how == "==":
            milestones.setdefault(at, region)
        gifts.append((region, gift_kind, item, how, at, script, event, label))
    for region, event, how, at, script, row in CUBES:
        if how == "==":
            milestones.setdefault(at, region)
    unused = (set(GIFT_STEPS) | NOT_CHECKS | PATCH_FIRST) - {(g[5], g[6]) for g in gifts}
    if unused:
        raise ValueError(f"GIFT_STEPS / NOT_CHECKS / PATCH_FIRST name no gift: {sorted(unused)}")
    warped = opts["warp_shuffle"] != "off"
    if warped:
        milestones.update(warp_layout.STEP_FROM)
    ordered = sorted(milestones, key=step)

    def story_at_least(at):
        s = step(at)
        return f"Story {next(m for m in ordered if step(m) >= s)}"

    if warped:
        warp_layout.apply_logic(entrances, doors or warp_layout.layout(seed, opts["warp_shuffle"], early_entry),
                                early_entry, story_at_least)

    for region, kind, item, how, at, script, event, label in gifts:
        rule = f"Story {at}" if how == "==" else story_at_least(at)
        if kind == "monument":
            need = [COSMOKEY]
            if region in BARRIERS:
                need.append(f"Child: {BARRIERS[region]}")
            if region in RIDE_MONUMENTS:
                need.append(RIDING)
            add_location(f"{region} Stone Marker", region, "monument", item, ("all", *need),
                         f"{script}: {event}")
        else:
            if species := GIFT_SPECIES.get((script, event)):
                rule = ("all", rule, *(f"Species {s}" for s in species))
            add_location(f"{region} {label} ({event})", region, "gift", item, rule,
                         f"{script}: {event}", check=(script, event) not in NOT_CHECKS | PATCH_FIRST)

    cube = facts["item_names"]
    for region, event, how, at, script, row in CUBES:
        add_location(f"{region} {cube[str(row)]} ({event})", region, "gift", cube[str(row)],
                     f"Story {at}" if how else None, f"{script}: {event}")

    if early_entry:
        free = warp_layout.FREE if "fight doors" in has else warp_layout.FREE_BEFORE if "free checks" in has else {}
        warp_layout.checks_wait(locations + events, story_at_least, free)

    # the first awakening of some kinds of child Spectrobe
    logbook = logbook_species(facts, opts["logbook_checks"], seed)
    for s in logbook:
        add_location(f"WII_SHIP log book {s} {facts['children'][s]}", "WII_SHIP", "log book", None,
                     ("all", f"Story {LOGBOOK_STEP}", f"Species {s}"), f"log book {s}")

    # card codes are never checks: the player types them in by hand

    # story chain, then properties and the goal
    prev = None
    shards = item_doors.milestone_needs(ordered, step) if opts["story_exit_items"] else {}
    if opts["area_locks"]:
        for m, keys in item_doors.area_needs(ordered, step).items():
            shards[m] = shards.get(m, []) + keys
    if warped:                          # the areas move, so the chain names every one the story visits
        visits, shards = warp_layout.scene_events(ordered)
        events += visits
    for m in ordered:
        rule = tuple(x for x in (prev, MILESTONE_NEEDS.get(m), *shards.get(m, ())) if x)
        rule = None if not rule else rule[0] if len(rule) == 1 else ("all", *rule)
        events.append({"name": f"{milestones[m]} Story {m}", "region": milestones[m],
                       "item": f"Story {m}", "rule": rule, "source": "story line 0"})
        prev = f"Story {m}"
    events.append({"name": f"{GOAL_REGION} {GOAL}", "region": GOAL_REGION, "item": GOAL,
                   "rule": f"Story {GOAL_STEP}", "source": "the last boss"})
    elements, starters = facts["elements"], facts["starter_evolved"]
    for p in PROPERTIES:
        for which, idx in (("Child", 0), ("Evolved", 1)):
            fossils = sorted({l["item"] for l in locations if l["item"]
                              and (m := re.match(r"(S\d{3}) ", l["item"]))
                              and elements.get(m.group(1), (None, None))[idx] == p})
            dug = [f"Fossil pool {row}" for row, sp in pools.items()
                   if any(elements.get(s, (None, None))[idx] == p for s in sp)]
            rule = None if which == "Evolved" and p in starters else ("any", *fossils, *dug)
            events.append({"name": f"{which}: {p}", "region": ORIGIN, "item": f"{which}: {p}",
                           "rule": rule, "source": "fossils of that property (evolution.lines)"})
    for s in sorted({s for need in GIFT_SPECIES.values() for s in need} | set(logbook)):
        fossils = sorted({l["item"] for l in locations if l["item"] and l["item"].startswith(f"{s} ")})
        dug = [f"Fossil pool {row}" for row, sp in pools.items() if s in sp]
        events.append({"name": f"Species {s}", "region": ORIGIN, "item": f"Species {s}",
                       "rule": ("any", *fossils, *dug), "source": "fossils of that species"})
    swims = tuple(s for s in FLYERS if elements.get(s, (None,))[0] == FAR_PROPERTY)
    for name, known, species, of in ((FLYER, "flyer", FLYERS, ""), (WATER_FLYER, "out of reach", swims, f" and are {FAR_PROPERTY}")):
        if known not in has:
            continue
        fossils = sorted({l["item"] for l in locations if l["item"] and l["item"].startswith(species)})
        dug = [f"Fossil pool {row}" for row, sp in pools.items() if set(sp) & set(species)]
        events.append({"name": name, "region": ORIGIN, "item": name, "rule": ("any", *fossils, *dug),
                       "source": f"fossils of the children that fly{of}"})
    if "flyer" in has:
        dig = next(e for e in events if e["item"] == f"Story {FLYER_STEP}")
        dig["rule"] = ("all", dig["rule"], FLYER)
    groups = progressive_groups(facts, opts)
    for l in locations:
        l["item"] = progressive_name(l["item"], groups)
    logic = {"origin": ORIGIN, "goal": GOAL, "options": opts, "regions": regions,
             "entrances": entrances, "locations": locations, "events": events,
             "pool": item_pool(locations, opts, facts["card_code_items"]), "progressive": groups}
    need_story_items(logic, {at for at, name in ((MARKER_STEP, "marker step"), (TEAM_STEP, "full team")) if name not in has})
    if opts["zone_blockers"]:
        item_doors.apply_logic(logic)   # pool items no location gives in the unchanged game, and their rules
    if opts["area_locks"]:
        item_doors.apply_areas(logic)
    return logic


def add_later_rules(table):
    """Put LATER_RULES on a finished table made without them (an older build's fill.json), in place. All but "flyer",
    "out of reach" and "new spots": such a table doesn't say which species its fossil pools hold (check_tracker.py has a note for
    the second), the closed cave's spots stay in it, as they may hold items, and the new ones hold none in that build."""
    if any(table["options"].get(name) for name in ("early_entry_one_chapter", "early_entry_no_limit")):
        from . import warp_layout
        warp_layout.free_checks(table)      # before add_rock, which gives the spots behind the rock their own rule back
    add_bridge(table)
    for e in table["events"]:
        if e["item"] == f"Story {MARKER_STEP}" and COSMOKEY not in rule_names(e["rule"]):
            e["rule"] = ("all", e["rule"], COSMOKEY)
        if e["item"] == f"Story {TEAM_STEP}" and CUBE not in rule_names(e["rule"]):
            e["rule"] = ("all", e["rule"], *STORY_NEEDS[TEAM_STEP])
    add_rock(table)
    add_stone(table)


def any_axe(table):
    """Let every axe open the door to the KOG_SHIELD fight, in place: what the game does. For the Tracker tab only: a fill
    and Archipelago count on the Cosmo Axe, so that one is always within reach before the fight."""
    for e in table["entrances"]:
        if (e["from"], e["to"]) == AXE_DOOR and AXE in rule_names(e["rule"]):
            e["rule"] = ("all", *(("any", *AXES) if part == AXE else part for part in e["rule"][1:]))


def add_bridge(table):
    """Put BRIDGE's rule on the far spots of a finished table made without it (an older build's fill.json), in place.
    The step is the first one the table has from there on."""
    area, at, names = BRIDGE
    steps = [e["item"][6:] for e in table["events"] if e["item"].startswith("Story ")]
    late = f"Story {min((s for s in steps if step(s) >= step(at)), key=step)}"
    spots = {f"{area} {'memo spot' if n.startswith('KASEKI_M_') else n}" for n in names} | {f"{area} fossil pool 62"}
    for x in table["locations"] + table["events"]:
        if x["name"] in spots and x["rule"] is None:
            x["rule"] = late


def add_rock(table):
    """Put ROCK's rules into a finished table made without them (an older build's fill.json), in place: on the far spots,
    the exit behind them and, if the table doesn't have it, the story step itself."""
    area, at, names = ROCK
    late, events = f"Story {at}", table["events"]
    if not any(e["item"] == late for e in events):
        n, after = min(((n, e) for n, e in enumerate(events) if e["item"].startswith("Story ") and step(e["item"][6:]) > step(at)),
                       key=lambda found: step(found[1]["item"][6:]))
        rule = after["rule"]            # the step before it, or ("all", that step, items)
        before = rule if isinstance(rule, str) else rule[1]
        after["rule"] = late if isinstance(rule, str) else (*rule[:1], late, *rule[2:])
        events.insert(n, {"name": f"{area} {late}", "region": area, "item": late, "rule": before, "source": "story line 0"})
    far = {f"{area} {n}" for n in names} | {f"{area}:EXIT_ISEKIMAE"}
    for x in table["locations"] + table["entrances"]:
        if x["name"] in far and x["rule"] is None:
            x["rule"] = late


def add_stone(table):
    """Put STONE's rule on the far spots of a finished table made without it (an older build's fill.json), in place. Every
    table has the step; with early entry the spots have the rule already."""
    area, at, names = STONE
    far = {f"{area} {n}" for n in names}
    for l in table["locations"]:
        if l["name"] in far and l["rule"] is None:
            l["rule"] = f"Story {at}"


# ---- log book checks ----

def logbook_species(facts, count, seed):
    """The species ("S004") whose first awakening is a check: `count` of them, picked by the seed
    (own random numbers, so nothing else changes)."""
    every = sorted(set(facts["children"]) - {LOGBOOK_OWNED})
    return sorted(random.Random(f"{seed}-logbook").sample(every, min(count, len(every)))) if count else []


# ---- some dig spots per area ----

def fingerprint(table):
    """A short text that is the same only for the same table (every rule, check, item and option). The
    Archipelago world writes it into its build file; the build compares it with its own (ap_seed.py)."""
    return hashlib.sha256(json.dumps(table, sort_keys=True).encode()).hexdigest()[:16]


def keep_some_spots(locations, count, seed):
    """Take random dig spots out of the table until each region has at most `count` (both kinds
    together). Own random numbers per region: more spots in one area never change another's pick."""
    by_region = {}
    for l in locations:
        if l["kind"] in RANDOM_SPOTS:
            by_region.setdefault(l["region"], []).append(l["name"])
    keep = set()
    for region, names in by_region.items():
        random.Random(f"{seed}-dig-spots-{region}").shuffle(names)
        keep.update(names[:count])
    locations[:] = [l for l in locations if l["kind"] not in RANDOM_SPOTS or l["name"] in keep]


# ---- the story's own items ----

def need_story_items(logic, without=()):
    """The Cosmo Axe at the door to the KOG_SHIELD fight (so for every later story step too), Pedestal Data to evolve,
    and STORY_NEEDS. Logic only, but for the Cosmokey and the first Cube: the game stops nobody who goes on without the others. The axe only while the fight's
    own gift is shuffled: with gifts off the game still gives it in the fight. The unchanged game does too, so its
    playthrough (spheres) starts with it ("vanilla_start")."""
    needs = {at: items for at, items in STORY_NEEDS.items() if at not in without}     # without: steps an older table asks nothing for
    if logic["options"]["battle_slots"]:        # the unchanged game has every slot open, so its playthrough starts with them
        names = logic["progressive"][BATTLE_SLOT]["names"]
        needs["7.2.0"] = (*needs["7.2.0"], names[BATTLE_NEEDED - 1])
        logic["vanilla_start"] = [*names]
    if next(l for l in logic["locations"] if l["source"] == AXE_GIFT)["shuffled"]:
        door = next(e for e in logic["entrances"] if (e["from"], e["to"]) == AXE_DOOR)
        door["rule"] = ("all", door["rule"], AXE)
        logic.setdefault("vanilla_start", []).append(AXE)
    events = {ev["item"]: ev for ev in logic["events"]}
    for at, items in needs.items():
        event = events[f"Story {at}"]
        event["rule"] = ("all", event["rule"], *items)
    for p in PROPERTIES:
        event = events[f"Evolved: {p}"]
        if event["rule"]:                       # None: a starting Spectrobe is already evolved
            event["rule"] = ("all", PEDESTAL, event["rule"])


# ---- progressive items ----

def split_count(item):
    """("5 x Purple Mineral") -> (5, "Purple Mineral"); a plain name has count 1."""
    count, base = re.match(r"(?:(\d+) x )?(.*)$", item).groups()
    return int(count or 1), base


def progressive_groups(facts, opts):
    """{"Progressive X": {"rows": [ItemTable rows in order], "names": [their item names]}} for each
    progressive option that is on. The Coordinates only with coordinate_items (else they are events)."""
    names = facts["item_names"]
    out = {}
    for option, (prog, rows) in PROGRESSIVE.items():
        if opts[option] and (option != "progressive_coordinates" or opts["coordinate_items"]):
            out[prog] = {"rows": list(rows), "names": [names[str(r)] for r in rows]}
    if opts["battle_slots"]:            # every copy is the same row: the game counts them, and the rules name each
        out[BATTLE_SLOT] = {"rows": [BATTLE_ROW] * BATTLE_COPIES, "names": [f"{BATTLE_SLOT} {n + 1}" for n in range(BATTLE_COPIES)]}
    return out


def progressive_name(item, groups):
    """A location's item with its progressive name: "Kogoeria Coordinates" -> "Progressive
    Coordinates", "2 x Expansion Cube" -> "2 x Progressive Expansion Cube"; others unchanged."""
    if not item:
        return item
    count, base = split_count(item)
    for prog, g in groups.items():
        if base in g["names"]:
            return f"{count} x {prog}" if count > 1 else prog
    return item


def can_give(table, item):
    """The names an item can add when found: a progressive item, any of its group's names."""
    count, base = split_count(item)
    g = table.get("progressive", {}).get(base)
    return set(g["names"]) if g else {item}


# The lowest tier: the plain minerals, Lost Memos and Kyptos. The Evolve, Life, Attack and Guard
# Minerals, Rice Balls, weapons, gear and fossils are useful, or needed where some rule asks for them.
LOWEST_TIER = (*(f"{colour} Mineral" for colour in ("Blue", "Green", "Yellow", "Orange", "Pink", "Red", "Purple")), "Lost Memo", "Kyptos")
TIERS = ("needed", "useful", "lowest", "trap")      # Archipelago: progression, useful, filler, trap


def needed_names(table):
    """Every item name some rule of the table asks for, and the goal."""
    return {GOAL}.union(*(rule_names(x["rule"]) for x in table["entrances"] + table["locations"] + table["events"]))


def item_tier(table, item, needed=None):
    """"needed", "useful" or "lowest" (one of our own items, no trap). needed: needed_names(table), if you have it.
    Of the COPIES_NEEDED items every copy is "needed" here; the spare ones are only useful (world.py, item_tiers)."""
    if can_give(table, item) & (needed_names(table) if needed is None else needed):
        return "needed"
    return "lowest" if is_lowest(item) else "useful"


def is_lowest(item):
    """Whether one of our own items is of the lowest tier, by its name (no rule asks for one)."""
    return any(word in item for word in LOWEST_TIER)


def shows_box(item, tier=None):
    """Whether finding an item shows its item box: not for the lowest tier and traps, whatever game they are for.
    tier: what the seed file says (TIERS); without it, an item of our own game goes by its name.
    Not asked where always_card() is true: there everything has one."""
    return tier in ("needed", "useful") if tier else not is_lowest(item)


def always_card(location):
    """Whether this check shows an item box for any item, the lowest tier and traps too: every gift and every Stone Marker.
    Expansion Cubes 3 and 4 are dug up, so they aren't gifts here."""
    return location["kind"] == "monument" or location["kind"] == "gift" and location["source"].partition(":")[0] not in CUBE_DIG_SCRIPTS


def item_tiers(table, placement, spheres):
    """{location name: tier} of a finished fill of our own ({location name: item or None}); an empty check is "lowest".
    Of an item in COPIES_NEEDED only the copies found first in the playthrough (spheres) are needed."""
    needed, out, had = needed_names(table), {}, {}
    order = [l["name"] for sphere in spheres for l in sphere if l["name"] in placement]
    for name in [*order, *(n for n in placement if n not in set(order))]:
        item = placement[name]
        out[name] = item_tier(table, item, needed) if item else "lowest"
        count, base = split_count(item or "")
        if base in COPIES_NEEDED and out[name] == "needed":
            out[name] = "useful" if had.get(base, 0) >= COPIES_NEEDED[base] else "needed"
            had[base] = had.get(base, 0) + count
    return out


def every_items(table):
    """The names held after finding every location's item (progressive copies counted up)."""
    have = set()
    for l in table["locations"]:
        if l["item"]:
            gain(table, have, l["item"])
    return have


def gain(table, have, item):
    """Add a found item to `have` (a set of names). A progressive one ("N x" too) adds the next
    name(s) of its group not yet held, so the k-th copy found counts as the k-th item and rules keep
    naming the items themselves ("Kogoeria Coordinates" = holds 2 Progressive Coordinates)."""
    count, base = split_count(item)
    g = table.get("progressive", {}).get(base)
    if not g:
        have.add(item)
        return
    for _ in range(count):
        nxt = next((n for n in g["names"] if n not in have), None)
        if nxt:
            have.add(nxt)


def item_pool(locations, opts, card_code_items):
    """The items a fill places: one per shuffled location (its vanilla item; None = an empty slot,
    the random dig spots and log book checks), then with battle_slots and search_slots their copies and with card_code_items the 14
    card-code rewards (the codes still give them too): each takes the place room() gives, the slots first. item_doors.settle switches off an option without room. The Cosmobile stays with
    its check (COSMOBILE), so a mineral takes its place."""
    pool = [MAKE_ROOM[0] if l["item"] == ITEM_NAMES["TOOL_COSMOBILE"] else l["item"]
            for l in locations if l["shuffled"]]
    new = [BATTLE_SLOT] * BATTLE_COPIES if opts["battle_slots"] else []
    new += [SEARCH_SLOT] * SEARCH_COPIES if opts["search_slots"] else []
    for item in new + (list(card_code_items) if opts["card_code_items"] else []):
        at = room(pool)
        if at is None and item in (BATTLE_SLOT, SEARCH_SLOT):
            raise ValueError(f"no room in the item pool for the {item} (turn some checks back on)")
        if at is None:
            break
        pool[at] = item
    return pool


def room(pool):
    """Which place of the pool a new item takes: an empty slot, else a MAKE_ROOM mineral (from the larger count), else
    a Lost Memo (only when nothing else is free). None = there is none."""
    if None in pool:
        return pool.index(None)
    mineral = max(MAKE_ROOM, key=pool.count)
    if mineral in pool:
        return pool.index(mineral)
    return next((i for i, item in enumerate(pool) if item.startswith("Lost Memo")), None)


def filler_weights():
    """{item name: weight} of every item an empty slot can become, the stacks as "N x Item"."""
    return {f"{n} x {item}" if n > 1 else item: weight * share
            for item, weight in FILLER_MIX.items() for n, share in STACKS.get(item, {1: 100}).items()}


def random_filler(rng):
    """One item for an empty slot."""
    weights = filler_weights()
    return rng.choices(list(weights), list(weights.values()))[0]


# ---- which items matter to a fill (fill.py and the Archipelago world) ----

# Key items for key_items_anywhere off: Cosmokey, Riding Spectrobe and the planet coordinates
# (coordinate_items: "Progressive Coordinates", or each planet's own with that option off)
KEY_ITEMS = (COSMOKEY, RIDING, PROGRESSIVE["progressive_coordinates"][0],
             *(f"{planet[0]} Coordinates" for planet in PLANETS if planet[5]))
KEY_KINDS = ("gift", "monument")             # where key items may go with key_items_anywhere off
# key_items_important: more items count, and fewer gifts. The items: everything that opens the way
# except the fossils, which are too many for these places.
WAY_ITEMS = {*KEY_ITEMS, PROGRESSIVE["progressive_shards"][0], *item_doors.SHARDS.values(), AXE, "Cosmo Shield", PEDESTAL,
             *COPIES_NEEDED, *item_doors.KEYS, *item_doors.AREA_PASSES}
# The places: every Stone Marker and these 31 gifts. Not the 31 Lost Memo and 7 small mineral and Rice Ball gifts.
IMPORTANT_GIFTS = frozenset((
    # they give a key item in the unchanged game
    "WII_SONTYOU Doldogo Coordinates (showGetDoldogoRoute)", "WII_SONTYOU Kogoeria Coordinates (showGetKogoeriaRoute)",
    "WII_SONTYOU Menahat Coordinates (showgGetMenahutRoute)", "WII_SONTYOU Slayso Coordinates (showgGetSlaysorRoute)",
    "WII_SONTYOU Bahmud Coordinates (showgGetSlaysorRoute)",
    "DOL_BOSS Shard (getKaioPart)", "KOG_BOSS Shard (getKaioPart)", "MEN_KAKERA Shard (getKaioPart)",
    "SLA_TOWER_TOP Shard (getKaioPart)", "BAH_TYAKURIKU Shard (talkedletsGoWiitera)",
    "KOG_KAMUTOGA Cosmokey (getMasterLicence)", "MEN_SABAKU Riding Spectrobe (endrideSpeTips)",
    "KOG_SHIELD Cosmo Axe (Cutin2)", "WII_MURA Cosmo Shield (getShield)", "WII_DOUKUTU Pedestal Data (getSaidanData)",
    "WII_MURA Expansion Cube (getVRData)", "WII_SONTYOU Expansion Cube (getMenahutRoute)",
    "BAH_KAZAN_B Expansion Cube (VR_CUBE_01)", "WII_SANDO Expansion Cube (VR_CUBE_01)",
    # a tool or weapon
    "WII_ISEKI Cosmobile (getCozmolink)", "WII_MURA Cosmo Lance (getLance)", "WII_MURA Cosmo Glove (getGlove)",
    "KOG_KAMUTOGA Cosmo Blaster (getGun)", "MEN_MURA Blueprints (getInputCube)",
    # a story fossil
    "WII_SONTYOU S003 Torgapod (showKasekiGet)", "WII_DOUKUTU S001 Zenpod (cleaned fossil) (showGetFlashedKaseki)",
    "DOL_ISEKI S025 Zappod (cleaned fossil) (showGetFlashedKaseki)", "KOG_KAMUTOGA S017 Pepepod (cleaned fossil) (showGetFlashedKaseki)",
    "KOG_KUREBASU S008 Ukapod (cleaned fossil) (showGetFlashedKaseki)", "MEN_KAKERA S021 Shimapod (cleaned fossil) (showGetFlashedKaseki)",
    "SLA_TOWER_002 S012 Tamapod (cleaned fossil) (showGetFlashedKaseki)"))


def progression(table):
    """Items of the pool some rule names (AP: progression); the rest of the pool is filler."""
    events = {ev["item"] for ev in table["events"]}
    names = set().union(*(rule_names(x["rule"])
                          for x in table["entrances"] + table["locations"] + table["events"]))
    return {i for i in table["pool"] if i and can_give(table, i) & (names - events)}


def is_key(item):
    """A key item (KEY_ITEMS), also as "N x" copies ("2 x Progressive Coordinates")."""
    return bool(item) and split_count(item)[1] in KEY_ITEMS


def opens_way(item):
    """A key item for key_items_important (WAY_ITEMS), also as "N x" copies."""
    return bool(item) and split_count(item)[1] in WAY_ITEMS


def is_important(location):
    """An important place for key_items_important: a Stone Marker or one of IMPORTANT_GIFTS."""
    return location["kind"] == "monument" or location["name"] in IMPORTANT_GIFTS


def held_back(item, opts):
    """Whether the key item options keep this item to some of the checks. opts: key_items_anywhere, key_items_important."""
    if opts["key_items_important"]:         # it wins, as in item_doors.settle
        return opens_way(item)
    return is_key(item) and not opts["key_items_anywhere"]


def may_hold(location, item, opts):
    """Whether these options let this check hold this item."""
    if not held_back(item, opts):
        return True
    return is_important(location) if opts["key_items_important"] else location["kind"] in KEY_KINDS


# ---- checking ----

def passes(rule, have):
    """Does a rule hold with these items/events?"""
    if rule is None:
        return True
    if isinstance(rule, str):
        return rule in have
    op, *parts = rule
    if op == "all":
        for p in parts:                     # plain loops: this is asked millions of times
            if not (p in have if isinstance(p, str) else passes(p, have)):
                return False
        return True
    if op == "any":
        for p in parts:
            if p in have if isinstance(p, str) else passes(p, have):
                return True
        return False
    raise ValueError(f"unknown rule {rule!r}")


def rule_names(rule):
    """Every item or event name a rule mentions."""
    if rule is None:
        return set()
    if isinstance(rule, str):
        return {rule}
    return set().union(*(rule_names(p) for p in rule[1:]))


def sweep(logic, have, known=()):
    """(reachable regions, items + events) from the origin with these items: AP's breadth-first
    search, repeated while events add more. known: regions already reached with fewer items."""
    have = set(have)
    regions = {logic["origin"], *known}
    ways, events = logic["entrances"], logic["events"]
    while True:
        grew, shut, waiting = False, [], []         # only what is still shut is looked at again
        for e in ways:
            if e["to"] in regions:
                continue
            if e["from"] in regions and passes(e["rule"], have):
                regions.add(e["to"])
                grew = True
            else:
                shut.append(e)
        for ev in events:
            if ev["item"] in have:
                continue
            if ev["region"] in regions and passes(ev["rule"], have):
                have.add(ev["item"])
                grew = True
            else:
                waiting.append(ev)
        if not grew:
            return regions, have
        ways, events = shut, waiting


def reachable(logic, regions, have):
    return [l for l in logic["locations"] if l["region"] in regions and passes(l["rule"], have)]


def check(logic):
    """Problems as text lines (empty = fine): with every item every location is reachable, every
    region too, the goal is reached, and every name a rule uses exists."""
    problems = []
    every_item = every_items(logic)
    for i in filter(None, logic.get("pool", ())):                               # + pool-only items (zone blockers)
        gain(logic, every_item, i)
    regions, have = sweep(logic, every_item)
    names = every_item | {ev["item"] for ev in logic["events"]}
    for x in logic["entrances"] + logic["locations"] + logic["events"]:
        for n in rule_names(x["rule"]) - names:
            problems.append(f"{x['name']}: rule names {n!r}, which nothing gives")
    for r in logic["regions"]:
        if r not in regions:
            problems.append(f"region not reachable: {r}")
    got = {l["name"] for l in reachable(logic, regions, have)}
    for l in logic["locations"]:
        if l["name"] not in got:
            problems.append(f"location not reachable: {l['name']} (needs {l['rule']})")
    if logic["goal"] not in have:
        problems.append("goal not reached with every item")
    for kind in ("regions", "entrances", "locations", "events"):
        all_names = [x if kind == "regions" else x["name"] for x in logic[kind]]
        for n in {n for n in all_names if all_names.count(n) > 1}:
            problems.append(f"{kind}: name used twice: {n}")
    return problems


def spheres(logic):
    """The unchanged game: [[locations found in sphere 1], [sphere 2], ...] collecting each
    location's vanilla item, and whether the goal is reached. "vanilla_start": items the unchanged
    game behaves as if held (zone_blockers: no doors there; need_story_items: the axe is given in the fight); fill.placed clears it."""
    have, found, out = set(logic.get("vanilla_start", ())), set(), []
    while True:
        regions, have = sweep(logic, have)
        new = [l for l in reachable(logic, regions, have) if l["name"] not in found]
        if not new:
            return out, logic["goal"] in have
        out.append(new)
        for l in new:
            found.add(l["name"])
            if l["item"]:
                gain(logic, have, l["item"])
