from pathlib import Path
import sys
from decimal import Decimal

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from telegram.bot import send_message
from telegram.formatter import format_product_message


def run() -> None:
    message = (
        format_product_message(
            title="Тестовое сообщение",
            price=Decimal("1235"),
            url="https://www.kufar.by/item/1075543326?block_name=main&page=1&rank=35&searchId=3f02c9b0-95cb-4310-bd67-37ba040e114d&total_rank=35",
            rule_name="Тест",
        )
        + "\n\n<i>* - Это тест форматирования сообщения</i>"
    )

    send_message(message)
    print("OK: тестовое сообщение с форматированием отправлено в Telegram.")


if __name__ == "__main__":
    run()
