"""Spectrobes: Origins compiled scripts (SCRIPT/*): the instruction set, a parser and a printer.

What it is:
  A library (no --help, nothing to run). tools/research/decode_all.py uses it to write
  decoded/SCRIPT/<name>.txt as readable events, e.g.
      event 6 showKasekiGet: when story(0) == 1.3.5 and itemDialogClosed(145 Mystery Pod)
          removeItem(172 Rock Block)
          addItem(112 Torgapod)
          advanceStep(0)
  The format and how sure we are of each opcode are in docs/game/scripts.md.

How a script works (loader FUN_8014198c in main.dol):
  - Header: 7 u32 counts: names, A, B, conditions, commands, blocks, events.
  - Names: (u32 id, u32 length, text) per event/function name.
  - Then one u32: how many words of code follow (the game skips leftover words up to it; 34
    never-loaded files lack it, see Script), then the sections:
    A: (kind, count) pairs (kind 0 = count enemy handles). B: packages, (event id, block index) pairs (callPackage).
    Conditions: opcode + fixed number of args (CONDITIONS below; parser FUN_80141ef0).
    Commands:   opcode + fixed number of args (COMMANDS below; parser FUN_80143d98).
    Blocks:     u32 count, then that many command indexes (run in order).
    Events:     (event id, condition index, block index): when the condition holds, the
                event's block runs. Event ids are the ids in the names list.
  - Command 0 is "if": if condition C then block A else block B (-1 = nothing).

Arg kinds used in the tables: n = number, item = ItemTable row, creature = CreatureTable row,
  cond = condition index, block = block index, event = event id (named by the names list),
  slot = spawn slot (STAGE .STG section 4, 0-based), h = enemy/actor handle,
  partner = talk partner (the N of talk(N)), stand = stand row (STAGE .STG section 5, 0-based).
"""
import functools
import struct

from randomizer.gamedata import GAME, game_file

