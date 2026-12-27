"""List every file inside the Spectrobes: Origins disc image.

What it does:
  Asks DolphinTool for the list of files in the game's data partition, saves the full
  list to output/file_list.txt, and prints a summary: how many files are in each
  top-level folder, and the most common file types.

How to run (from the project folder):
  python tools/research/list_files.py

Needs config.json (copy config.example.json and fill in your paths).
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/: so "from randomizer.gamedata import ..." works
import subprocess
from collections import Counter

from randomizer.gamedata import PROJECT as PROJECT_DIR, load_config as _load_config

OUTPUT_FILE = PROJECT_DIR / "output" / "file_list.txt"


def load_config():
    """Read config.json and check that the DolphinTool and game paths exist."""
    return _load_config(need=("dolphin_tool", "game_file"))


def list_game_files(dolphin_tool, game_file):
    """Return the paths of all files (not folders) in the game's DATA partition."""
    result = subprocess.run(
        [dolphin_tool, "extract", "-i", game_file, "-g", "-l"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        sys.exit(f"DolphinTool failed (exit code {result.returncode}):\n{result.stderr}")
    files = []
    for line in result.stdout.splitlines():
        line = line.strip()
        # Skip the "/// PARTITION ..." header and folder lines (which end in "/").
        if not line or line.startswith("///") or line.endswith("/"):
            continue
        # Drop the leading "DATA/" so paths look like "AUDIO/csv/...".
        files.append(line.removeprefix("DATA/"))
    return files


def main():
    config = load_config()
    files = list_game_files(config["dolphin_tool"], config["game_file"])

    OUTPUT_FILE.parent.mkdir(exist_ok=True)
    OUTPUT_FILE.write_text("\n".join(files) + "\n", encoding="utf-8")

    by_folder = Counter(f.split("/")[0] if "/" in f else "(root)" for f in files)
    by_type = Counter(Path(f).suffix.lower() or "(none)" for f in files)

    print(f"{len(files)} files in the game. Full list saved to {OUTPUT_FILE.relative_to(PROJECT_DIR)}\n")
    print("Files per top-level folder:")
    for folder, count in by_folder.most_common():
        print(f"  {folder:<24} {count:>6}")
    print("\nMost common file types:")
    for ext, count in by_type.most_common(15):
        print(f"  {ext:<24} {count:>6}")


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):   # --help prints the header at the top of this file
        print(__doc__)
        sys.exit()
    main()
