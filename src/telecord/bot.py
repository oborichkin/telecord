"""Core bot logic that coordinates Discord and Telegram."""

import argparse
import asyncio
import logging

from telecord import __version__
from telecord.config import settings
from telecord.discord.client import DiscordClient
from telecord.telegram.client import TelegramClient

logger = logging.getLogger(__name__)


def setup_logging(debug: bool = False) -> None:
    """Configure basic logging for the application."""
    level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-8s | %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


async def run() -> None:
    """Run the telecord bot."""
    logger.info("Starting Telecord v%s", __version__)
    logger.info("Discord guild ID: %s", settings.discord_guild_id)
    logger.info("Telegram chat ID: %s", settings.telegram_chat_id)
    logger.info("Min same game threshold: %d", settings.min_same_game_threshold)
    logger.debug("Min stream duration: %d seconds", settings.min_stream_duration_seconds)
    logger.debug("Stream restart grace period: %d seconds", settings.stream_restart_grace_period_seconds)

    telegram_client = TelegramClient()
    discord_client = DiscordClient(telegram_client)
    await discord_client.start(settings.discord_token)


def run_sync(debug: bool = False) -> None:
    """Synchronous entry point."""
    setup_logging(debug=debug)
    asyncio.run(run())


def main() -> None:
    """CLI entry point with argument parsing."""
    parser = argparse.ArgumentParser(description="Telecord - Discord activity to Telegram notifier")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args()

    run_sync(debug=args.debug)
