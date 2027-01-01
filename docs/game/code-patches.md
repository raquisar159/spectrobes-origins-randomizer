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
3. **Anything bigger: the heap block `0x81758E00`-`0x8175BA80`** (11,392 bytes, `HEAP_BLOCK` in
   `tools/randomizer/gamedata.py`). Claim a range in `HEAP_BLOCK_USERS` and add `HEAP_BLOCK_PATCH` to your feature's
   patches. Unlike the caves it holds variables fine (but starts as leftover RAM, so write each variable's start value
   in the patch; a build for a real Wii clears the rest, [real-wii.md](../randomizer/real-wii.md)). `0x81759B40`-`0x8175A120` is free. The other ranges:

| From | Bytes | Used by |
|---|---|---|
| `0x81758E00` | `0x160` | `enemy_limit` |
| `0x81758F60` | `0xA0` | `rare_colours` (every build: a colour the build doesn't have shows as the usual one) |
| `0x81759000` | `0x600` | `dig_models` (its constant texts are in the cave at `0x8044F038`) |
| `0x81759600` | `0x140` | `digflags` |
| `0x81759740` | `0x100` | `retry_keep` |
| `0x81759840` | `0x300` | `received_items` (Archipelago seeds) |
| `0x8175A120` | `0x260` | `declined_fossil` |
| `0x8175A380` | `0x140` | `keyboard_moves` |
| `0x8175A4C0` | `0x40` | `item_counts` |
| `0x8175A500` | `0x1000` | `tracker` |
| `0x8175B500` | `0x200` | `itemboxes` |
| `0x8175B700` | `0x80` | `sparkle_hint` |
| `0x8175B780` | `0x60` | `owner_boxes` (Archipelago seeds) |
| `0x8175B7E0` | `0xA0` | `seed_mark` (Archipelago seeds) |
| `0x8175B880` | `0x200` | `rare_colours` (the chance at awakening and evolving) |

## How the heap block works
- **The disc's settings (`bi2.bin`) are above it**, from `0x8175F880` (`0x800000F4` points there). The game's start (`0x803D3ED8`) reads the debug switch at
  `0x8175F88C` and a controller setting at `0x8175F8A4`, so nothing may write `0x8175F880`-`0x8175F8C0`.
- At start-up OSInit (starts `0x803D3E34`; the patched instructions start at `0x803D3FB0`) picks the top of the
  game's memory (MEM1 arena high): the value at `0x80003110`, else the boot value at `0x80000034`, else `0x81700000`,
  and passes it to `0x803D5370` (sets the arena-high variable, `r13-1936`). Everything below it becomes the game's
  heap; above it sits the FST (`0x80000038`).
- `HEAP_BLOCK_PATCH` rewrites those 10 instructions to pass `min(value, 0x81758E00)` (`0x80003110`, or `0x80000034`
  if that is 0). In Dolphin all three values read `0x81761880`, so the heap stops at `0x81758E00` and the 11,392
  bytes from there are ours. OSInit's arena clear and the game's heaps all start from that value, so nothing else
  writes there.
- Other code that sets arena high (`0x803D5380` callers) only runs on reset/reboot paths.
- **Files a build adds make the FST longer, and it grows down:** about 25 bytes each (344 new files moved its start 8,704 bytes lower), and the disc's
  settings are always the 8 KB below it. Between the block's end and the settings' usual place are 15.5 KB, room for about 620 new files. All the
  [shiny colours](../randomizer/shiny-colours.md) together need 430. If the list reaches into the block, the game crashes at the start.
  Riivolution file *replacements* don't change it. On a real Wii the disc's own apploader sets it, and a build for it adds no files.
