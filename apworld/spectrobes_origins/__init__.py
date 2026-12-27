"""Archipelago world for Spectrobes: Origins (Wii). See docs/archipelago/archipelago-world.md in the randomizer's project."""
from worlds.LauncherComponents import Component, SuffixIdentifier, Type, components, launch

from .build_game import ENDING
from .world import SpectrobesOriginsWorld


def launch_client(*args):
    """The Launcher's button (and archipelago:// links): the client in its own window. With an .apspectrobes file
    it builds and starts the game too."""
    from .client import NAME, launch as start
    launch(start, name=NAME, args=args)


components.append(Component("Spectrobes: Origins Client", func=launch_client, component_type=Type.CLIENT,
                            game_name="Spectrobes Origins", supports_uri=True,
                            file_identifier=SuffixIdentifier(ENDING)))
