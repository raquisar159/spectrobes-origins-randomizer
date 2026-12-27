# Card-input codes

The 35 codes entered on the "Card Input" screen: how the game stores them, what they give, and how it unlocks them.
The code list is from DRayNintendo3 via 30johner's walkthrough (see `CREDITS.md`).

Tools: randomizer/cardcodes.py | See also: [items.md](items.md), [code-patches.md](code-patches.md)

Everything below was read from `sys/main.dol` (Ghidra + byte search) and the DB tables. Addresses are RAM addresses
(main.dol section 5 starts at `0x805d01c0` = file offset `0x5cc2c0`).

## Where things live
| What | Where | Format |
|---|---|---|
| The codes | `main.dol` RAM `0x805f8a28` (file `0x5f4b28`) | 35 entries × 9 `u32` digits (36 bytes each) |
| Code → reward | `main.dol` RAM `0x805f937c` (file `0x5f547c`) | 35 entries × (`u32 card#`, `u32 id`) |
| Skin per card | `DB/CardTable.bin` (also inside `DB.LXMF`) | header + 36 `u32`, indexed by card# |
| Skin actually used | `main.dol` RAM `0x805f8f78` | 21 `u32`, per Spectrobe entry: `0×5, 1×13, 3, 4, 5` |
| Model offsets | `CARD_INPUT/CardInputOffsetParam.txt` | 35 rows, same order, names the models |

- Check: `FUN_8038d648` compares the 9 typed digits with each table entry. The Spectrobe screen only searches
  entries 0–20, the item screen only 21–34. It then asks the save data whether that entry was already used (vtable
  call on `[r13-0xa5c]+0x30`, slot +8). If not, it stores the entry number, and `FUN_80391fc8` passes
  `&table[entry]` (card#, id) on to be granted.
- For Spectrobes, `id` is a **CreatureTable row** (first `u32` of a creature row = ActorTable row). For items it's an
  item id. `CardTable[card#]` is a skin number: 0 = normal, 1 = card colouring (the "_CL" models), 1/2/3 = Komainu
  costumes T01/T02/T03.
- **But the skin a new Spectrobe gets comes from `0x805f8f78[entry]` in main.dol**, not CardTable: the create
  function `0x803920a0` passes `&skinlist[entry]`. CardTable's exact role is unclear (it may only drive the preview).
  `cardcodes.sync_skins` copies CardTable zeros (set by `evolution_shuffle` for species without a `_CL` model) into
  that list as a memory patch.
- The codes are not encrypted; changing the digit table changes which code works.

## The 35 rewards
| Entry | Code | card# | id | Skin | Reward |
|---|---|---|---|---|---|
| 0 | 011-235-813 | 11 | creature 202 | 0 | **Flamerax** (`S029C`) |
| 1 | 213-455-891 | 12 | creature 205 | 0 | **Mizusar** (`S030C`) |
| 2 | 442-333-776 | 13 | creature 208 | 0 | **Bombzar** (`S031C`) |
| 3 | 109-871-597 | 14 | creature 211 | 0 | **Scarazook** (`S032C`; the code list spells it Sarazook) |
| 4 | 258-441-816 | 15 | creature 214 | 0 | **Optoger** (`S033C`) |
| 5 | 352-457-857 | 16 | creature 115 | 1 | Tekkadorax (`S000C`), card colours |
| 6 | 765-109-461 | 17 | creature 121 | 1 | Hikolossa (`S002C`), card colours |
| 7 | 771-128-657 | 18 | creature 148 | 1 | Shakablad (`S011C`), card colours |
| 8 | 028-879-227 | 19 | creature 154 | 1 | Zuwakrid (`S013C`), card colours |
| 9 | 465-149-303 | 20 | creature 157 | 1 | Daidongu (`S014C`), card colours |
| 10 | 463-687-502 | 21 | creature 163 | 1 | Spikanor (`S016C`), card colours |
| 11 | 512-139-319 | 22 | creature 172 | 1 | Florami (`S019C`), card colours |
| 12 | 641-831-781 | 23 | creature 178 | 1 | Shimadoros (`S021C`), card colours |
| 13 | 522-415-781 | 24 | creature 184 | 1 | Butobasu (`S023C`), card colours |
| 14 | 151-422-983 | 25 | creature 187 | 1 | Gorberus (`S024C`), card colours |
| 15 | 204-013-462 | 26 | creature 190 | 1 | Zappizor (`S025C`), card colours |
| 16 | 739-088-169 | 27 | creature 193 | 1 | Totegarda (`S026C`), card colours |
| 17 | 692-178-309 | 28 | creature 196 | 1 | Yagizora (`S027C`), card colours |
| 18 | 632-459-861 | 29 | creature 128 | 1 | Komainu (`S005A`), Skull costume |
| 19 | 023-341-551 | 30 | creature 128 | 2 | Komainu, Jumpsuit costume |
| 20 | 655-801-412 | 31 | creature 128 | 3 | Komainu, Stuffed costume |
| 21–25 | 679-142-964, 334-944-377, 014-087-331, 134-903-170, 183-631-190 | 1,3,5,7,9 | item 7, 14, 22, 30, 45 | | Galaxy Sword, Lance, Axe, Glove, Blaster |
| 26–30 | 329-712-150, 734-807-526, 976-777-874, 204-912-586, 269-025-203 | 2,4,6,8,10 | item 8, 15, 23, 31, 46 | | Gem Sword S, Drill Lance S, Giga Axe S, Cat Glove S, Ninja Blaster S |
| 31–34 | 650-110-743, 295-128-009, 953-316-291, 173-862-675 | 33,34,32,35 | item 104, 105, 106, 107 | | Attack, Guard, Life, Super Mineral |

## The rewards in the game's data
- **Only 5 rewards are new species**: Flamerax, Mizusar, Bombzar, Scarazook, Optoger. They have ActorTable rows
  273–277 (`S029C`–`S033C`, kind 3, no A/B forms of their own) and CreatureTable rows 202/205/208/211/214. Each sits
  in a 3-row creature "line" whose first two rows are **Komainu's** (rows 200–201, 203–204, … point at actors
  `S005A`/`S005B`), so the game treats them as Komainu evolutions (families `0x42`–`0x46`). Rows 215–217 are a sixth
  line for `S034C` Pegatinum (ActorTable kind 8; no card code gives it). `S035C` Kaio has an empty ActorTable row and
  no creature row.
