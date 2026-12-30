# Log book

How the game records which Spectrobes you have had, and how the randomizer's log book checks use it.

Tools: randomizer/placed_logbook.py, live/game_ram.py, randomizer/check_tracker.py | See also: [story-progress.md](story-progress.md), [logic.md](../randomizer/logic.md), [fossils.md](../randomizer/fossils.md), [archipelago.md](../archipelago/archipelago.md)

The Tracker tab (which species you have had) and the log book checks (below) use it.

## Where it is
- **A 40-byte bitfield, one bit per `ActorTable` row** (317 rows), **LSB-first within each
  byte**: actor row `i` is bit `i % 8` (value `1 << (i % 8)`) of byte `i // 8`.
- **Save file:** `gmdt00.bin` **+0xA66** (inside the part written by FUN_80131318, which starts
  at +0x04).
- **RAM (MEM1):** `0x812A1FA2`. That section of the save is a straight copy of
  a heap block, so RAM = `0x812A153C` + save offset. It's heap, so the address may move between
  boots or game versions; find it again with `python tools/live/dolphin_mem.py find <first bytes>`
  or by taking save offset +0xA66 against the block's new base.
- It is **not** in the Wi-Fi ranking block (`0x806B3E50`, gmdt +0x8848).
- The ship's log book screen reads this bit: setting it in RAM makes the species appear there.

## What sets a bit
- Spectrobes use their `ActorTable` row (`CreatureTable` column `actor_row`; for most
  Spectrobes that is creature row + 73). Leo (S006A, `CreatureTable` row 131) is `ActorTable` row 204.
- A fossil sets the bit **when it is awakened**, not when it is excavated.
- Bits 0-15 include story characters (Rallen, Jeena, Radese, Gretta, Salia, Krux, Grant,
  Kotetsu), so it is probably a general "met/obtained" record, not only for Spectrobes.
  No enemy bits are set, even after fights.
- Only forms actually obtained are set: owning Mayarex leaves Mayar clear, while evolving Torga sets
  both Torga and Torgazar.

Not known: whether clearing a bit hides the entry, and where enemies are recorded.

## Owned Spectrobes list
Records of **0xCC bytes** (e.g. at 0x812A2F60): `u32 CreatureTable row` at +0x00,
name (ASCII, NUL-terminated) at +0xA4. Empty slots have row 0. The list's count is not pinned
down (a byte at 0x812A9AA3 goes up by one at awakening; unchecked).

## What the game code does
Read from `main.dol`.

- **The bits are game flag set 0.** The script condition `meetEnabled(n)` tests bit *n* of it, with *n* = the
  `ActorTable` row, no offset (its set number is the constant at `0x8077CFE4`, 0). It is an ordinary condition, so
  inside an event's `when` it is looked at every frame, not only at the area load.
- **Child of species Sxxx: row 186 + 3 x number** (S006 Leo = 204, S005 Komainu = 201). S015 is unused: 28 species.
- **What sets a bit:** `Spectrobe_StorageCreate` (every new Spectrobe, at once), `Spectrobe_Evolve` (the new form only),
  and the script command `enableMeet`. No code that clears one was found.

| How you get it | Sets a child's bit? |
|---|---|
| Awakening a fossil in the ship's Lab | yes, that species |
| Evolving | no, only the adult or evolved form's |
| Card codes | Komainu only (the three costume codes); the others give evolved forms |
| New game | Komainu's, from the start; also two adults and Pegatinum |
| The game's bonus Komainu (`0x803B5DDC`, checks keys 91-93) | Komainu only |
| A cleaned fossil from the story, a check or another player | no, not before it is awakened |

- Awakening has one caller, the Lab screen, and only the seven ship scripts open the Lab. All seven run `sys_ship`.
- `mode14On` / `mode19On` ask `ModeServer_ModeFinished`: they are true for the one frame in which that screen has just
  **closed**.
- The bonus Komainu code uses keys 92-93, which [archipelago.md](../archipelago/archipelago.md) (*Flags of our own*)
  lists as free. Nothing of the randomizer's uses them.

## Log book checks
Option `logbook_checks` (`placed_logbook.py`): the first awakening of each kind of child Spectrobe gives a shuffled
item.

