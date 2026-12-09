from collections import deque
import json
import logging
import os
from pathlib import Path
import sqlite3
import time
from dotenv import load_dotenv
from groq import Groq
from telebot import TeleBot
from telebot.apihelper import ApiTelegramException

load_dotenv()

# --- 1. DUAL LOGGING SETUP (Console + critical.log) ---
logger = logging.getLogger("amir_khan_prototype")
logger.setLevel(logging.INFO)

log_formatter = logging.Formatter(
    "%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)

console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
console_handler.setFormatter(log_formatter)

file_handler = logging.FileHandler("critical.log", encoding="utf-8")
file_handler.setLevel(logging.ERROR)
file_handler.setFormatter(log_formatter)

if not logger.handlers:
  logger.addHandler(console_handler)
  logger.addHandler(file_handler)

# --- 2. ENVIRONMENT & STORE DATA ---
api_key = os.getenv("GROQ_API_KEY")
if not api_key:
  logger.critical("GROQ_API_KEY not found in .env")
  raise RuntimeError("GROQ_API_KEY not found in .env")

store_path = Path("store_info.txt")
if not store_path.exists():
  logger.critical("store_info.txt not found at %s", store_path.resolve())
  raise FileNotFoundError("store_info.txt not found")

store_data = store_path.read_text(encoding="utf-8")
client = Groq(api_key=api_key)
MODEL_NAME = "openai/gpt-oss-20b"

# --- 3. REAL DATABASE CONNECTION (SQLite 'pesanan') ---
DB_NAME = "../src/amirkhan.db"
CURRENT_USER_ID = 5972285722  # Ubah sesuai user_id integer di database untuk testing


def get_user_orders(user_id: int, db_path: str = DB_NAME) -> str:
  """Query tabel 'pesanan' di SQLite untuk user_id terautentikasi."""
  if not Path(db_path).exists():
    logger.error("Database file %s not found!", db_path)
    return json.dumps(
        {"found": False, "error": "database_file_missing"}, ensure_ascii=False
    )

  try:
    conn = sqlite3.connect(db_path, timeout=10.0)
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
    logger.error("Database error in get_user_orders: %s", exc)
    return json.dumps(
        {"found": False, "error": "database_query_error"}, ensure_ascii=False
    )


tools = [{
    "type": "function",
    "function": {
        "name": "get_user_orders",
        "description": (
            "Ambil daftar pesanan dari tabel 'pesanan' di database SQLite"
            " berdasarkan user_id integer."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "user_id": {
                    "type": "integer",
                    "description": (
                        "Telegram user_id numerik (misal: 5972285722)"
                    ),
                }
            },
            "required": ["user_id"],
        },
    },
}]


# --- 4. TELEGRAM ERROR SIMULATION HELPERS ---
def safe_notify_admin(bot: TeleBot, admin_chat_id: str | None, text: str) -> bool:
  if not admin_chat_id:
    logger.error("ADMIN_CHAT_ID is missing; cannot send admin notification.")
    return False

  try:
    bot.send_message(admin_chat_id, text, parse_mode="Markdown")
    logger.info("Admin notification sent to chat_id=%s", admin_chat_id)
    return True
  except ApiTelegramException as exc:
    logger.critical(
        "Telegram API rejected admin message (chat_id=%s, code=%s): %s",
        admin_chat_id,
        exc.error_code,
        exc.description,
    )
    return False
  except Exception as exc:
    logger.critical(
        "Unexpected error sending admin message (chat_id=%s): %s",
        admin_chat_id,
        exc,
    )
    return False


def run_telegram_error_simulation():
  """Simulasikan error Telegram API agar tercatat di critical.log."""
  fake_bot = TeleBot(
      os.getenv("TELEGRAM_BOT_TOKEN", "123456:FAKE_TOKEN_FOR_SIMULATION")
  )
  safe_notify_admin(fake_bot, "999999999", "🔔 *Tes notifikasi admin*")

  try:
    fake_bot.send_message(
        "999999999", "*Broken markdown text", parse_mode="Markdown"
    )
  except ApiTelegramException as exc:
    logger.error(
        "Telegram Markdown parse error (code=%s): %s",
        exc.error_code,
        exc.description,
    )


