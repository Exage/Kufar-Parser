from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from telegram.bot import send_alert_message


def run() -> None:
    send_alert_message(
        "🧪 ТЕСТ ALERT-КАНАЛА\n\n"
        "Если вы видите это сообщение, TELEGRAM_ALERT_CHAT_ID настроен верно."
    )
    print("OK: тестовое alert-сообщение отправлено в Telegram.")


if __name__ == "__main__":
    run()
