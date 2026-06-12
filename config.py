import os
from dotenv import load_dotenv

load_dotenv()

OURA_ACCESS_TOKEN = os.getenv("OURA_ACCESS_TOKEN")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# Groq API
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# ntfy.sh (notificaciones de alarma con sonido en el móvil)
NTFY_TOPIC = os.getenv("NTFY_TOPIC", "")

# Telethon (llamadas de voz para alarma)
TELETHON_API_ID = os.getenv("TELETHON_API_ID")
TELETHON_API_HASH = os.getenv("TELETHON_API_HASH")
TELETHON_PHONE = os.getenv("TELETHON_PHONE")

# Hora a la que se envía el resumen diario (formato 24h)
DAILY_SUMMARY_HOUR = 9
DAILY_SUMMARY_MINUTE = 0
