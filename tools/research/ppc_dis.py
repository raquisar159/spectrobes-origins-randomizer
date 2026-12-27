"""Tiny PowerPC disassembler for reading the game's code (main.dol) around an address.

What it does:
  Prints the instructions around an address, or (--xref) every place that builds that address
  with a lis/addi pair or branches to it, to find who uses a function or a table. Covers the
  common integer/load/store/branch instructions; anything else prints as ".word". For decompiled
  C use tools/research/ghidra/decompile.ps1; names we gave addresses are in docs/game/game-code.md.

How to run (from the project folder):
  python tools/research/ppc_dis.py <main.dol> <address hex> [count=40] [before=20]
  python tools/research/ppc_dis.py <main.dol> --xref <address hex>
  e.g. python tools/research/ppc_dis.py game/sys/main.dol --xref 806A7B1C
  main.dol comes from a full extract: DolphinTool extract -g -o <folder> (it lands in DATA/sys/).
"""
import struct
import sys


class Dol:
    """A main.dol file: maps RAM addresses to bytes through its section table."""
    def __init__(self, path):
        d = open(path, "rb").read()
        self.data = d
        offs = struct.unpack(">18I", d[0:72])
        addrs = struct.unpack(">18I", d[72:144])
        sizes = struct.unpack(">18I", d[144:216])
        self.sections = [(a, o, s) for o, a, s in zip(offs, addrs, sizes) if s]
        self.text = [(a, o, s) for i, (o, a, s) in enumerate(zip(offs, addrs, sizes)) if s and i < 7]

    def read(self, addr, n=4):
        for a, o, s in self.sections:
            if a <= addr < a + s:
                return self.data[o + addr - a: o + addr - a + n]
        return None

    def word(self, addr):
        b = self.read(addr)
        return struct.unpack(">I", b)[0] if b and len(b) == 4 else None


def s16(x):
    return x - 0x10000 if x & 0x8000 else x


