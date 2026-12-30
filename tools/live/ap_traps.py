"""Trap items: makes a received Archipelago trap happen in the running game (library).

What it does:
  Traps(facts, watcher, fired).look(now, listed) looks at the game once and fires the first waiting trap the game can
  take right now. The five traps:
  Ambush  the area's own Krawl fight starts        Slow    half speed for 15 seconds
  Freeze  Rallen can't move for 4 seconds          Poison  a quarter of the health, bit by bit; can kill
  Return  back to the entrance of the area
  A trap waits, however long, while the game can't take it or it could block the story; it is never dropped.
  Return also waits until you leave an area that the story used while you were in it.
  Return Traps that waited together count as one: going back twice in a row does nothing more.

How to run:
  Nothing to run on its own: from live.ap_traps import TRAPS, Traps

Notes:
  apworld.py copies this file into the Archipelago world: only Python's own modules, game_ram.py and ap_game.py.
  Which traps already happened is remembered by the client, not in the save: so Retry or an older save doesn't
  repeat them, and a trap that waits doesn't hold back the items after it.
  Why each rule is there: docs/archipelago/archipelago-traps.md, "When a trap must wait".
"""
import struct

if __package__:
    from . import ap_game, game_ram as ram
else:
    from live import ap_game, game_ram as ram

AMBUSH, SLOW, FREEZE, POISON, RETURN = TRAPS = ("Ambush Trap", "Slow Trap", "Freeze Trap", "Poison Trap", "Return Trap")
EFFECTS = {FREEZE: (2, 120), POISON: (3, 600), SLOW: (5, 450)}      # the game's effect number; how long, 30 a second
# What other games call traps like ours (TrapLink); any other name is ignored
LINKED = {**{name: name for name in TRAPS}, "Ice Trap": FREEZE, "Frozen Trap": FREEZE, "Slowness Trap": SLOW}
AMBUSH_ITEM = 177                       # the Dark Crystal: an area's script starts a fight when its count goes up
FIELD, FIGHT, BOSS = 5, 7, 8            # modes of normal play
OVER = {ap_game.GAME_OVER, ap_game.RETRY, ap_game.RELOAD}


def left(listed, fired):
    """The traps of `listed` that haven't happened: each entry of `fired` takes one equal entry away."""
    fired, out = list(fired), []
    for trap in listed:
        if trap in fired:
            fired.remove(trap)
        else:
            out.append(trap)
    return out