# opcode: (name, [arg kinds], sure) -- sure: "yes" = name from the game's own debug print,
# "likely" = from what the code does / how scripts use it, "?" = not known.
COMMANDS = {
    0x00: ("if", ["cond", "block", "block"], "likely"),
    0x01: ("enableEvent", ["event"], "yes"),
    0x02: ("disableEvent", ["event"], "yes"),
    0x03: ("repeatEvent", [], "likely"),
    0x04: ("empty", [], "yes"),
    0x05: ("empty", [], "yes"),
    0x06: ("moveScript", ["n"], "yes"),
    0x07: ("exitScript", [], "yes"),
    0x08: ("forkScript", ["event"], "yes"),
    0x09: ("callPackage", ["event"], "yes"),
    0x0A: ("addActor", ["partner", "stand", "n"], "yes"),
    0x0B: ("bindTalk", ["h", "n"], "yes"),
    0x0C: ("advanceChapter", ["n"], "yes"),
    0x0D: ("advanceSection", ["n"], "yes"),
    0x0E: ("advanceStep", ["n"], "yes"),
    0x0F: ("openExit", ["n"], "yes"),
    0x10: ("closeExit", ["n"], "yes"),
    0x11: ("movePlayer", ["n"], "yes"),
    0x12: ("moveActor", ["partner", "stand"], "yes"),
    0x13: ("playScene", ["n"], "yes"),
    0x14: ("setGimmickState", ["n", "n"], "yes"),
    0x15: ("debugAlert", ["event"], "likely"),
    0x16: ("changeMaster", [], "yes"),
    0x17: ("sleepActor", ["h"], "yes"),
    0x18: ("wakeupActor", ["h"], "yes"),
    0x19: ("moveChildAdventure", [], "yes"),
    0x1A: ("moveLabo", [], "yes"),
    0x1B: ("moveExcavate", [], "yes"),
    0x1C: ("moveSave", [], "yes"),             # 0x1C/0x42/0x43/0x49/0x4A share one class (mode 2/0/1/3/4); names from its debug print
    0x1D: ("enableKey", ["n"], "yes"),
    0x1E: ("disableKey", ["n"], "yes"),
    0x1F: ("addEnemyAroundPlayer", ["h", "creature"], "yes"),
    0x20: ("addEnemyAroundEnemy", ["h", "creature", "h"], "yes"),
    0x21: ("addEnemyToPoint", ["h", "creature", "slot"], "yes"),
    0x22: ("addEnemyToPointAtRandom", ["h", "creature"], "yes"),
    0x23: ("reserveEnemy", ["h", "creature"], "yes"),
    0x24: ("popEnemy", ["h", "slot"], "yes"),
    0x25: ("bindTalkAuto", ["h", "n"], "yes"),
    0x26: ("bindTalkArea", ["h", "n"], "yes"),
    0x27: ("changeActorThink", ["h", "n"], "yes"),
    0x28: ("endChildAdventure", [], "yes"),
    0x29: ("unbindTalk", ["h"], "yes"),
    0x2A: ("empty", [], "yes"),
    0x2B: ("addEnemyAroundPoint", ["h", "creature", "slot"], "yes"),
    0x2C: ("putItOnTable", ["n", "n"], "yes"),
    0x2D: ("changeEnemyThink", ["h", "n"], "yes"),
    0x2E: ("playMovie", ["n"], "yes"),
    0x2F: ("startChildInvite", ["n"], "yes"),
    0x30: ("endChildInvite", [], "yes"),
    0x31: ("callSE", ["n", "n"], "yes"),
    0x32: ("movePlanetSelector", [], "yes"),
    0x33: ("enableRoute", ["n"], "yes"),
    0x34: ("disableRoute", ["n"], "yes"),
    0x35: ("startLonely", [], "yes"),
    0x36: ("endLonely", [], "yes"),
    0x37: ("addItem", ["item"], "yes"),
    0x38: ("removeItem", ["item"], "yes"),
    0x39: ("startTips", ["n"], "yes"),
    0x3A: ("empty", [], "yes"),
    0x3B: ("makeMood", ["n"], "yes"),
    0x3C: ("startBattle", [], "yes"),
    0x3D: ("startItemDialog", ["item"], "yes"),
    0x3E: ("moveCardInput", [], "yes"),
    0x3F: ("addCleanStone", ["n", "n"], "yes"),
    0x40: ("enableMeet", ["n"], "yes"),
    0x41: ("disableMeet", ["n"], "yes"),
    0x42: ("moveSaveOnly", [], "yes"),
    0x43: ("moveSaveAndChange", [], "yes"),
    0x44: ("connectDS", [], "yes"),
    0x45: ("otukaresama", [], "yes"),
    0x46: ("enableTreasure", ["n"], "yes"),
    0x47: ("disableTreasure", ["n"], "yes"),
    0x48: ("changeEnemyLevel", ["h", "n"], "yes"),
    0x49: ("moveSaveLonely", [], "yes"),
    0x4A: ("moveSaveForE3", [], "yes"),
    0x4B: ("backTitle", [], "yes"),
    0x4C: ("startChallenge", [], "yes"),
    0x4D: ("startHint", ["n"], "yes"),         # only prints "startHint( %d )": does nothing in this build
    0x4E: ("pushNPCTask", ["h", "n", "n", "n"], "yes"),
    0x4F: ("clearNPCTask", ["h"], "yes"),
    0x50: ("aroundCircle", [], "yes"),
    0x51: ("aroundFan", [], "yes"),
    0x52: ("killEnemy", ["h"], "yes"),
    0x53: ("killAllEnemy", [], "yes"),
    0x54: ("stayEndChild", [], "yes"),
    0x55: ("moveChild", ["n"], "yes"),
    0x56: ("clearItem", ["item"], "yes"),
    0x57: ("credit", [], "yes"),
    0x58: ("recoverParty", [], "yes"),
    0x59: ("lockInput", [], "yes"),
    0x5A: ("unlockInput", [], "yes"),
    0x5B: ("movePlayerNoFade", ["n"], "yes"),
    0x5C: ("moveChildSummonLocate", [], "yes"),
    0x5D: ("sleepChildAI", [], "yes"),
    0x5E: ("wakeupChildAI", [], "yes"),
}

