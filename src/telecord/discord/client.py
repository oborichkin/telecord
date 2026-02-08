"""Discord client for monitoring voice states and activities."""

import asyncio
import logging
import time
from collections import defaultdict
from typing import TYPE_CHECKING

import discord

from telecord.config import settings

if TYPE_CHECKING:
    from telecord.telegram.client import TelegramClient

logger = logging.getLogger(__name__)

# Key: (member_id, game) -> notification_time
_notified_streams: dict[tuple[int, str], float] = defaultdict(lambda: 0)

# Key: member_id -> (task, game, start_time)
_pending_stream_notifications: dict[int, tuple[asyncio.Task, str | None, float]] = {}


class DiscordClient(discord.Client):
    """Discord client that monitors voice states for streaming and game activity."""

    def __init__(self, telegram_client: "TelegramClient") -> None:
        intents = discord.Intents.default()
        intents.guilds = True
        intents.voice_states = True
        intents.presences = True
        super().__init__(intents=intents)
        self._guild_id = settings.discord_guild_id
        self._telegram = telegram_client

    async def setup_hook(self) -> None:
        """Called when the client is setting up."""
        logger.info("Logged in as %s (ID: %s)", self.user, self.user.id)

    async def on_ready(self) -> None:
        """Called when the client is ready."""
        logger.info("Connected to Discord (cached %d guild(s))", len(self.guilds))

        guild = self.get_guild(self._guild_id)
        if guild:
            logger.info("Found guild: %s (ID: %s) - %d members", guild.name, guild.id, guild.member_count)
        else:
            logger.warning("Could not find guild with ID %s", self._guild_id)
            if self.guilds:
                logger.info("Available guilds:")
                for g in self.guilds:
                    logger.info("  - %s (ID: %s)", g.name, g.id)
            else:
                logger.info("Bot has not been invited to any servers")

        logger.info("Listening for events...")

    async def on_presence_update(self, before: discord.Member, after: discord.Member) -> None:
        """Called when a member's presence changes (including activity/game)."""
        # Only process events from our target guild
        if after.guild and after.guild.id != self._guild_id:
            return

        before_activity = before.activity
        after_activity = after.activity

        # Get activity names (only for type 0 = Game)
        before_game = before_activity.name if before_activity and before_activity.type == discord.ActivityType.playing else None
        after_game = after_activity.name if after_activity and after_activity.type == discord.ActivityType.playing else None

        if before_game != after_game:
            if after_game:
                await self._handle_game_start(after, after_game)
            elif before_game:
                await self._handle_game_stop(before, before_game)

    async def on_voice_state_update(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ) -> None:
        """Called when a member's voice state changes."""
        # Only process events from our target guild
        if member.guild.id != self._guild_id:
            return

        # Check if user started streaming
        if not before.self_stream and after.self_stream:
            await self._handle_stream_start(member, after)

        # Check if user stopped streaming
        if before.self_stream and not after.self_stream:
            await self._handle_stream_stop(member)

    async def _handle_stream_start(self, member: discord.Member, voice_state: discord.VoiceState) -> None:
        """Handle when a user starts streaming."""
        channel = voice_state.channel.name if voice_state.channel else "Unknown"
        game = member.activity.name if member.activity and member.activity.type == discord.ActivityType.playing else None
        game_key = game or "no-game"

        # Check if we recently notified about this user+game combination
        key = (member.id, game_key)
        last_notified = _notified_streams.get(key, 0)
        grace_period = settings.stream_restart_grace_period_seconds

        if time.time() - last_notified < grace_period:
            logger.debug(
                "[STREAM] Skipping notification for %s streaming %s (within grace period)",
                member.display_name,
                game or "(no game)",
            )
            return

        # Cancel any existing pending notification for this user
        if member.id in _pending_stream_notifications:
            existing_task, existing_game, _ = _pending_stream_notifications[member.id]
            if not existing_task.done():
                existing_task.cancel()
                logger.debug("[STREAM] Cancelled pending notification for %s", member.display_name)

        # Schedule notification after min_stream_duration
        delay = settings.min_stream_duration_seconds
        logger.info(
            "[STREAM] %s started streaming %s in #%s (notification in %ds)",
            member.display_name,
            game or "(no game)",
            channel,
            delay,
        )

        task = asyncio.create_task(self._delayed_stream_notification(member, game, channel))
        _pending_stream_notifications[member.id] = (task, game, time.time())

    async def _handle_stream_stop(self, member: discord.Member) -> None:
        """Handle when a user stops streaming."""
        # Cancel pending notification if exists
        if member.id in _pending_stream_notifications:
            task, game, _ = _pending_stream_notifications[member.id]
            if not task.done():
                task.cancel()
                logger.debug(
                    "[STREAM] Cancelled notification for %s (stream stopped before duration)",
                    member.display_name,
                )
            del _pending_stream_notifications[member.id]

    async def _delayed_stream_notification(self, member: discord.Member, game: str | None, channel: str) -> None:
        """Send notification after stream has been running for the configured duration."""
        try:
            await asyncio.sleep(settings.min_stream_duration_seconds)

            # Double-check the user is still streaming
            voice_state = member.voice if hasattr(member, "voice") else None
            if not voice_state or not voice_state.self_stream:
                logger.debug("[STREAM] %s stopped streaming before notification", member.display_name)
                del _pending_stream_notifications[member.id]
                return

            game_key = game or "no-game"
            _notified_streams[(member.id, game_key)] = time.time()

            if game:
                logger.info("[STREAM NOTIFICATION] %s is streaming %s in #%s", member.display_name, game, channel)
            else:
                logger.info("[STREAM NOTIFICATION] %s is streaming in #%s", member.display_name, channel)

            # Send to Telegram
            await self._telegram.notify_stream_start(member.display_name, game)

        except asyncio.CancelledError:
            # Task was cancelled (user stopped streaming)
            pass
        finally:
            if member.id in _pending_stream_notifications:
                del _pending_stream_notifications[member.id]

    async def _handle_game_start(self, member: discord.Member, game: str) -> None:
        """Handle when a user starts playing a game."""
        logger.info("[GAME START] %s started playing %s", member.display_name, game)

    async def _handle_game_stop(self, member: discord.Member, game: str) -> None:
        """Handle when a user stops playing a game."""
        logger.info("[GAME STOP] %s stopped playing %s", member.display_name, game)
