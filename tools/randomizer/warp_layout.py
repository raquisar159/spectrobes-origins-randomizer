"""Warp shuffle, the part without the game: the doors, a seed's layout and its logic (library).

What it does:
  layout(seed, mode) draws which area lies behind each of the 36 doors and keeps only what the story
  can be finished with (problems()). scene_events() and apply_logic() put a layout into the logic
  table. The build's part (stage lists, scripts, messages) is warp_shuffle.py, which describes the
  option itself. early (None, "one_chapter" or "no_limit") is the options early_entry_*: areas may be
  entered before their own story step.

How to use:
  from randomizer import warp_layout
  warp_layout.layout(7, "across_planets")    {(area, exit n): the area behind it}

Notes:
  apworld.py copies this file into the Archipelago world, so it may only import Python's own
  modules, and must also run on Archipelago's Python (3.11 or newer). The same seed must keep
  giving the same doors in both. Doc: docs/randomizer/warp-shuffle.md.
"""
import random
from functools import lru_cache

MODES = ("off", "within_planet", "across_planets")
CONFLICTS = ("story_exit_items", "zone_blockers", "area_locks")
EARLY_OPTIONS = {"early_entry_one_chapter": "one_chapter", "early_entry_no_limit": "no_limit"}      # only one at a time
UPPER = "KOG_DOUKUTU upper"
SWAPS = 4000                    # tries per seed (more doesn't mix it further: --measure)

# door (area, exit n) -> (the area behind it in the game, the step at which this door opens with the
# shuffle on; None = open as soon as you can stand in front of it)
DOORS = {
    ("WII_HASI", 1): ("WII_SOUGEN", "1.7.0"),
    ("WII_SOUGEN", 1): ("WII_HUZITYAKU", None),
    ("WII_SOUGEN", 2): ("WII_TIHOUMURA", "4.17.2"),     # Light Bridge (BY_ITEM): the step of the item's gift
    ("WII_HUZITYAKU", 1): ("WII_DOUKUTU", "1.8.0"),
    ("WII_TIHOUMURA", 1): ("WII_SANDO", "7.2.0"),       # King Gate
    ("WII_SANDO", 1): ("WII_KYOKUGEN", None),
    ("DOL_KAIROU", 1): ("DOL_TAIZYU", None),
    ("DOL_TAIZYU", 1): ("DOL_MEGUMI", None),
    ("DOL_TAIZYU", 2): ("DOL_TAKI", None),
    ("DOL_TAIZYU", 3): ("DOL_NUMA", None),
    ("DOL_TAIZYU", 4): ("DOL_ISEKI", None),
    ("DOL_NUMA", 1): ("DOL_DOUKUTU", "2.4.5"),          # a dig that is a story step
    ("DOL_DOUKUTU", 1): ("DOL_TAKADAI", None),
    ("KOG_TYAKURIKU", 0): ("KOG_SETUGEN", None),
    ("KOG_TYAKURIKU", 1): ("KOG_KUREBASU", None),
    ("KOG_TYAKURIKU", 2): ("KOG_KAMUTOGA", None),
    ("KOG_SETUGEN", 1): ("KOG_DOUKUTU", None),
    ("KOG_DOUKUTU", 3): ("KOG_SIREN_A", "3.3.3"),       # upper level
    ("KOG_SIREN_A", 1): ("KOG_SIREN_B", None),
    ("KOG_SIREN_B", 1): ("KOG_ISEKIMAE", "3.7.0"),      # behind the rock dug away at 3.6.x
    ("KOG_ISEKIMAE", 1): ("KOG_HEKIGA", None),
    ("KOG_HEKIGA", 1): ("KOG_ISEKI_A", None),
    ("KOG_ISEKI_A", 1): ("KOG_ISEKI_B", None),
    ("MEN_TYAKURIKU", 1): ("MEN_MURA", None),
    ("MEN_MURA", 1): ("MEN_SABAKU", "4.2.0"),
    ("MEN_SABAKU", 1): ("MEN_ISEKI_A", None),
    ("MEN_SABAKU", 2): ("MEN_ISEKI_B", None),
    ("MEN_SABAKU", 3): ("MEN_ISEKI_C", None),
    ("MEN_SABAKU", 4): ("MEN_ISEKI_D", None),
    ("MEN_SABAKU", 5): ("MEN_ISEKI_E", None),
    ("MEN_SABAKU", 6): ("MEN_ISEKI_F", None),
    ("MEN_SABAKU", 7): ("MEN_KAKERA", "4.16.0"),
    ("BAH_TYAKURIKU", 1): ("BAH_KAZAN_A", None),
    ("BAH_KAZAN_A", 1): ("BAH_KAZAN_B", None),
    ("BAH_KAZAN_B", 1): ("BAH_KAZAN_C", "6.2.0"),       # behind the rooms of section 6.2
    ("BAH_KAZAN_C", 1): ("BAH_KAZAN_D", "6.3.0"),
}

