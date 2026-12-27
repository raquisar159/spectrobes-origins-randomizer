"""Per-area enemy features for randomize.py: field fights, and story fights, use other Krawl families.

What it does:
  area_enemies: in each field fight script (btl_<area>, see field_scripts), every enemy family
  is mapped to another family, the same map for the whole script, so an area keeps its number
  of families. Each spawn's CreatureTable row becomes the row of the new family whose base
  level (CreatureTable bytes 16-17) is closest to the old row's, so difficulty stays about the
  same. Only spawns without a changeEnemyLevel (levelled()) need a family with a row that close:
  the others fight at the script's level whatever row they get. The changed scripts go into the patch as SCRIPT/<name>.
  Field fights: Dark Crystals (item 177 forks the area's btl_ script), Slayso's tower floors
  (their "battle" event forks btl_sla_fNNN) and Inception Hill's walk-in fight (its "battle"
  event forks wii_tyakuriku_ev_revenge, which spawns when you walk into BTL_AREA_01). Other
  BTL_AREA boxes only start story, liberation or quest fights, which are left alone, as are
  boss fights (docs/game/enemy-data.md, "How a field fight starts").

  Planet pool (--area-enemy-pool): "any" (all 17 families), "same_planet" (only families that
  the unmodified game's field fights on that planet use) or "other_planets" (only families they
  never use). The planet is the script name's prefix (wii, dol, kog, men, sla, bah, kb).
  Mix (--area-enemy-mix): each spawn command picks its own new family (closest level again),
  instead of one family map per script, so a fight can have more families than before.

  story_enemies: the same rewrite for the fights outside field_scripts(): story, liberation and
  quest fights (story_scripts() says which, and what stays as it is). The pool and mix settings
  count here too; mix gives at most MIX_LIMIT families per block, since these waves are bigger.

How to use:
  through randomize.py --area-enemies and/or --story-enemies (with --area-enemy-pool, --area-enemy-mix);
  not run on its own. Each has its own random stream (seed + "-area-enemies" / "-story-enemies"), so
  turning one on doesn't change any other feature's result.

Notes:
  Pool: the 17 normal families E000-E016, creature rows 21-112 only. The big one-size enemies
  E017-E025 (only in story/quest fights) and bosses (rows 1-19) are never added. But --cross-family
  can turn a normal row into a big enemy; story fights then leave out the rows of WALL_STRAYS.
  Runs after the ActorTable shuffles, and the spoiler names what really spawns: the actor now
  in each row (docs/game/enemy-data.md, "Per-area enemies").
"""
import functools
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
from randomizer.gamedata import OUT_FILES, ActorTable, game_file
from randomizer.spawns import script_label
from research.script_ops import Script, game_script, script_names

ROW = 56                                   # CreatureTable row size; rows start at 0x20
SPAWN_COMMANDS = {0x1F, 0x20, 0x21, 0x22, 0x2B}   # addEnemy*: arg 1 is the creature row
LEVEL = 0x48                               # changeEnemyLevel(handle, level): sets an absolute level
RESERVE = 0x23                             # reserveEnemy: a big (boss) enemy; such scripts are kept
FORK = 0x08                                # forkScript(event): runs the script the event id names
ITEM_COUNT_ROSE, ATTRACT_ITEM = 0x50, 177  # itemCountRose(177): a Dark Crystal was dug
WALK_IN_FIGHT = "_ev_revenge"              # a "battle" event's fork ending so: a repeatable walk-in fight
POOL_ROWS = range(21, 113)                 # normal enemy rows; 113+ are other things or copies
POOL_FAMILIES = {f"E{n:03d}" for n in range(17)}
LEVEL_GAP = 5                              # a new family should have a row this close to each old row
PLANETS = {"wii": "Wiitera", "dol": "Doldogo", "kog": "Kogoeria", "men": "Menahut",
           "sla": "Slayso", "bah": "Barmudo", "kb": "Krawl Ball"}   # script-name prefix: planet
