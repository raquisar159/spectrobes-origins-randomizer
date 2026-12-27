# Double-click to open the randomizer's settings window (tools/randomizer/window.py).
# .pyw = Python without a console window. Needs Python 3 installed (python.org, "Add to PATH").
import multiprocessing
import sys
from pathlib import Path
multiprocessing.freeze_support()     # in the .exe such a helper process ends here
sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
if "--ap-seed" in sys.argv:     # the Archipelago client builds a seed with the .exe: no window (tools/randomizer/seed_file.py)
    from randomizer.seed_file import main
elif "--check-buttons" in sys.argv:     # build_exe.py tries a new .exe (tools/randomizer/exe_check.py)
    from randomizer.exe_check import main
elif "--hd-textures" in sys.argv:       # the HD textures tab starts its work as a process of its own (tools/randomizer/hd_textures.py)
    from randomizer.hd_textures import main
else:
    from randomizer.window import main
if __name__ == "__main__":      # not in the helper processes that work starts, which read this file again
    main()
