"""Shared helpers for reading and patching the game's data (imported by randomize.py and others).

What it does:
  Paths (PROJECT, GAME from config.json; load_config), files features add to the patch
  (OUT_FILES), the game's own files, read once (game_file, game_hit), main.dol (dol_read), the DB tables in DB.LXMF
  (LxmfDatabase, ActorTable, learn_rows), stage files (stage_list, stage_hit_path,
  stg_spawn_slots, stg_spawn_points, HitFile for .HIT points), and where new machine code may go (CODE_CAVES,
  HEAP_BLOCK, MEMORY_PATCHES; docs/game/code-patches.md).
  DB tables: the game reads most DB tables from DB/DB.LXMF, which holds exact copies of the loose
  DB/*.bin files. We find a table's position by searching DB.LXMF for the .bin's bytes, then
  patch it in place (same size only).

How to use:
  from randomizer.gamedata import ...   (from another script in tools/; not run on its own)
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import contextlib
import ctypes
import functools
import json
import os
import re
import struct

# Packed into one .exe (build_exe.py; PyInstaller sets sys.frozen), the project's data files are in the
# temporary folder the .exe unpacks itself to.
PACKED = getattr(sys, "frozen", False)
PROJECT = Path(sys._MEIPASS) if PACKED else Path(__file__).resolve().parents[2]
# USER_DIR: where config.json, game/ and output/ live. The project folder, except in a packaged
# program, which can't write inside itself: a folder of its own then.
USER_DIR = (Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Spectrobes Randomizer"
            if PACKED else PROJECT)
CONFIG_FILE = USER_DIR / "config.json"


@contextlib.contextmanager
def own_dlls():
    """Start other programs (Dolphin, DolphinTool) inside this. The packed .exe makes Windows look for
    DLLs in its own temporary folder first, and a program it starts inherits that: it could load our copy
    of a DLL instead of its own. Does nothing when not packed."""
    if not PACKED:
        yield
        return
    ctypes.windll.kernel32.SetDllDirectoryW(None)
    try:
        yield
    finally:
        ctypes.windll.kernel32.SetDllDirectoryW(str(PROJECT))


def load_config(need=()):
    """Read config.json (the one place that does). `need` lists keys that must be there and point
    to files that exist; the script stops with a plain message if not. Without `need`, a missing
    config.json just gives {}."""
    if not CONFIG_FILE.exists():
        if need:
            sys.exit(f"Missing {CONFIG_FILE.name}: copy config.example.json to config.json and fill in your paths.")
        return {}
    config = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    for key in need:
        if key not in config:
            sys.exit(f"config.json: add \"{key}\" (see config.example.json)")
        if not Path(config[key]).exists():
            sys.exit(f"config.json: {key} points to a file that doesn't exist: {config[key]}")
    return config


def _game_dir():
    """Unpacked game folder: config.json's optional "game_dir" key, else <project>/game."""
    custom = load_config().get("game_dir")
    return Path(custom) if custom else USER_DIR / "game"


GAME = _game_dir()


def dolphin_exe(tool):
    """The Dolphin.exe that goes with a DolphinTool.exe: the one in the same folder. It may be missing."""
    return Path(tool).with_name("Dolphin.exe")


def no_dolphin(tool):
    """What to tell the player when that Dolphin.exe is missing."""
    return (f"There is no Dolphin.exe in {Path(tool).parent}, so the game can't be started. Pick the folder you start Dolphin from. "
            "If this is that folder, the file was renamed or removed (an antivirus program may do that): "
            "rename it back to Dolphin.exe, or unpack Dolphin again.")


def dolphin_user_dir():
    """Dolphin's user folder (Load/, StateSaves/, GameSettings/): <Dolphin folder>/User for a
    portable Dolphin (portable.txt next to Dolphin.exe, config.json's dolphin_tool), else
    %APPDATA%/Dolphin Emulator, else Documents/Dolphin Emulator (older Dolphins)."""
    tool = load_config().get("dolphin_tool")
    if tool and (Path(tool).parent / "portable.txt").exists():
        return Path(tool).parent / "User"
    roaming = Path(os.environ.get("APPDATA", Path.home())) / "Dolphin Emulator"
    documents = Path.home() / "Documents" / "Dolphin Emulator"
    return documents if documents.exists() and not roaming.exists() else roaming

# Files a feature wants written into the patch: {path under DATA/: bytes}. randomize.py's build()
# writes them. Features that edit the same file start from what's already here.
OUT_FILES = {}

