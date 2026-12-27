"""Read and write the running game's RAM inside Dolphin (Windows only, standard library).

What it does:
  Dolphin keeps the Wii's main RAM (MEM1, 0x80000000-0x817FFFFF) as one 32 MB block in its own
  process; it starts with the game ID (RXXE4Q). We find that block and read/write it with the
  Windows ReadProcessMemory/WriteProcessMemory calls. Game addresses are 0x80000000-based.
  Other tools use the Dolphin class here through game_ram.connect().

How to run (from the project folder, Dolphin running the game):
  python tools/live/dolphin_mem.py read ADDR [LEN]        e.g. read 81088580 64
  python tools/live/dolphin_mem.py write ADDR HEXBYTES    e.g. write 80001000 0001
  python tools/live/dolphin_mem.py find HEXBYTES [--all]  addresses where the bytes occur in MEM1
  python tools/live/dolphin_mem.py dump FILE              save all of MEM1 (24 MB at 0x80000000)
  python tools/live/dolphin_mem.py diff BEFORE... --after AFTER... [--max 200]   (no Dolphin needed)
      compare dump files to find where the game stores one change (e.g. "this spot was dug")

Notes:
  diff shows the bytes that are the same in every "before" dump, the same in every "after" dump,
  and different between the two groups: timers, positions and other noise drop out. Take several
  dumps before the change (with time passing or walking between them) and several after. Nearby
  bytes are grouped; each line is the address and the before -> after bytes.
"""
import ctypes
import ctypes.wintypes as wt
import os
import subprocess
import sys

MEM1_BASE, MEM1_SIZE = 0x80000000, 0x01800000
PROCESS_ALL = 0x0438   # VM_OPERATION | VM_READ | VM_WRITE | QUERY_INFORMATION
k32 = ctypes.WinDLL("kernel32", use_last_error=True)


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", wt.DWORD), ("PartitionId", wt.WORD),
                ("RegionSize", ctypes.c_size_t), ("State", wt.DWORD), ("Protect", wt.DWORD),
                ("Type", wt.DWORD)]


def dolphin_pids():
    """Process ids of every running Dolphin.exe (stops with a message if none). With DOLPHIN_PID set only that one, so no tool picks the wrong game."""
    if os.environ.get("DOLPHIN_PID"):
        return [int(os.environ["DOLPHIN_PID"])]
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Dolphin.exe", "/FO", "CSV", "/NH"],
                         capture_output=True, text=True, stdin=subprocess.DEVNULL,
                         creationflags=subprocess.CREATE_NO_WINDOW).stdout.strip().splitlines()
    pids = [int(line.split('","')[1]) for line in out if line.startswith('"Dolphin.exe"')]
    if not pids:
        raise SystemExit("Dolphin.exe is not running")
    return pids


