import os
from dotenv import load_dotenv
import telebot
from database import init_db
from user_handlers import register_user_handlers
from admin_handlers import register_admin_handlers

load_dotenv("../.env")
BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN tidak ditemukan di file .env!")

bot = telebot.TeleBot(BOT_TOKEN)

# Inisialisasi database SQLite
init_db()

# Daftarkan handler dari modul user dan admin
register_user_handlers(bot)
register_admin_handlers(bot)

if __name__ == '__main__':
    print("Bot Amir Khan modular (Admin & User terpisah) sedang berjalan...")
    bot.infinity_polling()