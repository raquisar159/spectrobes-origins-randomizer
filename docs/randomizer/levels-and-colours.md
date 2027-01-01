# Levels, passive skills and rare colours

Four options that change how fights and evolving feel. All are off by default.

Tools: randomizer/xp_rate.py, randomizer/enemy_limit.py, randomizer/passive_skills.py, randomizer/rare_colours.py | See also: [evolution.md](evolution.md), [enemy-data.md](../game/enemy-data.md), [code-patches.md](../game/code-patches.md), [card-codes.md](../game/card-codes.md), [shiny-colours.md](shiny-colours.md), [settings-window.md](settings-window.md)

## Fight experience (`--xp-rate PERCENT`)
100 to 500; 100 is the plain game. The experience of the enemies beaten is loaded at `0x80277138` (in `BattleXP_Share`) before it is shared out, and our code
multiplies it there. So Rallen, Jeena and every Spectrobe get the same factor. Minerals keep their own experience, and training with a Kyptos still
gives exactly one level. The number that floats up in the fight ("186 EXP") is the raised one. How much a level needs: [evolution.md](evolution.md), *What a Kyptos does*.

## Enemy level limit (`--enemy-level-limit N`)
1 to 50; 0 is off. Enemies and bosses get their level through `Spectrobe_SetLevel` in two places: when the fight's object is made (`0x800D2D8C`)
and when a script changes the level of a living enemy (`0x8026B2C0`). Both go through our function first. It takes the highest level among Rallen,
Jeena and the grown Spectrobes of the battle team (children don't count), adds N, and lowers the enemy's level to that. It never raises one.
- A level sets health and stats, so a limited enemy is weaker in every way.
- An enemy that is already there keeps its level when the team levels up.
- Without a team or a loaded game nothing changes.

## Shuffled passive skills (`--passive-skills`)
Every adult and evolved Spectrobe has one built-in skill (the Bonus Ability on its page). Adults trade theirs with adults. What an adult evolves into gets the better
version ("+") of the adult's new skill, and the other evolved ones trade among themselves. Attacks and stats stay.
- A skill stands in two places, and both are changed: byte 0x21 of the Spectrobe's `CreatureTable` row, and its entry of kind 9 in `LearnContentsTable`
  (the skill's row in bytes 0-1; bytes 4-5 go with it; the kind and the level, bytes 2-3, stay). Kind 8, just before it, is the special attack.
- The game's texts name the Spectrobe that has the skill. The build writes "it" instead.
- **Where the descriptions show:** a save point's Database, Spectrobes, a species' page, the star button. In a fight the 2 button opens a card with
  the skills' names only; it shows dashes for a skill the Spectrobe's record doesn't have (`Spectrobe_HasSkill`).
- It works on the lines after the evolution shuffle and has its own random stream. The spoiler log lists every change.

## Rare colours (`--rare-colours PERCENT`)
In the window the slider is called *Chance of shiny colours*; the option itself is `rare_colours`.

0 to 100: how often a Spectrobe gets other colours when it is awakened or evolves. Only the look changes. Two lists say who can, with a tick for each Spectrobe:
- **Second looks from the game** (`--disc-colours`, all by default): the 19 that are on the disc, which the plain game gives only through card codes: 13 evolved
  forms (`CHARA/S0xxC_CL.LXMF`) and all three forms of S006 and S009 (`_MT`). Colour number 1.
- **Shiny colours** (`--shiny-colours`, none by default): new colours for 86 Spectrobes, which the build makes from the player's own game
  ([shiny-colours.md](shiny-colours.md)). Colour number 2.

Both take `all`, `none` or names, such as `Leo, Ryza`.

How it works (code at `0x8175B880`):
- Our function runs after a fossil is awakened (`Lab_AwakenFossil`, `0x802715AC`) and at both calls in `Record_Evolve` (`0x80200620` child to adult, `0x80200648`
  adult to evolved). It looks the new row up in its list and compares the console's clock, modulo 100, with the percentage.
  So it is chance, not part of the seed: trying again can give another result.
- The number goes into the record's word at +4 (0 = usual), which is saved, so the colours stay.
- **Evolving keeps them** when the next form has the same kind; otherwise the roll is made anew. With both kinds possible it is one or the other.
- **Colours that a build doesn't have** show as the usual ones, in every build: `Record_GetSkin` (`0x801FEF0C`) says 0 for a 1 or 2 without a look of its own
  (code at `0x81758F60`). The save keeps the number, so the colours are back in a build that has them. Without this, loading such a save never ends.
- A card code is refused for a Spectrobe you already have in the same colours (`CardCode_AlreadyHave`), so after a lucky one its own code says that you have it.
  A shiny one doesn't count as that.

The experience, level limit, passive skills and second looks were seen working together in a game from an Archipelago seed.
