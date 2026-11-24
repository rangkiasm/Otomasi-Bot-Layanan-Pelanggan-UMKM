import os
from telebot import TeleBot, types
from database import (
    create_order,
    get_order_details_for_user,
    get_orders_by_user,
)
from PIL import Image
from pypdf import PdfReader, PdfWriter

ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID")
user_states = {}

BANNER_TEXT = (
    "Selamat datang di *Amir Khan*! 👋\n\n"
    "Pilih tombol di bawah ini untuk memesan atau mengecek pesanan Anda dengan mudah:\n"
    "• *🛒 Pesan Layanan* — Pilih jenis cetakan dan unggah file\n"
    "• *🔍 Cek Status* — Lihat progres atau jadwal pengambilan pesanan\n"
    "• *📋 Menu Utama* — Tampilkan panduan ini lagi\n\n"
    "*(Perintah teks seperti `/buy 1` dan `/status <id>` juga tetap bisa digunakan.)*"
)


def main_reply_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row(types.KeyboardButton("🛒 Pesan Layanan"), types.KeyboardButton("🔍 Cek Status"))
    markup.row(types.KeyboardButton("📋 Menu Utama"))
    return markup


def service_inline_keyboard():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("📄 Print Dokumen / Gambar", callback_data="service_1"),
        types.InlineKeyboardButton("💌 Membuat Undangan", callback_data="service_2"),
        types.InlineKeyboardButton("🛠️ Jasa Lain (Akan di-review)", callback_data="service_3"),
    )
    return markup


def start_service_option(bot: TeleBot, chat_id: int, user_id: int, option: str):
    if option == "1":
        user_states[user_id] = "waiting_for_file"
        bot.send_message(
            chat_id,
            "📄 *Anda memilih: Print Dokumen / Gambar*\n\n"
            "Silakan kirim file *.pdf, .jpg, .jpeg, atau .png* (maksimal 1 GB) langsung di chat ini.",
            parse_mode="Markdown",
            reply_markup=main_reply_keyboard(),
        )
    elif option == "2":
        user_states.pop(user_id, None)
        bot.send_message(
            chat_id,
            "💌 *Anda memilih: Membuat Undangan*\n\n"
            "Layanan ini segera hadir. Silakan pilih layanan lain atau hubungi admin.",
            parse_mode="Markdown",
            reply_markup=main_reply_keyboard(),
        )
    elif option == "3":
        user_states.pop(user_id, None)
        bot.send_message(
            chat_id,
            "🛠️ *Anda memilih: Jasa Lain*\n\n"
            "Permintaan jasa khusus akan di-review terlebih dahulu oleh admin.",
            parse_mode="Markdown",
            reply_markup=main_reply_keyboard(),
        )
    else:
        bot.send_message(
            chat_id,
            "❌ Pilihan tidak dikenal. Silakan pilih layanan melalui tombol di bawah:",
            parse_mode="Markdown",
            reply_markup=service_inline_keyboard(),
        )


def format_status_message(queue_id: str, order_row):
    layanan, status, pickup_date, pickup_location, reject_reason, created_at = order_row

    status_descriptions = {
        "queue": "Antrean Masuk (Menunggu Persetujuan Admin)",
        "unpaid": "Menunggu Pembayaran (Silakan Scan QR Code)",
        "working": "Sedang Dikerjakan oleh Pak Amir",
        "done": "Selesai & Siap Diambil",
        "rejected": "Ditolak oleh Admin",
    }

    status_text = status_descriptions.get(status, status.upper())

    response = (
        f"🔍 *STATUS PESANAN ANDA*\n\n"
        f"🔑 Queue ID: `{queue_id}`\n"
        f"📦 Layanan: {layanan}\n"
        f"📌 Status: *{status_text}*\n"
        f"⏰ Dibuat pada: {created_at}\n"
    )

    if status == "done" and pickup_date and pickup_location:
        response += (
            f"\n📅 *Tanggal Pengambilan:* `{pickup_date}`\n"
            f"📍 *Tempat Pengambilan:* `{pickup_location}`\n"
        )
    elif status == "rejected" and reject_reason:
        response += f"\n📝 *Alasan Penolakan:* `{reject_reason}`\n"

    return response


