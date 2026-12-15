from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message, ReplyKeyboardMarkup, ReplyKeyboardRemove

from bot.config import SYMBOLS
from bot.i18n import t
from bot.money import fee_minor, format_amount, net_minor


def person_label(user: dict | None, user_id: int) -> str:
    if user and user.get("username"):
        return f"@{user['username']}"
    if user and user.get("full_name"):
        return user["full_name"]
    return str(user_id)


def deal_text(lang: str, deal: dict, viewer_id: int | None, bot_username: str, seller: str, buyer: str | None) -> str:
    amount = deal["amount_minor"]
    currency = deal["currency"]
    symbol = SYMBOLS[currency]
    lines = [
        t(lang, "deal_head", html_escape=True, code=deal["code"]),
        t(lang, "deal_status", html_escape=True, status=t(lang, f"status_{deal['status']}", html_escape=False)),
        t(lang, "deal_amount", html_escape=True, symbol=symbol, amount=format_amount(amount, currency), currency=currency),
        t(lang, "deal_fee", html_escape=True, symbol=symbol, fee=format_amount(fee_minor(amount), currency), currency=currency),
        t(lang, "deal_net", html_escape=True, symbol=symbol, net=format_amount(net_minor(amount), currency), currency=currency),
        t(lang, "deal_desc", html_escape=True, description=deal["description"]),
        t(lang, "deal_seller", html_escape=True, seller=seller),
    ]
    if buyer:
        lines.append(t(lang, "deal_buyer", html_escape=True, buyer=buyer))
    if viewer_id == deal["seller_id"] and deal["status"] == "open" and deal["code"] != "------":
        link = f"https://t.me/{bot_username}?start={deal['code']}" if bot_username else deal["code"]
        lines.append(t(lang, "deal_share", html_escape=True, code=deal["code"], link=link))
    if deal.get("pay_info") and viewer_id in (deal["buyer_id"], deal["seller_id"]):
        lines.append(t(lang, "deal_pay_info", html_escape=True, info=deal["pay_info"]))
    return "\n".join(lines)


def balance_text(lang: str, balances: dict) -> str:
    from bot.config import CURRENCIES

    lines = [t(lang, "balance_title", html_escape=True)]
    for currency in CURRENCIES:
        row = balances[currency]
        lines.append(
            t(
                lang,
                "balance_line",
                html_escape=True,
                symbol=SYMBOLS[currency],
                code=currency,
                available=format_amount(row["available"], currency),
                hold=format_amount(row["hold"], currency),
            )
        )
    return "\n".join(lines)


Markup = InlineKeyboardMarkup | ReplyKeyboardMarkup | None


async def hide_bottom_keyboard(message: Message) -> None:
    ghost = await message.answer("\u2060", reply_markup=ReplyKeyboardRemove())
    try:
        await ghost.delete()
    except TelegramBadRequest:
        pass


async def send_welcome(message: Message, text: str, markup: Markup, media_type: str, file_id: str) -> None:
    if media_type in {"photo", "video"} and file_id:
        caption = text if len(text) <= 1024 else None
        keyboard = markup if caption is not None else None
        if media_type == "photo":
            await message.answer_photo(file_id, caption=caption, reply_markup=keyboard)
        else:
            await message.answer_video(file_id, caption=caption, reply_markup=keyboard)
        if caption is None and markup is not None:
            await message.answer(text, reply_markup=markup)
        await hide_bottom_keyboard(message)
        return
    await show_message(message, text, markup)


async def show_message(message: Message, text: str, markup: Markup = None) -> None:
    if isinstance(markup, InlineKeyboardMarkup):
        await message.answer(text, reply_markup=markup)
        await hide_bottom_keyboard(message)
        return
    await message.answer(text, reply_markup=ReplyKeyboardRemove())


async def show_callback(
    call: CallbackQuery,
    text: str,
    markup: Markup = None,
    alert: str | None = None,
) -> None:
    await call.answer(alert, show_alert=bool(alert))
    await hide_bottom_keyboard(call.message)
    if isinstance(markup, ReplyKeyboardMarkup):
        await call.message.answer(text)
        return
    try:
        await call.message.edit_text(text, reply_markup=markup)
    except TelegramBadRequest as exc:
        if "message is not modified" in str(exc):
            return
        await call.message.answer(text, reply_markup=markup)
