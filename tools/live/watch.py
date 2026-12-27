"""Watch the game during an in-game test: print every change RAM shows; stop on the one the test needs.

What it does:
  Reads the running game's RAM about 4 times a second (read only) and prints one line per change:
    AREA      area changed / finished loading      STORY  chapter or step changed (or planet)
    ITEM      an item count went up or down        FLAG   story flag, save event bit or key set/cleared
    ROUTE     a planet's flag byte changed (route opened, new-planet cutscene played)
    DEFEATED  enemies defeated counter went up     DUG    things-dug counter went up
    MENU      a known menu opened or closed, or its highlight moved (game_ram.py MENU_SCREENS)
    CHEAT     No Enemies, Infinite Health or Infinite Fossil Health turned on or off (combo or tick)
    SCREEN what the player has in front of them: free (can walk), talk, box, pause, planets, fight, ...
  It stops at what --until names (exit 0), at --timeout (1), or when the game can't be read (2). With
  any --until it also stops at the Retry screen and at a load that hangs. Run it (background) in every test.

How to run (from the project folder; Dolphin running the game):
  python tools/sr.py watch --until free          THE USUAL ONE, start it before telling the player what to
                                                 do: stops when a talk, box, menu, fight or load came
                                                 up and he can walk again (a dig: also item, dug)
  python tools/sr.py watch --until box           stop while it is on screen (for a screenshot; also: talk,
                                                 pause, fight, gameover, credits)
  python tools/sr.py watch --until story         stop at that change (also: area, item, flag, route,
                                                 defeated, dug, menu, cheat; repeat --until for any of them;
                                                 with --until free too, it waits until he can walk)
  python tools/sr.py watch --until-defeated 30   stop at defeated 30 (a fight: count now + enemies)
  python tools/sr.py watch X Z [--radius 25]     stop when Rallen walked to (X, Z) and stood still
  Options: --timeout S (900), --every S position lines (5, 0 = off), --still S (3), --leave N (20).

Notes:
  Arriving at (X, Z): he moved over --leave units from where the area put him, is within --radius (an
  NPC stops him 15-16 away) and stood still for --still seconds. X Z: `sr.py items AREA` / `exits AREA`.

Details (not printed by --help):
  zone_log.py still keeps the load-zone CSV for `exits.py --check`.
  Addresses come from live/game_ram.py. The screen is the mode server's active mode (game_ram.SCREENS).
  Stops.step() holds the --until rules. "free" needs something on screen first, or a player who hasn't
  started yet would stop it at once, and then FREE_HOLD seconds of walking, since the game goes back to
  walking for a moment between two boxes. MENU doesn't see the pause menu close (its object stays
  in RAM); SCREEN does. It does see the ship's planet menu close (game_ram.planet_menu). Position and the arrival check only run while the stage
  manager's state is 4 (area loaded; position reads zero while loading); the start spot resets on
  every area change and load. changes() compares two readings, stop_reason() decides when to stop
  and Watcher.step() holds the arrival rules; all take plain values, so tests drive them without
  Dolphin. --until defeated stops at the next kill only: chaining it per kill misses kills that land
  before the next watch starts, so for a whole fight use --until-defeated (the first line shows the
  count now).
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from live.game_ram import ..." works
import argparse
import math
import struct
import time

STATE_PLAYING = 4     # stage manager state once an area is loaded (live/game_ram.py stage_state)
STILL_MOVE = 1.0      # moved less than this between two reads = standing still
POLL = 0.25
FLAG_LINES = 8        # most FLAG lines printed for one read
ITEM_ROWS = 178       # ItemTable rows (live/track.py ROWS)
KINDS = ("area", "story", "item", "flag", "route", "defeated", "dug", "menu", "cheat")
SHOWN = ("talk", "box", "pause", "fight", "gameover", "credits")    # screens --until can stop at (game_ram.SCREENS)
FREE_HOLD = 4         # seconds he must be able to walk before it counts as over
STUCK_LOAD = 45       # a load takes 2-5 s; after this many something is wrong
LOST = 10             # seconds without a readable game before giving up


class Watcher:
    """The arrival rules, fed one reading at a time; step() returns True once Rallen has arrived."""

    def __init__(self, target, radius=25, still=3, leave=20):
        self.target, self.radius, self.still, self.leave = target, radius, still, leave
        self.last_area = None
        self.reset_spot()

    def reset_spot(self):
        self.start_spot = self.last_pos = self.still_since = None
        self.left_start = False

    def distance(self, pos):
        """Flat (x/z) distance to the target."""
        return math.dist((pos[0], pos[2]), (self.target[0], self.target[-1]))

    def step(self, now, area, state, pos):
        if area != self.last_area or state != STATE_PLAYING:
            self.last_area = area
            self.reset_spot()
            if state != STATE_PLAYING:
                return False
        if self.start_spot is None:
            self.start_spot = pos
        self.left_start = self.left_start or math.dist(pos, self.start_spot) > self.leave
        standing = self.last_pos is not None and math.dist(pos, self.last_pos) < STILL_MOVE
        self.last_pos = pos
        if not (self.left_start and standing and self.distance(pos) < self.radius):
            self.still_since = None
            return False
        if self.still_since is None:
            self.still_since = now
        return now - self.still_since >= self.still


class Stops:
    """The --until rules, fed one reading at a time; step() returns why to stop, or None."""

    def __init__(self, until=(), until_defeated=None):
        self.until, self.goal = until, until_defeated
        self.free = "free" in until
        self.last = self.free_since = self.load_since = self.pending = None
        self.busy = self.played = False

    def step(self, now, kinds, defeated, screen):
        twice, self.last = screen is not None and screen == self.last, screen   # one read can be a flicker
        if twice and (screen in self.until and screen != "free" or screen in ("gameover", "credits") and self.until):
            return f"{screen} on screen"
        self.played = self.played or screen not in (None, "loading")            # not on the title screen
        if screen != "loading":
            self.load_since = None
        elif self.load_since is None:
            self.load_since = now
        elif self.until and self.played and now - self.load_since >= STUCK_LOAD:
            return (f"loading for {STUCK_LOAD} s: hung, or the title screen. Take a screenshot of the whole "
                    "desktop: Dolphin may show a warning window")
        new = None if self.pending else stop_reason(kinds, defeated, self.until, self.goal)
        self.pending = self.pending or new
        if not self.free:
            return self.pending
        self.busy = self.busy or twice and screen != "free"
        if screen != "free" or new:             # a change just now: its box may still come
            self.free_since = now if screen == "free" else None
            return None
        if self.free_since is None:
            self.free_since = now
        if (self.busy or self.pending) and now - self.free_since >= FREE_HOLD:
            return "free: he can walk again" + (f" (after {self.pending})" if self.pending else "")
        return None


def bit_changes(old, new, base, label):
    """'set'/'cleared' lines for every changed bit between two byte strings."""
    out = []
    for i, (x, y) in enumerate(zip(old, new)):
        if x != y:
            on = [k for k in range(8) if y >> k & 1 and not x >> k & 1]
            off = [k for k in range(8) if x >> k & 1 and not y >> k & 1]
            out.append(f"{label} +0x{i:04X} ({base + i:08X}) {x:02x} -> {y:02x}"
                       + (f" set {on}" if on else "") + (f" cleared {off}" if off else ""))
    return out


def key_changes(old, new):
    """'key N set'/'cleared' lines for the enableKey bits before the event bits (keys 0-215)."""
    out = []
    for i, (x, y) in enumerate(zip(old, new)):
        for k in range(8):
            if (x ^ y) >> k & 1:
                out.append(f"key {i * 8 + k} {'set' if y >> k & 1 else 'cleared'} (enableKey)")
    return out


def changes(old, new, labels=None):
    """[(kind, text)] for what differs between two readings (dicts from read_game, or tests)."""
    labels = labels or {}
    out = []
    if (old["area"], old["state"] == STATE_PLAYING) != (new["area"], new["state"] == STATE_PLAYING):
        out.append(("area", f"area {old['area']} -> {new['area']}"
                    + ("" if new["state"] == STATE_PLAYING else " (loading)")))
    if old["story"] != new["story"]:
        (op, oc, os_), (np_, nc, ns) = old["story"], new["story"]
        out.append(("story", f"planet {op} chapter {oc} step {os_} -> planet {np_} chapter {nc} step {ns}"))
    for row in sorted(set(old["items"]) | set(new["items"])):
        a, b = old["items"].get(row, 0), new["items"].get(row, 0)
        if a != b:
            out.append(("item", f"row {row} {labels.get(row, '')} {a} -> {b}".replace("  ", " ")))
    flags = []
    for key, base, label in (("flags", new.get("flags_base", 0), "flags"),
                             ("events", new.get("events_base", 0), "save event bits")):
        flags += bit_changes(old[key], new[key], base, label)
    flags += key_changes(old.get("keys", b""), new.get("keys", b""))
    if len(flags) > FLAG_LINES:
        flags = flags[:FLAG_LINES] + [f"... and {len(flags) - FLAG_LINES} more changed bytes"]
    out += [("flag", f) for f in flags]
    for n, (a, b) in enumerate(zip(old.get("routes", b""), new.get("routes", b""))):
        if a != b:
            from live.game_ram import PLANET_ROWS
            name = PLANET_ROWS[n] if n < len(PLANET_ROWS) else f"row {n}"
            out.append(("route", f"planet {n} {name} {a:02x} -> {b:02x}"
                        " (bit 0 = route open, bit 2 = new-planet cutscene played)"))
    for kind in ("defeated", "dug"):
        if old[kind] != new[kind]:
            out.append((kind, f"{kind} {old[kind]} -> {new[kind]}"))
    for name in sorted(set(old.get("cheats", {})) & set(new.get("cheats", {}))):
        if old["cheats"][name] != new["cheats"][name]:
            out.append(("cheat", f"{name} {'on' if new['cheats'][name] else 'off'}"))
    if old.get("screen") != new.get("screen"):
        out.append(("screen", f"{old.get('screen') or 'unreadable'} -> {new.get('screen') or 'unreadable'}"))
    if old.get("menus", ()) != new.get("menus", ()):
        shown = lambda ms: ", ".join(f"{n} option {s} of {c}" for n, s, c in ms) or "no known menu"
        out.append(("menu", f"{shown(old.get('menus', ()))} -> {shown(new.get('menus', ()))}"))
    return out


def stop_reason(kinds, defeated, until=(), until_defeated=None):
    """Why to stop after a read: the first changed kind in until, or the defeated goal reached; else None."""
    for kind in kinds:
        if kind in until:
            return kind
    if until_defeated is not None and defeated >= until_defeated:
        return f"defeated {defeated} (goal {until_defeated})"
    return None


def read_game(d):
    """One reading of everything watched, as plain values."""
    from live import game_ram as g
    inv = g.read_save(d, g.INVENTORY, (ITEM_ROWS - g.INV_FIRST_ROW) * g.INV_RECORD)
    items = {}
    for r in range(g.INV_FIRST_ROW, ITEM_ROWS):
        o = (r - g.INV_FIRST_ROW) * g.INV_RECORD
        if c := int.from_bytes(inv[o:o + 4], "big"):
            items[r] = c
    return {"area": g.area(d), "state": g.stage_state(d)[0], "pos": g.position(d),
            "story": (g.read_save(d, g.PLANET, 1)[0], *g.story(d)), "items": items,
            "flags": d.read(g.FLAGS, g.FLAGS_SIZE), "flags_base": g.FLAGS,
            "events": g.read_save(d, g.EVENT_BITS, g.EVENT_BITS_SIZE), "events_base": g.EVENT_BITS,
            "keys": g.read_save(d, g.KEY_BITS, g.EVENT_BITS - g.KEY_BITS),   # keys 0-215 (rest are in events)
            "routes": g.read_save(d, g.PLANET_FLAGS, g.PLANET_FLAGS_SIZE),
            "defeated": int.from_bytes(g.read_save(d, g.DEFEATED, 4), "big"), "dug": g.read_save(d, g.DUG, 1)[0],
            "menus": tuple((name, sel, count) for name, _, sel, count in g.menus(d)),   # ~40 ms scan
            "cheats": cheats_on(d), "screen": g.screen(d)}


def cheats_on(d):
    """{cheat: on?}: a switchable cheat is on while any game instruction its OFF code puts back differs."""
    from live import cheats as c
    out = {}
    for name, off in (("No Enemies", c.NO_ENEMIES_OFF), ("Infinite Health", c.INF_HEALTH_OFF),
                      ("Infinite Fossil Health", c.INF_FOSSIL_OFF)):
        writes = [(0x80000000 | int(a, 16) & 0x01FFFFFF, bytes.fromhex(v)) for a, v in (l.split() for l in off)]
        out[name] = any(d.read(addr, 4) != value for addr, value in writes)
    return out



def item_names():
    """ItemTable row -> name, or {} without the game files (then rows show as numbers)."""
    try:
        from randomizer.fossils import item_labels
        from randomizer.gamedata import LxmfDatabase
        return item_labels(LxmfDatabase())
    except Exception:       # no game folder: names are only a nicety
        return {}


def parse(argv):
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("coords", nargs="*", type=float)
    p.add_argument("--until", action="append", choices=KINDS + ("free",) + SHOWN, default=[])
    p.add_argument("--until-defeated", type=int, metavar="N")
    p.add_argument("--radius", type=float, default=25)
    p.add_argument("--still", type=float, default=3)
    p.add_argument("--leave", type=float, default=20)
    p.add_argument("--timeout", type=float, default=900)
    p.add_argument("--every", type=float, default=5)
    p.add_argument("-h", "--help", action="store_true")
    args = p.parse_args(argv)
    if args.help:
        print(__doc__.split("\nDetails")[0])
        sys.exit(0)
    if len(args.coords) not in (0, 2, 3):
        p.error("give the target as X Z (or X Y Z)")
    return args


def main():
    args = parse(sys.argv[1:])
    from live.game_ram import connect, loaded_stage
    target = tuple(args.coords) or None
    arrive = Watcher(target, args.radius, args.still, args.leave) if target else None
    labels = item_names()
    d = connect()
    start = last_print = time.time()
    prev = read_game(d)
    s = prev["story"]
    goal = [f"defeated reaching {args.until_defeated}"] if args.until_defeated is not None else []
    print(f"watching: area {prev['area']} {loaded_stage(d)}, planet {s[0]} chapter {s[1]} step {s[2]}, "
          f"screen {prev['screen']}, defeated {prev['defeated']}, cheats on: {', '.join(n for n, on in prev['cheats'].items() if on) or 'none'}; "
          f"stop on {', '.join(args.until + goal) or 'nothing'}"
          + (f", arriving near {target} (radius {args.radius:g})" if target else ""), flush=True)
    if "free" not in args.until and (reason := stop_reason([], prev["defeated"], args.until, args.until_defeated)):
        print(f"STOP: {reason} (already at the start)", flush=True)
        sys.exit(0)
    stops = Stops(args.until, args.until_defeated)
    seen = start
    while (now := time.time()) - start < args.timeout:
        try:
            cur = read_game(d)
            seen = now
        except (OSError, struct.error) as e:        # Dolphin closed or crashed: say so, don't die silently
            if now - seen >= LOST:
                print(f"STOP: the game can't be read any more ({e}). Is Dolphin still running?", flush=True)
                sys.exit(2)
            time.sleep(POLL)
            continue
        stamp = f"[{now - start:5.0f}s]"
        found = changes(prev, cur, labels)
        for kind, text in found:
            extra = f" {loaded_stage(d)}" if kind == "area" and cur["state"] == STATE_PLAYING else ""
            print(f"{stamp} {kind.upper():8} {text}{extra}", flush=True)
        if reason := stops.step(now, [k for k, _ in found if k != "screen"], cur["defeated"], cur["screen"]):
            print(f"STOP: {reason}", flush=True)
            sys.exit(0)
        prev = cur
        playing, pos = cur["state"] == STATE_PLAYING, cur["pos"]
        if arrive and arrive.step(now, cur["area"], cur["state"], pos):
            x, y, z = pos
            tx, tz = target[0], target[-1]
            dy = f", dy {y - target[1]:+.1f}" if len(target) == 3 else ""
            print(f"STOP: arrived at ({x:.1f}, {y:.1f}, {z:.1f}); target {target}; off by dx {x - tx:+.1f}"
                  f"{dy}, dz {z - tz:+.1f}, flat {arrive.distance(pos):.1f}", flush=True)
            sys.exit(0)
        if playing and args.every and now - last_print >= args.every:
            print(f"{stamp} at ({pos[0]:.0f}, {pos[1]:.0f}, {pos[2]:.0f})"
                  + (f"  {arrive.distance(pos):.0f} from target" if arrive else ""), flush=True)
            last_print = now
        time.sleep(POLL)
    print("STOP: timeout", flush=True)
    sys.exit(1)


if __name__ == "__main__":
    main()
