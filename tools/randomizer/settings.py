"""Settings files: a player's options as a small YAML file shaped like Archipelago's.

What it does:
  Writes and reads the options of options.py as a .yaml file:
      name: Player
      game: Spectrobes Origins
      Spectrobes Origins:
        area_enemies: false     # each area's field fights use other enemy families ...
  The window (window.py) remembers its last settings in one (output/settings.yaml), and
  randomize.py builds from one with --settings FILE (--save-settings FILE writes one).

How to run (from the project folder):
  python tools/randomizer/settings.py FILE.yaml   check a file and print the options it gives
  python tools/randomizer/settings.py --template FILE.yaml   write one with every default

Notes:
  Reads only this simple shape (standard library has no YAML reader): "key: value" lines, the
  game's options indented under its name, # comments, true/false, whole numbers, text, a choice
  option's value (e.g. starters: original) and null/~/empty for "not set".
  Weights, by Archipelago's rules: area_enemies: {true: 50, false: 50}, the same as lines
  indented under the option, a list [true, false] (equal chances) and random. Such an option
  becomes an options.Weighted, and the build rolls it from its seed (options.roll).
  A picks option (shiny_colours) takes all, none or names: [Leo, Ryza]; there a list means these names, not chances.
  starters: random still means random adults. The seed itself can't have weights.
  Archipelago's own options (ONLY_ARCHIPELAGO) and other games' sections are skipped.
  Unknown option names, bad weights and triggers stop with a message naming the line.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import argparse
import re

from randomizer import options

GAME_NAME = "Spectrobes Origins"   # Archipelago's game name; the options sit under it
# Archipelago's own options: they change nothing in a build, so they are skipped, whatever they hold
# (every game's: Options.py, PerGameCommonOptions; the ones the window has are in options.py, group "multiworld")
ONLY_ARCHIPELAGO = {"local_items", "non_local_items", "start_inventory", "start_inventory_from_pool", "start_hints",
                    "start_location_hints", "exclude_locations", "priority_locations", "item_links", "plando_items"}
NAME_LENGTH = 16                   # Archipelago cuts longer player names off
RULES = {"triggers", "linked_options"}  # Archipelago's "if this is rolled, also set that": would change options, so they stop


class SettingsError(ValueError):
    pass


def _scalar(text):
    """A YAML scalar: true/false, a whole number, null/~/empty, or text (quotes taken off)."""
    t = text.strip()
    if t in ("", "~", "null", "Null", "NULL"):
        return None
    if t.lower() in ("true", "false"):
        return t.lower() == "true"
    if t[:1] in "'\"" and t[-1:] == t[:1] and len(t) > 1:
        return t[1:-1].replace("''", "'") if t[0] == "'" else re.sub(r'\\(["\\])', r"\1", t[1:-1])
    try:
        return int(t)
    except ValueError:
        return t


def _strip_comment(line):
    """The line without a # comment (a # inside quotes stays)."""
    quote = None
    for i, ch in enumerate(line):
        if ch in "'\"":
            quote = None if quote == ch else (quote or ch)
        elif ch == "#" and quote is None and (i == 0 or line[i - 1] in " \t"):
            return line[:i]
    return line


def _outside_quotes(text):
    """(position, character) of everything outside quotes. A quote opens only where a value starts, so don't is fine."""
    quote, before = None, ""
    for i, ch in enumerate(text):
        if quote:
            quote = None if ch == quote else quote
        elif ch in "'\"" and before in ("", ",", ":", "{", "["):
            quote = ch
        else:
            yield i, ch
        before = ch if ch.strip() else before


def _key_value(text):
    """("key", "value") of "key: value", both still text; None if there's no colon. 67:0: 5 is 67:0 with 5."""
    colons = [i for i, ch in _outside_quotes(text) if ch == ":"]
    if not colons:
        return None
    at = next((i for i in colons if text[i + 1:i + 2].strip() == ""), colons[0])
    return text[:at].strip(), text[at + 1:].strip()


def _is_list_item(line):
    return line == "-" or line.startswith("- ")