# The step at which the unchanged game first lets you into each area: its door stays shut until then.
# None: the way there needs an item, not a step (Ancient Village: the Light Bridge).
ENTER = {
    "WII_SOUGEN": "1.7.0", "WII_HUZITYAKU": "1.7.0", "WII_DOUKUTU": "1.8.0", "WII_TIHOUMURA": None,
    "WII_SANDO": "7.2.0", "WII_KYOKUGEN": "7.2.0",
    "DOL_TAIZYU": "2.1.0", "DOL_MEGUMI": "2.2.0", "DOL_TAKI": "2.3.0", "DOL_NUMA": "2.4.0",
    "DOL_DOUKUTU": "2.4.5", "DOL_TAKADAI": "2.5.0", "DOL_ISEKI": "2.5.4",
    "KOG_SETUGEN": "3.0.0", "KOG_KAMUTOGA": "3.0.0", "KOG_DOUKUTU": "3.2.0", "KOG_KUREBASU": "3.3.0",
    "KOG_SIREN_A": "3.3.3", "KOG_SIREN_B": "3.3.3", "KOG_ISEKIMAE": "3.7.0", "KOG_HEKIGA": "3.8.0",
    "KOG_ISEKI_A": "3.9.0", "KOG_ISEKI_B": "3.10.0",
    "MEN_MURA": "4.0.0", "MEN_SABAKU": "4.2.0", "MEN_ISEKI_A": "4.3.0", "MEN_ISEKI_B": "4.5.0",
    "MEN_ISEKI_C": "4.7.0", "MEN_ISEKI_D": "4.9.0", "MEN_ISEKI_E": "4.11.0", "MEN_ISEKI_F": "4.13.0",
    "MEN_KAKERA": "4.16.0",
    "BAH_KAZAN_A": "6.1.0", "BAH_KAZAN_B": "6.1.3", "BAH_KAZAN_C": "6.3.0", "BAH_KAZAN_D": "6.4.0",
}

# the section in which a ruin's door is a puzzle to solve; door 4 has none
OWN_PUZZLE = {("MEN_SABAKU", n): s for n, s in ((1, "4.2"), (2, "4.4"), (3, "4.6"), (5, "4.10"), (6, "4.12"))}

# doors the story counts (atExit in the area's script): the step at which you walk through
TRIGGERS = {("WII_HASI", 1): "1.7.0", ("WII_SOUGEN", 1): "1.7.1", ("DOL_DOUKUTU", 1): "2.4.7",
            ("KOG_SETUGEN", 1): "3.1.0", ("KOG_HEKIGA", 1): "3.8.2", ("KOG_ISEKI_A", 1): "3.9.1",
            ("BAH_KAZAN_B", 1): "6.2.0", ("BAH_KAZAN_C", 1): "6.3.0"}