# Conditions have no debug prints, so every name here is ours, from reading each one's run
# function (vtable +0xC; method in docs/game/scripts.md). Story is (line, chapter, section, step);
# line 0 is the main story. "after" = further on. "player" = the master's entity, "child" =
# the following Spectrobe's entity. "zone" = a StageServer zone index (vtable +0x138 test).
# Names ending in "?" are guesses; "?" in the last column = meaning not known.
CONDITIONS = {
    0x00: ("true", [], "yes"),
    0x01: ("false", [], "yes"),
    0x02: ("not", ["cond"], "yes"),
    0x03: ("and", ["cond", "cond"], "yes"),
    0x04: ("or", ["cond", "cond"], "yes"),
    0x05: ("scriptExited", ["event"], "likely"),
    0x06: ("story==", ["n", "n", "n", "n"], "likely"),
    0x07: ("story>", ["n", "n", "n", "n"], "likely"),
    0x08: ("story<", ["n", "n", "n", "n"], "likely"),
    0x09: ("story>=", ["n", "n", "n", "n"], "likely"),
    0x0A: ("story<=", ["n", "n", "n", "n"], "likely"),
    0x0B: ("chapter==", ["n", "n"], "likely"),
    0x0C: ("chapter>", ["n", "n"], "likely"),
    0x0D: ("chapter<", ["n", "n"], "likely"),
    0x0E: ("chapter>=", ["n", "n"], "likely"),
    0x0F: ("chapter<=", ["n", "n"], "likely"),
    0x10: ("section==", ["n", "n", "n"], "likely"),
    0x11: ("section>", ["n", "n", "n"], "likely"),
    0x12: ("section<", ["n", "n", "n"], "likely"),
    0x13: ("section>=", ["n", "n", "n"], "likely"),
    0x14: ("section<=", ["n", "n", "n"], "likely"),
    0x15: ("storyChanged", ["n"], "likely"),
    0x16: ("atExit", ["n"], "likely"),
    0x17: ("talkHeard", ["n"], "likely"),
    0x18: ("talkEnded", ["h", "n"], "likely"),
    0x19: ("talkedTo", ["h"], "yes"),
    0x1A: ("gimmickChangedTo", ["n", "n"], "likely"),
    0x1B: ("playerEntered", ["n"], "likely"),
    0x1C: ("playerLeft", ["n"], "likely"),
    0x1D: ("playerIn", ["n"], "likely"),
    0x1E: ("scriptIdle", [], "yes"),
    0x1F: ("false1F", ["n"], "yes"),
    0x20: ("actorAsleep", ["h"], "yes"),
    0x21: ("false21", ["n"], "yes"),
    0x22: ("childLine==", ["n"], "likely"),
    0x23: ("childElement==", ["n"], "likely"),
    0x24: ("childByte7==", ["n"], "likely"),
    0x25: ("false25", [], "yes"),
    0x26: ("false26", [], "yes"),
    0x27: ("treasureDug", ["n"], "likely"),
    0x28: ("gimmickLinkRose", ["n"], "likely"),
    0x29: ("gimmickLinkedToRose", ["n", "n"], "likely"),
    0x2A: ("gimmickLinked", ["n"], "likely"),
    0x2B: ("gimmickLinkedTo", ["n", "n"], "likely"),
    0x2C: ("playerInteracting", ["n"], "likely"),
    0x2D: ("keyEnabled", ["n"], "likely"),
    0x2E: ("false2E", [], "yes"),
    0x2F: ("enemyDead", ["h"], "likely"),
    0x30: ("enemyHpEmpty", ["h"], "likely"),
    0x31: ("enemyAction1A", ["h"], "likely"),
    0x32: ("childAdventureEnded", [], "likely"),
    0x33: ("childAdventure", [], "likely"),
    0x34: ("pointerMarked", ["n"], "likely"),
    0x35: ("childEntered", ["n"], "likely"),
    0x36: ("childLeft", ["n"], "likely"),
    0x37: ("childIn", ["n"], "likely"),
    0x38: ("gimmickState==", ["n", "n"], "likely"),
    0x39: ("gimmickLinkFell", ["n"], "likely"),
    0x3A: ("enteredAt", ["n"], "likely"),
    0x3B: ("master==", ["n"], "likely"),
    0x3C: ("mode14On", [], "likely"),
    0x3D: ("mode19On", [], "likely"),
    0x3E: ("enemyFartherThan", ["h", "n"], "likely"),
    0x3F: ("enemyNearerThan", ["h", "n"], "likely"),
    0x40: ("childAtSpot", ["n"], "yes"),
    0x41: ("enemyActive", ["h"], "likely"),
    0x42: ("eventEnabled", ["event"], "likely"),
    0x43: ("enemyCount==", ["n"], "likely"),
    0x44: ("enemyCount<", ["n"], "likely"),
    0x45: ("enemyCount>", ["n"], "likely"),
    0x46: ("mode1AOn", [], "likely"),
    0x47: ("planetOpen", ["n"], "likely"),
    0x48: ("lonely", [], "likely"),
    0x49: ("tipsClosed", ["n"], "likely"),
    0x4A: ("itemCount==", ["item", "n"], "likely"),
    0x4B: ("itemCount>", ["item", "n"], "likely"),
    0x4C: ("itemCount<", ["item", "n"], "likely"),
    0x4D: ("childOut", [], "likely"),
    0x4E: ("battleSpectrobeOut", [], "likely"),
    0x4F: ("false4F", [], "yes"),
    0x50: ("itemCountRose", ["item"], "likely"),
    0x51: ("playerAttacked", [], "likely"),
    0x52: ("goCommand", [], "likely"),
    0x53: ("goLockOnCommand", [], "likely"),
    0x54: ("false54", [], "yes"),
    0x55: ("false55", [], "yes"),
    0x56: ("false56", [], "yes"),
    0x57: ("itemDialogClosed", ["item"], "likely"),
    0x58: ("mode18On", [], "likely"),
    0x59: ("mode1BOn", [], "likely"),
    0x5A: ("itemGivable", ["n"], "likely"),
    0x5B: ("meetEnabled", ["n"], "likely"),
    0x5C: ("dsConnectOk", [], "likely"),
    0x5D: ("dsConnectFailed", [], "likely"),
    0x5E: ("playerRiding", [], "likely"),
    0x5F: ("hasSpectrobe", ["n", "n"], "yes"),
    0x60: ("cozmolinkFull0", [], "likely"),
    0x61: ("cozmolinkFull1", [], "likely"),
    0x62: ("goComboCommand", [], "likely"),
    0x63: ("cozmolinkChanged0", [], "likely"),
    0x64: ("cozmolinkChanged1", [], "likely"),
    0x65: ("challengeQuit", [], "likely"),
    0x66: ("inBattle", [], "likely"),
}


