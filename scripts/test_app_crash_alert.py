from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from main import notify_app_crash


def run() -> None:
    try:
        raise RuntimeError("🧪 Тестовое аварийное завершение приложения")
    except RuntimeError as error:
        notify_app_crash(error)

    print("OK: тестовое сообщение об аварийном падении отправлено в alert-канал.")


if __name__ == "__main__":
    run()
