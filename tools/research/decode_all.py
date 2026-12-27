"""Decode every readable game file into plain text that people and search tools can read.

What it does:
  Reads the unpacked game folder (game/, or config.json's "game_dir") and writes a mirror of it
  into decoded/ next to game/, one text file per game file, plus decoded/INDEX.md (what was
  decoded and how), decoded/FILES.tsv (every file) and decoded/ARCHIVES.tsv (what is inside
  every .LXMF archive). Formats are described in docs/game/formats.md.

  decoded/ is built from copyrighted game files, so it is gitignored: it is never committed or
  shared. Anyone with the game can rebuild it with this script.

  Skipped on purpose: .brres (3D models, textures, animations; view them with BrawlBox) and
  sys/main.dol code (use Ghidra, see tools/research/ghidra/); main.dol's text strings are dumped.

How to run (from the project folder; needs the game unpacked: python tools/research/unpack.py ...):
  python tools/research/decode_all.py            # rebuild all of decoded/
  python tools/research/decode_all.py SCRIPT DB  # only these top-level folders (INDEX.md is rewritten)

Then search it, e.g.:  grep -rn "KASEKI" decoded/STAGE   or   grep -n "Komainu" decoded/DB/*.tsv
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import collections
import re
import shutil
import struct

from randomizer.gamedata import GAME, HitFile  # noqa: E402
from research.script_ops import COMMANDS, CONDITIONS, Script, script_lines  # noqa: E402

OUT = GAME.parent / "decoded"
MARKER = OUT / ".generated-by-decode_all"
BACKUP_SUFFIXES = {"bak", "bak2", "bak3", "old", "new", "true", "test", "temp"}
LANGS = ["", "Eng", "EngPal", "Fra", "FraPal", "Ger", "GerPal", "Ita", "ItaPal", "Esp", "EspPal",
         "Dut", "DutPal"]


def u32(b, o):
    return struct.unpack_from(">I", b, o)[0]


def u16(b, o):
    return struct.unpack_from(">H", b, o)[0]


def word_text(v):
    """One big-endian word, shown the way it most likely reads."""
    if v == 0:
        return "0"
    if v == 0xFFFFFFFF:
        return "-1"
    if 0x30000000 < (v & 0x7FFFFFFF) < 0x4B000000:
        f = f"{struct.unpack('>f', struct.pack('>I', v))[0]:.6g}"
        return (f if any(c in f for c in ".en") else f + ".0") + "f"
    if v >= 0x80000000:
        return str(v - 2**32)
    if v > 0xFFFF:  # two u16s ("hi|lo") or four bytes ("a.b.c.d")
        hi, lo = v >> 16, v & 0xFFFF
        return f"{hi}|{lo}" if hi < 0x100 and lo < 0x100 else ".".join(str(x) for x in v.to_bytes(4, "big"))
    return str(v)


def hexdump(b, limit=256):
    """Classic hex + text dump lines of the first `limit` bytes."""
    lines = []
    for i in range(0, min(len(b), limit), 16):
        chunk = b[i:i + 16]
        text = "".join(chr(c) if 0x20 <= c < 0x7F else "." for c in chunk)
        lines.append(f"{i:08x}  {chunk.hex(' ', 4):<35}  {text}")
    if len(b) > limit:
        lines.append(f"... ({len(b) - limit} more bytes)")
    return lines


def strings_in(b, minlen=4, strict=False):
    """Null-terminated ASCII text runs with their offsets. strict: only name-like runs
    (letters, digits, _ . / - space; at least 3 letters), which skips noise in binary data."""
    out = []
    for m in re.finditer(rb"[\x20-\x7e]{%d,}(?=\x00)" % minlen, b):
        t = m.group().decode("ascii")
        if strict and (not re.fullmatch(r"[A-Za-z0-9_./\- ]+", t) or sum(c.isalpha() for c in t) < 3):
            continue
        out.append((m.start(), t))
    return out


def read_text(raw):
    """Game text files are Shift-JIS (some UTF-8 with a BOM)."""
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", "replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("shift_jis", "replace")


# ---------------------------------------------------------------- DB tables
# Field names we have confirmed (see docs/game/enemy-data.md, docs/randomizer/fossils.md, docs/game/card-codes.md).
# (offset, size, name). Bytes not listed here are shown as unnamed words "+offset".
KNOWN_FIELDS = {
    "ActorTable": [(0, 16, "name"), (16, 4, "actor_id"), (32, 2, "kind(6=enemy,7=boss,2/3=spectrobe)"),
                   (52, 4, "shadow_size")],
    "CreatureTable": [(0, 4, "actor_row")],
    "LearnTable": [(0, 4, "contents_start"), (4, 4, "contents_count")],
    "LearnContentsTable": [(0, 2, "skill_row")],
    "SkillTable": [(12, 4, "contents_start"), (16, 4, "contents_count")],
    "SkillContentsTable": [(0, 2, "attack_row")],
    "TreasureTable": [(0, 1, "one_off_flag"), (4, 4, "contents_start"), (8, 2, "contents_count"),
                      (10, 2, "total_weight")],
    "TreasureContentsTable": [(8, 4, "weight"), (12, 4, "item_row")],
    "ItemTable": [(0, 4, "string_id(name=string id-1)"), (8, 16, "name")],
    "CardTable": [(0, 4, "skin")],
}


def row_size(table_bytes):
    """(row count, row size) of a DB table, guessed from its size and header count."""
    count = u32(table_bytes, 4)
    body = len(table_bytes) - 0x20
    if count == 0 or body <= 0:
        return count, 0
    for step in (4, 2, 1):
        for size in range(body // count // step * step, 0, -step):
            if 0 <= body - size * count < 32:
                return count, size
    return count, 0


def table_columns(name, rows, size):
    """[(offset, size, label, kind)] covering a row; kind is str|int|word."""
    known = {o: (s, n) for o, s, n in KNOWN_FIELDS.get(name, [])}
    cols, o = [], 0
    while o < size:
        if o in known:
            s, n = known[o]
            kind = "str" if s >= 8 and n == "name" else ("float" if n == "shadow_size" else "int")
            cols.append((o, s, n, kind))
            o += s
            continue
        nxt = min([k for k in known if k > o] + [size])
        s = min(4, nxt - o, size - o)
        cols.append((o, s, f"+{o}", "word" if s == 4 else "int"))
        o += s
    # merge runs of unnamed words that hold text in every row into one string column
    merged, i = [], 0
    while i < len(cols):
        o, s, lab, kind = cols[i]
        def texty(c):
            co, cs, cl, ck = c
            if ck != "word":
                return False
            vals = [r[co:co + cs] for r in rows]
            return (all(all(b == 0 or 0x20 <= b < 0x7F for b in v) for v in vals)
                    and any(sum(0x41 <= (b | 0x20) <= 0x7A for b in v) >= 2 for v in vals))
        if texty(cols[i]):
            j = i
            while j + 1 < len(cols) and texty(cols[j + 1]):
                j += 1
            end = cols[j][0] + cols[j][1]
            merged.append((o, end - o, f"+{o}(text)", "str"))
            i = j + 1
        else:
            merged.append(cols[i])
            i += 1
    return merged


def cell(row, o, s, kind):
    """One table cell as text: string, float, or word."""
    b = row[o:o + s]
    if kind == "str":
        return b.split(b"\0")[0].decode("ascii", "replace")
    if kind == "float":
        return f"{struct.unpack('>f', b)[0]:.6g}"
    if kind == "word":
        return word_text(u32(b, 0))
    return str(int.from_bytes(b, "big"))


def load_strings(db_dir, lang):
    """The String<lang>Table strings as a list (empty if the files are missing)."""
    t = db_dir / f"String{lang}Table.bin"
    ix = db_dir / f"String{lang}TableIndex.bin"
    if not (t.exists() and ix.exists()):
        return []
    return decode_string_table(t.read_bytes(), ix.read_bytes())


def decode_string_table(t, ix):
    """Strings of a string table, using its index file's offsets."""
    out = []
    for i in range(u32(ix, 4)):
        o = u32(ix, 0x20 + 4 * i) + 0x20
        end = t.find(b"\0", o)
        out.append(t[o:end if end >= 0 else len(t)].decode("utf-8", "replace"))
    return out