class Script:
    """A parsed script: names {id: text}, sections as lists, ok = parsed exactly to the end.

    length_word: the word after the names = how many words of code follow it (A to events).
    has_length_word: False for the 34 files an older compiler wrote without it (docs/game/scripts.md,
    "Files without the length word"). The game always reads that word, so it would misread
    them; no script or game code loads them. length_word is None for those.
    """

    def __init__(self, data):
        h = struct.unpack(">7I", data[:28])
        self.header = h
        p, self.names = 28, {}
        for _ in range(h[0]):
            fid, n = struct.unpack(">II", data[p:p + 8])
            self.names[fid] = data[p + 8:p + 8 + n].decode("latin-1")
            p += 8 + n
        n = (len(data) - p) // 4
        words = struct.unpack(f">{n}i", data[p:p + n * 4])
        # Read it the game's way first. It fits only if it ends exactly and used as many words as
        # the length word says; otherwise try it without the word (a misread can end exactly by
        # chance, so the length check matters: 21 such files read as nonsense before).
        error = None
        try:
            self._sections(h, p, words, 1)
            if self.ok and self.length_word == self.used:
                return
        except ValueError as e:
            error = e
        first = dict(self.__dict__)
        try:
            self._sections(h, p, words, 0)
            if self.ok:
                return
        except ValueError:
            pass
        if error:
            raise error
        self.__dict__.clear()
        self.__dict__.update(first)

    def copy(self):
        """A Script of its own with the same contents: editing one leaves the other alone. Much quicker than parsing."""
        s = object.__new__(Script)
        s.__dict__.update(self.__dict__)            # the numbers, tuples and texts can be shared, the lists not
        s.names, s.cmd_offsets = dict(self.names), list(self.cmd_offsets)
        s.A, s.B, s.events = list(self.A), list(self.B), list(self.events)
        s.conds = [(op, args[:]) for op, args in self.conds]
        s.cmds = [(op, args[:]) for op, args in self.cmds]
        s.blocks = [block[:] for block in self.blocks]
        return s

    def to_bytes(self):
        """The file again, from the (possibly edited) lists: header counts and the length word are
        recounted, so entries may be added. Unedited, it gives back the original bytes."""
        code = [w for pair in self.A + self.B for w in pair]
        for op, args in self.conds + self.cmds:
            code += [op] + list(args)
        for block in self.blocks:
            code += [len(block)] + list(block)
        code += [w for ev in self.events for w in ev]
        if self.has_length_word:
            code = [len(code)] + code
        code += list(self.rest)
        counts = (len(self.names), len(self.A), len(self.B), len(self.conds), len(self.cmds),
                  len(self.blocks), len(self.events))
        out = struct.pack(">7I", *counts)
        for fid, text in self.names.items():
            raw = text.encode("latin-1")
            out += struct.pack(">II", fid, len(raw)) + raw
        return out + struct.pack(f">{len(code)}i", *code)

    def _sections(self, h, p, words, i):
        """Parse the sections from words[i:] (i = 1: words[0] is the length word; i = 0: none)."""
        self.has_length_word = i == 1
        self.length_word = words[0] if i else None
        start = i

        def take(k):
            nonlocal i
            if i + k > len(words):
                raise ValueError(f"ran out of data at word {i}")
            out = list(words[i:i + k])
            i += k
            return out

        def op_list(count, table, where=None):
            out = []
            for _ in range(count):
                if where is not None:
                    where.append(p + 4 * i)   # byte offset of the opcode word
                op = take(1)[0]
                if op not in table:
                    raise ValueError(f"unknown opcode {op:#x} at word {i - 1}")
                out.append((op, take(len(table[op][1]))))
            return out

        self.A = [tuple(take(2)) for _ in range(h[1])]
        self.B = [tuple(take(2)) for _ in range(h[2])]
        self.conds = op_list(h[3], CONDITIONS)
        self.cmd_offsets = []   # byte offset of each command's opcode; arg k is at +4 + 4 * k
        self.cmds = op_list(h[4], COMMANDS, self.cmd_offsets)
        self.blocks = [take(take(1)[0]) for _ in range(h[5])]
        self.events = [tuple(take(3)) for _ in range(h[6])]
        self.used = i - start   # words of code read (A to events)
        self.rest = words[i:]
        self.ok = not any(self.rest)

    # ---- editing: add events and commands, then to_bytes() (doneflags.py) ----

    def add_name(self, text):
        """A new event id named text (the next free id); returns the id."""
        fid = max(self.names, default=-1) + 1
        self.names[fid] = text
        return fid

    def add_cond(self, name, *args):
        """Append condition `name(args)` (e.g. "treasureDug", 5); returns its index."""
        return _add(self.conds, _opcode(CONDITIONS, name, args), args, LINKED_CONDITIONS)

    def add_cmd(self, name, *args):
        """Append command `name(args)` (e.g. "enableKey", 1); returns its index."""
        return _add(self.cmds, _opcode(COMMANDS, name, args), args, LINKED_COMMANDS)

    def add_event(self, name, cond, cmds):
        """A new event `name`: when condition index cond holds, run command indexes cmds."""
        self.blocks.append(list(cmds))
        self.events.append((self.add_name(name), cond, len(self.blocks) - 1))


