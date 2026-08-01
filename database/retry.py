import logging
import random
import time
from functools import wraps
from typing import Callable, Optional, TypeVar, cast

from sqlalchemy.exc import OperationalError


logger = logging.getLogger(__name__)

R = TypeVar("R")


def retry_database(
    attempts: int = 5,
    base_delay: float = 3,
    max_delay: float = 30,
    dispose_callback: Optional[Callable[[], None]] = None,
) -> Callable[[Callable[..., R]], Callable[..., R]]:
    """Повторяет операцию только при временной ошибке соединения с БД."""
    if attempts < 1:
        raise ValueError("attempts должен быть не меньше 1")
    if base_delay < 0 or max_delay < 0:
        raise ValueError("Задержки retry не могут быть отрицательными")

    def decorator(func: Callable[..., R]) -> Callable[..., R]:
        @wraps(func)
        def wrapper(*args: object, **kwargs: object) -> R:
            failed_attempts = 0

            for attempt in range(1, attempts + 1):
                try:
                    result = func(*args, **kwargs)
                    if failed_attempts:
                        logger.info(
                            "Подключение к PostgreSQL восстановлено после %s ошибок.",
                            failed_attempts,
                        )
                    return result
                except OperationalError:
                    failed_attempts += 1

                    if dispose_callback is not None:
                        try:
                            dispose_callback()
                        except Exception:
                            logger.warning(
                                "Не удалось сбросить пул соединений с БД.",
                                exc_info=True,
                            )

                    if attempt == attempts:
                        logger.error(
                            "PostgreSQL недоступен после %s попыток.",
                            attempts,
                        )
                        raise

                    delay = min(
                        base_delay * 2 ** (attempt - 1),
                        max_delay,
                    )
                    delay += random.uniform(0, 1)

                    logger.warning(
                        "Временная ошибка PostgreSQL. Попытка %s/%s. "
                        "Повтор через %.1f сек. Тип ошибки: OperationalError.",
                        attempt,
                        attempts,
                        delay,
                    )
                    time.sleep(delay)

            raise AssertionError("Недостижимая ветка retry_database")

        return cast(Callable[..., R], wrapper)

    return decorator
