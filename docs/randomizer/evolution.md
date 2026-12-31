# Spectrobe evolution lines

How the game stores Spectrobe evolution lines, and how the randomizer shuffles them.

Tools: randomizer/evolution.py | See also: [enemy-data.md](../game/enemy-data.md)

The facts come from `DB/CreatureTable.bin` and `DB/ActorTable.bin` (copies of the tables inside
`DB.LXMF`).

## Where the lines are
- ActorTable rows 186–279 are Spectrobes, named `S000A` … `S035C`. Kind (bytes 32–33): **2 = child**
  (the `A` names), **3 = adult/evolved** (`B`, `C`). So `S000A → S000B → S000C` is one line.
- CreatureTable (232 rows of 56 bytes from 0x20) has one row per form. Rows 113–199 are lines
  S000–S028, three rows each, in order child, adult, evolved.

| CreatureTable bytes | Meaning |
|---|---|
| 0–3 | ActorTable row (which model/name this form is) |
| 4 | **line number** (`0x25` = S000, `0x26` = S001, …). Also the FamilyTable row, probably |
| 5 | form: 0 child, 1 adult, 2 evolved (bytes 44–47 repeat it as a u32) |
| 6 | probably the element: S000–S006 = 1, S007–S013 = 2, S014–S019 = 3, S020–S024 = 5, S025–S028 = 4 |
| 7 | how a child moves: 0 walks, 1 flies (read by `0x80225658`; scripts: `childByte7==`). Flyers: Hiko, Ukabi, Shakin, Tamazoa, Hananomi, Totemo, Aoi (S002, S008, S011, S012, S019, S026, S028) |
| 12–15 | float: 0.5 for children, 1.0–2.5 for adults/evolved (scale?) |
| 20–22 | stats; children around 0x14–0x19, adults 0x64–0x7d, evolved 0x73–0x96 |
| 40–41 | 0x14, then a row number that is 0 for children (an adult/evolved-only link) |

- `LearnTable` row N belongs to CreatureTable row N (skills/attacks; see [enemy-data.md](../game/enemy-data.md)).
- Rows 200–217 are odd lines: line bytes 0x42–0x47 with only an evolved form (`S029C`–`S034C`) and
  **`S005A`/`S005B` used as filler** for the child and adult rows. Probably the code/event-only
  Spectrobes. Any code that looks lines up by child name must take the *first* match (row 128 for
  S005A), or it picks up these filler rows.
- `S015` (rows 158–160) has flat, identical stats, no 40–41 link and no name. It's unused, so it's left out.
- **English names:** a Spectrobe's name is `StringEngTable` string number (ActorTable ID − 1); string
  N starts at `StringEngTableIndex` u32 at 0x20 + 4N, plus 0x20. S000 = Tekka,
  Tekkadon, Tekkadorax; S005 = Komainu line; S028 = Aoi line. S029C–S034C = Flamerax, Mizusar,
  Bombzar, Scarazook, Optoger, Pegatinum (code-only evolved forms); S035C = Kaio.

## How evolving works in the game
From 30johner's GameFAQs walkthrough (see `CREDITS.md`).

- 28 normal lines (child, adult, evolved) plus 6 special Spectrobes: 5 code-only evolved forms and
  one story helper that doesn't fight. Only adults and evolved forms fight; children help explore.
- Child at **level 5+** + an **Evolve Mineral** → adult. Adult at **level 30+** → evolved (the evolved
  form relearns its skills from scratch, which fits LearnTable following the row).
- The first evolution is a story tutorial at Haven Village (Radese, then your ship), and you evolve
  just one Spectrobe there. Free evolving (Evolve Minerals in the wild) opens after the Tree of Life area.
- A later story gate needs **an evolved form of each property (element)** in your party. The shuffle
  moves the element with the adult/evolved rows, and every evolved form is still reachable from some
  child, so the gate stays passable. Which child leads to which element changes, though.
- Code-unlocked Komainu variants (skull/jumpsuit/stuffed) only change the child's look.

## How the shuffle works
The game's evolve step needs "the next form in this line". It isn't known whether it finds that
by row + 1 or by (line byte, form + 1), so the shuffle keeps **both** true:
- every row stays where it is and keeps its line/form bytes (4–5);
- the rest of each **adult** row (ActorTable link, stats, element) and its LearnTable row trades
  places with another line's adult; **evolved** rows do the same among the 26 normal lines *plus*
  the 5 code-only slots (rows 202/205/208/211/214: Flamerax, Mizusar, Bombzar, Scarazook, Optoger).
  Child rows never move.

