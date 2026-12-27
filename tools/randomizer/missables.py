"""Missable checks: Neal's two Purple Mineral gifts and the two Rice Ball gifts (always on).

What it does:
  missable_checks: patches two story scripts so these gifts can't be missed (docs/archipelago/archipelago.md,
  "Missable checks"). The first pickup is the check; after it,
  each gift behaves as in the unmodified game.
  - Doldogo landing (dol_tyakuriku_neal): from story 5.6 on, in any later chapter, until talk 620
    has been heard once (the check). In chapter 5 it stays repeatable as before.
  - Kollin ruins (kog_isekimae_neal): from 6.2 on, in any later chapter, once (talk 859).
  rice_ball_checks: the two Rice Ball gifts of Genshi Village become checks.
  - Tutorial (wii_iseki_okami getItem, story 1.1.13): the gift and its item box can be given any
    item; the story waits for that box to close (itemDialogClosed), so both change together.
  - Tavern (wii_sakaba_okami getOnigry): vanilla offers 5 Rice Balls only in chapter 1 and only
    when you have no rice balls, again and again. Now the first talk is offered in any chapter,
    gives the check's item and sets key 21 (RICE_KEY, the done flag); after that it is vanilla.
  No randomness: every seed gets it, and the spoiler log lists it.

How to use:
  a library: randomize.py's build() calls missable_checks(log) for every build; not run on its own.
  rice_ball_checks(log, tutorial, tavern): each of tutorial / tavern is None (vanilla items) or
  (item ids to add, the item id its box shows); e.g. ([103], 103) = one Purple Mineral.
  randomize.py --neal-once (on by default; --no-neal-once turns it off): Neal's Doldogo gift is given once in chapter 5 too
  (a randomized item there must be once, or it could be farmed).

Notes:
  From the decoded scripts and main.dol (section>= compares chapter and section together).
  Rice Balls: docs/archipelago/archipelago.md, "Rice Ball checks".
  Lost Memos 11-12 need no patch (a forced story step). The done flag for both gifts is the talk-heard bit (save +0x1D9, talk 620 / 859).

Details:
  dol_tyakuriku_neal check_update was:
      if chapter == 5: bind 619; if section >= 5.6: (if not heard 859: bind 620 else bind 621)
  and becomes (one new condition, the package block now runs two ifs):
      if chapter == 5: bind 619
      if section >= 5.6: (if chapter == 5 or not heard 620: bind 620 else bind 621)
  The gift event itself (5 x Purple Mineral when talk 620 ends) is unchanged. In vanilla, "not
  heard 859" is always true in chapter 5 (859 is the chapter 6 Kollin talk), so chapter 5 is the same.
  kog_isekimae_neal: its "chapter == 6" condition becomes "chapter >= 6" (same size).
  The areas start those scripts only in Neal's chapter (dol_tyakuriku: "if chapter == 5: if
  section >= 5.6: fork neal"; kog_isekimae: "if chapter == 6: if section >= 6.1: fork neal"), so
  both "chapter ==" become "chapter >=" (same size).
  Doldogo's other fork (5.0 to 5.3) still can't happen in a later chapter.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
from randomizer.gamedata import GAME, OUT_FILES
from research.script_ops import Script

DOLDOGO = "SCRIPT/dol_tyakuriku_neal"
KOLLIN = "SCRIPT/kog_isekimae_neal"
DOLDOGO_AREA = "SCRIPT/dol_tyakuriku"   # the area scripts that start (fork) Neal's two scripts
KOLLIN_AREA = "SCRIPT/kog_isekimae"
CHAPTER_EQ, CHAPTER_GE, OR, TALK_HEARD, IF = 0x0B, 0x0E, 0x04, 0x17, 0x00
TUTORIAL = "SCRIPT/wii_iseki_okami"
TAVERN = "SCRIPT/wii_sakaba_okami"
RICE_BALL, RICE_KEY = 50, 21   # key 21: free (docs/archipelago/archipelago.md, "Flags of our own")
ADD_ITEM, ITEM_BOX, BOX_CLOSED, CALL_PACKAGE = 0x37, 0x3D, 0x57, 0x09


def _load(name):
    return Script(OUT_FILES.get(name) or (GAME / name).read_bytes())


def _expect(ok, name):
    if not ok:
        raise SystemExit(f"{name}: not the script missables.py expects (game version or earlier patch?)")


def patch_doldogo(log, once=False):
    """once (--neal-once): no chapter-5 repeat, the gift only until talk 620 is heard."""
    s = _load(DOLDOGO)
    # the vanilla layout: C4 chapter==5, C6 talkHeard(859), C7 not C6; package block 3 = [D8];
    # D8 = if C4 then B4 = [D3 bind 619, D9]; D9 = if C5 (>= 5.6) then B5 = [D10]; D10 = if C7 ...
    _expect(s.ok and s.B == [(1, 3)] and s.conds[4] == (CHAPTER_EQ, [0, 5])
            and s.conds[6] == (TALK_HEARD, [859]) and s.blocks[3] == [8] and s.blocks[4] == [3, 9]
            and s.cmds[10] == (IF, [7, 6, 7]), DOLDOGO)
    s.conds[6] = (TALK_HEARD, [620])
    if not once:
        s.conds.append((OR, [4, 7]))             # chapter == 5 or not heard 620
        s.cmds[10] = (IF, [len(s.conds) - 1, 6, 7])  # bind 620 (B6) else 621 (B7)
    # once: D10 stays "if C7 (not heard 620): bind 620 else bind 621"
    s.blocks[3] = [8, 9]                         # package: the chapter-5 line, then the gift check
    s.blocks[4] = [3]                            # chapter 5: bind 619 only
    OUT_FILES[DOLDOGO] = s.to_bytes()
    log.append(f"{DOLDOGO}: Neal's Purple Minerals offered from 5.6 to the end of the game until "
               + ("taken once (--neal-once: also in chapter 5)" if once else "taken once (chapter 5 stays repeatable)"))


def patch_kollin(log):
    s = _load(KOLLIN)
    _expect(s.ok and s.conds[4] == (CHAPTER_EQ, [0, 6]) and s.conds[6] == (TALK_HEARD, [859]), KOLLIN)
    s.conds[4] = (CHAPTER_GE, [0, 6])
    OUT_FILES[KOLLIN] = s.to_bytes()
    log.append(f"{KOLLIN}: Neal's Purple Minerals offered from 6.2 to the end of the game (once)")


def patch_areas(log):
    """The areas start Neal's script only in his chapter: let them start it in later ones too."""
    for name, cond, chapter in ((DOLDOGO_AREA, 9, 5), (KOLLIN_AREA, 2, 6)):
        s = _load(name)
        _expect(s.ok and s.conds[cond] == (CHAPTER_EQ, [0, chapter]), name)
        s.conds[cond] = (CHAPTER_GE, [0, chapter])
        OUT_FILES[name] = s.to_bytes()
    log.append(f"{DOLDOGO_AREA}, {KOLLIN_AREA}: Neal stays in these areas after his chapter")


