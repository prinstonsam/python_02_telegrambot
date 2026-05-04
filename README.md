# Двухсервисная система LLM-консультаций

Распределённая система из двух независимых сервисов:

- **Auth Service** (FastAPI) — регистрация пользователей, логин, выпуск JWT.
- **Bot Service** (aiogram + Celery) — Telegram-бот, валидирующий JWT и
  выполняющий LLM-запросы через OpenRouter асинхронно через RabbitMQ + Celery.
  Redis используется для хранения JWT, привязанного к Telegram user_id, а
  также как result backend Celery.

## Архитектура

```
┌──────────┐  POST /auth/register   ┌──────────────┐
│  Swagger │ ───────────────────▶   │ Auth Service │ ── SQLite/Postgres
│  / curl  │  POST /auth/login      │  (FastAPI)   │
└──────────┘  GET  /auth/me         └──────────────┘
                  │  JWT
                  ▼
            ┌──────────┐ /token <jwt> ┌─────────────┐  publish  ┌──────────┐
 Telegram ──│ aiogram  │─────────────▶│ Bot Service │──────────▶│ RabbitMQ │
   User     │   bot    │  text msg    │  handlers   │           └─────┬────┘
            └──────────┘              └──────┬──────┘                 │
                  ▲                          │ check JWT              │
                  │                          ▼                        │
                  │                   ┌────────────┐                  │
                  │                   │   Redis    │                  │
                  │                   │ token:<id> │                  │
                  │                   └────────────┘                  │
                  │                                                   │
                  │   send answer       ┌───────────────┐    consume  │
                  └────────────────────│ Celery worker │◀─────────────┘
                                        │ → OpenRouter │
                                        └───────────────┘
```

## Структура

```
02_final/
├── auth_service/        # FastAPI: регистрация, логин, JWT
│   ├── app/
│   │   ├── core/        # config, security, exceptions
│   │   ├── db/          # base, session, models
│   │   ├── schemas/     # pydantic
│   │   ├── repositories/users.py
│   │   ├── usecases/auth.py
│   │   └── api/         # deps, routes_auth, router
│   └── tests/           # unit (security) + интеграционные (httpx ASGI)
├── bot_service/         # aiogram + Celery + Redis
│   ├── app/
│   │   ├── core/        # config, jwt
│   │   ├── infra/       # redis, celery_app
│   │   ├── tasks/       # llm_tasks (Celery task)
│   │   ├── services/    # openrouter_client
│   │   └── bot/         # dispatcher, handlers
│   └── tests/           # jwt unit, handlers (fakeredis + pytest-mock), respx
└── docker-compose.yml   # rabbitmq + redis + auth + bot + worker
```

## Запуск через docker-compose

1. Заполни секреты:
   - `auth_service/.env` — `JWT_SECRET` (общий с ботом).
   - `bot_service/.env` — `TELEGRAM_BOT_TOKEN`, `OPENROUTER_API_KEY`,
     `JWT_SECRET` (тот же, что у Auth Service).
2. Запуск:
   ```bash
   docker compose up --build
   ```
3. Swagger Auth Service: <http://localhost:8000/docs>
4. RabbitMQ Management UI: <http://localhost:15672> (guest/guest).

## Локальный запуск без Docker

```bash
# auth
cd auth_service
uv venv && source .venv/bin/activate
uv pip install -e .
uvicorn app.main:app --reload

# bot (в отдельных терминалах)
cd bot_service
uv venv && source .venv/bin/activate
uv pip install -e .
# Поднимите rabbitmq и redis локально (например, через docker run)
celery -A app.infra.celery_app.celery_app worker --loglevel=info
python -m app.main bot
```

## Пользовательский сценарий

1. Через Swagger Auth Service: `POST /auth/register` с
   `surname@email.com` и паролем.
2. `POST /auth/login` (form-data: `username`, `password`) → `access_token`.
3. В Telegram-боте: `/token <jwt>`. Бот сохранит токен в Redis под ключом
   `token:<tg_user_id>` с TTL.
4. Любой текст в боте → бот валидирует JWT, публикует задачу в RabbitMQ,
   Celery-воркер вызывает OpenRouter и присылает ответ.

Без действующего токена бот отказывает в доступе и просит авторизоваться.

## Демонстрация работы

### Auth Service (Swagger)

`POST /auth/register` — создание пользователя:

![register](screenshots/01_register.png)

`POST /auth/login` — логин и выдача JWT:

![login](screenshots/02_login.png)

`GET /auth/me` — профиль по JWT:

![/auth/me](screenshots/03_auth_me.png)

### Telegram-бот и LLM

Передача токена и ответ от LLM через очередь Celery → OpenRouter:

![tg/openrouter 1](screenshots/04_openrouter.png)
![tg/openrouter 2](screenshots/04_openrouter_01.png)

### RabbitMQ (брокер задач)

Активные очереди Celery, consumers и счётчики сообщений:

![rabbitmq overview](screenshots/05_rabitmq_01.png)
![rabbitmq queues](screenshots/05_rabitmq_02.png)
![rabbitmq queue detail](screenshots/05_rabitmq_03.png)

## Тесты

```bash
# Auth Service
cd auth_service
uv pip install -e .
pytest -q

# Bot Service
cd bot_service
uv pip install -e .
pytest -q
```

Что покрыто:

**Auth Service**
- `tests/test_security.py` — `hash_password`, `verify_password`,
  `create_access_token`, `decode_token` (включая истёкший / битый токены).
- `tests/test_auth_api.py` — полный цикл `register → login → /me` через
  `httpx.ASGITransport` поверх in-memory SQLite, плюс негативные сценарии:
  409 на дубликат email, 401 на неверный пароль / без токена / битый токен.

**Bot Service**
- `tests/test_jwt.py` — валидация JWT (валидный, мусор, истёкший, чужая подпись).
- `tests/test_handlers.py` — обработчики через `fakeredis` (патчится
  `app.bot.handlers.get_redis`) и `pytest-mock` для `llm_request.delay`:
  - `/token <jwt>` сохраняет токен в Redis под `token:<tg_user_id>`,
  - текст без токена не дёргает Celery,
  - текст с валидным токеном дёргает `llm_request.delay(chat_id, text)`,
  - текст с битым токеном не дёргает Celery.
- `tests/test_openrouter.py` — клиент OpenRouter через `respx` (200 OK,
  не-200, неожиданная форма ответа).

Прогон тестов:

![pytest auth_service](screenshots/06_test_auth_service.png)
![pytest bot_service](screenshots/06_test_bot_service.png)

## Что подтверждает корректную реализацию

- Auth Service хранит хеши паролей, не plain.
- JWT содержит `sub`, `role`, `iat`, `exp`. Подпись проверяется в Bot Service
  без обращения к БД Auth Service.
- Bot Service не регистрирует пользователей и не выпускает токены.
- LLM-запрос не выполняется в хэндлере: бот публикует задачу в RabbitMQ,
  её забирает Celery worker и отправляет ответ пользователю.
- Redis реально используется как хранилище токенов и result backend Celery.
