"""The Archipelago world: turns the randomizer's logic table into regions, locations, items and rules.

logic_table.py, seed_plan.py, warp_layout.py, item_doors.py and names.py are the randomizer's own files, copied in when the .apworld is
built, so this world and the randomizer can't disagree about what is reachable.
Checks have two names: the randomizer's own (WII_SOUGEN KASEKI_03) in the logic table and the build file, and the
readable one (Sunny Grassland: fossil spot 3 (southwest)) everywhere Archipelago shows it. Their ID is the same.
"""
import json
import logging
import os
from collections import Counter
from functools import cache

from BaseClasses import Item, ItemClassification, Location, LocationProgressType, Region, Tutorial
from Fill import FillError, fill_restrictive, sweep_from_pool
from worlds.AutoWorld import WebWorld, World
from worlds.Files import APPlayerContainer

from . import logic_table as logic
from . import item_doors, warp_layout
from .data_files import FACTS, IDS, read
from .build_game import ENDING
from .names import Names
from .options import OPTION_GROUPS, SpectrobesOriginsOptions, randomizer_values
from .seed_plan import seed_facts

GAME = "Spectrobes Origins"
NAMES = Names(read("names.json"))
OWN_NAMES = {NAMES.location(name): name for name in IDS["locations"]}       # back from the readable name
BUILD_FORMAT = 1            # of the build file; ap_seed.py in the randomizer reads the same number
TRAPS = FACTS["traps"]["names"]
KEY_ATTEMPTS = 20           # how often stage_pre_fill tries to place the key items


class SpectrobesOriginsItem(Item):
    game = GAME


class SpectrobesOriginsLocation(Location):
    game = GAME