# RAM patches features want (address -> bytes); randomize.py writes them as Riivolution <memory>
# lines, applied to main.dol's data after it loads. For tables in main.dol, not in DB files.
MEMORY_PATCHES = {}

# Where new machine code may go (docs/game/code-patches.md). Never 0x80001800-0x80003000: Dolphin's Gecko
# code handler and code list fill it when cheats are on (measured up to 0x800026A0). These are SDK
# functions in main.dol that nothing calls or points to: {address: bytes, user or None}. Claim one
# here when a feature takes it, so two features never share a cave.
CODE_CAVES = {
    0x8044EDE0: (312, "mineral_stack (a Spectrobe eats all minerals of a kind)"),
    0x8044EF18: (104, "xp_rate (fights give more experience; the rest of the same SDK function)"),
    0x8044EF80: (96, "enemy_memory (an enemy waits for room; the rest of the same SDK function)"),
    0x8044EFE0: (24, "fixes.RETURN_CAVE (minerals left on the floor go back as what they were; the end of the same SDK function)"),
    0x8044EFF8: (64, "evolution.NAME_FAMILY (default names)"),
    0x8044F038: (372, "dig_models (weapon file names; the rest of the same SDK function)"),
    0x804DCC18: (212, "spot_checks (first digs at random dig spots)"),
    0x804DCCEC: (128, "team_slots (which frame of the long search bar shows the active child; the rest of the same SDK function)"),
    0x803EE354: (260, "menu_option (7th pause-menu option hooks)"),
    0x803DBDA0: (188, "digflags (keys 288+ for dig-spot flags, and Retry restoring them)"),
}

# Bigger code and variables: a block cut off the top of the game's heap (docs/game/code-patches.md, rule 3).
# OSInit sets the heap end (MEM1 arena high) from 0x80003110, else the boot value at 0x80000034
# (0x81761880 here: the disc's file list, the FST, starts there). HEAP_BLOCK_PATCH makes it min(that, HEAP_BLOCK), so
# HEAP_BLOCK..HEAP_BLOCK_END is never handed out (11,392 bytes). The 23 KB between it and the FST stay free: files that
# a build adds (new_colours.py) make the FST longer, and it grows down. Include HEAP_BLOCK_PATCH in any
# feature's patches that uses the block. Unlike the caves it starts as leftover RAM, not zero.
# Claim a range in HEAP_BLOCK_USERS when a feature takes it.
HEAP_BLOCK, HEAP_BLOCK_END = 0x81758E00, 0x8175BA80
FST = 0x81761880                                 # where the disc's own file list starts; 8 KB below it are the disc's settings (bi2.bin)
HEAP_BLOCK_USERS = {
    0x81758E00: (0x160, "enemy_limit (no enemy far above the team's level)"),
    0x81758F60: (0xA0, "rare_colours (every build: a colour that this build doesn't have shows as the usual one)"),
    0x81759000: (0x600, "dig_models (models of dug-up items)"),
    0x81759600: (0x140, "digflags (backup of the dig-spot flags, for Retry)"),
    0x81759740: (0x100, "retry_keep (placed items stay after Retry: swaps the save data and its backup)"),
    0x81759840: (0x300, "received_items (Archipelago seeds: the client's letter, and the code that gives what it says)"),
    0x8175A120: (0x260, "declined_fossil (a placed cleaned fossil turned down stays at its spot)"),
    0x8175A380: (0x140, "keyboard_moves (keys do the swings: its code and mailbox)"),
    0x8175A4C0: (0x40, "item_counts (our own key items are counted under their own row)"),
    0x8175A500: (0x1000, "tracker (key-item tracker panel, its highlight, help lines and counts)"),
    0x8175B500: (0x200, "itemboxes (item boxes one after another, and their waiting list)"),
    0x8175B700: (0x80, "sparkle_hint (a dug random spot looks normal again)"),
    0x8175B780: (0x60, "owner_boxes (Archipelago seeds: the item box says whose item it is)"),
    0x8175B7E0: (0xA0, "seed_mark (Archipelago seeds: which seed this build and its saves are for)"),
    0x8175B880: (0x200, "rare_colours (now and then a Spectrobe is awakened or evolves in other colours)"),
}
HEAP_BLOCK_PATCH = {0x803D3FB0: bytes.fromhex(   # replaces OSInit's arena-high pick (10 words)
    "808DF850"    # lwz   r4,-1968(r13)    r4 = boot info (0x80000000)
    "80643110"    # lwz   r3,0x3110(r4)    arena high set by the system menu/IOS
    "2C030000"    # cmpwi r3,0
    "40820008"    # bne   +8
    "80640034"    # lwz   r3,0x34(r4)      else the boot value (the loader always sets it)
    "3C808176"    # lis   r4,0x8176
    "38848E00"    # addi  r4,r4,-0x7200    r4 = HEAP_BLOCK
    "7C032040"    # cmplw r3,r4
    "40810008"    # ble   +8               keep a value that is below the block
    "7C832378"    # mr    r3,r4            else stop at the block
)}                # next: bl 0x803D5370 (OSSetMEM1ArenaHi r3)


