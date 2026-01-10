"""Main CLI entry point."""

import click

from yt.youtube import playlists, stats, cleanup, add, analyze, prune, organize
from yt.rules import rules


@click.group()
@click.version_option()
def main():
    """🎬 YouTube Playlist Manager - Manage your YouTube playlists."""
    pass


# YouTube commands
main.add_command(playlists)
main.add_command(stats)
main.add_command(cleanup)
main.add_command(add)
main.add_command(analyze)
main.add_command(prune)
main.add_command(organize)

# Rules management
main.add_command(rules)


if __name__ == "__main__":
    main()
