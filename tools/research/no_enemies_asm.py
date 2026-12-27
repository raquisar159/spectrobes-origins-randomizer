"""Assembler for the No Enemies Gecko hook in cheats.py (C2 code at 0x800E4748).

What it does:
  Builds the machine code of the No Enemies hook (runs when an area's .HIT data has loaded) and
  prints it as Gecko code lines for NO_ENEMIES in cheats.py. Each I(word, label) call below adds
  one instruction; ('b'/'beq'/'bne'/'ble', label) entries are branches whose offsets are filled in
  at the end. Registers: r12 = .HIT data, r11/r10 = point groups, r8/r7 = point records,
  r6 = "TY_", r0 = "BTL_", r4/r12 = trigger-box polygons, f0 = 20000.0.
  See docs/game/cheats.md, "How No Enemies works".

How to run (from the project folder):
  python tools/research/no_enemies_asm.py   -> prints the code lines for NO_ENEMIES in cheats.py;
                                      the disassembly goes to stderr so the branch targets can be checked.

Notes:
  ENE_ spawn points are not moved: story bosses in ordinary areas spawn at
  them, and moving them put the Dawn Bridge boss out of reach.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
if {"-h", "--help"} & set(sys.argv[1:]):   # --help prints the header at the top of this file
    print(__doc__)
    sys.exit()
# tiny assembler for the No Enemies hook: list of (label or None, word or ('b'/'beq'/'bne'/'ble', label))
P=[]
def I(w,lab=None): P.append((lab,w))
def lfs(f,d,a): return 0xC0000000|f<<21|a<<16|d
def stfs(f,d,a): return 0xD0000000|f<<21|a<<16|d
FADD=0xEC21002A
def addto(off,reg):  # f1 = [reg+off] + f0
    I(lfs(1,off,reg)); I(FADD); I(stfs(1,off,reg))
I(0x981F014C); I(0x819F0004); I(0x2C0C0000); I(('beq','done'))
I(0x816C0014); I(0x814C0008); I(0x48000009); I(0x469C4000); I(0x7D2802A6); I(0xC0090000)
I(0x3CC00054); I(0x60C6595F)
I(0x2C0B0000,'G'); I(('ble','done')); I(0x810A0000); I(0x80EA0004)
I(0x2C080000,'R'); I(('ble','nextgrp')); I(0x80870000)   # ENE_ points are left alone (story bosses spawn there)
I(0x3C004254); I(0x60004C5F); I(0x7C040000); I(('beq','mv'))   # "BTL_" (battle areas)
I(0x5484C23E); I(0x7C043000); I(('bne','nx'))
P.append(('mv',lfs(1,0x40,7))); I(FADD); I(stfs(1,0x40,7)); addto(0x48,7)
I(0x81870020); I(0x80870024)           # r12 = box polygons, r4 = count
I(0x2C040000,'Q'); I(('ble','nx'))
for off in (0,16,32,8,24,40): addto(off,12)
I(0x800C003C); I(0x5400843E); I(0x2C004080); I(('bne','skip4'))   # 4-cornered?
addto(12,12); addto(44,12)
I(0x398C0040,'skip4'); I(0x3884FFFF); I(('b','Q'))
I(0x38E70060,'nx'); I(0x3908FFFF); I(('b','R'))
I(0x394A0010,'nextgrp'); I(0x396BFFFF); I(('b','G'))
I(0x60000000,'done')
labels={lab:i for i,(lab,w) in enumerate(P) if lab}
out=[]
for i,(lab,w) in enumerate(P):
    if isinstance(w,tuple):
        op,t=w; d=(labels[t]-i)*4 & 0xFFFF
        w={'b':0x48000000|((labels[t]-i)*4 & 0x3FFFFFC),'beq':0x41820000|d,'bne':0x40820000|d,'ble':0x40810000|d}[op]
    out.append(w)
if len(out)%2==0: out.append(0x60000000)
out.append(0)
lines=[f"{out[i]:08X} {out[i+1]:08X}" for i in range(0,len(out),2)]
print(f'"C20E4748 {len(lines):08X}",'); [print(f'"{l}",') for l in lines]
from research import ppc_dis
for i,w in enumerate(out): print(hex(i*4),ppc_dis.dis(w,i*4), file=sys.stderr)
