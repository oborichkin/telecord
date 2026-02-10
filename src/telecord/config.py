"""Configuration management using environment variables and optional YAML config."""

import logging
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class NotificationTemplates(BaseModel):
    """Templates for notification messages.

    Templates use Python str.format() syntax with the following placeholders:
    - {username}: The streamer's display name
    - {game}: The game being played (if any)
    - {channel}: The Discord channel name where the stream is happening
    - {count}: Number of users playing the same game
    - {deep_link}: Clickable HTML link to open the stream in Discord (only for stream notifications)
    """

    # Template for stream notifications when a game is being streamed
    # Placeholders: {username}, {game}, {channel}, {deep_link}
    stream_with_game: str = (
        '🔴 <b>{username}</b> started streaming <b>{game}</b> in #{channel}!\n{deep_link}'
    )

    # Template for stream notifications when no game is detected
    # Placeholders: {username}, {channel}, {deep_link}
    stream_without_game: str = '🔴 <b>{username}</b> started streaming in #{channel}!\n{deep_link}'

    # Template for "same game" notifications (multiple users playing the same game)
    # Placeholders: {count}, {game}, {deep_link}
    # {deep_link} is only included if all players are in the same voice channel
    same_game_header: str = '🎮 <b>{count} users</b> playing <b>{game}</b>:{deep_link}'

    # Template for each username in the same game notification (per user)
    # Placeholders: {username}
    same_game_user_format: str = '  • {username}'

    # Text for the clickable deep link (used as {deep_link} placeholder in stream templates)
    # This is wrapped in an HTML <a> tag automatically
    deep_link_text: str = 'Open in Discord'


def _load_yaml_config(config_path: str | Path = "config.yaml") -> dict:
    """Load configuration from config.yaml if it exists.

    Args:
        config_path: Path to the config.yaml file.

    Returns:
        Dictionary with configuration values from config.yaml, or empty dict if file doesn't exist.
    """
    path = Path(config_path)
    if not path.exists():
        return {}

    try:
        with path.open("r", encoding="utf-8") as f:
            config = yaml.safe_load(f) or {}
            logger.info("Loaded configuration from %s", path)
            return config
    except Exception as e:
        logger.warning("Failed to load %s: %s. Using defaults.", path, e)
        return {}


def _get_templates_from_config(config: dict) -> dict:
    """Extract notification templates from YAML config.

    Args:
        config: The loaded YAML configuration dictionary.

    Returns:
        Dictionary with template values or empty dict if not specified.
    """
    templates_section = config.get("notification_templates")
    if isinstance(templates_section, dict):
        return templates_section
    return {}


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Path to config.yaml file (optional, for loading notification templates)
    config_yaml_path: str = Field(default="config.yaml", exclude=True)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Discord Bot Token (from Discord Developer Portal)
    discord_token: str

    # Telegram Bot Token (from @BotFather)
    telegram_token: str

    # Telegram Chat ID to send notifications to
    telegram_chat_id: int

    # Optional: Telegram topic ID to send notifications to (for group chats with topics)
    telegram_topic_id: int | None = None

    # Discord Guild (Server) ID to monitor
    discord_guild_id: int

    # Minimum number of users playing the same game to trigger notification
    min_same_game_threshold: int = 2

    # Minimum duration (in seconds) a stream must run before notifying
    min_stream_duration_seconds: int = 60

    # Grace period (in seconds) to avoid re-notifying about the same stream/game
    stream_restart_grace_period_seconds: int = 300

    # Notification templates (loaded from config.yaml or use defaults)
    notification_templates: NotificationTemplates = Field(default_factory=NotificationTemplates)

    @model_validator(mode="after")
    def load_templates(self) -> "Settings":
        """Load notification templates from config.yaml if provided."""
        # If already a NotificationTemplates instance with custom values, skip loading
        # This allows programmatic override
        if hasattr(self, "config_yaml_path"):
            config_yaml = self.config_yaml_path
        else:
            config_yaml = "config.yaml"

        yaml_config = _load_yaml_config(config_yaml)
        templates_config = _get_templates_from_config(yaml_config)

        # Only load from YAML if there are templates in it
        # Otherwise keep the default or already-set templates
        if templates_config and self.notification_templates == NotificationTemplates():
            self.notification_templates = NotificationTemplates(**templates_config)

        return self

    @classmethod
    def load(
        cls,
        env_file: str | None = ".env",
        config_yaml: str = "config.yaml",
        **kwargs: Any,
    ) -> "Settings":
        """Load Settings with custom configuration file paths.

        Args:
            env_file: Path to the .env file. Pass None to disable loading from .env.
            config_yaml: Path to the config.yaml file for notification templates.
            **kwargs: Additional arguments to pass to Settings constructor.

        Returns:
            A Settings instance with configuration loaded from the specified files.
        """
        # Set the config_yaml_path
        kwargs["config_yaml_path"] = config_yaml

        # Temporarily override model_config for env_file setting
        original_config = cls.model_config
        if env_file is None:
            cls.model_config = SettingsConfigDict(
                env_file=None,
                env_file_encoding="utf-8",
                case_sensitive=False,
                extra="ignore",
            )
        else:
            cls.model_config = SettingsConfigDict(
                env_file=env_file,
                env_file_encoding="utf-8",
                case_sensitive=False,
                extra="ignore",
            )

        try:
            settings = cls(**kwargs)
        finally:
            # Restore original config
            cls.model_config = original_config

        return settings


# Global settings instance (loaded with default paths)
settings = Settings.load()
