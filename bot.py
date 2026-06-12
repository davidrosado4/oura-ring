"""Bot principal de Telegram."""

import os
import ssl
import logging
from datetime import datetime
import httpx

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, DAILY_SUMMARY_HOUR, DAILY_SUMMARY_MINUTE
from oura_client import get_all_daily_data, get_bedtime_start, get_sleep_history_summary
from llm_service import generate_daily_summary, generate_analysis, generate_full_analysis, calculate_optimal_alarm
from alarm_service import schedule_telegram_alarm, cancel_alarm, has_active_alarm

_original_httpx_init = httpx.AsyncClient.__init__

def _patched_httpx_init(self, *args, **kwargs):
    kwargs.setdefault("verify", False)
    _original_httpx_init(self, *args, **kwargs)

httpx.AsyncClient.__init__ = _patched_httpx_init

ssl._create_default_https_context = ssl._create_unverified_context

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# --- Comandos del bot ---


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /start."""
    await update.message.reply_text(
        "🟣 *Oura Ring Bot*\n\n"
        "Comandos disponibles:\n"
        "/resumen — Resumen visual de datos de hoy\n"
        "/analisis — Análisis médico + plan deportivo\n"
        "/alarma 7:00 8:30 — Alarma inteligente por Telegram\n"
        "/parar — Apagar la alarma\n",
        parse_mode="Markdown",
    )


async def resumen(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /resumen - genera resumen diario."""
    await update.message.reply_text("⏳ Obteniendo datos del Oura Ring...")

    try:
        data = await get_all_daily_data()
        summary = await generate_daily_summary(data)
        await update.message.reply_text(summary, parse_mode="Markdown")
    except Exception as e:
        logger.error(f"Error generando resumen: {e}")
        await update.message.reply_text(f"❌ Error: {e}")


async def analisis(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /analisis - análisis médico con recomendaciones."""
    await update.message.reply_text("⏳ Generando análisis médico...")

    try:
        data = await get_all_daily_data()
        analysis = await generate_full_analysis(data)
        await update.message.reply_text(analysis, parse_mode="Markdown")
    except Exception as e:
        logger.error(f"Error generando análisis: {e}")
        await update.message.reply_text(f"❌ Error: {e}")


async def alarma(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /alarma HH:MM HH:MM — programa alarma inteligente vía Telegram."""
    if not context.args or len(context.args) < 2:
        await update.message.reply_text(
            "⏰ *Uso:* `/alarma 7:00 8:30`\n\n"
            "El bot monitorea cuándo te duermes, calcula la mejor hora\n"
            "dentro de tu ventana (ciclos de sueño + historial de descanso)\n"
            "y te despierta con mensajes de Telegram a esa hora.\n\n"
            "Usa /parar para apagar la alarma cuando te levantes.",
            parse_mode="Markdown",
        )
        return

    wake_min = context.args[0]
    wake_max = context.args[1]
    chat_id = update.effective_chat.id

    if has_active_alarm(chat_id):
        await update.message.reply_text(
            "⚠️ Ya tienes una alarma activa. Usa /parar para cancelarla primero."
        )
        return

    await update.message.reply_text(
        f"🌙 Ventana: *{wake_min} – {wake_max}*\n\n"
        f"Monitoreando tu sueño... Cuando detecte que te has dormido, "
        f"calcularé la alarma óptima y te despertaré por aquí.\n\n"
        f"¡Buenas noches! 😴",
        parse_mode="Markdown",
    )

    import asyncio
    from datetime import datetime, timezone
    command_time = datetime.now(timezone.utc).isoformat()
    asyncio.create_task(_monitor_sleep_and_set_alarm(context.bot, chat_id, wake_min, wake_max, command_time))


async def parar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /parar (o /despierto) — apaga la alarma activa."""
    chat_id = update.effective_chat.id
    if cancel_alarm(chat_id):
        await update.message.reply_text(
            "✅ ¡Alarma apagada! Buenos días 🌅\n\n"
            "Usa /resumen para ver cómo dormiste anoche."
        )
    else:
        await update.message.reply_text("ℹ️ No hay ninguna alarma activa en este momento.")


async def _monitor_sleep_and_set_alarm(bot, chat_id: int, wake_min: str, wake_max: str, command_time: str):
    """Monitorea en segundo plano, detecta el inicio de sueño y programa la alarma Telegram."""
    import asyncio
    max_checks = 60  # hasta 5 horas (cada 5 min)

    for i in range(max_checks):
        await asyncio.sleep(300)
        try:
            bedtime = await get_bedtime_start(after_iso=command_time)
            if bedtime:
                logger.info(f"Sueño detectado: {bedtime}")

                # Obtener historial de sueño para considerar deuda acumulada
                try:
                    sleep_history = await get_sleep_history_summary(days=7)
                except Exception:
                    sleep_history = ""

                result = await calculate_optimal_alarm(bedtime, wake_min, wake_max, sleep_history)
                best_alarm = result["best_alarm"]
                debt_note = " (ajustado por deuda de sueño)" if result.get("sleep_debt_considered") else ""

                msg = (
                    f"😴 Te has dormido a las *{result['bedtime']}*\n"
                    f"💤 Inicio real estimado: ~*{result['sleep_onset_estimate']}*\n\n"
                    f"⏰ *Te despertaré a las {best_alarm}*{debt_note}\n"
                    f"📊 {result['cycles_completed']} ciclos completos = {result['sleep_hours']}h\n\n"
                    f"💡 _{result['explanation']}_\n\n"
                    f"_Usa /parar para apagar la alarma cuando te levantes._"
                )
                await bot.send_message(chat_id=chat_id, text=msg, parse_mode="Markdown")
                await schedule_telegram_alarm(bot, chat_id, best_alarm)
                return
        except Exception as e:
            logger.error(f"Error en monitor de sueño (intento {i+1}): {e}")

    await bot.send_message(
        chat_id=chat_id,
        text="⚠️ No detecté el inicio de tu sueño tras 5h de monitoreo. Alarma no programada."
    )


# --- Resumen diario automático ---


async def send_daily_summary(context: ContextTypes.DEFAULT_TYPE):
    """Envía resumen automático cada mañana."""
    try:
        data = await get_all_daily_data()
        summary = await generate_daily_summary(data)
        await context.bot.send_message(
            chat_id=TELEGRAM_CHAT_ID, text=summary, parse_mode="Markdown"
        )
    except Exception as e:
        logger.error(f"Error en resumen automático: {e}")


# --- Main ---


def main():
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    # Handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("resumen", resumen))
    app.add_handler(CommandHandler("analisis", analisis))
    app.add_handler(CommandHandler("alarma", alarma))
    app.add_handler(CommandHandler("parar", parar))
    app.add_handler(CommandHandler("despierto", parar))  # alias

    # Scheduler para resumen diario
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        send_daily_summary,
        "cron",
        hour=DAILY_SUMMARY_HOUR,
        minute=DAILY_SUMMARY_MINUTE,
        args=[app],
    )
    scheduler.start()

    logger.info("🤖 Bot iniciado")
    app.run_polling()


if __name__ == "__main__":
    main()