**Giving it.** One new event per species in `sys_ship`, the script all seven ships share; no new machine code:
`when meetEnabled(186 + 3s) and not keyEnabled(k) and the story is calm`: `enableKey(k)`, `addItem`, `startItemDialog`.
- An item box can't open while the Lab is open (only from the walking screens). It opens when the Lab closes.
- Several awakenings in one visit: `itemboxes.py` shows the boxes one after another (12 can wait). Progressive items
  take turns (`placed_deposits.take_turns`), cleaned fossils use `addCleanStone`, as elsewhere. Two progressive
  items given in one visit need this ([logic.md](../randomizer/logic.md), *The same fault once more*).
- **Calm story** (`placed_logbook.WAIT`): the item waits while the ship runs scenes by itself: before 1.4.13 (the
  Lab tutorial); from 1.6.9 up to 1.7.0 (a talk starts as the Lab closes at 1.6.12 and then the story leaves the ship);
  and from 1.10.0 (the story goes on after any Evolve Mineral box) up to 1.11.5 (after the planet-menu tutorial). None
  of those steps needs an item, so an item can't wait for itself. A waiting item comes on the first ship visit after
  that.

**Done flag.** The bit says "awakened", a key of the randomizer's says "item given". Without the key every ship
visit would give the item again. If the game stops in between, the event is still waiting next time.
- Keys **2720 + species number**. Dig spots use keys 288-2119 (1,832 spots, growing upwards). **Never 2752-2847**:
  those bits are the Archipelago item counter and seed mark (`AP_SAVE`). `spot_checks.flag_numbers` stops with an error
  before 2720.
- For the Archipelago client and the tracker that is flag `["dig", 2432 + number]`; `["key", n]` reads only keys
  below 288.
- Bit, key and item are all kept by save and Retry.

**Which species.** Children only, without Komainu (owned from the start): **27 at most**.
- All 28 can be dug before the goal, the last ones once Slayso opens (4.18.2). The fossil shuffle swaps species one for
  one, so that holds in every seed.
- Two are rare as random digs: Gorpod 8%, Zuwapod 10% (unshuffled names); all others are 19-38% in their best area. But
  20 of the 28 places, both rare ones included, also have a Lost Memo spot that gives the same fossil on every visit
  (with `memo_spots_after` at its default). So no species has to be left out for being rare.
- Digs needed for a seed's species, always digging in the best place (from simulations; the real number is higher):

| Species that count | Using Lost Memo spots: middle / 1 in 10 needs more than | Random digs only |
|---|---|---|
| 10 | 15 / 23 | 30 / 47 |
| 15 | 22 / 31 | 40 / 59 |
| 27 | 40 / 50 | 59 / 80 |

**Setting.** "Log book checks", a number from 0 to 27: 0 = off, 27 = every kind (the default). The seed picks which
species (`logic.logbook_species`). Each item takes the place of an Orange or Pink Mineral. The spoiler and the Tracker
tab name the species.

**Logic.** Rule: `Story 1.4.13` and `Species Sxxx` (a fossil found as an item, or a reachable fossil pool), in the
region `WII_SHIP`. `seed_plan.py` applies the fossil shuffle, so Archipelago needs no game files. A fossil can't end
up needed for itself: the fill only places an item where it can be reached without it. Each check adds one common
mineral to the pool, which card-code items may replace.

**Archipelago:** 27 location IDs at the end of `ids.json`.

**Left out:** adult and evolved forms, Komainu, Spectrobes from card codes, a choice of which species count, a mark in
the game's log book for species that still have an item.

**What to know**
- Awakening needs room in the Incubator or boxes. With none the game shows "There are no empty Spectrobe slots. Go to
  the Lab Menu and create an empty Spectrobe slot.", the fossil stays, and there is no mark and no item.
- If the game is stopped before saving, neither the mark nor the item is kept.
- An important item can wait behind a certain species, so you may have to dig for it.
- On an existing save, the species it already has give all their items at the next ship visit. Minerals and
  Lost Memos come without an item box.
- The Tracker tab counts a check that was passed before the seed was built as given, its item too, so on an older save
  it can leave out "first find its fossil".