# where the story takes place, step by step, in the areas that move
SCENES = [tuple(line.split()) for line in """
1.7.1 WII_SOUGEN      1.7.2 WII_HUZITYAKU   1.8.0 WII_DOUKUTU
2.1.0 DOL_TAIZYU      2.2.0 DOL_MEGUMI      2.3.0 DOL_TAIZYU      2.3.1 DOL_TAKI        2.4.0 DOL_TAIZYU
2.4.1 DOL_NUMA        2.4.7 DOL_DOUKUTU     2.5.0 DOL_TAKADAI     2.5.4 DOL_TAIZYU      2.6.0 DOL_ISEKI
3.1.0 KOG_SETUGEN     3.2.0 KOG_DOUKUTU     3.2.11 KOG_KAMUTOGA   3.3.0 KOG_KUREBASU    3.3.7 KOG_SETUGEN
3.3.8 KOG_KUREBASU    3.3.12 KOG_KAMUTOGA   3.4.0 KOG_KAMUTOGA    3.5.0 KOG_KAMUTOGA    3.6.0 KOG_KUREBASU
3.6.3 KOG_SIREN_B     3.7.0 KOG_ISEKIMAE    3.8.0 KOG_HEKIGA      3.9.0 KOG_ISEKI_A     3.10.0 KOG_ISEKI_B
3.12.0 KOG_KAMUTOGA
4.1.0 MEN_MURA        4.2.0 MEN_SABAKU      4.3.0 MEN_ISEKI_A     4.4.0 MEN_SABAKU      4.5.0 MEN_ISEKI_B
4.6.0 MEN_SABAKU      4.7.0 MEN_ISEKI_C     4.8.0 MEN_SABAKU      4.8.3 MEN_MURA        4.8.9 MEN_SABAKU
4.9.0 MEN_ISEKI_D     4.10.0 MEN_SABAKU     4.11.0 MEN_ISEKI_E    4.12.0 MEN_SABAKU     4.13.0 MEN_ISEKI_F
4.16.0 MEN_KAKERA     4.17.3 MEN_MURA
6.1.0 BAH_KAZAN_A     6.2.0 BAH_KAZAN_B     6.3.0 BAH_KAZAN_C     6.4.0 BAH_KAZAN_D
7.1.0 WII_TIHOUMURA   7.2.0 WII_SANDO       7.2.6 WII_KYOKUGEN
""".replace("   ", "\n").splitlines() if line.strip()]

# doors that open with an item, wherever the story stands
BY_ITEM = {("WII_SOUGEN", 2): "Riding Spectrobe"}

# where the player is when a step comes that lets them into the next area (the logic's story chain
# otherwise puts some of these in the very area that waits for them)
STEP_FROM = {"1.7.0": "WII_HASI", "2.5.0": "DOL_DOUKUTU", "3.2.0": "KOG_SETUGEN", "3.7.0": "KOG_SIREN_B",
             "3.9.0": "KOG_HEKIGA", "3.10.0": "KOG_ISEKI_A", "4.16.0": "MEN_SABAKU", "6.2.0": "BAH_KAZAN_A", "6.3.0": "BAH_KAZAN_B",
             "6.4.0": "BAH_KAZAN_C"}

# where each planet's doors begin, and from which step the player can stand there
ROOTS = {"WII_HASI": "1.5.0", "DOL_KAIROU": "2.1.0", "KOG_TYAKURIKU": "3.0.0", "MEN_TYAKURIKU": "4.0.0",
         "BAH_TYAKURIKU": "6.0.0"}
# the one way between two of these areas that isn't shuffled: (from, to, step it opens)
FIXED = (("KOG_KUREBASU", UPPER, "3.3.3"),)

# ---- early entry (options early_entry_*): areas without their own step ----

# these keep it (ENTER): the story's first visit there can't wait for a player who has already been in
KEEP_STEP = ("WII_DOUKUTU", "WII_KYOKUGEN")
# Ways out of the moving areas into ones that don't move, and the step each one waits for: before it the scripts
# behind them would move the main story on (the ruins' rooftop switches) or start a boss (docs/randomizer/warp-shuffle.md).
INNER = {("DOL_ISEKI", 1): ("DOL_BOSS", "2.6.0"), ("KOG_DOUKUTU", 1): ("KOG_SHIELD", "3.2.0"),
         ("KOG_ISEKI_B", 1): ("KOG_BOSS", "3.10.0"), ("BAH_KAZAN_D", 1): ("BAH_BOSS", "6.4.0"),
         **{(f"MEN_ISEKI_{x}", 1): (f"MEN_ISEKI_{x}_TOP", s) for x, s in zip("ABCDEF", (
             "4.3.3", "4.5.2", "4.7.0", "4.9.0", "4.11.0", "4.13.0"))}}
