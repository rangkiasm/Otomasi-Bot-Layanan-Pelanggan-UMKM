from collections import deque
import json
import os
from pathlib import Path
import sqlite3
import time
from groq import Groq
from telebot import TeleBot
from ai_logger import setup_ai_logger

logger, admin_alert_handler = setup_ai_logger("amir_khan_bot")

api_key = os.getenv("GROQ_API_KEY")
if not api_key:
    logger.warning("GROQ_API_KEY not found in .env during module import")

BASE_DIR = Path(__file__).resolve().parent
store_path = Path("store_info.txt") if Path("store_info.txt").exists() else BASE_DIR.parent / "store_info.txt"
store_data = ""
if store_path.exists():
    store_data = store_path.read_text(encoding="utf-8")
else:
    logger.warning("store_info.txt not found at %s", store_path.resolve())

DB_PATH = BASE_DIR / "amirkhan.db"
client = Groq(api_key=api_key) if api_key else None
MODEL_NAME = "openai/gpt-oss-20b"
MAX_HISTORY_MESSAGES = 12  # Simpan maksimal 12 pesan terakhir selain system prompt

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_user_orders",
            "description": (
                "Ambil daftar pesanan dari tabel 'pesanan' di database SQLite "
                "berdasarkan user_id integer."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "user_id": {
                        "type": "integer",
                        "description": "Telegram user_id numerik pengguna",
                    }
                },
                "required": ["user_id"],
            },
        },
    }
]


def get_user_orders(user_id: int, db_path: Path = DB_PATH) -> str:
    """Query tabel 'pesanan' di SQLite untuk user_id terautentikasi."""
    if not db_path.exists():
        logger.critical("Database file %s not found!", db_path)
        return json.dumps(
            {"found": False, "error": "database_file_missing"},
            ensure_ascii=False,
        )

    try:
        conn = sqlite3.connect(str(db_path), timeout=10.0)
        conn.execute("PRAGMA journal_mode=WAL;")
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT queue_id, layanan, status, created_at, pickup_date, pickup_location, reject_reason
            FROM pesanan
            WHERE user_id = ?
            """,
            (user_id,),
        )
        rows = cursor.fetchall()
        conn.close()

        if not rows:
            return json.dumps(
                {"found": False, "message": "Tidak ada riwayat pesanan ditemukan."},
                ensure_ascii=False,
            )

        orders = [
            {
                "queue_id": r[0],
                "layanan": r[1],
                "status": r[2],
                "created_at": r[3],
                "pickup_date": r[4],
                "pickup_location": r[5],
                "reject_reason": r[6],
            }
            for r in rows
        ]
        return json.dumps({"found": True, "orders": orders}, ensure_ascii=False)
    except Exception as exc:
        logger.critical("Database error in get_user_orders for user=%s: %s", user_id, exc)
        return json.dumps(
            {"found": False, "error": "database_query_error"},
            ensure_ascii=False,
        )


def _build_system_prompt(user_id: int) -> str:
    return f"""Kamu adalah asisten layanan pelanggan untuk toko Amir Khan.
Aturan:
1. Jawab HANYA berdasarkan INFORMASI TOKO dan hasil tool database yang diberikan.
2. Jika pengguna menanyakan pesanan, produk/layanan yang dipesan, atau status mereka, gunakan tool `get_user_orders` dengan `user_id` bernilai {user_id}.
3. Jangan mengarang harga, aturan file, kebijakan, atau data pesanan jika tool mengembalikan kosong atau error.
4. Jawab dengan singkat, jelas, sopan, dan gunakan bahasa Indonesia.

INFORMASI TOKO:
{store_data}
"""


def _trim_history(messages: list[dict]) -> list[dict]:
    """Menjaga system prompt di indeks 0 dan membatasi jumlah pesan riwayat."""
    if len(messages) <= MAX_HISTORY_MESSAGES + 1:
        return messages

    system_msg = messages[0]
    tail = messages[-MAX_HISTORY_MESSAGES:]

    # Hindari memotong tepat di tengah pesan tool yang bergantung pada tool_calls sebelumnya
    while tail and tail[0].get("role") == "tool":
        tail = tail[1:]

    return [system_msg] + tail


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

# Penyimpanan riwayat percakapan per user_id integer
user_conversations: dict[int, list[dict]] = {}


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
                "`/ai Cek status pesanan saya`",
                parse_mode="Markdown",
            )
            return

        user_input = args[1].strip()
        user_id = int(message.from_user.id)
        rate_key = str(user_id)

        allowed, retry_after = limiter.allow(rate_key)
        if not allowed:
            bot.reply_to(
                message,
                f"⏳ Terlalu banyak permintaan. Coba lagi dalam {retry_after} detik.",
            )
            return

        if user_id not in user_conversations:
            user_conversations[user_id] = [
                {"role": "system", "content": _build_system_prompt(user_id)}
            ]

        messages = user_conversations[user_id]
        messages.append({"role": "user", "content": user_input})
        messages = _trim_history(messages)
        user_conversations[user_id] = messages

        start_time = time.perf_counter()

        try:
            resp = client.chat.completions.create(
                model=MODEL_NAME,
                messages=messages,
                tools=TOOLS,
                tool_choice="auto",
                temperature=0.1,
            )
            msg = resp.choices[0].message

            if msg.tool_calls:
                assistant_msg = {
                    "role": "assistant",
                    "content": msg.content,
                    "tool_calls": [
                        {
                            "id": call.id,
                            "type": call.type,
                            "function": {
                                "name": call.function.name,
                                "arguments": call.function.arguments,
                            },
                        }
                        for call in msg.tool_calls
                    ],
                }
                messages.append(assistant_msg)

                for call in msg.tool_calls:
                    try:
                        args_data = json.loads(call.function.arguments or "{}")
                    except json.JSONDecodeError as exc:
                        logger.error(
                            "Malformed tool JSON arguments from model for user=%s: %s",
                            user_id,
                            exc,
                        )
                        args_data = {}

                    if call.function.name == "get_user_orders":
                        requested_id = args_data.get("user_id")
                        if requested_id is not None and int(requested_id) != user_id:
                            logger.warning(
                                "Blocked cross-user lookup attempt: requested=%s actual=%s",
                                requested_id,
                                user_id,
                            )
                        tool_result = get_user_orders(user_id)
                    else:
                        logger.error(
                            "Unknown tool requested by model for user=%s: %s",
                            user_id,
                            call.function.name,
                        )
                        tool_result = json.dumps({"error": "unknown_tool"})

                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call.id,
                            "content": tool_result,
                        }
                    )

                final_resp = client.chat.completions.create(
                    model=MODEL_NAME,
                    messages=messages,
                    temperature=0.1,
                )
                reply = (final_resp.choices[0].message.content or "").strip()
            else:
                reply = (msg.content or "").strip()

            messages.append({"role": "assistant", "content": reply})
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            logger.info(
                "AI user=%s latency=%.1fms turns=%d",
                user_id,
                elapsed_ms,
                len(messages),
            )
            bot.reply_to(message, reply)

        except Exception as exc:
            # Bersihkan pesan user & tool calls terakhir jika gagal agar riwayat tidak korup
            while len(messages) > 1 and messages[-1].get("role") != "user":
                messages.pop()
            if len(messages) > 1 and messages[-1].get("role") == "user":
                messages.pop()

            logger.critical(
                "Groq API call failed for user=%s: %s",
                user_id,
                exc,
            )
            bot.reply_to(
                message,
                "❌ Maaf, terjadi gangguan saat menghubungi asisten AI. Admin sudah diberitahu.",
            )