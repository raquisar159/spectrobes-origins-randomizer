"""Test-only helpers for randomize.py (not randomizer features).

What it does:
  no_enemies (randomize.py --no-enemies): moves two kinds of named points (see
  docs/game/spawn-points.md) 20000 units sideways, far outside the area:
  - every TY_xx point: the black "enemy lure" minerals (TreasureTable row 84, item TOO_TEKIYOSERU,
    "teki yoseru" = attract enemies) that start a fight when picked up.
  - every BTL_xx point (battle areas, e.g. BTL_AREA_01): big trigger boxes; walking inside makes
    field enemies pop in around the player (a script waits on the zone, docs/game/enemy-data.md,
    "How a field fight starts"). Field enemies come from these (see the No Enemies cheat, docs/game/cheats.md). The point sits at (0,0,0); HitFile.move() drags the
    box along. Boss arenas (STAGE_*BOSS*) keep theirs.
  The --warp test aid (load zones lead to one area) and the --menu-test aid (the pause menu's
  Cosmolink Data option becomes a second Mission option: label, help text and action) live here too.
  RICE_TEST (--rice-test): test items for the two Rice Ball checks (missables.rice_ball_checks),
  until the fill places real ones: the tutorial gives a Purple Mineral, the tavern a Blue Mineral.
  DEPOSIT_TEST (--deposit-test): fixed items at five Sunny Grassland deposits (placed_deposits.py),
  one of each kind of give; the spoiler's fill part and fill.json still show the fill's own items.
  sparkle_test (--sparkle-test): plain dig spots close together in Sunny Grassland each get a
  different sparkle (placed_memo_spots.SPARKLES), to compare our sparkles with the game's.
  They all hold a mineral; the area's other plain spots are empty (no sparkle). The spoiler log
  lists which is where.

How to use:
  through randomize.py (--no-enemies, --warp STAGE[:ENTRANCE], --warp-from PLANET, --menu-test, --sparkle-test);
  not run on its own.

Notes:
  ENE_xx spawn points are left alone: story bosses in ordinary areas spawn at
  them. With them moved, a boss such as Dogan at the Dawn Bridge appears out of reach and its fight
  can't be finished. Moving them doesn't stop field enemies anyway.
  No roaming enemies and no Dark Crystals appear. Story
  fights started by scripts still happen, and an area already loaded in a save state keeps its
  enemies until it is entered again.
  Neither of these removes enemies: setting the .STG spawn-slot count to 0,
  and moving the points 5000 units down (enemies probably snap to the ground).
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import struct

from randomizer.gamedata import GAME, MEMORY_PATCHES, OUT_FILES, HitFile, area_stages, stage_hit_path, stage_list

AWAY = 20000.0
RICE_TEST = {"tutorial": ([103], 103), "tavern": ([97], 97)}   # Purple / Blue Mineral
DEPOSIT_TEST = {("WII_SOUGEN", f"MIN_K_{n:02}"): item for n, item in enumerate(
    ("Purple Mineral", "S001 Zenpod", "Progressive Shard", "Progressive Shard", "Galaxy Axe"), 1)}


SPARKLE_STAGE, SPARKLE_CENTRE, SPARKLE_GAP = "WII_SOUGEN", "MIN_10", 40.0
MINERAL_ROW, EMPTY_ROW = 42, 9      # TreasureTable rows: always a mineral; always nothing (no sparkle)


def sparkle_test(log):
    """Give plain spots around SPARKLE_CENTRE, at least SPARKLE_GAP apart, the SPARKLES effects."""
    import math
    from randomizer.memo_sparkle import add_sparkles
    from randomizer.placed_memo_spots import SPARKLES, mark_patch, mark_word
    stg, txt = next(r for r in stage_list() if r[0].endswith(f"STAGE_{SPARKLE_STAGE}.STG"))
    hit = HitFile(GAME / "STAGE" / "Hit" / stage_hit_path(txt))
    raw = bytearray(OUT_FILES.get(stg) or (GAME / stg).read_bytes())
    (count, o2), (_, o3) = (struct.unpack_from(">II", raw, i) for i in (16, 24))
    plain = {}                  # spot name -> index, for the spots any Child can dig
    for i in range(count):
        name = raw[o2 + 56 * i + 24:o2 + 56 * i + 56].split(b"\0")[0].decode("ascii", "replace")
        if name.startswith(("MIN_", "KASEKI_")) and not name.startswith(("MIN_K_", "KASEKI_M_")) \
                and struct.unpack_from(">I", raw, o2 + 56 * i + 12)[0] == 0 and name in hit.points:
            plain[name] = i
    middle, chosen = hit.position(SPARKLE_CENTRE), []
    for name in sorted(plain, key=lambda n: math.dist(hit.position(n), middle)):
        if len(chosen) < len(SPARKLES) and all(
                math.dist(hit.position(name), hit.position(c)) >= SPARKLE_GAP for c in chosen):
            chosen.append(name)
    looks = dict(zip(chosen, SPARKLES))
    for name, i in plain.items():
        row = MINERAL_ROW if name in looks else EMPTY_ROW
        struct.pack_into(">3I", raw, o3 + 28 * i + 8, row, row, row)
        if name in looks:
            struct.pack_into(">I", raw, o2 + 56 * i + 16, mark_word(looks[name]))
            x, y, z = hit.position(name)
            log.append(f"sparkle test: {SPARKLE_STAGE} {name} ({x:.0f}, {y:.0f}, {z:.0f}): "
                       f"effect {looks[name]} {SPARKLES[looks[name]]}")
    OUT_FILES[stg] = bytes(raw)
    add_sparkles()
    MEMORY_PATCHES.update({**mark_patch(), **MEMORY_PATCHES})     # sparkle_hint.py's version stays, if it is there


def no_enemies(db, rng, log):
    """Move every TY_ and BTL_ point 20000 units sideways; boss arenas keep their battle areas (see the header)."""
    boss_hits = {stage_hit_path(txt) for stg, txt in stage_list() if "BOSS" in stg}
    used_hits = {h for stg, txt in stage_list() if (h := stage_hit_path(txt))}
    for hit_rel in sorted(used_hits):
        key = f"STAGE/Hit/{hit_rel}"
        hit = HitFile(GAME / "STAGE" / "Hit" / hit_rel)
        if key in OUT_FILES:            # start from another feature's edit (spawn_shuffle)
            hit.data = bytearray(OUT_FILES[key])
        lures = sorted(n for n in hit.points if n.startswith("TY_"))
        areas = [] if hit_rel in boss_hits else sorted(n for n in hit.points if n.startswith("BTL_"))
        if not lures and not areas:
            continue
        for name in lures + areas:
            x, y, z = hit.position(name)
            hit.move(name, (x + AWAY, y, z + AWAY), hit.rotation(name))
        OUT_FILES[key] = bytes(hit.data)
        log.append(f"{hit_rel}: {len(lures)} enemy-lure minerals, "
                   f"{len(areas)} battle areas moved away")


def stage_number(name):
    """Area number of a stage, from a number ("67") or a name ("SLA_TOWER_001" / "STAGE_SLA_TOWER_001")."""
    if str(name).isdigit():
        return int(name)
    want = "STAGE_" + str(name).upper().removeprefix("STAGE_").removesuffix(".STG") + ".STG"
    for i, (stg, _) in enumerate(area_stages()):
        if stg.endswith("/" + want):
            return i
    raise SystemExit(f"unknown stage {name!r}")


def make_warp(target, entrance=0, planet="01Wiitera"):
    """Test aid (randomize.py --warp): every exit (load zone) of the given planet's areas leads to
    area `target`, entrance `entrance`, so walking through any load zone there takes you to it.

    Exits are section 1 of each STAGE_*.STG: one record per exit, u32 at +8 = destination area
    number (a ScriptTable row, the same number as save +0x10F; gamedata.area_stages) and +12 = entrance index in that
    area's section 0 (e.g. Dawn Bridge's EXIT_SOUGEN -> 10, 1 = Sunny Grassland's ENT_HASI).
    Slayso tower 1F = 67 (STAGE_SLA_TOWER_001), entrance 0 = from the landing.
    """
    def warp(db, rng, log):
        """Point every exit of the chosen planet's areas at the target area and entrance."""
        for stg, txt in stage_list():
            if f"/{planet}/" not in txt:
                continue
            raw = bytearray((GAME / stg).read_bytes())
            count, off = struct.unpack(">II", raw[8:16])
            if not count:
                continue
            first = struct.unpack(">I", raw[4:8])[0]
            offs = {struct.unpack(">I", raw[i + 4:i + 8])[0] for i in range(0, first, 8)} | {len(raw)}
            size = (min(o for o in offs if o > off) - off) // count
            for i in range(count):
                e = off + i * size
                old = struct.unpack(">II", raw[e + 8:e + 16])
                raw[e + 8:e + 16] = struct.pack(">II", target, entrance)
                name = raw[e + 16:e + size].split(b"\0")[0].decode(errors="replace")
                log.append(f"{stg.rsplit('/', 1)[-1]} {name}: area {old[0]} entrance {old[1]} "
                           f"-> area {target} entrance {entrance}")
            OUT_FILES[stg] = bytes(raw)
    return warp


