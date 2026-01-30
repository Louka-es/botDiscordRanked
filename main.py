import discord
from discord.ext import commands
from commands import bot
import os
TOKEN = os.getenv("DISCORD_TOKEN")

token = TOKEN

@bot.event
async def on_ready():
    try:
        await bot.tree.sync()
        print("Bot is ready and slash commands are synced!")
    except Exception as e:
        print(f"Error syncing commands: {e}")

if __name__ == '__main__':
    bot.run(token)