# areas with a part behind a wall, or a puzzle that rests, until a step: their checks wait for it, but for those in FREE
READY = {"DOL_NUMA": "2.4.5", "DOL_ISEKI": "2.6.0", "KOG_DOUKUTU": "3.3.3", "KOG_SIREN_B": "3.7.0",
         "BAH_KAZAN_B": "6.2.3", "BAH_KAZAN_D": "6.4.3"}


def _mins(*numbers):
    return {f"MIN_{n:02}" for n in numbers}


# the checks of those areas that can be reached from the way in at any step (walked in the game, docs/randomizer/warp-shuffle.md);
# EVERY: all of them. A check that isn't named here waits.
EVERY = "every"
FREE = {"KOG_DOUKUTU": EVERY, "KOG_SIREN_B": EVERY,         # what the rock hides there has its own rule (logic_table.ROCK)
        "DOL_NUMA": {"KASEKI_02", "KASEKI_03", "memo spot", "fossil pool 63", "fossil pool 64",
                     *_mins(*range(1, 36))},      # not across the stone (logic_table.STONE)
        "DOL_ISEKI": _mins(*range(1, 8)),
        # behind the doors that wait: MIN_29, MIN_30 and the Expansion Cube; MIN_28-30 and the Stone Marker
        "BAH_KAZAN_B": {"KASEKI_01", "KASEKI_02", "KASEKI_03", "Stone Marker", "fossil pool 71", *_mins(*range(1, 29))},
        "BAH_KAZAN_D": {"KASEKI_01", "KASEKI_03", "memo spot", "fossil pool 71", *_mins(*range(1, 17), *range(19, 28))}}
# The older FREE: the doors of fights, open until the fight starts, counted as walls (logic_table.LATER_RULES, "fight doors")
FREE_BEFORE = {**FREE, "BAH_KAZAN_B": _mins(1, 2, 3), "BAH_KAZAN_D": set()}
AHEAD = 1                       # one_chapter: how many chapters ahead an area on the way to a scene may be


def step(text):
    """"4.12" or "4.12.7" -> a tuple that compares in story order; None -> before everything."""
    return tuple(int(x) for x in text.split(".")) if text else (0,)


def step_text(s):
    return ".".join(map(str, s))


# ---- drawing a layout ----

VANILLA = {door: area for door, (area, _) in DOORS.items()}
OPENS = {door: step(s) for door, (_, s) in DOORS.items()}
SCENE_STEPS = sorted((step(s), area) for s, area in SCENES)
FIRST_SCENE = {}
for _s, _area in SCENE_STEPS:
    FIRST_SCENE.setdefault(_area, _s)
PUZZLE = {door: step(s) for door, s in OWN_PUZZLE.items()}
PUZZLE_SCENES = [(s, area) for s, area in SCENE_STEPS if s[:2] in PUZZLE.values()]


def own_step(area, early=None):
    """The step (tuple) an area itself waits for, whichever door leads there."""
    return (0,) if early and area not in KEEP_STEP else step(ENTER[area])


def _shut_until(door, area, early=None):
    if door in TRIGGERS and VANILLA[door] == area:
        return OPENS[door]      # as in the game: walking through it is what brings the step
    return max(OPENS[door], own_step(area, early))


SHUT_UNTIL = {(door, area): _shut_until(door, area) for door in DOORS for area in ENTER}
SHUT_EARLY = {(door, area): _shut_until(door, area, "no_limit") for door in DOORS for area in ENTER}


def shut_until(door, area, early=None):
    """The step (tuple) before which this door doesn't let you into this area."""
    return (SHUT_EARLY if early else SHUT_UNTIL)[door, area]


def _source(door):
    return UPPER if door == ("KOG_DOUKUTU", 3) else door[0]


WAYS = [(door, _source(door), {area: SHUT_UNTIL[door, area] for area in ENTER}) for door in DOORS]
WAYS_EARLY = [(door, _source(door), {area: SHUT_EARLY[door, area] for area in ENTER}) for door in DOORS]
# the chapter an area belongs to: the game first lets you in there, or (Ancient Village) has its first scene there
CHAPTER = {area: (step(s) if s else FIRST_SCENE[area])[0] for area, s in ENTER.items()}
FIXED_WAYS = [(src, area, step(s)) for src, area, s in FIXED]
START = {area: step(s) for area, s in ROOTS.items()}
TRIGGER_STEPS = [(door, step(s)) for door, s in TRIGGERS.items()]