# --- 5. RATE LIMITER ---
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


limiter = SlidingWindowRateLimiter(max_requests=5, window_seconds=30)

SYSTEM_PROMPT = f"""Kamu adalah asisten layanan pelanggan untuk toko Amir Khan.
Aturan:
1. Jawab HANYA berdasarkan INFORMASI TOKO dan hasil tool database yang diberikan.
2. Jika pengguna menanyakan pesanan atau status mereka, gunakan tool `get_user_orders` dengan `user_id` bernilai {CURRENT_USER_ID}.
3. Jangan mengarang data pesanan jika tool mengembalikan kosong atau error.
4. Jawab dengan singkat, sopan, dan dalam bahasa Indonesia.

INFORMASI TOKO:
{store_data}
"""

messages = [{"role": "system", "content": SYSTEM_PROMPT}]
logger.info(
    "Bot initialized (model=%s, user_id=%d). Commands: /sim_tg_error,"
    " /sim_db_error, exit",
    MODEL_NAME,
    CURRENT_USER_ID,
)

# --- 6. MAIN CLI LOOP ---
while True:
  try:
    user_input = input("> ").strip()
  except (KeyboardInterrupt, EOFError):
    print("\n: keluar.")
    break

  if not user_input:
    continue
  if user_input.lower() in {"exit", "quit"}:
    print(": sampai jumpa.")
    break

  # Simulation commands for testing critical.log
  if user_input.lower() == "/sim_tg_error":
    run_telegram_error_simulation()
    print(": Simulasi error Telegram selesai. Cek file critical.log.")
    continue

  if user_input.lower() == "/sim_db_error":
    get_user_orders(CURRENT_USER_ID, db_path="../src/missing_amirkhan.db")
    print(": Simulasi error database selesai. Cek file critical.log.")
    continue

  allowed, retry_after = limiter.allow(str(CURRENT_USER_ID))
  if not allowed:
    logger.warning("Rate limit hit for user_id=%d", CURRENT_USER_ID)
    print(
        f": Terlalu banyak permintaan. Coba lagi dalam {retry_after} detik."
    )
    continue

  messages.append({"role": "user", "content": user_input})

  # Keep system prompt + last 12 messages to prevent context window bloat
  if len(messages) > 13:
    messages = [messages[0]] + messages[-12:]

  start_time = time.perf_counter()

  try:
    resp = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        tools=tools,
        tool_choice="auto",
        temperature=0.1,
    )
  except Exception as exc:
    messages.pop()
    logger.error("Groq API call failed: %s", exc)
    print(": Maaf, terjadi gangguan saat menghubungi layanan.")
    continue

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
        args = json.loads(call.function.arguments or "{}")
      except json.JSONDecodeError as exc:
        logger.error("Malformed tool JSON arguments from model: %s", exc)
        args = {}

      if call.function.name == "get_user_orders":
        # Force authenticated CURRENT_USER_ID instead of trusting model-supplied ID
        if args.get("user_id") and int(args["user_id"]) != CURRENT_USER_ID:
          logger.warning(
              "Blocked cross-user lookup attempt: requested=%s actual=%d",
              args.get("user_id"),
              CURRENT_USER_ID,
          )
        tool_result = get_user_orders(CURRENT_USER_ID)
      else:
        logger.error("Unknown tool requested by model: %s", call.function.name)
        tool_result = json.dumps({"error": "unknown_tool"})

      messages.append({
          "role": "tool",
          "tool_call_id": call.id,
          "content": tool_result,
      })

    try:
      final_resp = client.chat.completions.create(
          model=MODEL_NAME,
          messages=messages,
          temperature=0.1,
      )
      reply = (final_resp.choices[0].message.content or "").strip()
    except Exception as exc:
      logger.error("Groq final response failed: %s", exc)
      reply = "Maaf, gagal memproses data pesanan dari database."
  else:
    reply = (msg.content or "").strip()

  elapsed_ms = (time.perf_counter() - start_time) * 1000
  messages.append({"role": "assistant", "content": reply})

  logger.info(
      "user_id=%d latency=%.1fms turns=%d",
      CURRENT_USER_ID,
      elapsed_ms,
      len(messages),
  )
  print(f": {reply}")