from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.db import Database
from bot.handlers.admin import admin_home
from bot.handlers.requisites import requisites_view
from bot.i18n import LANGS, t
from bot.keyboards import balance_menu, currency_menu, deals_menu, language_menu, requisites_menu
from bot.states import DealForm, SupportForm
from bot.ui import balance_text, show_message

router = Router()
router.message.filter(F.chat.type == "private")


def labels(key: str) -> set[str]:
    return {t(lang, key, html_escape=False) for lang in LANGS}


@router.message(F.text.in_(labels("btn_new_deal")))
async def nav_new_deal(message: Message, state: FSMContext, db: Database, lang: str):
    requisite = await db.get_requisite(message.from_user.id)
    if requisite is None:
        await state.clear()
        await show_message(message, t(lang, "need_requisites", html_escape=True), requisites_menu(lang))
        return
    await state.set_state(DealForm.amount)
    await state.set_data({})
    await show_message(message, t(lang, "choose_currency", html_escape=True), currency_menu(lang, "d:cur:"))


@router.message(F.text.in_(labels("btn_my_deals")))
async def nav_deals(message: Message, state: FSMContext, db: Database, lang: str):
    await state.clear()
    deals = await db.list_user_deals(message.from_user.id)
    if not deals:
        await show_message(message, t(lang, "deals_empty", html_escape=True), deals_menu(lang, []))
        return
    await show_message(message, t(lang, "deals_title", html_escape=True), deals_menu(lang, deals))


@router.message(F.text.in_(labels("btn_balance")))
async def nav_balance(message: Message, state: FSMContext, db: Database, lang: str):
    await state.clear()
    balances = await db.get_balances(message.from_user.id)
    await show_message(message, balance_text(lang, balances), balance_menu(lang))


@router.message(F.text.in_(labels("btn_requisites")))
async def nav_requisites(message: Message, state: FSMContext, db: Database, lang: str):
    await state.clear()
    text = await requisites_view(db, message.from_user.id, lang)
    await show_message(message, text, requisites_menu(lang))


@router.message(F.text.in_(labels("btn_support")))
async def nav_support(message: Message, state: FSMContext, lang: str):
    from bot.keyboards import back_menu

    await state.set_state(SupportForm.message)
    await show_message(message, t(lang, "support_prompt", html_escape=True), back_menu(lang))


@router.message(F.text.in_(labels("btn_language")))
async def nav_language(message: Message, state: FSMContext, lang: str):
    await state.clear()
    await show_message(message, t(lang, "lang_title", html_escape=True), language_menu(lang))


@router.message(F.text.in_(labels("btn_admin")))
async def nav_admin(message: Message, state: FSMContext, db: Database, lang: str):
    await admin_home(message, state, db, lang)
