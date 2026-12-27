"""Archipelago seed: reads the build file our Archipelago world made, and checks that it fits this randomizer.

What it does:
  Archipelago's generator writes one .apspectrobes file per Spectrobes player (world.py,
  generate_output). It holds the randomizer's seed number, the options, the shuffled doors and what
  Archipelago placed at every check. randomize.py --ap-seed FILE builds the patch from it: the
  shuffles come from the seed as always, but the items go where Archipelago put them.
  The build stops with a plain message if the file doesn't fit: another world version, other
  options, item or location numbers, checks, doors, or another logic table.

How to run (from the project folder):
  python tools/randomizer/randomize.py --ap-seed FILE      build the patch
  python tools/randomizer/ap_seed.py FILE                  show what the file holds, no spoilers
  FILE: the player's .apspectrobes file, or Archipelago's whole output .zip if it has only one of them.

Notes:
  Items of other players become the "Archipelago Item" (ap_item.py), and their item box says whose
  they are (owner_boxes.py). This player's own items are in the game itself. What is left to the
  client: items found in other players' games, and starting items. Doc: docs/archipelago/archipelago-world.md.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import io
import json
import unicodedata
import zipfile

from live import ap_game
from live.ap_traps import TRAPS
from randomizer import ap_item, apworld, fill, ids, item_doors, logic, names, options, warp_layout

FORMAT = 1                          # world.py's BUILD_FORMAT
GAME = "Spectrobes Origins"
ENDING = ".apspectrobes"
# Test options that change what the checks give: they can't go with an Archipelago seed
OWN_PLACES = {"place", "rice_test", "deposit_test", "sparkle_test"}
# Characters the game's text files never use (so its font may lack them) -> what to write instead
PLAIN = str.maketrans({"_": " ", "[": "(", "{": "(", "]": ")", "}": ")", "\\": "/", "|": "/", "`": "'",
                       "~": "-", "^": "-", "=": "-", "@": "a", "$": "S", "#": "", "<": "(", ">": ")"})
NAME_MOST, ITEM_MOST = 16, 30       # letters of a name (Archipelago's own limit) and an item in the item box


def plain(text, most):
    """The text in letters the game has, at most this long."""
    text = unicodedata.normalize("NFKD", text).translate(PLAIN)
    text = " ".join("".join(c for c in text if " " <= c <= "~" or c.isspace()).split())
    return text if len(text) <= most else text[:most - 3].rstrip() + "..."


class TheirItem(str):
    """An item of another player. For the build it is the text "Archipelago Item", so every step that
    looks items up by name works as it is; printed into a line (f"{item}") it says what it really is.
    tier: how much it matters to its owner (logic.TIERS), None in a seed file from before files said so."""

    def __new__(cls, item, owner, tier=None):
        self = super().__new__(cls, ap_item.NAME)
        self.item, (self.slot, self.owner, self.game), self.tier = item, owner, tier
        if tier is None and self.game == GAME and item in TRAPS:
            self.tier = "trap"
        # what its item box is opened with (owner_boxes.py puts its own text in); None: no box. Without a tier, an item of
        # another game keeps its box, since nothing says what it is
        self.dialog = ap_item.ROW if self.tier is None and self.game != GAME or logic.shows_box(item, self.tier) else None
        return self

    def show_card(self):
        """It is at a gift or a Stone Marker (logic.always_card): a box for the lowest tier too."""
        if self.dialog is None and logic.shows_box(self.item, self.tier, always=True):
            self.dialog = ap_item.ROW

    def __format__(self, spec):
        return format(f"{self.item} (for {self.owner}, {self.game})", spec)

    @property
    def owner_text(self):
        return plain(self.owner, NAME_MOST) or f"Player {self.slot}"

    @property
    def item_text(self):
        return plain(self.item, ITEM_MOST) or "item"

    def box_text(self):
        """What follows "Obtained: " in the item box, on two lines."""
        return f"{self.owner_text}'s\n{self.item_text}"

    def line_texts(self):
        """How a giver's talk line can name it, best first (a line has little room)."""
        return [f"{self.owner_text}'s {self.item_text}", f"an item for {self.owner_text}", "an Archipelago Item"]


