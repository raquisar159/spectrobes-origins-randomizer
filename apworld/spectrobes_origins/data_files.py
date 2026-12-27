"""The world's data: facts.json (names, rules and list sizes read from the game by the randomizer's
apworld.py; no game data) and ids.json (the randomizer's fixed item and location numbers)."""
import json
import pkgutil


def read(name):
    return json.loads(pkgutil.get_data(__package__, f"data/{name}").decode("utf-8"))


def world_version():
    return json.loads(pkgutil.get_data(__package__, "archipelago.json").decode("utf-8"))["world_version"]


FACTS = read("facts.json")      # {"logic", "shuffle", "options", "flags", "gives", "boxes", "traps"}
IDS = read("ids.json")          # {"items": {name: ID}, "locations": {name: ID}}
