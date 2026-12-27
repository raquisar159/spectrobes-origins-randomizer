"""Keep docs/game/game-code.md (the table of the game's known addresses) complete, and feed it to Ghidra.

What it does:
  check        lists game addresses (0x80xxxxxx / 0x81xxxxxx, FUN_80xxxxxx) in tools/ or docs/ that
               docs/game/game-code.md doesn't have yet (file and line), and draft rows still needing a name
  check --add  the same, then adds a draft row (Unnamed_<address>) for each; name them afterwards
  add          adds one row with a real name (see How to run)
  find         prints only matching rows: an address, or any word of a name or description
  labels       writes the table's names for tools/research/ghidra/apply_labels.ps1

How to run (from the project folder):
  python tools/research/game_code.py check [--add]
  python tools/research/game_code.py add 0x8018BC0C StageMgr_SetPending "sets the pending area" --details "[area-warp.md](area-warp.md)"
  python tools/research/game_code.py find StageMgr       (or an address, e.g. find 806A7B2C)
  python tools/research/game_code.py labels output/ghidra_labels.tsv

Exit code of check: 0 when everything is in the table (after --add: always 0), 1 when something
is missing.

Details (each command in full, where new rows go; not printed by --help):
  check    lists every game address (0x80xxxxxx / 0x81xxxxxx, FUN_80xxxxxx) written in tools/ or
           docs/ that docs/game/game-code.md doesn't mention yet, with the file and line, so a new find
           doesn't stay buried in one doc. An address counts as known when it appears anywhere in
           a table row (main column or the text), so "level at 0x812A9B74" in a row is enough.
           Also lists draft rows that still need a real name.
  check --add
           the same, then adds a draft row for each missing address: name Unnamed_<address>,
           "?" and where it was seen as the text, and the file as the details.
           Rename it and say what it does afterwards (draft names are left out of Ghidra).
  add      adds one row with a real name: python tools/research/game_code.py add ADDRESS NAME "what it does"
           [--found "how it was found"] [--details "[doc.md](doc.md)"] [--section HEADING]
  find     prints only the rows that match, instead of reading the whole table: an address
           (0x8018BC0C, 8018bc0c or FUN_8018bc0c; also found when it's mentioned inside a row)
           or any word of a name or description (StageMgr, "card code"). Case doesn't matter.
  labels   writes the table's names as a tab-separated list (kind, address, name, text) for
           tools/research/ghidra/apply_labels.ps1. Kind comes from the "<!-- ghidra: ... -->" comment under
           each heading: function, label or comment (sections marked skip are left out).
  New rows go into the right section by address, in address order: main.dol code -> Functions,
  main.dol data -> Data in main.dol, its zero-filled part -> Fixed RAM, below 0x80004000 -> Low
  memory, anything else -> Heap and save block. Hook points and crash addresses (Sites) and code
  caves can't be told apart from functions by address: give --section for those, or move the row.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import re
import struct

PROJECT = Path(__file__).resolve().parents[2]
TABLE = PROJECT / "docs" / "game" / "game-code.md"

ADDRESS = re.compile(r"\b(?:0x|FUN_)(8[01][0-9A-Fa-f]{6})\b")
ROW = re.compile(r"^\|\s*`0x([0-9A-Fa-f]{8})`\s*\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|")
KIND = re.compile(r"<!--\s*ghidra:\s*(\w+)\s*-->")
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
DRAFT = "Unnamed_"

# Numbers that look like game addresses but aren't finds: memory bounds and search ranges.
NOT_FINDS = {
    0x80000000,  # start of MEM1
    0x817FFFFF,  # end of MEM1
    0x81800000, 0x81800080, 0x81800090,  # just past MEM1 (bounds checks, crash read addresses)
    0x81400000, 0x81500000,  # range game_ram.loaded_stages() prefers
    0x81700000,  # OSInit's fallback arena high
    0x805D01C0,  # start of main.dol section 5 (a file layout fact, not a find)
    0x80004000,  # start of main.dol's code (where Low memory ends)
}
# Machine-code words look like addresses too: skip the assembler file and lines that carry an
# instruction comment ("# lwz r4,8(r3)").
CODE_FILES = {"tools/research/no_enemies_asm.py"}
INSTRUCTION_COMMENT = re.compile(r"#\s*(?:lwz|lwzx|stw|stwu|lbz|stb|lhz|sth|lfs|stfs|li|lis|addi|addis|"
                                 r"mr|mflr|mtlr|cmpwi|cmplwi|rlwinm|b|bl|blr|beq|bne|ble|bgt|blt)\b")

# Section headings of docs/game/game-code.md that new rows go into (start of the heading text).
FUNCTIONS, DATA, FIXED, HEAP, LOW = ("Functions", "Data in main.dol", "Fixed RAM",
                                     "Heap and save block", "Low memory")


def table_rows():
    """(kind, address, name, text) for every row of docs/game/game-code.md, in file order."""
    kind = None
    rows = []
    for line in TABLE.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            kind = None
        m = KIND.search(line)
        if m:
            kind = m.group(1)
        m = ROW.match(line)
        if m:
            rows.append((kind, int(m.group(1), 16), m.group(2), m.group(3)))
    return rows


def known_addresses():
    """Every address written anywhere in a table row of docs/game/game-code.md."""
    known = set()
    for line in TABLE.read_text(encoding="utf-8").splitlines():
        if line.startswith("|"):
            known.update(int(a, 16) for a in ADDRESS.findall(line))
    return known


def find_missing():
    """{address: ["file:line", ...]} for addresses in tools/ and docs/ that the table lacks."""
    known = known_addresses() | NOT_FINDS
    files = sorted(p for p in PROJECT.glob("tools/**/*") if p.suffix in (".py", ".java", ".ps1")) \
        + sorted(PROJECT.glob("docs/**/*.md"))
    missing = {}
    for path in files:
        name = path.relative_to(PROJECT).as_posix()
        if path == TABLE or not path.is_file() or name in CODE_FILES:
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if INSTRUCTION_COMMENT.search(line):
                continue
            for a in ADDRESS.findall(line):
                a = int(a, 16)
                if a not in known:
                    missing.setdefault(a, []).append(f"{name}:{n}")
    return missing


def dol_layout():
    """(code ranges, data ranges, zero-filled range) of main.dol, as RAM address ranges."""
    from randomizer.gamedata import GAME
    path = GAME / "sys" / "main.dol"
    if not path.exists():
        sys.exit(f"{path} is missing (needed to pick a section): unpack the game, or give --section")
    head = path.read_bytes()[:0xE0]
    addrs = struct.unpack(">18I", head[72:144])
    sizes = struct.unpack(">18I", head[144:216])
    code = [(a, a + s) for a, s in zip(addrs[:7], sizes[:7]) if s]
    data = [(a, a + s) for a, s in zip(addrs[7:], sizes[7:]) if s]
    bss, bss_size = struct.unpack(">II", head[0xD8:0xE0])
    return code, data, (bss, bss + bss_size)


def section_for(addr, layout):
    """Which section heading of the table a new address belongs under."""
    code, data, bss = layout
    if any(a <= addr < b for a, b in code):
        return FUNCTIONS
    if any(a <= addr < b for a, b in data):   # small data sections sit inside the bss range
        return DATA
    if bss[0] <= addr < bss[1]:
        return FIXED
    return LOW if addr < 0x80004000 else HEAP


def insert_row(addr, name, text, found, details, section):
    """Put one row into the table under the heading that starts with `section`, in address order."""
    for cell in (name, text, found, details):
        if "|" in cell or "\n" in cell:
            sys.exit(f"'|' and line breaks can't go in a table cell: {cell!r}")
    raw = TABLE.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.split(eol)
    start = next((i for i, l in enumerate(lines) if l.startswith("## " + section)), None)
    if start is None:
        sys.exit(f"No section starting with '## {section}' in {TABLE.name}")
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    rows = [i for i in range(start, end) if ROW.match(lines[i])]
    if not rows:
        sys.exit(f"Section '{section}' has no table rows to insert next to")
    at = next((i for i in rows if int(ROW.match(lines[i]).group(1), 16) > addr), rows[-1] + 1)
    lines.insert(at, f"| `0x{addr:08X}` | {name} | {text} | {found} | {details} |")
    TABLE.write_bytes(eol.join(lines).encode("utf-8"))


def details_link(where):
    """The details cell for a 'file:line' where an address was seen: a doc link or the tool file."""
    path = where.split(":")[0]
    if path.startswith("docs/"):
        folder, name = path.split("/")[-2:]
        return f"[{name}]({name})" if folder == TABLE.parent.name else f"[{name}](../{folder}/{name})"
    return f"`{path}`"


def check(add=False):
    missing = find_missing()
    drafts = [r for r in table_rows() if r[2].startswith(DRAFT)]
    if missing and add:
        layout = dol_layout()
        for a in sorted(missing):
            seen = missing[a]
            section = section_for(a, layout)
            insert_row(a, f"{DRAFT}{a:08X}", f"? (seen in `{seen[0]}`)", "",
                       ", ".join(dict.fromkeys(details_link(w) for w in seen)), section)
            print(f"  added 0x{a:08X} under '{section}' (seen in {', '.join(seen)})")
        print(f"Added {len(missing)} draft row(s): give each a name and say what it does.")
        drafts = [r for r in table_rows() if r[2].startswith(DRAFT)]
        missing = {}
    if drafts:
        print(f"{len(drafts)} draft row(s) still need a name: "
              + ", ".join(f"0x{r[1]:08X}" for r in drafts))
    if not missing:
        print(f"All addresses in tools/ and docs/ are in {TABLE.name} ({len(table_rows())} rows).")
        return 0
    print(f"{len(missing)} address(es) not in {TABLE.name} yet "
          "(add a row, mention it in one, or run check --add):")
    for a in sorted(missing):
        print(f"  0x{a:08X}  {', '.join(missing[a])}")
    return 1


def add(address, name, text, found, details, section):
    """Add one named row (refuses an address or name the table already has)."""
    addr = int(address, 16)
    if not NAME.fullmatch(name):
        sys.exit(f"Name {name!r}: letters, digits and _ only (it becomes a Ghidra label)")
    rows = table_rows()
    if any(r[1] == addr for r in rows):
        sys.exit(f"0x{addr:08X} already has a row")
    if any(r[2] == name for r in rows):
        sys.exit(f"The name {name} is already used")
    section = section or section_for(addr, dol_layout())
    insert_row(addr, name, text, found or "", details or "?", section)
    print(f"Added 0x{addr:08X} {name} under '{section}'")
    return 0


def find(query):
    """Print the table rows that mention an address or contain a word (exit 1 when none do)."""
    q = query.strip()
    m = re.fullmatch(r"(?:0x|FUN_)?([0-9A-Fa-f]{8})", q)
    heading = ""
    hits = []
    for line in TABLE.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            heading = line[3:].split(" (")[0]
        if not ROW.match(line):
            continue
        found = (int(m.group(1), 16) in {int(a, 16) for a in ADDRESS.findall(line)}) if m \
            else q.lower() in line.lower()
        if found:
            cells = [c.strip() for c in line.strip("|").split("|")]
            hits.append(f"{cells[0].strip('`')}  {cells[1]}  [{heading}]\n    {cells[2]}  "
                        f"({'found by ' + cells[3] + '; ' if cells[3] else ''}details {cells[4]})")
    if not hits:
        print(f"Nothing in {TABLE.name} matches {query!r}: search the docs, then add what you find.")
        return 1
    print("\n".join(hits))
    return 0


def labels(out):
    rows = [r for r in table_rows() if r[0] in ("function", "label", "comment")]
    drafts = [r for r in rows if r[2].startswith(DRAFT)]
    rows = [r for r in rows if not r[2].startswith(DRAFT)]
    names = [r[2] for r in rows]
    bad = [n for n in names if not NAME.fullmatch(n)]
    dupes = sorted({n for n in names if names.count(n) > 1})
    if bad or dupes:
        sys.exit(f"Fix these names in {TABLE.name} first: bad {bad}, used twice {dupes}")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        for kind, addr, name, text in rows:
            text = text.replace("`", "").replace("\t", " ")
            f.write(f"{kind}\t{addr:08X}\t{name}\t{text}\n")
    print(f"Wrote {len(rows)} names to {out}"
          + (f" (left out {len(drafts)} draft row(s) without a name)" if drafts else ""))
    return 0


def main():
    # The table has characters like "−" and "→"; print them as UTF-8 so a piped or redirected
    # output (Windows defaults to cp1252 there) doesn't crash.
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\nDetails")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="list addresses missing from the table")
    c.add_argument("--add", action="store_true", help="add a draft row for each missing address")
    a = sub.add_parser("add", help="add one named row")
    a.add_argument("address", help="e.g. 0x8018BC0C")
    a.add_argument("name", help="our name, e.g. StageMgr_SetPending")
    a.add_argument("text", help="what it does (end with ? for a guess)")
    a.add_argument("--found", help='how, e.g. "Ghidra" (default: empty)')
    a.add_argument("--details", help='doc or code link, e.g. "[area-warp.md](area-warp.md)"')
    a.add_argument("--section", help="heading to put it under (e.g. Sites, Code caves); default: by address")
    f = sub.add_parser("find", help="print the rows matching an address or a word")
    f.add_argument("query")
    lab = sub.add_parser("labels", help="write the names for Ghidra")
    lab.add_argument("out")
    args = ap.parse_args()
    if args.cmd == "check":
        return check(args.add)
    if args.cmd == "add":
        return add(args.address, args.name, args.text, args.found, args.details, args.section)
    if args.cmd == "find":
        return find(args.query)
    return labels(args.out)


if __name__ == "__main__":
    sys.exit(main())
