import json
import os
import discord
from discord.ext import commands
from discord import app_commands
import logging

DATA_FILE = "player_data.json"
RANK_ANNOUNCEMENT_CHANNEL_ID = 1317239173932912670 # ID du salon pour les annonces de rang

def get_mode_from_title(title):
    return "duo" if "Duo" in title else "solo"

def load_data():
    if not os.path.exists(DATA_FILE):
        with open(DATA_FILE, "w") as f:
            json.dump({"solo": {}, "duo": {}}, f) 
    with open(DATA_FILE, "r") as f:
        return json.load(f)

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)


def initialize_player(player_id, mode="solo"):
    data = load_data()

    # Initialisation globale si vide
    if mode not in data:
        data[mode] = {}  # Crée une clé 'solo' ou 'duo'

    # Initialisation du joueur
    if str(player_id) not in data[mode]:
        data[mode][str(player_id)] = {
            "Trophies": 0,
            "wins": 0,
            "losses": 0,
            "rank": "Bronze"
        }

    save_data(data)

def update_match_result(winner_id_1=None, winner_id_2=None, loser_id_1=None, loser_id_2=None, mode="solo"):
    """
    Met à jour les résultats des matchs pour les modes solo ou duo.
    
    Args:
        winner_id_1 (int): ID du gagnant 1.
        winner_id_2 (int): ID du gagnant 2 (mode duo uniquement).
        loser_id_1 (int): ID du perdant 1.
        loser_id_2 (int): ID du perdant 2 (mode duo uniquement).
        mode (str): "solo" ou "duo".
    
    Returns:
        tuple: Messages de changement de rang (promotion/déclassement).
    """
    data = load_data()

    # Vérification et initialisation de la structure des données pour le mode
    if mode not in data:
        data[mode] = {}

    rank_up_messages = []
    rank_down_messages = []

    if mode == "solo":
        # Initialisation des joueurs si nécessaire
        initialize_player(winner_id_1, mode)
        initialize_player(loser_id_1, mode)

        # Récupération des anciens rangs
        previous_winner_rank = data[mode][str(winner_id_1)]["rank"]
        previous_loser_rank = data[mode][str(loser_id_1)]["rank"]

        # Mise à jour des statistiques
        data[mode][str(winner_id_1)]["wins"] += 1
        data[mode][str(winner_id_1)]["Trophies"] += 10

        data[mode][str(loser_id_1)]["losses"] += 1
        data[mode][str(loser_id_1)]["Trophies"] -= 5

        # Calcul des nouveaux rangs
        data[mode][str(winner_id_1)]["rank"] = get_rank(data[mode][str(winner_id_1)]["Trophies"])
        data[mode][str(loser_id_1)]["rank"] = get_rank(data[mode][str(loser_id_1)]["Trophies"])

        # Vérification des changements de rang
        if data[mode][str(winner_id_1)]["rank"] != previous_winner_rank:
            rank_up_messages.append((winner_id_1, data[mode][str(winner_id_1)]["rank"]))

        if data[mode][str(loser_id_1)]["rank"] != previous_loser_rank:
            rank_down_messages.append((loser_id_1, data[mode][str(loser_id_1)]["rank"]))

    elif mode == "duo":
        # Initialisation des joueurs si nécessaire
        for player_id in [winner_id_1, winner_id_2, loser_id_1, loser_id_2]:
            if player_id:
                initialize_player(player_id, mode)

        # Récupération des anciens rangs
        previous_ranks = {
            "winner_1": data[mode][str(winner_id_1)]["rank"],
            "winner_2": data[mode][str(winner_id_2)]["rank"],
            "loser_1": data[mode][str(loser_id_1)]["rank"],
            "loser_2": data[mode][str(loser_id_2)]["rank"]
        }

        # Mise à jour des statistiques des gagnants
        for winner_id in [winner_id_1, winner_id_2]:
            if winner_id:
                data[mode][str(winner_id)]["wins"] += 1
                data[mode][str(winner_id)]["Trophies"] += 10
                data[mode][str(winner_id)]["rank"] = get_rank(data[mode][str(winner_id)]["Trophies"])

                if data[mode][str(winner_id)]["rank"] != previous_ranks[f"winner_{[winner_id_1, winner_id_2].index(winner_id) + 1}"]:
                    rank_up_messages.append((winner_id, data[mode][str(winner_id)]["rank"]))

        # Mise à jour des statistiques des perdants
        for loser_id in [loser_id_1, loser_id_2]:
            if loser_id:
                data[mode][str(loser_id)]["losses"] += 1
                data[mode][str(loser_id)]["Trophies"] = max(0, data[mode][str(loser_id)]["Trophies"] - 5)
                data[mode][str(loser_id)]["rank"] = get_rank(data[mode][str(loser_id)]["Trophies"])

                if data[mode][str(loser_id)]["rank"] != previous_ranks[f"loser_{[loser_id_1, loser_id_2].index(loser_id) + 1}"]:
                    rank_down_messages.append((loser_id, data[mode][str(loser_id)]["rank"]))

    # Sauvegarder les données après les mises à jour
    save_data(data)

    # Logs pour le suivi des modifications
    logging.info(f"Match result updated: Mode {mode}")
    logging.info(f"Rank Ups: {rank_up_messages}")
    logging.info(f"Rank Downs: {rank_down_messages}")

    return rank_up_messages, rank_down_messages 


