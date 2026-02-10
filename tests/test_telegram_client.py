"""Tests for the Telegram client."""

import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from telecord.config import Settings, NotificationTemplates
from telecord.telegram.client import TelegramClient


class TestTelegramClient:
    """Tests for TelegramClient."""

    @pytest.fixture(autouse=True)
    def clean_env(self) -> None:
        """Clean environment variables before and after each test."""
        original = os.environ.copy()
        os.environ.clear()
        yield
        os.environ.clear()
        os.environ.update(original)

    @pytest.fixture
    def telegram_client(self) -> TelegramClient:
        """Create a TelegramClient for testing."""
        return TelegramClient()

    @pytest.mark.asyncio
    async def test_notify_stream_start_with_deep_link(
        self, telegram_client: TelegramClient
    ) -> None:
        """Test stream notification includes deep link by default."""
        # Mock the application and bot
        mock_bot = MagicMock()
        mock_bot.send_message = AsyncMock()

        telegram_client._application = MagicMock()
        telegram_client._application.bot = mock_bot
        telegram_client.chat_id = 123456789

        # Mock settings with test guild_id
        with patch('telecord.telegram.client.settings') as mock_settings:
            mock_settings.discord_guild_id = 987654321
            mock_settings.notification_templates = NotificationTemplates()

            # Call with default template (includes {deep_link})
            await telegram_client.notify_stream_start(
                username="Alice",
                game="Minecraft",
                channel="gaming",
                channel_id=123456789,
            )

        # Verify send_message was called
        mock_bot.send_message.assert_called_once()
        call_args = mock_bot.send_message.call_args

        # Check the message contains the template content
        message = call_args.kwargs["text"]
        assert "Alice" in message
        assert "Minecraft" in message
        assert "#gaming" in message

        # Check the message contains the deep link
        assert "discord://-/channels/987654321/123456789" in message
        assert "Open in Discord" in message
        assert '<a href="discord://-/channels/987654321/123456789">Open in Discord</a>' in message

    @pytest.mark.asyncio
    async def test_notify_stream_start_custom_deep_link_text(
        self, telegram_client: TelegramClient
    ) -> None:
        """Test stream notification with custom deep link text."""
        # Mock the application and bot
        telegram_client._application = MagicMock()
        telegram_client._application.bot = MagicMock()
        telegram_client._application.bot.send_message = AsyncMock()
        telegram_client.chat_id = 123456789

        # Create custom templates
        templates = NotificationTemplates(deep_link_text="Join stream")

        # Mock settings with custom templates
        with patch('telecord.telegram.client.settings') as mock_settings:
            mock_settings.discord_guild_id = 987654321
            mock_settings.notification_templates = templates

            # Call notify_stream_start
            await telegram_client.notify_stream_start(
                username="Bob",
                game="Valorant",
                channel="competitive",
                channel_id=555555555,
            )

        # Verify send_message was called
        mock_bot = telegram_client._application.bot
        mock_bot.send_message.assert_called_once()
        call_args = mock_bot.send_message.call_args

        # Check the message contains the custom deep link text
        message = call_args.kwargs["text"]
        assert "Join stream" in message
        assert "discord://-/channels/987654321/555555555" in message
        # Should NOT contain default text
        assert "Open in Discord" not in message

    @pytest.mark.asyncio
    async def test_notify_stream_start_no_channel_id(
        self, telegram_client: TelegramClient
    ) -> None:
        """Test stream notification without channel_id does not add deep link."""
        # Mock the application and bot
        mock_bot = MagicMock()
        mock_bot.send_message = AsyncMock()

        telegram_client._application = MagicMock()
        telegram_client._application.bot = mock_bot
        telegram_client.chat_id = 123456789

        # Mock settings
        with patch('telecord.telegram.client.settings') as mock_settings:
            mock_settings.discord_guild_id = 987654321
            mock_settings.notification_templates = NotificationTemplates()

            # Call without channel_id
            await telegram_client.notify_stream_start(
                username="Diana",
                game="League of Legends",
                channel="gaming",
                channel_id=None,
            )

        # Verify send_message was called
        mock_bot.send_message.assert_called_once()
        call_args = mock_bot.send_message.call_args

        # Check the message has empty deep link (no channel_id)
        message = call_args.kwargs["text"]
        assert "discord://-" not in message
        assert "{deep_link}" not in message

    @pytest.mark.asyncio
    async def test_notify_stream_start_html_escaping_deep_link_text(
        self, telegram_client: TelegramClient
    ) -> None:
        """Test that deep link text is HTML escaped."""
        # Mock the application and bot
        telegram_client._application = MagicMock()
        telegram_client._application.bot = MagicMock()
        telegram_client._application.bot.send_message = AsyncMock()
        telegram_client.chat_id = 123456789

        # Create templates with HTML in deep link text (should be escaped)
        templates = NotificationTemplates(deep_link_text="<b>Join</b> stream")

        # Mock settings with custom templates
        with patch('telecord.telegram.client.settings') as mock_settings:
            mock_settings.discord_guild_id = 987654321
            mock_settings.notification_templates = templates

            # Call notify_stream_start
            await telegram_client.notify_stream_start(
                username="Eve",
                game="Overwatch",
                channel="streams",
                channel_id=888888888,
            )

        # Verify send_message was called
        mock_bot = telegram_client._application.bot
        mock_bot.send_message.assert_called_once()
        call_args = mock_bot.send_message.call_args

        # Check the deep link text is HTML escaped
        message = call_args.kwargs["text"]
        assert "&lt;b&gt;Join&lt;/b&gt; stream" in message
        # The link should still work
        assert "discord://-/channels/987654321/888888888" in message

    @pytest.mark.asyncio
    async def test_notify_stream_start_without_game(
        self, telegram_client: TelegramClient
    ) -> None:
        """Test stream notification without game still includes deep link."""
        # Mock the application and bot
        mock_bot = MagicMock()
        mock_bot.send_message = AsyncMock()

        telegram_client._application = MagicMock()
        telegram_client._application.bot = mock_bot
        telegram_client.chat_id = 123456789

        # Mock settings
        with patch('telecord.telegram.client.settings') as mock_settings:
            mock_settings.discord_guild_id = 987654321
            mock_settings.notification_templates = NotificationTemplates()

            # Call without game
            await telegram_client.notify_stream_start(
                username="Frank",
                game=None,
                channel="general",
                channel_id=222222222,
            )

        # Verify send_message was called
        mock_bot.send_message.assert_called_once()
        call_args = mock_bot.send_message.call_args

        # Check the message contains deep link even without game
        message = call_args.kwargs["text"]
        assert "Frank" in message
        assert "#general" in message
        assert "discord://-/channels/987654321/222222222" in message

    @pytest.mark.asyncio
    async def test_notify_stream_start_chat_and_topic_ids(
        self, telegram_client: TelegramClient
    ) -> None:
        """Test that chat_id and topic_id are passed correctly."""
        # Mock the application and bot
        mock_bot = MagicMock()
        mock_bot.send_message = AsyncMock()

        telegram_client._application = MagicMock()
        telegram_client._application.bot = mock_bot
        telegram_client.chat_id = 123456789
        telegram_client.topic_id = 42

        # Mock settings
        with patch('telecord.telegram.client.settings') as mock_settings:
            mock_settings.discord_guild_id = 987654321
            mock_settings.notification_templates = NotificationTemplates()

            # Call notify_stream_start
            await telegram_client.notify_stream_start(
                username="TestUser",
                game="TestGame",
                channel="test-channel",
                channel_id=333333333,
            )

        # Verify send_message was called with correct parameters
        mock_bot.send_message.assert_called_once()
        call_args = mock_bot.send_message.call_args

        # Check chat_id and message_thread_id
        assert call_args.kwargs["chat_id"] == 123456789
        assert call_args.kwargs["message_thread_id"] == 42
        assert "TestUser" in call_args.kwargs["text"]

    @pytest.mark.asyncio
    async def test_notify_stream_start_without_application(
        self, telegram_client: TelegramClient
    ) -> None:
        """Test that notify_stream_start handles missing application gracefully."""
        # Application is None by default
        telegram_client._application = None

        # Should not raise an exception
        await telegram_client.notify_stream_start(
            username="Grace",
            game="Fortnite",
            channel="streaming",
            channel_id=444444444,
        )

        # No exception means the method handled None correctly

    @pytest.mark.asyncio
    async def test_notify_same_game_with_deep_link(
        self, telegram_client: TelegramClient
    ) -> None:
        """Test same game notification includes deep link when channel_id provided."""
        # Mock the application and bot
        mock_bot = MagicMock()
        mock_bot.send_message = AsyncMock()

        telegram_client._application = MagicMock()
        telegram_client._application.bot = mock_bot
        telegram_client.chat_id = 123456789

        # Mock settings
        with patch('telecord.telegram.client.settings') as mock_settings:
            mock_settings.discord_guild_id = 987654321
            mock_settings.notification_templates = NotificationTemplates()

            # Call with channel_id
            await telegram_client.notify_same_game(
                game="Valorant",
                usernames=["Alice", "Bob", "Charlie"],
                channel_id=555555555,
            )

        # Verify send_message was called
        mock_bot.send_message.assert_called_once()
        call_args = mock_bot.send_message.call_args

        # Check the message contains the deep link
        message = call_args.kwargs["text"]
        assert "3 users" in message and "Valorant" in message
        assert "discord://-/channels/987654321/555555555" in message
        assert "Open in Discord" in message
        assert "Alice" in message and "Bob" in message and "Charlie" in message

    @pytest.mark.asyncio
    async def test_notify_same_game_without_deep_link(
        self, telegram_client: TelegramClient
    ) -> None:
        """Test same game notification without channel_id has no deep link."""
        # Mock the application and bot
        mock_bot = MagicMock()
        mock_bot.send_message = AsyncMock()

        telegram_client._application = MagicMock()
        telegram_client._application.bot = mock_bot
        telegram_client.chat_id = 123456789

        # Mock settings
        with patch('telecord.telegram.client.settings') as mock_settings:
            mock_settings.discord_guild_id = 987654321
            mock_settings.notification_templates = NotificationTemplates()

            # Call without channel_id
            await telegram_client.notify_same_game(
                game="Minecraft",
                usernames=["Diana", "Frank"],
                channel_id=None,
            )

        # Verify send_message was called
        mock_bot.send_message.assert_called_once()
        call_args = mock_bot.send_message.call_args

        # Check the message does NOT contain deep link
        message = call_args.kwargs["text"]
        assert "2 users" in message and "Minecraft" in message
        assert "discord://-" not in message
        assert "Open in Discord" not in message
        assert "Diana" in message and "Frank" in message


class TestNotificationTemplates:
    """Tests for NotificationTemplates with deep link fields."""

    def test_default_values(self) -> None:
        """Test that default templates include deep link placeholder."""
        templates = NotificationTemplates()
        assert "{deep_link}" in templates.stream_with_game
        assert "{deep_link}" in templates.stream_without_game
        assert templates.deep_link_text == "Open in Discord"

    def test_custom_deep_link_text(self) -> None:
        """Test that custom deep link text can be set."""
        templates = NotificationTemplates(deep_link_text="Join stream")
        assert templates.deep_link_text == "Join stream"

    def test_stream_templates_without_deep_link_placeholder(self) -> None:
        """Test that stream templates can be customized without {deep_link}."""
        templates = NotificationTemplates(
            stream_with_game="{username} streaming {game}",
            stream_without_game="{username} streaming"
        )
        assert "{deep_link}" not in templates.stream_with_game
        assert "{deep_link}" not in templates.stream_without_game
