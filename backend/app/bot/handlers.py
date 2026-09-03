"""Telegram command and message handlers.

Commands:
  /start          — welcome message
  /help           — list commands
  /status         — backend health check
  /market         — market intelligence summary
  /projects       — latest projects
  /emi <amt> [yr] — EMI comparison across banks
  /scrape [builder|all] — trigger scraping pipeline

Free text → forwarded to the LangGraph RAG agent via POST /api/chat.
"""

from __future__ import annotations

import re
import textwrap
from functools import wraps

import structlog
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from app.bot import client
from app.config import get_settings

log = structlog.get_logger(__name__)

TG_MAX = 4096  # Telegram message character limit


# ── Auth guard ─────────────────────────────────────────────────────────────────

def _is_allowed(update: Update) -> bool:
    """True if the user is in the allow-list (empty list = open access)."""
    allowed = get_settings().telegram_allowed_users_list
    if not allowed:
        return True
    return str(update.effective_user.id) in allowed


def require_auth(fn):
    @wraps(fn)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not _is_allowed(update):
            await update.message.reply_text("⛔ You are not authorised to use this bot.")
            log.warning("bot.unauthorized", user_id=update.effective_user.id)
            return
        return await fn(update, context)
    return wrapper


# ── Helpers ────────────────────────────────────────────────────────────────────

def _chunks(text: str, limit: int = TG_MAX) -> list[str]:
    """Split long text into Telegram-safe chunks."""
    if len(text) <= limit:
        return [text]
    # Try to split on paragraph breaks first
    parts: list[str] = []
    current = ""
    for line in text.splitlines(keepends=True):
        if len(current) + len(line) > limit:
            if current:
                parts.append(current)
            current = line
        else:
            current += line
    if current:
        parts.append(current)
    return parts or [text[:limit]]


async def _reply(update: Update, text: str, parse_mode=ParseMode.MARKDOWN) -> None:
    """Send reply, auto-splitting at 4096 chars. Falls back to plain text on parse error."""
    for chunk in _chunks(text):
        try:
            await update.message.reply_text(chunk, parse_mode=parse_mode)
        except Exception:
            # Markdown parse error — send as plain text
            await update.message.reply_text(chunk)


# ── /start ─────────────────────────────────────────────────────────────────────

@require_auth
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = (
        "🏠 *Real Estate Intelligence Bot*\n\n"
        "I can answer questions about Bengaluru residential projects, "
        "compare builders, analyse micro-markets, and trigger fresh data scraping.\n\n"
        "*Commands:*\n"
        "/help — all commands\n"
        "/projects — latest listings\n"
        "/market — market summary\n"
        "/emi `<amount>` `[years]` — EMI across 6 banks\n"
        "/scrape `[brigade|prestige|all]` — run data pipeline\n"
        "/status — system health\n\n"
        "Or just ask freely:\n"
        "_Show me 3 BHK under ₹80L in Whitefield_"
    )
    await update.message.reply_text(msg, parse_mode=ParseMode.MARKDOWN)


# ── /help ──────────────────────────────────────────────────────────────────────

@require_auth
async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = (
        "📋 *Commands*\n\n"
        "*Chat*\n"
        "Type any question — the AI agent handles it.\n\n"
        "*Data*\n"
        "/projects — list 5 latest projects\n"
        "/market — market intelligence summary\n"
        "/emi `<rupees>` `[tenure_years]`\n"
        "  e.g. `/emi 5000000 20` → EMI from 6 banks\n\n"
        "*Admin / Data Pipeline*\n"
        "/scrape `all` — Brigade + Prestige\n"
        "/scrape `brigade` — Brigade only\n"
        "/scrape `prestige` — Prestige only\n\n"
        "*System*\n"
        "/status — backend health"
    )
    await update.message.reply_text(msg, parse_mode=ParseMode.MARKDOWN)


# ── /status ────────────────────────────────────────────────────────────────────

@require_auth
async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        data = await client.health()
        await update.message.reply_text(
            f"✅ Backend *{data.get('status', 'ok')}* — v{data.get('version', '?')}",
            parse_mode=ParseMode.MARKDOWN,
        )
    except Exception as exc:
        await update.message.reply_text(f"❌ Backend unreachable: {exc}")


# ── /market ────────────────────────────────────────────────────────────────────

@require_auth
async def cmd_market(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("📊 Fetching market summary…")
    try:
        data = await client.market_summary()
        lines = ["📊 *Market Summary — Bengaluru*\n"]
        if data.get("total_projects") is not None:
            lines.append(f"🏗 Total projects: *{data['total_projects']}*")
        if data.get("active_projects") is not None:
            lines.append(f"✅ Active: *{data['active_projects']}*")
        if data.get("micro_markets_count") is not None:
            lines.append(f"📍 Micro-markets: *{data['micro_markets_count']}*")
        if data.get("avg_price_per_sqft"):
            lines.append(f"💰 Avg ₹/sqft: *₹{data['avg_price_per_sqft']:,.0f}*")
        if data.get("builders_count") is not None:
            lines.append(f"🏢 Builders: *{data['builders_count']}*")
        await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)
    except Exception as exc:
        await update.message.reply_text(f"❌ {exc}")


