"""Telegram bot that collects your ideas and thoughts in a local SQLite database.

Every plain-text message you send to the bot is saved with a timestamp.
Use /list, /search and /export to get them back out again.
"""
import logging
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

DB_PATH = Path(os.environ.get("IDEAS_DB_PATH", Path(__file__).parent / "ideas.db"))

ALLOWED_USER_IDS: set[int] = {
    int(uid) for uid in os.environ.get("TELEGRAM_ALLOWED_USER_IDS", "").split(",") if uid.strip()
}


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ideas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            text TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    return conn


def is_allowed(user_id: int) -> bool:
    return not ALLOWED_USER_IDS or user_id in ALLOWED_USER_IDS


async def guard(update: Update) -> bool:
    user = update.effective_user
    if user is None or not is_allowed(user.id):
        if update.message:
            await update.message.reply_text(
                "Dieser Bot ist privat konfiguriert. Deine User-ID ist nicht freigeschaltet."
            )
        return False
    return True


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard(update):
        return
    await update.message.reply_text(
        "Hi! Schick mir einfach eine Nachricht mit deiner Idee oder deinem Gedanken, "
        "ich notiere sie.\n\n"
        "Befehle:\n"
        "/list [n] - letzte n Ideen anzeigen (Standard 10)\n"
        "/search <text> - Ideen durchsuchen\n"
        "/export - alle Ideen als Textdatei senden\n"
        "/delete <id> - eine Idee löschen\n"
        "/myid - deine Telegram User-ID anzeigen"
    )


async def myid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    await update.message.reply_text(f"Deine User-ID: {user.id}")


async def save_idea(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard(update):
        return
    text = update.message.text
    user = update.effective_user
    now = datetime.now(timezone.utc).isoformat()
    with closing(get_db()) as conn:
        cur = conn.execute(
            "INSERT INTO ideas (user_id, text, created_at) VALUES (?, ?, ?)",
            (user.id, text, now),
        )
        conn.commit()
        idea_id = cur.lastrowid
    await update.message.reply_text(f"✅ Gespeichert (#{idea_id})")


async def list_ideas(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard(update):
        return
    limit = 10
    if context.args:
        try:
            limit = max(1, min(int(context.args[0]), 100))
        except ValueError:
            pass
    user = update.effective_user
    with closing(get_db()) as conn:
        rows = conn.execute(
            "SELECT id, text, created_at FROM ideas WHERE user_id = ? "
            "ORDER BY id DESC LIMIT ?",
            (user.id, limit),
        ).fetchall()
    if not rows:
        await update.message.reply_text("Noch keine Ideen gespeichert.")
        return
    lines = [f"#{rid} ({created_at[:16].replace('T', ' ')}): {text}" for rid, text, created_at in rows]
    await update.message.reply_text("\n\n".join(lines))


async def search_ideas(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard(update):
        return
    if not context.args:
        await update.message.reply_text("Nutzung: /search <suchbegriff>")
        return
    query = " ".join(context.args)
    user = update.effective_user
    with closing(get_db()) as conn:
        rows = conn.execute(
            "SELECT id, text, created_at FROM ideas WHERE user_id = ? AND text LIKE ? "
            "ORDER BY id DESC LIMIT 50",
            (user.id, f"%{query}%"),
        ).fetchall()
    if not rows:
        await update.message.reply_text("Keine Treffer.")
        return
    lines = [f"#{rid} ({created_at[:16].replace('T', ' ')}): {text}" for rid, text, created_at in rows]
    await update.message.reply_text("\n\n".join(lines))


async def delete_idea(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard(update):
        return
    if not context.args:
        await update.message.reply_text("Nutzung: /delete <id>")
        return
    try:
        idea_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("Ungültige ID.")
        return
    user = update.effective_user
    with closing(get_db()) as conn:
        cur = conn.execute(
            "DELETE FROM ideas WHERE id = ? AND user_id = ?", (idea_id, user.id)
        )
        conn.commit()
    if cur.rowcount:
        await update.message.reply_text(f"🗑️ #{idea_id} gelöscht.")
    else:
        await update.message.reply_text("Keine Idee mit dieser ID gefunden.")


async def export_ideas(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard(update):
        return
    user = update.effective_user
    with closing(get_db()) as conn:
        rows = conn.execute(
            "SELECT id, text, created_at FROM ideas WHERE user_id = ? ORDER BY id ASC",
            (user.id,),
        ).fetchall()
    if not rows:
        await update.message.reply_text("Noch keine Ideen gespeichert.")
        return
    content = "\n\n".join(
        f"#{rid} [{created_at}]\n{text}" for rid, text, created_at in rows
    )
    export_path = Path(f"/tmp/ideas_export_{user.id}.txt")
    export_path.write_text(content, encoding="utf-8")
    with export_path.open("rb") as f:
        await update.message.reply_document(f, filename="ideen.txt")
    export_path.unlink(missing_ok=True)


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit(
            "TELEGRAM_BOT_TOKEN ist nicht gesetzt. Siehe README.md für die Einrichtung."
        )

    application = Application.builder().token(token).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", start))
    application.add_handler(CommandHandler("myid", myid))
    application.add_handler(CommandHandler("list", list_ideas))
    application.add_handler(CommandHandler("search", search_ideas))
    application.add_handler(CommandHandler("delete", delete_idea))
    application.add_handler(CommandHandler("export", export_ideas))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, save_idea))

    logger.info("Bot gestartet, Datenbank: %s", DB_PATH)
    application.run_polling()


if __name__ == "__main__":
    main()
