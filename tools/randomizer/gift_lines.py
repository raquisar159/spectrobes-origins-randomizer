"""Gift lines: a gift's talk no longer names the original item when the fill placed another one there.

What it does:
  A library for placed_items.place_items: set_gift_lines(db, table, placement) rewrites the talk
  lines in LINES (StringEngTable, in OUT_FILES) of every shuffled script gift.
  - A line at the hand-over names the placed item ({i}, or {I} to start a sentence).
  - The other lines are neutral: follow-up talks, and scenes that give several items at once.
  - A progressive item goes by its group ("a Shard"): which copy it is, is only known in play, and
    its item box shows it.
  - A talk in CUTS ends early: its middle is left out and its last line comes right after the gift.
  Gifts that are not shuffled keep the game's own lines.

How to run (from the project folder):
  python tools/randomizer/gift_lines.py --seed N   prints the named lines seed N would get

Notes:
  LINES: {a check's name: {(talk, line of that talk, from 0): new text}}. Where one scene gives
  several checks, any one of them stands for the scene. The game doesn't wrap text: wrap() does,
  to what the game's own talks use (4 lines of 30 characters).
  Left as they are: the Blue, Orange and Evolve Mineral lines (still given, placed_gifts.KEEP), the talks
  of Expansion Cubes 3 and 4 (never start), Radese's later Shard scenes, tutorials, and hints by
  other villagers. Doc: docs/randomizer/logic.md, *Gift lines*.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import re
import struct
import textwrap

from randomizer import logic
from randomizer.ap_seed import TheirItem
from randomizer.gamedata import GAME, OUT_FILES
from randomizer.testing import set_string

WIDTH, ROWS = 30, 4                     # characters a line, lines a text box
STRINGS = "DB/StringEngTable.bin", "DB/StringEngTableIndex.bin"
GROUP_TEXT = {"Progressive Coordinates": "a set of planet coordinates", "Progressive Shard": "a Shard",
              "Progressive Expansion Cube": "an Expansion Cube"}
ONE_OF_A_KIND = {"Cosmokey", "Blueprints", "Pedestal Data", logic.RIDING}   # "the ..."; also a planet's own things:
PLANET_THING = re.compile(r"\w+ (Coordinates|Shard|Pass)$")

LINES = {
    "WII_SONTYOU Doldogo Coordinates (showGetDoldogoRoute)": {
        (372, 10): "Please take {i}. May it serve you well.",
        (373, 10): "Please take {i}. May it serve you well.",
    },
    "WII_SONTYOU Kogoeria Coordinates (showGetKogoeriaRoute)": {
        (379, 20): "Please take {i}. I hope it speeds you on your way.",
    },
    "WII_SONTYOU Menahat Coordinates (showgGetMenahutRoute)": {
        (385, 12): "In that case, please take {i}.",
    },
    "WII_SONTYOU Slayso Coordinates (showgGetSlaysorRoute)": {
        (389, 25): "Slayso and its mysteries await. Take {i}, and hurry, my young masters!",
    },
    "WII_SONTYOU Bahmud Coordinates (showgGetSlaysorRoute)": {
        (394, 9): "Take {i}. I will stay here and find out how to wake the Beast King.",
    },
    "WII_MURA Expansion Cube (getVRData)": {
        (128, 1): "I had it lying around, and I thought you two could use it!",
        (128, 3): "Now that you have a ship and an Incubator, you'll go far!",
        (128, 4): "The Incubator is a virtual world you can enter to visit your Spectrobes. Neat, huh?",
        (129, 1): "By the way, did you try out your Incubator yet?",
        (8, 0): "Okay, let me work on the Incubator for a bit!",
        (10, 2): "Okay, let's go tell Kotetsu how well the Incubator works.",
        (132, 0): "Kotetsu, thanks again for your help!",
    },
    "WII_MURA Cosmo Lance (getLance)": {
        (132, 5): "What is it?",
        (132, 6): "Only the best for you two: {i}!",
        (132, 7): "Cool! Thanks!",
    },
    "WII_MURA Cosmo Glove (getGlove)": {
        (274, 0): "Here it is, just for you! It's all yours!",
        (275, 0): "{I}! Take good care of it, my friends.",
    },
    "WII_MURA Cosmo Shield (getShield)": {
        (284, 0): "My friends, I have {i} for you! Go ahead, take it!",
        (285, 0): "I hope it serves you well.",
        (285, 1): "Ah, forges and ferrets! I almost kept it for myself. Ha ha ha!",
        (285, 2): "But it's better off with you, right?",
        (286, 0): "Take good care of what ol' Kotetsu gave you!",
    },
    "WII_SONTYOU Expansion Cube (getMenahutRoute)": {
        (385, 14): "Wow, thanks, Radese!",
        (16, 0): "Okay, let me take a look at what Radese gave us.",
        (17, 1): "Look at this: {i}!",
    },
    "WII_ISEKI 3 x Rice Ball (getItem)": {
        (64, 0): "{I}?",
        (64, 1): "It isn't much, but I hope it helps.",
        (64, 2): "And watch your HP. Don't wait to heal till it's too late!",
        (64, 3): "Thanks! We'll make good use of it!",
    },
    "WII_SAKABA 5 x Rice Ball (getOnigry)": {
        (433, 0): "You look like you could use some help.",
    },
    "KOG_KAMUTOGA Cosmo Blaster (getGun)": {
        (876, 0): "This looks like {i}.",
        (876, 1): "Sure is. I've had it for ages.",
        (876, 2): "It'll do more good with you than with me.",
    },
    "KOG_KAMUTOGA Cosmokey (getMasterLicence)": {
        (880, 1): "Why, that's {i}! Ya earned it, Spectrobe Master.",
        (880, 2): "I've been keepin' it safe for a long, long time.",
        (880, 4): "Don't be ridiculous. It belongs with a Spectrobe Master, plain 'n' simple.",
        (880, 7): "Yeah, see that you do. Oh, and by the way, there's a power ya should know about.",
        (880, 12): "Hey, let me finish. Ya need the Cosmokey to get the weapon.",
    },
    "KOG_KAMUTOGA Lost Memo 9 (getMasterMemo)": {
        (883, 0): "Where did you get this?",
    },
    "MEN_MURA Blueprints (getInputCube)": {
        (1028, 3): "Hm... This looks like {i}.",
        (1028, 5): "I'll take a closer look at it back on the ship. I have something to build there, too!",
        (1028, 8): "Don't forget to show me what you build! Next to ruins, machines are my second favorite subject!",
    },
    "MEN_SABAKU Riding Spectrobe (endrideSpeTips)": {
        (1180, 3): "No, seriously, Jeena! Guess what we just got: {i}!",
        (1180, 4): "True. That could really come in handy.",
        (1180, 5): "Then let's go! And this time we can enjoy the trip instead of fleeing for our lives!",
    },
    "WII_DOUKUTU Lost Memo 1 (getKruxMemo)": {
        (338, 5): "Yeah, look at this.",
        (339, 0): "Hmm... These have been here for decades.",
        (339, 1): "Wonder if we can use any of it.",
        (339, 2): "I think we can. It's all in good shape.",
        (339, 3): "Well, I'm sure it's important if someone went through the trouble to keep it!",
        (339, 4): "There are some notes, too. They look like directions to a place we haven't been yet.",
    },
    "WII_DOUKUTU Pedestal Data (getSaidanData)": {
        (340, 6): "Hold on, Mr. Negative. There's one more option. Let me see what I can get from it.",
    },
    "KOG_KAMUTOGA S017 Pepepod (cleaned fossil) (showGetFlashedKaseki)": {
        (887, 14): "Anyway, you take {i}. Might come in handy someday.",
    },
    "SLA_TOWER_002 S012 Tamapod (cleaned fossil) (showGetFlashedKaseki)": {
        (1241, 4): "Well, I guess the questions can wait till later.",
        (1241, 5): "Please take {i} with you.",
        (1241, 6): "Yes, a Spectrobe Master should have it.",
        (1241, 7): "Thanks, guys, we'll take good care of it.",
    },
    "DOL_BOSS Shard (getKaioPart)": {
        (695, 1): "Sorry, but I just couldn't resist. It's like I heard {i} calling out to me.",
    },
    "KOG_BOSS Shard (getKaioPart)": {
        (868, 0): "This must be what we came for.",
    },
    "MEN_KAKERA Shard (getKaioPart)": {
        (1223, 0): "Okay, let's take it and head back.",
        (1223, 1): "Another one for us! Woo-hoo!",
    },
    "SLA_TOWER_TOP Shard (getKaioPart)": {
        (1279, 0): "All the way up here, on top of a ridiculously tall tower. Who would've guessed?",
        (1279, 2): "But I'm not complaining. We got Scout and a prize!",
        (1280, 0): "We got {i}!",
    },
    "BAH_TYAKURIKU Shard (talkedletsGoWiitera)": {
        (1286, 18): "Right! We better hurry back to Wyterra!",
    },
    "DOL_TYAKURIKU Lost Memo 11 (getMasterMemo)": {
        (521, 0): "They look really old.",
        (521, 1): "But I don't know what they're doing here. The people of Doldogo don't use such things.",
        (521, 2): "Huh? You think a Spectrobe Master who visited Doldogo left them here long ago?",
        (521, 3): "Hey, maybe they can help a regular guy like me become a Spectrobe Master like you guys!",
    },
    "DOL_TYAKURIKU Lost Memo 24 (getMasterMemo)": {
        (664, 0): "I heard a former Spectrobe Master left these behind.",
        (664, 1): "I forgot I had found them awhile back in the forest until Toley jogged my memory.",
        (664, 2): "But that got me thinking. If Toley and I both found something, maybe other people have too.",
    },
    "DOL_TYAKURIKU Lost Memo 13 (getMasterMemo)": {
        (666, 0): "First of all, I can't figure out how my line hooked on to this.",
    },
    "KOG_TYAKURIKU Lost Memo 19 (getMasterMemo)": {
        (843, 3): "Actually, I wanted to give you something strange I found while exploring near the crevasse.",
    },
    "KOG_TYAKURIKU Lost Memo 6 (getMasterMemo)": {
        (845, 0): "I bet a Spectrobe Master left this behind, like what I found on Menahat.",
    },
    "MEN_MURA Lost Memo 5 (getMasterMemo)": {
        (1121, 2): "What was it? It looked like some sort of antique. The thing had to be thousands of years old.",
        (1121, 5): "Anyway, what do you suppose it was used for?",
    },
    "SLA_TOWER_002 Lost Memo 22 (getMasterMemo)": {
        (1257, 1): "It appears to be quite old.",
    },
    "MEN_ISEKI_C Lost Memo 10 (talkednealScream)": {
        (1198, 7): "Ah, I almost forgot! I found something old right here in this very room!",
        (1198, 8): "Something old? Are you thinking what I'm thinking, Rallen?",
        (1198, 9): "Yeah, it might be something else left behind by Wyterra's old Spectrobe Master.",
        (1198, 11): "I wouldn't be surprised. Everything he left behind has been really helpful so far.",
    },
}


CUTS = {        # {a check's name: (talk, how many first lines stay before its last line)}
    # Kotetsu goes on about the Cube in the Incubator: skip to Jeena's "Back to the ship!"
    "WII_MURA Expansion Cube (getVRData)": (128, 5),
}


def item_text(name):
    """A fill item's name as it reads in a sentence: "a Torga Lance", "3 Rice Balls"."""
    if name in GROUP_TEXT:
        return GROUP_TEXT[name]
    count, base = logic.split_count(name)
    if fossil := re.match(r"S\d{3} (\w+)( \(cleaned fossil\))?$", base):
        base = ("cleaned " if fossil[2] else "") + fossil[1] + " fossil"
    if count > 1:
        return f"{count} {base}s"
    if re.match(r"Lost Memo \d+$", base):
        return base
    if base in ONE_OF_A_KIND or PLANET_THING.match(base):
        return f"the {base}"
    return f"{'an' if base[0] in 'AEIOU' else 'a'} {base}"