class SpectrobesOriginsBuildFile(APPlayerContainer):
    """One player's file for the randomizer (randomize.py --ap-seed FILE): a zip with Archipelago's own
    manifest (game, player name, server) and seed.json, everything needed to build the game patch."""
    game = GAME
    patch_file_ending = ENDING

    def __init__(self, *args, seed_data=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.seed_data = seed_data

    def write_contents(self, opened_zipfile):
        super().write_contents(opened_zipfile)
        opened_zipfile.writestr("seed.json", json.dumps(self.seed_data, indent=1))


class SpectrobesOriginsWeb(WebWorld):
    theme = "ocean"
    game_info_languages = ["en"]
    option_groups = OPTION_GROUPS
    tutorials = [Tutorial("Multiworld Setup Guide", "Making a multiworld with Spectrobes: Origins.",
                          "English", "setup_en.md", "setup/en", ["Spectrobes: Origins Randomizer"])]


def tier(item):
    """The tier Archipelago gave a placed item of any game, in the randomizer's words (logic.TIERS)."""
    return "needed" if item.advancement else "trap" if item.trap else "useful" if item.useful else "lowest"


@cache
def usual_table():
    """The table of the unchanged game with the usual options (for create_item before this seed's exists)."""
    return logic.build_table(FACTS["logic"])


class SpectrobesOriginsWorld(World):
    """
    Spectrobes: Origins is a Wii action game: Rallen and Jeena travel six planets, dig up fossils,
    raise the creatures inside them and fight the Krawl with them.
    """
    game = GAME
    web = SpectrobesOriginsWeb()
    options_dataclass = SpectrobesOriginsOptions
    options: SpectrobesOriginsOptions
    item_name_to_id = IDS["items"]
    location_name_to_id = {name: IDS["locations"][own] for name, own in OWN_NAMES.items()}
    origin_region_name = logic.ORIGIN
    table = None

    # ---- the seed ----

    def generate_early(self):
        """Pick the randomizer's seed number and build that seed's logic table."""
        self.game_seed = self.random.randrange(1_000_000_000)
        # a door option that can't work with the others is off, as in the randomizer: one odd setting must not stop the group
        self.values, off = item_doors.settle(randomizer_values(self.options))
        for name, why in off.items():
            option = getattr(self.options, name)
            option.value = 0                        # so the spoiler log says so too
            logging.warning(f"{GAME}, {self.player_name}: \"{option.display_name}\" ({name}) is off in this seed: {why}.")
        self.options.key_items_anywhere.value = int(self.values["key_items_anywhere"])  # off beside key_items_important
        facts = seed_facts(FACTS["logic"], FACTS["shuffle"], self.game_seed, self.values)
        self.table = logic.build_table(facts, {k: v for k, v in self.values.items() if k in logic.OPTIONS},
                                       self.game_seed)
        self.needed = logic.needed_names(self.table)
        self.entries = {l["name"]: l for l in self.table["locations"]}
        # {(area, exit number): the area behind it}, the layout the table was just built with
        self.doors = warp_layout.layout(self.game_seed, self.values["warp_shuffle"], warp_layout.early_entry(self.values))

    # ---- items ----

    def classification(self, name):
        if name in TRAPS:
            return ItemClassification.trap
        table = self.table or usual_table()
        tier = logic.item_tier(table, name, self.needed if self.table else None)
        if tier == "needed":
            if self.table and self.values["key_items_important"] and not logic.opens_way(name):    # the fossils: after the key items
                return ItemClassification.progression_deprioritized
            return ItemClassification.progression
        return ItemClassification.filler if tier == "lowest" else ItemClassification.useful

    def create_item(self, name):
        return SpectrobesOriginsItem(name, self.classification(name), self.item_name_to_id[name], self.player)

    def create_event(self, name):
        """An item with no ID: story steps, and what a kind of check that is off keeps giving."""
        return SpectrobesOriginsItem(name, self.classification(name), None, self.player)

    def get_filler_item_name(self):
        """For Archipelago, when it needs one more item: of the lowest tier (an empty slot of ours can also hold a Rice Ball)."""
        while self.classification(name := logic.random_filler(self.random)) != ItemClassification.filler:
            pass
        return name

    def create_items(self):
        # None = an empty slot, from a random dig spot or a log book check: any filler item (logic.FILLER_MIX)
        pool = self.table["pool"]
        names = [name or logic.random_filler(self.random) for name in pool]
        minerals = [i for i, name in enumerate(pool) if name is None or name in logic.MAKE_ROOM]    # traps may replace these
        for i in self.random.sample(minerals, round(len(minerals) * self.options.trap_percentage.value / 100)):
            names[i] = self.random.choice(TRAPS)
        items = [self.create_item(name) for name in names]
        # the logic asks for one Expansion Cube and three Battle Team Slots, so the other copies are only useful
        had = Counter()
        for i in items:
            count, base = logic.split_count(i.name)
            if i.advancement and base in logic.COPIES_NEEDED:
                if had[base] >= logic.COPIES_NEEDED[base]:
                    i.classification = ItemClassification.useful
                had[base] += count
        self.multiworld.itempool += items
        # few checks come before it: in someone else's game it would mean a long wait (key_items_important: place_keys does it)
        if self.values["area_locks"] and not self.values["key_items_important"]:
            self.multiworld.local_early_items[self.player][item_doors.EARLY_PASS] = 1

    # ---- regions, locations and rules ----

    def create_regions(self):
        regions = {name: Region(NAMES.area(name), self.player, self.multiworld) for name in self.table["regions"]}
        self.multiworld.regions += regions.values()
        used = Counter()
        for e in self.table["entrances"]:
            way = f"{NAMES.area(e['from'])} -> {NAMES.area(e['to'])}"
            used[way] += 1                      # two ways between the same areas: the later ones get a number
            regions[e["from"]].connect(regions[e["to"]], way + (f" ({used[way]})" if used[way] > 1 else ""), self.rule(e["rule"]))
        for l in self.table["locations"]:
            self.add_location(regions[l["region"]], l, None if l["shuffled"] else l["item"], check=l["shuffled"])
        for ev in self.table["events"]:
            self.add_location(regions[ev["region"]], ev, ev["item"])
        for door in warp_layout.changed(self.doors):    # the spoiler log's list of entrances
            self.multiworld.spoiler.set_entrance(f"{NAMES.area(door[0])} exit {door[1]}",
                                                 NAMES.area(self.doors[door]), "entrance", self.player)

    def add_location(self, region, entry, locked_item, check=False):
        """One location; with locked_item it is no check (no ID) and always holds that item."""
        address = None if locked_item else IDS["locations"][entry["name"]]
        shown = NAMES.location(entry["name"])
        if entry["name"] not in NAMES.locations:     # an event: "WII_HASI Story 1.4.0" -> "Dawn Bridge: Story 1.4.0"
            shown = shown.replace(f"{entry['region']} ", f"{region.name}: ", 1)
        location = SpectrobesOriginsLocation(self.player, shown, address, region)
        if rule := self.rule(entry["rule"]):
            location.access_rule = rule
        if locked_item:
            location.place_locked_item(self.create_event(locked_item))
        if check:
            self.keep_key_items_out(location, entry)
        region.locations.append(location)

    def keep_key_items_out(self, location, entry):
        """The two key item options, for one check. With key_items_important the important places are Archipelago's priority
        locations, and the others take no key item: none of ours, and nothing another player's game calls progression. All a
        rule can see of a foreign item is that tier; a deprioritized one is progression its own game calls minor."""
        if self.values["key_items_important"] and logic.is_important(entry):
            location.progress_type = LocationProgressType.PRIORITY
        elif self.values["key_items_important"]:
            location.item_rule = lambda item: (not logic.opens_way(item.name) if item.player == self.player
                                               else not item.advancement or item.deprioritized)
        elif not logic.may_hold(entry, logic.COSMOKEY, self.values):
            location.item_rule = lambda item: item.player != self.player or not logic.is_key(item.name)

    # ---- key_items_important: the key items go first ----

    def is_key_place(self, location):
        """May another player's key item go to this check of ours? Only asked when it is no priority location."""
        return (self.table is not None and location.address is not None and location.progress_type != LocationProgressType.EXCLUDED
                and logic.is_important(self.entries[OWN_NAMES[location.name]]))

    @classmethod
    def stage_pre_fill(cls, multiworld):
        """Place the key items of everyone with key_items_important before Archipelago's own fill, so other items can't take
        the few places they may go to: priority locations in any game, and the important places of any Spectrobes player."""
        ours = {w.player: w for w in multiworld.get_game_worlds(GAME)}
        asked = {n for n, w in ours.items() if w.values["key_items_important"]}
        keys = [i for i in multiworld.itempool if i.player in asked and logic.opens_way(i.name)]
        if not keys:
            return
        multiworld.itempool[:] = [i for i in multiworld.itempool if not (i.player in asked and logic.opens_way(i.name))]
        spots = [l for l in multiworld.get_unfilled_locations() if l.progress_type == LocationProgressType.PRIORITY
                 or l.player in ours and ours[l.player].is_key_place(l)]
        rest = multiworld.get_all_state()
        for _ in range(KEY_ATTEMPTS):
            left = cls.place_keys(multiworld, rest, keys, spots, asked)
            if not left:
                return
            for l in spots:
                if l.item:
                    l.item.location, l.item, l.locked = None, None, False
        who = ", ".join(multiworld.get_player_name(n) for n in sorted({i.player for i in left}))
        raise FillError(f"{GAME}: \"Key items in important places\" (key_items_important) is on for {who}, and the {len(keys)} key "
                        f"items don't fit in the {len(spots)} important places. Turn on Stone Markers as checks, turn off "
                        "locked doors, exclude fewer locations, or generate again.")

    @staticmethod
    def place_keys(multiworld, rest, keys, spots, asked):
        """One try; returns the key items that found no place. rest: the state with everything but the key items."""
        alone = multiworld.players == 1

        def place(items, state, where):
            """The items of the list that don't fit."""
            where = [l for l in where if not l.item]
            multiworld.random.shuffle(items)
            multiworld.random.shuffle(where)
            fill_restrictive(multiworld, state, where, items, single_player_placement=alone, lock=True, allow_partial=True,
                             name="Spectrobes key items")
            return items

        early = [i for i in keys if i.name == item_doors.EARLY_PASS]        # as local_early_items in create_items
        later = [i for i in keys if i.advancement and i.name != item_doors.EARLY_PASS]
        for item in early:
            later += place([item], multiworld.state, [l for l in spots if l.player == item.player])
        left = place(later, rest, spots)
        for player in sorted(asked):        # spare Expansion Cubes: not progression, so not for another player's priority locations
            left += place([i for i in keys if i.player == player and not i.advancement], rest, [l for l in spots if l.player == player])
        return left

    # ---- key_items_important: then what else goes to the priority locations ----

    @classmethod
    def asked_for_important(cls, multiworld):
        return any(w.values["key_items_important"] for w in multiworld.get_game_worlds(GAME))

    @classmethod
    def stage_fill_hook(cls, multiworld, progression, useful, filler, locations):
        """Archipelago's own fill of the priority locations, done here because its last step stops the whole generation when an
        item fits in none of those still free ("No more spots to place 1 items"): a fossil can be left when all that is free
        lies behind that fossil. Here such an item stays in the pool, and the normal fill puts it at any check.
        Otherwise the same steps in the same order, so the same seed gives the same game."""
        free = [l for l in locations if l.progress_type == LocationProgressType.PRIORITY]
        if not free or not cls.asked_for_important(multiworld):
            return
        for minor in (False, True):             # deprioritized items (our fossils) only get what the others leave free
            items = [i for i in progression if not i.location and i.deprioritized == minor]
            others = [i for i in progression if not i.location and i.deprioritized != minor]
            for one_each in (True, False):
                if free and items:
                    fill_restrictive(multiworld, sweep_from_pool(multiworld.state, others), free, items, swap=False,
                                     single_player_placement=multiworld.players == 1 and not multiworld.groups,
                                     allow_partial=True, one_item_per_player=one_each, name="Spectrobes priority")
        progression[:] = [i for i in progression if not i.location]
        for l in free:                          # or Archipelago would do its own priority fill after all
            l.progress_type = LocationProgressType.DEFAULT
        first = set(free)
        locations[:] = free + [l for l in locations if not l.item and l not in first]    # these first, as Archipelago does

    @classmethod
    def stage_post_fill(cls, multiworld):
        """Lock the priority locations, as Archipelago does after its own fill of them: progression balancing moves nothing there."""
        if cls.asked_for_important(multiworld):
            for l in multiworld.get_filled_locations():
                if l.progress_type == LocationProgressType.PRIORITY:
                    l.locked = True

    def set_rules(self):
        self.multiworld.completion_condition[self.player] = lambda state: state.has(logic.GOAL, self.player)

    def rule(self, rule):
        """The table's rule (None, a name, or ("all"/"any", rule, ...)) as an Archipelago rule."""
        player = self.player
        if rule is None:
            return None
        if isinstance(rule, str):
            for group, g in self.table["progressive"].items():
                if rule in g["names"]:          # the k-th item of a group = k copies found
                    count = g["names"].index(rule) + 1
                    return lambda state: state.has(group, player, count)
            return lambda state: state.has(rule, player)
        op, *parts = rule
        parts = [self.rule(p) for p in parts]
        if op == "all":
            return lambda state: all(p(state) for p in parts)
        if op == "any":
            return lambda state: any(p(state) for p in parts)
        raise ValueError(f"unknown rule {rule!r}")

    # ---- "2 x Progressive ..." counts as two copies ----

    def copies(self, item):
        """(name, copies) an item adds to what the player holds, or None for everything ordinary."""
        count, base = logic.split_count(item.name)
        return (base, count) if self.table and count > 1 and item.advancement and base in self.table["progressive"] else None

    def collect(self, state, item):
        if found := self.copies(item):
            state.add_item(found[0], self.player, found[1])
            return True
        return super().collect(state, item)

    def remove(self, state, item):
        if found := self.copies(item):
            state.remove_item(found[0], self.player, found[1])
            return True
        return super().remove(state, item)

    # ---- what the randomizer needs to build this seed ----

    def fill_slot_data(self):
        data = {"world_version": self.world_version.as_simple_string(), "seed": self.game_seed, "options": self.values,
                "death_link": bool(self.options.death_link), "trap_link": bool(self.options.trap_link)}
        if self.values["warp_shuffle"] != "off":    # the finished doors, so the build never has to draw them again
            data["doors"] = [[area, n, behind] for (area, n), behind in self.doors.items()]
        return data

    def owner(self, player):
        """[slot number, name, game] of a player, or of an item link's group."""
        return [player, self.multiworld.get_player_name(player), self.multiworld.game[player]]

    def build_data(self):
        """What the build file holds: the slot data, and what Archipelago placed at each of our checks."""
        checks = [{"location": OWN_NAMES[l.name], "location_id": l.address, "item": l.item.name, "item_id": l.item.code,
                   "owner": self.owner(l.item.player), "tier": tier(l.item)}
                  for l in self.multiworld.get_locations(self.player) if l.address is not None]
        # where the client will have to bring something from: our items elsewhere, and the starting items
        away = sum(l.item.player == self.player and l.player != self.player and l.address is not None
                   for l in self.multiworld.get_filled_locations())
        start = [i.name for i in self.multiworld.precollected_items[self.player] if i.code is not None]
        return {"format": BUILD_FORMAT, "game": GAME, **self.fill_slot_data(), "multiworld": self.multiworld.seed_name,
                "player": self.owner(self.player), "table": logic.fingerprint(self.table),
                "checks": sorted(checks, key=lambda c: c["location_id"]), "items_elsewhere": away, "start_items": start}

    def generate_output(self, output_directory):
        name = self.multiworld.get_out_file_name_base(self.player) + SpectrobesOriginsBuildFile.patch_file_ending
        SpectrobesOriginsBuildFile(os.path.join(output_directory, name), player=self.player,
                                   player_name=self.multiworld.get_player_name(self.player), seed_data=self.build_data()).write()

    def write_spoiler_header(self, spoiler_handle):
        spoiler_handle.write(f"Randomizer seed:                 {self.game_seed}\n")
