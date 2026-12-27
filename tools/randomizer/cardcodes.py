"""Card-input codes: the game's 35 codes and what each one gives.

What it does:
  The game keeps its 35 codes in main.dol as a table of 9 digits each (RAM 0x805f8a28, see
  docs/game/card-codes.md); entry i always gives reward i. This library reads the codes and works out
  each entry's reward with a seed's DB tables (evolution_shuffle can put another species, or
  normal colours, behind a code). The codes themselves are never changed.

How to run (from the project folder): a library, used by tools/randomizer/randomize.py (sync_skins)
and tools/research/items.py (read_codes, reward_names).
On its own, to print the normal codes and rewards:
  python tools/randomizer/cardcodes.py
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import struct

from randomizer.gamedata import dol_read

CODE_TABLE = 0x805f8a28      # CardCodeDigits: RAM address of entry 0's digits
ENTRY = 36                   # 9 big-endian u32 digits
REWARD_TABLE = 0x805f937c    # CardCodeRewards: per entry: u32 card number, u32 CreatureTable row (or item id)
FIRST, ROW = 0x20, 56        # DB table header size, ActorTable/CreatureTable row size

# Entry number -> vanilla reward (order fixed by the game; see docs/game/card-codes.md).
REWARDS = [
    "Flamerax", "Mizusar", "Bombzar", "Scarazook", "Optoger",
    "Tekkadorax (card colours)", "Hikolossa (card colours)", "Shakablad (card colours)",
    "Zuwakrid (card colours)", "Daidongu (card colours)", "Spikanor (card colours)",
    "Florami (card colours)", "Shimadoros (card colours)", "Butobasu (card colours)",
    "Gorberus (card colours)", "Zappizor (card colours)", "Totegarda (card colours)",
    "Yagizora (card colours)", "Komainu (Skull costume)", "Komainu (Jumpsuit costume)",
    "Komainu (Stuffed costume)",
    "Galaxy Sword", "Galaxy Lance", "Galaxy Axe", "Galaxy Glove", "Galaxy Blaster",
    "Gem Sword S", "Drill Lance S", "Giga Axe S", "Cat Glove S", "Ninja Blaster S",
    "Attack Mineral", "Guard Mineral", "Life Mineral", "Super Mineral",
]
SPECIES = list(range(0, 5))
COSMETIC = list(range(5, 21))
ITEMS = list(range(21, 35))


def read_codes():
    """The 35 vanilla codes as 9-character digit strings, read from main.dol."""
    table = dol_read(CODE_TABLE, len(REWARDS) * ENTRY)
    codes = []
    for i in range(len(REWARDS)):
        digits = struct.unpack(">9I", table[i * ENTRY:(i + 1) * ENTRY])
        assert all(d < 10 for d in digits), f"entry {i} isn't a digit code; wrong main.dol?"
        codes.append("".join(map(str, digits)))
    return codes


def species_names(db):
    """English species name of each Spectrobe entry (0-20) with this seed's DB tables."""
    from randomizer.evolution import english_names   # only needed here
    name = english_names()
    actors, ct = db.table("ActorTable"), db.table("CreatureTable")
    rewards = struct.unpack(">70I", dol_read(REWARD_TABLE, 35 * 8))
    out = []
    for i in SPECIES + COSMETIC:
        row = rewards[2 * i + 1]
        a = struct.unpack(">I", bytes(ct[FIRST + row * ROW:FIRST + row * ROW + 4]))[0]
        out.append(name(struct.unpack(">I", bytes(actors[FIRST + a * ROW + 16:FIRST + a * ROW + 20]))[0]))
    return out


def reward_names(db):
    """What each entry gives with this seed's DB tables: other features (evolution_shuffle) can
    put another species in a code's creature row, or switch its skin off (CardTable 0)."""
    cards = db.table("CardTable")
    rewards = struct.unpack(">70I", dol_read(REWARD_TABLE, 35 * 8))
    out = list(REWARDS)
    costumes = {1: "Skull", 2: "Jumpsuit", 3: "Stuffed"}
    for i, n in zip(SPECIES + COSMETIC, species_names(db)):
        card = rewards[2 * i]
        skin = struct.unpack(">I", bytes(cards[FIRST + card * 4:FIRST + card * 4 + 4]))[0]
        if skin and n == "Komainu":
            n += f" ({costumes[skin]} costume)"
        elif skin:
            n += " (card colours)"
        if i >= 5 and not skin:
            n += f" (normal colours; was {REWARDS[i]})"
        out[i] = n
    return out


SKIN_LIST = 0x805f8f78        # CardCodeSkins: u32 skin per Spectrobe entry (0-20), passed when the reward is made


def sync_skins(db):
    """The reward's skin comes from SKIN_LIST in main.dol, not CardTable (Ghidra: CardCode_CreateSpectrobe, 0x803920a0, passes
    &SKIN_LIST[entry]). evolution_shuffle sets CardTable to 0 for card-colour codes whose species has
    no card-colour model; copy those zeros into SKIN_LIST (a memory patch) so the game uses them."""
    from randomizer.gamedata import MEMORY_PATCHES
    cards = db.table("CardTable")
    rewards = struct.unpack(">70I", dol_read(REWARD_TABLE, 35 * 8))
    skins = list(struct.unpack(">21I", dol_read(SKIN_LIST, 21 * 4)))
    changed = False
    for i in COSMETIC[:13]:                 # card-colour entries 5-17 (Komainu costumes stay)
        card = rewards[2 * i]
        if skins[i] and not struct.unpack(">I", bytes(cards[FIRST + card * 4:FIRST + card * 4 + 4]))[0]:
            skins[i], changed = 0, True
    if changed:
        MEMORY_PATCHES[SKIN_LIST] = struct.pack(">21I", *skins)


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    for code, reward in zip(read_codes(), REWARDS):
        print(f"{code[:3]}-{code[3:6]}-{code[6:]} -> {reward}")
