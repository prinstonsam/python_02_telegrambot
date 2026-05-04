from aiogram import Bot, Dispatcher

from app.bot.handlers import router
from app.core.config import settings


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher()
    dp.include_router(router)
    return dp


def build_bot() -> Bot:
    return Bot(token=settings.TELEGRAM_BOT_TOKEN)
