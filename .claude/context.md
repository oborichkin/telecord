# Project Context

Telecord is a Python bot that monitors Discord activity and sends notifications to Telegram.

## Core Architecture

- **Entry point**: `src/telecord/bot.py::main()` - uses argparse for CLI flags
- **Package manager**: `uv` (not pip/poetry)
- **Logging**: Always use `logging.getLogger(__name__)`, never print statements
- **Async**: Uses asyncio throughout - Discord client extends `discord.Client`

## Key Implementation Details

### Stream Notification Logic (Critical)

The bot implements a **delayed notification system** to avoid spam from short streams:

1. When stream starts → schedule notification after `MIN_STREAM_DURATION_SECONDS` (default: 60s)
2. If stream stops before delay → cancel the pending notification
3. After successful notification → record `(user_id, game)` timestamp
4. If same user restarts same game within `STREAM_RESTART_GRACE_PERIOD_SECONDS` (default: 300s) → skip

This is implemented using:
- `_pending_stream_notifications`: dict mapping `member_id` → `(asyncio.Task, game, start_time)`
- `_notified_streams`: dict mapping `(member_id, game)` → `notification_timestamp`

When modifying stream logic, always:
- Cancel existing tasks before scheduling new ones
- Clean up pending notifications when streams stop
- Check grace period before scheduling new notifications

### Game Activity Filtering

Only track `discord.ActivityType.playing` (type 0). Other activity types like "Hang Status", custom status, listening, watching should be ignored.

```python
# Correct: only playing activities
game = activity.name if activity and activity.type == discord.ActivityType.playing else None

# Wrong: catches all activity types
game = activity.name if activity else None
```

### Configuration

Uses Pydantic Settings to load from `.env` file. Required vars:
- `DISCORD_TOKEN`, `TELEGRAM_TOKEN`
- `DISCORD_GUILD_ID`, `TELEGRAM_CHAT_ID`

## Current TODOs

1. **Telegram integration not connected**: Stream notifications are logged but not sent to Telegram (see `discord/client.py:164-165`)
2. **Same-game notifications**: Feature exists in config but not implemented (needs tracking of who's playing what)

## Discord Bot Requirements

- Scope: `bot`
- Permissions: `View Channels`
- Privileged Intents: `Presence Intent`, `Server Members Intent`

## Code Style

- Line length: 100
- Python: 3.12+
- Linter: ruff (E, F, I, N, W rules)
- Use type hints for function signatures
