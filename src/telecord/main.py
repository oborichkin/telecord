"""Main entry point for the telecord bot."""

from telecord.bot import run_sync


def main() -> None:
    """Run the bot."""
    run_sync()


def run() -> None:
    """Run the bot (for console script entry point)."""
    run_sync()


if __name__ == "__main__":
    main()
