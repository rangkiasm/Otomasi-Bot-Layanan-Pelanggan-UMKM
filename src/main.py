import os
from dotenv import load_dotenv
import telebot
from database import init_db, create_order

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

bot = telebot.TeleBot(BOT_TOKEN)

# Inisialisasi database saat bot pertama kali dijalankan
init_db()

@bot.message_handler(commands=['buy'])
def handle_buy(message):
    args = message.text.split()[1:]
    if not args:
        bot.reply_to(message, "Gunakan format: `/buy 1`, `/buy 2`, atau `/buy 3`", parse_mode="Markdown")
        return
    
    option = args[0]
    layanan_dict = {
        '1': 'Print Dokumen / Gambar',
        '2': 'Membuat Undangan',
        '3': 'Jasa Lain (Review)'
    }
    
    if option in layanan_dict:
        nama_layanan = layanan_dict[option]
        user_id = message.from_user.id
        username = message.from_user.username or "Tanpa Username"
        
        # Simpan ke SQLite dan generate UUID
        queue_id = create_order(user_id, username, nama_layanan)
        
        bot.reply_to(
            message,
            f"✅ *Pesanan Berhasil Dicatat!*\n\n"
            f"Layanan: {nama_layanan}\n"
            f"Queue ID Anda: `{queue_id}`\n\n"
            f"Gunakan perintah `/status {queue_id}` untuk mengecek status antrean.",
            parse_mode="Markdown"
        )
    else:
        bot.reply_to(message, "❌ Opsi tidak valid! Pilih opsi 1, 2, atau 3.")

if __name__ == '__main__':
    print("Bot Amir Khan dengan SQLite & UUID berjalan...")
    bot.infinity_polling()