def _never_fine(ways):
    """The (door, area) pairs that no layout can have: the door opens after the area's first scene, or after the
    step it brings itself. One look here settles most tries of _layout."""
    needs = {door: s for door, s in TRIGGER_STEPS}
    return {(door, area) for door, _, until in ways for area, s in until.items()
            if s > FIRST_SCENE.get(area, (99,)) or s > needs.get(door, (99,))}


BY_DOOR, BY_DOOR_EARLY = ({door: (src, until) for door, src, until in ways} for ways in (WAYS, WAYS_EARLY))
NEVER_FINE, NEVER_FINE_EARLY = _never_fine(WAYS), _never_fine(WAYS_EARLY)
FIXED_SOURCE = {area: src for src, area, _ in FIXED_WAYS}
FIXED_STEP = {area: s for _, area, s in FIXED_WAYS}
# (area, the step it has to be open by): the scenes first, as they fail most tries
NEEDED = [*FIRST_SCENE.items(), *((area, (99,)) for area in ENTER if area not in FIRST_SCENE)]
LATEST = dict(NEEDED)
LONGEST_WAY = range(len(DOORS) + len(FIXED_WAYS) + 1)      # more doors than there are: they lead round in a ring


def first_steps(warps, shut=(), early=None):
    """{area: the first step (tuple) at which you can walk in}, without the doors in shut."""
    behind = {}
    for door, src, until in WAYS_EARLY if early else WAYS:
        if door not in shut:
            area = warps[door]
            behind.setdefault(src, []).append((area, until[area]))
    for src, area, s in FIXED_WAYS:
        behind.setdefault(src, []).append((area, s))
    got = dict(START)
    todo = list(got)
    while todo:                 # each area has one way in (a tree), so each is met once
        src = todo.pop()
        for area, need in behind.get(src, ()):
            here = got[src]
            got[area] = here if here > need else need
            todo.append(area)
    return got


def reached(warps, now, early=None):
    """The areas you can walk to when the story stands at `now` (a step as a tuple)."""
    shut = [d for d, section in PUZZLE.items() if section == now[:2]]
    return {area for area, first in first_steps(warps, shut, early).items() if first <= now}


def too_far_ahead(warps):
    """[(scene's step, its area, the area on the way there)] where the story forces the player through an area
    more than AHEAD chapters ahead of the scene (option early_entry_one_chapter). The scene's own area is where
    the story is, so it never counts."""
    source = {area: _source(door) for door, area in warps.items()}
    source.update({area: src for src, area, _ in FIXED_WAYS})
    out = []
    for s, area in SCENE_STEPS:
        at, met = source.get(area), {area}
        while at and at not in met:         # met: an area behind its own door (problems() names it)
            met.add(at)
            if CHAPTER.get(at, 0) - s[0] > AHEAD:
                out.append((s, area, at))
            at = source.get(at)
    return out


def problems(warps, early=None):
    """Why this layout can't be finished, as text lines (empty = it can)."""
    out = [f"{door}: the story needs this door at {s}, but it opens later" for door, s in TRIGGERS.items()
           if shut_until(door, warps[door], early) > step(s)]
    first = first_steps(warps, early=early)
    late = (99,)
    out += [f"{area}: not reachable at all" for area in ENTER if area not in first]    # e.g. behind its own door
    out += [f"{area}: needed at step {step_text(s)}, not reachable until later"
            for area, s in FIRST_SCENE.items() if first.get(area, late) > s]
    if not out:                 # once reached, an area stays reachable, except behind a ruin's puzzle door
        out = [f"{area}: not reachable at step {step_text(s)}" for s, area in PUZZLE_SCENES
               if area not in reached(warps, s, early)]
    if early == "one_chapter":
        out += [f"{at}: on the way to {area} at step {step_text(s)}, more than {AHEAD} chapter ahead"
                for s, area, at in too_far_ahead(warps)]
    return out