@functools.cache
def _parsed(name):
    return Script(game_file(f"SCRIPT/{name}"))


def game_script(name):
    """The game's own script of this name (never a build's changed one), as a Script the caller may edit: the
    file is parsed once per run, and each call gets a copy."""
    return _parsed(name).copy()


@functools.cache
def script_names():
    """The names of the files in the game's SCRIPT folder that can be scripts (no ending), sorted."""
    return tuple(sorted(p.name for p in (GAME / "SCRIPT").iterdir() if not p.suffix))


# The game's loader keeps one entry per event id for each of these (the first; docs/game/scripts.md, "One
# entry per event"): a second one is never linked to its event, so the command does nothing and
# eventEnabled reads false. So one entry is shared, as in every original script.
LINKED_COMMANDS = {0x01, 0x02}      # enableEvent, disableEvent
LINKED_CONDITIONS = {0x42}          # eventEnabled


def _add(entries, op, args, linked):
    """The index of a new entry (op, args), or of the same one already there if op is in linked."""
    entry = (op, list(args))
    if op in linked and entry in entries:
        return entries.index(entry)
    entries.append(entry)
    return len(entries) - 1


def _opcode(table, name, args):
    found = [op for op, (n, kinds, _) in table.items() if n == name]
    if len(found) != 1 or len(table[found[0]][1]) != len(args):
        raise ValueError(f"{name}{tuple(args)}: not one opcode with {len(args)} args")
    return found[0]