- The other 16 Spectrobe rewards are **normal species with a skin** (CardTable value). A fossil or an evolution only
  names a species, so the skins can't go into those pools; only the card screen can hand them out.
- Naming: in this game's actor names `A` = child, `B` = adult, `C` = evolved (S005A = Komainu, S000C = Tekkadorax).
  The English name of ActorTable row *r* (actor ID *r*+1) is StringEngTable string *r*.
- For an evolution pool, add creature rows 202, 205, 208, 211, 214 (actor rows 273–277).
- S029–S033 have no `EXCAVATE` `.FOS`/`.brres` files (the dig-minigame data), so they may not be diggable without
  those files.

## What the randomizer changes
- The codes are never shuffled: every build keeps the game's own 35 codes.
- What a code gives can change with a seed: `evolution_shuffle` can put another species, or normal colours, behind
  a Spectrobe code (`cardcodes.reward_names`, `cardcodes.sync_skins`).
- Rewards elsewhere (options, on by default): the 14 item rewards join the randomizer's item pool (`logic.py`
  `card_code_items`, [logic.md](../randomizer/logic.md) *Item pool*), and the 5 code-only Spectrobes are in the
  evolution shuffle (`--no-code-evolutions`, [evolution.md](../randomizer/evolution.md)).
- Not every seed puts all 5 where a child evolves into them, and there is no guarantee that all 5 can be evolved into
  (of seeds 0-199: all 5 in 77 seeds, 4 in 92, 3 in 29, 2 in 2). The others, and the evolved forms they traded places
  with, come from typing a code; the spoiler log says which ("Code for ... now gives ...").

## How the game gives a reward
- **Functions:** "already have it?" is `0x80391ef4` (a Spectrobe owned with that skin, or an item code used). Items:
  `0x80392170` (add) + `0x80392034` (mark code used). Spectrobes: `0x803920a0`. It takes the storage
  (game()->vt5C: game object + `0x134C`, vtable `0x8063C73C`), then vt58 create (row, &skin, &level), vt0C look up,
  vt7C set name, vt30 add. vt54 counts the empty box positions.
- **When:** exploring mode's "enter" method (vtable slot `0x8064580C`) is too early: the storage isn't ready and
  creating a Spectrobe there crashes. Its per-frame method (`0x80645830`), 60 frames after the area loads, is fine.
- **Room:** storage data: `+0x6B44` boxes (max 20), `+0x6B40` Spectrobe count, `+0x6930` position table; positions
  0-11 are the two teams, 12+ the boxes, 6 per box. Before the tutorial there's 1 box: filling it blocks the tutorial
  fossil, and the game's autosave keeps it that way.
- **Names:** the card screen's default name comes from `0x803921d8` (a per-entry name-id table at `0x805f9494`, not
  species-aware).
- **Released ones:** after a code Spectrobe is released, "already have it?" still says yes. Probably the game records
  the code as used, or the check reads more than the current storage.
