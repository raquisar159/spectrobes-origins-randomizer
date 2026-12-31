"""Shuffled passive skills: each adult and evolved Spectrobe gets another one's built-in skill (option passive_skills).

What it does:
  A library for randomize.py. Every adult and evolved Spectrobe has one skill that works by itself (Auto Guard, Damage
  Up, Fire Boost, ...). They trade places. A line stays in one style: an adult with Damage Up grows into an evolved form
  with Damage Up+. Attacks, combos and stats stay.

How to run (from the project folder):
  python tools/randomizer/passive_skills.py SEED   prints who gets what with that seed (without the evolution shuffle)

Details
  The skill is in two places, and both change: its number in the CreatureTable row (byte 0x21; the game looks there for
  whoever has no list of learned skills), and one entry of kind 9 in the row's part of LearnContentsTable, whose
  SkillTable row holds the name, the text and the numbers. The level it is learned at stays with the Spectrobe.
  Kind 8 is the special attack and stays.
  Most texts name their owner ("Protects both Tekkadon and you"), so that name becomes "it".
  The last passive skills (Fire Boost++, ...) belong to the five card-code forms and trade places with whatever is left.
"""
import random
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
from randomizer.gamedata import GAME, OUT_FILES, LxmfDatabase
from randomizer.testing import set_string

FIRST, CREATURE, LEARN, CONTENT, SKILL = 0x20, 56, 8, 8, 20      # tables start here; the size of a row in each
NUMBER, PASSIVE = 0x21, 9                        # CreatureTable's byte; the kind of a LearnContentsTable entry
STRINGS = "DB/StringEngTable.bin", "DB/StringEngTableIndex.bin"
ADULT, EVOLVED = 1, 2


def owners(db):
    """[(creature row, form, actor name, place of its passive skill's LearnContentsTable entry)], in table order."""
    from randomizer.evolution import _rows
    learn, contents = db.table("LearnTable"), db.table("LearnContentsTable")
    out = []
    for row, _, form, name in _rows(db):
        if form not in (ADULT, EVOLVED) or not name.startswith("S"):
            continue
        start, count = struct.unpack(">2I", bytes(learn[FIRST + row * LEARN:FIRST + (row + 1) * LEARN]))
        places = [FIRST + i * CONTENT for i in range(start, start + count) if contents[FIRST + i * CONTENT + 2] == PASSIVE]
        if len(places) == 1:
            out.append((row, form, name, places[0]))
    return out


def read_text(files, string_id):
    text, index = files
    at = 0x20 + struct.unpack_from(">I", index, 0x20 + 4 * (string_id - 1))[0]
    return text[at:text.index(b"\0", at)].decode("utf-8")


def plan(rng, adults, evolved, upgrade):
    """{creature row: creature row whose skill it gets}. adults, evolved: the owners' rows; upgrade: {adult's row: row of
    the evolved form with the better version of its skill}. The row after an adult's is what it grows into."""
    gets = dict(zip(adults, rng.sample(adults, len(adults))))
    gets.update({row + 1: upgrade[source] for row, source in list(gets.items()) if row + 1 in evolved})
    left = [r for r in evolved if r not in gets.values()]
    gets.update(zip([r for r in evolved if r not in gets], rng.sample(left, len(left))))
    return gets


def passive_skills(db, rng, log):
    """Shuffle them; one spoiler line per Spectrobe. After evolution_shuffle."""
    from randomizer.evolution import english_names
    creatures, contents, skills = db.table("CreatureTable"), db.table("LearnContentsTable"), db.table("SkillTable")
    actors, english = db.table("ActorTable"), english_names()
    files = [OUT_FILES.get(name) or (GAME / name).read_bytes() for name in STRINGS]
    had, names, called = owners(db), {}, {}
    for row, _, _, place in had:
        actor, = struct.unpack_from(">I", creatures, FIRST + row * CREATURE)
        called[row] = english(struct.unpack_from(">I", actors, FIRST + actor * CREATURE + 16)[0])
        skill, = struct.unpack_from(">H", contents, place)
        name, text = struct.unpack_from(">2I", skills, FIRST + skill * SKILL)
        names[row], old = read_text(files, name), read_text(files, text)
        new = old.replace(called[row], "it")
        files = set_string(*files, text, new[0].upper() + new[1:])
    OUT_FILES.update(zip(STRINGS, files))
    adults, evolved = ([r for r, f, _, _ in had if f == form] for form in (ADULT, EVOLVED))
    by_name = {names[r]: r for r in evolved}
    gets = plan(rng, adults, evolved, {r: by_name[names[r] + "+"] for r in adults})
    # an entry's skill row and the two bytes that go with it; its kind and level (bytes 2 and 3) stay
    moves = {row: (creatures[FIRST + row * CREATURE + NUMBER], bytes(contents[at:at + 2]), bytes(contents[at + 4:at + 6]))
             for row, _, _, at in had}
    for row, _, _, at in had:
        number, skill, more = moves[gets[row]]
        creatures[FIRST + row * CREATURE + NUMBER] = number
        contents[at:at + 2], contents[at + 4:at + 6] = skill, more
        log.append(f"{called[row]}: {names[row]} -> {names[gets[row]]}")


if __name__ == "__main__":
    lines = []
    passive_skills(LxmfDatabase(), random.Random(f"{sys.argv[1] if sys.argv[1:] else 42}-passive-skills"), lines)
    print("\n".join(lines))