def decode_db(stats):
    """Write decoded/DB/: every DB table as .tsv with guessed columns, plus the string tables."""
    db = GAME / "DB"
    out = OUT / "DB"
    eng = load_strings(db, "Eng")
    actor = (db / "ActorTable.bin").read_bytes()
    actor_names = [actor[0x20 + r * 56:0x30 + r * 56].split(b"\0")[0].decode() for r in range(u32(actor, 4))]

    def extra(name, row):
        """A resolved, human-readable name for a row where we know how."""
        if name == "ItemTable" and 0 < u32(row, 0) <= len(eng):
            return eng[u32(row, 0) - 1]
        if name == "CreatureTable" and u32(row, 0) < len(actor_names):
            r = u32(row, 0)
            return f"{actor_names[r]} / {eng[r] if r < len(eng) else ''}"
        if name == "ActorTable":
            return None
        return None

    for f in sorted(db.glob("*.bin")):
        name = f.stem
        raw = f.read_bytes()
        if name.startswith(("String", "Ban")) or name.startswith("_"):
            continue
        count, size = row_size(raw)
        lines = [f"# {name}: {count} rows of {size} bytes from 0x20 (header: {' '.join(hex(u32(raw, i)) for i in range(0, 32, 4))})"]
        if size == 0:
            lines.append("# no row data")
            stats["DB table"]["decoded"] += 1
            write(out / f"{name}.tsv", lines)
            continue
        rows = [raw[0x20 + r * size:0x20 + (r + 1) * size] for r in range(count)]
        cols = table_columns(name, rows, size)
        has_extra = name in ("ItemTable", "CreatureTable")
        if name == "ActorTable":
            has_extra = True
        header = ["row"] + [c[2] for c in cols] + (["resolved_name"] if has_extra else [])
        lines.append("\t".join(header))
        for r, row in enumerate(rows):
            vals = [str(r)] + [cell(row, o, s, k) for o, s, _, k in cols]
            if name == "ActorTable":
                vals.append(eng[r] if r < len(eng) else "")
            elif has_extra:
                vals.append(extra(name, row) or "")
            lines.append("\t".join(vals))
        write(out / f"{name}.tsv", lines)
        stats["DB table"]["decoded"] += 1

    # string tables: one line per string, "number<TAB>text" (newlines shown as \n)
    for lang in LANGS + ["Ban" + x for x in ("", "Eng", "Fra", "Ger", "Ita", "Esp", "Dut")]:
        if lang.startswith("Ban"):
            t, ix = db / f"{lang}Table.bin", db / f"{lang}TableIndex.bin"
            label = f"{lang}Table"
        else:
            t, ix = db / f"String{lang}Table.bin", db / f"String{lang}TableIndex.bin"
            label = f"String{lang}Table"
        if not (t.exists() and ix.exists()):
            continue
        strs = decode_string_table(t.read_bytes(), ix.read_bytes())
        note = ("profanity filter word list" if lang.startswith("Ban")
                else "string N = the text with id N+1 in other tables (e.g. ItemTable, ActorTable row N)")
        lines = [f"# {label}: {len(strs)} strings; {note}"]
        lines += [f"{i}\t" + s.replace("\r", "\\r").replace("\n", "\\n") for i, s in enumerate(strs)]
        write(out / "strings" / f"{label}.txt", lines)
        stats["DB string table"]["decoded"] += 1


