import os
from telebot import TeleBot
from database import get_orders_by_status

ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID")

def register_admin_handlers(bot: TeleBot):
    @bot.message_handler(commands=['list'])
    def handle_admin_list(message):
        # Validasi keamanan hak akses admin
        if ADMIN_CHAT_ID and str(message.from_user.id) != str(ADMIN_CHAT_ID):
            bot.reply_to(message, "❌ Anda tidak memiliki hak akses sebagai admin.")
            return
            
        args = message.text.split()[1:]
        if not args or args[0] not in ['1', '2', '3']:
            bot.reply_to(
                message,
                "⚠️ Format salah! Gunakan:\n"
                "• `/list 1` - Antrean Masuk (*Queue*)\n"
                "• `/list 2` - Sedang Dikerjakan (*Working*)\n"
                "• `/list 3` - Selesai (*Done*)",
                parse_mode="Markdown"
            )
            return
        
        option = args[0]
        status_mapping = {'1': 'queue', '2': 'working', '3': 'done'}
        target_status = status_mapping[option]
        
        orders = get_orders_by_status(target_status)
        
        if not orders:
            bot.reply_to(message, f"📭 Tidak ada pesanan dengan status *{target_status.upper()}*.", parse_mode="Markdown")
            return
        
        response_text = f"📋 *DAFTAR PESANAN ({target_status.upper()})*\n\n"
        for row in orders:
            q_id, uname, layanan, created = row
            response_text += f"🔑 ID: `{q_id}`\n👤 Pemesan: @{uname}\n📦 Layanan: {layanan}\n⏰ Waktu: {created}\n-------------------------\n"
        
        bot.reply_to(message, response_text, parse_mode="Markdown")