POOLS = ("any", "same_planet", "other_planets")
# Story fights that stay as they are (docs/game/enemy-data.md, "Story, liberation and quest fights"):
STORY_KEEP = {"kog_shield_ev_liberation",  # Samzaras: waits for an action (enemyAction1A) others may never do
              "zako_test"}                 # the developers' test script, not in the real game
STORY_KEEP_PREFIXES = ("wii_siren_tutorial",   # training: checks what the player does to these enemies
                       "btl_e3_")               # the E3 demo's areas, not in the real game
# Big enemies that keep away from the player, so one that got through a wall (a jump can do that) doesn't come
# back, and a story fight only ends when all are beaten (docs/game/enemy-data.md, "Enemies behind a wall"):
WALL_STRAYS = {"E018", "E021", "E023", "E025"}   # Sardogan/Pygodan, Pentagos, Grapatar, Thundorix
MIX_LIMIT = 4                              # story fights with mix: families per block (the game's own blocks reach 4 too)


def creature_rows(db):
    """{creature row: (actor row, base level)} from CreatureTable as it is in db now."""
    ct = bytes(db.table("CreatureTable"))
    count = struct.unpack(">I", ct[4:8])[0]
    return {r: (struct.unpack(">I", ct[0x20 + r * ROW:0x24 + r * ROW])[0],
                struct.unpack(">H", ct[0x20 + r * ROW + 16:0x20 + r * ROW + 18])[0])
            for r in range(count)}


def _cond_has_attract(s, cx, depth=0):
    """True if condition cx is, or contains (and/or/not), itemCountRose(177)."""
    if not 0 <= cx < len(s.conds) or depth > 20:
        return False
    op, args = s.conds[cx]
    if op == ITEM_COUNT_ROSE:
        return args == [ATTRACT_ITEM]
    if op in (0x02, 0x03, 0x04):           # not, and, or
        return any(_cond_has_attract(s, a, depth + 1) for a in args)
    return False


def _forks(s, bx):
    """Names of the scripts forked anywhere inside block bx (following if/else)."""
    out, todo, seen = [], [bx], set()
    while todo:
        b = todo.pop()
        if not 0 <= b < len(s.blocks) or b in seen:
            continue
        seen.add(b)
        for c in s.blocks[b]:
            op, args = s.cmds[c]
            if op == 0:
                todo += args[1:]
            elif op == FORK and args[0] in s.names:
                out.append(s.names[args[0]])
    return out


def field_scripts():
    """{script name: parsed Script} for every field fight script on the disc.

    Found from the area scripts: a btl_ script forked by an event whose condition has
    itemCountRose(177), or by an event named "battle" (Slayso's floors); also a script
    named *_ev_revenge forked by a "battle" event (only wii_tyakuriku_ev_revenge, Inception
    Hill's BTL_AREA_01 fight in chapters 1.4-6; it changes no story state). Scripts with
    reserveEnemy are boss fights (btl_kog_boss_boss, btl_sla_f500_boss, btl_sla_f800_boss)
    and left out; so are names that don't exist on the disc (btl_bah_kazan_b).
    """
    return {name: game_script(name) for name in _field_names()}


@functools.cache
def _field_names():
    names = set()
    for file in script_names():
        try:
            s = game_script(file)
        except (ValueError, struct.error):
            continue
        if not s.has_length_word:           # never loaded by the game (docs/game/scripts.md)
            continue
        for ev, cx, bx in s.events:
            if _cond_has_attract(s, cx) or s.names.get(ev) == "battle":
                names.update(n for n in _forks(s, bx) if n.startswith("btl_"))
            if s.names.get(ev) == "battle":
                names.update(n for n in _forks(s, bx) if n.endswith(WALK_IN_FIGHT))
    return [name for name in sorted(names) if name in script_names()
            and not any(op == RESERVE for op, _ in game_script(name).cmds)]


def planet_of(script_name):
    """The planet prefix (wii, dol...) of a field fight script: btl_dol_numa, wii_tyakuriku_ev_revenge."""
    prefix = script_name.removeprefix("btl_").split("_")[0]
    if prefix not in PLANETS:
        raise ValueError(f"{script_name}: no planet for prefix {prefix!r}")
    return prefix


