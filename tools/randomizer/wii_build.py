"""The SD card folder for a real Wii: the randomizer's patch as the Riivolution channel reads it.

What it does:
  After a build, writes output/randomizer/Wii SD card/. What is in it goes to the top of an SD card:
    riivolution/spectrobes-randomizer-seed.xml       what the Riivolution channel shows, and the changes to the running game
    spectrobes-randomizer/files-SEED-CODE/DATA/...   the changed game files
    spectrobes-randomizer/save-SEED/                 empty; the game saves here, so the save on the Wii itself isn't touched
  The folders are named after the seed and what is in them, so files of another build on the same card never mix in.

How to run (from the project folder):
  python tools/randomizer/randomize.py --wii         build, then write the folder (the window: "Build for a real Wii")
  python tools/randomizer/wii_build.py               check the folder of the last build again
  A library otherwise: randomize.py calls write().

Notes:
  Solo games only. The keyboard keys (keyboard_moves) are off in it: they need the program on the PC.
  Built and checked in Dolphin; docs/randomizer/real-wii.md says what only a real Wii can show. For testers: docs/players/wii-guide.txt.
  The folder holds parts of the game: everyone builds it from their own copy, never pass one on.

Details
  The Riivolution channel lists CHOICES under "Randomizer", so a tester can go from the smallest change to the whole one.
  The part of the heap block that no feature writes is filled with zeros: Dolphin's memory starts empty, a Wii's doesn't.
  All but BI2: the disc's start program puts its settings there, and the game's start reads two of them.
  The channel doesn't make the save folder by itself (its EMU module only looks into it), so it has to be there.
"""
import hashlib
import re
import shutil
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works

from randomizer import skip_boot
from randomizer.gamedata import HEAP_BLOCK, HEAP_BLOCK_END

FOLDER = "Wii SD card"                          # inside output/randomizer/
HOME = "spectrobes-randomizer"                  # the folder on the card
CHOICES = (("Whole randomizer", ("files", "code", "start")),            # what the channel shows, and its patches
           ("Normal start screens", ("files", "code")),
           ("Test 1 - start only", ("start",)),
           ("Test 2 - files only", ("files",)))
MEM1 = range(0x80004000, 0x81800000)            # where the game and its memory are
BI2 = range(HEAP_BLOCK_END - 0x2000, HEAP_BLOCK_END - 0x2000 + 0x40)      # the disc's settings (bi2.bin), the part with values in it
CLEAR_AT_MOST = 0x1000                          # bytes in one <memory> line


def free_parts(patches):
    """{RAM address: zeros} for each part of the heap block that no patch writes, but for the disc's settings (BI2)."""
    out, at = {}, HEAP_BLOCK
    for start, data in sorted([*patches.items(), (BI2.start, bytes(len(BI2))), (HEAP_BLOCK_END, b"")]):
        if start < HEAP_BLOCK:
            continue
        while at < start:
            size = min(start - at, CLEAR_AT_MOST)
            out[at] = bytes(size)
            at += size
        at = max(at, start + len(data))
    return out


def problems(patches, files=()):
    """What a Wii would trip over, as a list of sentences. files: the changed files' paths under DATA."""
    out, end = [], 0
    for at, data in sorted(patches.items()):
        if at < end:
            out.append(f"two memory changes overlap at {at:08X}")
        if at not in MEM1 or at + len(data) - 1 not in MEM1:
            out.append(f"a memory change at {at:08X} is outside the game's memory")
        if at < BI2.stop and at + len(data) > BI2.start:
            out.append(f"a memory change at {at:08X} is on the disc's settings, which the game's start reads")
        end = max(end, at + len(data))
    out += [f"the Riivolution channel skips names that start with a dot: {f}" for f in files if "/." in f"/{f}"]
    lower = [f.lower() for f in files]
    out += [f"two files that a card can't tell apart: {f}" for f in sorted({f for f in lower if lower.count(f) > 1})]
    return out


