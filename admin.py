from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.config import ADMIN_IDS, BRAND_NAME, SYMBOLS
from bot.db import Database
from bot.i18n import t
from bot.keyboards import (
    admin_deals_menu,
    admin_menu,
    admin_withdrawals_menu,
    back_menu,
    deal_menu,
    start_media_menu,
    withdrawal_review_menu,
)
from bot.money import format_amount
from bot.services import notify, render_deal, start_media, welcome_text
from bot.states import AdminForm
from bot.ui import person_label, send_welcome, show_callback, show_message

router = Router()
router.message.filter(F.chat.type == "private")
router.callback_query.filter(F.message.chat.type == "private")


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


@router.message(Command("cancel"))
async def cancel_input(message: Message, state: FSMContext, db: Database, lang: str):
    await state.clear()
    from bot.keyboards import main_menu

    kind, file_id = await start_media(db)
    await send_welcome(message, await welcome_text(db, lang), main_menu(lang, is_admin(message.from_user.id)), kind, file_id)


@router.message(Command("reply"))
async def reply_to_user(message: Message, command: CommandObject, db: Database, lang: str):
    if not is_admin(message.from_user.id):
        await show_message(message, t(lang, "not_admin", html_escape=True))
        return
    raw = (command.args or "").strip()
    parts = raw.split(maxsplit=1)
    if len(parts) < 2 or not parts[0].isdigit():
        await show_message(message, t(lang, "reply_usage", html_escape=True))
        return
    user_id = int(parts[0])
    user = await db.get_user(user_id)
    user_lang = user["language"] if user else "ru"
    sent = await notify(message.bot, user_id, t(user_lang, "admin_reply", html_escape=True, text=parts[1]))
    await show_message(message, t(lang, "reply_sent" if sent else "reply_bad_user", html_escape=True))


@router.message(Command("admin"))
@router.callback_query(F.data == "a:home")
async def admin_home(event: Message | CallbackQuery, state: FSMContext, db: Database, lang: str):
    await state.clear()
    user = event.from_user
    if not is_admin(user.id):
        if isinstance(event, CallbackQuery):
            await show_callback(event, t(lang, "not_admin", html_escape=True), alert=t(lang, "not_admin", html_escape=False))
        else:
            await show_message(event, t(lang, "not_admin", html_escape=True))
        return
    stats = await db.stats()
    text = t(
        lang,
        "admin_home",
        html_escape=True,
        brand=await db.get_setting("bot_name", BRAND_NAME),
        users=stats["users"],
        deals=stats["active_deals"],
        payouts=stats["payouts"],
    )
    if isinstance(event, CallbackQuery):
        await show_callback(event, text, admin_menu(lang))
    else:
        await show_message(event, text, admin_menu(lang))


@router.callback_query(F.data == "a:name")
async def ask_bot_name(call: CallbackQuery, state: FSMContext, db: Database, lang: str):
    if not is_admin(call.from_user.id):
        await call.answer(t(lang, "not_admin", html_escape=False), show_alert=True)
        return
    brand = await db.get_setting("bot_name", BRAND_NAME)
    await state.set_state(AdminForm.bot_name)
    await show_callback(call, t(lang, "bot_name_prompt", html_escape=True, brand=brand), back_menu(lang))


@router.message(AdminForm.bot_name, F.text, ~F.text.startswith("/"))
async def save_bot_name(message: Message, state: FSMContext, db: Database, lang: str):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    name = " ".join((message.text or "").split())
    if not name or len(name) > 64:
        await show_message(message, t(lang, "bot_name_invalid", html_escape=True), back_menu(lang))
        return
    await db.set_setting("bot_name", name)
    await state.clear()
    await show_message(message, t(lang, "bot_name_saved", html_escape=True, brand=name), admin_menu(lang))


def media_label(lang: str, kind: str) -> str:
    if kind == "photo":
        return t(lang, "media_photo", html_escape=False)
    if kind == "video":
        return t(lang, "media_video", html_escape=False)
    return t(lang, "media_none", html_escape=False)