@functools.cache
def game_file(rel):
    """The bytes of one of the game's own files (path under game/), read from the disk once per run: the
    unpacked game never changes, and opening its small files again and again is slow. Never for files a build writes."""
    return (GAME / rel).read_bytes()


@functools.cache
def _dol_sections():
    d = game_file("sys/main.dol")
    return list(zip(*(struct.unpack(">18I", d[i:i + 72]) for i in (0, 72, 144))))


def dol_read(addr, n):
    """n bytes of main.dol (unpacked to game/sys/main.dol) at RAM address addr."""
    d = game_file("sys/main.dol")
    for o, a, s in _dol_sections():
        if s and a <= addr and addr + n <= a + s:
            return d[o + addr - a:o + addr - a + n]
    raise ValueError(f"{addr:08X} not in main.dol")


class LxmfDatabase:
    """DB.LXMF loaded into memory, with access to the tables stored inside it."""

    def __init__(self, db_dir=GAME / "DB"):
        self.db_dir = Path(db_dir)
        self.original = (self.db_dir / "DB.LXMF").read_bytes()
        self.data = bytearray(self.original)
        self._offsets = {}

    def offset(self, table_name):
        """Where a table (e.g. "ActorTable") starts inside DB.LXMF."""
        if table_name not in self._offsets:
            raw = (self.db_dir / f"{table_name}.bin").read_bytes()
            pos = self.original.find(raw)
            if pos < 0 or self.original.count(raw) != 1:
                raise ValueError(f"{table_name} not found exactly once in DB.LXMF")
            self._offsets[table_name] = (pos, len(raw))
        return self._offsets[table_name]

    def table(self, table_name):
        """A writable view of the table's bytes; edits go straight into DB.LXMF."""
        pos, size = self.offset(table_name)
        return memoryview(self.data)[pos:pos + size]

    def changed_bytes(self):
        """How many bytes differ from the file as read."""
        return sum(a != b for a, b in zip(self.original, self.data))


class ActorTable:
    """DB ActorTable: 56-byte entries starting at 0x20. See docs/game/enemy-data.md for fields."""
    FIRST, SIZE = 0x20, 56
    KIND_ENEMY, KIND_BOSS = 6, 7

    def __init__(self, view):
        self.view = view
        self.count = struct.unpack(">I", bytes(view[4:8]))[0]

    def entry(self, i):
        o = self.FIRST + i * self.SIZE
        return self.view[o:o + self.SIZE]

    def entries(self):
        """Yield (index, name, kind) for each entry."""
        for i in range(self.count):
            e = self.entry(i)
            name = bytes(e[:16]).split(b"\0")[0].decode()
            kind = struct.unpack(">H", bytes(e[32:34]))[0]
            yield i, name, kind

    def enemy_families(self):
        """{"E005": [index, ...]} for normal enemies, grouped by family (first 4 chars)."""
        fams = {}
        for i, name, kind in self.entries():
            if kind == self.KIND_ENEMY:
                fams.setdefault(name[:4], []).append(i)
        return fams

    def name(self, i):
        return bytes(self.entry(i)[:16]).split(b"\0")[0].decode()