def send_user_orders_picker(bot: TeleBot, chat_id: int, user_id: int):
    orders = get_orders_by_user(user_id, limit=5)
    if not orders:
        user_states[user_id] = "waiting_for_status_id"
        bot.send_message(
            chat_id,
            "📭 Anda belum memiliki riwayat pesanan.\n"
            "Ketik Queue ID secara manual jika ingin mengecek ID tertentu, atau tekan *🛒 Pesan Layanan* untuk mulai memesan.",
            parse_mode="Markdown",
            reply_markup=main_reply_keyboard(),
        )
        return

    user_states[user_id] = "waiting_for_status_id"
    markup = types.InlineKeyboardMarkup(row_width=1)
    for q_id, layanan, status, _ in orders:
        short_id = q_id[:8]
        markup.add(
            types.InlineKeyboardButton(
                f"🔎 {short_id}... | {layanan} [{status.upper()}]",
                callback_data=f"status_{q_id}",
            )
        )

    bot.send_message(
        chat_id,
        "🔍 *Pilih pesanan di bawah untuk melihat statusnya*, atau ketik Queue ID langsung:",
        parse_mode="Markdown",
        reply_markup=markup,
    )


def register_user_handlers(bot: TeleBot):
    @bot.message_handler(commands=["start", "banner"])
    def send_banner(message):
        user_states.pop(message.from_user.id, None)
        bot.reply_to(
            message,
            BANNER_TEXT,
            parse_mode="Markdown",
            reply_markup=main_reply_keyboard(),
        )

    @bot.message_handler(commands=["buy"])
    def handle_buy(message):
        args = message.text.split()[1:]
        user_id = message.from_user.id

        if not args:
            bot.reply_to(
                message,
                "🛒 *Silakan pilih layanan yang ingin dipesan:*",
                parse_mode="Markdown",
                reply_markup=service_inline_keyboard(),
            )
            return

        start_service_option(bot, message.chat.id, user_id, args[0])

    @bot.callback_query_handler(func=lambda call: call.data.startswith("service_"))
    def handle_service_callback(call):
        option = call.data.split("_", 1)[1]
        bot.answer_callback_query(call.id)
        start_service_option(bot, call.message.chat.id, call.from_user.id, option)

    @bot.callback_query_handler(func=lambda call: call.data.startswith("status_"))
    def handle_status_callback(call):
        queue_id = call.data.split("_", 1)[1]
        bot.answer_callback_query(call.id)
        order = get_order_details_for_user(queue_id)
        if not order:
            bot.send_message(
                call.message.chat.id,
                f"❌ Queue ID `{queue_id}` tidak ditemukan di sistem.",
                parse_mode="Markdown",
            )
            return

        bot.send_message(
            call.message.chat.id,
            format_status_message(queue_id, order),
            parse_mode="Markdown",
            reply_markup=main_reply_keyboard(),
        )

    @bot.message_handler(commands=["status"])
    def handle_status(message):
        args = message.text.split()[1:]
        if not args:
            send_user_orders_picker(bot, message.chat.id, message.from_user.id)
            return

        queue_id = args[0].strip()
        order = get_order_details_for_user(queue_id)
        if not order:
            bot.reply_to(
                message,
                f"❌ Queue ID `{queue_id}` tidak ditemukan di sistem.",
                parse_mode="Markdown",
            )
            return

        bot.reply_to(
            message,
            format_status_message(queue_id, order),
            parse_mode="Markdown",
            reply_markup=main_reply_keyboard(),
        )

    @bot.message_handler(content_types=["text"])
    def handle_text_buttons_and_inputs(message):
        text = (message.text or "").strip()
        user_id = message.from_user.id

        if text == "🛒 Pesan Layanan":
            user_states.pop(user_id, None)
            bot.reply_to(
                message,
                "🛒 *Silakan pilih layanan yang ingin dipesan:*",
                parse_mode="Markdown",
                reply_markup=service_inline_keyboard(),
            )
            return

        if text == "🔍 Cek Status":
            send_user_orders_picker(bot, message.chat.id, user_id)
            return

        if text == "📋 Menu Utama":
            user_states.pop(user_id, None)
            bot.reply_to(
                message,
                BANNER_TEXT,
                parse_mode="Markdown",
                reply_markup=main_reply_keyboard(),
            )
            return

        if user_states.get(user_id) == "waiting_for_status_id":
            order = get_order_details_for_user(text)
            user_states.pop(user_id, None)
            if not order:
                bot.reply_to(
                    message,
                    f"❌ Queue ID `{text}` tidak ditemukan di sistem.",
                    parse_mode="Markdown",
                    reply_markup=main_reply_keyboard(),
                )
                return

            bot.reply_to(
                message,
                format_status_message(text, order),
                parse_mode="Markdown",
                reply_markup=main_reply_keyboard(),
            )

    @bot.message_handler(content_types=["document", "photo"])
    def handle_incoming_file(message):
        user_id = message.from_user.id

        if user_states.get(user_id) == "waiting_for_file":
            try:
                file_info = None
                file_name = ""
                file_size = 0

                if message.content_type == "document":
                    file_info = bot.get_file(message.document.file_id)
                    file_name = message.document.file_name
                    file_size = message.document.file_size
                elif message.content_type == "photo":
                    photo = message.photo[-1]
                    file_info = bot.get_file(photo.file_id)
                    file_name = f"photo_{user_id}.jpg"
                    file_size = photo.file_size

                MAX_FILE_SIZE = 1 * 1024 * 1024 * 1024
                if file_size and file_size > MAX_FILE_SIZE:
                    bot.reply_to(
                        message,
                        "❌ *Ukuran File Terlalu Besar!*\n\n"
                        "Maaf, batas maksimal ukuran file yang dapat diunggah adalah **1 GB**.",
                        parse_mode="Markdown",
                    )
                    return

                ext = os.path.splitext(file_name)[1].lower()
                if ext not in [".pdf", ".jpg", ".jpeg", ".png"]:
                    bot.reply_to(
                        message,
                        "❌ Format file tidak didukung! Gunakan .pdf, .jpg, .jpeg, atau .png",
                        parse_mode="Markdown",
                    )
                    return

                os.makedirs("downloads", exist_ok=True)
                local_file_path = os.path.join("downloads", f"{user_id}_{file_name}")

                downloaded_file = bot.download_file(file_info.file_path)
                with open(local_file_path, "wb") as f:
                    f.write(downloaded_file)

                pdf_info_text = ""
                if ext in [".jpg", ".jpeg", ".png"]:
                    compress_image(local_file_path, local_file_path, quality=60)
                elif ext == ".pdf":
                    compress_pdf(local_file_path, local_file_path)

                    try:
                        reader = PdfReader(local_file_path)
                        total_pages = len(reader.pages)

                        price_bw = total_pages * 500
                        price_color = total_pages * 1500

                        pdf_info_text = (
                            f"\n📊 *Estimasi Dokumen PDF:*\n"
                            f"• Total Halaman: `{total_pages} Halaman`\n"
                            f"• Cetak Hitam Putih (BW): `Rp {price_bw:,}`\n"
                            f"• Cetak Berwarna (Color): `Rp {price_color:,}`\n"
                        )
                    except Exception as pdf_err:
                        print(f"Gagal membaca halaman PDF: {pdf_err}")

                username = message.from_user.username or "Tanpa Username"
                queue_id = create_order(
                    user_id, username, "Print Dokumen / Gambar", local_file_path
                )
                user_states.pop(user_id, None)

                quick_status_markup = types.InlineKeyboardMarkup()
                quick_status_markup.add(
                    types.InlineKeyboardButton(
                        "🔍 Cek Status Pesanan Ini", callback_data=f"status_{queue_id}"
                    )
                )

                bot.reply_to(
                    message,
                    f"✅ *File Berhasil Diunggah & Dikompres!*\n\n"
                    f"📁 File: `{file_name}`\n"
                    f"🔑 Queue ID: `{queue_id}`"
                    f"{pdf_info_text}\n"
                    f"Tekan tombol di bawah atau gunakan `/status {queue_id}` untuk memantau pesanan.",
                    parse_mode="Markdown",
                    reply_markup=quick_status_markup,
                )

                if ADMIN_CHAT_ID:
                    admin_msg = (
                        f"🔔 *PESANAN BARU MASUK!*\n\n"
                        f"🔑 ID: `{queue_id}`\n"
                        f"👤 User: @{username} (ID: `{user_id}`)\n"
                        f"📦 Layanan: Print Dokumen / Gambar"
                        f"{pdf_info_text}"
                    )
                    with open(local_file_path, "rb") as doc_file:
                        bot.send_document(
                            ADMIN_CHAT_ID, doc_file, caption=admin_msg, parse_mode="Markdown"
                        )

            except Exception as e:
                bot.reply_to(message, f"❌ Terjadi kesalahan saat memproses file: {e}")


def compress_image(input_path, output_path, quality=60):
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