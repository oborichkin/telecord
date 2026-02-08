# Code Review Guidelines

When reviewing or suggesting changes to Telecord:

## Logging

- ✅ `logger.info("User %s started streaming %s", username, game)`
- ❌ `logger.info(f"User {username} started streaming {game}")`
- ❌ `print(f"Something happened")`

## Async Task Management

- ✅ Cancel existing tasks before creating new ones for the same user
- ✅ Clean up `_pending_stream_notifications` when tasks complete or are cancelled
- ✅ Handle `asyncio.CancelledError` with try/except when appropriate
- ❌ Create tasks without tracking them for later cancellation

## Activity Filtering

- ✅ `activity.type == discord.ActivityType.playing`
- ❌ Relying on `activity.name` without checking type (catches custom status, etc.)

## Configuration

- ✅ Add new settings to `config.py` as Pydantic fields with defaults
- ✅ Document in `.env.example` with comments
- ❌ Hardcoding values or reading `os.getenv` directly in business logic

## State Tracking

- ✅ Use appropriate keys for tracking dictionaries
- ✅ Clean up stale entries to prevent memory leaks
- ❌ Global variables that grow unbounded

## Type Hints

- ✅ `async def foo(arg: str | None) -> None:` (Python 3.12 style)
- ❌ `from typing import Optional` and `Optional[str]` (legacy style)

## Discord Events

- ✅ Filter by `guild.id` to ignore events from other servers
- ✅ Handle edge cases (member.guild is None, voice_state.channel is None, etc.)
- ❌ Assuming all events come from the monitored guild

## Testing

- Test race conditions (stream stops during delay period)
- Test grace period logic (restart stream quickly)
- Test game changes while streaming
