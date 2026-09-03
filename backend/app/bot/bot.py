"""Telegram bot entry point.

Run standalone:
    python -m app.bot.bot

Or via Docker (see docker-compose.yml telegram-bot service):
    command: ["python", "-m", "app.bot.bot"]

Environment variables required:
    TELEGRAM_BOT_TOKEN        — from @BotFather
    BACKEND_INTERNAL_URL      — e.g. http://backend:8000 (Docker) or http://localhost:8000 (local)
    TELEGRAM_ALLOWED_USERS    — optional comma-separated Telegram user IDs (empty = open)
"""

from __future__ import annotations

import logging
import sys

import structlog
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters

from app.bot.handlers import (
    cmd_emi,
    cmd_help,
    cmd_market,
    cmd_projects,
    cmd_scrape,
    cmd_start,
    cmd_status,
    handle_message,
)
from app.config import get_settings

log = structlog.get_logger(__name__)


def _configure_logging(level: str = "INFO") -> None:
    structlog.configure(
        processors=[
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
    )
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, level.upper(), logging.INFO),
    )


def build_application():
    settings = get_settings()
    if not settings.telegram_bot_token:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN is not set. "
            "Get a token from @BotFather and add it to .env"
        )

    app = ApplicationBuilder().token(settings.telegram_bot_token).build()

    # ── Command handlers ──────────────────────────────────────────────────────
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CommandHandler("market", cmd_market))
    app.add_handler(CommandHandler("projects", cmd_projects))
    app.add_handler(CommandHandler("emi", cmd_emi))
    app.add_handler(CommandHandler("scrape", cmd_scrape))

    # ── Free-text → RAG agent ────────────────────────────────────────────────
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    return app


if __name__ == "__main__":
    _configure_logging()
    log.info("bot.starting")
    application = build_application()
    log.info("bot.polling")
    application.run_polling(allowed_updates=["message"])
