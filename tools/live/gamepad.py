"""Gamepad: which buttons are held on an Xbox-type controller (library, and a small test aid).

What it does:
  Asks Windows (XInput, part of Windows) for the state of up to four controllers and names the buttons that are down.
  The key helper (tools/live/key_helper.py) and the window's Keys tab use it.

How to run (from the project folder; only to see whether a controller is found):
  python tools/live/gamepad.py            prints the buttons as you press them, until Ctrl+C

Notes:
  Xbox controllers and others with an Xbox ("XInput") mode. PlayStation and Switch controllers don't answer here.
  It only reads: Dolphin can use the same controller at the same time. Doc: docs/randomizer/button-controls.md.
"""
import ctypes
import ctypes.wintypes as wt
import sys
import time

BUTTONS = {"A": 0x1000, "B": 0x2000, "X": 0x4000, "Y": 0x8000, "LB": 0x100, "RB": 0x200, "Back": 0x20, "Start": 0x10,
           "Left stick click": 0x40, "Right stick click": 0x80,
           "D-pad up": 0x1, "D-pad down": 0x2, "D-pad left": 0x4, "D-pad right": 0x8}       # button name: its bit in XInput
TRIGGERS = ("LT", "RT")
NAMES = (*BUTTONS, *TRIGGERS)
PRESSED, LET_GO = 80, 50    # of 255: a trigger is down from the first on, and up again below the second (so it can't flutter)
SLOTS = 4                   # XInput knows four controllers at most
LOOK_AGAIN = 2.0            # seconds between looks for a controller where there was none (Microsoft: not all the time)


class State(ctypes.Structure):
    """XINPUT_STATE: a counter, then the controller's buttons, triggers and sticks."""
    _fields_ = [("packet", wt.DWORD), ("buttons", wt.WORD), ("lt", ctypes.c_ubyte), ("rt", ctypes.c_ubyte),
                ("lx", ctypes.c_short), ("ly", ctypes.c_short), ("rx", ctypes.c_short), ("ry", ctypes.c_short)]


try:
    xinput = ctypes.WinDLL("xinput1_4")
except OSError:             # a Windows without it: no controllers, the keyboard still works
    xinput = None


def read_slot(slot):
    """(button bits, left trigger, right trigger) of one controller, or None if there is none."""
    state = State()
    if xinput is None or xinput.XInputGetState(slot, ctypes.byref(state)):
        return None
    return state.buttons, state.lt, state.rt


class Pads:
    """All connected controllers together: a button counts whichever of them it is pressed on. read: another one in tests."""

    def __init__(self, read=read_slot):
        self.read = read
        self.held = {}                              # {slot: names down at the last look}, only connected ones
        self.next_look = [float("-inf")] * SLOTS    # when to ask an empty slot again

    @property
    def found(self):
        """Whether a controller was there at the last look."""
        return bool(self.held)

    def down(self, now):
        """The names of the buttons that are down. now: seconds."""
        for slot in range(SLOTS):
            if slot not in self.held and now < self.next_look[slot]:
                continue
            state = self.read(slot)
            if state is None:                       # none there, or just unplugged: nothing stays held
                self.held.pop(slot, None)
                self.next_look[slot] = now + LOOK_AGAIN
                continue
            before = self.held.get(slot, set())
            names = {name for name, bit in BUTTONS.items() if state[0] & bit}
            names |= {name for name, pull in zip(TRIGGERS, state[1:]) if pull >= (LET_GO if name in before else PRESSED)}
            self.held[slot] = names
        return set().union(*self.held.values())


def main():
    if sys.argv[1:]:
        print(__doc__)
        return
    pads, last = Pads(), None
    try:
        while True:
            now = pads.down(time.monotonic())
            line = " + ".join(sorted(now)) or ("nothing pressed" if pads.found else "no Xbox-type controller found")
            if line != last:
                print(line, flush=True)
                last = line
            time.sleep(0.01)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