class Dolphin:
    """A handle on the game's RAM inside one running Dolphin: read(addr, n), write(addr, data)."""
    def __init__(self, game_id=b"RXXE4Q", pid=None):
        """Attach to the Dolphin that is running the game (others, e.g. an idle window, are skipped). pid: only that one."""
        self.game_id, self.only = game_id, pid
        for pid in [pid] if pid else dolphin_pids():
            self.h = k32.OpenProcess(PROCESS_ALL, False, pid)
            if not self.h:
                continue
            self.base = self._find_mem1(game_id)
            if self.base is not None:
                return
            k32.CloseHandle(self.h)
        raise SystemExit("game RAM not found: is the game running in Dolphin?")

    def _raw_read(self, addr, n):
        buf = ctypes.create_string_buffer(n)
        got = ctypes.c_size_t()
        if not k32.ReadProcessMemory(self.h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
            return None
        return buf.raw[:got.value]

    def _find_mem1(self, game_id):
        addr, mbi = 0, MBI()
        while k32.VirtualQueryEx(self.h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
            size = mbi.RegionSize
            if mbi.State == 0x1000 and mbi.Type == 0x40000 and size >= MEM1_SIZE:   # committed, mapped
                if self._raw_read(addr, 6) == game_id:
                    return addr
            addr += size
        return None

    def read(self, gaddr, n):
        """Bytes at game address gaddr. If the read fails (Dolphin stopped or restarted the game,
        so the RAM block moved or is gone),
        attach again once and retry; if that fails too, raise OSError instead of returning None."""
        data = None if self.base is None else self._raw_read(self.base + gaddr - MEM1_BASE, n)
        if data is None or len(data) != n:
            self.reattach()
            data = self._raw_read(self.base + gaddr - MEM1_BASE, n)
            if data is None or len(data) != n:
                raise OSError(f"can't read game RAM at {gaddr:08X}: is the game still running?")
        return data

    def reattach(self):
        """Find the game's RAM again (after Dolphin restarted the game). Raises OSError if gone."""
        if self.h:
            k32.CloseHandle(self.h)
        self.h, self.base = None, None     # stays "not attached" if the game isn't back yet
        try:
            self.__init__(self.game_id, self.only)
        except SystemExit as e:
            self.h, self.base = None, None
            raise OSError(str(e)) from None

    def write(self, gaddr, data):
        """Write bytes at a game address."""
        n = ctypes.c_size_t()
        ok = k32.WriteProcessMemory(self.h, ctypes.c_void_p(self.base + gaddr - MEM1_BASE),
                                    data, len(data), ctypes.byref(n))
        if not ok or n.value != len(data):
            raise OSError(ctypes.get_last_error(), "WriteProcessMemory failed")

    def mem1(self):
        """All of MEM1 (24 MB from 0x80000000) as bytes."""
        return self.read(MEM1_BASE, MEM1_SIZE)


def diff(args):
    """Print the bytes that differ between two groups of dump files (see "diff" above)."""
    if "--after" not in args:
        raise SystemExit("usage: dolphin_mem.py diff BEFORE... --after AFTER... [--max 200]")
    most = 200
    if "--max" in args:
        i = args.index("--max")
        most = int(args[i + 1])
        args = args[:i] + args[i + 2:]
    cut = args.index("--after")
    bs = [open(p, "rb").read() for p in args[:cut]]
    as_ = [open(p, "rb").read() for p in args[cut + 1:]]
    if not bs or not as_:
        raise SystemExit("diff needs at least one dump before --after and one after it")
    n = min(len(x) for x in bs + as_)
    b0, a0 = bs[0], as_[0]
    hits = [i for i in range(n)
            if b0[i] != a0[i] and all(x[i] == b0[i] for x in bs) and all(x[i] == a0[i] for x in as_)]
    groups = []
    for i in hits:
        if groups and i - groups[-1][1] <= 4:
            groups[-1][1] = i
        else:
            groups.append([i, i])
    print(f"{len(hits)} bytes changed in {len(groups)} groups")
    for s, e in groups[:most]:
        print(f"{MEM1_BASE + s:08X}  {b0[s:e + 1].hex(' ')}  ->  {a0[s:e + 1].hex(' ')}")


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):   # --help prints the header at the top of this file
        print(__doc__)
        sys.exit()
    cmd, *args = sys.argv[1:] or ["help"]
    if cmd == "help":
        raise SystemExit(__doc__)
    if cmd == "diff":
        diff(args)
        sys.exit()
    d = Dolphin()
    if cmd == "read":
        a = int(args[0], 16)
        data = d.read(a, int(args[1]) if len(args) > 1 else 64)
        for i in range(0, len(data), 16):
            print(f"{a + i:08X}  {data[i:i + 16].hex(' ')}")
    elif cmd == "write":
        d.write(int(args[0], 16), bytes.fromhex(args[1]))
        print("written")
    elif cmd == "find":
        m, pat, i, hits = d.mem1(), bytes.fromhex(args[0]), -1, []
        while (i := m.find(pat, i + 1)) >= 0:
            hits.append(MEM1_BASE + i)
        print(len(hits), "hits:", " ".join(f"{h:08X}" for h in hits[:None if "--all" in args else 50]))
    elif cmd == "dump":
        open(args[0], "wb").write(d.mem1())
        print("saved", args[0])
