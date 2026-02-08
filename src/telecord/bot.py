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
    # Suppress httpx logging (telegram API requests)
    logging.getLogger("httpx").setLevel(logging.WARNING)


async def run() -> None:
    """Run the telecord bot."""
    logger.info("Starting Telecord v%s", __version__)
    logger.info("Discord guild ID: %s", settings.discord_guild_id)
    logger.info("Telegram chat ID: %s", settings.telegram_chat_id)
    logger.info("Min same game threshold: %d", settings.min_same_game_threshold)
    logger.debug("Min stream duration: %d seconds", settings.min_stream_duration_seconds)
    logger.debug("Stream restart grace period: %d seconds", settings.stream_restart_grace_period_seconds)

    # Create clients
    discord_client = DiscordClient()
    telegram_client = TelegramClient()

    # Wire them together (no circular dependency)
    discord_client.set_telegram_client(telegram_client)
    telegram_client.set_discord_client(discord_client)

    # Start Discord in background
    discord_task = asyncio.create_task(discord_client.start(settings.discord_token))

    # Run Telegram bot (this blocks until interrupted)
    telegram_app = await telegram_client.get_application()
    await telegram_app.initialize()

    try:
        await telegram_app.start()
        await telegram_app.updater.start_polling()
        # Keep running until Discord stops
        await discord_task
    finally:
        await telegram_app.updater.stop()
        await telegram_app.stop()
        await telegram_app.shutdown()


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