def can_be_finished(warps, early=None, moved=()):
    """True if problems(warps) finds nothing. It stops at the first problem: drawing one layout asks this
    about 4000 times, and most tries fail. moved: areas to look at first, where a problem is most likely."""
    if not (NEVER_FINE_EARLY if early else NEVER_FINE).isdisjoint(warps.items()):
        return False
    by_door, door_to, first = BY_DOOR_EARLY if early else BY_DOOR, {area: door for door, area in warps.items()}, dict(START)
    # as first_steps(), but area by area: back door by door to a place whose step is known
    for area, latest in [*((area, LATEST[area]) for area in moved), *NEEDED]:
        if area in first:
            if first[area] > latest:
                return False
            continue
        way, at = [], area
        for _ in LONGEST_WAY:
            if at in first:
                break
            if at in door_to:
                src, until = by_door[door_to[at]]
                need = until[at]
            elif at in FIXED_SOURCE:
                src, need = FIXED_SOURCE[at], FIXED_STEP[at]
            else:
                return False
            if need > latest:
                return False
            way.append((at, need))
            at = src
        else:
            return False
        here = first[at]
        for at, need in reversed(way):
            here = first[at] = here if here > need else need
        if here > latest:
            return False
    for s, area in PUZZLE_SCENES:       # it is reached in time (above), so only a ruin's shut puzzle door can be in the way
        while area not in START:
            door = door_to.get(area)
            if door and PUZZLE.get(door) == s[:2]:
                return False
            area = _source(door) if door else FIXED_SOURCE[area]
    return early != "one_chapter" or not too_far_ahead(warps)


@lru_cache(maxsize=None)
def _layout(seed, mode, early=None):
    warps = dict(VANILLA)
    rng = random.Random(f"{seed}-warps")
    planet = lambda name: name[:3]
    pools = {p: [d for d in DOORS if planet(d[0]) == p] for p in dict.fromkeys(planet(d[0]) for d in DOORS)}
    for _ in range(SWAPS):
        pool = list(DOORS)
        if mode == "within_planet":
            pool = pools[planet(rng.choice(pool)[0])]
        doors = rng.sample(pool, rng.choice((2, 3)))    # 3: some layouts can't be reached by swaps of two
        areas = [warps[d] for d in doors]
        warps.update(zip(doors, areas[1:] + areas[:1]))
        if not can_be_finished(warps, early, areas):
            warps.update(zip(doors, areas))
    return warps


def layout(seed, mode, early=None):
    """{door: the area behind it} for this seed (the same every time)."""
    if mode not in MODES:
        raise ValueError(f"warp_shuffle: {mode!r} is not one of {', '.join(MODES)}")
    if early not in (None, *EARLY_OPTIONS.values()):
        raise ValueError(f"early entry: {early!r} is not one of {', '.join(EARLY_OPTIONS.values())}")
    return dict(VANILLA) if mode == "off" else dict(_layout(str(seed), mode, *([early] if early else [])))


def early_entry(opts):
    """The early entry a build has with these (settled) options: None, "one_chapter" or "no_limit"."""
    if opts.get("warp_shuffle", "off") == "off":
        return None
    return next((kind for name, kind in EARLY_OPTIONS.items() if opts.get(name)), None)


def settle(opts):
    """The options with the ones that can't go together switched off, and their names: the locked doors with the
    shuffle, and early_entry_no_limit when early_entry_one_chapter is on too (the gentler one stays)."""
    off = [name for name in CONFLICTS if opts.get(name)] if opts.get("warp_shuffle", "off") != "off" else []
    off += list(EARLY_OPTIONS)[1:] if all(map(opts.get, EARLY_OPTIONS)) else []
    return {**opts, **{name: False for name in off}}, off


def why_off(name):
    """Why settle() switched this option off."""
    if name in EARLY_OPTIONS:
        return f"{next(iter(EARLY_OPTIONS))} is on too, and only one of the two can be"
    return "its doors are tied to the usual areas, and warp_shuffle moves them"


# ---- logic (logic_table.py calls these when the option is on) ----

