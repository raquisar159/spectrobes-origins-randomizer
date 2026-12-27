# Death link

Death link: when one player dies, everyone in the multiworld who turned it on dies too.

Tools: live/ap_game.py (Deaths), live/game_ram.py | See also: [archipelago.md](archipelago.md), [area-warp.md](../game/area-warp.md), [cheats.md](../game/cheats.md)

The Archipelago client does it alone, by reading and writing the game's memory. No game patch is needed.
- **Noticing a death:** the game has its own "game over" mode (number `0x13`). It starts once per death,
  and an area load, warp or cutscene doesn't start it.
- **Causing a death:** write 0 to Rallen's live health. The game then starts its own game over at once.

## Behaviour
- Off by default (the option `death_link`).
- A death that arrives at a bad moment waits until it is safe.
- Boss fights count like any other place.
- Only the player character's death counts; a defeated Spectrobe does not.

## How Archipelago does it
From AP 0.6.7 (`CommonClient.py`, `Options.py`, `docs/network protocol.md`, `worlds/tww/TWWClient.py`).

- A client that wants death link adds the tag `DeathLink` to its connection (`update_death_link(True)`).
- A death is a `Bounce` packet with that tag and three values: `time` (seconds since 1970), `source`
  (player name) and optionally `cause` (a sentence with the player's name). `send_death(text)` sends it.
- The server passes it to every client with the tag, the sender included. `CommonClient` ignores its own
  by comparing `time` with `last_death_link`; for any other it calls `on_deathlink`.
- AP has a ready-made yaml option, `DeathLink` (off by default). The world puts it in `slot_data`, and
  the client reads it when it connects.
- **The Wind Waker's client** looks at Link's health about ten times a second:
  - Send: health is 0, this death wasn't sent yet, and the last death link is at least 3 seconds old.
    Health above 0 makes it ready again.
  - Receive: it writes 0 to health and marks the death as "already sent", so it doesn't go back out.
    If Link isn't in the game world then, the death is dropped, not saved for later.

## What happens when Rallen dies
1. A hit lowers the **live health** in the character's object (a decimal number).
2. The party's update (`0x800A0F80`) copies live health into the **saved health** (a whole number in the
   character's save record).
3. The game over check (`0x8021629C`) asks one thing: is the current character's saved health 0? "Current
   character" is whoever you play, Rallen or Jeena.
4. If yes, and the game is exploring (mode 5), in a battle (7) or in a boss battle (8), it switches to
   game over (`0x13`). From any other mode the switch doesn't exist, so the game never does it in a
   cutscene, talk, menu, save screen or area load. Challenges (mode `0xA`) end their own way.
5. Game over shows its picture, unloads the area and opens a menu: **Retry** (mode `0x25`),
   **Reload** (`0x26`, opens the save file) or back to the title. On
   screen: Continue, Load Game, Return to Title Screen.
6. Retry gives health back and loads the area again from its entrance: you continue from where you entered
   the area with the health you had then, and what you did since is undone.

The check doesn't look at Spectrobes. A defeated Spectrobe is no game over, for the child in the field or an
adult in a battle.

## Where health is
| What | Where | Type |
|---|---|---|
| Party object | pointer at `0x8078238C` (`PARTY_PTR`) | |
| The played character's object ("actor") | party `+0x78` -> `+4` -> `+0x14` | pointers |
| Live health | actor `+0x4F84` | float |
| Maximum | actor `+0x4F88` | float |
| Lock (not 0: hits do nothing) | actor `+0x4FA9` | byte |
| Which character is played | save data `+0x86F0` | 0 or 1 |
| Saved health | save data `+0x8568` + character * `0xC4` + `0x80` | whole number (u32) |

- The actor moves in memory, so follow the pointers every time; never keep the address.
- **Write live health, not saved health.** Saved health is overwritten by the copy in step 2.
- The health object starts at actor `+0x4F80` (vtable `0x80634A58`). Spectrobes have the same one.
- Pointers to the save data: profile object (`Game_Get`) `+0x133C` + character * 8 holds the address of
  that character's save record.

## How the client works
`Deaths` in `ap_game.py`. It looks only while the seed's own build and save run; a death that arrives outside
them is dropped.

**Sending**
1. About ten times a second, read the active modes (`game_ram.modes`).
2. When `0x13` appears and wasn't there last time, that is one death. Send it, unless it is "expected"
   (below). It counts again only after `0x13` has gone.
3. On connecting, take the first reading as the starting point: a game already on the game over screen
   doesn't send.

This is safer than watching for health 0, which can also be seen while memory is being cleared or loaded.

**Receiving**
1. Put the death in a waiting slot. Several that arrive close together count as one.
2. Wait until it is safe, all at once and for about half a second:
   - mode 5, 7 or 8 is active, and nothing else except mode 4, which is always listed;
   - the area is fully loaded (`stage_state` is 4);
   - no story script is running (`script_busy`);
   - live health is above 0, not above its maximum, and the lock is 0. This also proves the pointers
     are good.
3. Mark the next game over as "expected" and write 0 to live health.
4. When `0x13` appears, clear the mark. If it doesn't within about 5 seconds, clear the mark and try again
   at the next safe moment.
5. Already on the game over, Retry or Reload screen: drop the death; the player is dead already.

A death that arrives while you die yourself is dropped too.

## What a death does to the game
- **Boss fights:** the game has a normal game over there (mode 8). Continue loads the arena again and the fight
  starts; after winning, the story goes on.
- **Load Game** after dying asks nothing and shows no list of saves, only "Save file loaded." (mode `0x26`); then you
  are where you saved. Everything since that save is undone, items and dig-spot marks included.
- **Health 0 at a bad moment** is harmless. A talk or cutscene runs to its end and an item box stays until it is closed
  (the item is kept once); then comes one game over.
- **During a Stone Marker's scene the client doesn't wait.** The scene is no story script, so in memory it looks like
  exploring (modes 4 and 5, `script_busy` all 0), and a received death kills Rallen in the middle of it. The item's box is
  never shown, but the item is given, once, and the marker counts as opened. The action number at actor `+0x4A6C` is no use
  for telling.
- A warp, loading a save, or going to the title and loading again don't show `0x13`, so nothing is sent.
- Dolphin's own Reset drops the build, and the client then no longer sees its seed.

**Items after Retry or Reload:** both take back items other players sent since the backup or save.
The server sends the full list of items at every connect, and the client gives whatever comes after its
"items received" counter. That repairs the loss only if the counter goes back together with the items:
- The game copies its save data (`0x87F8` bytes) on every area change (`Profile_Backup`), and Retry copies it back
  (`Profile_Restore`).
- The counter is in the free end of `DIG_FLAGS` (`AP_SAVE`; [archipelago-world.md](archipelago-world.md), *The client*).
  `DIG_FLAGS` lies outside the save data, but the build backs it up and restores it too
  ([archipelago.md](archipelago.md), *Kept after Retry*). The rest of the Wi-Fi ranking block survives Retry.
- Your own items come from the game itself and are found again.

## Not known
- When the game sets the switch in the party object (`+0x2260`) that stops the health copy.
- With two players: which character counts, and what the second one's death does.
