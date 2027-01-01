"""A tiny PowerPC assembler: writes the machine code of our memory patches.

What it does:
  A library for features that add code to the running game (docs/game/code-patches.md says where that
  code may go). Each instruction is a small function that returns one 32-bit word, e.g.
  li(3, 0) = "put 0 in register r3". Asm collects the words, plus branches to labels or
  addresses, and bytes() gives the finished code for a Riivolution <memory> patch.
  load(rd, value) puts a full 32-bit value in a register; vcall(slot) calls a method of the object in r3.

Example:
  a = Asm(0x81759000)          # the address the code will run at
  a(li(3, 0)); a.br("b", "end"); a.at("end"); a(MTLR)
  code = a.bytes()
"""
import struct

# --- a tiny PowerPC assembler: just the instructions our patches use ---
def _d(op, a, b, imm):
    return (op << 26) | (a << 21) | (b << 16) | (imm & 0xFFFF)

li = lambda rd, v: _d(14, rd, 0, v)            # addi rd,0,v
addi = lambda rd, ra, v: _d(14, rd, ra, v)
lis = lambda rd, v: _d(15, rd, 0, v)
ori = lambda ra, rs, v: _d(24, rs, ra, v)
stw = lambda rs, d, ra: _d(36, rs, ra, d)
lwz = lambda rd, d, ra: _d(32, rd, ra, d)
stwu = lambda rs, d, ra: _d(37, rs, ra, d)
cmplwi = lambda ra, v: _d(10, 0, ra, v)        # cr0
cmpwi = lambda ra, v: _d(11, 0, ra, v)
mr = lambda ra, rs: (31 << 26) | (rs << 21) | (ra << 16) | (rs << 11) | (444 << 1)
add = lambda rd, ra, rb: (31 << 26) | (rd << 21) | (ra << 16) | (rb << 11) | (266 << 1)
cmpw = lambda ra, rb: (31 << 26) | (ra << 16) | (rb << 11)
cmplw = lambda ra, rb: cmpw(ra, rb) | (32 << 1)
subf = lambda rd, ra, rb: (31 << 26) | (rd << 21) | (ra << 16) | (rb << 11) | (40 << 1)      # rd = rb - ra
divwu = lambda rd, ra, rb: (31 << 26) | (rd << 21) | (ra << 16) | (rb << 11) | (459 << 1)
lwzx = lambda rd, ra, rb: (31 << 26) | (rd << 21) | (ra << 16) | (rb << 11) | (23 << 1)
mulli = lambda rd, ra, v: _d(7, rd, ra, v)
lmw = lambda rd, d, ra: _d(46, rd, ra, d)
stmw = lambda rs, d, ra: _d(47, rs, ra, d)
slwi = lambda ra, rs, n: (21 << 26) | (rs << 21) | (ra << 16) | (n << 11) | (0 << 6) | ((31 - n) << 1)
andi_ = lambda ra, rs, v: _d(28, rs, ra, v)    # sets cr0
slw = lambda ra, rs, rb: (31 << 26) | (rs << 21) | (ra << 16) | (rb << 11) | (24 << 1)           # ra = rs << rb
lbzx = lambda rd, ra, rb: (31 << 26) | (rd << 21) | (ra << 16) | (rb << 11) | (87 << 1)
mflr = lambda rd: 0x7C0802A6 | rd << 21
mtlr = lambda rs: 0x7C0803A6 | rs << 21
BLR = 0x4E800020
MFLR, MTLR, MTCTR12, BCTRL = 0x7C0802A6, 0x7C0803A6, 0x7D8903A6, 0x4E800421
COND = {"ble": (4, 1), "bge": (4, 0), "bne": (4, 2), "bgt": (12, 1), "beq": (12, 2), "blt": (12, 0)}


def load(rd, value):
    """Two instructions that put a 32-bit value into register rd (lis + ori)."""
    return [lis(rd, value >> 16), ori(rd, rd, value & 0xFFFF)]


def vcall(slot):
    """Virtual call on the object in r3: (*r3)->vtable[slot](r3, r4, ...)."""
    return [lwz(12, 0, 3), lwz(12, slot, 12), MTCTR12, BCTRL]


class Asm:
    """Tiny assembler: collects instruction words and branches to labels or addresses, then fills in the offsets."""
    def __init__(self, base):
        self.base, self.prog, self.labels = base, [], {}

    def __call__(self, *words):
        for w in words:
            self.prog += w if isinstance(w, list) else [w]

    def at(self, name):
        self.labels[name] = len(self.prog) * 4

    def br(self, kind, target):
        self.prog.append((kind, target))

    def bytes(self):
        """The finished machine code, with every branch offset filled in."""
        out = []
        for i, w in enumerate(self.prog):
            if isinstance(w, int):
                out.append(w)
                continue
            kind, target = w
            here = self.base + i * 4
            dest = self.base + self.labels[target] if isinstance(target, str) else target
            off = dest - here
            if kind in ("b", "bl"):
                out.append((18 << 26) | (off & 0x3FFFFFC) | (kind == "bl"))
            else:
                assert -0x8000 <= off < 0x8000, f"conditional branch out of range at {here:08X}"
                bo, bi = COND[kind]
                out.append((16 << 26) | (bo << 21) | (bi << 16) | (off & 0xFFFC))
        return struct.pack(f">{len(out)}I", *out)
