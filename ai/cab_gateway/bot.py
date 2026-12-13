"""cab-gateway — bot Telegram du cabinet (jeton propre au cabinet, aucun lien avec l'Hermes Doosys).

Lot 0 : démarre si TELEGRAM_BOT_TOKEN est présent (commande /start avec explication de l'appairage), sinon reste en
veille avec /health. Lot 7 : appairage par code (cabinet.telegram.link), photo/PDF → cabinet.piece via cab-mcp,
questions → agent « Assistant client », notifications et relances. Interface `channels` prévue pour WhatsApp.
Env : TELEGRAM_BOT_TOKEN, ODOO_URL, ODOO_DB, ODOO_API_KEY, MCP_URL, GATEWAY_PORT.
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.health import serve_health  # noqa: E402

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("cab-gateway")
STATE = {"status": "idle", "service": "cab-gateway", "telegram": False, "channels": ["telegram"], "whatsapp": "non implémenté"}


async def run_telegram(token: str) -> None:
    from telegram import Update
    from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters

    async def start(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        await update.message.reply_text(
            "Bonjour. Je suis l'assistant de votre cabinet comptable. Pour relier ce compte à votre dossier, envoyez le "
            "code d'appairage remis par votre cabinet : /lier CODE. (Appairage disponible au lot 7.)")

    async def doc(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        await update.message.reply_text("Pièce reçue. Le dépôt automatique dans votre dossier sera activé au lot 7.")

    app = ApplicationBuilder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.ALL, doc))
    STATE.update(status="ok", telegram=True)
    log.info("bot Telegram en écoute (polling)")
    async with app:
        await app.start()
        await app.updater.start_polling()
        while True:
            await asyncio.sleep(3600)


def main() -> None:
    serve_health(int(os.environ.get("GATEWAY_PORT", "8023")), lambda: STATE)
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        log.info("TELEGRAM_BOT_TOKEN absent : passerelle en veille")
        while True:
            time.sleep(3600)
    asyncio.run(run_telegram(token))


if __name__ == "__main__":
    main()