def spawn_rows(s):
    """[(command offset, creature row)] of every spawn command in a parsed script."""
    return [(off, args[1]) for off, (op, args) in zip(s.cmd_offsets, s.cmds) if op in SPAWN_COMMANDS]


def levelled(s):
    """Offsets of the spawn commands whose enemy gets a changeEnemyLevel later in the same block.
    Their level comes from the script, so their new row's base level doesn't matter (a spawn
    without one fights at its row's base level: docs/game/enemy-data.md)."""
    out = set()
    for b in s.blocks:
        for i, c in enumerate(b):
            op, args = s.cmds[c]
            if op in SPAWN_COMMANDS and any(s.cmds[d][0] == LEVEL and s.cmds[d][1][0] == args[0] for d in b[i + 1:]):
                out.add(s.cmd_offsets[c])
    return out


def home_families(scripts, actor_names, rows):
    """{planet: families its field fights use in the unmodified game} (scripts: field_scripts())."""
    home = {}
    for name, s in scripts.items():
        home.setdefault(planet_of(name), set()).update(family_of(actor_names, rows, r) for _, r in spawn_rows(s))
    return home


def pool_families(pool, planet, home, families):
    """The families a script on `planet` may get under planet pool `pool` (falls back to all if empty)."""
    if pool not in POOLS:
        raise ValueError(f"planet pool {pool!r} is not one of {', '.join(POOLS)}")
    keep = {"any": set(families), "same_planet": home.get(planet, set()),
            "other_planets": set(families) - home.get(planet, set())}[pool] & set(families)
    return sorted(keep) or sorted(families)


def family_of(actor_names, rows, row):
    """The family (E005) of a creature row, by its actor's name in the unshuffled ActorTable."""
    return actor_names[rows[row][0]][:4]


def level_gap(old_rows, family, rows, by_family):
    """How far, at worst, the closest-level rows of `family` are from old_rows' base levels (0 if none)."""
    if not old_rows:
        return 0
    return max(min(abs(rows[r][1] - rows[o][1]) for r in by_family[family]) for o in old_rows)


def nearest(tiers, gap):
    """The families to pick from: those of the first tier (a list of families, best first) that
    come within LEVEL_GAP; if no tier has one, those of the first non-empty tier that come closest."""
    for tier in tiers:
        near = [f for f in tier if gap[f] <= LEVEL_GAP]
        if near:
            return near
    tier = next(t for t in tiers if t)
    return [f for f in tier if gap[f] == min(gap[g] for g in tier)]


def pick_map(old_rows, rows, by_family, rng, pool=None):
    """{old family: new family} for one script. old_rows: {old family: its creature rows here
    whose level counts, i.e. not levelled() (may be empty)}.

    Each old family gets a different new family, not one already in the script (while enough
    others are left). A random pick among those whose rows all come within LEVEL_GAP levels;
    if there are none, among the ones that come closest. pool: the planet pool's families
    (None = all). Order of preference: in the pool and new to the script, in the pool, new to
    the script, any (a fair level beats the pool: a family outside it only when none in it is
    close enough)."""
    pool = set(by_family) if pool is None else set(pool)
    fmap = {}
    for fam in rng.sample(sorted(old_rows), len(old_rows)):
        free = [f for f in sorted(by_family) if f not in fmap.values()]
        new = [f for f in free if f not in old_rows]
        gap = {f: level_gap(old_rows[fam], f, rows, by_family) for f in free}
        tiers = [[f for f in new if f in pool], [f for f in free if f in pool], new, free]
        fmap[fam] = rng.choice(nearest(tiers, gap))
    return fmap


def closest_row(old_row, family, rows, by_family, rng):
    """The row of `family` whose base level is closest to old_row's (ties: a random one)."""
    level = rows[old_row][1]
    best = min(abs(rows[r][1] - level) for r in by_family[family])
    return rng.choice([r for r in by_family[family] if abs(rows[r][1] - level) == best])


