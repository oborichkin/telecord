"""Discord client for monitoring voice states and activities."""

import asyncio
import logging
import time
from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

import discord

from telecord.config import settings

if TYPE_CHECKING:
    from telecord.telegram.client import TelegramClient

logger = logging.getLogger(__name__)

# Stream notification tracking
# Key: (member_id, game) -> notification_time
_notified_streams: dict[tuple[int, str], float] = defaultdict(lambda: 0)

# Key: member_id -> (task, game, start_time)
_pending_stream_notifications: dict[int, tuple[asyncio.Task, str | None, float]] = {}

# Game notification tracking
# Key: game -> dict of member_id -> voice_channel_id
# Tracks which voice channel each player is in (None if not in voice)
_current_players_by_game: dict[str, dict[int, int | None]] = defaultdict(dict)

# Key: game -> (task, start_time)
_pending_game_notifications: dict[str, tuple[asyncio.Task, float]] = {}

# Key: game -> notification_time
_notified_games: dict[str, float] = {}

# Key: game -> time when last player stopped (became idle)
_game_last_idle: dict[str, float] = {}

# Active streams tracking: member_id -> (username, game, channel_name)
_active_streams: dict[int, tuple[str, str | None, str]] = {}


@dataclass
class StreamInfo:
    """Information about an active stream."""

    username: str
    game: str | None
    channel: str


@dataclass
class GameInfo:
    """Information about a game being played."""

    game: str
    players: list[str]


@dataclass
class ServerStatus:
    """Current status of the Discord server."""

    streams: list[StreamInfo]
    games: list[GameInfo]


