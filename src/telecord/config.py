"""Configuration management using environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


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


settings = Settings()
