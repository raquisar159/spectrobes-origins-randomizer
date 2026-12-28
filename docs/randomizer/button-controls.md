# Keys and buttons instead of swings

Tools: randomizer/keyboard_moves.py, randomizer/keys_tab.py, live/key_helper.py, live/gamepad.py | See also: [code-patches.md](../game/code-patches.md), [settings-window.md](settings-window.md)

Everything that needs moving the Wii Remote or Nunchuk can be done with a key or a controller button. The settings window sends them
straight to the game while you play.

## The keys
Build with `--keyboard-moves` ("Keyboard keys instead of swings"), and keep the settings window open while playing (minimized is fine). Its Keys tab
changes the keys, switches them on and off ("Use these keys", at once and remembered), and says whether the running game takes them.

| Key | Walking and fights | Excavation hammer | Awakening song |
|---|---|---|---|
| R | Go! | strongest hit | blue note |
| F | Come back! | light hit | pink note |
| Space | dodge roll the way the stick points (fights only); pets the child when it is close | - | - |
| hold V | shield (fights only, with a shield equipped) | - | - |
| hold V, then R | both controllers held up, then both swung | - | - |

- They only work while Dolphin's window is in front. Only the chosen keys and controller buttons are looked at; nothing is recorded. They are kept in `output/keys.json`.
- Your Dolphin settings are not touched, no Wii Remote button is pressed, and real swings keep working.
- Window closed or crashed: the game lets go of a held key within half a second and plays on.

## Controller buttons
For Xbox-type controllers (XInput, part of Windows). Optional: each move can have a button next to its key, and both work.
- **Picking one:** in the Keys tab, click the move's box under *Controller* and press the button. Delete empties the box, Esc leaves it.
  No button is set at first, since Dolphin may use them all. 14 buttons and both triggers can be chosen, a trigger from about a third of the way down.
- **Take the button away from Dolphin's own controls first**, or it does both things at once. The pad has 16 buttons, the Wii Remote and
  Nunchuk need 12 without Home, so just enough are left.
- **Several controllers:** a button counts on any of them. **Unplugged:** a held move is let go; the helper looks again every 2 seconds.
- **In `output/keys.json`** the buttons are a part of their own (`"pad"`), so older files and older versions of the program still work.
- **Is it found?** `python tools/live/gamepad.py` prints the buttons as they are pressed.
- **Reading it next to Dolphin:** Dolphin's XInput code only asks for the state too, it doesn't lock the controller (from its source).
- **PlayStation and Switch controllers: not supported.** Windows' old joystick functions look like a way, but Dolphin's SDL library
  puts them in a mode that stops other programs from reading them so (`SDL_HINT_JOYSTICK_ENHANCED_REPORTS`, on by default). Each model's raw data would be needed.
- **Dolphin alone** can map a button to its own Swing, but the hammer then has no fixed strengths, the dodge goes one fixed way, and the shield needs a held pose (not tried).

## How it is built
- **The helper** (`live/key_helper.py`, a thread of the window) reads the keys and, if a button is chosen, the controllers (`live/gamepad.py`) 100 times a second and writes two words into the running game's
  memory: how long they count (30 frames) and which moves are held. A tap is stretched to 0.06 s so that no frame misses it. It
  only writes when the patch's first instruction is there, so other games and builds are left alone.
- **The patch** (`randomizer/keyboard_moves.py`, 304 bytes at `0x81760380`, its four words at `0x817604B0`) has five entries: after
  `InputDaemon_Update` has written player 1's movement flags (`0x8017D82C`), two in the hammer and two in the song, which don't use the flags.

## What each move does in the game
| Move | In the game |
|---|---|
| Go!, Come back! | the child runs out, searches and digs; runs back on Come back!. In a fight Go! makes the Spectrobe attack |
| Dodge key next to the child | Rallen kneels and pets it |
| Dodge key in a fight, stick held | Rallen rolls the way of the stick. Outside a fight he only runs on |
| Shield key | the shield is up as long as it is held. Nothing without a shield equipped, or outside a fight |
| Hammer | light key: small dent; strong key: big cracks. A spot must be locked with A first, as with a swing |
| Song | the right keys wake the fossil, one note per press; a wrong key starts the song over, as a wrong swing does |

Not tried: "swing both" in a scene that asks for it (not known which), the Incubator's gear training, co-op, the strong attack on an enemy in the air,
and the controller buttons with a real controller.

## The movements, from the game's code
**Swings and poses reach the game through three functions only.** One of them already turns every
movement into a list of yes/no flags, 13 "movement slots", next to the button slots. A patch that sets a flag when a button
combination is pressed gives the game the same signal as the real movement, and real swings keep working.

