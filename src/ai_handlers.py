from collections import deque
import os
from pathlib import Path
import time
from groq import Groq
from telebot import TeleBot
from ai_logger import setup_ai_logger

logger, admin_alert_handler = setup_ai_logger("amir_khan_bot")

api_key = os.getenv("GROQ_API_KEY")
if not api_key:
    logger.warning("GROQ_API_KEY not found in .env during module import")

store_path = Path("store_info.txt")
store_data = ""
if store_path.exists():
    store_data = store_path.read_text(encoding="utf-8")
else:
    logger.warning("store_info.txt not found at %s", store_path.resolve())

client = Groq(api_key=api_key) if api_key else None
MODEL_NAME = "openai/gpt-oss-20b"


class SlidingWindowRateLimiter:

    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.hits: dict[str, deque[float]] = {}

    def allow(self, key: str) -> tuple[bool, int]:
        now = time.monotonic()
        q = self.hits.setdefault(key, deque())

        while q and (now - q[0]) >= self.window_seconds:
            q.popleft()

        if len(q) >= self.max_requests:
            retry_after = int(self.window_seconds - (now - q[0])) + 1
            return False, max(retry_after, 1)

        q.append(now)
        return True, 0


# Maksimal 4 permintaan per 30 detik per user
limiter = SlidingWindowRateLimiter(max_requests=4, window_seconds=30)

# Penyimpanan riwayat percakapan per user agar bot "mengingat" konteks obrolan
user_conversations = {}


def register_ai_handlers(bot: TeleBot):
    admin_alert_handler.set_bot(bot)

    if not client:
        logger.critical("GROQ_API_KEY tidak ditemukan; asisten AI tidak aktif.")

    @bot.message_handler(commands=["ai"])
    def handle_ai_chat(message):
        if not client:
            bot.reply_to(
                message,
                "❌ Fitur AI belum aktif (GROQ_API_KEY belum dikonfigurasi).",
            )
            return

        args = message.text.split(maxsplit=1)
        if len(args) < 2 or not args[1].strip():
            bot.reply_to(
                message,
                "🤖 *Asisten AI Amir Khan*\n\n"
                "Gunakan format:\n"
                "`/ai <pertanyaan Anda>`\n\n"
                "Contoh:\n"
                "`/ai Berapa harga print warna per halaman?`",
                parse_mode="Markdown",
            )
            return

        user_input = args[1].strip()
        user_id = str(message.from_user.id)

        # Cek Rate Limiter
        allowed, retry_after = limiter.allow(user_id)
        if not allowed:
            bot.reply_to(
                message,
                f"⏳ Terlalu banyak permintaan. Coba lagi dalam {retry_after} detik.",
            )
            return

        # Ambil atau buat memori percakapan untuk user ini
        if user_id not in user_conversations:
            system_prompt = f"""Kamu adalah asisten layanan pelanggan untuk toko Amir Khan.
Aturan:
1. Jawab HANYA berdasarkan INFORMASI TOKO di bawah ini.
2. JANGAN mengarang harga, aturan file, status layanan, atau kebijakan yang tidak tertulis.
3. Jika informasi tidak ada di INFORMASI TOKO, katakan dengan jelas bahwa kamu belum memiliki informasi tersebut dan sarankan pengguna menghubungi admin.
4. Jawab dengan singkat, jelas, sopan, dan gunakan bahasa Indonesia.

INFORMASI TOKO:
{store_data}
"""
            user_conversations[user_id] = [
                {"role": "system", "content": system_prompt}
            ]

        messages = user_conversations[user_id]
        messages.append({"role": "user", "content": user_input})
        start_time = time.perf_counter()

        try:
            completion = client.chat.completions.create(
                model=MODEL_NAME, messages=messages, temperature=0.1
            )
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            reply = (completion.choices[0].message.content or "").strip()
            messages.append({"role": "assistant", "content": reply})

            logger.info(
                "AI user=%s latency=%.1fms turns=%d",
                user_id,
                elapsed_ms,
                len(messages),
            )
            bot.reply_to(message, reply)

        except Exception as exc:
            messages.pop()  # Hapus pesan user yang gagal diproses
            logger.critical(
                "Groq API call failed for user=%s: %s", user_id, exc
            )
            bot.reply_to(
                message,
                "❌ Maaf, terjadi gangguan saat menghubungi asisten AI. Admin sudah diberitahu.",
            )