class HitFile:
    """STAGE/Hit/*.HIT collision file, only the part holding named points (ENE_01, KASEKI_01, ...).

    Header: magic 0F0F0F0F, u32 mesh-group count, u32 point-group count, u32 point-table offset.
    Point table: (u32 count, u32 offset, u32 id, u32 0) per group; each group is `count` 0x60-byte
    records: name[32], u32 mesh offset, u32 mesh quad count, u32 id, u32 0, then three
    (x, y, z, 1.0) float vectors: unknown (always 0), position, rotation (radians).
    The mesh is a small marker box (sometimes with an arrow tip) around the point: `count`
    64-byte polygons: corners (f0,f1,f2), (f4,f5,f6), (f8,f9,f10), (f3,f7,f11), then a normal
    (f12-14) and the corner count f15 (4.0, or 3.0 with the 4th corner left as zeros).
    """
    POINT_SIZE, QUAD_SIZE = 0x60, 0x40
    QUAD_AXES = {0: 0, 3: 0, 4: 0, 8: 0, 1: 1, 5: 1, 7: 1, 9: 1, 2: 2, 6: 2, 10: 2, 11: 2}

    def __init__(self, path):
        self.path = Path(path)
        self.original = self.path.read_bytes()
        self.data = bytearray(self.original)
        magic, n_mesh, n_pt, pt_table = struct.unpack(">4I", self.data[:16])
        if magic != 0x0F0F0F0F:
            raise ValueError(f"{path}: not a HIT file")
        self.points = {}   # name -> record offset
        for g in range(n_pt):
            count, off = struct.unpack(">II", self.data[pt_table + g * 16:pt_table + g * 16 + 8])
            for i in range(count):
                rec = off + i * self.POINT_SIZE
                name = bytes(self.data[rec:rec + 32]).split(b"\0")[0].decode("ascii", "replace")
                self.points.setdefault(name, rec)

    def _vec(self, rec, k):
        o = rec + 0x30 + k * 16
        return struct.unpack(">3f", self.data[o:o + 12])

    def position(self, name):
        """(x, y, z) of a named point."""
        return self._vec(self.points[name], 1)

    def box(self, name):
        """Corners of a point's mesh (its marker box, or the whole trigger area for SAVE_01 and the
        like, whose position is (0, 0, 0) and whose mesh is in world coordinates)."""
        rec = self.points[name]
        moff, quads = struct.unpack(">II", self.data[rec + 32:rec + 40])
        corners = []
        for q in range(quads):
            f = struct.unpack(">16f", self.data[moff + q * self.QUAD_SIZE:moff + (q + 1) * self.QUAD_SIZE])
            corners += [(f[0], f[1], f[2]), (f[4], f[5], f[6]), (f[8], f[9], f[10])]
            if f[15] == 4.0:
                corners.append((f[3], f[7], f[11]))
        return corners

    def center(self, name):
        """The point's position, or the middle of its mesh when the position is (0, 0, 0)."""
        pos = self.position(name)
        corners = self.box(name) if not any(pos) else []
        if not corners:
            return pos
        return tuple(sum(c[i] for c in corners) / len(corners) for i in range(3))

    def rotation(self, name):
        """Rotation of a named point (three floats, as stored in the .HIT)."""
        return self._vec(self.points[name], 2)

    def move(self, name, pos, rot):
        """Put a point at pos with rotation rot, dragging its trigger box along."""
        rec = self.points[name]
        old = self.position(name)
        delta = [n - o for n, o in zip(pos, old)]
        struct.pack_into(">3f", self.data, rec + 0x40, *pos)
        struct.pack_into(">3f", self.data, rec + 0x50, *rot)
        mesh, quads = struct.unpack(">II", self.data[rec + 0x20:rec + 0x28])
        for q in range(quads):
            base = mesh + q * self.QUAD_SIZE
            corners = struct.unpack(">f", self.data[base + 60:base + 64])[0]
            for idx, axis in self.QUAD_AXES.items():
                if corners < 4 and idx in (3, 7, 11):   # triangle: 4th corner is unused zeros
                    continue
                o = base + idx * 4
                v = struct.unpack(">f", self.data[o:o + 4])[0]
                struct.pack_into(">f", self.data, o, v + delta[axis])

    def changed(self):
        """True if anything was edited."""
        return self.data != self.original


@functools.cache
def game_hit(rel):
    """The game's own .HIT file (path under STAGE/Hit), parsed once and shared: only for reading. To move
    points, make your own HitFile."""
    return HitFile(GAME / "STAGE" / "Hit" / rel)


STAGE_LIST = "STAGE/List/Informations/StageList.STG"


def stage_list():
    """[(STG path, List .txt path)] relative to the game folder, from StageList.STG."""
    return list(_stage_list())


@functools.cache
def _stage_list():
    return read_stage_list(game_file(STAGE_LIST))