def wrap(text):
    """The text with the game's line breaks. Error if it doesn't fit the box."""
    rows = textwrap.wrap(text, WIDTH, break_long_words=False)
    if len(rows) > ROWS or max(map(len, rows)) > WIDTH:
        raise SystemExit(f"gift line too long for its box: {text}")
    return "\n".join(rows)


def fill_in(text, item):
    """A LINES text with the placed item's name put in, wrapped. Another player's item: whose it is,
    in fewer words if that is too long for the box."""
    names = item.line_texts() if isinstance(item, TheirItem) else [item_text(item)]
    for name in names:
        try:
            return wrap(text.replace("{i}", name).replace("{I}", name[0].upper() + name[1:]))
        except SystemExit:
            if name == names[-1]:
                raise


def string_id(db, talk, line):
    """The StringEngTable id of one line of a talk."""
    at = 0x20 + talk * 16
    first, count = struct.unpack(">II", db.table("TalkTable")[at + 8:at + 16])
    if line >= count:
        raise SystemExit(f"talk {talk} has {count} lines, no line {line}")
    at = 0x20 + (first + line) * 8
    return struct.unpack(">I", db.table("TalkContentsTable")[at + 4:at + 8])[0]


def new_lines(table, placement):
    """{(talk, line): text} for this seed's shuffled gifts."""
    shuffled = {l["name"] for l in table["locations"] if l["kind"] == "gift" and l["shuffled"]}
    return {at: fill_in(text, placement[check]) for check, lines in LINES.items() if check in shuffled
            for at, text in lines.items()}