def _several(items, fail):
    """("weights", [(value, weight text)]) or ("list", [value]) from ["true: 50", ...] or ["- true", ...]."""
    if items and all(map(_is_list_item, items)):
        return "list", [_scalar(i[1:]) for i in items]
    pairs = [_key_value(i) for i in items]
    if None in pairs or any(map(_is_list_item, items)) or any(v[:1] in ("{", "[") for _, v in pairs):
        fail("expected 'value: weight' (such as true: 50) for each value")
    return "weights", [(_scalar(k), _scalar(v)) for k, v in pairs]


def _value(inline, body, fail):
    """What an entry holds: ("one", value), or several values from {a: 1, b: 2}, [a, b] or the indented lines under it."""
    if inline[:1] in ("{", "["):
        if inline[-1] != {"{": "}", "[": "]"}[inline[0]] or body:
            fail(f"{inline!r} must open and close on one line; or put each 'value: weight' on its own line below")
        inside = inline[1:-1]
        commas = [i for i, ch in _outside_quotes(inside) if ch == ","]
        parts = [inside[i + 1:j].strip() for i, j in zip([-1] + commas, commas + [len(inside)])]
        parts = parts[:-1] if parts[-1] == "" else parts      # a comma after the last one is fine
        return _several(parts if inline[0] == "{" else [f"- {p}" for p in parts], fail) if parts else ("weights" if inline[0] == "{" else "list", [])
    if not body:
        return "one", _scalar(inline)
    if inline:
        fail(f"it has the value {inline}, so nothing can be indented under it")
    if len({indent for indent, _ in body}) > 1:
        fail("the 'value: weight' lines under it must all be indented the same")
    return _several([line for _, line in body], fail)


def _sections(text, source):
    """[[line number, indent, key, value text, [(indent, line) under it]]]: the file's own entries, and those of our
    game's section (indent > 0). What is under another game's section, or requires, isn't looked at."""
    out, section, level, last = [], None, None, None
    for n, raw in enumerate(text.splitlines(), 1):
        line = _strip_comment(raw).rstrip()
        if not line.strip() or line.strip() == "---":
            continue
        indent, line = len(line) - len(line.lstrip(" ")), line.strip()
        if "\t" in raw[:indent + 1]:
            raise SettingsError(f"{source} line {n}: use spaces, not tabs, to indent")
        in_ours = section == GAME_NAME
        under = _is_list_item(line) or indent > (level or 0) if in_ours and level is not None else \
            _is_list_item(line) or indent > 0 and not in_ours
        if under:
            if last is None:
                raise SettingsError(f"{source} line {n}: indented line outside a block")
            last[4].append((indent, line))
            continue
        pair = _key_value(line)
        if pair is None:
            raise SettingsError(f"{source} line {n}: expected 'name: value', got {line!r}")
        if indent == 0:
            section, level = str(_scalar(pair[0])), None
        elif level is None:
            level = indent
        elif indent != level:
            raise SettingsError(f"{source} line {n}: indent every option the same as the first one")
        last = [n, indent, str(_scalar(pair[0])), pair[1], []]
        out.append(last)
    return out


def parse(text, source="settings"):
    """{"name", "game", "options": {option: value or options.Weighted}, "skipped": [Archipelago's own options]}
    from a settings file's text."""
    top, game_opts, skipped, seen = {}, {}, [], set()
    for n, indent, key, inline, body in _sections(text, source):
        def fail(why):
            raise SettingsError(f"{source} line {n}: {key}: {why}")
        if key in RULES:
            fail("Archipelago's triggers and linked options aren't supported here; take them out or use weights")
        if indent == 0:
            if key == GAME_NAME and (inline or body) and _value(inline, body, fail) not in (("one", None), ("weights", [])):
                fail("put each option on its own line under it, indented")
            if key in ("name", "game"):
                top[key] = _value(inline, body, fail)
            continue
        if key in options.REMOVED or key in ONLY_ARCHIPELAGO:
            skipped += [key] if key in ONLY_ARCHIPELAGO else []
            continue
        if key in seen:
            fail("this option is in the file twice")
        seen.add(key)
        try:
            options.known(key)
            kind, found = _value(inline, body, fail)
            if options.BY_NAME[key].kind == "picks" and kind == "weights" and found:
                fail("this one can't have weights; give all, none or names, such as [Leo, Ryza]")
            if kind == "one" or options.BY_NAME[key].kind == "picks" and kind == "list":
                game_opts[key] = options.file_value(key, found)
            elif kind == "list":        # equal chances; one that is there twice counts twice
                if not found:
                    fail("the list is empty")
                game_opts[key] = options.weighted(key, [(v, found.count(v)) for v in dict.fromkeys(found)])
            elif found:                 # {} is "not given" to Archipelago: the default
                game_opts[key] = options.weighted(key, found)
        except SettingsError:
            raise
        except ValueError as e:
            raise SettingsError(f"{source} line {n}: {e}") from None
    kind, game = top.get("game", ("one", GAME_NAME))
    if kind == "one" and game != GAME_NAME:
        raise SettingsError(f"{source}: game is {game!r}, not {GAME_NAME!r}")
    if kind != "one" and GAME_NAME not in [g[0] if kind == "weights" else g for g in game if kind == "list" or g[1] not in (0, "0")]:
        raise SettingsError(f"{source}: {GAME_NAME!r} is not one of its games")
    kind, name = top.get("name", ("one", None))
    return {"name": name if kind == "one" else None, "game": GAME_NAME, "options": game_opts, "skipped": skipped}


