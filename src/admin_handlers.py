import os
import qrcode
from telebot import TeleBot, types
from database import (
    get_orders_by_status,
    get_order_by_queue_id,
    set_order_unpaid,
    set_order_done,
    set_order_rejected,
)

ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID")
BASE_URL = os.getenv(
    "BASE_URL",
    "https://otomasi-bot-layanan-pelanggan-umkm-production.up.railway.app",
)

# Menyimpan state lanjutan admin per admin_user_id:
# contoh: {"action": "reject", "queue_id": "abc-123"} atau {"action": "finish", "queue_id": "abc-123"}
pending_admin_actions: dict[int, dict[str, str]] = {}

STATUS_BUTTON_MAP = {
    "📥 Queue": "queue",
    "💳 Unpaid": "unpaid",
    "⚙️ Working": "working",
    "✅ Done": "done",
    "🚫 Rejected": "rejected",
}


def _is_admin(message) -> bool:
    if ADMIN_CHAT_ID and str(message.from_user.id) != str(ADMIN_CHAT_ID):
        return False
    return True


def _admin_menu_keyboard() -> types.ReplyKeyboardMarkup:
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        types.KeyboardButton("📥 Queue"),
        types.KeyboardButton("💳 Unpaid"),
        types.KeyboardButton("⚙️ Working"),
        types.KeyboardButton("✅ Done"),
        types.KeyboardButton("🚫 Rejected"),
    )
    return markup


def _order_action_keyboard(queue_id: str, status: str) -> types.InlineKeyboardMarkup | None:
    kb = types.InlineKeyboardMarkup(row_width=2)
    buttons = []

    if status == "queue":
        buttons.append(
            types.InlineKeyboardButton("✅ Terima", callback_data=f"adm_acc:{queue_id}")
        )
        buttons.append(
            types.InlineKeyboardButton("🚫 Tolak", callback_data=f"adm_rej:{queue_id}")
        )
    elif status in ("unpaid", "working"):
        buttons.append(
            types.InlineKeyboardButton("✅ Selesai", callback_data=f"adm_fin:{queue_id}")
        )
        buttons.append(
            types.InlineKeyboardButton("🚫 Tolak", callback_data=f"adm_rej:{queue_id}")
        )

    if not buttons:
        return None

    kb.add(*buttons)
    return kb


def _process_accept_order(bot: TeleBot, chat_id: int, queue_id: str) -> None:
    order = get_order_by_queue_id(queue_id)
    if not order:
        bot.send_message(
            chat_id,
            f"❌ Queue ID `{queue_id}` tidak ditemukan di database.",
            parse_mode="Markdown",
        )
        return

    user_id, username, layanan = order
    success, payment_token = set_order_unpaid(queue_id)

    if success:
        pay_url = f"{BASE_URL}/pay/{payment_token}"
        os.makedirs("downloads", exist_ok=True)
        qr_path = os.path.join("downloads", f"qr_{queue_id}.png")
        img = qrcode.make(pay_url)
        img.save(qr_path)

        bot.send_message(
            chat_id,
            f"✅ *Pesanan Diterima (Status: UNPAID)*\n\n"
            f"🔑 Queue ID: `{queue_id}`\n"
            f"👤 Pemesan: @{username}\n"
            f"🔗 Webhook URL: `{pay_url}`\n\n"
            f"QR Code pembayaran telah dikirim ke chat pelanggan.",
            parse_mode="Markdown",
        )

        with open(qr_path, "rb") as qr_file:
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
                parse_mode="Markdown",
            )
    else:
        bot.send_message(chat_id, "❌ Gagal memperbarui status pesanan.", parse_mode="Markdown")


def _process_finish_order(
    bot: TeleBot, chat_id: int, queue_id: str, pickup_date: str, pickup_location: str
) -> None:
    order = get_order_by_queue_id(queue_id)
    if not order:
        bot.send_message(
            chat_id,
            f"❌ Queue ID `{queue_id}` tidak ditemukan di database.",
            parse_mode="Markdown",
        )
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
            parse_mode="Markdown",
        )
        bot.send_message(
            chat_id,
            f"✅ *Pesanan Berhasil Diselesaikan!*\n\n"
            f"🔑 Queue ID: `{queue_id}`\n"
            f"📅 Tanggal: {pickup_date}\n"
            f"📍 Tempat: {pickup_location}\n\n"
            f"Notifikasi pengambilan telah dikirim ke pelanggan.",
            parse_mode="Markdown",
        )
    else:
        bot.send_message(
            chat_id, "❌ Gagal memperbarui status pesanan ke Selesai.", parse_mode="Markdown"
        )


