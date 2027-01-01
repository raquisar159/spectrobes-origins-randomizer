# Known addresses in the game's code and memory

One row per known address in *Spectrobes: Origins* (USA, RXXE4Q): its name (ours, not the game's), what it does, how it was found, and
the page or file with the details. This page is the index; the explanations are on the linked pages.

**Looking something up:** `python tools/research/game_code.py find StageMgr` (or an address) prints just the matching rows.

**Adding an address:** explain it on the page it belongs to, then run
`python tools/research/game_code.py add 0xADDRESS Name "what it does" --found "Ghidra" --details "[doc.md](doc.md)"`. That puts the row in the right
section, in address order (`--section Sites` or `"Code caves"` for those). `game_code.py check` lists addresses in `tools/` and `docs/` that have
no row yet, and `check --add` adds a draft row `Unnamed_<address>` for each. Live RAM addresses that tools read also go in
`tools/live/game_ram.py`.

**Names:** letters, digits and `_` only (they become Ghidra labels), `Thing_Action` style, unique.
A `?` at the end of "What it does" means a guess. Crash addresses and hook points are *sites*:
they get a comment in Ghidra, not a name.

**Ghidra:** `tools/research/ghidra/apply_labels.ps1` puts the names of the first four sections into an analysed Ghidra project (functions get
renamed, data gets a label, sites a comment). The HTML comment under each heading tells the script what to do with that section.

**Found by:** *Ghidra* and *disassembly* mean the code was read; *live* means it was seen in the running game's memory. Empty: not recorded.

## Functions
<!-- ghidra: function -->
| Address | Name | What it does | Found by | Details |
|---|---|---|---|---|
| `0x80004000` | dol_Start | where main.dol begins in memory; a build for a real Wii may change nothing below it | main.dol | [real-wii.md](../randomizer/real-wii.md), `randomizer/wii_build.py` |
| `0x80004338` | memcpy | (to, from, size): the game's memory copy | | [archipelago.md](../archipelago/archipelago.md), `randomizer/digflags.py` |
| `0x8000443C` | memset | (address, byte, size): the C library's memset | | [archipelago-world.md](../archipelago/archipelago-world.md) |
| `0x80006A80` | MemPool_CreateAll | creates the game's 28 memory pools from the table at 0x8062F2C0 | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x80006F54` | MemPool_Get | (r3 n) -> memory pool n (0x80695A8C + n x 0xB0); its vtable +0x14 reserves (size, alignment, negative = from the top), +0x18 gives back | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x8000E1F0` | Input_Update | per-frame update of the input manager | disassembly | [controls-and-lab.md](controls-and-lab.md) |
| `0x8000E920` | Input_Get | returns the input manager; its vtable +8(0, 2, 0) gives the controller, whose vtable +0x14(mask) = button pressed this frame (A 0x80, B 0x100) | | [menus.md](menus.md) |
| `0x80030CB4` | Pad_Update | controller update: +4 held, +8 previous, +0xC released, +0x10 pressed, +0x24/+0x28 stick x/y | disassembly | [controls-and-lab.md](controls-and-lab.md) |
| `0x800313D4` | Pad_UpdateSwings | runs the remote's and the Nunchuk's swing check for one controller, then 0x80031CBC (both together) | disassembly + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x80031894` | Pad_FeedMotion | puts new samples in the motion history the swing recognizers read (our name) | Ghidra + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x80031CBC` | Pad_BothSwings | check for remote and Nunchuk swung together, called after the recognizers (our name)? | Ghidra + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x80031DD4` | Pad_AfterBoth | next step of the controller update after Pad_BothSwings; what it does isn't known? | Ghidra + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x80033E50` | StageServer_Ctor | StageServer constructor; vtable 0x8063289C | | [scripts.md](scripts.md) |
| `0x80034778` | Stage_LoadStageListRow | (this, StageList row): checks the entry, then StageList_LoadStage | | [area-warp.md](area-warp.md) |
| `0x80036544` | StageServer_GimmickLinked | StageServer vtable +0x100(n, m): stage object +0x120 -> 0x80167474 | | [scripts.md](scripts.md) |
| `0x80036618` | StageServer_TreasureDug | StageServer vtable +0x88(n): stage object +0x120 -> 0x801676DC (likely) | Ghidra + script use | [scripts.md](scripts.md) |
| `0x80036C60` | StageServer_Get | returns the StageServer (r13-0x1D8C; StageServer.cpp) | Ghidra | [scripts.md](scripts.md) |
| `0x8003A2E8` | SpePointerMgr_ctor | builds the pointer manager: two pointers (0x140 bytes each), stores itself at r13-0x1D7C | Ghidra | [scripts.md](scripts.md) |
| `0x8003ACB8` | SpePointerMgr_Get | Wii Remote pointer manager (`SpePointer.cpp`, r13-0x1D7C, vtable `0x80632DE8`); +0x14(n) = player n's pointer (mgr +0x10 + n*0x140); its mark list is what script condition 0x34 reads | Ghidra | [scripts.md](scripts.md) |
| `0x8003B49C` | Hit_SetFromFile | sets up the collision object from a loaded .HIT | Ghidra | [controls-and-lab.md](controls-and-lab.md) |
| `0x80047004` | Collision_LineTrace | traces a line segment against the area's collision; used by Spawn_StopAtWall | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x800475AC` | Actor_FindByName | looks up an actor by name (a hook inside it at `0x8004760C` doesn't work) | Ghidra | [cheats.md](cheats.md) |
| `0x80058B98` | Body_NameForSkin | (body row, colour number): same choice of one of the six names as 0x801FE608 | Ghidra | |
| `0x8005CDD0` | Actor_GetJointMatrix | joint matrix = `actor + index*0x40 + 0x10`, no range check | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x800664A0` | PaneAnim_Rewind | pane animation: sets its frame to the start value (anim +0x20) and its bound target's (+8 -> +0x10); crashes writing 0x10 if the animation found no pane | | [menus.md](menus.md) |
| `0x80066668` | PaneAnim_Bind | `(anim, pane name, anim resource, layout)`: finds the pane by name and binds the resource's (shared) animation to it; leaves anim +8 = 0 if there is none | | [menus.md](menus.md) |
| `0x80068D24` | WiiRemote_Read | (remote, channel): per-frame Wii Remote read; samples at +0x4478, count since last frame at +0x4470 | disassembly, hook works in play | [controls-and-lab.md](controls-and-lab.md) |
| `0x80069310` | WiiRemote_GetSample | (remote, i): the i-th newest controller sample (0xB0 bytes each, ring of 64) | disassembly | [controls-and-lab.md](controls-and-lab.md) |
| `0x8006AEC4` | Entity_State17Check | entity state +0xC == 0x17, else vtable +0x208 (?) | | [scripts.md](scripts.md) |
| `0x8006C9C0` | Actor_Update | general update of a character: ticks its status effect and sets its speed from it (1.0 normal, 0.5 Slow, 0.0 Freeze) | Ghidra (not seen live) | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x8006CEC8` | Actor_FaceTarget | character method: looks up a target (ids at +0x5A48) and copies its position ? | disassembly | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x8006CF6C` | Actor_UpdateAttackSlots | every frame: switches weapon slots on from the current AttackTable row (bytes 76-83); never checks the weapon count. Also holds the poison damage (`0x8006D950`), which needs a fight | Ghidra + breakpoints | [enemy-data.md](enemy-data.md) |
| `0x8006D950` | Actor_PoisonTick | in Actor_UpdateAttackSlots: poison damage. Effect 3, timer a multiple of 100 and a fight on = lose full health / 20 | disassembly, fits the game | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x8006EE28` | Attack_HitCheck | attack-vs-target hit check; the cross-family crash loop | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x80071EC4` | Weapon_UpdateJoint | every frame: gets the weapon's joint matrix | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x800751E4` | ActionMap_Movement | movement slot test (map, m): flags at +0x130 & slot at +0xFC+4*m; map vtable 0x8063E994 +0x28 | Ghidra (not seen live) | [button-controls.md](../randomizer/button-controls.md) |
| `0x80075C58` | PuppetServer_Update | calls Party_Update; every frame is likely, not measured | | [archipelago-death-link.md](../archipelago/archipelago-death-link.md) |
| `0x80076ADC` | ChildSpot_Set | (obj, on, id): +0x30 = on, +0x34 = on ? id : -1; the child's arrived-at point | | [scripts.md](scripts.md) |
| `0x8007D0B4` | Health_SetCurrent | sets live health (+4), kept between 0 and the maximum; ignored when the lock byte +0x29 is set | | [archipelago-death-link.md](../archipelago/archipelago-death-link.md) |
| `0x8007D108` | Health_Add | adds to live health (negative = damage), kept between the minimum (+0xC) and the maximum (+8); ignored when locked | | [archipelago-death-link.md](../archipelago/archipelago-death-link.md) |
| `0x8007D198` | Health_Kill | takes the whole maximum off live health, unless locked | | [archipelago-death-link.md](../archipelago/archipelago-death-link.md) |
| `0x8007D3A4` | Health_Fraction | health object vtable +0x3C: current / maximum health | Ghidra | [controls-and-lab.md](controls-and-lab.md) |
| `0x8007D56C` | Weapon_BuildWorldShapes | turns hit shapes into 0xC0-byte world shapes (type table `0x80634B18`) | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x8007E270` | PuppetWeapon_Alloc | allocates the 0xBA0-byte weapon objects (`PuppetWeapon.cpp`) | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x8007E3FC` | WeaponContainer_SetSlot | weapon container vtable +0x14: switches a slot on (breakpoint here caught the bad slot) | Ghidra + breakpoint | [enemy-data.md](enemy-data.md) |
| `0x8007EB04` | Vec_FlatDistanceSquared | f1 = (dx squared + dz squared) of positions r3 and r4, without the height | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x80095EDC` | SceneBoot_Update | scene 0's update: hands over to scene 1 (strap) | | [menus.md](menus.md) |
| `0x80095F88` | SceneServer_Ctor | makes the strap scene and keeps it at +0xC; +8 the current scene, +0x10 its number | | [menus.md](menus.md) |
| `0x800961B8` | SceneServer_Create | `(server, scene number)`: makes a game scene by number, jump table 0x806354BC: 1 strap, 2 Disney logo, 4 Nunchuk, 7 Genki, 8 Bink, 12 memory check, 14 title | | [menus.md](menus.md) |
| `0x8009B6B0` | EntityList_Get | returns the party/entity list (r13-0x1C74); +0x168(1) gives slots +4 player, +0xC ?, +0x14 child | Ghidra | [scripts.md](scripts.md) |
| `0x8009C104` | Party_LoadSpectrobes | entity list +0x18: loads the active fighter, the second active fighter and the child (model kinds 3, 4, 5 from table 0x805D2388) | disassembly + memory of a frozen game | [team-slots.md](../randomizer/team-slots.md) |
| `0x8009EB54` | Party_ChildAtSpot | party method +0xC0(child, n): child actor (child +0x14) has +0x7813 set and its +0x188 object (actor +0x4A60) has +0x30 set and +0x34 == n | Ghidra + live | [scripts.md](scripts.md) |
| `0x800A00BC` | Party_InFight | party method (+0x1B4): is the current fight (party +0x2374) set? | disassembly, fits the game | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x800A0230` | Party_GroupEntity | entity i of a group of the party: group n = party + n * 0x34, +0x38 array of entities, +0x3C count; group 1 = the player's side, group 3 = enemies (entity +0x14 = its actor) | Ghidra; group 3 checked in play | [controls-and-lab.md](controls-and-lab.md) |
| `0x800A0F44` | Party_Update | party vtable +0x1CC, called by PuppetServer's update list (0x80075C58); runs Party_SaveHealth | | [archipelago-death-link.md](../archipelago/archipelago-death-link.md) |
| `0x800A0F80` | Party_SaveHealth | party update (via 0x800A0F44, vtable +0x1CC): copies the live health of master and partner into their save records, unless party +0x2260 is set | | [archipelago-death-link.md](../archipelago/archipelago-death-link.md) |
| `0x800A1D48` | Actor_HealthFromRecord | (actor, stat record): sets the actor's maximum and live health from the save record | | [archipelago-death-link.md](../archipelago/archipelago-death-link.md) |
| `0x800A1F08` | Actor_HealthToRecord | (actor, record): writes the actor's live health and second gauge into a character's save record | | [archipelago-death-link.md](../archipelago/archipelago-death-link.md) |
| `0x800A2DB8` | RemoteSwing_Update | the remote's swing check: +0x34 swinging, +0x38 event this frame (1 = vertical, 2 = horizontal), +0x1D01 strong | disassembly + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x800A3850` | RemoteSwing_CheckShake | remote shake: acceleration y above 1.8, below -2.0, above 1.8 again sets +0x21F0 = 2 | Ghidra + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x800A3D5C` | RemoteSwing_Kind | returns +0x21F0 (2 = shake), vtable +0x80 | Ghidra + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x800A3EB4` | NunchukSwing_Update | the Nunchuk's swing check, same idea with its own limits (>1.4 g for 6 samples) | disassembly + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x800A40E8` | NunchukSwing_CheckStart | a Nunchuk swing starts: length above 1.4 for 6 samples, or, while +0x1D02 is 1 (as in the Lab), z above 1.3 for 5 | Ghidra + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x800A4398` | NunchukSwing_Started | returns +0x1D14: a swing started this frame | Ghidra + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x800A6374` | NameList_Find | (object, name): walks the object's list (+0x40, count at list +4; records of 0xA0 bytes at +0x44), returns the index of that name or -1; crashes at 0x800A6398 if +0x40 is 0 (Return in a boss fight); what the list holds: ? | a crash, disassembly | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x800B7828` | StageList_SceneWord | area list files (STAGE/List): the same as Gimmick_SceneWord for a SCENE line there, words from StageSceneWords | disassembly | [formats.md](formats.md) |
| `0x800BAB10` | Item_TreasureKind | kind of an ItemTable row: 1 fossil/mineral pod, 2 mineral, 0 consumable, 3 key item/tool, 4 Kyptos, 6 none (weapons, Lost Memos 1-30) | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x800BAC4C` | TreasureInfo_Property | +0x38; next to it 0x800BAC54 item kind +0x3C, 0x800BAC5C item number +0x40, 0x800BAC3C active | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x800BAC6C` | Treasure_FlagBit1 | dig spot record: bit 1 of its flags (+0x34); no other bit | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x800BAC78` | Treasure_FlagBit0 | dig spot record: bit 0 of its flags (+0x34); no other bit | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x800BAE74` | TreasureSpot_GetRecord | builds dig spot n's record from its TreasureContentsTable row: active +0x30, flags +0x34, property +0x38, kind +0x3C, number +0x40, item row +0x44; rows 0-5, 8, 9 = kind 5 (gimmick, no sparkle); returns 0 (no sparkle, no dig) when any other row holds item 0 or an item without a kind | Ghidra | [logic.md](../randomizer/logic.md), `randomizer/placed_gifts.py`, `randomizer/placed_deposits.py` |
| `0x800BB148` | DigPickup_AddItem | adds the dug item to the inventory (r31 = dig index); runs before the spot is marked dug | | [fossils.md](../randomizer/fossils.md) |
| `0x800BB19C` | DigPickup_AddItem_Call | in DigPickup_AddItem: bl Inventory_AddItem; spot_checks.py hook | | [fossils.md](../randomizer/fossils.md) |
| `0x800BB688` | TreasureMgr_PickUp | dug item n reaches the player: adds the item to the bag (vtable +0x14), then marks the spot dug (vtable +0x10), so a treasureDug event runs after the item is in | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x800D2D8C` | EnemyLevel_Call1 | fight object's constructor sets an enemy's (kind 6) or boss's (kind 7) level; enemy_limit.py hook | disassembly | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x800D3EA4` | CharModel_HideWithoutCosmobile | large character model function: asks whether the player has item 152 (at 0x800D4B6C) and at 0x800D4C9C switches two model parts off without it; probably the Cosmolink and its weapon ? | ppc_dis.py (not seen live) | [key-items.md](key-items.md), item 152 |
| `0x800DBCB0` | Creature_FindByActorName | first CreatureTable row whose actor has this name; also the LearnTable row, so attacks follow the name | Ghidra + Dolphin | [enemy-data.md](enemy-data.md) |
| `0x800DBEB8` | Weapon_BuildFromModel | builds an enemy's weapons from its model resource (`BodyTable[ActorTable bytes 34-35]`) | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x800E357C` | EvolveScreen_FindIcon | finds the icon texture by name; returned null for a missing `vr_ico_*` | crash PC + Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x800EEC60` | Cmd_GoPressed | "Go!" given: movement slot 0, or button slot 33 when the control type is 3 | Ghidra (not seen live) | [button-controls.md](../randomizer/button-controls.md) |
| `0x800EECC8` | Cmd_ComeBackPressed | "Come back!" given: movement slot 1, or button slot 34 when the control type is 3 | Ghidra (not seen live) | [button-controls.md](../randomizer/button-controls.md) |
| `0x800F2CD8` | Player_StickOrFlick | also accepts Nunchuk flicks, but any push of the stick does the same there | Ghidra (not seen live) | [button-controls.md](../randomizer/button-controls.md) |
| `0x800F2E10` | Healing_UseChosen | uses the chosen healing item (heals, takes one); if that was the last, looks through the later places of the healing list for one that is held, then the earlier ones | Ghidra | [formats.md](formats.md) |
| `0x800F35E0` | Player_PetChild | petting the child: Nunchuk left/right (movement slots 3 and 4) close to it ? | Ghidra (not seen live) | [button-controls.md](../randomizer/button-controls.md) |
| `0x800F3A70` | Player_DodgeByNunchuk | dodge roll from a Nunchuk flick (movement slots 3-6), direction turned to the camera | Ghidra (not seen live) | [button-controls.md](../randomizer/button-controls.md) |
| `0x800F400C` | Player_StickDodge | a new push of the stick starts the dodge in some player states ? | Ghidra (not seen live) | [button-controls.md](../randomizer/button-controls.md) |
| `0x800F4AEC` | Player_ShieldPose | starts player state 0xF when movement slot 12 is set: the shield (a fight, a shield equipped) | Ghidra + live | [button-controls.md](../randomizer/button-controls.md) |
| `0x800FCBE8` | NumberDisplay_Init | (display, src): copies a number display's layout and 4 digit panes (ones first) from src +0..+0x10 and 10 digit-texture records (0x1C each) from src +0x14; display is 0x130 bytes | | [menus.md](menus.md) |
| `0x800FCCB8` | NumberDisplay_Set | (display, value): shows value on the display's digit panes (swaps each pane's texture record), hides leading-zero panes | | [menus.md](menus.md) |
| `0x800FD460` | Texture_Set | (picture record, tpl file): what the Lab's picture loading calls for each picture | disassembly + play | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x800FD848` | Pane_SetVisible | (pane, on): sets bit 0 of the layout pane's flag byte +0xBB; the pane's alpha is +0xB8 | | [menus.md](menus.md) |
| `0x800FD960` | LayoutCtl_CreateScreen | `(out, id)`: builds menu/HUD screen number `id` (`LayoutUserController.cpp`, a switch of ~105 screens): 0x42 pause menu, 0xA save-file list, 1 title screen | Ghidra + live | [menus.md](menus.md) |
| `0x8010BAB0` | ItemModel_Ctor | (object, item model, r5, r6): a pickup's model object: +0x50 its model, +0x54 / +0x58 two spare ones made if r6 / r5 isn't 0 (every caller passes 0), +0x5C the item model, +0x60 file attached, +0x61 visible | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x8010BED0` | ItemModel_SetAlpha | (object, 0-255): how solid a pickup is drawn, for fading out; the game does only the model at +0x50, dig_models replaces it to do +0x54 too | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x8010BF44` | ItemContext_BindModel | attaches a loaded pickup model to an object by index; nothing is shown if it isn't loaded | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x8010BFC4` | ItemModel_WhichPart | li r5,0: which model inside a pickup's file the object's first model is (a shield's: its centre); 0x8010BFFC is the same for the second | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x8010BFFC` | ItemModel_WhichPart2 | li r5,0: which model inside the file the spare model at +0x54 is; dig_models makes it 1 (a shield's disc) | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x8010C1E4` | ItemModel_Pass2 | in the draw routine 0x8010C094: li r6,7, the pass the spare model at +0x54 is drawn in; dig_models makes it 1, as the first model's (0x8010C10C) | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x8010C1EC` | ItemModel_Order2 | li r7,38: the spare model's place in the drawing order (equal ones: first added, first drawn); dig_models makes it 23, as the first model's (0x8010C110) | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x8010C46C` | ItemModel_NameOf | ItemModel index -> name | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x8010C470` | ItemModel_NameOf_Rest | second instruction of ItemModel_NameOf; dig_models' name hook goes back here for the game's own models | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x8010C480` | ItemModel_IndexOf | ItemModel name -> index | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x8010C500` | ItemModel_LoadFile | loads DATA/ITEM/<name>.brres (0x8010C5EC: the background version) | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x8010C93C` | ItemModelServer_Get | the object that holds the loaded pickup models | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x80110C74` | Gimmick_ParseScene | reads a SCENE line of a gimmick list file into the gimmick's record: p1-p7 = 0-6 at +0x150, transparent = byte +0x154 (for the whole gimmick), shadow +5, water +6, bloom +7 | disassembly | [formats.md](formats.md) |
| `0x80110F90` | Gimmick_SceneWord | gimmick list files (STAGE/Gimmick/List): turns a word after a SCENE model into its place in GimmickSceneWords | disassembly | [formats.md](formats.md) |
| `0x80118F70` | TreasureEffect_Spawn | starts an effect by index from the name table at 0x8063B8E0 | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x8011DC90` | Training_End | Incubator Room training, last step: cancelled (+0x9BC = 1) keeps the gear in the room, trained calls Room_UseUpGear | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x8011E230` | Training_Result | Incubator Room training, result step: on a success adds the XP between this level and the next (one level; none at 100) | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x8011E9DC` | Training_Roll | Incubator Room training: random 0-1 below 0.5 (gear without property), 0.7 (same property as the Spectrobe) or 0.3 (different); limits at r2-0x67D4, -0x67D0, -0x67CC | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x8011F368` | Room_EatMineral | one bite: r3 = the room's mineral list, r5:r6 = mineral id, r7:r8 = Spectrobe id; gives XP and bonuses, shows the numbers, takes the mineral away; returns 1 if eaten | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x8011FAAC` | Room_DropMineral | puts a mineral on the floor; with 30 there the oldest goes back in the bag first (`cmplwi 30` at `0x8011FB00`) | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x8011FF64` | Room_PickUpMineral | Rallen takes a mineral back into the bag | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x80120600` | Room_MineralAt | mineral object number r4 of the list, or 0 | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x801206B0` | Room_FindMineral | mineral object with id r5:r6, or 0 | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x801207C4` | Room_MayEat | may Spectrobe r7:r8 eat mineral r5:r6 (asks `0x80120840`) | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x80120840` | Room_MayEatCheck | level 100, bonus caps and the Evolve Mineral's conditions | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x80120CEC` | Room_ReturnMinerals | leaving the Incubator room: puts every mineral on the floor back in the bag, with the kind as bag number (the game's mistake: kinds 8, 9, 10 are bag numbers 10, 8, 9) | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x80120D44` | Room_ReturnMinerals_Kind | in it: `mr r31,r3`, r3 = the kind, r31 = what goes in the bag; fixes.py calls its cave here | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x80120F14` | Room_KindToBag | a mineral's kind in the room (r4) -> its number in the bag (r3); 8, 9, 10 -> 10, 8, 9, the rest stays | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x8012126C` | Room_TakeInHand | the mineral chosen for dropping: r4 = bag number; from 0x80121324 it is turned into the room's kind (8, 9, 10 -> 9, 10, 8), the opposite of Room_KindToBag | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x80128080` | Pad_DirRepeat | (obj, how, dir): a direction pressed with key repeat (controller +0x18); obj +4 = controller; how 0 D-pad, 1 stick, 2 either; dir 0 up 1 down 2 right 3 left (Wii Remote bits 8/4/2/1) | | [menus.md](menus.md) |
| `0x8012A304` | CosmoScene_OpenTopMenu | builds screen 0x42 and stores it at scene +0x34, then opens it at option 0 | Ghidra | [menus.md](menus.md) |
| `0x8012A4A8` | CosmoScene_TopMenuResult | scene state (LayoutSceneCosmo): reads the pause menu result (+0x3C): 1-6 open option 0-5 (Line Up ... System Settings), 7 closes | Ghidra | [menus.md](menus.md) |
| `0x8012C97C` | SceneTitle_Ctor | the title scene, vtable 0x8063C2F8 | | [menus.md](menus.md) |
| `0x8012CE10` | SceneTitle_Update | the title scene's update | | [menus.md](menus.md) |
| `0x8012E880` | Db_ActorRow | ActorTable row getter: &row -> pointer to the 56-byte entry (CreatureTable row word 0 is passed to it) | disassembly (ppc_dis.py) | [enemy-data.md](enemy-data.md) |
| `0x8012E960` | BodyTable_Row | returns a row of BodyTable (96 bytes: six file names of 16 bytes, one for each colour number) | Ghidra | |
| `0x8012EA74` | Db_CreatureRow | CreatureTable row getter: &row -> pointer to the 56-byte row (DbTableDirectory +0xB4 pointer, +0xB8 count); used by addEnemyAroundPlayer for its creature arg | disassembly (ppc_dis.py) | [enemy-data.md](enemy-data.md) |
| `0x8012EB34` | Skill_Row | skill number -> its 8-byte row: text u32, amount u16, kind u16 (skill 10 = 30) | Ghidra + live | [enemy-data.md](enemy-data.md) |
| `0x8012EBF4` | GearTable_Row | row of GearTable (20 bytes: property at +0xC, 0 for Clear) | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x8012ECD4` | ItemTable_GetRow | returns an ItemTable row by its number | | [fossils.md](../randomizer/fossils.md) |
| `0x8012ED44` | Db_KeyTableRow | (&n): row n of DB KeyTable (260 rows, u32 string id each: the developers' key names, key k = row k-1), or null past the end | main.dol disassembly | [archipelago.md](../archipelago/archipelago.md) |
| `0x8012EFC8` | ScriptTable_GetRow | (&area): the DB/ScriptTable row (36 bytes) for an area number; row +0 = StageList row to load | | [area-warp.md](area-warp.md) |
| `0x8012F118` | StageTable_GetRow | DB/StageTable row by number (40 bytes; +4 planet, +8 picture name) | Ghidra | [area-warp.md](area-warp.md) |
| `0x8012F188` | StoneTable_Count | StoneTable row count (DB directory +0x318) | | [scripts.md](scripts.md) |
| `0x8012F1C8` | TalkCount_Get | returns the count at 0x806A7860 (bound for talkHeard) | | [scripts.md](scripts.md) |
| `0x8012F2A8` | TreasureContents_Row | (pointer to a row number) -> address of that TreasureContentsTable row (16 bytes, +0xC ItemTable row); a number outside the table gives row 0 | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x8012F308` | MenuTitle_Get | `(r13-28896)`: the pause menu's own title text ("Cosmo Menu") | main.dol + live | [menus.md](menus.md) |
| `0x8012F38C` | Message_Get | `(&id)`: text of a MessageTable message (row id -> StringTable id), "message" if missing | Ghidra | [menus.md](menus.md) |
| `0x8012F3F4` | String_Get | returns the text of the string id that r3 points to | disassembly | ? |
| `0x8012F4EC` | Language_Get | current language index (r13-0x7668); picks `us`/`de`/... layout folders | Ghidra | [menus.md](menus.md) |
| `0x8012F678` | Profile_Create | builds the game-data object (Profile.cpp, vtable 0x8063C518) that Game_Get returns; at `0x8012FA68` points its story lines and flag bit sets at the save (save-side object = this + 0xC) | Ghidra | [scripts.md](scripts.md), [archipelago.md](../archipelago/archipelago.md) |
| `0x8012FB34` | Profile_LastBitSetInit | in Profile_Create: the last bl BitSet_Init (set 1; r30 = the profile); digflags.py sends it to its cave, which also gives set 4 (profile + 0xF0) its storage | | [archipelago.md](../archipelago/archipelago.md), `randomizer/digflags.py` |
| `0x80130C88` | BitSet_Init | flag bit set object (12 bytes): (set, save pointer, &size in bytes) | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x80130D40` | InvRecord_Kind | inventory record's kind from its ItemTable row: 1 weapon (+0x2C), 2 +0x30, 3 +0x34, 5 +0x3C, 4 +0x38, 6 +0x40, 7 +0x44, else 0 | Ghidra | [formats.md](formats.md) |
| `0x80130DF4` | InvRecord_KindRow | inventory record's row in its kind's table (e.g. ArmTable row for a weapon) | Ghidra | [formats.md](formats.md) |
| `0x80130EA8` | WeaponList_Link | Profile_Create: links weapon-list record a to save +0x1314 + 4a and to its inventory record | Ghidra | [formats.md](formats.md) |
| `0x801312C4` | Profile_Backup | copies the live save data (0x87F8 bytes) to the backup that Retry uses; called on every area change (0x80218C44, also 0x8021C9A4, 0x803C6A3C) | | [archipelago.md](../archipelago/archipelago.md), `randomizer/digflags.py` |
| `0x801312D8` | Profile_Backup_Copy | last word of Profile_Backup: b memcpy; digflags.py sends it to its cave, which copies the dig-spot flags too | | [archipelago.md](../archipelago/archipelago.md), `randomizer/digflags.py` |
| `0x801312DC` | Profile_Restore | copies the backup over the live save data; only caller: Retry (0x803D00B8) (item counts and the dug counter go back) | | [archipelago.md](../archipelago/archipelago.md), `randomizer/digflags.py` |
| `0x801312E4` | Profile_Restore_Size | Profile_Restore: addi r5,r4,-0x7808 with r4 = 0x10000: the size of the save data, 0x87F8 | disassembly | [archipelago.md](../archipelago/archipelago.md), `randomizer/retry_keep.py` |
| `0x801312E8` | Profile_Restore_Live | Profile_Restore: loads the live save data pointer, r13-6724 (the backup pointer is r13-6720) | disassembly | [archipelago.md](../archipelago/archipelago.md), `randomizer/retry_keep.py` |
| `0x801312F0` | Profile_Restore_Copy | last word of Profile_Restore: b memcpy; digflags.py hook, as at 0x801312D8 | | [archipelago.md](../archipelago/archipelago.md), `randomizer/digflags.py` |
| `0x80131318` | Save_WriteBlock | copies the 0x87F8-byte game data into the save file at +0x04 (log book at +0xA66 is inside it); called by Save_BuildFile | Ghidra | [logbook.md](logbook.md) |
| `0x801313F8` | Game_Get | returns the global game-data object (Spectrobe storage = its vtable +0x5C) | Ghidra | [card-codes.md](card-codes.md) |
| `0x801317F0` | Profile_SpectrobeGroups | game data method +0x70: returns +0x1774, the Spectrobe groups: get(0) = child slots 0-5, get(1) = adult slots 6-11 | Ghidra | [scripts.md](scripts.md) |
| `0x801319D0` | Room_UseUpGear | empties an Incubator Room's gear slot without giving the gear back (room vtable 0x8063C5C4 +0x3C) | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x801319FC` | Room_TakeOutGear | takes the gear out of an Incubator Room, back to the inventory (vtable +0x38) | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x80131A7C` | Room_PlaceGear | puts a gear in an Incubator Room and takes it out of the inventory (vtable +0x34) | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x80131FDC` | SpectrobeGroups_Get | groups +0x10(key): key 0 -> child group (+8), 1 -> adult group (+0x10), else 0 | Ghidra | [scripts.md](scripts.md) |
| `0x80132078` | Human_AddXP | Rallen's and Jeena's method (vtable 0x8063C6E4 slot 0x58): experience, level-ups | disassembly | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x80132590` | SpectrobeStorage_AddBoxes | sets the number of storage boxes (save data +0x6B44, at most 20) | disassembly | [archipelago.md](../archipelago/archipelago.md), `randomizer/retry_keep.py` |
| `0x801325C4` | SpectrobeStorage_Swap | storage +0x60: swaps two places, both place words and both records' +0xC8 | Ghidra | [team-slots.md](../randomizer/team-slots.md) |
| `0x8013269C` | SpectrobeStorage_SlotRecord | storage +0x28(slot): record index in that slot (save +0x8354 + slot*4, stored as index+1); records (save +0x1A24, 0xCC each) keep their slot at +0xC8 | Ghidra + saves | [scripts.md](scripts.md) |
| `0x801327A8` | Spectrobe_StorageCreate | makes a new Spectrobe in the storage (creature row, skin, level) and sets its log book bit at once; -1 if there is no free place | Ghidra | [logbook.md](logbook.md) |
| `0x80132978` | SpectrobeStorage_FirstFreeBox | storage +0x48: first free Incubator place (12 on, open boxes only) | Ghidra | [team-slots.md](../randomizer/team-slots.md) |
| `0x8013301C` | Spectrobe_Evolve | changes a Spectrobe into its next form and sets the new form's log book bit | Ghidra | [logbook.md](logbook.md) |
| `0x801331DC` | Spectrobe_AddXP_Method | Spectrobe object's own add-XP method, the one a fight's end calls | Ghidra | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x801338A8` | Inventory_AddOne | inventory +0x18(*row): adds one item, by the row's kind and its number in that kind's table, to the record that kind's list holds for that number (so rows sharing a link count as the last of them) | ppc_dis.py | [formats.md](formats.md) |
| `0x80133A48` | WeaponRecord_Add | weapon record +0x64: adds to the inventory entry's count now (max) and count ever got | Ghidra | [formats.md](formats.md) |
| `0x80133A58` | InvEntry_Add | adds *r4 to an inventory record's count now and count ever got, at most *r5 (r3 = record); the shared end of every item kind's add | ppc_dis.py | [formats.md](formats.md) |
| `0x80133BE8` | InvRecord_Count | inventory record: count now (save entry +4); Item_Have reads this | Ghidra | [formats.md](formats.md) |
| `0x80133C6C` | CleanStones_Add | cleaned-fossil list (profile+0xFA0, 40 places, all in the save data): makes a Spectrobe in the first free place; returns its index, -1 if full | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x80133DD0` | ToolList_Add | gives a tool item (ItemTable kind 7, e.g. 152): sets its count to 1 only if it is 0, so giving it again changes nothing | ppc_dis.py (not seen live) | [key-items.md](key-items.md), item 152 |
| `0x80133E30` | Inventory_TakeByKind | inventory +0x1C(row): by the row's kind calls its list's take/use method (weapons: weapon list +0x24) (name is ours, likely) | Ghidra | [formats.md](formats.md) |
| `0x80133FA0` | WeaponRecord_Take | weapon record +0x68: takes from the inventory entry's count now if it has enough | Ghidra | [formats.md](formats.md) |
| `0x80133FAC` | InvEntry_Take | takes n from an inventory entry's count now, only if it has that many (returns 1/0); the shared end of every item kind's take | ppc_dis.py | [logic.md](../randomizer/logic.md) |
| `0x80134078` | ToolList_Remove | takes a tool item (kind 7): clears its count | ppc_dis.py (not seen live) | [key-items.md](key-items.md), item 152 |
| `0x8013426C` | InvRecord_EverGot | inventory record: count ever obtained (save entry +8) | Ghidra | [formats.md](formats.md) |
| `0x80134DD4` | HealingPlace_Count | in the healing list's place method +0x20 (count now): reads the record's vtable; crashed here when a place was empty | crash in play | [formats.md](formats.md) |
| `0x801357CC` | Stage_PlanetOfArea | StageTable byte +5 of the current area (the planet, also for a ship's area?) | Ghidra | [area-warp.md](area-warp.md) |
| `0x80135828` | SaveSide_Set8 | save-side vtable +0x3C: returns flag set 8 (this + 0x114); no caller found | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x80135830` | SaveSide_Set7 | save-side vtable +0x34: returns flag set 7, tutorials shown (this + 0x108) | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x80135838` | SaveSide_Set6 | save-side vtable +0x38: returns flag set 6, talks heard (this + 0xFC) | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x80135840` | SaveSide_Set3 | save-side vtable +0x30: returns flag set 3, keys (this + 0xD8) | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x80135848` | SaveSide_Set2 | save-side vtable +0x2C: returns flag set 2, card codes used (this + 0xCC) | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x80135850` | SaveSide_Set1 | save-side vtable +0x28: returns flag set 1, Spectrobe forms picked in the Database at save points (this + 0xC0) | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x80135858` | SaveSide_Set0 | save-side vtable +0x24: returns flag set 0, log book (this + 0xB4) | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x80135860` | SaveSide_FlagSet | save-side vtable +0x14(&n): flag bit set n = this + 0xB4 + 12n (0 log book, 1 Database forms, 2 card codes, 3 keys, 6 talks, 7 tutorials, 8 unused?; 4 and 5 are never given storage by the game; digflags.py gives 4 the dig-spot flags) | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x8013589C` | SaveSide_StoryLine | save-side vtable +0x20(&n): story line n's 8-byte wrapper (this + 0x1C + 8n); +0x14 reads its step | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x80135D28` | BitSet_Clear | bit set vtable +0x1C(&n): turns bit n off; ignored when n >= the size | | [archipelago.md](../archipelago/archipelago.md) |
| `0x80135D5C` | BitSet_Set | bit set vtable +0x18(&n): turns bit n on; ignored when n >= the size | | [archipelago.md](../archipelago/archipelago.md) |
| `0x80135D90` | BitSet_Test | bit set vtable +0x14(&n): 1 if bit n is on; 0 when n >= the set's size (+8, in bits) | | [archipelago.md](../archipelago/archipelago.md) |
| `0x8013600C` | AdultGroup_GetForLoad | adult group +0xC(i): same code as 0x80136094; i = -1 (nobody) passes its signed check (`0x8013601C`, there `0x801360A4`) and reads place 5 | Ghidra + memory of a frozen game | [team-slots.md](../randomizer/team-slots.md) |
| `0x80136094` | AdultGroup_Get | adult group +0x10(i): Spectrobe in slot i+6 (6-11); count (+0x14) is 6 | Ghidra | [scripts.md](scripts.md) |
| `0x80136234` | AdultGroup_Record | adult group +0x24(i): record number in place i+6; checks nothing, so i = -1 (nobody) reads place 5: second cause of the place-5 freeze | Ghidra + fix seen in play | [team-slots.md](../randomizer/team-slots.md) |
| `0x8013640C` | AdultGroup_Swap | battle group: swaps two of its places; adds 6 to both numbers without a check, but only gets real ones | Ghidra | [team-slots.md](../randomizer/team-slots.md) |
| `0x80136590` | AdultGroup_Active | adult group +0x1C(k): active fighter k (0 or 1) as 0-5, -1 = nobody | Ghidra + live | [team-slots.md](../randomizer/team-slots.md) |
| `0x801366E0` | ChildGroup_Get | child group +0x10(i): Spectrobe in slot i (0-5), via SpectrobeStorage_SlotRecord; count (+0x14) is 6 | Ghidra | [scripts.md](scripts.md) |
| `0x801368C8` | ChildGroup_Add | child group +0x34: puts a child into the first free place of 0-5; asks no lock | Ghidra | [team-slots.md](../randomizer/team-slots.md) |
| `0x80136BA0` | ChildGroup_Active | child group +0x1C(0): the active child's place; seen going 0-4 with the quick menu | Ghidra + live | [team-slots.md](../randomizer/team-slots.md) |
| `0x80137F74` | Entity_IsAlive | entity list +0x50 has it, then +0x64 (?) | | [scripts.md](scripts.md) |
| `0x801387A4` | Actor_ActionIs | actor's current action id (+0x34 -> +0x188 -> +0xC) == n; used with 6/13/16 on the player, 0x1A on enemies | | [scripts.md](scripts.md) |
| `0x8013897C` | Entity_IsHidden | entity slot hidden/away check, 0 = shown (script conditions 0x4D, 0x4E) | | [scripts.md](scripts.md) |
| `0x80138ED8` | Entity_Player | entity slot +4: the player (master) | Ghidra | [scripts.md](scripts.md) |
| `0x80138F48` | Entity_BattleSpectrobe | the battle Spectrobe's entity slot (+0xC) (script condition 0x4E) | | [scripts.md](scripts.md) |
| `0x80138F80` | Entity_Child | entity slot +0x14: the following child Spectrobe | Ghidra | [scripts.md](scripts.md) |
| `0x801397E0` | Entity_Find | looks an entity up in EntityList by (id, kind) (kind 3 = enemy actor) | | [scripts.md](scripts.md) |
| `0x8013BC18` | PadSetup_PointerRadius | start-up: loads the play radius 0.07 and sets it for every remote (pad manager's method +0x20) | disassembly | [button-controls.md](../randomizer/button-controls.md) |
| `0x8013C0C8` | Script_debugAlert | script command 0x15 `debugAlert`: DebugAlert(event, 180), empty in this build | Ghidra | [scripts.md](scripts.md) |
| `0x8013DC40` | Script_addEnemyAroundPlayer | script command 0x1F `addEnemyAroundPlayer` | Ghidra | [scripts.md](scripts.md) |
| `0x8013DD44` | Script_addEnemyAroundEnemy | script command 0x20 `addEnemyAroundEnemy` | Ghidra | [scripts.md](scripts.md) |
| `0x8013DEB4` | Script_addEnemyToPoint_cmd | script command 0x21 `addEnemyToPoint` (the script built-in itself; 0x803B6A44 is a different, enemy-side function) | Ghidra | [scripts.md](scripts.md) |
| `0x8013DFC0` | Script_addEnemyAroundPoint | script command 0x2B `addEnemyAroundPoint` | Ghidra | [scripts.md](scripts.md) |
| `0x8013E0C4` | Script_addEnemyToPointAtRandom | script command 0x22 `addEnemyToPointAtRandom` | Ghidra | [scripts.md](scripts.md) |
| `0x8013E1CC` | Script_reserveEnemy | script command 0x23 `reserveEnemy` | Ghidra | [scripts.md](scripts.md) |
| `0x8013E27C` | Script_popEnemy | script command 0x24 `popEnemy` | Ghidra | [scripts.md](scripts.md) |
| `0x8013E364` | Script_changeEnemyThink | script command 0x2D `changeEnemyThink` | Ghidra | [scripts.md](scripts.md) |
| `0x8013E3F0` | Script_changeEnemyLevel | script command 0x48 `changeEnemyLevel` | Ghidra | [scripts.md](scripts.md) |
| `0x8013E464` | Script_startBattle | script command 0x3C `startBattle` | Ghidra | [scripts.md](scripts.md) |
| `0x8013E4CC` | Script_startChallenge | script command 0x4C `startChallenge` | Ghidra | [scripts.md](scripts.md) |
| `0x8013E528` | Script_aroundCircle | script command 0x50 `aroundCircle` | Ghidra | [scripts.md](scripts.md) |
| `0x8013E578` | Script_aroundFan | script command 0x51 `aroundFan` | Ghidra | [scripts.md](scripts.md) |
| `0x8013E5E0` | Script_killEnemy | script command 0x52 `killEnemy` | Ghidra | [scripts.md](scripts.md) |
| `0x8013E640` | Script_killAllEnemy | script command 0x53 `killAllEnemy` | Ghidra | [scripts.md](scripts.md) |
| `0x8013E68C` | ScriptCond_false2E | script condition 0x2E `false2E`: returns 0 | Ghidra | [scripts.md](scripts.md) |
| `0x8013E6C0` | ScriptCond_enemyAction1A | script condition 0x31 `enemyAction1A`: enemy h's action id == 0x1A (via `0x8026C46C`) | Ghidra | [scripts.md](scripts.md) |
| `0x8013E758` | ScriptCond_enemyDead | script condition 0x2F `enemyDead` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8013E7F0` | ScriptCond_enemyHpEmpty | script condition 0x30 `enemyHpEmpty`: enemy byte +0x78 (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8013E8BC` | ScriptCond_enemyFartherThan | script condition 0x3E `enemyFartherThan` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8013E9C4` | ScriptCond_enemyNearerThan | script condition 0x3F `enemyNearerThan` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8013EA98` | ScriptCond_enemyActive | script condition 0x41 `enemyActive`: enemy state +0x28 == 4 | Ghidra | [scripts.md](scripts.md) |
| `0x8013EB3C` | ScriptCond_enemyCountEq | script condition 0x43 `enemyCount==` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8013EBA8` | ScriptCond_enemyCountLt | script condition 0x44 `enemyCount<` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8013EC14` | ScriptCond_enemyCountGt | script condition 0x45 `enemyCount>` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8013EC74` | ScriptCond_inBattle | script condition 0x66 `inBattle`: battle object busy (likely) | | [scripts.md](scripts.md) |
| `0x8013FA40` | Script_DebugPrint | printf-style debug print every built-in calls with its name, e.g. addItem( %d ) | Ghidra | [scripts.md](scripts.md) |
| `0x80140344` | Script_Update | a script's frame, first half: checks and runs its events (0x80140B60), then its forks' | Ghidra | [scripts.md](scripts.md) |
| `0x801403E0` | Script_Frame_RunQueue | the only call of Script_RunQueue, every script every frame; itemboxes.py hook (opens the next waiting box) | Ghidra | [logic.md](../randomizer/logic.md), `randomizer/itemboxes.py` |
| `0x80140464` | Script_IsReady | a script's parts are loaded and ready (?) | | [scripts.md](scripts.md) |
| `0x801404F0` | Script_IsReadyFlag | a script's flag +0x6E8 set, ready, flag +0x6F0 clear (meaning?) | Ghidra | [scripts.md](scripts.md) |
| `0x80140548` | Script_IsBusy | the stage script has something in progress: `+0x6E9`, `+0x50` queue, `+0x640` wait, `+0x6CC` forks (used by `scriptIdle`) | Ghidra | [scripts.md](scripts.md) |
| `0x801405B8` | Script_CanUnload | are the script's command queue (+0x50) and its forks (+0x6CC) finished? asked by the state 5 handler | Ghidra | [area-warp.md](area-warp.md) |
| `0x801406E4` | Script_SetStarted | sets a script's bytes +0x6E8 and +0x6E9 | | [scripts.md](scripts.md) |
| `0x801406F4` | Script_SetState1 | script state +0x6EC = 1: sets +0x6F0, Mode_Scratchpad +0x1C += 1 | | [scripts.md](scripts.md) |
| `0x80140758` | Script_SetState0 | script state +0x6EC = 0: Mode_Scratchpad +0x1C -= 1 | | [scripts.md](scripts.md) |
| `0x801407B4` | Script_SetState2 | script state +0x6EC = 2: sets +0x6F0, Mode_Scratchpad +0x20 += 1 | | [scripts.md](scripts.md) |
| `0x80140B60` | Script_CheckEvents | calls Script_EvalConditions, then goes through the events in order and runs those whose condition held | Ghidra | [scripts.md](scripts.md) |
| `0x80140CE0` | Script_RunBlock | runs every command of a block at once; most only queue a request (0x80140D68 per command) | Ghidra | [scripts.md](scripts.md) |
| `0x8014198C` | Script_Load | loads a compiled script: names, then sections A, B, conditions, commands, blocks, events (counts from the 7-word header) | Ghidra | [scripts.md](scripts.md) |
| `0x80141C9C` | Script_ReadWord | reads the next u32 of a script's code (-1 past the end) | Ghidra | [scripts.md](scripts.md) |
| `0x80141CD0` | Script_ParseA | script section A: (kind, count); kind 0 makes count enemy handles | Ghidra | [scripts.md](scripts.md) |
| `0x80141EF0` | Script_ParseCondition | switch on condition opcode 0x00-0x66: reads its args, builds the condition object | Ghidra | [scripts.md](scripts.md) |
| `0x80143D98` | Script_ParseCommand | switch on command opcode 0x00-0x5E: reads its args, builds the command object (the built-ins) | Ghidra | [scripts.md](scripts.md) |
| `0x801459F4` | Script_ParseBlock | script block: count, then command indexes | Ghidra | [scripts.md](scripts.md) |
| `0x80145A84` | Script_ParseEvent | script event: (event id, condition index, block index) | Ghidra | [scripts.md](scripts.md) |
| `0x80145FD8` | ScriptParser_MapInsert | event id to entry map of the script parser (enableEvent +0x28, disableEvent +0x34, eventEnabled +0x40): keeps the first entry of an id, ignores later ones | Ghidra | [scripts.md](scripts.md) |
| `0x8014617C` | ScriptParser_MapFind | finds an event id in one of those maps; Script_ParseEvent links the entry found to its event | Ghidra | [scripts.md](scripts.md) |
| `0x80146310` | ScriptCond_false | script condition 0x01 `false` (also 0x1F 0x21 0x25 0x26 0x4F 0x54-0x56): returns 0 | Ghidra | [scripts.md](scripts.md) |
| `0x80146318` | ScriptCond_true | script condition 0x00 `true`: returns 1 | Ghidra | [scripts.md](scripts.md) |
| `0x80146454` | Script_addActor | script command 0x0A `addActor(partner, stand, ?)`: puts a talk partner on a stand (STG section 5) | Ghidra | [scripts.md](scripts.md) |
| `0x80146524` | Script_moveActor | script command 0x12 `moveActor(partner, stand)`: moves a talk partner to another stand | Ghidra | [scripts.md](scripts.md) |
| `0x80146624` | Script_bindTalk | script command 0x0B `bindTalk` | Ghidra | [scripts.md](scripts.md) |
| `0x801466D0` | Script_bindTalkAuto | script command 0x25 `bindTalkAuto` | Ghidra | [scripts.md](scripts.md) |
| `0x801467AC` | Script_bindTalkArea | script command 0x26 `bindTalkArea` | Ghidra | [scripts.md](scripts.md) |
| `0x8014684C` | Script_unbindTalk | script command 0x29 `unbindTalk` | Ghidra | [scripts.md](scripts.md) |
| `0x801468E0` | Script_sleepActor | script command 0x17 `sleepActor` | Ghidra | [scripts.md](scripts.md) |
| `0x801469B4` | Script_wakeupActor | script command 0x18 `wakeupActor` | Ghidra | [scripts.md](scripts.md) |
| `0x80146A54` | Script_changeActorThink | script command 0x27 `changeActorThink` | Ghidra | [scripts.md](scripts.md) |
| `0x80146AE8` | Script_pushNPCTask | script command 0x4E `pushNPCTask` | Ghidra | [scripts.md](scripts.md) |
| `0x80146B7C` | Script_clearNPCTask | script command 0x4F `clearNPCTask` | Ghidra | [scripts.md](scripts.md) |
| `0x80146C10` | ScriptCond_talkHeard | script condition 0x17 `talkHeard`: talk n heard before (game-data set 6) | Ghidra + script use | [scripts.md](scripts.md) |
| `0x80146CEC` | ScriptCond_talkEnded | script condition 0x18 `talkEnded` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x80146D78` | ScriptCond_talkedTo | script condition 0x19 `talkedTo`: a talk with h just ended (record +0x55) | Ghidra + live | [scripts.md](scripts.md) |
| `0x80146E00` | ScriptCond_actorAsleep | script condition 0x20 `actorAsleep`: partner h asleep, can't be talked to (record +0x5C) | Ghidra + live | [scripts.md](scripts.md) |
| `0x801472C0` | Script_WaitActive | is the wait record's wait (kind at +4) still running? kinds 1, 2, 4, 5, 0x15, 0x16, 0x1A, 0x23, 0x2B, 0x3E, 0x53; any other: no | | [logic.md](../randomizer/logic.md), `randomizer/itemboxes.py` |
| `0x80147434` | Script_ClearWait | wait kind = 0: the request is finished at once | | [logic.md](../randomizer/logic.md), `randomizer/itemboxes.py` |
| `0x80147544` | Script_WaitFork | wait kind 5: until the script it started (fork) is idle (Script_IsBusy) | Ghidra | [scripts.md](scripts.md) |
| `0x8014784C` | Script_EvalConditions | works out every condition of a script once a frame and stores the results, before any event runs | Ghidra | [scripts.md](scripts.md) |
| `0x80148DAC` | Script_ChangeArea | script built-in: pending area (entrance 0), then event `0x19` | Ghidra | [area-warp.md](area-warp.md) |
| `0x801490B4` | Script_DoRepeatEvent | runner handler for kind 18: sets the event's byte +0x10 (enabled) to 1 | | [scripts.md](scripts.md) |
| `0x80149374` | Script_DoModeAndWait | runner handler that posts mode event 0x1D and waits (kind 0x16) until mode 0xE has finished; not usable during an area load (see `Script_IsBusy`) | | [logic.md](../randomizer/logic.md), `randomizer/itemboxes.py` |
| `0x8014A084` | AddItemQueue_Apply | queue kind 0x3A (addItem): adds one of the row to the inventory; rows 155-158 (Expansion Cubes) also raise the storage box count; never waits | disassembly | [archipelago.md](../archipelago/archipelago.md), `randomizer/retry_keep.py` |
| `0x8014A258` | Script_DoItemBox | runner handler for kind 0x3D (item box): takes the oldest queued row, puts it on the Mode_Scratchpad (+0xC), holds mode event 0x21; no wait, so a second box replaces the first | | [logic.md](../randomizer/logic.md), `randomizer/itemboxes.py` |
| `0x8014A274` | Script_DoItemBox_HaveServer | in Script_DoItemBox: bl 0x802BB704 (is there a mode server?); itemboxes.py hook: 0 = don't open the box now | Ghidra | [logic.md](../randomizer/logic.md), `randomizer/itemboxes.py` |
| `0x8014A3CC` | AddCleanStoneQueue_Apply | queue kind 0x42 (addCleanStone): makes the Spectrobe of a cleaned fossil and stores it; a message instead if the storage is full | disassembly | [archipelago.md](../archipelago/archipelago.md), `randomizer/retry_keep.py` |
| `0x8014A45C` | AddCleanStoneQueue_Full | AddCleanStoneQueue_Apply, no free place: bl LayoutCtl_CreateScreen (screen 0x4B); hooked by retry_keep.py: no screen while the backup is swapped in | disassembly | [archipelago.md](../archipelago/archipelago.md), `randomizer/retry_keep.py` |
| `0x8014A4C4` | FlagQueue_Apply | takes one queued flag change (GameData_SetFlag) and sets or clears bit n in SaveSide_FlagSet(set); set and n are u32, no limit check here (name is ours) | | [archipelago.md](../archipelago/archipelago.md) |
| `0x8014A4E4` | FlagQueue_Apply_GameGet | FlagQueue_Apply: bl Game_Get, right after the request (set, n, on) is at r1+16; hooked by retry_keep.py (n = 4095 swaps the save data and its backup) | disassembly | [archipelago.md](../archipelago/archipelago.md), `randomizer/retry_keep.py` |
| `0x8014A554` | FlagQueue_Apply_End | FlagQueue_Apply's end: clears the wait (the request is finished) and returns | disassembly | [archipelago.md](../archipelago/archipelago.md), `randomizer/retry_keep.py` |
| `0x8014AA74` | Script_RunQueue | a script's frame, second half: works off the queued requests (+0x50) until one waits; switch on kinds 0-0x5A (r7 = wait record, script+0x640) | Ghidra | [scripts.md](scripts.md), [logic.md](../randomizer/logic.md), `randomizer/itemboxes.py` |
| `0x8014B730` | Script_EventFromHandle | (script, index) handle -> event record (FUN_801410b4) | | [scripts.md](scripts.md) |
| `0x8014DCF0` | Script_GetArg | reads a script built-in's argument (the area for `Script_ChangeArea`)? | Ghidra | [area-warp.md](area-warp.md) |
| `0x8014EFFC` | Script_QueueRepeatEvent | queues runner request kind 18 (repeatEvent) with an event | | [scripts.md](scripts.md) |
| `0x8014F368` | Gimmick_SetState | sets a gimmick's state (script command setGimmickState) | Ghidra | [scripts.md](scripts.md) |
| `0x80151598` | Script_RequestItemBox | startItemDialog's helper: queues the item-box request (via Script_QueueRequest) | Ghidra | [logic.md](../randomizer/logic.md) |
| `0x801535C0` | ItemBox_Queue | pushes an ItemTable row on the item-box deque at obj+0x488; its handler `Script_DoItemBox` empties it at once, so boxes do not wait their turn without `itemboxes.py` | Ghidra | [logic.md](../randomizer/logic.md) |
| `0x80153600` | Script_PopItemBox | takes the oldest row off the item-box deque (+0x488, count +0x48C); 0 if none | | [logic.md](../randomizer/logic.md), `randomizer/itemboxes.py` |
| `0x80153F3C` | GameData_SetFlag | (script, set, n, on): queues a change of flag set `set` bit n (a deque; applied later); enableKey set 3, enableMeet set 0; where each set lives: `SaveSide_FlagSet` | Ghidra | [scripts.md](scripts.md) |
| `0x801547B8` | FlagQueue_Pop | takes the oldest 12-byte entry (set, n, on) off the GameData_SetFlag queue; only FlagQueue_Apply calls it (name is ours) | | [archipelago.md](../archipelago/archipelago.md) |
| `0x80155E9C` | Script_ClearItemImpl | clears an item count in the script/inventory context (r3 ctx, r4 item row); called by clearItem (0x801C4468) and by FUN_8018C030 | disassembly (ppc_dis.py) | [enemy-data.md](enemy-data.md) |
| `0x8015A408` | Script_QueueRequest | pushes a request kind onto the script runner's deque; ~60 commands use it | | [scripts.md](scripts.md) |
| `0x8015D11C` | ItemBox_DequePush | push one row on the item-box deque (called by 0x801535C0) | Ghidra | [logic.md](../randomizer/logic.md) |
| `0x80160278` | Script_setGimmickState | script command 0x14 `setGimmickState` | Ghidra | [scripts.md](scripts.md) |
| `0x801602F4` | Script_putItOnTable | script command 0x2C `putItOnTable` | Ghidra | [scripts.md](scripts.md) |
| `0x80160368` | Script_makeMood | script command 0x3B `makeMood` | Ghidra | [scripts.md](scripts.md) |
| `0x80160420` | ScriptCond_gimmickChangedTo | script condition 0x1A `gimmickChangedTo` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801604F0` | ScriptCond_gimmickStateEq | script condition 0x38 `gimmickState==` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801605D0` | ScriptCond_playerEntered | script condition 0x1B `playerEntered` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x80160728` | ScriptCond_playerLeft | script condition 0x1C `playerLeft` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8016083C` | ScriptCond_playerIn | script condition 0x1D `playerIn` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8016093C` | ScriptCond_childEntered | script condition 0x35 `childEntered` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x80160AC8` | ScriptCond_childLeft | script condition 0x36 `childLeft` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x80160C10` | ScriptCond_childIn | script condition 0x37 `childIn` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x80160D14` | ScriptCond_gimmickLinkRose | script condition 0x28 `gimmickLinkRose`: StageServer +0x100(n,-1) became true | | [scripts.md](scripts.md) |
| `0x80160E04` | ScriptCond_gimmickLinkFell | script condition 0x39 `gimmickLinkFell`: StageServer +0x100(n,-1) became false | | [scripts.md](scripts.md) |
| `0x80160F00` | ScriptCond_gimmickLinkedToRose | script condition 0x29 `gimmickLinkedToRose`: StageServer +0x100(n,m) became true | | [scripts.md](scripts.md) |
| `0x80160FA0` | ScriptCond_gimmickLinked | script condition 0x2A `gimmickLinked`: StageServer +0x100(n,-1) | | [scripts.md](scripts.md) |
| `0x8016100C` | ScriptCond_gimmickLinkedTo | script condition 0x2B `gimmickLinkedTo`: StageServer +0x100(n,m) | | [scripts.md](scripts.md) |
| `0x80161070` | ScriptCond_playerInteracting | script condition 0x2C `playerInteracting`: player action kind 6, target n | | [scripts.md](scripts.md) |
| `0x801610FC` | ScriptCond_enteredAt | script condition 0x3A `enteredAt`: save-side entrance == n (likely) | | [scripts.md](scripts.md) |
| `0x80161D2C` | Stage_Update | the loaded area's update, each frame while the stage state is 4; calls 0x80162030 | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x80162030` | Stage_CountTreasuresLeft | every frame of normal play (from 0x80161D2C): clears the dug bytes, so a dug mark lives one frame, and counts the active dig spots whose word +8 (likely the TreasureTable row) is above 9 into stage +0x158 (likely) | disassembly; per frame seen live | [fossils.md](../randomizer/fossils.md) |
| `0x801620C8` | StageList_LoadStage | (list, row): reads the STAGE_*.STG named in StageList entry row (entry = base + row*0x100, path at +0x80) | | [area-warp.md](area-warp.md) |
| `0x80162204` | StageList_GetEntry | (list, row): StageList entry address, or 0 past the count | | [area-warp.md](area-warp.md) |
| `0x801634FC` | Stage_BuildTreasures | at area load, builds the stage's dig-spot list (+0x5C) and rolls each spot's contents | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x801635B8` | StageLoad_SpotActiveCheck | stage load: compares a dig spot record's active word (+0x14) with 0; any other value means active | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x80163610` | Stage_BuildDigList_RollB | in Stage_BuildDigList: rolls the entry's row at +0xC | | [fossils.md](../randomizer/fossils.md) |
| `0x80163620` | Stage_BuildDigList_RollC | in Stage_BuildDigList: rolls the entry's row at +0x10 | | [fossils.md](../randomizer/fossils.md) |
| `0x80163630` | Stage_BuildDigList_RollA | in Stage_BuildDigList: bl Stage_RollTreasure for the row at +8; spot_checks.py hook | | [fossils.md](../randomizer/fossils.md) |
| `0x801637F4` | Stage_BuildTreasures_End | end of Stage_BuildTreasures (lmw r15,76(r1)): r29 = stage, r31 = the stage file's dig-spot records, still in memory (dig_models hook) | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x801637F8` | Stage_BuildTreasures_Rest | next instruction; dig_models' marks hook goes back here | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x80164B14` | Stage_FindObject | looks up a stage object by id, -1 if none (likely) | | [fossils.md](../randomizer/fossils.md) |
| `0x80164B68` | Stage_RollTreasure | weighted pick of a TreasureContentsTable row from a TreasureTable row | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x801651AC` | Stage_CloseExit | closeExit's work: clears exit record +0x10 (open flag) and switches on its wall (+0x14) | | [scripts.md](scripts.md) |
| `0x80165268` | Stage_OpenExit | openExit's work: sets exit record +0x10 and switches off its wall (+0x14) | | [scripts.md](scripts.md) |
| `0x80165324` | Stage_FindExitAt | which open exit's box holds a point (the area-change check); skips shut exits | | [scripts.md](scripts.md) |
| `0x80165438` | Stage_IsAtExit | atExit's work: is a point in exit n's box; always false when the exit is shut | | [scripts.md](scripts.md) |
| `0x801658B0` | Stage_GetTreasure | dig spot n: active, position, property, and flags from STG section 2 words +0x10 (bit 0) and +0x14 (bit 1) | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x80165AC8` | Stage_MarkTreasureDug | marks dig spot n of the stage dug: entry byte +0x14 (active) = 0, +0x15 (dug) = 1; doesn't look at the item (likely) | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x80165B74` | Stage_EnableTreasure | sets dig spot n active (+0x14) | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x80166534` | Stage_IsInZone | playerEntered/Left/In's work: is a point in event zone n (STG section 9); ignores exits | | [scripts.md](scripts.md) |
| `0x80166F54` | Stage_FindGimmick | finds gimmick n in the stage object | Ghidra | [controls-and-lab.md](controls-and-lab.md) |
| `0x80167474` | Stage_GimmickLinked | gimmick n has a linked object (+0x170); m != -1: its +0x18 == m | | [scripts.md](scripts.md) |
| `0x80167678` | Stage_TreasureInactive | is dig spot n inactive (+0x14 is 0) | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x801676DC` | Stage_TreasureDug | stage treasure list +0x5C (count +0x60; dig spots in STG section 3 order) entry n, byte +0x15 = dug (likely) | Ghidra + script use | [scripts.md](scripts.md) |
| `0x80168F04` | Stage_GetTreasure | returns entry n of the stage treasure list +0x5C (likely) | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x80175644` | PauseMenu_Ctor | pause (Cosmo) menu top screen, factory screen 0x42, 0x128C bytes, vtable `0x8063E8A4`; selection lists at +0x898 (keys) and +0x90C (pointer) | Ghidra + live | [menus.md](menus.md) |
| `0x80175818` | PauseMenu_Dtor | pause menu destructor (vtable slot 5): frees the lists and the 24 pane animations at +0x2F8 | | [menus.md](menus.md) |
| `0x80175A4C` | PauseMenu_Setup | loads `top_menu.brlyt`, binds `menu_cur00-05` highlights and `hit_menu00-05` hit boxes; sets both lists to 6 options | Ghidra | [menus.md](menus.md) |
| `0x801760BC` | PauseMenu_Update | each frame: moves the lists, lights the highlighted option, shows its help text (messages 0x1E-0x23); A sets +0x40 = option + 1, B sets 7 (close) | Ghidra | [menus.md](menus.md) |
| `0x801764B4` | PauseMenu_Open | `(menu, start option)`: opens the menu with that option highlighted (the scene passes the last one picked) | Ghidra | [menus.md](menus.md) |
| `0x80176810` | PauseMenu_SetupNumbers | pause menu: sets up its number displays (hp_num, atk_num, def_num, lv_num, num_S panes) with NumberDisplay_Init | | [menus.md](menus.md) |
| `0x801798B0` | Hud_ChildIcon | HUD: draws the active child, by the group's active place? | Ghidra | [team-slots.md](../randomizer/team-slots.md) |
| `0x8017CD80` | ActionMap_FieldLayout | button slots for walking and fighting, on top of the defaults | Ghidra (not seen live) | [button-controls.md](../randomizer/button-controls.md) |
| `0x8017CEEC` | ActionMap_DefaultButtons | sets default button slots of the action map (with 0x8017D21C) | Ghidra (not seen live) | [button-controls.md](../randomizer/button-controls.md) |
| `0x8017D21C` | ActionMap_Defaults | default button and movement slots of an action map | Ghidra (not seen live) | [button-controls.md](../randomizer/button-controls.md) |
| `0x8017D3DC` | ActionMap_UpdateMovements | turns all swings and poses of one player into flags at action map +0x130, every frame | Ghidra (not seen live) | [button-controls.md](../randomizer/button-controls.md) |
| `0x8017D7D4` | InputDaemon_Update | each frame: runs ActionMap_UpdateMovements for the 4 players | Ghidra (not seen live) | [button-controls.md](../randomizer/button-controls.md) |
| `0x8017D82C` | InputDaemon_FlagsWritten | in InputDaemon_Update, addi r29,r29,1 after a player's movement flags are written; keyboard_moves hooks it | ours | [button-controls.md](../randomizer/button-controls.md) |
| `0x8017D95C` | InputDaemon_Get | returns the InputDaemon singleton (r13-0x18F8) | | [scripts.md](scripts.md) |
| `0x8018B7F0` | Script_openExit | script command 0x0F `openExit` | Ghidra | [scripts.md](scripts.md) |
| `0x8018B864` | Script_closeExit | script command 0x10 `closeExit` | Ghidra | [scripts.md](scripts.md) |
| `0x8018B8DC` | ScriptCond_atExit | script condition 0x16 `atExit` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8018BAB8` | StageMgr_Get | returns the stage manager (`0x806A7B1C`) | Ghidra | [area-warp.md](area-warp.md) |
| `0x8018BC0C` | StageMgr_SetPending | `(mgr, &{area, entrance})`: sets the pending pair; every scripted/menu area change calls it | Ghidra | [area-warp.md](area-warp.md) |
| `0x8018BC28` | StageMgr_StartLoad | picks stage state 1 (nothing loaded) or 5 (unload first) from `+0x04` | Ghidra + RAM recording | [area-warp.md](area-warp.md) |
| `0x8018BC54` | StageMgr_HasPending | "is an area pending?" | Ghidra | [area-warp.md](area-warp.md) |
| `0x8018BC68` | StageMgr_SetPendingAndLoad | sets pending, then `StageMgr_StartLoad` (leaving the VR area) | Ghidra + RAM recording | [area-warp.md](area-warp.md) |
| `0x8018BCC0` | StageMgr_UnloadField | stage state 6 → 0 (VR area, planet screen) | Ghidra + RAM recording | [area-warp.md](area-warp.md) |
| `0x8018BD70` | StageMgr_IsBusy | StageMgr state != 0 (state 4: its script check) | | [scripts.md](scripts.md) |
| `0x8018C030` | ScriptSystem_StartScript | loads a script (Script_Load 0x8014198C) and clears item 177 (TOO_TEKIYOSERU, the 'attract enemies' item) for it; called from FUN_8018C1E4 (Script_System.cpp) | disassembly (ppc_dis.py) | [enemy-data.md](enemy-data.md) |
| `0x8018C144` | StageMgr_StateLoad | state handler: pending → current, clears pending, state 2 | Ghidra | [area-warp.md](area-warp.md) |
| `0x8018C1E4` | StageMgr_StateMakeScript | state 2 handler: once the area's files are loaded, creates its script, then state 3 | Ghidra | [area-warp.md](area-warp.md) |
| `0x8018C280` | StageMgr_StateWaitScript_Busy | in the state 3 handler: bl Script_IsBusy; loading ends only when the area's script and its forks are idle, so a script that waits for a box here never gets it | Ghidra | [area-warp.md](area-warp.md) |
| `0x8018C2BC` | StageMgr_StateUnload | state 5 handler: once the old area's script has no commands left and its forks are done, unloads the area (state 6); a script that never ends keeps it in state 5 | Ghidra | [area-warp.md](area-warp.md) |
| `0x8018C334` | StageMgr_StateUnloading | state 6 handler: once the old scripts are gone, state 1 when an area is pending, else 0 | Ghidra | [area-warp.md](area-warp.md) |
| `0x8018C490` | StageMgr_Busy34 | StageMgr check (its +0x34) used by script condition 0x66 inBattle | | [scripts.md](scripts.md) |
| `0x8018C8F8` | Script_advanceChapter | script command 0x0C `advanceChapter` | Ghidra | [scripts.md](scripts.md) |
| `0x8018C960` | Script_advanceSection | script command 0x0D `advanceSection` | Ghidra | [scripts.md](scripts.md) |
| `0x8018C9CC` | Script_advanceStep | script command 0x0E `advanceStep` | Ghidra | [scripts.md](scripts.md) |
| `0x8018CA54` | ScriptCond_storyEq | script condition 0x06 `story==` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8018CB88` | ScriptCond_storyGt | script condition 0x07 `story>` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8018CCB4` | ScriptCond_storyLt | script condition 0x08 `story<` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8018CDE0` | ScriptCond_storyGe | script condition 0x09 `story>=` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8018CF30` | ScriptCond_storyLe | script condition 0x0A `story<=` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8018D030` | ScriptCond_chapterEq | script condition 0x0B `chapter==` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8018D06C` | ScriptCond_chapterGt | script condition 0x0C `chapter>` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8018D0A8` | ScriptCond_chapterLt | script condition 0x0D `chapter<` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8018D0E4` | ScriptCond_chapterGe | script condition 0x0E `chapter>=` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8018D16C` | ScriptCond_chapterLe | script condition 0x0F `chapter<=` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8018D1FC` | ScriptCond_sectionEq | script condition 0x10 `section==` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8018D28C` | ScriptCond_sectionGt | script condition 0x11 `section>` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8018D318` | ScriptCond_sectionLt | script condition 0x12 `section<` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8018D3A4` | ScriptCond_sectionGe | script condition 0x13 `section>=` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8018D4E4` | ScriptCond_sectionLe | script condition 0x14 `section<=` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8018D5D0` | ScriptCond_storyChanged | script condition 0x15 `storyChanged` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8018D624` | Script_enableKey | script command 0x1D `enableKey` | Ghidra | [scripts.md](scripts.md) |
| `0x8018D640` | Script_enableKey_SetNumber | in Script_enableKey: li r4,3 / lwz r5,4(r31) (set number, key); digflags.py picks set 4 for keys 288+ | | [archipelago.md](../archipelago/archipelago.md), `randomizer/digflags.py` |
| `0x8018D698` | Script_disableKey | script command 0x1E `disableKey` | Ghidra | [scripts.md](scripts.md) |
| `0x8018D6B4` | Script_disableKey_SetNumber | in Script_disableKey: the same two instructions; digflags.py hook | | [archipelago.md](../archipelago/archipelago.md), `randomizer/digflags.py` |
| `0x8018D70C` | ScriptCond_keyEnabled | script condition 0x2D `keyEnabled`: game-data set 3, written by enableKey (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8018D738` | ScriptCond_keyEnabled_SetNumber | in ScriptCond_keyEnabled: addi r4,r13,-0x7020 (address of the 3); digflags.py hook | | [archipelago.md](../archipelago/archipelago.md), `randomizer/digflags.py` |
| `0x8018D798` | Script_enableMeet | script command 0x40 `enableMeet` | Ghidra | [scripts.md](scripts.md) |
| `0x8018D80C` | Script_disableMeet | script command 0x41 `disableMeet` | Ghidra | [scripts.md](scripts.md) |
| `0x8018D880` | ScriptCond_meetEnabled | script condition 0x5B `meetEnabled`: game-data set 0, written by enableMeet (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801938EC` | Script_empty | script command 0x04/0x05/0x2A/0x3A `empty` | Ghidra | [scripts.md](scripts.md) |
| `0x8019390C` | Script_repeatEvent | script command 0x03 `repeatEvent`: turns the running event back on | Ghidra | [scripts.md](scripts.md) |
| `0x80193938` | Script_moveScript | script command 0x06 `moveScript` | Ghidra | [scripts.md](scripts.md) |
| `0x801939A4` | Script_exitScript | script command 0x07 `exitScript` | Ghidra | [scripts.md](scripts.md) |
| `0x80193C6C` | Script_forkScript | script command 0x08 `forkScript` | Ghidra | [scripts.md](scripts.md) |
| `0x80193D0C` | Script_callPackage | script command 0x09 `callPackage` | Ghidra | [scripts.md](scripts.md) |
| `0x80193D58` | Script_enableEvent | script command 0x01 `enableEvent` | Ghidra | [scripts.md](scripts.md) |
| `0x80193DD0` | Script_disableEvent | script command 0x02 `disableEvent` | Ghidra | [scripts.md](scripts.md) |
| `0x80193E44` | Script_callSE | script command 0x31 `callSE` | Ghidra | [scripts.md](scripts.md) |
| `0x80193EDC` | ScriptCond_scriptExited | script condition 0x05 `scriptExited`: the forked script has ended (likely) | Ghidra | [scripts.md](scripts.md) |
| `0x80193F64` | ScriptCond_scriptIdle | script condition 0x1E `scriptIdle` | Ghidra + live | [scripts.md](scripts.md) |
| `0x80193FBC` | ScriptCond_eventEnabled | script condition 0x42 `eventEnabled`: event record byte +0x10 | Ghidra | [scripts.md](scripts.md) |
| `0x801944B8` | ScriptCond_not | script condition 0x02 `not` | Ghidra | [scripts.md](scripts.md) |
| `0x80194550` | ScriptCond_and | script condition 0x03 `and` | Ghidra | [scripts.md](scripts.md) |
| `0x80194600` | ScriptCond_or | script condition 0x04 `or` | Ghidra | [scripts.md](scripts.md) |
| `0x80194790` | Script_if | script command 0x00 `if` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x8019C2DC` | SelectList_Ctor | selection list (every menu highlight; vtable `0x8063FF10`, 0x74 bytes): +0x20 count, +0x28 selected option | Ghidra + live | [menus.md](menus.md) |
| `0x8019C504` | SelectList_Update | `(list, how, hitboxes, held)`: how 1 = D-pad/stick, 2 = Wii Remote pointer over `hitboxes`; moves +0x28 | Ghidra | [menus.md](menus.md) |
| `0x8019C704` | SelectList_MoveByKeys | reads up/down (or left/right by +0x2C, +0x48) and sets +0x4C to +1/-1 | Ghidra | [menus.md](menus.md) |
| `0x8019C884` | SelectList_MoveByPointer | picks the option whose hit box the pointer is over | Ghidra | [menus.md](menus.md) |
| `0x8019CD40` | SelectList_SetVisible | sets how many options show at once (+0x1C) | Ghidra | [menus.md](menus.md) |
| `0x8019CD60` | SelectList_SetCount | sets the option count (+0x20) | Ghidra | [menus.md](menus.md) |
| `0x8019CE30` | SelectList_Select | `(list, n)`: highlights option n | Ghidra | [menus.md](menus.md) |
| `0x8019CF1C` | SelectList_Selected | returns the selected option (+0x28) | Ghidra | [menus.md](menus.md) |
| `0x8019D010` | SelectList_SetHitBoxes | `(list, layout, names, n)`: binds n pointer hit boxes (`hit_menuNN`) by name | Ghidra | [menus.md](menus.md) |
| `0x8019D0B4` | SelectList_HitTest | `(hitboxes, &pointer pos)`: which hit box the pointer is over, or -1 (used by SelectList_MoveByPointer) | Ghidra | [menus.md](menus.md) |
| `0x8019D1BC` | Pointer_Get | returns the Wii Remote pointer object (or 0), as SelectList_MoveByPointer reads it | | [menus.md](menus.md) |
| `0x8019FCC0` | Field_DigGive | finishes a dig: gives the spot's item through 0x800BB688 | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x8019FD3C` | Field_IsDarkCrystal | is dig spot n's content the Dark Crystal (kind 3, number 23); the caller then takes a different action (the fight, likely) | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x801A0774` | Field_GimmickAction | kind 5 number to gimmick action number | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x801A08C0` | Child_HandleMessage | messages to the child Spectrobe; kind 2 = search, calls Field_StartSearch | disassembly + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x801A11CC` | Field_StartSearch | sends the Child to a dig spot; kind 5 spots get a gimmick action (0x801A6688) instead of the dig (0x801A5088) | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x801A4DF8` | Child_FetchFinds | the child fetches dug-up finds one by one; one it fails to reach goes off its list (likely) | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x801AA28C` | ChildGoToPoint_Ctor | constructor of the child's go-to-point task | | [scripts.md](scripts.md) |
| `0x801AA3A0` | ChildGoToPoint_Run | child's go-to-point task (AgentThinkField.cpp, vtable 0x8064038C): on arrival sets ChildSpot to its target id | | [scripts.md](scripts.md) |
| `0x801AA628` | ChildThink_PickUp | the Child picks a dug-up item up; uses the same model choice (0x801E8774)? | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x801AA818` | Child_PickupModelCall | the Child picks up a dug item: calls Treasure_PickupModelId; the dig-spot number is at r28+0x24 (dig_models hook) | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x801B2608` | Player_IsBusy | PlayerServer +0x3C sub-state check (?) | | [scripts.md](scripts.md) |
| `0x801B2674` | Script_movePlayer | script command 0x11 `movePlayer` | Ghidra | [scripts.md](scripts.md) |
| `0x801B2728` | Script_movePlayerNoFade | script command 0x5B `movePlayerNoFade` | Ghidra | [scripts.md](scripts.md) |
| `0x801B27C0` | Script_changeMaster | script command 0x16 `changeMaster` | Ghidra | [scripts.md](scripts.md) |
| `0x801B2820` | Script_moveChildAdventure | script command 0x19 `moveChildAdventure` | Ghidra | [scripts.md](scripts.md) |
| `0x801B286C` | Script_endChildAdventure | script command 0x28 `endChildAdventure` | Ghidra | [scripts.md](scripts.md) |
| `0x801B28B8` | Script_moveLabo | script command 0x1A `moveLabo` | Ghidra | [scripts.md](scripts.md) |
| `0x801B2904` | Script_moveExcavate | script command 0x1B `moveExcavate` | Ghidra | [scripts.md](scripts.md) |
| `0x801B295C` | Script_moveSave | script command 0x1C/0x42/0x43/0x49/0x4A: prints moveSave/moveSaveOnly/moveSaveAndChange/moveSaveLonely/moveSaveForE3 by mode 2/0/1/3/4 | Ghidra | [scripts.md](scripts.md) |
| `0x801B2A54` | Script_startChildInvite | script command 0x2F `startChildInvite` | Ghidra | [scripts.md](scripts.md) |
| `0x801B2AB4` | Script_endChildInvite | script command 0x30 `endChildInvite` | Ghidra | [scripts.md](scripts.md) |
| `0x801B2B00` | Script_movePlanetSelector | script command 0x32 `movePlanetSelector` | Ghidra | [scripts.md](scripts.md) |
| `0x801B2B4C` | Script_startLonely | script command 0x35 `startLonely` | Ghidra | [scripts.md](scripts.md) |
| `0x801B2B98` | Script_endLonely | script command 0x36 `endLonely` | Ghidra | [scripts.md](scripts.md) |
| `0x801B2BE4` | ScriptCond_childOut | script condition 0x4D `childOut`: child entity present and alive (likely) | | [scripts.md](scripts.md) |
| `0x801B2C68` | ScriptCond_childLineEq | script condition 0x22 `childLine==` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801B2D38` | ScriptCond_childElementEq | script condition 0x23 `childElement==` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801B2DC8` | ScriptCond_childByte7Eq | script condition 0x24 `childByte7==` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801B2E4C` | ScriptCond_battleSpectrobeOut | script condition 0x4E `battleSpectrobeOut`: battle Spectrobe entity present (likely) | | [scripts.md](scripts.md) |
| `0x801B2EC4` | Script_moveCardInput | script command 0x3E `moveCardInput` | Ghidra | [scripts.md](scripts.md) |
| `0x801B2F24` | Script_connectDS | script command 0x44 `connectDS` | Ghidra | [scripts.md](scripts.md) |
| `0x801B2F70` | Script_otukaresama | script command 0x45 `otukaresama` | Ghidra | [scripts.md](scripts.md) |
| `0x801B2FBC` | Script_backTitle | script command 0x4B `backTitle` | Ghidra | [scripts.md](scripts.md) |
| `0x801B3008` | Script_stayEndChild | script command 0x54 `stayEndChild` | Ghidra | [scripts.md](scripts.md) |
| `0x801B3060` | Script_moveChild | script command 0x55 `moveChild` | Ghidra | [scripts.md](scripts.md) |
| `0x801B30C0` | Script_recoverParty | script command 0x58 `recoverParty` | Ghidra | [scripts.md](scripts.md) |
| `0x801B310C` | Script_lockInput | script command 0x59 `lockInput` | Ghidra | [scripts.md](scripts.md) |
| `0x801B3158` | Script_unlockInput | script command 0x5A `unlockInput` | Ghidra | [scripts.md](scripts.md) |
| `0x801B31A4` | Script_moveChildSummonLocate | script command 0x5C `moveChildSummonLocate` | Ghidra | [scripts.md](scripts.md) |
| `0x801B31F0` | Script_sleepChildAI | script command 0x5D `sleepChildAI` | Ghidra | [scripts.md](scripts.md) |
| `0x801B323C` | Script_wakeupChildAI | script command 0x5E `wakeupChildAI` | Ghidra | [scripts.md](scripts.md) |
| `0x801B3298` | ScriptCond_childAdventureEnded | script condition 0x32 `childAdventureEnded`: PlayerServer state left 3 (likely) | | [scripts.md](scripts.md) |
| `0x801B3320` | ScriptCond_childAdventure | script condition 0x33 `childAdventure`: PlayerServer state == 3 (likely) | | [scripts.md](scripts.md) |
| `0x801B3378` | ScriptCond_c34 | script condition 0x34 `pointerMarked`: PlayerServer state != 3, InputDaemon pointer on, and player 1's Wii Remote pointer has mark (2, n) | | [scripts.md](scripts.md) |
| `0x801B34B4` | ScriptCond_childAtSpot | script condition 0x40 `childAtSpot`: the child arrived at point n | Ghidra + live | [scripts.md](scripts.md) |
| `0x801B356C` | ScriptCond_masterEq | script condition 0x3B `master==`: player's ActorTable row (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801B3618` | ScriptCond_mode14On | script condition 0x3C: Mode_Manager mode 0x14 active (likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801B3674` | ScriptCond_mode19On | script condition 0x3D: Mode_Manager mode 0x19 active (likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801B36D0` | ScriptCond_mode1AOn | script condition 0x46: Mode_Manager mode 0x1A active (likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801B372C` | ScriptCond_lonely | script condition 0x48 `lonely`: PlayerServer +0xCC sub-state == 1 (likely) | | [scripts.md](scripts.md) |
| `0x801B3774` | ScriptCond_playerRiding | script condition 0x5E `playerRiding`: PlayerServer state 2 (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801B37CC` | ScriptCond_playerAttacked | script condition 0x51 `playerAttacked` (likely) | | [scripts.md](scripts.md) |
| `0x801B38C4` | ScriptCond_goCommand | script condition 0x52 `goCommand` (1,1); same code for 0x53 `goLockOnCommand` (1,10), 0x62 `goComboCommand` (1,2) (likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801B3A30` | ScriptCond_mode18On | script condition 0x58: Mode_Manager mode 0x18 active (likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801B3A8C` | ScriptCond_mode1BOn | script condition 0x59: Mode_Manager mode 0x1B active (likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801B3AE8` | ScriptCond_dsConnectOk | script condition 0x5C `dsConnectOk`: Mode_Scratchpad +0x14 == 1 | | [scripts.md](scripts.md) |
| `0x801B3B4C` | ScriptCond_dsConnectFailed | script condition 0x5D `dsConnectFailed`: Mode_Scratchpad +0x14 == 2 | | [scripts.md](scripts.md) |
| `0x801B3BC4` | ScriptCond_hasSpectrobe | script condition 0x5F `hasSpectrobe`: a Spectrobe of form n, property m in Spectrobe slots 0-5 (child) or 6-11 (adult, evolved); slots 12+ (the ship's lab) don't count | Ghidra + script use + live | [scripts.md](scripts.md) |
| `0x801B3D00` | ScriptCond_cozmolinkFull | script conditions 0x60/0x61 `cozmolinkFull0/1`: game data +0x6C list full | | [scripts.md](scripts.md) |
| `0x801B3E34` | ScriptCond_cozmolinkChanged | script conditions 0x63/0x64 `cozmolinkChanged0/1`: game data +0x6C list value changed | | [scripts.md](scripts.md) |
| `0x801B3ED0` | ScriptCond_challengeQuit | script condition 0x65 `challengeQuit`: Mode_Scratchpad byte +0x24 | | [scripts.md](scripts.md) |
| `0x801BA580` | Script_playScene | script command 0x13 `playScene` | Ghidra | [scripts.md](scripts.md) |
| `0x801BA604` | Script_playMovie | script command 0x2E `playMovie` | Ghidra | [scripts.md](scripts.md) |
| `0x801BA68C` | Script_startTips | script command 0x39 `startTips` | Ghidra | [scripts.md](scripts.md) |
| `0x801BA714` | Script_startHint | script command 0x4D `startHint`: only prints its name (not a Ghidra function) | Ghidra | [scripts.md](scripts.md) |
| `0x801BA740` | Script_credit | script command 0x57 `credit` | Ghidra | [scripts.md](scripts.md) |
| `0x801BA798` | ScriptCond_tipsClosed | script condition 0x49 `tipsClosed` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801BEF4C` | LogoPicture_Ctor | `(picture, ?, type)`: the picture of the strap and logo scenes; +0x21 finished, +0x22 still loading | | [menus.md](menus.md) |
| `0x801C0020` | SceneLogo_Ctor | `(scene, picture)`: a still start screen (Nunchuk, Genki, Bink), vtable 0x80641AF0 | | [menus.md](menus.md) |
| `0x801C023C` | SceneLogo_Next | names the scene after a still start screen, by picture: 2 -> 4, 3 -> 7, 0 -> 8, 4 and 5 -> 2, 1 -> 12, 6 -> 11 | | [menus.md](menus.md) |
| `0x801C0A1C` | TitleScreen_Ctor | title screen ("Press A"), factory screen 1, vtable `0x80641CD4`; builds screen 0xA (save-file list) and keeps it at +0x664 | Ghidra + live | [menus.md](menus.md) |
| `0x801C40D8` | Script_addItem | script built-in 55 (0x37), `addItem( %d )` | breakpoints + debug strings | [fossils.md](../randomizer/fossils.md) |
| `0x801C4140` | Script_removeItem | script built-in 56 (0x38) | breakpoints | [fossils.md](../randomizer/fossils.md) |
| `0x801C41B8` | Script_addCleanStone | script built-in `addCleanStone` | breakpoints | [fossils.md](../randomizer/fossils.md) |
| `0x801C4240` | Script_enableRoute | script command 0x33 `enableRoute` | Ghidra | [scripts.md](scripts.md) |
| `0x801C42AC` | Script_disableRoute | script command 0x34 `disableRoute` | Ghidra | [scripts.md](scripts.md) |
| `0x801C4318` | Script_startItemDialog | script command 0x3D `startItemDialog` | Ghidra | [scripts.md](scripts.md) |
| `0x801C4390` | Script_enableTreasure | script command 0x46 `enableTreasure` | Ghidra | [scripts.md](scripts.md) |
| `0x801C43FC` | Script_disableTreasure | script command 0x47 `disableTreasure` | Ghidra | [scripts.md](scripts.md) |
| `0x801C4468` | Script_clearItem | script command 0x56 `clearItem` | Ghidra | [scripts.md](scripts.md) |
| `0x801C44DC` | ScriptCond_itemCountEq | script condition 0x4A `itemCount==` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801C4574` | ScriptCond_itemCountGt | script condition 0x4B `itemCount>` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801C460C` | ScriptCond_itemCountLt | script condition 0x4C `itemCount<` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801C4698` | Item_Count | (buffer, row): writes the player's record of that item; its count is at buffer +8 | Ghidra + play | [team-slots.md](../randomizer/team-slots.md) |
| `0x801C4708` | ScriptCond_itemCountRose | script condition 0x50 `itemCountRose` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801C47B8` | Item_Have | item n's inventory count != 0 (game data +0x1C -> +8(n) -> +0x20) | | [scripts.md](scripts.md) |
| `0x801C4828` | ScriptCond_itemGivable | script condition 0x5A `itemGivable`: true for every item kind but weapons; a weapon only when not owned (and, for a property weapon, the first Spectrobe line of that property has its save flag) | Ghidra | [scripts.md](scripts.md) |
| `0x801C4A08` | ScriptCond_treasureDug | script condition 0x27 `treasureDug`: dig spot n (STG section 3) dug, via StageServer +0x88; once (name is ours, likely) | Ghidra + script use | [scripts.md](scripts.md) |
| `0x801C4A84` | ScriptCond_planetOpen | script condition 0x47 `planetOpen`: planet n's save flag byte, bit 0 | Ghidra | [scripts.md](scripts.md) |
| `0x801C4B14` | ScriptCond_itemDialogClosed | script condition 0x57 `itemDialogClosed` (name is ours, likely) | Ghidra | [scripts.md](scripts.md) |
| `0x801C5CC0` | ItemModelRequest_Add | (request list, ItemModel index): adds one model to the area's load list | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x801CDA9C` | Swing_CheckStart | a swing starts: >1.8 g for 12 samples (remote) | disassembly + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x801CE270` | Swing_Direction | direction from the change over 3 samples: 1/2 vertical, 3/4 horizontal, 6 other | disassembly + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x801D2C38` | SpectrobeRoom_Bite | the bite in the Incubator room: looks whether the mineral is still there and has no flag 2, then calls the list's eat method; 0 if nothing was eaten | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x801D3720` | SpectrobeRoom_ApproachCheck | on the way to a mineral: 3 = give up (gone, flag 2, out of reach, or may not eat it) | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x801D7634` | SpectrobeRoom_ChooseMineral | nearest mineral a Spectrobe may eat; skips those with flag 2 | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x801DAC68` | DebugAlert_Show | empty (blr) in this build; called by debugAlert with (event, 180) | | [scripts.md](scripts.md) |
| `0x801DACD0` | DebugAlert_Get | returns the DebugAlert singleton (r13-0x1778; DebugAlert.cpp) | | [scripts.md](scripts.md) |
| `0x801E1E78` | Save_BuildFile | builds gmdt00.bin (0xAF40 bytes) for a save: game data at +0x04 (Save_WriteBlock), Wi-Fi state 0x806B3DF8 at +0x87FC (0x48), SakeRankings at +0x8848 (0x26F8); on a new game clears them instead | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x801E22BC` | Save_LoadFile | loads gmdt00.bin back: game data, Wi-Fi state and SakeRankings (+0x8848 to 0x806B3E50) | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x801E8264` | Treasure_ShowNotice | (dig spot n, count or item): the pickup notice for a dig; shows nothing for key-item numbers 0x15 (Rock Block) and 0x17 (Dark Crystal) (name is ours, likely) | Ghidra | [logic.md](../randomizer/logic.md) |
| `0x801E872C` | Inventory_AddItem | adds one of item row r3 (likely name) | | [fossils.md](../randomizer/fossils.md) |
| `0x801E8774` | Treasure_PickupModelId | (kind, number) -> pickup-model id of a dug-up item; fossil and Rock Block 0x10, gear and other key items 0x1C, Dark Crystal 0x1D; the Rock Block's `li r3,16` is at 0x801E88AC | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x801EBAF0` | SceneMemoryCheck_Ctor | "Checking Wii system memory..." (SceneDQCosmo.cpp), vtable 0x80643EE0; opens factory screen 0xB | | [menus.md](menus.md) |
| `0x801EEBFC` | LabMessages_Add | puts a line (e.g. a level-up) in the Lab's message list, 24 places; dropped when full | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x801EF01C` | EvolveIcon_SkinFromName | evolving screen: looks for _CL _SV _GD _T01 _T02 _T03 _MT in the model's name to pick the picture's ending from EvolveIconSkins; 0x801F3354 does too | Ghidra | |
| `0x801FD668` | ItemRow_Kind | ItemTable row's kind: first set field of +0x2C (0, weapon), +0x30 (1), +0x38..+0x44 (3-6), none -1 | Ghidra | [scripts.md](scripts.md) |
| `0x801FDDFC` | AttackSlot_IsOn | reads an AttackTable row's per-slot flag (bytes 76-83)? | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x801FDEB8` | Skill_Name | (SkillTable row) > the skill's name | disassembly | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x801FDEE8` | Skill_Text | (SkillTable row) > the skill's description text (+4); used in two places only: 0x80346A50 (SkillText_OfForm) and 0x803D19AC (skill_card.arc: the card of the 2 button in a fight, which shows names only) | disassembly | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x801FE430` | ArmRow_Property | ArmTable row byte +0x60: the weapon's Spectrobe property (1-5), 0 for none | Ghidra + ArmTable | [scripts.md](scripts.md) |
| `0x801FE594` | Actor_Kind | ActorTable halfword at +32: 0 Rallen/Jeena, 1 NPC, 2 child, 3 adult/evolved, 4 other, 5 vehicle, 6 enemy, 7 boss, 8 S034C | disassembly | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x801FE608` | Body_RowForSkin | (actor, pointer to colour number): the species' BodyTable row + 16 x the number (0-5), the model file's name | Ghidra | |
| `0x801FE86C` | EnemyKind_FromCreature | builds the enemy-kind object for a script spawn: CreatureTable row -> its ActorTable entry (+0) and MotionTable row (actor +38) via FUN_801FE4CC; FUN_801FE600 gives the name for the debug print | disassembly (ppc_dis.py) | [enemy-data.md](enemy-data.md) |
| `0x801FE8EC` | Creature_GetFamily | CreatureTable byte 4 (the line byte); used for default names | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x801FE910` | Creature_GetMoveKind | CreatureTable byte 7: 0 a walker, 1 a flyer | disassembly | [evolution.md](../randomizer/evolution.md) |
| `0x801FE9FC` | Creature_HitTypePercent | creature, hit type 1-4: defence percent from CreatureTable bytes 0x17-0x1A | Ghidra + live | [enemy-data.md](enemy-data.md) |
| `0x801FEF04` | Record_GetCreature | a Spectrobe record's creature row (+0) | Ghidra | |
| `0x801FEF0C` | Record_GetSkin | a Spectrobe record's colour number (+4); 35 places use it, and every build sends it to RareColours_Shown | Ghidra | |
| `0x801FEFB8` | Status_MaxHp | status record: full health (computed) | Ghidra (not seen live) | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x801FF178` | Status_Attack | status record: attack = 3 x CreatureTable byte 21 x level / 100 + record +0x8C + 14 (Spectrobe; others 10) + learned bonuses in percent, at most 999 except bosses | disassembly | [controls-and-lab.md](controls-and-lab.md) |
| `0x801FF384` | Status_Defence | status record: the same sum for defence, with CreatureTable byte 22 and record +0x90, + 10 | disassembly | [controls-and-lab.md](controls-and-lab.md) |
| `0x801FF57C` | Status_GetSick | status record: returns the effect (+0x98): 0 none, 1 Burn, 2 Freeze, 3 Poison, 4 Stun, 5 Slow, 6 Sleep | Ghidra (not seen live) | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x801FF584` | Status_EffectResistance | percent by which a status effect's chance is lowered | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x801FF848` | Status_PropertyPercent | status record, property: defence percent 75 (weak), 125 (strong or same) or 100 | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x801FF904` | Status_SkillDefencePercent | 100 + skills that raise defence against one flagged kind of attack | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x801FFB64` | Spectrobe_HasSkill | (record, skill kind): 1 if the record has a learned skill of that kind (record's skill list +0x18 + 4 * kind isn't -1); else the cards show dashes | disassembly | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x801FFE0C` | Spectrobe_XPForLevel | XP a level needs: level cubed x the creature's growth rate / 100 | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x80200050` | Status_HasSkill | status record, skill number: 1 if it has it (word table at record +0xA0, or the Spectrobe's CreatureTable byte 0x21) | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x802000EC` | Status_SkillPercentOf | skill's percent of a value | Ghidra + live | [enemy-data.md](enemy-data.md) |
| `0x80200150` | Status_SkillValue | skill's plain number | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x80200200` | Status_SubHp | status record: takes health away (+0x80), not below 0 | Ghidra (not seen live) | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x802002A4` | Status_SetSick | status record: sets the effect (+0x98) and its timer (+0x9C); a running effect is only replaced by a higher number | Ghidra (not seen live) | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x8020034C` | Status_GetSickTimer | status record: returns the effect timer (+0x9C) | Ghidra (not seen live) | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x80200354` | Status_ClearSick | status record: effect and timer to 0 | Ghidra (not seen live) | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x80200378` | Spectrobe_SetLevel | record, pointer to a level: writes the level and works out health and stats; enemies get theirs through the calls at 0x800D2D8C and 0x8026B2C0 | disassembly | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x802003CC` | Spectrobe_AddXP | adds XP to a Spectrobe record and counts its level again, up to 100; can rise several levels at once | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x802005B4` | Record_Evolve | record to its next row; children come through the call at 0x80200620, adults through 0x80200648 (both are rare_colours.py hooks), then skills are learned again | disassembly | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x80200690` | Record_Relearn | learns the skills of the record's row and level again | disassembly | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x80200810` | Status_TickSick | status record: effect timer minus 1; at 0 it clears the effect | Ghidra, seen live | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x80200A78` | Hit_DamageFromAttack | fills r6 of Hit_Damage from an AttackTable row and calls it | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x80200AE0` | Hit_DamageFromShot | the same from the other kind of attack row (power +0x27) | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x80200B48` | Hit_Damage | r3 result, r4 attacker's status record, r5 target's, r6 {property, hit type, power, status effect, chance}: writes the damage at result +0 | Ghidra + live | [enemy-data.md](enemy-data.md) |
| `0x802041B0` | Lab_PageButtons | right after the Lab has read - and + (box turn at +0x10BC: -1 = +, 1 = -) | disassembly + play | [team-slots.md](../randomizer/team-slots.md) |
| `0x802061E8` | Lab_TeamHasChild | leaving the Lab: is a child in places 0-2? (0x80205F44 looks at the same places) | Ghidra | [team-slots.md](../randomizer/team-slots.md) |
| `0x80207358` | Lab_MayRelease | may this child be released: counts places 0-5 less Pegatinum | Ghidra | [team-slots.md](../randomizer/team-slots.md) |
| `0x80207FC4` | Lab_HelpPicture | Lab: picks a picture number by the team screen's state and cursor (table 0x805E3D60), shown with 0x802A2A84; the button help? | Ghidra | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x80208968` | LabDatabase_Tutorials | Lab database screen: shows tutorials 39-43 once each (flag set 7), then sets their bits | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x8020B7E8` | Lesson_SearchTeam | Search Team lesson (1.4.7): ends when exactly two of places 0-2 are filled (compare at 0x8020BA64) | Ghidra | [team-slots.md](../randomizer/team-slots.md) |
| `0x8020BA64` | SearchLesson_TwoIn | Search Team lesson (1.4.7): ends only when exactly two search slots are full | | [team-slots-lock.md](../randomizer/team-slots-lock.md) |
| `0x8020C4A0` | Lab_PickLesson | each time the Lab opens: picks a lesson from unseen help pages (set 7 bit 66 excavating, 88 awakening, 2 Search Team, 10 feeding, 23 evolving; the last two with a condition) | code + live | [skip-tutorials.md](../randomizer/skip-tutorials.md) |
| `0x80210FEC` | ChildItem_SpareModel | li r6,0 before ItemModel_Ctor, for the item a Child picks up (r4 = item model); dig_models asks for a second model if it is a shield | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x80213C40` | HelpBar_SetScroll | `(bar, text)`: the scrolling help text at the top right? | main.dol | [menus.md](menus.md) |
| `0x80213C48` | HelpBar_ResetScroll | `(bar)`: starts the scrolling help text again? | main.dol | [menus.md](menus.md) |
| `0x80213C54` | HelpBar_SetText | (bar, text): sets the help line under a menu (bar +0x6B4 text pane, vtable +0x7C); the pause menu's bar is menu +0xA2C | | [menus.md](menus.md) |
| `0x80213C78` | HelpBar_SetTitle | `(bar, text)`: sets the text beside the screen title (pane at bar +0x6B8, "Cosmo Menu" in the pause menu) | main.dol + live | [menus.md](menus.md) |
| `0x80214A78` | ModeAdventure_Enter | exploring mode, "enter" method (vtable slot `0x8064580C`) | Ghidra | [card-codes.md](card-codes.md) |
| `0x80214C68` | ModeAdventure_Frame | exploring mode, per-frame method (vtable slot `0x80645830`) | Ghidra | [card-codes.md](card-codes.md) |
| `0x80216024` | ExitCondition_Check | mode-transition condition "field → exit sequence" | Ghidra | [area-warp.md](area-warp.md) |
| `0x8021629C` | ModeCond_GameOver | transition condition of mode event 10 (modes 5, 7, 8 -> 0x13 game over): true when the played character's saved health (record +0x80) is 0; writing 0 to live health starts it | | [archipelago-death-link.md](../archipelago/archipelago-death-link.md) |
| `0x802162F8` | ModeCond_CosmobileField | transition condition of mode event 16 (modes 5, 7, 8, 10 -> 28 = Mode_Cosmobile, the Cosmo menu): only true when the player has item 152 (check at 0x80216318; the row number is a constant in small data, so a search for li r4,152 misses it) | ppc_dis.py (not seen live) | [key-items.md](key-items.md), item 152 |
| `0x80216394` | ModeCond_CosmobileOther | transition condition of mode event 17 (modes 7, 8, 10 -> 29 = the second Mode_Cosmobile class, 0x80228FE4): also needs item 152 (check at 0x802163E4); which button opens it is not known | ppc_dis.py (not seen live) | [key-items.md](key-items.md), item 152 |
| `0x80216464` | ModeCond_LostMemo | mode transition condition that needs item 161 (Lost Memo) ever got; probably event 18 -> mode 30 ? | ppc_dis.py (not seen live) | [key-items.md](key-items.md) |
| `0x802168C0` | ExitCondition_dtor | its destructor | Ghidra | [area-warp.md](area-warp.md) |
| `0x80217214` | ExitCondition_AreaSet | "exit checker's area != -1" | Ghidra | [area-warp.md](area-warp.md) |
| `0x80217460` | ModeGameOver_Enter | game over mode's start: opens screen 0x1D (the game over picture) and starts its timers | | [archipelago-death-link.md](../archipelago/archipelago-death-link.md) |
| `0x80217838` | ModeGameOver_Update | game over mode (0x13): picture, unloads the area, then the menu: event 0x29 Retry, 0x2B Reload | | [archipelago-death-link.md](../archipelago/archipelago-death-link.md) |
| `0x80218B58` | ExitSequence_ReadPending | exit sequence: reads the pending pair | Ghidra | [area-warp.md](area-warp.md) |
| `0x80218CB8` | ExitSequence_Start | writes the pending area into save +0x10F, clears characters/camera, starts the load (Ghidra puts it inside `FUN_80218BD0`) | Ghidra | [area-warp.md](area-warp.md) |
| `0x80219AEC` | ModeServer_Update | every update: clears the finished list, then applies the transitions whose event is on and whose mode is active | Ghidra | [area-warp.md](area-warp.md) |
| `0x80219F94` | ModeServer_ModeFinished | is a mode in the finished array (server +0x38, count +0x3C)? it lasts one update; vtable +0x2C | Ghidra | [area-warp.md](area-warp.md) |
| `0x80219FFC` | ModeServer_ForgetFinished | called when an event is posted: takes the modes it starts off the finished array | Ghidra | [area-warp.md](area-warp.md) |
| `0x8021A178` | ModeServer_Finish | takes a mode off the active or suspended list and puts it in the finished array | Ghidra | [area-warp.md](area-warp.md) |
| `0x8021ADD4` | ModeList_Find | looks for a mode id in one of the mode server's lists (next node at +4, id at +8) | Ghidra | [area-warp.md](area-warp.md) |
| `0x8021BDB0` | ModeServer_CreateMode | mode factory: makes the mode object for a mode id (0x13 game over, 0x25 Retry, 0x26 Reload) | | [archipelago-death-link.md](../archipelago/archipelago-death-link.md) |
| `0x8021C984` | ModeServer_SetupTransitions | builds the 88-entry mode transition table (`vtbl+0x20`) | Ghidra | [area-warp.md](area-warp.md) |
| `0x8021DA18` | FieldMode_CheckExits | every frame: runs the exit checker, copies a found exit into the pending pair | Ghidra | [area-warp.md](area-warp.md) |
| `0x80225658` | Child_MoveKind | the kind of the child that is out: CreatureTable byte 7 (0x801FE910), 0 walks, 1 flies; 2 = no child | disassembly | [evolution.md](../randomizer/evolution.md) |
| `0x802256F0` | Child_Walks | 1 when the kind of child from 0x80225658 is 0, a walker; 0x80225718 the same for kind 1, a flyer | Ghidra; both kinds tried live | [controls-and-lab.md](controls-and-lab.md) |
| `0x80228E70` | ModeCosmobile_Ctor | builds mode 28 (Mode_Cosmobile.cpp), called by ModeFactory_Create | ppc_dis.py (not seen live) | [key-items.md](key-items.md), item 152 |
| `0x80228FE4` | ModeCosmobile2_Ctor | builds mode 29, the other class in Mode_Cosmobile.cpp | ppc_dis.py (not seen live) | [key-items.md](key-items.md), item 152 |
| `0x80236364` | FloorSwitch_State | floor switch's state getter (vtable +0x3C); most gimmicks' getter is one `lwz r3,off(r3)` | disassembly | [controls-and-lab.md](controls-and-lab.md) |
| `0x80236B84` | FloorSwitch_PressTest | who stands on the floor switch, with the distance test 0x802372F4 (within the config's radius) and 0x80237378 (animation done) | Ghidra | [controls-and-lab.md](controls-and-lab.md) |
| `0x8023B7A0` | LabClean_SetHealth | writes the fossil's health (block +0xF4) | Ghidra | [controls-and-lab.md](controls-and-lab.md) |
| `0x8024675C` | Tutorial_ShowOnce | (?, i): tutorial = 0x805E6448[i]; returns 1 and sets its flag set 7 bit if not yet shown | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x802498C4` | Lab_CleaningLesson | lesson of the cleaning / awakening screen: 1 if page 70 is unseen, 2 if 92 is, else 0 | code + live | [skip-tutorials.md](../randomizer/skip-tutorials.md) |
| `0x8024A2D8` | Lab_WorkDone | end of cleaning / awakening: marks pages 70-84, then 92, as seen; if they were unseen sets +0x12 = 1, which closes the Lab | code + live | [skip-tutorials.md](../randomizer/skip-tutorials.md) |
| `0x8024ABC4` | Hammer_ReadSwing | excavation hammer: remote shake, strength limited to 2.0-3.0 g and stored as 0-1 at +0x10 | Ghidra (not seen live) | [button-controls.md](../randomizer/button-controls.md) |
| `0x8024AC28` | Hammer_KindTest | cmpwi r3,2 (2 = shaken); keyboard_moves hooks it | ours | [button-controls.md](../randomizer/button-controls.md) |
| `0x8024AC6C` | Hammer_ForceLimit | lfs f0 (3.0 g, the strongest hit), swing force in f1; keyboard_moves hooks it | ours | [button-controls.md](../randomizer/button-controls.md) |
| `0x8024CE64` | LabClean_Update | one frame of the cleaning screen (+0xFDC state: 3 = tools work, 4-9 result films, 10 = result waits for A) | Ghidra | [controls-and-lab.md](controls-and-lab.md) |
| `0x8024D580` | LabClean_Turn | turns the block with the stick | Ghidra | [controls-and-lab.md](controls-and-lab.md) |
| `0x8024D9F8` | LabClean_UseTool | the tool in hand at work: A, pointer, swing | Ghidra | [controls-and-lab.md](controls-and-lab.md) |
| `0x8024F590` | LabClean_ChangeTool | may the tool be changed (the lesson says no) | Ghidra | [controls-and-lab.md](controls-and-lab.md) |
| `0x80250DA0` | LabClean_Hud | draws the cleaning screen's buttons and gauges | Ghidra | [controls-and-lab.md](controls-and-lab.md) |
| `0x8025413C` | LabClean_PointerRay | line from the camera through the pointer, to find the cube it touches; second part at 0x802541E0 | Ghidra | [controls-and-lab.md](controls-and-lab.md) |
| `0x8025FF6C` | CosmoDataList_SetCategory | (list, n): list window category at +0x3948 (0 equipment, 1 Spectrobes, 2 items = the 4 Rice Balls only, 3 minerals, 4 gear), page +0x3950 = 0 | | [menus.md](menus.md) |
| `0x80260134` | CosmoDataList_FillPage | fills the list window's 9 slots for its category; entries you haven't got show '???' and no picture (pictures from cosmo_data/pic/*_S/item_%03d.tpl) | | [menus.md](menus.md) |
| `0x80262B38` | StatusCard_Draw | status card of a Spectrobe: large picture spe_L and pic2, ending from the copy at 0x8064CAC8 | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x80265B38` | DigitTextures_Small | (font, n): texture record of small digit n (0-9) at font +0x502C + n*0x1C; the num_S panes use these | | [menus.md](menus.md) |
| `0x80265C4C` | LabTeam_ShutPictureName | two instructions: r4 = the name block_close.tpl, picture 102 of the Lab's window; team_slots.py makes it block_cover.tpl | disassembly | [team-slots-lock.md](../randomizer/team-slots-lock.md) |
| `0x80265C64` | Lab_PicturesLoaded | the end of loading the Lab's Spectrobe pictures (li r0,102: the cover's number); team_bar.py loads the riding Spectrobe's into 103 here | disassembly + play | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x80266138` | LabTeam_SetPicture | (window, pane, picture, 0): puts a picture on a slot's pane, Lab team screen | | [team-slots-lock.md](../randomizer/team-slots-lock.md) |
| `0x8026B024` | Enemy_HpEmpty | script enemy handle: its +0x78 byte, health ran out (condition enemyHpEmpty) | Ghidra | [controls-and-lab.md](controls-and-lab.md) |
| `0x8026B070` | Enemy_ActionIs1A | enemy's actor (`0x801397E0`(+0x38, 3)) is in action 0x1A (`0x801387A4`); condition 0x31 | Ghidra | [scripts.md](scripts.md) |
| `0x8026B268` | Enemy_ChangeLevel | script command changeEnemyLevel on a living enemy; its call at 0x8026B2C0 is the second enemy_limit.py hook | disassembly | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x8026C1C4` | Enemy_FindHandle | script enemy handle by number; +0x28 state (4 = active, 8 and up = dead), +0x38 actor id ? | Ghidra | [controls-and-lab.md](controls-and-lab.md) |
| `0x8026C46C` | Enemy_ActionIs1AByHandle | enemy handle -> its enemy, then Enemy_ActionIs1A (condition 0x31) | | [scripts.md](scripts.md) |
| `0x8026C504` | Enemy_Distance | an enemy handle's distance (float), used by conditions 0x3E/0x3F (to the player?) | Ghidra | [scripts.md](scripts.md) |
| `0x8026D068` | LabSong_Update | the Lab's song that awakens a fossil, each frame: state +0xEC (11 = your turn, 16 = failure, 12 and up = awake, 21 = naming), notes +0x7024 (8 bytes each: 0 remote, 1 Nunchuk), note now +0x7070; game_ram.awaken_screen reads it | Ghidra + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x8026DF9C` | LabSong_CheckNote | the song's check of one note: a blue one wants a shake of the remote (0x800A3D5C = 2), a pink one the start of a Nunchuk swing (0x800A4398) | Ghidra + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x8026DFD8` | Song_BlueTest | cmpwi r3,2 (2 = shaken): the blue note; keyboard_moves hooks it | ours | [button-controls.md](../randomizer/button-controls.md) |
| `0x8026E004` | Song_PinkTest | bl to the Nunchuk-swing test (0x800A4398): the pink note; keyboard_moves hooks it | ours | [button-controls.md](../randomizer/button-controls.md) |
| `0x80271510` | Lab_AwakenFossil | awakens a cleaned fossil: takes the fossil, creates the child (Spectrobe_StorageCreate), names it; only the Lab screen calls it | Ghidra | [logbook.md](logbook.md) |
| `0x802715AC` | Lab_AwakenFossil_Colour | in Lab_AwakenFossil: r5 = address of the new record's colour number, r4 = of its row; rare_colours.py hook | disassembly | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x80272DFC` | Unknown_Get_r13_1458 | returns the singleton at r13-0x1458 (?) | | [scripts.md](scripts.md) |
| `0x802746E0` | TreasurePoint_ItemCtor | dug-up object for minerals, food, gear and key items (takes a scale) | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x802749E4` | TreasurePoint_CubeCtor | dug-up object for fossils and the Rock Block (rises out of the ground, no scale) | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x80274A60` | TreasurePoint_CubeSpareVector | in TreasurePoint_CubeCtor: the constant (1) for a vector at +0x7D0 that is never read; dig_models keeps the start height there (-5; -15 for a weapon) | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x80274AB8` | TreasurePoint_CubeSpareModel | li r6,0 before ItemModel_Ctor, for the rising object (r4 = item model); dig_models asks for a second model if it is a shield | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x80274C34` | TreasurePoint_CubeStartHeight | in the rising object's update (0x80274AF8): loads the start height, -5 from the spot; dig_models reads it from the object's +0x7D4 | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x80274CC8` | TreasurePoint_CubeSpinStart | in the rising object's update: the angle (0,0,0) it starts to turn from at the top; dig_models gives its own angle (+0x6C0) | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x80274CDC` | TreasurePoint_CubeSpinArgs | in the rising object's update: fmr f3,f1, before its turning about x, y, z (f1-f3) is applied; dig_models hook, so that a lance turns about its own length | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x80275148` | TreasurePoint_Create | makes the object for a dug spot; fossils and Rock Block (test at 0x80275430) get the rising cube, the rest a scaled model | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x8027528C` | TreasurePoint_ModelCall | a dig spot is created: calls Treasure_PickupModelId; r25 = dig-spot number, the result goes to r26 (dig_models hook) | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x802752B4` | TreasurePoint_GearTest | in TreasurePoint_Create: kind 4 (Kyptos) goes to the scaled item at 0x80275514; dig_models sends it to TreasurePoint_RockBlockTest instead | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x80275430` | TreasurePoint_RockBlockTest | in TreasurePoint_Create: is the key item number 0x15 (Rock Block)? dig_models asks instead whether it is a weapon's model (r26 >= 0x40) | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x80275434` | TreasurePoint_RockBlockBranch | in TreasurePoint_Create: the branch that gives only the Rock Block (key-item number 0x15) the fossils' rising cube; the place to change to show it like other key items | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x8027547C` | TreasurePoint_CubeMade | in TreasurePoint_Create: right after the rising object is made for a Rock Block (r29); dig_models sets size (+0x780/784/788), angle and start height here | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x802754C0` | TreasurePoint_KeyItemScale | loads scale 1.5 for a key item other than the Rock Block | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x80275514` | TreasurePoint_GearItem | in TreasurePoint_Create: makes a Kyptos as a scaled item that pops up (1.5) | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x802755A4` | TreasurePoint_CreateEnd | in TreasurePoint_Create: where every kind goes on once its object is made | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x80275654` | TreasurePoint_StartGlow | starts the glow around a dug-up item (effect names at 0x8063B8E0): 9 by default, 10-14 by the dig spot's property (+0x6BC: 1 Fire, 2 Water, 3 Plant, 4 Sky, 5 Earth) | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x8027581C` | TreasurePoint_PutBack | takes a dug-up find away uncollected: its spot (+0x6B0) can be dug again; +0x6B8 = 0 | Ghidra + read live | [fossils.md](../randomizer/fossils.md) |
| `0x80275B48` | TreasurePoint_RequestModels | asks for pickup models 0-18 at every area load | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x80275C64` | TreasurePoint_LastRequest | last of the 19 model requests; r31 = the list (dig_models hook) | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x8027652C` | DugItems_Update | per frame, over the list of dug-up finds: one near a player is picked up through 0x800BB688 | Ghidra; list read live | [fossils.md](../randomizer/fossils.md) |
| `0x80276824` | DugItems_PutBackAll | puts every find that lies there back into the ground when no child is out (likely) | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x80276C84` | BattleXP_OffField | gives experience to the human who isn't in the fight | disassembly | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x80276E98` | BattleXP_Share | experience for a beaten enemy: adds it up and shares it out; the sum is loaded at 0x80277138 (our xp_rate.py hook) | disassembly | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x80277138` | BattleXP_Hook | loads the sum of a fight's experience into r24; xp_rate.py branches to its cave here | disassembly | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x80277798` | BattleXP_Give | adds an amount of experience to one character | disassembly | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x80285EBC` | PuppetRes_Load | gives a character model its memory by kind (request +0x170): finds or makes the record of its three files (model, _KEY, _EFF); kind 4 has none, which crashes at 0x802861B8; ordinary enemies: [enemy-data.md](enemy-data.md) | Ghidra + a crash | [team-slots.md](../randomizer/team-slots.md) |
| `0x80286080` | CharaPack_EnemySize | in PuppetRes_Load: an ordinary enemy (kinds 10-11) reserves 1 MB; patched to its files' true size (enemy_memory.py) | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x80286440` | CharaPack_FindFree | first of the 64 records that is free: address 0 in the game, size 0 with our patch at 0x80286458 | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x80286458` | CharaPack_FreeTest | the word in CharaPack_FindFree that reads the address; patched to read the size (enemy_memory.py) | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x8028647C` | CharaPack_Reserve | (record, size, from the top, pool: 0 MOTION, 1 STAGE, 2 MOTION or else LAY_MARIONE): reserves the block; the result isn't checked for 0 | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x80286A8C` | CharaFile_Ready | 0 when a character's file is loaded (state 4) | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x80286CB8` | CharaPack_Init | start-up: the five lasting records (Rallen, Jeena, ship, child, adult) | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x80286E88` | CharaFile_Update | every frame: opens, binds and lets go of character files; a record nobody uses gives its block back | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x8028707C` | CharaFile_Open | in CharaFile_Update: opens a file at its record's address; hooked (enemy_memory.py) | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x80287120` | CharaFile_AfterOpen | in CharaFile_Update: past the opening, where a file that must wait goes on | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x80287730` | CharaFile_Size | (name) -> file size rounded up to 32 | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x8028A580` | TalkMap_Find | looks partner h up in the TalkServer's map, returns its talk record or 0 | Ghidra | [scripts.md](scripts.md) |
| `0x8028B67C` | Talk_Bind | binds talk n to partner h: record +0x50 = n, +0x54 = 1, +0x55 = 0, +0x58 = mode | Ghidra | [scripts.md](scripts.md) |
| `0x8028B720` | Talk_Unbind | clears partner h's bound talk (record +0x50 part, mode 0) | Ghidra | [scripts.md](scripts.md) |
| `0x8028B7A0` | Talk_MarkDone | sets partner h's talk-done byte +0x55 (called at the end of a talk) | Ghidra + live | [scripts.md](scripts.md) |
| `0x8028B888` | Talk_Sleep | puts partner h to sleep: record +0x5C = 1 (sleepActor) | Ghidra + live | [scripts.md](scripts.md) |
| `0x8028B8DC` | Talk_Wake | wakes partner h: record +0x5C = 0 (wakeupActor) | Ghidra + live | [scripts.md](scripts.md) |
| `0x8028B930` | Talk_RecordAsleep | returns talk record h's asleep byte +0x5C (condition 0x20 actorAsleep) | Ghidra + live | [scripts.md](scripts.md) |
| `0x8028CC84` | Talk_RefreshPrompt | redraws a partner's talk prompt after sleep/wake (?) | Ghidra + live | [scripts.md](scripts.md) |
| `0x8028D254` | Talk_End | end-of-talk cleanup: marks the partner's talk done, resets the talk state | Ghidra | [scripts.md](scripts.md) |
| `0x8028F20C` | TalkState_Done | returns the talk-done byte (+5 of a record's +0x50 part = record +0x55) | Ghidra + live | [scripts.md](scripts.md) |
| `0x80290BC4` | TalkServer_Ctor | TalkServer constructor; vtable 0x8064FB34 | | [scripts.md](scripts.md) |
| `0x80290D44` | TalkServer_StartTalkMode | holds mode event 27 (modes 5 and 6 -> 16, talk mode) when a talk wants to start; the event waits while another mode is active (name is ours, likely) | | [enemy-data.md](enemy-data.md) |
| `0x80290E4C` | TalkServer_Sleep | TalkServer vtable +0x28(h): Talk_Sleep | Ghidra | [scripts.md](scripts.md) |
| `0x80290E78` | TalkServer_Wake | TalkServer vtable +0x2C(h): Talk_Wake | Ghidra | [scripts.md](scripts.md) |
| `0x80290EFC` | TalkServer_IsAsleep | TalkServer vtable +0x38(h): is partner h asleep (condition 0x20) | Ghidra + live | [scripts.md](scripts.md) |
| `0x80290F28` | TalkServer_Bind | TalkServer vtable +0x3C(h, n, mode): unbind, then Talk_Bind | Ghidra | [scripts.md](scripts.md) |
| `0x80290FB0` | TalkServer_TalkDone | TalkServer vtable +0x44(h): has h's bound talk ended (condition 0x19) | Ghidra + live | [scripts.md](scripts.md) |
| `0x80291610` | TalkServer_Get | returns the TalkServer (r13-0x13F8; TalkServer.cpp) | Ghidra | [scripts.md](scripts.md) |
| `0x8029A924` | Lab_OwnsCube | 1 if the player owns the first Expansion Cube (inventory kind 4, count of row 155), else 0; the Lab asks it for the Incubator room, its buttons and the feeding lesson | disassembly + live | [skip-tutorials.md](../randomizer/skip-tutorials.md) |
| `0x8029A980` | Lab_OwnsCube2 | 1 if the player owns Expansion Cube 2 (count of row 156, record at r13-0x582C); asked only at 0x803BF82C for the Incubator boxes shown | Ghidra | [team-slots-lock.md](../randomizer/team-slots-lock.md) |
| `0x8029A9DC` | Lab_OwnsCube3 | same for Cube 3 (r13-0x5828); asked only at 0x803BF840 | Ghidra | [team-slots-lock.md](../randomizer/team-slots-lock.md) |
| `0x8029AA38` | Lab_OwnsCube4 | same for Cube 4 (r13-0x5824); asked only at 0x803BF854 | Ghidra | [team-slots-lock.md](../randomizer/team-slots-lock.md) |
| `0x8029AA94` | TeamSlots_Open34 | are battle slots 3-4 (and search slot 2) open? always yes; not asked any more with battle_slots | | [team-slots-lock.md](../randomizer/team-slots-lock.md) |
| `0x8029AA9C` | TeamSlots_Open56 | are battle slots 5-6 (and search slot 3) open? always yes; not asked any more with battle_slots | | [team-slots-lock.md](../randomizer/team-slots-lock.md) |
| `0x8029B24C` | Field_SummonChild | calls the group's active child in the field; no fixed slot count | Ghidra | [team-slots.md](../randomizer/team-slots.md) |
| `0x8029C12C` | PlayerServer_Ctor | PlayerServer constructor; vtable 0x80650790 | | [scripts.md](scripts.md) |
| `0x8029C41C` | PlayerServer_Get | returns the PlayerServer (r13-0x13E8; PlayerServer.cpp) | Ghidra | [scripts.md](scripts.md) |
| `0x8029D91C` | Story_LineChanged | story line n's (chapter, section, step) differs from a 3-byte-per-line copy (stage +0x30) | Ghidra | [scripts.md](scripts.md) |
| `0x8029F9F8` | LabTeam_Init | Lab team screen (Lab +0x7F24): builds it; 72 animations at +0x2E8, 12 hit panes at +0x12A8, 68 panes at +0x14EC | Ghidra | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x802A0060` | LabTeam_OpenCall | the call of LabTeam_Draw as the Lab's team screen opens | disassembly + play | [team-slots.md](../randomizer/team-slots.md) |
| `0x802A0370` | LabTeam_PressA | Lab team screen: A on a slot; skips a slot whose shut mark (+0x17C4 + slot) is set | | [team-slots-lock.md](../randomizer/team-slots-lock.md) |
| `0x802A080C` | LabTeam_PointedPlace | with 0x802A0814 one of 8 readers of the Lab's places table (0x805EAD78): the place of the frame under the pointer, to draw that Spectrobe; missed at first, which crashed the Lab | disassembly + play | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x802A09B8` | LabTeam_Draw | (team object): draws the Lab's team frames; called when the screen opens | disassembly + play | [team-slots.md](../randomizer/team-slots.md) |
| `0x802A0A80` | LabTeam_SetState | (screen, state, at once): sets the state from outside; at once = jumps the animations to their end | Ghidra | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x802A0D50` | LabTeam_ShowActive | every draw: lights the frame of the active fighter and child; the child's part (0x802A0E80) is rewritten by team_bar.py | Ghidra + play | [team-slots.md](../randomizer/team-slots.md) |
| `0x802A0EE4` | LabTeam_Highlight | Lab team screen: highlight, name and level of the slot under the cursor | Ghidra | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x802A1680` | LabTeam_OptionCount | Lab team screen: how many places can be chosen in each state (9 = 6 battle + 3 search) | Ghidra | [team-slots.md](../randomizer/team-slots.md) |
| `0x802A19D4` | LabTeam_DrawIcons | Lab team screen: the 9 creature pictures, and whether the held one is of the wrong kind (+0x19) | Ghidra | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x802A1D68` | LabTeam_PickedFrame | Lab team screen: frame 0-8 of the picked slot (+0x1C), -1 = none | Ghidra | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x802A1DAC` | LabTeam_FrameAt | (team object): the frame under the cursor or pointer (0-5 battle, 6-8 search, -1 none) | Ghidra + play | [team-slots.md](../randomizer/team-slots.md) |
| `0x802A1DF0` | LabTeam_HeldPlace | Lab team screen: place of the held Spectrobe, -1 = none | Ghidra | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x802A1E44` | LabTeam_PlaceAt | Lab team screen: place under the pointer, -1 if it is marked closed | Ghidra | [team-slots.md](../randomizer/team-slots.md) |
| `0x802A1F0C` | LabTeam_PutIn | Lab team screen: puts the chosen Spectrobe in the slot | | [team-slots-lock.md](../randomizer/team-slots-lock.md) |
| `0x802A1FDC` | LabTeam_CursorRecord | Lab team screen: record of the Spectrobe under the cursor | Ghidra | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x802A2048` | LabTeam_SetShut | (screen) sets the 9 shut marks at +0x17C4 and the block pictures, at each redraw (ends 0x802A2218); rewritten by team_slots.py | | [team-slots-lock.md](../randomizer/team-slots-lock.md) |
| `0x802A214C` | LabTeam_FreeRoom | free up to 0x802A2218 (51 instructions) when battle_slots is on: the rest of the rewritten LabTeam_SetShut | team_slots.py | [team-slots.md](../randomizer/team-slots.md) |
| `0x802A8C68` | CosmoData_Ctor | Cosmolink Data screen (factory screen 0x47, 0x58 bytes): a controller that builds the category page (screen 0x46, at +0x44) and the list window (screen 0x45, at +0x4C) | | [menus.md](menus.md) |
| `0x802AA3B8` | SaveSelect_Ctor | save-file list, factory screen 0xA, 0x10DC bytes, vtable `0x80651BE0`; file list at +0xE90 (saves 0-2, 3 = no save), file popup at +0xF04 (Start, Edit Profile Name, Wi-Fi, Delete Data) | Ghidra + live | [menus.md](menus.md) |
| `0x802AD2B4` | SaveSlot_Planet | planet shown on a save slot, from the saved area (StageTable +4; ships by their own list) | Ghidra | [area-warp.md](area-warp.md) |
| `0x802BB6FC` | ModeManager_Get | returns the Mode_Manager (r13-0x12A0; Mode_Manager.cpp); vtable +0x2C = mode id active | Ghidra | [scripts.md](scripts.md) |
| `0x802BB9D4` | ModeServer_RebuildEventFlags | rebuilds the per-event flags (`+0x48`) from the two event lists | Ghidra | [area-warp.md](area-warp.md) |
| `0x802BE58C` | HomeMenu_Ctor | makes the HOME menu's object; starts with allowed = 0 | | [menus.md](menus.md) |
| `0x802BE6F8` | site_HomeMenu_AllowedStart | `stb r4,0x3F1(r30)` in the constructor: allowed starts at 0; skip_boot.py stores r0 (3) instead, so HOME works without the strap warning | code + live | [menus.md](menus.md) |
| `0x802BEA74` | HomeMenu_CheckAllowed | after a HOME press (button 0x2000): reads allowed, opens the menu only if it isn't 0 | | [menus.md](menus.md) |
| `0x802BF428` | site_HomeMenu_ResetBranch | after the library has closed: picked 2 (Reset) asks for a restart. Too late to stop it: the picture is black by then | code + live | [menus.md](menus.md) |
| `0x802C0050` | HomeMenu_SetAllowed | `(menu, 0 or 1)`: virtual +0x10; the one call found is in the strap warning, SceneStrap_Update | | [menus.md](menus.md) |
| `0x802C0090` | HomeMenu_Create | makes the HOME menu's object once and keeps it in HomeMenu_Ptr | | [menus.md](menus.md) |
| `0x802C00F4` | HomeMenu_Get | returns HomeMenu_Ptr | | [menus.md](menus.md) |
| `0x802C0648` | HomeMenu_IsAllowed | `(menu)`: virtual +0x14 | | [menus.md](menus.md) |
| `0x802D3510` | ItemBox_SetItem | set-up of the "Obtained: ..." box: name and picture of one ItemTable row | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x802D3540` | ItemBox_NameCall | in ItemBox_SetItem: the call of String_Get for the item's name; owner_boxes.py hooks it to show our text | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x802D3C1C` | ItemBox_Ctor | constructor of the item box window; its text field has room for 255 letters | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x802D4370` | ItemBox_LoadPicture | loads the item box's picture: item_pic/<the ItemTable row's name>.tpl | | [fossils.md](../randomizer/fossils.md) |
| `0x802D5E74` | PickupModel_ToItemModel | pickup-model id -> row of the ItemModel name table (0x8063AEE0); -1 = none | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x802D5E78` | PickupModel_Default | li r5,-1: the result for a pickup model with no item model (dig_models hook) | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x802D5E7C` | PickupModel_RangeCheck | bgt after cmplwi r3,29; dig_models' convert hook goes back here | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x802F77DC` | PlanetMenu_Open | sets +8, clears the result and makes the running menu (0x4F60 bytes) | code + live | [menus.md](menus.md) |
| `0x802F7878` | PlanetMenu_Update | each frame: runs the open menu; when it is done keeps the picked planet at +0xC and deletes the menu | code + live | [menus.md](menus.md) |
| `0x802F7DF0` | PlanetMenu_Picked | running menu: the PlanetTable row picked, -1 if it is where you are (+0x40 = +0x3C) | code + live | [menus.md](menus.md) |
| `0x802F8398` | PlanetMenu_Run | running menu, each frame: the state machine, the highlight, the models and the confirm box | Ghidra | [menus.md](menus.md) |
| `0x802F8B84` | PlanetMenu_State | running menu: its states at +0x30 (8 = pick a planet, 9 = the question, 10 to 16 = leaving, 12 = leaving without a flight) | Ghidra | [menus.md](menus.md) |
| `0x802F9224` | PlanetMenu_Back | states 7 and 8: B, or A on the Back button, goes to state 12 | Ghidra | [menus.md](menus.md) |
| `0x802F93C4` | PlanetMenu_Pick | state 8: left/right move the highlight over the open planets, the pointer sets it, A takes it (the planet he is on: leaves) | Ghidra | [menus.md](menus.md) |
| `0x802F96C4` | PlanetMenu_Confirm | state 9: the Yes / No question; +0x4E9C 0 = Yes, 1 = No; A answers | Ghidra | [menus.md](menus.md) |
| `0x802F9934` | PlanetMenu_Highlight | fills the mask of open planets (+0x38), where he is (+0x3C) and a newly opened planet (+0x44), and moves the highlight (+0x40) | Ghidra | [menus.md](menus.md) |
| `0x802FBDFC` | PlanetMenu_SetHighlight | highlights planet n if its bit in the mask +0x38 is set; 0 = it is closed | Ghidra | [menus.md](menus.md) |
| `0x802FBEAC` | PlanetMenu_RowOf | planet number in the menu -> PlanetTable row | code + live | [menus.md](menus.md) |
| `0x802FBF0C` | PlanetMenu_NumberOf | PlanetTable row -> planet number in the menu | Ghidra | [menus.md](menus.md) |
| `0x802FDF88` | PlanetMenu_Get | returns the planet menu object (`0x807830BC`) | code + live | [menus.md](menus.md) |
| `0x803029F8` | Int_Equals | returns 1 when *a == b (used by PlayerServer state checks) | | [scripts.md](scripts.md) |
| `0x80309190` | Spectrobe_Create | creates a Spectrobe; every naming site calls it | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x80309468` | NewGame_GiveSpectrobes | gives the new game's four Spectrobes: Spectrobe_Create for each NewGame_Spectrobes entry, then puts them in the party (only caller 0x8030B5E8) | main.dol disassembly | [evolution.md](../randomizer/evolution.md) |
| `0x80338A74` | LabInfo_MarkForm | (screen, i): sets flag set 1 bit LabFormActorRows[i] (the Database at save points, labo/info/labo_select00); called from 0x80337E00, which also shows creature row DatabaseCreatureRows[i] | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x8033C584` | ShipMenu_Update | ship destination (planet) menu; case 6 sets pending + held event `0x19` | Ghidra + RAM recording | [area-warp.md](area-warp.md) |
| `0x80346958` | SkillText_OfForm | (creature row, skill kind, 0 name / 1 text / 2 other): what 0x8034AFAC fills a page with; the Spectrobe pages of the Database at save points | disassembly + live | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x80351E48` | HelpWindow_Update | (window): loads the page if byte +0x44 is 1, copies the next state +0x34 to the state +0x30 (0 opening, 2 closed), takes A | code + live | [skip-tutorials.md](../randomizer/skip-tutorials.md) |
| `0x80351EA0` | HelpWindow_SetPage | (window, n): shows tutorial / help page n (n = its flag set 7 bit) | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x8035B780` | TreasureMark_Setup | picks a sparkle's look (mark +0x6E8, index into the effect names at 0x8063B8E0) from the spot's property; Dark Crystal contents get the dark one | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x8035B83C` | TreasurePointMark_PickEffect | inside the setup: picks the effect; 18 words replaced so that an effect number in the spot's flags (bits 8 and up; a Lost Memo spot still to do) wins | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x8035B940` | TreasureMark_Show | starts the mark's effect (+0x6E8) if it isn't running (+0x690) | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x8035B994` | TreasureMark_Hide | stops the mark's effect | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x8035BB18` | TreasureMark_CreateAll | at area load, makes one ground sparkle per dig spot whose record exists, is active and is not kind 5 | Ghidra | [logic.md](../randomizer/logic.md) |
| `0x8035BE08` | TreasureMark_UpdateAll | each frame: shows at most the 10 nearest sparkles in range that fit the active Child | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x8035D528` | LabLesson_BoxShowing | is a help page of the lesson on the screen | Ghidra | [controls-and-lab.md](controls-and-lab.md) |
| `0x8035D5E4` | LabLesson_Update | one frame of the Lab's cleaning lesson: help pages and wanted tool | Ghidra | [controls-and-lab.md](controls-and-lab.md) |
| `0x8035D934` | LabLesson_GoalCheck | is this tool's goal reached: laser 50%, hammer 90% cleaned, drill until only dust is left | Ghidra | [controls-and-lab.md](controls-and-lab.md) |
| `0x80367E44` | Debug_KeyTableLoop | gets the save's key set (set 3) and looks up KeyTable rows 0-259 but uses neither: dead code, the only non-script use of set 3 found; caller 0x800B547C? | main.dol disassembly | [archipelago.md](../archipelago/archipelago.md) |
| `0x80369420` | ModeScratchpad_Get | returns the Mode_Scratchpad object (r13-0xBB0) | Ghidra | [scripts.md](scripts.md) |
| `0x80369428` | Battle_Exists | nonzero while a battle object exists (script condition 0x66 inBattle) | | [scripts.md](scripts.md) |
| `0x80370DB8` | SakeRank_ClearAll | clears SakeRankings (0x806B3E50); called only by the save-file list's two new-game paths 0x802AC698 / 0x802ACA38 | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x80371090` | SakeRank_AfterUpload | Wi-Fi ranking step machine; at its end writes a record's +0x140-+0x155 (timestamp, valid bytes)? | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x80373B34` | TwoStepAction_Update | waits for both controllers held up (movement slot 10), then both swung (slot 11); which attack is not known ? | Ghidra (not seen live) | [button-controls.md](../randomizer/button-controls.md) |
| `0x80380884` | RankingMenu_Fill | ranking menu: for each of the 29 rankings reads record +0x150 | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x8038536C` | RankingScreen_Fill | ranking screen: shows a record's entries (only its +0x148 count of them) and its date | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x8038605C` | QuickMenu_ListInit | quick menu: its list holds at most 6 entries | Ghidra | [team-slots.md](../randomizer/team-slots.md) |
| `0x80386704` | QuickMenu_Build | quick menu in the field: lists the filled places of the group (0-5); 0x8038684C is its twin | Ghidra | [team-slots.md](../randomizer/team-slots.md) |
| `0x8038BAEC` | PlayerServer_SubState | sub-state read by condition 0x48 (?) | Ghidra | [scripts.md](scripts.md) |
| `0x8038D648` | CardCode_Check | compares the 9 typed digits with each code entry | Ghidra | [card-codes.md](card-codes.md) |
| `0x80391EF4` | CardCode_AlreadyHave | "already have it?" (Spectrobe with that skin / item code used) | Ghidra | [card-codes.md](card-codes.md) |
| `0x80391FC8` | CardCode_Grant | passes `&rewards[entry]` on to be given | Ghidra | [card-codes.md](card-codes.md) |
| `0x80392034` | CardCode_MarkItemUsed | marks an item code used | Ghidra | [card-codes.md](card-codes.md) |
| `0x803920A0` | CardCode_CreateSpectrobe | makes the code's Spectrobe with `&skins[entry]` | Ghidra | [card-codes.md](card-codes.md) |
| `0x80392170` | CardCode_GiveItem | adds a code's item | Ghidra | [card-codes.md](card-codes.md) |
| `0x803921D8` | CardCode_DefaultName | card screen's default name (name-id table `0x805F9494`) | Ghidra | [card-codes.md](card-codes.md) |
| `0x803A3AE4` | TalkMode_Asleep | returns byte +4 of a record's +0x58 part (the asleep byte) | Ghidra + live | [scripts.md](scripts.md) |
| `0x803A88A8` | PauseMenu_HasChild | pause menu, Spectrobe entry: is a child in places 0-2? | Ghidra | [team-slots.md](../randomizer/team-slots.md) |
| `0x803A8C70` | PauseTeam_PlaceCall | Line Up: asks for the place under the cursor (0x803AAFD8), kept at menu +0x728 for the help line and the card | disassembly + play | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x803A8DAC` | PauseTeam_HelpLimit | li r3,3 in the pause menu's Line Up: from this place on the help line says battle, below it search; team_bar.py makes it 6 | disassembly + play | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x803A91B8` | PauseTeam_ShutPictureNumber | li r3,-1: the number (+0x5378) of the shut slot's picture in the pause menu's team window, the same as an empty slot's; team_slots.py makes it -2 | seen in play | [team-slots-lock.md](../randomizer/team-slots-lock.md) |
| `0x803A94DC` | PauseTeam_ShutPictureName | two instructions: r4 = the path of block_close.tpl, picture -1 of the pause menu's team window; team_slots.py makes it block_cover.tpl | disassembly | [team-slots-lock.md](../randomizer/team-slots-lock.md) |
| `0x803A9644` | PauseTeam_FindPicture | (window, number): that slot picture, or 0; 12 of the team (numbers +0x59B0), block_close.tpl (+0x5378), block_cover.tpl or S034C.tpl (+0x537C) | | [team-slots-lock.md](../randomizer/team-slots-lock.md) |
| `0x803A96B0` | PauseTeam_SetPicture | (window, pane, picture): the same on the pause menu's team screen; pictures are numbers of `0x803A9644` | | [team-slots-lock.md](../randomizer/team-slots-lock.md) |
| `0x803A9A84` | PauseTeam_Init | pause menu's team screen (menu +0x69BC): builds it; 86 animations at +0x1C8, 77 panes at +0x164C, no room behind either | Ghidra | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x803A9F98` | PauseTeam_OpenCall | the call of PauseTeam_Draw as Line Up opens | disassembly + play | [team-slots.md](../randomizer/team-slots.md) |
| `0x803AA088` | PauseTeam_PickCall | the team screen's call of PauseTeam_PickFirst (A) | disassembly + play | [team-slots.md](../randomizer/team-slots.md) |
| `0x803AA1F8` | PauseTeam_MoveCursor | pause menu team screen: moves the cursor (+4: 0-5 battle, 6-9 search), up and down change the list | Ghidra | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x803AA390` | PauseTeam_PickFirst | pause menu team screen: picks who goes first, moves nobody | | [team-slots-lock.md](../randomizer/team-slots-lock.md) |
| `0x803AA57C` | PauseTeam_PickPlace | A on a frame: frame number - 6 = the child's place (5 instructions); team_bar.py asks the place table instead | disassembly + play | [team-slots.md](../randomizer/team-slots.md) |
| `0x803AA5A4` | PauseTeam_RideCall | the call of PauseTeam_CanRide after A | disassembly + play | [team-slots.md](../randomizer/team-slots.md) |
| `0x803AA61C` | PauseTeam_Draw | (team object): the same for the pause menu's team screen | disassembly + play | [team-slots.md](../randomizer/team-slots.md) |
| `0x803AA690` | PauseTeam_ShowActive | the same for the pause menu's team screen; the child's part (0x803AA7C0) is rewritten by team_bar.py | Ghidra + play | [team-slots.md](../randomizer/team-slots.md) |
| `0x803AA7FC` | PauseTeam_Highlight | pause menu team screen: highlight of the slot under the cursor | Ghidra | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x803AABAC` | PauseTeam_DrawIcons | pause menu team screen: the 9 creature pictures, Pegatinum's apart | Ghidra | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x803AAFD8` | PauseTeam_PlaceAt | (team object): the save place of the frame under the cursor (+4), from the table 0x805FC330; -1 = none | Ghidra + play | [team-slots.md](../randomizer/team-slots.md) |
| `0x803AB000` | PauseTeam_SetShut | the same for the pause menu's team screen, marks at +0x1948 (ends 0x803AB200); rewritten by team_slots.py | | [team-slots-lock.md](../randomizer/team-slots-lock.md) |
| `0x803AB110` | PauseTeam_FreeRoom | free up to 0x803AB200 (60 instructions) when battle_slots is on: the rest of the rewritten PauseTeam_SetShut | team_slots.py | [team-slots.md](../randomizer/team-slots.md) |
| `0x803ACD6C` | ItemBoxMode_Start | item box screen: makes its window and hands it the row from the mode scratchpad (32-bit) | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x803ACDC4` | ItemBoxMode_SetItemCall | in ItemBoxMode_Start: the call of ItemBox_SetItem(window, row, 0); owner_boxes.py hooks it to split our wide number | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x803B310C` | PauseTeam_CanRide | may the riding Spectrobe be called here? asked for a frame without a place | Ghidra | [team-slots.md](../randomizer/team-slots.md) |
| `0x803B4FC0` | ModeConnectDS_SetResult | Mode_ConnectDS: writes its result (+0x37C, 1 or 2) to Mode_Scratchpad +0x14 | | [scripts.md](scripts.md) |
| `0x803B5DDC` | Bonus_GiveKomainu | gives a bonus Komainu: the first if key 91 is set and 93 is not, another tied to 92 (gold and silver, by the key names?) | Ghidra | [logbook.md](logbook.md) |
| `0x803B64B0` | Spawn_StopAtWall | traces a line from the player to the wanted enemy place; with a wall in the way the enemy starts exactly on the wall | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x803B67A8` | Stage_RequestSpawnAtSlot | records an enemy spawn at a spawn slot: (stage+8, &slot, mode), mode 1 = around the point; used by script commands popEnemy, addEnemyToPoint, addEnemyAroundPoint | Ghidra | [spawn-points.md](spawn-points.md) |
| `0x803B68A0` | Spawn_PlaceRequest | asks for the place of one enemy; addEnemyAroundPlayer (0x8013DC40) calls it with mode 3, and 0x803B694C (its worker) adds the offset to the player's position | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x803B6A44` | Enemy_AddToPoint | enemy-side spawn function, once taken for the script command (that is `Script_addEnemyToPoint_cmd`, 0x8013DEB4); hooking it never ran for field enemies; Ghidra puts it inside `FUN_803B694C` | Ghidra + Dolphin | [cheats.md](cheats.md) |
| `0x803BB748` | RisingNumbers_GetFree | a free one of the 128 rising numbers, or 0 | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x803BD640` | SakeRank_Clear | (block): zeroes 0x26F8 bytes (the ranking block, in RAM or in the file) | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x803BD648` | SakeRank_Clear_End | last word of SakeRank_Clear (b memset); Archipelago builds go to our code here, which clears and then writes the seed mark into a new save | | [archipelago-world.md](../archipelago/archipelago-world.md) |
| `0x803BD64C` | SakeRank_Record | (block, &r): ranking record r = block + 0x158 r | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x803BD9F8` | SakeRank_Download | fills one ranking record's 8 entries (0x28 bytes each) from a Wi-Fi download; only reached through a callback set at 0x803BE2CC | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x803BE4F0` | SakeRank_Event | [SakeStorage] request results; case 4 writes a record's +0x148 / +0x14C | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x803C0558` | SpePointer_ctor | builds one Wii Remote pointer (0x140 bytes, vtable 0x806631F8; SpePointer.cpp) | Ghidra | [scripts.md](scripts.md) |
| `0x803C0B34` | Pointer_Flag44 | (pointer): byte +0x44; SelectList_MoveByPointer takes the pointer when this (with +0x89 set) or Pointer_Shown is nonzero | | [menus.md](menus.md) |
| `0x803C0B78` | Pointer_On | (pointer): nonzero when the pointer is on screen and usable | | [menus.md](menus.md) |
| `0x803C0C80` | Pointer_Pos | (pointer): the pointer's position, two floats returned in r3/r4 (passed to SelectList_HitTest) | | [menus.md](menus.md) |
| `0x803C2018` | SpePointer_ClearMarks | Wii Remote pointer method +0x1C: empties the mark list (+0x14) and releases the +0x20 target list | | [scripts.md](scripts.md) |
| `0x803C20CC` | SpePointer_AddMark | Wii Remote pointer method +0x20(&(kind, value)): adds a mark to its list (+0x14 array, +0x18 count, at most 6, no duplicates); +0x54 count, +0x58(i) get | Ghidra | [scripts.md](scripts.md) |
| `0x803C21A0` | SpePointer_HasMark | Wii Remote pointer method +0x24(&(kind, value)): true if the mark list has it; skips kind-2 entries | | [scripts.md](scripts.md) |
| `0x803C30D0` | SpePointer_UpdateTargets | Wii Remote pointer: on a target change, updates the selected targets (+0x58 list) and their lock-on state | | [scripts.md](scripts.md) |
| `0x803C4090` | Pointer_Shown | (pointer): byte +0x100; see Pointer_Flag44 | | [menus.md](menus.md) |
| `0x803C6ED4` | ModeChallenge_SetQuit | Mode_Challenge: sets Mode_Scratchpad byte +0x24 (challengeQuit) | | [scripts.md](scripts.md) |
| `0x803C9974` | SceneStrap_Ctor | the Wii Remote strap warning, vtable 0x80663758 | | [menus.md](menus.md) |
| `0x803C9AC0` | SceneStrap_Update | `(scene, server)`: shows the picture; once it has finished (picture +0x21) asks for scene 4 | | [menus.md](menus.md) |
| `0x803C9B48` | SceneStrap_AllowHome | the strap warning allows the HOME menu here, once its picture has loaded and a short time has passed; skip_boot.py leaves the scene before that and allows it in HomeMenu_Ctor instead | | [menus.md](menus.md) |
| `0x803C9B78` | SceneStrap_WaitBranch | stays in the strap scene until its picture has finished; skip_boot.py makes it a nop | | [menus.md](menus.md) |
| `0x803C9BA4` | SceneStrap_NextScene | `li r4,4`: the scene after the strap warning; skip_boot.py makes it 12 (memory check) | | [menus.md](menus.md) |
| `0x803C9C1C` | SceneStrap_Exit | hides the picture and marks it to be removed | | [menus.md](menus.md) |
| `0x803CCAC0` | SceneLogoDIS_Ctor | the Disney logo film, vtable 0x80663938 | | [menus.md](menus.md) |
| `0x803CCB94` | SceneLogoDIS_Update | plays the Disney logo film | | [menus.md](menus.md) |
| `0x803CCCFC` | SceneLogoDIS_Next | names the scene after the Disney logo: 12 (memory check), or 8 | | [menus.md](menus.md) |
| `0x803CF410` | FossilFull_Found | screen 0x4B (LayoutSceneStoneDelete, no free place for a cleaned fossil): shows "Found: ... You must clear space" | Ghidra + live | [archipelago.md](../archipelago/archipelago.md) |
| `0x803CF6B0` | FossilFull_AskMenu | screen 0x4B: "Go to the Cosmo Menu to make space?" (1 = yes, 2 = no) | Ghidra + live | [archipelago.md](../archipelago/archipelago.md) |
| `0x803CF980` | FossilFull_AfterMenu | screen 0x4B: after the discard menu; with a free place it stores the fossil and sets screen +0x38 to 0 | Ghidra + live | [archipelago.md](../archipelago/archipelago.md) |
| `0x803CFAE4` | FossilFull_AskSure | screen 0x4B: "You will not be able to obtain this item. Are you sure?" | Ghidra + live | [archipelago.md](../archipelago/archipelago.md) |
| `0x803CFDAC` | FossilFull_End | screen 0x4B: last step for both answers; r3 = the screen, +0x38 = 0 if the fossil was stored, else its row (turned down); hooked by declined_fossil.py | Ghidra + live | [archipelago.md](../archipelago/archipelago.md) |
| `0x803CFF6C` | ModeRetry_Update | Retry mode (0x25): restores health (0x803D0090), then AreaChange_FromSaveObj | | [archipelago-death-link.md](../archipelago/archipelago-death-link.md) |
| `0x803D0090` | ModeRetry_Revive | Retry: restores a character record whose health is below 1 and may pick another partner | | [archipelago-death-link.md](../archipelago/archipelago-death-link.md) |
| `0x803D020C` | AreaChange_FromSaveObj | area change with area/entrance from a save-side object | Ghidra | [area-warp.md](area-warp.md) |
| `0x803D200C` | Play_StopNow | stops the player and field parts; switches on lock bytes +0x14 and +0x124 of the object at [r13-0x13E8] | disassembly + live | [archipelago.md](../archipelago/archipelago.md) |
| `0x803D20B0` | Play_ReleaseNow | undoes Play_StopNow | disassembly + live | [archipelago.md](../archipelago/archipelago.md) |
| `0x803D233C` | Play_Stop | asks the game to stop the player and the field (request 1 at [r13-0x7FC] +8, done on the next frame by 0x803D200C); used by menus, item boxes and script scenes | disassembly + live | [archipelago.md](../archipelago/archipelago.md) |
| `0x803D2350` | Play_Release | asks the game to let the player act again (request 2, done by 0x803D20B0); an item box does it when it closes; called by declined_fossil.py when no box comes | disassembly + live | [archipelago.md](../archipelago/archipelago.md) |
| `0x803D2850` | ModeReload_Update | Reload mode (0x26): opens the load screen, then AreaChange_FromSaveObj2 | | [archipelago-death-link.md](../archipelago/archipelago-death-link.md) |
| `0x803D2A70` | AreaChange_FromSaveObj2 | same, entrance from vtbl +0x6C, held event | Ghidra | [area-warp.md](area-warp.md) |
| `0x803D3000` | CodeSplit_GameLibrary | not a function: rounded line between the game's own code (below) and the SDK and library code (above), placed by where source file names and SDK version texts are used | main.dol (inferred) | |
| `0x803D3E34` | OSInit | SDK start-up; picks the heap end (we patch 10 instructions at `0x803D3FB0`) | Ghidra, start checked live | [code-patches.md](code-patches.md) |
| `0x803D3ED8` | OSInit_ReadBi2 | where OSInit reads the disc's settings: 0x8175F88C (debug switch) and 0x8175F8A4 (controller setting); builds write nothing in 0x8175F880-0x8175F8C0 | main.dol | [code-patches.md](code-patches.md) |
| `0x803D5370` | OSSetMEM1ArenaHi | SDK: sets the heap end | Ghidra | [code-patches.md](code-patches.md) |
| `0x803D5380` | OSSetArenaHi | SDK: another arena-high setter, only on reset/reboot paths? | Ghidra | [code-patches.md](code-patches.md) |
| `0x803E2D50` | DVD_PathToEntry | disc path -> file entry number; follows . and .. (Nintendo's DVDConvertPathToEntrynum, likely) | disassembly | [fossils.md](../randomizer/fossils.md) |
| `0x80420C64` | IsWidescreen | returns 1 when the Wii is set to 16:9; the hit test then scales panes with flag 4 by 0.825 (`0x807859E8`) | main.dol + live | [menus.md](menus.md) |
| `0x80426E70` | WPAD_ReceiveHandler | Wii Remote data arrives (our name); turns a remote off when its data hasn't changed for the idle limit (5 minutes) | Ghidra + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x80426F1C` | WPAD_idleCheck | the branch past the idle switch-off, taken when the limit is 0; test builds always take it | Ghidra + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x8044EDE0` | MineralStack_Code | cave: a bite takes all minerals of a kind in the room (mineral_stack.py) | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x8044EF18` | XpRate_Code | cave: multiplies a beaten enemy's experience (xp_rate.py) | our code | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x8044EF80` | EnemyMemory_Code | cave, 96 bytes (64 used): an enemy without a block asks again before its file is opened (enemy_memory.py) | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x8044EFE0` | MineralReturn_Code | cave, 24 bytes: Room_ReturnMinerals asks Room_KindToBag first (fixes.py) | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x804DCCEC` | TeamSlots_Cave | team_bar.py: which frame of the six-frame search bar shows the active child (128 bytes) | ours | [team-slots.md](../randomizer/team-slots.md) |
| `0x805931F0` | ResMdl_CalcFromMtxTable | goes through a model's matrix-to-bone table (MDL0 +0x4C, offset at +0x70); a wrong offset crashed it at +0x68 (our ring, name is ours)? | crash in play | [formats.md](formats.md) |
| `0x80599348` | Layout_ScreenRect | (out, layout): four floats of the layout's screen rect (from layout +0x18/+0x1C); the pause menu copies them into its hit-box list +0x9A0 +4..+0x10 | | [menus.md](menus.md) |

## Code caves (unused functions we overwrite)
<!-- ghidra: function -->
| Address | Name | What it does | Found by | Details |
|---|---|---|---|---|
| `0x803DBDA0` | Cave_803DBDA0 | 188 bytes, used by `randomizer/digflags.py` (keys 288+) | scan of every branch/pointer | `gamedata.CODE_CAVES` |
| `0x803EE354` | Cave_803EE354 | free, 260 bytes | same scan | `gamedata.CODE_CAVES` |
| `0x8044EFF8` | Cave_NameFamily | 436 bytes; the first 64 hold our default-name function (`evolution.NAME_FAMILY`), the rest dig_models' texts | same scan | [evolution.md](../randomizer/evolution.md) |
| `0x8044F038` | DigModels_Names | 372 bytes of Cave_NameFamily: the ends of the weapons' file names and the paths of made models (dig_models.NAMES) | | [fossils.md](../randomizer/fossils.md) |
| `0x80467D6C` | KPADSetPosParam | (remote, f1 play radius, f2 sensitivity): how the pointer follows; written to the remote's record +0xB0, +0xB4 (0x8071A0D8 + 0x570 each) | disassembly + live | [button-controls.md](../randomizer/button-controls.md) |
| `0x80469594` | KPAD_FollowPointer | inside the pointer's update: within the play radius it moves only (distance / radius)^4 of the way | disassembly | [button-controls.md](../randomizer/button-controls.md) |
| `0x80484774` | HBM_Calc | the HOME menu library, one frame: state at +0x14 (2 first page, 13 question closing, 18 done), picked button at +0xB8 (1 Wii Menu, 2 Reset, -1 none) | code + live | [menus.md](menus.md) |
| `0x80489744` | HBM_OnButton | the HOME menu library's handling of a click on one of its buttons | code + live | [menus.md](menus.md) |
| `0x8048A83C` | patch_HomeMenu_ResetYes | end of "Yes" under Reset in the HOME menu library (li r0,1; stb r0,0x460(r29)); home_menu.py stores -1 at +0xB8 (picked button) instead, as "No" does | code + live | [menus.md](menus.md) |
| `0x8048AC90` | HBM_GetPicked | the picked button (+0xB8) once state is 18, else -1 | code + live | [menus.md](menus.md) |
| `0x804DCC18` | Cave_804DCC18 | 340 bytes, used by `randomizer/spot_checks.py` (first digs at random dig spots) | same scan | `gamedata.CODE_CAVES` |
| `0x8175B500` | ItemBoxes_Code | item boxes that wait their turn (itemboxes.py, heap block 0x8175B500-0x8175B700); in a build with other players' items: 12 32-bit numbers, then code whose first instruction is the word 0x80ADED60 | | [code-patches.md](code-patches.md) |

## Data in main.dol
<!-- ghidra: label -->
| Address | Name | What it does | Found by | Details |
|---|---|---|---|---|
| `0x805D3340` | StageSceneWords | table of the words an area's SCENE line knows, with a bit each: shadow 1, effect 2, water 4, bloom 8, p1-p7 0x10-0x400, transparent 0x800 | disassembly | [formats.md](formats.md) |
| `0x805DA17C` | GimmickSceneWords | table of the words a gimmick's SCENE line knows: shadow, effect, water, bloom, p1-p7, transparent | disassembly | [formats.md](formats.md) |
| `0x805DBD21` | str_Script_Parser_cpp | source-name string near the script built-ins' debug prints | strings | [formats.md](formats.md) |
| `0x805DBF80` | str_Script_Source_cpp | same | strings | [formats.md](formats.md) |
| `0x805DE090` | str_Script_System_cpp | same | strings | [formats.md](formats.md) |
| `0x805E3124` | XPGrowth_tbl | 3 u32: 80, 100, 120, the growth rates in percent that Spectrobe_XPForLevel uses (picked by the family) | disassembly + main.dol | [evolution.md](../randomizer/evolution.md) |
| `0x805E312C` | SkillsAgainstProperty_tbl | from +4: per property (0-6) three skill numbers that lower its damage by 10, 15 and 20 percent; row 0 is skill 0 three times | Ghidra + live | [enemy-data.md](enemy-data.md) |
| `0x805E3D60` | Lab_HelpPictureNumbers | table of floats for 0x80207FC4: Back 44, search 41-43, buttons 44, battle 35-40? | Ghidra | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x805EA6C0` | LabTeam_Tables | the constants of the Lab's team screen: file number, loop flag and start per animation, lists of what lights up; team_bar.py puts its longer tables in the freed parts: also 0x805EADA0, 0x805EADE8, 0x805EAE30, 0x805EAF50, 0x805EAFC4, 0x805EB09C | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x805EAD78` | LabTeam_Places | table of 9 u32: places 6-11, 0, 1, 2 in screen order | Ghidra | [team-slots.md](../randomizer/team-slots.md) |
| `0x805F0FF0` | SpectrobeInfoList | 28-byte entries per Spectrobe, two name pointers (starts about here)? | byte search | [evolution.md](../randomizer/evolution.md) |
| `0x805F30C0` | ShipLandingAreas | landing area per planet index (u32; code indexes it from `0x805F30BC`) | Ghidra | [area-warp.md](area-warp.md) |
| `0x805F8A28` | CardCodeDigits | 35 codes × 9 u32 digits | Ghidra + byte search | [card-codes.md](card-codes.md), `cardcodes.CODE_TABLE` |
| `0x805F8F78` | CardCodeSkins | skin per Spectrobe code entry (21 u32) | Ghidra | [card-codes.md](card-codes.md), `cardcodes.SKIN_LIST` |
| `0x805F937C` | CardCodeRewards | 35 × (u32 card#, u32 creature row or item id) | Ghidra | [card-codes.md](card-codes.md), `cardcodes.REWARD_TABLE` |
| `0x805F9494` | CardCodeNameIds | per-entry name-id table for the card screen | Ghidra | [card-codes.md](card-codes.md) |
| `0x805FC078` | PauseTeam_Tables | the constants of the pause menu's team screen, as LabTeam_Tables; the text at 0x805FCD40 is still used: also 0x805FCA10, 0x805FCB68, 0x805FCBC0, 0x805FCD40, 0x805FCE18 | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x805FC330` | PauseTeam_Places | table of 10: places 6-11, 0, 1, 2, -1 in screen order | Ghidra | [team-slots.md](../randomizer/team-slots.md) |
| `0x805FCD50` | PauseTeam_ChildPanes | pause menu's Spectrobe screen: pane numbers, 4 child places per row (the 4th is Pegatinum's) | Ghidra | [team-slots.md](../randomizer/team-slots.md) |
| `0x805FCF6B` | RidingPicture_FileName | the text S034C.tpl: the riding Spectrobe's picture in both screens' archives | disassembly + play | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x8062F2C0` | MemPool_Table | 0x34 bytes per pool: name, size, main memory 0 or 1; 3 = MOTION (characters, 0xD10000 bytes), 9 = LAY_MARIONE, 10 = STAGE | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x80632DE8` | SpePointerMgr_vtable | Wii Remote pointer manager vtable; +0x14(n) player n's pointer | main.dol | [scripts.md](scripts.md) |
| `0x80634128` | Character_vtable | actor vtable of characters: +0x188 returns actor +0x4A60, +0x198 the health object at actor +0x4F80 | | [archipelago-death-link.md](../archipelago/archipelago-death-link.md) |
| `0x80634A58` | Health_vtable | health object of Rallen, Jeena and Spectrobes (actor +0x4F80): +4 current, +8 maximum, +0xC minimum (floats), +0x29 lock byte | | [archipelago-death-link.md](../archipelago/archipelago-death-link.md) |
| `0x80634B18` | HitShapeTypeTable | shape types for `Weapon_BuildWorldShapes` | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x80634B30` | WeaponContainer_vtbl | enemy weapon container vtable | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x806354BC` | SceneServer_CreateJumps | jump table of SceneServer_Create, one code address per scene number (30) | | [menus.md](menus.md) |
| `0x80635690` | PuppetSharedManager_vtable | party/entity list vtable; +0xC0 = Party_ChildAtSpot | | [scripts.md](scripts.md) |
| `0x8063AEE0` | ItemModel_Names | 21 name pointers, the pickup models in DATA/ITEM: 0-12 MINERAL_*, 13-16 ONIGIRI_1-4, 17 TANSA_CUBE, 18 CUBE, 19 HIKARUGY (no file), 20 HIKA_TEX | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x8063B8E0` | TREASURE_EFFECT_NAMES | 22 effect-name pointers: 15-20 tansa_kira_00-05 (ground sparkles by property), 21 tansa_kira_06 (Dark Crystal) | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x8063BAAC` | Room_MineralListVtable | methods of the mineral list from +8: eat (ours: mineral_stack.py), drop, pick up, count, at, find, -, may eat x2; the list object has its ids at +4 and their count at +8 | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x8063BAB4` | Room_MineralListEat_Slot | the entry of Room_MineralListVtable (+8) with the method that eats a mineral; the stacking patch points it at its cave (mineral_stack.py) | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x8063BF58` | CosmoScene_OptionStates | scene states for pause menu options 0-5 (12 bytes each; then 0x8063BFA0 = close) | Ghidra | [menus.md](menus.md) |
| `0x8063BFAC` | CosmoScene_TopMenuJumps | jump table of CosmoScene_TopMenuResult: one code address per menu result 0-7 (0 nothing, 1-6 options 0-5, 7 close); patching an entry changes what that option does. Cases: 1 0x8012A570, 2 0x8012A5B4, 3 0x8012A5F8 (Mission), 4 0x8012A640, 5 0x8012A688, 6 0x8012A6D0, 7 0x8012A718 (close) | | [menus.md](menus.md) |
| `0x8063C2F8` | SceneTitle_VTable | virtual functions of the title scene | | [menus.md](menus.md) |
| `0x8063C518` | Profile_vtbl | game-data object's vtable: +0x14 save-side object (+0xC), +0x1C inventory (+0x2D4) | | [scripts.md](scripts.md) |
| `0x8063C6DC` | MasterRecord_vtable | played character's record (profile +0x1338 + n*8, +4 = save record): +0x18 health, +0x20 maximum, +0x3C set health | | [archipelago-death-link.md](../archipelago/archipelago-death-link.md) |
| `0x8063C73C` | SpectrobeStorage_vtbl | Spectrobe storage vtable (game object + 0x134C) | Ghidra | [card-codes.md](card-codes.md) |
| `0x8063C898` | Inventory_vtbl | inventory object (game data +0x2D4): 178 records at +0x2DC, one per ItemTable row; +8(row) gives the record, +0x1C(row) takes one by the row's kind | Ghidra | [formats.md](formats.md) |
| `0x8063C8B0` | patch_InventoryAdd | Inventory_vtbl +0x18, points at ItemCounts_Code in our build | ppc_dis.py | [formats.md](formats.md) |
| `0x8063CAEC` | HealingList_vtbl | healing-item list (game data +0xD94): 12 places, one per DrugTable row; +0x14 the chosen item, +0x1C the chosen place, +0x20(&n) count of place n, +0x24 number of places, +0x30(&n) choose | Ghidra | [formats.md](formats.md) |
| `0x8063CB84` | WeaponList_vtbl | weapon list (game data +0xB34): 50 records by ArmTable row, each pointing at the weapon's inventory record and a u32 at save +0x1314 | Ghidra | [formats.md](formats.md) |
| `0x8063CBAC` | WeaponRecord_vtbl | weapon list record: +0x64 add, +0x68 take (both on the weapon's inventory entry) | Ghidra | [formats.md](formats.md) |
| `0x8063CC18` | InvRecord_vtbl | inventory record (12 bytes: vtable, pointer to the save entry, ItemTable row): +0x18 kind, +0x1C kind's row, +0x20 count now, +0x24 count ever got, +0x28/+0x2C flag bits 0/1 | Ghidra | [formats.md](formats.md) |
| `0x8063CC50` | SaveSide_vtbl | save-side object's vtable: +0x18(i) Spectrobe-line record, +0x1C(n) planet flag entry, +0x5C entrance | | [scripts.md](scripts.md) |
| `0x8063CD38` | PlanetFlag_vtbl | planet flag entry (one save byte): +0x10 bit 0, +0x14 bit0 clear or bit1, +0x18 bit 2, +0x1C bit 3, then setters | | [scripts.md](scripts.md) |
| `0x8063CDF8` | BitSet_vtbl | flag bit set object vtable: +0x14(&n) bit n is set, +0x18(&n) set bit n | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x8063E7E4` | PauseMenu_PaneNames | pane-name pointers: `menu_cur00-05` plus 18 more highlight panes; `hit_menu00-05` at `0x8063E844`; `menu_cur00-05` again at `0x8063E85C` | Ghidra | [menus.md](menus.md) |
| `0x8063E8A4` | PauseMenu_vtable | pause menu screen vtable (game_ram.menus finds the screen by it) | Ghidra + live | [menus.md](menus.md) |
| `0x8063FF10` | SelectList_vtable | selection list vtable (game_ram.select_lists finds every live list by it) | Ghidra + live | [menus.md](menus.md) |
| `0x806418F8` | LogoPicture_Types | table of start pictures, 0x20 bytes per type | | [menus.md](menus.md) |
| `0x80641AF0` | SceneLogo_VTable | virtual functions of the still start screens | | [menus.md](menus.md) |
| `0x80641F98` | vt_Script_addItem | vtable of the addItem command object: +8 destructor, +0xC run | Ghidra | [scripts.md](scripts.md) |
| `0x80643EE0` | SceneMemoryCheck_VTable | virtual functions of the memory check scene | | [menus.md](menus.md) |
| `0x806445FC` | EvolveIconNames | 105 pointers (`vr_ico_s000a`...) indexed by creature row − 113; moved by the evolution shuffle | crash + Ghidra | [evolution.md](../randomizer/evolution.md), `evolution.ICON_LIST` |
| `0x806447A0` | EvolveIconSkins | skin suffixes for the icon names (`""`, ...) | Ghidra | [evolution.md](../randomizer/evolution.md) |
| `0x8064580C` | ModeAdventure_vtbl_Enter | vtable slot of `ModeAdventure_Enter` | Ghidra | [card-codes.md](card-codes.md) |
| `0x80645830` | ModeAdventure_vtbl_Frame | vtable slot of `ModeAdventure_Frame` | Ghidra | [card-codes.md](card-codes.md) |
| `0x80645B10` | ExitCondition_vtbl | vtable of the field → exit-sequence condition | Ghidra | [area-warp.md](area-warp.md) |
| `0x80646180` | ModeFactory_Jumps | jump table of the mode factory (dispatch at 0x8021BDD0): one code address per mode number, 0-based | ppc_dis.py (not seen live) | [area-warp.md](area-warp.md) |
| `0x80647400` | Totem_vtable | totem: +0x90 its place (9 above the ground while Rallen carries it) | read live | [controls-and-lab.md](controls-and-lab.md) |
| `0x806474E0` | Pedestal_vtable | totem pedestal: +0x120 its place, +0x170 the totem on it (0 = empty) | read live | [controls-and-lab.md](controls-and-lab.md) |
| `0x80647638` | FloorSwitch_vtable | floor switch: +0x90 its place, +0x108 phase (2 up, 3 pressed, 4 rising), config (+0x10) +0xAC = radius 6; pressed shows as state row 16 | disassembly, read live | [controls-and-lab.md](controls-and-lab.md) |
| `0x806477A8` | LabClean_BlockVtable | vtable of the rock block being cleaned (screen +0x114): +0xC cubes, +0x10 cubes left, +0xF4 float health of the fossil | Ghidra + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x8064A1DC` | LabClean_HammerVtable | vtable of the cleaning screen's hammer (screen +0x34DC) | Ghidra + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x8064B398` | LabClean_ScreenVtable | vtable of the Lab's cleaning screen (one object, stays in memory while closed); fields in *Cleaning a fossil in the Lab* | Ghidra + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x8064BDE8` | MenuSkinEndings | Lab/pause Line Up small pictures: 6 lines (skin) x 119 u32 (creature row - 113) = which ending the picture name gets, index into the pointer list 0x28 before it; copies at 0x8064CAC8, 0x8064D6F8, 0x8065E458, 0x80661280, 0x80663E28; moved by the evolution shuffle | Ghidra | [evolution.md](../randomizer/evolution.md), `evolution.SKIN_ENDINGS` |
| `0x8064E920` | LabSong_vtable | vtable of the Lab's awakening screen (game_ram.AWAKEN_VT) | Ghidra + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x806505F0` | WheelSwitch_vtable | the wheel a child works in DOL_ISEKI (gimmick 9): hold A 5 s; +0x48: 1 = being worked, 2 = solved (opens door 10), 3 = turning back | read live | [controls-and-lab.md](controls-and-lab.md) |
| `0x80650A88` | LabTeam_Names | pointers to the names of the Lab team screen's 72 animations, the panes the pointer hits and its 68 panes; replaced by longer ones (team_bar.py): also 0x80650AC4, 0x80650BE4, 0x80650C14, 0x80650D24 | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x80652A10` | ModeServer_vtbl | mode server vtable (`+0x20` add transition, `+0x24` one-shot event, `+0x28` held event) | Ghidra | [area-warp.md](area-warp.md) |
| `0x80652D2C` | HomeMenu_VTable | the HOME menu object's virtual functions | | [menus.md](menus.md) |
| `0x80657528` | PlanetMenu_RowJumps | jump table: planet number in the planet menu (0-6) -> PlanetTable row 5, 3, 4, 1, 0, 6, 2 | code + live | [menus.md](menus.md) |
| `0x8065769C` | PlanetMenu_vtable | planet menu object: +8 open, +0xC is it open, +0x10 has it closed, +0x14 result | code + live | [menus.md](menus.md), `game_ram.PLANET_MENU_VT` |
| `0x8065B2A8` | DatabaseCreatureRows | Database at save points, Spectrobes part: 102 u32, the creature row whose page each place opens (picture and unlocking: LabFormActorRows); moved with the species by evolution.database_patch | disassembly + live | [evolution.md](../randomizer/evolution.md) |
| `0x8065B738` | LabFormActorRows | table of s32 ActorTable rows per place in the Database at save points (186-230, 234-236: every Spectrobe form but S015); -1 = none | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x8065C908` | HelpWindow_VT | vtable of the help / lesson page window; the object stays when its page is closed: open when +0x30 is not 2 and +0x38 (pages loaded) is not -1 | | [controls-and-lab.md](controls-and-lab.md) |
| `0x8065E048` | ModeScratchpad_vtable | Mode_Scratchpad vtable: get/set methods for plain fields | | [scripts.md](scripts.md) |
| `0x80661258` | PauseTeam_Names | the same for the pause menu's team screen: 86 animations, 77 panes: also 0x80661F1C, 0x80662074, 0x806621A8 | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x806631F8` | SpePointer_vtable | Wii Remote pointer vtable; +0x20 AddMark, +0x54 mark count, +0x58 get mark | main.dol | [scripts.md](scripts.md) |
| `0x80663758` | SceneStrap_VTable | virtual functions of the strap warning scene | | [menus.md](menus.md) |
| `0x80663938` | SceneLogoDIS_VTable | virtual functions of the Disney logo scene | | [menus.md](menus.md) |
| `0x8077CF28` | PauseMenu_HelpIds | r13-0x70D8: seven u32 message ids for the pause menu help line (0x1E-0x23, 0x4B "Go back") | Ghidra | [menus.md](menus.md) |
| `0x8077CF98` | g_controlType | control type, 2 in the game's data; 3 makes Go! and Come back! test buttons; nothing found writes it (r13-0x7068) | Ghidra (not seen live) | [button-controls.md](../randomizer/button-controls.md) |
| `0x8077F5AC` | NewGame_Spectrobes | r13-0x4A54: the new game's Spectrobes, u32 creature row + u32 level each: 180/5, 162/5 (the two fighters; second row word at `0x8077F5B8`), 128/1 Komainu, 215 Pegatinum; --starters evolved patches the two rows | main.dol disassembly | [evolution.md](../randomizer/evolution.md), `evolution.STARTER_ROW_ADDRS` |
| `0x80780ED8` | str_DevDi | text "/dev/di": the Riivolution channel looks for it in the program on a real Wii; no patch of ours covers it | main.dol | [real-wii.md](../randomizer/real-wii.md) |
| `0x80785ED0` | PointerPlayRadius | float 0.07, read only by 0x8013BC18 | disassembly | [button-controls.md](../randomizer/button-controls.md) |

## Sites (crashes, hooks, patched instructions)
<!-- ghidra: comment -->
| Address | Name | What it does | Found by | Details |
|---|---|---|---|---|
| `0x80036140` | crash_VecAdd | cross-family crash: vector add with a bad pointer | Dolphin crash | [enemy-data.md](enemy-data.md) |
| `0x8006F1A0` | crash_HitShapeLoop | cross-family crash: hit-shape loop in `Attack_HitCheck` reads past a one-weapon array | Dolphin crash | [enemy-data.md](enemy-data.md) |
| `0x8007D0C8` | cheat_InfiniteHealth | Thomas83Lin's infinite-health code changes this store (`D0230004` → `D0030004`) | Dolphin | [cheats.md](cheats.md) |
| `0x800E4748` | hook_HitLoaded | No Enemies C2 hook: an area's `.HIT` data has just loaded | Ghidra + Dolphin | [cheats.md](cheats.md), `tools/research/no_enemies_asm.py` |
| `0x800FE89C` | patch_PauseTeamSize | the size of the pause menu's Spectrobe screen as it is made (lis/addi, 33768 bytes); made bigger by team_bar.py | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x800FE9B8` | patch_LabSize | the size of the Lab's screen as it is made (39184 bytes); made bigger by team_bar.py | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x8012FCF8` | patch_HealingRow0 | Profile_Create: the 8 instructions that put row 0's record in place 0 of the healing list and of the next list (place numbers from `0x8077CA54` and `0x8077CA58`, both 0); ours fill places 0 and 5-8 too (item_counts.py) | Ghidra | [formats.md](formats.md) |
| `0x801659C8` | SITE_TREASURE_FLAG | in Stage_GetTreasure: lwz that drops the raw STG section 2 word +0x10; we remove it (nop), so the mark of a Lost Memo spot still to do gets through (with sparkle_hint a branch to 0x8175B700) | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x8018AB7C` | site_MotPath | builds `DATA/CHARA/KEY/%s/%s_Mot.LXMF` | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x801EF3B0` | crash_EvolveIcon | evolve screen crash before icon list was moved (`sprintf` of a null icon) | Dolphin crash | [evolution.md](../randomizer/evolution.md) |
| `0x802080A8` | patch_LabHeldChild | Lab: where a picked-up child is drawn; team_bar.py uses the battle team's branch for the search team too: also 0x802080B8, 0x80208100, 0x80208110 | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x8020C5B0` | patch_EvolveLessonChapter | in Lab_PickLesson: blt (no evolving lesson before chapter 1) made bne (in chapter 1 only); evolve_lesson.py, every build | code + live | [skip-tutorials.md](../randomizer/skip-tutorials.md) |
| `0x8020C5CC` | patch_EvolveLessonCube | in Lab_PickLesson: li r26,1 (evolving lesson allowed) made mr r26,r28 (allowed if Lab_OwnsCube); evolve_lesson.py, every build | code + live | [skip-tutorials.md](../randomizer/skip-tutorials.md) |
| `0x802170D0` | site_ExitCheckerReset | `li r5,-1`: the exit checker resets its area every update | Ghidra | [area-warp.md](area-warp.md) |
| `0x8023B7C4` | cheat_FossilHealth1 | infinite fossil health code changes this store (`D04300F4`) | Dolphin | [cheats.md](cheats.md) |
| `0x8023B7D8` | cheat_FossilHealth2 | same, second store | Dolphin | [cheats.md](cheats.md) |
| `0x802498C8` | patch_NoCleaningLesson | second instruction of Lab_CleaningLesson: with the one before it made `return 0` (no lesson); --skip-tutorials only | code + live | [skip-tutorials.md](../randomizer/skip-tutorials.md) |
| `0x80249CE0` | site_TutorialDig | tutorial-only dig branch that hard-codes `S003A` (unused by the real tutorial dig) | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x8024A648` | patch_LabStaysOpen | in Lab_WorkDone, `li r3,1` before the "close the Lab" byte is stored: 1 made 0; --skip-tutorials only | code + live | [skip-tutorials.md](../randomizer/skip-tutorials.md) |
| `0x80285F78` | site_CharaLoader | near the loader of `%s_KEY.LXMF`/`%s_EFF.LXMF` | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x8029F754` | patch_LabTeam_Create | Lab team object as it is made: the animation list's place and count, the shut marks; changed by team_bar.py: also 0x8029F764, 0x8029F804, 0x8029F85C | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x8029F980` | patch_LabTeam_Anims | Lab team object: a loop over all its animations; changed by team_bar.py: also 0x8029F98C | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x8029FB50` | patch_LabTeam_Load | Lab team screen while it loads: makes every animation and the lists of panes the pointer hits; the tables come from their new places (team_bar.py): also 0x8029FBC8, 0x8029FBD8, 0x8029FBEC, 0x8029FBF8, 0x8029FC00, 0x8029FC28, 0x8029FC2C, 0x8029FC3C, 0x8029FC6C, 0x8029FC70, 0x8029FD50, 0x8029FD54, 0x8029FDA8, 0x8029FDAC | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x8029FFAC` | patch_LabTeam_Panes | Lab team screen while it loads: finds every pane by name (count and table changed by team_bar.py): also 0x8029FFDC, 0x8029FFE0, 0x802A002C | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x802A0620` | patch_LabTeam_Marks | Lab team screen: reads the shut marks and the places table; changed by team_bar.py: also 0x802A0654, 0x802A06D0, 0x802A0718, 0x802A0720 | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x802A0C64` | patch_LabTeam_Reset | Lab team screen: puts every highlight, ring and number out; list offsets changed by team_bar.py: also 0x802A0C90, 0x802A0CC0, 0x802A0CE4, 0x802A0D04, 0x802A0D10, 0x802A0D14, 0x802A0D20, 0x802A0D30 | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x802A0D78` | patch_LabTeam_ShowActive | in LabTeam_ShowActive: list offsets and counts changed by team_bar.py: also 0x802A0D98, 0x802A0E34, 0x802A0E38, 0x802A0E44, 0x802A0E54, 0x802A0E68, 0x802A0E78, 0x802A0EA4, 0x802A0EA8, 0x802A0EB4, 0x802A0EC4 | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x802A0F10` | patch_LabTeam_Highlight | in LabTeam_Highlight: rewritten from 0x802A0F10 to read one table of rows; list offsets changed (team_bar.py): also 0x802A0F44, 0x802A1120, 0x802A114C, 0x802A1180, 0x802A1194, 0x802A11B4, 0x802A11D4, 0x802A11E0, 0x802A11F8, 0x802A1204, 0x802A121C, 0x802A1228, 0x802A1240, 0x802A1260, 0x802A126C, 0x802A1284, 0x802A1290, 0x802A13E0, 0x802A13F4, 0x802A1408, 0x802A1428, 0x802A1448, 0x802A1454, 0x802A146C, 0x802A1478, 0x802A1490, 0x802A149C, 0x802A14B4, 0x802A14C0, 0x802A14E0, 0x802A1500, 0x802A150C, 0x802A1524, 0x802A157C, 0x802A1618, 0x802A163C, 0x802A165C | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x802A16F0` | patch_LabTeam_Hits | Lab team screen: how many panes the pointer can hit in the search team; changed by team_bar.py: also 0x802A175C | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x802A1A6C` | patch_LabTeam_DrawIcons | in LabTeam_DrawIcons: 9 frames made 12, list offsets, the held child's name tag; changed by team_bar.py: also 0x802A1B74, 0x802A1B7C, 0x802A1B9C, 0x802A1BA8, 0x802A1C28, 0x802A1C50, 0x802A1C5C, 0x802A1C68, 0x802A1C7C, 0x802A1D1C, 0x802A1D2C | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x802A1E1C` | patch_LabTeam_Places | Lab team screen: the small functions that read the places table or a shut mark; changed by team_bar.py: also 0x802A1E24, 0x802A1E70, 0x802A1EBC, 0x802A1EC4, 0x802A1F30, 0x802A1F38, 0x802A2008, 0x802A2010 | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x802A223C` | patch_LabTeam_Shine | LabTeam: the shine in the property's colour behind each frame's creature (starts 0x802A2218); 9 frames made 12 by team_bar.py: also 0x802A2244, 0x802A2254, 0x802A2268, 0x802A22C0, 0x802A22E8, 0x802A22FC | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x80309234` | patch_NameFamily | the call in `Spectrobe_Create` we send to `Cave_NameFamily` | Ghidra | [evolution.md](../randomizer/evolution.md), `evolution.NAME_CALL` |
| `0x8035B8F8` | SITE_SPARKLE_LOOK | end of TreasureMark_Setup, after the look is chosen (r29 = mark, spot record at r1+0x10) | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x8035B8FC` | SITE_SPARKLE_LOOK_BACK | where hook 2's cave would return to | Ghidra | [fossils.md](../randomizer/fossils.md) |
| `0x803A9860` | patch_PauseTeam_Create | pause menu team object as it is made: the animation list's place and count, the shut marks; changed by team_bar.py: also 0x803A9870, 0x803A98F0, 0x803A9944 | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x803A9A0C` | patch_PauseTeam_Anims | pause menu team object: a loop over all its animations; changed by team_bar.py: also 0x803A9A18 | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x803A9BCC` | patch_PauseTeam_Load | pause menu team screen while it loads: makes every animation and the lists of panes the pointer hits; the tables come from their new places (team_bar.py): also 0x803A9C44, 0x803A9C54, 0x803A9C60, 0x803A9C68, 0x803A9C74, 0x803A9C7C, 0x803A9CA4, 0x803A9CA8, 0x803A9D08, 0x803A9D30, 0x803A9D34, 0x803A9D40, 0x803A9D74, 0x803A9D78, 0x803A9D8C, 0x803A9D90, 0x803A9F00, 0x803A9F14 | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x803A9F54` | patch_PauseTeam_Panes | pause menu team screen while it loads: finds every pane by name, starts its animations; changed by team_bar.py: also 0x803A9F84, 0x803A9F88, 0x803A9FB0, 0x803A9FBC, 0x803A9FC8, 0x803A9FD4, 0x803A9FDC, 0x803A9FE8 | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x803AA5D4` | patch_PauseTeam_RidePlace | A on the riding Spectrobe's frame: frame - 6 was its place; now 3 (team_bar.py) | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x803AA644` | patch_PauseTeam_Draw | in PauseTeam_Draw: the picture animations (40 made 48) and their place; changed by team_bar.py: also 0x803AA670 | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x803AA6B8` | patch_PauseTeam_ShowActive | in PauseTeam_ShowActive: list offsets and counts changed by team_bar.py: also 0x803AA6D8, 0x803AA774, 0x803AA778, 0x803AA784, 0x803AA794, 0x803AA7A8, 0x803AA7B8 | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x803AA828` | patch_PauseTeam_Highlight | in PauseTeam_Highlight: rewritten from 0x803AA828, list offsets changed (team_bar.py): also 0x803AA84C, 0x803AA9E8, 0x803AAA08, 0x803AAA1C, 0x803AAA44, 0x803AAA5C, 0x803AAA74, 0x803AAA94, 0x803AAAAC, 0x803AAAB0, 0x803AAABC, 0x803AAACC, 0x803AAAE4, 0x803AAB0C | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x803AACC4` | patch_PauseTeam_DrawIcons | in PauseTeam_DrawIcons: 9 frames made 11, 10 crosses made 12, list offsets, places table; changed by team_bar.py: also 0x803AACCC, 0x803AACF8, 0x803AAD04, 0x803AAD70, 0x803AAD98, 0x803AADA4, 0x803AADB0, 0x803AADC4, 0x803AADCC, 0x803AADE0, 0x803AAE4C, 0x803AAE5C, 0x803AAE74, 0x803AAEA4, 0x803AAEA8, 0x803AAEB8, 0x803AAEC0, 0x803AAED0, 0x803AAEDC, 0x803AAEE4, 0x803AAEEC, 0x803AAF28, 0x803AAF38, 0x803AAF40, 0x803AAF50, 0x803AAF60, 0x803AAF90 | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x803AAFEC` | patch_PauseTeam_PlaceAt | in PauseTeam_PlaceAt: the address of the places table; changed by team_bar.py: also 0x803AAFF4 | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x803AB224` | patch_PauseTeam_Shine | pause menu: the shine in the property's colour behind each frame's creature (starts 0x803AB200); 9 frames made 11 by team_bar.py: also 0x803AB22C, 0x803AB23C, 0x803AB244, 0x803AB26C, 0x803AB2C4, 0x803AB2F0, 0x803AB2FC, 0x803AB31C, 0x803AB330 | disassembly | [team-slots-longer-bar.md](../randomizer/team-slots-longer-bar.md) |
| `0x803D3FB0` | patch_HeapEnd | `HEAP_BLOCK_PATCH`: OSInit's heap-end pick, 10 instructions, made `min(value, 0x81758E00)` | Ghidra | [code-patches.md](code-patches.md), `gamedata.HEAP_BLOCK_PATCH` |
| `0x8056C27C` | crash_NullRead | "Name" swap test crash: null pointer read (`0x24`) | Dolphin crash | [enemy-data.md](enemy-data.md) |
| `0x805FCF75` | str_CoverPath | text: DATA/LAYOUT/cosmo_menu/pic2/block_cover.tpl (the riding slot's cover); its last part, the bare file name, starts at 0x805FCF91 | main.dol | [team-slots-lock.md](../randomizer/team-slots-lock.md) |
| `0x8077CFE4` | MeetEnabled_FlagSet | the flag set meetEnabled(n) tests, a constant: 0 = the log book bits | main.dol | [logbook.md](logbook.md) |

## Fixed RAM (main.dol's zero-filled data; same address every boot)
<!-- ghidra: label -->
| Address | Name | What it does | Found by | Details |
|---|---|---|---|---|
| `0x80695A8C` | MemPools | the 28 pool objects, 0xB0 bytes each | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x80696168` | Lab_ScreenNumber | which Lab screen shows: 4 Lab Menu (and Excavate/Awaken), 5 Spectrobes menu, 8 the team screens; read live, meaning of the number itself unknown | | [controls-and-lab.md](controls-and-lab.md) |
| `0x8069A270` | CameraRowCopies | copies of the camera rows sit around here | RAM search | [map-positions.md](map-positions.md) |
| `0x806A7538` | DbTableDirectory | the game's DB table directory (pointer, count per 16 bytes) | RAM | [enemy-data.md](enemy-data.md) |
| `0x806A76CC` | ItemTable_ptr | pointer to the ItemTable rows (0x48 bytes each, first word = the name's string id), then the number of rows; read by ItemTable_GetRow | disassembly | ? |
| `0x806A77CC` | ScriptTable_Rows | pointer to the loaded DB/ScriptTable rows; count at 0x806A77D0 | | [area-warp.md](area-warp.md) |
| `0x806A7860` | TalkCount | number of talks: bound for condition 0x17 `talkHeard` n | Ghidra | [scripts.md](scripts.md) |
| `0x806A78CC` | StringTable_Texts | pointer to the text file's strings (then 0x806A78D0 size, 0x806A78DC index, 0x806A78E0 count) | disassembly | ? |
| `0x806A7A70` | Unknown_806A7A70 | a base object some condition constructors store first (not their vtable)? | Ghidra | [scripts.md](scripts.md) |
| `0x806A7B1C` | StageMgr | stage manager: state, current and pending (`+0x10` = `0x806A7B2C`) area/entrance | Ghidra + RAM recording | [area-warp.md](area-warp.md), `game_ram.STAGE_MGR` |
| `0x806AC9A0` | CharaPack_Lasting | the five lasting records, 0x3C bytes each | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x806ACACC` | CharaPack_Records | 64 records, 0x3C bytes: +4 address, +8 size, +0xC the three files' address and size, +0x24 used, +0x28 users, +0x2C actor, +0x34 kind, +0x38 from the top, +0x39 not from MOTION, +0x3A from STAGE | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x806ADADC` | CharaFile_List | list of the character file objects: +0x10 which file, +0x64 name, +0xE8 state (0 to load, 1 loading, 4 ready, 5-6 leaving), +0xEC users, +0x2F4 record | Ghidra | [enemy-data.md](enemy-data.md) |
| `0x806B3DF8` | WifiState | 0x48-byte Wi-Fi state block (FUN_803711f0 returns it), saved at gmdt00.bin +0x87FC | Ghidra | [archipelago.md](../archipelago/archipelago.md) |
| `0x806B3E50` | SakeRankings | Wi-Fi ranking block ("SakeStorage"), 29 records of 0x158 bytes, 0x26F8 in all (saved at gmdt00.bin +0x8848); was called the story flags block at `0x806B3E4C`. Record 28's entries (`0x806B63F0`, 0x140 bytes) = storage for dig-spot flags | RAM diff;Ghidra | [archipelago.md](../archipelago/archipelago.md), `game_ram.FLAGS`, `game_ram.DIG_FLAGS` |
| `0x806B63F0` | DigSpotFlags | SakeRankings record 28's entry area (0x140 bytes, saved at gmdt00.bin +0xADE8): our storage for dig-spot done flags, bit n = byte n/8 bit n%8 | Ghidra + saves | [archipelago.md](../archipelago/archipelago.md), `game_ram.DIG_FLAGS` |
| `0x8077CFE0` | Const_FlagSet3 | r13-0x7020: the u32 3 that keyEnabled passes to SaveSide_FlagSet (only keyEnabled uses it) | main.dol disassembly | [archipelago.md](../archipelago/archipelago.md) |
| `0x80782274` | StageServerPtr | pointer to the StageServer; its +0x120 = the loaded stage, whose +0x8C/+0x90 = list and count of gimmicks (switches, doors, lifts, totems: +0x18 id); `game_ram.gimmicks` | disassembly, read live | [controls-and-lab.md](controls-and-lab.md) |
| `0x80782284` | PointerMgr_Ptr | r13-0x1D7C: pointer to the Wii Remote pointer manager; player n's pointer at +0x10 + n*0x140 | | [scripts.md](scripts.md), `game_ram.pointer_marks` |
| `0x8078238C` | Party_Ptr | r13-0x1C74: pointer to the party (PuppetSharedManager, getter 0x8009B6B0); +0x78 -> +0x14 = child Spectrobe | live | [scripts.md](scripts.md) |
| `0x807825B8` | Game_ObjectPtr | pointer (r13-0x1A48) to the game-data object that Game_Get returns | disassembly of Game_Get and RAM | ? |
| `0x807825BC` | Save_LivePtr | pointer (r13-0x1A44) to the live save data + 4 (save +0x04); the next word 0x807825C0 points at the backup Retry puts back. The save block moves with the heap (+0x430 in a build with a bigger text table), so tools read it through this: game_ram.save_at | RAM (running game) and retry_keep.py | [archipelago.md](../archipelago/archipelago.md), `game_ram.SAVE_PTR` |
| `0x807829A0` | ExitChecker_ptr | `r13-0x1660`: pointer to the exit checker (u8, s32 area, s32 entrance) | Ghidra | [area-warp.md](area-warp.md), `game_ram.EXIT_CHECKER_PTR` |
| `0x80782AEC` | LabLesson_Ptr | r13-0x1514: the Lab lesson that is running, 0 = none; +0 state (8 = the player works), +4 help page, +8 wanted step 0-5 = scanner, bomb, laser, hammer, drill, blower | Ghidra + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x80782B94` | Swings_Ptr | r13-0x146C: holder of the swing checks; remote +0xA54, Nunchuk +0x2C64 | Ghidra + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x80782C08` | TalkServer_Ptr | pointer to the TalkServer (r13-0x13F8); its partner map holds the talk records | Ghidra + live | [scripts.md](scripts.md) |
| `0x80782C18` | PlayerServer_ptr | pointer to the PlayerServer (r13-0x13E8); its word +8 is Rallen's state: 1 on foot, 2 riding the Riding Spectrobe | live | [controls-and-lab.md](controls-and-lab.md) |
| `0x80782D60` | ModeServer_ptr | `r13-0x12A0`: pointer to the mode server (heap); what each active mode shows the player: `game_ram.SCREENS` | Ghidra | [area-warp.md](area-warp.md), `game_ram.MODE_SERVER_PTR` |
| `0x80782DA8` | HomeMenu_Ptr | r13-0x1258: pointer to the HOME menu's object; +0x3F1 u8 allowed (0 = HOME ignored), +0x3E4 u8 open, +0x3E8 state (3 = on screen) | | [menus.md](menus.md) |
| `0x807830BC` | PlanetMenu_ptr | `r13-0xF44`: pointer to the ship planet menu object: vtable, +8 u8 open, +0xC result (-1 = none), +0x10 the running menu (0 = closed) | code + live | [menus.md](menus.md), `game_ram.PLANET_MENU_PTR` |
| `0x80783438` | LabLesson_ScreenPtr | r13-0xBC8: the cleaning screen, while the lesson runs | Ghidra + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x8079B800` | CameraView | camera view matrix, 3x4 floats | RAM search | [map-positions.md](map-positions.md), `game_ram.CAMERA_VIEW` |

## Heap and save block (can move between boots; not put into Ghidra)
<!-- ghidra: skip -->
Addresses as seen in our boots (save slots 1-3, Dolphin). Save fields are best found as
`SaveBlock + offset`.

| Address | Name | What it does | Found by | Details |
|---|---|---|---|---|
| `0x80947160` | LoadedHit | the area's .HIT file as loaded (header 0F0F0F0F, the same address in every area seen; heap, so scan if it isn't there). Last word of each 0x30-byte mesh record (+0x2C): 1 while the mesh counts, 0 while it doesn't | live | [controls-and-lab.md](controls-and-lab.md) |
| `0x81000000` | HeapStart | start of MEM1's upper half (heap and save block), up to 0x817FFFFF | memory map | [map-positions.md](map-positions.md) |
| `0x81088580` | DbLxmf | DB.LXMF loaded at boot (tables at base + their offset) | RAM | [enemy-data.md](enemy-data.md), `evolution.RAM_BASE` |
| `0x81088F20` | ActorTable | ActorTable in RAM | RAM | [enemy-data.md](enemy-data.md) |
| `0x810AF380` | CreatureTable | CreatureTable in RAM | RAM | [enemy-data.md](enemy-data.md) |
| `0x810BDC20` | LearnTable | LearnTable in RAM | RAM | [enemy-data.md](enemy-data.md) |
| `0x810EABE0` | TreasureContentsTable | TreasureContentsTable in RAM | RAM | [fossils.md](../randomizer/fossils.md) |
| `0x811BAC90` | ModeServer | the mode server object (read `ModeServer_ptr`; held event list B buffer seen at `0x811BADA0`) | RAM | [area-warp.md](area-warp.md) |
| `0x811EA610` | ButtonsHeld | held Wii Remote + Nunchuk buttons (from Thomas83Lin's codes) | Gecko codes | [cheats.md](cheats.md), `cheats.BUTTON_ADDR_CODE` |
| `0x812A153C` | SaveBlock | RAM copy of the save `gmdt00.bin` (0x8820 bytes); file offset X is at SaveBlock + X | RAM diff | [fossils.md](../randomizer/fossils.md), `game_ram.SAVE` |
| `0x812A1540` | Save_LiveUsual | where the live save data + 4 usually lies: the value Save_LivePtr (0x807825BC) holds in most builds. The block can move (0x812A1970 in one Archipelago build), so compare the pointer with this before using cheat codes that write to fixed save addresses | RAM (running game) | [cheats.md](cheats.md), `game_ram.SAVE_PTR` |
| `0x812A164B` | Save_Area | save +0x10F: current area number | RAM diff | [story-progress.md](story-progress.md), `game_ram.AREA` |
| `0x812A1660` | Save_Counters | save +0x124: u32 defeated enemies (+1 each); +0x12B (`0x812A1667`) u8 things dug | RAM diff | [story-progress.md](story-progress.md), `game_ram.DEFEATED`, `game_ram.DUG` |
| `0x812A166C` | Save_ResumePlace | save +0x130 area, +0x134 entrance (u32 each): where a loaded save starts. Not the current area (+0x10C, +0x110): a save written with an old value here loads that old area. In real saves both are alike, so a save point seems to set it (getters 0x8013575C, 0x80135750) | Ghidra copy of main.dol + live | [controls-and-lab.md](controls-and-lab.md) |
| `0x812A16B0` | Save_Planet | save +0x174: story line 0 (planet = its chapter); +0x175/+0x176 (`0x812A16B1`/`0x812A16B2`) section and step; line N at +0x174 + 3N (19 lines, `game_ram.STORY_LINES`) | RAM diff | [story-progress.md](story-progress.md), `game_ram.PLANET` |
| `0x812A16E9` | Save_CodeBits | save +0x1AD: item card codes used, bit = reward card# (8 bytes) | Ghidra + saves | [archipelago.md](../archipelago/archipelago.md), `game_ram.CODE_BITS` |
| `0x812A16F1` | Save_KeyBits | save +0x1B5: enableKey/keyEnabled bits, key n = byte n/8 bit n%8 (36 bytes; deposits = keys 158-257) | Ghidra + saves | [archipelago.md](../archipelago/archipelago.md), `game_ram.KEY_BITS` |
| `0x812A1704` | Save_Deposits | save +0x1C8: property mineral deposits dug, 1 bit each (`0x812A1703` before it: unknown; byte `0x812A1706` checked in-game) | RAM diff | [fossils.md](../randomizer/fossils.md), `game_ram.DEPOSITS` |
| `0x812A1715` | Save_TalkBits | save +0x1D9: talkHeard bits, talk n = byte n/8 bit n%8 (168 bytes); e.g. `0x812A17AD` bit 5 = talk 1221, the Menahat Shard line; `0x812A17BA` bit 3 = talk 1323, the "not yet" line | Ghidra + saves | [archipelago.md](../archipelago/archipelago.md), `game_ram.TALK_BITS` |
| `0x812A1722` | Save_EventBits | save +0x1D0-+0x290: story event bits (e.g. +0x1E6 here, +0x286 = `0x812A17C2`); in fact the key bits (`Save_KeyBits`), talk bits (`Save_TalkBits`) and sets 7-8, see archipelago.md | track.py | [story-progress.md](story-progress.md) |
| `0x812A17BD` | Save_TutorialBits | save flag set 7 (save +0x281, 20 bytes): tutorial page n shown (`game_ram.TUTORIAL_BITS`) | Ghidra + saves | [archipelago.md](../archipelago/archipelago.md) |
| `0x812A17D1` | Save_FlagSet8 | save flag set 8 (save +0x295, 12 bytes): nothing found that uses it, empty in every save (unused?) | Ghidra + saves | [archipelago.md](../archipelago/archipelago.md) |
| `0x812A1F98` | Save_PlanetFlags | save +0xA5C: one byte per PlanetTable row (10): bit 0 = route open (enableRoute n), bit 2 = new-planet cutscene played; the ship menu lists planets with bit 0 | live (RAM write + ship menu) | [key-items.md](key-items.md), `game_ram.PLANET_FLAGS` |
| `0x812A1FA2` | Save_Logbook | save +0xA66: log book, 1 bit per ActorTable row (Leo's byte `0x812A1FBB`) | RAM diff | [logbook.md](logbook.md), `game_ram.LOGBOOK` |
| `0x812A1FCA` | Save_LabInfoBits | save flag set 1 (save +0xA8E, 40 bytes): bit = ActorTable row of a Spectrobe form picked in the Database at save points | Ghidra + saves | [archipelago.md](../archipelago/archipelago.md) |
| `0x812A1FF4` | InvEntries | save inventory: 12-byte entry per ItemTable row from row 0 (flags, count now, count ever got); weapons are rows 1-49 | Ghidra + save files | [formats.md](formats.md), `game_ram.INV_ENTRIES` |
| `0x812A2010` | Inventory | count field of the 12-byte save entry per ItemTable row, from row 2 (full entries: `InvEntries`; Lost Memo 1 at `0x812A231C`; items `0x812A2250`, `0x812A22D4`) | RAM diff | [fossils.md](../randomizer/fossils.md), `game_ram.INVENTORY` |
| `0x812A2484` | MineralBag | 12-byte entry per mineral number (Evolve Mineral at `0x812A2508`; copy at `0x812AACA4`) | RAM diff | [evolution.md](../randomizer/evolution.md) |
| `0x812A2844` | Inventory_DarkCrystal | count of item 177 (Dark Crystal): raising it starts the area fight where the script has a Treasurebattle event | in play | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x812A2918` | CleanStones_Records | cleaned-fossil places in the save block (save +0x13DC): 40 records of 16 bytes, the first word is the creature row, 0 = free (function 0x80133DC4 reads it); the container is found through CleanStones_Add | disassembly and RAM (6 of 40 taken in slot 1) | [archipelago.md](../archipelago/archipelago.md) |
| `0x812A2F60` | SpectrobeRecords | owned Spectrobes, 0xCC bytes each: creature row, XP at `0x812A2F68`, level at `0x812A2FDC` | RAM diff + Gecko codes | [logbook.md](logbook.md), [cheats.md](cheats.md), `game_ram.SPECTROBES` |
| `0x812A30F8` | ActiveChildRow | creature row of the active Child (changing it changed the HUD property) | RAM | [fossils.md](../randomizer/fossils.md) |
| `0x812A3730` | SpectrobeRecord_Tested | one Spectrobe record in the tested save (Dongora); `0x812A3824` was Leo's new record | RAM diff | [evolution.md](../randomizer/evolution.md), [logbook.md](logbook.md) |
| `0x812A9AA4` | Save_IncubatorBoxes | number of Incubator boxes, 6 Spectrobes each (game_ram.BOXES) | read and written live in a + live | [logbook.md](logbook.md) |
| `0x812A9AA7` | IncubatorBoxes | Spectrobe storage +0x6B44: Incubator box count (`0x812A9AA3` changed at awakening, unknown) | track.py | [story-progress.md](story-progress.md) |
| `0x812A9AA8` | Rallen_Status | Rallen's status record (XP +8, level +0x7C, health +0x80, effect +0x98, timer +0x9C) | Ghidra, seen live | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x812A9AB0` | Rallen_XPCopy | copy of Rallen's XP | Gecko codes | [cheats.md](cheats.md) |
| `0x812A9AB8` | EquippedWeapon | save: u32 ItemTable row of the weapon in Rallen's hand (1 = Cosmo Sword); written directly it is in his hand after the next area load | live | [formats.md](formats.md), `game_ram.EQUIPPED` |
| `0x812A9B24` | Rallen_Level | Rallen's level (XP at `0x812A9B74`); Jeena's level at `0x812A9BE8` | Gecko codes | [cheats.md](cheats.md) |
| `0x812A9B28` | Rallen_Hp | Rallen's health, u32 | Ghidra, seen live | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x812A9B40` | Rallen_Sick | Rallen's status effect, u32 (numbers: Status_GetSick) | Ghidra, seen live | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x812A9B44` | Rallen_SickTimer | timer of Rallen's status effect, u32, counts down | Ghidra, seen live | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x812A9B6C` | Jeena_Status | Jeena's status record, laid out as Rallen_Status | Ghidra, seen live | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x812A9C04` | Jeena_Sick | Jeena's status effect, u32 ? | Ghidra (not seen live) | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x812A9C08` | Jeena_SickTimer | timer of Jeena's status effect, u32 ? | Ghidra (not seen live) | [archipelago-traps.md](../archipelago/archipelago-traps.md) |
| `0x812AB854` | SpectrobeCopy_XP | second copy of a Spectrobe record (level at `0x812AB8C8`)? | RAM | [cheats.md](cheats.md) |
| `0x813A7810` | PlayerPos | Rallen's x, y, z (floats; copies at `0x813A78A0`, `0x813A7B00`) in a normal run. They sit in the played character's object (then at `0x813A4AD0`) at +0x2D40 (`game_ram.player_actor`, `ACTOR_POS`), which moves: `0x80` to `0x440` higher in some runs. Then a value written here reads back but moves nobody, so use `game_ram.find_position` or `teleport`. Thomas83Lin's codes had x at `0x813A7780` and the size at `0x813A77D0` | RAM search;pointers | [map-positions.md](map-positions.md), `game_ram.ACTOR_POS` |
| `0x813A8B64` | PlayerFacing | Rallen's facing, float radians, in a normal run: +0x4094 in the played character's object, which moves | RAM search | [map-positions.md](map-positions.md), `game_ram.ACTOR_FACING` |
| `0x81758F60` | RareColours_Shown | heap block, every build: what Record_GetSkin now jumps to; a colour number 1 or 2 that this build has no look for reads as 0; two bits per row behind it (rare_colours.py) | live | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x81759600` | DigFlags_Backup | ours (digflags.py, heap block 0x81759600-0x81759740): the dig-spot flags as they were on entering the area, for Retry | | [archipelago.md](../archipelago/archipelago.md), `randomizer/digflags.py` |
| `0x81759740` | RetryKeep_Swap | ours (retry_keep.py, heap block 0x81759740-0x81759840): exchanges the live save data and dig flags with their backups | disassembly | [archipelago.md](../archipelago/archipelago.md), `randomizer/retry_keep.py` |
| `0x81759840` | ReceivedItems_Letter | ours (received_items.py, heap block 0x81759840-0x81759B40): the client's letter with an item to give and, for an older save, a dig spot to mark (208 bytes), then the code that gives and counts it; only in builds from an Archipelago seed | | [archipelago-world.md](../archipelago/archipelago-world.md) |
| `0x8175F880` | bi2 | the disc's settings, 0x2000 bytes: OSInit reads +0x0C (debug switch) and +0x24 (controller setting); no build may write the first 0x40 | apploader, live | [code-patches.md](code-patches.md), `randomizer/wii_build.py` |
| `0x81758E00` | HeapBlock | our code block cut off the heap top (`0x81758E00` to `0x8175BA80`); the space above it is for a longer FST | OSInit patch | [code-patches.md](code-patches.md), `gamedata.HEAP_BLOCK` |
| `0x8175A120` | DeclinedFossil | ours (declined_fossil.py, heap block 0x8175A120-0x8175A380): holds a placed fossil's done flag and item box until the player has answered; first word = step 0-5 | ours | [archipelago.md](../archipelago/archipelago.md) |
| `0x8175A380` | KeyboardMoves_Code | ours (keyboard_moves.py, heap block 0x8175A380-0x8175A4C0), only with --keyboard-moves: adds the held keys' moves to player 1's movement flags, the hammer and the song | ours | [button-controls.md](../randomizer/button-controls.md) |
| `0x8175A4B0` | KeyboardMoves_Mailbox | ours: +0 frames the keys still count, +4 moves held, +8 held a frame ago, +0xC pressed this frame; written by key_helper.py | ours | [button-controls.md](../randomizer/button-controls.md) |
| `0x8175A4C0` | ItemCounts_Code | counts our own key items (rows 54-57) under their own row (item_counts.py, heap block 0x8175A4C0-0x8175A500) | ours | [formats.md](formats.md) |
| `0x8175A500` | Tracker_Code | key-item tracker routines and their tables (tracker.py, heap block 0x8175A500-0x8175B500) | | [menus.md](menus.md) |
| `0x8175B348` | Tracker_Count | key-item tracker COUNT: counts owned rows per group and shows the matching digit pane (tracker.py CODE+COUNT_AT, called by SHOW) | | [menus.md](menus.md) |
| `0x81759000` | DigModels_Code | models of dug-up items: the hooks' code, the looks and the file-name buffer (dig_models.py, heap block 0x81759000-0x81759600) | | [fossils.md](../randomizer/fossils.md) |
| `0x8175B700` | SparkleHint_Look | ours (sparkle_hint.py, heap block 0x8175B700-0x8175B780): a random dig spot whose first-dig flag is set loses its mark (red or turquoise), else keeps it | | [fossils.md](../randomizer/fossils.md) |
| `0x8175B780` | OwnerBoxes | ours (owner_boxes.py, heap block, 96 bytes): the item box of another player's item shows our text with the owner's name; only in builds from an Archipelago seed | ours | [fossils.md](../randomizer/fossils.md) |
| `0x8175B7E0` | ApBuildMark | Archipelago build mark (24 bytes) and the new-save code after it (seed_mark.py, heap block 0x8175B7E0-0x8175B880) | | [archipelago-world.md](../archipelago/archipelago-world.md) |
| `0x8175B880` | RareColours_Code | heap block: after an awakening or evolution, now and then sets the record's colours to 1 (the disc's) or 2 (shiny); then its list of rows (rare_colours.py) | our code | [levels-and-colours.md](../randomizer/levels-and-colours.md) |
| `0x817617E0` | ApBuildMark_Before | Archipelago build mark in builds from before version 0.24.0; now at 0x8175B7E0 (`game_ram.AP_BUILD_BEFORE`) | our code | [code-patches.md](code-patches.md) |
| `0x81761880` | DiscFileList | where the disc's own file list (FST) starts; it grows down when a build adds files, and our heap block ends below it | our code | [code-patches.md](code-patches.md) |

## Low memory and Dolphin (not the game's own code)
<!-- ghidra: skip -->
| Address | Name | What it does | Found by | Details |
|---|---|---|---|---|
| `0x80000034` | Boot_ArenaHi | boot info: arena high (FST pointer at `0x80000038`; system menu value at `0x80003110`) | Ghidra | [code-patches.md](code-patches.md) |
| `0x800000F4` | ptr_bi2 | boot info: points to the disc's settings (0x8175F880) | live | [real-wii.md](../randomizer/real-wii.md) |
| `0x80001800` | Dolphin_CheatHandler | Dolphin's Gecko handler and code list (to `0x80003000`; seen up to `0x800026A0`, handler at `0x80001A00`, old crash at `0x8000198C`). Never put code here | Dolphin | [code-patches.md](code-patches.md) |
