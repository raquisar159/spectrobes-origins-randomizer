"""Key helper: watches a few keyboard keys and controller buttons while you play and hands them to the game as swings.

What it does:
  The settings window runs this in the background (its Keys tab). While a Dolphin window is in front, it looks at the
  chosen keys and controller buttons (live/gamepad.py) and writes which "moves" are held into the running game, where the patch of
  tools/randomizer/keyboard_moves.py treats them as swings. A game built without that option is left alone.

How to run (from the project folder; the window does this by itself):
  python tools/live/key_helper.py                    watch the keys until Ctrl+C
  python tools/live/key_helper.py press "go guard+go dodge:20"    test aid: no keyboard, plays these moves (after : how
      many hundredths of a second, 10 if left out; - = nothing). Moves: go back dodge guard.

Notes:
  Only the chosen keys are looked at, only while Dolphin is in front, and nothing is recorded or sent anywhere.
  The keys and buttons are kept in output/keys.json. Doc: docs/randomizer/button-controls.md.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from live.dolphin_mem import ..." works
import ctypes
import ctypes.wintypes as wt
import json
import struct
import threading
import time

from live import gamepad
from live.dolphin_mem import Dolphin, k32
from randomizer import keyboard_moves as moves
from randomizer.gamedata import USER_DIR

KEYS_FILE = USER_DIR / "output" / "keys.json"
MOVES = ("go", "back", "dodge", "guard")
DEFAULTS = {"go": "R", "back": "F", "dodge": "Space", "guard": "V"}
CODES = {**{c: ord(c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"}, **{f"F{i}": 0x6F + i for i in range(1, 13)},
         **{f"Numpad {i}": 0x60 + i for i in range(10)},
         "Space": 0x20, "Tab": 0x09, "Shift": 0x10, "Ctrl": 0x11, "Alt": 0x12, "Caps Lock": 0x14, "Backspace": 0x08, "Enter": 0x0D,
         "Left": 0x25, "Up": 0x26, "Right": 0x27, "Down": 0x28, "Insert": 0x2D, "Delete": 0x2E, "Home": 0x24, "End": 0x23,
         "Page Up": 0x21, "Page Down": 0x22}            # key name: Windows' number for it (tkinter's event.keycode too)
NAMES = {code: name for name, code in CODES.items()}

LOOK_EVERY = 0.01           # seconds between looks at the keys
SHORTEST = 0.06             # a short tap is stretched to this, so that no frame of the game misses it
FRAMES = 30                 # frames the game believes a written key without hearing from us again
CHECK_EVERY = 1.0           # seconds between checks that the game (still) runs and has the patch
OFF, AWAY, NO_GAME, NO_PATCH, READY = "off", "away", "no game", "no patch", "ready"

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.GetForegroundWindow.restype = wt.HWND
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.GetAsyncKeyState.argtypes, user32.GetAsyncKeyState.restype = [ctypes.c_int], ctypes.c_ushort
k32.OpenProcess.restype = wt.HANDLE
k32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
k32.CloseHandle.argtypes = [wt.HANDLE]


def read_file(path):
    try:
        saved = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    return saved if isinstance(saved, dict) else {}


def load_on(path=KEYS_FILE):
    """Whether the keys are switched on: yes, unless the player switched them off."""
    return read_file(path).get("on") is not False


def load_keys(path=KEYS_FILE):
    """{move: key name}: the player's keys, with the default for each one that is missing or unknown."""
    saved = read_file(path)
    return {m: saved[m] if isinstance(saved.get(m), str) and saved[m] in CODES else DEFAULTS[m] for m in MOVES}


def load_buttons(path=KEYS_FILE):
    """{move: controller button or None}. None until the player picks one: every button may be in use in Dolphin."""
    saved = read_file(path).get("pad")
    saved = saved if isinstance(saved, dict) else {}
    return {m: saved[m] if saved.get(m) in gamepad.NAMES else None for m in MOVES}


def save_keys(keys, path=KEYS_FILE, on=True, buttons=None):
    """The buttons get a part of their own, so that a version without controllers can still read the file."""
    pad = {m: button for m, button in (buttons or {}).items() if button}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps({**keys, "on": on, **({"pad": pad} if pad else {})}, indent=2) + "\n", encoding="utf-8")


def front_dolphin():
    """The process id of the Dolphin whose window is in front, or None."""
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
    handle = pid.value and k32.OpenProcess(0x1000, False, pid.value)       # only asks for its name
    if not handle:
        return None
    name, size = ctypes.create_unicode_buffer(1024), wt.DWORD(1024)
    ok = k32.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size))
    k32.CloseHandle(handle)
    return pid.value if ok and name.value.lower().endswith("\\dolphin.exe") else None


def key_state(code):
    """(down now, pressed since the last look)."""
    state = user32.GetAsyncKeyState(code)
    return bool(state & 0x8000), bool(state & 1)


