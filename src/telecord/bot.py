"""Core bot logic that coordinates Discord and Telegram."""

import asyncio
import logging

from telecord import __version__
from telecord.config import settings
from telecord.discord.client import DiscordClient

logger = logging.getLogger(__name__)


def setup_logging() -> None:
    """Configure basic logging for the application."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


async def run() -> None:
    """Run the telecord bot."""
    logger.info("Starting Telecord v%s", __version__)
    logger.info("Discord guild ID: %s", settings.discord_guild_id)
    logger.info("Telegram chat ID: %s", settings.telegram_chat_id)
    logger.info("Min same game threshold: %d", settings.min_same_game_threshold)

    client = DiscordClient()
    await client.start(settings.discord_token)


def run_sync() -> None:
    """Synchronous entry point."""
    setup_logging()
    asyncio.run(run())