def stop(text):
    raise SystemExit(f"Archipelago seed: {names.readable(text)}")


def world_version():
    return json.loads((apworld.SOURCE / "archipelago.json").read_text(encoding="utf-8"))["world_version"]


def _seed_json(path):
    """The seed.json of a player's file, or of the only one in Archipelago's output zip."""
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            if "seed.json" in names:
                return json.loads(z.read("seed.json"))
            ours = [n for n in names if n.endswith(ENDING)]
            if len(ours) == 1:
                with zipfile.ZipFile(io.BytesIO(z.read(ours[0]))) as inner:
                    return json.loads(inner.read("seed.json"))
    except FileNotFoundError:
        stop(f"there is no file {path}")
    except (OSError, zipfile.BadZipFile, KeyError, ValueError):
        stop(f"{Path(path).name} can't be read: it is damaged, or not a file Archipelago made for this game")
    if ours:
        stop(f"{Path(path).name} has files for several Spectrobes players. Take yours out of it and use that one: "
             + ", ".join(ours))
    stop(f"{Path(path).name} has no {ENDING} file in it, so it is not a seed of {GAME} (or it was made with a "
         "world older than 0.2.0)")


def _doors(data, mode, early=None):
    """{door: the area behind it}, or None with the doors as they are. early: warp_layout.early_entry()."""
    if mode == "off":
        if data.get("doors"):
            stop("it has shuffled doors, but its options say the doors are not shuffled")
        return None
    doors = {(area, n): behind for area, n, behind in data.get("doors", ())}
    if set(doors) != set(warp_layout.VANILLA) or sorted(doors.values()) != sorted(warp_layout.VANILLA.values()):
        stop("its doors are not this randomizer's doors")
    if wrong := warp_layout.problems(doors, early):
        stop(f"the game can't be finished with its doors: {wrong[0]}")
    return {door: doors[door] for door in warp_layout.VANILLA}


def read(path):
    """The file as a dict, with "doors" as {door: area} or None and every check's "placed": the item's name or a
    TheirItem. Everything that can be checked without the game's tables is checked."""
    data = _seed_json(path)
    try:
        if data["format"] != FORMAT or data["game"] != GAME:
            stop(f"{Path(path).name} is for {data['game']}, format {data['format']}; "
                 f"this randomizer reads {GAME}, format {FORMAT}")
        if data["world_version"] != world_version():
            stop(f"it was made with version {data['world_version']} of our Archipelago world, and this randomizer "
                 f"goes with version {world_version()}. Use the randomizer version the world came with")
        offered = {o["name"] for o in apworld.option_facts()}
        if set(data["options"]) != offered:
            stop(f"its options are not this randomizer's: {', '.join(sorted(set(data['options']) ^ offered))}")
        for name, value in data["options"].items():
            if options.convert(name, value) != value:
                raise ValueError(f"{name}: {value!r}")
        for name, why in item_doors.settle(data["options"])[1].items():     # the world switches these off itself
            stop(f"its options don't go together: {name} is on, but {why}")
        data["mark"] = ap_game.build_mark(data["multiworld"], data["player"][0], data)     # before the doors change form
        data["doors"] = _doors(data, data["options"]["warp_shuffle"], warp_layout.early_entry(data["options"]))
        items, places = ids.item_name_to_id(), ids.location_name_to_id()
        me = data["player"][0]
        for c in data["checks"]:
            mine = c["owner"][0] == me
            if places.get(c["location"]) != c["location_id"] or mine and items.get(c["item"]) != c["item_id"]:
                stop(f"it has other item or location numbers than this randomizer: {c['item']} at {c['location']}")
            if c.setdefault("tier", "trap" if mine and c["item"] in TRAPS else None) not in (None, *logic.TIERS):
                raise ValueError(f"tier {c['tier']!r}")
            # a trap of our own is shown as an Archipelago Item too: the client makes it happen, not the game
            c["placed"] = c["item"] if mine and c["item"] not in TRAPS else TheirItem(c["item"], c["owner"], c["tier"])
        int(data["seed"]), len(data["start_items"]), int(data["items_elsewhere"]), data["table"], data["multiworld"]
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        stop(f"{Path(path).name} is damaged ({type(e).__name__}: {e})")
    return data


