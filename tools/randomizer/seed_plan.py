"""The seed's shuffles that logic depends on, as plain number picks (library, no game files needed).

What it does:
  fossil_swap() and evolution_plan() hold the random choices of the fossil and evolution shuffles.
  The real build (fossils.py, evolution.py) calls them and then patches the game; seed_facts()
  calls them too, with the numbers stored in the Archipelago world's facts file, and gives the
  facts of that seed (which fossil is where, which properties the evolved forms have). So the
  build and the Archipelago world always agree on a seed, without the world having game files.

How to use:
  from randomizer.seed_plan import ...   (from tools/; not run on its own)

Notes:
  apworld.py copies this file into the Archipelago world, so it may only import Python's own
  modules, and must also run on Archipelago's Python (3.11 or newer).
  The number of random draws matters as much as their results: all shuffles share one stream, in
  the order of randomize.FEATURES. Changing a draw here changes every seed.
"""
import copy
import random


def fossil_swap(rng, allowed, present):
    """{fossil that a pool gives: fossil it gives instead} (ItemTable rows)."""
    present = sorted(present)
    return dict(zip(present, rng.sample(sorted(allowed), len(present))))


def evolution_plan(rng, adult_slots, evolved_slots, lines, element, starters, starter_rows):
    """Which adult and evolved Spectrobe each creature row gets.
    adult_slots, evolved_slots: creature rows, line by line (evolved_slots: then the card-code forms).
    lines: how many lines there are. element(row): the property number of a row's own Spectrobe.
    starters: the option ("random", "original", "evolved"); starter_rows: the new game's two rows.
    Returns {"adults", "evolved": the row whose Spectrobe goes into each slot, "given": the two rows
    the new game gives, "pair": the two rows whose Spectrobes are the starting pair}."""
    adults = adult_slots[:]
    rng.shuffle(adults)
    given = list(starter_rows)
    first, second = (adult_slots.index(r) for r in starter_rows)
    if starters == "original":          # both trade back into their own rows
        for slot, row in ((first, starter_rows[0]), (second, starter_rows[1])):
            i = adults.index(row)
            adults[slot], adults[i] = adults[i], adults[slot]
    elif starters != "evolved" and element(adults[first]) == element(adults[second]):
        # Two different elements: the second starter trades places with a random adult of another
        # one. Its own rng, seeded from the shuffle, so the rest of the seed doesn't change.
        others = [i for i in range(len(adults)) if i != first and element(adults[i]) != element(adults[first])]
        i = random.Random(",".join(map(str, adults))).choice(others)
        adults[second], adults[i] = adults[i], adults[second]
    pair = [adults[first], adults[second]]
    # The story needs an evolved form of every element; codes are optional, so every element
    # must stay reachable through normal evolving. Reshuffle (seeded) until it is.
    elements = {element(r) for r in evolved_slots}
    while True:
        evolved = evolved_slots[:]
        rng.shuffle(evolved)
        if {element(r) for r in evolved[:lines]} == elements:
            break
    if starters == "evolved":           # two evolved rows of the normal lines, again an rng of its own
        pick = random.Random("evolved-starters," + ",".join(map(str, evolved)))
        first = pick.randrange(lines)
        second = pick.choice([i for i in range(lines) if element(evolved[i]) != element(evolved[first])])
        given = [evolved_slots[first], evolved_slots[second]]
        pair = [evolved[first], evolved[second]]
    return {"adults": adults, "evolved": evolved, "given": given, "pair": pair}


def seed_facts(facts, shuffle, seed, options):
    """The facts of the unchanged game (logic.read_facts) as they are in this seed.
    shuffle: the numbers apworld.shuffle_facts() stored. options: cross_family, code_evolutions
    and starters matter here. Mirrors randomize.FEATURES, in the same order."""
    facts = copy.deepcopy(facts)
    rng = random.Random(seed)
    enemies = [shuffle["enemies_together"]] if options["cross_family"] else shuffle["enemy_families"]
    for count in enemies + shuffle["spawn_points"]:     # only the draws matter here, not the results
        rng.shuffle(list(range(count)))

    fossils = {int(row): name for row, name in shuffle["fossils"].items()}
    swap = {fossils[a]: fossils[b] for a, b in fossil_swap(rng, fossils, shuffle["pool_fossils"]).items()}
    species = {a[:4]: b[:4] for a, b in swap.items()}
    facts["pools"] = {row: sorted({species.get(s, s) for s in found}) for row, found in facts["pools"].items()}
    for rows in facts["spots"].values():
        for spot in rows:
            if spot[0].startswith("KASEKI_M_"):
                spot[4] = swap.get(spot[4], spot[4])
    tutorial = fossils[shuffle["tutorial_fossil"]]
    facts["tutorial_fossil"] = swap.get(tutorial, tutorial)

    element = {int(row): e for row, e in shuffle["elements"].items()}.get
    lines = shuffle["lines"]
    adult_slots = [a for _, a, _ in lines]
    evolved_slots = [e for _, _, e in lines] + (shuffle["code_forms"] if options["code_evolutions"] else [])
    plan = evolution_plan(rng, adult_slots, evolved_slots, len(lines), element,
                          options["starters"], shuffle["starter_rows"])
    now = [shuffle["properties"][element(r)] for r in plan["evolved"][:len(lines)]]
    facts["elements"] = {name: [facts["elements"][name][0], now[i]] for i, (name, _, _) in enumerate(lines)}
    slots = evolved_slots if options["starters"] == "evolved" else adult_slots
    facts["starter_evolved"] = sorted({now[slots.index(r)] for r in plan["given"]})
    return facts