class Traps:
    """The waiting traps of one seed. A trap is [name, location, who found it], as in the server's list of items.
    facts: {"ambush", "story"} (randomizer/trap_facts.py); watcher: ap_game.Watcher, for the memory and "is it this
    seed's own save"; fired: those that happened already."""
    STILL, GAP, PATIENCE = 0.5, 3.0, 5.0    # seconds: the game must have been ready; between two traps; for the warp

    def __init__(self, facts, watcher, fired=()):
        self.ambush = set(facts["ambush"])
        self.story = {int(area): {tuple(s) for s in used} for area, used in facts["story"].items()}
        self.watcher, self.fired = watcher, list(fired)
        self.listed, self.linked = [], []   # from the server; from TrapLink (kept only until the client closes)
        self.forget()
        self.next = 0                       # not before this time

    def forget(self):
        """The game was closed, or another save loaded: what was going on in it is over."""
        self.ready_since = None
        self.poisoned = None                # (record, its timer at the last look) while our poison runs
        self.owed = 0                       # poison ticks outside a fight whose health we haven't taken yet
        self.warp = None                    # [trap, (area, entrance), since when, has the area gone?]
        self.used = None                    # the area we are in, once the story has used it; until it is left or loaded again

    @property
    def busy(self):
        """Something waits or runs: look about ten times a second."""
        return bool(self.waiting() or self.poisoned or self.owed or self.warp)

    def waiting(self):
        return left(self.listed, self.fired) + self.linked

    def link(self, name, source):
        """Another player's trap came by TrapLink. False if we have none like it."""
        if name not in LINKED:
            return False
        self.linked.append([LINKED[name], None, source])
        return True

    def look(self, now, listed=None):
        """now: seconds, any clock. listed: the trap items the server has for us; None: no server, as before.
        Returns the traps that happened now."""
        if listed is not None:
            self.listed = listed
        mem = self.watcher.mem
        try:
            if mem is None or not self.watcher.deaths.ours(mem):
                self.forget()
                return []
            return self._look(mem, now)
        except (OSError, struct.error, IndexError):
            self.forget()
            return []

    def _look(self, mem, now):
        self.follow_story(mem)
        modes = set(ram.modes(mem))
        if modes & OVER:
            self.forget()
            return []
        if self.warp:
            return self.follow_warp(mem, now)
        self.follow_poison(mem)
        rec = self.ready(mem, modes)
        if not rec:
            self.ready_since = None
            return []
        if self.owed:
            self.take_health(mem)
        if self.ready_since is None:
            self.ready_since = now
        if now - self.ready_since < self.STILL or now < self.next:
            return []
        for trap in self.waiting():
            if self.can(mem, modes, rec, trap[0]):
                self.next = now + self.GAP
                if trap[0] == RETURN:
                    self.start_warp(mem, now, trap)
                    return []
                self.fire(mem, rec, trap[0])
                return self.happened(trap)
        return []

    def happened(self, trap):
        # A Return takes every other waiting one with it: you are at the entrance already (docs/archipelago/archipelago-traps.md)
        done = [trap] if trap[0] != RETURN else [trap] + left([t for t in self.waiting() if t[0] == RETURN], [trap])
        for one in done:
            if one[1] is None and one in self.linked:
                self.linked.remove(one)
            else:
                self.fired.append(one)
        return done

    # ---- may it happen now? ----

    @staticmethod
    def ready(mem, modes):
        """The status record of the played character while the game is being played; else None: an area loads, or a
        talk, box, menu or scene is on, or the character is dead. Fights count as being played."""
        state, (area, _), (pending, _) = ram.stage_state(mem)
        _, busy, queued, _ = ram.script_busy(mem)
        if state != ap_game.IN_AREA or area <= 0 or pending != -1 or busy or queued or \
                not modes & {FIELD, FIGHT, BOSS} or modes - {4, FIELD, FIGHT, BOSS}:
            return None
        actor = ram.player_actor(mem)
        if not actor:
            return None
        health, most = struct.unpack(">2f", mem.read(actor + ram.HEALTH, 8))
        rec = struct.unpack(">I", mem.read(actor + ram.ACTOR_RECORD, 4))[0]
        return rec if 0 < health <= most < 100000 and rec in [ram.save_at(mem, r) for r in ram.STATUS_RECORDS] else None

    def can(self, mem, modes, rec, name):
        """Would the game take this trap now, without harm to the story? Only asked when ready()."""
        area = ram.stage_state(mem)[1][0]
        if name in EFFECTS:                     # one effect at a time, also one from an enemy
            return ram.status(mem, rec)[0] == 0
        if name == AMBUSH:                      # during a fight, or without the event, it would be lost
            return area in self.ambush and FIELD in modes and not modes & {FIGHT, BOSS} and not ram.in_fight(mem) \
                and self.crystals(mem) == 0
        return BOSS not in modes and self.used != area and not ram.held_still(mem) and ram.warp_free(mem)

    def story_here(self, mem, area):
        """Does the area's script ask for a step of the section some story line is in now?"""
        at = ram.read_save(mem, ram.STORY_LINES, 3 * 19)
        return any(tuple(at[3 * line:3 * line + 2]) == (chapter, section)
                   for line, chapter, section in self.story.get(area, ()))

    def follow_story(self, mem):
        """Remember that the story used this area, also once its section is over: that step starts a film, and a load
        would let the player do the step's last action a second time (the desert towers' buttons)."""
        state, (area, _), _ = ram.stage_state(mem)
        if state != ap_game.IN_AREA or self.used != area:
            self.used = None
        if state == ap_game.IN_AREA and self.story_here(mem, area):
            self.used = area

    # ---- making it happen ----

    @staticmethod
    def crystals(mem):
        return struct.unpack(">I", ram.read_save(mem, ram.item_count(AMBUSH_ITEM), 4))[0]

    def fire(self, mem, rec, name):
        if name == AMBUSH:
            mem.write(ram.save_at(mem, ram.item_count(AMBUSH_ITEM)), struct.pack(">I", 1))
            return
        effect, length = EFFECTS[name]
        mem.write(rec + ram.STATUS_TIMER, struct.pack(">I", length))    # first: the effect starts with the next write
        mem.write(rec + ram.STATUS_EFFECT, struct.pack(">I", effect))
        if name == POISON:
            self.poisoned = rec, length

    def follow_poison(self, mem):
        """The game takes 1/20 of the health each time the timer passes a full 100, but only in a fight. Count those
        outside one: we take them."""
        if not self.poisoned or ram.stage_state(mem)[0] != ap_game.IN_AREA:
            return
        rec, before = self.poisoned
        effect, timer = ram.status(mem, rec)
        if effect != EFFECTS[POISON][0]:
            self.poisoned = None                # over, or ended by the end of a fight
        elif timer:
            if not ram.in_fight(mem):
                self.owed += sum(timer <= mark < before for mark in range(100, before, 100))
            self.poisoned = rec, timer

    def take_health(self, mem):
        if ram.in_fight(mem):
            return
        at = ram.player_actor(mem) + ram.HEALTH
        health, most = struct.unpack(">2f", mem.read(at, 8))
        mem.write(at, struct.pack(">f", max(0.0, health - self.owed * (int(most) // 20))))
        self.owed = 0

    def start_warp(self, mem, now, trap):
        """Ask for a load of the area we are in, at the entrance we came in by."""
        goal = ram.stage_state(mem)[1]
        ram.ask_warp(mem, *goal)
        self.warp = [trap, goal, now, False]

    def follow_warp(self, mem, now):
        """It happened once the game took the request; if it doesn't, take that back and let the trap wait again."""
        trap, goal, since, gone = self.warp
        state, _, pending = ram.stage_state(mem)
        if state != ap_game.IN_AREA:
            self.warp[3] = True
            return []
        asked = ram.EVENT_AREA_CHANGE in ram.event_list(mem)[2]
        if asked and not gone and now - since < self.PATIENCE:
            return []
        self.warp, self.next = None, now + self.GAP
        if asked:                               # left over: it must not fire later
            ram.drop_event(mem)
            if pending == goal:
                mem.write(ram.STAGE_PENDING, struct.pack(">2i", -1, 0))
            if not gone:
                return []
        return self.happened(trap)
