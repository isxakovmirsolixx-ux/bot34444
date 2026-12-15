import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError, TelegramUnauthorizedError
from aiogram.filters import ExceptionTypeFilter
from aiogram.types import BotCommand, BotCommandScopeChat, ErrorEvent

from bot.config import ADMIN_IDS, BOT_TOKEN, DB_PATH
from bot.db import Database
from bot.handlers import setup_routers
from bot.middlewares import UserMiddleware

log = logging.getLogger("safedeal")


async def on_error(event: ErrorEvent):
    log.exception("update failed", exc_info=event.exception)


async def run() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    if not BOT_TOKEN:
        raise SystemExit("В .env нет BOT_TOKEN. Вставьте новый токен из @BotFather.")
    db = Database(DB_PATH)
    await db.connect()
    bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True))
    dp = Dispatcher()
    dp.update.middleware(UserMiddleware())
    setup_routers(dp)
    dp.errors.register(on_error, ExceptionTypeFilter(Exception))
    try:
        me = await bot.get_me()
    except TelegramUnauthorizedError:
        raise SystemExit("Токен отклонён. Вставьте новый BOT_TOKEN в файл .env и запустите бота снова.")
    except TelegramNetworkError:
        raise SystemExit("Нет соединения с api.telegram.org. Проверьте сеть и запустите бота снова.")
    log.info("polling as @%s", me.username)
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Главное меню"),
            BotCommand(command="cancel", description="Отменить ввод"),
        ]
    )
    for admin_id in ADMIN_IDS:
        try:
            await bot.set_my_commands(
                [
                    BotCommand(command="start", description="Главное меню"),
                    BotCommand(command="cancel", description="Отменить ввод"),
                    BotCommand(command="admin", description="Админ-панель"),
                    BotCommand(command="reply", description="Ответ пользователю"),
                ],
                scope=BotCommandScopeChat(chat_id=admin_id),
            )
        except TelegramBadRequest:
            log.warning("commands were not set for admin %s", admin_id)
    try:
        await dp.start_polling(bot, db=db, bot_username=me.username, drop_pending_updates=True)
    finally:
        await db.close()
        await bot.session.close()


def main() -> None:
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()