# ── /projects ──────────────────────────────────────────────────────────────────

@require_auth
async def cmd_projects(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("🏘 Fetching latest projects…")
    try:
        data = await client.list_projects(page_size=5)
        # API may return "projects" or "items" depending on schema version
        projects = data.get("projects") or data.get("items", [])
        total = data.get("total", len(projects))
        lines = [f"🏘 *Latest Projects* (showing {len(projects)} of {total})\n"]
        for p in projects:
            name = p.get("name", "Unknown")
            locality = p.get("locality") or p.get("micro_market") or "—"
            status = (p.get("status") or "—").replace("_", " ").title()
            price_min = p.get("price_min")
            price_str = f"₹{price_min / 100_000:.1f}L" if price_min else "TBD"
            lines.append(f"• *{name}* — {locality} | {status} | {price_str}")
        await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)
    except Exception as exc:
        await update.message.reply_text(f"❌ {exc}")


# ── /emi ───────────────────────────────────────────────────────────────────────

@require_auth
async def cmd_emi(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    args = context.args
    if not args:
        await update.message.reply_text(
            "Usage: `/emi <amount> [tenure_years]`\nExample: `/emi 5000000 20`",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    try:
        principal = int(re.sub(r"[^\d]", "", args[0]))
        tenure = int(args[1]) if len(args) > 1 else 20
    except (ValueError, IndexError):
        await update.message.reply_text(
            "❌ Invalid input. Example: `/emi 5000000 20`",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    await update.message.reply_text(
        f"🧮 Calculating EMI for ₹{principal:,} over {tenure} yrs…"
    )
    try:
        data = await client.emi_compare(principal, tenure)
        comparisons = data.get("comparisons", [])
        lines = [f"🏦 *EMI Comparison* — ₹{principal / 100_000:.0f}L, {tenure} yrs\n"]
        for bank in comparisons:
            name = bank.get("bank", "—")
            emi = bank.get("emi_monthly", 0)
            rate = bank.get("interest_rate", 0)
            lines.append(f"• *{name}*: ₹{emi:,.0f}/mo @ {rate:.2f}%")
        if data.get("cheapest_bank"):
            lines.append(f"\n💡 Best deal: *{data['cheapest_bank']}*")
        if data.get("savings"):
            lines.append(f"Saves ₹{data['savings']:,.0f} vs costliest")
        await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)
    except Exception as exc:
        await update.message.reply_text(f"❌ {exc}")


# ── /scrape ────────────────────────────────────────────────────────────────────

@require_auth
async def cmd_scrape(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    builders = (context.args[0] if context.args else "all").lower()
    valid = {"brigade", "prestige", "all"}
    if builders not in valid:
        await update.message.reply_text(
            f"❌ Unknown builder `{builders}`\nValid options: brigade, prestige, all",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    await update.message.reply_text(
        f"🕷 Starting scrape for *{builders}*…\n"
        "This runs in the background — I'll send the result when it's done.",
        parse_mode=ParseMode.MARKDOWN,
    )
    try:
        data = await client.trigger_scrape(builders)
        job_id = data.get("job_id", "?")
        slugs = ", ".join(data.get("builders", [builders]))
        await update.message.reply_text(
            f"✅ Job `{job_id}` started for: *{slugs}*\n"
            f"Scraping + normalisation + embedding running in background.",
            parse_mode=ParseMode.MARKDOWN,
        )
    except Exception as exc:
        await update.message.reply_text(f"❌ Failed to start scrape: {exc}")


# ── Free text → RAG agent ──────────────────────────────────────────────────────

@require_auth
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = (update.message.text or "").strip()
    if not query:
        return

    user_id = update.effective_user.id
    cid = f"tg_{user_id}"  # per-user conversation context

    await update.message.reply_text("🤔 Thinking…")
    log.info("bot.chat", user_id=user_id, query=query[:80])

    try:
        result = await client.chat(query, conversation_id=cid)
        response = result.get("response") or "Sorry, I couldn't process that."
        sources = result.get("sources", [])

        # Append source citations
        if sources:
            names = ", ".join(s.get("name", "?") for s in sources[:3])
            response += f"\n\n_Sources: {names}_"

        await _reply(update, response)
    except Exception as exc:
        log.error("bot.chat_error", error=str(exc), user_id=user_id)
        await update.message.reply_text(f"❌ Agent error: {exc}")
