# Discord Ticket Bot

A support-ticket bot for Discord servers, written in Python (discord.py 2).

## Demo

[![Discord Ticket Bot demo](https://img.youtube.com/vi/WlsHxOcQZuI/maxresdefault.jpg)](https://youtu.be/WlsHxOcQZuI)

▶ Watch on YouTube: https://youtu.be/WlsHxOcQZuI

## Features

- Ticket panel with an **Open ticket** button (`/ticket-panel`)
- Private ticket channel for each user, inside a "Tickets" category
- One open ticket per user
- Optional staff role that can see and answer every ticket
- **Close ticket** button for the owner or staff
- Text transcript of the whole ticket sent to a log channel on close
- Buttons keep working after the bot restarts

## Setup

1. Install Python 3.10 or newer.
2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and paste your bot token into `DISCORD_TOKEN`.
   Optional settings:
   - `GUILD_ID` – your server id, for instant slash-command updates
   - `SUPPORT_ROLE_ID` – staff role that sees all tickets
   - `LOG_CHANNEL_ID` – channel that receives transcripts
4. Run:
   ```
   python bot.py
   ```
5. In your server, type `/ticket-panel` in the channel where the panel should appear.

## Bot permissions

Invite the bot with the `bot` and `applications.commands` scopes and at least:
Manage Channels, View Channels, Send Messages, Read Message History, Attach Files.

---

Custom bots on request: tickets, moderation, shops, notifications.
