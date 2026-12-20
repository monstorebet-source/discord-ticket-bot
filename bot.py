"""
Discord Ticket Bot
A support-ticket system with buttons, private ticket channels,
staff role access and text transcripts sent to a log channel.
"""

import io
import os
import asyncio
from datetime import datetime, timezone
from pathlib import Path

import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

# .env is always read from the bot's own folder, whatever folder you start it from.
# Works with files saved by Notepad in UTF-8, UTF-8 with BOM or "Unicode" (UTF-16).
ENV_PATH = Path(__file__).resolve().with_name(".env")


def load_env_file() -> None:
    if not ENV_PATH.exists():
        return
    raw = ENV_PATH.read_bytes()
    encoding = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    load_dotenv(stream=io.StringIO(raw.decode(encoding)), override=True)


load_env_file()

TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = int(os.getenv("GUILD_ID", "0") or 0)              # optional: instant slash-command sync
SUPPORT_ROLE_ID = int(os.getenv("SUPPORT_ROLE_ID", "0") or 0)  # optional: staff role that sees tickets
LOG_CHANNEL_ID = int(os.getenv("LOG_CHANNEL_ID", "0") or 0)    # optional: where transcripts go
CATEGORY_NAME = os.getenv("TICKET_CATEGORY", "Tickets")

OWNER_TAG = "ticket-owner:"
ACCENT = discord.Color.from_rgb(88, 101, 242)


def ticket_owner_id(channel: discord.TextChannel) -> int | None:
    """Ticket channels store their owner's id in the channel topic."""
    if channel.topic and channel.topic.startswith(OWNER_TAG):
        try:
            return int(channel.topic[len(OWNER_TAG):].split()[0])
        except ValueError:
            return None
    return None


async def build_transcript(channel: discord.TextChannel) -> discord.File:
    lines = [f"Transcript of #{channel.name}", f"Closed: {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}", ""]
    async for msg in channel.history(limit=None, oldest_first=True):
        stamp = msg.created_at.strftime("%Y-%m-%d %H:%M")
        content = msg.content or ""
        if msg.embeds:
            content += " [embed]"
        for a in msg.attachments:
            content += f" [file: {a.url}]"
        lines.append(f"[{stamp}] {msg.author}: {content}".rstrip())
    data = io.BytesIO("\n".join(lines).encode("utf-8"))
    return discord.File(data, filename=f"{channel.name}.txt")


class TicketControls(discord.ui.View):
    """Buttons inside a ticket channel."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Close ticket", emoji="🔒", style=discord.ButtonStyle.danger,
                       custom_id="ticket:close")
    async def close(self, interaction: discord.Interaction, button: discord.ui.Button):
        channel = interaction.channel
        owner_id = ticket_owner_id(channel)
        is_staff = interaction.user.guild_permissions.manage_channels or (
            SUPPORT_ROLE_ID and any(r.id == SUPPORT_ROLE_ID for r in interaction.user.roles)
        )
        if interaction.user.id != owner_id and not is_staff:
            await interaction.response.send_message("Only the ticket owner or staff can close this ticket.",
                                                    ephemeral=True)
            return

        await interaction.response.send_message("Closing ticket in 5 seconds…")

        log_channel = interaction.guild.get_channel(LOG_CHANNEL_ID) if LOG_CHANNEL_ID else None
        if log_channel:
            embed = discord.Embed(title="Ticket closed", color=ACCENT, timestamp=datetime.now(timezone.utc))
            embed.add_field(name="Ticket", value=channel.name)
            embed.add_field(name="Opened by", value=f"<@{owner_id}>" if owner_id else "unknown")
            embed.add_field(name="Closed by", value=interaction.user.mention)
            await log_channel.send(embed=embed, file=await build_transcript(channel))

        await asyncio.sleep(5)
        await channel.delete(reason=f"Ticket closed by {interaction.user}")


class TicketPanel(discord.ui.View):
    """The public panel with the 'Open ticket' button."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Open ticket", emoji="🎫", style=discord.ButtonStyle.primary,
                       custom_id="ticket:open")
    async def open(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        user = interaction.user

        # One open ticket per user
        for ch in guild.text_channels:
            if ticket_owner_id(ch) == user.id:
                await interaction.response.send_message(f"You already have an open ticket: {ch.mention}",
                                                        ephemeral=True)
                return

        category = discord.utils.get(guild.categories, name=CATEGORY_NAME)
        if category is None:
            category = await guild.create_category(CATEGORY_NAME)

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            user: discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                              attach_files=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                                  manage_channels=True, read_message_history=True),
        }
        support_role = guild.get_role(SUPPORT_ROLE_ID) if SUPPORT_ROLE_ID else None
        if support_role:
            overwrites[support_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                                                   read_message_history=True)

        channel = await guild.create_text_channel(
            name=f"ticket-{user.name}"[:90],
            category=category,
            overwrites=overwrites,
            topic=f"{OWNER_TAG}{user.id}",
            reason=f"Ticket opened by {user}",
        )

        embed = discord.Embed(
            title="Ticket opened",
            description=f"Hi {user.mention}! Describe your question and staff will reply soon.\n"
                        f"Press the button below when you're done.",
            color=ACCENT,
        )
        ping = support_role.mention if support_role else ""
        await channel.send(content=f"{user.mention} {ping}".strip(), embed=embed, view=TicketControls())
        await interaction.response.send_message(f"Your ticket is ready: {channel.mention}", ephemeral=True)


class TicketBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=discord.Intents.default())

    async def setup_hook(self):
        # Persistent views keep buttons working after a restart
        self.add_view(TicketPanel())
        self.add_view(TicketControls())
        if GUILD_ID:
            guild = discord.Object(id=GUILD_ID)
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()

    async def on_ready(self):
        print(f"Logged in as {self.user} (id {self.user.id})")


bot = TicketBot()


@bot.tree.command(name="ticket-panel", description="Post the ticket panel in this channel")
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def ticket_panel(interaction: discord.Interaction):
    embed = discord.Embed(
        title="Support",
        description="Need help? Press the button below to open a private ticket.",
        color=ACCENT,
    )
    await interaction.channel.send(embed=embed, view=TicketPanel())
    await interaction.response.send_message("Panel posted.", ephemeral=True)


if __name__ == "__main__":
    if not TOKEN:
        if not ENV_PATH.exists():
            raise SystemExit(f"No .env file found at {ENV_PATH}. "
                             f"Copy .env.example to .env in this folder and paste your bot token there.")
        raise SystemExit(f"Found {ENV_PATH}, but DISCORD_TOKEN in it is empty. "
                         f"Add a line like DISCORD_TOKEN=your-token and save the file.")
    bot.run(TOKEN)
