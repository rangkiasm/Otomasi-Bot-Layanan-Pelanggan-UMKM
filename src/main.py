import os
import threading
from dotenv import load_dotenv
load_dotenv()
import telebot
from database import init_db
from user_handlers import register_user_handlers
from admin_handlers import register_admin_handlers
from webhook_server import run_webhook_server
from ai_handlers import register_ai_handlers


# api_key = os.getenv("GROQ_API_KEY")
# print(f"DEBUG GROQ_API_KEY: {api_key}")  # Cek apakah bernilai None atau 'z'

BOT_TOKEN = os.getenv("BOT_TOKEN")
# print(BOT_TOKEN)

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN tidak ditemukan di file .env!")

# Di dalam src/main.py
bot = telebot.TeleBot(BOT_TOKEN, threaded=True, num_threads=4)

# Tambahkan baris ini untuk mengubah timeout global bot menjadi 60 detik
telebot.apihelper.CONNECT_TIMEOUT = 60
telebot.apihelper.READ_TIMEOUT = 60

# Inisialisasi database SQLite
init_db()

# Daftarkan handler user dan admin
register_admin_handlers(bot)
register_ai_handlers(bot)
register_user_handlers(bot)

if __name__ == '__main__':
    # Jalankan server Flask (Webhook) di background thread terpisah
    flask_thread = threading.Thread(target=run_webhook_server, daemon=True)
    flask_thread.start()
    print("🌐 Webhook Server (Flask) berjalan di port 5000...")

    print("🤖 Bot Telegram Amir Khan aktif...")
    bot.infinity_polling()