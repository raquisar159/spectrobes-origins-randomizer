"""How far a build is (library: the build's files report to it, window.py shows it).

What it does:
  A build is cut into STAGES. randomize.build() names the one that starts; a slow loop inside it goes through part(), so the bar
  also moves within a stage. Without a listener (command line, tests) nothing happens.

How to use:
  from randomizer import progress
  progress.stage("models")                    a stage starts
  for x in progress.part(0, 0.6, things): ... a loop that is the first 60% of the stage's work
  with progress.told(listener): ...           listener(share of the build done, 0 to 1, what it does now) is called, in the same thread

Notes:
  The shares come from the first build after the program starts (about 20 s). Later ones take about 2 s: the pictures are kept.
"""
import contextlib

# name: (where it starts, what the window says)
STAGES = {
    "shuffle": (0.00, "Shuffling the game"),
    "items": (0.03, "Placing the items"),
    "models": (0.06, "Making the item models"),
    "pictures": (0.43, "Drawing the item pictures"),
    "menu": (0.90, "Drawing the menu"),
    "colours": (0.92, "Colouring the Spectrobes"),       # only with shiny_colours: about 5 s, for all of them
    "files": (0.96, "Writing the files"),
}
END = 1.0
_listener, _now = None, "shuffle"


@contextlib.contextmanager
def told(listener):
    """Tell this listener about the build inside the with block."""
    global _listener
    _listener = listener
    try:
        yield
    finally:
        _listener = None


def stage(name):
    global _now
    _now = name
    _tell(0)


def part(begin, end, things):
    """The same things, one by one. Each finished one moves the bar on, over this part of the stage (0 to 1)."""
    things = list(things)
    for n, thing in enumerate(things, 1):
        yield thing
        _tell(begin + (end - begin) * n / len(things))


def _tell(share):
    if _listener:
        start, text = STAGES[_now]
        stop = min((s for s, _ in STAGES.values() if s > start), default=END)
        _listener(start + (stop - start) * share, text)
