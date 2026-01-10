"""Main CLI entry point."""

import click

from yt import commands
from yt.rules import rules


@click.group()
@click.version_option()
def main():
    """🎬 YouTube Playlist Manager - Manage your YouTube playlists."""
    pass


# Register commands
for cmd in [
    commands.playlists, commands.stats, commands.cleanup, commands.add,
    commands.analyze, commands.prune, commands.organize, commands.rename, commands.merge,
    rules,
]:
    main.add_command(cmd)


if __name__ == "__main__":
    main()
