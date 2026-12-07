from collections import deque
import json
import logging
import os
from pathlib import Path
import sqlite3
import time
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

# --- CONFIGURE DUAL LOGGING (Console + critical.log) ---
logger = logging.getLogger("amir_khan_real_bot")
logger.setLevel(logging.INFO)

# Formatter for logs
log_formatter = logging.Formatter(
    "%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S"
)

# 1. Console Handler (INFO level and above)
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
console_handler.setFormatter(log_formatter)
logger.addHandler(console_handler)

# 2. File Handler for Critical Errors (ERROR level and above -> critical.log)
file_handler = logging.FileHandler("critical.log", encoding="utf-8")
file_handler.setLevel(logging.ERROR)
file_handler.setFormatter(log_formatter)
logger.addHandler(file_handler)

api_key = os.getenv("GROQ_API_KEY")
if not api_key:
  logger.critical("GROQ_API_KEY not found in .env")
  raise RuntimeError("GROQ_API_KEY not found in .env")

store_path = Path("store_info.txt")
if not store_path.exists():
  logger.critical("store_info.txt is missing from the working directory!")
  raise FileNotFoundError("store_info.txt not found")

store_data = store_path.read_text(encoding="utf-8")
client = Groq(api_key=api_key)
MODEL_NAME = "openai/gpt-oss-20b"

# --- 1. REAL DATABASE CONNECTION ---
DB_NAME = "../src/amirkhan.db"


def get_user_orders(user_id: int) -> str:
  """Query the real 'pesanan' table in SQLite for a specific user_id."""
  if not Path(DB_NAME).exists():
    # This logs to console AND appends immediately to critical.log
    logger.error("Database file %s not found!", DB_NAME)
    return json.dumps(
        {"found": False, "error": "database_file_missing"}, ensure_ascii=False
    )

  try:
    conn = sqlite3.connect(DB_NAME)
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

    orders = []
    for r in rows:
      orders.append({
          "queue_id": r[0],
          "layanan": r[1],
          "status": r[2],
          "created_at": r[3],
          "pickup_date": r[4],
          "pickup_location": r[5],
          "reject_reason": r[6],
      })

    return json.dumps({"found": True, "orders": orders}, ensure_ascii=False)
  except Exception as e:
    # Captures bad SQL, locked database, or schema mismatch -> writes to critical.log
    logger.error("Database error in get_user_orders: %s", e)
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
                        "Telegram user_id numerik (misal: 123456789)"
                    ),
                }
            },
            "required": ["user_id"],
        },
    },
}]


# --- 2. RATE LIMITER ---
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
CURRENT_USER_ID = 5972285722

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
logger.info("Bot initialized with real SQLite 'pesanan' database schema.")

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

  allowed, retry_after = limiter.allow(str(CURRENT_USER_ID))
  if not allowed:
    logger.warning("Rate limit hit for user_id=%d", CURRENT_USER_ID)
    print(
        f": Terlalu banyak permintaan. Coba lagi dalam {retry_after} detik."
    )
    continue

  messages.append({"role": "user", "content": user_input})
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
    # Captures Groq API outages / bad keys -> writes to critical.log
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
      args = json.loads(call.function.arguments or "{}")
      if call.function.name == "get_user_orders":
        u_id = int(args.get("user_id", CURRENT_USER_ID))
        tool_result = get_user_orders(u_id)
      else:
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