def scene_events(ordered):
    """The story's visits to the areas that move, for the logic's story chain: (events, {milestone:
    [names of the visits it needs]}). ordered: the milestone steps (text) in story order."""
    events, needs = [], {}
    for s, area in SCENES:
        before = [m for m in ordered if step(m) <= step(s)]
        after = [m for m in ordered if step(m) > step(s)]
        name = f"Visit {s}"
        events.append({"name": f"{area} {name}", "region": area, "item": name, "rule": f"Story {before[-1]}",
                       "source": "a story scene in this area (warp_shuffle.py)"})
        needs.setdefault(after[0], []).append(name)
    return events, needs


def apply_logic(entrances, warps, early=None, at_least=None):
    """Point the logic's load zones (build_table's list) at the shuffled areas, with their new rules.
    at_least: step text -> the rule "the story has got that far" (needed with early)."""
    by_exit = {}
    for e in entrances:
        if " exit " in e["source"]:
            area, n = e["source"].split(" exit ")
            by_exit[area, int(n.split()[0])] = e
    usual = {exit_: e["to"] for exit_, e in by_exit.items()}    # where each one leads in the game

    def lead(exit_, area):
        e = by_exit[exit_]
        e["to"], e["source"] = area, f"{e['source'].split(' -> ')[0]} -> {area} (warp_shuffle.py)"

    parents = {area: door[0] for door, area in VANILLA.items()}
    for door, area in warps.items():
        if usual[door] != VANILLA[door]:
            raise ValueError(f"{door} leads to {usual[door]} in this game, not to {VANILLA[door]}")
        if area != VANILLA[door]:
            lead(door, area)
            for exit_, to in usual.items():     # the area's way back: to the door you came through
                if exit_[0] == area and to == parents[area]:
                    lead(exit_, door[0])
    for door, area in warps.items():
        parts = [BY_ITEM[door]] if door in BY_ITEM else []
        need = own_step(area, early) if parts else shut_until(door, area, early)
        if need > (0,):
            parts.append(f"Story {step_text(need)}")
        by_exit[door]["rule"] = None if not parts else parts[0] if len(parts) == 1 else ("all", *parts)
    by_exit[("KOG_DOUKUTU", 2)]["rule"] = "Story 3.3.3"     # on the upper level
    for exit_, (area, s) in INNER.items() if early else ():
        if usual[exit_] != area:
            raise ValueError(f"{exit_} leads to {usual[exit_]} in this game, not to {area}")
        by_exit[exit_]["rule"] = both(by_exit[exit_]["rule"], at_least(s))


def both(rule, other):
    """A rule that asks for two rules."""
    return other if rule in (None, other) else ("all", rule, other)


def is_free(entry, free=FREE):
    """True for a check or fossil pool of an area in READY that doesn't wait for its step (FREE)."""
    names = free.get(entry["region"], ())
    return names == EVERY or entry["name"].removeprefix(entry["region"] + " ") in names


def checks_wait(entries, at_least, free=FREE):
    """Early entry: the checks and fossil pools of the areas in READY wait for its step, but for those in FREE.
    entries: the logic's locations and events, before the story's own events join them.
    free: FREE_BEFORE or {} (all of them wait) for a table made before FREE was as it is."""
    for e in entries:
        if e["region"] in READY and not is_free(e, free):
            e["rule"] = both(e["rule"], at_least(READY[e["region"]]))


def free_checks(table):
    """Take the wait off the checks in FREE in a finished table made before it (an older build's fill.json), in place."""
    steps = sorted((e["item"][6:] for e in table["events"] if e["item"].startswith("Story ")), key=step)
    for e in table["locations"] + table["events"]:
        if e["region"] not in READY or e["item"] and e["item"].startswith(("Story ", "Visit ")) or not is_free(e):
            continue
        late = "Story " + next(s for s in steps if step(s) >= step(READY[e["region"]]))
        if e["rule"] == late:
            e["rule"] = None
        elif e["rule"] and e["rule"][0] == "all" and len(e["rule"]) == 3 and e["rule"][2] == late:
            e["rule"] = e["rule"][1]


# ---- for people ----

def changed(warps):
    return [d for d in warps if warps[d] != VANILLA[d]]