def read(path):
    """The options a settings file gives ({option: value}); stops with a plain message on a mistake."""
    path = Path(path)
    if not path.exists():
        raise SystemExit(f"No settings file at {path}")
    try:
        return parse(path.read_text(encoding="utf-8"), path.name)["options"]
    except SettingsError as e:
        raise SystemExit(str(e)) from None


def _yaml_value(v):
    if isinstance(v, options.Weighted):
        if len(v.pairs) == 1:       # a random word on its own
            return _yaml_value(v.pairs[0][0])
        return "{" + ", ".join(f"{_yaml_value(value)}: {weight}" for value, weight in v.pairs) + "}"
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    t = str(v)
    plain = t and t.strip() == t and not any(c in t for c in ":#'\"{}[],&*!|>%@`") \
        and _scalar(t) == t
    return t if plain else '"' + t.replace("\\", "\\\\").replace('"', '\\"') + '"'


def dumps(opts, name="Player"):
    """Settings-file text for these options: every option of options.py, in its order, each with
    its help as a comment; values not given are the defaults."""
    lines = ["# Spectrobes: Origins randomizer settings (tools/randomizer/settings.py).",
             "# Archipelago-style: change a value after its colon. Same seed + same settings = same game.",
             "# To let the seed choose, give weights, e.g. {true: 50, false: 50}, or random (docs/randomizer/settings-window.md).",
             "name: '" + str(name).replace("'", "''") + "'", f"game: {GAME_NAME}", f"{GAME_NAME}:"]
    opts, group = options.with_one_of(opts), None
    for o in options.OPTIONS:
        if o.group != group:
            group = o.group
            lines.append({"game": "  # -- game options --",
                          "checks": "  # -- which places are checks (used once the item fill is in the build) --",
                          "multiworld": "  # -- Archipelago --",
                          "test": "  # -- test aids --"}[group])
        value = opts.get(o.name, o.default)
        choices = f" (all, none, or any of: {', '.join(o.values)})" if o.kind == "picks" else f" (one of: {', '.join(o.values)})" if o.choices else f" ({o.low} to {o.high})" if o.kind == "range" else ""
        said = f"[{value}]" if o.kind == "picks" and "," in value else _yaml_value(value)
        lines.append(f"  {o.name}: {said}".ljust(32) + f"  # {o.help}{choices}")
    return "\n".join(lines) + "\n"


def name_problem(name):
    """Why Archipelago (its Generate.py, handle_name) would refuse or change this player name, or None. It fills in
    {number}, {NUMBER}, {player} and {PLAYER}: two copies of a file then get different names."""
    if name == "Archipelago":
        return "it is the name of the server itself"
    if len(name) > NAME_LENGTH:
        return f"it is longer than {NAME_LENGTH} characters"
    if re.search("[{}]", re.sub(r"\{(number|player)\}", "", name, flags=re.IGNORECASE)):
        return "{ and } are only for {number} and {player}, which Archipelago replaces with a number"
    return None


def write(path, opts, name="Player"):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps(opts, name), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\nDetails")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--template", action="store_true", help="write FILE with every option at its default")
    a = ap.parse_args()
    if a.template:
        write(a.file, options.defaults(used_only=False))
        print(f"Wrote {a.file}")
    else:
        for k, v in options.resolve(from_file=read(a.file)).items():
            print(f"{k:16} {v}")
