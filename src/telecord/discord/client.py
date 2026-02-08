"""Discord client for monitoring voice states and activities."""

import logging

import discord

from telecord.config import settings

logger = logging.getLogger(__name__)


class DiscordClient(discord.Client):
    """Discord client that monitors voice states for streaming and game activity."""

    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.guilds = True
        intents.voice_states = True
        intents.presences = True
        super().__init__(intents=intents)
        self._guild_id = settings.discord_guild_id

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

    async def _handle_stream_start(self, member: discord.Member, voice_state: discord.VoiceState) -> None:
        """Handle when a user starts streaming."""
        channel = voice_state.channel.name if voice_state.channel else "Unknown"
        game = member.activity.name if member.activity and member.activity.type == discord.ActivityType.playing else None

        if game:
            logger.info("[STREAM] %s started streaming %s in #%s", member.display_name, game, channel)
        else:
            logger.info("[STREAM] %s started streaming in #%s", member.display_name, channel)

    async def _handle_game_start(self, member: discord.Member, game: str) -> None:
        """Handle when a user starts playing a game."""
        logger.info("[GAME START] %s started playing %s", member.display_name, game)

    async def _handle_game_stop(self, member: discord.Member, game: str) -> None:
        """Handle when a user stops playing a game."""
        logger.info("[GAME STOP] %s stopped playing %s", member.display_name, game)