@router.callback_query(F.data == "a:media")
async def media_home(call: CallbackQuery, state: FSMContext, db: Database, lang: str):
    if not is_admin(call.from_user.id):
        await call.answer(t(lang, "not_admin", html_escape=False), show_alert=True)
        return
    await state.clear()
    kind, _file_id = await start_media(db)
    await show_callback(
        call,
        t(lang, "media_screen", html_escape=True, current=media_label(lang, kind)),
        start_media_menu(lang, bool(kind)),
    )


@router.callback_query(F.data.in_({"a:media:photo", "a:media:video"}))
async def ask_start_media(call: CallbackQuery, state: FSMContext, lang: str):
    if not is_admin(call.from_user.id):
        await call.answer(t(lang, "not_admin", html_escape=False), show_alert=True)
        return
    kind = "photo" if call.data.endswith("photo") else "video"
    await state.set_state(AdminForm.start_media)
    await state.update_data(media_kind=kind)
    key = "media_ask_photo" if kind == "photo" else "media_ask_video"
    await show_callback(call, t(lang, key, html_escape=True), back_menu(lang))


@router.callback_query(F.data == "a:media:clear")
async def clear_start_media(call: CallbackQuery, state: FSMContext, db: Database, lang: str):
    if not is_admin(call.from_user.id):
        await call.answer(t(lang, "not_admin", html_escape=False), show_alert=True)
        return
    await state.clear()
    await db.delete_setting("start_media_type")
    await db.delete_setting("start_media_id")
    await show_callback(call, t(lang, "media_cleared", html_escape=True), start_media_menu(lang, False))


@router.message(AdminForm.start_media, F.photo)
async def save_start_photo(message: Message, state: FSMContext, db: Database, lang: str):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    if data.get("media_kind") != "photo":
        await show_message(message, t(lang, "media_bad", html_escape=True), back_menu(lang))
        return
    await db.set_setting("start_media_type", "photo")
    await db.set_setting("start_media_id", message.photo[-1].file_id)
    await state.clear()
    await show_message(message, t(lang, "media_saved", html_escape=True), admin_menu(lang))


@router.message(AdminForm.start_media, F.video)
async def save_start_video(message: Message, state: FSMContext, db: Database, lang: str):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    if data.get("media_kind") != "video":
        await show_message(message, t(lang, "media_bad", html_escape=True), back_menu(lang))
        return
    await db.set_setting("start_media_type", "video")
    await db.set_setting("start_media_id", message.video.file_id)
    await state.clear()
    await show_message(message, t(lang, "media_saved", html_escape=True), admin_menu(lang))


@router.message(AdminForm.start_media)
async def save_start_media_wrong(message: Message, lang: str):
    await show_message(message, t(lang, "media_bad", html_escape=True), back_menu(lang))


@router.callback_query(F.data == "a:deals")
async def admin_deals(call: CallbackQuery, db: Database, lang: str):
    if not is_admin(call.from_user.id):
        await call.answer(t(lang, "not_admin", html_escape=False), show_alert=True)
        return
    deals = await db.list_open_deals()
    title = t(lang, "admin_deals_title" if deals else "admin_deals_empty", html_escape=True)
    await show_callback(call, title, admin_deals_menu(lang, deals))


@router.callback_query(F.data == "a:wds")
async def admin_withdrawals(call: CallbackQuery, db: Database, lang: str):
    if not is_admin(call.from_user.id):
        await call.answer(t(lang, "not_admin", html_escape=False), show_alert=True)
        return
    items = await db.list_pending_withdrawals()
    title = t(lang, "admin_wd_title" if items else "admin_wd_empty", html_escape=True)
    await show_callback(call, title, admin_withdrawals_menu(lang, items))


@router.callback_query(F.data.startswith("a:wd:"))
async def open_withdrawal(call: CallbackQuery, db: Database, lang: str):
    if not is_admin(call.from_user.id):
        await call.answer(t(lang, "not_admin", html_escape=False), show_alert=True)
        return
    withdrawal = await db.get_withdrawal(int(call.data.split(":")[2]))
    if withdrawal is None:
        await call.answer(t(lang, "stale_action", html_escape=False), show_alert=True)
        return
    user = await db.get_user(withdrawal["user_id"])
    text = t(
        lang,
        "wd_admin",
        html_escape=True,
        wid=withdrawal["id"],
        user=person_label(user, withdrawal["user_id"]),
        user_id=withdrawal["user_id"],
        symbol=SYMBOLS[withdrawal["currency"]],
        amount=format_amount(withdrawal["amount_minor"], withdrawal["currency"]),
        currency=withdrawal["currency"],
        method=t(lang, f"method_{withdrawal['method']}", html_escape=False),
        details=withdrawal["details"],
    )
    markup = withdrawal_review_menu(lang, withdrawal["id"]) if withdrawal["status"] == "pending" else back_menu(lang)
    await show_callback(call, text, markup)


