# Telecord

Telegram bot that notifies in a group chat when:
- Someone starts streaming in a Discord server
- Multiple people start playing the same game

## Setup

1. **Install dependencies** (requires [uv](https://github.com/astral-sh/uv)):
   ```bash
   uv sync --dev
   ```

2. **Create a Discord Bot**:
   - Go to [Discord Developer Portal](https://discord.com/developers/applications)
   - Create a new application and enable bot
   - Enable privileged intents: `Presence Intent`, `Server Members Intent`
   - Copy the bot token

3. **Create a Telegram Bot**:
   - Message [@BotFather](https://t.me/BotFather) on Telegram
   - Create a new bot with `/newbot`
   - Copy the bot token

4. **Get your Telegram Chat ID**:
   - Message [@userinfobot](https://t.me/userinfobot) on Telegram
   - Get your numeric chat ID

5. **Configure environment variables**:
   ```bash
   cp .env.example .env
   # Edit .env with your tokens and IDs
   ```

6. **Invite the Discord bot to your server** with the OAuth2 URL generator in the Developer Portal:
   - Scope: `bot`
   - Permissions: `View Channels`

## Running

```bash
# Run directly with uv
uv run telecord

# Or run the module
uv run python -m telecord.main
```

## Development

```bash
# Format code
uv run ruff check .

# Run tests
uv run pytest
```