def build_options(data, given):
    """The options of the build: the seed's own, the door options the world doesn't offer switched off,
    and from `given` (flags and settings file) only what doesn't touch the seed."""
    clash = [n for n in given if n in options.BY_NAME
             and (options.BY_NAME[n].group in ("game", "checks") or n in OWN_PLACES)]
    if clash:
        stop("the seed file sets the options, so leave these out: "
             + ", ".join(options.BY_NAME[n].cli for n in clash))
    off = {name: False for name in apworld.LEFT_OUT - {"seed"}}
    return options.resolve({**given, **off, **data["options"], "seed": data["seed"]})


def alone(data):
    """True if every item of this player is in this player's own game, so the build can prove the seed beatable."""
    return not data["items_elsewhere"] and not data["start_items"]


def result(data, table, fill_opts):
    """What fill.fill() returns, from the file: Archipelago's placement on this build's logic table. Stops
    if the table is not the one Archipelago used."""
    placement = {c["location"]: c["placed"] for c in data["checks"]}
    checks = {l["name"] for l in table["locations"] if l["shuffled"]}
    if checks != set(placement):
        stop(f"it has other checks than this build, for example: {', '.join(sorted(checks ^ set(placement))[:3])}")
    if logic.fingerprint(table) != data["table"]:
        stop("this build's logic table is not the one Archipelago used, so the seed might not be beatable. "
             "The world and the randomizer must come from the same version")
    for l in table["locations"]:
        if logic.always_card(l) and isinstance(placement.get(l["name"]), TheirItem):
            placement[l["name"]].show_card()
    order, problems = fill.playthrough(table, placement)
    if problems and alone(data):
        stop(f"it can't be finished: {problems[0]}")
    return {"placement": placement, "spheres": order, "attempt": 0, "options": fill_opts,
            "tiers": {c["location"]: c["tier"] for c in data["checks"]}}


def summary(data):
    """What the player should know, as text lines."""
    me = data["player"][0]
    theirs = sum(c["owner"][0] != me for c in data["checks"])
    slot, name, _ = data["player"]
    out = [f"Archipelago multiworld {data['multiworld']}, player {slot}: {name}",
           f"{len(data['checks'])} checks, {theirs} of them hold items of other players"]
    if data["items_elsewhere"]:
        out.append(f"{data['items_elsewhere']} of your items are in other players' games")
    if data["start_items"]:
        out.append("You start with: " + ", ".join(data["start_items"]))
    if not alone(data):
        out.append("NOTE: only the Archipelago client brings those, so play this seed with it connected")
    if any(c["owner"][0] == me and c["item"] in TRAPS for c in data["checks"]):
        out.append("NOTE: only the client makes the traps happen")
    if theirs:
        out.append("NOTE: without the client the other players don't get the items you find for them")
    return out


def main():
    if {"-h", "--help"} & set(sys.argv[1:]) or len(sys.argv) != 2:
        print(__doc__)
        return
    data = read(sys.argv[1])
    print("\n".join(summary(data)))
    print(f"Randomizer seed {data['seed']}, world version {data['world_version']}")
    print("Options: " + ", ".join(f"{k}={v}" for k, v in data["options"].items()))


if __name__ == "__main__":
    main()