async def finish_withdrawal(call: CallbackQuery, db: Database, lang: str, approve: bool):
    if not is_admin(call.from_user.id):
        await call.answer(t(lang, "not_admin", html_escape=False), show_alert=True)
        return
    withdrawal_id = int(call.data.split(":")[2])
    withdrawal = await db.resolve_withdrawal(withdrawal_id, approve)
    if withdrawal is None:
        await call.answer(t(lang, "stale_action", html_escape=False), show_alert=True)
        return
    user = await db.get_user(withdrawal["user_id"])
    user_lang = user["language"] if user else "ru"
    key = "withdraw_done" if approve else "withdraw_rejected"
    await notify(
        call.bot,
        withdrawal["user_id"],
        t(
            user_lang,
            key,
            html_escape=True,
            symbol=SYMBOLS[withdrawal["currency"]],
            amount=format_amount(withdrawal["amount_minor"], withdrawal["currency"]),
            currency=withdrawal["currency"],
        ),
    )
    items = await db.list_pending_withdrawals()
    await show_callback(call, t(lang, "admin_wd_title" if items else "admin_wd_empty", html_escape=True), admin_withdrawals_menu(lang, items))


@router.callback_query(F.data.startswith("a:wok:"))
async def approve_withdrawal(call: CallbackQuery, db: Database, lang: str):
    await finish_withdrawal(call, db, lang, True)


@router.callback_query(F.data.startswith("a:wno:"))
async def reject_withdrawal(call: CallbackQuery, db: Database, lang: str):
    await finish_withdrawal(call, db, lang, False)


async def guarded_deal(call: CallbackQuery, db: Database, lang: str):
    if not is_admin(call.from_user.id):
        await call.answer(t(lang, "not_admin", html_escape=False), show_alert=True)
        return None
    deal = await db.get_deal(int(call.data.split(":")[2]))
    if deal is None:
        await call.answer(t(lang, "stale_action", html_escape=False), show_alert=True)
        return None
    return deal


async def show_deal_result(call: CallbackQuery, db: Database, lang: str, bot_username: str, deal: dict | None):
    if deal is None:
        await call.answer(t(lang, "stale_action", html_escape=False), show_alert=True)
        return
    text = await render_deal(db, deal, call.from_user.id, lang, bot_username)
    await show_callback(call, text, deal_menu(lang, deal, call.from_user.id, True))


@router.callback_query(F.data.startswith("a:pay:"))
async def confirm_payment(call: CallbackQuery, db: Database, lang: str, bot_username: str):
    deal = await guarded_deal(call, db, lang)
    if deal is None:
        return
    updated = await db.confirm_payment(deal["id"])
    if updated is None:
        await call.answer(t(lang, "stale_action", html_escape=False), show_alert=True)
        return
    buyer = await db.get_user(updated["buyer_id"]) if updated["buyer_id"] else None
    seller = await db.get_user(updated["seller_id"])
    seller_lang = seller["language"] if seller else "ru"
    await notify(
        call.bot,
        updated["seller_id"],
        t(
            seller_lang,
            "payment_hold_seller",
            html_escape=True,
            buyer=person_label(buyer, updated["buyer_id"] or 0),
            code=updated["code"],
        ),
    )
    if updated["buyer_id"]:
        buyer_lang = buyer["language"] if buyer else "ru"
        await notify(
            call.bot,
            updated["buyer_id"],
            t(buyer_lang, "payment_hold_buyer", html_escape=True, code=updated["code"]),
        )
    await show_deal_result(call, db, lang, bot_username, updated)