def cut_talk(db, talk, keep):
    """The talk's first `keep` lines, then its last line. The skipped rows stay in the file, unused."""
    talks, contents = db.table("TalkTable"), db.table("TalkContentsTable")
    at = 0x20 + talk * 16
    first, count = struct.unpack(">II", talks[at + 8:at + 16])
    to, last = 0x20 + (first + keep) * 8, 0x20 + (first + count - 1) * 8
    contents[to:to + 8] = bytes(contents[last:last + 8])        # speaker, gesture and string id
    talks[at + 12:at + 16] = struct.pack(">I", keep + 1)


def set_gift_lines(db, table, placement):
    """Put this seed's lines in the string files (OUT_FILES) and shorten the CUTS talks. Returns the lines."""
    out = new_lines(table, placement)
    shuffled = {l["name"] for l in table["locations"] if l["kind"] == "gift" and l["shuffled"]}
    for check, (talk, keep) in CUTS.items():
        if check in shuffled:
            cut_talk(db, talk, keep)
    files = [OUT_FILES.get(n) or (GAME / n).read_bytes() for n in STRINGS]
    for (talk, line), text in out.items():
        files = set_string(*files, string_id(db, talk, line), text)
    if out:
        OUT_FILES.update(zip(STRINGS, files))
    return out


def main():
    if {"-h", "--help"} & set(sys.argv[1:]) or "--seed" not in sys.argv:
        print(__doc__)
        return
    from live.sparkles import randomized_db
    from randomizer import fill
    from randomizer.placed_items import fill_options
    seed = int(sys.argv[sys.argv.index("--seed") + 1])
    logic_opts, fill_opts = fill_options({})
    table = logic.build(randomized_db(seed), logic_opts)
    placement = fill.fill(table, seed, fill_opts)["placement"]
    lines = new_lines(table, placement)
    for check, texts in LINES.items():
        for at, text in texts.items():
            if "{i}" in text.lower() and at in lines:
                print(f"{check}: {placement[check]}\n  {at[0]}:{at[1]}  " + lines[at].replace("\n", " / "))


if __name__ == "__main__":
    main()
