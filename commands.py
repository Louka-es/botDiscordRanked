import discord
import logging
from discord.ext import commands
from discord import app_commands
from elo_system import initialize_player, update_match_result, get_player_profile, get_leaderboard, announce_rank_change, load_data, save_data, get_mode_from_title, get_rank, update_user_roles
import asyncio


intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

ROLE_ID = 1309807954857558086
VALIDATION_CHANNEL_ID = 1321836462362067006
ANNOUNCEMENT_CHANNEL_ID = 1305103795805618186

cooldowns = commands.CooldownMapping.from_cooldown(1, 60, commands.BucketType.user)

# Suppression de la commande help par défaut
bot.remove_command('help')
@bot.command(name='help')
async def custom_help(ctx):
    embed = discord.Embed(
        title="Bot Command Help",
        description="Here are the commands you can use with this bot:",
        color=discord.Color.green()
    )
    embed.add_field(name="/report_match", value="Report a solo match result.", inline=False)
    embed.add_field(name="/report_duo_match", value="Report a duo match result.", inline=False)
    embed.add_field(name="/leaderboard", value="Display the leaderboard.", inline=False)
    await ctx.send(embed=embed)

# Commande classique pour vérifier si le bot est actif
@bot.command()
async def ping(ctx):
    await ctx.send("Pong! I'm here!")

# --- Slash Commands ---
@bot.tree.command(name="profile", description="View the profile of a user.")
@app_commands.describe(mode="Choose 'solo' or 'duo'", member="The user whose profile you want to view")
async def profile(interaction: discord.Interaction, mode: str, member: discord.Member = None):
    if not member:
        member = interaction.user

    # Récupérer le profil du joueur
    profile = get_player_profile(str(member.id), mode)
    
    if not profile:
        await interaction.response.send_message(
            f"{member.mention} has no match data for {mode}.", 
            ephemeral=True
        )
        return

    # Créer l'embed
    embed = discord.Embed(
        title=f"{member.display_name}'s Profile ({mode.capitalize()})",
        color=discord.Color.blue()
    )

    # Champ pour les statistiques
    embed.add_field(
        name="Statistics",
        value=(
            f"<:Trophy:1317587827030233088> **Trophies:** {profile['Trophies']}\n"
            f"<:Crown:1317587813461659739> **Wins:** {profile['wins']}\n"
            f"<:Ring:1317587834131058878> **Defeats:** {profile['losses']}"
        ),
        inline=False
    )

    # Champ pour le rang
    embed.add_field(
        name="Rank",
        value=profile["rank"],
        inline=False
    )
    await interaction.response.send_message(embed=embed)





# Report de match solo
@bot.command()
async def report_match(ctx, winner: discord.Member, loser: discord.Member):
    # Vérification du cooldown
    bucket = cooldowns.get_bucket(ctx.message)
    retry_after = bucket.update_rate_limit()
    if retry_after:
        await ctx.send(f"⏳ You need to wait {int(retry_after)} seconds before reporting another match.")
        return

    if winner == loser:
        await ctx.send("❌ The winner and loser cannot be the same person!")
        return

    # Initialiser les deux joueurs
    initialize_player(winner.id)
    initialize_player(loser.id)

    # Obtenir le salon de validation
    validation_channel = bot.get_channel(VALIDATION_CHANNEL_ID)
    if validation_channel is None:
        await ctx.send("❌ The validation channel could not be found. Please check the configuration.")
        return

    # Demander confirmation par un membre avec le rôle requis
    confirmation_message = await validation_channel.send(
        f"**Match reported:** {winner.mention} won against {loser.mention}. "
        f"A staff member, please confirm the result by clicking ✅."
    )

    # Le bot ajoute la réaction ✅
    await confirmation_message.add_reaction("✅")

    # Attendre la réaction d'un membre ayant ROLE_ID
    def check_reaction(reaction, user):
        return (
            str(reaction.emoji) == '✅' and
            reaction.message.id == confirmation_message.id and
            ROLE_ID in [role.id for role in user.roles]  # Vérifie si l'utilisateur a le rôle requis
        )

    try:
        await bot.wait_for('reaction_add', timeout=60.0, check=check_reaction)
        update_match_result(winner.id, loser.id)
        await validation_channel.send(f"✅ Match confirmed by a staff member! ELO updated for {winner.mention} and {loser.mention}.")
    except asyncio.TimeoutError:
        await validation_channel.send("⏰ Match confirmation timed out. Please try again.")