@router.callback_query(F.data.startswith("a:rel:"))
async def release_deal(call: CallbackQuery, db: Database, lang: str, bot_username: str):
    deal = await guarded_deal(call, db, lang)
    if deal is None:
        return
    updated = await db.release(deal["id"])
    if updated is None:
        await call.answer(t(lang, "stale_action", html_escape=False), show_alert=True)
        return
    seller = await db.get_user(updated["seller_id"])
    seller_lang = seller["language"] if seller else "ru"
    await notify(
        call.bot,
        updated["seller_id"],
        t(
            seller_lang,
            "released_seller",
            html_escape=True,
            code=updated["code"],
            symbol=SYMBOLS[updated["currency"]],
            net=format_amount(updated["net_minor"], updated["currency"]),
            currency=updated["currency"],
        ),
    )
    if updated["buyer_id"]:
        buyer = await db.get_user(updated["buyer_id"])
        buyer_lang = buyer["language"] if buyer else "ru"
        await notify(call.bot, updated["buyer_id"], t(buyer_lang, "released_buyer", html_escape=True, code=updated["code"]))
    await show_deal_result(call, db, lang, bot_username, updated)


@router.callback_query(F.data.startswith("a:can:"))
async def admin_cancel(call: CallbackQuery, db: Database, lang: str, bot_username: str):
    deal = await guarded_deal(call, db, lang)
    if deal is None:
        return
    updated = await db.cancel_deal(deal["id"])
    if updated is None:
        await call.answer(t(lang, "stale_action", html_escape=False), show_alert=True)
        return
    for user_id in (updated["seller_id"], updated["buyer_id"]):
        if not user_id:
            continue
        user = await db.get_user(user_id)
        user_lang = user["language"] if user else "ru"
        await notify(call.bot, user_id, t(user_lang, "cancelled_user", html_escape=True, code=updated["code"]))
    await show_deal_result(call, db, lang, bot_username, updated)


@router.callback_query(F.data.startswith("a:dis:"))
async def admin_dispute(call: CallbackQuery, db: Database, lang: str, bot_username: str):
    deal = await guarded_deal(call, db, lang)
    if deal is None:
        return
    updated = await db.mark_dispute(deal["id"])
    if updated is None:
        await call.answer(t(lang, "stale_action", html_escape=False), show_alert=True)
        return
    for user_id in (updated["seller_id"], updated["buyer_id"]):
        if not user_id:
            continue
        user = await db.get_user(user_id)
        user_lang = user["language"] if user else "ru"
        await notify(call.bot, user_id, t(user_lang, "dispute_user", html_escape=True, code=updated["code"]))
    await show_deal_result(call, db, lang, bot_username, updated)


@router.callback_query(F.data.startswith("a:info:"))
async def ask_pay_info(call: CallbackQuery, state: FSMContext, db: Database, lang: str):
    deal = await guarded_deal(call, db, lang)
    if deal is None:
        return
    if deal["status"] != "awaiting_payment":
        await call.answer(t(lang, "stale_action", html_escape=False), show_alert=True)
        return
    await state.set_state(AdminForm.pay_info)
    await state.update_data(deal_id=deal["id"])
    await show_callback(call, t(lang, "admin_pay_prompt", html_escape=True, code=deal["code"]), back_menu(lang))


@router.message(AdminForm.pay_info, F.text, ~F.text.startswith("/"))
async def save_pay_info(message: Message, state: FSMContext, db: Database, lang: str, bot_username: str):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    text = (message.text or "").strip()
    if len(text) < 3 or len(text) > 500:
        await show_message(message, t(lang, "admin_pay_prompt", html_escape=True, code=""))
        return
    data = await state.get_data()
    deal = await db.set_pay_info(int(data["deal_id"]), text)
    await state.clear()
    if deal is None or not deal["buyer_id"]:
        await show_message(message, t(lang, "stale_action", html_escape=True), admin_menu(lang))
        return
    buyer = await db.get_user(deal["buyer_id"])
    buyer_lang = buyer["language"] if buyer else "ru"
    await notify(
        message.bot,
        deal["buyer_id"],
        t(buyer_lang, "pay_info_user", html_escape=True, code=deal["code"], info=text),
    )
    rendered = await render_deal(db, deal, message.from_user.id, lang, bot_username)
    await show_message(
        message,
        "\n\n".join((t(lang, "admin_pay_sent", html_escape=True), rendered)),
        deal_menu(lang, deal, message.from_user.id, True),
    )
