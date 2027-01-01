"""The options, made from the randomizer's own list (options.py there, stored in data/facts.json).

Same names and values as the randomizer's settings files, so one file works in both. One value has
another name here: Archipelago usually reads "random" as "pick any value", so the starting pair's
"random" is called "random_adults" (RENAMED). Writing "random" for it still means random adults.
Only here: death_link, Archipelago's own option. The client reads it; it changes nothing in the build.
"""
from dataclasses import make_dataclass

from Options import Choice, DeathLink, OptionGroup, OptionSet, PerGameCommonOptions, Range, Toggle

from .data_files import FACTS

RENAMED = {"starters": {"random": "random_adults"}}     # option: {the randomizer's value: ours}


class RenamedChoice(Choice):
    """A choice that also knows the randomizer's own names for its values."""
    renamed = {}

    @classmethod
    def from_text(cls, text):
        return super().from_text(cls.renamed.get(text.lower(), text))


GROUPS = {"game": "Game", "checks": "Checks"}


def option_class(o):
    """An Archipelago option class for one entry of the randomizer's list."""
    body = {"__doc__": o["help"], "__module__": __name__, "display_name": o["label"]}
    name = "".join(part.capitalize() for part in o["name"].split("_"))
    if o["kind"] == "bool":
        return type(name, (Toggle,), {**body, "default": int(o["default"])})
    if o["kind"] == "range":
        return type(name, (Range,), {**body, "default": o["default"], "range_start": o["low"], "range_end": o["high"]})
    if o["kind"] == "picks":            # all, none or a list of names
        body["__doc__"] += "\nall, none, or a list of names, such as [" + ", ".join(v for v, _ in o["choices"][:2]) + "]"
        return type(name, (OptionSet,), {**body, "default": frozenset(o["default"].split(", ")), "valid_keys": ["all", "none", *(v for v, _ in o["choices"])]})
    if o["kind"] != "choice":
        raise ValueError(f"option {o['name']}: no Archipelago option for kind {o['kind']}")
    renamed = RENAMED.get(o["name"], {})
    values = [renamed.get(v, v) for v, _label in o["choices"]]
    body["__doc__"] += "\n" + "\n".join(f"{v}: {label}" for v, (_, label) in zip(values, o["choices"]))
    body.update({f"option_{v}": i for i, v in enumerate(values)})
    return type(name, (RenamedChoice,), {**body, "renamed": renamed, "default": values.index(renamed.get(o["default"], o["default"]))})


class TrapPercentage(Range):
    """How many of the filler items (Orange and Pink Minerals, and what fills the empty checks) become traps, in percent.
    With the usual options 25 makes about 26 traps; with fossil_spots and mineral_spots on there are far more, and 25 makes over 400, so choose 1 or 2.
    The traps are Ambush (a Krawl fight), Slow, Freeze, Poison and Return (back to the area's entrance), equally often.
    They strike in every fight, bosses too (Return: not there), and poison can kill."""
    display_name = "Trap Percentage"
    range_start, range_end, default = 0, 100, 0


class TrapLink(Toggle):
    """When a trap strikes you, everyone else who has trap link on gets one like it, and the other way round."""
    display_name = "Trap Link"


MULTIWORLD = {"trap_percentage": TrapPercentage, "trap_link": TrapLink, "death_link": DeathLink}    # not the randomizer's
CLASSES = {o["name"]: option_class(o) for o in FACTS["options"]}
SpectrobesOriginsOptions = make_dataclass("SpectrobesOriginsOptions", [*CLASSES.items(), *MULTIWORLD.items()], bases=(PerGameCommonOptions,))
OPTION_GROUPS = [OptionGroup(title, [CLASSES[o["name"]] for o in FACTS["options"] if o["group"] == group])
                 for group, title in GROUPS.items()] + [OptionGroup("Multiworld", list(MULTIWORLD.values()))]


def randomizer_values(options):
    """{option name: value} as the randomizer writes them (True/False, a number, or the value's name)."""
    out = {}
    for o in FACTS["options"]:
        value = getattr(options, o["name"])
        if o["kind"] == "bool":
            out[o["name"]] = bool(value)
        elif o["kind"] == "range":
            out[o["name"]] = value.value
        elif o["kind"] == "picks":      # one text, in the list's order: options.convert() there makes the same
            names = [v for v, _ in o["choices"]]
            on = names if "all" in value.value else [v for v in names if v in value.value]
            out[o["name"]] = "all" if len(on) == len(names) else ", ".join(on) or "none"
        else:
            back = {ours: theirs for theirs, ours in RENAMED.get(o["name"], {}).items()}
            out[o["name"]] = back.get(value.current_key, value.current_key)
    return out
