import logging
import os
import sys
import time
from telebot import TeleBot


class TelegramAdminAlertHandler(logging.Handler):
    """Mengirim notifikasi otomatis ke ADMIN_CHAT_ID saat terjadi log CRITICAL."""

    def __init__(self, chat_id: str | None, cooldown_seconds: int = 30):
        super().__init__(level=logging.CRITICAL)
        self.bot: TeleBot | None = None
        self.chat_id = chat_id
        self.cooldown_seconds = cooldown_seconds
        self._last_sent: dict[str, float] = {}

    def set_bot(self, bot: TeleBot) -> None:
        self.bot = bot

    def emit(self, record: logging.LogRecord) -> None:
        if not self.bot or not self.chat_id:
            return

        now = time.monotonic()
        dedup_key = f"{record.levelname}:{record.getMessage()[:80]}"
        last_time = self._last_sent.get(dedup_key, 0.0)
        if (now - last_time) < self.cooldown_seconds:
            return
        self._last_sent[dedup_key] = now

        try:
            formatted_msg = self.format(record)
            alert_text = (
                "🚨 CRITICAL ALERT - AI LLM AMIR KHAN\n\n"
                f"{formatted_msg[:3500]}"
            )
            self.bot.send_message(self.chat_id, alert_text)
        except Exception as exc:
            print(
                f"[TelegramAdminAlertHandler] Gagal kirim alert ke admin: {exc}",
                file=sys.stderr,
            )


def setup_ai_logger(
    name: str = "amir_khan_bot",
) -> tuple[logging.Logger, TelegramAdminAlertHandler]:
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)

    admin_chat_id = os.getenv("ADMIN_CHAT_ID")
    alert_handler = TelegramAdminAlertHandler(
        chat_id=admin_chat_id, cooldown_seconds=30
    )
    alert_handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    )

    if not any(isinstance(h, TelegramAdminAlertHandler) for h in logger.handlers):
        logger.addHandler(alert_handler)
    else:
        for h in logger.handlers:
            if isinstance(h, TelegramAdminAlertHandler):
                alert_handler = h
                break

    return logger, alert_handler