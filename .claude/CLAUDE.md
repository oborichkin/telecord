# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Telecord is a Python bot that monitors Discord activity and sends notifications to Telegram. It tracks:
- When users start streaming in Discord
- Multiple users playing the same game (feature not yet fully implemented)

## Development Commands

```bash
# Install dependencies
uv sync --dev

# Run the bot
uv run telecord

# Run with debug logging
uv run telecord --debug

# Lint code
uv run ruff check .

# Run tests
uv run pytest
```

## Architecture

### Entry Points
- `src/telecord/bot.py::main()` - CLI entry point with argparse (supports `--debug`, `--version`)
- Console script: `telecord` (installed via pyproject.toml)

### Core Components

**Configuration** (`config.py`):
- Uses Pydantic Settings to load from environment variables
- Required: `DISCORD_TOKEN`, `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`, `DISCORD_GUILD_ID`
- Optional: `MIN_SAME_GAME_THRESHOLD` (default: 2), `MIN_STREAM_DURATION_SECONDS` (default: 60), `STREAM_RESTART_GRACE_PERIOD_SECONDS` (default: 300)

**Discord Client** (`discord/client.py`):
- Extends `discord.Client` with intents for guilds, voice_states, presences
- Monitors `on_voice_state_update` for streaming, `on_presence_update` for game changes
- **Stream notification logic with delays**: Uses asyncio tasks to schedule notifications after `min_stream_duration_seconds`
- **Grace period tracking**: Global dictionaries track `_notified_streams` and `_pending_stream_notifications` to prevent duplicate notifications
- Cancels pending notifications if stream stops early

**Telegram Client** (`telegram/client.py`):
- Wrapper around `python-telegram-bot` with HTML formatting
- `notify_stream_start(username, game?)` - for stream notifications
- `notify_same_game(game, usernames)` - for game notifications (not yet integrated)

### Stream Notification Flow

1. User starts streaming → `_handle_stream_start()`
2. Check grace period (skip if recently notified for same user+game)
3. Cancel any existing pending notification
4. Schedule delayed notification task
5. User stops streaming → `_handle_stream_stop()` cancels pending task
6. After delay → `_delayed_stream_notification()` verifies still streaming, then notifies

### Important Design Decisions

- **Game filtering**: Only tracks `discord.ActivityType.playing` (type 0), ignores other activity types like "Hang Status"
- **Async tasks**: Stream notifications use `asyncio.create_task()` with cancellation support
- **State tracking**: Module-level dictionaries track notifications across events
- **Logging**: Uses `logging.getLogger(__name__)` throughout, lazy formatting with `%s`
- **TODO**: Stream notifications to Telegram are commented out in `discord/client.py:164-165`

### Discord Bot Permissions

- Scope: `bot`
- Permissions: `View Channels`
- Privileged Gateway Intents: `Presence Intent`, `Server Members Intent`
