"""Where the main story goes on, step by step: the area whose event moves each step to the next one (library).

What it does:
  next_area(step) gives the region the story waits in at a step like (2, 4, 1), STONE_MARKER while it waits for
  any Stone Marker to be opened, or None before the first area and after the last boss. The Tracker tab uses it.

How to run:
  Nothing to run on its own. The steps were read from the game's scripts (docs/game/story-progress.md).

Notes:
  It says where, never how to get there: with shuffled doors that is for the player to find out.
  Each line holds from its step until the next one. Different from warp_layout.SCENES, which only has the areas
  whose doors can be shuffled. Cutscenes (stages EV_...) are left out: the area before them holds on.
"""
from bisect import bisect_right

STONE_MARKER = "STONE_MARKER"           # 3.5.0: the game takes any of them

# Not the area that moves the step on, but where the player has to go for it: {step: why}
BY_HAND = {"3.2.0": "the way into the Frozen Cave", "3.5.0": "any Stone Marker",
           "1.11.5": "the flight to the next planet", "2.9.4": "the flight", "3.14.8": "the flight", "4.18.2": "the flight",
           "5.8.8": "the flight", "7.4.1": "walking into the ship starts the flight"}

AREAS = [(tuple(int(n) for n in line.split()[0].split(".")), line.split()[1]) for line in """
1.0.0 WII_TYAKURIKU   1.1.0 WII_ISEKI   1.1.19 WII_TYAKURIKU   1.2.0 WII_MURA   1.2.2 WII_SONTYOU   1.3.0 WII_HAKKUTU
1.3.4 WII_SONTYOU   1.3.6 WII_MURA   1.4.0 WII_SHIP   1.4.12 WII_SONTYOU   1.4.13 WII_MURA   1.5.0 WII_HASI   1.6.0 WII_MURA
1.6.2 WII_HAKKUTU   1.6.5 WII_MURA   1.6.9 WII_SHIP   1.6.13 WII_MURA   1.7.0 WII_HASI   1.7.1 WII_SOUGEN
1.7.2 WII_HUZITYAKU   1.8.0 WII_DOUKUTU   1.9.0 WII_MURA   1.9.1 WII_SONTYOU   1.9.6 WII_MURA   1.10.0 WII_SHIP
1.10.4 WII_SONTYOU   1.11.0 WII_SHIP   1.11.5 DOL_TYAKURIKU
2.0.5 DOL_SONTYOU   2.0.7 DOL_TYAKURIKU   2.1.0 DOL_TAIZYU   2.1.5 DOL_TYAKURIKU   2.1.7 DOL_SONTYOU   2.2.0 DOL_TYAKURIKU
2.2.1 DOL_MEGUMI   2.3.0 DOL_TAIZYU   2.3.1 DOL_TAKI   2.4.0 DOL_TAIZYU   2.4.1 DOL_NUMA   2.4.7 DOL_DOUKUTU
2.5.0 DOL_TAKADAI   2.5.4 DOL_TAIZYU   2.6.0 DOL_ISEKI   2.7.0 DOL_BOSS   2.8.0 DOL_SONTYOU   2.8.3 DOL_TYAKURIKU
2.8.4 DOL_SHIP   2.9.0 WII_SONTYOU   2.9.4 KOG_TYAKURIKU
3.1.0 KOG_SETUGEN   3.2.0 KOG_DOUKUTU   3.2.1 KOG_SHIELD   3.2.9 KOG_TYAKURIKU   3.2.11 KOG_KAMUTOGA   3.2.13 KOG_TYAKURIKU
3.3.0 KOG_KUREBASU   3.3.7 KOG_SETUGEN   3.3.8 KOG_KUREBASU   3.3.12 KOG_KAMUTOGA   3.5.0 STONE_MARKER   3.5.1 KOG_KAMUTOGA
3.6.0 KOG_KUREBASU   3.6.3 KOG_SIREN_B   3.7.0 KOG_ISEKIMAE   3.8.0 KOG_HEKIGA   3.9.0 KOG_ISEKI_A   3.10.0 KOG_ISEKI_B
3.11.0 KOG_BOSS   3.12.1 KOG_KAMUTOGA   3.13.0 KOG_SHIP   3.14.0 WII_SONTYOU   3.14.3 WII_SHIP   3.14.8 MEN_TYAKURIKU
4.1.0 MEN_MURA   4.2.0 MEN_SABAKU   4.2.1 MEN_TYAKURIKU   4.2.2 MEN_SABAKU   4.3.0 MEN_ISEKI_A   4.3.3 MEN_ISEKI_A_TOP
4.4.0 MEN_SABAKU   4.5.0 MEN_ISEKI_B   4.5.2 MEN_ISEKI_B_TOP   4.6.0 MEN_SABAKU   4.7.0 MEN_ISEKI_C   4.7.9 MEN_ISEKI_C_TOP
4.8.0 MEN_SABAKU   4.8.3 MEN_MURA   4.8.9 MEN_SABAKU   4.9.0 MEN_ISEKI_D   4.9.7 MEN_ISEKI_D_TOP   4.10.0 MEN_SABAKU
4.10.5 MEN_ISEKI_E   4.10.6 MEN_SABAKU   4.11.0 MEN_ISEKI_E   4.11.5 MEN_ISEKI_E_TOP   4.12.0 MEN_SABAKU   4.13.0 MEN_ISEKI_F
4.13.5 MEN_ISEKI_F_TOP   4.14.0 MEN_SABAKU   4.15.0 MEN_RIDE   4.15.8 MEN_SABAKU   4.16.0 MEN_KAKERA   4.17.0 MEN_SABAKU
4.17.3 MEN_MURA   4.17.7 MEN_SHIP   4.18.0 WII_SONTYOU   4.18.2 SLA_TYAKURIKU
5.1.0 SLA_TOWER_001   5.1.5 SLA_TOWER_002   5.2.0 SLA_TOWER_100   5.2.1 SLA_TOWER_101   5.2.4 SLA_TOWER_102
5.3.0 SLA_TOWER_200   5.3.1 SLA_TOWER_201   5.3.4 SLA_TOWER_202   5.3.5 SLA_TOWER_203   5.4.0 SLA_TOWER_500
5.4.4 SLA_TOWER_501   5.4.6 SLA_TOWER_502   5.4.9 SLA_TOWER_503   5.5.0 SLA_TOWER_800   5.5.4 SLA_TOWER_801
5.5.5 SLA_TOWER_802   5.5.8 SLA_TOWER_803   5.6.0 SLA_TOWER_TOP   5.7.0 SLA_TOWER_002   5.8.0 SLA_SHIP   5.8.3 WII_SONTYOU
5.8.5 WII_SHIP   5.8.8 BAH_TYAKURIKU
6.1.0 BAH_KAZAN_A   6.2.0 BAH_KAZAN_B   6.3.0 BAH_KAZAN_C   6.4.0 BAH_KAZAN_D   6.5.0 BAH_BOSS   6.6.0 BAH_TYAKURIKU
6.6.1 WII_TYAKURIKU
7.0.1 WII_MURA   7.1.0 WII_TIHOUMURA   7.2.0 WII_SANDO   7.3.0 WII_KYOKUGEN   7.4.0 WII_SONTYOU   7.4.1 WII_SHIP
7.5.0 KB_TYAKURIKU   7.6.0 KB_ZONE_01   7.7.0 KB_ZONE_02   7.8.0 KB_ZONE_03   7.9.0 KB_BOSS   7.10.0 WII_SONTYOU
7.10.1 WII_MURA   7.10.5 WII_SHIP
""".replace("   ", "\n").splitlines() if line.strip()]
END = 8, 0, 0                           # the last boss is beaten; what comes after isn't followed


def next_area(step):
    """The region where the story goes on from this step (chapter, section, step), STONE_MARKER, or None."""
    i = bisect_right([s for s, _ in AREAS], tuple(step))
    return AREAS[i - 1][1] if i and tuple(step) < END else None