# ---------------------------------------------------------------- scripts
def script_names():
    """{"item": {row: name}, "creature": {row: name}} for printing script arguments."""
    db = GAME / "DB"
    eng = load_strings(db, "Eng")
    out = {"item": {}, "creature": {}}
    for table, key in (("ItemTable", "item"), ("CreatureTable", "creature")):
        raw = (db / f"{table}.bin").read_bytes()
        count, size = row_size(raw)
        for r in range(count):
            sid = u32(raw, 0x20 + r * size)
            if key == "item" and 0 < sid <= len(eng):
                out[key][r] = eng[sid - 1]
            elif key == "creature" and sid < len(eng) and eng[sid]:
                out[key][r] = eng[sid]
    return out


def decode_script(path, names):
    """Readable view of one compiled script: its events in plain lines (tools/research/script_ops.py)."""
    d = path.read_bytes()
    lines = [f"# SCRIPT {path.name}: {len(d)} bytes. Format and opcodes: docs/game/scripts.md"]
    try:
        s = Script(d)
    except (ValueError, struct.error, UnicodeDecodeError) as e:
        lines.append(f"# did not parse as a script ({e}); raw view below. See docs/game/scripts.md, 'Files without the length word'.")
        lines.append("# header words: " + " ".join(str(u32(d, i)) for i in range(0, min(len(d), 64), 4)))
        lines.append("## strings")
        lines += [f"{o:#07x}\t{t}" for o, t in strings_in(d)]
        lines.append("## hex")
        lines += hexdump(d, 2048)
        return lines, "raw (didn't parse)"
    lines.append("# header: " + " ".join(str(x) for x in s.header)
                 + "  (counts: names, A, B, conditions, commands, blocks, events)")
    if not s.has_length_word:
        lines.append("# no length word after the names: an old leftover the game never loads "
                     "(docs/game/scripts.md, 'Files without the length word')")
    lines.append(f"## names ({len(s.names)}): id name")
    lines += [f"{i}\t{n}" for i, n in sorted(s.names.items())]
    lines += script_lines(s, names)
    if not s.ok:
        lines.append(f"## {len(s.rest)} words left over after the events (not understood): {list(s.rest)[:40]}")
    lines.append("## conditions: index opcode name args")
    lines += [f"C{i}\t{op:#04x}\t{CONDITIONS[op][0]}\t{a}" for i, (op, a) in enumerate(s.conds)]
    lines.append("## commands: index opcode name args")
    lines += [f"D{i}\t{op:#04x}\t{COMMANDS[op][0]}\t{a}" for i, (op, a) in enumerate(s.cmds)]
    return lines, "events decoded" if s.ok else "events decoded, odd tail"


