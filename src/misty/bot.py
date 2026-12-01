"""Interactive Telegram bot for Misty using long polling."""

from datetime import date
import logging

from telegram import Update
from telegram.error import TelegramError
from telegram.ext import Application, CommandHandler, ContextTypes

from misty.apod import ApodError, parse_apod_date
from misty.config import Settings, load_settings, require_telegram_settings
from misty.main import get_or_fetch_apod
from misty.notifier import send_apod_message
from misty.storage import init_schema, mark_manual_sent, record_apod_request

logger = logging.getLogger(__name__)


def is_authorized(update: Update, allowed_chat_id: int) -> bool:
    """Return True only if the update comes from the configured chat ID."""
    chat = update.effective_chat
    return chat is not None and chat.id == allowed_chat_id


async def handle_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Respond to /start for the authorized chat only."""
    settings: Settings = context.bot_data["settings"]
    _, allowed_chat_id = require_telegram_settings(settings)

    if not is_authorized(update, allowed_chat_id):
        return

    if update.message is None:
        return

    await update.message.reply_text(
        "🚀 ¡Hola! Soy Astral, tu asistente de astronomía.\n\n"
        "🔭 ¿Qué quieres descubrir hoy?\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "🌌 COMANDOS DISPONIBLES\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        "🪐 /apod\n"
        "   APOD más reciente\n\n"
        "🌠 /apod 260101\n"
        "   APOD de una fecha concreta (YYMMDD)\n\n"
        "✨ /apod 2026-01-01\n"
        "   APOD en formato ISO (YYYY-MM-DD)\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "✨ ¡Explora el universo!"
    )


async def handle_apod(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Respond to /apod [date] for the authorized chat only."""
    settings: Settings = context.bot_data["settings"]
    _, allowed_chat_id = require_telegram_settings(settings)

    if not is_authorized(update, allowed_chat_id):
        return

    if update.message is None:
        return

    args = context.args or []
    if len(args) > 1:
        await update.message.reply_text(
            "Uso: /apod o /apod YYMMDD o /apod YYYY-MM-DD"
        )
        return

    target_date: date | None = None
    if len(args) == 1:
        try:
            target_date = parse_apod_date(args[0])
        except ValueError:
            await update.message.reply_text(
                "Formato de fecha invalido. Usa YYMMDD (ej: 260101) o YYYY-MM-DD (ej: 2026-01-01)."
            )
            return

    try:
        entry = get_or_fetch_apod(settings.database_url, target_date=target_date)
        record_apod_request(
            settings.database_url,
            entry.apod_date,
            entry.title,
            source="telegram",
        )
        await send_apod_message(context.bot, allowed_chat_id, entry)
        mark_manual_sent(settings.database_url, entry.apod_date)
    except ApodError as exc:
        logger.error("APOD lookup failed: %s", exc)
        await update.message.reply_text(f"No se pudo obtener el APOD: {exc}")
    except TelegramError as exc:
        logger.error("Telegram send failed: %s", exc)


def create_application(settings: Settings) -> Application:
    """Build and configure the Telegram Application with command handlers."""
    bot_token, _ = require_telegram_settings(settings)
    application = Application.builder().token(bot_token).build()
    application.bot_data["settings"] = settings
    application.add_handler(CommandHandler("start", handle_start))
    application.add_handler(CommandHandler("apod", handle_apod))
    return application


def main() -> int:
    """Run the interactive Telegram bot with long polling."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    try:
        settings = load_settings()
        require_telegram_settings(settings)
        init_schema(settings.database_url)
    except ValueError as exc:
        logger.error("Bot startup failed: %s", exc)
        return 1

    application = create_application(settings)
    logger.info("Misty Telegram bot started (long polling).")
    application.run_polling()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