def mix_family(old_row, old_family, rows, by_family, rng, pool=None, level_counts=True):
    """A random family for one spawn (mix): in the pool, not old_family while others are left, with a row within
    LEVEL_GAP of old_row's base level if any family has one, else one that comes closest (pool: as
    in pick_map; level_counts=False: the spawn is levelled(), any family will do)."""
    pool = set(by_family) if pool is None else set(pool)
    every = sorted(by_family)
    other = [f for f in every if f != old_family]
    gap = {f: level_gap([old_row] if level_counts else [], f, rows, by_family) for f in every}
    return rng.choice(nearest([[f for f in other if f in pool], [f for f in every if f in pool], other, every], gap))


class Pool:
    """What both features need to know about the enemies in db (after any ActorTable shuffle)."""

    def __init__(self, db):
        self.rows = creature_rows(db)
        self.actors = ActorTable(db.table("ActorTable"))
        pos, size = db.offset("ActorTable")
        self.vanilla = {i: n for i, n, _ in ActorTable(memoryview(db.original)[pos:pos + size]).entries()}
        self.actors_now = {i: n for i, n, _ in self.actors.entries()}
        kind = {i: k for i, _, k in self.actors.entries()}
        self.by_family = {}                      # {family: its creature rows}
        for r in POOL_ROWS:
            a = self.rows[r][0]
            if kind.get(a) == ActorTable.KIND_ENEMY and self.vanilla[a][:4] in POOL_FAMILIES:
                self.by_family.setdefault(self.vanilla[a][:4], []).append(r)
        self.normal_rows = {r for rs in self.by_family.values() for r in rs}

    def family(self, row):
        return family_of(self.vanilla, self.rows, row)

    def leave_out_strays(self):
        """Never pick a row that is a WALL_STRAYS enemy after the shuffles. Returns those rows; without
        --cross-family there are none, and nothing changes."""
        strays = {r for r in self.normal_rows if family_of(self.actors_now, self.rows, r) in WALL_STRAYS}
        kept = {f: [r for r in rs if r not in strays] for f, rs in self.by_family.items()}
        self.by_family = {f: rs for f, rs in kept.items() if rs}
        return strays


def map_rows(p, spawns, fixed, rng, allowed):
    """{command offset: new creature row}, one family map for the whole script.
    spawns: spawn_rows() to change; fixed: levelled() offsets; allowed: the planet pool's families."""
    old_rows = {}
    for off, r in spawns:
        rs = old_rows.setdefault(p.family(r), set())
        if off not in fixed:
            rs.add(r)
    fmap = pick_map({f: sorted(rs) for f, rs in old_rows.items()}, p.rows, p.by_family, rng, allowed)
    new_row = {}
    for old in sorted({r for _, r in spawns}):
        new_row[old] = closest_row(old, fmap[p.family(old)], p.rows, p.by_family, rng)
    return {off: new_row[old] for off, old in spawns}


def mix_rows(p, spawns, fixed, rng, allowed):
    """{command offset: new creature row}, each spawn with a family of its own (mix)."""
    new_at = {}
    for off, old in spawns:
        fam = mix_family(old, p.family(old), p.rows, p.by_family, rng, allowed, off not in fixed)
        new_at[off] = closest_row(old, fam, p.rows, p.by_family, rng)
    return new_at


def write_rows(p, name, data, spawns, new_at, allowed, log):
    """Put the new rows into script `name` (data: its bytes) and add its spoiler line."""
    data = bytearray(data)
    for off, old in spawns:
        struct.pack_into(">i", data, off + 8, new_at[off])   # arg 1 (arg 0 is the handle)
    OUT_FILES[f"SCRIPT/{name}"] = bytes(data)
    pairs = {}
    for off, old in spawns:
        pairs.setdefault(old, []).append(new_at[off])

    def shown(n):                            # what spawns; * = outside the planet pool, for a fair level
        return p.actors.name(p.rows[n][0]) + ("" if p.family(n) in allowed else "*")
    log.append(f"{script_label(name)}: " + ", ".join(
        f"{p.actors.name(p.rows[o][0])} -> " + " / ".join(shown(n) for n in dict.fromkeys(ns))
        + f" (lv {p.rows[o][1]}->" + "/".join(str(p.rows[n][1]) for n in dict.fromkeys(ns)) + ")"
        for o, ns in sorted(pairs.items())))


