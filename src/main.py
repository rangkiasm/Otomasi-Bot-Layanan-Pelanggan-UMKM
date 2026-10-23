import os
from dotenv import load_dotenv
import telebot
from database import init_db, create_order

load_dotenv("../.env")
BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN tidak ditemukan di file .env!")

bot = telebot.TeleBot(BOT_TOKEN)

# Inisialisasi database SQLite
init_db()

# Dictionary sementara untuk mencatat state user (siapa yang sedang /buy 1)
user_states = {}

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

@bot.message_handler(commands=['start', 'banner'])
def send_banner(message):
    bot.reply_to(message, BANNER_TEXT)

@bot.message_handler(commands=['buy'])
def handle_buy(message):
    args = message.text.split()[1:]
    user_id = message.from_user.id
    
    if not args:
        bot.reply_to(message, "Silakan pilih opsi layanan: `/buy 1`, `/buy 2`, atau `/buy 3`", parse_mode="Markdown")
        return
    
    option = args[0]
    
    if option == '1':
        # Set state user menjadi menunggu file
        user_states[user_id] = "waiting_for_file"
        bot.reply_to(
            message,
            "📄 *Anda memilih: Print Dokumen / Gambar*\n\n"
            "Silakan unggah file Anda dengan ekstensi **.pdf, .jpg, .jpeg, atau .png**.",
            parse_mode="Markdown"
        )
    elif option == '2':
        user_states.pop(user_id, None)
        bot.reply_to(message, "💌 *Anda memilih: Membuat Undangan*\nFitur ini akan segera hadir.", parse_mode="Markdown")
    elif option == '3':
        user_states.pop(user_id, None)
        bot.reply_to(message, "🛠️ *Anda memilih: Jasa Lain*\nFitur ini akan di-review terlebih dahulu.", parse_mode="Markdown")
    else:
        bot.reply_to(message, "❌ Opsi tidak valid! Gunakan `/buy 1`, `/buy 2`, atau `/buy 3`.", parse_mode="Markdown")

# Handler untuk menerima file dokumen atau foto dari user yang memilih opsi 1
@bot.message_handler(content_types=['document', 'photo'])
def handle_incoming_file(message):
    user_id = message.from_user.id
    
    # Cek apakah user sedang berada di state menunggu file untuk opsi 1
    if user_states.get(user_id) == "waiting_for_file":
        try:
            file_info = None
            file_name = ""
            
            if message.content_type == 'document':
                file_info = bot.get_file(message.document.file_id)
                file_name = message.document.file_name
            elif message.content_type == 'photo':
                # Ambil foto dengan kualitas/resolusi tertinggi (index terakhir)
                file_info = bot.get_file(message.photo[-1].file_id)
                file_name = f"photo_{user_id}.jpg"
            
            # Validasi ekstensi file (.pdf, .jpg, .jpeg, .png)
            ext = os.path.splitext(file_name)[1].lower()
            if ext not in ['.pdf', '.jpg', '.jpeg', '.png']:
                bot.reply_to(message, "❌ Format file tidak didukung! Harap unggah file berformat **.pdf, .jpg, .jpeg, atau .png**.", parse_mode="Markdown")
                return
            
            # Buat folder 'downloads' di server jika belum ada
            os.makedirs("downloads", exist_ok=True)
            local_file_path = os.path.join("downloads", f"{user_id}_{file_name}")
            
            # Unduh file dari server Telegram dan simpan ke server lokal
            downloaded_file = bot.download_file(file_info.file_path)
            with open(local_file_path, 'wb') as f:
                f.write(downloaded_file)
            
            # Simpan data ke database SQLite & dapatkan UUID Queue ID
            username = message.from_user.username or "Tanpa Username"
            queue_id = create_order(user_id, username, "Print Dokumen / Gambar", local_file_path)
            
            # Reset state user setelah selesai
            user_states.pop(user_id, None)
            
            bot.reply_to(
                message,
                f"✅ *File Berhasil Disimpan di Server!*\n\n"
                f"📁 Nama File: `{file_name}`\n"
                f"🔑 Queue ID Anda: `{queue_id}`\n\n"
                f"Gunakan perintah `/status {queue_id}` untuk mengecek status antrean Anda.",
                parse_mode="Markdown"
            )
            
        except Exception as e:
            bot.reply_to(message, f"❌ Terjadi kesalahan saat memproses file: {e}")
    else:
        bot.reply_to(message, "Silakan ketik `/buy 1` terlebih dahulu sebelum mengunggah file.", parse_mode="Markdown")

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

if __name__ == '__main__':
    print("Bot Amir Khan dengan SQLite & File Uploader aktif...")
    bot.infinity_polling()