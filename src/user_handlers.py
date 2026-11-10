import os
from telebot import TeleBot
from database import create_order, get_order_details_for_user
from PIL import Image
from pypdf import PdfReader, PdfWriter

ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID")
user_states = {}

BANNER_TEXT = (
    "Selamat datang di Amir Khan! 👋\n\n"
    "Terdapat beberapa perintah yang dapat Anda gunakan:\n"
    "1. /banner - Menampilkan banner dan menu utama\n"
    "2. /buy <option> - Membuat pesanan layanan\n"
    "3. /status <queue> - Cek status antrean pesanan\n"
    "4. /cancel <queue> - Membatalkan antrean pesanan\n\n"
    "--- OPSI PEMESANAN (/buy) ---\n"
    "1. Print Dokumen / Gambar\n"
    "2. Membuat Undangan\n"
    "3. Jasa Lain (Akan di-review)"
)

def register_user_handlers(bot: TeleBot):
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
            user_states[user_id] = "waiting_for_file"
            bot.reply_to(
                message,
                "📄 *Anda memilih: Print Dokumen / Gambar*\n\n"
                "Silakan unggah file berkas **.pdf, .jpg, .jpeg, atau .png**.",
                parse_mode="Markdown"
            )
        elif option == '2':
            user_states.pop(user_id, None)
            bot.reply_to(message, "💌 *Anda memilih: Membuat Undangan* (Segera hadir)", parse_mode="Markdown")
        elif option == '3':
            user_states.pop(user_id, None)
            bot.reply_to(message, "🛠️ *Anda memilih: Jasa Lain* (Akan di-review)", parse_mode="Markdown")
        else:
            bot.reply_to(message, "❌ Opsi tidak valid! Gunakan `/buy 1`, `/buy 2`, atau `/buy 3`.", parse_mode="Markdown")

    @bot.message_handler(content_types=['document', 'photo'])
    def handle_incoming_file(message):
        user_id = message.from_user.id
        
        if user_states.get(user_id) == "waiting_for_file":
            try:
                file_info = None
                file_name = ""
                
                if message.content_type == 'document':
                    file_info = bot.get_file(message.document.file_id)
                    file_name = message.document.file_name
                elif message.content_type == 'photo':
                    file_info = bot.get_file(message.photo[-1].file_id)
                    file_name = f"photo_{user_id}.jpg"
                
                ext = os.path.splitext(file_name)[1].lower()
                if ext not in ['.pdf', '.jpg', '.jpeg', '.png']:
                    bot.reply_to(message, "❌ Format file tidak didukung! Gunakan .pdf, .jpg, .jpeg, atau .png", parse_mode="Markdown")
                    return
                
                os.makedirs("downloads", exist_ok=True)
                local_file_path = os.path.join("downloads", f"{user_id}_{file_name}")
                
                # Unduh file mentah dari Telegram
                downloaded_file = bot.download_file(file_info.file_path)
                with open(local_file_path, 'wb') as f:
                    f.write(downloaded_file)
                
                # --- PROSES KOMPRESI OTOMATIS BERDASARKAN EKSTENSI ---
                if ext in ['.jpg', '.jpeg', '.png']:
                    # Kompres gambar dan timpa file dengan hasil kompresi
                    compress_image(local_file_path, local_file_path, quality=60)
                elif ext == '.pdf':
                    # Kompres dokumen PDF
                    compress_pdf(local_file_path, local_file_path)
                # ----------------------------------------------------
                
                username = message.from_user.username or "Tanpa Username"
                queue_id = create_order(user_id, username, "Print Dokumen / Gambar", local_file_path)
                user_states.pop(user_id, None)
                
                bot.reply_to(
                    message,
                    f"✅ *File Berhasil Diunggah & Dikompres!*\n\n"
                    f"📁 File: `{file_name}`\n"
                    f"🔑 Queue ID: `{queue_id}`\n\n"
                    f"Gunakan `/status {queue_id}` untuk memantau pesanan.",
                    parse_mode="Markdown"
                )
                
                if ADMIN_CHAT_ID:
                    admin_msg = (
                        f"🔔 *PESANAN BARU MASUK (KOMPRESI AKTIF)*\n\n"
                        f"🔑 ID: `{queue_id}`\n"
                        f"👤 User: @{username} (ID: `{user_id}`)\n"
                        f"📦 Layanan: Print Dokumen / Gambar"
                    )
                    with open(local_file_path, 'rb') as doc_file:
                        bot.send_document(ADMIN_CHAT_ID, doc_file, caption=admin_msg, parse_mode="Markdown")
                        
            except Exception as e:
                bot.reply_to(message, f"❌ Terjadi kesalahan saat memproses file: {e}")

    # Handler Cek Status oleh Klien (/status <queue_id>)
    @bot.message_handler(commands=['status'])
    def handle_status(message):
        args = message.text.split()[1:]
        if not args:
            bot.reply_to(message, "⚠️ Gunakan format: `/status <queue_id>`", parse_mode="Markdown")
            return
            
        queue_id = args[0]
        order = get_order_details_for_user(queue_id)
        
        if not order:
            bot.reply_to(message, f"❌ Queue ID `{queue_id}` tidak ditemukan di sistem.", parse_mode="Markdown")
            return
            
        layanan, status, pickup_date, pickup_location, created_at = order
        
        status_descriptions = {
            'queue': 'Antrean Masuk (Menunggu Persetujuan Admin)',
            'unpaid': 'Menunggu Pembayaran (Silakan Scan QR Code)',
            'working': 'Sedang Dikerjakan oleh Pak Amir',
            'done': 'Selesai & Siap Diambil'
        }
        
        status_text = status_descriptions.get(status, status.upper())
        
        response = (
            f"🔍 *STATUS PESANAN ANDA*\n\n"
            f"🔑 Queue ID: `{queue_id}`\n"
            f"📦 Layanan: {layanan}\n"
            f"📌 Status: *{status_text}*\n"
            f"⏰ Dibuat pada: {created_at}\n"
        )
        
        if status == 'done' and pickup_date and pickup_location:
            response += (
                f"\n📅 *Tanggal Pengambilan:* `{pickup_date}`\n"
                f"📍 *Tempat Pengambilan:* `{pickup_location}`\n"
            )
            
        bot.reply_to(message, response, parse_mode="Markdown")

def compress_image(input_path, output_path, quality=60):
    """Mengompres file gambar (jpg, jpeg, png) dengan mengurangi kualitasnya"""
    try:
        img = Image.open(input_path)
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        img.save(output_path, "JPEG", optimize=True, quality=quality)
        return True
    except Exception as e:
        print(f"Gagal kompres gambar: {e}")
        return False

def compress_pdf(input_path, output_path):
    """Mengompres file PDF dengan menghapus metadata dan mengoptimalkan objek"""
    try:
        reader = PdfReader(input_path)
        writer = PdfWriter()

        for page in reader.pages:
            writer.add_page(page)

        writer.compress_identical_objects()

        with open(output_path, "wb") as f_out:
            writer.write(f_out)
        return True
    except Exception as e:
        print(f"Gagal kompres PDF: {e}")
        return False