def _gift_cmds(s, gift):
    """Append addItem / startItemDialog commands for gift (item ids, box id); returns their indexes."""
    ids, box = gift
    return [s.add_cmd("addItem", i) for i in ids] + [s.add_cmd("startItemDialog", box)]


def patch_tutorial(log, gift=None):
    """The 1.1.13 gift (block 15: 3 x addItem(50), startItemDialog(50)) and the box it waits for (C21)."""
    s = _load(TUTORIAL)
    _expect(s.ok and s.events[5] == (4, 20, 15) and s.blocks[15] == [10, 10, 10, 11]
            and s.cmds[10] == (ADD_ITEM, [RICE_BALL]) and s.cmds[11] == (ITEM_BOX, [RICE_BALL])
            and s.conds[21] == (BOX_CLOSED, [RICE_BALL]), TUTORIAL)
    if gift is None:
        return
    s.blocks[15] = _gift_cmds(s, gift)
    s.conds[21] = (BOX_CLOSED, [gift[1]])
    OUT_FILES[TUTORIAL] = s.to_bytes()
    log.append(f"{TUTORIAL}: the tutorial Rice Ball gift gives items {gift[0]} (box {gift[1]})")


def patch_tavern(log, gift=None):
    """First talk 433: any chapter, any rice balls, gives gift and sets RICE_KEY; then vanilla."""
    s = _load(TAVERN)
    # C4 chapter==1, C26 = no rice balls of any kind; event 2 no_Onigry (C26) = [D32 if C4: bind 433];
    # event 3 getOnigry (talkEnded 433) = B23 [5 x addItem(50), startItemDialog(50), callPackage(1)]
    _expect(s.ok and s.events[2] == (3, 26, 21) and s.events[3] == (4, 27, 23)
            and s.blocks[21] == [32] and s.cmds[32] == (IF, [4, 22, -1]) and s.blocks[22] == [13]
            and s.cmds[13] == (0x0B, [35, 433]) and s.conds[4] == (CHAPTER_EQ, [0, 1])
            and s.blocks[23] == [14, 14, 14, 14, 14, 15, 1] and s.cmds[1] == (CALL_PACKAGE, [1]), TAVERN)
    first = s.add_cond("not", s.add_cond("keyEnabled", RICE_KEY))
    s.events[2] = (3, s.add_cond("or", first, 26), 21)       # offer it: not taken yet, or no rice balls
    s.cmds[32] = (IF, [s.add_cond("or", first, 4), 22, -1])  # ... in any chapter, or chapter 1
    gift = gift or ([RICE_BALL] * 5, RICE_BALL)
    s.blocks.append(_gift_cmds(s, gift) + [s.add_cmd("enableKey", RICE_KEY), 1])   # the check
    s.blocks.append([s.add_cmd("if", first, len(s.blocks) - 1, 23)])   # else B23: vanilla
    s.events[3] = (4, 27, len(s.blocks) - 1)
    OUT_FILES[TAVERN] = s.to_bytes()
    log.append(f"{TAVERN}: the tavern Rice Ball gift offered once in any chapter, gives items "
               f"{gift[0]} (box {gift[1]}, done flag key {RICE_KEY}); then vanilla")


def rice_ball_checks(log, tutorial=None, tavern=None):
    """tutorial / tavern: None (vanilla items) or (item ids to add, box item id)."""
    patch_tutorial(log, tutorial)
    patch_tavern(log, tavern)


def missable_checks(log, neal_once=False, tutorial=None, tavern=None):
    """Run all the patches; each adds one spoiler line. neal_once: randomize.py --neal-once;
    tutorial, tavern: the Rice Ball gifts' items (rice_ball_checks)."""
    patch_doldogo(log, neal_once)
    patch_kollin(log)
    patch_areas(log)
    rice_ball_checks(log, tutorial, tavern)