def dis(w, pc):
    """One instruction word at address pc as text (common instructions; else '.word')."""
    op = w >> 26
    rD, rA, rB = (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31
    imm, simm = w & 0xFFFF, s16(w & 0xFFFF)
    r = lambda n: f"r{n}"
    if op == 18:
        li = w & 0x3FFFFFC
        li = li - 0x4000000 if li & 0x2000000 else li
        t = li if w & 2 else pc + li
        return f"b{'l' if w & 1 else ''}{'a' if w & 2 else ''} {t:#010x}"
    if op == 16:
        bd = s16(w & 0xFFFC)
        t = pc + bd
        return f"bc{'l' if w & 1 else ''} {rD},{rA},{t:#010x}"
    if op == 19:
        xo = (w >> 1) & 1023
        if xo == 16:
            return "blr" if rD == 20 else f"bclr {rD},{rA}"
        if xo == 528:
            return f"bcctr{'l' if w & 1 else ''} {rD},{rA}"
        return f".word {w:#010x} (op19 xo{xo})"
    names = {14: "addi", 15: "addis", 12: "addic", 13: "addic.", 7: "mulli", 8: "subfic",
             32: "lwz", 33: "lwzu", 34: "lbz", 35: "lbzu", 36: "stw", 37: "stwu", 38: "stb",
             39: "stbu", 40: "lhz", 41: "lhzu", 42: "lha", 44: "sth", 45: "sthu", 46: "lmw",
             47: "stmw", 48: "lfs", 49: "lfsu", 50: "lfd", 52: "stfs", 54: "stfd"}
    if op in (14, 15) and rA == 0:
        return f"{'li' if op == 14 else 'lis'} {r(rD)},{simm if op == 14 else hex(imm)}"
    if op in (12, 13, 14, 15, 7, 8):
        return f"{names[op]} {r(rD)},{r(rA)},{simm}"
    if op in names:
        reg = f"f{rD}" if op >= 48 else r(rD)
        return f"{names[op]} {reg},{simm}({r(rA)})"
    if op in (24, 25, 26, 27, 28, 29):
        n = {24: "ori", 25: "oris", 26: "xori", 27: "xoris", 28: "andi.", 29: "andis."}[op]
        if op == 24 and w == 0x60000000:
            return "nop"
        return f"{n} {r(rA)},{r(rD)},{imm:#x}"
    if op == 11:
        return f"cmpwi cr{rD >> 2},{r(rA)},{simm}"
    if op == 10:
        return f"cmplwi cr{rD >> 2},{r(rA)},{imm}"
    if op == 21:
        sh, mb, me = rB, (w >> 6) & 31, (w >> 1) & 31
        return f"rlwinm{'.' if w & 1 else ''} {r(rA)},{r(rD)},{sh},{mb},{me}"
    if op == 31:
        xo = (w >> 1) & 1023
        x = {266: "add", 40: "subf", 235: "mullw", 491: "divw", 459: "divwu", 28: "and",
             444: "or", 316: "xor", 24: "slw", 536: "srw", 792: "sraw", 23: "lwzx", 151: "stwx",
             87: "lbzx", 215: "stbx", 279: "lhzx", 407: "sthx", 104: "neg", 60: "andc",
             535: "lfsx", 663: "stfsx", 8: "subfc", 10: "addc"}
        if xo == 444 and rD == rB:
            return f"mr {r(rA)},{r(rD)}"
        if xo == 0:
            return f"cmpw cr{rD >> 2},{r(rA)},{r(rB)}"
        if xo == 32:
            return f"cmplw cr{rD >> 2},{r(rA)},{r(rB)}"
        if xo == 339:
            spr = ((w >> 16) & 31) | (((w >> 11) & 31) << 5)
            return f"mfspr {r(rD)},{ {8: 'lr', 9: 'ctr'}.get(spr, spr)}"
        if xo == 467:
            spr = ((w >> 16) & 31) | (((w >> 11) & 31) << 5)
            return f"mtspr { {8: 'lr', 9: 'ctr'}.get(spr, spr)},{r(rD)}"
        if xo == 824:
            return f"srawi {r(rA)},{r(rD)},{rB}"
        if xo == 954:
            return f"extsb {r(rA)},{r(rD)}"
        if xo == 922:
            return f"extsh {r(rA)},{r(rD)}"
        if xo == 26:
            return f"cntlzw {r(rA)},{r(rD)}"
        if xo in x:
            n = x[xo]
            if n in ("and", "or", "xor", "slw", "srw", "sraw", "andc"):
                return f"{n} {r(rA)},{r(rD)},{r(rB)}"
            return f"{n} {r(rD)},{r(rA)},{r(rB)}"
        xo9 = (w >> 1) & 511
        if xo9 in x:
            return f"{x[xo9]} {r(rD)},{r(rA)},{r(rB)}"
        return f".word {w:#010x} (op31 xo{xo})"
    return f".word {w:#010x}"


def listing(dol, addr, count=40, before=20):
    """Print the instructions around addr, marking addr with >>."""
    for pc in range(addr - before * 4, addr + count * 4, 4):
        w = dol.word(pc)
        if w is None:
            continue
        mark = ">>" if pc == addr else "  "
        print(f"{mark} {pc:08x}: {w:08x}  {dis(w, pc)}")


def xref(dol, target):
    """Find branches to target and lis/addi (or lis/ori) pairs that build it."""
    hi, lo = (target + 0x8000) >> 16, target & 0xFFFF
    for a, o, s in dol.text:
        for pc in range(a, a + s, 4):
            w = dol.word(pc)
            op = w >> 26
            if op == 18 and not w & 2:
                li = w & 0x3FFFFFC
                li = li - 0x4000000 if li & 0x2000000 else li
                if pc + li == target:
                    print(f"{pc:08x}: {dis(w, pc)}")
            if op == 15 and (w & 0xFFFF) in (hi, target >> 16):
                reg = (w >> 21) & 31
                for k in range(1, 12):
                    w2 = dol.word(pc + 4 * k)
                    if w2 is None:
                        break
                    if (w2 >> 26) in (14, 24, 32, 36, 48) and ((w2 >> 16) & 31) == reg:
                        base = (w & 0xFFFF) << 16
                        val = base | (w2 & 0xFFFF) if w2 >> 26 == 24 else base + s16(w2 & 0xFFFF)
                        if val == target:
                            print(f"{pc:08x}: lis/{dis(w2, pc + 4 * k)}  -> {target:#x}")
                        break


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):   # --help prints the header at the top of this file
        print(__doc__)
        sys.exit()
    dol = Dol(sys.argv[1])
    if sys.argv[2] == "--xref":
        xref(dol, int(sys.argv[3], 16))
    else:
        args = [int(x) for x in sys.argv[3:]]
        listing(dol, int(sys.argv[2], 16), *args)
