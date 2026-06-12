"""
Script de configuración de Telethon — ejecutar UNA SOLA VEZ.

Pasos previos:
1. Ve a https://my.telegram.org → "API development tools"
2. Crea una aplicación y copia api_id y api_hash
3. Rellena TELETHON_API_ID, TELETHON_API_HASH y TELETHON_PHONE en .env
4. Ejecuta: python3 setup_telethon.py
5. Introduce el código que Telegram te enviará por SMS o por la app
6. Se creará el fichero 'alarm_session.session' — no lo borres
"""

import asyncio
from dotenv import load_dotenv
import os

load_dotenv()

API_ID = int(os.getenv("TELETHON_API_ID"))
API_HASH = os.getenv("TELETHON_API_HASH")
PHONE = os.getenv("TELETHON_PHONE")


async def main():
    from telethon import TelegramClient

    print(f"\nConectando con la cuenta {PHONE}...")
    client = TelegramClient("alarm_session", API_ID, API_HASH)
    await client.start(phone=PHONE)

    me = await client.get_me()
    print(f"\n✅ Sesión creada correctamente para: {me.first_name} (@{me.username})")
    print(f"   User ID: {me.id}")
    print("\nEl fichero 'alarm_session.session' ha sido guardado.")
    print("Ya puedes arrancar el bot con: python3 bot.py\n")

    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