def xml(patches, files_folder, save_folder, memory_lines):
    """The channel's .xml. files_folder, save_folder: their places on the card; memory_lines: randomize.memory_lines."""
    start = skip_boot.patches()
    code = {at: data for at, data in patches.items() if at not in start}
    choices = "".join(f'        <choice name="{name}">{"".join(f"""<patch id="{p}" />""" for p in parts)}</choice>\n' for name, parts in CHOICES)
    return f"""<wiidisc version="1">
  <id game="RXXE" />
  <options>
    <section name="Spectrobes Randomizer">
      <option name="Randomizer" default="1">
{choices}      </option>
      <option name="Save on the SD card" default="1">
        <choice name="Yes"><patch id="save" /></choice>
      </option>
    </section>
  </options>
  <patch id="files" root="/{files_folder}">
    <folder external="DATA" disc="/DATA" create="false" recursive="true" />
  </patch>
  <patch id="code">
{memory_lines({**code, **free_parts(patches)})}  </patch>
  <patch id="start">
{memory_lines(start)}  </patch>
  <patch id="save" root="/{HOME}">
    <savegame external="/{save_folder}" clone="false" />
  </patch>
</wiidisc>
"""


def write(out, patch, seed, patches, memory_lines):
    """Write the folder from the build in `out` (its files are in out/patch/DATA). Returns (folder, its .xml)."""
    data = out / patch / "DATA"
    files = {f.relative_to(data).as_posix(): f for f in sorted(data.rglob("*")) if f.is_file()}
    if wrong := problems({**patches, **free_parts(patches)}, files):
        raise SystemExit("This build can't go on a Wii:\n  " + "\n  ".join(wrong))
    mark = hashlib.sha256()
    for name, file in files.items():
        mark.update(name.encode() + b"\0" + hashlib.sha256(file.read_bytes()).digest())
    card = out / FOLDER
    files_folder, save_folder = f"{HOME}/files-{seed}-{mark.hexdigest()[:6]}", f"{HOME}/save-{seed}"
    shutil.rmtree(card, ignore_errors=True)
    shutil.copytree(data, card / files_folder / "DATA")
    (card / save_folder).mkdir()
    (card / "riivolution").mkdir()
    file = card / "riivolution" / f"{patch}.xml"
    file.write_text(xml(patches, files_folder, save_folder, memory_lines), encoding="utf-8")
    return card, file


def check(card):
    """Problems of a finished folder, read back from its .xml, as a list of sentences."""
    found = list((card / "riivolution").glob("*.xml"))
    if len(found) != 1:
        return [f"{len(found)} .xml files in {card / 'riivolution'}, not 1"]
    text = found[0].read_text(encoding="utf-8")
    lines = [(int(at, 16), bytes.fromhex(value)) for at, value in re.findall(r'<memory offset="0x(\w+)" value="(\w+)"', text)]
    patches = dict(lines)
    root, save = re.search(r'id="files" root="/([^"]+)"', text)[1], re.search(r'<savegame external="/([^"]+)"', text)[1]
    data = card / root / "DATA"
    files = [f.relative_to(data).as_posix() for f in data.rglob("*") if f.is_file()]
    out = problems(patches, files)
    if len(patches) != len(lines):
        out.append("the same place in memory is changed twice")
    if free_parts(patches):
        out.append("part of the heap block is neither used nor cleared")
    if not files:
        out.append("there are no changed files")
    if not (card / save).is_dir():
        out.append("the folder for the save is missing")
    return out


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.split("\nDetails")[0])
        return
    from randomizer.randomize import OUT
    if not (OUT / FOLDER).is_dir():
        raise SystemExit("The last build has no Wii folder: python tools/randomizer/randomize.py --wii")
    wrong = check(OUT / FOLDER)
    print("\n".join(wrong) or f"{OUT / FOLDER}: nothing wrong found")
    raise SystemExit(bool(wrong))


if __name__ == "__main__":
    main()
