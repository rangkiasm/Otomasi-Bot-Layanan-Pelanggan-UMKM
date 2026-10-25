import os
import threading
from dotenv import load_dotenv
import telebot
from database import init_db
from user_handlers import register_user_handlers
from admin_handlers import register_admin_handlers
from webhook_server import run_webhook_server

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN tidak ditemukan di file .env!")

bot = telebot.TeleBot(BOT_TOKEN)

# Inisialisasi database SQLite
init_db()

# Daftarkan handler user dan admin
register_user_handlers(bot)
register_admin_handlers(bot)

if __name__ == '__main__':
    # Jalankan server Flask (Webhook) di background thread terpisah
    flask_thread = threading.Thread(target=run_webhook_server, daemon=True)
    flask_thread.start()
    print("🌐 Webhook Server (Flask) berjalan di port 5000...")

    print("🤖 Bot Telegram Amir Khan aktif...")
    bot.infinity_polling()