# ---------------------------------------------------------------- stage files
def decode_stg(path):
    """Text view of one .STG stage file, section by section (docs/game/formats.md)."""
    data = path.read_bytes()
    lines = [f"# STG {path.name}: {len(data)} bytes; header = (count, offset) per section"]
    if len(data) < 8:
        return lines + hexdump(data), "raw"
    first = u32(data, 4)
    if first == 0 or first > len(data) or first % 8:
        # StageList.STG and similar: u32 count then fixed entries; show strings
        lines.append("# not a sectioned STG; strings:")
        lines += [f"{o:#07x}\t{s}" for o, s in strings_in(data)]
        return lines, "strings"
    pairs = [struct.unpack_from(">II", data, i) for i in range(0, first, 8)]
    offs = sorted({o for _, o in pairs}) + [len(data)]
    for si, (cnt, off) in enumerate(pairs):
        nxt = min([o for o in offs if o > off] or [len(data)]) if cnt else off
        size = (nxt - off) // cnt if cnt else 0
        lines.append(f"## section {si}: count={cnt} offset={off:#x} entry_size~{size}")
        for e in range(cnt):
            chunk = data[off + e * size: off + (e + 1) * size]
            parts, i = [], 0
            while i + 4 <= len(chunk):
                m = re.match(rb"[\x20-\x7e]{3,}\x00", chunk[i:])
                if m:
                    parts.append('"' + m.group()[:-1].decode() + '"')
                    i += len(m.group())
                    while i < len(chunk) and chunk[i] == 0xCC:
                        i += 1
                    i = (i + 3) & ~3
                    continue
                parts.append(word_text(u32(chunk, i)))
                i += 4
            lines.append(f"  [{e}] " + " ".join(parts))
    return lines, "sections"


def decode_hit(path):
    """Text view of one .HIT file: mesh groups and named points with positions."""
    d = path.read_bytes()
    magic, n_mesh, n_pt, pt_table = struct.unpack_from(">4I", d, 0)
    lines = [f"# HIT {path.name}: collision + named points. {n_mesh} mesh groups, {n_pt} point groups"]
    lines.append("## mesh groups: index count offset id")
    for g in range(n_mesh):
        c, o, i, _ = struct.unpack_from(">4I", d, 0x10 + g * 16)
        lines.append(f"  {g}\t{c}\t{o:#x}\t{i}")
    try:
        hit = HitFile(path)
    except Exception as e:  # noqa: BLE001 - show what we can
        lines.append(f"# point table did not parse: {e}")
        return lines, "header only"
    lines.append("## named points: name  position(x y z)  rotation(radians x y z)")
    for name in hit.points:
        pos = " ".join(f"{v:.3f}" for v in hit.position(name))
        rot = " ".join(f"{v:.3f}" for v in hit.rotation(name))
        lines.append(f"  {name}\t{pos}\t{rot}")
    lines.append("## other strings (mesh group names etc.)")
    lines += [f"  {o:#07x}\t{s}" for o, s in strings_in(d) if s not in hit.points]
    return lines, "points + mesh groups"


# ---------------------------------------------------------------- archives and the rest
def lxmf_members(d):
    """[(name, offset, size)] in an FMXL archive."""
    n = u32(d, 8)
    v2 = d[4] == 2
    out = []
    for i in range(n):
        a, b, name_off, _, real = struct.unpack_from(">QQQII", d, 0x40 + i * 32)
        size, off = (a, b) if v2 else (real, a)
        end = d.find(b"\0", name_off)
        out.append((d[name_off:end].decode("latin1"), off, size))
    return out


