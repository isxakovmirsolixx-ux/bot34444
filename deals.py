from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from bot.config import ADMIN_IDS, CURRENCIES
from bot.db import Database
from bot.i18n import t
from bot.keyboards import back_menu, confirm_menu, currency_menu, deal_menu, deals_menu, requisites_menu
from bot.money import parse_amount
from bot.services import notify, notify_admins, render_deal
from bot.states import DealForm
from bot.ui import show_callback, show_message

router = Router()
router.message.filter(F.chat.type == "private")
router.callback_query.filter(F.message.chat.type == "private")


async def perform_join(
    bot: Bot,
    db: Database,
    user_id: int,
    lang: str,
    raw_code: str,
    bot_username: str,
) -> tuple[str | None, InlineKeyboardMarkup | None]:
    result = await db.join_deal(user_id, raw_code)
    if result == "not_found":
        return t(lang, "join_not_found", html_escape=True), None
    if result == "own":
        return t(lang, "join_own", html_escape=True), None
    if result == "closed":
        return t(lang, "join_closed", html_escape=True), None
    deal = result
    buyer_text = "\n\n".join(
        (
            t(lang, "joined_buyer", html_escape=True),
            await render_deal(db, deal, user_id, lang, bot_username),
        )
    )
    seller_lang_user = await db.get_user(deal["seller_id"])
    seller_lang = seller_lang_user["language"] if seller_lang_user else "ru"
    await notify(
        bot,
        deal["seller_id"],
        "\n\n".join(
            (
                t(seller_lang, "joined_seller", html_escape=True, code=deal["code"]),
                await render_deal(db, deal, deal["seller_id"], seller_lang, bot_username),
            )
        ),
    )
    await notify_admins(
        bot,
        t("ru", "join_admin", html_escape=True, code=deal["code"], buyer=user_id),
        deal_menu("ru", deal, user_id, True),
    )
    return buyer_text, deal_menu(lang, deal, user_id, user_id in ADMIN_IDS)


@router.callback_query(F.data == "d:new")
async def start_deal(call: CallbackQuery, state: FSMContext, db: Database, lang: str):
    requisite = await db.get_requisite(call.from_user.id)
    if requisite is None:
        await state.clear()
        await show_callback(call, t(lang, "need_requisites", html_escape=True), requisites_menu(lang))
        return
    await state.set_state(DealForm.amount)
    await state.update_data()
    await show_callback(call, t(lang, "choose_currency", html_escape=True), currency_menu(lang, "d:cur:"))


@router.callback_query(F.data.startswith("d:cur:"))
async def pick_currency(call: CallbackQuery, state: FSMContext, lang: str):
    currency = call.data.split(":")[2]
    if currency not in CURRENCIES:
        await call.answer()
        return
    await state.set_state(DealForm.amount)
    await state.update_data(currency=currency)
    await show_callback(call, t(lang, "enter_amount", html_escape=True, currency=currency), back_menu(lang))


@router.message(DealForm.amount, F.text, ~F.text.startswith("/"))
async def deal_amount(message: Message, state: FSMContext, lang: str):
    data = await state.get_data()
    currency = data.get("currency")
    if not currency:
        await show_message(message, t(lang, "choose_currency", html_escape=True), currency_menu(lang, "d:cur:"))
        return
    amount = parse_amount(message.text or "", currency)
    if amount is None:
        await show_message(message, t(lang, "bad_amount", html_escape=True), back_menu(lang))
        return
    await state.set_state(DealForm.description)
    await state.update_data(amount=amount)
    await show_message(message, t(lang, "enter_description", html_escape=True), back_menu(lang))


@router.message(DealForm.description, F.text, ~F.text.startswith("/"))
async def deal_description(message: Message, state: FSMContext, lang: str, bot_username: str, db: Database):
    description = (message.text or "").strip()
    if len(description) < 3 or len(description) > 500:
        await show_message(message, t(lang, "bad_description", html_escape=True), back_menu(lang))
        return
    await state.set_state(DealForm.confirm)
    await state.update_data(description=description)
    data = await state.get_data()
    preview = {
        "code": "------",
        "status": "open",
        "currency": data["currency"],
        "amount_minor": data["amount"],
        "description": description,
        "seller_id": message.from_user.id,
        "buyer_id": None,
        "funded": 0,
        "pay_info": None,
    }
    text = "\n\n".join(
        (
            t(lang, "deal_confirm", html_escape=True),
            await render_deal(db, preview, message.from_user.id, lang, bot_username),
        )
    )
    await show_message(message, text, confirm_menu(lang, "d:ok"))


