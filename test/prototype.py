import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
if not api_key:
  raise RuntimeError("GROQ_API_KEY not found in .env")

client = Groq(api_key=api_key)

messages = [
    {
        "role": "system",
        "content": "You are a helpful store assistant. Keep replies concise.",
    }
]

while True:
  try:
    user_input = input("> ").strip()
  except (KeyboardInterrupt, EOFError):
    print("\n: exiting.")
    break

  if not user_input:
    continue
  if user_input.lower() in {"exit", "quit"}:
    print(": goodbye.")
    break

  messages.append({"role": "user", "content": user_input})

  completion = client.chat.completions.create(
      model="openai/gpt-oss-20b",
      messages=messages,
      temperature=0.3,
  )

  reply = (completion.choices[0].message.content or "").strip()
  messages.append({"role": "assistant", "content": reply})
  print(f": {reply}")