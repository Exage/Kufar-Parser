# Kufar Parser

Парсер объявлений Kufar с фильтрацией по правилам, сохранением новых объявлений в БД и отправкой уведомлений в Telegram.

Фильтр по названию находится в `parser/filters.py`, а конкретные слова задаются в `config/categories.json`.

## Что делает

- Читает правила из `config/categories.json`
- Парсит объявления с пагинацией
- Фильтрует по цене, `titleKeywords`, `titleExcludeKeywords`, `excludeKeywords`
- Сохраняет только новые объявления в таблицу `products`
- Отправляет уведомления в Telegram
- Запоминает отправленные уведомления в `notifications`

## Требования

- Python 3.9+
- PostgreSQL/MySQL/SQLite

## Установка

```bash
cd /Users/n.gorkavchuk/Desktop/Kufar-Parser
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Формат `.env`

```env
DATABASE_URL=postgresql://user:password@localhost:5432/kufar_parser
TELEGRAM_BOT_TOKEN=123456789:AA...token...
TELEGRAM_CHAT_ID=-1001234567890
TELEGRAM_ALERT_CHAT_ID=-1001234567891
POLL_INTERVAL_MINUTES=5
DB_CONNECT_TIMEOUT=10
DB_RETRY_ATTEMPTS=5
DB_RETRY_BASE_DELAY=3
DB_RETRY_MAX_DELAY=30
```

Примечания:
- `DATABASE_URL` обязателен и должен начинаться с `postgresql://`, `mysql://` или `sqlite:///`.
- Для SQLite можно использовать: `DATABASE_URL=sqlite:///kufar_parser.db`.
- `TELEGRAM_CHAT_ID` должен быть числом (для каналов/групп обычно отрицательный).
- `TELEGRAM_ALERT_CHAT_ID` — ID отдельного канала для ошибок правил и аварийного падения приложения. Бот должен иметь право публиковать в этом канале.
- Параметры `DB_*` необязательны. По умолчанию временная ошибка соединения
  повторяется 5 раз с экспоненциальной задержкой; аварийное сообщение отправляется
  только после исчерпания всех попыток.
- Временные HTTP-ошибки Kufar, включая `403 Forbidden`, повторяются автоматически.
  Если после всех попыток несколько правил остались недоступны из-за `403`, бот
  отправляет одно сводное сообщение со списком этих правил и ссылками для ручной
  проверки.

## Правила парсинга

Правила лежат в `config/categories.json`.

Поля:
- `name`: имя категории для логов и уведомлений
- `minPrice`, `maxPrice`: фильтр цены (`-1` отключает границу)
- `titleKeywords`: список вариантов, один из которых обязательно должен быть в названии объявления. Например, `["9070 xt", "9070xt"]`
- `titleExcludeKeywords`: список точечных исключений по названию. Например, чтобы правило `9070` не ловило `9070 XT`
- `keywords`: старое имя include-фильтра; работает как `titleKeywords`, если `titleKeywords` не задан
- `excludeKeywords`: список общих исключаемых слов по названию
- `categoryUrl`: URL категории Kufar

## Запуск

Один прогон:

```bash
.venv/bin/python main.py
```

Непрерывный запуск по расписанию (APScheduler):

```bash
.venv/bin/python main.py --schedule
```

Интервал задаётся в `.env` через `POLL_INTERVAL_MINUTES`.

## Полезные скрипты

Тест отправки в Telegram:

```bash
.venv/bin/python scripts/test_telegram.py
```

Тест отправки сообщения в отдельный alert-канал:

```bash
.venv/bin/python scripts/test_telegram_alert.py
```

Скрипт использует `TELEGRAM_ALERT_CHAT_ID` и отправляет в этот канал сообщение с заголовком `🧪 ТЕСТ ALERT-КАНАЛА`.

Тест сообщения о фатальном падении приложения:

```bash
.venv/bin/python scripts/test_app_crash_alert.py
```

Этот скрипт безопасно создаёт тестовый `RuntimeError` и вызывает тот же обработчик `notify_app_crash`, что используется при настоящем падении. Парсинг и работа с БД не запускаются.

Альтернативно можно проверить весь путь запуска `main.py`, не подключаясь к БД и не запуская парсер:

```bash
TEST_CRASH=true .venv/bin/python main.py
```

Команда намеренно завершится с ошибкой после отправки уведомления `🚨 ПРИЛОЖЕНИЕ УПАЛО` в alert-канал. Для неё нужны только `TELEGRAM_BOT_TOKEN` и `TELEGRAM_ALERT_CHAT_ID`.

Просмотр последних товаров из БД:

```bash
.venv/bin/python scripts/list_products.py
```

## Логи и их смысл

Формат логов:

```text
YYYY-MM-DD HH:MM:SS,ms | LEVEL | message
```

Основные события:
- `Loaded rules: N` — загружено `N` правил
- `[RULE] parsing: URL` — начат парсинг правила
- `[RULE] parsed=X | passed_filters=Y | saved_new=Z | notified=W`:
  - `parsed` — найдено объявлений
  - `passed_filters` — прошло фильтры
  - `saved_new` — новых записано в БД
  - `notified` — реально отправлено уведомлений
- `[RULE] failed, moving to next rule` — ошибка в одном правиле; цикл продолжает работу

## Автозапуск через systemd (Linux, опционально)

Создай сервис `/etc/systemd/system/kufar-parser.service`:

```ini
[Unit]
Description=Kufar Parser
After=network.target

[Service]
Type=simple
WorkingDirectory=/Users/n.gorkavchuk/Desktop/Kufar-Parser
ExecStart=/Users/n.gorkavchuk/Desktop/Kufar-Parser/.venv/bin/python main.py --schedule
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Команды:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now kufar-parser
sudo systemctl status kufar-parser
```

## Автозапуск через cron (альтернатива)

Если нужен запуск раз в N минут без постоянного процесса:

```cron
*/5 * * * * cd /Users/n.gorkavchuk/Desktop/Kufar-Parser && /Users/n.gorkavchuk/Desktop/Kufar-Parser/.venv/bin/python main.py
```
