# Карта API и интерфейсов

Подход API-first: контракты описаны до реализации. Проект состоит из двух независимых сервисов: статический лендинг-отчёт (`web`) и Telegram-бот (`tg`).

## 1. Веб-сервис `web` (nginx, статика)

Публичный HTTP-интерфейс без авторизации и без backend-логики.

| Метод | Путь | Ответ | Назначение |
|---|---|---|---|
| GET | `/` | `200 text/html` | Лендинг-отчёт NovaSkill: 6 блоков, интерактивы периода, воронки, штата, рекомендации |
| GET | `/assets/<file>` | `200`/`404` | CSS, JS-модули, локальные шрифты WOFF2, favicon |
| GET | `/healthz` | `200 text/plain` (`ok`) | Проверка живости контейнера, access log отключён |

Правила:

- только `GET`/`HEAD`; остальные методы → `405`;
- статика отдаётся с `Cache-Control: no-cache` (ETag/повторная валидация), в HTML подключён cache-busting `?v=...`; журналы nginx ротируются скриптом `rotate-logs.sh` (10 МБ × 5, gzip, cron ежечасно);
- заголовки безопасности: `Content-Security-Policy`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`;
- внешние запросы из браузера отсутствуют: все данные NovaSkill встроены в клиентский модуль, шрифты локальные.

## 2. Telegram-бот `tg` (Python, long polling)

HTTP-сервер не поднимается: взаимодействие с Telegram идёт через Bot API по long polling, запись в таблицу — через Google Sheets API.

### Входящие события Telegram

| Событие | Обработчик | Поведение |
|---|---|---|
| `/start`, `/help` | `handle_start`, `handle_help` | Без email — приветствие, краткая инструкция и ссылка на Google Таблицу; если в сообщении команды есть email — сохранить адрес и ответить подтверждением |
| Текстовое сообщение | `handle_text` | Извлечь валидные email; добавить каждый новой строкой на лист «Задача 2»; ответить подтверждением |
| Текст без email | `handle_text` | Строку не добавлять; ответить подсказкой с примером адреса |
| Не текстовое сообщение | `handle_other` | Ответить, что принимаются только текстовые сообщения с email |

### Исходящие вызовы

| Назначение | Метод API | Параметры |
|---|---|---|
| Получение обновлений | `https://api.telegram.org/bot<token>/getUpdates` (через aiogram long polling) | `timeout`, `allowed_updates` |
| Ответ пользователю | `https://api.telegram.org/bot<token>/sendMessage` | `chat_id`, `text`, `parse_mode=HTML` |
| Получение токена Google | `https://oauth2.googleapis.com/token` | JWT сервисного аккаунта, scope `https://www.googleapis.com/auth/spreadsheets` |
| Добавление строк | `POST https://sheets.googleapis.com/v4/spreadsheets/{spreadsheetId}/values/'Задача 2'!A:E:append` | `valueInputOption=RAW`, `insertDataOption=INSERT_ROWS`, тело `{"values": [[дата, email, telegram, имя, сообщение]]}` |

### Схема листа «Задача 2»

| Колонка | Содержимое |
|---|---|
| A | Дата и время (МСК), формат `ДД.ММ.ГГГГ ЧЧ:ММ:СС` |
| B | Email (валидный адрес) |
| C | Telegram: `@username` или `id:<число>` |
| D | Имя пользователя Telegram |
| E | Исходное сообщение (обрезано до 500 символов) |

### Служебные интерфейсы контейнера

| Интерфейс | Назначение |
|---|---|
| Heartbeat-файл `/var/log/lenivins/heartbeat` | Обновляется фоновой задачей; Docker healthcheck проверяет свежесть |
| Лог `/var/log/lenivins/bot.log` | Ротация 5 МБ × 5 файлов; переживает рестарты и пересборку контейнера |
| `python -m app.healthcheck` | Проверка heartbeat, код возврата 0/1 |

## 3. Внутренние модули лендинга

| Модуль | Ответственность |
|---|---|
| `landing/site/assets/model.js` | Чистые функции расчётов: динамика, воронка, нагрузка на менеджера, статус, штат |
| `landing/site/assets/charts.js` | Построение SVG-графиков без внешних библиотек |
| `landing/site/assets/app.js` | Состояние интерфейса, обработчики интерактивов, доступность |

## 4. Внутренние модули бота

| Модуль | Ответственность |
|---|---|
| `bot/app/config.py` | Чтение и валидация переменных окружения, без логирования секретов |
| `bot/app/email_extract.py` | Извлечение и валидация email из текста |
| `bot/app/sheets.py` | Асинхронная обёртка над Google Sheets API (`values.append`) |
| `bot/app/handlers.py` | Обработчики сообщений aiogram |
| `bot/app/logging_setup.py` | Логи в stdout и файл с ротацией, редакция токенов, `Bearer`, OAuth-токенов и PEM-ключей |
| `bot/app/health.py` | Запись и проверка свежести heartbeat |
| `bot/app/healthcheck.py` | CLI-проверка `python -m app.healthcheck` для Docker healthcheck |
| `bot/app/main.py` | Точка входа: конфигурация, polling, graceful shutdown |
