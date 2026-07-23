import time
from decimal import Decimal
from typing import Optional

import requests

from config.settings import (
    TELEGRAM_ALERT_CHAT_ID,
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
)
from telegram.formatter import format_product_message


def send_message(
    text: str,
    retries: int = 5,
    delay_seconds: float = 1.5,
    parse_mode: Optional[str] = "HTML",
) -> None:
    """Отправляет обычное уведомление о товаре в основной канал."""
    _send_message_to_chat(
        text=text,
        chat_id=TELEGRAM_CHAT_ID,
        chat_id_name="TELEGRAM_CHAT_ID",
        retries=retries,
        delay_seconds=delay_seconds,
        parse_mode=parse_mode,
    )


def send_alert_message(
    text: str,
    retries: int = 5,
    delay_seconds: float = 1.5,
    parse_mode: Optional[str] = "HTML",
) -> None:
    """Отправляет ошибку или аварийное уведомление в alert-канал."""
    _send_message_to_chat(
        text=text,
        chat_id=TELEGRAM_ALERT_CHAT_ID,
        chat_id_name="TELEGRAM_ALERT_CHAT_ID",
        retries=retries,
        delay_seconds=delay_seconds,
        parse_mode=parse_mode,
    )


def _send_message_to_chat(
    text: str,
    chat_id: Optional[str],
    chat_id_name: str,
    retries: int,
    delay_seconds: float,
    parse_mode: Optional[str],
) -> None:
    if not TELEGRAM_BOT_TOKEN or not chat_id:
        raise RuntimeError(
            f"TELEGRAM_BOT_TOKEN или {chat_id_name} не заданы в переменных окружения."
        )

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"

    last_error_description: Optional[str] = None
    attempts_made = 0

    for attempt in range(1, retries + 1):
        attempts_made = attempt
        try:
            payload = {
                "chat_id": chat_id,
                "text": text,
                "disable_web_page_preview": False,
            }

            if parse_mode:
                payload["parse_mode"] = parse_mode

            response = requests.post(url, json=payload, timeout=20)

            # Telegram возвращает 429, если бот отправляет слишком много сообщений.
            # В ответе Telegram обычно есть parameters.retry_after.
            if response.status_code == 429:
                retry_after = delay_seconds * attempt

                try:
                    data = response.json()
                    retry_after = data.get(
                        "parameters",
                        {},
                    ).get(
                        "retry_after",
                        retry_after,
                    )
                except ValueError:
                    pass

                print(f"Telegram rate limit: ждём {retry_after} секунд...")
                time.sleep(float(retry_after) + 1)
                continue

            response.raise_for_status()

            # Маленькая пауза после успешной отправки,
            # чтобы не упереться в лимиты Telegram.
            time.sleep(1.2)
            return

        except requests.RequestException as error:
            response = error.response
            status_code = getattr(response, "status_code", None)
            last_error_description = _get_telegram_error_description(response)

            if status_code is not None and 400 <= status_code < 500 and status_code != 429:
                break

            if attempt < retries:
                time.sleep(delay_seconds * attempt)

    message = f"Не удалось отправить сообщение в Telegram после {attempts_made} попыток."
    if last_error_description:
        message += f" Причина Telegram: {last_error_description}"

    # Не добавляем исходное исключение в traceback: его URL содержит токен бота.
    raise RuntimeError(message) from None


def _get_telegram_error_description(response: Optional[requests.Response]) -> Optional[str]:
    if response is None:
        return None

    try:
        description = response.json().get("description")
    except (ValueError, AttributeError):
        return None

    return description if isinstance(description, str) else None


def send_product_notification(
    title: str,
    price: Optional[Decimal],
    url: str,
    rule_name: str,
) -> None:
    message = format_product_message(
        title=title,
        price=price,
        url=url,
        rule_name=rule_name,
    )

    send_message(message)