def read_stage_list(raw):
    """stage_list() from the bytes of a StageList.STG."""
    count = struct.unpack(">I", raw[:4])[0]
    out = []
    for i in range(count):
        e = raw[4 + i * 0x100:4 + (i + 1) * 0x100]
        txt, stg = (e[j:j + 0x80].split(b"\0")[0].decode() for j in (0, 0x80))
        out.append((stg.removeprefix("DATA/"), txt.removeprefix("DATA/")))
    return tuple(out)


def area_stages():
    """[(STG path, List .txt path)] by area number: what the game loads for each area.

    An area number (exits' destination, the stage manager, save +0x10F) is a row of
    DB/ScriptTable, whose u32 at +0 is the StageList.STG row to load (`FUN_8012efc8`). The two match except rows 15-17 (15 = WII_KYOKUGEN, 16 = WII_SONTYOU,
    17 = WII_SAKABA) and the debug rows 111-115.
    """
    raw = game_file("DB/ScriptTable.bin")
    count = struct.unpack(">I", raw[4:8])[0]
    stages = stage_list()
    return [stages[struct.unpack(">I", raw[0x20 + i * 36:0x24 + i * 36])[0]] for i in range(count)]


@functools.cache
def stage_hit_path(list_txt):
    """The HIT file (relative to STAGE/Hit) named on a stage list .txt's HIT line, or None."""
    p = GAME / list_txt
    if not p.exists():
        return None
    for line in p.read_bytes().decode("shift_jis", "replace").splitlines():
        parts = line.split()
        if parts[:1] == ["HIT"] and len(parts) > 1:
            return parts[1].strip('"')
    return None


def stg_spawn_slots(stg_path):
    """Section 4 of a STAGE_*.STG, slot by slot: the ENE_xx point each spawn slot (SPAWN_xx)
    uses, or None where a slot uses another kind of point (STAGE_WII_HAKKUTU's slots 6-10 use
    TY_xx). List index = the slot number scripts use (popEnemy, addEnemyToPoint...)."""
    raw = game_file(stg_path)
    count, off = struct.unpack(">II", raw[32:40])
    if not count:
        return []
    first = struct.unpack(">I", raw[4:8])[0]
    offs = {struct.unpack(">I", raw[i + 4:i + 8])[0] for i in range(0, first, 8)} | {len(raw)}
    size = (min(o for o in offs if o > off) - off) // count
    slots = []
    for i in range(count):
        found = re.findall(rb"ENE_\d+", raw[off + i * size: off + (i + 1) * size])
        slots.append(found[0].decode() if found else None)
    return slots


def stg_stands(stg_path):
    """Section 5 of a STAGE_*.STG: [(stand name, point name)] by stand number. 68-byte records:
    u32 number, char[32] stand (STAND_KAJIYA), char[32] point (NPC_01, or AR_xx). Scripts place
    talk partners on them: addActor(partner, stand, ?) and moveActor(partner, stand)."""
    raw = game_file(stg_path)
    count, off = struct.unpack(">II", raw[40:48])
    text = lambda b: b.split(b"\0")[0].decode("ascii", "replace")
    return [(text(raw[off + i * 68 + 4:off + i * 68 + 36]), text(raw[off + i * 68 + 36:off + i * 68 + 68]))
            for i in range(count)]


def stg_spawn_points(stg_path):
    """Section 4 of a STAGE_*.STG: the ENE_xx point names its spawn slots (SPAWN_xx) use."""
    return [n for n in stg_spawn_slots(stg_path) if n]


def learn_rows(db):
    """{actor_row: LearnTable row} for every actor that has a CreatureTable row.

    CreatureTable rows (56 bytes) start with an ActorTable row number, and LearnTable rows line
    up with CreatureTable rows. When an enemy spawns, the game finds its creature row by the
    actor's *name* (the first creature row whose actor row has that name) and takes its
    skills -> attacks from the LearnTable row with the same number. So when an enemy entry moves
    to another ActorTable row, its LearnTable row has to move with it, or it uses the old
    occupant's attacks (and crashes if those need weapon slots it doesn't have).
    """
    ct = db.table("CreatureTable")
    count = struct.unpack(">I", bytes(ct[4:8]))[0]
    rows = {}
    for r in range(count):
        o = 0x20 + r * 56
        rows.setdefault(struct.unpack(">I", bytes(ct[o:o + 4]))[0], r)
    return rows
