from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.config import ADMIN_IDS, CURRENCIES, SYMBOLS
from bot.db import Database
from bot.i18n import t
from bot.keyboards import back_menu, balance_menu, confirm_menu, currency_menu, main_menu, withdrawal_review_menu
from bot.money import format_amount, parse_amount
from bot.services import notify_admins
from bot.states import WithdrawForm
from bot.ui import balance_text, person_label, show_callback, show_message

router = Router()
router.message.filter(F.chat.type == "private")
router.callback_query.filter(F.message.chat.type == "private")


@router.callback_query(F.data == "b:show")
async def show_balance(call: CallbackQuery, state: FSMContext, db: Database, lang: str):
    await state.clear()
    balances = await db.get_balances(call.from_user.id)
    await show_callback(call, balance_text(lang, balances), balance_menu(lang))


@router.callback_query(F.data == "b:out")
async def start_withdraw(call: CallbackQuery, state: FSMContext, db: Database, lang: str):
    requisite = await db.get_requisite(call.from_user.id)
    if requisite is None:
        await show_callback(call, t(lang, "withdraw_no_req", html_escape=True), main_menu(lang, call.from_user.id in ADMIN_IDS))
        return
    balances = await db.get_balances(call.from_user.id)
    if not any(row["available"] > 0 for row in balances.values()):
        await call.answer(t(lang, "withdraw_none", html_escape=False), show_alert=True)
        return
    await state.set_state(WithdrawForm.amount)
    await show_callback(
        call,
        t(lang, "withdraw_pick", html_escape=True),
        currency_menu(lang, "b:cur:", balances),
    )


@router.callback_query(F.data.startswith("b:cur:"))
async def withdraw_currency(call: CallbackQuery, state: FSMContext, db: Database, lang: str):
    currency = call.data.split(":")[2]
    if currency not in CURRENCIES:
        await call.answer()
        return
    balances = await db.get_balances(call.from_user.id)
    available = balances.get(currency, {}).get("available", 0)
    if available <= 0:
        await call.answer(t(lang, "withdraw_none", html_escape=False), show_alert=True)
        return
    await state.set_state(WithdrawForm.amount)
    await state.update_data(currency=currency, available=available)
    await show_callback(
        call,
        t(
            lang,
            "withdraw_amount",
            html_escape=True,
            symbol=SYMBOLS[currency],
            available=format_amount(available, currency),
            currency=currency,
        ),
        back_menu(lang),
    )


@router.message(WithdrawForm.amount, F.text, ~F.text.startswith("/"))
async def withdraw_amount(message: Message, state: FSMContext, lang: str):
    data = await state.get_data()
    currency = data.get("currency")
    available = int(data.get("available") or 0)
    if not currency:
        await show_message(message, t(lang, "withdraw_pick", html_escape=True))
        return
    amount = parse_amount(message.text or "", currency)
    if amount is None or amount > available:
        await show_message(message, t(lang, "withdraw_bad", html_escape=True), back_menu(lang))
        return
    await state.set_state(WithdrawForm.confirm)
    await state.update_data(amount=amount)
    text = "\n".join(
        (
            t(lang, "withdraw_confirm", html_escape=True),
            t(
                lang,
                "deal_amount",
                html_escape=True,
                symbol=SYMBOLS[currency],
                amount=format_amount(amount, currency),
                currency=currency,
            ),
        )
    )
    await show_message(message, text, confirm_menu(lang, "b:ok"))


@router.callback_query(WithdrawForm.confirm, F.data == "b:ok")
async def confirm_withdraw(call: CallbackQuery, state: FSMContext, db: Database, lang: str):
    data = await state.get_data()
    requisite = await db.get_requisite(call.from_user.id)
    if requisite is None or "currency" not in data or "amount" not in data:
        await state.clear()
        await show_callback(call, t(lang, "withdraw_no_req", html_escape=True))
        return
    withdrawal = await db.request_withdrawal(
        call.from_user.id,
        data["currency"],
        int(data["amount"]),
        requisite["method"],
        requisite["details"],
    )
    await state.clear()
    if withdrawal is None:
        await show_callback(call, t(lang, "withdraw_bad", html_escape=True), balance_menu(lang))
        return
    balances = await db.get_balances(call.from_user.id)
    await show_callback(
        call,
        "\n\n".join((t(lang, "withdraw_created", html_escape=True), balance_text(lang, balances))),
        balance_menu(lang),
    )
    user = await db.get_user(call.from_user.id)
    await notify_admins(
        call.bot,
        t(
            "ru",
            "wd_admin",
            html_escape=True,
            wid=withdrawal["id"],
            user=person_label(user, call.from_user.id),
            user_id=call.from_user.id,
            symbol=SYMBOLS[withdrawal["currency"]],
            amount=format_amount(withdrawal["amount_minor"], withdrawal["currency"]),
            currency=withdrawal["currency"],
            method=t("ru", f"method_{withdrawal['method']}", html_escape=False),
            details=withdrawal["details"],
        ),
        withdrawal_review_menu("ru", withdrawal["id"]),
    )
