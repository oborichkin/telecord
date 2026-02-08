"""Telegram client for sending notifications and handling commands."""

import logging
from typing import TYPE_CHECKING

from telegram import BotCommand, Update
from telegram.constants import ParseMode
from telegram.error import TelegramError
from telegram.ext import Application, CommandHandler, ContextTypes

from telecord.config import settings

if TYPE_CHECKING:
    from telecord.discord.client import DiscordClient

logger = logging.getLogger(__name__)


class TelegramClient:
    """Telegram client for sending notifications and handling commands."""

    def __init__(self) -> None:
        self._discord: "DiscordClient | None" = None
        self.chat_id = settings.telegram_chat_id
        self.topic_id = settings.telegram_topic_id
        self._application: Application | None = None

    def set_discord_client(self, discord_client: "DiscordClient") -> None:
        """Set the Discord client for status queries."""
        self._discord = discord_client

    async def get_application(self) -> Application:
        """Get or create the Telegram application."""
        if self._application is None:
            self._application = Application.builder().token(settings.telegram_token).build()
            self._application.add_handler(CommandHandler("status", self._status_command))
            await self._register_commands()
        return self._application

    async def _register_commands(self) -> None:
        """Register bot commands with Telegram."""
        commands = [
            BotCommand("status", "Show current Discord server status"),
        ]
        try:
            await self._application.bot.set_my_commands(commands)
            logger.info("Registered %d commands with Telegram", len(commands))
        except TelegramError as e:
            logger.error("Failed to register commands: %s", e)

    async def send_message(self, message: str) -> None:
        """Send a message to the configured Telegram chat."""
        if self._application is None:
            return

        try:
            await self._application.bot.send_message(
                chat_id=self.chat_id,
                message_thread_id=self.topic_id,
                text=message,
                parse_mode=ParseMode.HTML,
            )
            logger.debug("Message sent to Telegram")
        except TelegramError as e:
            logger.error("Failed to send Telegram message: %s", e)

    async def _status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle the /status command."""
        if self._discord is None:
            await update.effective_message.reply_text("Discord client not initialized.")
            return

        status = self._discord.get_status()

        lines = ["📊 <b>Discord Server Status</b>"]

        if status.streams:
            lines.append(f"\n🔴 <b>Active Streams ({len(status.streams)})</b>:")
            for stream in status.streams:
                if stream.game:
                    lines.append(f"  • {stream.username} streaming <b>{stream.game}</b> in #{stream.channel}")
                else:
                    lines.append(f"  • {stream.username} streaming in #{stream.channel}")
        else:
            lines.append("\n🔴 <b>No active streams</b>")

        if status.games:
            lines.append(f"\n🎮 <b>Games Being Played ({len(status.games)})</b>:")
            for game_info in sorted(status.games, key=lambda g: g.game.lower()):
                players_str = ", ".join(game_info.players)
                lines.append(f"  • <b>{game_info.game}</b>: {players_str}")
        else:
            lines.append("\n🎮 <b>No games being played</b>")

        message = "\n".join(lines)

        try:
            await update.effective_message.reply_text(message, parse_mode=ParseMode.HTML)
        except TelegramError as e:
            logger.error("Failed to send status message: %s", e)

    async def notify_stream_start(self, username: str, game: str | None = None) -> None:
        """Notify that a user has started streaming on Discord."""
        if game:
            message = f"🔴 <b>{username}</b> started streaming <b>{game}</b>!"
        else:
            message = f"🔴 <b>{username}</b> started streaming on Discord!"
        await self.send_message(message)

    async def notify_same_game(self, game: str, usernames: list[str]) -> None:
        """Notify that multiple users are playing the same game."""
        users_list = "\n".join(f"  • {user}" for user in usernames)
        message = f"🎮 <b>{len(usernames)} users</b> playing <b>{game}</b>:\n{users_list}"
        await self.send_message(message)
