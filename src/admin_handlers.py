import os
import qrcode
from telebot import TeleBot
from database import get_orders_by_status, get_order_by_queue_id, set_order_unpaid

ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID")
BASE_URL = os.getenv("BASE_URL", "http://localhost:5000")

def register_admin_handlers(bot: TeleBot):
    @bot.message_handler(commands=['list'])
    def handle_admin_list(message):
        if ADMIN_CHAT_ID and str(message.from_user.id) != str(ADMIN_CHAT_ID):
            bot.reply_to(message, "❌ Anda tidak memiliki hak akses sebagai admin.")
            return
            
        args = message.text.split()[1:]
        # Mendukung opsi 1, 2, 3, dan 4
        if not args or args[0] not in ['1', '2', '3', '4']:
            bot.reply_to(
                message,
                "⚠️ Format salah! Gunakan:\n"
                "• `/list 1` - Antrean Masuk (*Queue*)\n"
                "• `/list 2` - Menunggu Pembayaran (*Unpaid*)\n"
                "• `/list 3` - Sedang Dikerjakan (*Working*)\n"
                "• `/list 4` - Selesai (*Done*)",
                parse_mode="Markdown"
            )
            return
        
        option = args[0]
        status_mapping = {
            '1': 'queue', 
            '2': 'unpaid', 
            '3': 'working', 
            '4': 'done'
        }
        target_status = status_mapping[option]
        
        orders = get_orders_by_status(target_status)
        print(orders)
        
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
        
        bot.reply_to(message, response_text,parse_mode="Markdown")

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
        
        # Ubah status ke unpaid dan buat token pembayaran unik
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