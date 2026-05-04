from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from app.core.config import settings
from app.core.jwt import JWTValidationError, decode_and_validate
from app.infra.redis import get_redis
from app.tasks.llm_tasks import llm_request

router = Router()


def _token_key(tg_user_id: int) -> str:
    return f"token:{tg_user_id}"


@router.message(CommandStart())
async def on_start(message: Message) -> None:
    await message.answer(
        "Привет! Я LLM-бот. Сначала пройди авторизацию в Auth Service "
        "и пришли мне токен командой:\n\n/token <jwt>"
    )


@router.message(Command("token"))
async def on_token(message: Message) -> None:
    if message.from_user is None or message.text is None:
        return
    parts = message.text.strip().split(maxsplit=1)
    if len(parts) != 2 or not parts[1].strip():
        await message.answer("Использование: /token <jwt>")
        return
    token = parts[1].strip()

    try:
        decode_and_validate(token)
    except JWTValidationError as exc:
        await message.answer(f"Токен не принят: {exc}")
        return

    redis = get_redis()
    await redis.set(
        _token_key(message.from_user.id),
        token,
        ex=settings.TOKEN_TTL_SECONDS,
    )
    await message.answer("Токен принят и сохранён. Можешь задавать вопросы.")


@router.message()
async def on_text(message: Message) -> None:
    if message.from_user is None or not message.text:
        return

    redis = get_redis()
    token = await redis.get(_token_key(message.from_user.id))
    if not token:
        await message.answer(
            "Нет действующего токена. Пройди авторизацию в Auth Service "
            "и пришли токен командой /token <jwt>."
        )
        return

    try:
        decode_and_validate(token if isinstance(token, str) else token.decode())
    except JWTValidationError as exc:
        await message.answer(f"Токен невалиден ({exc}). Пришли новый /token <jwt>.")
        return

    llm_request.delay(message.chat.id, message.text)
    await message.answer("Запрос принят, скоро вернусь с ответом.")