def get_player_profile(player_id, mode="solo"):
    data = load_data()
    return data[mode].get(player_id, None)

def get_leaderboard(mode):
    with open("player_data.json", "r") as f:
        player_data = json.load(f)

    leaderboard_data = []
    
    if mode in player_data:
        for player_id, stats in player_data[mode].items():
            # Ignore les entrées où player_id n'est pas valide
            if player_id == "None":
                continue

            # Convertir le player_id en entier
            try:
                player_id_int = int(player_id)
            except ValueError:
                print(f"Invalid player ID found: {player_id}")
                continue

            leaderboard_data.append({
                "player_id": player_id_int,
                "Trophies": stats["Trophies"],
                "wins": stats["wins"],
                "losses": stats["losses"],
                "rank": stats["rank"]
            })
    
    return leaderboard_data


def get_rank(Trophies):
    if Trophies < 100:
        return "Bronze"
    elif 100 <= Trophies < 300:
        return "Silver"
    elif 300 <= Trophies < 500:
        return "Gold"
    elif 500 <= Trophies < 1000:
        return "Platinum"
    elif 1000 <= Trophies < 2000:
        return "Diamond"
    elif 2000 <= Trophies < 3000:
        return "Elite"
    elif 3000 <= Trophies < 5000:
        return "Champion"
    else:
        return "Unreal"

async def announce_rank_change(bot, player_id, new_rank, old_rank):
    if new_rank != old_rank:
        channel = bot.get_channel(RANK_ANNOUNCEMENT_CHANNEL_ID)
        player = await bot.fetch_user(player_id)
        if player and channel:
            embed = discord.Embed(
                title="🎉 Rank Up!" if new_rank > old_rank else "😢 Rank Down",
                description=f"**{player.display_name}** has ranked up to **{new_rank}** from **{old_rank}**!" 
                            if new_rank > old_rank else
                            f"**{player.display_name}** has ranked down to **{new_rank}** from **{old_rank}**.",
                color=discord.Color.green() if new_rank > old_rank else discord.Color.red()
            )
            embed.set_footer(text="Trophies Rank Update")
            await channel.send(embed=embed)

async def update_user_roles(member: discord.Member, new_rank: str, bot: commands.Bot):
    """
    Met à jour les rôles d'un utilisateur en fonction de son rang.
    
    Args:
        member (discord.Member): Le membre dont les rôles doivent être mis à jour.
        new_rank (str): Le nouveau rang de l'utilisateur.
        bot (commands.Bot): L'instance du bot pour récupérer les rôles.
    """
    # ID des rôles des différents rangs
    rank_roles = {
        "Bronze": 1309810698687221760,
        "Silver": 1309810696476950548,
        "Gold": 1309810694144917536,
        "Platinum": 1321850137869553696,
        "Diamond": 1321850253602983980,
        "Elite": 1321850258862375053,
        "Champion": 1321850256434135051
    }

    guild = member.guild
    if guild is None:
        return

    # Supprimer les anciens rôles de rang
    for role_id in rank_roles.values():
        role = guild.get_role(role_id)
        if role and role in member.roles:
            await member.remove_roles(role)

    # Ajouter le nouveau rôle de rang
    new_role_id = rank_roles.get(new_rank)
    if new_role_id:
        new_role = guild.get_role(new_role_id)
        if new_role:
            await member.add_roles(new_role)