## The pointer is held back on purpose
Slow, precise pointing, as when cleaning a fossil, feels sticky. That is the game's own smoothing, not a slow computer. The times are worked
out from its formula at 200 readings a second.
- **At start-up** the game sets a "play radius" of 0.07 for every remote (`0x8013BC18`; the number is at `0x80785ED0`): 3.5% of the picture's width.
- **Within that distance** each reading moves the pointer only (distance / 0.07)^4 of the way (`0x80469594`). Further away it jumps there at once.
- **What that does:** a nudge of 2% of the width practically never arrives. Moving 5% of the width a second, the pointer trails by
  about 0.26 s; at 25% a second by 0.07 s.

## Every movement control
| What the player does | Movement | Checked at |
|---|---|---|
| "Go!": the child searches, a Spectrobe attacks (stronger on an enemy in the air) | remote up/down | slot 0, `0x800EEC60` |
| "Come back!" | remote left/right | slot 1, `0x800EECC8` |
| Dodge roll | Nunchuk flick, any of 4 directions, turned to fit the camera | slots 3-6, `0x800F3A70` |
| Pet the child | Nunchuk left/right close to it | slots 3-4, `0x800F35E0` (before the dodge) |
| Shield | both held upward | slot 12, `0x800F4AEC` |
| Two-step action: hold both up, then swing both | both | slots 10 and 11, `0x80373B34` (steps 5 and 6); the Spectrobe's special attack, after B with a full charge gauge and an enemy locked on |
| Excavation hammer | point, A locks the spot, remote swing; 2.0 g is the weakest hit, 3.0 g the strongest | `0x8024ABC4` |
| Awakening song | blue note = remote shake, pink note = Nunchuk push | `0x8026DF9C` |
| Incubator gear training | remote up/down (help text 3973) | not found; it must come through the slots, as nothing else reads swings |

- The help texts don't name the dodge roll as such; the walkthrough's control list does, and has nothing else that is missing here.
- `0x800F2CD8` also accepts Nunchuk flicks, but any push of the stick does the same there.
- Slots 2 and 7-9 (any swing, single directions, shake) have no reader that was found.
- A new push of the stick starts the same dodge in some states of the player (`0x800F400C`); when exactly is not known.
- One script condition (0x34, `0x801B3378`) also reads slot 0: a script waiting for "Go!" on a marked target.

## How it works
- `0x8017D3DC` runs for each of 4 players every frame and writes the movement flags at action map +0x130. Slot m (map +0xFC
  + 4*m) says which flags count; `map vtable+0x28` tests it. Because it runs for all players, co-op is covered too.
- Flags: 1, 2 remote up/down; 4, 8 remote left/right; 0x10-0x80 Nunchuk's 4 directions; 0x100, 0x200 remote / Nunchuk
  swinging; 0x400 shake; 0x800 both held up; 0x1000 both swung within 15 frames; 0x2000 both in the shield pose.
- Button slots (62) are at map +4 + 4*n; vtable +8 held, +0xC released, +0x10 pressed. Defaults: `0x8017D21C`, `0x8017CEEC`;
  walking and fighting layout: `0x8017CD80`.
- **Button bits in this layer are not the usual ones:** Left 1, Right 2, Down 4, Up 8, Z 0x10, A 0x80, B 0x100, - 0x1000,
  Home 0x2000, + 0x4000, 1 0x8000, 2 0x10000, C 0x20000, stick 0x40000-0x200000. The rest are only on a Classic Controller.
- **The makers planned for this:** with control type 3 (`0x8077CF98`; it is 2, and nothing found changes it), "Go!" and "Come back!" test
  button slots 33 and 34 instead of a swing. Those slots are left empty, so it is not usable by itself.

## Why the game's own checks are patched
Setting the game's movement flags is exact, misses no swing, and works next to a real remote. A Dolphin controller profile alone does
nothing for a real Wii Remote, and a faked swing still has to be recognised by the game, so it is slower and less sure.

## Limits
- **Pointing.** Not a swing, but it needs aiming (marking a target, excavation, menus, puzzles). In Dolphin the mouse already does it.
- **Hammer strengths in between:** two fixed strengths instead of a sliding one.
- **Remote-button combinations.** On a controller also: PlayStation, Switch and other pads without an Xbox mode, stick directions (needed for
  walking and aiming), button combinations, the Guide button, and choosing between controllers (in co-op the second player's would move player 1).
- **The game's help texts** still describe swings.
