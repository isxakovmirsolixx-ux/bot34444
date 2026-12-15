from aiogram import Bot
from aiogram.enums import ParseMode
from aiogram.types import InlineKeyboardMarkup, Message

from config import BANNER_FILE_ID


async def send_screen(
    message: Message,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    *,
    edit: bool = False,
) -> Message:
    """Отправить или отредактировать экран. При наличии BANNER_FILE_ID — анимация с подписью."""
    bot: Bot = message.bot
    chat_id = message.chat.id

    if BANNER_FILE_ID and not edit:
        return await bot.send_animation(
            chat_id=chat_id,
            animation=BANNER_FILE_ID,
            caption=text,
            reply_markup=reply_markup,
            parse_mode=ParseMode.HTML,
        )

    if edit and message.caption is not None:
        return await message.edit_caption(
            caption=text,
            reply_markup=reply_markup,
            parse_mode=ParseMode.HTML,
        )
    if edit:
        return await message.edit_text(
            text=text,
            reply_markup=reply_markup,
            parse_mode=ParseMode.HTML,
        )

    return await bot.send_message(
        chat_id=chat_id,
        text=text,
        reply_markup=reply_markup,
        parse_mode=ParseMode.HTML,
    )