def decode_generic(path, d, what="format not decoded yet"):
    """Fallback for formats we can't decode: header words, name-like strings and a hex dump."""
    lines = [f"# {path.name}: {len(d)} bytes; {what}. Header words and text strings below."]
    lines.append("# first 16 words: " + " ".join(word_text(u32(d, i)) for i in range(0, min(len(d) // 4 * 4, 64), 4)))
    strs = strings_in(d, 4, strict=True)
    lines.append(f"## name-like strings ({len(strs)})")
    lines += [f"{o:#08x}\t{s}" for o, s in strs[:4000]]
    lines.append("## hex (start)")
    lines += hexdump(d)
    return lines


def write(path, lines):
    """Write lines as a UTF-8 text file, making folders as needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main():
    if not GAME.exists():
        sys.exit(f"No game folder at {GAME}. Unpack it first: python tools/research/unpack.py")
    only = {a.upper() for a in sys.argv[1:]}
    if OUT.exists() and not only:
        if not MARKER.exists():
            sys.exit(f"{OUT} exists but wasn't made by this script; not touching it.")
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)
    MARKER.write_text("Generated by tools/research/decode_all.py; safe to delete and rebuild.\n")

    stats = collections.defaultdict(collections.Counter)
    names = script_names()
    files, archives = [], []
    for path in sorted(p for p in GAME.rglob("*") if p.is_file()):
        rel = path.relative_to(GAME)
        top = rel.parts[0].upper()
        ext_parts = path.name.split(".")
        ext = ext_parts[-1].lower() if len(ext_parts) > 1 else ""
        base_ext = ext
        if ext in BACKUP_SUFFIXES and len(ext_parts) > 2:
            base_ext = ext_parts[-2].lower()
        if top == "SCRIPT" and ext == "":
            base_ext = "script"
        files.append(f"{rel.as_posix()}\t{path.stat().st_size}\t{ext}")
        if only and top not in only:
            continue
        target = OUT / (rel.as_posix() + ".txt")
        kind = base_ext or "(none)"
        try:
            if top == "DB" and base_ext == "bin":
                continue  # handled by decode_db
            if "brres" in path.name.lower() or path.suffix.lower() == ".lnk":
                stats["brres (models)" if "brres" in path.name.lower() else kind]["skipped"] += 1
                continue
            if base_ext == "script":
                lines, how = decode_script(path, names)
            elif base_ext == "stg":
                lines, how = decode_stg(path)
            elif base_ext == "hit":
                lines, how = decode_hit(path)
            elif base_ext in ("txt", "csv", "rmdl", "rtsa", "r3mt", "rsca"):
                write(target, [read_text(path.read_bytes())])
                stats[kind]["converted to UTF-8 text"] += 1
                continue
            elif base_ext == "xls":
                stats[kind]["skipped (same data as the .csv beside it)"] += 1
                continue
            elif base_ext == "lxmf":
                d = path.read_bytes()
                mem = lxmf_members(d)
                archives += [f"{rel.as_posix()}\t{n}\t{o:#x}\t{s}" for n, o, s in mem]
                lines, how = [f"# LXMF archive {path.name}: {len(mem)} members (name, offset, size)"] + \
                    [f"{n}\t{o:#x}\t{s}" for n, o, s in mem], "member list"
            elif base_ext == "dol":
                d = path.read_bytes()
                lines = [f"# {path.name}: program code; decompile with Ghidra (tools/research/ghidra/). Text strings:"]
                lines += [f"{o:#08x}\t{s}" for o, s in strings_in(d, 5)]
                how = "strings only"
            else:
                lines, how = decode_generic(path, path.read_bytes()), "strings + hex only"
            write(target, lines)
            stats[kind][how] += 1
        except Exception as e:  # noqa: BLE001 - record and carry on
            write(target, [f"# failed to decode: {e!r}"] + hexdump(path.read_bytes()))
            stats[kind]["FAILED"] += 1

    if not only or "DB" in only:
        decode_db(stats)
    write(OUT / "FILES.tsv", ["path\tbytes\text"] + files)
    if archives:
        write(OUT / "ARCHIVES.tsv", ["archive\tmember\toffset\tbytes"] + archives)

    idx = ["# Decoded game files", "",
           "Generated by `tools/research/decode_all.py` from the unpacked game. **Never commit or share this "
           "folder**: it's derived from copyrighted game files. Formats: `docs/game/formats.md`.", "",
           "Each game file `X` has a decoded `X.txt` here (DB tables: `DB/<Table>.tsv`, "
           "string tables: `DB/strings/`). `FILES.tsv` lists every game file; `ARCHIVES.tsv` lists "
           "what's inside every `.LXMF` archive.", "",
           "| Type | Files | How it was decoded |", "|---|---|---|"]
    for kind in sorted(stats):
        for how, n in sorted(stats[kind].items()):
            idx.append(f"| {kind} | {n} | {how} |")
    write(OUT / "INDEX.md", idx)
    print("\n".join(idx[8:]))
    print(f"\nWrote {OUT}")


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):   # --help prints the header at the top of this file
        print(__doc__)
        sys.exit()
    main()