# --menu-test: change what an existing pause-menu option says and does (docs/game/menus.md, "Changing an
# existing option"). Option numbers count from 0: 2 = Mission, 4 = Cosmolink Data.
MENU_RESULT_JUMPS = 0x8063BFAC   # CosmoScene_TopMenuResult's jump table: one code address per result 0-7
MENU_HELP_IDS = 0x8077CF28       # PauseMenu_HelpIds: message id of each option's help line
MENU_ARC = "LAYOUT/cosmo_menu/top_menu/us.arc"   # the US game's English pause-menu layout


def set_string(text_file, index_file, string_id, text):
    """StringEngTable with one string replaced: (new text file, new index file) as bytes.
    String id N (a MessageTable value) is index entry N-1. Index file: 0x20 header (+4 = count),
    then one u32 per string (its offset in the text after the header), in order. Text file: 0x20
    header (+4 = size of the rest), the strings with zeros after each (how many varies), then zeros
    to a multiple of 32 bytes. Every other byte is kept: the new text goes where the old one was
    if it fits before the next string, else at the end of the file with only its index entry moved.
    Room is only what is really free: the next string can have moved to the end itself, and texts of
    append_strings are not in the index."""
    count = struct.unpack(">I", index_file[4:8])[0]
    entry = 0x20 + 4 * (string_id - 1)
    old = struct.unpack(">I", index_file[entry:entry + 4])[0]
    nxt = (struct.unpack(">I", index_file[entry + 4:entry + 8])[0] if string_id < count
           else struct.unpack(">I", text_file[4:8])[0])
    new = text.encode("utf-8") + b"\0"
    body, index = bytearray(text_file[0x20:]), bytearray(index_file)
    end = body.find(b"\0", old)
    while end < len(body) and body[end] == 0:
        end += 1
    nxt = min([nxt, end, *(o for o in struct.unpack(f">{count}I", index_file[0x20:0x20 + 4 * count]) if o > old)])
    if len(new) <= nxt - old:
        body[old:nxt] = new + bytes(nxt - old - len(new))
    else:
        while body.endswith(b"\0\0"):    # drop the end padding (keep the last string's zero)
            body.pop()
        index[entry:entry + 4] = struct.pack(">I", len(body))
        body += new + bytes(-(len(body) + len(new)) % 32)
    head = bytearray(text_file[:0x20])
    head[4:8] = struct.pack(">I", len(body))
    return bytes(head + body), bytes(index)