class Moves:
    """Turns "which keys are down" into the word of held moves for the game."""

    def __init__(self):
        self.until, self.go_as = {}, moves.GO       # until: {move: held at least until this time}

    def word(self, down, now):
        """down: the moves whose key or button is down or was tapped. now: seconds."""
        held = {m for m in MOVES if m in down or now < self.until.get(m, 0)}
        if "go" in held and "go" not in self.until:     # just pressed: with the guard up it is "swing both"
            self.go_as = moves.BOTH_SWUNG if "guard" in held else moves.GO
        self.until = {m: self.until.get(m, now + SHORTEST) for m in held}
        return sum({"go": self.go_as, "back": moves.BACK, "dodge": moves.DODGE, "guard": moves.RAISED}[m] for m in held)


class Helper(threading.Thread):
    """The background watcher. report(state): called when OFF / AWAY / NO_GAME / NO_PATCH / READY changes. buttons: {move: controller button
    or None}. The rest is for tests."""

    def __init__(self, keys, report=lambda state: None, front=front_dolphin, attach=lambda pid: Dolphin(pid=pid), look=key_state,
                 buttons=None, pads=None):
        super().__init__(daemon=True)
        self.keys, self.report, self.front, self.attach, self.look = keys, report, front, attach, look
        self.buttons, self.pads = {} if buttons is None else buttons, pads or gamepad.Pads()
        self.stop, self.on = threading.Event(), True    # on: the check box; off looks at nothing
        self.pid = self.mem = self.state = None
        self.moves, self.written, self.checked = Moves(), 0, float("-inf")

    def run(self):
        while not self.stop.is_set():
            self.step(time.monotonic())
            self.stop.wait(LOOK_EVERY if self.state == READY else 0.2)
        self.let_go()

    def step(self, now):
        """One look at the window in front, the game and the keys."""
        try:
            state = self.connect(now)
            if state == READY:
                if self.state != READY:         # keys pressed before now were not meant for the game
                    for name in self.keys.values():
                        self.look(CODES[name])
                    self.moves = Moves()
                self.write(self.moves.word(self.held(now), now))
            elif self.state == READY:
                self.let_go()
        except (OSError, SystemExit, TypeError):        # the game was closed while we looked
            self.mem, self.written, state = None, 0, NO_GAME
        if state != self.state:
            self.state = state
            self.report(state)

    def held(self, now):
        """The moves whose key or controller button is down."""
        held = {m for m, name in dict(self.keys).items() if any(self.look(CODES[name]))}
        chosen = {m: name for m, name in dict(self.buttons).items() if name}
        if chosen:                              # no button chosen: the controllers aren't looked at
            down = self.pads.down(now)
            held |= {m for m, name in chosen.items() if name in down}
        return held

    def connect(self, now):
        if not self.on:
            return OFF
        pid = self.front()
        if pid is None:
            return AWAY
        if pid != self.pid or now - self.checked >= CHECK_EVERY:
            self.checked = now
            if pid != self.pid or self.mem is None:
                self.close()
                self.pid = pid
                self.mem = self.attach(pid)
            self.patched = self.mem.read(moves.UPDATE, 4) == moves.UPDATE_HOOK
        return NO_GAME if self.mem is None else READY if self.patched else NO_PATCH

    def write(self, word):
        """Written again and again while a move is held (the game counts down), and once when all are let go."""
        if word or self.written:
            self.mem.write(moves.TIME, struct.pack(">2I", FRAMES if word else 0, word))
            self.written = word

    def let_go(self):
        try:
            if self.mem:
                self.write(0)
        except (OSError, TypeError):
            pass

    def close(self):
        self.let_go()
        if self.mem and getattr(self.mem, "h", None):
            k32.CloseHandle(self.mem.h)
        self.mem, self.written = None, 0


def play(script, mem):
    """The test aid: plays "go guard+go dodge:20" on a running game."""
    if mem.read(moves.UPDATE, 4) != moves.UPDATE_HOOK:
        raise SystemExit("this game was built without --keyboard-moves")
    steps = []
    for part in script.lower().split():
        what, _, length = part.partition(":")
        held = {m for m in what.split("+") if m != "-"}
        if held - set(MOVES) or length and not length.isdigit():
            raise SystemExit(f"{part}: write it as MOVE or MOVE:HUNDREDTHS; moves: {' '.join(MOVES)}")
        steps.append((held, int(length or 10) / 100))
    now, turn = time.monotonic(), Moves()
    helper = Helper({})
    helper.mem = mem
    for held, length in steps:
        end = time.monotonic() + length
        while (now := time.monotonic()) < end:
            helper.write(turn.word(held, now))
            time.sleep(LOOK_EVERY)
        time.sleep(0)
    helper.let_go()
    print("played", script)


def main():
    args = sys.argv[1:]
    if "-h" in args or "--help" in args or args and (args[0] != "press" or len(args) != 2):
        print(__doc__)
        return
    if args:
        play(args[1], Dolphin())
        return
    keys, buttons = load_keys(), load_buttons()
    print(", ".join(f"{name}{f' or controller {buttons[m]}' if buttons[m] else ''} = {m}" for m, name in keys.items()),
          "- Ctrl+C stops", flush=True)
    helper = Helper(keys, lambda state: print(state, flush=True), buttons=buttons)
    try:
        helper.run()
    except KeyboardInterrupt:
        helper.close()


if __name__ == "__main__":
    main()
