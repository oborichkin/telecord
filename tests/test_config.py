"""Tests for the configuration module."""

import os
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from telecord.config import (
    NotificationTemplates,
    Settings,
    _get_templates_from_config,
    _load_yaml_config,
)


class TestNotificationTemplates:
    """Tests for NotificationTemplates model."""

    def test_default_values(self) -> None:
        """Test that default templates are set correctly."""
        templates = NotificationTemplates()
        default_with_game = (
            "🔴 <b>{username}</b> started streaming <b>{game}</b> in #{channel}!\n{deep_link}"
        )
        default_without_game = "🔴 <b>{username}</b> started streaming in #{channel}!\n{deep_link}"
        assert templates.stream_with_game == default_with_game
        assert templates.stream_without_game == default_without_game
        assert templates.same_game_header == "🎮 <b>{count} users</b> playing <b>{game}</b>:{deep_link}"
        assert templates.same_game_user_format == "  • {username}"
        assert templates.deep_link_text == "Open in Discord"

    def test_custom_values(self) -> None:
        """Test that custom templates can be set."""
        templates = NotificationTemplates(
            stream_with_game="Test {username}",
            stream_without_game="Test {username} no game",
            same_game_header="Test {count}",
            same_game_user_format="Test {username}",
        )
        assert templates.stream_with_game == "Test {username}"
        assert templates.stream_without_game == "Test {username} no game"
        assert templates.same_game_header == "Test {count}"
        assert templates.same_game_user_format == "Test {username}"

    def test_partial_custom_values(self) -> None:
        """Test that partial custom values use defaults for the rest."""
        templates = NotificationTemplates(
            stream_with_game="Custom {username} playing {game}",
        )
        assert templates.stream_with_game == "Custom {username} playing {game}"
        default_template = "🔴 <b>{username}</b> started streaming in #{channel}!\n{deep_link}"
        assert templates.stream_without_game == default_template
        default_header = "🎮 <b>{count} users</b> playing <b>{game}</b>:{deep_link}"
        assert templates.same_game_header == default_header
        assert templates.same_game_user_format == "  • {username}"

    def test_template_formatting(self) -> None:
        """Test that templates can be formatted with str.format()."""
        templates = NotificationTemplates()

        # Stream with game
        message = templates.stream_with_game.format(
            username="Alice", game="Minecraft", channel="General", deep_link='<a href="https://example.com">Link</a>'
        )
        assert message == "🔴 <b>Alice</b> started streaming <b>Minecraft</b> in #General!\n<a href=\"https://example.com\">Link</a>"

        # Stream without game
        message = templates.stream_without_game.format(username="Bob", channel="Gaming", deep_link='<a href="https://example.com">Link</a>')
        assert message == "🔴 <b>Bob</b> started streaming in #Gaming!\n<a href=\"https://example.com\">Link</a>"

        # Same game header with deep link
        header = templates.same_game_header.format(count=3, game="Valorant", deep_link='\n<a href="https://example.com">Join</a>')
        assert header == "🎮 <b>3 users</b> playing <b>Valorant</b>:\n<a href=\"https://example.com\">Join</a>"

        # Same game header without deep link
        header = templates.same_game_header.format(count=2, game="Minecraft", deep_link='')
        assert header == "🎮 <b>2 users</b> playing <b>Minecraft</b>:"

        # Same game user format
        user_line = templates.same_game_user_format.format(username="Charlie")
        assert user_line == "  • Charlie"