So a child stays itself (wild fossils, story gifts and the tutorial evolution choice look normal),
grows into a random adult, and that adult into a random evolved form, possibly a code-only one.
The card codes hand out creature rows by number ([card-codes.md](../game/card-codes.md)),
so a code gives whatever sits in its row; the spoiler log lists that ("Code for Flamerax now
gives Hikolossa"). Every element is kept among the 26 normal evolved slots (seeded reshuffle), so the
"evolved form of each element" gate never needs codes. Pools: `POOL` and `CODE_POOL` in
`tools/randomizer/evolution.py`.

## Options
- **`evolution_shuffle`** ("Shuffle evolutions", on by default): with `--no-evolution-shuffle` every line and every
  card code keeps the game's own Spectrobes. `starters` still works: the pair is drawn as usual, and since no row changes, the new game's
  list is patched to the pair's own rows (as for the evolved pair, *Starting pair option*). `code_evolutions` then does nothing, so the
  window hides it.
- **Code-only forms in the pool** (on by default): `randomize.py --no-code-evolutions` keeps the 5 code-only slots out
  (`evolution.CODE_FORMS = False`): evolved forms shuffle among the 26 normal lines only, each code gives its own Spectrobe and
  no child grows into Flamerax & co. The 16 card-colour and costume rewards can't join any pool
  (only the card screen hands out a skin), nor can Pegatinum or Kaio (no code gives them).

## Card-colour codes
13 codes give a normal evolved row with skin 1 (`CardTable[card#]`), which
loads `<name>_CL` model/texture files (`CHARA/S000C_CL.LXMF`, …) and `_cl` icons. Only those 13
species have them. When a skinned code's row holds a species without them, the shuffle sets that
card's skin to 0 (normal colours) instead of letting the game look for missing files. A species that
has card colours keeps them. The spoiler log lists every such code. (`CARD_INPUT/CardInputOffsetParam.txt`
only holds a height offset per reward model, so a moved reward may sit a bit high or low on the card
screen; cosmetic.)

The Card Input Machine unlocks only after the 4th planet (walkthrough). Shuffled code rewards are not verified in the game.

## Icon list in main.dol
The evolve screen builds an icon name with `sprintf("%s%s.tpl", icon, skin)`:
`icon` comes from a list of 105 pointers at **`0x806445FC`** in main.dol (`vr_ico_s000a` …
`vr_ico_s034c`), indexed by **creature row − 113**; `skin` from a list at `0x806447A0` (`""`,
`_cl`, `_sv`, `_gd`, `_t01`–`_t03`, `_mt`). The icon archive itself
(`LAYOUT/VR/icon_arc/S020B.arc`) is loaded by the actor's *name*. If the list and the row disagree,
the lookup (`0x800e357c`) returns null and the game crashes (`Invalid read from 0x00000008,
PC = 0x801ef3b0`).
- So `evolution_shuffle` moves those pointers along with the rows, written as a Riivolution
  `<memory>` patch (`gamedata.MEMORY_PATCHES`, rendered by `randomize.py`). The filler rows 200–216
  mismatch in the original game too.
- **The pictures in the Lab and the pause menu** have a second list by row, `MenuSkinEndings`: which ending a picture's name gets in each set of
  colours (`""`, `_CL`, `_MT`, `_SV`, ...). It is six lines of 119 numbers, with a copy for each of six menus (`evolution.SKIN_ENDINGS`). If the numbers
  stayed, a Spectrobe in card colours that has moved would show its usual picture, or none. `skin_ending_patches` moves them with the species.
- **The Database at save points:** its Spectrobes part has 102 places. Picture and unlocking go by species (`LabFormActorRows`), but the page that
  opens goes by creature row (`DatabaseCreatureRows`, `0x8065B2A8`), so a picture would open another Spectrobe's page. `database_patch` looks up each
  species' new row. The grid keeps the game's own lines, so it doesn't show what grows into what in this seed.
- The other per-Spectrobe list in main.dol (28-byte entries at about `0x805F0FF0`, two name
  pointers each) is keyed by name, so it follows the Spectrobe without changes.

## Working with the running game
Save states restore the old tables (the game copies DB.LXMF to RAM at boot). Either load the save from
the title screen with `randomize.py --play`, or run `python tools/randomizer/evolution.py --seed N` and import
`output/evolution-test/CreatureTable.ram` at `810AF380`, `LearnTable.ram` at `810BDC20` and
`IconList.ram` at `806445FC` (Dolphin debugger > Memory > Import > "Load file to current address").

`tools/live/dolphin_mem.py` reads/writes the running game's RAM from Python (no debugger needed), e.g. to
check a row (`read 810B1908 8`) or give items.

**Mineral bag** (at `0x812A2484` in one save, with a second copy at `0x812AACA4` that looks like a save
buffer): 12-byte entries `(count, used so far, shown flag)`, entry N-1 for mineral number N (ItemTable
bytes 60–63: blue 1, green 2, yellow 3, orange 4, … 11 `MINERAL_RAINBOW`, 12 `MINERAL_EVOLUTION`).
So the Evolve Mineral count is at bag + 11 × 12 (`0x812A2508`): `dolphin_mem.py write 812A2508 00000003`.
Find the bag again with `dolphin_mem.py find` on your blue count followed by green 12 bytes later.

**Spectrobe record** (in one save at `0x812A3730`, same save block as the bag): name (ASCII) at +0x00, then at +0x20 `u32 9`
(probably level − 1), `u32 12`, `u32 creature row` (0xAB = 171), `u32 0`, **`u32 total EXP`** at
+0x30. **Total EXP = level³** (level 10 = 1000, level 11 = 1331). Setting EXP to 27000 leaves the card at
the old level with "0 to next"; feeding one more mineral makes the game level it up to 30 itself.

## Saves store Spectrobes by creature row
Each owned Spectrobe record (`SPECTROBES` in `tools/live/game_ram.py`, save `+0x1A24`, `0xCC` bytes) starts
with its creature row, not its species. Children never move, but adult and evolved rows hold another
species for every seed, so **the same save shows different fighting Spectrobes under another seed**.
`randomize.py` without `--seed` reuses the last seed (`output/seed.txt`) and warns when the seed changes.
Save states don't show the difference (they restore the old table).

**New games start with the shuffled adults.** A new game fills the Spectrobe records at story 0.0,
before the first cutscene, with rows 180 and 162 (Mayarex's and Spikan's adult rows), 128 (Komainu)
and 215 (Pegatinum). So the two starting fighters are whatever the seed put in those rows. Those are adult
rows, so only adults land there (never a code-only form).

**The starting pair** has two different elements: `evolution_plan` in `tools/randomizer/seed_plan.py` sees to it
for the two starters (`STARTER_ROWS`). A shuffle whose pair already differs keeps it;
otherwise the second starter trades places with a random adult of another
element (its own rng, seeded from the shuffle, so nothing else in the seed changes). Spoiler log line:
"Starting pair (new game)".

## Starting pair option
The pair comes from `NewGame_GiveSpectrobes` (`0x80309468`, main.dol), which calls `Spectrobe_Create`
for each entry of `NewGame_Spectrobes` (`0x8077F5AC`, r13-0x4A54): `u32 creature row, u32 level`
pairs `180/5`, `162/5`, `128/1`, then `215` (Pegatinum). It is not a script (no script command gives a
Spectrobe). Three similar lists next to it (rows 129, 142, 199 at level 99, …) are used by other
functions and look like debug starts.

Option `starters` (`--starters`, window drop-down "Starting pair"; `evolution.STARTERS`):
- `random` (default): as above, two adults of different elements.
- `original`: Mayarex and Spikan trade back into rows 180 and 162; the rest of the adult shuffle
  stays. Spoiler line "Starting pair (new game, kept)". (Not verified in the game.)
- `evolved`: the adults stay as shuffled; two of the 28 normal lines' evolved rows with different
  elements (own rng, seeded from the shuffle) are written over the two row words (`0x8077F5AC`,
  `0x8077F5B8`, `STARTER_ROW_ADDRS`). The level stays 5. The card-code rows are left out (their
  card-colour skins depend on CardTable), but a code-only form the shuffle put into a normal
  line's evolved row can start. `logic.starter_evolved` reads `evolution.given_starters`,
  so the logic counts the starters' own properties. Spoiler line "Starting pair (new game, evolved)".

## Default names follow the Spectrobe
Starters and other given Spectrobes get a default name `"%s%03d"`: a 3-letter prefix and the record
number (`MAY000`, `SPI001`, `KOM002`). The prefixes are StringEngTable strings 539-573 (`TEK` … `AOI`,
then `FLA MIZ BOM SCA OPT`, empty for S015 and Pegatinum); `FamilyTable` (8-byte rows, row = line
byte) holds each line's string number + 1 at +0. The create-Spectrobe function `0x80309190` (every
other naming site calls it) reads the family with `0x801fe8ec` = CreatureTable byte 4, the line byte,
which the shuffle keeps in place. Unpatched, a shuffled starter would be named after its row's line.
- The patch (`name_patches` in `tools/randomizer/evolution.py`, a Riivolution memory patch) sends that one call (`0x80309234`)
  to a new function that takes the family from the Spectrobe's actor (bytes 0-3, which move
  with it): normal actors 186-272 are 3 per line in order, so family = 0x25 + (actor − 186) / 3;
  the code-only actors 273-277 (S029C-S033C) have one line each, so family = 0x42 + (actor − 273):
  `FLA`, `MIZ`, `BOM`, `SCA`, `OPT`; other actors keep the line byte. That equals the line byte for every unshuffled row
  (all 232 rows; only the never-given S005A/B filler rows differ, and they'd get `KOM`).
- The function sits at `0x8044EFF8` (64 bytes claimed; the rest of the place holds texts of `dig_models.py`), an SDK function that nothing in main.dol calls or points to
  (one of 4 such found by scanning every branch, pointer and lis/addi pair). Not in low memory
  (`0x80001800-0x80003000`), where Dolphin puts its Gecko code handler when cheats are on.
- Pegatinum stays unnamed, as in the game. The names of Mizusar, Bombzar, Scarazook and Optoger are not verified in the game.
- The card screen doesn't use this function: `CardCode_DefaultName` (`0x803921D8`) takes a fixed text
  per code entry, `CT-01` … `CT-21` (CaptionTable rows from the list at `0x805F9494`), so it never names
  a species and needs no change.

## What a Kyptos does (Incubator Room training)
Read from the game's code; not verified in the game. Addresses: `game_code find Training`
and `game_code find Gear`.
- A Kyptos is "gear": you place it in an Incubator Room (it leaves the inventory) and an adult of level 10 or
  higher attacks it when you swing the Wii Remote (the level is from the game's own help text).
- **One Kyptos is one try for one level.** The chance is 70% if its property is the Spectrobe's own, 30% if
  it is another one, and 50% for the Clear Kyptos, which has none. A success adds exactly the XP between
  this level and the next, so never two levels; at level 100 it does nothing.
- **It is used up by the try**, also when it fails. Cancelling with B keeps it, and taking it out of the
  room gives it back.
- Minerals work differently: they add a fixed amount of XP, which can be several levels at once.
- Its 3D model: `CHARA/MDL/G001A`-`G001F`; dug up, it shows a lighter copy ([fossils.md](fossils.md), *What a dug-up item looks like*).
- XP a level needs = level cubed x the creature's growth rate (80%, 100% or 120%).

## Minerals on the Incubator Room's floor
- **The room holds exactly 30 minerals**, the game's own rule (`cmplwi 30` at `0x8011FB00`). The 31st first puts the oldest one
  back in the bag, so none are lost.
- **A bite takes all minerals of that kind in the room** (always on, `tools/randomizer/mineral_stack.py`), wherever they lie, so at most 30, as
  long as the game lets the Spectrobe eat: at level 100, or when a bonus is full, it stops and the rest stays. Evolve Minerals never stack.
- The first Spectrobe to bite gets them all, also when several are in the room.
- One bite with its animation takes 6 to 7 seconds, however many minerals it takes.
- Each mineral gives its own XP. The "16 EXP" numbers rise on top of each other, so three minerals still read 16, not 48.
- What the game does with so many at once:
  - A Spectrobe on its way to a mineral that is gone gives up and chooses another (`0x801D3720`). One already biting looks once more
    whether it is still there, and then eats nothing (`0x801D2C38`).
  - A mineral with flag 2 is one that no Spectrobe goes for; the stacking leaves it alone too. What sets the flag isn't known.
  - The rising numbers come from a pool of 128 (`0x803BB748`), at most 4 for each mineral; the level-up messages have 24 places
    (`0x801EEBFC`). With none free, the game leaves the number or the message out.
- **Two Spectrobes in the room can leave minerals lying for a minute or more**, also without the stacking. Each mineral carries a number (`+8`, method
  `+0x14`) that matched one of the two, and a Spectrobe only chooses minerals with its own number (`0x801D7634`). When that one stands still,
  the other walks past them. Leaving the room and entering again helps. Why the first one stands still isn't known.

### Minerals left on the floor
In the original game three minerals change into one another when you leave the room with them on the floor. Every build fixes this
(`fix_mineral_return` in `tools/randomizer/fixes.py`).

| Left on the floor | Its bag number | Its kind in the room | What the original game gives back |
|---|---|---|---|
| Attack Mineral (gold) | 8 | 9 | Guard Mineral |
| Guard Mineral (silver) | 9 | 10 | Life Mineral |
| Life Mineral (pearl) | 10 | 8 | Attack Mineral |

- All other minerals have the same number in both places and come back right.
- **Why:** dropping, picking up, eating and the 31st mineral all translate between the room's numbers and the bag's (`0x80120F14`, `0x8012126C`).
  The clean-up on leaving (`0x80120CEC`) puts the room's number straight in the bag.
- **The fix:** the clean-up asks the game's own translation first: one instruction changed, 24 bytes of code at `0x8044EFE0`.
- Minerals that have already changed stay changed: the save doesn't say what they were.
- Not known: what the bag does with a mineral it already has 99 of.

## Not known
- How the game finds the next form (row + 1 or line byte).
- What CreatureTable bytes 8–11 mean.