@router.callback_query(DealForm.confirm, F.data == "d:ok")
async def confirm_deal(call: CallbackQuery, state: FSMContext, db: Database, lang: str, bot_username: str):
    data = await state.get_data()
    requisite = await db.get_requisite(call.from_user.id)
    if requisite is None or "currency" not in data or "amount" not in data or "description" not in data:
        await state.clear()
        await show_callback(call, t(lang, "need_requisites", html_escape=True), requisites_menu(lang))
        return
    deal = await db.create_deal(call.from_user.id, data["currency"], int(data["amount"]), data["description"])
    await state.clear()
    text = await render_deal(db, deal, call.from_user.id, lang, bot_username)
    await show_callback(call, text, deal_menu(lang, deal, call.from_user.id, call.from_user.id in ADMIN_IDS))
    await notify_admins(
        call.bot,
        t("ru", "new_deal_admin", html_escape=True, code=deal["code"], seller=call.from_user.id, summary=deal["description"]),
        deal_menu("ru", deal, call.from_user.id, True),
    )


@router.callback_query(F.data == "d:list")
async def list_deals(call: CallbackQuery, state: FSMContext, db: Database, lang: str):
    await state.clear()
    deals = await db.list_user_deals(call.from_user.id)
    if not deals:
        await show_callback(call, t(lang, "deals_empty", html_escape=True), deals_menu(lang, []))
        return
    await show_callback(call, t(lang, "deals_title", html_escape=True), deals_menu(lang, deals))


@router.callback_query(F.data.startswith("d:open:"))
async def open_deal(call: CallbackQuery, db: Database, lang: str, bot_username: str):
    deal = await db.get_deal(int(call.data.split(":")[2]))
    if deal is None:
        await show_callback(call, t(lang, "join_not_found", html_escape=True), alert=t(lang, "join_not_found", html_escape=False))
        return
    viewer = call.from_user.id
    if viewer not in (deal["seller_id"], deal["buyer_id"]) and viewer not in ADMIN_IDS:
        await show_callback(call, t(lang, "not_admin", html_escape=True), alert=t(lang, "not_admin", html_escape=False))
        return
    text = await render_deal(db, deal, viewer, lang, bot_username)
    await show_callback(call, text, deal_menu(lang, deal, viewer, viewer in ADMIN_IDS))


@router.callback_query(F.data.startswith("d:x:"))
async def cancel_own_deal(call: CallbackQuery, db: Database, lang: str, bot_username: str):
    deal_id = int(call.data.split(":")[2])
    deal = await db.cancel_open_deal(deal_id, call.from_user.id)
    if deal is None:
        await call.answer(t(lang, "deal_cancel_denied", html_escape=False), show_alert=True)
        return
    text = "\n\n".join(
        (
            t(lang, "deal_cancelled", html_escape=True, code=deal["code"]),
            await render_deal(db, deal, call.from_user.id, lang, bot_username),
        )
    )
    await show_callback(call, text, deals_menu(lang, await db.list_user_deals(call.from_user.id)))


@router.callback_query(F.data == "d:join")
async def ask_join(call: CallbackQuery, state: FSMContext, lang: str):
    await state.set_state(DealForm.join_code)
    await show_callback(call, t(lang, "join_prompt", html_escape=True), back_menu(lang))


@router.message(DealForm.join_code, F.text, ~F.text.startswith("/"))
async def join_by_code(message: Message, state: FSMContext, db: Database, lang: str, bot_username: str):
    await state.clear()
    text, markup = await perform_join(message.bot, db, message.from_user.id, lang, message.text or "", bot_username)
    await show_message(message, text, markup or back_menu(lang))
