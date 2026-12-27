# Key items checked only at area load

Which key items the game reads only when an area loads, and how the randomizer makes the Cosmokey work at once.

Tools: randomizer/livekeys.py, research/script_ops.py | See also: [key-items.md](key-items.md), [scripts.md](scripts.md), [area-warp.md](area-warp.md), [archipelago.md](../archipelago/archipelago.md)

Read from `decoded/SCRIPT/`, `decoded/DB/` and `main.dol`. When key items are shuffled, or Archipelago gives them
mid-play, you can get one inside an area whose scripts only look at it when the area loads.

**Only the Cosmokey has that problem.** A new event in each Stone Marker script reacts to it at any time (in every
randomizer build, `livekeys.py`, below), so you never have to reload the area. Without the event, a Cosmokey obtained
at a Stone Marker gives only the "no Cosmokey" talk until the area is reloaded.

## Which checks run when
Every script condition on a key item (`ItemTable` rows 152-177, [key-items.md](key-items.md)), sorted by when it
is read. An event's condition is checked every frame until it holds; then the event runs once
(it switches itself off unless its block ends with `repeatEvent`, [scripts.md](scripts.md)). So a check in an
event's **condition** is live, a check in an `if` inside a block that runs at load is not.

| Item | Check | When it is read | Effect of getting it mid-visit |
|---|---|---|---|
| 174 Cosmokey | `if itemCount>(174, 0)` in `changedMonument`, 33 `*_monument` scripts | **once, right after the area's `initialize`** | the Stone Marker stays "just a talk" (gimmick state 177) until the area reloads. **The one real problem.** |
| 159 Riding Spectrobe | none: Light Bridges react to `playerRiding()` | live | works at once ([key-items.md](key-items.md)) |
| 157, 158 Expansion Cubes 3, 4 | `getExtraRoom: when itemCountRose(157/158)` in `bah_kazan_b_group_talk` / `wii_sando_group_talk`; `initialize` hides the dig spot if owned | live, **but only in that one area** | given anywhere else, key 144/145 is never set, so the ship never installs it. Not a reload problem: a shuffle of the cubes has to move or rewrite `getExtraRoom` (set the key at the new source) |
| 172 Rock Block | `itemCountRose(172)` with `story(0) == 1.3.2` | live | story only |
| 177 (Dark Crystal trigger) | `itemCountRose(177)`, 30 area scripts | live | internal, never shuffled |
| Gloves, shields, each monument's own weapon | `itemCount>` in `turtrial_show` (tips) and the monument's `initialize` ("already opened") | after a talk / at load | not key items; a shuffled monument weapon needs a new "done" check anyway (`doneflags.py` key) |
| Five evolved properties (King Gate) | `SuperSpeCheck: when section(0) == 7.1`, `hasSpectrobe` in `if`s | once per visit | not an item; evolving happens in the ship's lab, so you have left the area anyway |

Property barriers (`childElement`), routes (`enableRoute`, read by the ship's menu when it opens)
and story gates are live or read on their own screens, so none of them needs a reload either.

## The Cosmokey's live event
`changedMonument` looks like this in every one of the 33 monuments (`dol_taizyu_monument`, gimmick
9; the gimmick number differs per area):

```
event 1 changedMonument: when (not gimmickState==(9, 181) and not eventEnabled(0 initialize))
    if itemCount>(174 Cosmokey, 0):
        setGimmickState(9, 178)
        if chapter(15) == 0:
            advanceChapter(15)
    else:
        setGimmickState(9, 177)
```

`tools/randomizer/livekeys.py` adds to each one:

```
event 14 liveCosmokey: when (gimmickState==(9, 177) and itemCount>(174, 0))
    setGimmickState(9, 178)
    if chapter(15) == 0:
        advanceChapter(15)
```

The block is the same command list as the Cosmokey branch (the same command indexes, like a
package). State 177 is set only by `changedMonument`'s `else`, so the new event can only fire in
a visit that started without the Cosmokey. Getting the Cosmokey at a marker then advances story line 15 (save
`+0x1A1` `00 → 01`) with nothing on screen, and the next A press opens the marker in the same visit. (Checked in the
game on the Tree of Life monument only; the other 32 get the same event with their own gimmick number.)

The event sits in the monument script because a monument's gimmick belongs to its own area's script, and every
monument in another area reads the Cosmokey again when its area loads. `build` runs it just before `add_done_flags`.
Without Archipelago it matters only where the Cosmokey's shuffled source is in an area that has a monument, but
adding the event everywhere is cheap and also covers Archipelago.

## Other ways to handle a load-time check
For a check that can't be made live.

**Ways a script can show text** ([scripts.md](scripts.md), commands table):
- `startTips(n)`: a tips window (`TipsTable` row n: title string, first `TipsContentsTable` row,
  page count; each contents row names a `StringEngTable` string). `tipsClosed(n)` fires after.
  Scripts use 41 of the 129 rows; most of the others are lab, excavation and battle tutorials,
  probably shown by game code, so reusing one is unsafe until checked. Adding a row 129 needs the
  table's row count (header `0x81`) raised; whether the game reads that count is not known.
- `bindTalkAuto(h, n)`: partner h (1 = the partner, Jeena/Rallen) says message n at once; used
  by every monument (`bindTalkAuto(1, 1316)`). Needs a `MessageTable` row for new text.
- `startItemDialog(item)`: the "you got X" box for one item; no free text.
- `startHint(n)`: prints only its name in this build, shows nothing ([game-code.md](game-code.md)).
- New or changed text: `testing.set_string` rewrites one `StringEngTable` string (moving
  it to the end of the file if it grows); the pause-menu option uses it ([menus.md](menus.md)).

**How a prompt could fire:**
- A script event per area, `when itemCountRose(k)` → `bindTalkAuto(1, new message)`, added the
  way `doneflags.py` adds events. It has to go into every area script that has a load-time check of k.
- Game code in a code cave ([code-patches.md](code-patches.md)) hooked into adding an item: works in every area,
  but needs the add-item function and a way to open a message box from code.

**Reloading the area instead of asking:**
- `moveScript(n)` is the scripts' own area change (from the code, likely): its run
  function (`0x80193938`) queues n for the script runner, whose handler calls `Script_ChangeArea`
  (`0x80148DAC`, [area-warp.md](area-warp.md)), and every use passes a `ScriptTable`/stage row
  (`bah_tyakuriku_mario`: `moveScript(108)` = `bah_event_01`). A script could reload its own area
  with `moveScript(own row)`, but always at **entrance 0**, so you would be moved away from
  where you stood: worse than a live event, and a surprise mid-fight or mid-talk.
- A client (Archipelago) could reload with `warp_now.py`'s write sequence and the current
  entrance, with the same drawbacks.
