import logging

from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup

from bot.config import ADMIN_IDS, BRAND_NAME
from bot.db import Database
from bot.i18n import t
from bot.ui import deal_text, person_label

log = logging.getLogger(__name__)


async def start_media(db: Database) -> tuple[str, str]:
    kind = await db.get_setting("start_media_type", "")
    file_id = await db.get_setting("start_media_id", "")
    if kind not in {"photo", "video"} or not file_id:
        return "", ""
    return kind, file_id


async def welcome_text(db: Database, lang: str) -> str:
    brand = await db.get_setting("bot_name", BRAND_NAME)
    return t(lang, "welcome", html_escape=True, brand=brand)


async def notify(bot: Bot, user_id: int, text: str, markup: InlineKeyboardMarkup | None = None) -> bool:
    try:
        await bot.send_message(user_id, text, reply_markup=markup)
        return True
    except Exception:
        log.warning("could not message user %s", user_id)
        return False


async def notify_admins(bot: Bot, text: str, markup: InlineKeyboardMarkup | None = None) -> None:
    for admin_id in ADMIN_IDS:
        await notify(bot, admin_id, text, markup)


async def labels_for(db: Database, deal: dict, viewer_id: int | None, lang: str) -> tuple[str, str | None]:
    seller_user = await db.get_user(deal["seller_id"])
    seller = t(lang, "you", html_escape=False) if viewer_id == deal["seller_id"] else person_label(seller_user, deal["seller_id"])
    buyer = None
    if deal["buyer_id"]:
        buyer_user = await db.get_user(deal["buyer_id"])
        buyer = t(lang, "you", html_escape=False) if viewer_id == deal["buyer_id"] else person_label(buyer_user, deal["buyer_id"])
    return seller, buyer


async def render_deal(db: Database, deal: dict, viewer_id: int | None, lang: str, bot_username: str) -> str:
    seller, buyer = await labels_for(db, deal, viewer_id, lang)
    return deal_text(lang, deal, viewer_id, bot_username, seller, buyer)
