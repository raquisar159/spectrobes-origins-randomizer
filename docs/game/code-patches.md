# Where new machine code goes

Features that add PowerPC code or data to the running game (Riivolution `<memory>` patches) need RAM nothing else
uses. This page says where that is.

Tools: randomizer/gamedata.py (`CODE_CAVES`) | See also: [game-code.md](game-code.md)

The rules, in order:

1. **Never `0x80001800`-`0x80003000`.** It looks free without cheats (only Dolphin's "STUBHAXX" placeholder at
   `0x80001800`), but with cheats on Dolphin puts its Gecko code handler and the code list there (seen in use up to
   `0x800026A0`, handler instructions at `0x80001A00`). The list grows with every code ticked, so no spot in that
   range is safe.
2. **Small code: an unused function in main.dol** (`CODE_CAVES` in `tools/randomizer/gamedata.py`). These are five SDK
   functions that no branch, pointer or lis/addi pair anywhere in main.dol reaches. Claim one in `CODE_CAVES` when a
   feature takes it. None is free: put new small code in the heap block. In use: `0x8044EDE0`
   (`mineral_stack`), `0x8044EF18` (`xp_rate`), `0x8044EF80` (`enemy_memory`), `0x8044EFE0` (`fixes`, minerals left on the floor), `0x8044EFF8`
   (`evolution.NAME_FAMILY`, default names), `0x8044F038` (`dig_models`), `0x804DCC18` (`spot_checks`), `0x804DCCEC`
   (`team_slots`), `0x803EE354` (`menu_option`), `0x803DBDA0` (`digflags`). Caves are only for code and constant data:
   nothing here starts out zero, so a variable needs its initial value written by the patch.
3. **Anything bigger: the heap block `0x8175EE00`-`0x81761880`** (10,880 bytes, `HEAP_BLOCK` in
   `tools/randomizer/gamedata.py`). Claim a range in `HEAP_BLOCK_USERS` and add `HEAP_BLOCK_PATCH` to your feature's
   patches. Unlike the caves it holds variables fine (but starts as leftover RAM, so write each variable's start value
   in the patch; a build for a real Wii clears the rest, [real-wii.md](../randomizer/real-wii.md)). `0x8175FB40`-`0x81760120` is free. The other ranges:

| From | Bytes | Used by |
|---|---|---|
| `0x8175EE00` | `0x160` | `enemy_limit` |
| `0x8175EF60` | `0xA0` | `rare_colours` |
| `0x8175F000` | `0x600` | `dig_models` (its constant texts are in the cave at `0x8044F038`) |
| `0x8175F600` | `0x140` | `digflags` |
| `0x8175F740` | `0x100` | `retry_keep` |
| `0x8175F840` | `0x300` | `received_items` (Archipelago seeds) |
| `0x81760120` | `0x260` | `declined_fossil` |
| `0x81760380` | `0x140` | `keyboard_moves` |
| `0x817604C0` | `0x40` | `item_counts` |
| `0x81760500` | `0x1000` | `tracker` |
| `0x81761500` | `0x200` | `itemboxes` |
| `0x81761700` | `0x80` | `sparkle_hint` |
| `0x81761780` | `0x60` | `owner_boxes` (Archipelago seeds) |
| `0x817617E0` | `0xA0` | `seed_mark` (Archipelago seeds) |

## How the heap block works
- **The disc's settings (`bi2.bin`) are in it**, from `0x8175F880` (`0x800000F4` points there). The game's start (`0x803D3ED8`) reads the debug switch at
  `0x8175F88C` and a controller setting at `0x8175F8A4`, so nothing in a solo build may write `0x8175F880`-`0x8175F8C0`. `received_items.py`
  (Archipelago seeds only) has code there, which the game's start then reads as settings; those games run in Dolphin.
- At start-up OSInit (starts `0x803D3E34`; the patched instructions start at `0x803D3FB0`) picks the top of the
  game's memory (MEM1 arena high): the value at `0x80003110`, else the boot value at `0x80000034`, else `0x81700000`,
  and passes it to `0x803D5370` (sets the arena-high variable, `r13-1936`). Everything below it becomes the game's
  heap; above it sits the FST (`0x80000038`).
- `HEAP_BLOCK_PATCH` rewrites those 10 instructions to pass `min(value, 0x8175EE00)` (`0x80003110`, or `0x80000034`
  if that is 0). In Dolphin all three values read `0x81761880`, so the heap stops at `0x8175EE00` and the 10,880
  bytes up to the FST stay free. OSInit's arena clear and the game's heaps all start from that value, so nothing else
  writes there.
- Other code that sets arena high (`0x803D5380` callers) only runs on reset/reboot paths.
- Limit: if a mod ever grows the FST (adds files), the FST could start below `0x81761880` and overlap the block.
  Riivolution file *replacements* don't change it, also on a real Wii: the disc's own apploader sets it.
