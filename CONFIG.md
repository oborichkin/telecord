# Telecord Configuration Guide

## Overview

Telecord supports optional configuration through a `config.yaml` file. This file allows you to customize notification message formats without modifying the codebase.

## Setup

1. Copy `config.example.yaml` to `config.yaml` in the same directory as your `.env` file
2. Edit `config.yaml` to customize your notification templates
3. Restart Telecord for changes to take effect

If `config.yaml` doesn't exist, Telecord will use default notification templates.

## Configuration Options

### Notification Templates

All notification templates use Python's `str.format()` syntax with placeholders.

| Placeholder | Description | Used In |
|-------------|-------------|---------|
| `{username}` | Display name of the user streaming/playing | `stream_with_game`, `stream_without_game`, `same_game_user_format` |
| `{game}` | Name of the game being played/streamed | `stream_with_game`, `same_game_header` |
| `{channel}` | Discord voice channel name | `stream_with_game`, `stream_without_game` |
| `{count}` | Number of users playing the same game | `same_game_header` |

### Template Fields

#### `stream_with_game`
Used when a user starts streaming a game.
- **Placeholders**: `{username}`, `{game}`, `{channel}`
- **Default**: `'🔴 <b>{username}</b> started streaming <b>{game}</b> in #{channel}!'`

#### `stream_without_game`
Used when a user starts streaming without a detected game.
- **Placeholders**: `{username}`, `{channel}`
- **Default**: `'🔴 <b>{username}</b> started streaming in #{channel}!'`

#### `same_game_header`
Header for notifications when multiple users play the same game.
- **Placeholders**: `{count}`, `{game}`
- **Default**: `'🎮 <b>{count} users</b> playing <b>{game}</b>:'`

#### `same_game_user_format`
Format for each username in the "same game" notification.
- **Placeholders**: `{username}`
- **Default**: `'  • {username}'`

## Example Configurations

### Minimalist Style
```yaml
notification_templates:
  stream_with_game: '{username} streaming {game} in #{channel}'
  stream_without_game: '{username} streaming in #{channel}'
  same_game_header: '{count} playing {game}:'
  same_game_user_format: '- {username}'
```

### Detailed Style
```yaml
notification_templates:
  stream_with_game: '📺 <b>LIVE!</b> {username} is now streaming <b>{game}</b>!\n📍 Channel: #{channel}'
  stream_without_game: '📺 <b>LIVE!</b> {username} is streaming!\n📍 Channel: #{channel}'
  same_game_header: '👥 Game Party! <b>{count}</b> people playing <b>{game}</b>:'
  same_game_user_format: '👤 {username}'
```

### Language Customization (Spanish Example)
```yaml
notification_templates:
  stream_with_game: '🔴 <b>{username}</b> comenzó a transmitir <b>{game}</b> en #{channel}!'
  stream_without_game: '🔴 <b>{username}</b> comenzó a transmitir en #{channel}!'
  same_game_header: '🎮 <b>{count} usuarios</b> jugando <b>{game}</b>:'
  same_game_user_format: '  • {username}'
```

## HTML Formatting

Telegram messages support HTML formatting. Common tags:

| Tag | Effect |
|-----|--------|
| `<b>text</b>` | **Bold** |
| `<i>text</i>` | *Italic* |
| `<u>text</u>` | <u>Underline</u> |
| `<s>text</s>` | ~~Strikethrough~~ |
| `<code>text</code>` | `Monospace` |
| `<pre>text</pre>` | Preformatted block |

## Security Notes

1. **HTML Escaping**: All user-provided values (username, game, channel) are automatically HTML-escaped to prevent injection. You only need to escape static text in your templates if it contains special HTML characters.
2. **File Location**: `config.yaml` should be in the same directory as your `.env` file, typically your project root or working directory.

## Troubleshooting

**Templates not loading**: Check the Telecord logs for warnings about `config.yaml`. Common issues:
- File is not in the correct location
- YAML syntax errors (use a YAML validator to check)
- Incorrect indentation (YAML is space-sensitive)

**Messages look broken**: Ensure your placeholders match the available variables for each template. Refer to the table above.