def _process_reject_order(
    bot: TeleBot, chat_id: int, queue_id: str, reject_reason: str
) -> None:
    order = get_order_by_queue_id(queue_id)
    if not order:
        bot.send_message(
            chat_id,
            f"❌ Queue ID `{queue_id}` tidak ditemukan di database.",
            parse_mode="Markdown",
        )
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
            parse_mode="Markdown",
        )
        bot.send_message(
            chat_id,
            f"✅ *Pesanan Berhasil Ditolak!*\n\n"
            f"🔑 Queue ID: `{queue_id}`\n"
            f"👤 Pemesan: @{username}\n"
            f"📝 Alasan: {reject_reason}\n\n"
            f"Notifikasi penolakan telah dikirim ke pelanggan.",
            parse_mode="Markdown",
        )
    else:
        bot.send_message(
            chat_id,
            "❌ Gagal memperbarui status pesanan menjadi rejected.",
            parse_mode="Markdown",
        )


def _send_orders_by_status(bot: TeleBot, chat_id: int, target_status: str) -> None:
    orders = get_orders_by_status(target_status)

    if not orders:
        bot.send_message(
            chat_id,
            f"📭 Tidak ada pesanan dengan status *{target_status.upper()}*.",
            parse_mode="Markdown",
            reply_markup=_admin_menu_keyboard(),
        )
        return

    bot.send_message(
        chat_id,
        f"📋 *DAFTAR PESANAN ({target_status.upper()})*",
        parse_mode="Markdown",
        reply_markup=_admin_menu_keyboard(),
    )

    for row in orders:
        q_id, uname, layanan, created = row
        card_text = (
            f"🔑 ID: `{q_id}`\n"
            f"👤 Pemesan: @{uname}\n"
            f"📦 Layanan: {layanan}\n"
            f"📌 Status: `{target_status.upper()}`\n"
            f"⏰ Waktu: {created}"
        )
        bot.send_message(
            chat_id,
            card_text,
            parse_mode="Markdown",
            reply_markup=_order_action_keyboard(q_id, target_status),
        )


