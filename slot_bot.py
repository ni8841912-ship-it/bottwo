#!/usr/bin/env python3
"""
🎰 Telegram Slot Machine Bot — Railway Ready
"""

import json
import logging
import os
import random
from datetime import date
from pathlib import Path
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, ContextTypes,
)

BOT_TOKEN     = os.environ.get("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
DATA_FILE     = Path("players.json")
DAILY_BONUS   = 500
START_BALANCE = 0

SYMBOLS = ["🍒", "🍋", "🍇", "🔔", "⭐", "💎", "7️⃣"]
WEIGHTS = [30,    25,    20,    12,    8,     4,     1]
PAYOUTS = {"7️⃣": 50, "💎": 20, "⭐": 10, "🔔": 5, "🍇": 3, "🍋": 2, "🍒": 1.5}

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

def load_data():
    if DATA_FILE.exists():
        with open(DATA_FILE) as f:
            return json.load(f)
    return {}

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)

def get_player(data, user_id, username):
    uid = str(user_id)
    if uid not in data:
        data[uid] = {"username": username, "balance": START_BALANCE, "last_bonus": None,
                     "total_spins": 0, "total_won": 0, "total_lost": 0}
    return data[uid]

def spin_reels():
    return random.choices(SYMBOLS, weights=WEIGHTS, k=3)

def calculate_win(reels, bet):
    s1, s2, s3 = reels
    if s1 == s2 == s3:
        return int(bet * PAYOUTS.get(s1, 1)), f"JACKPOT! {s1}{s1}{s1}"
    if s1 == s2 or s2 == s3:
        return int(bet * 0.5), "Half match 🎯"
    return 0, "No match 💨"

def main_menu_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🎰 Spin (10)",  callback_data="spin_10"),
         InlineKeyboardButton("🎰 Spin (50)",  callback_data="spin_50")],
        [InlineKeyboardButton("🎰 Spin (100)", callback_data="spin_100"),
         InlineKeyboardButton("🎰 Spin (500)", callback_data="spin_500")],
        [InlineKeyboardButton("🎁 Daily Bonus", callback_data="daily"),
         InlineKeyboardButton("💰 Balance",     callback_data="balance")],
        [InlineKeyboardButton("🏆 Leaderboard", callback_data="leaderboard"),
         InlineKeyboardButton("📖 How to Play", callback_data="howto")],
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load_data()
    user = update.effective_user
    player = get_player(data, user.id, user.first_name)
    save_data(data)
    await update.message.reply_text(
        f"🎰 *Welcome to Slot Machine Bot!*\n\nHi {user.first_name}! Balance: *{player['balance']:,} 🪙*\n\nClaim your *free daily bonus* of {DAILY_BONUS:,} coins every day!",
        parse_mode="Markdown", reply_markup=main_menu_kb())

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = load_data()
    user = update.effective_user
    player = get_player(data, user.id, user.first_name)
    action = query.data

    if action == "daily":
        today = str(date.today())
        if player["last_bonus"] == today:
            text = f"⏰ *Already claimed today!*\n\nCome back tomorrow for {DAILY_BONUS:,} 🪙.\n\nBalance: *{player['balance']:,} 🪙*"
        else:
            player["balance"] += DAILY_BONUS
            player["last_bonus"] = today
            save_data(data)
            text = f"🎁 *Daily Bonus Claimed!*\n\n+{DAILY_BONUS:,} 🪙 added!\n\nNew balance: *{player['balance']:,} 🪙*"
        await query.edit_message_text(text, parse_mode="Markdown", reply_markup=main_menu_kb())

    elif action == "balance":
        wr = round(player["total_won"] / player["total_spins"] * 100) if player["total_spins"] > 0 else 0
        text = (f"💰 *Your Stats*\n\nBalance:     *{player['balance']:,} 🪙*\n"
                f"Total spins: *{player['total_spins']}*\nTotal won:   *{player['total_won']:,} 🪙*\n"
                f"Total lost:  *{player['total_lost']:,} 🪙*\nWin rate:    *{wr}%*")
        await query.edit_message_text(text, parse_mode="Markdown", reply_markup=main_menu_kb())

    elif action == "leaderboard":
        top = sorted(data.values(), key=lambda p: p["balance"], reverse=True)[:10]
        medals = ["🥇","🥈","🥉"]+["🏅"]*7
        lines = ["🏆 *Top 10 Players*\n"] + [f"{medals[i]} {p['username']} — {p['balance']:,} 🪙" for i,p in enumerate(top)]
        await query.edit_message_text("\n".join(lines), parse_mode="Markdown", reply_markup=main_menu_kb())

    elif action == "howto":
        pl = "\n".join([f"  {s}{s}{s} → ×{m}" for s,m in PAYOUTS.items()])
        text = f"📖 *How to Play*\n\n1. Claim daily bonus (500 🪙/day)\n2. Choose a bet & spin!\n3. Match 3 symbols to win!\n\n*Payouts:*\n{pl}\n\n2 matching = ×0.5 back\nNo match = lose bet 😢"
        await query.edit_message_text(text, parse_mode="Markdown", reply_markup=main_menu_kb())

    elif action.startswith("spin_"):
        bet = int(action.split("_")[1])
        if player["balance"] < bet:
            await query.edit_message_text(
                f"❌ *Not enough coins!*\n\nNeed *{bet:,} 🪙* to spin.\nBalance: *{player['balance']:,} 🪙*\n\nClaim 🎁 daily bonus first!",
                parse_mode="Markdown", reply_markup=main_menu_kb())
            return
        player["balance"] -= bet
        player["total_spins"] += 1
        reels = spin_reels()
        winnings, label = calculate_win(reels, bet)
        if winnings > 0:
            player["balance"] += winnings
            player["total_won"] += winnings
            emoji = "🎉"
        else:
            player["total_lost"] += bet
            emoji = "😢"
        save_data(data)
        net = winnings - bet if winnings > 0 else -bet
        text = (f"🎰 *Spinning...*\n\n┌─────────────────┐\n│  {' | '.join(reels)}  │\n└─────────────────┘\n\n"
                f"{emoji} *{label}*\n\nBet:     {bet:,} 🪙\nWon:     {winnings:,} 🪙\n"
                f"Net:     {'+'if net>=0 else ''}{net:,} 🪙\n\nBalance: *{player['balance']:,} 🪙*")
        await query.edit_message_text(text, parse_mode="Markdown", reply_markup=main_menu_kb())

    save_data(data)

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_callback))
    print("🎰 Bot is running...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()