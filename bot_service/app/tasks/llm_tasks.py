import asyncio
import logging

from aiogram import Bot

from app.core.config import settings
from app.infra.celery_app import celery_app
from app.services.openrouter_client import OpenRouterError, call_openrouter

log = logging.getLogger(__name__)


async def _send(tg_chat_id: int, text: str) -> None:
    bot = Bot(token=settings.TELEGRAM_BOT_TOKEN)
    try:
        for chunk_start in range(0, len(text), 4000):
            await bot.send_message(tg_chat_id, text[chunk_start : chunk_start + 4000])
    finally:
        await bot.session.close()


@celery_app.task(name="llm_request", bind=True, max_retries=2, default_retry_delay=5)
def llm_request(self, tg_chat_id: int, prompt: str) -> str:
    try:
        answer = call_openrouter(prompt)
    except OpenRouterError as exc:
        log.exception("openrouter failed")
        answer = f"Ошибка LLM: {exc}"

    if settings.TELEGRAM_BOT_TOKEN:
        try:
            asyncio.run(_send(tg_chat_id, answer))
        except Exception:
            log.exception("failed to send tg message")
    return answer
