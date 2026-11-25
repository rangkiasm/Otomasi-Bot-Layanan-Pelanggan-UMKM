import os
from pathlib import Path
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
if not api_key:
  raise RuntimeError("GROQ_API_KEY not found in .env")

store_data = Path("info.txt").read_text(encoding="utf-8")

client = Groq(api_key=api_key)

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

  messages.append({"role": "user", "content": user_input})

  completion = client.chat.completions.create(
      model="openai/gpt-oss-20b",
      messages=messages,
      temperature=0.1,
  )

  reply = (completion.choices[0].message.content or "").strip()
  messages.append({"role": "assistant", "content": reply})
  print(f": {reply}")