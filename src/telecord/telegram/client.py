"""Telegram client for sending notifications and handling commands."""

import logging
from typing import TYPE_CHECKING
from xml.sax.saxutils import escape

from telegram import BotCommand, Update
from telegram.constants import ParseMode
from telegram.error import TelegramError
from telegram.ext import Application, CommandHandler, ContextTypes

from telecord.config import settings

if TYPE_CHECKING:
    from telecord.discord.client import DiscordClient

logger = logging.getLogger(__name__)


def _escape_html(text: str) -> str:
    """Escape HTML special characters to prevent injection attacks.

    Args:
        text: The text to escape

    Returns:
        The escaped text safe for use in HTML-formatted messages
    """
    # escape() handles &, <, > by default
    return escape(text)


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
                disable_web_page_preview=True,
            )
            logger.debug("Message sent to Telegram")
        except TelegramError as e:
            logger.error("Failed to send Telegram message: %s", e)

    async def _status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle the /status command."""
        # Only respond in the configured chat
        if update.effective_chat.id != self.chat_id:
            logger.debug("Ignored /status command from unauthorized chat %s", update.effective_chat.id)
            return

        if self._discord is None:
            await update.effective_message.reply_text("Discord client not initialized.")
            return

        status = self._discord.get_status()

        lines = ["📊 <b>Discord Server Status</b>"]

        if status.streams:
            lines.append(f"\n🔴 <b>Active Streams ({len(status.streams)})</b>:")
            for stream in status.streams:
                safe_username = _escape_html(stream.username)
                safe_channel = _escape_html(stream.channel)
                if stream.game:
                    safe_game = _escape_html(stream.game)
                    lines.append(f"  • {safe_username} streaming <b>{safe_game}</b> in #{safe_channel}")
                else:
                    lines.append(f"  • {safe_username} streaming in #{safe_channel}")
        else:
            lines.append("\n🔴 <b>No active streams</b>")

        if status.games:
            lines.append(f"\n🎮 <b>Games Being Played ({len(status.games)})</b>:")
            for game_info in sorted(status.games, key=lambda g: g.game.lower()):
                safe_game = _escape_html(game_info.game)
                safe_players = ", ".join(_escape_html(p) for p in game_info.players)
                lines.append(f"  • <b>{safe_game}</b>: {safe_players}")
        else:
            lines.append("\n🎮 <b>No games being played</b>")

        message = "\n".join(lines)

        try:
            await update.effective_message.reply_text(message, parse_mode=ParseMode.HTML)
        except TelegramError as e:
            logger.error("Failed to send status message: %s", e)

    async def notify_stream_start(
        self,
        username: str,
        game: str | None = None,
        channel: str = "Unknown",
        channel_id: int | None = None,
    ) -> None:
        """Notify that a user has started streaming on Discord.

        Args:
            username: The display name of the user who started streaming.
            game: The game being played (if detected).
            channel: The Discord channel name where the stream is happening.
            channel_id: The Discord channel ID for deep linking (optional).
        """
        templates = settings.notification_templates
        safe_username = _escape_html(username)
        safe_channel = _escape_html(channel)

        # Build the link HTML if we have channel_id
        deep_link = ""
        if channel_id:
            url = f"https://discord.com/channels/{settings.discord_guild_id}/{channel_id}"
            safe_text = _escape_html(templates.deep_link_text)
            deep_link = f'<a href="{url}">{safe_text}</a>'

        if game:
            safe_game = _escape_html(game)
            message = templates.stream_with_game.format(
                username=safe_username, game=safe_game, channel=safe_channel, deep_link=deep_link
            )
        else:
            message = templates.stream_without_game.format(
                username=safe_username, channel=safe_channel, deep_link=deep_link
            )

        await self.send_message(message)

    async def notify_same_game(
        self, game: str, usernames: list[str], channel_id: int | None = None
    ) -> None:
        """Notify that multiple users are playing the same game.

        Args:
            game: The name of the game being played.
            usernames: List of usernames playing the game.
            channel_id: The Discord voice channel ID where all players are (optional).
        """
        templates = settings.notification_templates
        safe_game = _escape_html(game)

        # Build the link if all players are in the same voice channel
        deep_link = ""
        if channel_id:
            url = f"https://discord.com/channels/{settings.discord_guild_id}/{channel_id}"
            safe_text = _escape_html(templates.deep_link_text)
            deep_link = f'\n<a href="{url}">{safe_text}</a>'

        header = templates.same_game_header.format(
            count=len(usernames), game=safe_game, deep_link=deep_link
        )
        safe_users = "\n".join(
            templates.same_game_user_format.format(username=_escape_html(user))
            for user in usernames
        )
        message = f"{header}\n{safe_users}"
        await self.send_message(message)