def register_admin_handlers(bot: TeleBot):
    @bot.message_handler(commands=["admin"])
    def handle_admin_menu(message):
        if not _is_admin(message):
            bot.reply_to(message, "❌ Anda tidak memiliki hak akses sebagai admin.")
            return
        pending_admin_actions.pop(message.from_user.id, None)
        bot.reply_to(
            message,
            "🛠️ *PANEL ADMIN AMIR KHAN*\n\n"
            "Pilih status pesanan pada tombol di bawah atau gunakan perintah:\n"
            "• `/list <1-5>`\n"
            "• `/accept <queue_id>`\n"
            "• `/finish <queue_id> <tanggal> <tempat>`\n"
            "• `/reject <queue_id> <alasan>`",
            parse_mode="Markdown",
            reply_markup=_admin_menu_keyboard(),
        )

    @bot.message_handler(commands=["list"])
    def handle_admin_list(message):
        if not _is_admin(message):
            bot.reply_to(message, "❌ Anda tidak memiliki hak akses sebagai admin.")
            return

        args = message.text.split()[1:]
        if not args or args[0] not in ["1", "2", "3", "4", "5"]:
            bot.reply_to(
                message,
                "⚠️ Format salah! Gunakan:\n"
                "• `/list 1` - Antrean Masuk (*Queue*)\n"
                "• `/list 2` - Menunggu Pembayaran (*Unpaid*)\n"
                "• `/list 3` - Sedang Dikerjakan (*Working*)\n"
                "• `/list 4` - Selesai (*Done*)\n"
                "• `/list 5` - Ditolak (*Rejected*)",
                parse_mode="Markdown",
                reply_markup=_admin_menu_keyboard(),
            )
            return

        status_mapping = {
            "1": "queue",
            "2": "unpaid",
            "3": "working",
            "4": "done",
            "5": "rejected",
        }
        _send_orders_by_status(bot, message.chat.id, status_mapping[args[0]])

    @bot.message_handler(commands=["accept"])
    def handle_admin_accept(message):
        if not _is_admin(message):
            bot.reply_to(message, "❌ Anda tidak memiliki hak akses sebagai admin.")
            return

        args = message.text.split()[1:]
        if not args:
            bot.reply_to(
                message,
                "⚠️ Format salah! Gunakan format:\n`/accept <queue_id>`",
                parse_mode="Markdown",
            )
            return

        _process_accept_order(bot, message.chat.id, args[0])

    @bot.message_handler(commands=["finish"])
    def handle_admin_finish(message):
        if not _is_admin(message):
            bot.reply_to(message, "❌ Anda tidak memiliki hak akses sebagai admin.")
            return

        args = message.text.split(maxsplit=3)
        if len(args) < 4:
            bot.reply_to(
                message,
                "⚠️ Format salah! Gunakan format:\n"
                "`/finish <queue_id> <tanggal> <tempat>`\n\n"
                "Contoh:\n`/finish c75f6451-3632 2026-10-30 Toko_Utama`",
                parse_mode="Markdown",
            )
            return

        _process_finish_order(bot, message.chat.id, args[1], args[2], args[3])

    @bot.message_handler(commands=["reject"])
    def handle_admin_reject(message):
        if not _is_admin(message):
            bot.reply_to(message, "❌ Anda tidak memiliki hak akses sebagai admin.")
            return

        args = message.text.split(maxsplit=2)
        if len(args) < 3 or not args[2].strip():
            bot.reply_to(
                message,
                "⚠️ Format salah! Gunakan format:\n"
                "`/reject <queue_id> <alasan>`\n\n"
                "Contoh:\n`/reject c75f6451-3632 File buram, silakan unggah ulang`",
                parse_mode="Markdown",
            )
            return

        _process_reject_order(bot, message.chat.id, args[1].strip(), args[2].strip())

    @bot.callback_query_handler(func=lambda call: call.data and call.data.startswith("adm_"))
    def handle_admin_callback(call):
        if ADMIN_CHAT_ID and str(call.from_user.id) != str(ADMIN_CHAT_ID):
            bot.answer_callback_query(call.id, "❌ Khusus admin.", show_alert=True)
            return

        parts = call.data.split(":", maxsplit=1)
        if len(parts) != 2:
            bot.answer_callback_query(call.id, "Data tombol tidak valid.")
            return

        action, queue_id = parts[0], parts[1]
        chat_id = call.message.chat.id
        admin_id = call.from_user.id

        if action == "adm_acc":
            bot.answer_callback_query(call.id, "Memproses penerimaan pesanan...")
            _process_accept_order(bot, chat_id, queue_id)

        elif action == "adm_fin":
            pending_admin_actions[admin_id] = {"action": "finish", "queue_id": queue_id}
            bot.answer_callback_query(call.id)
            bot.send_message(
                chat_id,
                f"📅 Masukkan *tanggal* dan *tempat pengambilan* untuk `{queue_id}`\n"
                f"Format: `<tanggal> <tempat>`\n"
                f"Contoh: `2026-12-20 Toko_Utama`",
                parse_mode="Markdown",
            )

        elif action == "adm_rej":
            pending_admin_actions[admin_id] = {"action": "reject", "queue_id": queue_id}
            bot.answer_callback_query(call.id)
            bot.send_message(
                chat_id,
                f"📝 Masukkan *alasan penolakan* untuk `{queue_id}`:\n"
                f"Contoh: `File buram, silakan unggah ulang`",
                parse_mode="Markdown",
            )

    @bot.message_handler(
        func=lambda message: (
            _is_admin(message)
            and (
                message.text in STATUS_BUTTON_MAP
                or message.from_user.id in pending_admin_actions
            )
        ),
        content_types=["text"],
    )
    def handle_admin_text_actions(message):
        admin_id = message.from_user.id
        text = (message.text or "").strip()

        # Jika admin sedang mengisi input lanjutan dari tombol Selesai / Tolak
        if admin_id in pending_admin_actions:
            state = pending_admin_actions.pop(admin_id)
            action = state["action"]
            queue_id = state["queue_id"]

            if action == "reject":
                if not text:
                    bot.reply_to(message, "⚠️ Alasan penolakan tidak boleh kosong.")
                    return
                _process_reject_order(bot, message.chat.id, queue_id, text)
                return

            if action == "finish":
                parts = text.split(maxsplit=1)
                if len(parts) < 2 or not parts[0].strip() or not parts[1].strip():
                    bot.reply_to(
                        message,
                        "⚠️ Format salah. Ketik `<tanggal> <tempat>`, contoh: `2026-12-20 Toko_Utama`.",
                        parse_mode="Markdown",
                    )
                    return
                _process_finish_order(
                    bot, message.chat.id, queue_id, parts[0].strip(), parts[1].strip()
                )
                return

        # Jika admin menekan tombol status di ReplyKeyboard
        if text in STATUS_BUTTON_MAP:
            _send_orders_by_status(bot, message.chat.id, STATUS_BUTTON_MAP[text])