"""Servicio de alarma: mensajes Telegram cada 3s hasta /parar."""

import asyncio
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

_active_alarms: dict[int, asyncio.Task] = {}


def has_active_alarm(chat_id: int) -> bool:
    return chat_id in _active_alarms


def cancel_alarm(chat_id: int) -> bool:
    task = _active_alarms.pop(chat_id, None)
    if task:
        task.cancel()
        return True
    return False


async def schedule_telegram_alarm(bot, chat_id: int, alarm_time_str: str):
    now = datetime.now()
    h, m = map(int, alarm_time_str.split(":"))
    alarm_dt = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if alarm_dt <= now:
        alarm_dt += timedelta(days=1)
    wait_seconds = (alarm_dt - now).total_seconds()
    logger.info(f"Alarma programada: {alarm_time_str} (en {wait_seconds:.0f}s)")
    task = asyncio.create_task(_run_alarm(bot, chat_id, alarm_time_str, wait_seconds))
    _active_alarms[chat_id] = task


async def _run_alarm(bot, chat_id: int, alarm_time_str: str, wait_seconds: float):
    MAX_DURATION = 600  # 10 minutos máximo
    INTERVAL = 3        # cada 3 segundos

    MESSAGES = [
        "🔔 *¡HORA DE LEVANTARSE!* — Son las *{time}*\n_Envía /parar para apagar._",
        "⏰ *¡DESPIERTA!* — Son las *{time}*\n_Envía /parar para apagar._",
        "🚨 *¡ARRIBA!* — Son las *{time}*\n_Envía /parar para apagar._",
        "📣 *¡LEVÁNTATE!* — Son las *{time}*\n_Envía /parar para apagar._",
        "🔊 *¡ALARMA!* — Son las *{time}*\n_Envía /parar para apagar._",
    ]

    try:
        if wait_seconds > 0:
            await asyncio.sleep(wait_seconds)

        logger.info(f"Alarma disparada para chat_id={chat_id}")
        elapsed = 0
        tick = 0

        while chat_id in _active_alarms and elapsed < MAX_DURATION:
            msg = MESSAGES[tick % len(MESSAGES)].format(time=alarm_time_str)
            try:
                await bot.send_message(chat_id=chat_id, text=msg, parse_mode="Markdown")
            except Exception as e:
                logger.error(f"Error Telegram: {e}")

            tick += 1
            elapsed += INTERVAL
            await asyncio.sleep(INTERVAL)

        if chat_id in _active_alarms:
            _active_alarms.pop(chat_id, None)
            await bot.send_message(
                chat_id=chat_id,
                text="⏹️ Alarma apagada automáticamente tras 10 minutos. ¡Buenos días!",
            )

    except asyncio.CancelledError:
        logger.info(f"Alarma cancelada para chat_id={chat_id}")
    finally:
        _active_alarms.pop(chat_id, None)
