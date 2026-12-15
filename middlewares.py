from aiogram import BaseMiddleware

from bot.db import Database


class UserMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user = data.get("event_from_user")
        db: Database | None = data.get("db")
        if user is not None and db is not None and not user.is_bot:
            data["lang"] = await db.upsert_user(user.id, user.username, user.full_name)
        else:
            data["lang"] = "ru"
        return await handler(event, data)
