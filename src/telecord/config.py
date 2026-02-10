"""Configuration management using environment variables and optional YAML config."""

import logging
from pathlib import Path

import yaml
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class NotificationTemplates(BaseModel):
    """Templates for notification messages.

    Templates use Python str.format() syntax with the following placeholders:
    - {username}: The streamer's display name
    - {game}: The game being played (if any)
    - {channel}: The Discord channel name where the stream is happening
    - {count}: Number of users playing the same game
    """

    # Template for stream notifications when a game is being streamed
    # Placeholders: {username}, {game}, {channel}
    stream_with_game: str = (
        '🔴 <b>{username}</b> started streaming <b>{game}</b> in #{channel}!'
    )

    # Template for stream notifications when no game is detected
    # Placeholders: {username}, {channel}
    stream_without_game: str = '🔴 <b>{username}</b> started streaming in #{channel}!'

    # Template for "same game" notifications (multiple users playing the same game)
    # Placeholders: {count}, {game}
    same_game_header: str = '🎮 <b>{count} users</b> playing <b>{game}</b>:'

    # Template for each username in the same game notification (per user)
    # Placeholders: {username}
    same_game_user_format: str = '  • {username}'


def _load_yaml_config() -> dict:
    """Load configuration from config.yaml if it exists.

    Returns:
        Dictionary with configuration values from config.yaml, or empty dict if file doesn't exist.
    """
    config_path = Path("config.yaml")
    if not config_path.exists():
        return {}

    try:
        with config_path.open("r", encoding="utf-8") as f:
            config = yaml.safe_load(f) or {}
            logger.info("Loaded configuration from config.yaml")
            return config
    except Exception as e:
        logger.warning("Failed to load config.yaml: %s. Using defaults.", e)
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


# Pre-load YAML config for templates
_yaml_config = _load_yaml_config()
_templates_config = _get_templates_from_config(_yaml_config)


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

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
    notification_templates: NotificationTemplates = NotificationTemplates(**_templates_config)


settings = Settings()