# Report de match duo avec 4 joueurs (2 gagnants et 2 perdants)
@bot.tree.command(name="report_duo_match", description="Report a ranked duo match result.")
@app_commands.describe(winner1="Winning team member 1", winner2="Winning team member 2", loser1="Losing team member 1", loser2="Losing team member 2")
async def report_duo_match(interaction: discord.Interaction, winner1: discord.Member, winner2: discord.Member, loser1: discord.Member, loser2: discord.Member):
    if winner1 == winner2 or loser1 == loser2 or winner1 == loser1 or winner1 == loser2 or winner2 == loser1 or winner2 == loser2:
        await interaction.response.send_message("❌ Players must not be the same across teams.", ephemeral=True)
        return

    # Initialiser les joueurs pour le mode duo
    initialize_player(winner1.id, mode="duo")
    initialize_player(winner2.id, mode="duo")
    initialize_player(loser1.id, mode="duo")
    initialize_player(loser2.id, mode="duo")

    embed = discord.Embed(
        title="Duo Match Report",
        description=f"Match reported by {interaction.user.mention}",
        color=discord.Color.blue()
    )
    embed.add_field(name="Winner 1", value=winner1.mention)
    embed.add_field(name="Winner 2", value=winner2.mention)
    embed.add_field(name="Loser 1", value=loser1.mention)
    embed.add_field(name="Loser 2", value=loser2.mention)

    validation_channel = bot.get_channel(VALIDATION_CHANNEL_ID)
    message = await validation_channel.send(embed=embed)
    await message.add_reaction("✅")
    await interaction.response.send_message("✅ Duo match report sent for validation.", ephemeral=True)


# Leaderboard
@bot.command()
async def leaderboard(ctx, mode: str):
    leaderboard_data = get_leaderboard(mode)

    if not leaderboard_data:
        await ctx.send(f"No data found for mode: {mode}")
        return
    
    # Trie les joueurs par Trophies
    leaderboard_data.sort(key=lambda x: x["Trophies"], reverse=True)

    # Création de l'embed
    embed = discord.Embed(title=f"Leaderboard for {mode.capitalize()} Mode", description="Here are the top players!", color=discord.Color.blue())

    # Ajout des joueurs à l'embed
    for index, player_data in enumerate(leaderboard_data, start=1):
        player_id = player_data["player_id"]
        rank = player_data["rank"]
        Trophies = player_data["Trophies"]
        wins = player_data["wins"]
        losses = player_data["losses"]

        try:
            # Récupérer l'utilisateur par son ID
            user = await bot.fetch_user(player_id)
            username = user.name
        except discord.NotFound:
            username = "Unknown"  # Si l'utilisateur n'est pas trouvé
        
        embed.add_field(
            name=f"{index}. {username}",
            value=f"**Rank**: {rank}\n <:Trophy:1317587827030233088> **Trophies**: {Trophies}\n <:Crown:1317587813461659739> **Wins**: {wins}\n <:Ring:1317587834131058878> **Losses**: {losses}",
            inline=False
        )

    # Envoi de l'embed
    await ctx.send(embed=embed)

# Événement pour gérer la réaction de validation dans le salon privé
validated_messages = set()  

@bot.event
async def on_reaction_add(reaction, user):
    # Vérification si la réaction est dans le salon de validation et est ✅
    if reaction.message.channel.id == VALIDATION_CHANNEL_ID and str(reaction.emoji) == '✅':
        if user != bot.user: 
            if reaction.message.id in validated_messages:
                return

            validated_messages.add(reaction.message.id)

            embed = reaction.message.embeds[0] if reaction.message.embeds else None
            if not embed:
                await reaction.message.channel.send("❌ Validation failed: No embed data found.")
                return

            mode = "solo"  # Mode par défaut : solo
            winner_id_1 = winner_id_2 = loser_id_1 = loser_id_2 = None

            try:
                if "Winner 1" in embed.fields[0].name:
                    # Duo mode
                    mode = "duo"
                    winner_id_1 = int(embed.fields[0].value.strip('<@!>'))
                    winner_id_2 = int(embed.fields[1].value.strip('<@!>'))
                    loser_id_1 = int(embed.fields[2].value.strip('<@!>'))
                    loser_id_2 = int(embed.fields[3].value.strip('<@!>'))
                else:
                    # Solo mode
                    winner_id_1 = int(embed.fields[0].value.strip('<@!>'))
                    loser_id_1 = int(embed.fields[1].value.strip('<@!>'))

                rank_up_messages, rank_down_messages = update_match_result(
                    winner_id_1=winner_id_1,
                    winner_id_2=winner_id_2,
                    loser_id_1=loser_id_1,
                    loser_id_2=loser_id_2,
                    mode=mode,
                )

                # Annoncer les changements de rang (si il y en a)
                for player_id, new_rank in rank_up_messages:
                    await announce_rank_change(bot, player_id, new_rank, "Rank Up")
                for player_id, new_rank in rank_down_messages:
                    await announce_rank_change(bot, player_id, new_rank, "Rank Down")

                await reaction.message.channel.send("✅ Match validated and rankings updated!")
            except Exception as e:
                logging.error(f"Error processing reaction: {e}")
                await reaction.message.channel.send("❌ Validation failed due to an error. Please check the match data.")