class TestLoadYamlConfig:
    """Tests for _load_yaml_config function."""

    def test_file_not_exists(self, tmp_path: Path) -> None:
        """Test that empty dict is returned when config.yaml doesn't exist."""
        config = _load_yaml_config(tmp_path / "config.yaml")
        assert config == {}

    def test_valid_yaml(self, tmp_path: Path) -> None:
        """Test loading valid YAML configuration."""
        config_data = {
            "notification_templates": {
                "stream_with_game": "Custom template {username}",
            }
        }
        config_path = tmp_path / "config.yaml"
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(config_data, f)

        config = _load_yaml_config(config_path)
        assert config == config_data

    def test_empty_yaml(self, tmp_path: Path) -> None:
        """Test that empty YAML file returns empty dict."""
        config_path = tmp_path / "config.yaml"
        with open(config_path, "w", encoding="utf-8") as f:
            f.write("")

        config = _load_yaml_config(config_path)
        assert config == {}

    def test_invalid_yaml(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Test that invalid YAML logs warning and returns empty dict."""
        config_path = tmp_path / "config.yaml"
        with open(config_path, "w", encoding="utf-8") as f:
            f.write("invalid: yaml: content: [unclosed")

        config = _load_yaml_config(config_path)
        assert config == {}
        assert "Failed to load" in caplog.text

    def test_yaml_without_templates(self, tmp_path: Path) -> None:
        """Test YAML without notification_templates section."""
        config_data = {"some_other_key": "value"}
        config_path = tmp_path / "config.yaml"
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(config_data, f)

        config = _load_yaml_config(config_path)
        assert config == config_data


class TestGetTemplatesFromConfig:
    """Tests for _get_templates_from_config function."""

    def test_with_templates(self) -> None:
        """Test extraction of templates from valid config."""
        config = {
            "notification_templates": {
                "stream_with_game": "Test {username}",
                "stream_without_game": "Test {username} no game",
            }
        }
        templates = _get_templates_from_config(config)
        assert templates == config["notification_templates"]

    def test_without_templates(self) -> None:
        """Test that empty dict is returned when no templates section."""
        config = {"some_other_key": "value"}
        templates = _get_templates_from_config(config)
        assert templates == {}

    def test_templates_not_a_dict(self) -> None:
        """Test that empty dict is returned when templates is not a dict."""
        config = {"notification_templates": "not a dict"}
        templates = _get_templates_from_config(config)
        assert templates == {}

    def test_empty_templates(self) -> None:
        """Test that empty templates dict is returned as-is."""
        config = {"notification_templates": {}}
        templates = _get_templates_from_config(config)
        assert templates == {}

    def test_config_with_null_templates(self) -> None:
        """Test that null templates section returns empty dict."""
        config = {"notification_templates": None}
        templates = _get_templates_from_config(config)
        assert templates == {}


class TestSettings:
    """Tests for Settings model."""

    @pytest.fixture(autouse=True)
    def clean_env(self) -> None:
        """Clean environment variables before and after each test."""
        original = os.environ.copy()
        # Clean before test - ensure we start from a known state
        os.environ.clear()
        yield
        # Restore after test - cleanup even if test fails
        os.environ.clear()
        os.environ.update(original)

    def test_required_fields(self) -> None:
        """Test that required fields raise error when missing."""
        with pytest.raises(ValidationError) as exc_info:
            Settings.load(env_file=None)
        errors = exc_info.value.errors()
        error_fields = {e["loc"][0] for e in errors}
        assert "discord_token" in error_fields
        assert "telegram_token" in error_fields
        assert "telegram_chat_id" in error_fields
        assert "discord_guild_id" in error_fields

    def test_environment_variables(self) -> None:
        """Test that Settings loads from environment variables."""
        os.environ["DISCORD_TOKEN"] = "test_discord_token"
        os.environ["TELEGRAM_TOKEN"] = "test_telegram_token"
        os.environ["TELEGRAM_CHAT_ID"] = "123456789"
        os.environ["DISCORD_GUILD_ID"] = "987654321"

        settings = Settings.load(env_file=None)
        assert settings.discord_token == "test_discord_token"
        assert settings.telegram_token == "test_telegram_token"
        assert settings.telegram_chat_id == 123456789
        assert settings.discord_guild_id == 987654321

    def test_optional_fields(self) -> None:
        """Test that optional fields have correct defaults."""
        os.environ["DISCORD_TOKEN"] = "test_discord_token"
        os.environ["TELEGRAM_TOKEN"] = "test_telegram_token"
        os.environ["TELEGRAM_CHAT_ID"] = "123456789"
        os.environ["DISCORD_GUILD_ID"] = "987654321"

        settings = Settings.load(env_file=None)
        assert settings.telegram_topic_id is None
        assert settings.min_same_game_threshold == 2
        assert settings.min_stream_duration_seconds == 60
        assert settings.stream_restart_grace_period_seconds == 300

    def test_custom_optional_fields(self) -> None:
        """Test that optional fields can be overridden via environment."""
        os.environ["DISCORD_TOKEN"] = "test_discord_token"
        os.environ["TELEGRAM_TOKEN"] = "test_telegram_token"
        os.environ["TELEGRAM_CHAT_ID"] = "123456789"
        os.environ["DISCORD_GUILD_ID"] = "987654321"
        os.environ["TELEGRAM_TOPIC_ID"] = "11111"
        os.environ["MIN_SAME_GAME_THRESHOLD"] = "5"
        os.environ["MIN_STREAM_DURATION_SECONDS"] = "120"
        os.environ["STREAM_RESTART_GRACE_PERIOD_SECONDS"] = "600"

        settings = Settings.load(env_file=None)
        assert settings.telegram_topic_id == 11111
        assert settings.min_same_game_threshold == 5
        assert settings.min_stream_duration_seconds == 120
        assert settings.stream_restart_grace_period_seconds == 600

    def test_default_notification_templates(self, tmp_path: Path) -> None:
        """Test that default templates are used when no config.yaml."""
        os.environ["DISCORD_TOKEN"] = "test_discord_token"
        os.environ["TELEGRAM_TOKEN"] = "test_telegram_token"
        os.environ["TELEGRAM_CHAT_ID"] = "123456789"
        os.environ["DISCORD_GUILD_ID"] = "987654321"

        # Use a non-existent config path
        settings = Settings.load(env_file=None, config_yaml=str(tmp_path / "nonexistent.yaml"))
        default_with = "🔴 <b>{username}</b> started streaming <b>{game}</b> in #{channel}!\n{deep_link}"
        default_without = "🔴 <b>{username}</b> started streaming in #{channel}!\n{deep_link}"
        assert settings.notification_templates.stream_with_game == default_with
        assert settings.notification_templates.stream_without_game == default_without
        assert settings.notification_templates.deep_link_text == "Open in Discord"

    def test_custom_notification_templates(self, tmp_path: Path) -> None:
        """Test that custom templates are loaded from config."""
        config_data = {
            "notification_templates": {
                "stream_with_game": "Custom {username}",
                "stream_without_game": "Custom {username} no game",
                "same_game_header": "Custom {count}",
                "same_game_user_format": "Custom {username}",
            }
        }
        config_path = tmp_path / "config.yaml"
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(config_data, f)

        os.environ["DISCORD_TOKEN"] = "test_discord_token"
        os.environ["TELEGRAM_TOKEN"] = "test_telegram_token"
        os.environ["TELEGRAM_CHAT_ID"] = "123456789"
        os.environ["DISCORD_GUILD_ID"] = "987654321"

        settings = Settings.load(env_file=None, config_yaml=str(config_path))
        assert settings.notification_templates.stream_with_game == "Custom {username}"
        assert settings.notification_templates.stream_without_game == "Custom {username} no game"
        assert settings.notification_templates.same_game_header == "Custom {count}"
        assert settings.notification_templates.same_game_user_format == "Custom {username}"

    def test_partial_custom_templates(self, tmp_path: Path) -> None:
        """Test that partial custom templates use defaults for unspecified fields."""
        config_data = {
            "notification_templates": {
                "stream_with_game": "Custom {username}",
            }
        }
        config_path = tmp_path / "config.yaml"
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(config_data, f)

        os.environ["DISCORD_TOKEN"] = "test_discord_token"
        os.environ["TELEGRAM_TOKEN"] = "test_telegram_token"
        os.environ["TELEGRAM_CHAT_ID"] = "123456789"
        os.environ["DISCORD_GUILD_ID"] = "987654321"

        settings = Settings.load(env_file=None, config_yaml=str(config_path))
        assert settings.notification_templates.stream_with_game == "Custom {username}"
        # Other templates should use defaults
        default_template = "🔴 <b>{username}</b> started streaming in #{channel}!\n{deep_link}"
        assert settings.notification_templates.stream_without_game == default_template
        # deep_link setting should also use default
        assert settings.notification_templates.deep_link_text == "Open in Discord"

    def test_load_method_with_env_file(self, tmp_path: Path) -> None:
        """Test Settings.load() with a custom .env file."""
        env_file = tmp_path / ".env"
        with open(env_file, "w", encoding="utf-8") as f:
            f.write("DISCORD_TOKEN=from_env_file\n")
            f.write("TELEGRAM_TOKEN=env_token\n")
            f.write("TELEGRAM_CHAT_ID=111111\n")
            f.write("DISCORD_GUILD_ID=999999\n")

        config_yaml = str(tmp_path / "nonexistent.yaml")
        settings = Settings.load(env_file=str(env_file), config_yaml=config_yaml)
        assert settings.discord_token == "from_env_file"
        assert settings.telegram_token == "env_token"
        assert settings.telegram_chat_id == 111111
        assert settings.discord_guild_id == 999999

    def test_settings_constructor_direct(self) -> None:
        """Test that Settings can be constructed directly with _env_file parameter."""
        os.environ["DISCORD_TOKEN"] = "test_discord_token"
        os.environ["TELEGRAM_TOKEN"] = "test_telegram_token"
        os.environ["TELEGRAM_CHAT_ID"] = "123456789"
        os.environ["DISCORD_GUILD_ID"] = "987654321"

        settings = Settings(_env_file=None)
        assert settings.discord_token == "test_discord_token"
        assert settings.telegram_token == "test_telegram_token"
        assert settings.telegram_chat_id == 123456789
        assert settings.discord_guild_id == 987654321