def append_strings(text_file, texts):
    """(StringEngTable's text file with these texts added at its end, where each starts after the header).
    They get no string id: only code that knows where they start can show them (owner_boxes.py)."""
    body, starts = bytearray(text_file[0x20:]), []
    while body.endswith(b"\0\0"):        # as in set_string
        body.pop()
    for text in texts:
        starts.append(len(body))
        body += text.encode("utf-8") + b"\0"
    body += bytes(-len(body) % 32)
    head = bytearray(text_file[:0x20])
    head[4:8] = struct.pack(">I", len(body))
    return bytes(head + body), starts


def label_texture_offsets(arc):
    """{material name: file offset of its first texture number} for the .brlyt inside a .arc, and
    the layout's texture names in order. Each label picture's material (menu_fntNN) names its
    picture by number in the layout's texture list (txl1), so changing that u16 swaps pictures
    with no change in size: no archive rebuild needed."""
    start = arc.find(b"RLYT")
    b = arc[start:]
    textures, mats = [], {}
    o = 0x10
    for _ in range(struct.unpack(">H", b[0xE:0x10])[0]):
        magic, size = b[o:o + 4], struct.unpack(">I", b[o + 4:o + 8])[0]
        count = struct.unpack(">H", b[o + 8:o + 10])[0]
        if magic == b"txl1":
            base = o + 12
            for k in range(count):
                n = base + struct.unpack(">I", b[base + 8 * k:base + 8 * k + 4])[0]
                textures.append(b[n:b.index(b"\0", n)].decode())
        elif magic == b"mat1":
            for k in range(count):
                m = o + struct.unpack(">I", b[o + 12 + 4 * k:o + 16 + 4 * k])[0]
                if struct.unpack(">I", b[m + 0x3C:m + 0x40])[0] & 0xF:   # has a texture
                    mats[b[m:m + 20].split(b"\0")[0].decode()] = start + m + 0x40
        o += size
    return mats, textures