class DiscordClient(discord.Client):
    """Discord client that monitors voice states for streaming and game activity."""

    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.guilds = True
        intents.voice_states = True
        intents.presences = True
        super().__init__(intents=intents)
        self._guild_id = settings.discord_guild_id
        self._telegram: "TelegramClient | None" = None

    def set_telegram_client(self, telegram_client: "TelegramClient") -> None:
        """Set the Telegram client for sending notifications."""
        self._telegram = telegram_client

    def get_status(self) -> ServerStatus:
        """Get current server status including active streams and games."""
        streams = []
        for member_id, (username, game, channel) in _active_streams.items():
            streams.append(StreamInfo(username=username, game=game, channel=channel))

        games = []
        for game, player_channels in _current_players_by_game.items():
            players = []
            guild = self.get_guild(self._guild_id)
            if guild:
                for member_id in player_channels:
                    member = guild.get_member(member_id)
                    if member:
                        players.append(member.display_name)
            if players:
                games.append(GameInfo(game=game, players=sorted(players)))

        return ServerStatus(streams=streams, games=games)

    async def setup_hook(self) -> None:
        """Called when the client is setting up."""
        logger.info("Logged in as %s (ID: %s)", self.user, self.user.id)

    async def on_ready(self) -> None:
        """Called when the client is ready."""
        logger.info("Connected to Discord (cached %d guild(s))", len(self.guilds))

        # Enforce single-guild operation: leave any guilds that don't match our configured guild
        await self._enforce_single_guild()

        guild = self.get_guild(self._guild_id)
        if guild:
            logger.info("Found guild: %s (ID: %s) - %d members", guild.name, guild.id, guild.member_count)
            await self._initialize_state(guild)
        else:
            logger.error("Could not find guild with ID %s", self._guild_id)
            logger.error("Bot is not in the configured Discord server. Terminating.")
            await self.close()

        logger.info("Listening for events...")

    async def on_guild_join(self, guild: discord.Guild) -> None:
        """Called when the bot joins a new guild. Enforce single-guild policy."""
        if guild.id != self._guild_id:
            logger.warning("Bot was added to unauthorized guild '%s' (ID: %s). Leaving.", guild.name, guild.id)
            await guild.leave()

    async def _enforce_single_guild(self) -> None:
        """Ensure the bot is only in the configured guild. Leave any others."""
        for guild in self.guilds:
            if guild.id != self._guild_id:
                logger.warning("Leaving unauthorized guild '%s' (ID: %s)", guild.name, guild.id)
                await guild.leave()

    async def _initialize_state(self, guild: discord.Guild) -> None:
        """Initialize tracking with current state of the server."""
        logger.info("Initializing state from current server data...")

        stream_count = 0
        game_count = 0

        for member in guild.members:
            # Check for active streams
            if member.voice and member.voice.self_stream:
                channel = member.voice.channel.name if member.voice.channel else "Unknown"
                game = member.activity.name if member.activity and member.activity.type == discord.ActivityType.playing else None
                _active_streams[member.id] = (member.display_name, game, channel)
                stream_count += 1
                logger.debug("Initialized active stream: %s streaming %s in #%s", member.display_name, game or "(no game)", channel)

            # Check for games being played
            if member.activity and member.activity.type == discord.ActivityType.playing:
                game = member.activity.name
                voice_channel_id = member.voice.channel.id if member.voice and member.voice.channel else None
                _current_players_by_game[game][member.id] = voice_channel_id
                game_count += 1
                logger.debug("Initialized game activity: %s playing %s (voice: %s)", member.display_name, game, voice_channel_id or "none")

        logger.info("State initialized: %d active streams, %d games being played", stream_count, game_count)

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

        # Track active stream
        _active_streams[member.id] = (member.display_name, game, channel)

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
        # Remove from active streams tracking
        if member.id in _active_streams:
            del _active_streams[member.id]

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
            if self._telegram:
                channel_id = voice_state.channel.id if voice_state and voice_state.channel else None
                await self._telegram.notify_stream_start(member.display_name, game, channel, channel_id)

        except asyncio.CancelledError:
            # Task was cancelled (user stopped streaming)
            pass
        finally:
            if member.id in _pending_stream_notifications:
                del _pending_stream_notifications[member.id]

    async def _handle_game_start(self, member: discord.Member, game: str) -> None:
        """Handle when a user starts playing a game."""
        voice_channel_id = member.voice.channel.id if member.voice and member.voice.channel else None
        logger.debug("[GAME START] %s started playing %s (voice: %s)", member.display_name, game, voice_channel_id or "none")

        # Add player to game tracking with voice channel
        _current_players_by_game[game][member.id] = voice_channel_id
        player_count = len(_current_players_by_game[game])
        threshold = settings.min_same_game_threshold

        logger.debug("[GAME] %s now has %d players (threshold: %d)", game, player_count, threshold)

        # Check if we reached the threshold
        if player_count == threshold:
            # Check grace period - only apply if game has been continuously played since last notification
            last_notified = _notified_games.get(game, 0)
            last_idle = _game_last_idle.get(game, 0)
            grace_period = settings.stream_restart_grace_period_seconds

            # Skip if: recently notified AND game hasn't been idle since then (continuous play)
            if time.time() - last_notified < grace_period and last_idle < last_notified:
                logger.debug(
                    "[GAME] Skipping notification for %s (continuous play since last notification, %d players)",
                    game,
                    player_count,
                )
                return

            # Only schedule if there isn't already a pending notification
            if game in _pending_game_notifications:
                logger.debug("[GAME] Notification already scheduled for %s", game)
                return

            # Schedule notification
            delay = settings.min_stream_duration_seconds
            logger.info(
                "[GAME] %s reached %d players (notification in %ds)",
                game,
                player_count,
                delay,
            )

            task = asyncio.create_task(self._delayed_game_notification(game))
            _pending_game_notifications[game] = (task, time.time())

    async def _handle_game_stop(self, member: discord.Member, game: str) -> None:
        """Handle when a user stops playing a game."""
        logger.debug("[GAME STOP] %s stopped playing %s", member.display_name, game)

        # Remove player from game tracking
        if game in _current_players_by_game:
            _current_players_by_game[game].pop(member.id, None)
            player_count = len(_current_players_by_game[game])

            # If count dropped below threshold, cancel pending notification
            threshold = settings.min_same_game_threshold
            if player_count < threshold and game in _pending_game_notifications:
                task, _ = _pending_game_notifications[game]
                if not task.done():
                    task.cancel()
                    logger.debug(
                        "[GAME] Cancelled notification for %s (dropped to %d players)",
                        game,
                        player_count,
                    )
                del _pending_game_notifications[game]

            # Mark game as idle when last player stops
            if not _current_players_by_game[game]:
                del _current_players_by_game[game]
                _game_last_idle[game] = time.time()
                logger.debug("[GAME] %s is now idle (no more players)", game)

    async def _delayed_game_notification(self, game: str) -> None:
        """Send notification after game has had threshold players for the configured duration."""
        try:
            await asyncio.sleep(settings.min_stream_duration_seconds)

            # Double-check we still have enough players
            if game not in _current_players_by_game:
                logger.debug("[GAME] %s no longer has any players", game)
                return

            player_channels = _current_players_by_game[game]
            player_count = len(player_channels)

            if player_count < settings.min_same_game_threshold:
                logger.debug(
                    "[GAME] %s dropped to %d players before notification",
                    game,
                    player_count,
                )
                return

            # Mark as notified
            _notified_games[game] = time.time()

            # Get member names and check if all players are in the same voice channel
            members = []
            voice_channel_ids = set()
            guild = self.get_guild(self._guild_id)
            if guild:
                for member_id, channel_id in player_channels.items():
                    member = guild.get_member(member_id)
                    if member:
                        members.append(member.display_name)
                    if channel_id:
                        voice_channel_ids.add(channel_id)

            # Determine the common voice channel (if all players are in the same one)
            common_channel_id = None
            if len(voice_channel_ids) == 1:
                common_channel_id = voice_channel_ids.pop()
                logger.debug("[GAME] All %d players are in voice channel %s", player_count, common_channel_id)
            elif voice_channel_ids:
                logger.debug("[GAME] Players are in %d different voice channels, no link will be included", len(voice_channel_ids))

            logger.info(
                "[GAME NOTIFICATION] %d users playing %s: %s",
                player_count,
                game,
                ", ".join(members),
            )

            # Send to Telegram
            if self._telegram:
                await self._telegram.notify_same_game(game, members, common_channel_id)

        except asyncio.CancelledError:
            # Task was cancelled (player count dropped below threshold)
            pass
        finally:
            if game in _pending_game_notifications:
                del _pending_game_notifications[game]
