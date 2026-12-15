import os
import qrcode
from telebot import TeleBot
from database import (
    get_orders_by_status,
    get_order_by_queue_id,
    set_order_unpaid,
    set_order_done,
    set_order_rejected,
)

ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID")
BASE_URL = os.getenv("BASE_URL", "https://otomasi-bot-layanan-pelanggan-umkm-production.up.railway.app")

def register_admin_handlers(bot: TeleBot):
    @bot.message_handler(commands=['list'])
    def handle_admin_list(message):
        if ADMIN_CHAT_ID and str(message.from_user.id) != str(ADMIN_CHAT_ID):
            bot.reply_to(message, "❌ Anda tidak memiliki hak akses sebagai admin.")
            return
            
        args = message.text.split()[1:]
        if not args or args[0] not in ['1', '2', '3', '4', '5']:
            bot.reply_to(
                message,
                "⚠️ Format salah! Gunakan:\n"
                "• `/list 1` - Antrean Masuk (*Queue*)\n"
                "• `/list 2` - Menunggu Pembayaran (*Unpaid*)\n"
                "• `/list 3` - Sedang Dikerjakan (*Working*)\n"
                "• `/list 4` - Selesai (*Done*)\n"
                "• `/list 5` - Ditolak (*Rejected*)",
                parse_mode="Markdown"
            )
            return
        
        option = args[0]
        status_mapping = {
            '1': 'queue', 
            '2': 'unpaid', 
            '3': 'working', 
            '4': 'done',
            '5': 'rejected'
        }
        target_status = status_mapping[option]
        
        orders = get_orders_by_status(target_status)
        
        if not orders:
            bot.reply_to(message, f"📭 Tidak ada pesanan dengan status *{target_status.upper()}*.", parse_mode="Markdown")
            return
        
        response_text = f"📋 *DAFTAR PESANAN ({target_status.upper()})*\n\n"
        for row in orders:
            q_id, uname, layanan, created = row
            response_text += (
                f"🔑 ID: `{q_id}`\n"
                f"👤 Pemesan: @{uname}\n"
                f"📦 Layanan: {layanan}\n"
                f"📌 Status: `{target_status.upper()}`\n"
                f"⏰ Waktu: {created}\n"
                f"-------------------------\n"
            )
        
        bot.reply_to(message, response_text, parse_mode="Markdown")

    @bot.message_handler(commands=['accept'])
    def handle_admin_accept(message):
        if ADMIN_CHAT_ID and str(message.from_user.id) != str(ADMIN_CHAT_ID):
            bot.reply_to(message, "❌ Anda tidak memiliki hak akses sebagai admin.")
            return
            
        args = message.text.split()[1:]
        if not args:
            bot.reply_to(message, "⚠️ Format salah! Gunakan format:\n`/accept <queue_id>`", parse_mode="Markdown")
            return
            
        queue_id = args[0]
        order = get_order_by_queue_id(queue_id)
        if not order:
            bot.reply_to(message, f"❌ Queue ID `{queue_id}` tidak ditemukan di database.", parse_mode="Markdown")
            return
            
        user_id, username, layanan = order
        success, payment_token = set_order_unpaid(queue_id)
        
        if success:
            pay_url = f"{BASE_URL}/pay/{payment_token}"
            os.makedirs("downloads", exist_ok=True)
            qr_path = os.path.join("downloads", f"qr_{queue_id}.png")
            img = qrcode.make(pay_url)
            img.save(qr_path)
            
            bot.reply_to(
                message,
                f"✅ *Pesanan Diterima (Status: UNPAID)*\n\n"
                f"🔑 Queue ID: `{queue_id}`\n"
                f"🔗 Webhook URL: `{pay_url}`\n\n"
                f"QR Code pembayaran telah dikirim ke chat pelanggan.",
                parse_mode="Markdown"
            )
            
            with open(qr_path, 'rb') as qr_file:
                bot.send_photo(
                    user_id,
                    qr_file,
                    caption=(
                        f"💳 *TAGIHAN PEMBAYARAN - AMIR KHAN*\n\n"
                        f"Pesanan Anda (`{queue_id}`) telah disetujui oleh Pak Amir.\n"
                        f"Silakan scan QR code di atas atau kunjungi tautan berikut untuk melakukan pembayaran:\n"
                        f"{pay_url}\n\n"
                        f"Status pesanan Anda akan otomatis berubah menjadi *WORKING* setelah Anda mengakses tautan tersebut."
                    ),
                    parse_mode="Markdown"
                )
        else:
            bot.reply_to(message, f"❌ Gagal memperbarui status pesanan.", parse_mode="Markdown")

    # Fitur Admin: /finish <queue_id> <tanggal> <tempat>
    @bot.message_handler(commands=['finish'])
    def handle_admin_finish(message):
        if ADMIN_CHAT_ID and str(message.from_user.id) != str(ADMIN_CHAT_ID):
            bot.reply_to(message, "❌ Anda tidak memiliki hak akses sebagai admin.")
            return
            
        args = message.text.split(maxsplit=3)
        if len(args) < 4:
            bot.reply_to(
                message,
                "⚠️ Format salah! Gunakan format:\n"
                "`/finish <queue_id> <tanggal> <tempat>`\n\n"
                "Contoh:\n`/finish c75f6451-3632 2026-10-30 Toko_Utama`",
                parse_mode="Markdown"
            )
            return
            
        queue_id = args[1]
        pickup_date = args[2]
        pickup_location = args[3]
        
        order = get_order_by_queue_id(queue_id)
        if not order:
            bot.reply_to(message, f"❌ Queue ID `{queue_id}` tidak ditemukan di database.", parse_mode="Markdown")
            return
            
        user_id, username, layanan = order
        success = set_order_done(queue_id, pickup_date, pickup_location)
        
        if success:
            bot.send_message(
                user_id,
                f"🎉 *PESANAN ANDA SELESAI & SIAP DIAMBIL!*\n\n"
                f"🔑 Queue ID: `{queue_id}`\n"
                f"📦 Layanan: {layanan}\n"
                f"📅 Tanggal Pengambilan: *{pickup_date}*\n"
                f"📍 Tempat Pengambilan: *{pickup_location}*\n\n"
                f"Silakan datang sesuai jadwal di atas. Terima kasih telah menggunakan jasa Amir Khan!",
                parse_mode="Markdown"
            )
            
            bot.reply_to(
                message,
                f"✅ *Pesanan Berhasil Diselesaikan!*\n\n"
                f"🔑 Queue ID: `{queue_id}`\n"
                f"📅 Tanggal: {pickup_date}\n"
                f"📍 Tempat: {pickup_location}\n\n"
                f"Notifikasi pengambilan telah dikirim ke pelanggan.",
                parse_mode="Markdown"
            )
        else:
            bot.reply_to(message, f"❌ Gagal memperbarui status pesanan ke Selesai.", parse_mode="Markdown")

    # Fitur Admin: /reject <queue_id> <alasan>
    @bot.message_handler(commands=['reject'])
    def handle_admin_reject(message):
        if ADMIN_CHAT_ID and str(message.from_user.id) != str(ADMIN_CHAT_ID):
            bot.reply_to(message, "❌ Anda tidak memiliki hak akses sebagai admin.")
            return

        args = message.text.split(maxsplit=2)
        if len(args) < 3 or not args[2].strip():
            bot.reply_to(
                message,
                "⚠️ Format salah! Gunakan format:\n"
                "`/reject <queue_id> <alasan>`\n\n"
                "Contoh:\n`/reject c75f6451-3632 File buram, silakan unggah ulang`",
                parse_mode="Markdown"
            )
            return

        queue_id = args[1].strip()
        reject_reason = args[2].strip()

        order = get_order_by_queue_id(queue_id)
        if not order:
            bot.reply_to(message, f"❌ Queue ID `{queue_id}` tidak ditemukan di database.", parse_mode="Markdown")
            return

        user_id, username, layanan = order
        success = set_order_rejected(queue_id, reject_reason)

        if success:
            bot.send_message(
                user_id,
                f"🚫 *PESANAN ANDA DITOLAK*\n\n"
                f"🔑 Queue ID: `{queue_id}`\n"
                f"📦 Layanan: {layanan}\n"
                f"📝 Alasan: *{reject_reason}*\n\n"
                f"Silakan periksa kembali pesanan Anda atau buat pesanan baru dengan `/buy`.",
                parse_mode="Markdown"
            )

            bot.reply_to(
                message,
                f"✅ *Pesanan Berhasil Ditolak!*\n\n"
                f"🔑 Queue ID: `{queue_id}`\n"
                f"👤 Pemesan: @{username}\n"
                f"📝 Alasan: {reject_reason}\n\n"
                f"Notifikasi penolakan telah dikirim ke pelanggan.",
                parse_mode="Markdown"
            )
        else:
            bot.reply_to(message, "❌ Gagal memperbarui status pesanan menjadi rejected.", parse_mode="Markdown")