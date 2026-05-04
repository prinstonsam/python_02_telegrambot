import asyncio
import logging
import sys

from fastapi import FastAPI

from app.bot.dispatcher import build_bot, build_dispatcher
from app.core.config import settings

app = FastAPI(title=settings.APP_NAME)


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok"}


async def _run_bot() -> None:
    logging.basicConfig(level=logging.INFO)
    bot = build_bot()
    dp = build_dispatcher()
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


def run_bot() -> None:
    asyncio.run(_run_bot())


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "bot":
        run_bot()
    else:
        import uvicorn

        uvicorn.run("app.main:app", host="0.0.0.0", port=8080)