def make_menu_test(option=4, like=2, help_text="Randomizer test: opens Mission."):
    """Test aid (randomize.py --menu-test): pause-menu option `option` shows option `like`'s label
    picture, a new help line, and opens `like`'s screen. Shows the three ways to change an existing
    option: a string (DB/StringEngTable.bin), a RAM patch of main.dol's data (the result jump
    table), and a same-size byte edit in a layout archive (the label's texture number)."""
    def menu_test(db, rng, log):
        """Make one pause-menu option look and act like another (see make_menu_test)."""
        from randomizer.gamedata import dol_read
        # 1. Help text: the option's message id -> MessageTable row -> string id; rewrite that string.
        msg = struct.unpack(">I", dol_read(MENU_HELP_IDS + 4 * option, 4))[0]
        string_id = struct.unpack(">I", db.table("MessageTable")[0x20 + 4 * msg:0x24 + 4 * msg])[0]
        text, index = set_string((GAME / "DB" / "StringEngTable.bin").read_bytes(),
                                 (GAME / "DB" / "StringEngTableIndex.bin").read_bytes(), string_id, help_text)
        OUT_FILES["DB/StringEngTable.bin"], OUT_FILES["DB/StringEngTableIndex.bin"] = text, index
        log.append(f"help line of option {option}: message 0x{msg:X} -> string {string_id} = {help_text!r}")
        # 2. Action: menu result option+1 jumps through the table; give it `like`'s case.
        target = dol_read(MENU_RESULT_JUMPS + 4 * (like + 1), 4)
        MEMORY_PATCHES[MENU_RESULT_JUMPS + 4 * (option + 1)] = target
        log.append(f"result {option + 1} now runs result {like + 1}'s code at 0x{target.hex().upper()}")
        # 3. Label: point menu_fnt<option>'s material at menu_fnt<like>'s picture. Starts from the
        # us.arc already in OUT_FILES, if a feature made one; the key item tracker's
        # archive is then built on top of this one (tracker.build_arc), so the two combine.
        arc = OUT_FILES.get(MENU_ARC) or (GAME / MENU_ARC).read_bytes()
        OUT_FILES[MENU_ARC] = relabel(arc, option, like)
        log.append(f"label of option {option}: picture menu_fnt{like:02d}.tpl ({MENU_ARC})")
    return menu_test


def relabel(arc, option, like):
    """us.arc (bytes) where pause-menu option `option`'s label shows option `like`'s picture."""
    arc = bytearray(arc)
    mats, textures = label_texture_offsets(arc)
    at = mats[f"menu_fnt{option:02d}"]
    arc[at:at + 2] = struct.pack(">H", textures.index(f"menu_fnt{like:02d}.tpl"))
    return bytes(arc)
