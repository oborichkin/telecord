"""Telegram client for sending notifications."""

import logging

from telegram import Bot
from telegram.constants import ParseMode
from telegram.error import TelegramError

from telecord.config import settings

logger = logging.getLogger(__name__)


class TelegramClient:
    """Telegram client for sending notifications to a group chat."""

    def __init__(self) -> None:
        self.bot = Bot(token=settings.telegram_token)
        self.chat_id = settings.telegram_chat_id
        self.topic_id = settings.telegram_topic_id

    async def send_message(self, message: str) -> None:
        """Send a message to the configured Telegram chat."""
        try:
            await self.bot.send_message(
                chat_id=self.chat_id,
                message_thread_id=self.topic_id,
                text=message,
                parse_mode=ParseMode.HTML,
            )
            logger.debug("Message sent to Telegram")
        except TelegramError as e:
            logger.error("Failed to send Telegram message: %s", e)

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