def area_enemies(db, rng, log, pool="any", mix=False):
    """Map each field script's enemy families to other families (see the header).
    pool: planet pool (POOLS); mix: each spawn picks its own family."""
    p = Pool(db)
    scripts = field_scripts()
    home = home_families(scripts, p.vanilla, p.rows)
    for name, s in scripts.items():
        allowed = set(pool_families(pool, planet_of(name), home, p.by_family))
        spawns = spawn_rows(s)
        new_at = (mix_rows if mix else map_rows)(p, spawns, levelled(s), rng, allowed)
        write_rows(p, name, game_file(f"SCRIPT/{name}"), spawns, new_at, allowed, log)


def story_scripts(normal_rows):
    """{script name: (its bytes, parsed Script)} of the story, liberation and quest fights to change.

    Every script that spawns a normal enemy (normal_rows), except the field fights, boss scripts
    (reserveEnemy), the STORY_KEEP ones and files the game never loads (no length word). The bytes
    are this build's: another feature may have changed the script already (e.g. area_locks.py).
    """
    out, fields = {}, field_scripts()
    for name in script_names():
        if name in fields or name in STORY_KEEP or name.startswith(STORY_KEEP_PREFIXES):
            continue
        changed = OUT_FILES.get(f"SCRIPT/{name}")
        data = changed or game_file(f"SCRIPT/{name}")
        try:
            s = Script(data) if changed else game_script(name)
        except (ValueError, struct.error):
            continue
        if (s.has_length_word and not any(op == RESERVE for op, _ in s.cmds)
                and any(r in normal_rows for _, r in spawn_rows(s))):
            out[name] = (data, s)
    return out


def mix_story_rows(p, s, spawns, fixed, rng, allowed):
    """As mix_rows, but a block of script s gets at most MIX_LIMIT families, counting the enemies
    in it that stay: once it has them, its other spawns take one of those (the closest level)."""
    change, everything, new_at = dict(spawns), dict(spawn_rows(s)), {}
    for block in s.blocks:
        offs = [s.cmd_offsets[c] for c in block if s.cmd_offsets[c] in everything]
        used = {p.family(everything[o]) for o in offs if o not in change}
        used |= {p.family(new_at[o]) for o in offs if o in new_at}      # a command two blocks share
        for off in offs:
            if off not in change or off in new_at:
                continue
            old, fam = change[off], None
            if len(used) >= MIX_LIMIT:
                gap = {f: level_gap([] if off in fixed else [old], f, p.rows, p.by_family)
                       for f in sorted(used & set(p.by_family))}
                fam = rng.choice(nearest([list(gap)], gap)) if gap else None
            fam = fam or mix_family(old, p.family(old), p.rows, p.by_family, rng, allowed, off not in fixed)
            used.add(fam)
            new_at[off] = closest_row(old, fam, p.rows, p.by_family, rng)
    left = [(off, old) for off, old in spawns if off not in new_at]     # commands no block runs
    return new_at | mix_rows(p, left, fixed, rng, allowed)


def story_enemies(db, rng, log, pool="any", mix=False, only_strays=False):
    """area_enemies for the story, liberation and quest fights (story_scripts()). Only normal
    enemies change: big ones (E017-E025) and special copies (rows 218-231) stay. The planet pool
    is the same as area_enemies': by the families of the planet's field fights.
    only_strays: change only the spawns that --cross-family made a WALL_STRAYS enemy (for when
    the option story_enemies is off)."""
    p = Pool(db)
    strays = p.leave_out_strays()
    home = home_families(field_scripts(), p.vanilla, p.rows)
    for name, (data, s) in story_scripts(p.normal_rows).items():
        allowed = set(pool_families(pool, planet_of(name), home, p.by_family))
        spawns = [(off, r) for off, r in spawn_rows(s) if r in (strays if only_strays else p.normal_rows)]
        if not spawns:
            continue
        if mix:
            new_at = mix_story_rows(p, s, spawns, levelled(s), rng, allowed)
        else:
            new_at = map_rows(p, spawns, levelled(s), rng, allowed)
        write_rows(p, name, data, spawns, new_at, allowed, log)