def arg_text(kind, v, s, names):
    if kind == "item" and v in names.get("item", {}):
        return f"{v} {names['item'][v]}"
    if kind == "creature" and v in names.get("creature", {}):
        return f"{v} {names['creature'][v]}"
    if kind == "event" and v in s.names:
        return f"{v} {s.names[v]}"
    if kind in ("slot", "stand"):
        return f"{kind} {v}"
    return str(v)


def cond_text(s, ix, names, depth=0):
    if not 0 <= ix < len(s.conds) or depth > 20:
        return f"C?{ix}"
    op, args = s.conds[ix]
    name, kinds, _ = CONDITIONS[op]
    if name in ("and", "or"):
        return f"({cond_text(s, args[0], names, depth + 1)} {name} {cond_text(s, args[1], names, depth + 1)})"
    if name == "not":
        return f"not {cond_text(s, args[0], names, depth + 1)}"
    if name.startswith(("story", "chapter", "section")) and name[-1] in "=<>":
        field, cmp = name.rstrip("=<>"), name[len(name.rstrip("=<>")):]
        return f"{field}({args[0]}) {cmp} {'.'.join(map(str, args[1:]))}"
    return f"{name}({', '.join(arg_text(k, v, s, names) for k, v in zip(kinds, args))})"


def block_lines(s, bx, names, indent, depth=0):
    if bx < 0:
        return []
    if not bx < len(s.blocks) or depth > 20:
        return [f"{indent}<block {bx}?>"]
    out = []
    for cx in s.blocks[bx]:
        if not 0 <= cx < len(s.cmds):
            out.append(f"{indent}<command {cx}?>")
            continue
        op, args = s.cmds[cx]
        name, kinds, _ = COMMANDS[op]
        if op == 0:
            out.append(f"{indent}if {cond_text(s, args[0], names)}:")
            out += block_lines(s, args[1], names, indent + "    ", depth + 1) or [indent + "    (nothing)"]
            if args[2] >= 0:
                out.append(f"{indent}else:")
                out += block_lines(s, args[2], names, indent + "    ", depth + 1) or [indent + "    (nothing)"]
        else:
            out.append(f"{indent}{name}({', '.join(arg_text(k, v, s, names) for k, v in zip(kinds, args))})")
    return out


def script_lines(s, names=None):
    """Readable lines for a parsed Script. names: {"item": {row: name}, "creature": {row: name}}."""
    names = names or {}
    out = [f"## events ({len(s.events)}): when <condition>, run the lines below it"]
    for ev, cx, bx in s.events:
        out.append(f"event {ev} {s.names.get(ev, '?')}: when {cond_text(s, cx, names)}")
        out += block_lines(s, bx, names, "    ") or ["    (nothing)"]
    if s.A or s.B:
        out.append(f"## section A {s.A}  section B {s.B}  (A (0, n) = n enemy handles)")
    return out
