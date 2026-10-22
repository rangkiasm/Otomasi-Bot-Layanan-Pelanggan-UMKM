import os
from dotenv import load_dotenv
import telebot

# Load environment variables dari file .env
load_dotenv("../.env")

# Ambil token bot dari .env
BOT_TOKEN = os.getenv("TELEGRAM_BOT")

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN tidak ditemukan di file .env! Harap periksa file .env Anda.")

# Inisialisasi Bot
bot = telebot.TeleBot(BOT_TOKEN)

# Teks tampilan Banner / Menu Utama
BANNER_TEXT = (
    "Selamat datang di Amir Khan! 👋\n\n"
    "Terdapat beberapa perintah yang dapat Anda gunakan:\n"
    "1. /banner - Menampilkan banner dan menu utama\n"
    "2. /buy <option> - Membuat pesanan layanan\n"
    "3. /status <queue> - Cek status antrean pesanan\n"
    "4. /cancel <queue> - Membatalkan antrean pesanan\n\n"
    "--- OPSI PEMESANAN (/buy) ---\n"
    "Pilih opsi saat menggunakan /buy:\n"
    "1. Print Dokumen / Gambar\n"
    "2. Membuat Undangan\n"
    "3. Jasa Lain (Akan di-review terlebih dahulu)"
)

# Handler untuk perintah /start dan /banner
@bot.message_handler(commands=['start', 'banner'])
def send_banner(message):
    bot.reply_to(message, BANNER_TEXT)

# Handler untuk perintah /buy
@bot.message_handler(commands=['buy'])
def handle_buy(message):
    # Mengambil argumen setelah /buy (misal: /buy 1)
    args = message.text.split()[1:]
    
    if not args:
        response = (
            "Silakan pilih opsi layanan dengan format: `/buy <opsi>`\n\n"
            "Pilihan Opsi:\n"
            "1️⃣ `/buy 1` - Print Dokumen / Gambar\n"
            "2️⃣ `/buy 2` - Membuat Undangan\n"
            "3️⃣ `/buy 3` - Jasa Lain (Akan di-review)"
        )
        bot.reply_to(message, response, parse_mode="Markdown")
        return

    option = args[0]
    if option == '1':
        bot.reply_to(
            message, 
            "📄 *Anda memilih: Print Dokumen / Gambar*\n\n"
            "Silakan kirimkan berkas (.pdf, .png, .jpg) yang ingin dicetak beserta catatan spesifikasinya.",
            parse_mode="Markdown"
        )
    elif option == '2':
        bot.reply_to(
            message, 
            "💌 *Anda memilih: Membuat Undangan*\n\n"
            "Silakan kirimkan detail/deskripsi desain undangan yang ingin dibuat.",
            parse_mode="Markdown"
        )
    elif option == '3':
        bot.reply_to(
            message, 
            "🛠️ *Anda memilih: Jasa Lain*\n\n"
            "Silakan jelaskan kebutuhan jasa yang Anda inginkan. Pesanan ini akan di-review terlebih dahulu oleh Pak Amir.",
            parse_mode="Markdown"
        )
    else:
        bot.reply_to(message, "❌ Opsi tidak valid! Gunakan `/buy 1`, `/buy 2`, atau `/buy 3`.", parse_mode="Markdown")

# Handler pendukung perintah /status dan /cancel (Placeholder)
@bot.message_handler(commands=['status'])
def handle_status(message):
    args = message.text.split()[1:]
    if not args:
        bot.reply_to(message, "Gunakan format: `/status <queue_id>`", parse_mode="Markdown")
    else:
        queue_id = args[0]
        bot.reply_to(message, f"🔍 Memeriksa status untuk Antrean ID: *{queue_id}*...", parse_mode="Markdown")

@bot.message_handler(commands=['cancel'])
def handle_cancel(message):
    args = message.text.split()[1:]
    if not args:
        bot.reply_to(message, "Gunakan format: `/cancel <queue_id>`", parse_mode="Markdown")
    else:
        queue_id = args[0]
        bot.reply_to(message, f"⚠️ Memproses pembatalan untuk Antrean ID: *{queue_id}*...", parse_mode="Markdown")

# Jalankan Bot
if __name__ == '__main__':
    print("Bot Amir Khan sedang berjalan...")
    bot.infinity_polling()