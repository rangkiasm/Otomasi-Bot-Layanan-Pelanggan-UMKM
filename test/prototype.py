from collections import deque
import logging
import os
from pathlib import Path
import time
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("amir_khan_bot")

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


# Example: max 4 requests per 30 seconds per user
limiter = SlidingWindowRateLimiter(max_requests=4, window_seconds=30)
current_user = "user_1"

SYSTEM_PROMPT = f"""Kamu adalah asisten layanan pelanggan untuk toko Amir Khan.
Aturan:
1. Jawab HANYA berdasarkan INFORMASI TOKO di bawah ini.
2. JANGAN mengarang harga, aturan file, status layanan, atau kebijakan yang tidak tertulis.
3. Jika informasi tidak ada di INFORMASI TOKO, katakan dengan jelas bahwa kamu belum memiliki informasi tersebut dan sarankan pengguna menghubungi admin.
4. Jawab dengan singkat, jelas, sopan, dan gunakan bahasa Indonesia.

INFORMASI TOKO:
{store_data}
"""

messages = [{"role": "system", "content": SYSTEM_PROMPT}]
logger.info(
    "Initialized bot with model=%s, rate_limit=%d/%ds",
    MODEL_NAME,
    limiter.max_requests,
    limiter.window_seconds,
)

while True:
  try:
    user_input = input("> ").strip()
  except (KeyboardInterrupt, EOFError):
    logger.info("Session ended by user interrupt (user=%s)", current_user)
    print("\n: keluar.")
    break

  if not user_input:
    continue
  if user_input.lower() in {"exit", "quit"}:
    logger.info("Session ended via exit command (user=%s)", current_user)
    print(": sampai jumpa.")
    break

  allowed, retry_after = limiter.allow(current_user)
  if not allowed:
    logger.warning(
        "Rate limit hit for user=%s; retry_after=%ds",
        current_user,
        retry_after,
    )
    print(
        f": Terlalu banyak permintaan. Coba lagi dalam {retry_after} detik."
    )
    continue

  messages.append({"role": "user", "content": user_input})
  start_time = time.perf_counter()

  try:
    completion = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        temperature=0.1,
    )
  except Exception as exc:
    messages.pop()
    logger.error("Groq API call failed for user=%s: %s", current_user, exc)
    print(": Maaf, terjadi gangguan saat menghubungi layanan. Coba lagi.")
    continue

  elapsed_ms = (time.perf_counter() - start_time) * 1000
  reply = (completion.choices[0].message.content or "").strip()
  messages.append({"role": "assistant", "content": reply})

  usage = getattr(completion, "usage", None)
  if usage:
    logger.info(
        "user=%s latency=%.1fms tokens(in=%s, out=%s, total=%s) turns=%d",
        current_user,
        elapsed_ms,
        usage.prompt_tokens,
        usage.completion_tokens,
        usage.total_tokens,
        len(messages),
    )
  else:
    logger.info(
        "user=%s latency=%.1fms turns=%d",
        current_user,
        elapsed_ms,
        len(messages),
    )

  print(f": {reply}")