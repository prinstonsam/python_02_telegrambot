from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from jose import jwt

from app.bot import handlers
from app.core.config import settings


def _valid_token() -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "7",
        "role": "user",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=10)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALG)


class FakeMessage:
    def __init__(self, text: str, *, user_id: int = 100, chat_id: int = 100):
        self.text = text
        self.from_user = SimpleNamespace(id=user_id)
        self.chat = SimpleNamespace(id=chat_id)
        self.answers: list[str] = []

    async def answer(self, text: str) -> None:
        self.answers.append(text)


@pytest.mark.asyncio
async def test_token_command_saves_to_redis(patch_redis):
    token = _valid_token()
    msg = FakeMessage(f"/token {token}", user_id=42)

    await handlers.on_token(msg)

    stored = await patch_redis.get("token:42")
    assert stored == token
    assert any("принят" in a.lower() for a in msg.answers)


@pytest.mark.asyncio
async def test_token_command_rejects_garbage(patch_redis):
    msg = FakeMessage("/token totally-not-a-jwt", user_id=42)

    await handlers.on_token(msg)

    assert await patch_redis.get("token:42") is None
    assert msg.answers and "не принят" in msg.answers[0].lower()


@pytest.mark.asyncio
async def test_text_without_token_does_not_call_celery(patch_redis, mocker):
    delay = mocker.patch("app.bot.handlers.llm_request.delay")
    msg = FakeMessage("Привет, бот", user_id=42)

    await handlers.on_text(msg)

    delay.assert_not_called()
    assert msg.answers and "токен" in msg.answers[0].lower()


@pytest.mark.asyncio
async def test_text_with_token_calls_celery(patch_redis, mocker):
    await patch_redis.set("token:42", _valid_token(), ex=3600)
    delay = mocker.patch("app.bot.handlers.llm_request.delay")
    msg = FakeMessage("Расскажи про Spark", user_id=42, chat_id=999)

    await handlers.on_text(msg)

    delay.assert_called_once_with(999, "Расскажи про Spark")
    assert msg.answers and "принят" in msg.answers[0].lower()


@pytest.mark.asyncio
async def test_text_with_invalid_token_does_not_call_celery(patch_redis, mocker):
    await patch_redis.set("token:42", "garbage-token", ex=3600)
    delay = mocker.patch("app.bot.handlers.llm_request.delay")
    msg = FakeMessage("Привет", user_id=42)

    await handlers.on_text(msg)

    delay.assert_not_called()
    assert msg.answers and "невалид" in msg.answers[0].lower()
